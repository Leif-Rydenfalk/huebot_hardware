"""stack.py - the hat under the Arduino UNO Q, as one STEP and three pictures.

    ~/dev/ce-workshop/ce-cad/bin/cad electronics/unoq-hat/tools/stack.py

Reads out/unoq_hat.step (kicad-cli export) and Arduino's
ref/ABX00162-step/UNO Q simplified.stp, measures both, and places the UNO Q
on the hat the way the Media Carrier takes it. Every offset below is MEASURED
from a STEP, none is typed:

  * UNO Q STEP: board solid 68.58 x 53.34 x 1.0 mm; the two JMEDIA/JMISC
    female housings hang 5.0 mm below the board (z 10.93..15.93 under a
    board at 15.93..16.93), at x 10.18..13.19 and 57.05..60.05 from its edge.
  * Media Carrier STEP (ASX00083): its male connector bodies stand 2.02 mm
    above the carrier top (z 0.00..2.02), pins to 5.97.
  => UNO Q board bottom = hat top + 2.02 + 5.0 = hat top + 7.02 mm.

Writes out/stack/unoq_hat_on_unoq.step and out/render/stack-*.png, plus
out/stack/stack.json with the measured numbers.

rev B also writes the HEAD KEEP-OUT ENVELOPE the head designer builds around:
out/stack/unoq_hat_envelope.stl (the stack as one mesh) and
out/stack/envelope.json (the stack's bbox, and for every connector on the hat
the point its cable leaves from and the direction it leaves in, derived from
the placed footprint and never typed).
"""
import json
import os

import FreeCAD as App
import Part

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
HAT = os.path.join(OUT, "unoq_hat.step")
UNO = os.path.join(HERE, "ref", "ABX00162-step", "UNO Q simplified.stp")
MALE_BODY = 2.02          # ASX00083 STEP, carrier male body height above board
FEMALE = 5.0              # UNO Q STEP, female housing height below board


def board_solid(shape, w=68.58, h=53.34):
    """The solid whose XY extent is the UNO outline: the PCB itself."""
    best = None
    for s in shape.Solids:
        b = s.BoundBox
        if abs(b.XLength - w) < 0.3 and abs(b.YLength - h) < 0.3:
            if best is None or s.Volume > best.Volume:
                best = s
    if best is None:
        raise SystemExit("no %.2f x %.2f board solid in the STEP" % (w, h))
    return best.BoundBox


def led_matrix(hb, hat_bb, ub, dz):
    """Where Huey's face is, in the stack's frame.

    Leif, 2026-10-04 23:48: the UNO Q's own 8 x 13 LED matrix is Huey's face,
    so it has to stay visible with the hat fitted. The matrix rectangle comes
    from tools/measure_led_matrix.py, which reads it off Arduino's own top-view
    drawing (ABX00162 datasheet p35 at 1200 dpi) and checks itself against the
    dimensioned hole H2; it is NOT typed here. Its frame is the UNO board with
    the origin at the bottom-left and y up, and the UNO board is placed in this
    stack with its XMin and YMin on the hat board's, so the two frames differ
    by that corner alone.

    The verdict this returns is the answer to "does the hat cover the face".
    It is a comparison of two measured numbers, never an opinion: the hat is
    covered if any hat solid rises above the UNO Q board's bottom face inside
    the matrix rectangle.
    """
    path = os.path.join(OUT, "led-matrix", "led-matrix.json")
    if not os.path.exists(path):
        return {"verdict": "CANNOT DETERMINE",
                "why": "out/led-matrix/led-matrix.json is missing. Run "
                       "python3 tools/measure_led_matrix.py first."}
    m = json.load(open(path))
    if m.get("verdict") != "PASS":
        return {"verdict": "CANNOT DETERMINE",
                "why": "measure_led_matrix.py did not read the drawing "
                       "cleanly: %s" % m.get("verdict")}
    x0, y0, x1, y1 = m["led_outline_extent_mm"]
    uno_bottom = ub.ZMin + dz
    uno_top = ub.ZMax + dz
    hat_max = hat_bb.ZMax          # the tallest thing on the hat, not its board
    return {
        "what": "the UNO Q's own 8 x 13 LED matrix, which is Huey's face",
        "source": m["source"],
        "stack_rect_mm": {"x": [hb.XMin + x0, hb.XMin + x1],
                          "y": [hb.YMin + y0, hb.YMin + y1]},
        "size_mm": [round(x1 - x0, 2), round(y1 - y0, 2)],
        "faces": "+Z, away from the hat",
        "led_top_z_mm": round(uno_top + 0.75, 2),
        "uno_board_z_mm": [round(uno_bottom, 2), round(uno_top, 2)],
        "hat_highest_z_mm": round(hat_max, 2),
        "verdict": "PASS" if hat_max <= uno_bottom else "FAIL",
        "why": ("The hat is BELOW the UNO Q, not beside it. The UNO Q's "
               "JMEDIA/JMISC housings are female and hang 5.0 mm under its "
               "board, so the hat plugs in from underneath; the matrix is on "
               "the UNO Q's top face, the far side. Nothing of the hat reaches "
               "above z %.2f and the UNO Q's board bottom is at z %.2f, so no "
               "hat solid is above the UNO Q anywhere, let alone over the "
               "matrix. No cutout is needed and none is drawn. What the head "
               "needs is a window over the rectangle above, in the HEAD, and "
               "clearance to z %.2f for the LEDs themselves."
               % (hat_max, uno_bottom, round(uno_top + 0.75, 2))
               if hat_max <= uno_bottom else
               "A hat solid reaches z %.2f and the UNO Q's board bottom is at "
               "z %.2f, so something on the hat is above the UNO Q. Check "
               "whether it is inside the matrix rectangle before cutting "
               "anything." % (hat_max, uno_bottom)),
    }


def main():
    hat = Part.Shape()
    hat.read(HAT)
    uno = Part.Shape()
    uno.read(UNO)
    hb = board_solid(hat)
    ub = board_solid(uno)
    gap = MALE_BODY + FEMALE
    dx, dy = hb.XMin - ub.XMin, hb.YMin - ub.YMin
    dz = (hb.ZMax + gap) - ub.ZMin
    uno.translate(App.Vector(dx, dy, dz))
    both = Part.makeCompound([hat, uno])
    os.makedirs(os.path.join(OUT, "stack"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "render"), exist_ok=True)
    step = os.path.join(OUT, "stack", "unoq_hat_on_unoq.step")
    both.exportStep(step)
    bb = both.BoundBox
    meas = {
        "hat_board": [hb.XMin, hb.YMin, hb.ZMin, hb.XMax, hb.YMax, hb.ZMax],
        "unoq_board_before": [ub.XMin, ub.YMin, ub.ZMin, ub.XMax, ub.YMax, ub.ZMax],
        "translate_unoq": [dx, dy, dz],
        "gap_hat_top_to_unoq_bottom_mm": gap,
        "stack_bbox_mm": [bb.XLength, bb.YLength, bb.ZLength],
        "stack_z_mm": [bb.ZMin, bb.ZMax],
        "hat_parts_below_board_mm": hb.ZMin - hat.BoundBox.ZMin,
    }
    with open(os.path.join(OUT, "stack", "stack.json"), "w") as f:
        json.dump(meas, f, indent=1)
    print(json.dumps(meas, indent=1))
    # --- head keep-out envelope -------------------------------------------
    # Every cable exit is derived from where the connector footprint actually
    # landed in hat_parts.py, in the stack's own frame, so a part that moves
    # moves its exit. The hat's parts face AWAY from the UNO Q (-Z here).
    import sys as _sys
    _sys.path.insert(0, HERE)
    import hat_parts as HP
    hat_top_z = hb.ZMax
    exits = {}
    for ref, sym, fp, val, lcsc, side, at, rot, fitted, note in HP.PARTS:
        if not ref.startswith("J") or ref in ("J1", "J2"):
            continue
        x, y = at
        exits[ref] = {
            "what": val,
            "hat_xy_mm": [x, y],
            "stack_xy_mm": [hb.XMin + x, hb.YMin + y],
            "side": side,
            "z_mm": hat_top_z if side == "top" else hb.ZMin,
            "cable_leaves": "+Z toward the UNO Q" if side == "top"
                            else "-Z away from the UNO Q",
            "note": note,
        }
    # The raw compound bbox is NOT the envelope to build a head around. The
    # UNO Q STEP carries one solid that lies on the board's top face and hangs
    # 30.52 mm past its left edge (measured 2026-10-04: x -495.63..-427.74,
    # 67.89 x 8.94 x 3.00 mm, STEP label COMPOUND124, no name in the file).
    # Reporting a 99.10 mm envelope because of it would make the head 30 mm too
    # wide, and silently dropping it would lose a part that still has to go
    # somewhere. So the rigid envelope is every solid inside the board outline,
    # and everything outside it is listed separately with its own measurement.
    TOL = 0.5
    rigid, over, keep = None, [], []
    for sol in both.Solids:
        sb = sol.BoundBox
        inside = (sb.XMin >= hb.XMin - TOL and sb.XMax <= hb.XMax + TOL and
                  sb.YMin >= hb.YMin - TOL and sb.YMax <= hb.YMax + TOL)
        if inside:
            keep.append(sol)
            if rigid is None:
                rigid = App.BoundBox(sb)
            else:
                rigid.add(sb)
        else:
            over.append(sb)
    overhangs = [{
        "bbox_mm": {"x": [b.XMin, b.XMax], "y": [b.YMin, b.YMax],
                    "z": [b.ZMin, b.ZMax]},
        "size_mm": [round(b.XLength, 2), round(b.YLength, 2),
                    round(b.ZLength, 2)],
        "past_board_edge_mm": {
            "x_min": round(max(0.0, hb.XMin - b.XMin), 2),
            "x_max": round(max(0.0, b.XMax - hb.XMax), 2),
            "y_min": round(max(0.0, hb.YMin - b.YMin), 2),
            "y_max": round(max(0.0, b.YMax - hb.YMax), 2)},
        "what": "CANNOT DETERMINE. The STEP gives it no name. It sits flat on "
                "the UNO Q's top face and is the size and shape of an adhesive "
                "FPC antenna, which would be relocatable; nothing in the file "
                "says so. Treat it as a volume the head must find room for, "
                "not as a fixed part of the stack.",
    } for b in over]
    env = {
        "frame": "mm, the STEP's own frame; the hat board sits at z "
                 "%.2f..%.2f and the UNO Q board at z %.2f..%.2f"
                 % (hb.ZMin, hb.ZMax, ub.ZMin + dz, ub.ZMax + dz),
        "envelope_bbox_mm": {"x": [rigid.XMin, rigid.XMax],
                             "y": [rigid.YMin, rigid.YMax],
                             "z": [rigid.ZMin, rigid.ZMax]},
        "envelope_size_mm": [round(rigid.XLength, 2), round(rigid.YLength, 2),
                             round(rigid.ZLength, 2)],
        "envelope_is": "every solid of the stack that stays within the board "
                       "outline. THIS is the box the head is built around.",
        "overhanging_solids": overhangs,
        "stack_bbox_mm": {"x": [bb.XMin, bb.XMax], "y": [bb.YMin, bb.YMax],
                          "z": [bb.ZMin, bb.ZMax]},
        "stack_size_mm": [bb.XLength, bb.YLength, bb.ZLength],
        "stack_bbox_is": "the raw compound, overhanging solids included. Do "
                         "not size the head from this.",
        "hat_board_outline_mm": [68.58, 53.34],
        "led_matrix": led_matrix(hb, hat.BoundBox, ub, dz),
        "cable_exits": exits,
        "mounting_holes_M3_hat_xy_mm": {
            r: list(a) for r, _s, _f, _v, _l, _sd, a, _rt, _ft, _n in HP.PARTS
            if r.startswith("H")},
        "not_included": {
            "camera_module": "CANNOT DETERMINE. docs/BOM.md B6 says the "
                             "IMX219 board is 'Pi Camera v2 sensor class; "
                             "exact board CANNOT DETERMINE', so no volume is "
                             "reserved for it here. Measure the board that is "
                             "actually bought before closing the head.",
            "camera_ffc": "J3 is the 22-pin 0.5 mm FFC. The cable leaves the "
                          "hat on the -Z side and has to reach the camera; "
                          "its length is set by the head, not by this board.",
        },
    }
    with open(os.path.join(OUT, "stack", "envelope.json"), "w") as f:
        json.dump(env, f, indent=1)
    stl = os.path.join(OUT, "stack", "unoq_hat_envelope.stl")
    # The mesh is the solids INSIDE the board outline, the same set the
    # envelope bbox is measured from, so the two cannot disagree.
    Part.makeCompound(keep).exportStl(stl)
    print("envelope:", stl, "and envelope.json")
    print("  envelope %.2f x %.2f x %.2f mm, %d cable exits, %d solid(s) "
          "overhanging and listed separately"
          % (rigid.XLength, rigid.YLength, rigid.ZLength, len(exits), len(over)))

    from cecad.render import render
    for view in ("iso", "front", "iso2"):
        render([(hat, "green"), (uno, "blue")],
               os.path.join(OUT, "render", "stack-%s.png" % view), view=view,
               title="UNO Q head hat (green) under the Arduino UNO Q (blue), %s" % view)


main()
