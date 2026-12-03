"""fit_boards.py - read the hat (out/unoq_hat.kicad_pcb), the huey-open copy and
Arduino's UNO Media Carrier (ref/mediacarrier.kicad_pcb) in one frame: board
lower-left corner, y up, top view. For each: outline bbox, holes, and the two
2x30 board-to-board connectors (pad-field bbox, pin 1, body bbox, side).
Writes out/fit/boards.json. Run with KiCad's python."""
import json, os, sys
import pcbnew
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM = 1e6
SRC = {"hat": os.path.join(HERE, "out", "unoq_hat.kicad_pcb"),
       "huey_open": os.path.expanduser("~/dev/huey-open/electronics/hat/kicad/unoq_hat.kicad_pcb"),
       "carrier": os.path.join(HERE, "ref", "mediacarrier.kicad_pcb")}

def read(path):
    b = pcbnew.LoadBoard(path)
    eb = b.GetBoardEdgesBoundingBox()
    x0, y1 = eb.GetLeft() / MM, eb.GetBottom() / MM
    T = lambda p: (round(p.x / MM - x0, 3), round(y1 - p.y / MM, 3))
    r = {"outline_mm": [round(eb.GetWidth() / MM, 3), round(eb.GetHeight() / MM, 3)], "holes": [], "b2b": {}}
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        pads = list(fp.Pads())
        for p in pads:
            if p.GetDrillSize().x > 2.5 * MM:
                x, y = T(p.GetPosition())
                r["holes"].append({"ref": ref, "x": x, "y": y, "d": round(p.GetDrillSize().x / MM, 3)})
        nums = [p.GetNumber() for p in pads]
        if len([n for n in nums if n.isdigit()]) >= 60 and "60" in nums:
            xs = [T(p.GetPosition())[0] for p in pads if p.GetNumber().isdigit()]
            ys = [T(p.GetPosition())[1] for p in pads if p.GetNumber().isdigit()]
            p1 = [T(p.GetPosition()) for p in pads if p.GetNumber() == "1"][0]
            p60 = [T(p.GetPosition()) for p in pads if p.GetNumber() == "60"][0]
            cy = fp.GetCourtyard(pcbnew.F_CrtYd if not fp.IsFlipped() else pcbnew.B_CrtYd).BBox()
            r["b2b"][ref] = {"value": fp.GetValue(), "fpid": str(fp.GetFPID().GetLibItemName()),
                             "side": "bottom" if fp.IsFlipped() else "top",
                             "pads_x": [min(xs), max(xs)], "pads_y": [min(ys), max(ys)],
                             "center": [round((min(xs) + max(xs)) / 2, 3), round((min(ys) + max(ys)) / 2, 3)],
                             "pin1": p1, "pin60": p60,
                             "courtyard_x": [round(cy.GetLeft() / MM - x0, 3), round(cy.GetRight() / MM - x0, 3)],
                             "courtyard_y": [round(y1 - cy.GetBottom() / MM, 3), round(y1 - cy.GetTop() / MM, 3)]}
    r["holes"].sort(key=lambda h: (h["x"], h["y"]))
    return r

out = {k: read(v) for k, v in SRC.items() if os.path.exists(v)}
json.dump(out, open(os.path.join(HERE, "out", "fit", "boards.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
