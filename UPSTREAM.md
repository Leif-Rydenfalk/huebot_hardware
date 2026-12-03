# Origins and adaptations

[Project](readme.md) · [Licensing](LICENSING.md)

Huebot is an adaptation of the Microduck ecosystem, not an independently originated robot concept. The printed body and the lower head are Microduck's, printed as-is and then given screw-seat fixes for a kit. This page records the relationship; it is not a completed file-by-file copyright audit.

## Credit the foundation

- [Microduck, Pollen Robotics](https://pollen-robotics.com/microduck/): the robot concept and upstream project.
- [Microduck runtime](https://github.com/pollen-robotics/microduck): upstream onboard software and system reference.
- [microduck_rl](https://github.com/pollen-robotics/microduck_rl): upstream learning environments, walking policy and sim-to-real approach.
- [MuJoCo](https://mujoco.org): physics simulation used for our checks.
- [mjlab](https://github.com/mujocolab/mjlab): training framework used upstream.
- [BAM, Rhoban](https://github.com/Rhoban/bam): actuator modelling.

## What follows upstream and what is adapted

| Area | Inherited or referenced foundation | Huebot adaptation in this repository |
| --- | --- | --- |
| Robot form | Duck-shaped biped with articulated legs, neck, head and mouth | Same body and lower head; our own top head shell (v0.4.3-own) for the Arduino UNO Q |
| Printed parts | Microduck as-printed meshes | Kit iterations: screw seats, closed feet, neck-corner lock, trunk shell seam rebate (v0.7.4) |
| Joint layout | Fifteen servos and the policy joint order | Feetech HD-1910-C001 bus servos, IDs and leads for this head |
| Learning | Microduck walking policy (ONNX) | Run at 50 Hz in MuJoCo with our part meshes and masses; gait, fatigue and drop checks |
| Electronics | Reference robot architecture | Hat rev F for the UNO Q, trunk IMU board, Radxa rev C package, camera, ToF and audio |

"Adaptation" describes the engineering work visible in this repository. It does not establish exclusive ownership of every file.

## Compatibility is a separate question

Do not substitute an upstream policy or runtime solely because the joint count matches. Actuator dynamics, geometry, masses, calibration, command meaning and runtime behavior must also agree. Features demonstrated on an upstream robot are not evidence that this hardware variant supports them.

## Model and design rights need their own record

The [upstream RL README](https://github.com/pollen-robotics/microduck_rl) distinguishes its code license from a noncommercial, share-alike statement for 3D models. We release our derived models under the same CC BY-NC-SA 4.0 terms and keep Pollen Robotics' attribution. Preserve the applicable terms for the actual inherited files and versions when you redistribute derivatives.

## Attribution for articles and demonstrations

Suggested credit: **"Huebot by ce-net, based on Microduck and microduck_rl by Pollen Robotics."** Preserve file-level copyright and license notices in source distributions. This project does not claim endorsement by Pollen Robotics, Hugging Face, Rhoban, Feetech, Radxa or Arduino.
