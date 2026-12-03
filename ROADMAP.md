# Roadmap

[Project](readme.md) · [Community](COMMUNITY.md)

Build progress and the remaining steps, as of **2026-12-03**. A milestone is marked done only with evidence in this repository; where there is no record yet, the status says so.

## 1. Build progress

| Subsystem | Current status | Evidence |
| --- | --- | --- |
| Mechanical design | **Frozen** as Huebot v0.7.3, print set v0.7.4 (v0.7.3 + fixed right trunk shell seam) | [structure/HUEBOT_V074_/](structure/HUEBOT_V074_/) |
| Design checks | **All green 2026-11-08**: 34/34 files print, no real clashes in the standing pose, all 14 joints clear over the walk range, no pinched leads, stands and walks in sim at 737-950 g | [docs/VALIDATION.md](docs/VALIDATION.md) |
| Print files | **Done**: STL set and 3MF project for v0.7.4; sliced A1 plates for v0.7.1 | [3DManufacturingFormat/](3DManufacturingFormat/) |
| Servo bus on the UNO Q | **Works on the bench** (2026-10-02): HD-1910 answers at 1 Mbit/s, moved exactly 90° (error 0.09°) | [firmware/unoq-bus-bringup/](firmware/unoq-bus-bringup/README.md) |
| Hat rev B | **Superseded**: three 3.3 V signals landed on 1.8 V pins | [PCBA/archive/unoq-hat/](PCBA/archive/unoq-hat/) |
| Hat rev F | Bare boards and stencil **fabricated**; first hand assembly **pending** | [PCBA/](PCBA/) |
| Trunk IMU board rev A | Boards and stencil **fabricated**; assembly pending | [PCBA/trunk-imu/](PCBA/trunk-imu/) |
| Radxa Zero 3W electronics (rev C) | **Designed on paper**, not ready to order; head and trunk boards not drawn | [PCBA/archive/rev-c/STATUS.md](PCBA/archive/rev-c/STATUS.md) |
| Walking policy | Pollen's ONNX policy runs in MuJoCo with our parts; not yet run with the identified Feetech actuator model (25 ms latency) | [rl/sim/](rl/sim/README.md) |
| Running on battery only | **Not done**: bench runs were powered over USB | [firmware/unoq-bus-bringup/](firmware/unoq-bus-bringup/) |
| Prototype #1 | Planned from November 2026. **No build or walk-test record in this repo yet** | — |
| Build book | **Out of date**: the old book is for the clean-room body and an older head | [docs/archive/](docs/archive/) |
| Screw bag | Counted in CAD, **not test-fitted** | [BOM.md](BOM.md#fastener-identification) |

## 2. Remaining steps, in order

| # | Step | Completion evidence |
| ---: | --- | --- |
| 1 | Assemble hat rev F and the trunk IMU board; check power rails before plugging in the UNO Q | Rail measurements and photos |
| 2 | Print the v0.7.4 set and assemble prototype #1 | Photos of each stage |
| 3 | Prototype test: stand 10 s, walk 2 m, turn 90° both ways, 5 min without a fall, 20 min on one charge | Continuous video and a test log |
| 4 | Run from the robot's own battery with a boot service (no USB from a computer) | Video from power-on to walking |
| 5 | Weigh prototype #1; log knee current and temperature over 5 min; rerun the walk sim with the measured Feetech model | Log files and sim report |
| 6 | Fold the fixes into CAD and firmware; test-fit the screw bag; redo the build book for v0.7.x | New print set and illustrated build book |
| 7 | Build prototypes #2-#5 and repeat the test on each | Five test records |
| 8 | Freeze v0.8.0 after five robots pass; then a batch of 10, then 100 | Release tag and build records |

## 3. Radxa + Arduino UNO Q path

We want Huebot to build with both **Radxa** and **Arduino**.

- **UNO Q (production today).** The v0.7.x head is built around the UNO Q 2 GB: the top shell has its standoff pilots and hat rev F plugs into its two 2 × 30 board-to-board connectors. The UNO Q's STM32 MCU sits next to the Linux SoC and already drives the servo bus.
- **Radxa Zero 3W (design path).** Rev C puts a Radxa Zero 3W in the head for the walking policy, with a head board on its 40-pin header and a trunk board. The pin budget works (16 of 27 pins used); the neck needs a 6-pin cable with doubled power ([rev C status](PCBA/archive/rev-c/STATUS.md)). A Radxa hat with an STM32G030 servo MCU (rev G) was also designed; it needs a top head shell that holds the Radxa, which is not in CAD yet.

The combined layout we are working towards: **Radxa Zero 3W for policy and camera, UNO Q (or its MCU role) for servos and sensors**, or two product variants on the same body. Steps:

1. Measure the Radxa's current while the policy runs and confirm the header pitch against the head space.
2. Design a top head shell that holds the Radxa and re-check the cable lengths.
3. Draw the Radxa head board (from rev C / rev G) or a bridge between the Radxa and the UNO Q.
4. Write the Feetech servo driver for the Radxa side (the earlier runtime spoke Dynamixel 2.0 only).
5. Run the prototype test from §2 step 3 on each compute option.

## Good next experiments

Clearer wiring diagrams, a repeatable actuator characterization of the HD-1910, a tested print-profile library and a new illustrated build book would help every builder. To propose work, describe the user benefit, the smallest useful change, the compatibility impact and the evidence that would show success.
