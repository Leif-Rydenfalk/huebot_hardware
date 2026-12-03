# Round 2: what changed, build by build

Written 2026-09-18. Eight builds, the cap the task set. Every number here was
read from a build log or from `out/meter.json`; the logs are in the session
scratchpad and the last one's numbers are in `out/` on disk.

## The structural decision of round 2

Round 1 laid the power by hand and let the router find everything else. The
router spent 77 signal vias and 82.8 mm of the ground plane doing it, most of
it getting the I2C bus out of the header. Round 2 draws those crossings
itself:

- **The corridor** (F.Cu, y 21.5 to 23.4) carries only straight drops out of
  the header. Nothing runs east to west on F.Cu there.
- **SDA and SCL run east on B.Cu** in the 0.8 mm band under the inner pin row,
  where 40 through-hole pads already cut the plane. The layer budget exempts
  that strip, so those two 37 mm runs cost the plane nothing.
- **HAT_3V3's east trunk runs on B.Cu between the two pin rows**, 0.26 mm wide.
  The rows are 2.54 mm apart, the pads are 1.7 mm, and JLCPCB asks 0.28 mm from
  a through-hole pad to a track, which leaves 0.28 mm. 0.26 mm carries 0.90 A
  at 10 degC rise against tabled loads of about 10 mA.
- **Six nets hop the 5 V run.** The 1.5 mm run from the module to the header is
  a wall across the board at y 19.78. HAT_3V3, SDA and SCL cross it at x 9.0 to
  13.45 on their way to the ToF connector and the IMU; TXEN, TX and RX cross at
  x 15.99 to 19.8 on their way to the bus buffers. Each hop is 2.85 mm of B.Cu
  between two vias, 17.1 mm in all. That is the price of the module sitting in
  the middle of the board (skeptic S2, option 1).
- **The whole west zone and the IMU are drawn by hand.** Builds 1 to 5 reported
  "no legal path" for up to nine 3.3 V joins per build around U4, because the
  BMI088's north row reads NC, GND, 3V3, GND, NC, GND, 3V3 on a 0.5 mm pitch: a
  via of its own for each ground pin leaves 0.4 mm between the via pads and the
  3.3 V pin between them needs 0.45 mm to escape.

## The eight builds

Counts read out of each build's own meter table (the drc rows, errors only).

| build | what changed | DRC errors | unrouted | meter |
|---|---|---|---|---|
| 1 | lanes, hops, hand-laid trunk, new meter rows | 25 | 2 | FAIL |
| 2 | 0.5 mm vias dropped, router costs raised, feed rooms | 31 | 8 | FAIL |
| 3 | U4 moved south, west lanes laid by hand | 28 | 18 | FAIL |
| 4 | every codec-zone part fixed by hand, fan-out 0.35 mm | 30 | 11 | FAIL |
| 5 | codec south row moved 1.0 mm clear of the escapes | 15 | 9 | FAIL |
| 6 | codec shifted 0.05 mm onto the router's 0.1 mm grid | 12 | 8 | FAIL |
| 7 | I2C lane exits moved off the trunk, C6 re-paired | 7 | 7 | FAIL |
| 8 | B.Cu costs x4, silkscreen minimums, island stitching | 14 | 6 | FAIL |

Build 7 has the fewest DRC errors and build 8 the fewest unrouted items and the
most meter rows passing. Build 8 is what is on disk, because raising the plane's
cost is the change that answers the review's biggest finding, and because it is
the build whose `gnd_via`, `class_width` and `silk` rows turned.

## What the last build measures

Row by row in `out/meter.md`. PASS: placement/outline, placement/courtyards,
power_width, gnd_via, class_width, via_current/V5-lane. CANNOT DETERMINE:
decoupling (all 12 within 3.0 mm, no datasheet distance to cite), silk (34
references on the assembly drawing rather than the silkscreen), via_dangling.
FAIL: unrouted 6, four KiCad error types (14 errors), pour_islands 3,
layer_budget 99.16 mm, detour 3.77.

## What is still wrong, and what each one needs

1. **14 KiCad errors, 6 unrouted items.** Nine of the errors are the router
   putting its own copper or a via on top of another net's: MICBIAS on
   AVDD_3V3, GND on HAT_3V3, HAT_3V3 on SDA, WCLK crossing DOUT. That is a
   defect in `cepcb.routeplan`, not in this board: the obstacle maps are built
   per class and something it adds after that is not seen. It needs a test in
   ce-pcb that routes two nets through one corridor and asserts KiCad reports
   no short.
2. **J2 and C15 courtyards overlap by a fraction of a millimetre.** C15 sits at
   (50.0, 5.0) and J2's wire-pad courtyard reaches x 49.73. Moving C15 to
   x 50.3 fixes it and needs one build.
3. **99.16 mm of signal copper on the plane against 30 mm.** 17.1 mm is the six
   structural hops. The rest is the router's short hops in the bus zone and the
   codec zone, about 40 of them. Cutting it needs either a third signal layer
   (a 4-layer board) or a floorplan where the 5 V run does not cross the middle
   (skeptic S2, option 2: an on-board buck under the shelf).
4. **detour 3.77 on MIC_RAW, 3.22 on SPK_N, 2.5 on HAT_1V8.** J6 is on the
   right edge, the codec's microphone and speaker pins are on its west and
   south faces, and the band below the codec is full of the decoupling it
   needs. The four audio nets go round. This is a floorplan question and the
   answer is probably J6 on the bottom edge with the feed wires moved, which
   moves C1 and F1 as well.
5. **3 pour islands on B.Cu.** Two pieces of 5.97 mm2 between the header's pin
   rows, cut off by the 3.3 V trunk. `stitch_islands` found no legal via spot
   inside either. They are inert copper, not a return path, and the honest fix
   is to end the trunk short of them or to widen the gap it leaves.
6. **13 fitted BOM lines have no part number.** BOM-NOTES.txt lists them. The
   feed connector, the AMP CT servo headers, the 2x20 socket, the fuse, the
   tantalum, the two 1206 capacitors and the 12 ohm and 2.2 k resistors are all
   still to be sourced, and the D30V30F5 is a Pololu part that LCSC does not
   carry.
