# Servo controller: status (newest first)

## 2026-09-29 09:3x, foreman/microduck-assembly.servo-controller

Still blocked on the same three items below. USB read from ioreg at 09:3x: only the Arduino Uno Q
(`/dev/cu.usbmodem3775561752`); no CH340 ESP32 and no CH343 adapter. No `WIFI_*` key in ce-key.
The Servo tutor call runs on gemini-3.8-live (voice-realtime-brief `brief/config.py`) and is also on the
Foreman Real-time tab; no call with Leif has happened yet.

## 2026-09-28 16:2x, foreman/microduck-assembly.servo-controller

| piece | state | proof |
|---|---|---|
| ce-net app `servo.bus-over-wifi` 0.1.0 (`~/dev/servo-bus-over-wifi`, commit f7b71f7) | **HEALTHY** on this node, service `ce.servo.bus-over-wifi`, topic `servo-bus/ctl` | `ce app ps --local`; mesh call `find` answered `{'boards': []}`; `move` without a capability answered `refused: no_capability` |
| host client tests | 6 of 6 pass against a fake ESP32 bridge (echo + one servo) | `python3 -m unittest tests/test_servobus.py` |
| ESP32 firmware | written (`esp32/main.py`, MicroPython 1.29.0 sha256 e67ad601...), **not flashed** | the board was unplugged before flashing |
| ESP32 on USB | **gone**: no `/dev/cu.usb*` since about 14:30 (both the CH340 ESP32 and the CH343 adapter) | `ls /dev/cu.usb*` empty at 15:40 and 16:2x |
| live Gemini call `0928-1339-554e0e` | open, never joined (0 clients) | `voice-brief show` |

Blockers, each needs Leif:

1. Plug the ESP32 back in (any USB port). Flashing starts by itself: `bin/install-esp32` backs up the whole 4 MB first, so the old AT firmware can be put back.
2. Which Wi-Fi it joins and the password, stored as ce-key `WIFI_<NAME>_SSID` / `WIFI_<NAME>_PASSWORD`. None is in ce-key today. The printers' network (TroubleMaker Wi-Fi) is the natural one; the ESP32 and the Mac must be on the same network.
3. Plug check before any servo power: pin pitch 2.0 or 2.5 mm, and which pin is GND (ohm against the case). Written to `PLUG-CHECK.json`; `move` refuses without it.

## 2026-09-28 13:4x, measured by foreman/microduck-assembly.servo-controller

USB devices on the Mac, read from ioreg and passive serial:

| port | chip | what it is | how we know |
|---|---|---|---|
| `/dev/cu.usbserial-1140` | WCH CH340 (1a86:7523) | **ESP32-WROOM-32**, 4 MB flash, MAC `c8:85:41:e3:33:70`, running Espressif ESP-AT 1.1.2 (ESP-IDF v3.0.3) in softAP mode | its boot log on opening the port (`evidence/esp32-boot-2026-09-28.txt`) |
| `/dev/cu.usbmodem5C842888141` | WCH CH343 (1a86:55d3) | probably the Feetech FE-URT-1 servo bus adapter | silent at 115200; `duck-scan` ids 1-20 at 1 Mbps: 0 answered |

What this means:

1. The ESP32's AT firmware listens for commands on UART1 (GPIO16/17), not on USB. `AT` and
   `AT+GMR` over USB got no answer. To put it on Wi-Fi from this Mac it needs new firmware.
2. No servo answers on the bus adapter: either none is plugged in, or it is not powered (the
   FE-URT-1 needs a separate 6-8.4 V supply on its DC jack for the servos).
3. The plug pitch question (2.0 mm vs 2.5 mm) in CHECK-SERVO-PLUG is still open. The pin order
   (DATA/VDD/GND) is unconfirmed. **No servo gets power until both are answered.**

Plan:

1. Back up the ESP32's whole flash (so ESP-AT can be put back), then flash a Wi-Fi servo-bus
   bridge: the ESP32 joins the Mac's Wi-Fi and passes Feetech packets between a UDP port and
   its UART2 (GPIO16 RX, GPIO17 TX, 1 Mbps).
2. On the Mac, a ce-net app `servo.bus-wifi` finds the ESP32 and answers `scan`, `read`,
   `move` on the mesh; `move` is gated by ce-cap.
3. Wiring for the bench (Leif does this, the voice tutor walks him through it): ESP32 GPIO17
   through 1 kOhm to the servo DATA line, GPIO16 straight to DATA, ESP32 GND to servo GND and
   supply GND, servo VDD from the 7.4 V supply only.
