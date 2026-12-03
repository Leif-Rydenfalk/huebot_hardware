# Simulator panel for servo-bus-control (:8938): spec

foreman/microduck-assembly.33.1, 2026-10-04, goal 279/283. For foreman/microduck-assembly.31, which owns
`~/dev/servo-bus-control`. This file is the spec only; nothing in servo-bus-control was edited.

## 1. What the panel is for

Put Huey's simulated pose next to Huey's real servo pose, joint by joint, so a person can see where the
real robot differs from the simulation that trained its walking policy. The panel reads and compares. It
never sends a goal derived from the simulation (section 5).

## 2. Where the data comes from

| side | source | rate | notes |
|---|---|---|---|
| live | the daemon's own roster (`/ws/bus`, rows with `id`, `pos`, `deg`, `goal`, `torque`, `stale`, `verdict`) | 50 Hz | already on the page |
| sim | `huey-sim` pose server on the Mac, `http://127.0.0.1:8942/api/sim/pose` (`sim/huey_sim_server.py` in ce-workshop `ce-designs/microduck`) | 50 Hz replay | MuJoCo cannot run on the UNO Q; the browser reaches both because both are on the Mac's loopback (8938 is the adb forward) |
| calibration | `sim/unoq_leg_calib.json` (counts_per_rad 651.9, per joint `id`, `sign`, `zero_count`, `zero_pose`) | on load | today only IDs 22, 23, 24 have a measured zero |

Sim server endpoints (all GET, JSON, CORS `*`; measured live 2026-10-04 on :8942):

| path | returns |
|---|---|
| `/api/sim/health` | `{"ok":true,"app":"huey-sim","frames":501,"hz":50.0,"traj":...}` |
| `/api/sim/pose` | the current replay frame: `t`, `frame`, `frames`, `joints[]` (`joint`, `id`, `rad`, `deg`, `ctrl_deg`), `trunk` (`z_m`, `roll_deg`, `pitch_deg`) |
| `/api/sim/pose?frame=N` | one fixed frame; `400` outside 0..frames-1 |
| `/api/sim/summary` | the run's summary JSON (walked m, speed, tilt, fell) |
| `/api/sim/map` | policy joint name -> bus ID |
| any other path | `404` (negative control, measured) |

Start: `/Applications/FreeCAD.app/Contents/Resources/bin/python sim/huey_sim_server.py --port 8942`.

## 3. Joint table (one row per joint)

| bus ID | joint (registry) | sim joint | calibration today |
|---|---|---|---|
| 11 | Right hip roll | `right_hip_roll` | none |
| 13 | Right knee | `right_knee` | none |
| 14 | Right ankle | `right_ankle` | none |
| 21 | Left hip roll | `left_hip_roll` | none |
| 22 | Left hip pitch | `left_hip_pitch` | zero 1259 counts at INIT, sign +1 ASSUMED |
| 23 | Left knee | `left_knee` | zero 1195 at INIT, sign +1 ASSUMED |
| 24 | Left ankle | `left_ankle` | zero 1229 at INIT, sign +1 ASSUMED |
| 30 | Neck pitch | `neck_pitch` | none |
| 31 | Head pitch | `head_pitch` | none |
| 32 | Head yaw | `head_yaw` | none |
| 33 | Head roll | `head_roll` | none |
| 34 | Mouth | (not in the policy) | live only; sim column says "not simulated" |

Also on the bus but outside this panel's list: 10 (right hip yaw), 112 (right hip pitch, temporary ID).
`left_hip_yaw` has no servo on the bus; its row shows the sim value and "no servo".

Columns per row:

1. ID, joint name, live verdict dot (the existing roster colour).
2. **Sim deg**: `joints[i].deg` from `/api/sim/pose`.
3. **Live deg (joint frame)**: `sign * (pos - zero_count) / 651.9` rad, plus 0 for `zero_pose: INIT` or
   `DEFAULT_POSE[joint]` for `STAND`, shown in degrees. Without a `zero_count` the cell reads
   "no zero recorded" and shows the raw `deg` greyed. Never a guessed zero.
4. **Diff deg** = live - sim. Green under 3 deg, amber 3-10, red over 10. Without calibration: CANNOT DETERMINE,
   grey, never green.
5. A 10 s sparkline with both traces (sim dashed, live solid), the same trace widget the roster already uses.
6. Stale handling: a live row with `stale: true` greys its live and diff cells and says how many seconds ago.

Header strip: sim frame `t` / total, trunk z and tilt from `trunk`, the summary line from `/api/sim/summary`
("walked 1.013 m in 10 s, max tilt 4.0 deg, fell: no"), and the sim server's health (red "sim server down"
when `/api/sim/health` fails; the live half keeps working).

## 4. Buttons

| button | does | endpoint |
|---|---|---|
| Play / Pause | pauses the panel's display on the current sim frame (client side) | none |
| Step frame -/+ | shows `?frame=N±1` | `GET /api/sim/pose?frame=N` |
| Scrub slider | picks any frame 0..frames-1 | same |
| Snapshot | saves both columns + diff for every row as JSON (download) | none |
| Reload calibration | re-reads the calibration file | `GET` of `unoq_leg_calib.json` through the daemon, or a new `GET /api/calib` on the daemon if .31 prefers |

## 5. What it must not do

- No button sends a sim pose to a servo ("mirror sim to robot"). Moving real servos from the simulation is a
  separate, gated feature with its own limits review; the daemon's clamp (`/api/limits`) would bound it, but
  that decision is not this panel's.
- No write to EEPROM, IDs or limits from this panel.
- It does not hide a missing calibration behind a number.

## 6. Done when (for .31)

1. `/?control` and `/` both show a Simulator tab; the tab lists the 12 rows above.
2. With the sim server stopped the tab says "sim server down" and the live roster still updates.
3. With `--fake` the diff column reads CANNOT DETERMINE for uncalibrated IDs and a number for 22/23/24.
4. A headless screenshot of the tab (cecad.vision `screenshot_url`, read back) in `evidence/`.
