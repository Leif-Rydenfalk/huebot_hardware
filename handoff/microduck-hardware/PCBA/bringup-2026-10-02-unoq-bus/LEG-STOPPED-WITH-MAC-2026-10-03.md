# The leg stopped when the Mac crashed (2026-10-03 19:28 CST)

foreman/microduck-assembly.8. Leif 19:36: "why did the leg stop when my cinpyer stopped? the leg should be independent."

## What happened (measured)
- Mac: kernel panic 19:30:21, `watchdog timeout: no checkins from watchdogd in 93 seconds`
  (`/Library/Logs/DiagnosticReports/panic-full-2026-10-03-193021.0002.panic`). At the panic, 151 Python
  processes held 15.6 GB resident on this 8 GB Mac; the largest was 4.5 GB (mac-keeper traced it to
  `head_cute.py`, a head CAD script, with 3.9 GB disk free).
- UNO Q: rebooted at 11:28 UTC (19:28 CST, `last -x`), same moment. Last loop line before it: `11:27:24 run 6: resting`.
  The board is powered from the Mac's USB, so it went down with the Mac.
- Nothing restarted the walk: `leg_forever.sh` had been started by hand over adb; no boot unit existed.
- After boot the MCU default app was the old `microduckling-servo`; after starting `microduck-bus-servo`
  the router logged `invalid packet` and the bus methods were missing (`method bus_begin not available`) until a second app restart.

## Fix (installed on the board 19:39-19:44 CST)
1. `microduck-leg.service`: systemd user unit (linger is on), enabled; starts `leg_forever.sh` 20 s after boot.
2. `leg_forever.sh`: keeps the 72 h deadline in `FOREVER_END` (ends 2026-10-06 10:56 UTC = 18:56 CST) and
   keeps `STOP_FOREVER` across boots; `FRESH=1` starts a new period. If the MCU bus methods are missing it
   restarts the app itself. A failed probe counts as `missing`, not as a temperature.
3. `arduino-app-cli properties set default user:microduck-bus-servo`: the right sketch is flashed at boot.

Evidence: service `active` + `enabled`; tick log 19:44 `t 29.98`, policy 1.2 ms, bus 18 ms, loop 24 ms; servo temps 34/36/32 C.

## Still open
- The board still takes power from the Mac's USB. A USB-C wall charger for the UNO Q removes the last link to the Mac.
