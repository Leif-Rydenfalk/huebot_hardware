# Huebot v0.7.4 · Production Set

English · [简体中文](README.zh-CN.md)

These 3D-printable parts are the production Huebot: Microduck's body and lower head with screw-seat fixes, plus our own top head shell for the Arduino UNO Q.

## STL files

This folder contains **36 individual STL files** for one robot (34 part designs; neck plate and yaw2roll are needed twice). Every file starts with `HUEBOT_V074_`. Suffixes `_01` and `_02` are separate instances. [`parts.csv`](parts.csv) lists version, material, grams and minutes per piece; [`inspect/`](inspect/) has an inspection sheet per part.

| Part group | Files |
| --- | --- |
| Head | [Top head shell](HUEBOT_V074_TOP_HEAD_SHELL.stl), [bottom head shell](HUEBOT_V074_BOTTOM_HEAD_SHELL.stl), [motor support](HUEBOT_V074_MOTOR_SUPPORT.stl), [face](HUEBOT_V074_FACE_PART.stl), [eye ring](HUEBOT_V074_EYE_RING.stl), [M12 lens holder](HUEBOT_V074_M12_LENS_HOLDER.stl), [jaw](HUEBOT_V074_JAW.stl) |
| Neck | [Neck plate ×2](HUEBOT_V074_2x_NECK_PLATE_01.stl), [neck pitch](HUEBOT_V074_NECK_PITCH.stl), [yaw2roll ×2](HUEBOT_V074_2x_YAW2ROLL_01.stl), [yaw-roll motion](HUEBOT_V074_YAW_ROLL_MOTION.stl) |
| Trunk | [Left shell](HUEBOT_V074_TRUNK_SHELL_LEFT.stl), [right shell](HUEBOT_V074_TRUNK_SHELL_RIGHT.stl), [base](HUEBOT_V074_TRUNK_BASE.stl), [power support](HUEBOT_V074_POWER_SUPPORT.stl), [PCB locker](HUEBOT_V074_BANANA_PCB_LOCKER.stl) |
| Legs | Hips, bearing rolls, upper legs, rigidity plates, shins, ankles, feet (left and right) |
| Flexible parts (TPU) | [Left sole](HUEBOT_V074_SOLE_LEFT_TPU.stl), [right sole](HUEBOT_V074_SOLE_RIGHT_TPU.stl), [jaw soft](HUEBOT_V074_JAW_SOFT_TPU.stl), [soft mouth top](HUEBOT_V074_SOFT_MOUTH_TOP_TPU.stl) |

## Printing and assembly

Print each file once. Do not multiply it again by a retained `2x` label.

1. Import the STLs into your slicer in millimetres at 100 % scale. Check orientation against the inspection sheet and place each part on the build plate.
2. Use TPU 95A for parts marked `TPU`. See the [3MF print project](../../3DManufacturingFormat/README.md) and the [print inventory](../../docs/PRINTING.md).
3. Sourcing and assembly: [Bill of materials](../../BOM.md) · [Build guide](../../docs/BUILD_GUIDE.md)

STEP files are available on request.

## Credits

Huebot is based on Pollen Robotics' Microduck. [Huebot hardware project](https://github.com/Leif-Rydenfalk/huebot_hardware)
