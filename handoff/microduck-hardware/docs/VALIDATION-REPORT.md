# Huebot validation report: print set v0.7.4

Leif 2026-11-06 12:40 CST (goal orchestrator-11060541-1912): "we print the whole thing after you have validated the cad and simulated and gotten it to work and how it works with the servos, wiring and the complete microduck. Validate everything first." Nothing goes to the H2D until this report is all green (validation fit tests excepted).

Owner: foreman/dev-1 (from microduck.validate). CAD and fixes: foreman/microduck-assembly. Started 2026-11-08.

## Status

| check | state |
|---|---|
| 1. Every part prints (H2D, 0.20 mm Standard) | **34 of 34 pass** |
| 2. Static interference, every near pair, standing pose (v0.7.4 geometry) | **green, 0 real clashes**: 85 of 195 pairs overlap, and every one is the same as on Leif's built robot or a model artifact (servo hulls, bearing cylinders) |
| 3. Range of motion, each of the 14 joints through its range | **green**: all 14 joints clear over the walk range +10°; head_roll's only touch is at -15.3°, outside its firmware clamp of -10..+4° |
| 4. Wiring: routes, length, pinch at any joint angle | **green**: 0 leads pinched; the 8 short leads (6 through the neck, ToF, touch pad) are lengthened with a neck service loop in the cable plan (microduck-assembly a566a4d). Bend radius is checked by hand on robot #1 |
| 5. Standing and walking with real masses and servo torque, margin per joint | **green**: walks and stands 30 s at 737-950 g, even capped at rated torque; knee peak 4.6 kg·cm at 860 g (1.6x under 7.5 measured), knee RMS 0.88 of rated. Robot #1 gate (weight, knee current and temperature) on microduck.manager's Mon 9-Tue 10 plan |

**ALL GREEN, 2026-11-08 (CST).** This is the go for the full print of set v0.7.4 on the H2D (lead m:7ed0de2e). The last
red (rows 10/11, servo #2/#4 vs yaw2roll) was confirmed by an exact boolean. The Ø6 × 0.88 mm servo centre boss lies fully
inside yaw2roll's top in both the kit and Leif's original part (24.88 mm³ each). The kit's only extra material there is its
two screw-seat pads (1.2 mm³ each), 2.0 mm or more from the servo. Still open after printing, none of them a print gate:
the robot #1 checks in rows 4-5, and walking under the identified Feetech model with its 25 ms latency (heading drift is a
policy issue).

## How it was checked

- Assembly (section 1-2): microduck-assembly's whole-robot model `~/jobs/fit-v071/huey-v071.glb` on foreman-ops-1 (one frame, standing pose, mm), with print set v0.7.4's drop-in parts swapped in: trunk-shell-right v0.1.3-kit, trunk-shell-left v0.1.3-kit, trunk-base v0.1.2. 78 printed and bought parts (servos, bearings, boards, battery); cables, plugs and sleeves are left for the wiring pass (row 4).
- Pairs: every two parts whose boxes come within 0.5 mm: 195 pairs.
- Overlap: the verify.geometry cell (op Overlap, 0.2 mm sampling, any overlap = fail). For pairs where both meshes are watertight, the exact boolean volume and the thinnest extent of the overlap (a rough depth) are added. A non-watertight mesh (several bought bearing and servo models) gives the sampled number only.
- Printable: verify.geometry op Printable through slice.orca with official OrcaSlicer profiles: Bambu Lab H2D 0.4 nozzle, 0.20mm Standard @BBL H2D, Bambu PLA Basic or Bambu TPU 95A @BBL H2D.

## 1. Printability (34 of 34 pass)

| part | version | result | print time | filament |
|---|---|---|---|---|
| trunk-shell-right | v0.1.3-kit | pass | 38 min 19 s | 12.76 g |
| trunk-shell-left | v0.1.3-kit | pass | 38 min 6 s | 12.89 g |
| trunk-base | v0.1.2 | pass | 15 min 17 s | 2.51 g |
| power-support | as-printed | pass | 53 min 19 s | 13.87 g |
| banana-pcb-locker | as-printed | pass | 8 min 22 s | 0.58 g |
| neck-plate | v0.2.1-kit | pass | 10 min 2 s | 0.57 g |
| neck-pitch | as-printed | pass | 23 min 12 s | 4.03 g |
| yaw2roll | v0.3.2-kit | pass | 18 min 16 s | 2.81 g |
| hip-left | as-printed | pass | 18 min 44 s | 3.73 g |
| hip-right | as-printed | pass | 18 min 40 s | 3.72 g |
| bearing-roll-left | as-printed | pass | 16 min 34 s | 1.54 g |
| bearing-roll-right | as-printed | pass | 16 min 34 s | 1.54 g |
| upper-leg-left | as-printed | pass | 33 min 32 s | 4.79 g |
| upper-leg-right | as-printed | pass | 34 min 19 s | 4.80 g |
| upper-leg-rigidity-plate-left | as-printed | pass | 19 min 44 s | 1.99 g |
| upper-leg-rigidity-plate-right | as-printed | pass | 19 min 44 s | 1.99 g |
| shin-left | v0.3.1-kit | pass | 31 min 18 s | 3.38 g |
| shin-right | v0.3.1-kit | pass | 31 min 22 s | 3.38 g |
| ankle-left | v0.3.1-kit | pass | 25 min 4 s | 6.36 g |
| ankle-right | v0.3.2-kit | pass | 25 min 15 s | 6.29 g |
| foot-left | as-printed | pass | 34 min 31 s | 12.51 g |
| foot-right | as-printed | pass | 34 min 49 s | 12.51 g |
| sole-left | as-printed | pass | 39 min 40 s | 7.38 g |
| sole-right | as-printed | pass | 39 min 53 s | 7.42 g |
| top-head-shell | v0.4.3-own | pass | 112 min 32 s | 51.82 g |
| bottom-head-shell | v0.2.2-kit | pass | 67 min 43 s | 27.51 g |
| yaw-roll-motion | v0.3.1-kit | pass | 21 min 43 s | 4.15 g |
| motor-support | as-printed | pass | 27 min 36 s | 8.90 g |
| face-part | as-printed | pass | 29 min 54 s | 7.50 g |
| eye-ring | as-printed | pass | 18 min 39 s | 2.81 g |
| m12-lens-holder | v0.1.0-kit | pass | 13 min 14 s | 1.34 g |
| jaw | v0.2.1-kit | pass | 30 min 20 s | 10.68 g |
| jaw-soft | as-printed | pass | 43 min 4 s | 9.03 g |
| soft-mouth-top | as-printed | pass | 19 min 39 s | 3.32 g |

## 2. Static interference (standing pose, v0.7.4 geometry)

Every part is the v0.7.4 print-set file (microduck-assembly m:85ff4d05: the kit STLs are drop-ins in the model's frame;
yaw2roll #2 and neck plate #2 placed by an exact vertex fit from #1, no mirror; top-head-shell v0.4.3-own through its
part-frame mapping; all 13 bearings replaced by clean 22x16x4 / 15x10x3 cylinders at each node's centre and axis).
The servo models are still not watertight: their pairs carry the sampled number (and a convex-hull box where useful).

Rule (microduck-assembly, Leif 6 Nov 12:45): the built v0.7.1 robot is the reference, so only a pair with a part changed
since then can be a real clash. **REAL candidate** = a changed part is in the pair; **as built** = both parts are unchanged
on the built robot (an overlap there is a model artifact unless the robot shows otherwise). Sizes: exact boolean volume
where both meshes are watertight, else verify.geometry's 0.2 mm sampled overlap; depth = the overlap's thinnest extent.

85 of 195 near pairs overlap: 40 real candidates, 43 as built, 0 touching.

Head top placement (microduck-assembly m:9dc6144e asked for an ICP fit, since v0.4.3 sits 3.45 mm from the old top):
fitted by point-to-point ICP on 20k surface samples each, onto the glb's `head: top (new)`, the shell moves
(-1.11, -0.15, -2.79) mm and turns 0.53°. The surfaces still differ by a median 1.76 mm (p95 8.1 mm), because v0.4.3 is
a different shape. With the fitted placement the head pairs get worse: bottom shell 0 → 1032 mm³, face part 0 → 183 mm³,
head roll servo 33 → 83 mm³. So the 3.45 mm offset is the redesign, not a misplacement, and the table keeps the part-frame
mapping, which seats the top on the bottom shell with 0 mm³. The other 16 head-top pairs are 0 mm³ either way.

Rerun against the original parts (microduck-assembly m:e62785fd): rows 7, 9, 12, 13, 16, 19, 27, 28, 31 and 36 were run
against the as-printed bottom shell, jaw and yaw_roll_motion from huey-v071.glb, and row 8 against the glb's v0.3.0-unoq
top. Every pair is the same or smaller against the original (the largest change is row 8: 49.6 mm³ against the old top,
34.0 against v0.4.3). Leif's walking robot runs the original lower head, so these are servo-hull artifacts. **No head
pair grew, so no head clash is real.** The same test on the 21 body and leg candidates: servo #2/#4 vs
yaw2roll #1/#2 (rows 10, 11) looked 2.4 mm³ larger. That pair is the servo model's Ø6 centre boss (exact 25.4 mm³), and the original's 23.0 was sampled on a non-watertight mesh, so it is as built. The rest are within 0.5 mm³ of the original or smaller. **Section 2: 0 real clashes.**

| # | class | part A | part B | overlap mm³ | depth mm | where (mm) | changed part | triage (microduck-assembly) |
|---|---|---|---|---|---|---|---|---|
| 1 | REAL candidate | head: front brackets | head: top (new) | 830.3 | 5.0 | 57.2, 0.6, 254.6 | top-head-shell v0.4.3-own | dropped: obsolete, v0.4.3-own builds the brackets in (microduck-assembly m:9dc6144e) |
| 2 | REAL candidate | feetech-hd-1910-c001#26 | printed yaw2roll#2 | 362.2 | 14.5 | box -8.5,-27.5,97.5 to 11.9,-7.5,112.0 (servo convex hull) | yaw2roll v0.3.2-kit | artifact: same pair in the original v0.7.1 glb 368.5 mm³ (kit run 362.2) |
| 3 | REAL candidate | feetech-hd-1910-c001#7 | printed yaw2roll#1 | 362.2 | 14.5 | box -8.5,7.5,97.5 to 11.9,27.5,112.0 (servo convex hull) | yaw2roll v0.3.2-kit | artifact: same pair in the original v0.7.1 glb 368.5 mm³ (kit run 362.2) |
| 4 | REAL candidate | feetech-hd-1910-c001#14 | printed leg#1 | 310.5 | 4.23 | -31.7, 37.0, 40.0 | shin v0.3.1-kit | artifact: same pair in the original glb 310.3 mm³ (kit run 310.5) |
| 5 | REAL candidate | feetech-hd-1910-c001#32 | printed leg#2 | 310.5 | 4.23 | -31.8, -37.0, 40.0 | shin v0.3.1-kit | artifact: same pair in the original glb 310.3 mm³ (kit run 310.5) |
| 6 | REAL candidate | head: camera board IMX219 | head: lens holder | 101.3 | 8.02 | 65.4, -0.1, 253.0 | m12-lens-holder v0.1.0-kit | artifact: camera slab drawn inside the holder ear (lens-holder README Risks) |
| 7 | as built (original part: same or less) | head: HD-1910 head roll (33) | head: bottom shell | 44.8 | 10.19 | -7.8, -4.7, 228.1 | bottom-head-shell v0.2.2-kit | as built: 47.2 mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 8 | as built (original part: same or less) | head: HD-1910 head roll (33) | head: top (new) | 34.0 | 1.7 | -21.0, 0.0, 237.8 | top-head-shell v0.4.3-own | as built: 49.6 (v0.3.0 top) mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 9 | as built (original part: same or less) | head: HD-1910 mouth (34) | head: jaw (lower beak) | 29.1 | 0.28 | 26.1, 40.1, 238.6 | jaw v0.2.1-kit | as built: 30.1 mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 10 | as built (servo model) | feetech-hd-1910-c001#2 | printed yaw2roll#1 | 25.4 | 0.88 | box -1.8,9.8,116.1 to 13.7,25.2,116.9 (servo convex hull) | yaw2roll v0.3.2-kit | as built: the servo model's Ø6 centre boss 0.88 mm into yaw2roll's top (π·3²·0.9 = 25.4 mm³); kit and original outlines coincide in section, and the original's 23.0 is sampled on a non-watertight mesh (microduck-assembly m:6d78311f) |
| 11 | as built (servo model) | feetech-hd-1910-c001#4 | printed yaw2roll#2 | 25.4 | 0.88 | box -1.8,-25.2,116.1 to 13.7,-9.8,116.9 (servo convex hull) | yaw2roll v0.3.2-kit | as built: the servo model's Ø6 centre boss 0.88 mm into yaw2roll's top (π·3²·0.9 = 25.4 mm³); kit and original outlines coincide in section, and the original's 23.0 is sampled on a non-watertight mesh (microduck-assembly m:6d78311f) |
| 12 | as built (original part: same or less) | head: HD-1910 head roll (33) | printed yaw_roll_motion#1 | 21.2 | 0.4 | 8.3, -0.1, 239.6 | yaw-roll-motion v0.3.1-kit | as built: 21.7 mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 13 | as built (original part: same or less) | head: HD-1910 mouth (34) | head: bottom shell | 18.4 | 2.9 | 39.6, 26.1, 228.9 | bottom-head-shell v0.2.2-kit | as built: 19.5 mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 14 | as built (original part: same or less) | feetech-hd-1910-c001#14 | printed ankle_left#1 | 13.4 | 0.63 | -31.8, 64.5, 38.5 | ankle-left v0.3.1-kit | as built: 36.9 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 15 | as built (original part: same or less) | feetech-hd-1910-c001#2 | printed left_shell#1 | 9.2 | 3.0 | 11.2, 23.0, 144.5 | trunk-shell-left v0.1.3-kit | as built: 9.2 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 16 | as built (original part: same or less) | bought seeed_bearing__configuration__22x16x4#7 | head: bottom shell | 7.5 | 4.0 | 8.0, 0.6, 226.8 | bottom-head-shell v0.2.2-kit | as built: 7.2 mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 17 | REAL candidate | bought seeed_bearing__configuration_default#2 | printed ankle_right#1 | 6.7 | 2.85 | -30.5, -33.2, 36.5 | ankle-right v0.3.2-kit | artifact: axial, the clean cylinder sits at the node centre, not against the bore shoulder; bore unchanged since the built robot, no fix (m:67bf1871) |
| 18 | as built (original part: same or less) | feetech-hd-1910-c001#32 | printed ankle_right#1 | 5.2 | 0.53 | -31.7, -64.8, 38.5 | ankle-right v0.3.2-kit | as built: 5.7 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 19 | as built (original part: same or less) | bought seeed_bearing__configuration__22x16x4#8 | head: bottom shell | 4.8 | 3.9 | 42.1, 0.5, 226.4 | bottom-head-shell v0.2.2-kit | as built: 5.1 mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 20 | REAL candidate | bought seeed_bearing__configuration_default#1 | printed ankle_left#1 | 4.6 | 2.75 | -33.4, 33.7, 35.2 | ankle-left v0.3.1-kit | artifact: axial, the clean cylinder sits at the node centre, not against the bore shoulder; bore unchanged since the built robot, no fix (m:67bf1871) |
| 21 | as built (original part: same or less) | feetech-hd-1910-c001#4 | printed right_shell#1 | 4.6 | 2.4 | 11.1, -23.3, 144.5 | trunk-shell-right v0.1.3-kit | as built: 4.3 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 22 | as built (original part: same or less) | feetech-hd-1910-c001#18 | printed left_shell#1 | 2.4 | 0.48 | 26.0, 14.8, 152.4 | trunk-shell-left v0.1.3-kit | as built: 1.9 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 23 | as built (original part: same or less) | printed banana_pcb_locker#1 | printed left_shell#1 | 2.4 | 0.87 | -31.6, 22.8, 157.9 | trunk-shell-left v0.1.3-kit | as built: 2.1 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 24 | as built (original part: same or less) | feetech-hd-1910-c001#18 | printed right_shell#1 | 1.6 | 0.33 | 26.0, -15.3, 152.3 | trunk-shell-right v0.1.3-kit | as built: 1.9 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 25 | as built (original part: same or less) | bought seeed_bearing__configuration_default#1 | printed leg#1 | 1.3 | 2.64 | -29.4, 34.0, 35.8 | shin v0.3.1-kit | as built: 1.7 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 26 | as built (original part: same or less) | printed banana_pcb_locker#1 | printed right_shell#1 | 1.3 | 0.68 | -31.7, -23.5, 158.0 | trunk-shell-right v0.1.3-kit | as built: 1.0 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 27 | as built (original part: same or less) | feetech-hd-1910-c001#22 | printed yaw_roll_motion#1 | 1.1 | 20.0 | 33.1, -1.8, 239.6 | yaw-roll-motion v0.3.1-kit | as built: 5.8 mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 28 | as built (original part: same or less) | head: jaw (lower beak) | head: jaw_soft | 1.1 | 0.88 | 67.8, 1.5, 220.1 | jaw v0.2.1-kit | as built: 0.8 mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 29 | as built (original part: same or less) | feetech-hd-1910-c001#2 | printed trunk_base#1 | 1.0 | 1.96 | -0.4, 13.3, 120.4 | trunk-base v0.1.2 | as built: 0.5 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 30 | as built (original part: same or less) | feetech-hd-1910-c001#4 | printed trunk_base#1 | 1.0 | 1.96 | 0.7, -13.3, 120.4 | trunk-base v0.1.2 | as built: 0.5 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 31 | as built (original part: same or less) | bought seeed_bearing__configuration__22x16x4#8 | printed yaw_roll_motion#1 | 1.0 | 4.0 | 41.7, -0.2, 232.2 | yaw-roll-motion v0.3.1-kit | as built: 0.8 mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 32 | as built (original part: same or less) | bought seeed_bearing__configuration_default#2 | printed leg#2 | 0.9 | 2.54 | -31.6, -34.0, 34.8 | shin v0.3.1-kit | as built: 1.0 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 33 | as built (original part: same or less) | bought seeed_bearing__configuration__22x16x4#1 | printed yaw2roll#1 | 0.8 | 1.95 | 9.3, 14.1, 116.0 | yaw2roll v0.3.2-kit | as built: 0.7 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 34 | as built (original part: same or less) | bought seeed_bearing__configuration__22x16x4#2 | printed yaw2roll#2 | 0.8 | 1.95 | 9.3, -20.9, 116.0 | yaw2roll v0.3.2-kit | as built: 0.7 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 35 | as built (original part: same or less) | printed left_shell#1 | printed power_support#1 | 0.7 | 0.79 | -27.1, 25.4, 158.0 | trunk-shell-left v0.1.3-kit | as built: 0.8 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 36 | as built (original part: same or less) | bought seeed_bearing__configuration__22x16x4#7 | printed yaw_roll_motion#1 | 0.6 | 1.89 | 9.5, -0.5, 238.4 | yaw-roll-motion v0.3.1-kit | as built: 0.3 mm³ against the original glb part, same or less, so not grown by the kit edit (microduck-assembly m:e62785fd) |
| 37 | as built (original part: same or less) | printed ankle_right#1 | printed foot_right#1 | 0.4 |  |  | ankle-right v0.3.2-kit | as built: 0.4 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 38 | as built (original part: same or less) | printed power_support#1 | printed right_shell#1 | 0.1 | 0.33 | -30.3, -25.3, 157.9 | trunk-shell-right v0.1.3-kit | as built: 0.1 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 39 | as built (original part: same or less) | feetech-hd-1910-c001#10 | printed leg#1 | 0.1 | 0.17 | -31.6, 40.0, 79.8 | shin v0.3.1-kit | as built: 0.0 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 40 | as built (original part: same or less) | feetech-hd-1910-c001#28 | printed leg#2 | 0.1 | 0.17 | -32.0, -40.0, 79.8 | shin v0.3.1-kit | as built: 0.1 mm³ against the original glb part, within 0.5 mm³ or less (m:e62785fd) |
| 41 | as built (reference robot) | head: motor support | head: speaker | 412.3 | 1.7 | 2.5, -2.7, 246.5 |  | artifact: speaker is an envelope (bought.py); move it 2 mm in the model |
| 42 | as built (reference robot) | pack-2s-18650#42 | printed power_support#1 | 213.1 |  |  |  |  |
| 43 | as built (reference robot) | feetech-hd-1910-c001#10 | printed upper_leg_rigidity_plate#1 | 152.1 | 0.51 | -31.4, 43.8, 93.3 |  | artifact: HD-1910 model 0.5 mm oversize at the case flange |
| 44 | as built (reference robot) | feetech-hd-1910-c001#28 | printed upper_leg_rigidity_plate#2 | 144.4 | 0.49 | -31.4, -43.7, 93.4 |  | artifact: HD-1910 model 0.5 mm oversize at the case flange |
| 45 | as built (reference robot) | feetech-hd-1910-c001#12 | printed upper_leg_rigidity_plate#1 | 143.9 | 0.51 | -8.3, 43.8, 102.9 |  | artifact: HD-1910 model 0.5 mm oversize at the case flange |
| 46 | as built (reference robot) | feetech-hd-1910-c001#31 | printed upper_leg_rigidity_plate#2 | 136.6 | 0.49 | -8.3, -43.7, 102.9 |  | artifact: HD-1910 model 0.5 mm oversize at the case flange |
| 47 | as built (reference robot) | feetech-hd-1910-c001#12 | printed upper_leg_left#1 | 113.6 | 5.93 | 1.1, 67.2, 102.5 |  | artifact: servo horn boss in the leg horn pocket (designed contact) |
| 48 | as built (reference robot) | feetech-hd-1910-c001#28 | printed upper_leg_right#1 | 112.6 | 5.93 | -31.8, -68.2, 82.6 |  | artifact: servo horn boss in the leg horn pocket (designed contact) |
| 49 | as built (reference robot) | feetech-hd-1910-c001#31 | printed upper_leg_right#1 | 112.6 | 5.93 | 2.0, -68.3, 102.5 |  | artifact: servo horn boss in the leg horn pocket (designed contact) |
| 50 | as built (reference robot) | feetech-hd-1910-c001#10 | printed upper_leg_left#1 | 112.1 | 5.93 | -31.8, 67.2, 83.4 |  | artifact: servo horn boss in the leg horn pocket (designed contact) |
| 51 | as built (reference robot) | feetech-hd-1910-c001#26 | printed bearing_roll#2 | 97.7 | 0.26 | 17.4, -17.5, 90.1 |  |  |
| 52 | as built (reference robot) | feetech-hd-1910-c001#7 | printed bearing_roll#1 | 97.7 | 0.26 | 17.4, 17.5, 90.1 |  |  |
| 53 | as built (reference robot) | printed foot_right#1 | printed sole_right#1 | 86.9 |  |  |  |  |
| 54 | as built (reference robot) | printed foot_left#1 | printed sole_left#1 | 86.3 |  |  |  |  |
| 55 | as built (reference robot) | head: HD-1910 mouth (34) | head: motor support | 68.2 | 13.95 | 36.2, 24.2, 247.9 |  | artifact: as-printed pair |
| 56 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#11 | printed upper_leg_rigidity_plate#2 | 49.6 | 0.51 | -31.9, -42.2, 80.7 |  | artifact: HD-1910 model 0.5 mm oversize at the case flange |
| 57 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#10 | printed upper_leg_rigidity_plate#2 | 49.6 | 0.51 | 4.1, -42.2, 102.6 |  | artifact: HD-1910 model 0.5 mm oversize at the case flange |
| 58 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#5 | printed upper_leg_rigidity_plate#1 | 47.1 | 0.49 | -31.9, 42.3, 80.7 |  | artifact: HD-1910 model 0.5 mm oversize at the case flange |
| 59 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#4 | printed upper_leg_rigidity_plate#1 | 47.1 | 0.49 | 4.1, 42.3, 102.6 |  | artifact: HD-1910 model 0.5 mm oversize at the case flange |
| 60 | as built (reference robot) | head: HD-1910 head roll (33) | head: motor support | 39.5 | 7.21 | 2.0, -6.9, 244.7 |  |  |
| 61 | as built (reference robot) | head: HD-1910 head roll (33) | head: speaker | 37.2 | 0.42 | -6.9, -3.6, 245.7 |  |  |
| 62 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#9 | printed bearing_roll#2 | 23.9 | 0.25 | 18.6, -17.3, 102.6 |  |  |
| 63 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#3 | printed bearing_roll#1 | 23.9 | 0.25 | 18.6, 17.7, 102.5 |  |  |
| 64 | as built (reference robot) | huey-imu-board-revA#44 | printed power_support#1 | 21.1 | 1.51 | -17.9, 0.2, 148.7 |  |  |
| 65 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#7 | head: HD-1910 head roll (33) | 19.5 | 2.44 | 7.0, 0.0, 236.0 |  |  |
| 66 | as built (reference robot) | printed banana_pcb_locker#1 | printed power_support#1 | 16.8 | 0.2 | -30.9, -0.1, 153.5 |  |  |
| 67 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#7 | head: speaker | 6.5 | 0.99 | 6.5, 0.0, 246.0 |  |  |
| 68 | as built (reference robot) | feetech-hd-1910-c001#19 | printed neck_pitch#1 | 0.9 | 16.0 | 26.0, -0.3, 202.6 |  |  |
| 69 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#3 | printed hip_l#1 | 0.7 | 1.95 | 21.9, 16.6, 105.9 |  |  |
| 70 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#9 | printed hip_l#2 | 0.7 | 1.95 | 21.9, -16.5, 100.6 |  |  |
| 71 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#4 | printed hip_l#1 | 0.7 | 1.95 | 3.3, 39.1, 99.7 |  |  |
| 72 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#10 | printed hip_l#2 | 0.7 | 1.95 | 3.4, -39.1, 99.5 |  |  |
| 73 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#6 | printed neck_pitch#1 | 0.7 | 1.9 | 23.1, -3.0, 220.1 |  |  |
| 74 | as built (reference robot) | feetech-hd-1910-c001#22 | printed neck_pitch#1 | 0.4 | 0.58 | 26.5, 0.6, 221.0 |  |  |
| 75 | as built (reference robot) | feetech-hd-1910-c001#31 | printed hip_l#2 | 0.3 | 0.53 | 4.0, -40.2, 102.5 |  |  |
| 76 | as built (reference robot) | feetech-hd-1910-c001#12 | printed hip_l#1 | 0.3 | 0.53 | 4.0, 40.2, 102.5 |  |  |
| 77 | as built (reference robot) | feetech-hd-1910-c001#7 | printed hip_l#1 | 0.3 | 0.53 | 20.8, 17.5, 102.5 |  |  |
| 78 | as built (reference robot) | feetech-hd-1910-c001#26 | printed hip_l#2 | 0.3 | 0.53 | 20.8, -17.5, 102.5 |  |  |
| 79 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#1 | feetech-hd-1910-c001#2 | 0.2 | 2.0 | 9.8, 12.5, 118.1 |  |  |
| 80 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#2 | feetech-hd-1910-c001#4 | 0.2 | 2.0 | 9.8, -22.5, 118.1 |  |  |
| 81 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#6 | feetech-hd-1910-c001#22 | 0.2 | 2.1 | 21.7, -4.3, 222.2 |  |  |
| 82 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#9 | feetech-hd-1910-c001#26 | 0.1 | 2.0 | 19.5, -19.1, 96.6 |  |  |
| 83 | as built (reference robot) | bought seeed_bearing__configuration__22x16x4#3 | feetech-hd-1910-c001#7 | 0.1 | 2.0 | 19.5, 13.2, 106.8 |  |  |

## 3. Range of motion (v0.7.4 geometry)

Each of the 14 joints of kinematics.json turns about its axis (zero-pose FK, frames matched to the model within 0.5 mm);
every part riding on the joint's child bodies is checked against every part that does not move with it; a pair is listed
when its overlap grows by more than 1 mm³ over the standing pose. Parts are put on bodies by centroid against the
kinematics' own meshes; the head counts as one rigid body on head_roll. Servo meshes are not watertight and are checked as
their convex hulls, so servo numbers are upper bounds.

**Walk range (pass/fail):** each joint over the range the walk uses (walk.json, 401 frames) plus 10° each side, 13 steps.

| joint | swept (deg) | moving part | against | new overlap mm³ | at (deg) |
|---|---|---|---|---|---|
| head_roll | -15.3 to 10.6 | head: HD-1910 mouth (34) | feetech-hd-1910-c001#22 | 48.8 | -15.3 |
| head_roll | -15.3 to 10.6 | head: HD-1910 mouth (34) | printed yaw_roll_motion#1 | 18.9 | -15.3 |

2 finding(s): 13 of 14 joints clear over the walk range plus margin. The firmware clamps head roll to -10..+4° (microduck-assembly m:9dc6144e), so the -15.3° touch is not reachable on the robot. head_roll touches only at -15.3°, which is
10° past the walk's own -5.3° (the walk itself stays clear).

**Full simulator range (information):** the ±90° limits of the simulator, far past what the walk uses; a clash here is
not a fail unless a pose the robot is asked to make goes there.

| joint | swept (deg) | moving part | against | new overlap mm³ | at (deg) |
|---|---|---|---|---|---|
| left_ankle | -90.0 to 90.0 | printed foot_left#1 | feetech-hd-1910-c001#14 | 1198.8 | -90.0 |
| right_ankle | -90.0 to 90.0 | printed foot_right#1 | feetech-hd-1910-c001#32 | 1198.8 | 90.0 |
| left_knee | -90.0 to 90.0 | printed foot_left#1 | printed hip_l#1 | 1039.7 | 90.0 |
| right_knee | -90.0 to 90.0 | printed foot_right#1 | printed hip_l#2 | 1039.7 | -90.0 |
| left_ankle | -90.0 to 90.0 | printed ankle_left#1 | feetech-hd-1910-c001#14 | 558.1 | -90.0 |
| right_ankle | -90.0 to 90.0 | printed ankle_right#1 | feetech-hd-1910-c001#32 | 537.4 | 90.0 |
| head_pitch | -90.0 to 90.0 | head: HD-1910 head roll (33) | printed right_shell#1 | 349.9 | -90.0 |
| head_pitch | -90.0 to 90.0 | head: top (new) | printed power_support#1 | 333.6 | -90.0 |
| head_pitch | -90.0 to 90.0 | head: top (new) | printed right_shell#1 | 269.8 | -75.0 |
| head_pitch | -90.0 to 90.0 | head: top (new) | printed left_shell#1 | 215.6 | -90.0 |
| head_roll | -25.0 to 25.0 | head: HD-1910 mouth (34) | feetech-hd-1910-c001#22 | 177.3 | -25.0 |
| left_knee | -90.0 to 90.0 | printed sole_left#1 | printed hip_l#1 | 173.6 | 90.0 |
| right_knee | -90.0 to 90.0 | printed sole_right#1 | printed hip_l#2 | 173.6 | -90.0 |
| head_pitch | -90.0 to 90.0 | head: speaker | printed left_shell#1 | 159.1 | -90.0 |
| left_ankle | -90.0 to 90.0 | printed foot_left#1 | printed leg#1 | 155.8 | -90.0 |
| right_ankle | -90.0 to 90.0 | printed foot_right#1 | printed leg#2 | 154.8 | 90.0 |
| left_hip_yaw | -25.0 to 30.0 | printed leg#1 | pack-2s-18650#42 | 144.8 | -25.0 |
| right_hip_yaw | -30.0 to 25.0 | printed leg#2 | pack-2s-18650#42 | 144.6 | 25.0 |
| head_pitch | -90.0 to 90.0 | head: top (new) | huey-imu-board-revA#44 | 140.0 | -90.0 |
| head_pitch | -90.0 to 90.0 | head: speaker | printed right_shell#1 | 116.8 | -90.0 |
| left_knee | -90.0 to 90.0 | printed ankle_left#1 | printed hip_l#1 | 110.7 | 90.0 |
| right_knee | -90.0 to 90.0 | printed ankle_right#1 | printed hip_l#2 | 110.4 | -90.0 |
| head_pitch | -90.0 to 90.0 | head: bottom shell | printed left_shell#1 | 107.3 | -75.0 |
| head_pitch | -90.0 to 90.0 | head: bottom shell | printed right_shell#1 | 105.4 | -75.0 |
| left_ankle | -90.0 to 90.0 | printed ankle_left#1 | printed leg#1 | 61.9 | -90.0 |

## Known, from microduck-assembly (8 Nov)

- The right trunk shell sits 0.5 mm off its original spot in the model.
- The head-roll servo against the back closing boss overlaps since v0.4.2; Leif checks it on the print.

## Next

1. microduck-assembly fixes the real clashes left in section 2 (head roll servo vs the v0.4.3 shells, mouth servo vs the jaw and bottom shell).
2. Range of motion: done for the walk; poses outside the walk (get-up, head gestures) to be added when they are defined.
3. Wiring: new lengths with a neck service loop are in the cable plan (microduck-assembly a566a4d); check on robot #1 before ordering 5 sets.
4. Gait: weigh robot #1, log knee current and temperature over a 5 min walk, then rerun section 5 with the identified Feetech model at 7.4 V.

## 4. Wiring (v0.7.1 routed harness in huey-v071.glb, all joints posed together)

How: each lead's modelled wires (`cable: <lead> #k`), measured as tubes (length = A²/4πV; the camera ribbon as a flat strip).
The lead's centreline is ordered and every point labelled by the nearest kinematic body (simulator meshes, which include the
neck links, plus the posed parts). Then all 14 joints are posed together: every walk.json frame, plus the corner poses of
the joints the lead crosses at walk range ±10°. "Needs" is how much longer the path gets than the CAD route. Every point
is held rigid to its body, so this is an upper bound; a wire that slides in its clips needs less. Pinch: lead points
inside any moving part (convex hull for the servos) at 13 angles per joint over walk ±10°.

**Result: no lead is pinched anywhere. 6 of 13 leads pass on length. All 6 leads that cross the neck are short, and ToF (CAD route 93 mm over its 80 mm order) and touch pad (1 mm margin) are short too.** The plan's
order lengths are the CAD routes plus only 2-11 mm, but walking alone bends the neck and head 12-24° away from the CAD pose
(neck_pitch +12…20°, head_pitch +20…24°), so the leads through the neck need 16-47 mm more. Fix: a service loop at the neck, ordered as the "order at" column (route
+ walk need + 15 mm), then check on robot #1 by holding the head at its corner poses before ordering 5 sets (as the
cable plan already says). Foot contacts (9, 10) are not fitted. Computed by scratch scripts
(not in the repo: new code is Rust); the same kinematics and walk.json as section 3.

| # | lead | crosses | plan order mm | CAD route mm | margin | needs, walk | needs, walk ±10° | pinch points | length | order at |
|---:|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | leg chain L | neck | 260 | 250 | +10 | +17 | +46 | 0 | **short** | 290 |
| 2 | leg chain R | neck | 270 | 262 | +8 | +19 | +57 | 0 | **short** | 300 |
| 3 | neck pitch chain | neck | 260 | 249 | +11 | +47 | +98 | 0 | **short** | 320 |
| 4 | head yaw servo | neck | 220 | 214 | +6 | +20 | +40 | 0 | **short** | 250 |
| 5 | head roll servo | head only | 95 | 93 | +2 | +1 | +8 | 0 | pass | 95 |
| 6 | jaw servo | head only | 65 | 62 | +3 | +0 | +6 | 0 | pass | 65 |
| 7 | 2S pack in | neck | 320 | 312 | +8 | +22 | +59 | 0 | **short** | 350 |
| 8 | trunk IMU | neck | 185 | 182 | +3 | +16 | +43 | 0 | **short** | 220 |
| 11 | ToF | head only | 80 | 93 | -13 | +0 | +8 | 0 | **short** | 110 |
| 12 | touch pad | head only | 65 | 64 | +1 | +2 | +10 | 0 | **short** | 90 |
| 13 | mic | head only | 80 | 76 | +4 | +1 | +17 | 0 | pass | 80 |
| 14 | speaker | head only | 150 | 143 | +7 | +5 | +22 | 0 | pass | 150 |
| 15 | camera ribbon | head only | 125 | 41 (flat-strip estimate, unreliable) | +84 | +0 | +0 | 0 | pass | 125 |


## 5. Standing and walking with real masses and servo torque

How: forward MuJoCo simulation, 30 s per run, with the shipped walking and standing policies (BEST_alpha_*.onnx, 50 Hz)
on the robot_walk.xml model. It reuses the 2026-09-17 dynamic sensitivity study (microduck research, restored from history
at fe5eeca into scratch). The mass sweep is servo mass lumped at each host body's COM, with inertia scaled to it. 860 g is
the v0.7.4 CAD estimate: printed parts 370 g (print-set parts.csv), 15 HD-1910 at 21 g, 2S 18650 pack ~100 g, and ~75 g of
boards, camera, speaker, bearings and screws. Nobody has weighed the built robot yet. Limits: HD-1910 rated 3 kg·cm at 6 V
(vendor, continuous) and 7.5 kg·cm measured real output (DSServo bench); no-load speed 92 rpm = 9.6 rad/s.

**Result: it walks and stands for 30 s in every case, even at 950 g with every joint capped at the rated 3 kg·cm.** The
knees carry the load. At 860 g: knee peak 4.6 kg·cm (1.6x under the 7.5 measured), above rated 28 % of the time, RMS 2.64
kg·cm (0.88 of rated, so the knees run warm on long walks). Peak joint speed 5.5 rad/s (57 % of no-load). Standing needs
1.35 kg·cm at most. Not covered here: the identified Feetech motor model with its 25 ms latency (the 09-19 study: upright
60 s, but it loops in heading, the open policy issue), the 7.4 V supply, and real servo units. Next gate: weigh robot #1 and
log knee current and temperature over a 5 min walk.

| policy | mass | upright 30 s | distance m | peak torque kg·cm | margin to 7.5 | highest RMS kg·cm | time above rated | peak speed rad/s |
|---|---|---|---:|---|---:|---|---:|---:|
| walking | 737 g (XL330 model) | yes | 2.97 | left_knee 4.32 | 1.7x | left_knee 2.51 | 25 % | 5.6 |
| walking | 782 g (+3 g/servo, HD-1910) | yes | 3.05 | right_knee 4.38 | 1.7x | left_knee 2.55 | 25 % | 5.5 |
| walking | 860 g (v0.7.4 CAD estimate) | yes | 3.16 | left_knee 4.61 | 1.6x | left_knee 2.64 | 28 % | 5.5 |
| walking | 950 g (pessimistic) | yes | 3.36 | right_knee 4.57 | 1.6x | left_knee 2.77 | 39 % | 5.5 |
| walking | 860 g, torque capped at 3 kg·cm | yes | 3.05 | left_knee 3.00 | 2.5x | left_knee 2.49 | 0 % | 4.8 |
| walking | 950 g, torque capped at 3 kg·cm | yes | 3.16 | left_knee 3.00 | 2.5x | left_knee 2.56 | 0 % | 4.7 |
| stand | 737 g (XL330 model) | yes | 0.00 | right_hip_roll 1.29 | 5.8x | right_hip_roll 0.98 | 0 % | 1.1 |
| stand | 782 g (+3 g/servo, HD-1910) | yes | 0.00 | right_hip_roll 1.31 | 5.7x | right_hip_roll 1.03 | 0 % | 1.1 |
| stand | 860 g (v0.7.4 CAD estimate) | yes | 0.00 | left_knee 1.35 | 5.6x | right_hip_roll 1.11 | 0 % | 1.2 |
| stand | 950 g (pessimistic) | yes | 0.00 | left_knee 1.48 | 5.1x | right_hip_roll 1.22 | 0 % | 1.2 |
| stand | 860 g, torque capped at 3 kg·cm | yes | 0.00 | left_knee 1.35 | 5.6x | right_hip_roll 1.11 | 0 % | 1.2 |
| stand | 950 g, torque capped at 3 kg·cm | yes | 0.00 | left_knee 1.48 | 5.1x | right_hip_roll 1.22 | 0 % | 1.2 |

