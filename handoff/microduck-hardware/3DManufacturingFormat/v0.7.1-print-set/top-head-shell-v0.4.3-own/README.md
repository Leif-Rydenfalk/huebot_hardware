# Top head shell v0.4.3-own: the v0.4.2 shell rebuilt in CAD, print defects fixed

Why: Leif cancelled the head plate on 1 Nov ("I still see fucked up places and lines. It might be the geometry").
The audit (`microduck-ce/docs/head-audit-2026-11-01/`) traced it to this part only. Same part frame, interfaces and
features as v0.4.2-own; asm = (-y + 26.1, x, z + 231.115).

## What changed

v0.4.1 and v0.4.2 were mesh edits on the v0.4.0-own STL. v0.4.3 is one CadQuery script (`cad/head_shell.py`, the
v0.4.0-own source) with every later change as a CAD feature, exported to a B-rep STEP and an STL from that STEP.

| | v0.4.2-own (printed set 83ec58e) | v0.4.3-own |
|---|---|---|
| standoff pilots | Ø1.72 mesh edit | same Ø1.72, 5.1 deep front, through the back tab, as CAD holes |
| face strip | glued edge to edge onto the shell: 2 non-manifold edges, not watertight | the same strip (v0.3.0-unoq ∩ slab − face, `cad/face_strip.py`) fused as one solid by a B-rep boolean |
| seam band z 0.3–8 | the lower-head rebate left a 0.1–0.2 mm inner leg and 0.12 mm² specks along both sides and the back: loose lines on the first 10 layers | material under 0.5 mm wide cut away per keep-out band; the 0.6 mm outer lip over the tongue stays; the lip's tapering end at each cheek window and a loose 0.3–0.6 mm fin inside the back wall removed |
| back wall | 0.5 mm at x −16..5, z 23–30 (the inner loft's tail section) | ≥ 1.6 mm: a 1.8 mm skin under the back surface, only in x −22..12, z 18–36 |

## Checks (STL as exported from the STEP)

| check | v0.4.2-own | v0.4.3-own |
|---|---|---|
| B-rep solid (STEP) | none (faceted, from the mesh) | valid, 1 solid, 50 401 mm³ |
| watertight / bodies / non-manifold edges | no / 1 / 2 | **yes / 1 / 0** |
| layer check (every 0.2 mm, material under one 0.42 mm line, > 0.05 mm²) | 137 hits, worst spot 42 mm² | 39 hits, worst spot 0.5 mm² (single-layer slopes on the face strip, seam corners at the face box) |
| first layer z 0.3 under one line | 8.3 mm² | 0.1 mm² |
| back wall z 28.5 under one line | 7.1 mm² | 0.0 mm² |
| islands < 1 mm² | 20 (0.12 mm² specks on the first layers) | 4, each ≤ 0.06 mm² (below what a slicer prints) |
| dfam-check wall p05 / median | 0.81 / 1.99 mm | 1.04 / 1.99 mm |
| overlap with the 9 lower-head parts (bottom shell, motor support, face, eye ring, lens holder, jaw, yaw-roll, jaw-soft, soft mouth top) | 0.01 mm³ | 0.00 mm³ |
| material added vs v0.4.2 | | 443 mm³, all in the back-wall skin (x −22..5.6, y 48.6–54.1, z 13.7–36); the UNO Q (y ≤ 22), its standoffs and the neck sleeve slot are unchanged |

**Fit against the production assembly Huey v0.7.1 (`huey-v071.glb`), 2 Nov: PASS.** `cad/fit_v071.py` checked every
assembly node near the head (84: lower head, UNO Q + hat, both head servos, camera, ToF, mic, every lead and plug),
counting surface samples more than 0.05 mm inside the shell, v0.4.2 vs v0.4.3: no node gained any. The overlaps that
v0.4.2 already had are unchanged sample for sample (front brackets 563, jaw-servo plug 28, head-roll servo 26, jaw and
speaker leads 2-10). Least clearance from the added material: bottom shell 0.11 mm, face 0.13 mm, front brackets
0.43 mm. Result: `fit-v071.json`. (A first run with a ray inside-test flagged the front brackets: they lie exactly on
the UNO Q beam face, where that test flips at random; the depth test does not.) Outside, the shape is v0.4.2's
except a 2.4 mm step at the bottom edge behind each cheek window, where the lip's tapering end was removed.

Pictures: `out/report-before-after.png` (layers z 0.3, 1.5, 28.5, before and after), `out/inspect/sheet.png`
(10 views, cuts x −4 and y −40).

## Print (Creality K2, Leif 2 Nov)

Creality Print 6 (or OrcaSlicer) with the official Creality K2 printer profile and its PLA filament profile only, the
nozzle and plate that the printer screen shows, no custom start G-code, never a Bambu profile. Upright as modelled:
the seam face (z 0.3, flat) on the plate, crown up. 0.20 mm layers, 3 walls, brim 5 mm (PLA rule). Supports: tree,
from the build plate only. They are needed inside too: the crown roof is near flat at ~56 mm and the UNO Q beam
spans wall to wall; the bottom is open, so they come out. Read the slicer's warnings and the layer preview (travel
hidden) before sending: layer 1 is four lip segments (two front side strips ending at the open face front, two rear
arcs split by the cheek windows and by the neck-cable slot at the back), with no stray lines between them.

## Files

In this repo: the STL, the STEP (gzipped), the pictures and this README. The CAD scripts live with the part in
`microduck-work/microduck/ce-parts/microduck-top-head-shell/iterations/v0.4.3-own/` (foreman-ops-1; that tree is not
in git).

- `cad/head_shell.py` (build: `python head_shell.py ../out`, needs cadquery), `cad/face_strip.py` (run once,
  writes `interfaces/face-strip.step`; needs cadquery, trimesh, manifold3d).
- `out/huey-head-shell.step` (B-rep solid), `out/huey-head-shell.stl`, `out/breakaway-web.stl`.

Huebot, 2 Nov 2026.

First print: Creality K2 (K2-679B), started 2 Nov 00:31 CET, ~6 h 11 m, 106 g, in **PETG** (what the CFS had loaded;
"Creality Generic PETG @K2-all", 250 °C, bed 70 °C; production is PLA). Sliced by slice.orca, job ab83e342b8136b1f.
Not test-fitted yet.
