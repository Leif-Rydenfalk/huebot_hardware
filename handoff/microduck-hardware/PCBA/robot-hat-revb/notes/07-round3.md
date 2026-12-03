# Round 3: the copper gets a gate

Written 2026-09-18. Every number here was read from a build log, from
`out/meter.json`, from `out/drc.json` or from a command printed beside it.

## What round 2 got wrong, and where

The checker's first item was to close five opens and its third and fourth were
thirteen clearance, shorting and crossing errors. Round 2's own note blamed
`cepcb.routeplan`: "the obstacle maps are built per class and something it adds
after that is not seen."

That was half right, and the half it got wrong is the interesting half.

`ce-pcb/cepcb/clearaudit.py`, written this round, measures every piece of
copper on a board against every other net's copper with exact geometry and no
grid. Run on the committed round 2 board it found 24 conflicts. Run on the
board again after `lay_copper()` and before the router, it found **10 of them
already there**. The router had not run yet.

| where | pieces | what |
|---|---|---|
| hand-typed in `lay_copper()` | 8 of 10 | the west lane stack, the IMU's flanking via, the 3.3 V diagonal at C7 |
| `plan.bridge()` hops | 2 of 10 | the HAT_3V3 hop's via 0.100 mm inside the SDA lane |

The router was never the problem. The problem was that `Board.track()` and
`Board.via()` measure nothing, `bridge()` measures nothing, and a design that
draws its own trunks -- this one has 104 such pieces -- was trusted because a
person typed the numbers.

## The tooling

### `cepcb/clearaudit.py`, `bin/clearaudit`

One gate every piece of copper passes through, whichever function proposes it.

```bash
bin/pcb bin/clearaudit out/microduck_head_board_revb.kicad_pcb --limit 60
bin/pcb bin/clearaudit --self-test        # 11 rows, exit 0
bin/pcb tests/test_clearaudit.py          # the corridor case and the hop case
```

- `conflicts(board)` returns every pair of copper objects on a shared layer
  whose edge-to-edge distance is below the rule KiCad applies: the larger of
  the two netclass clearances, read from the same `_rules` the `.kicad_pro` is
  written from. Hole-to-copper and hole-to-hole are separate rows with their
  own minimums.
- `CopperGate` measures a track or a via **before** it is laid.
  `because("...")` sets the reason for a block so 30 pieces state it once.
  Loose mode records every breach and lays the copper anyway, so one build
  names every bad coordinate; strict mode raises.
- `probe_track()` / `probe_via()` measure without laying, and `find()` walks a
  list of candidates and returns the first that breaches nothing, or the last
  one's measurement so a failure says why.
- `RoutePlan.audit()` measures the finished board, after every stage.
- `RoutePlan.bridge(gate=...)` puts a hop through the gate.

Three defects it found in itself before it found any in the board, each now a
comment in the code:

1. `_seg_seg_dist` wrapped `routeplan._seg_seg` in `if _seg_seg(...): return
   0.0`. That function already returns 0.0 for a crossing and the distance
   otherwise, so the wrapper was inverted and every parallel pair measured as a
   short. The self-test's `break track-track` reported -0.2500 where
   0.5 - 0.125 - 0.125 = 0.2500 was expected.
2. A pad and its own drill were judged by net. The Pololu module's EN and PG
   pads carry no net, so both sides read "" and every one of them conflicted
   with its own hole: 42 of the first run's 68 rows. `_same_conductor()` now
   judges by identity.
3. KiCad's `Pad.GetEffectivePolygon()` approximates arcs with chords that lie
   INSIDE the true outline, bounded by ARC_HIGH_DEF = 0.005 mm. This module
   reported the 3.3 V diagonal clear of C7 pad 2 while KiCad reported
   0.1483 mm against 0.1500 mm, a 0.0017 mm disagreement inside that bound.
   Every polygon side of a pair now adds its own 0.005 mm to the required
   distance, so this module is never more generous than KiCad.

### `cepcb/meter.py`: the courtyard row tested the wrong thing

`placement/courtyards` intersected the two courtyard polygons and failed on
area. Two courtyards that touch along an edge intersect in **zero area**, so
the row read PASS on them. Measured on build 1 of this round: C15's courtyard
and U6's are **0.00000 mm** apart, KiCad's DRC reported `courtyards_overlap`,
and the meter printed "no two courtyards on a shared face overlap". The row now
measures the distance with the same polygon code the copper audit uses and
fails at 0 or below.

### `cepcb/routeplan.py`: `finish()` learned to leave a rail alone

The neck-down pass narrowed anything still open to 0.15 mm. Build 1 of this
round let it narrow HAT_3V3 and AVDD_3V3, declared at 0.30 mm, in 10 places for
17.04 mm of copper, none of it at a pad fine enough to justify a neck.
`finish(skip_classes=("RAIL",))` now leaves them open instead, because a rail
that will not route at its width should be visible and not thin.

## What the board does differently

The three west lanes and two other coordinates are no longer typed.

- `west_lanes()` computes the lane stack from the clearance rule:
  `via 0.60/2 + w/2 + 0.15` against a hop via, `w1/2 + w2/2 + 0.15` against
  the lane above, plus 0.05 mm so a later 0.1 mm grid snap cannot spend the
  whole allowance. Round 2 typed 18.60 / 18.225 / 17.925 and the SDA lane ran
  0.275 mm from a via that wanted 0.525.
- `KEEP_CLEAR` takes its band from that stack. Round 2 wrote 18.30 as the
  bottom edge while the SCL lane ran at 17.925, so the placer legally put R4 in
  a band the design then laid copper through, and the lane ended 0.045 mm from
  R4's pad.
- Each lane's path is then SEARCHED: straight down at the pad's own x over a
  range of y first, then turning down early and approaching the pad from the
  east. The ToF connector's mounting tab is why the second family exists -- it
  blocks 1.5 mm of the SCL lane's band at every y tried, so no straight path to
  J5 pad 4 clears it.
- The IMU's east flanking via and the 3.3 V diagonal's step past C7 are found
  the same way. The diagonal's search had to run in BOTH directions: going
  further west ran into the other side of the same pad at -0.1500 mm.
- Order is part of the design now. The gate can only measure against copper
  already on the board, so the 3.3 V rail is laid before the vias that have to
  clear it. The first attempt searched the east via's x, found 5.800 clear, and
  then laid the descent into C6's pad on top of it.

`--hand-copper` stops the build after the hand copper and runs the audit. It
takes 13 seconds against 227 for a full build, and the west zone went from 10
breaches to 0 in three of them.

## The numbers

Round 2 build 8 against round 3 build 3. Round 3's column is
`out/NUMBERS.md`, which `board.py` generates each build; nothing in it is
typed.

| row | round 2 build 8 | round 3 build 3 |
|---|---|---|
| **KiCad DRC errors** | **14** | **0** |
| KiCad DRC warnings | 4 | 5 |
| clearance errors | 8 | 0 |
| shorting_items | 3 | 0 |
| tracks_crossing | 2 | 0 |
| courtyards_overlap | 1 | 0 |
| unconnected items | 6 | 8 |
| copper audit conflicts below the netclass minimum | 24 | 0 |
| hand copper breaches at the gate | 10 | 0 |
| class_width | PASS, 8.22 mm of pad necks | PASS, 7.44 mm |
| layer_budget B.Cu | 99.16 mm | 97.58 mm |
| pour islands B.Cu | 3 | 3 |
| detour worst | 3.77 (MIC_RAW) | 3.77 (MIC_RAW) |
| meter rows PASS / CD / FAIL | 6 / 3 / 5 | 6 / 3 / 5 |
| track length | 848.4 mm | 810.3 mm |
| vias | 156 | 161 |
| build time | 255.7 s | 225.7 s |

Three copper rows remain, all of them at 0.1500 to 0.1536 mm against a
0.1500 mm netclass minimum: they meet KiCad's rule and only trip this
module's own 0.005 mm pad-polygon bound. KiCad's DRC reports 0 clearance
errors on the same file, and the gate labels them AT LIMIT rather than
BREACH so the distinction is not lost.

The 8 unconnected items are the price of two honest choices. Two of them are
`finish()` no longer narrowing HAT_3V3 and AVDD_3V3 to 0.15 mm: round 2 hid
those as 10 `class_width` violations instead. An open is visible; 17.04 mm of
copper at half its declared width is not.

## The three builds

| build | what changed | KiCad errors | unrouted | gate |
|---|---|---|---|---|
| 1 | the gate, the derived lane stack, the searched coordinates | 2 | 7 | 0 |
| 2 | pad-polygon bound, `finish(skip_classes=RAIL)`, C15 to x 50.35, the courtyard row measures distance | 0 | 8 | 3 at limit |
| 3 | the at-limit label, `out/NUMBERS.md`, ORDER-NOTES counts errors and warnings apart | 0 | 8 | 3 at limit |

The router is not deterministic in the short hops it picks, so build 2 and
build 3 differ by 4 vias and 4.2 mm of track on identical source. The column
above is build 3, the one in `out/`.

## What is still wrong

1. **7 unconnected items, every one in the codec zone.** U5 pins 2, 3, 15, 18,
   19, 20 and 31, plus the Y1 / C17 / FB1 cluster on the east edge. The router
   logged "no legal path (13 cells searched)" for WCLK out of U5 pin 3, which
   means the escape is walled in at the pin itself, not somewhere along the
   way. This is the floorplan finding the skeptic raised as S2 and the checker
   repeated as its eighth item: J6 sits on the east edge at x 60.95 while the
   codec's audio pins face west and south, so MIC_RAW takes 56.8 mm of copper
   for a 15.0 mm spanning tree. Nudging cannot fix it and this round did not
   attempt it.
2. **3 pour islands on B.Cu**, two of 5.97 mm2 between the header's pin rows,
   cut off by the 3.3 V trunk. Unchanged from round 2.
3. **96.55 mm of signal copper on the plane against DESIGN.md R17's 30 mm.**
   Unchanged in kind. The decision DESIGN.md already names -- four layers, or
   an on-board buck so the 1.5 mm 5 V run stops crossing the middle -- is
   still the decision.
4. **detour 3.77 on MIC_RAW**, same placement cause as item 1.
5. **2 dangling tracks and 3 dangling vias.** `prune_dangling()` skips nets
   with a pour and misses stubs whose other end is a via connected on one
   layer only.
6. **13 fitted BOM lines with no order code.** Unchanged from round 2.
7. **Two checks of ours disagreed with KiCad, in opposite directions, and both
   are fixed.** The copper audit was 0.0017 mm more generous on a rounded pad
   (the polygon bound now covers it) and the courtyard row read PASS on two
   courtyards touching at exactly 0.00000 mm (it measures distance now). Both
   were found by comparing our own table against `out/drc.json` on the same
   file, which is the only reason they were found at all.

8. **ORDER-NOTES.txt said 2 DRC errors where KiCad said 0.** It counted every
   `drc/*` row the METER grades FAIL, and the meter grades `track_dangling`
   FAIL although KiCad calls it a warning. That is the checker's twelfth item
   arriving a second time from a new direction. Errors and warnings are now
   counted separately, from `drc.json`, and the meter's stricter verdict is
   printed as the meter's.
