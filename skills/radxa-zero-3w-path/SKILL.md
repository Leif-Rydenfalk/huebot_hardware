---
name: radxa-zero-3w-path
description: Work on the planned Radxa Zero 3W compute option for Huebot. It is a paper design, not a buildable variant. Use when someone asks about Radxa.
---

# Radxa Zero 3W path

**Status: designed on paper. Not buildable and nothing is ready to order.** The v0.7.x production robot uses the Arduino UNO Q. Say this first.

## Read

1. [`ROADMAP.md` §3](../../ROADMAP.md#3-radxa--arduino-uno-q-path): current plan and open steps
2. [`PCBA/archive/rev-c/STATUS.md`](../../PCBA/archive/rev-c/STATUS.md): verdicts and blockers
3. [`PCBA/archive/rev-c/DATASHEET.md`](../../PCBA/archive/rev-c/DATASHEET.md): pinouts, bus timing, parts
4. `PCBA/archive/rev-c/` diagrams: `block-diagram.svg`, `power-tree.svg`, `neck-cable-pinout.svg`

These archive files are dated snapshots: some assumptions (for example the battery) differ from today's [`BOM.md`](../../BOM.md). Current files win.

## Key facts from rev C

- 16 of 27 usable pins on the 40-pin header are used.
- A single 3-pin lead through the neck would overload its power contact. The fix is a 6-pin neck cable with doubled power and the head board first in the chain.
- The head and trunk boards are not drawn.

## Open work, in order

1. Measure the Radxa's current with the policy running; confirm the header pitch against the head space.
2. Design a top head shell that holds the Radxa; re-check cable lengths.
3. Draw the Radxa head board, or a Radxa to UNO Q bridge.
4. Write the Feetech servo driver for the Radxa side.
5. Run the prototype test: stand 10 s, walk 2 m, turn 90° both ways, 5 min without a fall, 20 min on one charge.

## Reusable today

- Packet format, registers and checksum in [`firmware/unoq-bus-bringup/bus.py`](../../firmware/unoq-bus-bringup/bus.py) (its transport is adb to the UNO Q; replace it).
- The 50 Hz observation and action loop in [`rl/sim/run_policy.py`](../../rl/sim/run_policy.py) and the ONNX policies in `rl/sim/policies/`.

Do not wire a Radxa from these documents without checking each pin against Radxa's own documentation.
