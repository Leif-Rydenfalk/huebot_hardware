"""fit_unoq_step.py - measure Arduino's UNO Q STEP (ABX00162): board outline,
through holes, and the two female board-to-board housings on its bottom.
Frame: UNO Q seen from the top, origin at the board's lower-left corner, y up,
the same frame as the hat's OUTLINE in board.py. Writes out/fit/unoq_step.json.

    freecadcmd tools/fit_unoq_step.py
"""
import json, os
import FreeCAD as App
import Part

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UNO = os.path.join(HERE, "ref", "ABX00162-step", "UNO Q simplified.stp")
sh = Part.read(UNO)
board = None
for s in sh.Solids:
    b = s.BoundBox
    if abs(b.XLength - 68.58) < 0.3 and abs(b.YLength - 53.34) < 0.3 and b.ZLength < 2:
        if board is None or s.Volume > board.Volume:
            board = s
bb = board.BoundBox
X0, Y0, Zb, Zt = bb.XMin, bb.YMin, bb.ZMin, bb.ZMax
holes = []
for f in board.Faces:
    if f.Surface.TypeId == "Part::GeomCylinder" and abs(f.BoundBox.ZLength - (Zt - Zb)) < 0.05:
        c = f.Surface.Center
        holes.append({"x": round(c.x - X0, 3), "y": round(c.y - Y0, 3), "d": round(2 * f.Surface.Radius, 3)})
uniq = []
for h in holes:
    if not any(abs(h["x"] - u["x"]) < 0.01 and abs(h["y"] - u["y"]) < 0.01 for u in uniq):
        uniq.append(h)
below = []
for s in sh.Solids:
    b = s.BoundBox
    if b.ZMax <= Zb + 0.05 and b.ZLength > 0.3:
        below.append({"x": [round(b.XMin - X0, 3), round(b.XMax - X0, 3)],
                      "y": [round(b.YMin - Y0, 3), round(b.YMax - Y0, 3)],
                      "z_below": round(Zb - b.ZMin, 3), "vol": round(s.Volume, 1)})
below.sort(key=lambda r: -r["vol"])
out = {"source": "ref/ABX00162-step/UNO Q simplified.stp",
       "board_mm": [round(bb.XLength, 3), round(bb.YLength, 3), round(bb.ZLength, 3)],
       "holes": sorted(uniq, key=lambda h: (h["x"], h["y"])), "bottom_solids": below[:12],
       "solids_total": len(sh.Solids)}
json.dump(out, open(os.path.join(HERE, "out", "fit", "unoq_step.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
