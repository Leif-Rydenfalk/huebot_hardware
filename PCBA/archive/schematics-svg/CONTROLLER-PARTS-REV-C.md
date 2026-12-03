# Microduck controller: the two boards and their parts (rev C)

2026-09-24 · the project team · compiled for the operator from `TWO-BOARDS-REV-C.md` (the design
decision, the project team, same day), `robot-hat-revb/out/fab/microduck_head_board_revb-bom.csv`
(the last drawn head board) and `imu-to-dxl/board.py` (the trunk board's starting point).

**Status: nothing here can be ordered yet.** Rev B was drawn and fails its checks
(`robot-hat-revb/STATUS.md`: layout meter 3 FAIL rows, power sim FAIL in 17 of 18 scenarios).
Rev C is the fix and exists as a plan; `robot-hat-revc/` does not exist yet. LCSC numbers below
are only the ones a file already sources (Pollen's HAT BOM); a blank means not yet chosen.

## How it fits together

```
  HEAD                                      TRUNK
  Radxa Zero 3W                             trunk board  ◄─ NP-F550 battery
   └ head board rev C  ◄── one 3-pin ────┤  IMU + MCU (bus ID 200)
     5 V buck, bus buffer,  servo bus       port L ─► left leg servos
     I²S amp + I²S mic, ToF                  port R ─► right leg servos
```

The only cable through the neck is the servo bus. The battery sits in the trunk; the head takes
its power from the bus.

## Board 1: head board rev C (sits on the Radxa, 65 × 30 mm, 4 layers)

| ref | part | job | LCSC | from |
|---|---|---|---|---|
| U1 | Pololu D30V30F5, 5 V 3 A buck module | bus voltage to 5 V for the Radxa | — (Pololu) | kept from rev B |
| U2 | SN74LVC1G126DBV | drives the servo bus when TXEN is high | C7834 | kept |
| U3 | SN74LVC1G125DBV | listens to the bus, feeds UART2 RX | C3040625 | kept |
| U4 | Maxim MAX98357A | I²S class-D amplifier for the speaker | open | **new in rev C** (replaces the codec) |
| U5 | InvenSense ICS-43434 | I²S MEMS microphone, bottom port | open | **new in rev C** |
| F1 | Littelfuse 1812L260/16, 2.6 A PTC | protects the head feed | open | kept |
| D1 | 5V1 zener, SOD-323 | 5 V clamp | C151348 | kept |
| FB1 | ferrite 600 Ω @ 100 MHz, 1.3 A | supply filter | C76884 | kept |
| Q1 | MMBT3906 | (not fitted in rev B) | C727128 | kept |
| C | 100 µF 25 V polymer (1), 10 µF 25 V (1), 10 µF 10 V (1), 1 µF × 4, 100 nF × 11 | decoupling | 1 µF C52923 · 100 nF C307331 | kept, re-count after the audio swap |
| R | 10k × 5 (C25744), 20k (C25765), 2.2k, 12 Ω × 2, 0 Ω × 3 (C17168) | pull-ups, bus series, straps | as listed | kept, re-count |
| J1 | 2 × 20 socket, 2.54 mm | onto the Radxa header | open (height open) | kept |
| J3 | TE 292133-3, 3-pin | servo bus in from the neck (and head servos) | open | kept; plug must match the HD-1910 (`docs/CHECK-SERVO-PLUG-OPERATOR-2026-09-23.md`) |
| J4 | TE 292133-3, 3-pin | bench port | open | kept |
| J5 | JST BM04B-SRSS-TB | ToF sensor cable | C160390 | kept |
| — | speaker pads / 2-pin | speaker | open | replaces rev B's J6 audio header |

**Removed from rev B:** TLV320AIC3104 codec (C181753), TLV70018 1.8 V LDO, 12 MHz oscillator
(Y1), BMI088 IMU (C194919), battery wire pads J2.

## Board 2: trunk board (new; replaces Pollen's `imu_to_dxl` and the battery contact board)

| ref | part | job | from |
|---|---|---|---|
| U1 | ST LSM6DSV16X, LGA-14L | the IMU the walking policy was trained on | `imu-to-dxl/board.py` |
| U2 | STM32G031F6P6, TSSOP-20 | answers as bus ID 200; single-wire half-duplex USART | `imu-to-dxl/board.py` |
| U3 | TI LP2985A-33DBVR, SOT-23-5 | 3.3 V from pack voltage (up to 8.4 V) | `imu-to-dxl/board.py` |
| F1-F3 | PTC fuse per port (head, left leg, right leg) | a short in one leg does not kill the robot | rev C plan; value open |
| J1-J3 | 3-pin servo-lead sockets matching the HD-1910 plug | bus star point: neck, left leg, right leg | rev C plan |
| BT | spring contacts for the NP-F550 slot | battery in | rev C plan (was the banana board) |
| C | 1 µF LDO in, 4.7 µF LDO out, 100 nF per chip | decoupling | `imu-to-dxl/board.py` |

`imu-to-dxl/board.py` still carries a 74LVC1G125 bus buffer; rev C drops it because the STM32G0
USART does half-duplex itself.

## Off-board electrical parts (bought, from `docs/BUY-LIST-WECHAT.txt`)

Radxa Zero 3W (4 GB / 32 GB) · 15 × Feetech HD-1910-C001 servos · NP-F550 2S 2600 mAh × 2 and
a dual charger · IMX219 camera with M12 lens and 22-pin CSI ribbon · VL53L8CX ToF breakout ·
2 W 8 Ω speaker · Bluetooth gamepad · USB-C cable · servo extension leads (AMP 2.0 3-pin) ·
Feetech FE-URT-1 USB adapter (bench tool only, not in the robot).

## Open before ordering

1. HD-1910 plug and lead gauge, measured on a servo in hand.
2. LCSC stock and price for MAX98357A, ICS-43434, STM32G031F6P6 (the LCSC API returned 403 on
   2026-09-24; the JLCPCB BOM upload is the check).
3. A mic hole in the head shell over the ICS-43434.
4. Trunk board size against the IMU site and battery slot.
5. Firmware: bus slave ID 200 in Feetech SCS on the STM32, bench-tested with the FE-URT-1.

## Next steps

1. Fork `robot-hat-revb/board.py` into `robot-hat-revc/`: audio swap, no BMI088, bus power, 4 layers; meter + KiCad DRC.
2. Extend `imu-to-dxl/board.py` into the trunk board: battery contacts, 3 fused ports, no buffer.
3. Quote both at JLCPCB with assembly. Until then the production model carries the PCBA set at
   ¥180 pilot / ¥45 mass as an assumption (`docs/PRODUCTION-LINE.md` §6).
