#!/usr/bin/env python3
"""place_check.py - courtyard overlaps, hole rooms and edge clearance, in
pure Python, before KiCad is started.

Rev B took five layout rounds partly because every placement question cost a
full build. This reads board.PARTS, puts each footprint's MEASURED courtyard
(tools/courtyards.json, read off the real library by bin/pcb) around its
position, and prints every pair that touches. Seconds, not minutes.

    python3 tools/place_check.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

# courtyard w x h at rotation 0, measured on this machine's KiCad 10.0.6
# libraries (see tools/courtyards.json for how it was read).
CRTYD = {
    "Connector_JST:JST_VH_B6P-VH_1x06_P3.96mm_Vertical": (24.79, 9.59),
    "robot_hat_revc:AMP_CT_292133-3_Vertical": (6.39, 8.39),
    "Package_SO:PowerPAK_SO-8_Single": (7.19, 5.59),
    "robot_hat_revc:FNR6045_6.0x6.0mm": (6.99, 6.79),
    "Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm": (4.29, 4.29),
    "Package_TO_SOT_SMD:SOT-583-8": (2.73, 2.69),
    "Connector_JST:JST_SH_BM06B-SRSS-TB_1x06-1MP_P1.00mm_Vertical":
        (9.89, 5.29),
    "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical": (6.99, 5.59),
    "Resistor_SMD:R_0402_1005Metric": (1.95, 1.03),
    "Capacitor_SMD:C_0402_1005Metric": (1.95, 1.03),
    "Capacitor_SMD:C_1206_3216Metric": (4.69, 2.39),
    "Capacitor_SMD:C_1210_3225Metric": (4.69, 3.29),
    "Capacitor_SMD:C_0805_2012Metric": (3.49, 2.05),
    "Package_TO_SOT_SMD:SOT-23-5": (4.19, 3.49),
    "Package_TO_SOT_SMD:SOT-23": (3.95, 3.49),
    "Fuse:Fuse_1812_4532Metric": (5.99, 3.99),
    "Sensor_Audio:InvenSense_ICS-43434-6_3.5x2.65mm": (3.25, 4.09),
    "Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm_NumberLabels":
        (4.69, 2.59),
    "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm": (3.39, 2.59),
    "MountingHole:MountingHole_2.7mm_M2.5": (5.99, 5.99),
    "TestPoint:TestPoint_Pad_D1.0mm": (2.09, 2.09),
    "Diode_SMD:D_SOD-323": (3.29, 1.99),
}
# J1's 40 through-hole pads cross every layer, so they are a room for parts on
# BOTH faces. 1.7 mm pads on 2.54 mm rows at y 25.23 and 27.77, x 8.37 to
# 56.63, plus 0.2 mm.
J1_ROOM = (7.42, 24.18, 57.58, 28.82)
EDGE = 0.5      # a courtyard this close to the outline is called out


def rect(x, y, fpid, rot):
    w, h = CRTYD[fpid]
    if rot % 180:
        w, h = h, w
    return (x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0)


def hit(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def main():
    import board
    rows, bad = [], 0
    for ref, fpid, val, at, rot, side, fitted, note in board.PARTS:
        if fpid not in CRTYD:
            print("no measured courtyard for %s (%s)" % (ref, fpid))
            bad += 1
            continue
        # a through-hole connector's pads cross every layer, so it is a
        # room for parts on BOTH faces
        if ref in ("J1", "J2", "J3", "J4", "J7"):
            side = "both"
        rows.append((ref, side, rect(at[0], at[1], fpid, rot)))
    for i, (r1, s1, a) in enumerate(rows):
        for r2, s2, b in rows[i + 1:]:
            if s1 != s2 and "both" not in (s1, s2):
                continue
            if hit(a, b):
                print("OVERLAP %-5s %-5s  %s  %s" % (r1, r2,
                                                     [round(v, 2) for v in a],
                                                     [round(v, 2) for v in b]))
                bad += 1
    for ref, side, a in rows:
        if hit(a, J1_ROOM):
            print("OVER J1 HEADER PADS: %s %s" % (ref,
                                                  [round(v, 2) for v in a]))
            bad += 1
        if a[0] < EDGE or a[1] < EDGE or a[2] > 65.0 - EDGE \
                or a[3] > 30.0 - EDGE:
            print("OFF BOARD/EDGE: %s %s" % (ref, [round(v, 2) for v in a]))
            bad += 1
    print("%d parts, %d problems" % (len(rows), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
