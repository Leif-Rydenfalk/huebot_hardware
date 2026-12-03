# Uno Q bus servo bridge, 2026-10-02

Leif 08:50: "now youre connected to the uno q. steer the servo".

- `app/` is the Uno Q app `microduck-bus-servo`, flashed 08:53 CST over adb (`arduino-app-cli app start`). The MCU forwards raw packets on D0/D1 (Serial1) to the URT-2 and returns what comes back. It replaces `microduckling-servo` (PCA9685) on the MCU while running.
- `bus.py` builds Feetech-style packets on the Mac: `scan`, `read`, `pos`, `move <id> <delta>` (move capped at 400 counts).
- `watch.py` pings broadcast every 2 s until a servo answers. No motion.

## What was measured, 08:53 to 08:56

- Bridge works: `bus_begin` and `bus_send` answer.
- PING to IDs 0 to 20 and 0xFE at 1M, 500k, 250k, 128k, 115200, 76800, 57600 and 38400 baud: no valid reply.
- RX hears TX inverted and shifted one bit (115200: `ff`->`00`, `00`->`ff`, `0f`->`78`, `55`->`55`). So D0 sees our own signal through the URT-2, and no servo answers after it.
- Likely causes to check on the bench: 7.4 V servo supply off at URT-2 V1/G, D0/D1 crossed at the URT-2 header, servo lead not on the TTL row. Asked Leif 08:57 (#foreman leif).

Signed: foreman/microduck-assembly.

## It moved, 09:04 to 09:07

- After Leif's second rewire at 09:04 (D0/D1 swapped and the bench re-plugged), `watch.py` got the first valid reply: ID 1, 1 Mbit/s, error 0.
- Readback: present position (56) 1449, torque enable (40) 0, voltage (62) 72 = 7.2 V, temperature (63) 31 °C. The STS-style addresses from the Feetech table answer on this HD-1910, positions little endian.
- `move 1 200` then `move 1 -200`: encoder 1449 -> 1649 -> 1450 ([move1.log](move1.log), [move2.log](move2.log)).
- Sweep: three swings of +/-300 counts (+/-26 degrees), 96 encoder samples, settled within about 0.15 s each ([sweep-2026-10-02.json](sweep-2026-10-02.json), picture below). Torque off afterwards (40 = 0, read back).
- Wiring that works: Uno Q D0/D1 crossed relative to the 09-30 bench guide (that guide said D1->TXD, D0->RXD; fix it).

![sweep](sweep-2026-10-02.png)

## Exactly 90 degrees, 09:06:51

Leif 09:05: "can you move the servo exactly 90 degrees". From 1449 to target 2473 (+1024 counts = 90.00 deg): encoder read 2472, 89.91 deg, error one count (0.09 deg). Holding with torque on. [move90.log](move90.log). Note: reply reads at a 20 ms collect window failed intermittently at 09:06; default is now 30 ms.

## Continuous 90 degree swing, from 09:08

Leif 09:07 (via win-8b27): "move it continously in 90 degrees until i say stop". `swing.py` swings 1449 <-> 2473 until `/tmp/microduck-swing.stop` exists, a reply is missing 5 times in a row, temperature reaches 55 C, voltage drops under 6.0 V, or the servo misses its target by over 40 counts; torque goes off when it stops. 09:09:01 swing 21: pos 2472, 7.3 V, 30 C. Reads see corrupted bytes now and then (09:07), so each read retries up to 8 times.

## Three servos, stopped on Leif's word, 09:10

Leif 09:09: three servos on the bus. All answer as ID 1 (replies collide, the cause of the corrupted reads from 09:07). `wave.py` swung all three together with broadcast writes, a 2 s sine of 90 degrees, from 09:10:12. Leif 09:10: "why is the powersupply sounding like a rattlesnake", "this is not good for the servo". Stopped 09:10:47, torque off on all. Likely cause: three servos accelerating together against the bench supply's 1.000 A limit (bench guide), so it drops into current limit and the voltage sags. Not measured. Before moving them again: raise the limit (3 A for three HD-1910s), slow the motion down, give each servo its own ID (`bus.py setid`, one servo on the bus at a time), and wait for Leif to say go.

## Smooth wave of three, 09:20 to 09:30

- Only servo 1 moved and it shook (09:19): wave.py sent 20 position writes a second per servo, back to back, and the replies to servo 1 swallowed the writes to 2 and 3. Fixed in `servo_live.py`: one sync-write packet (0x83, no replies) per half-swing with goal, speed and acceleration, so each servo runs its own smooth profile. Telemetry: one 15-byte read from 56 per servo, live page on http://127.0.0.1:8937/.
- With LO/HI 1449/2473 the encoders swung 1024 counts (servo 2 about 960), but Leif saw about 45 degrees and later said he had not measured. Config read 09:27: all three identical, mode register 33 = 4 (custom), angle limits 0..4095. Now LO/HI 1024/3072 (2048 counts), scale from his eye until a protractor photo measures it.
- 09:29: temperatures 41/40/39 C (31 C at start), voltage 6.9-7.0 V, limit 55 C stops the wave.
- Rust ceapp: foreman/microduck-assembly.1. Microduck app group in ce-os: foreman/microduck-assembly.2.

## The walking policy on the left leg, 2026-10-03

Leif 16:32: run the Microduck walking code on the UNO Q with the real left leg. `sim/unoq_leg_real.py`
(repo root) runs the walking ONNX at 50 Hz on the board, sends the left-leg goals in ONE `bus_batch` call per
tick (MCU sketch `~/dev/servo-bus-control/mcu`), reads the servos back, and keeps the rest of the duck in
MuJoCo. It reuses `bus.py` (packets) and `board/bridge.py` (RouterBridge). Order on the bench: `deploy`,
`remote scan`, `remote calib --ids ...`, `remote delay0`, `remote timing --bus 1`, then `remote run --go
docs/UNOQ-LEFT-LEG-SAFETY-LEIF-2026-10-03.md` once Leif ticked GO there. Dry run with fake servos on the Mac:
`dry` (2000 ticks, robot loop p99 9.6 ms of 20 ms, `out/unoq-leg/dry_summary.json`). Signed:
foreman/microduck-assembly.8.

## Servo IDs on the left-leg bench, 2026-10-03

| id | what | how we know |
|---|---|---|
| **100** | **adapter** (connector servo between the controller cable and the leg; never in the joint map, never commanded) | Leif 17:08 left only it on the bus; full scan answered only id 3; re-IDed 3 -> 100 at 17:10 CST, 30/30 clean reads at 100 |
| 2 | a leg servo (turned second in Leif's 17:03 hand test; joint name not confirmed) | `handmap.jsonl` |
| 1 + 1 | two leg servos sharing id 1, collide on every read | scan 17:01: 0/30 clean |

100 sits outside Pollen's joint ids (10-14, 20-24, 30-34) and the IMU's 200 (`bringup-2026-09-25/firmware/src/model.rs`). Map file: `sim/unoq_leg_calib.json`. Signed: foreman/microduck-assembly.8.

### Re-ID lesson, 2026-10-03 17:43-18:03

Garbled replies on one ID (right header, bad checksum, dropped bytes) are two servos answering at once, not a bad
cable. `setid_noisy.py` wrote ID 23 to "the" servo on ID 1 and renumbered both the hip and the knee. It is retired.
`setid.py` now calls `sim/unoq_leg_real.safe_setid`, which writes nothing unless the old ID gives 30/30 clean reads
alone, the bus holds only the old ID plus the allowed ones, and the new ID is free. Test with a colliding fake
bus: `sim/test_safe_setid.py` (3 PASS; with the clean-read check off, the collision case writes, so the test bites).

## Servo bench tools, 2026-10-03

The one-off scripts in this folder (`handmap*.py`, `turncheck.py`, `bus_state.py`, `raw1.py`, `one_on_id1.py`)
are replaced by `servo-bench` in `~/dev/servo-bus-control/bench/` (recorder, who-moved, collision, map wizard,
zero/range, report, the servo.bench page on :8939). Brief and result: [TOOLS-TASK-2026-10-03.md](TOOLS-TASK-2026-10-03.md).
Signed: foreman/microduck-assembly.8.1.
