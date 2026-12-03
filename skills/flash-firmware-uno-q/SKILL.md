---
name: flash-firmware-uno-q
description: Load the servo-bus bridge app onto the Arduino UNO Q and talk to Feetech servos with bus.py (scan, read, position, small move). Use for firmware, flashing and bus bring-up.
---

# Flash the UNO Q servo bridge

[`firmware/unoq-bus-bringup/`](../../firmware/unoq-bus-bringup/): the STM32 sketch forwards raw packets on D0/D1 (`Serial1`); all servo protocol is in `bus.py` on the computer. Tested on the bench with a Feetech URT-2 between the UNO Q and the servo. The hat rev F servo path is **not** validated.

## Needs

- UNO Q connected over USB, `adb` on the computer, Python 3 (`bus.py` uses only the standard library).
- URT-2: UNO Q D0/D1 **crossed** to its TX/RX, servo lead on the TTL row, 7.4 V servo supply on, common ground.

## Flash

The app is `app/` (name `microduck-bus-servo`). It was loaded over adb with `arduino-app-cli app start`. The copy step below uses the usual UNO Q app folder, which the repository does not document: confirm with `arduino-app-cli app list`.

```bash
adb devices
adb shell mkdir -p /home/arduino/ArduinoApps/microduck-bus-servo
adb push firmware/unoq-bus-bringup/app/. /home/arduino/ArduinoApps/microduck-bus-servo/
adb shell arduino-app-cli app start user:microduck-bus-servo
```

It replaces whatever sketch the MCU was running. Ask first. Optional, to flash it at every boot:

```bash
adb shell arduino-app-cli properties set default user:microduck-bus-servo
```

## Talk to the bus

`bus.py` pushes `board/*.py` to `/home/arduino/microduck-bus` itself. Run only one bus program at a time: two collide.

```bash
cd firmware/unoq-bus-bringup
python3 bus.py scan              # PING at several baud rates, no motion
python3 bus.py pos  1            # present position of ID 1, no motion
python3 bus.py read 1 62 1       # voltage, x0.1 V
python3 bus.py read 1 63 1       # temperature, deg C
python3 bus.py read 1 40 1       # torque enable
python3 bus.py move 1 100        # MOVES the servo 100 counts (~9 deg); limit 400
```

`BUS_BAUD` overrides the 1 000 000 default. `python3 watch.py` pings until a servo answers (run it from this folder).

## Torque off

`bus.py` has no torque command, and a servo may keep holding after `move`. Turn torque off and read it back (change both `ID` uses):

```bash
cd firmware/unoq-bus-bringup
python3 -c 'import sys; ID=1; sys.argv=["x","none"]; __file__="bus.py"; exec(open("bus.py").read().replace("\nmain()","")); b=Bus(); b.call("bus_begin",1000000); b.xfer(packet(ID,3,[40,0])); print(read(b,ID,40,1))'
```

Expect `'data': [0]`. If in doubt, switch off the servo supply.

## Other scripts

`swing.py`, `wave.py`, `servo_live.py` and the `.service` files **move servos**, some continuously. They are records of specific benches with fixed IDs and positions. Read the code and adapt before running. `leg_forever.sh` and the `microduck-*.service` units need files and an MCU sketch (`bus_batch`) that are not in this repository.

## No reply?

Only your own bytes come back, inverted: cross D0/D1, check servo power and the TTL row. Intermittent misses: keep the 30 ms collect window and retry. Garbled replies on one ID: two servos share it.

## Trunk IMU to servo-bus firmware

[`firmware/trunk-imu-to-dxl/`](../../firmware/trunk-imu-to-dxl/README.md) is a study, **not for flashing**: the community build has a pin mismatch with the inspected board. The current trunk IMU board rev A connects to the hat over I2C.
