# 01. Rev A layout critique

2026-09-17. Read-only review of `electronics/robot-hat/` (rev A). Nothing in rev A was edited.

Coordinates are board mm, origin at the lower-left corner, y up, seen from the top (F.Cu)
side. This is the frame of `board.py` and of the Gerbers. `board.py:NNN` means a line in
`electronics/robot-hat/board.py`.

## Verdict: FAIL

Rev A cannot be ordered or fixed in place. Five facts decide it:

1. **The board does not work electrically.** HAT_3V3 has 19 pads and 0 joins, so the codec,
   IMU, bus buffer, pull-ups and every decoupling cap have no supply. SERVO_V never reaches the
   servo header J3. SPK_N, i2s3/WCLK and i2s3/DOUT are open.
2. **The two biggest parts are at the wrong ends.** The buck U2 sits at x 49.6. Its input J2
   and its output pins J1.2/J1.4 all sit at x 8 to 11. The codec U1 sits at x 11. Three of its
   five I²S pins sit at x 51.6 to 56.6.
3. **The ground plane is cut to pieces.** It has 18 islands. 13 of them touch no ground
   at all. The servo bus ground J3.1 reaches the battery ground only through a 0.15 mm track
   rated about 0.6 A. Fifteen HD-1910 servos can stall at 30 A.
4. **The router writes junk.** The board file holds 1759 track segments. 180 of them are
   unique. One 0.44 mm HAT_3V3 stub is written 792 times.
5. **KiCad cannot open the board file.** `kicad-cli pcb drc` exits 3 with
   `Layer 'B.Silk' ... is not in fixed layer hash`. No real KiCad DRC has ever run on rev A.

**What went wrong: placement (items 2, 3).** The parts were placed by hand-typed coordinates
with no measure of wire length. **Then routing (items 1, 3, 4).** The rev A router cannot
finish this placement, and every pass it fails leaves copper behind.

## How this was measured

| what | source | when |
|---|---|---|
| DRC findings | `python3 electronics/robot-hat/board.py > /tmp/hat-reva-build.log 2>&1`, exit 2 (FAIL) | built 2026-09-17, finished 21:28 CST |
| build cost | same run: 43 min 45 s wall, 2097 s user CPU | load average was 110 from other sessions, so CPU time is the fair number |
| geometry, plots | committed rev A outputs: `out/top.svg`, `out/bottom.svg`, `out/fab/microduck_robot_hat.kicad_pcb`, `-B.Cu.GBL`, `-F.Silk.GTO` | produced 2026-09-03 |
| KiCad load | `ce-pcb/bin/pcb --cli pcb drc --format json` on a copy of the `.kicad_pcb` | 2026-09-17 |
| head geometry | `wiring/cables.json`, `out/wiring/hat-connectors.json` | read 2026-09-17 |

**Two builds, two answers.** My rebuild wrote new plots at 21:28. Another session restored
the committed outputs at 22:37 (md5 of `top.svg`, `bottom.svg` and the `.kicad_pcb` match the
2026-09-03 set). So the pictures and geometry below are the **committed** rev A. The DRC list
is **today's** rebuild. They differ in three ways, and each difference is itself a finding:

| | committed (2026-09-03, `out/fab/README.txt`) | rebuilt today |
|---|---|---|
| verdict | FAIL, 8 fail, 3 cannot determine, 44 pass | FAIL, 7 fail, 11 cannot determine, 42 pass |
| tracks / vias | 859 / 33 | 870 / 24 |
| hole-to-hole via GND / via GND | FAIL | absent |

The router gives a different board on a different day (section I4). `electronics/netlist.py`
changed on 2026-09-08 (commit `47448ff`, "Reconcile public HAT clock and rails") and rev A's
`board.py` was never updated to match (section I5).

Geometry was measured with three throwaway scripts that parse the `.kicad_pcb` segments,
vias and pads, and rasterise the pour back from the B.Cu Gerber's 0.25 mm fill strokes
(aperture D23). The scripts sit in this session's scratchpad (`reva_measure.py`,
`reva_dedup.py`, `reva_gnd.py`, `reva_gndpath.py`), not in any repo. Rev B's own meter
should replace them.

Pad positions were checked against the Gerber: J1 pin 1 is the square flash at
X 8.37 Y 25.23 in `-B.Cu.GBL`, and the scripts put it at (8.37, 25.23).

## A. DRC findings, today's rebuild, by name and net

From `/tmp/hat-reva-build.log`, lines 19 to 169.

| # | verdict | rule | net / object | what it says |
|---|---|---|---|---|
| 1 | FAIL | unrouted | GND | 34 pads in 8 islands (the check treats the pour as one piece; the real count is worse, section F) |
| 2 | FAIL | unrouted | HAT_1V8 | 3 pads in 3 islands |
| 3 | FAIL | unrouted | HAT_3V3 | 20 pads in 20 islands |
| 4 | FAIL | unrouted | SERVO_V | 4 pads in 3 islands |
| 5 | FAIL | unrouted | SPK_N | 2 pads in 2 islands |
| 6 | FAIL | unrouted | i2s3/DOUT | 2 pads in 2 islands |
| 7 | FAIL | unrouted | i2s3/WCLK | 2 pads in 2 islands |
| 8 | CANNOT DETERMINE | binding | hat_y1.GND, .VDD, .TRISTATE, .OUT | netlist has a 12 MHz oscillator Y1; board.py has no part for it |
| 9 | CANNOT DETERMINE | binding | J5_3V3 | net exists on the board and not in the netlist |
| 10 | CANNOT DETERMINE | footprint | J5 | SM04B-SRSS-TB land pattern unconfirmed (`board.py:367-382`) |
| 11 | CANNOT DETERMINE | connectivity | HAT:Y1_OUT | one pad only, U1.1 (MCLK) |
| 12 | CANNOT DETERMINE | connectivity | J5_3V3 | one pad only, J1.17 |
| 13 | CANNOT DETERMINE | unassigned | J1.13 | on no net (was MCLK in rev A) |
| 14 | CANNOT DETERMINE | current | board | no net has a stated draw |
| 15 | CANNOT DETERMINE | via | VBAT | its one via has 0.0180 mm² copper against 0.0280 mm² in its 0.8 mm track (64 %) |

The committed run also had **FAIL hole-to-hole, via GND / via GND**: vias at (11.727, 9.300)
and (12.021, 9.546), hole edge gap 0.083 mm against a 0.45 mm rule. Cause: the first is the
hand-placed C4 ground stub via (`board.py:709`, offset (0, -1.2) from C4.2), and the second is
a GND via the router dropped 0.38 mm away without checking drill spacing to the hand-placed one.

## B. Every unrouted connection, committed board

Straight pad-to-pad distance, greedy nearest-island order. These are the dashed ratsnest lines.

| net | from | to | straight mm |
|---|---|---|---|
| i2s3/DOUT | J1.38 (54.09, 27.77) | U1.5 (8.68, 14.75) | 47.24 |
| i2s3/WCLK | J1.35 (51.55, 25.23) | U1.3 (8.68, 15.75) | 43.91 |
| SPK_N | U1.20 (13.32, 14.75) | J6.2 (38.00, 3.60) | 27.08 |
| SERVO_V | C1.1 (28.27, 8.50) | R1.2 (25.40, 8.50) | 2.87 |
| SERVO_V | C1.1 (28.27, 8.50) | C2.1 (32.10, 8.20) | 3.84 |
| HAT_1V8 | U1.32 (9.25, 17.32) | TP1.1 (11.00, 21.50) | 4.53 |
| HAT_1V8 | U1.32 (9.25, 17.32) | C5.1 (15.00, 10.77) | 8.72 |
| HAT_3V3 | 18 joins | J1.1, U1.7/18/24/25/31, U3.3/7/11/14, C3/C4/C6/C7/C8, R2/R12/R13, U4.5 | 0.81 to 10.31 each |

The 18 HAT_3V3 joins, in order: J1.1 to U1.31 8.02, U1.31 to U1.25 3.00, U1.25 to U1.24
0.81, U1.24 to U1.18 3.00, U1.24 to C7.1 3.68, U1.31 to U1.7 3.73, U1.7 to C4.1 3.62,
C4.1 to C6.1 3.54, C7.1 to U3.14 4.06, U3.14 to U3.11 1.50, U3.14 to U3.3 2.38, U3.3 to U3.7
2.00, U3.3 to C8.1 4.15, C8.1 to R12.2 5.46, R12.2 to R13.2 3.00, R13.2 to R2.2 10.31,
R2.2 to C3.1 4.13, C3.1 to U4.5 2.92.

GND: 38 pads. With tracks, vias and the real pour islands counted, they fall into 1 main
group and 8 single pads with no ground at all: **U3.2, U3.4, U3.6, U3.10, U3.15** (all five
BMI088 ground straps), **J5.1** (ToF ground), and **J1.9, J1.14** (Radxa ground pins, each on
a 6.02 mm² pour scrap).

## C. Placement defects

Distances are between part centres unless a pad is named.

| # | defect | measured | cause |
|---|---|---|---|
| C1 | Buck U2 is at the far end from everything it connects to | U2 (49.6, 12.0). J2 battery in at (10.2, 4.2): **40.2 mm**. U2.VOUT (41.97, 3.12) to J1.2 (8.37, 27.77): V5_HAT routed **53.6 mm** on B.Cu. VBAT routed 38.2 mm | `board.py:416` and `:429`. The Radxa's 5 V pins 2 and 4 are at the x 8 end of the header (`board.py:497-500`, `:516`); U2 was placed at the other end |
| C2 | Codec U1 is at the far end from its I²S pins | U1 (11.0, 15.0). J1.35/38/40 at x 51.55/54.09/56.63. DIN routed **67.7 mm** (straight 49.6); WCLK and DOUT open at 43.9 and 47.2 mm | `board.py:413-415`. U1 and U2 are placed swapped relative to the header's pin map |
| C3 | Speaker header J6 is 28 mm from the codec | J6 (37.0, 3.6) to U1 **28.4 mm**. SPK_P routed 28.9 mm (26.7 on B.Cu); SPK_N open at 27.1 mm | `board.py:442-446` |
| C4 | Bus buffer U4 sits away from both its UART pins and its connector | U4 (38.5, 14.0). J1.8 TX at (15.99, 27.77) and J1.10 RX at (18.53, 27.77): TX routed 30.7 mm, RX 35.0 mm with 3 vias. U4 to J3: 14.5 mm. dxl/DATA routed 23.8 mm over 4 pads | `board.py:423`, `:457`, `:460` |
| C5 | Decoupling caps sit 2.9 to 8.7 mm from the pins they serve | C4 to U1.18 **4.46**, U1.24 **6.96**, U1.25 **7.26**. C6 to U1.7 **4.62**. C5 to U1.32 **8.72**. C7 to U3.3 **5.94**. C8 to U3.11 **6.07**. C3 to U4.5 **2.92**. One cap (C4) is asked to serve three codec supply pins on two sides of the package | `board.py:472-479`. Caps were placed where space was left, then the router was asked to reach them |
| C6 | I²C pull-ups far from the I²C pins | R12 (26.0, 21.5), R13 (29.0, 21.5). J1.3 SDA at x 10.91, J1.5 SCL at x 13.45. SDA routed 45.3 mm, SCL 45.2 mm over 5 pads each | `board.py:463-466` |
| C7 | ToF 3.3 V taken from the far header pin | J5.2 fed from J1.17 at (28.69, 25.23) while J1.1 3.3 V is at (8.37, 25.23). J5_3V3 routed **49.7 mm**, 4 vias, 1.88 × the straight line | decision D4, `board.py:521-522` |
| C8 | Servo supply parts spread around, not in the current path | R1 (24.0, 8.5), C1 (29.0, 8.5), C2 (33.5, 8.2), J3 (28.35, 3.6). C2 bulk is 6.9 mm from J3 and off the path | `board.py:454`, `:467-471` |
| C9 | Every part is on one face, including the 40-pin socket | 28 parts on F.Cu, 0 on the back. The Radxa sits on the other face (section G) | `board.py:406-412` places J1 as a top part |
| C10 | Board text runs under the buck module and off the board edge | section H | `board.py:647-648` |

## D. Routing defects

| # | defect | measured | cause |
|---|---|---|---|
| D1 | The router writes the same segment hundreds of times | 1759 segments in the file, **180 unique**. 1442.5 mm of track in the file, **564.9 mm unique**. HAT_3V3: 794 segments, 3 unique (one 0.44 mm stub at U1.25 written 792 times). GND: 782 segments, 33 unique (one 0.625 mm segment 750 times). SERVO_V: 43, 5 unique (one 1.583 mm segment 36 times). The build log says "418 routes laid" for HAT_3V3 while its connection count stayed at 27/82 | `ce-cad/cecad/pcbroute.py:673-680`: every point of an existing track on the net goes into `goals` unless it is exactly a source-pad centre. A stub that hangs off island 0 therefore becomes its own goal. A\* returns the stub, `_emit` lays it again (`:685`) and `made` counts it (`:686`). Each of 22 passes repeats this |
| D2 | HAT_3V3 is entirely unrouted | 19 pads, 19 islands. Its only real copper is the hand-laid B.Cu spine, 34.56 mm at 0.4 mm along y 23.3 from J1.1 to x 41.0 (`board.py:737-739`), plus the one stub from D1 | the spine runs 0.92 mm (copper edge to pad edge) south of the header's inner row pads and joins nothing but J1.1; the router then fails every join (D1) |
| D3 | SERVO_V does not reach the servo header from the link | R1.2 is joined only to a 1.39 mm stub written back and forth. J3.2 joins C1.1 through (28.0, 5.09) and (28.0, 7.64). C2.1 joins nothing | router, `board.py:776-777` at 0.8 mm width |
| D4 | 228.9 mm of non-ground copper on the layer meant to be the ground plane | B.Cu unique lengths: V5_HAT 53.6, HAT_3V3 34.6, SPK_P 26.7, uart2/RX 22.3, i2c3/SCL 19.9, i2s3/MCLK 12.3, uart2/TX 12.1, MICBIAS 11.8, VBAT 11.5, J5_3V3 9.6, MIC_IN 8.2, BCLK 4.4, SDA 2.0 | `via_cost` 2.0 to 4.0 (`board.py:777-793`) makes a B.Cu detour cheap; the pour is poured last (`:795`) around whatever is there |
| D5 | Two long 45° diagonals across the whole back layer | V5_HAT (10.18, 21.64) to (26.73, 5.09), **23.4 mm** at 0.8 mm, then 12.7 mm along y 5.09 to x 39.46. SPK_P (23.69, 2.47) to (13.79, 12.37), **14.0 mm**, then 10.6 mm along y 2.47. Together they fence off the servo ground (section F) | C1 and C3 placement forces the long runs; router picks B.Cu |
| D6 | Signal detours | routed ÷ straight: J5_3V3 1.88, i2s3/DIN 1.37, uart2/RX 1.28, BCLK 1.24, uart2/TX 1.17, MCLK 1.17 (3 vias), SPK_P 1.15 | placement first (C2 to C7), router second |
| D7 | Hand-laid DIN spine hugs the top board edge | i2s3/DIN on F.Cu from J1.40 up to y 29.0, west 50.3 mm to x 6.3, then down (`board.py:747-751`). uart2/RX runs the same edge lane on B.Cu at y 28.99 for 10.25 mm | the router failed DIN twice, so it was hand-routed round the outside |
| D8 | HAT_1V8 has no copper | 0 mm. TP1 is 4.53 mm and C5 8.72 mm from U1.32 | D5 in `board.py:47-58`: the 1.8 V source was never chosen, so the net was left for the router with nothing to connect to |
| D9 | BMI088 ground straps and ToF ground have no bond to the plane | U3.2/4/6/10/15 and J5.1: no stub, no via | the hand-laid stub list `board.py:706-714` names U4, C1 to C8 and nothing for U3 or J5 |
| D10 | Router output changes between runs | committed 33 vias, today 24; the hole-to-hole FAIL came and went | same `board.py` and router; the netlist changed between the two runs (I5), so this may be input drift. A same-input rerun was not done, so whether the router itself repeats is CANNOT DETERMINE |

## E. Power tracks against current

IPC-2221 external layer, 1 oz copper, the formula in `board.py:293-308`
(I = 0.048 × dT^0.44 × A^0.725, A in mil²). Recomputed here.

| track width | at dT 10 °C | at dT 20 °C |
|---|---|---|
| 0.15 mm | 0.604 A | 0.820 A |
| 0.25 mm | 0.875 A | 1.188 A |
| 0.40 mm | 1.231 A | 1.670 A |
| 0.80 mm | 2.034 A | 2.760 A |

Demand, from `research/hd1910-servo-2026-09-17/README.md` (vendor sheet, 7.4 V): rated torque
at 0.9 A per servo, stall at 2 A per servo. 15 servos: **13.5 A** all at rated torque,
**30 A** all stalled.

Width needed on 1 oz outer copper for that demand: 13.5 A needs 10.88 mm at dT 10 °C
(7.15 mm at dT 20). 30 A needs 32.74 mm (21.50 mm). On 2 oz: 5.44 mm and 16.37 mm at dT 10.

| net | rev A width | carries | verdict |
|---|---|---|---|
| VBAT | 0.8 mm, 26.6 mm F.Cu + 11.5 mm B.Cu, through **one** 0.3 mm via at (30.55, 10.18) | pack to buck and pack to servo link | FAIL for servos: 2.03 A track against 13.5 A rated. The via has 64 % of the track's copper |
| SERVO_V | 0.8 mm; not connected (D3) | all 15 servos | FAIL, 2.03 A against 13.5 A; and open |
| R1 link | one 1206 0 Ω part | all 15 servos | CANNOT DETERMINE: no file in this repo states a current rating for it. BOARD-NOTES.md already asks rev B to keep servo supply off it |
| V5_HAT | 0.8 mm, 53.6 mm B.Cu | Radxa + HAT 5 V | CANNOT DETERMINE: the Radxa's draw is unrecorded. The track (2.03 A) is below the module's own 3.4 A rating (`board.py:26-29`) |
| servo return, J3.1 | 0.15 mm F.Cu, about 7.6 mm (section F) | all 15 servos' return current | FAIL: 0.60 A against 13.5 A rated |

`board.py:612-629` states the demand as CANNOT DETERMINE and sizes for 0.8 mm because 1.0 mm
"could not thread the bottom connector row". With the HD-1910 figures above, the demand is
now known, and 0.8 mm is off by a factor of 5 to 16.

## F. Return path and ground pour islands

Measured off the B.Cu Gerber raster: 753 fill rows joined where they overlap.

- **18 separate pour islands.** Main island 1438.2 mm², touching 19 ground through-holes and
  vias. Then 41.6 mm² (holds J3.1), 32.4 mm² (under the codec, holds its four EP vias),
  7.9, 6.0 (holds J1.9), 6.0 (holds J1.14), 5.2, 5.1, 2.2, 1.3, 1.0, 0.8, 0.8, 0.8, 0.7, 0.5,
  0.15, 0.07 mm².
- **13 islands touch no ground at all.** 26.5 mm² of floating copper in total, the largest
  7.9 mm² at x 5.1 to 10.4, y 16.1 to 20.9 beside the codec.
- **Servo ground path.** J3.1 (25.85, 3.60) sits on the 41.6 mm² island (x 14.3 to 27.4,
  y 2.9 to 13.1), boxed in by the V5_HAT and SPK_P diagonals (D5). That island's only other
  ground is the C5 stub via at (16.10, 12.23). From there the path to the main plane is
  0.15 mm F.Cu: (16.26, 12.37), (16.26, 10.25), (14.85, 8.84), (12.02, 8.84), (11.67, 9.19),
  via (11.73, 9.30). About 7.6 mm of 0.15 mm track, rated 0.60 A. It runs past the codec's
  decoupling caps, so servo current would return through the audio ground.
- **Codec ground.** The 32.4 mm² island under U1 meets the plane only through the EP's four
  0.3 mm vias and U1.EP on F.Cu.
- **Radxa grounds J1.9 and J1.14** each sit on a 6.02 mm² scrap, cut off by the B.Cu tracks that
  run between the header pins (the HAT_3V3 spine at y 23.3 among them).
- **The DRC cannot see any of this.** `cecad/pcbcheck` treats the pour as connecting
  everything on its layer (its own note, log line 21), so it reports 8 GND islands.
- **No thermal relief.** Every ground pad joins the pour with solid copper
  (`ce-cad/cecad/pcbfab.py:335-341`). J1's 8 ground pins and J2.2 will be hard to hand-solder.

Cause: placement (C1 to C3) forces long power and audio runs across the board. Routing puts
them on B.Cu (D4). The pour goes in last (`board.py:795`) and fills round what is left.

## G. Connector positions against where cables arrive in the head

Frame: `out/wiring/hat-connectors.json` places the HAT mesh at world (60.0, 28.9936, 262.5546)
mm, quaternion wxyz (0.5, 0.5, -0.5, -0.5), in the MJCF world at zero pose (+x forward, +y left,
+z up). That rotation maps board +x to world -y (robot's right), board +y to world +z (up),
and the board's top face to world -x (rearward). A world point (X, Y, Z) projects to board
x = 3.5 + (28.99 - Y), y = 26.5 + (Z - 262.55). That file rates its own frame check
CANNOT DETERMINE (bounding-box agreement only). One cross-check holds: the Radxa's mesh centroid
(68.11, -0.01, 251.05) projects to board (32.5, 15.0), the exact board centre, 8.1 mm off the
face away from the top.

| cable | arrives at (world) | projects to board | rev A connector | offset in the board plane | which face |
|---|---|---|---|---|---|
| servo chain to id34 | (35.1, 18.65, 248.61) | (13.8, 12.6) | J3 (28.35, 3.6) | **17.1 mm** | top side, 24.9 mm behind |
| ToF | (81.4, 22.4, 249.1) | (10.1, 13.1) | J5 (4.5, 15.0), side entry | 5.9 mm | **Radxa side**, 21.4 mm in front; the cable has to wrap the board edge |
| speaker | (-5.42, 0.71, 249.11) | (31.8, 13.1) | J6 (37.0, 3.6) | 10.8 mm | top side, 65.4 mm behind |
| battery | from the trunk through neck_pitch, head_pitch, head_yaw, head_roll | bottom edge, board y 0 | J2 (10.2, 4.2) | lateral position CANNOT DETERMINE; the hinge origins were not read | |
| Radxa | 40-pin, board-to-board | centred under the HAT | J1, **on the top face** | | Radxa is on the **other** face |

What the published HAT does, for comparison (same file, projected; its identity verdict is
CANNOT DETERMINE):

- J4, the 40-pin header, is `"side": "bottom"`. Every connector is on the top.
- Servo EH 3-pin J13 and J14 at board (2.45, 11.55) and (7.25, 11.55), at the left short edge.
  They are 11.4 and 6.7 mm from the id34 projection. Rev A's J3 is 17.1 mm away.
- Pin 2 of J13/J14 is `+BATT`: servo power straight from the pack, like rev A's D2, with no
  0 Ω part in between.
- Pollen's pre-release mesh has its connector holes at the opposite end, board x 47.4 to 61.8.
  The same file shows the two layouts are one mirror image about board x 28.625.

For the HD-1910: each servo ships a 15 cm lead on an AMP 2.0-3P housing, pin 1 signal, 2 Vcc,
3 GND. Rev A's J3 is JST EH, pin 1 GND, 2 VDD, 3 DATA (`board.py:502`). That is a different
connector family and the reverse pin order.

## H. Silkscreen

- **Text runs off the board.** "OUR RECONSTRUCTION - NOT POLLEN'S BOARD" is 1.0 mm tall,
  anchored at (32.5, 17.5). The strokes span x 32.50 to **65.34**, 0.34 mm past the 65.0 mm
  edge at y 17.5 to 18.5. The DRC did not flag it. Cause: `board.py:648` puts the anchor at the
  board centre as if the text were centred. The plotter and Gerber writer draw it left-aligned
  from the anchor.
- **Both text lines sit under the buck module.** U2's module body covers x 40.7 to 58.5,
  y 1.85 to 22.15. The two text lines at y 17.5 to 20.7 run under it for 17.8 mm each, so
  they are hidden once the module is fitted.
- **No silk lands on a pad.** Closest: the U1 outline is 0.080 mm from 16 codec pads
  (pins 9 to 16 and 25 to 32). 24 passive pads are at 0.125 mm. The profile's
  `min_silk_to_pad_mm` is a transcribed rule, not read off JLCPCB's page
  (`out/fab/README.txt` item 1). CANNOT DETERMINE whether 0.080 mm passes.
- **The DRC circles on `top.svg` overlap the labels.** The red circles at R12/R13
  (board about x 26 to 30, y 20 to 22) sit on the "R13" label and the start of the
  "MICRODUCK ROBOT-HAT" text,
  so the plot is hard to read where the defects are.

## I. Tooling and binding defects

| # | defect | measured | cause |
|---|---|---|---|
| I1 | KiCad refuses the board file | `kicad-cli pcb drc` exit 3: `Layer 'B.Silk' ... at line 7 is not in fixed layer hash` | `ce-cad/cecad/pcbfab.py:741` writes `B.Silk` / `F.Silk`; KiCad's names are `B.SilkS` / `F.SilkS` (cause found in `notes/03-tooling-survey.md` §1; the load failure re-measured here) |
| I2 | Rev A uses the toolchain ce-pcb says was replaced | `board.py:89-93` imports `cecad.pcb`, `pcbcheck`, `pcbfab`, `pcbview`. `ce-pcb/CLAUDE.md` ("Why this is not a PCB library") says the hand-rolled IPC library, Gerber writer and A\* router were the wrong shape and KiCad's kernel replaced them | rev A predates or ignored ce-pcb |
| I3 | Build is 35 CPU minutes for a 65 × 30 mm board | 2097 s user CPU, 43 min 45 s wall | 5 autoroute calls with effort 10 to 22 passes (`board.py:776-794`), each pass re-laying the D1 duplicates |
| I4 | Reported copper totals are inflated | `describe()` prints "870 tracks (1398.04 mm)"; unique copper in the committed file is 180 segments, 564.9 mm | D1 |
| I5 | `board.py` and `netlist.py` disagree | netlist now has `hat_y1` (12 MHz oscillator) driving U1.1 MCLK, and header pin 13 not connected (`wiring/CABLES.md` row 22: "pin 13 NC; MCLK from local Y1 12 MHz"). board.py still maps MCLK to J1.13 (`:498`) and has no Y1. Result: U1.1 alone on HAT:Y1_OUT, J1.13 on no net, J5_3V3 missing from the netlist | netlist commit `47448ff` (2026-09-08) was not carried into board.py |
| I6 | The DRC passes things a person would fail | GND counted as 8 islands (section F measured 18 pour islands and 8 ground pads with no copper); silk 0.34 mm past the edge not reported | pour treated as one piece; no text-to-edge check run on board text |

## What rev B must do, from these findings

Placement first:

1. Put the buck (or the rev B supply) at the J1.2/J1.4 end (board x about 8 to 11), with
   battery in beside it.
2. Put the codec near J1.35/38/40 (board x about 50 to 57), with the speaker connector and its
   decoupling within 2 mm of the pins.
3. Put the servo bus buffer between J1.8/J1.10 (x 16 to 19) and the servo header, with the
   servo header where the chain leaves for id34 (board about (13.8, 12.6) projected).
4. Put the 40-pin socket on the Radxa face, and state which face each part is on.
5. Keep B.Cu as one ground plane: no power or signal runs longer than a short hop, and measure
   the pour islands from the Gerber, not from the DRC.

Then routing and power:

1. Size the servo path for 13.5 A rated / 30 A stall: pour or plane, 2 oz, or battery to servo
   header by wire, with no 0 Ω link and no single 0.3 mm via.
2. Give the servo return its own wide path from J3 GND straight to battery GND, away from the
   codec.
3. Route in a tool that does not duplicate segments and is judged by KiCad's own DRC
   (`notes/03-tooling-survey.md`).

## Files

- Report: `electronics/robot-hat-revb/notes/01-reva-critique.md` (this file)
- Rev A, unchanged: `electronics/robot-hat/board.py`, `out/top.svg`, `out/bottom.svg`,
  `out/fab/`
- Today's DRC log: `/tmp/hat-reva-build.log` (181 lines; not in a repo)
- Sibling note: `electronics/robot-hat-revb/notes/03-tooling-survey.md`
