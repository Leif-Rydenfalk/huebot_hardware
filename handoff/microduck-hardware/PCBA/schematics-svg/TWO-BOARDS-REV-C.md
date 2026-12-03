# Two boards, one cable through the neck (electronics rev C)

> **SUPERSEDED 2026-09-24 by [SIMPLE-2026-09-24/](SIMPLE-2026-09-24/README.md)** (foreman/win-01e3).
> This plan's premise is false. Pollen's RPI Robot HAT is published (Apache-2.0, `pollen-robotics/elec_RPI_Robot_HAT`) and its
> JLCPCB fab package, BOM and pick-and-place are already in `research/cable-review-2026-09-09/PCB source files/Official HAT C1/`.
> The IMU board has a routed community version (`fanhao375/microduck-replica` `hardware/imu_to_dxl/`) that takes the Feetech plug.
> So we order both boards as published. Rev C (no codec, trunk board, one neck cable) is not drawn. Kept for the record only.

2026-09-24 · foreman/win-f048 · answers problem 2 of `docs/review-ming-2026-09-24/REVIEW-MING-2026-09-24.md`

## The problem

Pollen's Robot HAT and its `imu_to_dxl` board are not published. Route A replaces them with
off-the-shelf modules and cables: a USB servo adapter (FE-URT-1) with a USB-C to Mini-B cable,
a DC pigtail, a SmallRig plate, a USB audio dongle with a separate mic amp, and an IMU on a
Qwiic cable. That is 8 extra parts in the head and a 4-wire I²C cable that has to run from the
head down through the neck to the trunk.

## Why it got messy (three findings from our own files)

1. **The head board failed on the codec, not on the idea.** Rev B (`robot-hat-revb/`) failed 5
   layout rounds. Three of the four joins that stayed open longest (`i2s3/WCLK`, `AVDD_3V3`,
   `AIC_RESET`) are codec nets, and the detours come from the TLV320AIC3104's mic pins facing
   away from the audio connector (`robot-hat-revb/notes/09-round5.md`, "The floorplan reason").
   The codec also drags in a 1.8 V LDO, a 12 MHz oscillator and I²C setup.
2. **Power runs up the neck and back down.** The battery sits in the trunk and feeds the HAT in
   the head (`wiring/CABLES.md` row 21, `bat-hat`, crosses 720° of neck and head joints). The
   servo bus then carries that current back down the neck to the legs. Both neck cables carry
   the current of all 15 servos.
3. **The IMU has to be in the trunk.** The walking policy reads the trunk IMU at site
   (−21, 0, 105.3) (`SPEC.md` §5). An IMU on the head board moves with the head, so rev B's
   BMI088 is dormant, and Route A's Qwiic IMU needs I²C wires through the neck.

## The solution

Keep two small custom boards, drop the parts that made them hard, and turn the power flow
around so the servo bus is the only cable through the neck.

```
  HEAD                                      TRUNK
  ┌──────────────────────┐   one 3-pin     ┌───────────────────────────┐
  │ Radxa Zero 3W        │   bus chain     │ trunk board               │
  │  └ head board rev C  │◄── GND·V·DATA ──┤  battery spring contacts  │◄─ NP-F550
  │    5 V buck ◄ bus V  │  (id30..id34)   │  IMU LSM6DSV16X + MCU     │
  │    bus buffer        │                 │   = bus device ID 200     │
  │    I²S amp + I²S mic │                 │  port L ─► id20..id24     │
  │    ToF socket        │                 │  port R ─► id10..id14     │
  └──────────────────────┘                 └───────────────────────────┘
```

### Board 1: trunk board (replaces `imu_to_dxl` and the banana contact board)

| block | part | why |
|---|---|---|
| battery in | spring contacts for the NP-F550 slot | the banana contact board's job, now on this board (3 custom boards become 2) |
| protection | one polyfuse per port (head, left leg, right leg) | a short in one leg cannot take down the head |
| IMU | ST LSM6DSV16X (Pollen's chip, `ce-parts/lsm6dsv16x/`) | same sensor the policy was trained on |
| MCU | STM32G0-class, USART in single-wire half-duplex mode | talks on the servo bus with no external buffer chip |
| 3.3 V | LDO rated above 8.4 V input | runs from pack voltage |
| ports | 3 × servo-lead sockets matching the HD-1910 plug | the bus star point `wiring/cables.json` already assumes (option A in `imu-to-dxl/board.py`) |

The MCU answers as bus ID 200 in the servos' own protocol (Feetech SCS for the HD-1910,
Dynamixel 2.0 if we fall back to XL330). The software reads the IMU the way Pollen's does:
one register read on the bus (`research/raw/duck-control_src_imu.rs`, `model.rs:78`).
`imu-to-dxl/board.py` is the starting point; it already builds this board minus the battery
contacts and fuses.

### Board 2: head board rev C (from rev B)

| rev B | rev C | effect |
|---|---|---|
| TLV320AIC3104 codec + TLV70018 1.8 V LDO + 12 MHz oscillator | MAX98357A I²S amplifier + ICS-43434 I²S MEMS mic | 3 parts and the whole codec floorplan gone; no MCLK, no I²C setup |
| BMI088 IMU (dormant) | removed | the IMU lives on the trunk board |
| battery wire pads (J2) | power from the head bus socket | the 720° battery cable is gone |
| 2 layers | 4 layers | rev B's own conclusion: turns 2 of its 3 FAIL rows green (`robot-hat-revb/README.md`) |
| D30V30F5 5 V buck, 74LVC1G125/126 bus buffers, ToF JST-SH, 40-pin socket | kept | already routed and checked in rev B |

Both audio chips have mainline Linux drivers, checked 2026-09-24 in torvalds/linux master:
`sound/soc/codecs/max98357a.c` (`"maxim,max98357a"`) and `sound/soc/codecs/ics43432.c`
(`"invensense,ics43432"`). They share BCLK and LRCLK on the I²S3 pins rev B already uses
(40-pin 12, 35, 38, 40), so the Radxa needs one device-tree overlay and no extra wiring.

## Before and after

| | Route A (off the shelf) | rev C (two boards) |
|---|---|---|
| custom boards | 0 | 2 (was 3 in Pollen's design) |
| cables through the neck | bus chain + I²C (IMU) + battery feed | bus chain only |
| servo current through the neck | all 15 servos | the 5 head servos + head electronics |
| modules in the head | FE-URT-1, USB audio dongle, MAX9814, SmallRig plate, 5 cables | none; the board sits on the Radxa |
| software changes | servo driver (Feetech) + IMU moved to I²C + USB audio | servo driver (Feetech) + one DT overlay |

Off-the-shelf parts that remain: Radxa Zero 3W, camera and ribbon, ToF sensor, speaker,
NP-F550 batteries and charger, gamepad.

## Open checks (measured before anyone orders)

1. **HD-1910 lead wire gauge** against the head chain's current (5 servos + ≈ 1.5 A for the
   Radxa at 5 V). Needs the servo in hand; ties to `docs/CHECK-SERVO-PLUG-LEIF-2026-09-23.md`.
2. **Stock and price** of MAX98357A, ICS-43434 and the MCU at LCSC: the LCSC API returned 403
   on 2026-09-24, so none is fetched. The JLCPCB BOM upload is the check.
3. **Mic port**: the ICS-43434 is bottom-ported; the head shell needs a hole over it.
4. **Trunk board size** against the IMU site and the battery slot in the printed trunk.
5. **Firmware**: a bus slave at ID 200 in Feetech SCS on the MCU; bench-test with the FE-URT-1
   before the robot is built (the FE-URT-1 stays useful as a bench tool, not in the robot).

## Next steps

1. Extend `imu-to-dxl/board.py` into the trunk board: battery contacts, 3 fused ports.
2. Fork `robot-hat-revb/board.py` to `robot-hat-revc/`: swap the audio block, drop BMI088,
   power from the bus socket, 4 layers; run the same meter and KiCad DRC.
3. Re-run `wiring/measure.py` with the battery feed removed and the head chain carrying power.
4. Quote both boards at JLCPCB with assembly.
