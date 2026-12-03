# 03 — Tooling survey for robot-hat rev B

Read-only survey, 2026-09-17. Nothing outside this folder was changed.

Scope: how rev A places and routes, what placement / routing / DRC / plotting /
render / measurement already exists in `ce-pcb` and `ce-cad`, and a written spec
for the three tools the owner asked for. The owner's verdict on rev A, verbatim:
"This is a shitty pcb connection layout clean it up and make it better create
your own tooling".

---

## 1. The finding that decides everything else

**KiCad 10.0.6 refuses to load rev A's board file.** Measured today:

```
$ ce-pcb/bin/pcb --cli pcb drc --format json -o /tmp/revA-drc.json \
      electronics/robot-hat/out/fab/microduck_robot_hat.kicad_pcb
Failed to load board: Layer 'B.Silk' in file '.../microduck_robot_hat.kicad_pcb'
at line 7 is not in fixed layer hash.
EXIT=3
```

Cause, one line: `ce-cad/cecad/pcbfab.py:741` writes the silkscreen layers as
`B.Silk` and `F.Silk`. KiCad's fixed layer names are `B.SilkS` and `F.SilkS`.
`F.Mask`, `B.Mask`, `F.Paste`, `B.Paste` and `Edge.Cuts` on the same two lines
are all correct, so this is one wrong token, not a wrong format.

Two consequences:

1. Rev A has **never been judged by KiCad's DRC**. Its FAIL verdict
   (`out/fab/README.txt` lines 52-64: 44 pass, 8 fail, 3 cannot determine) comes
   from `cecad/pcbcheck.py`, which is our own 14-check geometry checker. That is
   a real verdict, and it is not the same verdict a fab house's tools give.
2. Every tool specified below that reads a `.kicad_pcb` would return CANNOT
   DETERMINE on rev A's output until that token is fixed.

The file header is `(kicad_pcb (version 20221018) (generator "ce-cad"))`, which
is the KiCad 6 format. KiCad 10 reads older formats, so **the version is not the
blocker; the layer name is.** Whether the file loads clean once the name is fixed
is CANNOT DETERMINE and is step 0 of the next session.

---

## 2. How rev A places and routes

`electronics/robot-hat/board.py`, 897 lines, 50744 bytes. It imports
`cecad.pcb`, `cecad.pcbcheck`, `cecad.pcbfab`, `cecad.pcbview` (lines 89-93).
**It does not import `cepcb` and never touches KiCad's kernel.** `bin/pcb
--doctor` and `kicad-cli` play no part in rev A.

### Placement: 24 hand-typed coordinates, zero derived

Every part is placed by a literal `at=(x, y)` in `build()`, lines 406-482.
`grep -o "at=(" board.py | wc -l` = 24. Examples:

```python
b.add("U1", qfn(32, ...), value="TLV320AIC3104", at=(11.0, 15.0))
b.add("C4", "0603", value=DECOUPLE, at=(11.0, 10.5))
b.add("C6", "0603", value=DECOUPLE, at=(7.6, 9.5))
```

Nothing computes a position from connectivity. `C4` at (11.0, 10.5) is 4.5 mm
from the codec origin at (11.0, 15.0); no code states that 4.5 mm is a
requirement, so nothing can notice if it becomes 9 mm. `b.mount_holes(MOUNT,
inset=HOLE_INSET)` on line 483 is the one derived placement on the board.

### Nets: bound, never retyped, then 49 manual attaches

`b.bind(d, refs=refs, pins=pins, strict=False)` (line 509) takes connectivity
from `electronics/netlist.py`'s `electrical_design()`. `refs` maps 9 netlist
labels to refdes and expands 15 servo ids onto `J3`; `pins` gives an explicit
pad map per part (lines 489-506). `_resolve_offboard(b)` (line 812) sorts
`bind()`'s unbound terminals into "not on this board" and real gaps.

On top of that, **49 `b.attach()` calls** (lines 516-599) add every pad the robot
netlist does not describe: the Radxa's 8 GND header pins, the buck module's 6
pins, the buffer's 5, the codec's power and audio pins, all 9 decoupling
capacitors, the IMU straps. Plus 6 `b.no_connect()` groups with a `why` each.

This half is good and rev B should keep it. The netlist stays the single source
of connectivity; the board adds only what is physically on the board.

### Routing: 5 hand-laid tracks, 1 via, then 5 autoroute passes

Hand-typed copper, in order:

| lines | what | why the comment gives |
|---|---|---|
| 700-704 | 4 tracks, codec GND pins 6/17/21/26 into the exposed pad, 0.2 mm | SLAS510G "Connect device thermal pad to DRVSS"; a via ring 1.1 mm off the package failed 18 of 19 HAT_3V3 joins |
| 706-714 | 9 stub + via pairs bonding surface GND pads to B.Cu, 0.25 mm | GND never meets the router |
| 716-718 | U4 pad 2 to pad 3 bridge, 0.25 mm | adjacent GND pads |
| 736-739 | HAT_3V3 spine on B.Cu, J1 pin 1 to (41.0, 23.3), 0.4 mm | turns 18 joins into short hops; slices the GND pour along y=23.3 |
| 747-751 | i2s3/DIN, J1 pad 40 to codec pin 4, 5 waypoints, 0.15 mm | the router failed this join twice with "no legal path" |

Then `b.autoroute()` five times (lines 776-794), in this order and with these
budgets:

1. `["VBAT", "SERVO_V", "V5_HAT"]`, width 0.8, effort 10, via_cost 2.0
2. every signal net, default width, effort 12
3. `["HAT_3V3"]`, width 0.3, effort 22, via_cost 4.0
4. `["J5_3V3", "HAT_1V8"]`, width 0.3, effort 10, via_cost 4.0
5. `["GND"]`, effort 15, via_cost 3.0

Then `b.pour("GND", "B.Cu")` (line 795), after routing, never before.

The router is `cecad/pcbroute.py`: A\* on a lattice with rip-up and retry,
`_Field` + `_astar`, 868 lines. It already sorts shortest-connection-first
(`pcbroute.py:636-638`) and takes `nets`, `width`, `effort`, `via_cost`,
`layers`. **So rev A's routing order and widths are already declarative. What is
missing is that they live as five untitled calls in one design file instead of as
a named policy any board can state.**

### What rev A already knows and wrote down

The comment block at lines 675-775 is the most valuable thing in the file. It
records seven measured routing runs:

- pour declared before routing makes B.Cu a plane, routing goes single-layer,
  42 of 84 connections routed
- 1.0 mm power tracks give a `(width + clearance) * sqrt(2)` = 1.56 mm lattice
  that cannot thread the bottom connector row
- GND autorouted last leaves 27 joins open, so GND is bonded by hand instead
- effort 30 across the whole board re-proved the same impossible joins for half
  an hour
- power width 0.8 mm carries 2.034 A at dT 10 degC by IPC-2221; 1.2 mm carries
  2.730 A and does not route
- the demand is CANNOT DETERMINE: no published running current for the servos

Rev B must carry those forward. `ipc2221_amps()` at line 293 prints the amps
into the board notes so the three lines are computed, not typed. The file says
two of the three were wrong when typed by hand.

---

## 3. What already exists — reuse table

### ce-pcb (KiCad kernel, 16467 lines across `cepcb/` + `bin/`)

| capability | where | reuse for |
|---|---|---|
| **Real KiCad DRC, translated to 3 verdicts** | `cepcb/publish.py:421 drc(pcb_path, out_json, ymax)` | meter rows: DRC by class. Already grades a clearance error FAIL and an unconnected item CANNOT DETERMINE, with the reason in the message |
| **Unconnected / violation counts** | `cepcb/route.py:710 unconnected(pcb_path)` | meter row: unrouted connections. Returns `{unconnected, violations, errors, warnings, json}` |
| **Whole board resolved into Python** | `cepcb/publish.py:148 payload(pcb_path, drc)` | the meter's reader. Gives pads with `GetEffectivePolygon` corners, per-part courtyard polygons, tracks with width and layer, vias with drill and pad, zones with `filled_mm2` and `min_width`, keepouts, nets as `{name: [[ref, pad], ...]}`, outline, rules, and a `stats` block with `track_mm`, `vias`, `zones`, `routed` |
| **Approximate ratsnest** | `cepcb/publish.py:395 _ratsnest(nets, parts)` | meter row: longest ratsnest per net. Its own docstring says it is APPROXIMATE against KiCad's MST |
| **Overlap and outline relaxation placer** | `cepcb/place.py`, 482 lines, `Placer` | the placer's geometry half: `_courtyard()` (reads whichever face carries it), `boxes()`, `_board_outline()` (the real Edge.Cuts polygon, not a fitted disc), `_outside_mm2()`, `_overlap_mm2()`, `_find_tht()`, `conflicts()`, `_write()` (the origin-vs-courtyard-centre correction), `verify()` |
| **Decoupling proximity rule** | `cepcb/mlcheck.py:567 check_decoupling(spec, facts, nets_rows, res)` | the pattern to copy. Fires only on a cited `record.decoupling` `{pins, max_distance_mm, cite}` in a part's `electrical.*.json`; a chip that declares none is CANNOT DETERMINE with the file named |
| Return path over adjacent plane | `cepcb/mlcheck.py`, `SAMPLE_STEP_MM = 0.5` | 4-layer only; rev B is 2-layer, so out of scope |
| Keep-out grading on the routed file | `cepcb/board.py:861 keepout_check(grid=0.2)`, `bin/keepout`, `cepcb/keepoutcli.py` | the exit-code pattern: 0 PASS / 1 FAIL / 2 CANNOT DETERMINE |
| Freerouting seam | `cepcb/route.py:736 route()`, `bin/route` | second opinion on routing. Judged by KiCad's own `unconnected_items` before and after, never by freerouting's log |
| Footprint search that raises on a near miss | `cepcb/kicad.py`, `find()`, `load_footprint()`, `register_library()` | 15447 footprints in 155 libraries |
| Schematic + BOM + basis tracking | `cepcb/schematic.py`, `bin/sch`, `bom_from_sch()` | rev B's schematic half if wanted |
| IPC-2221 current sizing per layer | `cepcb/multilayer.py`, `cepcb/mlcheck.py` | meter row: power net width vs stated current |

### ce-cad (`cecad/pcb*.py`, no KiCad, 17026 lines in the five pcb modules)

| capability | where | reuse for |
|---|---|---|
| **Board object rev A is written against** | `cecad/pcb.py:1524 Board`, 2283 lines | the in-memory path for the meter |
| **Connectivity the copper really has** | `cecad/pcb.py:1949 _islands(net)` — union-find over pads, track ends, vias and pour | meter rows: unrouted, and pour island count. It treats a pour as reaching everything on its layer, which is OPTIMISTIC, and its own comment says so |
| **Ratsnest as a per-net MST** | `cecad/pcb.py:1915 ratsnest()` -> `[(net, pt_a, pt_b, dist), ...]` | meter row: longest ratsnest per net, and the placer's objective. This returns the distance already |
| **Routed / total** | `cecad/pcb.py:2007 routed()` | meter row: unrouted connections |
| **Stats** | `cecad/pcb.py:2016 stats()` | `track_mm`, `vias`, `zones`, `pads`, `nets`, `drills`, `routed`, `rules`, `stackup` |
| **14 checks, three verdicts** | `cecad/pcbcheck.py:1058 check(board)` — `check_provenance`, `check_footprints`, `check_placement`, `check_clearance`, `check_widths`, `check_edge`, `check_drills`, `check_connectivity`, `check_current`, `check_via_current`, `check_stackup`, `check_bindings`, `check_keepouts` | meter rows: DRC findings by class, parts outside the outline (`check_placement`), power width vs current (`check_widths` + `check_current` + `ipc_width`/`ipc_current` at `pcbcheck.py:683,697`) |
| Courtyard and pad polygons | `cecad/pcb.py:1394 courtyard_polygon()`, `1381 pad_polygon()`, `_poly_dist`, `_poly_hit` | overlapping courtyards |
| A\* router with rip-up | `cecad/pcbroute.py:613 autoroute(board, nets, width, effort, via_cost, layers)` | rev B's routing, unchanged |
| SVG plot with findings circled | `cecad/pcbview.py:72 plot(board, path, side, drc)` | look at it. `side="bottom"` mirrors |
| Gerber X2 / Excellon / BOM / pos / `.kicad_pcb` | `cecad/pcbfab.py:718 kicad_pcb(board)` | the layer-name defect lives here, line 741 |
| Board solid for the enclosure | `cecad/pcbview.py:550 board_solid()`, `589 board_assembly()` | needs the FreeCAD kernel, run through `bin/cad` |

### What does not exist anywhere

1. A single table that answers "is this layout any good", with one exit code.
2. Any connectivity-driven placement. `cepcb/place.py`'s `Placer` reads no net
   and has no ratsnest term; it relaxes overlaps on rings you seed by hand.
3. Pour island count. `_islands()` counts net islands and treats a pour as
   reaching everything on its layer, so it cannot count pour islands. KiCad's
   `filled_mm2` is one number for the whole zone. Rev A's own comment says the
   bottom plot is the verification.
4. Decoupling distance measured off a `Board` object or a `.kicad_pcb`.
   `mlcheck.check_decoupling` measures it off the triad `board.json` data model
   (`spec.placements`, `facts`, `nets_rows`, `res.pad_xy`), which rev A does not
   use.
5. A named routing policy. Rev A's five autoroute calls are the policy, written
   as five calls.

---

## 4. (a) The layout quality meter

`ce-pcb/cepcb/meter.py` + `ce-pcb/bin/meter`. Core, per P11 rule 1:
"a one-off script that dies with the task is the defect; the tool that outlives
it is the deliverable."

### Interface

```bash
bin/meter <board.kicad_pcb>                 # KiCad reader, real DRC
bin/meter --board electronics/robot-hat-revb/board.py   # Board reader, no KiCad
bin/meter <board> --json out/meter.json
bin/meter --self-test                       # every row broken on purpose
echo $?    # 0 PASS · 1 FAIL · 2 CANNOT DETERMINE
```

Two readers, one row set. `read_kicad(pcb_path)` calls
`cepcb.publish.payload()`; `read_board(board)` reads a live `cecad.pcb.Board`.
Both return one `Facts` dataclass so no row knows which reader ran. A row that
cannot be measured on the reader it got returns CANNOT DETERMINE naming the
reader, never silence.

### The rows

| row | verdict rule | measure with |
|---|---|---|
| `unrouted` | 0 open = PASS; any open = FAIL | KiCad: `route.unconnected()`. Board: `Board.routed()` |
| `drc/<class>` | one row per violation type; error = FAIL, warning = CANNOT DETERMINE | KiCad: `publish.drc()` findings, grouped by `f["rule"]`. Board: `pcbcheck.check()` rows, grouped by rule name |
| `track_length` | report only, never a verdict | `stats["track_mm"]` |
| `vias` | report only | `stats["vias"]` |
| `longest_per_net` | report only, sorted descending, top 10 named | max of `ratsnest()` distances per net, and max track segment length per net |
| `decoupling` | per IC power pin: distance <= the part's cited `max_distance_mm` = PASS, over = FAIL, no cited declaration = CANNOT DETERMINE naming the shelf file | new code, copying `mlcheck._decoupling_decl()` and `mlcheck.check_decoupling()`'s nearest-capacitor-on-the-same-net walk |
| `power_width` | narrowest track on each declared power net vs `pcbcheck.ipc_width(amps, copper_um)`; no declared current = CANNOT DETERMINE | `Board.expect_current(net, mA, cite)` at `pcb.py:1582`, `pcbcheck.ipc_width` |
| `pour_islands` | 1 island = PASS; more than 1 = FAIL with each island's area; no pour = CANNOT DETERMINE | new code, see below |
| `placement/outline` | any part with courtyard area outside Edge.Cuts = FAIL, in mm2 | `place._outside_mm2()` + `place._board_outline()`; Board path: `pcbcheck.check_placement` |
| `placement/courtyards` | any two parts sharing a face with overlapping courtyards = FAIL, in mm2 | `place._overlap_mm2()` + `place.conflicts()` (through-hole occupies both faces) |

### Summary and exit

Any FAIL row -> FAIL, exit 1. Else any CANNOT DETERMINE row -> CANNOT
DETERMINE, exit 2. Else PASS, exit 0. **CANNOT DETERMINE is never a pass** and
the `--json` output carries every row, so a caller cannot read the summary and
miss an unmeasured row.

### Pour islands, the only row with no prior art

Rasterise the pour. Fill the zone polygon minus its holes on a grid at the
zone's own `min_width / 2` (rev A's pour declares `min_width`; KiCad's payload
carries it as `zones[i]["min_width"]`), subtract every track, via and pad of a
different net inflated by the clearance, then flood-fill and count components.
Report each island's area in mm2 and the centroid.

State two things on the row and never drop them:

- the grid step, because a neck narrower than the step slips between samples
- that this is a raster measurement, so an island smaller than one cell is not
  found

Rev A's own comment predicts the finding this row exists to catch: the HAT_3V3
spine on B.Cu along y=23.3 "slices the eventual GND pour along that line; the
pour reconnects around x>41 — checked on the bottom plot." Break the row on
purpose by deleting that reconnection and watch it go to 2 islands.

### Break every row before trusting it

`--self-test` moves a part off the outline, overlaps two courtyards, deletes a
decoupling capacitor, narrows a power track below its cited current, cuts a
pour in two, and removes a track to open a connection. Each must fail its own
row, not the summary. A test that asserts "the meter returned something" retires
the day an unrelated row is added.

---

## 5. (b) The connectivity-driven placer

`ce-pcb/cepcb/connplace.py` + `bin/connplace`. Core.

It extends `cepcb/place.py` rather than replacing it: `Placer` owns courtyards,
faces, through-hole conflicts, the real outline, the origin-vs-centre correction
and `verify()`, and all of that is measured off the board rather than remembered.
What it lacks is any net term.

### Inputs

```python
from cepcb.connplace import ConnPlacer

p = ConnPlacer(board, design)        # design is the cecad.netlist Design
p.fixed("J1", "J2", "J3", "J5", "J6", "J7")   # edge connectors, not moved
p.weight("SERVO_V", 4.0, why="the whole robot's supply path")
p.weight("i2s3/*", 2.0, why="clock and audio, worst joins on rev A")
p.couple("C4", "U1", "25", max_mm=3.0,
         why="TI SLAS510G AVDD decoupling, our practice, unsourced")
p.keepout("header_field", poly, why="2x20 pin field, nothing may sit on it")
r = p.improve(seconds=60)            # returns the score trace
p.verify()                           # exit 0/1/2, read back off the board
```

`fixed()` is the honest shape for this board: the connectors are placed by
mechanical fact (the 40-pin header at the RPI-ZERO datum, the servo bus header
where the cable leaves), so they are constraints, not variables.

### The score

```
score = sum over nets of  w(net) * ratsnest_length(net)
      + CROSS_W  * crossings
      + OUT_W    * outside_mm2
      + OVER_W   * courtyard_overlap_mm2
      + COUPLE_W * sum of max(0, dist(cap, pin) - max_mm) ** 2
```

Every term is measured, not declared:

- `ratsnest_length` from `cecad.pcb.Board.ratsnest()`, which returns the MST
  distance per net already
- `crossings` counts pairs of ratsnest segments that intersect, using
  `cecad/pcb.py:597 _seg_cross()`
- `outside_mm2` from `place._outside_mm2()` against `place._board_outline()`
- `courtyard_overlap_mm2` from `place._overlap_mm2()`, gated by
  `place.conflicts()`
- the coupling term is a squared penalty so a cap at 3.1 mm costs almost nothing
  and one at 9 mm costs a lot

**Print every weight, its value and its `why` in the report.** A weight with no
sentence is a number nobody can argue with, which is the failure this repo keeps
paying for. `OUT_W = 0.7` once paid a pickleball fit to grow
(`~/.claude/.../pickleball-ring-comparison-pipeline`); weights are not free
parameters.

### The search

1. Seed from the current placement. The board is already drawn, so the search
   starts from a real layout and can only be asked to improve it.
2. Three move kinds, one at a time:
   - pairwise swap of two parts with the same footprint family
   - small move, `+/- 0.25 mm` then `+/- 1.0 mm` on one axis
   - 90 degree rotation
3. Accept a move that lowers the score. Reject anything that raises
   `outside_mm2`, raises `courtyard_overlap_mm2` above 0, enters a keep-out, or
   moves a `fixed()` part, before scoring it. Refuse it by name, do not score it
   and rely on the penalty.
4. Stop on a time budget (`seconds=`) or on no accepted move in a full sweep.
   **Not on an iteration count**, because an iteration count on a machine with
   8 GB of RAM under load measures the machine.
5. Write the accepted placement through `place._write()`, which is the one place
   a board coordinate is produced, then `verify()` reads it back off the board.

### Determinism is a requirement, not a nicety

`place._assign_sides()`'s comment records four runs of unchanged code giving
92404, 117205, 84041 and 4950 pushes, and both PASS and FAIL, because a set
iteration order broke ties. Every candidate list here sorts with the refdes in
the key, and the search takes a `seed=` with a default of 0. Two runs of the same
board must give byte-identical positions. Measure that, do not assume it.

### What it must refuse

- a part with no courtyard: CANNOT DETERMINE, the `Placer` already raises
- a part whose courtyard diagonal exceeds the board: refused up front by name,
  the `Placer` already does this
- a net with a declared weight that the netlist does not have: refuse at the
  `weight()` call naming the nets that exist
- a `couple()` naming a pad the footprint does not have: refuse at the call

### Report

One table: score before, score after, the delta per term, the number of moves
accepted per kind, and the 10 nets whose ratsnest shortened most. Then run the
meter on the result. **A placement is not improved until the meter says so on
the board that was written**, not on the dictionaries the search built.

---

## 6. (c) Routing order and width classes

`ce-pcb/cepcb/routeplan.py`. Core. Small: it is a declaration plus a loop over
`cecad.pcbroute.autoroute`, which already takes every parameter needed.

### The declaration

```python
from cepcb.routeplan import RoutePlan, Class

plan = RoutePlan(board)
plan.add(Class("power", nets=["VBAT", "SERVO_V", "V5_HAT"],
               width=0.8, effort=10, via_cost=2.0,
               why="IPC-2221 2.034 A at dT 10 on 1 oz outer; 1.2 mm gives a "
                   "1.84 mm lattice that cannot thread 2.54 mm header pins"))
plan.add(Class("clock", nets=["i2s3/*", "mclk"],
               width=0.15, effort=20, via_cost=20.0,
               why="the longest signal joins on rev A; a high via_cost keeps "
                   "the clock on one layer"))
plan.add(Class("rails", nets=["HAT_3V3"], width=0.3, effort=22, via_cost=4.0,
               why="19 joins, its own budget; one pass makes at most ONE join "
                   "per net, so a budget below the worst island count cannot "
                   "finish however long it runs"))
plan.add(Class("rails_minor", nets=["J5_3V3", "HAT_1V8"],
               width=0.3, effort=10, via_cost=4.0, why="..."))
plan.add(Class("signal", nets="*", width=None, effort=12, via_cost=12.0,
               why="everything not named above"))
plan.bond("GND", by="stub_via", why="autorouted last, 27 of its joins stayed "
                                    "open; bonded by hand on rev A")
plan.pour("GND", "B.Cu", after=True,
          why="a pour declared before routing makes B.Cu a plane and routing "
              "goes single-layer: 42 of 84 on rev A run 1")
r = plan.run(verbose=True)
```

### The rules it enforces

1. **Order is the declaration order, and power is first.** A class declared
   after a wider one is refused at the `add()` call with both widths named. A
   narrow signal routed first spends the lattice the power track needed, and no
   amount of rip-up buys it back.
2. **Every class needs a `why`.** No default, no `why=None`. `POWER_W = 0.8`
   without its reason is a number the next person will raise back to 1.2.
3. **A width is checked against the lattice before the router runs.**
   `(width + clearance) * sqrt(2)` must fit the narrowest gap the class has to
   thread. State that gap per class (`through=2.54` for the header field).
   Refuse at the `add()` call, with the arithmetic printed, rather than after 30
   minutes of failed passes.
4. **A width on a power net is checked against its cited current.** If the net
   has `Board.expect_current()`, `pcbcheck.ipc_width()` gives the floor. If it
   has none, the class still routes and the report says CANNOT DETERMINE with
   the sentence rev A already wrote: no published running current exists for
   these servos, so the copper's capacity is what is stated, not the demand.
5. **`pour(after=True)` is the default and `after=False` is refused** unless the
   caller passes `why=`, because rev A measured what the other order costs.
6. **A net in no class is a FAIL**, named. A net in two classes is a FAIL,
   naming both. A pattern (`i2s3/*`) matching nothing is a FAIL, listing the
   nets that exist.
7. The report per class: nets, width, effort, via_cost, joins made, joins still
   open by name, and seconds. `autoroute()` returns `[(net, why)]` for what is
   open and there is no flag to silence it.

### Rev B's numbers, for the 15 Feetech HD-1910-C001

From `research/hd1910-servo-2026-09-17/README.md`: 2 A stall each at 7.4 V, 15
servos, AMP 2.0-3P connector, pin 1 signal, 2 Vcc, 3 GND, TTL half-duplex
1 Mbps, 4 to 8.4 V.

15 x 2 A = 30 A of stall current, which no 2-layer 1 oz trace carries.
`ipc2221_amps(0.8)` = 2.034 A. **The gap is a factor of 15.** That is a rev B
design decision, not a tooling one, and it belongs in a separate note. What the
tooling must do is refuse to call it PASS: declare
`b.expect_current("SERVO_V", 30000, cite="15 x HD-1910-C001 stall 2 A at 7.4 V, "
"vendor PDF")` and let `power_width` report FAIL with both numbers. A meter that
cannot fail on 30 A into 0.8 mm is a decoration.

---

## 7. Where the code goes

**All three tools go in `ce-pcb`, none in the microduck repo.** P11 rule 1:
the gap is a work item in the task that hit it, the capability goes in the core
app plus its docs in the same session, and a one-off script that dies with the
task is the defect. `ce-pcb/README.md` already carries the same rule:
"two designs had already written it by hand ... two copies of a workaround is a
missing capability, not two careless authors."

### Files to add

| file | lines, estimated | what |
|---|---|---|
| `ce-pcb/cepcb/meter.py` | 400 | `Facts`, `read_kicad()`, `read_board()`, the 10 rows, `measure()`, `report()` |
| `ce-pcb/cepcb/metercli.py` | 90 | argument parsing and the table, the shape of `cepcb/keepoutcli.py` |
| `ce-pcb/bin/meter` | 20 | dispatcher, the shape of `bin/keepout` |
| `ce-pcb/cepcb/connplace.py` | 350 | `ConnPlacer(Placer)`, the score, the three moves, the search |
| `ce-pcb/cepcb/routeplan.py` | 200 | `Class`, `RoutePlan`, the 7 rules, the report |
| `ce-pcb/tests/test_meter.py` | 250 | one deliberate break per row |
| `ce-pcb/tests/test_connplace.py` | 200 | determinism, every refusal, a known-bad placement improved |
| `ce-pcb/tests/test_routeplan.py` | 150 | order refusal, lattice refusal, unclassed net, pour order |
| `ce-pcb/docs/layout-quality.md` | — | the three tools, verb by verb, with real output |

Plus two edits to existing files:

| file | edit |
|---|---|
| `ce-cad/cecad/pcbfab.py:741` | `B.Silk` -> `B.SilkS`, `F.Silk` -> `F.SilkS`. Then re-run the DRC on rev A's file and record what KiCad says. Check `pcbfab.py:891` and `:963`, which carry the same names, and every Gerber filename mapping that depends on them |
| `ce-pcb/README.md`, `ce-pcb/CLAUDE.md` | the three new tools in the layout table and the rules list |

### What goes in the microduck repo

Only rev B's own board and its notes:

```
electronics/robot-hat-revb/
  board.py            the board, written against cepcb or cecad.pcb
  README.md           what it carries, every decision named
  notes/03-tooling-survey.md    this file
  out/                built output
```

Rev A stays untouched. `AGENTS.md` line 6: "Preserve superseded part and
connection iterations through TRIAD. Never edit" them in place.

---

## 8. A day's work, in order

1. **30 min.** Fix `pcbfab.py:741`, re-run `bin/pcb --cli pcb drc` on rev A's
   `.kicad_pcb`, record what KiCad actually says about rev A. This is the first
   independent verdict the board has ever had.
2. **3 h.** `meter.py` + `metercli.py` + `bin/meter`, KiCad reader first, the
   Board reader second. Run it on rev A and on
   `ce-pcb/examples/aht20_breakout/` (a board with a recorded PASS).
3. **1 h.** `tests/test_meter.py`. Break all 10 rows and watch each one fail its
   own row.
4. **2 h.** `routeplan.py` + its test. Smallest of the three and it retires rev
   A's five untitled autoroute calls.
5. **3 h.** `connplace.py` + its test. Seed from rev A's placement, run 60
   seconds, run the meter on the result, report the delta per term.
6. **30 min.** `docs/layout-quality.md` with the real output pasted in, and the
   `README.md` / `CLAUDE.md` rows.

Rev B's board itself is the next session. The tooling has to exist first, or rev
B is rev A with different coordinates.

---

## 9. CANNOT DETERMINE

Each of these is a measurement a later session takes, not a question for a
person.

1. **Whether rev A's `.kicad_pcb` loads once the layer name is fixed.** Measured
   today only as far as the refusal at line 7. Other tokens may fail after it.
2. **Whether KiCad's DRC agrees with `cecad/pcbcheck.py`'s 8 FAILs.** Two
   independent checkers on one board is the useful comparison and nobody has run
   it.
3. **Whether `cecad/pcb.py`'s `_islands()` pour optimism hides an island on rev
   A.** Its own comment says it is optimistic. The `pour_islands` row is what
   settles it.
4. **What the servo bus actually draws.** 15 x 2 A stall is a ceiling, not a
   demand. The vendor PDF publishes stall and no running figure, exactly as
   ROBOTIS published 17 mA standby and 1.47 A stall and no running figure for
   the XL330. Rev B states the ceiling and reports CANNOT DETERMINE on the
   demand.
5. **Whether `cepcb/place.py`'s `Placer` runs on a rectangular polygon board.**
   Its docstring is written around a Ø30 mm disc and its `solve()` refuse path
   tests a courtyard diagonal against `2 * self.r`, an inscribed radius derived
   from the bounding box. On a 65 x 30 mm board that radius is 15.0, so a part
   with a 30 mm courtyard diagonal would be refused although it fits. That is a
   defect to fix in `ce-pcb` before `connplace.py` stands on it.
6. **The decoupling distance rev B should hold.** `DECOUPLE = "100n"` at
   `board.py:285` is marked "OUR practice — no fetched source states the HAT's
   decoupling values". The 3 mm in the brief is a good working number and it has
   no citation, so `couple()` records it as a declared choice with that sentence
   attached, and the row reads CANNOT DETERMINE until a datasheet figure is
   fetched.

---

## 10. Files read for this survey

- `ce-designs/microduck/electronics/robot-hat/board.py` (897 lines)
- `ce-designs/microduck/electronics/robot-hat/README.md`, `out/fab/README.txt`
- `ce-designs/microduck/docs/HANS-SAYS.md`
- `ce-designs/microduck/electronics/netlist.py` (function list)
- `ce-pcb/CLAUDE.md`, `ce-pcb/README.md`
- `ce-pcb/cepcb/place.py`, `publish.py`, `route.py`, `mlcheck.py`, `board.py`
- `ce-cad/cecad/pcb.py`, `pcbcheck.py`, `pcbroute.py`, `pcbview.py`, `pcbfab.py`
- `ce-workshop/PROTOCOLS.md` P11
