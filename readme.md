<div align="center">

# Huebot

**English** · [简体中文](README_CN.md)

Head board files and status: [English](PCBA/README.md) · [简体中文](PCBA/README_CN.md).

**Build a walking robot duck. Explore how it moves. Make it your own.**

A 3D-printable biped built around the Arduino UNO Q (with a Radxa Zero 3W path in design) and 15 Feetech serial-bus servos.

[Build guide](docs/BUILD_GUIDE.md) · [Bill of materials](BOM.md) · [Firmware](firmware/) · [Simulation](rl/) · [Roadmap](ROADMAP.md)

<img src="media/v071-product-final/front34.png" alt="Grey CAD render of Huebot, a duck-shaped biped robot with a camera in its head" width="540">

*Huebot v0.7.x, CAD render of the production geometry.*

</div>

## Meet Huebot

Huebot (also "Huey") is a duck-shaped biped robot built by **ce-net** from Pollen Robotics' **Microduck**. It keeps Microduck's printed body and lower head and adds our own **top head shell for the Arduino UNO Q**, our own **head board (hat rev F)**, a **trunk IMU board**, a camera, a ToF sensor, a speaker and a microphone, all running on fifteen Feetech HD-1910 bus servos.

This repository is the hardware starting point: **print the parts, prepare the electronics, and assemble the robot**. It also holds the servo-bus firmware we run on the UNO Q and the MuJoCo simulation we use to check every part change before printing.

| Build | Run | Experiment |
| --- | --- | --- |
| Print the 36-piece set (PLA + TPU). Assemble with the build guide and the CAD renders. | Wire the servo bus to the UNO Q and move each servo from the bench scripts. | Run the MuJoCo walk, stand and sit checks with our part meshes and masses. |
| [Hardware files](#hardware-files) | [Servo-bus firmware](firmware/) | [Simulation](rl/) |

## A closer look

<img src="media/v071-product-final/side.png" alt="Side render of Huebot showing the legs, trunk and head" width="960">

*Huebot v0.7.x side view — printed body, articulated legs, and a head with camera, ToF window and a movable beak.*

<table>
  <tr>
    <td align="center" width="50%"><img src="media/v071-product-final/head.png" alt="Close render of the Huebot head" width="440"><br><strong>Our own head</strong><br>Top shell v0.4.3 for the UNO Q, M12 camera, ToF sensor, mouth servo.</td>
    <td align="center" width="50%"><img src="media/v071-product-final/back.png" alt="Rear render of Huebot" width="440"><br><strong>The Microduck body</strong><br>Pollen's printed body and legs, with screw-seat fixes.</td>
  </tr>
</table>

The images are CAD renders of the production geometry. The first prototypes are being assembled now; see the [roadmap](ROADMAP.md) for what is proven on hardware and what is not.

## Hardware at a glance

| Subsystem | What it uses | Role |
| --- | --- | --- |
| Controller | Arduino UNO Q 2 GB (production) · Radxa Zero 3W (design path, see [roadmap](ROADMAP.md#3-radxa--arduino-uno-q-path)) | Linux host for policy inference; the UNO Q's STM32 MCU drives the servo bus |
| Actuation | 15 Feetech HD-1910-C001 serial-bus servos | 10 leg joints, 4 neck/head joints, 1 mouth joint |
| Head board | Huebot UNO Q hat rev F (4-layer, KiCad) | Power (TPS62933 buck), current sense (INA226), IMU, I2S audio amp (MAX98357A), I/O expander (TCA9555), touch (TTP233), half-duplex servo bus buffers |
| Motion sensing | LSM6DSV16X 6-axis IMU on the trunk IMU board rev A | Acceleration and angular velocity at the body |
| Perception | IMX219 camera with M12 lens · VL53L8CX 8 × 8 ToF | Vision and distance |
| Audio and touch | 28 mm 8 Ω speaker · electret mic · copper touch pad | Voice, sound and touch |
| Structure | 32 PLA pieces | Body, legs, neck and head |
| Soft parts | 4 TPU 95A pieces | Soles and beak |
| Power | 2S1P 18650 pack, XT30, BMS ≥ 15 A | 7.4 V nominal to the servos and boards |

The walking policy outputs targets for **14 joints**; the mouth servo is controlled separately. Component details are in the [BOM notes](docs/BOM.md).

### How the system connects

```mermaid
flowchart TD
    SIM[Training computer: MuJoCo sim and policy] -->|Export ONNX policy| HOST
    HOST[UNO Q Linux: 50 Hz ONNX policy] <-->|Bridge| MCU[UNO Q STM32: servo bus loop]
    MCU <-->|TTL half duplex, 1 Mbit/s| SERVOS[15 Feetech HD-1910 servos]
    IMU[Trunk IMU board: LSM6DSV16X] -->|I2C| HAT
    HAT[Huebot hat rev F] --- MCU
    HAT --- SERVOS
    CAM[IMX219 camera + VL53L8CX ToF] --> HOST
    RADXA[Radxa Zero 3W: optional policy and camera host] -.->|design path| HOST
```

This is a functional overview; use the board files and the build guide for electrical connections.

## Start your build

> **Current design: Huebot v0.7.3, print set v0.7.4 (2026-11-06). Current head board: hat rev F.** Earlier boards (rev B, rev C Radxa package, servo controllers) are in [PCBA/archive/](PCBA/archive/).

### 1. Prepare parts and electronics

Open the [bill of materials](BOM.md) for the purchasing list, supplier links and public list prices, and [PCBA/](PCBA/) for the head-board files.

| Part | Quantity |
| --- | ---: |
| Arduino UNO Q 2 GB ([Arduino Store](https://store.arduino.cc/products/uno-q)) | 1 |
| Huebot hat rev F, assembled ([files](PCBA/)) | 1 |
| Trunk IMU board rev A, assembled ([files](PCBA/trunk-imu/)) | 1 |
| Feetech HD-1910-C001 serial-bus servo | 15 |
| Bearing MR1622-ZZ, 16 × 22 × 4 mm | 11 |
| Bearing 10 × 15 × 3 mm ZZ | 2 |
| 2S1P 18650 pack, XT30 male, BMS ≥ 15 A continuous | 1 |
| M2 × 5 pan head PH0, black, head ≤ Ø3.8 mm | 116 |
| M2 × 8 pan head PH0 | 11 |
| M2.5 × 6 pan head PH1 | 4 |
| M2 × 6 + 5 F-M brass standoff | 3 |
| Nylon washer 2.2 × 5 × 1.0 mm | 3 |
| IMX219 camera module with M12 lens + 22p → 15p FFC | 1 |
| VL53L8CX ToF carrier | 1 |
| Speaker 28 mm 8 Ω · electret mic · copper touch pad | 1 each |
| Cable set and servo leads ([lengths](BOM.md#cable-set)) | 1 |

Confirm the pack size, connector and polarity using the [component notes](docs/BOM.md) before powering the build.

**The screw bag uses three screw sizes only.** All screw positions were ray-cast on the full assembly (126 positions, all within the bite rule). The bag has been counted in CAD but not yet test-fitted on a printed robot.

<img src="media/screws/sheet.png" alt="Reference sheet of the three screw types in the Huebot bag" width="700">

### 2. Print the structure

#### Complete 3MF print project

| Robot version | Complete print project |
| --- | --- |
| **v0.7.4 — Production set (36 pieces)** | [Download v0.7.4 3MF](https://raw.githubusercontent.com/Leif-Rydenfalk/huebot_hardware/main/3DManufacturingFormat/huebot_v0.7.4.3mf) |

Open the project in **Bambu Studio** (or OrcaSlicer / PrusaSlicer), press **Arrange** to spread the parts over plates, assign PLA and TPU, then slice. We sliced with **0.4 mm nozzle, 0.20 mm Standard**, PLA with a brim, TPU without.

[Print guide](3DManufacturingFormat/README.md) · [简体中文](3DManufacturingFormat/README_CN.md)

#### Individual STL files

| Kit and folder | STL files | Filename prefix |
| --- | ---: | --- |
| [v0.7.4 — Production set](structure/HUEBOT_V074_/) | 36 | `HUEBOT_V074_` |

Numbered files such as `_01` and `_02` already represent separate instances: print each file once. Parts marked `TPU` need TPU 95A. One set is about **370 g** of filament (336 g PLA + 32.7 g TPU) and about **30 h** on a Bambu A1.

Use the [print inventory](docs/PRINTING.md) to track parts. Each part has an inspection sheet (six sides, two iso views, two section cuts) in [structure/HUEBOT_V074_/inspect/](structure/HUEBOT_V074_/inspect/).

### 3. Configure servos and assemble

Give each servo its own ID **one servo at a time** before it goes on the bus (all servos ship as ID 1). Wire the bus as in [firmware/unoq-bus-bringup/](firmware/unoq-bus-bringup/README.md): UNO Q D0/D1 crossed to the Feetech URT-2 TX/RX. Then follow the [build guide](docs/BUILD_GUIDE.md).

### 4. Calibrate and bring it to life

Check every servo's reply, voltage and temperature at rest, calibrate the zero pose with the robot supported, then run the stand and walk tests in stages. The walking policy is Pollen Robotics' published Microduck policy run at 50 Hz, checked in MuJoCo with our part meshes and masses ([rl/sim/](rl/sim/README.md)).

## Hardware files

| Path | Contents |
| --- | --- |
| [BOM.md](BOM.md) | Whole-robot purchasing list, supplier links, public list prices |
| [structure/HUEBOT_V074_/](structure/HUEBOT_V074_/) | v0.7.4 STL set (36 pieces) with inspection sheets |
| [3DManufacturingFormat/](3DManufacturingFormat/) | 3MF print project, sliced A1 plates (v0.7.1), accessories, experimental head shells |
| [Hat rev F schematic](PCBA/UnoQHatRevF.kicad_sch) · [PCB](PCBA/UnoQHatRevF.kicad_pcb) | KiCad 10 source |
| [Hat rev F BOM](PCBA/BOM/UnoQHatRevF-bom.csv) · [Placement data](PCBA/CoordinatePoint/) | Board materials (LCSC part numbers) and placement coordinates |
| [Hat rev F layout](PCBA/SilkscreenLayout/) | Front/back SVG and renders |
| [Trunk IMU board](PCBA/trunk-imu/) | KiCad, DRC/ERC, Gerbers, BOM, CPL, STEP |
| [Previous boards](PCBA/archive/) | Hat rev B, Radxa rev C package, servo controllers, pin budgets |
| [firmware/](firmware/) | UNO Q servo-bus bridge, trunk IMU firmware |
| [rl/](rl/) | MuJoCo simulation, walk checks, videos |
| [variants/tiny-microduck/](variants/tiny-microduck/) | Draft of a smaller 9 g-servo version (not built) |
| [docs/](docs/) | Build, printing, BOM, validation, FAQ and troubleshooting notes |

## From hardware to your own behavior

| Folder | Purpose |
| --- | --- |
| **[huebot_hardware](https://github.com/Leif-Rydenfalk/huebot_hardware)** | Mechanical parts, electronics, BOM and assembly |
| **[firmware/](firmware/)** | UNO Q servo-bus bridge and bench scripts; trunk IMU firmware |
| **[rl/](rl/)** | Simulation with our parts, gait and fatigue checks, policy runs |

Keep the hardware, firmware and policy revisions together in your build record. This makes it easier to reproduce a working configuration and diagnose changes.

## Origins and contributions

Huebot builds on [Microduck](https://github.com/pollen-robotics/microduck) and [microduck_rl](https://github.com/pollen-robotics/microduck_rl) by **Pollen Robotics**. The duck form, body parts, 15-servo arrangement and walking policy originate in that work. Our adaptation focuses on **the UNO Q head (top shell, hat, camera, ToF, audio), the Feetech HD-1910 servo bus, screw-seat fixes for a kit, and the Radxa compute path**. See [origins and adaptations](UPSTREAM.md).

Working with an AI coding agent? Point it at [AGENTS.md](AGENTS.md); task guides are in [skills/](skills/) and the short index is [llms.txt](llms.txt).

Build reports, tested print settings, assembly photos and reproducible fixes are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) or [open an issue](https://github.com/Leif-Rydenfalk/huebot_hardware/issues).

## Hardware licensing

Our original hardware design files are released under **CC BY-NC-SA 4.0**, the same terms as the upstream Microduck 3D models. See [LICENSING.md](LICENSING.md) for scope and upstream notices. For commercial licensing, open an issue or write to ce-net, Kungsgatan 103, 903 31 Umeå, Sweden.
