"""Print every footprint's courtyard box in the hat frame (y up), sorted by x."""
import pcbnew, sys
b = pcbnew.LoadBoard(sys.argv[1]); H = 53.34
rows = []
for fp in b.GetFootprints():
    side = "B" if fp.IsFlipped() else "T"
    cy = fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False, False)
    x0, x1 = bb.GetX()/1e6, (bb.GetX()+bb.GetWidth())/1e6
    y1, y0 = H - bb.GetY()/1e6, H - (bb.GetY()+bb.GetHeight())/1e6
    rows.append((side, fp.GetReference(), round(x0,2), round(x1,2), round(y0,2), round(y1,2)))
for r in sorted(rows): print(*r)
