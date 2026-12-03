# Validation of print set v0.7.4

[Project](../readme.md) · [Roadmap](../ROADMAP.md)

Design checks on the full CAD assembly before printing. **All green on 2026-11-08.** These are CAD and simulation checks; the hardware checks are listed in the [roadmap](../ROADMAP.md).

| Check | Result |
| --- | --- |
| 1. Every part prints (Bambu H2D, 0.20 mm Standard, OrcaSlicer official profiles) | **34 of 34 pass** |
| 2. Static interference, every pair of parts within 0.5 mm, standing pose | **0 real clashes**: 195 pairs checked; every overlap is the same as on the original printed robot or a model artifact (servo hulls, bearing cylinders) |
| 3. Range of motion, each of the 14 joints through its range | **All clear** over the walk range +10°; head roll touches only at -15.3°, outside its firmware clamp of -10..+4° |
| 4. Wiring: routes, length, pinch at any joint angle | **0 leads pinched**; 8 short leads lengthened with a neck service loop ([cable set](../BOM.md#cable-set)) |
| 5. Standing and walking with real masses and servo torque | **Walks and stands 30 s at 737-950 g**, even capped at rated torque; knee peak 4.6 kg·cm at 860 g |

## How it was checked

- Overlap: sampled at 0.2 mm; for watertight pairs the exact boolean volume is added.
- Printability: sliced with the official Bambu Lab H2D 0.4 mm profiles, Bambu PLA Basic and Bambu TPU 95A.
- Walking: Pollen Robotics' Microduck ONNX policy at 50 Hz in MuJoCo with our meshes and measured masses ([rl/sim/](../rl/sim/README.md)).

## Still open (not print gates)

- Weigh prototype #1, log knee current and temperature over 5 min.
- Walk in simulation with the identified Feetech actuator model (25 ms latency).
- Bend radius of the leads, checked by hand on prototype #1.
