# Hardware troubleshooting

[Build guide](BUILD_GUIDE.md)

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| No servo answers on the bus; the UNO Q only hears its own bytes, inverted | D0/D1 not crossed at the URT-2, servo supply off, or the lead on the wrong row | Cross UNO Q D0/D1 to the URT-2 TX/RX, power the servo side (7.4 V), use the TTL row. See [bus bring-up](../firmware/unoq-bus-bringup/README.md) |
| Corrupted replies when several servos are on the bus | Several servos share ID 1 | Set IDs one servo at a time |
| Bench supply "rattles" and voltage sags when servos move together | Supply current limit too low (1 A) | Raise the limit to ≥ 3 A, slow the motion |
| Replies missing intermittently | Read window too short | Use a 30 ms collect window, retry reads |
| The two trunk halves will not close | Right shell older than v0.1.3-kit (no seam rebate) | Print the v0.7.4 right trunk shell |
| Slicer reports a repaired foot mesh | Foot STL older than v0.7.3 | Use the v0.7.4 feet |
| Leads pull at the neck while walking | Leads cut to the old lengths | Use the [2026-11-08 cable lengths](../BOM.md#cable-set) with a service loop |
| Robot stops when the USB cable is removed | No battery boot service yet | Open item on the [roadmap](../ROADMAP.md) |
