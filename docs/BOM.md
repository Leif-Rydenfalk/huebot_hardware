# Bill of materials and component specifications

[Project](../readme.md) · [Purchasing list](../BOM.md) · [Build guide](BUILD_GUIDE.md) · [Print inventory](PRINTING.md)

## Robot purchasing list

The purchasing list, cable lengths, supplier list and public prices are in [BOM.md](../BOM.md). This page adds the specifications to buy against.

## Controller

**Arduino UNO Q 2 GB (ABX00162).** Linux SoC (policy, camera, audio) next to an STM32 MCU (servo bus and real-time I/O). The v0.7.x top head shell has three Ø1.72 mm pilots for M2 × 6 + 5 F-M standoffs under the board. The 4 GB / 32 GB variant has the same footprint.

**Radxa Zero 3W (design path).** 40-pin header; the rev C package uses 16 of 27 usable pins. Not in the v0.7.x head. See [roadmap §3](../ROADMAP.md#3-radxa--arduino-uno-q-path).

## Servo: Feetech HD-1910-C001

### Mechanical and interface data

| Item | Value |
| --- | --- |
| Size / mass | 34 × 20 × 23 mm, 21 g |
| Output | 25T spline |
| Bus | TTL half duplex, 1 Mbit/s, Feetech STS-style register map |
| Encoder | 12-bit magnetic (4096 counts per turn; 1024 counts = 90°) |
| Lead | 15 cm, AMP 2.0 3-pin plug |

### Electrical data

| Item | Datasheet | Measured |
| --- | --- | --- |
| Stall torque at 7.4 V | 15 kg·cm | 7.5 kg·cm (bench, 2026-10-26) |
| Stall current at 7.4 V | 2.0 A | 2.4 A |

### Registers used on the bench

Present position 56, torque enable 40, voltage 62 (×0.1 V), temperature 63 (°C). Positions are little endian.

### Values used by Huebot

15 servos: 10 leg joints, 4 neck/head joints (neck pitch, head pitch, head yaw, head roll ID 33), mouth ID 34. In simulation the knee peaks at 4.6 kg·cm at 860 g, 1.6× under the measured 7.5 kg·cm.

## Head board: hat rev F

Four-layer board that plugs onto the UNO Q's two 2 × 30 1.27 mm board-to-board connectors. Main parts (LCSC numbers in the [BOM](../PCBA/BOM/UnoQHatRevF-bom.csv)):

| Function | Part |
| --- | --- |
| 2S input, reverse-polarity protection | XT30UPB-M, AON6407 P-FET, 5 A and 3 A PTCs |
| 5 V / 3.3 V rails | TPS62933 buck, TPS61088 boost |
| Current sense | INA226 with a 5 mΩ shunt |
| IMU | LSM6DSV16X |
| Servo bus | SN74LVC1G125 / 126 half-duplex buffers, six PH 3-pin chain connectors |
| Level shifting, I/O | TCA9406, TCA9555 |
| Audio | MAX98357A I2S amplifier, speaker PH 2-pin, mic SH 2-pin |
| Touch | TTP233H |
| Camera, ToF | 22-pin 0.5 mm FFC (IMX219), SH 6-pin (ToF) |
| Trunk IMU | SH 4-pin I2C |

The two foot-contact connectors are left unfitted: the walking policy does not read them.

## Trunk IMU board rev A

LSM6DSV16X, two 100 nF capacitors and an SH 4-pin I2C connector. Fixed with foam tape in the trunk. Files: [PCBA/trunk-imu/](../PCBA/trunk-imu/).

## Fasteners and bearings

See [fastener identification](../BOM.md#fastener-identification). Bearings: 11 × MR1622-ZZ (16 × 22 × 4 mm) at hips, bearing rolls and neck; 2 × 10 × 15 × 3 mm ZZ at the ankles.

## Battery and charger

2S1P 18650 pack, 7.4 V nominal, XT30 male on the 20.6 × 38.4 mm end, BMS ≥ 15 A continuous / 30 A peak, outer size ≤ 20.6 × 38.4 × 71 mm including the wrap. Cells we have had quoted: EVE 25P, Samsung 25R, Tenpower 30PG. Charge with a 2S (8.4 V) Li-ion charger. Check polarity at the XT30 before connecting.

## Printed materials and workshop items

PLA (Bambu PLA Basic white was used for reference slices) and TPU 95A (Bambu TPU 95A HF). PH0 and PH1 screwdrivers, a current-limited bench supply (≥ 3 A), a multimeter, a Feetech URT-2 for servo IDs.
