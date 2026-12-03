# Huebot self-charging dock v0.1.2

Leif 2026-10-29 00:56 CST (goal lead-10281850-942): "Some sort of automatic charging kit for the Microduck, so that it
can charge itself and discharge itself". The robot walks onto the dock when its battery is low, charges, and walks off
when it is full or told to.

Status: **CAD done and inspected, plates sliced and validated for the office H2D, tag finder and robot wiring coded and
tested (rendered frames, socket round trips). Not printed or tried on the robot yet.**

![docked](out/inspect-docked/sheet.png)

## How it works

- **Contacts: the feet.** The sole is a curved TPU rocker that touches the floor along a strip about 4 x 25 mm
  (measured on `microduck-sole-left.stl`), so a pin aimed at one spot would miss. Instead each foot lands on a big flush
  brass plate (66 x 56 mm), and a strip of conductive-adhesive copper tape on the sole carries the current. The robot's
  own weight is the contact force: no springs. Left plate +12 V, right plate GND.
- **Guidance: a funnel.** A 244 mm mouth narrows to the stance width (6.7 mm clearance outside each foot). A centre rail
  with a wedge nose splits the feet. A low toe stop (10 mm) ends the walk. From 60 mm up the legs and trunk reach 23-34 mm
  ahead of the toes, so the tower sits 40 mm behind the toe stop and nothing of the robot touches it
  (checked: 655,915 robot vertices of `huey-v071.glb` against every dock solid, 0 inside; only the heel foot-contact
  switches touch the floor, as they do on any floor).
- **Finding it: an AprilTag.** tag36h11 id 0, 50 mm, in the recess on the tower, centre 125 mm up, so the camera
  (262 mm up) keeps it in view on the approach. The last 20 cm are blind and straight; the funnel takes up the error.
- **Charging: on the robot.** The dock is only a fused 12 V supply. On the robot a TP5100 2S board (8.4 V CC/CV, 1 A)
  sits behind an SS34 diode, so the feet never carry battery voltage and a robot that steps on backwards just gets nothing.
  It charges the pack before the power switch, so it charges with the robot off too.
- **Knowing it is docked:** the bus volts the servos already report step up by about 0.3 V when the charger starts. An
  optional sense lead (charger input through 100k/15k into a UNO Q analog pin) makes it instant and certain.

## Behavior (Rust)

Crate `dock` in [[repo:huey-robotd]] (`dock/src/lib.rs`), a pure state machine robotd ticks in its control loop, like
`odometry`: Idle -> Search (turn until the tag shows) -> Approach (walk to a point 30 cm in front of the docked spot) ->
Align (face down the funnel, within 3° and 15 mm) -> Enter (walk in at 0.06 until charging, 40 cm limit) -> Docked ->
Leave (back off 30 cm) -> Idle. A missed entry backs out and tries again, three times, then Failed. Goes home below 6.9 V
or on `go_charge`; leaves after 10 min at 8.3 V or on `leave`. 6 tests pass (`cargo test -p dock`), with a simulated
robot docking from 0.9 m off axis facing away, with and without the sense lead.

Wired end to end in [[repo:huey-robotd]] behind `[dock] enabled = true` in `/etc/robot/robotd.toml` (off by default,
`hz` 4):

- **Finding the tag:** crate `dock-tag`, pure Rust (kornia-apriltag). It takes the luma plane of the camera frame,
  solves the tag pose, and levels it by the tag's own up axis, so the head's pitch and the camera's quarter-turn mount
  need no calibration. 8 tests on rendered frames: pitch 8-18°, roll -87..178°, off axis, another tag id, a blank
  frame, and the staging point via `dock::DockGeom`. Tolerances: 15 mm position, 4° yaw.
- **mediad** runs it as a thread on the camera tee (like the duck detector) and answers `media.dock` on
  `/run/mediad/media.sock` with the latest fix and its age.
- **robotd** polls `media.dock`, ticks `dock::Dock` in the control loop only while the robot is up and walking, and
  sends its twist through the same safety gate as the pad. A person driving with the pad always wins.

## v0.1.2 (print-fit fixes, 2026-10-30, foreman/lead.cad)

cad-inspect and mesh checks on v0.1.1 found three defects. v0.1.1 in `out/` is left as released; v0.1.2 is in
`iterations/v0.1.2/out/`. The back cover is unchanged (use `out/back-cover*.stl`).

| part | v0.1.1 defect (measured) | v0.1.2 fix |
|---|---|---|
| charger cradle | 2 solids, not watertight: the 28.4 x 2 x 2 centre rib floats on a seat cut 0.01 below the 1.6 floor and 0.01 into the side walls (2 non-manifold edges; plate 2 embeds it that way) | slivers filled, rib fused into the floor: 1 watertight solid, 0 overhangs |
| dock | the two M3 cover bosses (D shape, Z 80..90, 10 mm out from the side wall) start on a flat 76 mm² ledge over air (175 mm² downward faces at Z 80; farm A10: 5.92 mm over air at layer 401) | 45° gusset under each boss, tangent to the R5 boss face (from Z 72.5 on the wall) |
| dock | brass pockets exactly 66.0 x 56.0, the same size as the hand-cut 66 x 56 sheet: zero clearance | pockets 66.6 x 56.6 (X -36.3..30.3, \|Y\| 17.7..74.3), still 0.6 deep |

Checked and fine: one watertight solid per part, thin walls >= 1.2 mm (tower side wall at the cover rebate 1.2, cradle
walls/floor 1.6, cover 2.4), wire holes Ø3.2 at (22, ±46) and Ø4 at (79, ±46), cover holes match the bosses
(±54.6, Z 85), cradle seat 32.4 x 17.4 x 6.0 deep with 8 mm wire slots at both ends. Overhangs left: 2.4 mm roof lip
over the cover rebate, Ø2.6 pilot and Ø10.5 bumper and 4 mm channel bridges, 0.6 mm under the toe stop's R2 bottom
rounds. Inspect sheets: `iterations/v0.1.2/out/inspect-dock/` (cuts X 77 through the gussets, Y 46 through a pocket),
`inspect-cradle/`, `inspect-cover-cradle-plate/`.

**Print-ready (2026-10-30).** v0.1.2 sliced on Debian with Bambu Studio (`ce-slice slice <stl> --printer H2D --material PLA --brim --json`):
`dock.stl` Success, 211 g, fits 237 x 244 on the 300 x 320 plate; `cover-cradle-plate.stl` Success, 47 g (v0.1.1 was
229 g + 48 g). Pose as is: dock flat side down, cover flat, cradle open side up; PLA with a brim. The H2D plates in
`out/print/` are still the v0.1.1 ones; print from the v0.1.2 STLs.

TP5100 cradle seat (v0.1.2, measured): **32.4 x 17.4 x 6.0 mm** pocket. The board size is not on a datasheet we hold;
check one board against it before gluing the cradle in.

## Files

| part | file | print |
|---|---|---|
| dock (one piece: floor, funnel, rail, toe stop, tower) | `out/dock.stl` / `.step`, 237 x 244 x 170 mm | PLA, flat side down, tower up. Brim 5 mm. 0.2 mm, 3 walls, 15 % gyroid. Fits a 256 bed. |
| back cover (DC jack, LED) | `out/back-cover.stl` / `.step` | PLA, lay flat. Brim. |
| charger cradle (robot, holds TP5100 + diode) | `out/charger-cradle.stl` / `.step` | PLA, as is. Brim. |

Sliced for the office H2D "H2D AMS HT" (serial 0947BJ610900152, Trouble Maker Shenzhen) by the farm's own slicer
(`scheduler.platego.do_slice`: meshfix, the machine's live nozzle pair LEFT 0.4 / RIGHT 0.6, Bambu PLA Basic, 0.20 mm
Standard, the farm's PLA brim outer_only 6 mm, SAFE first layers), 2026-10-29. `scheduler.validate` PASS on both
(M4/M5/A5/A8 CANNOT DETERMINE: the printer refused the farm's LAN login, so no live nozzle/AMS report). Logs next to
the plates. Copies on the MacBook in `~/drive/prints/charge-dock/`.

| plate | file | time | PLA |
|---|---|---|---|
| 1: dock | `out/print/dock-h2d.gcode.3mf` | 5 h 29 min | 212 g |
| 2: back cover (laid flat) + charger cradle, one STL `out/cover-cradle-plate.stl` | `out/print/cover-cradle-h2d.gcode.3mf` | 1 h 25 min | 48 g |

Source: the STEP/STL come from a CadQuery 2.8 prototype run (`~/.local/share/charge-dock/charge_dock.py` on debian,
kept out of the repo: new code here is typed Rust). The dimensions below are the source of truth until the dock is a
`cad.solid` Part (open item 5). Inspection sheets (10 views + 2 cuts each, all read):
`out/inspect-dock/`, `out/inspect-dock-tower/` (v0.1.1 roof wedge, cut at X 77), `out/inspect-docked/` (with the robot standing in it), `out/inspect-cradle/`.

### Dimensions (mm, docked-robot frame: origin on the floor between the feet, +X the way it walks in)

| what | value |
|---|---|
| floor | X -150 .. 87, 5 thick; entry ramp 5 over 35 (8°) |
| funnel | inner half-width 118 at the mouth to 77 at X -60, walls 4 thick, 12 high |
| straight walls | inner face Y ±77, X -60 .. 40, 4 thick, 16 high |
| centre rail | 30 wide, 12 high, wedge nose X -75 .. -45, runs to the toe stop; 1.5 top chamfer |
| toe stop | X 34 .. 40, 10 high, wall to wall (toes at X 27 when docked) |
| brass plate pockets | X -36 .. 30, \|Y\| 18 .. 74, 0.6 deep; Ø3.2 wire hole at (22, ±46) |
| wire channels (underside) | 4 wide, 2.5 deep, (22, ±46) to (79, ±46), Ø4 up into the tower |
| tower | X 67 .. 87, Y ±62, 170 high, 2.4 walls, open back with a 1.2 rebate for the 2.4 cover; 2 M3 bosses at Z 85; 45° wedge under the roof off the front wall (v0.1.1: v0.1.0's roof printed over air, farm validate L5) |
| tag recess | 56 x 56 x 0.8 on the tower front, centre Z 125 |
| back cover | Ø8.2 DC jack and Ø3.2 LED, 18 above the cover's lower edge |
| bumpers | 4 x Ø10.5 x 1 underside |
| feet (huey-v071) | sole 54 x 41, centres (0, ±49.8), inner edge ±29.3, outer ±70.3 |

## BOM (one dock + one robot kit)

Prices are typical single-unit AliExpress/LCSC prices, not quotes.

| # | part | qty | est. USD, line |
|---|---|---:|---:|
| | **dock** | | |
| 1 | PLA, dock + cover (about 200 g printed) | 1 | 4.00 |
| 2 | 12 V 2 A wall adapter, 5.5 x 2.1 barrel, CE/UL | 1 | 6.00 |
| 3 | DC jack 5.5 x 2.1, panel mount M8 | 1 | 0.40 |
| 4 | PTC fuse 1.1 A hold, radial (RXEF110 or equal), in the + line | 1 | 0.15 |
| 5 | brass sheet 0.5 mm, cut to 66 x 56 mm (one 100 x 200 sheet makes 4) | 2 | 2.50 |
| 6 | 3 mm green LED + 1k resistor (power on) | 1 | 0.10 |
| 7 | 22 AWG wire, red + black, 0.4 m | 1 | 0.30 |
| 8 | silicone bumper 10 mm | 4 | 0.40 |
| 9 | M3 x 8 self-tapping screw (cover) | 2 | 0.05 |
| 10 | AprilTag tag36h11 id 0, 50 mm, printed on matte sticker paper | 1 | 0.05 |
| | **robot** | | |
| 11 | TP5100 charger board, set to 2S (8.4 V), 1 A | 1 | 1.50 |
| 12 | SS34 Schottky diode | 1 | 0.05 |
| 13 | copper foil tape, conductive adhesive, 25 mm (about 0.1 m per robot) | 1 | 0.30 |
| 14 | 26 AWG silicone wire, 0.5 m per leg | 2 | 0.40 |
| 15 | XT30 pass-through pigtail with tap (pack side of the switch) | 1 | 1.00 |
| 16 | 100k + 15k resistors (optional sense lead) | 1 | 0.02 |
| 17 | PLA charger cradle (3 g) + VHB pad | 1 | 0.15 |
| | **total** (dock 13.95 + robot 3.42) | | **17.37** |

## Wiring

Dock: jack + -> PTC fuse -> left plate (solder to the plate's underside, wire down the hole and along the floor channel
into the tower); jack - -> right plate; LED + 1k across the jack.
Robot: left sole tape -> 26 AWG up the left leg beside the foot-contact lead -> SS34 anode, cathode -> TP5100 IN+;
right sole tape -> TP5100 IN-. TP5100 BAT+/BAT- -> pack + / pack - through the XT30 tap. Keep the tape off the heel
foot-contact switch.

## Open (in order)

1. Print the dock and one cradle; tape one pair of soles; check the policy still walks on copper tape (grip) and that
   tape lasts (it is a consumable in v0.1; v0.2 is a sole with a brass insert).
2. Find room for the cradle in the trunk next to the pack (not checked in CAD yet) and a free analog pin for the sense lead.
3. On the robot: set `[dock] enabled = true`, stick the tag, check `media.dock` ranges it (`range` vs a tape
   measure), then a supervised dock from 1 m.
4. Measure: bus-volt step on the real charger, and whether the TP5100 terminates with the robot's idle load on it.
5. Port the dock and cradle to `cad.solid` Parts (typed Rust kernel; needs leif-desk, unreachable 2026-10-29).
