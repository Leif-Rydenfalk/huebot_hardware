#!/usr/bin/env python3
"""BAT54H copper/paste geometry from Nexperia 2024-10-08 drawing, figure 5.

Uses KiCad SOD123F body/model with 1.2 mm square copper lands and 1.1 mm
square paste apertures on 2.8 mm centres. Mask expansion 0.05 mm is a design
choice, not a manufacturer dimension. Courtyard widens for larger copper.
Signed: foreman/huey-live-01a111f7.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[5] / "ce-pcb"))
from cepcb import sexpr

NAME = "BAT54H_Nexperia_SOD123F"
TEMPLATE = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Diode_SMD.pretty/D_SOD-123F.kicad_mod")
OUTPUT = ROOT.parents[1] / "footprints/unoq_hat.pretty" / (NAME + ".kicad_mod")


def main():
    tree = sexpr.parse(TEMPLATE.read_text())
    tree[1] = NAME
    sexpr.child(tree, "descr")[1] = "Nexperia BAT54H Fig5: copper1.2mm paste1.1mm pitch2.8mm; mask+0.05mm design choice; https://assets.nexperia.com/documents/data-sheet/BAT54H.pdf"
    for prop in sexpr.children(tree, "property"):
        if prop[1] == "Value":
            prop[2] = "BAT54H"
    for pad in sexpr.children(tree, "pad"):
        pad[3] = sexpr.Sym("rect")
        pad[:] = [p for p in pad if sexpr.head(p) not in
                  ("roundrect_rratio", "solder_paste_margin", "solder_mask_margin")]
        sexpr.child(pad, "size")[1:] = [1.2, 1.2]
        pad.append([sexpr.Sym("solder_paste_margin"), -0.05])
        pad.append([sexpr.Sym("solder_mask_margin"), 0.05])
    for line in sexpr.children(tree, "fp_line"):
        if sexpr.value(line, "layer") == "F.CrtYd":
            for tag in ("start", "end"):
                point = sexpr.child(line, tag)
                if abs(float(point[1])) == 2.2:
                    point[1] = 2.25 if point[1] > 0 else -2.25
    OUTPUT.write_text(sexpr.dumps(tree) + "\n")
    print(OUTPUT)


if __name__ == "__main__":
    main()
