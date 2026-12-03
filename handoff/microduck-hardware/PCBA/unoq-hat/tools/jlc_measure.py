#!/usr/bin/env python3
"""jlc_measure.py - smallest features on the release board, for the JLC capability check.
Run with KiCad's python. Writes release/jlc-measure.json."""
import json, os, sys
import pcbnew
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b = pcbnew.LoadBoard(os.path.join(HERE, "release", "unoq_hat", "unoq_hat.kicad_pcb"))
mm = pcbnew.ToMM
tw, vd, vdia, ring, pth = [], [], [], [], []
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        d, D = t.GetDrillValue(), t.GetWidth(pcbnew.F_Cu)
        vd.append(mm(d)); vdia.append(mm(D)); ring.append(mm((D - d) / 2))
    else:
        tw.append(mm(t.GetWidth()))
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            ds = p.GetDrillSize(); sz = p.GetSize(pcbnew.F_Cu)
            pth.append((mm(min(ds.x, ds.y)), mm((min(sz.x, sz.y) - min(ds.x, ds.y)) / 2), fp.GetReference()))
bb = b.GetBoardEdgesBoundingBox()
r = {"layers": b.GetCopperLayerCount(), "size_mm": [round(mm(bb.GetWidth()), 2), round(mm(bb.GetHeight()), 2)],
     "thickness_mm": round(mm(b.GetDesignSettings().GetBoardThickness()), 2),
     "tracks": len(tw), "min_track_mm": round(min(tw), 3),
     "vias": len(vd), "min_via_drill_mm": round(min(vd), 3), "min_via_diameter_mm": round(min(vdia), 3),
     "min_via_ring_mm": round(min(ring), 3),
     "pth_pads": len(pth), "min_pth_drill_mm": round(min(x[0] for x in pth), 3) if pth else None,
     "min_pth_ring_mm": round(min(x[1] for x in pth), 3) if pth else None,
     "rules_min_clearance_mm": round(mm(b.GetDesignSettings().m_MinClearance), 3),
     "rules_min_hole_to_hole_mm": round(mm(b.GetDesignSettings().m_HoleToHoleMin), 3),
     "rules_copper_edge_clearance_mm": round(mm(b.GetDesignSettings().m_CopperEdgeClearance), 3)}
json.dump(r, open(os.path.join(HERE, "release", "jlc-measure.json"), "w"), indent=1)
print(json.dumps(r, indent=1))
