# MicroDuck roadmap: build progress and remaining steps

Written 2026-12-03 from the files in this repo only. Where no file says, the answer is **unknown**.
The newest dated build record is 2026-11-08 (`docs/VALIDATION-REPORT.md`). Anything after that is unknown here.

Leif, 2026-12-02 23:58 CST: "we want to build with radxa and aurdino".

## 1. Build progress per subsystem

| subsystem | state | evidence |
|---|---|---|
| Mechanical design | **Frozen** as Huebot v0.7.3, print set v0.7.4 (v0.7.3 + fixed right trunk shell) | `docs/PRODUCTION.md`, `docs/PRODUCTION-PLAN.md` row 1.0 |
| Design checks | **All green 2026-11-08**: 34/34 parts print, no real clashes, all 14 joints clear, no pinched leads, stands and walks in sim at 737-950 g | `docs/VALIDATION-REPORT.md` |
| Print files | **Done** for v0.7.1: 34 sliced plates | `3DManufacturingFormat/v0.7.1-print-set/3mf/` |
| Printed robot #1 | Planned 9-10 Nov on the H2D. Done: **unknown** | `docs/PRODUCTION-PLAN.md` row 1.1 |
| Servo bus on UNO Q | **Works on the bench**: HD-1910 answers at 1 Mbit/s, moved exactly 90° | `PCBA/bringup-2026-10-02-unoq-bus/README.md` |
| UNO Q on the mesh | **Works** (v0.1.0): identity, temperature, GPIO, LEDs | `firmware/unoq-runtime/README.md` |
| Leg runs without the Mac | **Not solved** on 2026-10-03: the UNO Q was powered from the Mac's USB and had no boot unit | `PCBA/bringup-2026-10-02-unoq-bus/LEG-STOPPED-WITH-MAC-2026-10-03.md` |
| UNO Q hat rev B | **On hold** (Leif, 7 Oct): three 3.3 V signals land on 1.8 V pins; power path unresolved | `PCBA/unoq-hat/validation/2026-10-07-v1/HOLD.md` |
| UNO Q hat candidate C | **Not for manufacture**: interrupts fixed; power and mating not resolved | `PCBA/unoq-hat/candidates/rev-c-2026-10-07/STATUS.md` |
| UNO Q hat rev F | 5 bare boards + stencil **paid and shipped**. Parts **not at the build site** on 6 Nov (B10). Whether rev F includes the candidate C fixes: **unknown** | `BOM.md` lines 12-13, `docs/GET-ALL-PARTS.md` rows 3-4, `docs/hat-revF/` |
| Trunk IMU board rev A | 5 boards + stencil **shipped 6 Nov**. Built: **unknown** | `docs/GET-ALL-PARTS.md` row 7, `PCBA/trunk-imu/out/` |
| Radxa Zero 3W electronics (rev C) | **Designed on paper, not ready to order** (2026-09-24). Head board and trunk board not drawn | `PCBA/rev-c/STATUS.md` §1, §7 |
| Radxa hat rev G | Designed; **cancelled** by Leif 1 Nov ("We're not making the Radxa"). JLC refunded the rev G boards | `BOM.md` §0, `docs/GET-ALL-PARTS.md` row 7 |
| Walking policy | Pollen's ONNX policies run in MuJoCo with our parts. Not yet checked with the identified Feetech model (25 ms latency) | `rl/sim/README.md`, `docs/VALIDATION-REPORT.md` |
| App / UI | MicroDuck app group page and UI state cell exist | `runtime/microduck-console/README.md`, `runtime/microduck-ui-state/README.md` |
| Build book | **Out of date**: still the clean-room body + v0.3.1 head | `docs/PRODUCTION.md` "Known gaps" 2 |
| Screw bag | Counted in CAD, **not test-fitted** | `docs/PRODUCTION.md` "Known gaps" 1 |
| Cost and price | Unit cost worked out at 10 / 100 / 1k / 10k. No price set (USD 249 scrapped) | `docs/COST-AND-PRICE.md`, `docs/PRODUCTION-PLAN.md` |
| Five prototypes | Planned for 9-20 Nov. Built: **unknown** | `docs/PRODUCTION-PLAN.md` Stage 1 |

## 2. Remaining steps, in order

| # | step | owner | blocker |
|---|---|---|---|
| 1 | Decide the compute plan: UNO Q only (Leif, 1 Nov) or Radxa + UNO Q (Leif, 2 Dec). See §3 | Leif | the two instructions conflict |
| 2 | Find out what happened after 8 Nov: was robot #1 printed, built, walked? Add the record here | foreman/microduck.manager | no file after 8 Nov |
| 3 | Get the rev F hat parts to the build site (re-place the lapsed parts order) | Leif (pay), foreman/business | B10, payment |
| 4 | Confirm the rev F board is the one we think it is ("gerbers_Y4", step A0 photo) and that it carries the candidate C fixes | microduck-assembly | unknown which fixes rev F has |
| 5 | Hand-build hat rev F and the trunk IMU board; fit the six hat leads | Leif + microduck-assembly at the build site | B9: needs a person on site |
| 6 | Print robot #1's set; buy white PLA and TPU 95A HF for sets #2-#5 | printer-h2d, Leif (pay) | B11: print approval, X1C access code, filament |
| 7 | Assemble robot #1; run the prototype test (stand 10 s, walk 2 m, turn 90° both ways, 5 min no fall, 20 min on one charge) with photo and video | microduck-assembly | steps 3-6 |
| 8 | Make the robot run on its own battery with a boot service (no USB from a computer) | microduck-assembly | step 7 |
| 9 | Weigh robot #1, log knee current and temperature over 5 min, rerun the walk sim with the real Feetech model | microduck-assembly | step 7 |
| 10 | Fold fixes into CAD and firmware; test-fit the screw bag; redo the build book for v0.7.x | microduck-assembly | step 7 |
| 11 | Robots #2-#5 and their pay list (servos, packs, bearings, UNO Q × 4) | foreman/business, Leif (pay) | B1, B3 |
| 12 | Freeze v0.8.0 after five robots pass; then batch of 10, then 100 | microduck.manager | step 11 |
| 13 | Legal setup before any sale | Leif | B6 |
| 14 | Push this repo to a private GitHub repo after a secrets and privacy scrub; hand off to Hans | foreman/lead, foreman/business | not done; `SUPPLIERS.md` review first |

## 3. Radxa + Arduino UNO Q path

What the files say today:

- **UNO Q path (current production).** The v0.7.x head is built around the UNO Q 2 GB. The top shell has UNO Q standoff pilots (`docs/PRODUCTION.md`). The board on the bench reports as the 4 GB / 32 GB variant (`HOLD.md`). The UNO Q has an STM32 MCU next to the Linux SoC, and the servo bus already runs from it (`PCBA/bringup-2026-10-02-unoq-bus/`).
- **Radxa path (rev C, rev G).** Rev C puts a Radxa Zero 3W in the head running the walking policy, a head board on its 40-pin header, and a trunk board. The pin budget works (16 of 27 pins used). The neck power needs a 6-pin cable (`PCBA/rev-c/STATUS.md` §1). Rev G was a Radxa hat with an STM32G030 servo MCU. It was cancelled on 1 Nov because it needs a new top shell that is not in CAD (`BOM.md` §0).

How "Radxa and Arduino" could fit together is **not written anywhere yet**. Steps to settle it:

1. Leif picks one of: (a) UNO Q only; (b) Radxa only, with the rev G hat revived; (c) both in one robot (for example, Radxa for the policy and camera, UNO Q for servos and sensors); (d) two product variants.
2. If Radxa is in: measure the Radxa header pitch (1 min) and its current while the policy runs (15 min) (`PCBA/rev-c/STATUS.md` §7 steps 1-2).
3. If Radxa is in: design a top head shell that holds the Radxa (none in CAD) and re-check the cable lengths.
4. If Radxa is in: revive the rev G hat design (its design doc is not in this repo) or draw the rev C head and trunk boards.
5. Port the servo driver: `robotd` speaks Dynamixel 2.0; no Feetech SCS driver exists (`PCBA/rev-c/STATUS.md` §8 item 18).
6. Run the same prototype test as step 7 in §2 on each compute option.

## 4. Suppliers (roles only)

Names, prices, contacts and terms are in `SUPPLIERS.md` and `docs/SUPPLIERS-CRM.md`. They are kept out of git until foreman/business reviews them.

| role | part |
|---|---|
| Servo maker (plus a second source) | HD-1910-C001 bus servo, 15 per robot |
| Bearing maker | MR1622-ZZ and 10×15×3 bearings |
| Fastener maker | screw bag |
| PCB fab and assembly | hat rev F PCBA, trunk IMU PCB, ToF carrier |
| Electronic parts distributor | hat parts for hand build, IMU (LSM6DSV16X), ToF |
| Sensor source | ToF VL53L8CX |
| Camera source | IMX219 camera with M12 lens |
| Cable maker | cable set and servo leads |
| Battery maker | 2S1P 18650 pack |
| Audio parts | speaker and mic |
| Compute board | Arduino UNO Q; Radxa Zero 3W (no supplier on file) |
| Print service | printed set, 36 parts |
| Packaging | box |

## 5. Files referenced but not in this repo

`docs/HUEBOT-5-PROTOTYPES-PLAN-2026-11-05.md`, `docs/HAT-AND-LEADS-405-CHECKLIST-2026-11-06.md`, `docs/HAT-REVG-DESIGN-2026-10-22.md`, `orders/`, `archive/NOT-PRODUCTION/`. They should be copied in from the source repos before handoff.
