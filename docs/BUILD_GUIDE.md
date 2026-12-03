# Build and first-power workflow

[Project](../readme.md) · [BOM](BOM.md) · [Print inventory](PRINTING.md) · [Troubleshooting](TROUBLESHOOTING.md)

There is no illustrated v0.7.x build book yet (the [old book](archive/Microduck-LEGO-build-book.pdf) is for an earlier body and head). Until it exists, use this checklist with the CAD renders in [media/](../media/) and the [inspection sheets](../structure/HUEBOT_V074_/inspect/).

## 1. Establish a matched build

Record the print set (v0.7.4), hat revision (rev F), trunk IMU board (rev A), servo model (HD-1910-C001), battery pack and firmware commit before you start. Keep these together; a change to one can change fit, wiring or calibration.

## 2. Prepare the boards and individual servos

1. Assemble hat rev F and the trunk IMU board. Before plugging the hat into the UNO Q, power it from a current-limited supply and measure every rail.
2. Set servo IDs **one servo at a time** with the Feetech URT-2 or the bench bridge (`bus.py setid`). All servos ship as ID 1; two servos with the same ID corrupt each other's replies.
3. Label each servo with its ID and joint.
4. Read back position, voltage and temperature of each servo with torque off.

## 3. Assemble

1. **Legs:** hips, bearing rolls (MR1622-ZZ), upper legs with rigidity plates, shins, ankles (10 × 15 × 3 mm bearings), feet and TPU soles. Thigh idler axes take the four M2.5 × 6.
2. **Trunk:** power support, trunk base, left shell, right shell, then the M2 × 8 neck-corner lock from below. Trunk IMU board on foam tape.
3. **Neck:** neck plates (two, the second turned 180°), neck pitch, yaw2roll (two), yaw-roll motion.
4. **Head:** bottom head shell, motor support, face, eye ring, M12 lens holder with the camera board (2 × M2 × 5), jaw and soft parts, ToF taped behind the top window. UNO Q on three M2 × 6 + 5 standoffs with nylon washers, hat on the UNO Q, then the top head shell closed with 3 × M2 × 5 from the lower head.
5. **Wiring:** use the [cable lengths](../BOM.md#cable-set). Leave a service loop through the neck, and move each joint by hand through its range to check that no lead is pinched.

## 4. Inspect before enabling motion

- Every screw seated, no cracked bosses.
- Each joint moves by hand through its range without hitting a lead.
- Battery polarity at the XT30 checked with a meter; switch in the + lead.
- First power from a bench supply with a current limit (≥ 3 A once several servos move together).

## 5. Calibrate, then test in stages

1. Robot supported, torque on one servo at a time; small moves first.
2. Zero pose, then the stand pose with the robot held.
3. Stand 10 s, walk 2 m, turn 90° both ways, 5 min without a fall, 20 min on one charge.

## Record your build

Photos at each stage, the revision list from step 1, rail measurements, servo IDs and the test video. Share it as an [issue](https://github.com/Leif-Rydenfalk/huebot_hardware/issues); it helps the next builder.
