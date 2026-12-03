#!/usr/bin/env python3
"""electronics/robot-hat-revb/board.py — the microduck head board, rev B.

Our own 65 x 30 mm 2-layer board on the Radxa Zero 3W 40-pin header, redrawn
for 15 Feetech HD-1910-C001 bus servos. Rev A (electronics/robot-hat/) is kept
unchanged as the superseded version (AGENTS.md).

    ce-pcb/bin/pcb electronics/robot-hat-revb/board.py              build all
    ce-pcb/bin/pcb electronics/robot-hat-revb/board.py --self-test  break checks
    ce-pcb/bin/pcb electronics/robot-hat-revb/board.py --no-fab     skip fab files

Needs CE_TRIAD_ROOT (the shelf union electronics/netlist.py builds).

WHAT THIS FILE DOES, IN ORDER
  1. outline, fab rules and eleven net classes (DESIGN.md section 4)
  2. every part (DESIGN.md block list, with the skeptic's changes below)
  3. connectivity from electronics/netlist.py electrical_design_revb() through
     bind(); the board adds only what is physically on the board
  4. the BMI088 address check: derived from the strap nets, compared with the
     netlist's 0x19/0x68 and with the codec's fixed 0x18 (skeptic S1)
  5. placement: connectors and the 5 V module fixed by mechanics; everything
     else seeded, legalized and improved by cepcb.connplace against the head's
     measured room grid (notes/head_clearance_check.py)
  6. copper laid by rule: the 5 V, feed and servo-link power by hand at their
     class widths; GND bonded; rails, then I2S and clock, then the rest by
     cepcb.routeplan; stitching vias; GND pour on both layers
  7. KiCad DRC, the layout meter (cepcb.meter), top and bottom plots, fab files

THE SKEPTIC'S DEMANDS (notes/04-skeptic.md) AND WHAT THIS BOARD DOES WITH THEM
  S1  U4.15 SDO1 -> HAT_3V3 through R15 0R; U4.10 SDO2 -> GND through R16 0R;
      address check derived from the straps, broken on purpose in --self-test.
  S2  Option 1 chosen here: the D30V30F5 stays and moves to x 22.3-40.7,
      y 0.45-21.35, where the room grid gives 12 mm or more. The height check
      is connplace room(); --self-test puts U1 back at DESIGN.md's position
      and it FAILs. The choice between option 1 and an on-board buck stays
      the operator's (README "Decisions").
  S3  Socket height: CANNOT DETERMINE. The THT 2x20 land is kept because it
      takes any 2.54 mm socket height; PUB's SMD land (C2685112) puts its outer
      pads 0.19 mm from our 30.0 mm board edge. Part number open.
  S4  R6 0R series resistor and D1 5V1 zener (PUB D4, LCSC C151348) between
      the buffer node and J3.1/J4.1.
  S5  5 V lane beside H3: 0.6 mm on both layers at x 6.985 (edges 6.685 and
      7.285), outside the hole courtyard + 0.2 mm.
  S6  R8/R9 12 ohm (bridge load 32 ohm, each driver sees 16 ohm). Amplifier
      room NOT laid out: open, listed in the README.
  S7  J2.2, J3.3, J4.3 and the module GND pins connect to both pours solid
      (no thermal spokes), for the head-string return current.
  S8  Q1, R4, R5 fitted on every board; R7 1 k auto-mode pull-up pad added,
      not fitted.
  S9  J5 moved to the left edge at y 16.05-21.35 (room 46 mm or more).
  S10 corridor: no fixed band; KiCad DRC judges every clearance.
  S11 R12/R13 not fitted by default.
  S13 FB1, C20 and AVDD_3V3 marked our own practice.
  S16, S17 software rules, README. S14, S15, S18 open, README.
"""
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
WS = os.path.dirname(os.path.dirname(REPO))
CEPCB = os.path.join(WS, "ce-pcb")
OUT = os.path.join(HERE, "out")
FAB = os.path.join(OUT, "fab")
NAME = "microduck_head_board_revb"
# THE BUILD'S SEED. The placer has no random number in it; what it had
# instead was a wall clock, and a run that stops when the clock does is
# not reproducible. 12 sweeps because sweep 12 of build 1 accepted its
# last move (build-summary.json "placement"); a higher number costs time
# and changes nothing, a lower one stops the search early. Override with
# PLACE_SWEEPS in the environment to measure that claim.
PLACE_SWEEPS = 12
# THE WHOLE LAYOUT, AS ONE NUMBER. sha256 over every track, via and pad on the
# finished board (see copper_fingerprint()). Builds 9 and 10 of round 4, the
# same source run twice, both printed this, and 0 of 27 meter rows differed
# between them. That is the reproducibility claim and it is checkable: run the
# build once and read the copper_fingerprint row.
#
# IT FAILS LOUD WHEN IT MOVES, and it will move on any real change to the
# placement or the routing. When it does, put the new value here IN THE SAME
# COMMIT as the change, so the commit says which change moved the board.
EXPECTED_FINGERPRINT = "b19fc3aac6502421"
sys.path.insert(0, CEPCB)

os.environ.setdefault(
    "CE_TRIAD_ROOT", "%s:%s" % (REPO, WS))
_spec = importlib.util.spec_from_file_location(
    "microduck_netlist", os.path.join(REPO, "electronics", "netlist.py"))
_net = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_net)

from cepcb import Board, register_library                  # noqa: E402
from cepcb.connplace import ConnPlacer, model_height        # noqa: E402
from cepcb.routeplan import RoutePlan, Class, ipc2221_amps  # noqa: E402
from cepcb.clearaudit import CopperGate, conflicts, table as ca_table  # noqa: E402,E501
from cepcb import meter                                      # noqa: E402
from cepcb.silk import place_refs, fab_refs                  # noqa: E402
from cepcb.joinclose import JoinCloser                        # noqa: E402

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
register_library("robot_hat_revb",
                 os.path.join(HERE, "footprints", "robot_hat_revb.pretty"))

# ---------------------------------------------------------------------------
# mechanics (DESIGN.md R3)
# ---------------------------------------------------------------------------
W, H = 65.0, 30.0
CORNER = 3.5          # measured off Pollen's HAT mesh, rev A POLLEN_MESH
HOLES = [("H1", 3.5, 3.5), ("H2", 61.5, 3.5), ("H3", 3.5, 26.5),
         ("H4", 61.5, 26.5)]
PIN1 = (8.37, 25.23)  # J1 pin 1; pin 2 at (8.37, 27.77); pin 40 (56.63, 27.77)


def outline():
    pts = []
    for cx, cy, a0 in ((W - CORNER, CORNER, -90), (W - CORNER, H - CORNER, 0),
                       (CORNER, H - CORNER, 90), (CORNER, CORNER, 180)):
        for k in range(10):
            a = math.radians(a0 + 90.0 * k / 9)
            pts.append((round(cx + CORNER * math.cos(a), 4),
                        round(cy + CORNER * math.sin(a), 4)))
    return pts


# ---------------------------------------------------------------------------
# the head's room above the top face, mm (notes/04-skeptic.md S2 grid, from
# notes/head_clearance_check.py, 2 mm cells, Pollen's meshes at zero pose)
# ---------------------------------------------------------------------------
ROOMS = [
    ((0.0, 8.0, 22.0, 16.0), 7.0, "motor_support shelf 6.86 mm above the top "
                                  "face, grid x 0-22 y 8-16 reads 7"),
    ((18.0, 0.0, 22.0, 8.0), 7.0, "same shelf, grid x 18-22 y 0-8 reads 7"),
    ((22.0, 0.0, 50.0, 16.0), 12.0, "grid x 22-50 y 0-16 reads 12 to 17"),
    ((50.0, 0.0, 64.0, 16.0), 17.0, "grid x 50-64 y 0-16 reads 17 to 25"),
    ((0.0, 24.0, 4.0, 30.0), 0.0, "head shell meets the board edge at H3, "
                                  "grid reads 0 to 6"),
    ((60.0, 24.0, 65.0, 30.0), 0.0, "head shell meets the board edge at H4, "
                                    "grid reads 0 to 6"),
    # ROUND 5: THE GRID ABOVE y 16 WAS NEVER DECLARED, so every part whose
    # courtyard reached into it was measured against no room at all and the
    # only rooms it could hit were the 0.0 mm copper corridors. That is what
    # `place/room FAIL J5 4.3 mm in 0.0 mm room; U2 1.6 mm in 0.0 mm room`
    # meant: not that the head is 0 mm above them, but that the head's room
    # there was unstated. Every number below is one cell row of
    # notes/head_clearance_check.py, minimum over the rect.
    ((0.0, 16.0, 14.0, 18.0), 46.0, "grid y 16-18 reads 46, 58, 64, 68, 70, "
                                    "73, 75 over x 0-14"),
    ((14.0, 16.0, 50.0, 18.0), 52.0, "grid y 16-18 reads 52 over x 14-50 "
                                     "(the lens holder)"),
    ((50.0, 16.0, 62.0, 18.0), 61.0, "grid y 16-18 reads 76, 74, 72, 69, 65, "
                                     "61 over x 50-62"),
    ((62.0, 16.0, 65.0, 18.0), 46.0, "grid y 16-18 reads 46 over x 62-65"),
    ((0.0, 18.0, 65.0, 20.0), 44.0, "grid row y 18 reads 44 to 80"),
    ((0.0, 20.0, 65.0, 22.0), 35.0, "grid row y 20 reads 35 to 78"),
    ((0.0, 22.0, 2.0, 24.0), 6.0, "grid y 22-24 reads 6 at x 0-2"),
    ((2.0, 22.0, 60.0, 24.0), 40.0, "grid y 22-24 reads 40 to 76 over x 2-60"),
    ((60.0, 22.0, 62.0, 24.0), 33.0, "grid y 22-24 reads 33 at x 60-62"),
    ((62.0, 22.0, 65.0, 24.0), 6.0, "grid y 22-24 reads 6 at x 62-65"),
    ((4.0, 24.0, 60.0, 26.0), 42.0, "grid y 24-26 reads 42 to 73 over x 4-60"),
    ((4.0, 26.0, 60.0, 28.0), 30.0, "grid y 26-28 reads 30 to 69 over x 4-60"),
    ((4.0, 28.0, 60.0, 30.0), 6.0, "grid y 28-30 reads 6 to 64 over x 4-60"),
]

# ---------------------------------------------------------------------------
# THE CODEC'S NORTH APPROACH (round 5), and why it is drawn here rather than
# searched for.
#
# Four nets arrive at four pins on a 0.5 mm pitch: DOUT at x 53.0, DIN 53.5,
# WCLK 54.0, BCLK 54.5 (read back from the board, out/NUMBERS.md). A 0.6 mm
# via cannot sit inside a 0.5 mm pitch: from its centre to the next track's
# centre it needs 0.30 + 0.20 + 0.075 = 0.575 mm. Rounds 1 to 4 let the router
# pick, and it put i2s3/DIN's via at (53.80, 17.40) -- which covers x 53.50 to
# 54.10 -- across i2s3/WCLK's only escape. WCLK then shipped with ZERO copper
# four rounds in a row, and 5784 join-closer candidates all measured a breach,
# because there was nothing left to measure: the corridor was full.
#
# So NOTHING CHANGES LAYER INSIDE THE PIN ROW. The four tracks leave their
# pads straight, turn outward at I2S_TURN_Y and reach I2S_SPREAD_Y on a
# 0.9 to 1.2 mm pitch, which has room for a via. Every crossing then happens
# above that, at a named place, on B.Cu, one hop each.
#
# The header's own inner pin row is the other hard constraint: its 1.70 mm
# pads sit at x 51.55, 54.09 and 56.63, so F.Cu can pass it only at
# x 52.82 and x 55.36 (0.345 mm each side) or east of 57.76. Two F.Cu
# channels for four nets, so two of them cross on B.Cu.
I2S_TURN_Y = 17.40        # 0.62 mm above the 0.35 mm fan-out comb's end
I2S_SPREAD_Y = 18.90      # the spread is finished here
I2S_LANE = {"i2s3/DOUT": 52.40, "i2s3/DIN": 53.30,
            "i2s3/WCLK": 54.50, "i2s3/BCLK": 55.30}
I2S_CHANNEL = {"i2s3/DOUT": 52.82, "i2s3/DIN": 57.90}
NORTH_PINS = [("i2s3/DOUT", "U5.5"), ("i2s3/DIN", "U5.4"),
              ("i2s3/WCLK", "U5.3"), ("i2s3/BCLK", "U5.2")]
# every net lay_copper() draws end to end, so the router is told not to try
# again. A net whose hand copper the gate REFUSED is taken off this list at
# run time and left to the router, which is the only honest fallback.
HAND_ROUTED = ["i2s3/DOUT", "i2s3/DIN", "i2s3/WCLK", "i2s3/BCLK",
               "HAT:Y1_OUT", "AVDD_3V3", "AIC_RESET", "BMI_SDO2",
               "SPK_P_C", "SPK_N_C", "MIC_RAW"]
# the comb draws a stub per signal pad; on a net whose whole route is already
# drawn from the pad CENTRE the stub ends inside that track and KiCad reports
# it as track_dangling (9 of them in build 12). HAT_1V8 is here for pin 32
# only, and off the router's skip list, because C16, TP1 and U6.5 are its.
U5_NO_FANOUT = tuple(["GND", "HAT_1V8", "i2c3/SDA", "i2c3/SCL"]
                     + HAND_ROUTED)
HDR_MID = 26.50           # F.Cu between the header's two pin rows
BCLK_CORR_Y = 22.30       # the corridor lane, 0.325 mm clear of SDA's via
BCLK_HOP = (48.80, 53.60)  # B.Cu under the 3.3 V trunk exit and DOUT's channel
WCLK_HOP_Y = 19.60        # B.Cu, from WCLK's drop east to its own lane
DIN_HOP = (55.90, 54.70)  # B.Cu at y 21.00, under BCLK's descent
DIN_HOP_Y = 21.00
# ---------------------------------------------------------------------------
# THE LANES (round 2). Round 1 let the router find its own way out of the
# header and it spent 77 signal vias and 82.8 mm of the ground plane doing it
# (notes/05-round1-review.md). This revision draws the crossings itself:
#
#   * the corridor y 21.5-23.4 on F.Cu carries only straight drops out of the
#     header. Nothing runs east-west on F there.
#   * SDA and SCL run EAST on B.Cu in the 0.8 mm band under the inner pin row,
#     where 40 through-hole pads already cut the plane (the layer budget
#     exempts that strip, DESIGN R17).
#   * HAT_3V3's east trunk runs on B.Cu BETWEEN the two pin rows, 0.26 mm
#     wide: the rows are 2.54 mm apart, the pads are 1.7 mm, and JLCPCB's
#     capability page asks 0.28 mm from a through-hole pad to a track
#     (ce-pcb/data/pages/jlcpcb-capabilities.txt), which leaves 0.28 mm.
#     0.26 mm carries 0.90 A at 10 degC (IPC-2221) against tabled loads of
#     about 10 mA (DESIGN R7, revised: the 0.4 mm trunk is not possible there).
#   * the 1.5 mm 5 V run from the module to the header is a wall across the
#     board at y 19.78. SIX nets cross it, each on B.Cu for 2.85 mm between
#     two vias, in one row: HAT_3V3, SDA and SCL at x 8.37-13.45 on their way
#     to the ToF connector and the IMU, and TXEN, TX and RX at x 15.99-19.8 on
#     their way to the bus buffers. Six hops of 2.85 mm is 17.1 mm of the
#     30 mm plane budget, and it is the price of the module sitting in the
#     middle (skeptic S2 option 1).
# ---------------------------------------------------------------------------
WEST_RAIL_Y = 13.10   # the 3.3 V leg west under R15 to C7. Round 4 ran it at
                      # 13.20 and measured 0.150 mm to J5 pad 1 against a
                      # 0.155 mm bound -- inside the rule, but at it, and the
                      # copper audit could not tell that from a breach. 13.10
                      # measures 0.250 mm. R15 pad 2 still sits under it, on
                      # the same net, which is why R15 is where it is.
LANE_SCL = 23.90      # B.Cu, under the inner pin row
LANE_SDA = 23.55
TRUNK_Y = 26.50       # B.Cu, between the two pin rows
TRUNK_W = 0.26
TRUNK_EXIT = 50.28    # between inner pins 33 and 35
V5_RUN_Y = 19.78      # the module's VOUT line
HOP_TOP, HOP_BOT = 21.35, 18.50
DROP = {"HAT_3V3": 9.00, "i2c3/SDA": 10.91, "i2c3/SCL": 13.45,
        "TXEN_GPIO": 15.99, "uart2/TX": 17.26, "uart2/RX": 19.80}

# ---------------------------------------------------------------------------
# THE WEST LANE STACK, DERIVED. Three lanes carry 3.3 V, SDA and SCL from
# their hops west to the ToF connector. Round 2 typed the three y values
# (18.60, 18.225, 17.925) and every one of them was wrong: the SDA lane ran
# 0.275 mm from the 3.3 V hop's via where the rule asks 0.525, and the SCL
# lane came within 0.045 mm of R4's pad. `cepcb.clearaudit` measured all four
# breaches before the router ran (out/hand-copper.log, 2026-09-18).
#
# So the stack is computed here from the same three numbers the rule uses, and
# the room that keeps parts out of it is computed from the stack. Change a
# width or a clearance and both move together.
VIA_D = 0.60          # every hop via on this board
CLR = 0.15            # Default and RAIL netclass clearance, board.rules()
LANE_W = {"HAT_3V3": 0.30, "i2c3/SDA": 0.15, "i2c3/SCL": 0.15}


def west_lanes():
    """(net, drop_x, lane_y, width) per lane, north to south, plus the band.

    Every hop via sits at y = HOP_BOT with a 0.60 mm pad. A lane runs WEST
    from its own drop, so it passes under every via with a smaller x -- and
    all three drops here are east of the ToF connector, so each lane but the
    first passes under the 3.3 V via at x 9.00.

        via to track:   0.60/2 + w/2 + 0.15
        track to track: w1/2 + w2/2 + 0.15

    3.3 V takes HOP_BOT itself: its own via is the one it would have to clear,
    and a net does not clear itself. Round 2 jogged it 0.10 mm north instead,
    which put a 0.30 mm vertical 0.050 mm from the SDA lane.
    """
    order = ["HAT_3V3", "i2c3/SDA", "i2c3/SCL"]
    y = HOP_BOT
    out = [("HAT_3V3", DROP["HAT_3V3"], y, LANE_W["HAT_3V3"])]
    for net in order[1:]:
        w = LANE_W[net]
        from_via = VIA_D / 2.0 + w / 2.0 + CLR
        from_prev = out[-1][3] / 2.0 + w / 2.0 + CLR
        # 0.05 mm of margin on top of the rule, so a 0.1 mm grid snap in a
        # later stage cannot spend the whole allowance
        y = min(HOP_BOT - from_via, out[-1][2] - from_prev) - 0.05
        out.append((net, DROP[net], round(y, 3), w))
    lo = min(r[2] - r[3] / 2.0 for r in out) - CLR
    hi = max(r[2] + r[3] / 2.0 for r in out) + CLR
    return out, (round(lo, 3), round(hi, 3))


WEST_LANES, WEST_BAND = west_lanes()

# copper that is laid by hand after placement needs its path kept clear. None
# of these rectangles may touch U1's courtyard: the 5 V run passes UNDER the
# module by design, and a room that overlaps a fixed 9 mm part fails the room
# check for a reason that is not a defect.
KEEP_CLEAR = [
    ((7.80, 21.45, 58.30, 23.40), "the header corridor: every drop out of the "
                                  "header, and the 3.3 V trunk's exit"),
    ((5.90, 19.00, 8.00, 23.40), "the 5 V lane beside H3 and its bend"),
    ((6.00, 18.80, 22.20, 20.80), "the 5 V run from the bend east to the "
                                  "module (it continues under U1)"),
    # THE BAND COMES FROM THE LANES, not from a typed number. Round 2 wrote
    # 18.30 as the bottom edge while the SCL lane ran at 17.925, so the placer
    # legally put R4 in a band the design then laid copper through, and the
    # lane ended 0.045 mm from R4's pad against a 0.150 mm rule.
    # SPLIT IN TWO IN ROUND 5. One rectangle from x 6.00 covered both J5's
    # courtyard (x 0.65 to 8.45) and U2's (top y 17.70), and a 0.0 mm room is
    # "no part at all", so place/room read FAIL for two parts that are pinned
    # where they are on purpose -- J5 is the part the three lanes END on. The
    # west edge is now 8.55, which is 0.10 mm clear of J5's courtyard and
    # 0.10 mm clear of the 0.40 mm 3.3 V drop at x 9.00, and the east half
    # starts at y 17.75, which is 0.15 mm clear of U2's courtyard.
    ((8.55, WEST_BAND[0], 14.20, 21.45), "the three west lanes (y %.3f to "
                                         "%.3f, derived in west_lanes()) and "
                                         "the drops and hops at x 9.00, 10.91 "
                                         "and 13.45"
                                         % (WEST_BAND[0], WEST_BAND[1])),
    ((14.20, 17.75, 20.30, 21.45), "the drops and hops at x 15.99, 17.26 and "
                                   "19.80 over the 5 V run, and their 0.7 mm "
                                   "tails south of it"),
    ((50.60, 16.90, 55.45, 21.45), "the codec's north approach: the four-way "
                                   "spread comb, the four I2S and clock "
                                   "lanes, SCL, SDA and 3.3 V all arrive "
                                   "here. East edge 55.45 is 0.10 mm clear "
                                   "of Y1's courtyard"),
    ((55.45, 20.60, 58.40, 21.45), "DIN comes down east of Y1 at x 57.90 and "
                                   "crosses back west above it at y 21.00"),
    ((45.00, 8.40, 48.20, 10.40), "the 2.0 mm feed from F1.2 east to C1"),
    ((40.90, 11.20, 42.90, 13.20), "the 2.0 mm feed from F1.2 west to U1's "
                                   "VIN pin"),
]

# ---------------------------------------------------------------------------
# net classes (DESIGN.md section 4, adjusted where noted)
# ---------------------------------------------------------------------------
CLASSES = [
    ("FEED", ["VBAT", "VBAT_F"], 0.30, 2.0,
     "3.95 A at 10 degC rise (IPC-2221, 1 oz outer) against 3.79 A worst "
     "module input (notes/02 section 2)"),
    ("V5", ["V5_HAT"], 0.20, 0.6,
     "0.60 mm is the NARROWEST V5_HAT conductor on this board and therefore "
     "the class number: the lane beside H3 is 0.6 mm on each of two layers "
     "and the pair carries 3.30 A at 10 degC rise (IPC-2221, 1 oz outer) "
     "against the 2.75 A the module's output sees. The trunk from the module "
     "to that lane is 1.5 mm (3.21 A on one layer). Round 3 declared this "
     "class 1.5 and the WIDTHS table 0.6, so the grader read the looser "
     "number and 12.81 mm of 0.6 mm copper passed a 1.5 mm rule unmeasured. "
     "Clearance 0.20 because the lane passes J1.1's pad 0.235 mm away "
     "(skeptic S5)"),
    ("LINK", ["SERVO_V"], 0.25, 1.0,
     "2.39 A at 10 degC against one bench servo's 2.0 A stall (HD p.3/7)"),
    ("TRUNK3V3", ["HAT_3V3"], 0.15, 0.26,
     "0.26 mm is the narrowest HAT_3V3 conductor: its east trunk runs on B.Cu "
     "in the 0.8 mm channel between the header's two pin rows, and JLCPCB's "
     "capability page asks 0.28 mm from a through-hole pad to a track, which "
     "leaves 0.28 mm of channel for a 0.26 mm track. 0.26 mm carries 0.90 A "
     "at 10 degC (IPC-2221) against tabled loads near 10 mA. Everything else "
     "on this net is 0.30 mm and the header drop is 0.40 mm. HAT_3V3 has its "
     "own class BECAUSE of that channel: AVDD_3V3 and HAT_1V8 never enter it "
     "and stay at 0.30 (DESIGN.md R7, revised)"),
    ("RAIL", ["AVDD_3V3", "HAT_1V8"], 0.15, 0.3,
     "1.00 A at 10 degC. DESIGN.md asked 0.4; 0.4 cannot enter the 0.5 mm "
     "pitch LGA/QFN pins with 0.15 clearance on the router's 0.1 grid, and "
     "every tabled load is under 20 mA (DESIGN.md R7)"),
    ("CLOCK", ["HAT:Y1_OUT", "i2s3/BCLK", "i2s3/WCLK"], 0.20, 0.15,
     "clock edges kept 0.20 from neighbours (our practice, DESIGN.md)"),
    ("BUS", ["dxl/DATA", "DATA_BUF"], 0.20, 0.25,
     "leaves the board on a 1.5 m cable (DESIGN.md)"),
    ("AUDIO", ["SPK_P_C", "SPK_N_C", "SPK_P", "SPK_N"], 0.20, 0.25,
     "0.25 mm carries 1.00 A at 10 degC rise against 43 mA into a 32 ohm "
     "bridge load; DESIGN.md asked 0.3 mm, which cannot leave codec pins 19 "
     "and 20 between their neighbours' escapes (0.5 mm pitch, 0.20 mm audio "
     "clearance: 0.3 mm needs 0.51 mm of the 0.50 mm pitch)"),
    ("AUDIO_IN", ["MIC_RAW", "MIC_IN", "MICBIAS"], 0.20, 0.2,
     "microphone path kept 0.20 from digital (our practice, DESIGN.md)"),
    ("GND", ["GND"], 0.15, 0.2,
     "bond stubs 0.2 mm between 0.5 mm pitch pins; the pours keep 0.25 mm by "
     "their own zone clearance"),
]
# the 3.3 V trunk's width is the TRUNK3V3 class's width, and this says so out
# loud rather than trusting two 0.26s four hundred lines apart to stay equal
# one width per net, from the class table and nowhere else. The join closer
# and `widths_from_project()` both read this shape; the pours are left out
# because a pour has no track width.
NET_WIDTHS = {net: w for n, nets, c, w, why in CLASSES
              if n not in ("GND",) for net in nets}
_t3 = [w for n, nets, c, w, why in CLASSES if n == "TRUNK3V3"][0]
if abs(TRUNK_W - _t3) > 1e-9:
    raise SystemExit("TRUNK_W %.3f and the TRUNK3V3 class %.3f disagree; the "
                     "trunk is laid at one and graded at the other"
                     % (TRUNK_W, _t3))

# ---------------------------------------------------------------------------
# parts: ref, footprint, value, (x, y) of the footprint ORIGIN, rotation,
# side, fitted?, note. Connector and module positions are mechanical facts;
# the rest are seeds for connplace.
# ---------------------------------------------------------------------------
R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
PARTS = [
    # header and holes
    ("J1", "Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical",
     "2x20 socket, 2.54 mm, height CANNOT DETERMINE (S3)", None, 0, "bottom",
     True, "Radxa Zero 3W header"),
    ("H1", "MountingHole:MountingHole_2.7mm_M2.5", "M2.5", (3.5, 3.5), 0,
     "top", True, ""),
    ("H2", "MountingHole:MountingHole_2.7mm_M2.5", "M2.5", (61.5, 3.5), 0,
     "top", True, ""),
    ("H3", "MountingHole:MountingHole_2.7mm_M2.5", "M2.5", (3.5, 26.5), 0,
     "top", True, ""),
    ("H4", "MountingHole:MountingHole_2.7mm_M2.5", "M2.5", (61.5, 26.5), 0,
     "top", True, ""),
    # power
    ("U1", "robot_hat_revb:Pololu_D30V30F5_Pins", "Pololu D30V30F5 5 V 3 A",
     (31.5, 10.9), 0, "top", True, "S2 option 1"),
    ("J2", "Connector_Wire:SolderWire-0.75sqmm_1x02_P4.8mm_D1.25mm_OD2.3mm",
     "feed wire pads 0.75 mm2", (43.0, 2.3), 0, "top", True, ""),
    ("F1", "Fuse:Fuse_1812_4532Metric", "Littelfuse 1812L260/16", (43.0, 7.3),
     90, "top", True, ""),
    ("C1", "Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D",
     "100uF 25V polymer (part number open, S18)", (45.9, 14.9), 90, "top",
     True, "moved 2.2 mm west of round 1: x 48.3 to 50.0 is the codec zone's "
           "west approach"),
    ("C2", "Capacitor_SMD:C_1206_3216Metric", "10uF 25V X7R", (42.0, 15.6), 90,
     "top", True, "north of the VBAT_F run at y 12.16, which needs the whole "
                  "2.0 mm width between U1's pin column and F1"),
    # servo bus
    ("J3", "robot_hat_revb:AMP_CT_292133-3_Vertical", "TE 292133-3 head string",
     (9.65, 4.95), 0, "top", True, ""),
    ("J4", "robot_hat_revb:AMP_CT_292133-3_Vertical", "TE 292133-3 bench",
     (15.95, 4.95), 0, "top", True, ""),
    ("U2", "Package_TO_SOT_SMD:SOT-23-5", "SN74LVC1G126DBV", (18.6, 15.85), 0,
     "top", True, "TX driver: pin 2 sits 0.2 mm from the TX drop at x 17.26. "
     "0.15 mm south of round 4, so its courtyard (top 17.55) clears the "
     "hop band's 17.75 mm floor: at y 16.0 it entered a 0.0 mm keep-clear "
     "room and place/room read FAIL"),
    ("U3", "Package_TO_SOT_SMD:SOT-23-5", "SN74LVC1G125DBV", (18.6, 11.5), 0,
     "top", True, "RX buffer: pin 4 sits under the RX drop at x 19.8"),
    ("C4", C0402, "100nF", (21.3, 16.9), 90, "top", True, "1.6 mm from U2.5"),
    ("C5", C0402, "100nF", (21.3, 12.4), 90, "top", True, "1.6 mm from U3.5"),
    ("R1", R0402, "10k", (15.5, 9.5), 0, "top", True, "DATA pull-up"),
    ("R7", R0402, "1k DNF (auto mode)", (15.5, 10.6), 0, "top", False,
     "S8 auto-mode pull-up, parallel to R1"),
    ("R6", R0402, "0R", (13.5, 9.5), 90, "top", True, "S4 series"),
    ("D1", "Diode_SMD:D_SOD-323", "5V1 zener (PUB D4, LCSC C151348)",
     (11.3, 9.5), 90, "top", True, "S4 clamp"),
    ("R2", R0402, "10k", (15.7, 13.7), 0, "top", True, "TXEN pull-down"),
    ("R3", R0402, "10k", (21.3, 10.5), 90, "top", True, "RX pull-up"),
    ("JP1", "Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm",
     "bridged 1-2 (GPIO TXEN)", (14.5, 14.6), 90, "top", True,
     "pad 1 is 1.6 mm from the TXEN drop at x 15.99"),
    ("Q1", "Package_TO_SOT_SMD:SOT-23", "MMBT3906", (11.4, 15.5), 0, "top",
     True, "S8 fitted"),
    ("R4", R0402, "10k", (11.4, 13.4), 0, "top", True, "S8 fitted"),
    ("R5", R0402, "20k", (12.6, 17.0), 0, "top", True, "S8 fitted"),
    # I2C devices
    ("J5", "Connector_JST:JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical",
     "JST BM04B-SRSS-TB ToF", (4.55, 15.6), 0, "top", True,
     "S9: at the left edge, between the 5 V run and U4's decoupling cap"),
    ("R12", R0402, "10k DNF", (10.9, 17.1), 90, "top", False,
     "S11, 0.6 mm below the SDA lane it would pull up"),
    ("R13", R0402, "10k DNF", (13.45, 17.1), 90, "top", False, "S11"),
    ("U4", "Package_LGA:Bosch_LGA-16_4.5x3mm_P0.5mm_LayoutBorder7x1y_"
     "ClockwisePinNumbering", "BMI088", (4.0, 9.6), 0, "top", True,
     "the west zone stacks H1's screw room, C7, U4, C6 and J5 in 12.5 mm: "
     "each 0402 has to sit beyond the pin row it decouples, and pin 3 (VDD, "
     "north row) can only be reached from the north"),
    ("C6", C0402, "100nF", (7.1, 11.9), 270, "top", True,
     "2.21 mm from pin 7 (VDDIO). It cannot decouple pin 3 instead: the only "
     "spot within 3 mm of that pad is the 1.0 mm strip between U4 and J5, and "
     "the 3.3 V rail that feeds pins 3 and 7 needs it"),
    ("C7", C0402, "100nF", (3.3, 6.95), 0, "top", True,
     "VDDIO: 2.17 mm south-west of pin 11, between U4 and H1's screw room"),
    ("R15", R0402, "0R", (1.25, 12.8), 90, "top", True,
     "S1 SDO1 to 3.3 V: its 3.3 V pad sits under the west leg of the rail"),
    # R16 STAYS HERE AND THE STRAP IS NOW DRAWN BY HAND (round 5). Every
    # other spot was measured and refused: south of U4 the 1.30 mm band
    # between H1's courtyard (top 6.45) and U4's (bottom 7.75) is taken by C7
    # and by C7's own ground via, and east of U4 the whole of x 6.50-12.80,
    # y 0.50-8.80 is J3's courtyard. So the position is kept and the route is
    # laid before the router, in lay_copper(), which is what was missing:
    # the router put the SDA and SCL vias in the only corridor first and then
    # 5800 join-closer candidates all measured a breach (notes/08).
    ("R16", R0402, "0R", (7.1, 9.9), 90, "top", True, "S1 SDO2 to GND"),
    # codec, clock, 1.8 V, audio
    ("U5", "Package_DFN_QFN:Texas_RHB0032E_VQFN-32-1EP_5x5mm_P0.5mm_"
     "EP3.45x3.45mm", "TLV320AIC3104IRHB", (53.25, 13.55), 270, "top", True,
     "shifted 0.05 mm off rev A's round number so that every pin's escape "
     "line lands ON the router's 0.1 mm grid. A 0.5 mm pitch pin at x 51.95 "
     "forces a 0.3 mm rail 0.05 mm off centre, which leaves 0.39 mm against "
     "the 0.44 mm it needs, and builds 1 to 5 of round 2 reported 'no legal "
     "path' out of pins 7, 18 and 19"),
    ("Y1", "Oscillator:Oscillator_SMD_Abracon_ASDMB-4Pin_2.5x2.0mm",
     "YXC OT3EL89CJI-111YLC-12M", (56.6, 18.4), 0, "top", True, ""),
    ("C17", C0402, "100nF", (58.13, 16.30), 270, "top", True,
     "Y1 VDD, 1.5 mm from Y1.4: the only spot within 3 mm of it that J6, the "
     "codec and the I2S drops leave free"),
    ("U6", "Package_TO_SOT_SMD:TSOT-23-5", "TLV70018DDC", (53.0, 5.3), 0,
     "top", True, "0.25 mm below the codec's south row of six"),
    # 50.35: C15 has to sit in the 1.160 mm gap between J2's courtyard
    # (right edge x 49.745) and U6's (left edge x 50.905) and its own
    # courtyard is 1.010 mm wide, so there are 0.150 mm of slack in total.
    # At 50.0 it touched J2, at 50.5 it touched U6 at exactly 0.00000 mm --
    # measured with the same polygon code the copper audit uses. 50.35 leaves
    # 0.200 mm to J2 and 0.150 mm to U6.
    ("C15", C0402, "1uF", (50.35, 5.0), 270, "top", True, "LDO in"),
    ("C16", C0402, "1uF", (55.7, 5.3), 270, "top", True, "LDO out"),
    ("TP1", "TestPoint:TestPoint_Pad_D1.0mm", "HAT_1V8", (57.4, 5.5), 0, "top",
     True, ""),
    ("FB1", "Inductor_SMD:L_0402_1005Metric", "600R@100MHz 1.3A (LCSC C76884)",
     (57.3, 8.30), 90, "top", True, "S13 our practice"),
    ("C20", C0402, "1uF", (56.1, 8.30), 270, "top", True, "AVDD_3V3 bulk"),
    ("C14", "Capacitor_SMD:C_1206_3216Metric", "10uF 10V X7R", (52.5, 2.2), 0,
     "top", True, "HAT_3V3 bulk. The zone's west approach (x 43 to 48) is "
     "C1's and the north is the I2S corridor, so the bulk cap sits in the "
     "free bottom band"),
    ("C10", C0402, "100nF", (49.10, 15.60), 270, "top", True, "IOVDD pin 7"),
    ("C11", C0402, "100nF", (51.3, 8.30), 270, "top", True,
     "the codec's south row of six: 1.2 mm apart in x and 0.18 mm below the "
     "fan-out stubs, because a 0402 pad on the 0.5 mm pin pitch comes within "
     "0.12 mm of the neighbouring pin's escape"),
    ("C12", C0402, "100nF", (54.9, 8.30), 270, "top", True, "DRVDD pin 24"),
    ("C8", C0402, "100nF", (57.02, 11.30), 270, "top", True,
     "AVDD pin 25. THE WHOLE x 56.85 COLUMN MOVED 0.17 mm EAST IN ROUND 5: "
     "the codec's east pins fan out to x 56.48 and a 0402 pad edge at "
     "56.57 left 0.09 mm against a 0.15 mm rule, so pin 31's escape could "
     "not be laid at all and AIC_RESET shipped open for four rounds. "
     "56.38 (U5 courtyard) to 58.755 (J6 courtyard) is 2.375 mm for two "
     "0.94 mm courtyards; 57.02 and 58.13 leave 0.18, 0.18 and 0.155 mm"),
    ("C13", C0402, "100nF", (57.02, 15.30), 270, "top", True, "DVDD pin 32"),
    ("R14", R0402, "10k", (58.13, 13.30), 90, "top", True, "reset RC"),
    ("C19", C0402, "100nF", (57.02, 13.30), 270, "top", True, "reset RC"),
    ("R8", R0402, "12R", (52.5, 8.30), 270, "top", True,
     "S6. 0402, not 0603: 43 mA into a 32 ohm bridge load is 22 mW against "
     "the 0402's 62 mW, and two 1.5 mm 0603 bodies cannot sit under two pins "
     "0.5 mm apart"),
    ("R9", R0402, "12R", (53.7, 8.30), 270, "top", True, "S6"),
    ("R10", R0402, "2.2k", (48.90, 11.30), 270, "top", True, "electret bias"),
    ("C18", C0402, "1uF", (48.90, 13.30), 270, "top", True, "mic coupling"),
    ("J6", "Connector_JST:JST_PH_B5B-PH-K_1x05_P2.00mm_Vertical",
     "JST B5B-PH-K audio", (61.3, 19.0), 270, "top", True, ""),
]

# board nets beyond the netlist: (net, pins...)
BOARD_NETS = [
    ("V5_HAT", "J1.4", "U1.VOUT"),
    ("GND", "J1.9", "J1.14", "J1.20", "J1.25", "J1.30", "J1.34", "J1.39",
     "U1.GND1", "U1.GND2", "C1.2", "C2.2", "J3.3", "J4.3", "U2.3", "U3.3",
     "C4.2", "C5.2", "R2.2", "R5.2", "D1.2", "J5.MP", "U4.2", "U4.4", "U4.6",
     "R16.2", "C6.2", "C7.2", "U5.17", "U5.21", "U5.26", "U5.33", "U6.2",
     "C15.2", "C16.2", "C17.2", "C20.2", "C14.2", "C10.2", "C11.2", "C12.2",
     "C8.2", "C13.2", "C19.2"),
    ("VBAT", "F1.1"),
    ("VBAT_F", "F1.2", "C1.1", "C2.1", "U1.VIN"),
    ("SERVO_V", "J3.2", "J4.2"),
    ("dxl/DATA", "J3.1", "J4.1", "R6.2", "D1.1"),
    ("DATA_BUF", "U2.4", "U3.2", "R6.1", "R1.1", "R7.1"),
    ("HAT_3V3", "U2.5", "U3.5", "C4.1", "C5.1", "R1.2", "R7.2", "R3.2", "Q1.2",
     "R12.2", "R13.2", "U4.7", "U4.14", "R15.2", "C6.1", "C7.1", "C10.1",
     "C14.1", "FB1.1", "U6.1", "U6.3", "C15.1", "C17.1", "R14.1", "U4.3"),
    ("TXEN_GPIO", "J1.7", "JP1.1"),
    ("TXEN", "JP1.2", "U2.1", "U3.1", "R2.1"),
    ("TXEN_AUTO", "JP1.3", "Q1.3", "R5.1"),
    ("Q1_B", "Q1.1", "R4.2"),
    ("uart2/TX", "U2.2", "R4.1"),
    ("uart2/RX", "U3.4", "R3.1"),
    ("i2c3/SDA", "R12.1"),
    ("i2c3/SCL", "R13.1"),
    ("BMI_SDO1", "U4.15", "R15.1"),
    ("BMI_SDO2", "U4.10", "R16.1"),
    ("AVDD_3V3", "FB1.2", "U5.18", "U5.24", "U5.25", "C20.1", "C11.1",
     "C12.1", "C8.1"),
    ("HAT_1V8", "U6.5", "C16.1", "C13.1", "TP1.1"),
    ("AIC_RESET", "U5.31", "R14.2", "C19.1"),
    ("SPK_P_C", "U5.19", "R8.1"),
    ("SPK_N_C", "U5.20", "R9.1"),
    ("SPK_P", "R8.2"),
    ("SPK_N", "R9.2"),
    ("MICBIAS", "U5.15", "R10.1"),
    ("MIC_RAW", "R10.2", "C18.1"),
    ("MIC_IN", "U5.16", "C18.2"),
]

NETLIST_REFS = {"codec": "U5", "bmi088": "U4", "bmi088.gyro": "U4",
                "tof": "J5", "battery": "J2", "speaker": "J6", "mic": "J6",
                "hat": "J1", "hat_y1": "Y1"}
NETLIST_PINS = {
    "U5": {"GND": "6", "IOVDD": "7", "DVDD": "32", "SDA": "9", "SCL": "8",
           "MCLK": "1", "BCLK": "2", "WCLK": "3", "DIN": "4", "DOUT": "5"},
    "U4": {"GND": "2", "VDD": "3", "VDDIO": "11", "SDA": "9", "SCL": "8"},
    "J5": {"GND": "1", "3V3": "2", "SDA": "3", "SCL": "4"},
    "J2": {"BAT+": "1", "BAT-": "2"},
    "J6": {"SPK+": "4", "SPK-": "5", "GND": "3", "MIC": "2", "BIAS": "1"},
    "J1": {"GND": "6", "UART2_TX": "8", "UART2_RX": "10", "I2C3_SDA": "3",
           "I2C3_SCL": "5", "I2S3_SCLK": "12", "I2S3_LRCK": "35",
           "I2S3_SDO": "40", "I2S3_SDI": "38", "V5_OUT": "2", "V3V3_IN": "1"},
    "Y1": {"GND": "2", "VDD": "4", "TRISTATE": "1", "OUT": "3"},
}
HAT_ON_OTHER_PADS = {
    "VBAT": "J2.1", "SERVO_V": "J3.2", "DXL_DATA": "J3.1", "J5_3V3": "J5.2",
    "V1V8_OUT": "TP1.1", "SPK+": "J6.4", "SPK-": "J6.5", "MIC_IN": "J6.2",
    "MICBIAS": "J6.1",
}
CODEC_AVDD_WHY = ("codec AVDD sits behind FB1 on AVDD_3V3 (board-only, our "
                  "practice, skeptic S13); pin 25 is bound to AVDD_3V3 by the "
                  "board, not to the netlist's HAT_3V3")

# currents for the meter and the report (mA, cite)
CURRENTS = {
    "VBAT": (3790, "notes/02-revb-requirements.md section 2: 4 A out, 80 %, "
                   "6.6 V pack"),
    "VBAT_F": (3790, "same"),
    "V5_HAT": (2750, "DESIGN.md R6: F1 hold 2.60 A at 20 degC, at 5 V"),
    "SERVO_V": (2000, "research/hd1910-servo-2026-09-17 HD p.3/7: 2 A stall "
                      "at 7.4 V, one bench servo"),
}
DECOUPLING = [("C4", "U2.5"), ("C5", "U3.5"), ("C6", "U4.7"), ("C7", "U4.11"),
              ("C10", "U5.7"), ("C11", "U5.18"), ("C12", "U5.24"),
              ("C8", "U5.25"), ("C13", "U5.32"), ("C15", "U6.1"),
              ("C16", "U6.5"), ("C17", "Y1.4")]
DECOUPLE_MAX = 3.0
DECOUPLE_WHY = ("DESIGN.md section 3: every decoupling cap within 3.0 mm, pad "
                "centre to pin centre. Our practice; no fetched datasheet "
                "states a distance")

HEIGHTS_CITED = {
    "U1": (9.0, "Pololu 4892 product page (ce-parts/buck-module-d30v30f5/docs/"
                "pololu-4892-product-page.html): 17.8 x 20.3 x 9 mm without "
                "headers"),
    "J3": (6.8, "TE drawing 292133 rev P section E-E: 6.8 above board "
                "(notes/02 section 1)"),
    "J4": (6.8, "same"),
    "J2": (2.3, "KiCad footprint name: wire OD 2.3 mm; a soldered and bent "
                "wire is taller, CANNOT DETERMINE"),
    "H1": (0.0, "a hole"), "H2": (0.0, "a hole"), "H3": (0.0, "a hole"),
    "H4": (0.0, "a hole"),
    "TP1": (0.035, "a bare copper pad"),
    "JP1": (0.035, "a solder jumper is bare copper pads"),
    "Y1": (1.0, "ce-parts/microduck-public-hat-y1/docs/SOURCE-FACTS.json "
                "height_max_mm 1.0 (YSO110TR family drawing)"),
}


# ---------------------------------------------------------------------------
def ipc(width):
    return ipc2221_amps(width)


def pad(b, pin):
    return b.pad_xy(pin)


def orient_j1(b):
    """Put J1 on the bottom with pin 1 at PIN1, pin 2 at +y and pin 3 at +x,
    by trying each rotation and reading the pads back. Refuses anything else."""
    import pcbnew
    fpid = [p for p in PARTS if p[0] == "J1"][0][1]
    for rot in (0, 90, 180, 270):
        fp = b.place("J1", fpid, at=PIN1, rot=rot, side="bottom",
                     anchor="origin")
        p1, p2, p3 = pad(b, "J1.1"), pad(b, "J1.2"), pad(b, "J1.3")
        # the origin is pin 1 before the flip; move pin 1 onto PIN1
        dx, dy = PIN1[0] - p1[0], PIN1[1] - p1[1]
        pos = fp.GetPosition()
        fp.SetPosition(pcbnew.VECTOR2I(int(pos.x + dx * 1e6),
                                       int(pos.y - dy * 1e6)))
        p1, p2, p3 = pad(b, "J1.1"), pad(b, "J1.2"), pad(b, "J1.3")
        p40 = pad(b, "J1.40")
        ok = (abs(p2[0] - PIN1[0]) < 0.01 and abs(p2[1] - PIN1[1] - 2.54) < 0.01
              and abs(p3[0] - PIN1[0] - 2.54) < 0.01 and abs(p3[1] - PIN1[1])
              < 0.01 and abs(p40[0] - 56.63) < 0.01 and
              abs(p40[1] - 27.77) < 0.01)
        if ok:
            return rot, (p1, p2, p40)
        b._pcb.Remove(fp)
        del b.refs["J1"]
        del b.fpids["J1"]
    raise SystemExit("J1: no rotation on the bottom face gives pin 1 at %s, "
                     "pin 2 above it and pin 40 at (56.63, 27.77)" % (PIN1,))


def bmi088_addresses(b):
    """Derive the BMI088 I2C addresses from the copper: follow U4.15 (SDO1)
    and U4.10 (SDO2) through any 0 ohm link to a supply net. Bosch
    BST-BMI088-DS000-19 p.48: SDO1 GND -> accel 0x18, VDDIO -> 0x19; SDO2
    GND -> gyro 0x68, VDDIO -> 0x69."""
    def supply(pin):
        net = b.pad(pin).GetNetname()
        seen = {net}
        for _ in range(3):
            if net in ("GND", "HAT_3V3"):
                return net
            nxt = None
            for ref, fp in b.refs.items():
                val = fp.GetValue()
                if not val.startswith("0R"):
                    continue
                nets = [p.GetNetname() for p in fp.Pads()]
                if net in nets and len(nets) == 2:
                    other = nets[1] if nets[0] == net else nets[0]
                    if other not in seen:
                        nxt = other
            if nxt is None:
                return net
            seen.add(nxt)
            net = nxt
        return net
    s1, s2 = supply("U4.15"), supply("U4.10")
    accel = {"GND": "0x18", "HAT_3V3": "0x19"}.get(s1)
    gyro = {"GND": "0x68", "HAT_3V3": "0x69"}.get(s2)
    return accel, gyro, s1, s2


def check_addresses(b, verbose=True):
    accel, gyro, s1, s2 = bmi088_addresses(b)
    want = set()
    for n in _net.bmi088_views(_net.N.part("bmi088")):
        for need in n.requires:
            if getattr(need, "address", None):
                want.add(need.address)
    rows = []
    rows.append(("bmi088 accel from SDO1 strap", accel,
                 "PASS" if accel in want else "FAIL",
                 "SDO1 reaches %s; netlist asserts %s" % (s1, sorted(want))))
    rows.append(("bmi088 gyro from SDO2 strap", gyro,
                 "PASS" if gyro in want else "FAIL",
                 "SDO2 reaches %s" % s2))
    codec = "0x18"   # TLV320AIC3104 fixed, ce-parts/tlv320aic3104 i2c_address
    clash = codec in (accel, gyro)
    rows.append(("i2c3 address clash with codec 0x18", None,
                 "FAIL" if clash else "PASS",
                 "accel %s gyro %s codec %s tof 0x29" % (accel, gyro, codec)))
    if verbose:
        for r in rows:
            print("  %-38s %-5s %s  %s" % (r[0], r[1], r[2], r[3]))
    return rows


# ---------------------------------------------------------------------------
def build(self_test=None, do_fab=True, sweeps=None):
    t0 = time.time()
    b = Board(NAME, outline=outline(), layers=2,
              title="microduck head board rev B")
    b.thickness(1.6, why="JLCPCB 2-layer standard, DESIGN.md R3")
    b.rules(clearance=0.15, track=0.15, via=0.6, via_drill=0.3,
            min_track=0.15, hole_clearance=0.25,
            why="JLCPCB 2-layer 1 oz (ce-cad fab_rules.json jlcpcb_2l_standard:"
                " 0.10 track/space, 0.30 via drill); our defaults sit above it")
    ds = b._pcb.GetDesignSettings()
    for attr in ("m_TentViasFront", "m_TentViasBack"):
        if hasattr(ds, attr):
            setattr(ds, attr, True)
    b.board_rules("JLCPCB capability page (ce-pcb/data/pages/"
                  "jlcpcb-capabilities.txt): copper to routed edge 0.2 mm (we "
                  "keep 0.3), 'Minimum text height 40 mil (1.0mm)' and "
                  "'Minimum Line Width 0.15mm' for the legend, via hole to "
                  "hole 0.2 mm (we keep 0.25)",
                  min_copper_edge_clearance=0.3,
                  min_text_height=1.0, min_text_thickness=0.15,
                  min_hole_to_hole=0.25)

    rot, (p1, p2, p40) = orient_j1(b)
    print("  J1 on the bottom, rot %d: pin1 %s pin2 %s pin40 %s" %
          (rot, p1, p2, p40))
    for ref, fpid, val, at, r, side, fitted, note in PARTS:
        if ref == "J1":
            continue
        if self_test == "u1-under-shelf" and ref == "U1":
            at = (15.8, 11.0)
        fp = b.place(ref, fpid, at=at, rot=r, side=side, value=val,
                     anchor="origin", note=note)
        if not fitted:
            try:
                fp.SetDNP(True)
                fp.SetExcludedFromBOM(True)
                fp.SetExcludedFromPosFiles(True)
            except AttributeError:
                pass
    b.refs["J1"].SetValue([p for p in PARTS if p[0] == "J1"][0][2])

    # orientation of polarised two-pad parts, read back
    def lower_first(ref, a, c):
        if pad(b, a)[1] > pad(b, c)[1]:
            fp = b.component(ref)
            fp.SetOrientationDegrees(fp.GetOrientationDegrees() + 180)
    lower_first("F1", "F1.1", "F1.2")        # J2 below, VIN above
    lower_first("C1", "C1.1", "C1.2")        # + pad down, toward F1.2
    lower_first("C2", "C2.1", "C2.2")
    # J6: pin 1 at the bottom (mic pins low, speaker pins high), courtyard
    # against the right edge
    if pad(b, "J6.1")[1] > pad(b, "J6.5")[1]:
        fp = b.component("J6")
        fp.SetOrientationDegrees(fp.GetOrientationDegrees() + 180)
    import pcbnew
    j6 = b.component("J6")
    j6.BuildCourtyardCaches()
    bb = j6.GetCourtyard(pcbnew.F_CrtYd).BBox()
    shift_x = 64.3 - bb.GetRight() / 1e6
    shift_y = 9.0 - pad(b, "J6.1")[1]          # pin 1 at y 9.0: courtyard
    pos = j6.GetPosition()                      # clears H2 (top 6.45)
    j6.SetPosition(pcbnew.VECTOR2I(int(pos.x + shift_x * 1e6),
                                   int(pos.y - shift_y * 1e6)))
    # codec: the I2S pins (2-5) must face the header. Read the pads back and
    # turn the part until pin 5 is on the top row and pin 1 right of pin 8.
    u5 = b.component("U5")
    for _k in range(4):
        if pad(b, "U5.5")[1] > pad(b, "U5.16")[1] + 3 and \
                pad(b, "U5.1")[0] > pad(b, "U5.8")[0]:
            break
        u5.SetOrientationDegrees(u5.GetOrientationDegrees() + 90)
    else:
        raise SystemExit("U5: no rotation puts the I2S pins toward J1")
    # Y1 beside pin 1 (MCLK), OUT pad toward the pin, outside the I2S channel
    y1 = b.component("Y1")
    m1 = pad(b, "U5.1")
    y1.SetOrientationDegrees(180)
    pos = y1.GetPosition()
    # 3.06 mm north of MCLK instead of 2.25: Y1 is 2.95 mm tall and C17 has to
    # fit between it and the codec to stay within 3 mm of Y1's VDD pad, and
    # DIN has to cross back west between Y1 and the corridor.
    want = (m1[0] + 2.05, m1[1] + 3.06)
    y1.SetPosition(pcbnew.VECTOR2I(int(want[0] * 1e6),
                                   int(b._y(want[1]) * 1e6)))

    # -- connectivity ------------------------------------------------------
    d = _net.electrical_design_revb()
    b.bind(d, refs=NETLIST_REFS, pins=NETLIST_PINS, strict=False)
    for net, *pins in BOARD_NETS:
        b.net(net, *pins)
    # pads that share one number: J5's two anchors, the codec's exposed pad
    # and its nine thermal-via pads. pad() returns the first; set them all.
    for ref, num in (("J5", "MP"),):
        for q in b.component(ref).Pads():
            if q.GetNumber() == num:
                q.SetNet(b._nets["GND"])
    if self_test == "sdo1-to-gnd":
        # the rev A / DESIGN.md R11 mistake, on purpose
        u = b.pad("U4.15")
        u.SetNet(b._nets["GND"])
        r15 = b.pad("R15.1")
        r15.SetNet(b._nets["GND"])
    unbound = resolve_unbound(b)
    addr = check_addresses(b)
    if self_test == "sdo1-to-gnd":
        return b, {"addresses": addr}

    for name, nets, clr, width, why in CLASSES:
        b.netclass(name, nets, clearance=clr, track=width, why=why)

    # -- placement ---------------------------------------------------------
    p = ConnPlacer(b)
    fixed = ["J1", "H1", "H2", "H3", "H4", "U1", "J2", "F1", "C1", "C2", "J3",
             "J4", "J5", "J6", "U4", "U5", "Y1", "C17", "JP1", "U2", "U3",
             "C6", "C7", "R15", "R16",
             "C8", "C10", "C11", "C12", "C13", "C14", "C15", "C16", "C18",
             "C19", "C20", "FB1", "R8", "R9", "R10", "R14", "TP1", "U6"]
    # EVERY PART HERE IS PINNED, AND ROUND 4 MEASURED THE ALTERNATIVE.
    # Four joins end at a pin that nothing could reach (AVDD_3V3 at U5.18,
    # AIC_RESET at U5.31, BMI_SDO2 at U4.10, i2s3/WCLK at U5.3), and the
    # obvious remedy is to let the placer move the part on the other end.
    # Builds 4, 5 and 6 did exactly that, with R16, C11, C19 and R14
    # unpinned, and all three were worse than build 3:
    #   build 4  R16 + C11 + C19 free, 1.2 mm comb: unrouted 4 -> 5, and the
    #            placer put R16 where C7's ground via and the 3.3 V diagonal
    #            go: 7 gate breaches, 2 KiCad clearance errors, 1 hole
    #            clearance, a BMI_SDO2-to-HAT_3V3 short, 2 solder-mask bridges
    #   build 5  C11 + C19 + R14 free, 0.9 mm comb: AVDD_3V3 closed, but
    #            i2s3/DIN and MIC_IN went open. unrouted 5, DRC errors 0
    #   build 6  C11 + C19 + R14 free, 0.35 mm comb: unrouted 6, and a GND
    #            fill island came back
    # The placer legalises against courtyards and declared rooms; the west
    # zone's copper is laid AFTER it and it cannot see any of it. A part
    # beside hand-laid copper stays where the copper was drawn for it, and
    # the four joins stay open and named in the report.
    u5.BuildCourtyardCaches()
    cb5 = u5.GetCourtyard(pcbnew.F_CrtYd).BBox()
    ux0, ux1 = cb5.GetLeft() / 1e6, cb5.GetRight() / 1e6
    uy0, uy1 = b._y(cb5.GetBottom() / 1e6), b._y(cb5.GetTop() / 1e6)
    # 0.3 mm escape ring, WEST ONLY. Round 1 used 0.8 mm on all four sides and
    # pushed C8 6.24 mm from codec pin 25; build 1 of round 2 kept a 0.5 mm
    # ring on the south side and legalize moved every decoupling cap off the
    # pin it serves. On the south, east and north the fan-out stubs themselves
    # (0.6 mm past the pad) hold the room, and the caps sit just beyond them.
    KEEP_CLEAR.append(((ux0 - 0.3, uy0, ux0, uy1),
                       "0.3 mm escape ring west of the codec: pins 9 to 16 "
                       "fan out through it"))
    p.fixed(*fixed, why="set by the header, the holes, the head's room grid "
                        "or where a cable meets the board (README)")
    p.ignore("GND", why="poured on both layers; its ratsnest is not copper")
    for n in ("V5_HAT", "VBAT", "VBAT_F", "SERVO_V"):
        p.ignore(n, why="laid by hand between fixed parts")
    for n in ("i2s3/BCLK", "i2s3/WCLK", "i2s3/DIN", "i2s3/DOUT", "HAT:Y1_OUT"):
        p.weight(n, 2.0, why="clock and I2S: shortest first (task order)")
    for n in ("SPK_P_C", "SPK_N_C", "MIC_IN", "MIC_RAW", "MICBIAS"):
        p.weight(n, 1.5, why="analogue audio: short and away from digital")
    for cap, pin in DECOUPLING:
        p.couple(cap, pin, DECOUPLE_MAX,
                 why="the meter's decoupling limit, so the placer's own "
                     "verdict and the meter's agree",
                 hard_max=DECOUPLE_MAX)
    # the parts that wandered in round 1, tied to the pin they serve
    for ref, pin, mx in (("R8", "U5.19", 3.0), ("R9", "U5.20", 3.0),
                         ("C18", "U5.16", 3.0),
                         ("R14", "U5.31", 3.0), ("C19", "U5.31", 4.0),
                         ("FB1", "U5.25", 4.0), ("C20", "U5.24", 4.0)):
        p.couple(ref, pin, mx,
                 why="round 1 let this part drift (notes/05): U6 ended 38.5 mm "
                     "of copper from the 1.8 V pin it feeds, R10 sat 11 mm "
                     "from the microphone pad, and the audio nets wandered "
                     "round the codec with 10 vias",
                 hard_max=mx)
    for ref, fp in sorted(b.refs.items()):
        if ref in HEIGHTS_CITED:
            p.height(ref, *HEIGHTS_CITED[ref])
        else:
            mh = model_height(fp)
            if mh:
                p.height(ref, *mh)
    for rect, mh, why in ROOMS:
        p.room(rect, mh, why=why)
    for rect, why in KEEP_CLEAR:
        p.room(rect, 0.0, why="keep clear for copper: " + why)
    verdict, rows = p.verify()
    if self_test in ("u1-under-shelf", "place-baseline"):
        return b, {"place": rows}
    p.legalize()
    # THE SEED THIS BOARD HAS INSTEAD OF A RANDOM SEED: a sweep count.
    # `improve(seconds=...)` stops mid-sweep at whichever part the machine
    # reached, so round 3's build was a random process with no seed and its
    # numbers moved by more than any fix it claimed: 161 vs 164 vias, 810.3 vs
    # 795.5 mm of track, worst detour 3.77 vs 3.20, ten minutes apart from the
    # same source. PLACE_SWEEPS is printed into NUMBERS.md and ORDER-NOTES.txt
    # so any number in this package can be reproduced by name.
    res = p.improve(sweeps=sweeps or PLACE_SWEEPS)
    print(p.report())
    pverdict, prows = p.verify()
    for n, v, w in prows:
        print("  place %-26s %-17s %s" % (n, v or "report", str(w)[:120]))

    # -- copper this design lays itself ------------------------------------
    plan = RoutePlan(b, grid=0.1, safety=0.04, edge_clearance=0.3)
    gate = CopperGate(b, strict=False)
    hand = lay_copper(b, plan, gate)
    ep = b.pad_xy("U5.33")
    gate.because("the codec's exposed pad: its own vias in line with the "
                 "ground pins, and the four ground pins running into it "
                 "(SLAS510G: 'Connect device thermal pad to DRVSS')")
    # THE EXPOSED PAD'S VIAS ARE PLACED IN LINE WITH THE GROUND PINS.
    # Round 1 put four in the corners at +/-0.9 mm: the pad's own centre was
    # then 1.27 mm from a layer change and pins 6, 21 and 26 were 1.47 to
    # 1.55 mm from one, against DESIGN R17's 1.0 mm. One via in the centre,
    # one at the inner end of each ground pin's stub, one to spread the heat.
    gate.via("GND", ep, drill=0.3, size=0.6)
    gate.via("GND", (ep[0] - 1.1, ep[1] - 1.3), drill=0.3, size=0.6)
    for n in (6, 21, 26):
        q = pad(b, "U5.%d" % n)
        dx, dy = q[0] - ep[0], q[1] - ep[1]
        if abs(dx) > abs(dy):
            gate.via("GND", (ep[0] + (1.35 if dx > 0 else -1.35), q[1]),
                  drill=0.3, size=0.6)
        else:
            gate.via("GND", (q[0], ep[1] + (1.35 if dy > 0 else -1.35)),
                  drill=0.3, size=0.6)
    # the codec's four ground pins run straight into the exposed pad
    # (SLAS510G: 'Connect device thermal pad to DRVSS'), as rev A did
    for n in (6, 21, 26):
        q = pad(b, "U5.%d" % n)
        dx, dy = q[0] - ep[0], q[1] - ep[1]
        if abs(dx) > abs(dy):          # side column: run along x
            end = (ep[0] + (1.3 if dx > 0 else -1.3), q[1])
        else:                          # top or bottom row: run along y
            end = (q[0], ep[1] + (1.3 if dy > 0 else -1.3))
        gate.track("GND", [q, end], width=0.2)

    print(gate.report())
    if self_test == "hand-copper":
        # THE FAST LOOP. The router is 200 of this build's 255 seconds, and
        # none of it changes a hand-typed coordinate. This stops here, so a
        # lane can be re-spaced and re-measured in the time one build takes.
        rows = conflicts(b)
        print(ca_table(rows, 60))
        return b, {"gate": gate.rows(), "conflicts": [c.row() for c in rows],
                   "hand": hand}

    # -- routing -----------------------------------------------------------
    import pcbnew as _pn
    u1 = b.component("U1")
    u1.BuildCourtyardCaches()
    cb = u1.GetCourtyard(_pn.F_CrtYd).BBox()
    u1rect = (cb.GetLeft() / 1e6, b._y(cb.GetBottom() / 1e6),
              cb.GetRight() / 1e6, b._y(cb.GetTop() / 1e6))
    plan.forbid("F.Cu", (u1rect[0] + 0.3, u1rect[1] + 0.3, u1rect[2] - 2.2,
                         u1rect[3] - 0.3),
                why="no signal copper under the module body; its underside is "
                    "CANNOT DETERMINE (DESIGN.md 7.2)")
    plan.cost_region("B.Cu", (5.0, 23.4, 60.0, 30.0), 0.35,
                     why="B.Cu under the socket pin field is already cut by 40 "
                         "through-hole pads; a hop there costs the plane little")
    plan.cost_region("B.Cu", (50.6, 16.5, 58.4, 21.4), 90.0,
                     why="the codec's north corner is DRAWN now, not searched "
                         "(round 5): the four I2S and clock nets, their three "
                         "named B.Cu crossings and the spread comb are all "
                         "hand-laid before the router starts, so a hop the "
                         "router adds here lands in the middle of them. "
                         "Round 4 priced it at 0.5 and got i2s3/DIN's via "
                         "across i2s3/WCLK's only escape")
    for rect, why in (
            ((0.0, 28.75, 65.0, 30.0), "the strip between the header's outer "
                                       "row and the board edge"),
            ((0.0, 21.6, 6.2, 30.0), "H3 corner: screw head and head shell"),
            ((58.6, 23.0, 65.0, 30.0), "H4 corner: screw head and head shell")):
        plan.forbid(("F.Cu", "B.Cu"), rect, why=why)
    plan.fanout("U5", width=0.2, length=0.35, skip_nets=U5_NO_FANOUT,
                why="0.5 mm pitch: the class widths start outside the pin row "
                    "(routeplan.fanout docstring). 0.35 mm, and MEASURED "
                    "against the alternative rather than argued: builds 4 and "
                    "5 of round 4 lengthened this comb to 1.2 mm and then "
                    "0.9 mm, to give the codec's five I2S and clock pins room "
                    "to turn outside the pin row. It did not help the net it "
                    "was aimed at (i2s3/WCLK stayed open, 5784 candidates) "
                    "and it cost two others: at 0.9 mm i2s3/DIN and MIC_IN "
                    "both closed at 0.35 mm went open, and unrouted went 4 to "
                    "5. At 1.2 mm class_width also failed, because a stub "
                    "beyond 1.0 mm from its pad is no longer a pad neck. The "
                    "decoupling caps sit 1.2 mm beyond the pins and a longer "
                    "stub comes within 0.11 mm of the cap pad beside it")
    plan.fanout("U4", width=0.15, length=0.6,
                skip_nets=("GND", "HAT_3V3", "BMI_SDO2", "BMI_SDO1"),
                why="0.5 mm pitch, and 0.15 mm so pin 3's escape clears the "
                    "0.5 mm ground vias beside it by 0.175 mm. HAT_3V3 and "
                    "BMI_SDO2 are drawn end to end in lay_copper(), and a "
                    "stub that ends INSIDE a track already on its own net is "
                    "what KiCad calls track_dangling: build 12 of round 5 "
                    "reported 9 of them, every one a redundant comb stub")
    early = sorted(r for r in b.refs if r not in ("U4", "U5"))
    b17, r17 = plan.bond(
        "GND", max_mm=1.0, width=0.2, pins=["U5.17"],
        why="codec pin 17 (AVSS1) sits at the corner: a stub into the exposed "
            "pad passes pin 16 closer than its 0.2 mm class clearance (KiCad "
            "DRC, build 6), so it gets its own via outward")
    bonded, refused = plan.bond(
        "GND", max_mm=1.0, width=0.2, refs=early,
        why="DESIGN.md R17: every surface GND pad gets its own via within "
            "1.0 mm of its copper, or a stub into same-net copper (the "
            "codec's exposed pad). U4 and U5 are bonded by hand above")
    plan.add(Class("I2S_DATA", ["i2s3/DIN", "i2s3/DOUT"], 0.15,
                   why="task order: I2S right after the power trunks. DIN and "
                       "DOUT keep their order from header to codec, so they go "
                       "first and straight; WCLK and BCLK must cross them",
                   bcu_cost=25.0, via_cost=25.0))
    plan.add(Class("CLOCK", ["HAT:Y1_OUT", "i2s3/BCLK", "i2s3/WCLK"], 0.15,
                   why="the clock, after the two data lines it has to cross",
                   bcu_cost=25.0, via_cost=25.0))
    plan.add(Class("AUDIO", ["SPK_P_C", "SPK_N_C", "SPK_P", "SPK_N"], 0.25,
                   why=class_why("AUDIO"), bcu_cost=40.0, via_cost=40.0,
                   order_why="the speaker pair leaves the codec's bottom row "
                             "straight into R8/R9; routed before the rail "
                             "branches so a decoupling branch cannot wall the "
                             "pins in (build 6: SPK_P_C and SPK_N_C open)"))
    plan.add(Class("AUDIO_IN", ["MIC_RAW", "MIC_IN", "MICBIAS"], 0.2,
                   why=class_why("AUDIO_IN"), bcu_cost=40.0, via_cost=40.0))
    plan.add(Class("RAIL", ["HAT_3V3", "AVDD_3V3", "HAT_1V8"], 0.3,
                   why=class_why("RAIL"), bcu_cost=60.0, via_cost=60.0,
                   order_why="the 5 V, feed and 3.3 V trunks were laid by hand "
                             "first; what is left here is short branches to "
                             "decoupling caps, routed after the clock and the "
                             "codec's own escapes"))
    plan.add(Class("BUS", ["dxl/DATA", "DATA_BUF"], 0.25, why=class_why("BUS"),
                   bcu_cost=40.0, via_cost=40.0))
    plan.add(Class("DIGITAL", "*", 0.15,
                   why="everything else at 0.15 mm. B.Cu costs 40 times F.Cu "
                       "and a via 40: the plane is a rule (DESIGN.md R17), "
                       "and build 7 of round 2 measured 107 mm of signal "
                       "copper on it when a hop cost 10. ROUND 5 TRIED 110 "
                       "AND MEASURED IT WORSE: the layer budget barely moved "
                       "(103.75 mm against 99.26) because most of those hops "
                       "are the only way past the header, and uart2/RX went "
                       "from 21.7 mm of copper to 84.9 mm for an 18.9 mm "
                       "need, a 4.5x detour, because the router would rather "
                       "walk round the board than pay for a barrel",
                   bcu_cost=40.0, via_cost=40.0))
    # EVERY NET lay_copper() DREW END TO END IS TAKEN OFF THE ROUTER.
    # Round 4's router did not merely fail on these; it took the corridors
    # they needed and then failed. A net whose hand copper the gate refused
    # stays on the router's list, because a refusal is not a route.
    hand_skip = [n for n in HAND_ROUTED
                 if n != "BMI_SDO2" or hand.get("bmi_sdo2_laid")]
    print("  router skips %d hand-drawn net(s): %s"
          % (len(hand_skip), ", ".join(hand_skip)))
    route_rows = plan.run(skip=["GND", "V5_HAT", "VBAT", "VBAT_F", "SERVO_V"]
                          + hand_skip)
    repair_log = plan.repair(radius=2.0, rounds=2)
    neck_rows = plan.finish(
        width=0.15, skip_classes=("RAIL",),
        why="the joins left open are milliamp nets at 0.5 mm pitch "
            "pins (codec DRVDD 6.7 mA, speaker drivers 30 mW into "
            "16 ohm): 0.15 mm carries 0.46 A at 10 degC rise. RAIL is "
            "excluded: build 1 of round 3 let it neck HAT_3V3 and AVDD_3V3 "
            "to 0.15 mm in 10 places, 17.04 mm in all, against their "
            "declared 0.30 mm, and none of those necks was at a fine pad. "
            "A rail that will not route at its width stays open and visible")
    # -- the joins the router gave up on, DRAWN ---------------------------
    # Round 3 shipped 8 unconnected. Two of them were uart2/TX and uart2/RX
    # between the header and the servo-bus buffers, which is this board's
    # primary job: without them it cannot address one Feetech servo. The
    # router reported "no legal path (13 cells searched)" for the codec's
    # clock pins, which is a 0.1 mm lattice giving up, not a geometric proof.
    #
    # `cepcb.joinclose` closes each remaining gap by DRAWING it: a family of
    # straight, L and Z paths, with an escape leg at each end, between the two
    # nearest points of the two pieces, stepped at 0.05 mm, each measured
    # against every piece of copper on the board through the same CopperGate
    # the hand copper uses, on F.Cu first and then as a via hop. Anything it
    # cannot close comes back with the closest gap it measured and against
    # what, and that row is a FAIL this build carries.
    #
    # IT RUNS ON BOTH SIDES OF THE PRUNE, and both passes matter.
    #   * Before: the lanes this file laid in advance are still there, so a
    #     gap is short and the corridor the lane sits in is still free.
    #   * After: `prune_dangling()` takes away whatever lane nobody finished,
    #     and taking a lane away cuts its net into pieces again. Build 2 ran
    #     the closer only after pruning: the corridor at x 51.55 that the
    #     word clock's own lane had held was by then full of other nets'
    #     copper, and 4344 candidates all measured a breach.
    closer = JoinCloser(b, gate, step=0.05, reach=5.0, via=0.6, via_drill=0.3)
    close_rows, prune_rows = [], []
    for rnd in range(2):
        gate.refresh()
        close_rows += closer.close_all(
            plan.open_gaps(), NET_WIDTHS, default_width=0.15,
            why="the join the router left open, drawn and measured rather "
                "than searched for on a lattice (notes/07, round 4 fix 2)")
        prune_rows += plan.prune_dangling(
            why="three fan-out stubs ended in nothing on round 1 and KiCad "
                "reported each as track_dangling; abandoned copper is a "
                "defect, not a warning. Pass %d of 2: the closer runs first "
                "so a lane is finished rather than thrown away, and "
                "whatever is still abandoned after it goes." % (rnd + 1))
    pruned = prune_rows
    if close_rows:
        print(JoinCloser.table(close_rows))
    bonded += b17
    refused += r17
    stitched = plan.stitch(
        "GND", [(1.0, 1.0, u1rect[0] - 0.5, 29.0),
                (u1rect[2] + 0.5, 1.0, 64.0, 29.0),
                (u1rect[0] - 0.5, u1rect[3] + 0.5, u1rect[2] + 0.5, 29.0)],
        pitch=4.0,
        why="DESIGN.md step 10: stitching vias tie the two GND pours")

    # -- every via the board does not use, or drills twice, taken out ------
    open_before = plan.open_joins()
    via_tidy = tidy_vias(b, plan)
    pruned += plan.prune_dangling(
        why="taking a via out leaves the stub that fed it ending in nothing: "
            "build 16 of round 5 removed the orphaned i2c3/SDA hop via at "
            "(48.20, 23.00) and KiCad then reported its 0.55 mm B.Cu stub as "
            "track_dangling. The prune runs again after the tidy")
    # THE GUARD. Build 18 removed the dead i2c3/SDA hop via and the prune
    # then took the whole east B.Cu lane with it, in three segments, and the
    # net came apart -- a cleanup that broke the board. tidy_vias() checks
    # each via removal against the net's pieces; this checks the PAIR, and
    # what it finds becomes a meter row rather than a line of stdout.
    # A SECOND PASS, BECAUSE THE PRUNE FEEDS IT. Build 19 pruned the track
    # that reached a uart2/RX via and KiCad then reported that via as
    # via_dangling: the first pass had measured it as used, and it was, until
    # the prune. Removing a via can orphan a track and removing a track can
    # orphan a via, so the two run until neither finds anything.
    via_tidy2 = tidy_vias(b, plan)
    via_tidy["removed"] += via_tidy2["removed"]
    via_tidy["put_back"] += via_tidy2["put_back"]
    via_tidy["vias_after"] = via_tidy2["vias_after"]
    if via_tidy2["removed"]:
        pruned += plan.prune_dangling(
            why="pass 2 of the via tidy removed %d more via(s); whatever fed "
                "them now ends in nothing" % len(via_tidy2["removed"]))
    open_after = plan.open_joins()
    via_tidy["opened"] = [j for j in open_after if j not in open_before]
    if via_tidy["opened"]:
        print("  VIA TIDY OPENED %d join(s): %s"
              % (len(via_tidy["opened"]), via_tidy["opened"]))

    # -- pours ------------------------------------------------------------
    import pcbnew
    for layer in ("B.Cu", "F.Cu"):
        z = b.pour("GND", layer, min_width=0.25, clearance=0.25,
                   why="GND plane on B.Cu (DESIGN.md R17), GND fill on F.Cu")
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    isl_fixed, isl_left = plan.stitch_islands(
        "GND", "F.Cu", why="every top-layer ground fragment tied to the plane")
    b_fixed, b_left = plan.stitch_islands(
        "GND", "B.Cu", why="the 3.3 V trunk between the header's pin rows cuts "
                           "two 6 mm2 pieces off the plane; each gets a via")
    isl_fixed = list(isl_fixed) + list(b_fixed)
    isl_left += b_left

    # -- silkscreen -------------------------------------------------------
    # 1.0 mm high, 0.15 mm lines: JLCPCB's legend minimums ("Minimum text
    # height 40 mil (1.0mm)", "Minimum Line Width >=0.15mm"). Round 1 printed
    # 0.8 mm / 0.12 mm text, which that page says is unidentifiable, and it
    # let a label sit on another part. Whatever has no readable spot goes on
    # the fab layer and into the assembly drawing named in ORDER-NOTES.txt.
    for h in ("H1", "H2", "H3", "H4"):
        b.component(h).Reference().SetVisible(False)   # a hole is not a part
    b.tidy_silkscreen(ref_mm=1.0, values_to_fab=True)
    # 3.0 mm, MEASURED AGAINST 5.0. Round 5 tried a 5.0 mm search to place
    # more than 21 of 56 references, and it placed FEWER: 17, with Y1's label
    # on top of J1, the 40-pin socket. place_refs() works through the parts in
    # sorted order, so a wider search lets an early part take a distant spot
    # that a later part then cannot use, and a label 5 mm from its own 0402 is
    # not a label anyway. 21 at 3.0 mm is the measured best of the two, and
    # the other 35 are on F.Fab and in the assembly drawing that
    # ORDER-NOTES.txt names. A 65 x 30 mm board with 56 parts and a 40-pin
    # socket over a third of it does not have room for 56 legible 1.0 mm
    # references, which is JLCPCB's own legend minimum.
    placed, hidden = place_refs(b, size=1.0, thickness=0.15, max_mm=3.0)
    fab_refs(b, size=0.6, thickness=0.1)
    # THE POLARITY MARK BEATS THE DESIGNATOR ON THIS PART. J2 is two bare
    # solder-wire pads for the battery leads and the only free legend space
    # near them is the 2.20 mm gap between the pads; there is 1.10 mm of it
    # clear of both pads' copper, which one 1.0 mm glyph fills. Build 22 gave
    # that space to `J2` and polarity_mark() then measured NO SPOT in 572
    # candidates. Getting the battery the right way round is what a person
    # needs to read there; which of two pads is called J2 is on F.Fab and in
    # the assembly drawing, like 35 other references on this board.
    b.component("J2").Reference().SetVisible(False)
    plus = polarity_mark(b, "J2.1", "J2.2")

    # -- the closing audit ------------------------------------------------
    # The hand copper went through the gate; the ROUTER's output has only ever
    # been checked by the obstacle map it built for itself, and every stage
    # after it (bond, stitch, finish, prune) lays copper the map never saw.
    # This measures the finished board, exactly, before it is saved.
    ca_rows, _ripped = plan.audit(rip=False)
    print(ca_table(ca_rows, 40))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, NAME + ".kicad_pcb")
    b.save(path)
    assembly_drawing(path)     # before the meter: its silk row reads the file
    drc, err = meter.run_drc(path, out_json=os.path.join(OUT, "drc.json"),
                             refill=True, save=True)
    # EVERY VERDICT THIS BUILD REACHED, CARRIED INTO THE REPORT.
    # Round 3 printed `place room FAIL J5 4.3 mm in 0.0 mm room` and `WEST: no
    # clear path for the i2c3/SDA lane in 261 candidates` to stdout and to
    # nowhere else; NUMBERS.md, meter.json and ORDER-NOTES.txt all said the
    # board was 8 unconnected and otherwise fine. Anything that can say FAIL
    # inside this build becomes a meter row here, so the summary carries it.
    extra = []
    if via_tidy.get("opened"):
        extra.append({"row": "via_tidy", "verdict": "FAIL",
                      "value": len(via_tidy["opened"]),
                      "detail": "removing %d unused or double-drilled via(s) "
                                "and pruning what fed them OPENED %d join(s) "
                                "that were closed before it: %s. The cleanup "
                                "broke the board and this row says so"
                                % (len(via_tidy["removed"]),
                                   len(via_tidy["opened"]),
                                   via_tidy["opened"])})
    for n, v, w in prows:
        if v in ("FAIL", "CANNOT DETERMINE"):
            extra.append({"row": "place/" + n, "verdict": v,
                          "detail": str(w)})
    for name, msg in hand.get("refusals", []):
        extra.append({"row": name, "verdict": "FAIL", "detail": msg})
    # A BREACH AND AN AT-LIMIT MEASUREMENT ARE DIFFERENT ANSWERS, so they get
    # different verdicts. `clearaudit` bounds a pad by a polygon with a
    # 0.005 mm approximation error and adds it to what the rule asks, so a
    # piece that meets the netclass minimum exactly reads 0.1500 < 0.1550 and
    # is inside the rule. KiCad's own DRC reports 0 clearance errors for the
    # two rows this board has. Calling that FAIL would have the build shout
    # about its own measuring instrument; calling it PASS would hide a real
    # breach behind the same word. Below the rule is FAIL; at the rule inside
    # the instrument's bound is CANNOT DETERMINE, which is never a pass.
    g_real = [r for r in gate.rows() if not r.get("at_limit")]
    g_lim = [r for r in gate.rows() if r.get("at_limit")]
    if g_real:
        extra.append({"row": "copper_gate", "verdict": "FAIL",
                      "value": len(g_real),
                      "detail": "%d piece(s) of hand-laid copper went down "
                                "closer to another net than its class allows: "
                                "%s" % (len(g_real), g_real[:4])})
    elif g_lim:
        extra.append({"row": "copper_gate", "verdict": "CANNOT DETERMINE",
                      "value": len(g_lim),
                      "detail": "0 breaches. %d piece(s) sit AT the netclass "
                                "minimum and inside clearaudit's 0.005 mm "
                                "pad-polygon bound, so this module cannot "
                                "separate 'exactly legal' from 'short by "
                                "0.005 mm'; KiCad's own DRC reports 0 "
                                "clearance errors: %s" % (len(g_lim), g_lim)})
    ca_bad = [c for c in ca_rows if getattr(c, "gap", None) is not None
              and not getattr(c, "at_limit", False)]
    ca_lim = [c for c in ca_rows if getattr(c, "gap", None) is not None
              and getattr(c, "at_limit", False)]
    if ca_bad:
        extra.append({"row": "copper_audit", "verdict": "FAIL",
                      "value": len(ca_bad),
                      "detail": "%d clearance breach(es) measured on the "
                                "finished board: %s"
                                % (len(ca_bad),
                                   [c.row() for c in ca_bad[:4]])})
    elif ca_lim:
        extra.append({"row": "copper_audit", "verdict": "CANNOT DETERMINE",
                      "value": len(ca_lim),
                      "detail": "0 breaches on the finished board. %d row(s) "
                                "at the netclass minimum, inside the 0.005 mm "
                                "pad-polygon bound: %s"
                                % (len(ca_lim),
                                   [c.row() for c in ca_lim[:4]])})
    cfail = [r for r in close_rows if r["verdict"] == "FAIL"]
    if close_rows:
        extra.append({"row": "join_closer", "verdict":
                      "FAIL" if cfail else "PASS", "value": len(cfail),
                      "detail": "%d of %d join(s) the router left open could "
                                "not be drawn either: %s"
                                % (len(cfail), len(close_rows),
                                   [(r["net"], r["from"], r["to"],
                                     r.get("closest_against"))
                                    for r in cfail[:4]])
                                if cfail else
                                "every one of the %d join(s) the router left "
                                "open was drawn and measured: %s"
                                % (len(close_rows),
                                   [(r["net"], r["layer"], r["mm"])
                                    for r in close_rows])})
    opens = plan.open_joins()
    if opens:
        extra.append({"row": "router/open_joins", "verdict": "FAIL",
                      "value": len(opens),
                      "detail": "the router left %d net(s) in more than one "
                                "piece after repair: %s" % (len(opens), opens)})
    # TWO ROWS, BECAUSE THE PLACER AND THE ROUTER ARE DIFFERENT QUESTIONS AND
    # ONLY ONE OF THEM HAS AN ANSWER. Round 4's first version of this row
    # graded the placer and called itself "reproducible", which is the shape
    # of claim this whole package exists to stop: it said PASS about a build
    # whose numbers still moved.
    extra.append({"row": "reproducible/placement",
                  "verdict": "PASS" if res.get("deterministic") else "FAIL",
                  "value": res.get("sweeps"),
                  "detail": "the placer stopped on %s, with PLACE_SWEEPS=%d "
                            "and no wall clock in it. MEASURED: builds 7 and 8 "
                            "of round 4, identical source, gave identical part "
                            "positions for all 56 parts and identical "
                            "placement/outline, placement/courtyards, "
                            "decoupling and gnd_via rows. Round 3's placer "
                            "took a time budget and stopped mid-sweep at "
                            "whichever part the machine reached"
                            % (res.get("stopped"), sweeps or PLACE_SWEEPS)})
    fp = copper_fingerprint(b)
    extra.append({"row": "copper_fingerprint",
                  "verdict": "PASS" if fp == EXPECTED_FINGERPRINT else "FAIL",
                  "value": fp,
                  "detail": "sha256 over every track, via and pad, sorted and "
                            "rounded to 1 nm. Expected %s, the value builds 9 "
                            "and 10 of round 4 both produced from this source "
                            "with 0 of 27 meter rows differing. %s"
                            % (EXPECTED_FINGERPRINT,
                               "Same board." if fp == EXPECTED_FINGERPRINT else
                               "DIFFERENT BOARD. Either the source changed, in "
                               "which case put this value in "
                               "EXPECTED_FINGERPRINT in the same commit as the "
                               "change, or the build is not reproducible "
                               "again and the numbers in this package cannot "
                               "be compared with the previous version's.")})
    extra.append({"row": "reproducible/routing",
                  "verdict": "PASS" if fp == EXPECTED_FINGERPRINT else
                             "CANNOT DETERMINE",
                  "value": None,
                  "detail": "MEASURED BY RUNNING THE SAME SOURCE TWICE, not "
                            "asserted. Round 3's build was a random process "
                            "with no seed and its numbers moved by more than "
                            "any fix it claimed. Two causes were found: the "
                            "placer took a wall clock (fixed with "
                            "PLACE_SWEEPS), and RoutePlan.repair() iterated "
                            "`victims`, a set of net-name STRINGS, while "
                            "Python randomises string hashing per process, so "
                            "same-class victims were rerouted in a different "
                            "order every run (fixed by making that order "
                            "total: class index, then net name). Before the "
                            "second fix, builds 7 and 8 disagreed about "
                            "`unrouted` itself, 5 against 4. After it, builds "
                            "9 and 10 printed the same copper fingerprint and "
                            "0 of 27 rows differed. notes/08-round4.md has "
                            "every number"})
    spec = meter_spec(b, extra)
    json.dump(spec, open(os.path.join(OUT, "meter-spec.json"), "w"), indent=1)
    m = meter.measure(path, spec, drc_json=os.path.join(OUT, "drc.json"))
    open(os.path.join(OUT, "meter.md"), "w").write(meter.table(m, 400) + "\n")
    json.dump(m, open(os.path.join(OUT, "meter.json"), "w"), indent=1,
              default=str)
    print(meter.table(m))
    plots(path)
    summary = {
        "seconds": round(time.time() - t0, 1),
        "unbound": unbound, "addresses": addr,
        "placement": {"result": res, "verify": [(n, v, str(w)) for n, v, w in
                                                prows]},
        "routing": route_rows, "repair": repair_log,
        "neck_down": neck_rows, "hand_laid": hand, "pruned": pruned,
        "open_after_repair": plan.open_joins(), "bonded": len(bonded),
        "bond_refused": refused, "stitch_vias": stitched,
        "island_vias": len(isl_fixed), "islands_left": isl_left,
        "join_closer": close_rows, "via_tidy": via_tidy,
        "polarity_mark": plus,
        "silk_hidden": hidden, "meter_verdict": m["verdict"],
        "gate": gate.rows(), "copper_audit": [c.row() for c in ca_rows],
        "v5": v5_report(b),
    }
    json.dump(summary, open(os.path.join(OUT, "build-summary.json"), "w"),
              indent=1, default=str)
    write_numbers(m, summary, drc)
    if do_fab:
        fab(path, m, summary, drc)
    return b, summary


def resolve_unbound(b):
    """Sort bind()'s leftovers into 'off this board', 'this board, other pad'
    and real gaps. Each drop carries its reason; real gaps are returned."""
    keep, notes = [], []
    for owner, ref, net, why in b.unbound:
        if owner == "host":
            notes.append("%s.%s (net %s): the Radxa itself, across J1" %
                         (owner, ref, net))
        elif owner == "hat" and ref in HAT_ON_OTHER_PADS:
            pin = HAT_ON_OTHER_PADS[ref]
            got = b.pad(pin).GetNetname()
            if got == net:
                notes.append("hat.%s (net %s): this board, on %s" %
                             (ref, net, pin))
            else:
                keep.append((owner, ref, net, "hat provision expected on %s, "
                             "which is on %r" % (pin, got)))
        elif owner == "codec" and ref == "AVDD":
            notes.append("codec.AVDD (net %s): %s" % (net, CODEC_AVDD_WHY))
        elif owner in ("bmi088",) and ref in ("VDDIO",):
            keep.append((owner, ref, net, why))
        else:
            keep.append((owner, ref, net, why))
    print("  bind: %d terminals resolved with a reason, %d real gaps" %
          (len(notes), len(keep)))
    for k in keep:
        print("      GAP %s.%s net %s: %s" % k)
    return {"resolved": notes, "gaps": keep}


def lay_copper(b, plan=None, gate=None):
    """Every piece of copper this design decides for itself: the power, the
    lanes out of the header, the six hops over the 5 V run, and the ground
    stubs at the IMU. The router only finishes what is left.

    Round 1 laid the power by hand and left the rest to the router; it spent
    77 signal vias, put 82.8 mm of signal copper on the ground plane and left
    the I2C bus wandering 69 mm with 14 vias (notes/05-round1-review.md).

    EVERY PIECE GOES THROUGH `gate`. Round 2 laid all of this with bare
    `Board.track()` and `Board.via()` calls, which measure nothing, and KiCad
    found four shorts and near-shorts among them: the HAT_3V3 hop via 0.100 mm
    into the SDA lane, the SCL lane 0.045 mm from R4's pad, a hand-typed GND
    via 0.073 mm from the 3.3 V branch at C7, and a bond via 0.150 mm inside
    the 3.3 V descent at U4. `cepcb.clearaudit.CopperGate` measures each piece
    against everything already on the board before laying it, and the build
    prints every breach with its gap, so one build names them all.
    """
    log = {}
    log["refusals"] = []            # every fallback below, as a meter row
    if gate is None:
        raise ValueError("lay_copper() needs a CopperGate: hand-laid copper "
                         "that nothing measures is how round 2 shipped four "
                         "shorts")

    g = gate                 # every track() and via() below is measured
    p1, p2, p4 = pad(b, "J1.1"), pad(b, "J1.2"), pad(b, "J1.4")
    vout = pad(b, "U1.VOUT")
    x_lane = 6.985
    g.because("5 V: header pins 2 and 4 are one node, and the lane beside "
              "H3 carries 2.75 A on two layers")
    # -- 5 V: pins 2 and 4 are one node; the lane beside H3 is two layers -----
    g.track("V5_HAT", [p2, p4], width=1.5)
    for layer in ("F.Cu", "B.Cu"):
        g.track("V5_HAT", [p2, (x_lane, p2[1]), (x_lane, 23.35)],
                width=0.6, layer=layer)
    g.track("V5_HAT", [(x_lane, 23.35), (x_lane, 22.15)], width=0.6,
            layer="B.Cu")
    # three vias at 0.60 mm, not 0.45: 0.3 mm drills 0.45 mm apart leave
    # 0.15 mm of laminate and the board minimum is 0.25 mm (JLCPCB's page
    # allows 0.20). Three barrels carry 2.21 A at 18 um plating against the
    # 1.375 A this half of the lane sees (meter row via_current/V5-lane).
    for y in (23.35, 22.75, 22.15):
        g.via("V5_HAT", (x_lane, y), drill=0.3, size=0.8)
    g.track("V5_HAT", [(x_lane, 23.35), (x_lane, V5_RUN_Y),
                       (vout[0], V5_RUN_Y)], width=1.5)
    g.because("the battery feed: J2.1 through the fuse to the module's VIN, "
              "2.0 mm for 3.79 A")
    # -- feed: J2.1 -> F1 -> VIN, with C1 and C2 on the way ------------------
    j21, f11, f12 = pad(b, "J2.1"), pad(b, "F1.1"), pad(b, "F1.2")
    vin, c11, c21 = pad(b, "U1.VIN"), pad(b, "C1.1"), pad(b, "C2.1")
    g.track("VBAT", [j21, (j21[0], f11[1]), f11], width=2.0)
    g.track("VBAT_F", [f12, (f12[0], vin[1]), vin], width=2.0)
    g.track("VBAT_F", [f12, (c11[0], f12[1]), c11], width=2.0)
    g.track("VBAT_F", [c21, (c21[0], vin[1])], width=2.0)
    g.because("the servo bus power link between the two AMP headers")
    # -- servo link J3.2 - J4.2 ---------------------------------------------
    g.track("SERVO_V", [pad(b, "J3.2"), pad(b, "J4.2")], width=1.0)

    g.because("the 3.3 V east trunk, on B.Cu between the header's two pin "
              "rows where 40 through-hole pads already cut the plane")
    # -- 3.3 V: east trunk on B.Cu between the pin rows ---------------------
    g.track("HAT_3V3", [p1, (p1[0], TRUNK_Y), (TRUNK_EXIT, TRUNK_Y),
                        (TRUNK_EXIT, 23.50)], width=TRUNK_W, layer="B.Cu")
    g.via("HAT_3V3", (TRUNK_EXIT, 23.50), drill=0.3, size=0.6)
    g.track("HAT_3V3", [(TRUNK_EXIT, 23.50), (TRUNK_EXIT, 21.60)], width=0.4)

    g.because("SDA and SCL east on B.Cu in the 0.8 mm band under the inner "
              "pin row")
    # -- SDA and SCL east on B.Cu, in the band under the inner pin row ------
    for net, pin, lane, end, exit_y in (
            # SDA comes up SOUTH of BCLK's corridor (round 5). At y 23.00
            # its F.Cu descent crossed the corridor lane at y 22.30 head on,
            # measured -0.150 mm against 0.200. 2.55 mm more of B.Cu below
            # the exempt strip is the price, and it replaces about 10 mm the
            # router spent on the plane thrashing at this net.
            ("i2c3/SDA", "J1.3", LANE_SDA, 48.20, 21.00),
            ("i2c3/SCL", "J1.5", LANE_SCL, 49.40, LANE_SCL)):
        q = pad(b, pin)
        pts = [q, (q[0], lane), (end, lane)]
        if exit_y != lane:
            pts.append((end, exit_y))
        g.track(net, pts, width=0.15, layer="B.Cu")
        g.via(net, (end, exit_y), drill=0.3, size=0.6)

    g.because("the drops out of the header into the corridor, and the hops "
              "that take them under the 1.5 mm 5 V run")
    # -- the drops out of the header, and the six hops over the 5 V run -----
    drops = {
        "HAT_3V3": ([p1], 0.4),
        "i2c3/SDA": ([pad(b, "J1.3")], 0.15),
        "i2c3/SCL": ([pad(b, "J1.5")], 0.15),
        "TXEN_GPIO": ([pad(b, "J1.7")], 0.15),
        "uart2/TX": ([pad(b, "J1.8"), (DROP["uart2/TX"], 26.50)], 0.15),
        "uart2/RX": ([pad(b, "J1.10"), (DROP["uart2/RX"], 26.50)], 0.15),
    }
    hops = []
    for net, (head, w) in drops.items():
        x = DROP[net]
        g.track(net, head + [(x, HOP_TOP)], width=w)
        if plan is not None:
            plan.bridge(net, (x, HOP_TOP), (x, HOP_BOT), width=w,
                        gate=gate,
                        why="the 1.5 mm 5 V run to the header is a wall at "
                            "y %.2f; every net that has business south of it "
                            "goes under on the plane layer and comes straight "
                            "back up" % V5_RUN_Y, via=0.6, via_drill=0.3)
        if net in ("TXEN_GPIO", "uart2/TX", "uart2/RX"):
            # a short tail south of the hop for the router to pick up; the
            # three west nets get their whole lane laid below instead
            g.track(net, [(x, HOP_BOT), (x, HOP_BOT - 0.7)], width=w)
        hops.append((net, x))
    log["hops"] = hops

    g.because("the codec's north approach, ALL FOUR NETS DRAWN END TO END: "
              "a 0.6 mm via needs 0.575 mm to the next track's centre and "
              "the pins are on a 0.5 mm pitch, so the four spread first and "
              "every crossing is named (see the I2S_* constants)")
    # -- the four-way spread comb -------------------------------------------
    # Rounds 1 to 4 left this to the router. It put i2s3/DIN's via at
    # (53.80, 17.40), which covers x 53.50 to 54.10, across i2s3/WCLK's only
    # escape from pad 3 at x 54.00, and WCLK shipped with ZERO copper four
    # rounds running. Nothing here changes layer inside the pin row.
    lanes = []
    for net, pin in NORTH_PINS:
        q = pad(b, pin)
        lane = I2S_LANE[net]
        g.track(net, [q, (q[0], I2S_TURN_Y), (lane, I2S_SPREAD_Y)], width=0.15)
        lanes.append((net, pin, round(q[0], 4), lane))
    log["i2s_comb"] = lanes
    # the codec's MCLK leaves under BCLK's diagonal and goes straight into
    # Y1 pad 3, so the oscillator's output is not in the comb's way
    q1, y13 = pad(b, "U5.1"), pad(b, "Y1.3")
    g.track("HAT:Y1_OUT", [q1, (q1[0], 16.90), (y13[0] - 0.325, 17.80),
                           (y13[0], 18.10)], width=0.15)

    # -- WCLK: header pin 35 drops straight, then one B.Cu hop east ---------
    lane = I2S_LANE["i2s3/WCLK"]
    g.track("i2s3/WCLK", [pad(b, "J1.35"), (51.70, 24.00),
                          (51.70, WCLK_HOP_Y)], width=0.15)
    g.via("i2s3/WCLK", (51.70, WCLK_HOP_Y), drill=0.3, size=0.6)
    g.track("i2s3/WCLK", [(51.70, WCLK_HOP_Y), (lane, WCLK_HOP_Y)],
            width=0.15, layer="B.Cu")
    g.via("i2s3/WCLK", (lane, WCLK_HOP_Y), drill=0.3, size=0.6)
    g.track("i2s3/WCLK", [(lane, WCLK_HOP_Y), (lane, I2S_SPREAD_Y)],
            width=0.15)

    # -- DOUT: F.Cu end to end, through the header row at x 52.82 -----------
    ch, lane = I2S_CHANNEL["i2s3/DOUT"], I2S_LANE["i2s3/DOUT"]
    d = pad(b, "J1.38")
    g.track("i2s3/DOUT", [d, (d[0], HDR_MID), (ch, HDR_MID), (ch, 21.72),
                          (lane, 21.00), (lane, I2S_SPREAD_Y)], width=0.15)

    # -- DIN: down east of Y1, west above it, one B.Cu hop under BCLK -------
    ch, lane = I2S_CHANNEL["i2s3/DIN"], I2S_LANE["i2s3/DIN"]
    g.track("i2s3/DIN", [pad(b, "J1.40"), (ch, HDR_MID), (ch, DIN_HOP_Y),
                         (DIN_HOP[0], DIN_HOP_Y)], width=0.15)
    for x in DIN_HOP:
        g.via("i2s3/DIN", (x, DIN_HOP_Y), drill=0.3, size=0.6)
    g.track("i2s3/DIN", [(DIN_HOP[0], DIN_HOP_Y), (DIN_HOP[1], DIN_HOP_Y)],
            width=0.15, layer="B.Cu")
    g.track("i2s3/DIN", [(DIN_HOP[1], DIN_HOP_Y), (lane, DIN_HOP_Y),
                         (lane, I2S_SPREAD_Y)], width=0.15)

    # -- BCLK: header pin 12 is 33 mm west, so it runs the corridor ---------
    # One B.Cu hop takes it under the 3.3 V trunk's exit at x 50.28 and under
    # DOUT's channel at x 52.82, both of which are walls across the corridor.
    lane = I2S_LANE["i2s3/BCLK"]
    g.track("i2s3/BCLK", [pad(b, "J1.12"), (22.34, HDR_MID),
                          (22.34, BCLK_CORR_Y), (BCLK_HOP[0], BCLK_CORR_Y)],
            width=0.15)
    for x in BCLK_HOP:
        g.via("i2s3/BCLK", (x, BCLK_CORR_Y), drill=0.3, size=0.6)
    g.track("i2s3/BCLK", [(BCLK_HOP[0], BCLK_CORR_Y),
                          (BCLK_HOP[1], BCLK_CORR_Y)], width=0.15,
            layer="B.Cu")
    g.track("i2s3/BCLK", [(BCLK_HOP[1], BCLK_CORR_Y), (lane, 21.60),
                          (lane, I2S_SPREAD_Y)], width=0.15)

    g.because("the microphone signal: the connector is 12.06 mm east of the "
              "front end and the codec, its decoupling row and the 1.8 V "
              "regulator fill everything between, so the one clear lane is "
              "the south edge, above U6's pads and below the 0402 row")
    # -- MIC_RAW: C18 and R10 west of the codec, J6 east of it -------------
    # Round 4 let the router do this and it spent 36.5 mm of copper and 8
    # vias for a 15.0 mm need, over the codec's north approach. Round 5's
    # build 13, with that approach hand-laid, pushed it to 47.8 mm. The
    # south lane at y 7.00 is 0.35 mm clear of U6's pads (top 6.55) and
    # 0.37 mm clear of the decoupling row's pads (bottom 7.47). It is ONE
    # lane wide: a second 0.2 mm track needs 0.40 mm of the 0.92 mm channel
    # on either side of it and neither side has it, which is why MICBIAS
    # stays with the router and is reported as it measures.
    c181, r102, j62 = pad(b, "C18.1"), pad(b, "R10.2"), pad(b, "J6.2")
    # The verticals are 0.25 mm or more off the nearest pad edge, against the
    # 0.205 mm the AUDIO_IN class plus the audit's bound asks. The first
    # attempt used 48.35 and 59.90 and the gate measured 0.130, 0.140 and
    # 0.080 mm, because R10, C18 and J6 are all rotated and their pads are
    # 0.62 to 1.75 mm wide along x, not along y.
    #
    # THE LANE IS SOUTH OF U6, NOT ABOVE IT. Build 17 of round 5 ran it at
    # y 7.00, in the 0.92 mm channel between U6's pads and the decoupling
    # row, and that channel is the 3.3 V rail's only way to C14, C15 and U6
    # itself: HAT_3V3 went from 14 vias to 21 and 208.6 mm, two of its vias
    # landed 0.200 mm apart against the 0.250 mm hole rule, and i2c3/SDA
    # came apart. At y 3.70 the lane is 0.50 mm above C14's pads and 0.25 mm
    # below U6 pins 3 and 4, and the channel above U6 stays empty.
    g.track("MIC_RAW", [c181, (48.20, 13.30), (48.20, r102[1]), r102],
            width=0.2)
    g.track("MIC_RAW", [r102, (49.45, r102[1]), (49.45, 3.70), (59.20, 3.70),
                        (59.20, j62[1]), j62], width=0.2)

    g.because("the I2C bus's approach to the codec: both lanes come off their "
              "hop vias and go straight to the pin, so the east lane the "
              "header drop laid is the lane that is used")
    # -- SDA and SCL from their hop vias down to the codec ------------------
    # Build 18 of round 5 left these to the router and it reported "no legal
    # path" for i2c3/SDA four times (177966 cells searched on two of them),
    # took SDA to the codec some other way, and left the east B.Cu lane and
    # its hop via at (48.20, 23.00) reaching nothing -- a barrel the board
    # house drills and charges for. SDA's pin is on the WEST column and
    # SCL's on the north row, so the two lanes sit 0.45 mm apart in y and
    # turn at different x.
    p9, p8 = pad(b, "U5.9"), pad(b, "U5.8")
    g.track("i2c3/SDA", [(48.20, 21.00), (48.20, 16.60), (50.02, 16.60),
                         (50.02, p9[1]), p9], width=0.15)
    g.track("i2c3/SCL", [(49.40, LANE_SCL), (49.40, 17.20), (p8[0], 17.20),
                         p8], width=0.15)

    g.because("the codec's analogue rail, its reset RC and its 1.8 V pin: "
              "three joins the router left open for four rounds, all in the "
              "0.5 mm pitch corner east and south of the part")
    # -- AVDD_3V3, the whole net -------------------------------------------
    # Round 4 shipped AVDD_3V3 open at pin 18 because MICBIAS crossed its
    # only approach at (51.80, 9.70) first. The rail is drawn now: two stubs
    # south out of the pin row, a straight 2.4 mm trunk along the decoupling
    # caps' own pad row at y 8.78, and pin 25 east into C8.
    p18, p24, p25 = pad(b, "U5.18"), pad(b, "U5.24"), pad(b, "U5.25")
    c111, c121, c201, c81 = (pad(b, "C11.1"), pad(b, "C12.1"),
                             pad(b, "C20.1"), pad(b, "C8.1"))
    fb12 = pad(b, "FB1.2")
    g.track("AVDD_3V3", [p18, (p18[0], 9.70), (c111[0], 9.70),
                         (c111[0], c111[1] + 0.12)], width=0.3)
    g.track("AVDD_3V3", [p24, (p24[0], 9.60), (c121[0], 9.60),
                         (c121[0], c121[1] + 0.12)], width=0.3)
    g.track("AVDD_3V3", [c121, c201, fb12], width=0.3)
    # THE ONE CROSSING THIS RAIL NEEDS, AND WHY IT IS HERE. C11 sits at
    # x 51.30 and the trunk starts at C12 (54.90); between them are R8 and R9,
    # whose pads occupy y 8.49 to 9.13 at x 52.23 and 53.43, and the speaker
    # pins 19 and 20 run straight south into them. So on F.Cu the rail's west
    # island (pin 18 + C11) cannot reach the rest at any y: above 9.13 it
    # cuts the speaker pins, below 8.49 it cuts their pads. 3.10 mm of B.Cu
    # at y 9.65 crosses under both, with a via at each end sitting ON the two
    # F.Cu pieces it joins. Build 12 of round 5 shipped this join OPEN.
    for x in (51.80, 54.90):
        g.via("AVDD_3V3", (x, 9.65), drill=0.3, size=0.6)
    g.track("AVDD_3V3", [(51.80, 9.65), (54.90, 9.65)], width=0.3,
            layer="B.Cu")
    g.track("AVDD_3V3", [p25, (c81[0], p25[1])], width=0.3)
    g.track("AVDD_3V3", [(c81[0], p25[1]), (57.70, p25[1]), (57.70, 9.30),
                         (fb12[0], 8.90)], width=0.3)

    # -- the speaker drivers: pins 19 and 20 south into R8 and R9 ----------
    # Build 12 left SPK_P_C to plan.finish(), which necked it to 0.15 mm for
    # 1.49 mm against its 0.25 mm class and failed class_width. The pins are
    # 2.30 mm from the resistors they feed and the path is two bends.
    p19, p20 = pad(b, "U5.19"), pad(b, "U5.20")
    r81, r91 = pad(b, "R8.1"), pad(b, "R9.1")
    g.track("SPK_P_C", [p19, (p19[0], r81[1])], width=0.25)
    g.track("SPK_N_C", [p20, (p20[0], 10.20), (r91[0], 9.50),
                        (r91[0], r91[1])], width=0.25)

    # -- AIC_RESET: pin 31 east into C19, then on to R14 -------------------
    p31, c191, r142 = pad(b, "U5.31"), pad(b, "C19.1"), pad(b, "R14.2")
    g.track("AIC_RESET", [p31, (56.48, p31[1]), (56.48, 14.00),
                          (c191[0], 14.00)], width=0.15)
    g.track("AIC_RESET", [c191, (r142[0], c191[1])], width=0.15)

    # -- HAT_1V8: pin 32 into C13, clear of C19's ground pad ---------------
    p32, c131 = pad(b, "U5.32"), pad(b, "C13.1")
    g.track("HAT_1V8", [p32, (56.30, p32[1]), (c131[0] - 0.12, c131[1] - 0.06)],
            width=0.3)

    g.because("the IMU: every pin of the BMI088 is hemmed in at 0.5 mm "
              "pitch, so its ground stubs, its 3.3 V rail and its two "
              "flanking vias are drawn rather than searched for")
    # -- the IMU, by hand: every pin of it is hemmed in ---------------------
    # U4's north row reads NC, GND, 3V3, GND, NC, GND, 3V3 on a 0.5 mm pitch
    # and its south row NC, NC, 3V3, SDO2, SDA. Round 1 left pin 4 with no
    # ground; builds 1 to 4 of round 2 measured "no legal path" for the 3.3 V
    # joins here, because a via of its own for each ground pin leaves 0.4 mm
    # between the via pads and pin 3 needs 0.45 mm to thread them. So: the
    # three ground pins stub north into the F.Cu ground fill with two vias
    # flanking the row, pin 3 escapes straight up into C6's own 3.3 V pad, and
    # the rest is drawn here rather than searched for.
    row_y = pad(b, "U4.2")[1]
    for num in (2, 4, 6):
        q = pad(b, "U4.%d" % num)
        g.track("GND", [q, (round(q[0], 3), round(row_y + 0.74, 3))],
                width=0.2)
    # THE EAST FLANKING VIA'S x IS SEARCHED. Round 2 typed pin 6 + 0.8 mm,
    # which is x 5.800, and that is 0.300 mm from the 0.30 mm wide 3.3 V
    # descent into C6's own pad at x 5.500: the 0.60 mm via overlaps it by
    # 0.150 mm and the drill touches it exactly. The first version of this
    # fix computed the clearance from U4 pin 3's x and did not move the via
    # at all, because the track it collides with belongs to C6 and not to
    # pin 3. Naming the obstacle is how that went wrong twice; measuring
    # every candidate cannot.
    # THE 3.3 V RAIL GOES DOWN BEFORE THE TWO FLANKING VIAS. The gate can only
    # measure against copper that is already there, so order is part of the
    # design: round 3's first attempt searched the east via's x, found 5.800
    # clear, and then laid the descent into C6's pad on top of it. The via
    # search below now sees the rail it has to avoid.
    # the rail sits 1.44 mm north of the pin row, which leaves a 0.3 mm band
    # for the F.Cu ground fill to reach the three ground stubs
    p3, p7 = pad(b, "U4.3"), pad(b, "U4.7")
    c61, c71 = pad(b, "C6.1"), pad(b, "C7.1")
    rail_y = round(row_y + 1.44, 3)
    g.track("HAT_3V3", [p3, (p3[0], rail_y), (c61[0], rail_y),
                        (c61[0], c61[1])], width=0.3)
    g.track("HAT_3V3", [p7, (p7[0], rail_y)], width=0.3)
    # now the two flanking vias, with the rail on the board to be measured
    # against. The west one has never collided with anything; the east one is
    # searched outward from pin 6 + 0.8 mm.
    # A VIA ON EACH GROUND STUB, NOT BESIDE THE ROW. Round 3 put one via
    # 0.6 mm west of pin 2 and one searched outward from pin 6 + 0.8 mm, and
    # measured both as legal. They were legal and they did nothing: the F.Cu
    # ground fill pinched off between each via's pad and the stub ends (0.20
    # to 0.25 mm of channel against the pour's own 0.25 mm minimum width), so
    # the stubs ended in a 0.69 mm2 pocket of copper with no via and no other
    # pad in it. KiCad reported it as `Zone [GND] on F.Cu / Zone [GND] on
    # F.Cu` unconnected, and what it meant was that the IMU's three ground
    # pins reached 0.69 mm2 of copper and nothing else.
    #
    # So the via goes INSIDE the copper the pins reach. Each candidate is
    # measured: the 0.5 mm pitch neighbours here are pin 3 and pin 7 (3.3 V,
    # escaping north) and pins 1 and 5 (no connect), so most positions
    # breach and the search says which.
    # THE TRACK AND THE VIA ARE MEASURED TOGETHER. Build 1 of round 4 searched
    # the via alone and then laid the track that reaches it, and the track ran
    # sideways ALONG the pad row through pins 1 and 5 (no connect): 5 KiCad
    # clearance errors, one short and one solder-mask bridge. A via nobody can
    # reach legally is not a legal via, so each candidate below is one
    # proposal of two pieces and both are probed before either is laid.
    #
    # The leg goes NORTH out of the pad first and only then sideways, at
    # y = row_y + 0.74, which is 0.59 mm clear of the pad row.
    imu_vias, imu_tried = [], 0
    for num in (2, 4, 6):
        q = pad(b, "U4.%d" % num)
        got = None
        for dx in (0.0, 0.5, -0.5, 0.25, -0.25, 0.75, -0.75, 1.0, -1.0,
                   1.25, -1.25, 1.5, -1.5):
            for dy in (0.74, 0.79, 0.84, 0.89, 0.94):
                vx, vy = round(q[0] + dx, 3), round(row_y + dy, 3)
                if (vx, vy) in [v for _n, v in imu_vias]:
                    # TWO BARRELS IN ONE HOLE. Build 2 gave pins 4 and 6 the
                    # same spot, (4.5, 11.703), because the gate measures a
                    # via against OTHER nets and these are both GND. KiCad
                    # called it `holes_co_located`. One via already reached by
                    # this pin's stub is the whole point, so the second pin
                    # runs its own leg to it instead of drilling again.
                    g.track("GND", [q, (round(q[0], 3), vy), (vx, vy)],
                            width=0.2)
                    got = "shared"
                    break
                pts = [q, (round(q[0], 3), vy), (vx, vy)]
                imu_tried += 1
                bad = g.probe_track("GND", pts, width=0.2)
                bad += g.probe_via("GND", (vx, vy), drill=0.3, size=0.6)
                if not bad:
                    got = (pts, (vx, vy))
                    break
                why_not = bad
            if got:
                break
        if got == "shared":
            continue
        if got is None:
            msg = ("IMU: no legal GND via for pin %d in %d candidate(s) "
                   "within 1.5 mm of its stub; closest was %s"
                   % (num, imu_tried, why_not[0]))
            print("  " + msg)
            log["refusals"].append(("copper/imu-gnd-via-%d" % num, msg))
            continue
        g.track("GND", got[0], width=0.2)
        g.via("GND", got[1], drill=0.3, size=0.6)
        imu_vias.append((num, got[1]))
    log["imu_gnd_vias"] = imu_vias
    log["imu_via_candidates"] = imu_tried
    print("  IMU: %d of 3 ground pins got their own via, %d candidate(s) "
          "measured: %s" % (len(imu_vias), imu_tried, imu_vias))
    if not imu_vias:
        log["refusals"].append(
            ("copper/imu-ground", "the BMI088's three ground pins have no via "
                                  "at all: the IMU has no ground return"))
    # the south row's two 3.3 V pins and the second cap, below the part
    p11, p14 = pad(b, "U4.11"), pad(b, "U4.14")
    # THE DIAGONAL'S STEP WEST IS FOUND, NOT TYPED. Round 2 turned it 0.30 mm
    # west of pin 11; measured, that passed 0.1143 mm from C7 pad 2 against a
    # 0.150 mm rule. `gate.find()` walks the step outward and asks the gate to
    # measure each candidate, so the number in the board is the first one that
    # clears every piece of copper already there -- and if none does, the
    # build says so with the gap instead of laying the track anyway.
    c72 = pad(b, "C7.2")
    # The step is searched OUTWARD FROM 0.30 IN BOTH DIRECTIONS, nearest
    # first. Searching only westward made it worse: at 0.90 mm the track ran
    # into the other side of the same pad (-0.1500 mm, measured). C7's ground
    # pad sits in the diagonal's path, so the answer may be east of pin 11.
    steps = [0.30]
    for k in range(1, 31):
        steps += [0.30 - 0.02 * k, 0.30 + 0.02 * k]
    step, why_not = g.find(
        lambda s: ("HAT_3V3", [p11, (p11[0], 7.60), (p11[0] - s, 6.15),
                               (c71[0], 6.15), (c71[0], c71[1] - 0.25)], 0.3),
        steps)
    if step is None:
        msg = ("WEST: no legal step for the 3.3 V diagonal past C7 in "
               "0.30..0.90 mm; closest was %s" % why_not[0])
        print("  " + msg)
        log["refusals"].append(("copper/c7-diagonal", msg))
        step = 0.30
    log["c7_diagonal_step"] = step
    g.track("HAT_3V3", [p11, (p11[0], 7.60), (p11[0] - step, 6.15),
                        (c71[0], 6.15), (c71[0], c71[1] - 0.25)], width=0.3)
    g.track("HAT_3V3", [p14, (p14[0], 7.55), (c71[0] + 0.08, c71[1] + 0.15)],
            width=0.3)
    g.because("the IMU's SDO2 address strap: the join the router, the repair "
              "pass and 5800 join-closer candidates all failed to draw "
              "(notes/08), because the SDA and SCL vias took the only "
              "corridor first. It is drawn here, BEFORE them")
    # -- BMI_SDO2: pin 10 south out of the row, then east to R16 -----------
    # Pin 10's own 0.6 mm fan-out stub clears the pad row; from there the run
    # goes diagonally under pin 9's stub and east of U4's courtyard to R16
    # pad 1. The direct line pin 10 -> R16.1 passes through pin 9's pad, so
    # the dive south is not decoration.
    p10, r161 = pad(b, "U4.10"), pad(b, "R16.1")
    sdo2 = [p10, (p10[0], 7.20), (p10[0] + 0.35, 7.20),
            (6.95, 8.80), (r161[0], r161[1] + 0.20)]
    bad = g.probe_track("BMI_SDO2", sdo2, width=0.15)
    if bad:
        msg = ("WEST: the SDO2 strap from U4.10 to R16.1 breaches %s"
               % (bad[0],))
        print("  " + msg)
        log["refusals"].append(("copper/bmi-sdo2", msg))
    else:
        g.track("BMI_SDO2", sdo2, width=0.15)
    log["bmi_sdo2_laid"] = not bad

    # C7's ground pad: its own via, found the same way -- east of the pad's
    # copper and clear of the 3.3 V diagonal that now passes west of it
    # THE SEARCH IS TWO-DIMENSIONAL NOW. Round 4 walked east only, 1.12 to
    # 1.62 mm, and landed at (5.020, 6.950). Round 5's SDO2 strap leaves U4
    # pad 10 southward and turns east at y 7.20, and the whole east ladder is
    # inside that via's 0.6 mm pad, so a one-axis search could only refuse.
    # The south candidates clear the 3.3 V diagonal at y 6.15 (0.50 mm) and
    # H1's 2.7 mm hole (hole to hole 0.25 mm, so 1.75 mm from its centre).
    cands = [(1.12 + 0.02 * k, 0.0) for k in range(26)]
    cands += [(dx, dy) for dy in (-1.75, -1.95, -2.15)
              for dx in (0.52, 0.0, 1.02, -0.52, 1.52)]
    off, why_not = g.find(
        lambda d: ("GND", (round(c72[0] + d[0], 3), round(c72[1] + d[1], 3)),
                   0.3, 0.6),
        cands, probe=g.probe_via)
    if off is None:
        msg = ("WEST: no legal via for C7's ground pad in %d candidates east "
               "and south; closest was %s" % (len(cands), why_not[0]))
        print("  " + msg)
        log["refusals"].append(("copper/c7-gnd-via", msg))
        off = (1.12, 0.0)
    log["c7_gnd_via_offset"] = list(off)
    g.via("GND", (round(c72[0] + off[0], 3), round(c72[1] + off[1], 3)),
          drill=0.3, size=0.6)

    g.because("the west zone: three parallel lanes from the hops to the ToF "
              "connector, spaced by the clearance rule")
    # -- the west zone: 3.3 V, SDA and SCL from the hops to the ToF land ----
    # Three parallel lanes between J5's mounting tabs and the 5 V run, then
    # straight down. The eastmost drop takes the lowest lane, so no lane
    # crosses another's descent, and 3.3 V goes down THROUGH J5 pad 2, which
    # is on its own net. Builds 1 to 4 left this to the router and it reported
    # "no legal path" for nine 3.3 V joins in a row.
    ends = {"HAT_3V3": (pad(b, "J5.2")[0], WEST_RAIL_Y),
            "i2c3/SDA": (pad(b, "J5.3")[0], pad(b, "J5.3")[1] + 0.6),
            "i2c3/SCL": (pad(b, "J5.4")[0], pad(b, "J5.4")[1] + 0.6)}
    log["west_band"] = WEST_BAND
    laid_lanes = []

    def lane_pts(drop_x, lane_y, turn_x, end_x, end_y):
        """Down out of the hop, west along the lane, down at `turn_x`, west
        to the pad. `turn_x == end_x` is the straight two-bend path."""
        pts = [(drop_x, HOP_BOT)]
        if abs(lane_y - HOP_BOT) > 1e-6:
            pts.append((drop_x, lane_y))
        pts.append((turn_x, lane_y))
        pts.append((turn_x, end_y))
        if abs(turn_x - end_x) > 1e-6:
            pts.append((end_x, end_y))
        return pts

    # west_lanes() gives the y the CLEARANCE RULE asks for against the hop
    # vias and the lane above it. It knows nothing about what the placer then
    # put in the band, so each lane is SEARCHED: first straight down at the
    # pad's own x over a range of lane y, then, if nothing clears, turning
    # down early and approaching the pad from the east along its own y. The
    # ToF connector's 2.4 x 2.0 mm mounting tab is why the second family
    # exists: it blocks 1.5 mm of the SCL lane's band at every y tried, so no
    # straight path to J5 pad 4 clears it.
    for net, drop_x, lane_y, w in WEST_LANES:
        end_x, end_y = ends[net]
        # UP AS WELL AS DOWN (round 5). west_lanes() subtracts 0.05 mm of
        # margin from the clearance rule, and for SDA that put the lane at
        # 17.925 -- 0.150 mm from J5's mounting-tab pad at y 17.70 against a
        # 0.155 mm bound, so every one of 261 downward candidates measured a
        # breach and the lane was refused for two rounds while the rule
        # itself allowed 17.975. Two steps up are tried first.
        cands = [(round(lane_y + 0.025 * k, 4), end_x) for k in (1, 2)]
        cands += [(round(lane_y - 0.025 * k, 4), end_x) for k in range(41)]
        cands += [(round(lane_y - 0.025 * k, 4), round(end_x + 0.2 * j, 4))
                  for j in range(1, 21) for k in range(0, 41, 4)]
        idx, why_not = g.find(
            lambda i: (net, lane_pts(drop_x, cands[i][0], cands[i][1],
                                     end_x, end_y), w),
            range(len(cands)))
        if idx is None:
            msg = ("WEST: no clear path for the %s lane in %d candidates; "
                   "closest was %s" % (net, len(cands), why_not[0]))
            print("  " + msg)
            log["refusals"].append(("copper/west-lane/" + net, msg))
            y, turn_x = lane_y, end_x
        else:
            y, turn_x = cands[idx]
        laid_lanes.append({"net": net, "drop_x": drop_x, "lane_y": y,
                           "turn_x": turn_x, "width": w,
                           "rule_y": lane_y})
        g.track(net, lane_pts(drop_x, y, turn_x, end_x, end_y), width=w)
    log["west_lanes"] = laid_lanes
    # west along y 13.2, into C6's own 3.3 V pad, and on down the board's
    # west edge to the second cap and the south row: U4 is 5.0 mm wide and
    # there is no room to pass it on the east without walling R15 and R16 in.
    g.track("HAT_3V3", [(pad(b, "J5.2")[0], WEST_RAIL_Y),
                        (0.60, WEST_RAIL_Y), (0.60, 6.30), (c71[0], 6.30)],
            width=0.3)
    # DOWN TO THE RAIL, NOT TO 0.23 mm ABOVE IT. Round 4 ended this leg at
    # C6.1's y + 0.15 = 12.53 while the rail it was meant to join runs at
    # 12.3025, so it stopped 0.2275 mm short and KiCad reported
    # `track_dangling` on it for three rounds. Copper that ends in nothing is
    # a defect, and the end is computed from the rail now.
    g.track("HAT_3V3", [(p3[0], WEST_RAIL_Y), (p3[0], rail_y)],
            width=0.3)
    return log


def tidy_vias(b, plan):
    """Remove every via the finished board does not use, and every via whose
    HOLE overlaps another via's hole on the same net. Returns rows.

    TWO REAL FAB DEFECTS, BOTH FROM BUILD 13 OF ROUND 5, neither of them a
    KiCad error:

      * `hole_to_hole ... actual 0.0000 mm`: two i2c3/SCL vias at
        (49.800, 17.300) and (49.900, 17.100), 0.224 mm apart, with 0.3 mm
        drills. The board house drills one hole through both and the copper
        between them is gone. KiCad grades it a WARNING, so a build that
        counts only errors ships it.
      * `via_dangling`: the i2c3/SDA hop via at (48.20, 23.00) had the B.Cu
        lane on one side and nothing on the other, because the router took
        SDA somewhere else after the lane was laid. A barrel that goes
        nowhere is a hole the board house charges for.

    IT IS MEASURED, NOT ASSERTED: every removal is checked by re-reading the
    net's copper pieces, and a via whose removal opens a join is PUT BACK.
    """
    import pcbnew
    vias = [t for t in b._pcb.GetTracks()
            if t.Type() == pcbnew.PCB_VIA_T]
    segs = [t for t in b._pcb.GetTracks()
            if t.Type() == pcbnew.PCB_TRACE_T or t.Type() == pcbnew.PCB_ARC_T]
    hole_clr = 0.25          # board_rules min_hole_to_hole
    rows = []

    def xy(v):
        pos = v.GetPosition()
        return (pos.x / 1e6, pos.y / 1e6)

    def _seg_dist(ax, ay, bx, by, px, py):
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx +
                                                   (py - ay) * dy) / L2))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

    def used_layers(v):
        """The copper layers that actually reach this via.

        THE WHOLE SEGMENT, NOT ITS ENDPOINTS. Build 15 of round 5 tested
        endpoints only and removed the third V5_HAT via at (6.985, 22.150),
        which is one of the three deliberate barrels of the 5 V lane beside
        H3: the 1.5 mm F.Cu run passes straight THROUGH it on its way from
        (6.985, 23.35) to (6.985, 19.78), so no endpoint is near it and the
        test read it as a barrel going nowhere. That via carries 0.74 A.
        """
        vx, vy = xy(v)
        r = v.GetWidth() / 2e6
        out = set()
        for t in segs:
            w = t.GetWidth() / 2e6
            if t.GetNetname() != v.GetNetname():
                continue
            a, e2 = t.GetStart(), t.GetEnd()
            if _seg_dist(a.x / 1e6, a.y / 1e6, e2.x / 1e6, e2.y / 1e6,
                         vx, vy) <= r + w:
                out.add(t.GetLayerName())
        for fp in b._pcb.GetFootprints():
            for q in fp.Pads():
                if q.GetNetname() != v.GetNetname():
                    continue
                qp = q.GetPosition()
                bb = q.GetBoundingBox()
                if abs(qp.x / 1e6 - vx) <= bb.GetWidth() / 2e6 + r and \
                        abs(qp.y / 1e6 - vy) <= bb.GetHeight() / 2e6 + r:
                    for ly in ("F.Cu", "B.Cu"):
                        if q.IsOnLayer(b._layer_id(ly)):
                            out.add(ly)
        return out

    drop = []
    seen = []
    for v in vias:
        vx, vy = xy(v)
        d = v.GetDrill() / 1e6 if hasattr(v, "GetDrill") else 0.3
        clash = None
        for (ox, oy, od, ov) in seen:
            if ov.GetNetname() != v.GetNetname():
                continue
            gap = math.hypot(ox - vx, oy - vy) - d / 2.0 - od / 2.0
            if gap < hole_clr:
                clash = (ox, oy, round(gap, 4))
                break
        if clash is not None:
            drop.append((v, "hole %.4f mm from the %s via at (%.3f, %.3f), "
                            "rule %.2f" % (clash[2], v.GetNetname(),
                                           clash[0], b._y(clash[1]),
                                           hole_clr)))
            continue
        # A STITCHING VIA TOUCHES NO TRACK ON PURPOSE. Build 14 of round 5
        # ran this test over every net and removed 55 vias, 53 of them the
        # GND stitching and island-anchor vias, which sit inside the pour and
        # reach it through the zone fill rather than through a track. The
        # F.Cu ground fill then came apart and `unrouted` went 0 -> 1 with
        # "Zone [GND] on F.Cu / Zone [GND] on F.Cu". A poured net's via is
        # used by the pour, so only non-plane nets are tested here.
        if v.GetNetname() not in PLANE_CLASSES:
            ul = used_layers(v)
            if len(ul) < 2:
                drop.append((v, "reaches copper on %s only, so the barrel "
                                "goes nowhere" % (sorted(ul) or ["nothing"],)))
                continue
        seen.append((vx, vy, d, v))
    kept, removed = [], []
    for v, why in drop:
        net = v.GetNetname()
        before = len(plan.open_joins())
        b._pcb.Remove(v)
        after = len(plan.open_joins())
        if after > before:
            b._pcb.Add(v)
            kept.append({"net": net, "at": (round(xy(v)[0], 3),
                                            round(b._y(xy(v)[1]), 3)),
                         "why": why, "put_back": "removing it opened a join"})
        else:
            removed.append({"net": net, "at": (round(xy(v)[0], 3),
                                               round(b._y(xy(v)[1]), 3)),
                            "why": why})
    rows = {"removed": removed, "put_back": kept,
            "vias_before": len(vias), "vias_after": len(vias) - len(removed)}
    print("  via tidy: %d of %d removed, %d put back"
          % (len(removed), len(vias), len(kept)))
    for r in removed + kept:
        print("    %-12s (%7.3f, %7.3f)  %s"
              % (r["net"], r["at"][0], r["at"][1], r["why"]))
    return rows


def copper_fingerprint(b):
    """One number for the whole copper layout: sha256 over every track, via
    and pad, sorted and rounded to the nanometre, first 16 hex characters.

    WHY. Round 4 found the router non-reproducible by dumping two meter.json
    files and diffing 24 rows by hand. That works once. A fingerprint makes
    the question one line: run the build twice, compare 16 characters. It
    covers copper only, because that is what the router decides; the
    silkscreen and the zone fills follow from it.
    """
    import hashlib
    items = []
    for t in b._pcb.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            items.append("v|%s|%d|%d|%d|%d" % (t.GetNetname(), p.x, p.y,
                                               t.GetWidth(), t.GetDrill()))
        else:
            a, z = t.GetStart(), t.GetEnd()
            items.append("t|%s|%d|%d|%d|%d|%d|%d"
                         % (t.GetNetname(), a.x, a.y, z.x, z.y,
                            t.GetWidth(), t.GetLayer()))
    for f in b._pcb.GetFootprints():
        for q in f.Pads():
            p = q.GetPosition()
            items.append("p|%s.%s|%s|%d|%d" % (f.GetReference(), q.GetNumber(),
                                               q.GetNetname(), p.x, p.y))
    h = hashlib.sha256("\n".join(sorted(items)).encode()).hexdigest()
    return h[:16]


def v5_report(b):
    """Resistance of the 5 V path, from the tracks actually on the board."""
    rho, t = 1.72e-8, 35e-6
    tot = 0.0
    segs = []
    for tr in b._pcb.GetTracks():
        if tr.GetClass() == "PCB_VIA" or tr.GetNetname() != "V5_HAT":
            continue
        L = tr.GetLength() / 1e6
        w = tr.GetWidth() / 1e6
        segs.append((round(L, 2), w, "F" if tr.GetLayer() == 0 else "B"))
    # the lane is two layers in parallel: count its F and B halves once each
    f_len = sum(L for L, w, s in segs if s == "F")
    lane = sum(L for L, w, s in segs if s == "B" and w == 0.6)
    for L, w, s in segs:
        r = rho * (L / 1e3) / (w / 1e3 * t)
        if w == 0.6:
            r = r / 2.0 if s == "F" else 0.0
        tot += r
    return {"segments": segs, "copper_mm_F": round(f_len, 1),
            "lane_mm_parallel": round(lane, 1),
            "resistance_mohm": round(tot * 1e3, 1),
            "drop_mV_at_2p75A": round(tot * 2.75 * 1e3, 1),
            "method": "rho 1.72e-8 ohm m, 35 um copper, each F.Cu segment "
                      "L/(w t); the 0.6 mm lane counted as two layers in "
                      "parallel; vias not counted"}


JLC = ("JLCPCB capability page, fetched to "
       "ce-pcb/data/pages/jlcpcb-capabilities.txt")

# LCSC part numbers, every one READ OUT of Pollen Robotics' own BOM for the
# official robot HAT, which is in this repo: research/cable-review-2026-09-09/
# "PCB source files/Official HAT C1/ASE01187-C1_elec_RPI_Robot_HAT_BOM.csv".
# Same part, same package, on a board that was built. A line with no code here
# keeps an EMPTY cell and is counted in BOM-NOTES.txt.
PUB_BOM = ('Pollen Robotics ASE01187-C1 robot HAT BOM (research/'
           'cable-review-2026-09-09/PCB source files/Official HAT C1/'
           'ASE01187-C1_elec_RPI_Robot_HAT_BOM.csv)')
LCSC = {
    "100nF": ("C307331", PUB_BOM + " line 'C11,C14,... 0402 100n'"),
    "1uF": ("C52923", PUB_BOM + " line 'C1,C10,... 0402 1u'"),
    "10k": ("C25744", PUB_BOM + " line 'R1,R12,... 0402 10k'"),
    "20k": ("C25765", PUB_BOM + " line 'R28 0402 20k'"),
    "0R": ("C17168", PUB_BOM + " line 'R14,R15,... 0402 0R'"),
    "5V1 zener": ("C151348", PUB_BOM + " line 'D4 D_SOD-323 5V1'"),
    "600R@100MHz": ("C76884", PUB_BOM + " line 'FB1 0402 1.3A 600R@100MHz'"),
    "BMI088": ("C194919", PUB_BOM + " line 'U11 Bosch_LGA-16 BMI088'"),
    "TLV320AIC3104IRHB": ("C181753",
                          PUB_BOM + " line 'U2 VQFN-32-1EP TLV320AIC3104IRHBR'"),
    "SN74LVC1G125DBV": ("C3040625",
                        PUB_BOM + " line 'U6 SOT-23-5 SN74LVC1G125DBV'"),
    "SN74LVC1G126DBV": ("C7834",
                        PUB_BOM + " line 'U7 SOT-23-5 SN74LVC1G126DBVR'"),
    "MMBT3906": ("C727128", PUB_BOM + " line 'Q1 SOT-23 MMBT3906'"),
    "BM04B-SRSS-TB": ("C160390",
                      PUB_BOM + " line 'J5,J6,J7,J8 JST_SH_BM04B-SRSS-TB'"),
    "12M": ("C7425459", PUB_BOM + " line 'Y1 Oscillator_SMD_Abracon_ASDMB-"
                                  "4Pin_2.5x2.0mm 12 MHz' — SAME FOOTPRINT AND "
                                  "FREQUENCY, DIFFERENT MANUFACTURER PART than "
                                  "the YXC this board names"),
}
COPPER_ONLY = {"JP1", "TP1"}   # copper, not parts: never listed as fitted


def lcsc_for(val):
    """The order code for a BOM value, matched on WHOLE WORDS.

    ROUND 3 ORDERED A JUMPER WHERE THE CODEC'S AVDD FILTER GOES. fab() did
    `if key in val` over LCSC, and "0R" is a substring of "600R@100MHz", so
    FB1, a 600 ohm ferrite bead, took the 0 ohm resistor's code C17168. A
    substring is not a part number. The value is split on whitespace and a
    key matches only as a whole word, or, for a key that contains a space,
    as a whole phrase. `self_test()` break 3 asserts FB1 -> C76884 and
    R6 -> C17168, and fails if either moves.
    """
    words = set(val.split())
    for key in sorted(LCSC, key=len, reverse=True):
        if key == val or key in words or (" " in key and key in val):
            return LCSC[key]
    return None


PLANE_CLASSES = {"GND"}        # poured, not routed: a pour has no track width


def class_why(name):
    """The reason recorded against a net class, by NAME and not by index.
    Inserting TRUNK3V3 shifted every index, and `CLASSES[6][4]` in the router
    setup would have quietly handed the audio class's reason to the 1.8 V
    rail."""
    for n, nets, clr, w, why in CLASSES:
        if n == name:
            return why
    raise KeyError(name)


def widths_from_project(pro_path):
    """The minimum width per net, READ BACK OUT OF THE .kicad_pro that KiCad
    itself will open. This is what `cepcb.meter.rows_class_width` grades.

    ONE NUMBER PER NET, AND IT IS KICAD'S COPY OF IT. Round 3 carried three
    numbers for HAT_3V3: a WIDTHS literal here said 0.26 mm, the CLASSES
    table said 0.30, and DESIGN.md R7 asked 0.40. The grader read the
    literal, so `class_width PASS` meant only "the copper matches the loosest
    number written down". V5_HAT was worse: 1.5 mm in the class, 0.6 mm in
    the literal, and 12.81 mm of 0.6 mm copper on the board that no rule
    touched.

    Nothing is typed here. `Board.netclass()` writes each CLASSES row into the
    project file; the hand copper and the router take their widths from the
    same rows. For the three nets that genuinely change width along their
    length the class carries the NARROWEST intended conductor and its `why`
    names the wider parts, so a segment can only fail by being narrower than
    the design says anywhere.

    KiCad's own DRC cannot do this job: `min_track_width` in the project is
    0.15 mm and a netclass `track_width` is a default for new tracks, not a
    constraint. The meter is the only thing that grades it, which is why it
    reads the number from here rather than from a second table.
    """
    ns = json.load(open(pro_path)).get("net_settings", {})
    by_name = {c["name"]: c for c in ns.get("classes", [])}
    out = {}
    for pat in ns.get("netclass_patterns", []):
        if pat["netclass"] in PLANE_CLASSES:
            continue
        cls = by_name.get(pat["netclass"])
        if cls is not None:
            out[pat["pattern"]] = float(cls["track_width"])
    if not out:
        raise SystemExit("widths_from_project: %s carries no netclass "
                         "patterns, so class_width would grade nothing"
                         % pro_path)
    return out


def meter_spec(b, extra=()):
    return {
        "extra_rows": list(extra),
        "currents": {n: {"mA": mA, "cite": cite,
                         "exempt_pads": ["C1.1", "C2.1"] if n == "VBAT_F"
                         else []} for n, (mA, cite) in CURRENTS.items()},
        "decoupling": [{"cap": c, "pin": p, "max_mm": DECOUPLE_MAX,
                        "cite": None, "why": DECOUPLE_WHY}
                       for c, p in DECOUPLING],
        "widths": widths_from_project(os.path.join(OUT, NAME + ".kicad_pro")),
        "neck_mm": 1.0,
        "gnd_via": {"net": "GND", "max_mm": 1.0, "exempt": {
            "U4.4": "the IMU's north row is NC, GND, 3V3, GND, NC, GND, 3V3 "
                    "on a 0.5 mm pitch. A via of its own for each ground pin "
                    "leaves 0.4 mm between the via pads and pin 3's 3.3 V "
                    "escape needs 0.45 mm to thread them, so pins 4 and 6 stub "
                    "into the solid F.Cu ground fill, which the flanking vias "
                    "and the stitching lattice tie to the plane. DESIGN.md R17 "
                    "revised for this land, with these numbers",
            "U4.6": "same land, same reason: its stub joins the F.Cu ground "
                    "fill and the nearer flanking via is 1.05 mm away",
            "J5.MP": "the ToF connector's two mounting tabs are solder "
                     "anchors, not a return path: the ground pin of that "
                     "cable is J5 pad 1. bond() put a via 1.05 mm from the "
                     "tab's copper, which is as close as the tab's own "
                     "1.2 x 1.8 mm pad allows"},
                    "why": "DESIGN.md R17: every surface ground pad within "
                           "1.0 mm of a layer change, measured to the pad's "
                           "copper edge"},
        "via_current": [
            {"name": "V5-lane", "net": "V5_HAT",
             "rect": [6.4, 22.0, 7.6, 23.8], "mA": 1375, "plating_um": 18,
             "cite": JLC + ': "Average Hole Plating Thickness 18um"',
             "why": "the 0.6 mm 5 V lane beside H3 is the same length and "
                    "width on both layers between the same two nodes (J1.2's "
                    "plated hole and these vias), so the B.Cu half carries "
                    "half of the fuse's 2.60 A hold current at 5 V"}],
        "silk": {"max_mm": 3.0, "min_height_mm": 1.0,
                 "skip_refs": ["H1", "H2", "H3", "H4"],
                 "fab_drawing": os.path.join(OUT, "assembly-top.svg"),
                 "why": JLC + ': "Minimum text height 40 mil (1.0mm)"'},
        "planes": [{"net": "GND", "layer": "B.Cu"}],
        "layer_budget": {"layer": "B.Cu", "exclude_nets": ["GND"],
                         "max_total_mm": 30.0, "max_run_mm": 7.5,
                         "exempt": [[5.0, 23.4, 60.0, 30.0]],
                         "why": "DESIGN.md R17: at most 30 mm of non-GND copper "
                                "on B.Cu and no run over 7.5 mm, outside the "
                                "socket pin field (40 THT pads already cut the "
                                "plane there)"},
        "detour": {"max_ratio": 2.0, "min_mst_mm": 3.0,
                   "why": "our limit: routed copper at most 2x the pads' MST",
                   "skip_nets": ["GND"]},
    }


def polarity_mark(b, plus_pin, minus_pin, size=1.0, thickness=0.15):
    """DESIGN.md R5's '+' beside J2 pad 1, in a spot that is MEASURED.

    Build 19 of round 5 typed (45.10, 2.30), which is the middle of the
    2.20 mm gap between J2's two 2.60 mm wire pads. `place_refs()` then put
    J2's own reference in the same place -- it cannot see a board-level text,
    only footprint silk -- and KiCad reported `silk_overlap: Reference field
    of J2 / PCB text '+'`. So the mark goes down AFTER every reference, and
    its box is measured against every pad, hole and visible silk item on the
    front, nearest the pin it marks first. It must also stay closer to the
    plus pad than to the minus pad, or it marks nothing.
    """
    import pcbnew
    H = b._h

    def box(item):
        bb = item.GetBoundingBox()
        return (bb.GetLeft() / 1e6, H - bb.GetBottom() / 1e6,
                bb.GetRight() / 1e6, H - bb.GetTop() / 1e6)

    def gap(a, c):
        dx = max(c[0] - a[2], a[0] - c[2], 0.0)
        dy = max(c[1] - a[3], a[1] - c[3], 0.0)
        if dx == 0.0 and dy == 0.0:
            return -1.0
        return (dx * dx + dy * dy) ** 0.5 if (dx and dy) else max(dx, dy)

    obstacles = []
    for fp in b._pcb.GetFootprints():
        for q in fp.Pads():
            if q.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH,
                                    pcbnew.PAD_ATTRIB_NPTH) or \
                    q.IsOnLayer(b._layer_id("F.Cu")):
                obstacles.append(("pad", box(q)))
        for it in list(fp.GraphicalItems()) + [fp.Reference(), fp.Value()]:
            # a PCB_SHAPE has no IsVisible(); only text fields do
            vis = it.IsVisible() if hasattr(it, "IsVisible") else True
            if vis and it.GetLayerName() in ("F.Silkscreen", "F.SilkS"):
                obstacles.append(("silk", box(it)))
    px, py = b.pad_xy(plus_pin)
    mx, my = b.pad_xy(minus_pin)
    t = pcbnew.PCB_TEXT(b._pcb)
    t.SetText("+")
    t.SetLayer(b._layer_id("F.Silkscreen"))
    t.SetTextSize(pcbnew.VECTOR2I(int(size * 1e6), int(size * 1e6)))
    t.SetTextThickness(int(thickness * 1e6))
    cands = []
    for i in range(-14, 15):
        for j in range(-14, 15):
            x, y = round(px + 0.2 * i, 3), round(py + 0.2 * j, 3)
            if math.hypot(x - px, y - py) >= math.hypot(x - mx, y - my):
                continue          # nearer the minus pad: it would mislead
            if not (0.8 <= x <= W - 0.8 and 0.8 <= y <= H - 0.8):
                continue
            cands.append((math.hypot(x - px, y - py), x, y))
    why_not = None
    for _d, x, y in sorted(cands):
        t.SetPosition(pcbnew.VECTOR2I(int(x * 1e6), int(b._y(y) * 1e6)))
        tb = box(t)
        # TWO THRESHOLDS, AND BOTH ARE BOUNDING-BOX GAPS. KiCad's boxes are
        # generous at both ends: J2 pad 1 is 2.60 mm of copper and its box is
        # 2.824 mm (the mask expansion), and a 1.0 mm '+' has 1.0 mm of ink
        # in a 1.488 x 1.696 mm box. So 0.15 mm of BOX gap to a pad is about
        # 0.50 mm of ink to copper. Measured: the only window that is also
        # nearer J2 pad 1 than pad 2 is x 45.36 to 45.40, 0.04 mm wide, at a
        # 0.20 mm box gap -- which is why this is 0.15 and says so.
        worst = None
        for kind, ob in obstacles:
            gp = gap(tb, ob)
            if gp < (0.15 if kind == "pad" else 0.2):
                worst = (kind, round(gp, 4))
                break
        if worst is None:
            b._pcb.Add(t)
            near = sorted((round(gap(tb, ob), 4), kind)
                          for kind, ob in obstacles)[:2]
            print("  polarity mark '+' at (%.2f, %.2f): %.2f mm from %s, "
                  "%.2f mm from %s, nearest silk/pad box gaps %s"
                  % (x, y, math.hypot(x - px, y - py), plus_pin,
                     math.hypot(x - mx, y - my), minus_pin, near))
            return {"at": (x, y), "pin": plus_pin, "gaps": near,
                    "candidates": len(cands)}
        if why_not is None:
            why_not = worst      # the NEAREST candidate's reason, not the last
    print("  NO SPOT for the '+' mark in %d candidates; the nearest one was "
          "blocked by %s" % (len(cands), why_not))
    return {"at": None, "pin": plus_pin, "candidates": len(cands),
            "closest": why_not}


def assembly_drawing(path):
    """F.Fab + Edge.Cuts: the drawing that names every part, including the
    ones whose reference has no readable spot on the silkscreen."""
    svg = os.path.join(OUT, "assembly-top.svg")
    subprocess.run([KICAD_CLI, "pcb", "export", "svg", "-o", svg, "--layers",
                    "F.Fab,Edge.Cuts", "--mode-single", "--page-size-mode",
                    "2", "--exclude-drawing-sheet", path],
                   capture_output=True, text=True, timeout=300)
    png = os.path.join(OUT, "assembly-top.png")
    if os.path.exists(svg) and shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-z", "24", "-b", "white", "-o", png,
                        svg], capture_output=True, timeout=300)
    return svg


def plots(path):
    for side, layers, mirror in (
            ("top", "F.Cu,F.Silkscreen,F.Mask,Edge.Cuts", False),
            ("bottom", "B.Cu,B.Silkscreen,B.Mask,Edge.Cuts", True)):
        svg = os.path.join(OUT, "%s.svg" % side)
        cmd = [KICAD_CLI, "pcb", "export", "svg", "-o", svg, "--layers",
               layers, "--mode-single", "--page-size-mode", "2",
               "--exclude-drawing-sheet"]
        if mirror:
            cmd.append("--mirror")
        cmd.append(path)
        subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        png = os.path.join(OUT, "%s.png" % side)
        if os.path.exists(svg) and shutil.which("rsvg-convert"):
            subprocess.run(["rsvg-convert", "-z", "24", "-b", "white", "-o",
                            png, svg], capture_output=True, timeout=300)


def fab(path, m, summary, drc):
    """Gerbers, drill, positions, BOM and ORDER-NOTES.txt.

    `drc` IS A PARAMETER AND NOT A GLOBAL. Round 3's commit 2b64c3d2 changed
    the last line of this function to `write_order_notes(m, summary, drc)`
    without adding `drc` to the signature, so every build died here with
    `NameError: name 'drc' is not defined` after the Gerbers had been
    re-exported and before ORDER-NOTES.txt was written. The run therefore
    left a fab folder carrying Gerbers and NO verdict, which is the one thing
    this folder must never do. Nothing writes to out/fab until every file it
    will hold has been built in memory below.
    """
    os.makedirs(FAB, exist_ok=True)
    for f in os.listdir(FAB):
        os.remove(os.path.join(FAB, f))
    subprocess.run([KICAD_CLI, "pcb", "export", "gerbers", "-o", FAB + "/",
                    path], capture_output=True, text=True, timeout=300)
    subprocess.run([KICAD_CLI, "pcb", "export", "drill", "-o", FAB + "/",
                    path], capture_output=True, text=True, timeout=300)
    subprocess.run([KICAD_CLI, "pcb", "export", "pos", "--format", "csv",
                    "--units", "mm", "--side", "both", "-o",
                    os.path.join(FAB, NAME + "-pos.csv"), path],
                   capture_output=True, text=True, timeout=300)
    rows = {}
    for ref, fpid, val, at, r, side, fitted, note in PARTS:
        if ref.startswith("H") or ref in COPPER_ONLY:
            continue
        key = (val, fpid.split(":")[-1], fitted)
        rows.setdefault(key, []).append(ref)
    nocode = []
    with open(os.path.join(FAB, NAME + "-bom.csv"), "w") as fh:
        fh.write("Comment,Designator,Footprint,Quantity,Fitted,"
                 "LCSC Part #,Source of the part number\n")
        for (val, fp, fitted), refs in sorted(rows.items(),
                                              key=lambda kv: kv[1][0]):
            hit = lcsc_for(val)
            lcsc, cite = hit if hit else ("", "")
            if not lcsc and fitted:
                nocode.append("%s (%s)" % (",".join(sorted(refs)), val))
            fh.write('"%s","%s","%s",%d,%s,%s,"%s"\n' % (
                val, ",".join(sorted(refs)), fp, len(refs),
                "yes" if fitted else "DNF", lcsc, cite))
    with open(os.path.join(FAB, "BOM-NOTES.txt"), "w") as fh:
        fh.write(
            "microduck head board rev B: what the BOM can and cannot be "
            "ordered from\n"
            "================================================================"
            "=======\n\n"
            "An order code is PRESENT or ABSENT in the LCSC column, never a "
            "sentence:\nJLCPCB's importer reads any text there as a part "
            "number, matches nothing,\nand drops the line from the assembly "
            "with no error (ce-pcb CLAUDE.md 4c).\n\n"
            "Every code below was read out of Pollen Robotics' own BOM for "
            "the official\nrobot HAT, in this repo at\n"
            "  research/cable-review-2026-09-09/PCB source files/Official HAT "
            "C1/\n  ASE01187-C1_elec_RPI_Robot_HAT_BOM.csv\n"
            "It is the same part in the same package on a board that was "
            "manufactured.\nNothing here was typed from memory and no price "
            "was fetched.\n\n"
            "%d fitted line(s) have NO part number and cannot be ordered "
            "yet:\n%s\n\n"
            "JP1, TP1 and the four mounting holes are copper, not parts, and "
            "are not\nlisted as fitted.\n"
            % (len(nocode), "\n".join("  - " + n for n in nocode) or "  none"))
    summary["bom_without_code"] = nocode
    write_order_notes(m, summary, drc)
    missing = [f for f in ("ORDER-NOTES.txt", "BOM-NOTES.txt",
                           NAME + "-bom.csv", NAME + "-pos.csv")
               if not os.path.exists(os.path.join(FAB, f))]
    if missing:
        raise SystemExit("out/fab is incomplete: %s. Gerbers must never ship "
                         "without the verdict beside them." % missing)


def write_numbers(m, summary, drc):
    """out/NUMBERS.md: every measured number in this board, written from the
    rows the meter just produced.

    WHY THIS FILE EXISTS. The round 2 checker compared all 47 numeric rows of
    DESIGN.md section 3.2 against the .kicad_pcb and found 47 of 47 disagreed,
    one of them by 39.2 mm. The README carried a meter table typed by hand as
    well. A number a person retypes is a number that goes stale, so the README
    and DESIGN.md now point HERE and this file is generated on every build.
    """
    rows = {r["row"]: r for r in m["rows"]}
    drc_err = sum(r["value"] or 0 for r in m["rows"]
                  if r["row"].startswith("drc/") and r["verdict"] == "FAIL")
    warn = 0
    errs = 0
    for v in (drc or {}).get("violations", []):
        if v.get("severity") == "warning":
            warn += 1
        elif v.get("severity") == "error":
            errs += 1
    L = ["# Head board rev B: the measured numbers",
         "",
         "Generated by `board.py` on every build, from `out/meter.json` and",
         "`out/drc.json`. Nothing here is typed. Built %s, %.1f s."
         % (time.strftime("%Y-%m-%d %H:%M"), summary["seconds"]),
         "",
         "## Verdict",
         "",
         "| measure | value |",
         "|---|---|",
         "| layout meter | **%s** |" % m["verdict"],
         "| KiCad DRC errors | %d |" % errs,
         "| KiCad DRC warnings | %d |" % warn,
         "| unconnected items | %s |" % rows.get("unrouted", {}).get("value"),
         "| meter rows FAIL | %d |" % sum(1 for r in m["rows"]
                                          if r["verdict"] == "FAIL"),
         "| meter rows CANNOT DETERMINE | %d |"
         % sum(1 for r in m["rows"] if r["verdict"] == "CANNOT DETERMINE"),
         "| meter rows PASS | %d |" % sum(1 for r in m["rows"]
                                          if r["verdict"] == "PASS"),
         "| copper audit conflicts (exact geometry) | %d |"
         % len(summary.get("copper_audit", [])),
         "| hand-laid copper breaches at the gate | %d |"
         % len(summary.get("gate", [])),
         "",
         "## Every meter row",
         "",
         meter.table(m, 240),
         "",
         "## Where every part sits",
         "",
         "Read off the saved board, board frame, mm, origin lower-left, +Y up.",
         "",
         "| ref | x | y | rot | side |",
         "|---|---|---|---|---|"]
    import pcbnew
    pcb = pcbnew.LoadBoard(os.path.join(OUT, NAME + ".kicad_pcb"))
    eb = pcb.GetBoardEdgesBoundingBox()
    H = eb.GetBottom() / 1e6
    got = []
    for fp in pcb.GetFootprints():
        q = fp.GetPosition()
        got.append((fp.GetReference(), q.x / 1e6, H - q.y / 1e6,
                    fp.GetOrientationDegrees(),
                    "bottom" if fp.IsFlipped() else "top"))
    for r, x, y, rot, side in sorted(got):
        L.append("| %s | %.3f | %.3f | %.1f | %s |" % (r, x, y, rot, side))
    L.append("")
    path = os.path.join(OUT, "NUMBERS.md")
    open(path, "w").write("\n".join(L) + "\n")
    print("  wrote %s (%d part positions)" % (path, len(got)))
    return path


def write_order_notes(m, summary, drc=None):
    """The honest verdict, written from the rows the meter just measured —
    never from a sentence somebody remembered to update.

    ONE FILE, ONE NUMBER. The round 2 checker found three different DRC
    counts in this package: ORDER-NOTES said 16, README said 14 plus 4
    warnings, and the meter's rows summed to 14. Round 3 shipped a fourth:
    this file said 2 where KiCad's own report said 0, because it counted
    every `drc/*` row the METER grades FAIL and the meter grades
    `track_dangling` FAIL although KiCad calls it a warning. KiCad's errors
    and KiCad's warnings are now counted separately, from drc.json, and the
    meter's stricter verdict is printed as the meter's."""
    rows = {r["row"]: r for r in m["rows"]}
    if drc is None:
        dp = os.path.join(OUT, "drc.json")
        drc = json.load(open(dp)) if os.path.exists(dp) else {}
    vio = drc.get("violations", []) if drc else []
    drc_err = sum(1 for v in vio if v.get("severity") == "error")
    drc_warn = sum(1 for v in vio if v.get("severity") == "warning")
    meter_fail_drc = sum(1 for r in m["rows"]
                         if r["row"].startswith("drc/")
                         and r["verdict"] == "FAIL")
    un = rows.get("unrouted", {}).get("value")
    bad = [r for r in m["rows"] if r["verdict"] == "FAIL"]
    cd = [r for r in m["rows"] if r["verdict"] == "CANNOT DETERMINE"]
    lines = [
        "microduck head board rev B: order notes",
        "=======================================",
        "",
        "VERDICT: %s.%s" % (m["verdict"],
                            "" if m["verdict"] == "PASS" else
                            " Do not order this board."),
        "",
        "Measured on this exact file (out/meter.md has every row, out/drc.json",
        "is KiCad's own report):",
        "  KiCad DRC errors:           %d" % drc_err,
        "  KiCad DRC warnings:         %d" % drc_warn,
        "  unrouted connections:       %s" % un,
        "  meter rows over a drc type: %d (the meter grades some of KiCad's"
        % meter_fail_drc,
        "                              warnings FAIL; the reason is on each row)",
        "  layout meter summary:       %s" % m["verdict"],
        "  fitted BOM lines with no part number: %d"
        % len(summary.get("bom_without_code", [])),
        "",
        "Every row the meter FAILED:",
    ]
    lines += ["  - %s = %s: %s" % (r["row"], r["value"], r["detail"][:300])
              for r in bad] or ["  none"]
    lines += ["", "Every row the meter could not determine:"]
    lines += ["  - %s: %s" % (r["row"], r["detail"][:220]) for r in cd] or \
        ["  none"]
    lines += [
        "",
        "Assembly drawing: out/assembly-top.svg (F.Fab + Edge.Cuts) names "
        "every",
        "part, including the %d reference(s) with no readable silkscreen spot."
        % len(summary.get("silk_hidden", []) or []),
        "BOM-NOTES.txt beside this file says which lines can be ordered.",
        "",
        "Open before any order, each one a reason on its own:",
        "  1. U1 placement is skeptic S2 option 1. The operator has not chosen between",
        "     the D30V30F5 in the middle and an on-board buck under the shelf.",
        "  2. J1 socket part number and height (S3). The land takes any",
        "     2.54 mm THT socket; the stack must equal 7.3 mm.",
        "  3. U1 mounted height: 9 mm without headers against 12 mm of room,",
        "     and its underside is CANNOT DETERMINE: the 5 V run and the",
        "     feed pass under the module body.",
        "  4. AMP CT pitch and mating: calipers and one test plug (DESIGN 7.1).",
        "  5. C1 part number (S18). Speaker amplifier choice (S6).",
        "  6. Radxa hole-to-pin-1 caliper check (S14). Tail length (S15).",
        "  7. Decoupling distances are our practice; no datasheet number.",
        "",
        "Board: 65.0 x 30.0 mm, 2 layers, 1.6 mm, 1 oz, corner R3.5, 4 x M2.5.",
        "Fab rules used: 0.15 mm track/space, 0.3/0.6 mm vias (0.25/0.5 at the",
        "IMU's ground pins and inside the codec's exposed pad, 0.3/0.8 on the",
        "5 V lane), 0.3 mm copper to a routed edge, 1.0 mm silkscreen text.",
        "JLCPCB's page allows 0.10/0.10 track/space and 0.15/0.25 vias.",
        "",
        "5 V path resistance from the copper: %s mOhm, %s mV at 2.75 A." % (
            summary["v5"]["resistance_mohm"],
            summary["v5"]["drop_mV_at_2p75A"]),
    ]
    open(os.path.join(FAB, "ORDER-NOTES.txt"), "w").write("\n".join(lines) +
                                                          "\n")


def _tidy_via_break():
    """Break tidy_vias() on purpose, on a fixture, and watch each half.

    Three assertions, and the middle one is the one that matters: a check
    that removes everything it cannot explain is not a check.
      1. two SIG vias 0.20 mm apart -> one of them goes (the hole rule is
         0.25 mm and two 0.3 mm drills 0.20 mm apart are one hole)
      2. a GND stitching via inside the pour, reached by no track -> STAYS
      3. a SIG via with copper on B.Cu only -> goes
    """
    import pcbnew
    b = Board("tidyfix", 20, 12, title="tidy_vias self-test fixture")
    b.rules(clearance=0.15, track=0.15, via=0.6, via_drill=0.3,
            hole_clearance=0.25, why="tidy_vias self-test fixture")
    b.board_rules("fixture", min_hole_to_hole=0.25)
    b.place("J1", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
            at=(3.0, 6.0))
    b.place("J2", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
            at=(16.0, 6.0))
    b.net("SIG", "J1.1", "J2.1")
    b.net("GND", "J1.2", "J2.2")
    a, c = b.pad_xy("J1.1"), b.pad_xy("J2.1")
    # SIG: F.Cu out, a via, B.Cu across, a via, F.Cu in -- and a SECOND via
    # 0.20 mm from the first, which is the defect
    b.track("SIG", [a, (7.0, a[1])], width=0.15)
    b.via("SIG", (7.0, a[1]))
    b.track("SIG", [(7.0, a[1]), (12.0, a[1])], width=0.15, layer="B.Cu")
    b.via("SIG", (12.0, a[1]))
    b.track("SIG", [(12.0, a[1]), c], width=0.15)
    # THE SECOND VIA IS USED ON BOTH LAYERS, or the hole rule is not what
    # catches it. The first version of this break gave it no copper and the
    # "barrel goes nowhere" test removed it, so the hole rule went untested.
    dbl = (7.0, round(a[1] + 0.50, 4))
    b.via("SIG", dbl)                               # 0.20 mm hole to hole
    for layer in ("F.Cu", "B.Cu"):
        b.track("SIG", [dbl, (round(dbl[0] + 1.2, 4), dbl[1])], width=0.15,
                layer=layer)
    # SIG: a barrel with B.Cu on one side and nothing on the other
    b.track("SIG", [(9.0, a[1]), (9.0, a[1] - 1.5)], width=0.15,
            layer="B.Cu")
    b.via("SIG", (9.0, round(a[1] - 1.5, 4)))
    ga, gc = b.pad_xy("J1.2"), b.pad_xy("J2.2")
    b.track("GND", [ga, gc], width=0.15)
    for layer in ("B.Cu", "F.Cu"):
        b.pour("GND", layer, min_width=0.25, clearance=0.25,
               why="fixture plane, so the stitching via has a pour to reach")
    b.via("GND", (10.0, 2.0))                       # stitching: no track
    b.fill_zones()
    plan = RoutePlan(b, grid=0.1, safety=0.04, edge_clearance=0.3)
    rows = tidy_vias(b, plan)
    gone = {(r["at"][0], r["at"][1]) for r in rows["removed"]}
    double = dbl in gone or (7.0, a[1]) in gone
    why = [r["why"] for r in rows["removed"]
           if (r["at"][0], r["at"][1]) in (dbl, (7.0, a[1]))]
    by_hole = any("hole" in w for w in why)
    stitch_kept = (10.0, 2.0) not in gone
    oneside = (9.0, round(a[1] - 1.5, 4)) in gone
    print("    two vias 0.20 mm apart -> one removed BY THE HOLE RULE: %s "
          "(%s)" % (double and by_hole, why[0] if why else "not removed"))
    print("    GND stitching via in the pour -> kept: %s" % stitch_kept)
    print("    SIG barrel with one layer only -> removed: %s" % oneside)
    return bool(double and by_hole and stitch_kept and oneside)


def self_test():
    ok = True
    print("--- break 1: SDO1 strapped to GND (skeptic S1); expect accel 0x18 "
          "and a clash FAIL")
    b, r = build(self_test="sdo1-to-gnd", do_fab=False)
    hit = any(x[2] == "FAIL" for x in r["addresses"])
    print("    %s" % ("caught" if hit else "NOT CAUGHT"))
    ok &= hit
    print("--- break 2: U1 back at DESIGN.md's (15.8, 11.0), under the 7 mm "
          "shelf (skeptic S2); expect room FAIL")
    want = "U1 9.0 mm in 7.0 mm room"
    b, r = build(self_test="place-baseline", do_fab=False)
    base = [w for n, v, w in r["place"] if n == "room"][0]
    clean = want not in base
    print("    baseline seed: %s" % ("U1 clear of the shelf" if clean else
                                     "U1 ALREADY under the shelf"))
    ok &= clean
    b, r = build(self_test="u1-under-shelf", do_fab=False)
    det = [w for n, v, w in r["place"] if n == "room"][0]
    hit = want in det
    print("    %s: %r %s in the room row" % ("caught" if hit else "NOT CAUGHT",
                                            want, "is" if hit else "is not"))
    ok &= hit
    print("--- break 3: the BOM's order code, matched on whole words. Round 3 "
          "did `if key in val` and '0R' is inside '600R@100MHz', so FB1, a "
          "600 ohm ferrite bead, took the 0 ohm resistor's code C17168 and "
          "the assembly would have put a jumper where the codec's AVDD "
          "filter goes")
    want = {"600R@100MHz 1.3A (LCSC C76884)": "C76884",   # the bead
            "0R": "C17168",                                # the links
            "100nF": "C307331", "10k": "C25744", "20k": "C25765",
            "5V1 zener (PUB D4, LCSC C151348)": "C151348"}
    for val, code in sorted(want.items()):
        hit = lcsc_for(val)
        got = hit[0] if hit else None
        good = got == code
        print("    %-38s -> %-9s want %-9s %s"
              % (val[:38], got, code, "ok" if good else "WRONG PART"))
        ok &= good
    # and the break itself: a substring match would answer C17168 here
    sub = None
    for key, (code, _src) in LCSC.items():
        if key in "600R@100MHz 1.3A (LCSC C76884)":
            sub = code
            break
    print("    a substring match over the same table answers %s, which is "
          "%s" % (sub, "the 0 ohm link" if sub == "C17168" else "not the bug"))
    ok &= sub == "C17168"     # the defect must still be reproducible

    print("--- break 4: a verdict the build reached must reach the report. "
          "meter.rows_extra() refuses a row with no detail, because 'FAIL' "
          "with no reason is worse than no row")
    try:
        meter.rows_extra({"extra_rows": [{"row": "x", "verdict": "FAIL"}]})
        caught = False
    except ValueError:
        caught = True
    print("    %s" % ("caught" if caught else "NOT CAUGHT"))
    ok &= caught

    print("--- break 5: one number per net. widths_from_project() must read "
          "the netclass widths KiCad wrote, and refuse a project with none")
    import tempfile
    fh = tempfile.NamedTemporaryFile("w", suffix=".kicad_pro", delete=False)
    json.dump({"net_settings": {"classes": [], "netclass_patterns": []}}, fh)
    fh.close()
    try:
        widths_from_project(fh.name)
        caught = False
    except SystemExit:
        caught = True
    print("    empty project: %s" % ("caught" if caught else "NOT CAUGHT"))
    ok &= caught
    pro = os.path.join(OUT, NAME + ".kicad_pro")
    if os.path.exists(pro):
        w = widths_from_project(pro)
        good = w.get("HAT_3V3") == 0.26 and w.get("V5_HAT") == 0.6 and \
            "GND" not in w
        print("    %s reads HAT_3V3 %s, V5_HAT %s, GND absent: %s"
              % (os.path.basename(pro), w.get("HAT_3V3"), w.get("V5_HAT"),
                 "ok" if good else "WRONG"))
        ok &= good
    else:
        print("    CANNOT DETERMINE: no %s on disk; run a build first"
              % os.path.basename(pro))
        ok = False

    print("--- break 6: tidy_vias(). Two vias of ONE net 0.20 mm apart are "
          "one hole in the fab and KiCad grades it a warning, so a build "
          "that counts errors ships it. A plane net's stitching via touches "
          "no track ON PURPOSE and must survive: build 14 of round 5 removed "
          "53 of them and the ground fill came apart")
    hit = _tidy_via_break()
    print("    %s" % ("caught" if hit else "NOT CAUGHT"))
    ok &= hit
    print("board self-test: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    if "--hand-copper" in sys.argv:
        # measure only the copper this design lays itself, no router
        build(self_test="hand-copper", do_fab=False,
              sweeps=int(os.environ.get("PLACE_SWEEPS", PLACE_SWEEPS)))
        sys.exit(0)
    b, s = build(do_fab="--no-fab" not in sys.argv,
                 sweeps=int(os.environ.get("PLACE_SWEEPS", PLACE_SWEEPS)))
    print("  build %.1f s, meter %s" % (s["seconds"], s["meter_verdict"]))
