# PRODUCTION — the one Huebot we make: **Huebot v0.7.3** (Huey v0.7.1 + 2 Nov fixes)

**v0.7.3 (Leif 5 Nov 03:40 'the right one is 0.7.3'; lead m:17a42bc4):** v0.7.1 below, plus top head shell **v0.4.3-own** (rebuilt in CAD, prints clean), **closed feet** (2 holes per foot), and the **crotch lock** (trunk-base v0.1.2 with the reinforced back plate ears, shells v0.1.3-kit / v0.1.2-kit, one M2×8). Print set: `print-set/huebot-print-set-v0.7.3.zip` (`huebot-print-set-v0.7.1.zip` is the same file, kept so old links work). v0.7.2 stays the rejected square-head build.


**Decision (Leif 2026-10-27 15:21–15:26 CST, final; it replaces his 14:36 "v0.6.2" and the 10-17 square-head
note):** "lower body exactly the same and the only piece we change is the upper head and the internals for the new
chip." 15:23 "Please use version 0.7.1." 15:24 "This is the version we're producing." 15:26 "make sure all of the
project documents point to this version ... always pick this one. Mark it."

**PRODUCTION = Huey v0.7.1** = `microduck-work/microduck/ce-assemblies/huey/iterations/v0.4.1-pollen-body/out/huey-v071.glb`:
Leif's as-printed body and his printed lower head, unchanged, plus the **one new part**,
`microduck-top-head-shell` **v0.4.0-own** (own-design shell for the Arduino UNO Q + hat; kit iteration **v0.4.1-own** adds the standoff pilots, **v0.4.2-own** captures the face again). As-printed record:
[`docs/as-printed/HUEY-AS-PRINTED.md`](docs/as-printed/HUEY-AS-PRINTED.md). There is **one** production version. Everything else is
[NOT-PRODUCTION](archive/NOT-PRODUCTION/README.md).

**Top shell (2026-10-27, goal lead-10271119-876):** production is **v0.4.0-own**, built as kit iteration **v0.4.2-own** (v0.4.1-own's 3 × Ø1.72 pilots for M2×6+5 F-M standoffs under the UNO Q, plus the face-rim strip from 2026-10-30). It closes with 3 × M2×5 from the lower head (v0.2.2-kit counterbores). v0.3.0-unoq and v0.3.1-unoq (M2.5×8 / M3×8 / M2×8 sleeves) are no longer the production head.


| | production (Huey v0.7.1) |
|---|---|
| assembly | `assembly:huey v0.4.1-pollen-body`, `out/huey-v071.glb` (commit e736183, 2026-10-23) |
| body | Leif's as-printed Microduck body, unchanged (`geometry/huey-pollen-body.glb`) |
| head | Leif's printed lower head, unchanged (bottom shell, motor support, face, eye ring, lens holder, jaw, jaw-soft, soft mouth top, head roll + mouth servos in their printed places) + **`microduck-top-head-shell` v0.4.0-own (kit v0.4.2-own)**; screw seats per the kit iterations below |
| controller | Arduino UNO Q 2 GB + hat (inside the new top shell) |
| servos | 15 × Feetech HD-1910-C001 |
| thighs | **2 × M2.5×6 pan PH1 each**, idler axis of the knee and hip-pitch servos (Ø5.30 counterbore, Ø2.59 hole), checked against v0.7.1 CAD in [`docs/SCREW-CONSOLIDATION-2026-10-27.md`](docs/SCREW-CONSOLIDATION-2026-10-27.md); the 8 × M2×6 "thigh plate" screws in the unit-1 ledger are the rigidity plate |
| image | `microduck-work/microduck/ce-assemblies/huey/iterations/v0.4.1-pollen-body/out/huey-v071-{front,side,back,full}.png` (local; no public media links) |

**NOT production:** the square cranium v0.6.x (including **v0.6.2 and v0.6.3**), the own-design lower head v1.0.0, **`top-head-shell` v0.3.1-unoq** (screw-fix variant),
`out/huey-v072-production.glb`, the `media/production-2026-10-27/` renders, and the v0.3.1 clean-room book.
A lane marked v0.6.2 as production earlier on 2026-10-27 (commits ac3fe22, 1744746, aab9915); that is withdrawn.

## Exact part list

### Body — standard as-printed Microduck, no modifications

Source: `assembly:huey v0.4.1-pollen-body` (2026-10-23), `geometry/huey-pollen-body.glb`. The printed parts are
Pollen's as-printed body shape at Pollen's own joint frames, exactly as Leif printed it. Nothing on the body changes.

| qty | printed body part | material |
|---:|---|---|
| 1 | trunk-shell-right | PLA |
| 1 | trunk-shell-left | PLA |
| 1 | trunk-base | PLA |
| 1 | power-support | PLA |
| 1 | banana-pcb-locker | PLA |
| 1 | neck #1 | PLA |
| 1 | neck #2 | PLA |
| 1 | neck-pitch | PLA |
| 2 | yaw2roll (L/R) | PLA |
| 2 | hip_l (L/R) | PLA |
| 2 | bearing-roll (L/R) | PLA |
| 2 | upper-leg (L/R) | PLA |
| 2 | upper-leg-rigidity-plate (L/R) | PLA |
| 2 | leg / shin (L/R) | PLA |
| 2 | ankle (L/R) | PLA |
| 2 | foot (L/R) | PLA |
| 2 | sole (L/R) | TPU |
| **26** | printed body pieces | |

Bought body parts: 13 × Feetech HD-1910-C001 (legs and neck), 11 × MR1622-ZZ bearing 22×16×4, 2 × MR6700 bearing
15×10×3, 1 × 2S 18650 pack with XT30, 1 × rocker switch, 1 × trunk IMU board rev A (foot contacts dropped 5 Nov: the policy does not read them; hat J10/J11 unfitted).

### Head — Leif's printed lower head + the new top shell (v0.7.1)

The lower head is the head Leif printed, unchanged, in its printed places (versions: [`HUEY-AS-PRINTED.md`](docs/as-printed/HUEY-AS-PRINTED.md)); the
v0.7.0/v0.7.1 head is described in `ce-assemblies/huey/iterations/v0.4.0-pollen-head/README.md` "What it is".

| qty | printed head part | status | source |
|---:|---|---|---|
| 1 | **top-head-shell v0.4.2-own** | **new part** (own-design shell for UNO Q + hat; no front bar) | `ce-parts/microduck-top-head-shell/iterations/v0.4.2-own` |
| 1 | bottom-head-shell | as printed, unchanged | `HUEY-AS-PRINTED.md` |
| 1 | motor-support | as printed, unchanged | `HUEY-AS-PRINTED.md` |
| 1 | face-part | as printed, unchanged | `HUEY-AS-PRINTED.md` |
| 1 | eye-ring | as printed, unchanged | `HUEY-AS-PRINTED.md` |
| 1 | lens holder | as printed, unchanged | `HUEY-AS-PRINTED.md` |
| 1 | jaw (lower beak) | as printed, unchanged | `HUEY-AS-PRINTED.md` |
| 1 | jaw-soft | as printed, unchanged (TPU) | `HUEY-AS-PRINTED.md` |
| 1 | soft-mouth-top | as printed, unchanged (TPU) | `HUEY-AS-PRINTED.md` |

Head electronics (the new internals): 2 × Feetech HD-1910-C001 (mouth ID 34 + head roll ID 33, printed places),
1 × Arduino UNO Q 2 GB + hat, IMX219 camera, VL53L8CX ToF, speaker, mic, touch pad and their leads, as wired in
`huey-v071.glb` (harness 0 clashes, `out/harness.json`).

### Kit iterations (screw seats, 2026-10-27, goal lead-10271119-876)

Every screw position was ray-cast on `huey-v071.glb` with these parts in place (122 positions, 0 out of range,
0 unverified). Each folder has STL, STEP (faceted; gzipped where > 50 MB), 3MF, cad-inspect sheet, `bite.json`,
`collision*.json` and a README. Not printed or test-fitted yet. Released iterations and `current` links are untouched.

| part | kit iteration | change | commit (microduck) |
|---|---|---|---|
| trunk-shell-right | **v0.1.2-kit** | v0.1.1-kit (neck-servo Ø4.2 counterbores, battery-clamp head relief) + upper crotch tab, Ø5 boss, Ø1.7 M2 pilot | 1208bbec; v0.1.2 on ops-1 2 Nov |
| trunk-shell-left | **v0.1.3-kit** | same + shell-join seat (3.25) + hip-yaw case b5 seat (3.28); v0.1.2 drops a 2.1 mm³ loose fragment; v0.1.3 adds the lower crotch tab with Ø2.4 M2 clearance | 01c9f7c4, 3e3c0bce; v0.1.3 on ops-1 2 Nov |
| trunk-base | **v0.1.2** | as printed + crotch seat (pad, Ø4.2 counterbore from below) + two gusset fins up the shells' front wall | v0.1.2 (lead.cad, 10-27) |
| bottom-head-shell | v0.2.2-kit | closing counterbores 0.5 deeper (bite 3.27) | 6b7c848e |
| top-head-shell | **v0.4.3-own** | v0.4.2 rebuilt in CAD: watertight, no first-layer slivers, back wall ≥ 1.6, face strip fused (print-set/v0.7.1/top-head-shell-v0.4.3-own/); v0.4.4-own (prints on its back, 2.4 walls) waits for Leif's OK | d360d1b6, 3e3c0bce; microduck-ce 4a6667d |

**2026-11-02 change (Leif goal 862):** the neck corner is joined: trunk-base **v0.1.2** + trunk shells left **v0.1.3-kit** / right **v0.1.2-kit**, one **M2×8** from below through the base and both tabs (bag +1 M2×8). Fit vs v0.7.1 clean; in the print set (microduck-ce 5ab657d).

**2026-10-30 change:** top-head-shell v0.4.1-own → **v0.4.2-own** (the face rattled 0.9–2.1 mm at its top rim) and trunk-shell-left v0.1.1-kit → **v0.1.2-kit** (2.1 mm³ floating island removed). Screw seats and the bag are unchanged, so Gary's screw sheet stays valid. Independent screw check, every position: [`microduck/docs/SCREW-CHECK-KIT-2026-10-30.md`](https://github.com/Leif-Rydenfalk/microduck/blob/main/docs/SCREW-CHECK-KIT-2026-10-30.md) (126 M2 PASS; 4 thigh M2.5 need one depth reading on a real servo).
| shin L/R | v0.3.1-kit | knee horn seats Ø4.0 (bite 2.0) | ce495887 |
| ankle-left | v0.3.1-kit | horn seats raised 0.4 (2.03), foot seat 0.3 deeper (3.23) | 74cc9da9 |
| ankle-right | v0.3.2-kit | foot seat 0.3 deeper | 6ae1bb46 |
| jaw | v0.2.1-kit | horn seats equalised (2.07–2.08) | 5abab7fd |
| yaw-roll-motion | v0.3.1-kit | head-roll seats 0.3 deeper (1.97–2.08), head-yaw case seat (3.29) | 84b3322d |
| yaw2roll L/R | v0.3.2-kit | bearing_roll pilots Ø2.05 → Ø1.7 (3.45) | 8ac4f33a |
| m12-lens-holder | v0.1.0-kit | ear holes Ø1.7, camera board M2×5 (3.36) | c76439d2 |
| neck-plate #1/#2 | v0.2.1-kit | case seats 0.3 deep (3.30); #2 is the same part turned 180° | eb96d2b9 |

### Screw bag — Huebot v0.7.1 with head v0.4.0-own

**Three screw sizes only: 116 × M2×5, 10 × M2×8, 4 × M2.5×6.** Factory ask: [`docs/SCREW-FACTORY-ASK-2026-10-27.md`](docs/SCREW-FACTORY-ASK-2026-10-27.md) (+ .pdf).

| size | qty | where |
|---|---:|---|
| **M2×5** | **116** | 112 ray-cast positions (horns, cases, shells, head, jaw, face, feet) + 2 camera board → lens holder + 2 hat |
| **M2×8** | **10** | 2 power support + base (b4/b12) + 4 ankle case → shin + 4 motor support |
| **M2.5×6** | **4** | thigh idlers (Feetech STEP: bite ≈ 4.1) |
| M2×6+5 F-M brass standoff | 3 | UNO Q → top shell (female ≥ 3.5) |
| nylon washer 2.2 × 5 × 1.0 | 3 | under the UNO Q |
| PH0 + PH1 driver | 1 | |

Bite rule: horn 1.6–2.5 (3.0 deep horn hole); printed pilot / servo case ≥ 3.0. Measured minimums: horns 1.95–2.10,
cases and pilots ≥ 3.23 (M2×8 ≥ 4.81). Not screwed: IMU (foam tape), ToF (tape behind the top window), contact
board (dropped with the custom 2S2P XT30 pack), crotch lock (dropped). The face camera board sits on the face
bosses (the glb draws it 6.7 mm back; measured by hand, bite 3.25).

## Part files — 37 production parts, 4 files each

**37 / 37 parts have FCStd + STEP + STL + 3MF; missing: none.** Every row is a Huey v0.7.1 production part:
the top shell and front bar, the 8 printed lower-head parts, the 26 as-printed body parts, and the hat.
The v0.6.2 square-head/own-design parts are **not** production and are not listed.

The body and printed lower head are as-printed meshes: their **STL is the original print mesh**, and the
FCStd/STEP/3MF are faceted references (the standard body has no B-rep source). The top shell STL is the
v0.3.0-unoq production mesh (original Pollen top shell). The hat is a PCB; its FCStd/STEP/STL/3MF
come from the Rev F 3D STEP.

| # | production part | FCStd | STEP | STL | 3MF |
|---:|---|---|---|---|---|
| 1 | `microduck-top-head-shell` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-parts/microduck-top-head-shell/iterations/v0.3.0-unoq/out/microduck-top-head-shell.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-parts/microduck-top-head-shell/iterations/v0.3.0-unoq/out/microduck-top-head-shell.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-parts/microduck-top-head-shell/iterations/v0.3.0-unoq/out/microduck-top-head-shell.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-parts/microduck-top-head-shell/iterations/v0.3.0-unoq/out/microduck-top-head-shell.3mf) |
| 2 | `microduck-unoq-front-bar` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-parts/microduck-top-head-shell/iterations/v0.3.0-unoq/out/microduck-unoq-front-bar.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-parts/microduck-top-head-shell/iterations/v0.3.0-unoq/out/microduck-unoq-front-bar.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-parts/microduck-top-head-shell/iterations/v0.3.0-unoq/out/microduck-unoq-front-bar.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-parts/microduck-top-head-shell/iterations/v0.3.0-unoq/out/microduck-unoq-front-bar.3mf) |
| 3 | `microduck-bottom-head-shell-asprinted` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-bottom-head-shell-asprinted/microduck-bottom-head-shell-asprinted.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-bottom-head-shell-asprinted/microduck-bottom-head-shell-asprinted.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-bottom-head-shell-asprinted/microduck-bottom-head-shell-asprinted.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-bottom-head-shell-asprinted/microduck-bottom-head-shell-asprinted.3mf) |
| 4 | `microduck-motor-support-asprinted` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-motor-support-asprinted/microduck-motor-support-asprinted.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-motor-support-asprinted/microduck-motor-support-asprinted.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-motor-support-asprinted/microduck-motor-support-asprinted.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-motor-support-asprinted/microduck-motor-support-asprinted.3mf) |
| 5 | `microduck-face-part-asprinted` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-face-part-asprinted/microduck-face-part-asprinted.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-face-part-asprinted/microduck-face-part-asprinted.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-face-part-asprinted/microduck-face-part-asprinted.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-face-part-asprinted/microduck-face-part-asprinted.3mf) |
| 6 | `microduck-eye-ring-asprinted` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-eye-ring-asprinted/microduck-eye-ring-asprinted.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-eye-ring-asprinted/microduck-eye-ring-asprinted.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-eye-ring-asprinted/microduck-eye-ring-asprinted.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-eye-ring-asprinted/microduck-eye-ring-asprinted.3mf) |
| 7 | `microduck-m12-lens-holder-asprinted` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-m12-lens-holder-asprinted/microduck-m12-lens-holder-asprinted.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-m12-lens-holder-asprinted/microduck-m12-lens-holder-asprinted.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-m12-lens-holder-asprinted/microduck-m12-lens-holder-asprinted.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-m12-lens-holder-asprinted/microduck-m12-lens-holder-asprinted.3mf) |
| 8 | `microduck-jaw-asprinted` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-jaw-asprinted/microduck-jaw-asprinted.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-jaw-asprinted/microduck-jaw-asprinted.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-jaw-asprinted/microduck-jaw-asprinted.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-jaw-asprinted/microduck-jaw-asprinted.3mf) |
| 9 | `microduck-jaw-soft-asprinted` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-jaw-soft-asprinted/microduck-jaw-soft-asprinted.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-jaw-soft-asprinted/microduck-jaw-soft-asprinted.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-jaw-soft-asprinted/microduck-jaw-soft-asprinted.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-jaw-soft-asprinted/microduck-jaw-soft-asprinted.3mf) |
| 10 | `microduck-soft-mouth-top-asprinted` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-soft-mouth-top-asprinted/microduck-soft-mouth-top-asprinted.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-soft-mouth-top-asprinted/microduck-soft-mouth-top-asprinted.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-soft-mouth-top-asprinted/microduck-soft-mouth-top-asprinted.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/head-parts/microduck-soft-mouth-top-asprinted/microduck-soft-mouth-top-asprinted.3mf) |
| 11 | `microduck-ankle-left` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-ankle-left/microduck-ankle-left.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-ankle-left/microduck-ankle-left.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-ankle-left/microduck-ankle-left.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-ankle-left/microduck-ankle-left.3mf) |
| 12 | `microduck-ankle-right` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-ankle-right/microduck-ankle-right.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-ankle-right/microduck-ankle-right.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-ankle-right/microduck-ankle-right.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-ankle-right/microduck-ankle-right.3mf) |
| 13 | `microduck-banana-pcb-locker` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-banana-pcb-locker/microduck-banana-pcb-locker.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-banana-pcb-locker/microduck-banana-pcb-locker.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-banana-pcb-locker/microduck-banana-pcb-locker.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-banana-pcb-locker/microduck-banana-pcb-locker.3mf) |
| 14 | `microduck-bearing-roll-left` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-bearing-roll-left/microduck-bearing-roll-left.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-bearing-roll-left/microduck-bearing-roll-left.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-bearing-roll-left/microduck-bearing-roll-left.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-bearing-roll-left/microduck-bearing-roll-left.3mf) |
| 15 | `microduck-bearing-roll-right` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-bearing-roll-right/microduck-bearing-roll-right.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-bearing-roll-right/microduck-bearing-roll-right.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-bearing-roll-right/microduck-bearing-roll-right.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-bearing-roll-right/microduck-bearing-roll-right.3mf) |
| 16 | `microduck-foot-left` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-foot-left/microduck-foot-left.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-foot-left/microduck-foot-left.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-foot-left/microduck-foot-left.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-foot-left/microduck-foot-left.3mf) |
| 17 | `microduck-foot-right` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-foot-right/microduck-foot-right.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-foot-right/microduck-foot-right.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-foot-right/microduck-foot-right.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-foot-right/microduck-foot-right.3mf) |
| 18 | `microduck-hip-left` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-hip-left/microduck-hip-left.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-hip-left/microduck-hip-left.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-hip-left/microduck-hip-left.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-hip-left/microduck-hip-left.3mf) |
| 19 | `microduck-hip-right` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-hip-right/microduck-hip-right.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-hip-right/microduck-hip-right.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-hip-right/microduck-hip-right.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-hip-right/microduck-hip-right.3mf) |
| 20 | `microduck-trunk-shell-left` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-shell-left/microduck-trunk-shell-left.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-shell-left/microduck-trunk-shell-left.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-shell-left/microduck-trunk-shell-left.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-shell-left/microduck-trunk-shell-left.3mf) |
| 21 | `microduck-shin-left` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-shin-left/microduck-shin-left.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-shin-left/microduck-shin-left.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-shin-left/microduck-shin-left.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-shin-left/microduck-shin-left.3mf) |
| 22 | `microduck-shin-right` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-shin-right/microduck-shin-right.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-shin-right/microduck-shin-right.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-shin-right/microduck-shin-right.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-shin-right/microduck-shin-right.3mf) |
| 23 | `microduck-neck-1` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-1/microduck-neck-1.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-1/microduck-neck-1.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-1/microduck-neck-1.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-1/microduck-neck-1.3mf) |
| 24 | `microduck-neck-2` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-2/microduck-neck-2.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-2/microduck-neck-2.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-2/microduck-neck-2.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-2/microduck-neck-2.3mf) |
| 25 | `microduck-neck-pitch` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-pitch/microduck-neck-pitch.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-pitch/microduck-neck-pitch.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-pitch/microduck-neck-pitch.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-neck-pitch/microduck-neck-pitch.3mf) |
| 26 | `microduck-power-support` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-power-support/microduck-power-support.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-power-support/microduck-power-support.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-power-support/microduck-power-support.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-power-support/microduck-power-support.3mf) |
| 27 | `microduck-trunk-shell-right` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-shell-right/microduck-trunk-shell-right.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-shell-right/microduck-trunk-shell-right.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-shell-right/microduck-trunk-shell-right.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-shell-right/microduck-trunk-shell-right.3mf) |
| 28 | `microduck-sole-left` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-sole-left/microduck-sole-left.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-sole-left/microduck-sole-left.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-sole-left/microduck-sole-left.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-sole-left/microduck-sole-left.3mf) |
| 29 | `microduck-sole-right` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-sole-right/microduck-sole-right.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-sole-right/microduck-sole-right.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-sole-right/microduck-sole-right.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-sole-right/microduck-sole-right.3mf) |
| 30 | `microduck-trunk-base` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-base/microduck-trunk-base.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-base/microduck-trunk-base.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-base/microduck-trunk-base.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-trunk-base/microduck-trunk-base.3mf) |
| 31 | `microduck-upper-leg-left` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-left/microduck-upper-leg-left.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-left/microduck-upper-leg-left.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-left/microduck-upper-leg-left.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-left/microduck-upper-leg-left.3mf) |
| 32 | `microduck-upper-leg-right` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-right/microduck-upper-leg-right.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-right/microduck-upper-leg-right.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-right/microduck-upper-leg-right.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-right/microduck-upper-leg-right.3mf) |
| 33 | `microduck-upper-leg-rigidity-plate-left` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-rigidity-plate-left/microduck-upper-leg-rigidity-plate-left.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-rigidity-plate-left/microduck-upper-leg-rigidity-plate-left.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-rigidity-plate-left/microduck-upper-leg-rigidity-plate-left.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-rigidity-plate-left/microduck-upper-leg-rigidity-plate-left.3mf) |
| 34 | `microduck-upper-leg-rigidity-plate-right` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-rigidity-plate-right/microduck-upper-leg-rigidity-plate-right.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-rigidity-plate-right/microduck-upper-leg-rigidity-plate-right.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-rigidity-plate-right/microduck-upper-leg-rigidity-plate-right.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-upper-leg-rigidity-plate-right/microduck-upper-leg-rigidity-plate-right.3mf) |
| 35 | `microduck-yaw2roll-left` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-yaw2roll-left/microduck-yaw2roll-left.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-yaw2roll-left/microduck-yaw2roll-left.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-yaw2roll-left/microduck-yaw2roll-left.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-yaw2roll-left/microduck-yaw2roll-left.3mf) |
| 36 | `microduck-yaw2roll-right` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-yaw2roll-right/microduck-yaw2roll-right.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-yaw2roll-right/microduck-yaw2roll-right.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-yaw2roll-right/microduck-yaw2roll-right.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/ce-assemblies/huey/iterations/v0.4.1-pollen-body/parts/microduck-yaw2roll-right/microduck-yaw2roll-right.3mf) |
| 37 | `huey-hat-revF` | [FCStd](https://github.com/Leif-Rydenfalk/microduck/blob/main/electronics/unoq-hat/out/hat-revF/huey-hat-revF.FCStd) | [step](https://github.com/Leif-Rydenfalk/microduck/blob/main/electronics/unoq-hat/out/hat-revF/huey-hat-revF.step) | [stl](https://github.com/Leif-Rydenfalk/microduck/blob/main/electronics/unoq-hat/out/hat-revF/huey-hat-revF.stl) | [3mf](https://github.com/Leif-Rydenfalk/microduck/blob/main/electronics/unoq-hat/out/hat-revF/huey-hat-revF.3mf) |

## How this is checked

- `huey-v071.glb` harness run (ops-1, `out/harness.json`): 0 lead-vs-part clashes, 0 lead-vs-lead clashes, sleeve
  clear; details in `ce-assemblies/huey/iterations/v0.4.1-pollen-body/README.md`.
- Top shell v0.4.2-own cad-inspect: `ce-parts/microduck-top-head-shell/iterations/v0.4.2-own/out/inspect/sheet.png`.
- Screw positions: `bite.json` + `collision*.json` in each kit iteration above (2026-10-27).
- Renders: `out/huey-v071-{front,side,back,full,head-front,head-back,trunk}.png` in the v0.4.1-pollen-body folder.

## What is not production

See [archive/NOT-PRODUCTION/README.md](archive/NOT-PRODUCTION/README.md). The short list: the square cranium v0.6.x
(including v0.6.2) and every older cranium, the own-design lower head v1.0.0, `huey-v072-production.glb` and the
`media/production-2026-10-27/` renders, the clean-room body (v0.3.0 / v0.3.1) and its book, the v0.1.4 head, the
Radxa and Raspberry Pi heads, the V2 screw bill, and the clean-room printed-parts set. None of them is the robot we make.

## Known gaps (honest, before this is called shippable)

1. **The screw bag is counted but not test-fitted.** 116/10/4 above is ray-cast on `huey-v071.glb` with the kit
   iterations; nothing has been printed and screwed yet. The file table below still lists the as-printed meshes and v0.3.0-unoq.
2. **The build book is still the clean-room body + v0.3.1 head.** It must be regenerated for Huey v0.7.1.
3. **`microduck-release` must pin Huey v0.7.1** (`assembly:huey v0.4.1-pollen-body` + `top-head-shell v0.4.2-own` + the kit iterations above).
4. **The printed-parts set CSV is the clean-room kit set**; a production print set for v0.7.1 is not written.
