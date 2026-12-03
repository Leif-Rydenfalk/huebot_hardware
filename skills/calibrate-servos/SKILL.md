---
name: calibrate-servos
description: Assign Huebot servo IDs safely, then measure each joint's zero position and direction. Use when preparing new servos, replacing one, or when poses are off.
---

# Calibrate servos

Set up the bus first: [flash-firmware-uno-q](../flash-firmware-uno-q/SKILL.md).

## IDs

| Chain | Joint: ID |
| --- | --- |
| Right leg | hip_yaw 10, hip_roll 11, hip_pitch 12, knee 13, ankle 14 |
| Left leg | hip_yaw 20, hip_roll 21, hip_pitch 22, knee 23, ankle 24 |
| Neck, head | neck_pitch 30, head_pitch 31, head_yaw 32, head_roll 33 |
| Mouth | 34 |

Source: `POLLEN_IDS` in [`rl/sim/unoq_leg_real.py`](../../rl/sim/unoq_leg_real.py). Bench logs and `unoq_leg_calib.json` contain other IDs (100, 112, 120, 121): those belong to one bench.

## Set one ID

New servos ship as ID 1. **Exactly one servo on the bus.** Writing an ID while two share it renumbers both.

```bash
cd firmware/unoq-bus-bringup
python3 bus.py scan
python3 bus.py setid 1 23     # refuses unless 20 clean replies from ID 1
python3 bus.py pos 23
```

Label the servo. Repeat. The URT-2 with Feetech's own tool also works.

`setid.py` is a stricter variant (30 clean reads, checks the whole bus) that runs on the board and needs the `bus_batch` MCU sketch, which is not published here. Do not use `setid_noisy.py`: it is retired because it renumbered two servos at once.

To run its safety test on a computer (fake bus, no hardware), recreate the folder layout the script expects. `rl/electronics/` is git-ignored.

```bash
mkdir -p rl/electronics
ln -s ../../firmware/unoq-bus-bringup rl/electronics/bringup-2026-10-02-unoq-bus
python rl/sim/test_safe_setid.py        # needs numpy, mujoco; expect 3 PASS
```

## Zero and direction

There is no published one-command calibration for a full robot. `unoq_leg_real.py calib` does the zero step but needs the unpublished sketch. The method it uses can be done by hand:

1. Torque off on every servo (read register 40 back as 0).
2. Hold or jig the robot in the **stand pose**. Joint angles in radians are `DEFAULT_POSE` in [`rl/sim/common.py`](../../rl/sim/common.py):

   | Joint | Left | Right |
   | --- | ---: | ---: |
   | hip_yaw | 0 | 0 |
   | hip_roll | -0.0873 | +0.0873 |
   | hip_pitch | -0.4579 | +0.4579 |
   | knee | -0.0049 | +0.0049 |
   | ankle | +0.4530 | -0.4530 |

   neck_pitch +0.3491, head_pitch +0.3491, head_yaw 0, head_roll 0.

3. Read `python3 bus.py pos <id>` about 20 times per joint; take the median as `zero_count`.
4. Direction: turn the joint by hand in the model's positive direction (check it in the MuJoCo viewer). Counts rise: `sign = 1`; counts fall: `sign = -1`.
5. Turn the joint by hand to both ends and record the count range.

Conversion, with `k = 4096 / (2*pi) = 651.899` counts per radian and `q0` the stand angle above:

```
count = zero_count + sign * (q - q0) * k
q     = q0 + sign * (count - zero_count) / k
```

Keep commands at least 40 counts inside the measured range. Save the result in your own JSON using the fields of `rl/sim/unoq_leg_calib.json` (`id`, `sign`, `zero_count`, `zero_pose: "STAND"`, `hand_range_counts`). **Do not copy that file's numbers**; some are marked assumed, not measured.

The 4096-counts-per-turn scale is from the servo specification. The mouth (34) is not in the simulation model; record its range by hand.

## Check

Robot supported. Command one joint a few degrees from zero, confirm direction in reality matches the model, torque off, next joint.
