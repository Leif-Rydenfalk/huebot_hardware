#!/usr/bin/env python3
"""placecheck.py - do any two parts overlap, read straight off the footprints?

    python3 tools/placecheck.py                 # this hat
    python3 tools/placecheck.py ../trunk-imu/trunk_parts.py
    python3 tools/placecheck.py --pads Q2,R22,U8     # where each pin lands
    python3 tools/placecheck.py --box 37.9,33.9,42.9,37.7 --side bottom

Opens every footprint named in the parts table, takes its F.CrtYd / B.CrtYd
polygon, rotates and moves it to where the table puts the part, and reports
every pair whose courtyards cross on the same side of the board. Pure text
parsing of `.kicad_mod` files: no KiCad, no pcbnew, no router, a second to run.

It exists so a placement is wrong BEFORE the four-minute build, not after it.
KiCad's own DRC is still the judge; this is the cheap check that stops you
spending the expensive one on a mistake you could see.

Exit 0 clear, 1 at least one overlap, 2 a footprint could not be read.
"""
import importlib.util
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOTS = ["/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints",
         os.path.join(HERE, "footprints")]


def fp_path(fpid):
    lib, _, name = fpid.partition(":")
    for root in ROOTS:
        p = os.path.join(root, lib + ".pretty", name + ".kicad_mod")
        if os.path.exists(p):
            return p
        p = os.path.join(root, name + ".kicad_mod")
        if os.path.exists(p):
            return p
    return None


def courtyard(path):
    """(xmin, ymin, xmax, ymax) of the courtyard, in the footprint's frame.

    Falls back to every graphic item's extent when a footprint declares no
    courtyard, and says which it used, because "no courtyard" is a real state
    and silently treating it as a point is how parts end up on top of
    each other.
    """
    t = open(path, encoding="utf-8").read()
    xs, ys, kind = [], [], "courtyard"
    pat = re.compile(r'\((?:start|end|mid|center|xy)\s+(-?[\d.]+)\s+'
                     r'(-?[\d.]+)\)')
    for m in re.finditer(r'\(fp_(?:line|rect|poly|circle|arc)\b', t):
        i = m.start()
        d, j = 0, i
        while True:
            c = t[j]
            if c == '(':
                d += 1
            elif c == ')':
                d -= 1
                if d == 0:
                    break
            j += 1
        blk = t[i:j + 1]
        if "CrtYd" not in blk:
            continue
        for a, b in pat.findall(blk):
            xs.append(float(a))
            ys.append(float(b))
    if not xs:
        kind = "pads+graphics (no courtyard in the footprint)"
        for a, b in pat.findall(t):
            xs.append(float(a))
            ys.append(float(b))
        for m in re.finditer(r'\(pad\b', t):
            pass
    if not xs:
        return None, "nothing to measure"
    return (min(xs), min(ys), max(xs), max(ys)), kind


def pads(path):
    """{pad number: (x, y)} in the footprint's own frame, +Y down.

    Written for `--pads`, which answers "where will this pin actually BE on
    the board" without building anything. A pour outline typed from a guess at
    a pad position is the kind of mistake that only shows up as an unconnected
    net four minutes into a KiCad run.
    """
    t = open(path, encoding="utf-8").read()
    out = {}
    for m in re.finditer(r'\(pad\s+("?)([^\s")]+)\1\s', t):
        i = m.start()
        d, j = 0, i
        while True:
            c = t[j]
            if c == '(':
                d += 1
            elif c == ')':
                d -= 1
                if d == 0:
                    break
            j += 1
        blk = t[i:j + 1]
        a = re.search(r'\(at\s+(-?[\d.]+)\s+(-?[\d.]+)', blk)
        z = re.search(r'\(size\s+([\d.]+)\s+([\d.]+)', blk)
        if a:
            out.setdefault(m.group(2),
                           (float(a.group(1)), float(a.group(2)),
                            float(z.group(1)) if z else 0.0,
                            float(z.group(2)) if z else 0.0))
    return out


def pad_xy(local, at, rot, side="top"):
    """One local pad position in BOARD coordinates, y up."""
    a = math.radians(-rot)
    px, py = local[0], yflip(side) * local[1]
    return (at[0] + px * math.cos(a) - py * math.sin(a),
            at[1] + px * math.sin(a) + py * math.cos(a))


def yflip(side):
    """+1 if a library pad's local Y adds to the board Y, -1 if it subtracts.

    A footprint's own frame has +Y down, so for a TOP part a pad at local
    y +1 lands 1 mm BELOW the part's position. KiCad puts a part on the back
    by mirroring it in Y, not in X, so for a BOTTOM part the same pad lands
    1 mm ABOVE it.

    Measured 2026-10-04 against out/unoq_hat.kicad_pcb: Q2 is on B.Cu at
    (44.695, 36.500) with pads 1..4 at board y 34.595, 35.865, 37.135 and
    38.405, while the library file has their local y as +1.905, +0.635,
    -0.635 and -1.905. The first version of this file got that sign wrong and
    reported Q2's GATE where its first source pad is, which is how the rev B
    VBAT_FET pour came to exclude the wrong pad.

    X is NOT mirrored: J6 on B.Cu has pad 1 at local x -3 in both the library
    and the board file.
    """
    return 1.0 if side == "bottom" else -1.0


def place(box, at, rot, side):
    """The courtyard in BOARD coordinates, y up, for a part at `at`/`rot`.

    `cepcb.Board.place()` defaults to `anchor="center"`, which puts the
    CENTRE OF THE FOOTPRINT'S BOUNDING BOX at `at` rather than the
    footprint's own origin, so that is what happens here too. Without it a
    JST PH connector, whose origin sits on the pin row and not in the body,
    reads 2 to 3 mm away from where the board actually puts it.

    It is still an estimate: KiCad's bounding box takes in silkscreen and fab
    graphics as well as the courtyard, which is why U7 asks for x 24.0 and
    lands at 24.1775. `--board` reads the placed file and has no estimate in
    it; use that once a build exists.
    """
    x0, y0, x1, y1 = box
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    a = math.radians(-rot)
    f = yflip(side)
    out = []
    for px, py in pts:
        py = f * py
        rx = px * math.cos(a) - py * math.sin(a)
        ry = px * math.sin(a) + py * math.cos(a)
        out.append((rx, ry))
    bx0, by0 = min(p[0] for p in out), min(p[1] for p in out)
    bx1, by1 = max(p[0] for p in out), max(p[1] for p in out)
    dx, dy = at[0] - (bx0 + bx1) / 2.0, at[1] - (by0 + by1) / 2.0
    return (bx0 + dx, by0 + dy, bx1 + dx, by1 + dy)


def anchor_shift(fp, at, rot, side):
    """(dx, dy) that `anchor="center"` adds to this footprint's own origin."""
    f = fp_path(fp)
    if not f:
        return (0.0, 0.0)
    box, _ = courtyard(f)
    if box is None:
        return (0.0, 0.0)
    b = place(box, (0.0, 0.0), rot, side)
    return (at[0] - (b[0] + b[2]) / 2.0, at[1] - (b[1] + b[3]) / 2.0)


def overlap(a, b, slack=0.0):
    ox = min(a[2], b[2]) - max(a[0], b[0]) - slack
    oy = min(a[3], b[3]) - max(a[1], b[1]) - slack
    return (ox, oy) if ox > 0 and oy > 0 else None


def report_pads(P, refs):
    """Where every pad of the named parts lands, measured from the library."""
    rc = 0
    for ref, sym, fp, val, lcsc, side, at, rot, fitted, note in P.PARTS:
        if ref not in refs:
            continue
        f = fp_path(fp)
        if not f:
            print("  CANNOT DETERMINE %s: no footprint %s" % (ref, fp))
            rc = 2
            continue
        pp = pads(f)
        sh = anchor_shift(fp, at, rot, side)
        print("%s  %s  %s at (%.2f, %.2f) rot %d" % (ref, val, side, at[0],
                                                     at[1], rot))
        for num in sorted(pp, key=lambda n: (len(n), n)):
            x, y = pad_xy(pp[num], sh, rot, side)
            w, h = pp[num][2], pp[num][3]
            if rot % 180:
                w, h = h, w
            print("    pad %-4s  (%.3f, %.3f)  %.2f x %.2f mm  "
                  "x %.3f..%.3f  y %.3f..%.3f"
                  % (num, x, y, w, h, x - w / 2, x + w / 2,
                     y - h / 2, y + h / 2))
    return rc


def report_box(P, box, side):
    """Every pad that lands inside a rectangle, with the net it is on.

    The question a pour outline asks: what copper will this polygon touch?
    A zone clears foreign pads rather than shorting them, so a hit here is not
    automatically wrong, but a hit you did not expect always is.
    """
    x0, y0, x1, y1 = box
    try:
        nets = {pin: net for net, pins in P.NETS.items() for pin in pins}
    except AttributeError:
        nets = {}
    rc, hits = 0, 0
    for ref, sym, fp, val, lcsc, s_, at, rot, fitted, note in P.PARTS:
        if side and s_ != side:
            continue
        f = fp_path(fp)
        if not f:
            rc = 2
            continue
        sh = anchor_shift(fp, at, rot, s_)
        for num, local in pads(f).items():
            x, y = pad_xy(local, sh, rot, s_)
            if x0 <= x <= x1 and y0 <= y <= y1:
                pin = "%s.%s" % (ref, num)
                print("  %-8s (%7.3f, %7.3f)  net %-10s %s"
                      % (pin, x, y, nets.get(pin, "-"), val[:28]))
                hits += 1
    print("%d pad centres inside (%g, %g)-(%g, %g) on the %s side"
          % (hits, x0, y0, x1, y1, side or "either"))
    return rc


def blocks(text, token):
    """Every balanced `(token ...)` block in a KiCad s-expression file."""
    out = []
    for m in re.finditer(r'\(' + token + r'\s', text):
        i = m.start()
        d, j = 0, i
        while j < len(text):
            c = text[j]
            if c == '"':
                j += 1
                while text[j] != '"' or text[j - 1] == '\\':
                    j += 1
            elif c == '(':
                d += 1
            elif c == ')':
                d -= 1
                if d == 0:
                    break
            j += 1
        out.append(text[i:j + 1])
    return out


def from_board(path):
    """Read PLACED footprints out of a generated .kicad_pcb.

    This is the authoritative placement and the library is not, for two
    reasons measured on 2026-10-04. `Board.place()` takes `at` as the centre
    of the footprint's BOUNDING BOX, not its origin, so Q2 asked for x 44.5
    and sits at 44.695 and U7 asked for 24.0 and sits at 24.1775. And a part
    on B.Cu is mirrored in Y, which the library file cannot tell you.

    Returns {ref: (courtyard box, side, "board", value, {pad: (x, y, w, h)})}
    in board coordinates with y up.
    """
    t = open(path, encoding="utf-8").read()
    gb = re.search(r'\(gr_rect[^)]*\)|\(general\b', t)
    H = 53.34
    m = re.search(r'\(paper|\(setup', t)
    for e in blocks(t, "gr_line") + blocks(t, "gr_rect"):
        pass
    ys = [float(v) for e in blocks(t, "gr_line") if 'Edge.Cuts' in e
          for v in re.findall(r'\((?:start|end) [-\d.]+ ([-\d.]+)\)', e)]
    if ys:
        H = max(ys)
    out = {}
    for b in blocks(t, "footprint"):
        r = re.search(r'\(property "Reference" "([^"]+)"', b)
        v = re.search(r'\(property "Value" "([^"]*)"', b)
        a = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', b)
        if not (r and a):
            continue
        ref = r.group(1)
        ax, ay = float(a.group(1)), float(a.group(2))
        th = math.radians(float(a.group(3) or 0.0))
        side = "bottom" if re.search(r'\(layer "B\.Cu"\)', b) else "top"

        def put(lx, ly):
            kx = ax + lx * math.cos(th) + ly * math.sin(th)
            ky = ay - lx * math.sin(th) + ly * math.cos(th)
            return (kx, H - ky)

        xs, yy, got_crtyd = [], [], False
        pat = re.compile(r'\((?:start|end|mid|center|xy)\s+(-?[\d.]+)\s+'
                         r'(-?[\d.]+)\)')
        for g in (blocks(b, "fp_line") + blocks(b, "fp_rect")
                  + blocks(b, "fp_poly") + blocks(b, "fp_circle")
                  + blocks(b, "fp_arc")):
            if "CrtYd" not in g:
                continue
            got_crtyd = True
            for px, py in pat.findall(g):
                x, y = put(float(px), float(py))
                xs.append(x)
                yy.append(y)
        pd = {}
        for g in blocks(b, "pad"):
            n = re.match(r'\(pad\s+"([^"]*)"', g)
            pa = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', g)
            sz = re.search(r'\(size ([\d.]+) ([\d.]+)\)', g)
            if not (n and pa):
                continue
            x, y = put(float(pa.group(1)), float(pa.group(2)))
            w, h = ((float(sz.group(1)), float(sz.group(2))) if sz
                    else (0.0, 0.0))
            pr = float(pa.group(3) or 0.0) + math.degrees(th)
            if round(pr / 90.0) % 2:
                w, h = h, w
            pd.setdefault(n.group(1), (x, y, w, h))
            if not xs:
                xs += [x - w / 2, x + w / 2]
                yy += [y - h / 2, y + h / 2]
        if not xs:
            continue
        out[ref] = ((min(xs), min(yy), max(xs), max(yy)), side,
                    "courtyard" if got_crtyd else "pads (no courtyard)",
                    (v.group(1) if v else ""), pd)
    return out


def copper_in(path, box, H=53.34):
    """Every TRACK and VIA whose copper enters a rectangle, by net.

    Pads are not the only thing in the way. On 2026-10-04 the rev B IMU was
    moved into x 14-24, y 17-29 because a pad scan of that rectangle came
    back empty; it is where the CSI0 camera lanes are pre-routed, and the
    build came back with eight shorts and a hole clearance. A region is free
    when nothing is there, and a pad check cannot tell you that.
    """
    t = open(path, encoding="utf-8").read()
    x0, y0, x1, y1 = box
    hits = {}
    for g in blocks(t, "segment") + blocks(t, "arc"):
        n = re.search(r'\(net "([^"]*)"\)|\(net (\d+)\)', g)
        w = re.search(r'\(width ([\d.]+)\)', g)
        lay = re.search(r'\(layer "([^"]+)"\)', g)
        pts = [(float(a), H - float(b)) for a, b in
               re.findall(r'\((?:start|end|mid) ([-\d.]+) ([-\d.]+)\)', g)]
        r = (float(w.group(1)) / 2.0) if w else 0.0
        for x, y in pts:
            if x0 - r <= x <= x1 + r and y0 - r <= y <= y1 + r:
                nm = (n.group(1) or n.group(2)) if n else "?"
                k = (nm, lay.group(1) if lay else "?")
                hits[k] = hits.get(k, 0) + 1
                break
    for g in blocks(t, "via"):
        n = re.search(r'\(net "([^"]*)"\)|\(net (\d+)\)', g)
        a = re.search(r'\(at ([-\d.]+) ([-\d.]+)\)', g)
        sz = re.search(r'\(size ([\d.]+)\)', g)
        if not a:
            continue
        x, y = float(a.group(1)), H - float(a.group(2))
        r = (float(sz.group(1)) / 2.0) if sz else 0.3
        if x0 - r <= x <= x1 + r and y0 - r <= y <= y1 + r:
            k = ((n.group(1) or n.group(2)) if n else "?", "via")
            hits[k] = hits.get(k, 0) + 1
    out = {}
    for (n, lay), c in hits.items():
        out.setdefault(n or "(no net)", {}).setdefault(lay, 0)
        out[n or "(no net)"][lay] += c
    return out


def main(argv):
    if "--copper" in argv:
        pcb = argv[argv.index("--board") + 1]
        pcb = pcb if os.path.isabs(pcb) else os.path.join(HERE, pcb)
        box = tuple(float(v) for v in argv[argv.index("--copper") + 1].split(","))
        got = copper_in(pcb, box)
        if not got:
            print("no track or via copper inside (%g, %g)-(%g, %g)" % box)
            return 0
        for net in sorted(got):
            print("  %-14s %s" % (net, ", ".join(
                "%s x%d" % (k, v) for k, v in sorted(got[net].items()))))
        print("%d net(s) have copper inside (%g, %g)-(%g, %g)"
              % (len(got), *box))
        return 1
    if "--board" in argv:
        pcb = argv[argv.index("--board") + 1]
        pcb = pcb if os.path.isabs(pcb) else os.path.join(HERE, pcb)
        B = from_board(pcb)
        if "--pads" in argv:
            want = set(argv[argv.index("--pads") + 1].split(","))
            for ref in sorted(want):
                if ref not in B:
                    print("  CANNOT DETERMINE %s: not on this board" % ref)
                    continue
                box, side, kind, val, pd = B[ref]
                print("%s  %s  %s" % (ref, val, side))
                for n in sorted(pd, key=lambda k: (len(k), k)):
                    x, y, w, h = pd[n]
                    print("    pad %-4s  (%.3f, %.3f)  %.2f x %.2f  "
                          "x %.3f..%.3f  y %.3f..%.3f"
                          % (n, x, y, w, h, x - w / 2, x + w / 2,
                             y - h / 2, y + h / 2))
            return 0
        if "--box" in argv:
            x0, y0, x1, y1 = (float(v) for v in
                              argv[argv.index("--box") + 1].split(","))
            side = (argv[argv.index("--side") + 1] if "--side" in argv else "")
            n = 0
            for ref in sorted(B):
                box, s_, kind, val, pd = B[ref]
                if side and s_ != side:
                    continue
                for num, (x, y, w, h) in sorted(pd.items()):
                    if x0 <= x <= x1 and y0 <= y <= y1:
                        print("  %-8s (%7.3f, %7.3f)  %s"
                              % (ref + "." + num, x, y, val[:30]))
                        n += 1
            print("%d pad centres inside (%g, %g)-(%g, %g)"
                  % (n, x0, y0, x1, y1))
            return 0
        hits, nocrt = [], []
        refs = sorted(B)
        for i, a in enumerate(refs):
            if "no courtyard" in B[a][2]:
                nocrt.append(a)
            for b in refs[i + 1:]:
                if B[a][1] != B[b][1]:
                    continue
                o = overlap(B[a][0], B[b][0])
                if o:
                    hits.append((a, b, o))
        print("%s: %d placed footprints" % (os.path.basename(pcb), len(B)))
        if nocrt:
            print("  CANNOT DETERMINE a courtyard for: %s" % ", ".join(nocrt))
        for a, b, o in sorted(hits, key=lambda h: -h[2][0] * h[2][1]):
            print("  OVERLAP %-5s %-5s by %.3f x %.3f mm" % (a, b, o[0], o[1]))
        if not hits:
            print("  no two courtyards cross.")
        return 1 if hits else (2 if nocrt else 0)
    if "--box" in argv:
        i = argv.index("--box")
        box = tuple(float(v) for v in argv[i + 1].split(","))
        side = argv[argv.index("--side") + 1] if "--side" in argv else ""
        path = argv[1] if i != 1 else os.path.join(HERE, "hat_parts.py")
        path = path if os.path.isabs(path) else os.path.join(HERE, path)
        spec = importlib.util.spec_from_file_location("parts", path)
        P = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(P)
        return report_box(P, box, side)
    if "--pads" in argv:
        i = argv.index("--pads")
        refs = set(argv[i + 1].split(","))
        path = argv[1] if i != 1 else os.path.join(HERE, "hat_parts.py")
        path = path if os.path.isabs(path) else os.path.join(HERE, path)
        spec = importlib.util.spec_from_file_location("parts", path)
        P = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(P)
        return report_pads(P, refs)
    path = argv[1] if len(argv) > 1 else os.path.join(HERE, "hat_parts.py")
    path = path if os.path.isabs(path) else os.path.join(HERE, path)
    spec = importlib.util.spec_from_file_location("parts", path)
    P = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(P)

    boxes, missing = {}, []
    for ref, sym, fp, val, lcsc, side, at, rot, fitted, note in P.PARTS:
        f = fp_path(fp)
        if not f:
            missing.append((ref, fp))
            continue
        box, kind = courtyard(f)
        if box is None:
            missing.append((ref, fp + ": " + kind))
            continue
        boxes[ref] = (place(box, at, rot, side), side, kind, val)

    refs = sorted(boxes)
    hits = []
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            if boxes[a][1] != boxes[b][1]:
                continue
            o = overlap(boxes[a][0], boxes[b][0])
            if o:
                hits.append((a, b, o))
    print("%s: %d parts measured, %d could not be read"
          % (os.path.basename(path), len(boxes), len(missing)))
    for ref, why in missing:
        print("  CANNOT DETERMINE %s: %s" % (ref, why))
    if hits:
        print("\nOVERLAPPING COURTYARDS (same side):")
        for a, b, o in sorted(hits, key=lambda h: -h[2][0] * h[2][1]):
            print("  %-4s %-28s x %-4s %-28s  by %.2f x %.2f mm"
                  % (a, boxes[a][3][:28], b, boxes[b][3][:28], o[0], o[1]))
    else:
        print("\nno two courtyards cross.")
    # tightest neighbours, so a near miss is visible before the router finds it
    gaps = []
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            if boxes[a][1] != boxes[b][1]:
                continue
            A, B = boxes[a][0], boxes[b][0]
            dx = max(A[0] - B[2], B[0] - A[2], 0.0)
            dy = max(A[1] - B[3], B[1] - A[3], 0.0)
            d = math.hypot(dx, dy)
            if 0 < d < 0.5:
                gaps.append((d, a, b))
    for d, a, b in sorted(gaps)[:12]:
        print("  tight: %s to %s is %.3f mm" % (a, b, d))
    return 2 if missing else (1 if hits else 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
