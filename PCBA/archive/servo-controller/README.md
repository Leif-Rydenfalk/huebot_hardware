# Servo controller bench: ESP32 over Wi-Fi, one Feetech servo

Goal (2026-09-28): connect the ESP32 to Wi-Fi and use it as the wireless controller for the servo board.

Done when: the ESP32 answers on ce-net and moves one servo on command over Wi-Fi, with a video or
reading in this folder.

| file | what |
|---|---|
| `STATUS.md` | live state of the boards on this Mac, newest first. |
| `evidence/` | serial captures, scans, photos |

Read before powering anything: `docs/CHECK-SERVO-PLUG-OPERATOR-2026-09-23.md` (plug pitch) and
`electronics/bringup-2026-09-25/firmware/UNCERTAINTIES.md` `[[U-PINOUT]]` (pin 1 DATA, 2 VDD,
3 GND is unconfirmed: ohm one lead first).
