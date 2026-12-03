# Head board rev B, round 5: the connections are made, and the north approach is drawn

Every number here was read out of `out/` after the build that produced it, or
out of the `.kicad_pcb` with a parser that uses no ce-pcb code. The build logs
are in the session scratchpad, one file per attempt.

## The headline

| | round 4 | round 5 |
|---|---|---|
| unrouted connections | **4** | **0** |
| KiCad DRC errors | 0 | **0** |
| KiCad DRC warnings | 2 `track_dangling` | **0, of any severity** |
| copper the gate refused to lay | 2 refusals | **0** |
| copper audit conflicts | 2 at the rule | **0** |
| `class_width` | PASS | PASS |
| `place/room` | FAIL (J5, U2) | CANNOT DETERMINE (F1's height) |
| `silk` | CANNOT DETERMINE, 1 label on another part | CANNOT DETERMINE, 0 |
| vias | 159 | 148 |
| copper | 826.9 mm | 890.3 mm |
| B.Cu non-plane | 99.26 mm | 104.57 mm |
| worst detour | 3.59x (SPK_P) | 3.19x (MICBIAS) |
| `copper_fingerprint` | PASS | PASS `b19fc3aac6502421` |

The four joins that had been open since round 1 are closed: `i2s3/WCLK`,
`AVDD_3V3`, `AIC_RESET` and `BMI_SDO2`. Three rows still FAIL and each one is
the same decision, named below.

## Why the router could never have closed those four joins

**A 0.6 mm via does not fit a 0.5 mm pitch.** From a via's centre to the next
track's centre needs 0.30 (via radius) + 0.20 (clearance) + 0.075 (half a
0.15 mm track) = **0.575 mm**. The codec's north row carries DOUT at x 53.0,
DIN at 53.5, WCLK at 54.0 and BCLK at 54.5. Whichever net changes layer first
covers its neighbours' escapes, and rounds 1 to 4 let the router pick: it put
`i2s3/DIN`'s via at (53.80, 17.40), which covers x 53.50 to 54.10, straight
across `i2s3/WCLK`'s only way out of pad 3. WCLK then shipped with **zero
copper** four rounds running, and round 4's join closer measured 5784
candidates, every one a breach, because there was nothing left to measure.

**The header's own pin row is the second wall.** J1's inner row has 1.70 mm
pads at x 51.55, 54.09 and 56.63. Keeping JLCPCB's 0.28 mm from a
through-hole pad, F.Cu can pass that row only at **x 52.82** and **x 55.36**
(0.345 mm each side) or east of 57.76. Two channels, four nets.

So round 5 draws the whole approach instead of searching for it:

1. **A spread comb.** The four tracks leave their pads straight, turn outward
   at y 17.40 and reach y 18.90 on a 0.9 to 1.2 mm pitch, which has room for
   a via. Nothing changes layer inside the pin row.
2. **Three named crossings, one per net that has to cross.** WCLK hops on
   B.Cu at y 19.60 (2.8 mm), BCLK at y 22.30 (4.8 mm, under the 3.3 V trunk's
   exit at x 50.28 and under DOUT's channel), DIN at y 21.00 (1.2 mm, under
   BCLK's descent). DOUT crosses nothing and is F.Cu end to end.
3. **`HAT:Y1_OUT` drawn too**, out from under BCLK's diagonal and straight
   into Y1 pad 3, so the oscillator's output is not in the comb's way.

`out/top.png` shows the result: four parallel lanes from the header to an
ordered fan, where round 4 had a knot of eight vias.

## The other three joins, and what each one actually was

**`AVDD_3V3` (pin 18).** Round 4 called this "a pin nothing can reach". It was
not: `MICBIAS` crossed its only approach at (51.80, 9.70) first. Drawn, the
rail is two stubs south out of the pin row, a straight 2.40 mm trunk along the
decoupling caps' own pad row at y 8.78, and pin 25 east into C8.

One real crossing survives measurement. C11 sits at x 51.30 and the trunk
starts at C12 (54.90); between them are R8 and R9, whose pads occupy y 8.49 to
9.13, and the speaker pins 19 and 20 run straight south into them. Above 9.13
the rail cuts the speaker pins; below 8.49 it cuts their pads. **3.10 mm of
B.Cu at y 9.65** crosses under both, with a via at each end sitting on the
F.Cu piece it joins. Build 12 of this round shipped that join open because the
crossing was not there yet.

**`AIC_RESET` (pin 31).** The east 0402 column was 0.09 mm from the codec's
east escapes. The pins fan out to x 56.48; a pad edge at 56.57 leaves 0.09 mm
against a 0.15 mm rule, so pin 31's escape could not be laid at all and the
reset net shipped open for four rounds. U5's courtyard ends at 56.38 and J6's
starts at 58.755, which is 2.375 mm for two 0.94 mm courtyards: **C8, C19 and
C13 moved to x 57.02 and R14 and C17 to x 58.13**, leaving 0.18, 0.18 and
0.155 mm. Pin 31 then reaches C19 in 1.37 mm and R14 in another 1.15 mm.

**`BMI_SDO2` (U4 pin 10).** The SDA and SCL vias took the only corridor
first, and 5800 join-closer candidates measured a breach. R16 stays where it
is — every other spot was measured and refused: south of U4 the 1.30 mm band
between H1's courtyard (top 6.45) and U4's (bottom 7.75) is taken by C7 and by
C7's own ground via, and east of U4 the whole of x 6.50-12.80, y 0.50-8.80 is
J3's courtyard. What was missing was **order**: the strap is drawn in
`lay_copper()` now, before the router, and the SDA and SCL vias have to dodge
it instead of the other way round. 3.57 mm of copper for a 2.09 mm need.

That reordering broke something else and the build said so: C7's ground via
search walked east only, 1.12 to 1.62 mm, and the whole ladder is inside the
new strap's path. The search is two-dimensional now, east then south, and it
clears the 3.3 V diagonal at y 6.15 by 0.50 mm and H1's 2.7 mm hole by the
0.25 mm hole rule.

## The tooling this round added, and the bugs its own tests found

### `tidy_vias(b, plan)` — every via the board does not use, or drills twice

Two real fab defects, **neither of them a KiCad error**:

* `hole_to_hole ... actual 0.0000 mm`: two `i2c3/SCL` vias at (49.800, 17.300)
  and (49.900, 17.100), 0.224 mm apart, with 0.3 mm drills. The board house
  drills one hole through both. KiCad grades it a **warning**, so a build that
  counts only errors ships it.
* `via_dangling`: the `i2c3/SDA` hop via with the B.Cu lane on one side and
  nothing on the other, because the router took SDA elsewhere after the lane
  was laid. A barrel that goes nowhere is a hole the board house charges for.

Every removal is checked by re-reading the net's copper pieces, and a via
whose removal opens a join is **put back**. It found three of its own bugs
before the board did:

1. **It removed 55 vias, 53 of them the ground stitching.** A stitching via
   touches no track on purpose: it reaches the pour through the zone fill. The
   F.Cu ground fill then came apart and `unrouted` went 0 to 1 with
   `Zone [GND] on F.Cu / Zone [GND] on F.Cu`. A poured net's via is used by
   the pour, so only non-plane nets are tested.
2. **It removed a deliberate 5 V barrel.** The test looked at segment
   endpoints, and the 1.5 mm F.Cu run passes straight *through* the third via
   of the lane beside H3 on its way from (6.985, 23.35) to (6.985, 19.78), so
   no endpoint is near it. That via carries 0.74 A. The test measures
   point-to-segment distance now.
3. **Removing a via orphans a track, and pruning a track orphans a via.**
   Taking out the dead SDA barrel left its 0.55 mm B.Cu stub ending in
   nothing; taking out that stub left a `uart2/RX` via single-sided. The tidy
   and the prune run twice, and a guard compares the net's open joins before
   and after the pair. **When that guard fires it becomes a meter row**,
   because build 18's cleanup broke the board silently: it removed the dead
   SDA barrel, the prune took the whole east B.Cu lane with it in three
   segments, and the net came apart.

### `polarity_mark(b, plus_pin, minus_pin)` — DESIGN.md R5's `+`, measured

Round 4 shipped no silk mark at all and the report did not say so. The first
version of this typed (45.10, 2.30), the middle of the 2.20 mm gap between
J2's two wire pads. `place_refs()` then put J2's own reference in the same
place — it cannot see a board-level text, only footprint silk — and KiCad
reported `silk_overlap: Reference field of J2 / PCB text '+'`.

So the mark goes down **after** every reference and its box is measured
against every pad, hole and visible silk item on the front, nearest the pin it
marks first, and it must stay closer to the plus pad than to the minus pad or
it marks nothing. It lands at **(45.20, 2.30), 2.20 mm from J2 pad 1 and
2.60 mm from pad 2**, with box gaps of 0.156 and 0.556 mm.

**J2's own reference is hidden to make room, on purpose.** There is 1.10 mm of
legend space between those pads clear of both pads' copper, and one 1.0 mm
glyph fills it. Getting the battery the right way round is what a person needs
to read there; which of two bare pads is called J2 is on F.Fab and in the
assembly drawing, like 35 other references on this board.

### A measurement bug in `cepcb.meter`, found by this board and fixed with a break

`rows_silk` compared every reference against every courtyard **on either
side**, and reported `Y1 on J1` — where J1 is the 2x20 socket on the *bottom*
and the top face above it is empty. A label on F.Silkscreen over a back-side
part is printed on bare laminate; there is nothing there to hide it. The
courtyard map carries the side now, and `cepcb/meter.py`'s self-test has a
**fourteenth break that must NOT fire**: `silkside` moves C1's reference on
top of a part placed on the back and asserts the row reads
`printed on another part: none`. A check that cannot tell a real overlap from
a harmless one is not a check. `bin/pcb cepcb/meter.py --self-test` exits 0
with 14 breaks caught and that one clean.

## Two rooms that were never declared, and one that was too big

`place/room FAIL: J5 4.3 mm in 0.0 mm room; U2 1.6 mm in 0.0 mm room` did not
mean the head is 0 mm above them. It meant two different things:

* **The head's room above y 16 was never declared.** `ROOMS` stopped at
  y 16, so the only rooms those parts could hit were the 0.0 mm copper
  corridors. Thirteen rows are declared now, every number a cell row of
  `notes/head_clearance_check.py`: 46, 52, 61 and 46 mm over y 16-18; 44 over
  y 18-20; 35 over y 20-22; and so on to the board edge.
* **One keep-clear rectangle covered the part the copper ends on.** The west
  band started at x 6.00, and J5's courtyard runs from x 0.65 to 8.45 — J5 is
  where the three lanes terminate. It is two rectangles now, from x 8.55
  (0.10 mm clear of J5's courtyard and of the 0.40 mm 3.3 V drop at x 9.00)
  and from y 17.75 for the eastern half (0.15 mm clear of U2, which moved
  0.15 mm south).

`F1 in 12.0 mm room, height undeclared` is the row that is left, and it stays
CANNOT DETERMINE: no fetched Littelfuse drawing for the 1812L260/16 states a
height, and a number nobody measured is not a fact.

## The fourteen build attempts, and what each measured

| build | change | unrouted | KiCad errors | KiCad warnings |
|---|---|---|---|---|
| 12 | the spread comb, three named crossings, AVDD, AIC_RESET, SDO2, the rooms, the east column | 1 | 0 | 9 `track_dangling` |
| 13 | AVDD's B.Cu crossing; the speaker pins drawn; the comb no longer stubs a hand-laid net | **0** | 0 | 2 |
| 14 | the via tidy — which removed 53 stitching vias and broke the pour | 1 | 0 | 1 |
| 15 | plane nets exempt from the "goes nowhere" test | 0 | 0 | 1 `via_dangling` |
| 16 | point-to-segment, so the 5 V barrel survives | 0 | 0 | 1 `track_dangling` |
| 17 | MIC_RAW's lane at y 7.00 — which is the 3.3 V rail's only way south | 1 | 0 | 1 |
| 18 | MIC_RAW moved to y 3.70, south of U6; the tidy guard | 1 | 0 | 0 |
| 19 | SDA and SCL drawn to the codec; SDA's hop moved south of BCLK's lane | **0** | 0 | 2 |
| 20, 21 | crashes in the new `polarity_mark` (`PCB_SHAPE` has no `IsVisible`, `Board` has no `_w`) | — | — | — |
| 22 | the B.Cu price back to 40; the tidy twice | **0** | **0** | **0** |
| 23 | the fingerprint recorded; J2's reference hidden too early | 0 | 0 | 0 |
| 24 | J2's reference hidden after `place_refs` | 0 | 0 | 0 |
| 25 | the `+` measured on bounding boxes that carry their own margins | **0** | **0** | **0** |

Builds 22, 23, 24 and 25 all printed `b19fc3aac6502421`, so four consecutive
runs produced the same copper and `reproducible/routing` is PASS by
measurement rather than by assertion.

**The two experiments that measured worse, and are worth writing down.**

*Raising the router's price for B.Cu and for a via from 40 to 110* (build 13
to 21). The point was R17's 30 mm budget. It moved the total from 99.26 mm to
103.75 mm — nothing — because most of those hops are the only way past the
header, and it cost `uart2/RX` **84.9 mm of copper for an 18.9 mm need**, a
4.5x detour, because the router would rather walk round the board than pay for
a barrel. Back at 40.

*A 5.0 mm search radius for the silkscreen references* (build 13). The point
was to place more than 21 of 56. It placed **fewer**: 17, with Y1's label on
top of J1. `place_refs()` works through the parts in sorted order, so a wider
search lets an early part take a distant spot a later part then cannot use,
and a label 5 mm from its own 0402 is not a label anyway. Back at 3.0 mm.

## What is still wrong

**1. The ground plane is in 3 pieces and B.Cu carries 104.57 mm of signal
copper against R17's 30 mm.** About 32 mm of that is drawn on purpose and
named net by net in R17's table; about 73 mm is the router. The two small
pieces are 5.97 mm2 strips between the header's pin rows, cut off by the SDA
and SCL lanes that run there on purpose, and each holds a through-hole ground
pad. **A 4-layer board turns both rows green together and nothing else on this
floorplan will.** That is the decision skeptic S2 named and the operator has not made.

**2. Four nets detour more than 2x their pads' minimum spanning tree.**
Measured: `MICBIAS` 40.3 mm for 12.6 (3.19x), `HAT_1V8` 39.1 for 14.0 (2.80x),
`SPK_N` 28.5 for 11.7 (2.43x), `DATA_BUF` 22.2 for 10.3 (2.15x),
`i2c3/SDA` 137.1 for 64.2 (2.13x), `MIC_RAW` 30.5 for 15.0 (2.03x).

`MIC_RAW` was 47.8 mm before round 5 drew it along the south edge at y 3.70,
0.50 mm above C14's pads and 0.25 mm below U6 pins 3 and 4. **That lane is one
track wide and MICBIAS cannot have it too**: the channel above U6 is 0.92 mm
between U6's pads and the decoupling row, and a second 0.2 mm track needs
0.40 mm of it on either side. So MICBIAS goes round, and 3.19x is what that
costs.

**The floorplan reason, measured, for rev C.** The codec's I2S pins face the
header (north) and its microphone pins are therefore on the WEST column,
while the audio connector J6 is at the EAST edge, 8.5 mm away, with the
oscillator between them. Two of the three microphone nets must cross the part
either way. Rotating U5 90 degrees would put the I2S pins on the west column,
facing 7 mm of open board, and the speaker pins on the east column facing J6 —
which is where `SPK_N`'s 2.43x and `MICBIAS`'s 3.19x come from. That is a
floorplan change, not a routing change, and it is the first thing to try in
rev C.

**3. Fourteen fitted BOM lines carry no orderable part number.** Unchanged
from round 4 and listed by name in `out/fab/BOM-NOTES.txt`.

**4. 36 of 56 references have no readable silkscreen spot.** A 65 x 30 mm
board with 56 parts and a 40-pin socket over a third of it does not have room
for 56 legible 1.0 mm references, which is JLCPCB's own legend minimum. They
are on F.Fab and in `out/assembly-top.svg`, which `ORDER-NOTES.txt` names.
Both alternatives were measured: 3.0 mm places 20, 5.0 mm places 17.

**5. Twelve decoupling distances are inside a 3.0 mm limit that no fetched
datasheet states.** Our practice, unchanged.
