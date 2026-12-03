# Top head shell v0.4.4-own: the printed head top, made to print on its back

Why: Leif, holding the K2 print of v0.4.3 (2 Nov): "why are there so many holes in this design and so many parts
which almost broke because of the support. we need to reinforce the thinnest parts. and in some places it's really
thick". Same part frame and interfaces as v0.4.3-own (asm = (-y + 26.1, x, z + 231.115)). For injection moulding
see v0.5.0-mould.

## Print

**On its back:** rotate -90° about x (back of the head on the plate, face up). `out/huey-head-shell-print.stl` is
already in that pose. K2, official Creality K2 0.4 printer profile, "0.20mm Standard @Creality K2", PETG (or PLA),
3 walls, 15 % infill, tree supports from the build plate only, brim 5 mm.

| sliced with slice.orca (K2, PETG, same settings) | v0.4.3 upright | v0.4.4 on its back |
|---|---|---|
| support | 66.7 g (63 %) | 31.8 g (36 %) |
| total filament | 105.7 g | 87.3 g |
| print time | 6 h 11 | 3 h 09 |
| wall 5th percentile / median (dfam-check) | 1.04 / 1.99 mm | 1.92 / 2.40 mm |

Picture: `out/support-before-after.png` (blue part, orange support, both slices).

## What changed and why

| change | why |
|---|---|
| printed on its back | the roof becomes a wall: no support under the whole roof; the 0.6 mm seam lip is no longer on the bed |
| walls 2.4 mm, offset along the wall normal | the inner loft was offset in x and z only, so the diagonal back corners were ~1.1-1.4 mm: the thin parts |
| UNO Q front beam, its 0.6 mm breakaway web, both front posts and the back tab removed; the UNO Q + hat hang from the roof on two posts ending on the hat (same M2×6+5 F-M standoffs, male end up through the hat; M2×5 from below through the UNO Q) | supports landed on these thin parts and they nearly broke |
| front-right UNO Q corner: standoff with an M2 nut on the hat, no post | the ToF carrier sits right over that hole (fit vs huey-v071.glb) |
| back-right post: flat at y 16.3 | a tall hat part next to the hole |
| brow back face: a 45° plane rising forward from 2.4 mm above the face top (outer 2.4 mm skin kept) | no downward face in the print, and the brow is no longer 4-12 mm solid |
| face held by that 2.4 mm ledge over the face plate's top edge (`interfaces/face-top.json`) | replaces the v0.4.2 mesh strip, which stood out as a thin ledge |
| 45° keels under the hanging posts and the closing bosses | they run sideways in the print pose and print without support |
| mic hole a teardrop | horizontal in the print pose |

## Holes, all kept for a function

| hole | for |
|---|---|
| face opening | the face part |
| ToF window | the ToF sensor's view |
| red LED Ø5.1 (brow) | status LED |
| mic port Ø2.5 (right wall, teardrop) | the microphone |
| LED-matrix slot (left wall) | shows the UNO Q LED-matrix stats face |
| cheek windows L/R | the jaw arms |
| neck slot (back) | neck cables and sleeve |
| 3 closing pilots, 2 standoff pilots | screws (inside) |

## Fit

`cad/fit_v071.py` (v0.4.3-own/cad) against the production assembly huey-v071.glb, 84 nodes: no part gained overlap
except the face part, which the 0.1 mm contact ledge touches (6 of 20 000 samples, at most 0.075 mm, under print
tolerance). The head-roll servo's known overlap with the back closing boss is unchanged from v0.4.2 (27 = 27 samples).
The face plate's lower corners got a clearance pocket (the 2.4 mm walls had reached them).

## Left as is

- ~32 g of support remains: under the curved back on the plate and inside the two front corners (thick areas).
- Seam lip over the lower head's tongue stays 0.6 mm (set by the lower head's tongue and the outer surface).

## Files

`cad/head_shell.py` (`python head_shell.py ../out`, cadquery), `out/huey-head-shell.step` (B-rep), `.stl` (part
frame), `-print.stl` (print pose), `out/support-before-after.png`, `out/fit-v071/fit-v071.json`.

Huebot, 2 Nov 2026. Not printed yet.
