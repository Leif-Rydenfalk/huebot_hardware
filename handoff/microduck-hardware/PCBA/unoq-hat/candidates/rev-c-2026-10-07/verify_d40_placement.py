#!/usr/bin/env python3
"""Project candidate D40 onto the retained PCB using KiCad's placement kernel.

Run with ce-pcb/bin/pcb. Read-only; bounding-box screening is not final DRC.
Signed: foreman/huey-live-01a111f7.
"""
import hashlib
import json
from pathlib import Path
import sys

import pcbnew
from cepcb import Board, register_library

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import hat_parts as H

SOURCE = ROOT.parents[1] / "out/unoq_hat.kicad_pcb"
register_library("unoq_hat", str(ROOT.parents[1] / "footprints/unoq_hat.pretty"))
MM = 1000000


def box(item):
    return [item.GetX() / MM, item.GetY() / MM,
            (item.GetX() + item.GetWidth()) / MM,
            (item.GetY() + item.GetHeight()) / MM]


def land_geometry(fp):
    rows = []
    for pad in fp.Pads():
        size = pad.GetSize()
        paste = pad.GetSolderPasteMargin(pcbnew.B_Paste if fp.GetLayer() == pcbnew.B_Cu else pcbnew.F_Paste)
        rows.append({"pin": pad.GetNumber(), "copper_mm": [size.x/MM, size.y/MM],
                     "paste_mm": [(size.x+2*paste.x)/MM, (size.y+2*paste.y)/MM],
                     "center_mm": [pad.GetPosition().x/MM, pad.GetPosition().y/MM]})
    rows.sort(key=lambda row: row["pin"])
    dimensions_ok = (len(rows) == 2 and [r["pin"] for r in rows] == ["1", "2"]
                     and all(abs(v-1.2) < .001 for r in rows for v in r["copper_mm"])
                     and all(abs(v-1.1) < .001 for r in rows for v in r["paste_mm"])
                     and abs(abs(rows[1]["center_mm"][0]-rows[0]["center_mm"][0])-2.8) < .001)
    return {"dimensions_match_figure5": dimensions_ok, "pads": rows,
            "scope": "Copper size, paste size and horizontal pad centres only; mask is a design choice."}


def main():
    board = pcbnew.LoadBoard(str(SOURCE))
    wrapper = Board("d40_projection", H.W, H.H)
    wrapper._pcb = board
    part = next(p for p in H.PARTS if p[0] == "D40")
    ref, _, footprint, value, _, side, position, rotation, _, _ = part
    diode = wrapper.place(ref, footprint, at=position, rot=rotation, side=side, value=value)
    geometry = land_geometry(diode)
    assert geometry["dimensions_match_figure5"], "D40 dimensions differ from Nexperia figure5"
    control_board = Board("stock_footprint_control", H.W, H.H)
    control = control_board.place("D0", "Diode_SMD:D_SOD-123F")
    negative_control = land_geometry(control)
    assert not negative_control["dimensions_match_figure5"], "Stock-footprint negative control failed"
    diode.BuildCourtyardCaches()
    courtyard = diode.GetCourtyard(pcbnew.B_CrtYd).BBox()
    overlaps = []
    missing = []
    obstacles = []
    for fp in board.GetFootprints():
        if fp.GetReference() == ref or fp.GetLayer() != pcbnew.B_Cu:
            continue
        fp.BuildCourtyardCaches()
        shape = fp.GetCourtyard(pcbnew.B_CrtYd)
        if not shape.OutlineCount():
            missing.append(fp.GetReference())
        else:
            obstacles.append(box(shape.BBox()))
            if courtyard.Intersects(shape.BBox()):
                overlaps.append({"ref": fp.GetReference(), "bounds_mm": box(shape.BBox())})
    pads = []
    for pad in diode.Pads():
        bounds = pad.GetBoundingBox()
        expanded = pcbnew.BOX2I(pcbnew.VECTOR2I(bounds.GetX(), bounds.GetY()),
                               pcbnew.VECTOR2I(bounds.GetWidth(), bounds.GetHeight()))
        expanded.Inflate(int(0.2 * MM))
        copper = []
        for track in board.GetTracks():
            if track.IsOnLayer(pcbnew.B_Cu) and expanded.Intersects(track.GetBoundingBox()):
                copper.append({"net": track.GetNetname(), "type": type(track).__name__,
                               "bounds_mm": box(track.GetBoundingBox())})
        pads.append({"pin": pad.GetNumber(), "bounds_mm": box(bounds),
                     "copper_candidates_within_0_2mm_box": copper})
    def intersects(a, b):
        return a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]

    def moved(bounds, dx, dy, margin=0):
        return [bounds[0]+dx-margin, bounds[1]+dy-margin,
                bounds[2]+dx+margin, bounds[3]+dy+margin]

    tracks = [box(t.GetBoundingBox()) for t in board.GetTracks() if t.IsOnLayer(pcbnew.B_Cu)]
    alternatives = []
    for ix in range(-10, 11):
        for iy in range(-10, 11):
            dx, dy = ix / 2, iy / 2
            cb = moved(box(courtyard), dx, dy)
            if any(intersects(cb, obstacle) for obstacle in obstacles):
                continue
            if any(intersects(moved(p["bounds_mm"], dx, dy, .2), track)
                   for p in pads for track in tracks):
                continue
            alternatives.append({"position_design_mm": [position[0]+dx, position[1]-dy],
                                 "displacement_mm": (dx*dx+dy*dy)**.5})
    alternatives.sort(key=lambda item: item["displacement_mm"])
    report = {
        "scope": "D40 projection onto retained RevB PCB; courtyard and pad/copper bounding boxes only",
        "verdict": "CANNOT DETERMINE",
        "source_pcb": "../../out/unoq_hat.kicad_pcb",
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "candidate_source_sha256": hashlib.sha256((ROOT / "hat_parts.py").read_bytes()).hexdigest(),
        "footprint_sha256": hashlib.sha256((ROOT.parents[1] / "footprints/unoq_hat.pretty/BAT54H_Nexperia_SOD123F.kicad_mod").read_bytes()).hexdigest(),
        "land_geometry": geometry, "stock_footprint_negative_control": negative_control,
        "position_design_mm": position, "courtyard_kicad_mm": box(courtyard),
        "courtyard_overlap_candidates": overlaps, "missing_bottom_courtyards": missing,
        "pads": pads,
        "nearest_clear_screening_positions": alternatives[:5],
        "limits": "No board saved or routed. Copper hits are conservative candidates, not measured clearance violations. Zones need refill and final candidate requires complete DRC and enclosure clearance.",
        "author": "foreman/huey-live-01a111f7",
    }
    (ROOT / "out/d40-placement-check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
