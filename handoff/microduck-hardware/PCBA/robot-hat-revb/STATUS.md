# Robot hat rev B: where it stands

2026-09-18. One page for the owner. Every number here is read from a named file
in this folder, and the file is named beside it.

**Can we order it? No.** The layout meter says FAIL on 3 rows, the power
simulation says FAIL in 17 of 18 scenarios, the bus simulation says FAIL on 4
of its 8 limits, and 5 reviewer objections are still open in the source. Rev B
is the best drawing of this board so far and it is not a board to buy yet.

## The pictures

| file | what it shows |
|---|---|
| `out/render/revb-three-quarter.png` | KiCad raytrace, top three-quarter, 2000 x 1400 |
| `out/render/revb-top.png` | KiCad raytrace, straight down on the top, 2000 x 1200 |
| `out/render/revb-copper-top.png` | F.Cu plus the board outline, 2400 px wide |
| `out/render/revb-copper-bottom.png` | B.Cu plus the board outline, seen through the board from the top |

All four were opened and looked at after rendering. None is blank and none is
cropped. Command used: `ce-pcb/bin/pcb --cli pcb render --quality high`, and
`pcb export svg` plus `rsvg-convert` for the two copper sheets.

## What rev B is

A 65.0 x 30.0 mm 2-layer board, 1.6 mm thick, 1 oz copper, corner radius 3.5,
four M2.5 holes. It sits on a Radxa Zero 3W (RK3566) through the 40-pin header
on its bottom face and gives the duck one TTL servo bus, an IMU, a ToF
connector, and a microphone plus speaker through a codec. 47 placed parts plus
4 holes, 3 of them not fitted (Q1, R4, R5). Source of truth is
`board.py` (157 kB, one build writes everything in `out/`).

Rev A stays untouched in `../robot-hat/` as the superseded version.

## The chips

| ref | part | job |
|---|---|---|
| U1 | Pololu D30V30F5 module | 7.4 V pack to 5 V for the Radxa |
| U2 | SN74LVC1G126DBV | drives the servo bus when TXEN is high |
| U3 | SN74LVC1G125DBV | listens to the bus, feeds uart2/RX |
| U4 | Bosch BMI088 | accelerometer and gyro on i2c3, accel at 0x19 |
| U5 | TI TLV320AIC3104IRHB | codec, I2S plus i2c3, mic bias and speaker out |
| U6 | TI TLV70018DDC | 1.8 V for the codec's digital core |
| Y1 | YXC 12 MHz oscillator | the codec's MCLK |
| F1 | Littelfuse 1812L260/16 | 2.60 A hold PTC on the hat's own feed |

Connectors: J1 2x20 socket, J2 wire pads for the pack, J3 and J4 AMP CT 3-pin
servo ports, J5 JST SH 4-pin for the ToF, J6 JST PH 5-pin for audio.

## What changed from rev A

Rev A's critique is `notes/01-reva-critique.md`. Five things it found, and
what rev B does about each:

1. **Rev A did not work electrically.** HAT_3V3 had 19 pads and 0 joins.
   Rev B's `unrouted` row is **0**: every connection the netlist states is
   made in copper.
2. **KiCad could not open rev A's board file** (`kicad-cli pcb drc` exited 3 on
   a bad layer name), so no real DRC had ever run on it. KiCad 10.0.6 reads
   rev B and reports **0 violations and 0 unconnected items**
   (`out/microduck_head_board_revb.drc.json`).
3. **Rev A's ground plane was in 18 pieces, 13 of them touching no ground.**
   Rev B's is in 3, and the two extra pieces are 5.97 mm2 each
   (`out/meter.md`, `pour_islands/GND@B.Cu`).
4. **Rev A's router wrote junk**: 1759 track segments of which 180 were
   unique, one stub written 792 times. Rev B's copper is one number,
   `copper_fingerprint b19fc3aac6502421`, and four consecutive builds printed
   it.
5. **Rev A's parts were at the wrong ends** (buck output 40 mm from its pins).
   Rev B places from the netlist with `connplace.py` and the placer stops on
   convergence, not on a clock: builds 7 and 8 of round 4 gave identical
   positions for all 56 parts.

Servo change: rev A was drawn for 15 Dynamixel XL330. Rev B is drawn for 15
Feetech HD-1910-C001 (TTL half duplex 1 Mbps, 4 to 8.4 V, 2 A stall each at
7.4 V, AMP 2.0-3P), facts in
`../../research/hd1910-servo-2026-09-17/README.md`.

## DRC and the quality meter

KiCad's own DRC, `out/microduck_head_board_revb.drc.json`, version 10.0.6:

- violations **0**
- unconnected items **0**
- schematic parity **0**
- ignored checks 5, included severities 3

The layout meter, `out/meter.md`, 27 rows, **summary FAIL**. PASS on unrouted
(0), drc (0), placement outline, placement courtyards, power width (4 nets),
gnd via, class width, via current, join closer, and both reproducibility rows.
Three FAIL:

| row | number | limit |
|---|---|---|
| `pour_islands/GND@B.Cu` | 3 outlines: 1447.24, 5.97, 5.97 mm2 | 1 |
| `layer_budget/B.Cu` | 104.57 mm of non-plane copper, longest run 7.21 mm | 30 mm, 7.5 mm |
| `detour` | worst ratio 3.19 (MICBIAS, 40.3 mm of copper against a 12.6 mm MST) | 2.00 |

Three CANNOT DETERMINE: `decoupling` (12 pairs all inside 3.0 mm, but the
3.0 mm is our practice and no datasheet states it), `silk` (36 references have
no readable spot on the front; the assembly drawing names them), `place/room`
(F1's mounted height is undeclared).

Other measured numbers on the same page: 890.3 mm of track (657.5 F.Cu,
232.8 B.Cu), 148 vias of which 57 are ground stitching, longest net HAT_3V3 at
185.0 mm, 5 V path resistance 14.9 mOhm and 41.0 mV at 2.75 A.

## Simulation, both decks

### Power path: FAIL, 17 of 18 scenarios

`sim/power-path.md`, deck `sim/spice-servo-power.py`.

- Servo terminal at rated torque: **5.549 V** with a 0.05 ohm pack, **4.264 V**
  with 0.12 ohm, against a 6.0 V limit. PASS only if the pack is under
  0.022 ohm.
- Servo terminal at stall: 5.076 V at 0.05 ohm, 3.913 V at 0.12 ohm, against
  4.8 V.
- F1's current: **2.83 A to 4.37 A** against a 2.60 A hold at 20 C. FAIL in
  every scenario.
- Hat feed ground wire: 5.11 A to 7.14 A against 2.6 A. FAIL by 2.0x to 2.7x.
- What passes: hat plug-in transient 9.742 V against 16.0 V, and the board's
  own copper at 1.08 C rise at rated and 6.66 C at the 2.0 A sizing case,
  against 10 C.

The pack's internal resistance decides most of those rows and it is marked
"NO SOURCE ON DISK" in the deck's own constants. One load step on the real pack
settles it.

### Servo bus: FAIL, 4 of 8 limits

`sim/servo-bus.md`, deck `sim/spice-servo-bus.py`, 20 circuits, 18.3 s.

- Undershoot at the far servo **-1.65 V** with R6 = 0, against -0.5 V.
- Falling edge crosses the threshold **3 times** with R6 = 0, against once.
- Contention current out of U2 **63.3 mA** with R6 = 0, against the
  SN74LVC1G126's 50 mA absolute maximum.
- Auto-TXEN passive rise **609.8 ns** with a 1 k pull-up, against 250 ns. So
  auto-TXEN cannot be used at 1 Mbps and the GPIO must drive TXEN.
- What passes: edges 13.5 ns worst corner against 1000 ns, high 3.25 to 3.29 V,
  low 19 to 56 mV, overshoot 4.55 V against 5.0 V, and the line holds a one
  through the turnaround.
- **R6 = 33 ohm turns the first three green** (38.7 mA contention, -0.105 V
  undershoot, one crossing in the light corner). R6 = 100 and 150 fail the edge
  at the heavy end.

## Every objection raised, fixed or open

Five findings reached this session from the two reviewers, and all five are
still open in the source. **The relayed list was cut off inside the fifth
item, so whether more objections exist is CANNOT DETERMINE** until the review
output is saved into this repo. That is itself a defect to fix: a review that
lives only in a relay is a review nobody can check.

| # | objection | state | evidence read here today |
|---|---|---|---|
| 1 | The 5 V buck is in dropout in 9 of 14 load scenarios, and `sim/power-path.md` section 9 leaves that row CANNOT DETERMINE although the dropout curve is already in `ce-parts/buck-module-d30v30f5/electrical.part.json` (320 mV at 2.5 A, so VIN must be 5.32 V or more) | **OPEN** | the deck records only `v_star_V`, `i_hat_feed_A`, `i_hat_gnd_A`, and never measures `v(u1in)-v(ghat)` |
| 2 | R6 ships as 0 ohm while the bus simulation measures 63.3 mA out of U2 and -1.65 V of undershoot at that value; `sim/servo-bus.md` section 7 says fit 33 ohm | **OPEN** | `board.py:458` is `("R6", R0402, "0R", ...)` and `out/fab/...-bom.csv` line 21 still groups R6 with R15, R16 as 0R |
| 3 | F1 is over its hold current in all 18 power scenarios; DESIGN.md R5 sized it at a 6.6 V input while the star sits at 4.4 to 6.2 V | **OPEN** | `sim/power-path.md` section 7, "FAIL in all 18 scenarios"; also `out/fab/ORDER-NOTES.txt` items 1 and 3 |
| 4 | The BMI088's VDD pin 3 has no capacitor within 3.0 mm, and DESIGN.md calls pin 7 VDDIO when Bosch Table 14 calls it PS | **OPEN** | `board.py:631` still reads `("C6", "U4.7")`, so the meter has no row for U4.3 and cannot grade it |
| 5 | The TLV70018's pin assignment and start-up time have no source anywhere in the repo, and U6's LCSC column in the BOM is empty | **OPEN** | no `tlv700*` datasheet under this design, no ce-parts record, DESIGN.md R12 types the pinout with no citation |

Open items the board's own fab notes list, each a reason on its own
(`out/fab/ORDER-NOTES.txt`):

1. U1's placement is skeptic S2 option 1; the choice between the D30V30F5 in
   the middle and an on-board buck under the shelf has not been made.
2. J1's socket part number and height; the stack must equal 7.3 mm.
3. U1's mounted height, 9 mm without headers against 12 mm of room, and what
   passes under its body is CANNOT DETERMINE.
4. AMP CT pitch and mating need calipers and one test plug.
5. C1's part number, and the speaker amplifier choice.
6. The Radxa hole-to-pin-1 caliper check, and the tail length.
7. The 3.0 mm decoupling distance is our practice, not a datasheet number.
8. 14 fitted BOM lines carry no part number.

## The four fixes that would move the verdict most

1. Set R6 to 33 ohm in `board.py`, rebuild, re-run `sim/spice-servo-bus.py`.
   Turns 3 of the 4 bus FAILs green. About 20 minutes plus the build.
2. Measure the pack with one load step and the Radxa's 5 V draw with a USB
   meter. Every power voltage verdict and F1's size depend on those two
   numbers. About 15 minutes with the hardware in hand.
3. Change the decoupling entry to `("C6", "U4.3")` so the row can go FAIL, then
   put a capacitor within 3.0 mm of the BMI088's VDD.
4. Move the codec's microphone pins or the audio connector. The four detour
   FAILs come from mic pins facing west with J6 8.5 mm east, and that is a
   floorplan change, so it is rev C work.

The two meter rows about the ground plane and B.Cu copper go green together on
a 4-layer board and nothing else on this floorplan will. That is a cost
decision, and it is the owner's to make.
