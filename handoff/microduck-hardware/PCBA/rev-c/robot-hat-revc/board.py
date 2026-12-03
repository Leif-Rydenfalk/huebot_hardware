#!/usr/bin/env python3
"""rev-c/robot-hat-revc/board.py - the Microduck head board, rev C.

65 x 30 mm, FOUR layers, on the Radxa Zero 3W 40-pin header, for 15 Feetech
HD-1910-C001 bus servos. Drawn 2026-09-25 from the rev C spec in
`electronics/rev-c/STATUS.md` and `electronics/rev-c/DATASHEET.md`, which are
other sessions' files and were read, never changed.

    ce-pcb/bin/pcb electronics/rev-c/robot-hat-revc/board.py
    ce-pcb/bin/pcb electronics/rev-c/robot-hat-revc/board.py --no-fab

WHAT REV C CHANGES, AND WHICH VERDICT ROW IT CLOSES
  row 8  head feed connector. Rev C drew TE 292133-6: 4 A a contact against
         6.39 A a contact at stall, 160 %. J2 is now JST B6P-VH (LCSC
         C160314), 10 A a contact with #16 wire and 7 A shrouded with #18
         (JST's own series page); the neck's four power conductors go from
         22 AWG to 18 AWG with it. 6.39 A of 7 A = 91 % at stall, 45 % at
         rated load. The PINOUT is unchanged, so the neck contract holds:
         1 VBAT, 2 VBAT, 3 GND, 4 GND, 5 DATA, 6 spare.
  row 9  head 5 V converter. The Pololu D30V30F5's input range starts at
         5.0 V and the bus reaches 4.42 V (ten servos stalled, 0.25 ohm pack)
         and 3.68 V (fifteen stalled). U1 is a TPS62933DRLR (LCSC C3200405):
         3.8 V to 30 V in, 3 A out, SOT-583. It holds through every walking
         and ten-servo case; the all-fifteen-stalled corner at 3.68 V is
         below its floor and is a reboot case, which STATUS.md section 5.1
         already accepts. 3 A covers the Radxa's unmeasured draw with margin,
         which a 2 A part does not.
  row 11 reverse polarity AND the head switch. Q2 and Q3 are two AON6407
         (LCSC C13899) common-source back to back in the whole head feed:
         R20 holds the gates at GND so both conduct, C20 ramps them in 10 ms,
         and bridging JP2 pulls the gates to the source and opens the feed.
         12 mOhm in series: 0.47 W at 6.28 A rated, 1.96 W at 12.78 A stall.
  row 15 bus direction. JP1 ships bridged 1-2 = TXEN_AUTO, which is Feetech's
         own auto-direction circuit from the HD-1910 spec p.7/7 (Q1 MMBT3906,
         R4 10k, R5 20k) with R7 = 1 k FITTED - rev B marked that pull-up DNF
         and shipped a bus that could not talk. R6 is 33 R, not 0 R.

  Deleted with the codec: TLV320AIC3104, the 12 MHz oscillator, the 1.8 V LDO,
  FB1, the electret bias network. Deleted with the head IMU: BMI088 and its
  straps; the policy's IMU is on the trunk board. MAX98357A + ICS-43434 replace
  them on the same four I2S3 pins.

THE FOUR LAYERS, and why the rev B contortions are gone
  F.Cu   parts and short signal runs
  In1.Cu one solid GND plane - the return path under every signal
  In2.Cu two power planes: VBAT_SW south (y 0.8 to 16.5) and V5 north
         (y 18.5 to 29.2), 2.0 mm apart
  B.Cu   the rest of the signals, GND pour in what is left
  Rev B spent 77 signal vias and five layout rounds finding a way across its
  own 5 V run on two layers. On four there is no such run: the power is in
  the planes and the signals never cross it.
"""
import importlib.util
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REVC = os.path.dirname(HERE)
ELEC = os.path.dirname(REVC)
REPO = os.path.dirname(ELEC)
WS = os.path.dirname(os.path.dirname(REPO))
CEPCB = os.path.join(WS, "ce-pcb")
OUT = os.path.join(HERE, "out")
FAB = os.path.join(OUT, "fab")
NAME = "microduck_head_board_revc"
sys.path.insert(0, CEPCB)

from cepcb import Board, register_library                    # noqa: E402
from cepcb.routeplan import RoutePlan, Class, ipc2221_amps   # noqa: E402
from cepcb import meter                                       # noqa: E402
from cepcb.silk import place_refs, fab_refs                   # noqa: E402

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
register_library("robot_hat_revc",
                 os.path.join(HERE, "footprints", "robot_hat_revc.pretty"))

# ---------------------------------------------------------------------------
# mechanics: the same outline, holes and header position as rev A and rev B,
# because the head shell and the Radxa have not moved (rev-c/DATASHEET.md 9).
# ---------------------------------------------------------------------------
W, H = 65.0, 30.0
CORNER = 3.5
PIN1 = (8.37, 25.23)          # J1 pin 1; pin 2 at +y 2.54, pin 40 (56.63, 27.77)
HOLES = [("H1", 3.5, 3.5), ("H2", 61.5, 3.5),
         ("H3", 3.5, 26.5), ("H4", 61.5, 26.5)]


def outline():
    pts = []
    for cx, cy, a0 in ((W - CORNER, CORNER, -90), (W - CORNER, H - CORNER, 0),
                       (CORNER, H - CORNER, 90), (CORNER, CORNER, 180)):
        for k in range(10):
            a = math.radians(a0 + 90.0 * k / 9)
            pts.append((round(cx + CORNER * math.cos(a), 4),
                        round(cy + CORNER * math.sin(a), 4)))
    return pts


R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
C1210 = "Capacitor_SMD:C_1210_3225Metric"
AMP3 = "robot_hat_revc:AMP_CT_292133-3_Vertical"

# ---------------------------------------------------------------------------
# parts: ref, footprint, value, (x, y) origin, rot, side, fitted, note
# Connector and module positions are mechanical facts read off the head's room
# grid (robot-hat-revb/notes/head_clearance_check.py, reproduced in ROOMS
# there); everything else is placed by hand in this file and judged by DRC.
# ---------------------------------------------------------------------------
PARTS = [
    ("H1", "MountingHole:MountingHole_2.7mm_M2.5", "M2.5", (3.5, 3.5), 0,
     "top", True, ""),
    ("H2", "MountingHole:MountingHole_2.7mm_M2.5", "M2.5", (61.5, 3.5), 0,
     "top", True, ""),
    ("H3", "MountingHole:MountingHole_2.7mm_M2.5", "M2.5", (3.5, 26.5), 0,
     "top", True, ""),
    ("H4", "MountingHole:MountingHole_2.7mm_M2.5", "M2.5", (61.5, 26.5), 0,
     "top", True, ""),

    # --- south edge: the neck feed and the head servo branches -------------
    ("J3", AMP3, "TE 292133-3 head branch A (id30-32)", (9.90, 4.75), 0,
     "top", True, "2.70 A of a 4 A contact = 68 %"),
    ("J4", AMP3, "TE 292133-3 head branch B (id33-34)", (16.50, 4.75), 0,
     "top", True, "1.80 A of a 4 A contact = 45 %"),
    ("J7", AMP3, "TE 292133-3 bench bus tap", (23.10, 4.75), 0,
     "top", True, "bring-up only, never in the robot"),
    ("J2", "Connector_JST:JST_VH_B6P-VH_1x06_P3.96mm_Vertical",
     "JST B6P-VH neck feed 6P 3.96 mm", (39.30, 5.35), 0, "top", True,
     "row 8. 24.79 x 9.59 mm courtyard, 9.4 mm tall, in the 12 mm room at "
     "x 22-50 y 0-16 (rev B head clearance grid)"),

    # --- reverse polarity and the head switch (row 11) ---------------------
    ("Q2", "Package_SO:PowerPAK_SO-8_Single", "AON6407 P-ch, input side",
     (31.00, 13.60), 180, "top", True,
     "S 1-3, G 4, D 5 (AOS AON6407 datasheet p.1). Rotated so its source "
     "leads face Q3's"),
    ("Q3", "Package_SO:PowerPAK_SO-8_Single", "AON6407 P-ch, load side",
     (39.50, 13.60), 0, "top", True, "sources common with Q2, 3.5 mm apart"),
    ("JP2", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
     "head power OFF when bridged", (46.50, 11.50), 0, "top", True,
     "gate to source opens the feed"),
    ("R20", R0402, "100k gate pull-down", (49.40, 11.40), 0, "top", True,
     "gates to GND = both FETs on"),
    ("C20", C0402, "100nF gate soft-start", (49.40, 12.70), 0, "top", True,
     "100k x 100nF = 10 ms ramp, STATUS.md 5.3"),

    # --- the 5 V converter (row 9) -----------------------------------------
    ("F1", "Fuse:Fuse_1812_4532Metric", "SMD1812P300TF/16 PTC 3 A",
     (49.00, 15.50), 0, "top", True,
     "converter feed only; the legitimate maximum here is 2.02 A, so a PTC "
     "cannot nuisance-trip"),
    ("U1", "Package_TO_SOT_SMD:SOT-583-8", "TPS62933DRLR 3.8-30V 3A",
     (54.20, 13.00), 0, "top", True, "row 9"),
    ("L1", "robot_hat_revc:FNR6045_6.0x6.0mm", "FNR6045S6R8MT 6.8uH 4.3A",
     (61.00, 13.00), 0, "top", True,
     "0.48 A ripple at 500 kHz, 3.24 A peak against 4.3 A saturation"),
    ("C1", C1206, "10uF 25V Cin", (54.50, 7.60), 0, "top", True, ""),
    ("C2", C1206, "10uF 25V Cin", (54.50, 4.80), 0, "top", True, ""),
    ("C3", C0402, "100nF Cin", (55.00, 10.00), 0, "top", True, ""),
    ("C4", C1210, "22uF 25V Cout", (55.00, 18.50), 0, "top", True, ""),
    ("C6", C0402, "100nF bootstrap", (56.40, 12.41), 270, "top", True,
     "BST to SW, datasheet table 7-1"),
    ("C7", C0402, "10nF soft-start", (56.60, 14.60), 90, "top", True, ""),
    ("R27", R0402, "523k FB top", (60.00, 18.50), 0, "top", True,
     "0.8 V x (1 + 523/100) = 4.984 V"),
    ("R28", R0402, "100k FB bottom", (62.50, 18.50), 0, "top", True, ""),
    ("C5", C1206, "10uF 25V bulk at the feed", (50.00, 20.00), 0, "top",
     True, "hot-plug and ripple only; STATUS.md 5.2 shows bulk cannot hold "
           "the rail through a stall"),
    ("TP1", "TestPoint:TestPoint_Pad_D1.0mm", "V5", (60.00, 22.30), 0, "top",
     True, ""),
    ("TP2", "TestPoint:TestPoint_Pad_D1.0mm", "VBAT_SW", (26.00, 11.50), 0,
     "top", True, ""),

    # --- the servo bus -----------------------------------------------------
    ("U2", "Package_TO_SOT_SMD:SOT-23-5", "SN74LVC1G126DBVR TX driver",
     (10.00, 19.30), 0, "top", True, ""),
    ("U3", "Package_TO_SOT_SMD:SOT-23-5", "SN74LVC1G125DBVR RX buffer",
     (15.00, 19.30), 0, "top", True, ""),
    ("Q1", "Package_TO_SOT_SMD:SOT-23", "MMBT3906 auto-direction",
     (20.00, 19.30), 0, "top", True, "B 1, E 2, C 3"),
    ("JP1", "Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm_"
     "NumberLabels", "bridged 1-2 = AUTO", (25.00, 19.30), 0, "top", True,
     "pad 1 TXEN_AUTO, pad 2 TXEN, pad 3 TXEN_GPIO. Rev B shipped bridged to "
     "the GPIO and no software ever drove that GPIO"),
    ("C12", C0402, "100nF U2", (10.00, 22.50), 0, "top", True, ""),
    ("R5", R0402, "20k TXEN_AUTO pull-down", (12.50, 22.50), 0, "top", True,
     ""),
    ("C13", C0402, "100nF U3", (15.00, 22.50), 0, "top", True, ""),
    ("R1", R0402, "10k bus pull-up", (17.50, 22.50), 0, "top", True, ""),
    ("R7", R0402, "1k auto-mode pull-up", (20.00, 22.50), 0, "top", True,
     "row 15: FITTED in rev C. Rev B left this pad DNF and Feetech's "
     "auto-direction circuit cannot work without it"),
    ("R2", R0402, "10k TXEN pull-down", (22.50, 22.50), 0, "top", True,
     "holds the driver off through reset, so the U-Boot console on UART2 "
     "cannot reach the bus (STATUS.md 3)"),
    ("R3", R0402, "10k RX pull-up", (25.00, 22.50), 0, "top", True, ""),
    ("R4", R0402, "10k Q1 base", (27.50, 21.40), 0, "top", True, ""),
    ("R6", R0402, "33R bus series", (29.00, 19.30), 0, "top", True, "row 15"),
    ("D1", "Diode_SMD:D_SOD-323", "BZT52C5V1S 5V1 clamp", (31.00, 17.60), 0,
     "top", True, "pad 1 cathode on the bus, pad 2 anode to GND"),
    ("TP3", "TestPoint:TestPoint_Pad_D1.0mm", "dxl/DATA", (25.00, 16.00), 0,
     "top", True, ""),

    # --- ToF and the 3.3 V bulk -------------------------------------------
    ("J5", "Connector_JST:JST_SH_BM06B-SRSS-TB_1x06-1MP_P1.00mm_Vertical",
     "JST BM06B-SRSS-TB ToF 6P", (6.50, 14.00), 0, "top", True,
     "GND, 3V3, SDA, SCL, INT, LPn"),
    ("C10", C0805, "10uF 3V3 bulk", (14.50, 14.00), 0, "top", True, ""),
    ("C11", C0402, "100nF 3V3", (18.00, 14.00), 0, "top", True, ""),

    # --- audio -------------------------------------------------------------
    ("U4", "Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm",
     "MAX98357AETE+T", (35.00, 20.50), 0, "top", True, "EP is pad 17, GND"),
    ("C14", C0402, "100nF U4 VDD", (31.50, 20.00), 90, "top", True, ""),
    ("C15", C0805, "10uF U4 VDD", (30.50, 22.40), 0, "top", True, ""),
    ("R22", R0402, "620k SD_MODE mono mix", (36.00, 17.20), 0, "top", True,
     "3.3 V through 620k on the part's internal 100k pull-down is 0.46 V, "
     "between B0 0.16 V and B1 0.77 V = (left/2 + right/2), MAX98357A "
     "datasheet tables 5 and 6"),
    ("J6", "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical",
     "JST B2B-PH-K speaker 8 ohm", (41.50, 20.00), 0, "top", True, ""),
    ("U5", "Sensor_Audio:InvenSense_ICS-43434-6_3.5x2.65mm", "ICS-43434 mic",
     (20.00, 11.50), 0, "bottom", True,
     "BOTTOM side on purpose: the port is under the part, so the 0.5 mm NPTH "
     "in its own footprint opens upward into the head cavity where the shell "
     "grille goes. Mounted on top it would hear the 8.5 mm gap over the "
     "Radxa instead"),
    ("C16", C0402, "100nF mic VDD", (23.50, 11.50), 0, "bottom", True, ""),
    ("R23", R0402, "100k SD pull-down", (23.50, 13.50), 0, "bottom", True,
     "the datasheet asks for it: the mic tristates SD when it is not driving "
     "its half of the frame"),
]

# ---------------------------------------------------------------------------
# connectivity: net -> pins. This table IS the schematic of this board.
# Header pin numbers are the rev C allocation in
# ../../SIGNALS-PIN-BUDGET-REV-C.md section 3.1, unchanged.
# ---------------------------------------------------------------------------
NETS = {
    # U1.1 (RT), U1.2 (EN) and U4.2 (GAIN_SLOT) are DELIBERATELY on no net. The TPS62933's own
    # table 7-1 says RT floating is 500 kHz and EN floating enables the
    # converter, so floating is the configuration, not an omission. Rev C
    # carried DNF pads for both; a pad with no net is copper nobody can
    # explain six months on, and both of them were in the way of U1's ground
    # escape. GAIN_SLOT floating is the MAX98357A's 9 dB setting (datasheet
    # table 8); 12 dB is a 0 ohm link to ground at rework time and does not
    # need a footprint standing empty on every board.
    "GND": ["J1.6", "J1.9", "J1.14", "J1.20", "J1.25", "J1.30", "J1.34",
            "J1.39", "J2.3", "J2.4", "J3.3", "J4.3", "J7.3", "J5.1", "J5.MP",
            "R20.2", "JP2.2", "C5.2", "C1.2", "C2.2", "C3.2", "C4.2", "C7.2",
            "R28.2", "U1.4", "D1.2", "U2.3", "U3.3", "C12.2", "C13.2",
            "R2.2", "R5.2", "U4.3", "U4.11", "U4.15", "U4.17", "C14.2",
            "C15.2", "U5.2", "U5.3", "C16.2", "R23.2", "C10.2",
            "C11.2", ],
    # the head feed, connector to converter
    "VBAT_IN": ["J2.1", "J2.2", "Q2.5"],
    "VBAT_MID": ["Q2.1", "Q2.2", "Q2.3", "Q3.1", "Q3.2", "Q3.3", "C20.1",
                 "JP2.1"],
    "VGATE": ["Q2.4", "Q3.4", "R20.1", "C20.2"],
    "VBAT_SW": ["Q3.5", "J3.2", "J4.2", "J7.2", "F1.1", "C5.1", "TP2.1"],
    "VBAT_CONV": ["F1.2", "U1.3", "C1.1", "C2.1", "C3.1"],
    "SW": ["U1.5", "L1.1", "C6.2"],
    "BST": ["U1.6", "C6.1"],
    "SS": ["U1.7", "C7.1"],
    "V5_FB": ["U1.8", "R27.2", "R28.1"],
    "V5": ["L1.2", "C4.1", "R27.1", "J1.2", "J1.4", "U4.7", "U4.8", "C14.1",
           "C15.1", "TP1.1"],
    "HAT_3V3": ["J1.1", "J1.17", "C10.1", "C11.1", "J5.2", "U2.5", "U3.5",
                "C12.1", "C13.1", "R1.2", "R7.2", "R3.2", "Q1.2", "U5.5",
                "C16.1", "R22.2"],
    # the servo bus
    "dxl/DATA": ["J2.5", "J3.1", "J4.1", "J7.1", "R6.2", "D1.1", "TP3.1"],
    "DATA_BUF": ["R6.1", "U2.4", "U3.2", "R1.1", "R7.1"],
    "TXEN": ["JP1.2", "U2.1", "U3.1", "R2.1"],
    "TXEN_AUTO": ["JP1.1", "Q1.3", "R5.1"],
    "TXEN_GPIO": ["JP1.3", "J1.7"],
    "Q1_B": ["Q1.1", "R4.2"],
    "uart2/TX": ["J1.8", "U2.2", "R4.1"],
    "uart2/RX": ["J1.10", "U3.4", "R3.1"],
    "NECK_SPARE": ["J2.6"],
    # I2C3 and the ToF
    "i2c3/SDA": ["J1.3", "J5.3"],
    "i2c3/SCL": ["J1.5", "J5.4"],
    "TOF_INT": ["J1.11", "J5.5"],
    "TOF_LPN": ["J1.15", "J5.6"],
    # I2S3, amplifier and microphone
    "i2s3/BCLK": ["J1.12", "U4.16", "U5.4"],
    "i2s3/LRCK": ["J1.35", "U4.14", "U5.1"],
    "i2s3/SDO": ["J1.40", "U4.1"],
    "i2s3/SDI": ["J1.38", "U5.6", "R23.1"],
    "AMP_SD": ["J1.22", "U4.4", "R22.1"],
    "SPK_P": ["U4.9", "J6.1"],
    "SPK_N": ["U4.10", "J6.2"],
}

# ---------------------------------------------------------------------------
# net classes. Width from IPC-2221 at 10 degC rise on 1 oz outer copper, and
# the current each net really carries (rev-c/DATASHEET.md section 5).
# ---------------------------------------------------------------------------
CLASSES = [
    ("FEED", ["VBAT_IN", "VBAT_MID", "VBAT_SW", "VGATE"], 0.20, 2.00,
     "6.28 A rated through the head feed. Clearance 0.20 mm: the highest "
     "voltage on this net is 8.4 V, for which IPC-2221B table 6-1 (B1, "
     "internal or coated, 0-15 V) asks 0.05 mm, so 0.20 mm is four times "
     "the electrical need and is chosen for the fab, not for the volts. "
     "2.00 mm of 1 oz outer copper is "
     "3.95 A on its own; the rest is the In2.Cu VBAT_SW plane, which every "
     "feed pad reaches through stitching vias"),
    ("CONV", ["VBAT_CONV", "SW", "BST", "SS", "V5_FB",
              ], 0.15, 1.20,
     "2.02 A maximum into the converter (Radxa 5 V/2 A through 90 % plus the "
     "amplifier); 1.20 mm carries 2.77 A. Clearance 0.15 and not 0.25 "
     "because the TPS62933's SOT-583 is a 0.5 mm pitch package whose OWN "
     "pads sit 0.20 mm apart: a 0.25 mm rule fails on the part rather than "
     "on the layout, and a rule no layout can meet is not a rule"),
    ("V5", ["V5"], 0.20, 1.50,
     "2.00 A out of the converter; 1.50 mm carries 3.21 A, and the In2.Cu V5 "
     "plane carries it the length of the board"),
    ("RAIL3V3", ["HAT_3V3"], 0.15, 0.40,
     "the Radxa's own 3.3 V, loaded by two buffers, the mic and the ToF: "
     "under 60 mA against 1.35 A for 0.40 mm"),
    ("BUS", ["dxl/DATA", "DATA_BUF"], 0.20, 0.30,
     "one half-duplex wire to sixteen devices; it leaves the board on a "
     "200 mm neck cable and 0.30 mm is the narrowest it is drawn"),
    ("AUDIO", ["SPK_P", "SPK_N"], 0.15, 0.40,
     "0.65 A peak into 8 ohm; 0.40 mm carries 1.35 A. Clearance 0.15 "
     "because both pads sit on the MAX98357A's 0.5 mm pitch east column "
     "with a ground pin between them and nothing wider can leave"),
    ("CLOCK", ["i2s3/BCLK", "i2s3/LRCK"], 0.15, 0.20,
     "0.20 mm of copper for a clock. Clearance 0.15 and not 0.20 because "
     "BCLK and LRCK both land on the MAX98357A's 0.5 mm pitch pads, where "
     "the neighbouring ground pin is 0.50 mm away and no route can keep "
     "0.20 mm from it: the rule would fail on the part"),
]

def net_all(b, name, *pins):
    """Attach EVERY pad with that number, not the first one.

    `Board.net()` takes the first pad whose number matches, and a power
    MOSFET in a 5x6 DFN has FOUR pads numbered 5 (the drain leads) plus the
    big one. Netting one of them left the other four on no net at all, and
    KiCad reported them as items shorting two nets against the pad next to
    them - which is what round 1 of this layout measured.
    """
    import pcbnew
    b.net(name)
    n = b._nets[name]
    for pin in pins:
        ref, _, num = str(pin).partition(".")
        fp = b.component(ref)
        found = 0
        for pad in fp.Pads():
            if pad.GetNumber() != num:
                continue
            was = pad.GetNetname()
            if was and was != name:
                raise SystemExit("%s is already on net %r and cannot also be "
                                 "on %r" % (pin, was, name))
            pad.SetNet(n)
            found += 1
        if not found:
            have = ", ".join(sorted({p.GetNumber() for p in fp.Pads()}))
            raise SystemExit("%s has no pad %r. have: %s" % (ref, num, have))
    return name


def lay_power(b):
    """The feed, the switch, the converter and the 5 V rail, drawn by hand.

    The router is a SIGNAL router: it has no current in its cost function and
    it only knows F.Cu and B.Cu. Everything that carries more than an amp is
    drawn here, at its class width, and dropped into its plane with vias.
    Every coordinate comes from a PAD READ BACK off the board, never from a
    number typed beside it - round 1 of this layout put a track through four
    pads because the paths were reasoned about instead of measured.
    """
    laid = []

    def P(pin):
        return b.pad_xy(pin)

    def run(net, pts, w, why, layer="F.Cu"):
        laid.append({"net": net, "pts": [(round(x, 3), round(y, 3))
                                         for x, y in pts], "width": w,
                     "layer": layer, "why": why})
        b.track(net, pts, width=w, layer=layer)

    def drop(net, at, why, drill=0.3, size=0.6, to="In2.Cu"):
        laid.append({"net": net, "via": (round(at[0], 3), round(at[1], 3)),
                     "to": to, "why": why})
        b.via(net, at, drill=drill, size=size, layers=("F.Cu", to))

    def escape(net, pin, plane, why, away=1.15, width=0.3, drill=0.3,
               size=0.6, to="In2.Cu"):
        """Take a pad out from under its own part and drop it into a plane.

        The via goes AWAY from the footprint's centre, which for an outer pin
        is always free copper, and is then slid into `plane` (x0, y0, x1, y1)
        if it landed outside - the two vias round 2 left dangling were 0.6 mm
        below the 5 V plane's edge.
        """
        ref, _, num = pin.partition(".")
        fp = b.component(ref)
        c = (fp.GetPosition().x / 1e6, b._y(fp.GetPosition().y / 1e6))
        x0, y0, x1, y1 = plane
        for pad in fp.Pads():
            if pad.GetNumber() != num:
                continue
            pos = pad.GetPosition()
            px, py = pos.x / 1e6, b._y(pos.y / 1e6)
            dx, dy = px - c[0], py - c[1]
            n = max(abs(dx), abs(dy)) or 1.0
            vx, vy = px + away * dx / n, py + away * dy / n
            vx = min(max(vx, x0 + 0.5), x1 - 0.5)
            vy = min(max(vy, y0 + 0.5), y1 - 0.5)
            run(net, [(px, py), (vx, vy)], width, why + " (pad escape)")
            drop(net, (vx, vy), why, drill=drill, size=size, to=to)

    V5W = (6.0, 17.6, 53.5, 23.4)      # the west 5 V plane, In2.Cu
    V5E = (52.6, 9.0, 64.3, 23.4)      # the converter's own 5 V pool
    SWP = (6.5, 1.0, 51.8, 16.6)       # the VBAT_SW plane

    # ---- the neck feed into the input FET -----------------------------
    # Both VBAT conductors get their own 2.0 mm track: 3.95 A each
    # (IPC-2221, 10 degC rise, 1 oz outer) against 3.14 A each at rated load
    # and 6.39 A each at stall. They meet on Q2's drain pad, which is 3.81 x
    # 3.91 mm of copper and is the real conductor here.
    j21, j22, q2d = P("J2.1"), P("J2.2"), P("Q2.5")
    run("VBAT_IN", [j21, (j21[0], q2d[1] - 1.7)], 2.0,
        "neck conductor 1 straight north into Q2's drain pad")
    run("VBAT_IN", [j22, (j22[0], 9.60), (q2d[0], 9.60),
                    (q2d[0], q2d[1] - 1.7)], 2.0,
        "neck conductor 2 west under the connector body and north into the "
        "same pad")

    # ---- Q2 and Q3, sources common (row 11) ----------------------------
    run("VBAT_MID", [P("Q2.1"), P("Q2.3")], 0.9,
        "Q2's three source leads bonded into one bar")
    run("VBAT_MID", [P("Q3.1"), P("Q3.3")], 0.9,
        "Q3's three source leads bonded into one bar")
    # the bar between them is an F.Cu pour, not a track: see build()

    # ---- Q3's drain is VBAT_SW -----------------------------------------
    q3d, f11 = P("Q3.5"), P("F1.1")
    for dx, dy in ((-1.1, -1.1), (1.1, -1.1), (-1.1, 1.1), (1.1, 1.1)):
        drop("VBAT_SW", (q3d[0] + dx, q3d[1] + dy),
             "the load side of the switch enters the In2.Cu VBAT_SW plane, "
             "which carries it west to the three branch connectors; those "
             "are through-hole pads standing in the plane and need no via")
    run("VBAT_SW", [(q3d[0] + 2.1, q3d[1]), (f11[0], q3d[1]), f11], 2.0,
        "the converter feed leaves the switch on copper rather than through "
        "the plane, so the PTC sees the shortest path")
    c51 = P("C5.1")
    run("VBAT_SW", [c51, (c51[0], 16.00)], 1.2, "feed bulk down to the plane")
    drop("VBAT_SW", (c51[0], 16.00),
         "C5 sits north of the plane's edge and reaches it here")
    tp2 = P("TP2.1")
    run("VBAT_SW", [tp2, (tp2[0], tp2[1] - 1.4)], 0.6, "test point")
    drop("VBAT_SW", (tp2[0], tp2[1] - 1.4), "test point into the plane")

    # ---- PTC to the converter ------------------------------------------
    # One 1.2 mm spine at x 51.6 carries 2.02 A (2.77 A capacity) from the
    # PTC to VIN and picks up all three input capacitors on the way. Only
    # the last 0.6 mm narrows, because the SOT-583's own pad is 0.30 mm wide
    # and the pad, not the track, is the bottleneck there.
    spine = 51.60
    f12, u1vin = P("F1.2"), P("U1.3")
    run("VBAT_CONV", [f12, (spine, f12[1]), (spine, u1vin[1])], 1.2,
        "PTC out to the VIN spine")
    run("VBAT_CONV", [(spine, u1vin[1]), (u1vin[0] - 1.6, u1vin[1])], 1.2,
        "the spine east to within 1.6 mm of U1")
    run("VBAT_CONV", [(u1vin[0] - 1.6, u1vin[1]), u1vin], 0.3,
        "into the VIN pad; 0.30 mm for the last 1.6 mm, because pin 4 (GND) "
        "is 0.50 mm away on a 0.5 mm pitch package and the pad itself is "
        "0.30 mm wide. A 1.20 mm track here bridged the solder mask to both "
        "neighbours in round 3")
    for pin in ("C1.1", "C2.1", "C3.1"):
        p = P(pin)
        w = 1.2 if pin != "C3.1" else 0.4
        run("VBAT_CONV", [p, (spine, p[1])], w,
            "input capacitor onto the VIN spine")
    run("VBAT_CONV", [(spine, P("C2.1")[1]), (spine, f12[1])], 1.2,
        "the spine's southern half, down to the lowest input capacitor")

    # ---- switch node and the 5 V output --------------------------------
    u1sw, l11 = P("U1.5"), P("L1.1")
    run("SW", [u1sw, (u1sw[0], u1sw[1] - 0.76)], 0.30,
        "SW leaves its pad going SOUTH at 0.30 mm: pin 6 (BST) is 0.50 mm "
        "NORTH of it on the same column, and a 0.80 mm track's round end cap "
        "reaches 0.40 mm back past its own start point - which is how round "
        "3 shorted SW to BST without a single track crossing anything")
    run("SW", [(u1sw[0], u1sw[1] - 0.76), (l11[0], u1sw[1] - 0.76)], 0.80,
        "then 0.80 mm straight into the inductor's 2.1 x 6.2 mm pad, "
        "catching C6's SW pad on the way. Kept short: it is the noisy node")
    run("BST", [P("U1.6"), P("C6.1")], 0.25,
        "the bootstrap capacitor sits east of the pin column with its BST "
        "pad north and its SW pad south, so each net reaches its own pin "
        "without crossing the other")
    l12 = P("L1.2")
    for dy in (-1.5, 1.5):
        drop("V5", (l12[0] - 0.55, l12[1] + dy),
             "the inductor's output pad enters the converter's own In2.Cu "
             "5 V pool on two vias, so the rail does not depend on one")
    drop("V5", P("C4.1"),
         "the output capacitor sits in the same pool, 10 mm of 17.4 um "
         "inner copper from the inductor")
    r271 = P("R27.1")
    run("V5", [r271, (r271[0] - 1.2, r271[1])], 0.3,
        "feedback divider top to the rail")
    drop("V5", (r271[0] - 1.2, r271[1]), "feedback divider top")
    tp1 = P("TP1.1")
    run("V5", [tp1, (tp1[0] - 1.4, tp1[1])], 0.6, "test point")
    drop("V5", (tp1[0] - 1.4, tp1[1]), "test point into the 5 V pool")

    # ground out of the two fine-pitch parts. plan.bond() gives every SMD
    # pad its own via within 1.2 mm, and for a QFN's inner ground pins and a
    # SOT-583's GND pin there is no such spot: round 3 left U4's pads 3, 11,
    # 15 and 17 mutually unconnected and U1.4 2.5 mm from its via.
    WHOLE = (1.0, 1.0, 64.0, 29.0)
    drop_in1 = dict(to="In1.Cu")
    ep = P("U4.17")
    for pin, to in (("U4.3", (ep[0] - 0.30, None)),
                    ("U4.11", (ep[0] + 0.30, None)),
                    ("U4.15", (None, ep[1] + 0.30))):
        px, py = P(pin)
        tx = to[0] if to[0] is not None else px
        ty = to[1] if to[1] is not None else py
        run("GND", [(px, py), (tx, ty)], 0.20,
            "the amplifier's ground pins go to its OWN exposed pad, 0.25 mm "
            "clear of the neighbours on either side. One via in the pad "
            "carries all four to In1.Cu, which is shorter and quieter than "
            "four vias fighting for room outside a 3 x 3 mm package")
    for pin in ("J5.MP", "C14.2"):
        escape("GND", pin, WHOLE,
               "a ground pad plan.bond() could not reach: J5's shell tabs "
               "and C14, both boxed in by their neighbours", width=0.25,
               **drop_in1)
    u1gnd = P("U1.4")
    run("GND", [u1gnd, (u1gnd[0], 11.05)], 0.25,
        "U1's ground goes STRAIGHT SOUTH by hand: away-from-the-centre put "
        "round 4's via on top of the VIN spine at x 51.6 and shorted them")
    drop("GND", (u1gnd[0], 11.05),
         "U1's ground into the In1.Cu plane", **drop_in1)
    drop("GND", P("U4.17"),
         "the amplifier's exposed pad straight down into the ground plane; "
         "the datasheet asks for it and it is the part's only heat path",
         **drop_in1)

    # the speaker pair, drawn rather than routed. The router failed SPK_N
    # in three consecutive rounds: both pads sit on the amplifier's east
    # column with a ground pin between them and the connector, and a graph
    # search free to use B.Cu keeps going the long way round. Drawn, they
    # nest: SPK_P runs straight along its own row into the NEAR pin, SPK_N
    # goes over the top of the connector to the FAR one, so neither crosses
    # the other and neither touches the other's pad.
    sp, sn = P("U4.9"), P("U4.10")
    j61, j62 = P("J6.1"), P("J6.2")
    run("SPK_P", [sp, (sp[0] + 1.2, sp[1])], 0.25,
        "0.25 mm for the first 1.2 mm: pin 11 (GND) is 0.50 mm away on a "
        "0.5 mm pitch package")
    run("SPK_P", [(sp[0] + 1.2, sp[1]), (j61[0], sp[1]), j61], 0.40,
        "0.40 mm carries 1.35 A at 10 degC rise against 0.65 A of peak into "
        "8 ohm")
    run("SPK_N", [sn, (sn[0] + 0.9, sn[1])], 0.25, "same, off pin 10")
    run("SPK_N", [(sn[0] + 0.9, sn[1]), (sn[0] + 0.9, 22.20),
                  (j62[0], 22.20), j62], 0.40,
        "over the top of the connector to the far pin, 1.65 mm clear of "
        "J6.1's pad")

    # the amplifier and its decoupling stand over the west 5 V plane
    for pin in ("U4.7", "U4.8", "C14.1", "C15.1"):
        escape("V5", pin, V5W, "amplifier supply into the In2.Cu 5 V plane")

    # the header's own 5 V pins are north of every plane: the rail climbs to
    # them on copper, west of pin 1, where the only pads it meets are J1.2
    # and J1.4 and both are this net
    v5x = 6.40
    drop("V5", (v5x, 21.50),
         "the 5 V plane stops 0.78 mm short of the header's pad band rather "
         "than thread forty through-holes; the rail climbs from here")
    run("V5", [(v5x, 21.50), (v5x, P("J1.2")[1]), P("J1.2"), P("J1.4")], 1.2,
        "1.20 mm carries 2.77 A against 2.00 A out of the converter. It "
        "passes 0.52 mm west of J1.1's pad and 0.95 mm from H3's hole")
    return laid


def j1_orient(b):
    """J1 on the bottom, pin 1 at PIN1, pin 2 at +y, pin 40 at (56.63, 27.77).

    Tried rather than assumed: a 2x20 socket's origin is pad 1 and the flip to
    the bottom face mirrors X, so three of the four rotations put pin 40 in
    the wrong corner and nothing downstream would say so.
    """
    import pcbnew
    fpid = "Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical"
    for rot in (0, 90, 180, 270):
        fp = b.place("J1", fpid, at=PIN1, rot=rot, side="bottom",
                     anchor="origin",
                     value="2x20 socket 2.54 mm (Radxa Zero 3W)")
        p1 = b.pad_xy("J1.1")
        dx, dy = PIN1[0] - p1[0], PIN1[1] - p1[1]
        pos = fp.GetPosition()
        fp.SetPosition(pcbnew.VECTOR2I(int(pos.x + dx * 1e6),
                                       int(pos.y - dy * 1e6)))
        p1, p2, p3 = b.pad_xy("J1.1"), b.pad_xy("J1.2"), b.pad_xy("J1.3")
        p40 = b.pad_xy("J1.40")
        ok = (abs(p2[0] - PIN1[0]) < 0.01
              and abs(p2[1] - PIN1[1] - 2.54) < 0.01
              and abs(p3[0] - PIN1[0] - 2.54) < 0.01
              and abs(p3[1] - PIN1[1]) < 0.01
              and abs(p40[0] - 56.63) < 0.01 and abs(p40[1] - 27.77) < 0.01)
        if ok:
            return rot
        b._pcb.Remove(fp)
        del b.refs["J1"]
        del b.fpids["J1"]
    raise SystemExit("J1: no rotation on the bottom face puts pin 1 at %s "
                     "with pin 40 at (56.63, 27.77)" % (PIN1,))


def build(do_fab=True):
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    b = Board(NAME, outline=outline(), layers=4,
              title="Microduck head board rev C")
    b.thickness(1.6, why="JLCPCB's 4-layer default; the head's PCB slot is "
                         "1.6 mm (rev A POLLEN_MESH)")
    b.rules(clearance=0.15, track=0.15, via=0.6, via_drill=0.3,
            why="JLCPCB 4-layer standard process: 0.127 mm minimum track and "
                "space, 0.3 mm minimum drill. 0.15/0.15 leaves margin and is "
                "what rev B was built and accepted at "
                "(ce-pcb/data/pages/jlcpcb-capabilities.txt)")

    b.board_rules(
        "the ICS-43434's ground terminal is a 0.3 mm ring around its sound "
        "port, and a ring pad takes ONE thermal spoke from a pour, not two. "
        "KiCad's default minimum of 2 fails that pad on every board built "
        "with this footprint; 1 is what the land pattern can give "
        "(InvenSense DS-000069 figure 13)",
        min_resolved_spokes=1)
    rot = j1_orient(b)
    for ref, fpid, val, at, r, side, fitted, note in PARTS:
        b.place(ref, fpid, at=at, rot=r, side=side, value=val, note=note)

    for net, pins in NETS.items():
        net_all(b, net, *pins)

    for name, nets, clr, w, why in CLASSES:
        b.netclass(name, nets, clearance=clr, track=w, why=why)

    laid = lay_power(b)

    # ------------------------------------------------------------------
    # the planes
    # ------------------------------------------------------------------
    def rect(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    b.pour("GND", "In1.Cu",
           why="ONE SOLID GROUND PLANE under every signal on F.Cu - the "
               "return path, and the return path is the circuit. This is "
               "what the two-layer rev B could not have")
    b.pour("VBAT_SW", "In2.Cu", outline=rect(6.5, 1.0, 51.8, 16.6),
           why="the head feed after the switch, 6.28 A rated. It reaches "
               "J3.2, J4.2 and J7.2 without a via because those are "
               "through-hole pads standing in the plane; Q3's drain and "
               "the PTC enter it on vias")
    b.pour("V5", "In2.Cu",
           outline=[(6.0, 17.6), (52.6, 17.6), (52.6, 9.0), (64.3, 9.0),
                    (64.3, 23.4), (6.0, 23.4)],
           why="ONE L-shaped 5 V plane: the converter's pool under the "
               "inductor and the output capacitor, and the arm that runs "
               "west to the amplifier and the header. It is one polygon and "
               "not two rectangles because KiCad refuses two zones of the "
               "same priority that intersect, and two that merely touch are "
               "two conductors - round 4 measured both. 1.0 mm of clearance "
               "to the VBAT_SW plane below y 16.6, and it stops 0.78 mm "
               "short of the header's pad band so it never has to thread "
               "forty through-holes")
    b.pour("VBAT_MID", "F.Cu", outline=rect(32.8, 10.9, 37.7, 16.3),
           why="the bar between the two FETs' source leads: 4.9 mm of 1 oz "
               "outer copper where three 0.6 mm pads would have been 1.9 A")
    b.pour("GND", "B.Cu", why="ground fill under the parts. There is NO GND "
                              "pour on F.Cu: the ground is In1.Cu, and an "
                              "F.Cu fill would only fight the power copper "
                              "for room")

    # ------------------------------------------------------------------
    # signals
    # ------------------------------------------------------------------
    plan = RoutePlan(b, grid=0.1, safety=0.04, edge_clearance=0.8)
    plan.fanout("U4", width=0.18, length=0.35,
                skip_nets=("GND", "V5", "SPK_P", "SPK_N"),
                why="a 0.5 mm pitch QFN cannot be entered by a router on a "
                    "0.1 mm grid without a comb: the stub leaves each pad "
                    "straight and the router starts outside the pin row")
    plan.fanout("U1", width=0.15, length=0.22,
                skip_nets=("GND", "VBAT_CONV", "SW", "BST"),
                why="same, for the SOT-583's 0.5 mm pitch")
    # declaration order IS routing order and the wider class goes first:
    # a narrow net routed first spends the room a wide one needs.
    plan.add(Class("RAIL", ["HAT_3V3"], 0.40,
                   why="the Radxa's 3.3 V to both buffers, the mic and the "
                       "ToF"))
    plan.add(Class("AUDIO_OUT", ["SPK_P", "SPK_N"], 0.40,
                   why="0.65 A peak into 8 ohm"))
    plan.add(Class("SERVOBUS", ["dxl/DATA", "DATA_BUF"], 0.30,
                   why="the half-duplex wire"))
    plan.add(Class("CLOCKS", ["i2s3/BCLK", "i2s3/LRCK"], 0.20,
                   why="clock edges"))
    plan.add(Class("DIGITAL", "*", 0.20,
                   why="every remaining signal; 0.20 mm carries 0.62 A "
                       "against loads under 20 mA"))
    bonded, refused = plan.bond(
        "GND", max_mm=1.2, width=0.35,
        why="there is no GND pour on F.Cu, so every top-side ground pad "
            "reaches In1.Cu through its own via. That is the four-layer "
            "bargain: the plane is solid because nothing is routed on it")
    stitched = plan.stitch(
        "GND", [(1.0, 0.8, 43.5, 29.2), (52.6, 0.8, 64.0, 29.2),
                (43.5, 0.8, 52.6, 9.0), (43.5, 18.6, 52.6, 29.2)], pitch=4.0,
        why="the B.Cu ground fill and the In1.Cu plane are one net and have "
            "to be one conductor. Stitched BEFORE the router runs, so the "
            "router reads the vias as obstacles: in round 4 it laid a VGATE "
            "track 0.20 mm from one of them. The gate cluster and the PTC "
            "(x 43.5-52.6, y 9.0-18.6) are left out of the grid: they sit on "
            "the VBAT_SW plane and have almost no ground pads")
    skip = ["GND", "V5", "VBAT_IN", "VBAT_SW", "VBAT_CONV", "SW", "BST",
            "SPK_P", "SPK_N", "NECK_SPARE"]
    rows = plan.run(skip=skip)
    plan.repair(radius=3.0, rounds=3)
    plan.finish(width=0.20, why="anything the graph search could not reach "
                                "on its class width is retried at 0.20 mm",
                skip=skip)
    plan.finish(width=0.15, why="and once more at 0.15 mm, the board minimum",
                skip=skip)
    pruned = plan.prune_dangling(
        why="a stub that ends inside its own track is reported by KiCad as "
            "track_dangling and is not copper anybody needs")
    isl_f, left_f = plan.stitch_islands(
        "GND", "F.Cu", why="an island of ground fill with no via is not "
                           "ground")
    isl_b, left_b = plan.stitch_islands("GND", "B.Cu", why="same, bottom")

    b.tidy_silkscreen(ref_mm=1.0, values_to_fab=True)
    placed, hidden = place_refs(b, size=0.8, thickness=0.12, max_mm=5.0)  # 0.80 mm is KiCad's own silk text minimum; 0.70 fails 35 texts
    for ref in ("H1", "H2", "H3", "H4"):
        b.component(ref).Reference().SetVisible(False)   # a hole is not a part
    # Q2's designator is the one place_refs cannot put anywhere legal: the
    # part is 7.2 x 5.6 mm with J2's body 0.66 mm below it and D1 above, so
    # every candidate it measured landed on Q2's OWN silkscreen outline.
    # Placed by hand in the gap between TP2 and TP3, which is free copper and
    # free silk.
    import pcbnew
    b.component("Q2").Reference().SetPosition(
        pcbnew.VECTOR2I(int(25.0 * 1e6), int(b._y(13.80) * 1e6)))
    fab_refs(b, size=0.6, thickness=0.1)
    b.fill_zones()
    path = os.path.join(OUT, NAME + ".kicad_pcb")
    b.save(path)

    drc, err = meter.run_drc(path, out_json=os.path.join(OUT, "drc.json"),
                             refill=True, save=True)
    spec = {"board": {"w": W, "h": H}}
    m = meter.measure(path, spec, drc_json=os.path.join(OUT, "drc.json"))
    open(os.path.join(OUT, "meter.md"), "w").write(meter.table(m, 400) + "\n")
    json.dump(m, open(os.path.join(OUT, "meter.json"), "w"), indent=1,
              sort_keys=True, default=str)
    print(meter.table(m))

    summary = {
        "name": NAME, "layers": 4, "w": W, "h": H, "j1_rotation": rot,
        "parts": len(PARTS) + 1, "nets": len(NETS),
        "routed_rows": len(rows), "pruned": pruned,
        "gnd_stitch_vias": stitched,
        "gnd_pads_bonded": len(bonded), "gnd_pads_refused": refused,
        "gnd_islands_fixed": [isl_f, isl_b],
        "gnd_islands_left": [left_f, left_b],
        "hand_laid_power_segments": len(laid),
        "open_joins": plan.open_joins(),
        "silk_refs_placed": placed, "silk_refs_hidden": hidden,
        "drc": drc, "drc_error": err,
        "seconds": round(time.time() - t0, 1),
    }
    json.dump(summary, open(os.path.join(OUT, "build-summary.json"), "w"),
              indent=1, sort_keys=True, default=str)
    print(json.dumps(summary, indent=1, sort_keys=True, default=str))

    if do_fab:
        do_fab_files(path)
    return b, path, m, summary


def do_fab_files(path):
    os.makedirs(FAB, exist_ok=True)
    for args in (["pcb", "export", "gerbers", "-o", FAB, path],
                 ["pcb", "export", "drill", "-o", FAB, path],
                 ["pcb", "export", "pos", "--format", "csv", "--units", "mm",
                  "--side", "both", "-o",
                  os.path.join(FAB, NAME + "-pos.csv"), path]):
        r = subprocess.run([KICAD_CLI] + args, capture_output=True, text=True)
        if r.returncode:
            print("kicad-cli %s FAILED: %s" % (args[2], r.stderr.strip()))


if __name__ == "__main__":
    build(do_fab="--no-fab" not in sys.argv)
