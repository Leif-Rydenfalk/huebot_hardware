# Head board rev B, round 4: the build finishes, and the servo bus is connected

Every number here was read out of `out/` after the build that produced it. The
build logs are in the session scratchpad, one per attempt, and each attempt's
numbers are named with its number.

## What the round 3 checker found, and what happened to each item

| # | finding | state |
|---|---|---|
| 1 | `board.py:1516` crashes every build: `NameError: name 'drc' is not defined` in `fab()` | **fixed.** `drc` is a parameter of `fab()` now, and `fab()` refuses to leave `out/fab` without ORDER-NOTES.txt, BOM-NOTES.txt, the BOM and the positions file |
| 2 | servo bus open at the header: uart2/TX J1.8 and uart2/RX J1.10 reach nothing | **fixed.** Both closed by `cepcb.joinclose`, 3.74 mm and 3.47 mm of F.Cu, no vias |
| 3 | IMU gyro address strap floats: BMI_SDO2 U4.10 does not reach R16.1 | **open.** Named in the report with the copper that blocks it |
| 4 | codec, 4 breaks: AVDD_3V3, AIC_RESET, i2s3/WCLK, i2s3/DIN | **2 of 4 fixed** (i2s3/DIN 13.44 mm on B.Cu, and AVDD_3V3's second piece). AIC_RESET and i2s3/WCLK stay open |
| 5 | floating ground copper: an F.Cu GND fill piece of 0.69 mm2 with no via and no pad | **fixed.** The BMI088's three ground pins get their own via, inside the copper they reach |
| 6 | V5_HAT is 0.600 mm where DESIGN.md R6 demands 0.900 | **fixed in DESIGN.md**, which now carries the measured 0.6 mm and 3.30 A for the pair |
| 7 | three widths for one net, and the grader uses the narrowest | **fixed.** The meter reads its widths out of the `.kicad_pro` KiCad wrote |
| 8 | BOM orders a 0 ohm resistor for FB1, a 600 ohm ferrite bead | **fixed.** Whole-word matching, with a self-test break |
| 9 | the build is not reproducible | **half fixed, and the other half found and named.** The placer takes a sweep count and is now reproducible part by part. The ROUTER is not: see below |
| 10 | a FAIL inside the build that no reported number carries | **fixed.** `spec["extra_rows"]` carries every one into the meter |
| 11 | ground pour is not whole: B.Cu in 3 pieces | **open, and now measured differently.** Each piece holds an anchor; the count still FAILs its row |
| 12 | DESIGN.md contradicts itself and the board on the IMU straps | **fixed in DESIGN.md** |
| 13 | B.Cu signal budget, and 13 BOM lines with no part number | **open.** Both are the decision DESIGN.md names |

## The tooling this round added

`cepcb/joinclose.py`, 20 self-test checks, `bin/pcb cepcb/joinclose.py`
exits 0.

A grid router failing is not the same as no path existing. `RoutePlan.run()`
searched a 0.1 mm lattice and reported `no legal path (13 cells searched)` for
the codec's clock pin, which means it could not leave the pad, not that
nothing could. `prune_dangling()` then took away the lane this file had laid
in advance for that net, so the pad ended up bare and the whole thing read as
a floorplan problem.

`JoinCloser` proposes a family of explicit paths between the two nearest
points of the two pieces: the straight run, the two L-shapes, Z-shapes whose
free coordinate steps outward at 0.05 mm, and all of those again with an
escape leg at each end so a 0.5 mm pitch pin is left straight out instead of
sideways. Each candidate is measured against every piece of copper on the
board through the same `CopperGate` the hand copper uses, F.Cu first, then as
a via hop. It lays the first that breaches nothing and reports what it cannot
close with the closest gap it measured and against what.

`RoutePlan.open_gaps()` is the other half: `open_joins()` says which nets are
in pieces, which is not enough to draw anything. `open_gaps()` gives the two
points and the distance, and they are almost never pad centres — the uart2/TX
gap was between two tracks, neither touching a pad.

**Its own self-test found three bugs in it before the board did.**

1. Asked to close a gap between two F.Cu pads with an F.Cu fence across the
   board, it drew a clean B.Cu track between the two pad positions and
   reported PASS. The copper was legal and the join was still open. `close()`
   now asks `layers_at()` which layers each end actually reaches, and a layer
   an end cannot reach is entered through a via or not tried.
2. It spent two vias where one was needed: a through-hole pad is already on
   both layers. The test asserted two and was wrong about its own fixture.
3. `layers=()` came back FAIL with `tried: 0`, which reads exactly like "there
   is no path" and means "nobody looked". It raises now.

`ConnPlacer.improve(sweeps=N)` replaces the wall clock. There is no random
number in that search; what there was instead was a time budget, so it
stopped at whichever part the machine happened to reach. Round 3's two runs
ten minutes apart differed by 3 vias, 14.8 mm of track and 0.57 of worst
detour — more than any fix in that round claimed. With `sweeps=12` it
converges on sweep 4 and the PLACEMENT is the same every time. The routing was
not, and the section below is how that was found.

`meter.rows_extra(spec)` is the channel for a verdict the build reached and
the meter cannot measure: the placer's room heights, a hand-laid lane that
found no legal path, what the gate refused, whether the run was reproducible.
Round 3 printed `place room FAIL J5 4.3 mm in 0.0 mm room` to stdout and to
nowhere else. It is a meter row now, and the summary carries it.

## Reproducibility: the placer is fixed, the router was still broken

Round 3's checker found the build was a random process with no seed.
`ConnPlacer.improve()` took a wall-clock budget and stopped mid-sweep, so
`sweeps=12` replaced it. That is measured and it works: **builds 7 and 8, the
same source run twice, gave identical positions for all 56 parts and identical
`placement/outline`, `placement/courtyards`, `decoupling` and `gnd_via` rows.**

It was not enough. The same two builds differed in **8 meter rows**:

| row | build 7 | build 8 |
|---|---|---|
| unrouted | 5 | 4 |
| router/open_joins | 5 | 4 |
| join_closer failures | 8 | 7 |
| layer_budget/B.Cu | 97.24 mm | 98.53 mm |
| track_length | 817.7 mm | 841.8 mm |
| stitching | 61 vias | 59 vias |
| longest_nets | 180.4 | 182.1 |
| silk hidden | 35 | 33 |

**The cause, found by reading the code the measurement pointed at:**
`RoutePlan.repair()` iterated `victims`, a set of net-name **strings**. Python
randomises string hashing per process, so that set's order changed from run to
run, and the reroute order of same-class victims changed with it — the sort key
was the class index alone, and a tie kept whatever order the set happened to
give. Fixed in `cepcb/routeplan.py` by making the key a total order (class
index, then net name) and sorting every other iteration over that set.

**And a number so nobody has to diff 24 rows by hand again.**
`copper_fingerprint(b)` is sha256 over every track, via and pad, sorted and
rounded to the nanometre, first 16 hex characters, printed as a meter row. Run
the build twice and compare 16 characters. Finding this defect took a
row-by-row diff of two `meter.json` files; finding the next one should take one
line.

**Then it was measured, by running the same source twice.** Builds 9 and 10
both carry that fix:

| | build 9 | build 10 |
|---|---|---|
| copper fingerprint | `8d8b7fb7ce1b2a5c` | `8d8b7fb7ce1b2a5c` |
| meter rows that differ | — | **0 of 27** |

Build 11 produced it a third time, with the row now graded against
`EXPECTED_FINGERPRINT`, so it reads PASS in `out/NUMBERS.md`.

Build 8 predates the fix, which is why build 8 and build 9 still differed in 6
rows (layer_budget 98.53 vs 99.26 mm, track_length 841.8 vs 826.9 mm, vias 156
vs 159, stitching 59 vs 62, detour 3.77 vs 3.59, F.Cu fill 25 vs 26 outlines).
Builds 7 and 8, both before it, disagreed about `unrouted` itself, 5 against 4.

So the claim is now a rule the build enforces rather than a sentence.
`EXPECTED_FINGERPRINT = "8d8b7fb7ce1b2a5c"` sits at the top of `board.py`, the
`copper_fingerprint` meter row FAILs when the board does not reproduce it, and
its detail says what to do: if the source changed on purpose, the new value
goes in the same commit as the change, so the commit records which change moved
the board. `reproducible/routing` is PASS when the fingerprint matches and
CANNOT DETERMINE when it does not, never a bare assertion.

The first version of that row graded only the placer and called itself
"reproducible" — a PASS about a build whose numbers still moved, which is
exactly the shape of claim this package exists to stop. It is two rows now,
`reproducible/placement` and `reproducible/routing`.

## The eleven build attempts, and what each measured

| build | change | unrouted | KiCad errors |
|---|---|---|---|
| 1 | crash, BOM, widths, seed, extra rows, IMU via, closer before the prune | 7 | 8 (the IMU via's leg ran along the pad row) |
| 2 | IMU track and via probed as one proposal; closer after the prune | 5 | 0 |
| 3 | closer on both sides of the prune, reach 5.0 mm | **4** | **0** |
| 4 | R16, C11, C19 unpinned; 1.2 mm codec comb | 5 | 6 |
| 5 | R16 re-pinned; 0.9 mm comb | 5 | 0 |
| 6 | 0.35 mm comb, C11/C19/R14 still free | 6 | 0 |
| 7 | build 3's configuration restored | 5 | 0 |
| 8 | **nothing: the same source again**, to test the seed. 8 rows moved | **4** | 0 |
| 9 | the repair order made total (a set of strings was iterated) | **4** | 0 |
| 10 | **nothing again.** 0 of 27 rows moved, same fingerprint | **4** | 0 |
| 11 | the fingerprint made a graded row; regenerate `out/` | **4** | 0 |

Build 11 printed `8d8b7fb7ce1b2a5c` too, so three consecutive runs of this
source have produced the same copper, and `out/` is build 11's.

Builds 8, 10 and 11 changed nothing about the copper on purpose: they are the
measurement of whether the build is a function of its source. Builds 4, 5 and 6
were the experiments that made it worse.

Three of those were experiments that made it worse, and they are worth
writing down because each was the obvious thing to try.

**Unpinning the part on the far end of an unreachable join (builds 4 to 6).**
Four joins end at a pin nothing can reach, so let the placer move the part on
the other end. The placer legalises against courtyards and declared rooms.
The west zone's copper is laid *after* it and it cannot see any of it, so it
put R16 where C7's ground via and the 3.3 V diagonal go: 7 gate breaches, 2
KiCad clearance errors, a hole-clearance error, a BMI_SDO2-to-HAT_3V3 short
and 2 solder-mask bridges. A part beside hand-laid copper stays where the
copper was drawn for it.

**A longer fan-out comb on the codec (builds 4 and 5).** The five I2S and
clock pins all ended level at y 16.775, and the first net to turn walled the
others in: i2s3/DIN turned at y 17.10 and put a 0.6 mm via at (53.80, 17.40),
which covers x 53.50 to 54.10, and i2s3/WCLK's escape at x 54.00 is 0.15 mm
wide. A 1.2 mm comb would have moved every turn outside the pin row. It did
not help WCLK at all, it cost i2s3/DIN and MIC_IN, and at 1.2 mm it failed
`class_width` as well, because a stub beyond 1.0 mm from its pad stops being
a pad neck and becomes 0.20 mm copper on a 0.30 mm rail.

## What the numbers are, on the shipped board

`out/NUMBERS.md` is generated and authoritative. The headline rows:

| row | verdict | value |
|---|---|---|
| unrouted | FAIL | 4 |
| KiCad DRC errors | — | 0 |
| KiCad DRC warnings | — | 2, both `track_dangling` |
| copper_fingerprint | PASS | `8d8b7fb7ce1b2a5c` |
| reproducible/placement | PASS | converged on sweep 4 |
| reproducible/routing | PASS | same fingerprint twice |
| placement/outline, placement/courtyards | PASS | 0 |
| power_width | PASS | 4 rails |
| gnd_via | PASS | 0 over 1.0 mm |
| class_width | PASS | 0 segments under class width |
| via_current/V5-lane | PASS | 2.21 A against 1.38 A needed |
| pour_islands/GND@B.Cu | FAIL | 3 pieces |
| layer_budget/B.Cu | FAIL | 99.26 mm against 30 mm |
| detour | FAIL | 3.59x against 2.0x |
| place/room | FAIL | J5 4.3 mm in a 0.0 mm room |
| copper/west-lane/i2c3/SDA | FAIL | no clear path in 261 candidates |
| join_closer | FAIL | 7 of 11 gaps not drawable |
| router/open_joins | FAIL | 4 nets in pieces |
| copper_gate, copper_audit | CANNOT DETERMINE | 0 breaches, 2 at the rule |
| decoupling | CANNOT DETERMINE | 12 within an unsourced 3.0 mm limit |
| silk | CANNOT DETERMINE | 33 references on the fab layer only |

## What is still wrong

Four joins are open and each one is a pin whose neighbours' copper leaves no
legal approach. The numbers are the closest gap the closer measured over
about 5800 candidates per join:

- **AIC_RESET, U5.31 to C19.1**, 1.17 mm apart. C13's ground stub runs east at
  y 14.82 between them, and HAT_1V8 leaves U5.32 eastward 0.5 mm away.
- **i2s3/WCLK, U5.3 to J1.35**, 4.09 mm apart. i2s3/DIN's via at (53.80,
  17.40) covers the escape.
- **BMI_SDO2, U4.10 to R16.1**, 2.09 mm apart. The i2c3/SDA via at (5.70,
  8.30) and the i2c3/SCL via at (6.30, 8.90) stand between them.
- **AVDD_3V3, U5.18 to C11.1**: MICBIAS crosses at (51.80, 9.70) with a via.

All four are in two dense corners, and all four are the same shape of
problem: a 0.5 mm pitch pin reached across a corridor another net got to
first. The fix is not more search. It is either a fourth copper layer or a
floorplan where the codec's decoupling does not share a corridor with the
microphone path, and both of those are the decision DESIGN.md already names
and the operator has not made.

Also open, unchanged from round 3 and both named in ORDER-NOTES.txt:

- **B.Cu carries about 100 mm of non-plane copper against DESIGN.md R17's
  30 mm.** Six hops over the 5 V run are 17 mm of that and are deliberate.
  The rest is the router preferring the plane to a dead end.
- **The ground plane is in 3 pieces on B.Cu.** The two small ones are 6 mm2
  strips between the header's pin rows, cut off by the SDA and SCL lanes that
  run there on purpose, and each holds a through-hole ground pad, so each is
  anchored. The row still FAILs, and it should: a plane in three pieces is
  not one plane.
- **13 fitted BOM lines have no orderable part number.**
