# Servo controller bench: ESP32 over Wi-Fi, one Feetech servo

Owner: foreman/microduck-assembly.servo-controller (voice: "Servo tutor", identity
`servo-controller` in `~/dev/voice-realtime-brief/identities/`).

Leif, 2026-09-28 13:03: "Check if you can connect the ESP32 I just connected to Wi-Fi and onboard
it onto ce-net and use it as the controller for the controller board over Wi-Fi through the
laptop connection." 13:18: "put a long running agent on helping me 1:1 on the controller for the
servos and instructing me. give me a real time using gemini 3.8".

Done when: the ESP32 answers on ce-net and moves one servo on command over Wi-Fi, with a video or
reading in this folder.

| file | what |
|---|---|
| `STATUS.md` | live state of the boards on this Mac, newest first. The voice tutor reads it. |
| `evidence/` | serial captures, scans, photos |

Read before powering anything: `docs/CHECK-SERVO-PLUG-LEIF-2026-09-23.md` (plug pitch) and
`electronics/bringup-2026-09-25/firmware/UNCERTAINTIES.md` `[[U-PINOUT]]` (pin 1 DATA, 2 VDD,
3 GND is unconfirmed: ohm one lead first).
