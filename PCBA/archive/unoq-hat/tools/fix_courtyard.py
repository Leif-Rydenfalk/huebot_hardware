"""Replace the Altium-imported courtyards (KiCad DRC: malformed_courtyard) of
the extracted Arduino footprints with one rectangle around pads + 0.25 mm.
Plain text edit of the .kicad_mod (system python)."""
import os, re
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lib = os.path.join(HERE, "footprints", "unoq_hat.pretty")


def blocks(s):
    """Top-level child blocks of the footprint: (start, end, text)."""
    out, depth, start = [], 0, None
    for i, ch in enumerate(s):
        if ch == "(":
            depth += 1
            if depth == 2:
                start = i
        elif ch == ")":
            if depth == 2:
                out.append((start, i + 1, s[start:i + 1]))
            depth -= 1
    return out


for name in ("UNOQ_JMEDIA_2x30_P1.27_Male", "FFC_22P_P0.5_TF31-22S"):
    p = os.path.join(lib, name + ".kicad_mod")
    s = open(p).read()
    xs, ys, keep, cut = [], [], [], 0
    for a, b, t in blocks(s):
        if t.startswith("(pad"):
            at = re.search(r"\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", t)
            sz = re.search(r"\(size ([-\d.]+) ([-\d.]+)\)", t)
            x, y = float(at.group(1)), float(at.group(2))
            w, h = float(sz.group(1)), float(sz.group(2))
            if at.group(3) and abs(float(at.group(3))) % 180 == 90:
                w, h = h, w
            xs += [x - w / 2, x + w / 2]; ys += [y - h / 2, y + h / 2]
    out, last = [], 0
    for a, b, t in blocks(s):
        if "CrtYd" in t and t.startswith(("(fp_", "(gr_")):
            out.append(s[last:a]); last = b; cut += 1
    out.append(s[last:])
    s = "".join(out)
    m = 0.25
    rect = ('\t(fp_rect (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.05) (type solid)) '
            '(fill no) (layer "F.CrtYd"))\n' % (min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m))
    i = s.rfind(")")
    s = s[:i] + rect + s[i:]
    open(p, "w").write(s)
    print(name, "removed", cut, "courtyard items; rect", round(max(xs) - min(xs) + 2 * m, 2), "x", round(max(ys) - min(ys) + 2 * m, 2))
