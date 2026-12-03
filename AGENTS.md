# AGENTS.md — guide for AI coding agents

For Claude, Codex, Gemini, Cursor and any other agent helping someone build, modify or maintain Huebot.

## What this repository is

The open hardware of **Huebot** ("Huey"): a small duck-shaped biped by ce-net, based on Pollen Robotics' Microduck, with 15 Feetech HD-1910-C001 bus servos and an Arduino UNO Q. It is a **prototype design**: [ROADMAP.md](ROADMAP.md) says what is proven on hardware and what is not.

## Map

| Path | Contents |
| --- | --- |
| [readme.md](readme.md), [README_CN.md](README_CN.md) | Project overview (English, Chinese) |
| [BOM.md](BOM.md), [docs/BOM.md](docs/BOM.md) | Purchasing list, cables, suppliers; component specifications |
| [docs/](docs/) | Build guide, print inventory, validation, troubleshooting, FAQ |
| [structure/HUEBOT_V074_/](structure/HUEBOT_V074_/) | The 36 production STL files, `parts.csv`, inspection sheets |
| [3DManufacturingFormat/](3DManufacturingFormat/) | 3MF project, sliced plates, experimental parts, accessories |
| [PCBA/](PCBA/) | Hat rev F (KiCad), trunk IMU board, [archive](PCBA/archive/) of earlier boards |
| [firmware/](firmware/) | UNO Q servo-bus bridge and bench scripts; trunk IMU firmware study |
| [rl/](rl/) | MuJoCo simulation, ONNX policies, bench and analysis scripts |
| [tools/make_3mf.py](tools/make_3mf.py) | Builds the 3MF project from an STL folder |
| [skills/](skills/) | One `SKILL.md` per task |
| [SUPPLIERS.md](SUPPLIERS.md), [docs/SUPPLIERS-CRM.md](docs/SUPPLIERS-CRM.md) | Suppliers with contacts, quotes, templates |
| [handoff/](handoff/README.md) | Full snapshot of the internal hardware repository: all files, orders, runtime, logs, plans |

## Skills: pick the task

| Task | Skill |
| --- | --- |
| Print the parts | [skills/print-the-robot](skills/print-the-robot/SKILL.md) |
| Order parts and boards | [skills/order-parts-from-suppliers](skills/order-parts-from-suppliers/SKILL.md) |
| Assemble and wire | [skills/assemble-and-wire](skills/assemble-and-wire/SKILL.md) |
| Flash the UNO Q and talk to servos | [skills/flash-firmware-uno-q](skills/flash-firmware-uno-q/SKILL.md) |
| Set IDs and zero positions | [skills/calibrate-servos](skills/calibrate-servos/SKILL.md) |
| Run the simulation | [skills/run-the-mujoco-sim](skills/run-the-mujoco-sim/SKILL.md) |
| Change a part | [skills/modify-a-part-and-validate](skills/modify-a-part-and-validate/SKILL.md) |
| Work on the Radxa option | [skills/radxa-zero-3w-path](skills/radxa-zero-3w-path/SKILL.md) |

## Where truth lives

When two files disagree, trust them in this order, then fix the stale one.

| Question | Source |
| --- | --- |
| What works today | [ROADMAP.md](ROADMAP.md) |
| What to buy, cable lengths, screws | [BOM.md](BOM.md) |
| Who sells it, at what price | [SUPPLIERS.md](SUPPLIERS.md), [docs/SUPPLIERS-CRM.md](docs/SUPPLIERS-CRM.md) |
| Which parts to print | [structure/HUEBOT_V074_/](structure/HUEBOT_V074_/) and [docs/PRINTING.md](docs/PRINTING.md) |
| Board parts | [PCBA/BOM/UnoQHatRevF-bom.csv](PCBA/BOM/UnoQHatRevF-bom.csv) and the KiCad files |
| Joint order and default pose | [rl/sim/common.py](rl/sim/common.py) |
| Servo IDs | `POLLEN_IDS` in [rl/sim/unoq_leg_real.py](rl/sim/unoq_leg_real.py); mouth is 34 |
| Servo bus bytes | [firmware/unoq-bus-bringup/bus.py](firmware/unoq-bus-bringup/bus.py) |

Anything under an `archive/` folder is history. Dated bench logs and READMEs describe one bench on one day: their IDs, offsets and paths are not general.

## Rules

**Units.** STL and 3MF: millimetres at 100 % scale. MuJoCo: metres, kg, radians, seconds (meshes load with `scale="0.001"`). Servo: 4096 counts per turn, 1024 counts = 90°, positions little endian. Bus: TTL half duplex, 1 Mbit/s.

**Printing.** PLA for structure, **always with a brim**; TPU 95A for the four `_TPU` parts, no brim. 0.4 mm nozzle, 0.20 mm layers.

**Safety.** These apply whenever hardware is connected.

1. Ask the person at the bench before any command that moves a servo. State which servo, how far, and how to stop it.
2. Robot supported, one servo first, small moves first.
3. One servo on the bus while changing an ID.
4. Bench supply current-limited, at least 3 A once several servos move together. Servos run from the 7.4 V side.
5. Stop on: servo temperature 55 °C, voltage under 6.0 V, missing replies, a joint that misses its target (blocked), unusual noise.
6. Turn torque off when done and read it back (register 40 = 0).
7. Check battery polarity at the XT30 with a meter before connecting. Switch goes in the + lead.
8. Hat rev F is **unvalidated**: power it alone from a current-limited supply and measure every rail before it touches the UNO Q.

**Money.** Do not place orders or pay. Prepare the list; the person buys.

**Honesty.** Say what was checked: documentation only, simulation, bench, or real robot. A CAD or simulation pass is not a hardware pass. Do not fill gaps with guessed pinouts, part numbers or lengths.

**Public repository.** Supplier contacts, quotes and order records are published here on purpose, by the owner's decision of 2026-12-03 ([SUPPLIERS.md](SUPPLIERS.md), [docs/SUPPLIERS-CRM.md](docs/SUPPLIERS-CRM.md), [handoff/](handoff/README.md)). Anything you commit is public: never add passwords, keys or network credentials, and ask the owner before adding new contact or personal data.

**Licence.** CC BY-NC-SA 4.0 (non-commercial, share-alike). Keep the Pollen Robotics attribution: [LICENSING.md](LICENSING.md), [UPSTREAM.md](UPSTREAM.md).

## Verify a change

| You changed | Check |
| --- | --- |
| Documentation | Every relative link and path exists; numbers match the source files above. Update `README_CN.md` or the `_CN` twin when its English page changes |
| A printed part | [skills/modify-a-part-and-validate](skills/modify-a-part-and-validate/SKILL.md) |
| STL set | `python3 tools/make_3mf.py structure/HUEBOT_V074_ 3DManufacturingFormat/huebot_v0.7.4.3mf` (needs numpy; prints `36 objects`) |
| Simulation code or model | [skills/run-the-mujoco-sim](skills/run-the-mujoco-sim/SKILL.md); `python rl/sim/test_imu.py` (67 tests; 4 error on unpublished files in this repository, so compare with that baseline) |
| Servo ID safety code | `test_safe_setid.py`, set up as in [skills/calibrate-servos](skills/calibrate-servos/SKILL.md) (3 PASS) |
| Firmware | Compile, then `bus.py scan` and `pos` on one servo before anything moves |
| A board | KiCad ERC and DRC, then re-export BOM and placement |

There is no CI and no single test command.

## Known gaps (do not be surprised)

- `rl/sim/` needs Pollen's robot model, which is not in this repository.
- Scripts that import `unoq_leg_real.py` expect an older folder layout; see the calibration skill for the workaround.
- Several scripts refer to tools and repositories that are not published here (`servo-bus-control`, `servo-bench`, the `bus_batch` MCU sketch). Some docstrings assume macOS and FreeCAD's Python.
- No CAD source for the printed parts here (STL only; STEP on request, via an issue).
- No hat rev F Gerbers; no illustrated build book for v0.7.x; no battery boot service.

Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).
