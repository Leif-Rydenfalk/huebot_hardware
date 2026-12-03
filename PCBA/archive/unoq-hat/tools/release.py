#!/usr/bin/env python3
"""release.py - the hat as a portable KiCad project that passes ERC and DRC with
schematic parity, plus fab files regenerated from it.

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
        electronics/unoq-hat/tools/release.py

Reads out/unoq_hat.{kicad_pcb,kicad_sch,kicad_pro} (what board.py + the router
made), writes release/unoq_hat/ (open unoq_hat.kicad_pro in KiCad 10) and
release/unoq_hat-kicad.zip. Copper is not touched; the script only fixes the
bookkeeping that kicad-cli `pcb drc --schematic-parity` flags:

  * footprint lib ids on the board ("C_0402_1005Metric" -> "Capacitor_SMD:...")
  * single-pin "unconnected-(...)" nets the schematic gives no-connect pins
  * Datasheet field "" on the board vs "~" in the schematic
  * H1 (not drilled: the camera FFC sits on it) excluded from the board
  * JLCPCB 4-layer limits as unoq_hat.kicad_dru (tools/jlc-4layer.kicad_dru)
  * fp-lib-table pointing at the project's own unoq_hat.pretty via ${KIPRJMOD}

Then runs ERC, DRC (all severities, parity), gerbers + drill + JLC BOM/CPL
(fab.py's logic on the release board) and renders, and writes release/CHECKS.json.
"""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
REL = os.path.join(HERE, "release")
PRJ = os.path.join(REL, "unoq_hat")
K = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
sys.path.insert(0, HERE)
import hat_parts as P                                         # noqa: E402
import pcbnew                                                 # noqa: E402


def kc(*args, ok=(0,)):
    r = subprocess.run([K] + list(args), capture_output=True, text=True)
    if r.returncode not in ok:
        raise SystemExit("kicad-cli %s FAILED %d: %s %s" % (" ".join(args[:3]), r.returncode,
                                                            r.stdout[-400:], r.stderr[-400:]))
    return r.returncode


def sch_fix(src, dst):
    s = open(src).read()
    # H1: symbol stays (documents the Arduino hole), but it has no footprint on the board
    i = s.find('(property "Reference" "H1"')
    a = s.rfind("(symbol\n", 0, i)
    seg = s[a:i]
    seg2 = seg.replace("(on_board yes)", "(on_board no)").replace("(dnp no)", "(dnp yes)")
    s = s[:a] + seg2 + s[i:]
    open(dst, "w").write(s)


def sch_fields(sch):
    """ref -> (footprint id, datasheet) from the schematic symbols."""
    s = open(sch).read()
    out = {}
    for m in re.finditer(r'\(property "Reference" "([^"]+)"', s):
        a = s.rfind("(symbol\n", 0, m.start())
        b = s.find("(instances", m.start())
        seg = s[a:b]
        fp = re.search(r'\(property "Footprint" "([^"]*)"', seg)
        ds = re.search(r'\(property "Datasheet" "([^"]*)"', seg)
        de = re.search(r'\(property "Description" "([^"]*)"', seg)
        out[m.group(1)] = (fp.group(1) if fp else "", ds.group(1) if ds else "",
                           de.group(1) if de else "", "(in_bom no)" in seg)
    return out


def no_connect_nets():
    """(ref, pad) -> net name the schematic netlist gives single-pin pins."""
    net = os.path.join(REL, "tmp.net")
    kc("sch", "export", "netlist", "--format", "kicadsexpr", "-o", net,
       os.path.join(PRJ, "unoq_hat.kicad_sch"))
    s = open(net).read()
    os.remove(net)
    res = {}
    for m in re.finditer(r'\(name "(unconnected-[^"]+)"\)\s*\(class "[^"]*"\)\s*\(node\s*\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', s):
        res[(m.group(2), m.group(3))] = m.group(1)
    return res


def pcb_fix(src, dst, fields, ncnets):
    b = pcbnew.LoadBoard(src)
    n_id = n_ds = n_net = 0
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        want, ds, desc, no_bom = fields.get(ref, ("", "", "", False))
        if want and ":" in want and fp.GetFPIDAsString() != want:
            fp.SetFPIDAsString(want)
            n_id += 1
        f = fp.GetField(pcbnew.FIELD_T_DATASHEET) if hasattr(pcbnew, "FIELD_T_DATASHEET") else None
        if f is not None and f.GetText() != ds:
            f.SetText(ds)
            n_ds += 1
        f = fp.GetField(pcbnew.FIELD_T_DESCRIPTION) if hasattr(pcbnew, "FIELD_T_DESCRIPTION") else None
        if f is not None and f.GetText() != desc:
            f.SetText(desc)
        attr = fp.GetAttributes()
        if bool(attr & pcbnew.FP_EXCLUDE_FROM_BOM) != no_bom:
            fp.SetAttributes(attr ^ pcbnew.FP_EXCLUDE_FROM_BOM)
            n_ds += 0
        for pad in fp.Pads():
            name = ncnets.get((ref, pad.GetNumber()))
            if name and pad.GetNetCode() == 0:
                ni = b.FindNet(name)
                if ni is None:
                    ni = pcbnew.NETINFO_ITEM(b, name)
                    b.Add(ni)
                pad.SetNet(ni)
                n_net += 1
    pcbnew.SaveBoard(dst, b)
    return {"fpid_fixed": n_id, "datasheet_fixed": n_ds, "nc_nets_set": n_net}


def fab(pcb, sch):
    fabd = os.path.join(REL, "fab")
    g = os.path.join(fabd, "gerbers")
    shutil.rmtree(fabd, ignore_errors=True)
    os.makedirs(g)
    kc("pcb", "export", "gerbers", "--no-protel-ext", "-o", g + "/", pcb)
    kc("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
       "--generate-map", "--map-format", "gerberx2", "-o", g + "/", pcb)
    z = os.path.join(fabd, "unoq_hat-gerbers-jlcpcb.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(os.listdir(g)):
            zf.write(os.path.join(g, f), f)
    pos = os.path.join(fabd, "pos.csv")
    kc("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
       "--exclude-dnp", "-o", pos, pcb)
    fitted = {r[0]: r for r in P.PARTS if r[8] and r[4]}
    cpl = []
    with open(pos) as f:
        for row in csv.DictReader(f):
            if row["Ref"] in fitted:
                cpl.append([row["Ref"], row["PosX"] + "mm", row["PosY"] + "mm",
                            "Top" if row["Side"].lower().startswith("top") else "Bottom", row["Rot"]])
    with open(os.path.join(fabd, "unoq_hat-cpl-jlcpcb.csv"), "w", newline="") as o:
        w = csv.writer(o)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(cpl)
    groups = {}
    for ref, r in sorted(fitted.items()):
        key = (r[3], r[2].split(":")[-1], r[4])
        groups.setdefault(key, []).append(ref)
    with open(os.path.join(fabd, "unoq_hat-bom-jlcpcb.csv"), "w", newline="") as o:
        w = csv.writer(o)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (val, fpn, lcsc), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
            w.writerow([val, ",".join(refs), fpn, lcsc])
    return {"gerber_files": len(os.listdir(g)), "cpl_rows": len(cpl), "bom_lines": len(groups),
            "fitted_with_lcsc": len(fitted)}


def render(pcb):
    rd = os.path.join(REL, "render")
    os.makedirs(rd, exist_ok=True)
    for side, extra in (("top", []), ("bottom", []), ("top", ["--rotate", "-40,0,30", "--perspective"])):
        name = "iso" if extra else side
        kc("pcb", "render", "--side", side, "--width", "1600", "--height", "1200", "--quality", "high",
           "--background", "opaque", *extra, "-o", os.path.join(rd, name + ".png"), pcb)


def summarize(erc, drc):
    e = json.load(open(erc))
    d = json.load(open(drc))
    ev = [v for s in e["sheets"] for v in s["violations"]]
    out = {"erc": {"errors": sum(v["severity"] == "error" for v in ev),
                   "warnings": sum(v["severity"] == "warning" for v in ev),
                   "items": sorted({"%s: %s" % (v["type"], v["description"]) for v in ev})}}
    for k in ("violations", "unconnected_items", "schematic_parity"):
        vv = d.get(k, [])
        out["drc_" + k] = {"errors": sum(v["severity"] == "error" for v in vv),
                           "warnings": sum(v["severity"] == "warning" for v in vv),
                           "items": sorted({"%s: %s" % (v["type"], v["description"]) for v in vv})[:20]}
    out["kicad"] = d.get("kicad_version")
    return out


def main():
    shutil.rmtree(PRJ, ignore_errors=True)
    os.makedirs(PRJ)
    shutil.copytree(os.path.join(HERE, "footprints", "unoq_hat.pretty"),
                    os.path.join(PRJ, "footprints", "unoq_hat.pretty"))
    with open(os.path.join(PRJ, "fp-lib-table"), "w") as f:
        f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "unoq_hat") (type "KiCad") '
                '(uri "${KIPRJMOD}/footprints/unoq_hat.pretty") (options "") (descr "hat footprints"))\n)\n')
    shutil.copy(os.path.join(OUT, "unoq_hat.kicad_pro"), os.path.join(PRJ, "unoq_hat.kicad_pro"))
    # JLCPCB 4-layer limits as custom DRC rules, so the DRC below also checks the fab's capabilities
    shutil.copy(os.path.join(HERE, "tools", "jlc-4layer.kicad_dru"), os.path.join(PRJ, "unoq_hat.kicad_dru"))
    sch = os.path.join(PRJ, "unoq_hat.kicad_sch")
    pcb = os.path.join(PRJ, "unoq_hat.kicad_pcb")
    sch_fix(os.path.join(OUT, "unoq_hat.kicad_sch"), sch)
    stats = pcb_fix(os.path.join(OUT, "unoq_hat.kicad_pcb"), pcb, sch_fields(sch), no_connect_nets())
    erc = os.path.join(REL, "erc.json")
    drc = os.path.join(REL, "drc.json")
    kc("sch", "erc", "--format", "json", "--severity-all", "-o", erc, sch)
    kc("pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity", "--all-track-errors",
       "-o", drc, pcb)
    kc("sch", "export", "pdf", "-o", os.path.join(REL, "unoq_hat-schematic.pdf"), sch)
    checks = {"fixes": stats, **summarize(erc, drc), "fab": fab(pcb, sch)}
    render(pcb)
    z = os.path.join(REL, "unoq_hat-kicad.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(PRJ):
            for f in files:
                p = os.path.join(root, f)
                zf.write(p, os.path.relpath(p, REL))
        zf.write(os.path.join(REL, "unoq_hat-schematic.pdf"), "unoq_hat/unoq_hat-schematic.pdf")
    json.dump(checks, open(os.path.join(REL, "CHECKS.json"), "w"), indent=1)
    print(json.dumps({k: (v if k in ("fixes", "fab", "kicad") else {x: v[x] for x in ("errors", "warnings")})
                      for k, v in checks.items()}, indent=1))


if __name__ == "__main__":
    main()
