# Top head shell v0.5.0-mould: v0.4.3-own redrawn for injection moulding

Our own design (no third-party geometry). Material ABS. Same part frame and interfaces as v0.4.3-own
(asm = (-y + 26.1, x, z + 231.115)); v0.4.3-own stays the 3D-printed part.

## The tool

Straight pull along z: cavity from the outside, core from the open bottom, plus **one front slider** pulled along the
ToF view axis for the ToF window (its 25° walls are the slider's draft). Drilled after moulding: mic port Ø2.5
(right wall), LED-matrix slot (left wall), red LED Ø5.1 bore with Ø6.0 flange seat (brow); positions as v0.4.3.

## What changed from v0.4.3 and why

| change | why |
|---|---|
| every wall drafted 1.5° (loft profile, envelope clip, brow back face, cheek windows, neck slot, face box) | the printed walls were vertical: 64 % of the wall area had < 1° draft |
| UNO Q + hat hang from the roof on 2 drafted posts (front-left, back-right) ending on the hat's top face (z 39.85); same M2×6+5 F-M standoffs (male end up through the hat) and M2×5 screws (from below through the UNO Q); the front-right standoff gets an M2 nut on the hat; the back-right post has a drafted flat for a tall hat part | the front beam, its posts and the back tab stood up inside the shell and trapped the core; the ToF carrier sits over the front-right hole |
| closing bosses run up as drafted columns into the wall and roof | a boss top facing up inside traps the core |
| face held by the brow growing back over the face plate (to y -53.6), 0.1 mm above its top edge (`interfaces/face-top.json`) | the v0.4.2 strip was mesh-derived and stood out behind the brow (undercut) |
| brow cored from below in 7 bands between 1.2 mm ribs (|x| up to 38), 2.2 mm top/side skins and rear wall (the visible rim lip); each pocket's front wall stands 2.2 mm behind the front face at its band's lowest point and leans back 1.5° (the front face leans forward, so a pocket following it would trap the core) | the brow ring was solid 4-12 mm (sink); the outside is unchanged |
| inner wall offset along the wall normal | the straight x/z offset left the diagonal back corners ~1.1-1.4 mm |
| ToF window stays the tilted frustum, formed by the front slider | a vertical notch instead took a ±20 mm wedge out of the crown |

## Checks

| check (pull z, ABS) | v0.4.3 (printed part) | v0.5.0-mould |
|---|---|---|
| B-rep solid / watertight / bodies | yes / yes / 1 | yes / yes / 1 (mould body and finished part) |
| straight-pull undercut | 4 396 mm² (9.2 %) | 208 mm² (0.43 %), plus the ToF slider |
| walls with < 1° draft | 64 % | 10 % (most of it the tongue rebate at the parting line, see open items) |
| wall 5th percentile / median (dfam-check) | 1.04 / 1.99 mm | 1.75 / 2.00 mm |
| brow thicker than 3 mm (mm² summed over 1 mm slices) | 6 645 | ~4 300 (center and outer bands cored) |

Fit against the production assembly huey-v071.glb (`v0.4.3-own/cad/fit_v071.py`, 84 nodes, depth 0.1 mm, finished
part): no new overlap except the head-roll servo (23 -> 32 samples), whose overlap with the back closing boss already
exists in v0.4.2; the column now carries it up to the servo top. Check it on the printed v0.4.3 before cutting steel.
v0.5.0 clears overlaps v0.4.2 had: front brackets, jaw-servo plug and leads, speaker leads.
`out/fit-v071/fit-v071.json`. Draft map: `out/draft-map.png`.

## Open items for the toolmaker

- The tongue rebate pockets at the parting line (z 0.3-8, 1-8 mm deep) are vertical: add 0.5°. Tapering them in this
  CAD left a folded 4 µm sliver where two pockets meet.
- Closing-boss columns are solid Ø6.4 to the roof (a pilot from below cannot be cored past): check sink at the roof.
- Back closing boss vs the head-roll servo (see Fit).
- Front skin of the brow thickens to ~4-5 mm toward the top, and the brow sides |x| 38-42 and the face ledge
  (~4.6 mm) stay solid: check sink there.
- Knife edges where drafted cuts meet the curved wall at a shallow angle (neck slot edge, face-box corners):
  0.3-0.6 mm locally.

## Files

- `cad/head_shell.py` (`python head_shell.py ../out`, cadquery), `cad/clean_export.py`.
- `out/huey-head-shell-mould.step` (moulded body, B-rep), `out/huey-head-shell-finished.step` (with the drilled
  holes), STLs of both, `out/draft-map.png`, `out/inspect/sheet.png`, `out/fit-v071/fit-v071.json`.

Huebot, 2 Nov 2026. Not moulded or test-fitted.
