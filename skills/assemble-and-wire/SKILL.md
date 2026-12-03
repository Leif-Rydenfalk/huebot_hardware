---
name: assemble-and-wire
description: Assemble Huebot v0.7.x mechanically, route and connect the cables, and do the first power-up checks. Use for build help, wiring questions or fit problems.
---

# Assemble and wire

Follow [`docs/BUILD_GUIDE.md`](../../docs/BUILD_GUIDE.md); it is a checklist, not a picture book. There is no illustrated v0.7.x build book, and the PDF in `docs/archive/` is for an older body. Use `media/` renders and `structure/HUEBOT_V074_/inspect/` for shapes. If a step is not documented, say so instead of inventing it.

## Before starting

1. Record print set (v0.7.4), hat revision (F), trunk IMU revision (A), servo model, battery, firmware commit.
2. Set every servo ID **before** assembly, one at a time, and label each servo: [calibrate-servos](../calibrate-servos/SKILL.md).
3. Boards: power hat rev F alone from a current-limited supply and measure every rail before it touches the UNO Q. It is unvalidated.

## Order

1. **Legs**: hips, bearing rolls (MR1622-ZZ), upper legs with rigidity plates, shins, ankles (10 × 15 × 3 bearings), feet, TPU soles. Thigh idler axes take the four M2.5 × 6.
2. **Trunk**: power support, base, left shell, right shell, then the M2 × 8 neck-corner lock from below. IMU board on foam tape.
3. **Neck**: two neck plates (second turned 180°), neck pitch, two yaw2roll, yaw-roll motion.
4. **Head**: bottom shell, motor support, face, eye ring, lens holder with camera (2 × M2 × 5), jaw and soft parts, ToF taped behind the top window. UNO Q on three M2 × 6 + 5 standoffs with nylon washers, hat on top, top shell closed with 3 × M2 × 5 from below.

Screws: M2 × 5 (116), M2 × 8 (11), M2.5 × 6 (4). Positions: [`BOM.md#fastener-identification`](../../BOM.md#fastener-identification). The screw count comes from CAD and has not been test-fitted.

## Wiring

- Lengths and plugs: [`BOM.md#cable-set`](../../BOM.md#cable-set).
- Hat connectors: six PH 3-pin servo chains, SH 4-pin trunk IMU, SH 6-pin ToF, 22-pin FFC camera, PH 2-pin speaker, SH 2-pin mic and touch. For which footprint is which, read the [schematic and board](../../PCBA/); do not guess a pinout.
- Foot-contact connectors stay unfitted.
- Leave a service loop through the neck. Move every joint by hand through its range and look for pinched or tight leads.

## First power

1. Polarity at the XT30 checked with a meter; switch in the + lead.
2. Bench supply with current limit (≥ 3 A once several servos move).
3. Read position, voltage and temperature of every servo with torque off.
4. Support the robot; torque on one servo at a time; small moves.
5. Then zero pose, stand pose while held, and the staged test in the build guide.

## Problems

See [`docs/TROUBLESHOOTING.md`](../../docs/TROUBLESHOOTING.md). Common: trunk halves will not close (old right shell; print v0.7.4), corrupted replies (two servos share an ID).
