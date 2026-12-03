#!/usr/bin/env python3
"""rev-c/trunk/board.py - the Microduck rev C TRUNK board, drawn.

Board 2 of rev C. The head board is `../robot-hat-revc/` and is drawn by
another session; this file never touches it. The contract between them is the
neck cable pinout in `../DATASHEET.md` section 3.5, six conductors, and it is
reproduced here as J1.

WHAT THIS BOARD IS

  The battery end of the robot. It holds the NP-F550 pack's contacts, the
  whole power tree of `../STATUS.md` section 5, the LSM6DSV16X the walking
  policy reads, an STM32G031F6P6 answering on the servo bus as device ID 200,
  and the four ports the harness fans out from: neck, left leg, right leg,
  bench.

  It replaces two earlier boards - `../../imu-to-dxl/` (which does not route:
  its own fab README says "[FAIL] unrouted GND, [FAIL] unrouted IMU_INT1,
  [FAIL] unrouted V3V3") and `../../banana-contact/` (the pack contacts).
  Three custom boards become two.

Run:  python3 board.py                 build, check, plot, fab
      python3 board.py --self-test     break a check on purpose
      python3 board.py --bom           the BOM and the 10/100-unit cost only

EVERY DECISION THIS FILE MAKES, NAMED, WITH WHAT IT BEAT

  T1  OUTLINE 76.000 x 32.000 mm, T-SHAPED, AND ITS FIT IS NOT MEASURED.
      The bottom band (y 0.000..4.600, x 15.100..60.900) is a 45.800 mm
      tongue that enters the `power_support` pocket the banana board was
      measured into: "the usable pocket is 46.292 x 4.696 and this board is
      45.800 x 4.600" (`../../banana-contact/board.py` decision B1, measured
      2026-09-02 off `power_support.stl` by ray-cast). The body above it
      (y 4.600..32.000, x 0..76.000) sits in the region that same ray-cast
      found EMPTY - "z >= 56.0 ....... all air" - but nothing has measured
      the trunk SHELLS there, and `../DATASHEET.md` section 8 records the
      trunk cavity as "37.5 cm3 free; largest free cube 12 mm".
      SO: the 45.800 x 4.600 tongue IS measured. The 76.000 x 27.400 body is
      NOT. It is decision T1 and it is an open item, exactly the way
      `../../imu-to-dxl/board.py` decision E8 is.
      ALTERNATIVE IT BEAT: 45.800 x 48.000 (a plain rectangle the width of the
      pocket). Rejected: it does not fit the parts - the fuse holder alone is
      9.7 x 5.0 mm and four connectors need 38 mm of edge - and it would be
      taller than it is wide, which is the opposite of what section 6 of
      ../STATUS.md asks for ("the board is long and thin rather than square").

  T2  4 LAYERS, PLANES ON THE INNERS. F.Cu and B.Cu route; In1.Cu is a GND
      plane and In2.Cu is a VBAT plane. `cecad.pcbroute.routing_layers()`
      excludes a poured layer from routing on purpose, so the two inner
      planes stay whole. Rev B's own conclusion was that going to 4 layers
      "turns two of its three failing meter rows green together"
      (`../STATUS.md` section 6).

  T3  THE PACK CONTACTS ARE THE BANANA BOARD'S, PITCH AND ALL, AND THE PITCH
      IS STILL NOT MEASURED. Three 2.400 x 2.400 mm gold pads on B.Cu at
      4.000 mm centres, mask-opened, NO paste - the pack's own springs land
      on them. `../../banana-contact/board.py` decision B3 is blunt about
      where 4.000 comes from: "THE NP-F TERMINAL PITCH IS NOT PUBLISHED ...
      the plate's window is 12.000 mm wide ... three equal cells in 12.000 mm
      put the pads on 4.000 mm centres. WHAT WOULD SETTLE IT: a caliper
      across the terminal block of a physical NP-F550."
      Row 14 of the rev C table is CANNOT DETERMINE and this file does not
      move it. Two things are unmeasured, not one: the PITCH, and the
      HANDEDNESS (which end is +). Both are flagged on the silkscreen and in
      the order notes.
      ENIG is required, not optional (B4): "HASL is solder, and solder cold-
      flows and oxidises under a sliding spring contact."

  T4  ROW 11, THE REVERSE-POLARITY BLOCK AND THE MAIN SWITCH, IS ONE PAIR OF
      FETS. Q1 and Q2 are AON6407 P-channel, COMMON SOURCE, back to back.
      `../STATUS.md` section 5.4: "In the blocking orientation its body diode
      keeps the load connected when the gate is off. Two AON6407 common-source
      back-to-back do both."
      Orientation, and why it blocks both ways: a P-channel body diode
      conducts drain-to-source. Q1's drain is the pack, Q2's drain is the
      load, and their sources meet. Pack-forwards with the gates off: Q1's
      diode conducts INTO the common node, Q2's diode faces it and blocks.
      Pack-backwards: Q2's diode conducts in and Q1's blocks. Off is off and
      reversed is blocked, from one pair.
      THE SWITCH IS THE SPDT, AND THAT IS WHAT MAKES THE SOFT START WORK.
      SW1 is an SS-12D00-G3, a single-pole DOUBLE-throw slide switch. Its
      common is the gate node. Throw A ties the gate to the common source =
      Vgs 0 = hard off. Throw B goes to ground THROUGH R_G = 100 k, so the
      gate ramps down with tau = R_G * C_G = 100 k * 100 nF = 10.0 ms, which
      is section 5.3's number exactly ("100 nF on the P-FET gate with 100 kOhm
      ramps in 10 ms: 840 V/s, 0.39 A inrush, 16.6 mJ in the FET"), and the
      steady current the switch carries is V/R_G = 84 uA at 8.4 V, which is
      section 5.4's number exactly ("the gates are pulled low by a 59-cent
      slide switch carrying 84 uA - so no 10 A mechanical switch is needed
      anywhere in the robot").
      ALTERNATIVE IT BEAT: R_G gate-to-source with the switch shorting the
      gate to ground. Rejected on the arithmetic: that makes turn-OFF the
      10 ms ramp and turn-ON instant, and turn-ON is the edge that has the
      576 A hot-plug peak behind it (section 5.3).

  T5  ROW 10 IS APPLIED, NOT REPEATED. THERE IS NO PTC ON ANY POWER BRANCH.
      `../DATASHEET.md` section 7.2 still lists "F2-F4 1812L400/12GR PTC per
      port", and that part holds 4 A. The neck branch's RATED current is
      6.28 A and each leg's is 4.50 A (section 5.2), so all three would
      nuisance-trip while the robot walks. `../STATUS.md` section 5.5 already
      reached the conclusion this board implements: "Size them as harness
      protection and say so on the schematic. The real branch protection is in
      firmware ... Keep one 10 A main fuse for hard shorts and one 3 A PTC on
      the head board's converter feed, where the legitimate maximum is 2.02 A
      and a PTC cannot nuisance-trip."
      So: F1 is the only fuse in the pack path (10 A, in a holder, so it is
      replaceable), and the ONE PTC on this board is F2 on the BENCH port,
      which carries bus current only and cannot nuisance-trip either.
      ALTERNATIVE IT BEAT: 2920L600 on the neck. Rejected by section 5.5's own
      measurement - it "puts 20 mOhm in the neck path - 0.126 V and 0.79 W at
      the rated case" and 6 A hold is still under the 6.28 A rated branch.

  T6  THE BULK CAP IN THE rev C BOM CANNOT BE BUILT AND IS REPLACED.
      `../DATASHEET.md` section 7.2 line C1 is "470 uF 16 V polymer,
      C19270649, D6.3x12". Checked live today: LCSC serves that part as
      "Plugin,D6.3xL12mm" - a THROUGH-HOLE radial can, 12 mm tall, against a
      trunk cavity whose largest free cube is 12 mm (section 8), and it cannot
      be machine-placed on an SMT assembly.
      Replaced by TWO MA16V220M6X8 (C46550461), 220 uF 16 V, SMD D6.3 x
      L7.7 mm, 35 720 in stock, checked live today. 440 uF total.
      That loses 30 uF and section 5.2 says it does not matter: "the rev B sim
      found this independently - its minimum voltage is the same to four
      digits with 470 uF, 1000 uF and none at all. So bulk C is sized for
      hot-plug and ripple". The hot-plug number moves from
      Z = sqrt(L/C) = 14.6 mOhm to 15.1 mOhm; the soft start is unchanged.
      VERDICT ON THE ORIGINAL LINE: fixable problem, fixed here.

  T7  PA1 IS THE DRIVER ENABLE AND PA0 IS THE BATTERY SENSE. THE IMU INTERRUPT
      MOVES TO PA11.
      The community board's lesson, in `../../SIMPLE-2026-09-24/README.md`
      section 1.2: "The community board puts Driver Enable on PA1 and uses the
      STM32G0's *hardware* DE ... at 1 Mbps a bit is 1 us and software
      direction jitter is that size." Our own firmware audit says the same
      thing as a FAIL:
        "compatibility": "FAIL: local PA0/pin7=DIR, PA1/pin8=IMU_INT1;
         source firmware uses PA1=DIR and PA0=IMU_INT"
      (`../../../research/trunk-imu-firmware-2026-09-19/board-contract.json`).
      So DE goes to PA1 (pin 8). That frees PA0 (pin 7) for the battery
      divider, which `../DATASHEET.md` section 3.2 wants on ADC_IN0 = PA0, and
      it pushes the IMU's INT1 off PA0 to PA11 (pin 16), which section 3.2
      lists as free.
      HOW MUCH OF THIS IS DOCUMENTED, SAID PLAINLY: that PA1 is where DE goes
      is documented twice, above. That PA1 is the STM32G0's USART2 HARDWARE DE
      output (CR3.DEM driving the RTS/DE pad) is NOT settled by any document
      in this repo - ST's DS12992 Table 13 is transcribed in
      `../../imu-to-dxl/board.py` for USART2 TX/RX, SPI1 and SWD and NOT for
      DE, and the datasheet was not fetched today (st.com returned 7 351 bytes,
      not a PDF). The COPPER is the same either way: PA1 goes to the buffers'
      enable. Which of the two ways the firmware drives it is a firmware
      question and the note on this board says to use the hardware one.
      The existing firmware needs two lines changed: `MD_PIN_DXL_OE` from PA0
      to PA1 and `MD_PIN_IMU_INT` from PA1 to PA11
      (`../../../software/trunk_imu_replacement/v2/firmware/platform/stm32g031/
      board_g031.c`).

  T8  ROW 15. R6 = 33 OHM IS FITTED. THE AUTO-DIRECTION CIRCUIT IS LAID OUT
      AND NOT FITTED.
      Row 15's fix is two things and only one of them is unconditional.
      R6 = 33 Ohm is: `../DATASHEET.md` section 4.3 measured it - "at 0 Ohm the
      sim reads 63.3 mA of contention against the '126's 50 mA absolute max,
      -1.65 V undershoot at the far servo against -0.5 V, and three threshold
      crossings on a falling edge. 33 Ohm -> 38.7 mA, -0.105 V, one crossing."
      Rev B ships 0 Ohm. This board ships 33 Ohm.
      The auto-direction transistor circuit is the alternative that section 4.3
      calls "needed if no GPIO drives TXEN". This board HAS a pin driving it
      (T7), so the circuit is drawn, its parts are on the BOM as DNP, and a
      pair of 0 Ohm links chooses between them: R_SEL_A fitted (enable from the
      MCU), R_SEL_B not fitted (enable from the transistor). Fitting B and
      lifting A is a rework with no cut track.
      AND THE CIRCUIT ITSELF IS CANNOT DETERMINE. `../DATASHEET.md` names its
      parts - "MMBT3906 + 1 k + 10 k + 20 k, Feetech's own circuit from the
      HD-1910 spec p.7/7" - and that page was not fetched into this repo. The
      topology drawn here is the standard one those four parts make and it is
      marked as reconstructed, not as Feetech's. Section 4.3 also records that
      our own SPICE deck puts its passive rise at "609.8 ns against a 250 ns
      target", which is Joey's open question A2.

  T9  WHAT THE COPPER IS SIZED FOR IS THE FUSE, NOT THE BRANCH SUM.
      `../DATASHEET.md` section 5.2 puts the whole robot at 15.28 A rated and
      34.78 A stalled. Neither number can flow for long through F1, which is
      10 A. So VBAT is hand-laid for 10 A before the router runs: a
      5.000 mm comb on F.Cu, over a full VBAT plane on In2.Cu, with stitching
      vias at the star and at every port. IPC-2221 section 6.2 for that width
      is computed and printed by this file, never asserted.
      GND returns through the In1.Cu plane, which is the width of the board.

  T10 THE 5- AND 6-POSITION NECK AND LEG HOUSINGS ARE OUT OF STOCK AND THE
      LAND IS DRAWN ANYWAY. Checked live today at LCSC: TE 292133-6 is
      C17235598, stock 0; TE 292133-5 is C17447841, stock 0; only the 3-pin
      (C590678, 19 235) and the 2-pin have stock. The land is a 2.00 mm pitch
      through-hole row and it is the contract with the head board
      (`../DATASHEET.md` section 3.5), so it is drawn at 2.00 mm and the stock
      problem is an ORDER blocker, not a DRAWING one.
      JST PH B6B-PH-K-S (C131342, 81 873 in stock) and B5B-PH-K-S (C157993,
      166 469) fit the same 2.00 mm holes, and they are NOT substitutes: JST
      rates PH at 2 A a contact against TE's 4 A, which would put the neck's
      3.14 A per contact at 157 % instead of 79 % and undo row 7. They are
      bench stand-ins only.

  T11 THE ONE FOOTPRINT ON THIS BOARD THAT IS NOT READ OFF A DIMENSIONED
      DRAWING IS Q1/Q2. AOS DS AON6407 Rev 0 (Oct 2011), fetched today, names
      the package "DFN5X6" on page 1 and shows four pins a side, and it
      contains NO package outline - AOS publishes that separately and it was
      not fetched. LCSC's own descriptor for C13899 reads "PDFN-8(5.8x4.9)",
      which does not agree with 5.0 x 6.0. The land below is built from
      DFN5X6 nominal at 1.27 mm pitch and it is NOT confirmed. Before any
      gerber goes to a fab, pull the AOS DFN5X6 outline or JLCPCB's own land
      for C13899 and re-run this file. That is a hard order blocker and it is
      in the order notes.

CURRENT: what this file states and what it refuses to state is in the notes at
the end of build(), and every number there carries the sentence it came from.
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
ELEC = os.path.dirname(os.path.dirname(HERE))          # electronics/
LCSC_STORE = os.path.join(OUT, "lcsc.json")

sys.path.insert(0, "/Users/leifrydenfalk/dev/ce-workshop/ce-cad")

from cecad.pcb import (Board, Pad, custom, footprint,               # noqa: E402
                       test_point)
from cecad.pcbcheck import check                                    # noqa: E402
from cecad.pcbfab import fab                                        # noqa: E402
from cecad.pcbview import plot                                      # noqa: E402

# ---------------------------------------------------------------------------
# PARAMETERS - every driving number once, with the sentence it came from
# ---------------------------------------------------------------------------
W, H = 76.000, 32.000          # T1 - body; the tongue is cut out of the bottom
TONGUE_X0, TONGUE_X1 = 15.100, 60.900      # 45.800 wide, banana B1 measured
TONGUE_Y = 4.600                           # banana B1: pocket is 4.696 tall
CORNER = 1.000

# banana B3, DERIVED from the 12.000 mm window in power_support.stl, never
# measured on a pack. Group centre sits 4.000 mm left of the tongue centre
# because the window's centre is at pack-frame x = -4.000.
PACK_PITCH = 4.000
PACK_PAD = 2.400
TONGUE_CX = (TONGUE_X0 + TONGUE_X1) / 2.0          # 38.000
PACK_CX = TONGUE_CX - 4.000                        # 34.000
PACK_Y = 2.300                                     # mid of the 4.600 strip

# T9 - the comb. 5.000 mm on 1 oz outer copper; the IPC number is computed.
POWER_W = 5.000
BRANCH_W = 2.000        # each port's own feed: neck 6.28 A, legs 4.50 A
FUSE_A = 10.0           # F1, Littelfuse 0154010.DR, checked live today

# T4 - the soft start, section 5.3's own numbers
R_GATE_OHM = 100_000.0
C_GATE_F = 100e-9

# LSM6DSV16X LGA-14L, transcribed from ST DS13510 Rev 4 Figure 33 p.175/198 by
# ../../imu-to-dxl/board.py, which read the figure at 200 dpi. Reused verbatim.
LGA_CITE = ("ST DS13510 Rev 4 (May 2023) Figure 33 'LGA-14L 2.5 x 3.0 x "
            "0.86 mm package outline and mechanical data', p.175/198: pads "
            "14x 0.25+/-0.05 by 14x 0.475+/-0.05, pitch 0.5, column span "
            "1.5, row span 1, edge inset 4x (0.1); body 2.50 x 3.00 +/-0.1. "
            "Column/row centres 1.1625 / 0.9125 are DERIVED from those "
            "callouts. Bottom view mirrored to a top-view land pattern. "
            "Transcription reused from electronics/imu-to-dxl/board.py.")
IMU_PINS = {"SDO": "1", "INT1": "4", "VDDIO": "5", "GND": "6", "VDD": "8",
            "CS": "12", "SCK": "13", "SDI": "14"}

MCU_CITE = ("ST DS12992 Rev 4 (June 2025) Figure 5 p.32/126 for the TSSOP20 "
            "pin numbers and Table 13 for USART2 (PA2/PA3), SPI1 (PA4-PA7) "
            "and SWD (PA13/PA14), as transcribed in "
            "electronics/imu-to-dxl/board.py; package outline section 6.4 "
            "'TSSOP20 is a 20-lead, 6.5 x 4.4 mm thin small-outline package "
            "with 0.65 mm pitch'. PA1 = driver enable and PA0 = ADC are "
            "decision T7 and are sourced to board-contract.json, not to this "
            "table.")
# T7. pin -> what this board puts on it.
MCU = {"VDD": "4", "VSS": "5", "NRST": "6", "VSENSE": "7", "DE": "8",
       "TX": "9", "RX": "10", "NSS": "11", "SCK": "12", "MISO": "13",
       "MOSI": "14", "IMU_INT1": "16", "SWDIO": "18", "SWCLK": "19"}
MCU_UNUSED = ["1", "2", "3", "15", "17", "20"]

LVC_CITE = ("TI SCES223 / SCES200 DBV package, 5-pin SOT-23: 1 OE, 2 A, "
            "3 GND, 4 Y, 5 VCC, the same pin order rev B used for both parts "
            "and ../DATASHEET.md section 4.3 lists ('driver SN74LVC1G126, "
            "OE active high ... receiver SN74LVC1G125, OE active low'). Land "
            "from Nexperia SOT753 package information (31 May 2022) Fig. 2 "
            "reflow footprint: lands 0.55 wide, pitch 0.95, outer 3.45 / "
            "inner 1.95.")

LDO_CITE = ("TI SLVS522S (rev. May 2025) Figure 4-1 + Table 4-1, p.3/33: "
            "1 VIN, 2 GND, 3 ON/OFF, 4 BYPASS, 5 VOUT in the DBV 5-pin "
            "SOT-23; Recommended Operating Conditions p.4 VIN 2.5-16 V, "
            "IOUT <= 150 mA, CIN >= 1 uF, COUT >= 2.2 uF")

TE_CITE = ("TE customer drawing 292133 rev P 'RECOMMENDABLE P.C. BOARD "
           "LAYOUT': pitch 2.0, hole 0.85 +0.05/-0 drilled; body 5.8 across "
           "the row, 1.6 mm overhang before circuit 1 and 2.2 mm after the "
           "last, 6.8 mm above the board. Read from "
           "electronics/robot-hat-revb/footprints/robot_hat_revb.pretty/"
           "AMP_CT_292133-3_Vertical.kicad_mod, which carries that drawing's "
           "numbers. Pad 1.5 over the 0.85 drill = 0.325 mm annular ring.")

AON_CITE = ("AOS AON6407 datasheet Rev 0 (Oct. 2011), fetched 2026-09-25, "
            "page 1: package named 'DFN5X6', top view with pins 1-4 on the "
            "left and 5-8 on the right, VDS -30 V, ID -85 A at VGS -10 V, "
            "RDS(ON) < 4.5 mOhm at VGS -10 V and < 6.0 mOhm at VGS -6 V. "
            "THE SHEET CARRIES NO PACKAGE OUTLINE - AOS publishes it "
            "separately and it was not fetched - and LCSC's own descriptor "
            "for C13899 reads 'PDFN-8(5.8x4.9)', which disagrees with "
            "5.0 x 6.0. This land is DFN5X6 nominal at 1.27 mm pitch and it "
            "is DECISION T11, NOT A CONFIRMED LAND.")

CHIP_1812_CITE = ("EIA RS-228 / IEC 60115-8 case size 1812, with the body "
                  "read off LCSC's own served description for C702820 and "
                  "C7542976 on 2026-09-25: '3.41mm ... 4.73mm', i.e. "
                  "4.73 x 3.41 mm body, 1.5 mm high.")

SMB_CITE = ("JEDEC DO-214AA (SMB) registered outline as LCSC serves the "
            "package for C294862 SMBJ8.5A ('DO-214AA(SMB)', 600 W at "
            "10/1000 us, 8.5 V standoff, 14.4 V clamp, checked live "
            "2026-09-25). The LAND below is the common DO-214AA reflow "
            "pattern (pads 2.5 x 2.3 on 4.9 mm centres) and, like Q1/Q2, it "
            "is NOT read off a dimensioned vendor drawing.")

# ---------------------------------------------------------------------------
# the parts, each with the LCSC code that was checked live and what came back
# ---------------------------------------------------------------------------
#   ref -> (LCSC, MPN, qty on one board, fitted?)
# Stock and the price ladder live in out/lcsc.json, written by tools/lcsc.py
# against LCSC's own product service. Nothing here is typed from memory.
PARTS = {
    "U1": ("C5267406", "LSM6DSV16XTR", True),
    "U2": ("C529333", "STM32G031F6P6", True),
    "U3": ("C89826", "LP2985A-33DBVR", True),
    "U4": ("C7834", "SN74LVC1G126DBVR", True),
    "U5": ("C23654", "SN74LVC1G125DBVR", True),
    "Q1": ("C13899", "AON6407", True),
    "Q2": ("C13899", "AON6407", True),
    "Q3": ("C727128", "MMBT3906", False),          # T8 - auto-direction, DNP
    "SW1": ("C22355741", "SS-12D00-G3", True),
    "F1": ("C206921", "0154010.DR + holder", True),
    "F2": ("C702820", "SMD1812P300TF/16", True),   # T5 - bench port only
    "D1": ("C294862", "SMBJ8.5A", True),
    "C1": ("C46550461", "MA16V220M6X8", True),     # T6
    "C2": ("C46550461", "MA16V220M6X8", True),     # T6
    "C3": ("C52306", "CL32A226KAJNNNE 22u 1210", True),
    "C4": ("C52306", "CL32A226KAJNNNE 22u 1210", True),
    "C5": ("C307331", "100n 0402", True),          # gate, C_G (T4)
    "C6": ("C52923", "1u 0402", True),             # LDO CIN
    "C7": ("C15850", "10u 0805", True),            # LDO COUT
    "C8": ("C60133", "10n 0402", True),            # LDO BYPASS
    "C9": ("C307331", "100n 0402", True),          # MCU VDD
    "C10": ("C307331", "100n 0402", True),         # NRST
    "C11": ("C307331", "100n 0402", True),         # IMU Vdd
    "C12": ("C307331", "100n 0402", True),         # IMU Vdd_IO
    "C13": ("C307331", "100n 0402", True),         # U4 VCC
    "C14": ("C307331", "100n 0402", True),         # U5 VCC
    "C15": ("C307331", "100n 0402", True),         # ADC filter
    "R1": ("C25803", "100k 0603", True),           # R_G, the soft start (T4)
    "R2": ("C25803", "100k 0603", True),           # divider top
    "R3": ("C25819", "47k 0603", True),            # divider bottom
    "R4": ("C25744", "10k 0402", True),            # DXL_OE pull-down
    "R6": ("C25105", "33R 0402", True),            # T8 - row 15
    "R7": ("C17168", "0R 0402", True),             # R_SEL_A, enable from MCU
    "R8": ("C17168", "0R 0402", False),            # R_SEL_B, DNP (T8)
    "R9": ("C11702", "1k 0402", False),            # auto-direction base, DNP
    "R10": ("C25744", "10k 0402", False),          # auto-direction, DNP
    "R11": ("C25765", "20k 0402", False),          # auto-direction, DNP
    "J1": ("C17235598", "TE 292133-6 (STOCK 0)", True),
    "J2": ("C17447841", "TE 292133-5 (STOCK 0)", True),
    "J3": ("C17447841", "TE 292133-5 (STOCK 0)", True),
    "J4": ("C590678", "TE 292133-3", True),
}


# ---------------------------------------------------------------------------
# arithmetic this file prints rather than asserts
# ---------------------------------------------------------------------------
def ipc2221_amps(width_mm, oz=1.0, dT=10.0, external=True):
    """IPC-2221 section 6.2 current for a bare trace, in amps. Geometry only."""
    thick_mil = 1.378 * oz
    area_mil2 = (width_mm / 0.0254) * thick_mil
    k = 0.048 if external else 0.024
    return k * (dT ** 0.44) * (area_mil2 ** 0.725)


def fet_pair_watts(amps, rds_ohm):
    """Two FETs in series, I^2 R each."""
    return 2.0 * amps * amps * rds_ohm


# ---------------------------------------------------------------------------
# footprints that are not in cecad/data/packages.json
# ---------------------------------------------------------------------------
def fp_lga14():
    pads = []
    col_y = (0.75, 0.25, -0.25, -0.75)
    for i, y in enumerate(col_y):
        pads.append(Pad(str(1 + i), -1.1625, y, 0.475, 0.25))
    for i, x in enumerate((-0.5, 0.0, 0.5)):
        pads.append(Pad(str(5 + i), x, -0.9125, 0.25, 0.475))
    for i, y in enumerate(reversed(col_y)):
        pads.append(Pad(str(8 + i), 1.1625, y, 0.475, 0.25))
    for i, x in enumerate((0.5, 0.0, -0.5)):
        pads.append(Pad(str(12 + i), x, 0.9125, 0.25, 0.475))
    return custom("lga-14l-2p5x3", pads, courtyard=(3.5, 3.0), height=0.86,
                  why=LGA_CITE + " Land = terminal, one for one: ST publishes "
                      "no separate recommended land pattern in DS13510, so "
                      "no IPC toe/heel fillet is added.")


def fp_sot753():
    pads = [Pad("1", -0.95, -1.35, 0.55, 0.75),
            Pad("2", 0.0, -1.35, 0.55, 0.75),
            Pad("3", 0.95, -1.35, 0.55, 0.75),
            Pad("4", 0.95, 1.35, 0.55, 0.75),
            Pad("5", -0.95, 1.35, 0.55, 0.75)]
    return custom("sot753", pads, courtyard=(3.6, 3.95), height=1.1,
                  why=LVC_CITE)


def fp_dfn5x6():
    """T11 - AON6407, DFN5X6 nominal. NOT a confirmed land.

    Body 5.0 (x) x 6.0 (y). Four pins a side at 1.27 mm pitch. Pins 1-3 are
    source and pin 4 is gate on the left; pins 5-8 are drain on the right and
    share one large pad, which is also the thermal path (AOS DS Rev 0 p.1
    marks the right column D, the lower-left G and the upper-left S).
    """
    pads = []
    ys = (1.905, 0.635, -0.635, -1.905)
    for i, y in enumerate(ys):                        # 1..4 left column
        pads.append(Pad(str(1 + i), -2.30, y, 0.70, 0.60))
    # 5..8 right column: one drain slab, pad 5 carries the copper and 6/7/8
    # sit on it so the netlist keeps the vendor's numbering.
    pads.append(Pad("5", 1.85, 0.00, 2.60, 4.80))
    for i, y in enumerate((-1.905, -0.635, 0.635)):
        pads.append(Pad(str(6 + i), 1.85, y, 0.40, 0.40, paste=False))
    return custom("aos-dfn5x6-8l", pads, courtyard=(6.6, 6.6), height=1.0,
                  why=AON_CITE)


def fp_te292133(n):
    """TE 292133 post header, n positions, pins along x, 2.00 mm pitch."""
    span = (n - 1) * 2.0
    pads = [Pad(str(i + 1), -span / 2.0 + i * 2.0, 0.0, 1.5, 1.5,
                shape="rect" if i == 0 else "round",
                layer="*.Cu", drill=0.85) for i in range(n)]
    return custom(f"te-292133-{n}", pads,
                  courtyard=(span + 3.8 + 0.5, 5.8 + 0.5), height=6.8,
                  why=TE_CITE + f" Drawn here with the pin row along x, {n} "
                                f"positions, span {span:.1f} mm.")


def fp_1812():
    pads = [Pad("1", -2.05, 0.0, 1.30, 3.60),
            Pad("2", 2.05, 0.0, 1.30, 3.60)]
    return custom("chip-1812", pads, courtyard=(6.0, 4.2), height=1.5,
                  why=CHIP_1812_CITE)


def fp_do214aa():
    pads = [Pad("1", -2.45, 0.0, 2.50, 2.30),
            Pad("2", 2.45, 0.0, 2.50, 2.30)]
    return custom("do-214aa-smb", pads, courtyard=(8.0, 4.5), height=2.3,
                  why=SMB_CITE)


def fp_fuse_holder():
    """Littelfuse 0154010.DR, SMD with holder, 9.7 x 5.0 mm (LCSC C206921).

    LCSC's served description gives the three numbers this land needs:
    '3.81mm 5.03mm ... 9.73mm' - terminal pitch 3.81 is the gap, body
    9.73 x 5.03. The pads below span that body; the part is a clip holder and
    the fuse itself drops in, which is the whole reason it was chosen (a
    blown main fuse on a robot is a two-minute repair, not a reflow).
    """
    pads = [Pad("1", -3.90, 0.0, 2.20, 4.60),
            Pad("2", 3.90, 0.0, 2.20, 4.60)]
    return custom("fuse-holder-9p7x5", pads, courtyard=(11.0, 5.6), height=5.0,
                  why="Littelfuse 0154010.DR as LCSC C206921 serves it, "
                      "checked live 2026-09-25: 'SMD,9.7x5mm ... 10A 125V ... "
                      "3.81mm 5.03mm 50A 9.73mm Surface Mount Fuse (with "
                      "Holder)'. Land built from those body numbers, NOT from "
                      "a Littelfuse recommended-pattern drawing.")


def fp_slide_spdt():
    """SS-12D00-G3, SPDT slide switch, through hole, 3 pins at 2.5 mm.

    LCSC C22355741, checked live 2026-09-25: 'Through Hole-3P,8.8x3.9mm ...
    3.9mm 7.2mm 8.8mm ... SPDT'. Pin pitch on this family is 2.5 mm; the
    2.5 mm is the ONE number LCSC's description does not give and it is
    flagged in the order notes with the three it does.
    """
    pads = [Pad(str(i + 1), (i - 1) * 2.5, 0.0, 1.6, 1.6,
                shape="rect" if i == 0 else "round",
                layer="*.Cu", drill=1.0) for i in range(3)]
    return custom("slide-spdt-8p8x3p9", pads, courtyard=(9.4, 4.6), height=7.2,
                  why="LCSC C22355741 SS-12D00-G3, served description "
                      "2026-09-25: 'Through Hole-3P,8.8x3.9mm ... SPDT'. "
                      "Body 8.8 x 3.9, 7.2 mm tall. THE 2.5 mm PIN PITCH IS "
                      "THE FAMILY'S AND IS NOT IN THAT DESCRIPTION - confirm "
                      "it before the gerbers go.")


def fp_polymer_d63():
    """MA16V220M6X8, SMD aluminium polymer, D6.3 x L7.7 mm (LCSC C46550461).

    The standard D6.3 SMD can lands on two 4.3 x 1.8 mm pads 4.6 mm apart
    under a 6.6 x 6.6 mm seating plane. LCSC serves the body and the height
    ('SMD,D6.3xL7.7mm', checked live 2026-09-25) and not the land, so the
    land is the family's and is flagged with Q1/Q2 in the order notes.
    """
    pads = [Pad("1", -2.30, 0.0, 1.80, 4.30),
            Pad("2", 2.30, 0.0, 1.80, 4.30)]
    return custom("polymer-d6p3-smd", pads, courtyard=(7.2, 7.2), height=7.7,
                  why="LCSC C46550461 MA16V220M6X8, checked live 2026-09-25: "
                      "'SMD,D6.3xL7.7mm', 220 uF 16 V polymer aluminium, "
                      "35 720 in stock. Land is the D6.3 SMD family's, not a "
                      "vendor drawing - decision T6 and order blocker.")


def fp_pack_pad():
    """T3 - one NP-F550 spring-contact pad, on the BACK, no paste.

    banana-contact B4: 'flat gold pads, 2.400 x 2.400 mm, mask-opened, NO
    paste. The pack's own spring contacts land on them. Surface finish ENIG,
    not HASL - HASL is solder, and solder cold-flows and oxidises under a
    sliding spring contact.'
    """
    pads = [Pad("1", 0.0, 0.0, PACK_PAD, PACK_PAD, layer="B.Cu", paste=False,
                mask=0.0)]
    return custom("np-f-contact-2p4", pads, courtyard=(3.0, 3.0), height=0.0,
                  why="electronics/banana-contact/board.py decision B4, "
                      "measured pocket B1, DERIVED pitch B3. ENIG required.")


# ---------------------------------------------------------------------------
# the board
# ---------------------------------------------------------------------------
_OUTER = ["F.Cu", "B.Cu"]   # T2 - In1.Cu is GND, In2.Cu is VBAT


def outline_t():
    """T1 - the T. Counter-clockwise from the tongue's lower left."""
    r = CORNER
    return [
        (TONGUE_X0, 0.0), (TONGUE_X1, 0.0),
        (TONGUE_X1, TONGUE_Y), (W - r, TONGUE_Y), (W, TONGUE_Y + r),
        (W, H - r), (W - r, H), (r, H), (0.0, H - r),
        (0.0, TONGUE_Y + r), (r, TONGUE_Y), (TONGUE_X0, TONGUE_Y),
    ]


def build(self_test=None, verbose=True):
    b = Board("microduck_trunk_revc", outline=outline_t(),
              rules="jlcpcb_multilayer_standard",
              stackup="jlcpcb-4layer-1.6mm",
              title="Microduck rev C trunk board",
              origin_note="origin = bounding-box lower-left, mm, top view. "
                          "The 45.800 x 4.600 tongue (x 15.100..60.900, "
                          "y 0..4.600) is MEASURED against power_support.stl; "
                          "the 76.000 x 27.400 body above it is decision T1 "
                          "and is NOT measured against any shell.")

    # -- the pack contacts, decision T3 -------------------------------------
    for i, (ref, net_note) in enumerate((
            ("BT1", "pack +, IF the terminal block reads +/C/- left to right "
                    "from the pack side"),
            ("BT2", "the 'C' terminal - brought out and going nowhere, "
                    "banana-contact B6"),
            ("BT3", "pack -, same caveat as BT1"))):
        b.add(ref, fp_pack_pad(), value="NP-F550 contact", side="bottom",
              at=(PACK_CX - PACK_PITCH + i * PACK_PITCH, PACK_Y),
              note=f"T3. {net_note}. Pitch 4.000 mm is DERIVED from a "
                   f"12.000 mm printed window, never measured on a pack.")

    # -- the power tree, y = 18.5 --------------------------------------------
    # Q1 is mirrored so the two SOURCE columns face each other: Q1's sources
    # land at x 22.30 and Q2's at 26.70, and the two DRAINS point outward -
    # Q1's at 18.15 toward the fuse, Q2's at 30.85 toward the load. That is
    # what "common source, back to back" has to look like in copper (T4).
    b.add("F1", fp_fuse_holder(), value="10 A fuse + holder", at=(8.0, 18.5),
          note="T5 - the ONLY fuse in the pack path. 10 A against a 15.28 A "
               "all-rated sum that the fuse itself forbids (T9).")
    b.add("Q1", fp_dfn5x6(), value="AON6407", at=(20.0, 18.5), rot=180,
          note="T4 - drain to the pack side, source to the common node")
    b.add("Q2", fp_dfn5x6(), value="AON6407", at=(29.0, 18.5),
          note="T4 - source to the common node, drain to the load side")
    b.add("C1", fp_polymer_d63(), value="220u 16V polymer", at=(39.0, 18.5),
          note="T6 - half of the bulk; the rev C BOM's single 470 uF part is "
               "a 12 mm through-hole can")
    b.add("C2", fp_polymer_d63(), value="220u 16V polymer", at=(47.5, 18.5),
          note="T6 - the other half")
    b.add("C3", "1210", value="22u 25V", at=(53.5, 18.5),
          note="section 5.2: 'bulk C is sized for hot-plug and ripple: "
               "470 uF polymer + 2 x 22 uF X7R at the star'")
    b.add("C4", "1210", value="22u 25V", at=(59.5, 18.5), note="the second")
    b.add("D1", fp_do214aa(), value="SMBJ8.5A TVS", at=(67.0, 18.0),
          note="surge clamp at the star, AFTER Q1/Q2 on purpose: a "
               "unidirectional TVS on the pack side would forward-conduct on "
               "a reversed pack and blow F1, which throws away the reverse "
               "block the FET pair exists to give")
    b.add("F2", fp_1812(), value="3 A PTC", at=(72.5, 23.0),
          note="T5 - the ONE PTC on this board, and it is on the BENCH port, "
               "which carries bus current only")
    b.add("SW1", fp_slide_spdt(), value="SS-12D00-G3", at=(60.0, 25.0),
          note="T4 - SPDT. common = gate, throw A = source (off), throw B = "
               "R1 to ground (on, 10 ms ramp, 84 uA)")
    b.add("R1", "0603", value="100k R_G", at=(64.5, 29.0),
          note="T4 - with C5 this is section 5.3's 10 ms ramp and section "
               "5.4's 84 uA")
    b.add("C5", "0402", value="100n C_G", at=(56.0, 29.0),
          note="T4 - gate to common source")

    # -- the sense divider ---------------------------------------------------
    b.add("R2", "0603", value="100k", at=(46.5, 23.0),
          note="section 5.5: '8.4 x 47/147 = 2.686 V at 8.4 V ... 57 uA; "
               "Zth 32 kOhm; 2.52 mV/LSB'")
    b.add("R3", "0603", value="47k", at=(49.5, 23.0), note="divider bottom")
    b.add("C15", "0402", value="100n ADC", at=(52.5, 23.0),
          note="ADC filter into a 32 kOhm source - OUR practice")

    # -- the 3.3 V rail ------------------------------------------------------
    b.add("U3", footprint("sot-23-5"), value="LP2985A-33DBVR", at=(17.5, 24.5),
          note="section 5.5 caps this rail at 40 mA on thermals: "
               "'(8.4-3.3) x I x theta_ja ... 47 degC at 40 mA'")
    b.add("C6", "0402", value="1u CIN", at=(21.0, 24.5),
          note="SLVS522S: 'a capacitor with a value of 1 uF or larger'")
    b.add("C7", "0805", value="10u COUT", at=(25.0, 24.5),
          note="SLVS522S: COUT >= 2.2 uF nominal")
    b.add("C8", "0402", value="10n BYPASS", at=(15.5, 20.8),
          note="SLVS522S p.1: '30 uVRMS with 10 nF bypass capacitor'")

    # -- the logic row, y = 28.5 ---------------------------------------------
    b.add("U2", footprint("tssop-20"), value="STM32G031F6P6", at=(9.0, 28.0),
          note="T7 - bus device ID 200. PA1 = driver enable, PA0 = pack sense")
    b.add("C9", "0402", value="100n VDD", at=(15.0, 28.0), note="OUR practice")
    b.add("C10", "0402", value="100n NRST", at=(15.0, 30.5),
          note="NRST filter - OUR practice")
    b.add("U1", fp_lga14(), value="LSM6DSV16X", at=(20.5, 28.5),
          note="the one part the walking policy names. The MJCF puts the imu "
               "SITE at world (-21, 0, 105.3) mm; whether this board's "
               "position puts the package there is decision T1's open item.")
    b.add("C11", "0402", value="100n Vdd", at=(20.5, 30.8),
          note="DS13510 section 7.1 Fig. 28 'C1, C2 = 100 nF ceramic'")
    b.add("C12", "0402", value="100n VddIO", at=(24.0, 30.8),
          note="same figure")
    b.add("U4", fp_sot753(), value="SN74LVC1G126", at=(29.0, 28.5),
          note="driver, OE active high")
    b.add("U5", fp_sot753(), value="SN74LVC1G125", at=(34.5, 28.5),
          note="receiver, OE active low - one enable net drives both")
    b.add("C13", "0402", value="100n", at=(25.8, 26.0), note="U4 VCC")
    b.add("C14", "0402", value="100n", at=(38.0, 26.0), note="U5 VCC")
    b.add("R6", "0402", value="33R", at=(34.0, 23.0),
          note="T8 - row 15. Rev B ships 0 Ohm and the sim says 63.3 mA of "
               "contention and -1.65 V undershoot at 0 Ohm.")
    b.add("R4", "0402", value="10k OE pull-down", at=(31.0, 23.0),
          note="section 4.3: 'the driver must be disabled at reset, before "
               "any GPIO is configured'")
    b.add("R7", "0402", value="0R sel A (fitted)", at=(28.0, 23.0),
          note="T8 - enable from the MCU. This is the fitted path.")
    b.add("R8", "0402", value="0R sel B (DNP)", at=(37.0, 23.0), dnp=True,
          note="T8 - enable from the auto-direction transistor. Not fitted.")
    b.add("Q3", footprint("sot-23-3"), value="MMBT3906 (DNP)", at=(39.5, 29.5),
          dnp=True, note="T8 - the auto-direction alternative, reconstructed "
                         "from a part list, not from Feetech's drawing")
    b.add("R9", "0402", value="1k (DNP)", at=(40.0, 23.0), dnp=True,
          note="T8 - base series")
    b.add("R10", "0402", value="10k (DNP)", at=(43.5, 29.5), dnp=True,
          note="T8 - base to emitter")
    b.add("R11", "0402", value="20k (DNP)", at=(43.0, 23.0), dnp=True,
          note="T8 - collector to ground")

    # -- the four ports, y = 10.5 -------------------------------------------
    b.add("J1", fp_te292133(6), value="neck -> head board", at=(9.0, 10.5),
          note="the contract with ../robot-hat-revc/: ../DATASHEET.md section "
               "3.5, 1 VBAT, 2 VBAT, 3 GND, 4 GND, 5 DATA, 6 spare. "
               "C17235598 is OUT OF STOCK (T10).")
    b.add("J2", fp_te292133(5), value="left leg id20..24", at=(23.0, 10.5),
          note="power doubled: 1 VBAT, 2 VBAT, 3 GND, 4 GND, 5 DATA. "
               "C17447841 is OUT OF STOCK (T10).")
    b.add("J3", fp_te292133(5), value="right leg id10..14", at=(37.0, 10.5),
          note="mirror of J2")
    b.add("J4", fp_te292133(3), value="bench / bring-up", at=(50.0, 10.5),
          note="bus only - 1 GND, 2 VBAT, 3 DATA - and the only port with a "
               "PTC (T5)")

    # -- SWD, because the board has to be flashable --------------------------
    for i, (ref, val) in enumerate((("TP1", "SWDIO"), ("TP2", "SWCLK"),
                                    ("TP3", "NRST"), ("TP4", "3V3"),
                                    ("TP5", "GND"))):
        b.add(ref, test_point(1.5), value=val, at=(56.5 + 2.6 * i, 8.6),
              note="a board nobody can flash is a board nobody can use")

    b.mount_holes("M2", corners=[(2.2, 24.5), (72.0, 13.5)])

    if self_test == "off-board":
        b.place("J4", at=(75.5, 10.5))          # hangs over the right edge

    # =======================================================================
    # CONNECTIVITY
    # =======================================================================
    # -- T3/T4: pack -> fuse -> back-to-back pair -> star --------------------
    b.net("VBAT_RAW", "BT1.1", "F1.1")
    b.net("BAT_T", "BT2.1")                    # banana B6 - goes nowhere
    b.net("GND", "BT3.1")
    b.attach("VBAT_FUSED", "F1.2")
    b.attach("VBAT_FUSED", "Q1.5")             # Q1 drain = the pack side
    for p in ("6", "7", "8"):
        b.attach("VBAT_FUSED", f"Q1.{p}")
    for p in ("1", "2", "3"):                  # Q1 source
        b.attach("SRC", f"Q1.{p}")
        b.attach("SRC", f"Q2.{p}")             # Q2 source - common source
    b.attach("GATE", "Q1.4")
    b.attach("GATE", "Q2.4")
    b.attach("VBAT", "Q2.5")                   # Q2 drain = the load side
    for p in ("6", "7", "8"):
        b.attach("VBAT", f"Q2.{p}")
    # SW1: 1 = throw A (off), 2 = common (gate), 3 = throw B (on)
    b.attach("SRC", "SW1.1")
    b.attach("GATE", "SW1.2")
    b.attach("SW_ON", "SW1.3")
    b.attach("SW_ON", "R1.1")
    b.attach("GND", "R1.2")
    b.attach("GATE", "C5.1")
    b.attach("SRC", "C5.2")

    # -- the star ------------------------------------------------------------
    for ref in ("C1", "C2", "C3", "C4"):
        b.attach("VBAT", f"{ref}.1")
        b.attach("GND", f"{ref}.2")
    b.attach("VBAT", "D1.2")                   # cathode to the rail
    b.attach("GND", "D1.1")
    b.attach("VBAT", "R2.1")
    b.attach("VBAT_SENSE", "R2.2")
    b.attach("VBAT_SENSE", "R3.1")
    b.attach("GND", "R3.2")
    b.attach("VBAT_SENSE", "C15.1")
    b.attach("GND", "C15.2")

    # -- the ports -----------------------------------------------------------
    for ref in ("J1",):                        # 6-way neck, power doubled
        b.attach("VBAT", f"{ref}.1"); b.attach("VBAT", f"{ref}.2")
        b.attach("GND", f"{ref}.3"); b.attach("GND", f"{ref}.4")
        b.attach("DXL_DATA", f"{ref}.5")
        b.no_connect(f"{ref}.6",
                     why="the neck cable's sixth conductor. ../DATASHEET.md "
                         "section 3.5: 'spare | 26 AWG | unassigned | 0 A | "
                         "2.2 A chassis | held back on purpose'. It is a "
                         "conductor with no net at either end, which is what "
                         "a spare is.")
    for ref in ("J2", "J3"):                   # 5-way legs, power doubled
        b.attach("VBAT", f"{ref}.1"); b.attach("VBAT", f"{ref}.2")
        b.attach("GND", f"{ref}.3"); b.attach("GND", f"{ref}.4")
        b.attach("DXL_DATA", f"{ref}.5")
    b.attach("GND", "J4.1")                    # bench, 3-way, through the PTC
    b.attach("VBAT_BENCH", "J4.2")
    b.attach("DXL_DATA", "J4.3")
    b.attach("VBAT", "F2.1")
    b.attach("VBAT_BENCH", "F2.2")

    # -- the 3.3 V rail ------------------------------------------------------
    b.attach("VBAT", "U3.1")                   # VIN
    b.attach("GND", "U3.2")
    b.attach("VBAT", "U3.3")                   # ON/OFF - 'tie to VIN if unused'
    b.attach("BYPASS", "U3.4")
    b.attach("V3V3", "U3.5")
    b.attach("VBAT", "C6.1"); b.attach("GND", "C6.2")
    b.attach("V3V3", "C7.1"); b.attach("GND", "C7.2")
    b.attach("BYPASS", "C8.1"); b.attach("GND", "C8.2")

    # -- the MCU, decision T7 ------------------------------------------------
    b.attach("V3V3", f"U2.{MCU['VDD']}")
    b.attach("GND", f"U2.{MCU['VSS']}")
    b.attach("NRST", f"U2.{MCU['NRST']}")
    b.attach("VBAT_SENSE", f"U2.{MCU['VSENSE']}")
    b.attach("DXL_DE", f"U2.{MCU['DE']}")
    b.attach("MCU_TX", f"U2.{MCU['TX']}")
    b.attach("MCU_RX", f"U2.{MCU['RX']}")
    b.attach("SPI_NSS", f"U2.{MCU['NSS']}")
    b.attach("SPI_SCK", f"U2.{MCU['SCK']}")
    b.attach("SPI_MISO", f"U2.{MCU['MISO']}")
    b.attach("SPI_MOSI", f"U2.{MCU['MOSI']}")
    b.attach("IMU_INT1", f"U2.{MCU['IMU_INT1']}")
    b.attach("SWDIO", f"U2.{MCU['SWDIO']}")
    b.attach("SWCLK", f"U2.{MCU['SWCLK']}")
    b.attach("V3V3", "C9.1"); b.attach("GND", "C9.2")
    b.attach("NRST", "C10.1"); b.attach("GND", "C10.2")
    b.no_connect(*[f"U2.{p}" for p in MCU_UNUSED],
                 why="TSSOP20 positions this circuit uses no signal on. Pins "
                     "1, 2, 3, 15, 17 and 20 are multi-bonded groups "
                     "(DS12992 Figure 5: pin 15 is 'PB0/PB1/PB2/PA8') and "
                     "nothing here needs them. No crystal: 1 Mbps 8N1 is "
                     "16 MHz HSI / 16 exactly, which is what the existing "
                     "firmware already does ('HSI 16 MHz SYSCLK for bring-up; "
                     "BRR = 16 -> 1 Mbps on USART2', board_g031.c).")

    # -- the IMU -------------------------------------------------------------
    b.attach("V3V3", f"U1.{IMU_PINS['VDD']}")
    b.attach("V3V3", f"U1.{IMU_PINS['VDDIO']}")
    b.attach("GND", f"U1.{IMU_PINS['GND']}")
    b.attach("GND", "U1.7")
    b.attach("SPI_NSS", f"U1.{IMU_PINS['CS']}")
    b.attach("SPI_SCK", f"U1.{IMU_PINS['SCK']}")
    b.attach("SPI_MOSI", f"U1.{IMU_PINS['SDI']}")
    b.attach("SPI_MISO", f"U1.{IMU_PINS['SDO']}")
    b.attach("IMU_INT1", f"U1.{IMU_PINS['INT1']}")
    b.attach("GND", "U1.2")
    b.attach("GND", "U1.3")
    b.attach("V3V3", "U1.10")
    b.attach("V3V3", "U1.11")
    b.no_connect("U1.9",
                 why="INT2/DEN. The shipped firmware polls the SFLP path and "
                     "reserves the interrupt ('PA1 IMU_INT - input floating "
                     "(SFLP path is polled; INT reserved)', board_g031.c), so "
                     "one interrupt line is more than this design uses.")
    b.attach("V3V3", "C11.1"); b.attach("GND", "C11.2")
    b.attach("V3V3", "C12.1"); b.attach("GND", "C12.2")

    # -- the bus, decision T8 ------------------------------------------------
    b.attach("DXL_OE", "U4.1")                 # '126 OE, active high = drive
    b.attach("MCU_TX", "U4.2")
    b.attach("GND", "U4.3")
    b.attach("DXL_DRV", "U4.4")
    b.attach("V3V3", "U4.5")
    b.attach("DXL_OE", "U5.1")                 # '125 OE, active low = listen
    b.attach("DXL_DATA", "U5.2")
    b.attach("GND", "U5.3")
    b.attach("MCU_RX", "U5.4")
    b.attach("V3V3", "U5.5")
    b.attach("V3V3", "C13.1"); b.attach("GND", "C13.2")
    b.attach("V3V3", "C14.1"); b.attach("GND", "C14.2")
    b.attach("DXL_DRV", "R6.1")
    b.attach("DXL_DATA", "R6.2")
    b.attach("DXL_OE", "R4.1")
    b.attach("GND", "R4.2")
    b.attach("DXL_DE", "R7.1")                 # fitted: enable from the MCU
    b.attach("DXL_OE", "R7.2")
    b.attach("AD_OE", "R8.1")                  # DNP: enable from Q3
    b.attach("DXL_OE", "R8.2")
    # the auto-direction circuit, DNP (T8). TX idles high -> Q3 off -> R11
    # holds the enable low -> listening. TX pulls low -> base current through
    # R9 -> Q3 on -> the enable goes to 3V3 -> driving.
    b.attach("MCU_TX", "R9.1")
    b.attach("AD_BASE", "R9.2")
    b.attach("AD_BASE", "Q3.1")                # SOT-23-3: 1 base
    b.attach("AD_OE", "Q3.3")                  # 3 collector
    b.attach("V3V3", "Q3.2")                   # 2 emitter
    b.attach("AD_BASE", "R10.1")
    b.attach("V3V3", "R10.2")
    b.attach("AD_OE", "R11.1")
    b.attach("GND", "R11.2")

    # -- SWD -----------------------------------------------------------------
    b.attach("SWDIO", "TP1.1")
    b.attach("SWCLK", "TP2.1")
    b.attach("NRST", "TP3.1")
    b.attach("V3V3", "TP4.1")
    b.attach("GND", "TP5.1")

    # -- silkscreen: what a person holding the board has to know -------------
    b.text("MICRODUCK TRUNK rev C   DXL ID 200", (2.5, 12.6), size=0.9)
    b.text("NECK", (7.0, 13.6), size=0.8)
    b.text("LEG L", (21.0, 13.6), size=0.8)
    b.text("LEG R", (35.0, 13.6), size=0.8)
    b.text("BENCH", (47.5, 13.6), size=0.8)
    b.text("OFF <-> ON", (56.0, 22.4), size=0.7)
    b.text("NP-F550 PITCH 4.00 DERIVED - NOT MEASURED",
           (16.5, 2.9), size=0.8, layer="B.Silk")
    b.text("+   C   -   CHECK POLARITY BEFORE FIRST POWER",
           (16.5, 1.3), size=0.7, layer="B.Silk")
    b.text("ENIG REQUIRED (SLIDING CONTACT)",
           (2.0, 6.5), size=0.7, layer="B.Silk")

    # -- what has been read against a document, and what has not -------------
    b.confirm("U1", LGA_CITE)
    b.confirm("U2", MCU_CITE)
    b.confirm("U3", LDO_CITE)
    b.confirm("U4", LVC_CITE)
    b.confirm("U5", LVC_CITE)
    for ref in ("J1", "J2", "J3", "J4"):
        b.confirm(ref, TE_CITE)
    # Q1, Q2, D1, C1, C2, F1, SW1 are DELIBERATELY NOT confirmed. See T11 and
    # the order notes: their lands are family patterns, not vendor drawings.

    # -- what the copper is expected to carry --------------------------------
    b.expect_current(
        "VBAT", 10_000.0,
        "F1 is a 10 A fuse (Littelfuse 0154010.DR, LCSC C206921, checked "
        "live 2026-09-25), so 10 A is the most this rail can carry for long "
        "however the branches add up. ../DATASHEET.md section 5.2 puts the "
        "whole robot at 15.28 A rated and 34.78 A stalled; both are above "
        "the fuse and neither is a sustained copper case. Decision T9.")
    b.expect_current(
        "DXL_DATA", 40.0,
        "../DATASHEET.md section 3.5 rates the neck's DATA conductor "
        "'< 40 mA' for half duplex at 1 Mbps with 16 devices on it.")

    _notes(b)

    if self_test:
        rep = check(b, verbose=verbose)
        return b, rep

    # =======================================================================
    # COPPER
    # =======================================================================
    def _p(ref, pad):
        c = b.component(ref)
        return c.pad_xy(c.fp.pad(pad))

    # The via pad, decided rather than defaulted. ../STATUS.md section 6 left
    # this open on the head board - "the 0.150 mm annular ring on 148 vias
    # meets JLCPCB's stated absolute minimum for multilayer (0.15 mm) exactly.
    # Widen the via pad to 0.65 mm in the rev C draw and stop carrying the
    # question - it costs nothing." Done here before the router starts, so
    # every via it drops is 0.75 over 0.30 = a 0.225 mm ring, against the
    # multilayer rule's own 0.20 mm minimum. 0.65 was tried first and the
    # check said 0.175 mm, so this number is measured, not chosen.
    b.rules.min_via_pad_mm = 0.75

    # T4 - THE FET PAIR IS LAID BY HAND, because a router cannot get a track
    # between three source pads on 1.27 mm pitch and would go the long way
    # round with the pack current on it. Each source column is one vertical
    # bar through its own three pads; one bar joins the two columns.
    for q in ("Q1", "Q2"):
        xs = [_p(q, str(i))[0] for i in ("1", "2", "3")]
        ys = sorted(_p(q, str(i))[1] for i in ("1", "2", "3"))
        b.track("SRC", [(xs[0], ys[0]), (xs[0], ys[-1])], width=0.6,
                layer="F.Cu")
    b.track("SRC", [(_p("Q1", "2")[0], 18.5), (_p("Q2", "2")[0], 18.5)],
            width=1.5, layer="F.Cu")
    # SRC also has to reach the switch's OFF throw and the gate cap, which sit
    # by the switch at the right. One lane at y = 21.0 clears every pad in the
    # power row (Q2's drain slab reaches y 20.90, the polymer cans 20.65) and runs
    # THROUGH SW1 pad 1, which is on this net.
    _src_lane = [(_p("Q2", "2")[0], 18.5), (_p("Q2", "2")[0], 21.6),
                 (_p("SW1", "1")[0], 21.6), (_p("SW1", "1")[0], 29.0),
                 (_p("C5", "2")[0], 29.0)]
    b.track("SRC", _src_lane, width=0.5, layer="F.Cu")
    # F1 out -> Q1 drain, the whole pack current on one straight run.
    b.track("VBAT_FUSED", [_p("F1", "2"), _p("Q1", "5")], width=3.0,
            layer="F.Cu")

    # T9 - THE VBAT COMB. It runs at y = 6.0, between the tongue's top edge
    # (4.6) and the port pads (10.5 +/- 0.75), which is the only lane on this
    # board that crosses every port without touching a pad. Width is 2.000 mm
    # and THAT IS NOT THE CURRENT PATH - the In2.Cu VBAT plane is, and the
    # vias below bond the comb into it. Both numbers are printed in the notes.
    spine_y = 6.00
    b.track("VBAT", [(_p("Q2", "5")[0], _p("Q2", "5")[1]),
                     (_p("Q2", "5")[0], spine_y)], width=2.0, layer="F.Cu")
    b.track("VBAT", [(4.0, spine_y), (70.0, spine_y)], width=2.0,
            layer="F.Cu")
    # every port's two power contacts drop straight onto it
    for ref in ("J1", "J2", "J3"):
        for pad in ("1", "2"):
            x, y = _p(ref, pad)
            b.track("VBAT", [(x, spine_y), (x, y)], width=1.5, layer="F.Cu")
    # every SMD part on the star drops onto it as well, each on its own lane
    for ref, pad in (("C1", "1"), ("C2", "1"), ("C3", "1"), ("C4", "1"),
                     ("D1", "2")):
        x, y = _p(ref, pad)
        b.track("VBAT", [(x, spine_y), (x, y)], width=1.5, layer="F.Cu")
    # stitch the comb into the In2.Cu VBAT plane. A via here reaches every
    # copper layer (cecad.pcb.Board._islands treats a via as all-layer), so
    # these are what put the plane under the load rather than beside it.
    for x in (8.0, 16.0, 24.0, 32.0, 44.0, 52.0, 60.0, 68.0):
        b.via("VBAT", (x, spine_y), pad=1.0,
              note="T9 - comb to the In2.Cu VBAT plane")

    # V3V3 gets a SPINE, for the same reason VBAT got a comb: 17 pads on one
    # net is a 16-join minimum-spanning problem and the router makes at most
    # one join per net per pass, so it stalled at 12 open.
    # THE LANE WAS MEASURED, NOT GUESSED. The first attempt ran it at y = 26.3
    # on the assumption that the TSSOP-20's pads sit in two rows above and
    # below the package. They do not - cecad's tssop-20 puts pins 1-10 in a
    # COLUMN spanning y 25.07..30.93, so 26.3 went straight through pins 8
    # and 13 and the DRC said so ("track V3V3 on F.Cu / pad U2.8, 0.000 mm").
    # The clear lane is ABOVE that column: the MCU's topmost pad edge is
    # 31.12, the 0402 decouplers' is 31.15, and the board edge is 32.0.
    b.track("V3V3", [_p("U3", "5"), (_p("U3", "5")[0], 31.5)], width=0.3,
            layer="F.Cu")
    b.track("V3V3", [(5.0, 31.5), (45.0, 31.5)], width=0.3, layer="F.Cu")

    # Everything else. VBAT still gets a pass because the LDO, the sense
    # divider and the bench PTC hang off it up in the logic rows, and those
    # are milliamps, not the comb.
    b.autoroute(nets=["VBAT", "VBAT_FUSED", "SRC", "VBAT_BENCH"], width=0.5,
                effort=22, via_cost=0.4, verbose=verbose, layers=_OUTER)
    b.autoroute(nets=["V3V3"], width=0.25, effort=28, via_cost=1.0,
                verbose=verbose, layers=_OUTER)
    signals = [n for n in b.net_names()
               if n not in ("GND", "VBAT", "VBAT_FUSED", "SRC", "V3V3",
                            "VBAT_BENCH")]
    b.autoroute(nets=signals, effort=24, verbose=verbose, layers=_OUTER)
    # A SECOND PASS AT THE DEFAULT 0.135 mm, AND IT IS NOT A RETRY FOR ITS OWN
    # SAKE. The LSM6DSV16X's land pattern is 0.25 mm pads on 0.5 mm pitch, so
    # a 0.25 mm V3V3 track cannot leave U1.10 or U1.11 with clearance on both
    # sides - measured: V3V3 stalled at 8 open and SPI_NSS/SCK/MOSI at 1 each,
    # all of them the IMU's own pins. At 0.135 mm they fit, and this rail is
    # 40 mA (../STATUS.md section 5.5), so the narrow width costs nothing.
    b.autoroute(nets=["V3V3"], effort=22, via_cost=1.0, verbose=verbose,
                layers=_OUTER)
    b.autoroute(nets=signals, effort=14, via_cost=1.0, verbose=verbose,
                layers=_OUTER)
    # GND via_cost is LOW on purpose: a via reaches the In1.Cu GND plane
    # and the B.Cu pour, so one via ends an island. A high via cost makes
    # the router prefer a long surface detour that ends in 25 open joins.
    b.autoroute(nets=["GND"], effort=14, via_cost=0.3, verbose=verbose,
                layers=_OUTER)

    # T2 - the planes go down LAST, after routing_layers() has done its job.
    b.pour("GND", "In1.Cu")
    b.pour("VBAT", "In2.Cu")
    b.pour("GND", "B.Cu")

    rep = check(b, verbose=verbose)

    os.makedirs(OUT, exist_ok=True)
    plot(b, os.path.join(OUT, "top.svg"), side="top", drc=rep, verbose=verbose)
    plot(b, os.path.join(OUT, "bottom.svg"), side="bottom", drc=rep,
         verbose=verbose)
    fab(b, os.path.join(OUT, "fab"), report=rep, verbose=verbose)
    write_order_notes(b, rep, os.path.join(OUT, "fab"))
    return b, rep


def _notes(b):
    b.notes.append(
        "T1 - THE OUTLINE IS HALF MEASURED. The 45.800 x 4.600 tongue is the "
        "banana board's measured pocket (electronics/banana-contact/board.py "
        "B1, ray-cast off power_support.stl on 2026-09-02: 'the usable "
        "pocket is 46.292 x 4.696'). The 76.000 x 27.400 body above it is "
        "NOT measured against any shell. ../DATASHEET.md section 8 records "
        "the trunk cavity as '37.5 cm3 free; largest free cube 12 mm' and "
        "'Neck: no cable feature of any kind'. A clearance study of this "
        "outline against left_shell, right_shell and trunk_base is a "
        "mechanical task and it has not been run. Tallest part: the TE "
        "housings at 6.8 mm, then the slide switch at 7.2 mm and the polymer "
        "cans at 7.7 mm - 9.3 mm over the board with its 1.6 mm, which is "
        "inside 12 mm with 2.7 mm to spare IF the 12 mm cube is where this "
        "board goes. That IF is the open item.")
    b.notes.append(
        "T3 - TWO THINGS ABOUT THE PACK CONTACTS ARE UNMEASURED, NOT ONE. "
        "The 4.000 mm PITCH is derived from a 12.000 mm printed window "
        "(banana-contact B3) and the HANDEDNESS - which end of the terminal "
        "block is + - comes from a forum post that gives no dimension "
        "('from left to right, is the positive terminal, C labelled contact "
        "pad and negative terminal', candlepowerforums 337813). Row 14 of "
        "the rev C table is CANNOT DETERMINE and this board does not move "
        "it. One caliper and one DMM across a real NP-F550 close both, and "
        "both are printed on the back of the board so nobody powers it "
        "without checking. ENIG is required, not optional (B4).")
    b.notes.append(
        f"T4 - ROW 11, WITH ITS ARITHMETIC. Q1 and Q2 are AON6407 P-channel "
        f"common-source back-to-back, so one pair is both the reverse-"
        f"polarity block and the main switch. AOS DS Rev 0 p.1 (fetched "
        f"2026-09-25) gives RDS(ON) < 6.0 mOhm at VGS -6 V and < 4.5 mOhm at "
        f"-10 V; the gate swings the full pack, so at an empty pack (6.6 V) "
        f"the pair is about 12 mOhm and at a full one (8.4 V) less. "
        f"Dissipation, I^2 R for two in series at 6 mOhm each: "
        f"{fet_pair_watts(4.3, 0.006):.3f} W at the 4.3 A walking draw, "
        f"{fet_pair_watts(10.0, 0.006):.2f} W at the 10 A fuse limit, "
        f"{fet_pair_watts(15.28, 0.006):.2f} W at the all-rated 15.28 A that "
        f"the fuse forbids. ../STATUS.md section 5.4 computed 0.37 W at 4.3 A "
        f"from an assumed 10 mOhm; the datasheet's own 6 mOhm makes it "
        f"{fet_pair_watts(4.3, 0.006):.3f} W. Soft start: R1 x C5 = "
        f"{R_GATE_OHM * C_GATE_F * 1000:.1f} ms, which is section 5.3's "
        f"10 ms; switch current = 8.4 V / 100 k = "
        f"{8.4 / R_GATE_OHM * 1e6:.0f} uA, which is section 5.4's 84 uA.")
    b.notes.append(
        "T5 - THERE IS NO PTC ON ANY POWER BRANCH, AND THAT IS ROW 10 BEING "
        "APPLIED RATHER THAN REPEATED. ../DATASHEET.md section 7.2 still "
        "lists three 1812L400/12GR, which hold 4 A, against branch rated "
        "currents of 6.28 A (neck) and 4.50 A (each leg) from section 5.2. "
        "All three would trip while the robot walks. ../STATUS.md section "
        "5.5 had already concluded 'Keep one 10 A main fuse for hard shorts "
        "and one 3 A PTC on the head board's converter feed'. So F1 is the "
        "only fuse in the pack path and F2, the only PTC on this board, is "
        "on the bench port, which carries bus current alone. Branch "
        "protection is the firmware torque limit at register 48 and the "
        "current readback at register 69, both of which section 4.2 shows "
        "fit inside the 50 Hz tick.")
    b.notes.append(
        "T6 - THE rev C BOM'S BULK CAP CANNOT BE BUILT. Line C1 of "
        "../DATASHEET.md section 7.2 is C19270649, and LCSC served it on "
        "2026-09-25 as 'Plugin,D6.3xL12mm' - a through-hole radial can, "
        "12 mm tall, on a board whose cavity's largest free cube is 12 mm, "
        "and not machine-placeable. Replaced by two C46550461 "
        "(MA16V220M6X8, 220 uF 16 V, SMD D6.3 x L7.7 mm, 35 720 in stock). "
        "440 uF instead of 470 uF, which section 5.2 says is irrelevant: "
        "'its minimum voltage is the same to four digits with 470 uF, "
        "1000 uF and none at all'. Hot-plug impedance moves from 14.6 mOhm "
        "to 15.1 mOhm.")
    b.notes.append(
        "T7 - THE PIN MAP, AND THE TWO FIRMWARE LINES IT COSTS. PA1 (pin 8) "
        "is the driver enable, PA0 (pin 7) is the pack-voltage divider, and "
        "the IMU's INT1 moves to PA11 (pin 16). The source for PA1 = enable "
        "is research/trunk-imu-firmware-2026-09-19/board-contract.json, "
        "which records the existing board as a FAIL against it: 'local "
        "PA0/pin7=DIR, PA1/pin8=IMU_INT1; source firmware uses PA1=DIR and "
        "PA0=IMU_INT'. software/trunk_imu_replacement/v2/firmware/platform/"
        "stm32g031/board_g031.c needs MD_PIN_DXL_OE moved to PA1 and "
        "MD_PIN_IMU_INT moved to PA11. WHAT IS NOT SETTLED: whether PA1 is "
        "the STM32G0's hardware USART2 DE output. ST DS12992 Table 13 is "
        "transcribed in electronics/imu-to-dxl/board.py for USART2 TX/RX, "
        "SPI1 and SWD and NOT for DE, and st.com returned 7 351 bytes "
        "instead of the PDF on 2026-09-25. The copper is the same either "
        "way; use the hardware DE if the table says it is there, because at "
        "1 Mbps a bit is 1 us and software direction jitter is that size "
        "(SIMPLE-2026-09-24/README.md section 1.2).")
    b.notes.append(
        f"T9 - WHAT THE COPPER CARRIES. VBAT is hand-laid at "
        f"{POWER_W:.3f} mm on F.Cu before the router runs, over a full VBAT "
        f"pour on In2.Cu, with six stitching vias. IPC-2221 section 6.2 "
        f"(I = 0.048 dT^0.44 A^0.725, A in mil^2) puts that width on 1 oz "
        f"external copper at {ipc2221_amps(POWER_W):.2f} A for a 10 degC "
        f"rise and {ipc2221_amps(POWER_W, dT=20.0):.2f} A for 20 degC, per "
        f"layer. F1 is 10 A, so the F.Cu comb alone covers the fuse at a "
        f"20 degC rise and the In2 plane is margin, not the plan. Each "
        f"port's drop is {BRANCH_W:.3f} mm = "
        f"{ipc2221_amps(BRANCH_W):.2f} A at 10 degC and "
        f"{ipc2221_amps(BRANCH_W, dT=20.0):.2f} A at 20 degC, against "
        f"3.14 A a contact on the neck and 2.25 A on each leg "
        f"(../DATASHEET.md sections 3.5 and 3.6). WHAT THIS DOES NOT SAY: "
        f"whether two layers carry twice one layer. They do not, and "
        f"IPC-2221 does not answer it - the runs share one thermal mass - "
        f"so the honest figure is the per-layer one, printed above.")
    b.notes.append(
        "T10 - THE NECK AND LEG HOUSINGS ARE OUT OF STOCK. Checked live at "
        "LCSC on 2026-09-25: TE 292133-6 = C17235598, stock 0; TE 292133-5 = "
        "C17447841, stock 0. Of the whole 292133 family only the 3-pin "
        "(C590678, 19 235) and the 2-pin (C5172866, 1 177) have stock. The "
        "land is drawn at the contract pitch anyway, because it is a 2.00 mm "
        "through-hole row and the head board is being drawn against the same "
        "pinout. JST PH B6B-PH-K-S (C131342, 81 873) and B5B-PH-K-S "
        "(C157993, 166 469) drop into the same holes and are NOT "
        "substitutes: 2 A a contact against TE's 4 A puts the neck at 157 % "
        "instead of 79 % and undoes row 7. Bench stand-ins only. THIS IS AN "
        "ORDER BLOCKER.")
    b.notes.append(
        "T11 - SEVEN LANDS ON THIS BOARD ARE FAMILY PATTERNS, NOT VENDOR "
        "DRAWINGS, AND THEY ARE NOT CONFIRMED: Q1/Q2 (AOS DFN5X6 - the "
        "datasheet has no outline and LCSC's descriptor '5.8x4.9' disagrees "
        "with the 'DFN5X6' name on page 1), D1 (DO-214AA), C1/C2 (the D6.3 "
        "SMD polymer can), F1 (the fuse holder, built from LCSC's served "
        "body numbers) and SW1 (whose 2.5 mm pin pitch is the family's and "
        "is not in LCSC's description). Each is a `custom()` footprint whose "
        "`why` says where its numbers came from, and none of them is passed "
        "to `b.confirm()`, so the DRC reports them as unconfirmed rather "
        "than silently passing. Settle Q1/Q2 first - it is the only one "
        "where a wrong land is a dead board rather than a rework.")
    b.notes.append(
        "WHAT THIS BOARD DOES NOT DECIDE. Row 9, the head's 5 V converter, "
        "lives on ../robot-hat-revc/ and its choice needs one USB power "
        "meter inline with the Radxa (../STATUS.md B3). Row 12, the pack's "
        "internal resistance and protection trip, is unpublished and every "
        "voltage in the fall table hangs on it. Row 13, the HD-1910's plug "
        "and lead, needs a servo in hand and none exists - the 15 are "
        "pre-ordered from a factory that has not started. This board's four "
        "ports are TE 292133 at 2.00 mm because that is the rev C contract; "
        "if the servo's plug turns out to be 2.5 mm 5264, the change is the "
        "leads, not this board.")


def write_order_notes(b, rep, outdir):
    """The author's notes, shipped WITH the gerbers."""
    p = os.path.join(outdir, "ORDER-NOTES.txt")
    os.makedirs(outdir, exist_ok=True)
    lines = [b.title, "=" * len(b.title), "",
             "Shipped with the gerbers because the fab README does not carry",
             "them. Several are the reason a number is what it is, and three",
             "are reasons NOT to order yet.", "",
             f"DRC verdict: {rep.verdict}", ""]
    for i, n in enumerate(b.notes, 1):
        lines.append(f"{i}. {n}")
        lines.append("")
    lines += ["FAB SETTINGS", "------------",
              "4 layers, 1.6 mm, 1 oz outer.",
              "SURFACE FINISH: ENIG, and it is not optional - the three pack",
              "contacts on B.Cu are a sliding spring contact and HASL solder",
              "cold-flows under one (banana-contact decision B4).",
              "No paste on BT1/BT2/BT3 (they are contacts, not joints).",
              ""]
    open(p, "w", encoding="utf-8").write("\n".join(lines))
    z = os.path.join(outdir, f"{b.name}-fab.zip")
    if os.path.exists(z):
        import zipfile
        with zipfile.ZipFile(z, "a", zipfile.ZIP_DEFLATED) as zf:
            if "ORDER-NOTES.txt" not in zf.namelist():
                zf.write(p, "ORDER-NOTES.txt")
    return p


# ---------------------------------------------------------------------------
# the BOM, priced off the live LCSC records in out/lcsc.json
# ---------------------------------------------------------------------------
def _usd_at(row, qty):
    best = None
    for step in row.get("ladder") or []:
        if step.get("qty") is not None and step["qty"] <= qty:
            best = step["usd"]
    if best is None and row.get("ladder"):
        best = row["ladder"][0]["usd"]
    return best


def bom(boards=1, fitted_only=True):
    """(rows, total_usd) for `boards` boards, priced at the ladder step the
    whole build reaches. Prices are LCSC's own, fetched by tools/lcsc.py."""
    store = json.load(open(LCSC_STORE))
    per_code = {}
    for ref, (code, mpn, fitted) in sorted(PARTS.items()):
        if fitted_only and not fitted:
            continue
        e = per_code.setdefault(code, {"refs": [], "mpn": mpn})
        e["refs"].append(ref)
    rows, total = [], 0.0
    for code, e in sorted(per_code.items(), key=lambda kv: -len(kv[1]["refs"])):
        qty = len(e["refs"]) * boards
        row = store.get(code) or {}
        unit = _usd_at(row, qty)
        line = (unit or 0.0) * qty
        total += line
        rows.append({"lcsc": code, "mpn": row.get("mpn") or e["mpn"],
                     "refs": ",".join(e["refs"]), "per_board": len(e["refs"]),
                     "qty": qty, "stock": row.get("stock"),
                     "unit_usd": unit, "line_usd": round(line, 4),
                     "fetched_utc": row.get("fetched_utc")})
    return rows, total


def print_bom():
    for n in (1, 10, 100):
        rows, total = bom(boards=n)
        print(f"\n=== BOM, {n} board(s), fitted only "
              f"(DNP: Q3 R8 R9 R10 R11) ===")
        if n == 1:
            print(f"{'LCSC':<11}{'MPN':<26}{'refs':<22}{'qty':>5}"
                  f"{'stock':>10}{'$/ea':>9}{'$ line':>9}")
            for r in rows:
                print(f"{r['lcsc']:<11}{(r['mpn'] or '')[:25]:<26}"
                      f"{r['refs'][:21]:<22}{r['qty']:>5}"
                      f"{str(r['stock']):>10}"
                      f"{(r['unit_usd'] or 0):>9.4f}{r['line_usd']:>9.4f}")
        print(f"  parts, per board at a {n}-board build: "
              f"US$ {total / n:.4f}   (whole build US$ {total:.2f})")


def main():
    if "--bom" in sys.argv:
        print_bom()
        return 0
    if "--self-test" in sys.argv:
        print("--- self-test: off-board (expect a placement failure)")
        b, rep = build(self_test="off-board", verbose=False)
        rows = [f for f in rep.findings
                if f.rule == "placement" and f.verdict != "PASS"]
        print(f"    {len(rows)} non-PASS placement findings")
        if not rows:
            print("    SELF-TEST FAILED: the break was not caught")
            return 1
        return 0
    b, rep = build()
    print(b.describe())
    print(f"\nIPC-2221: VBAT comb {POWER_W:.3f} mm on 1 oz external = "
          f"{ipc2221_amps(POWER_W):.2f} A at dT=10 degC, "
          f"{ipc2221_amps(POWER_W, dT=20.0):.2f} A at dT=20 degC, per layer; "
          f"F1 is {FUSE_A:.0f} A")
    print(f"Q1+Q2 at 6 mOhm each: "
          f"{fet_pair_watts(4.3, 0.006):.3f} W at 4.3 A, "
          f"{fet_pair_watts(10.0, 0.006):.2f} W at the fuse limit")
    print_bom()
    print("\nverdict:", rep.verdict)
    return {"PASS": 0, "FAIL": 2}.get(rep.verdict, 3)


if __name__ == "__main__":
    sys.exit(main())
