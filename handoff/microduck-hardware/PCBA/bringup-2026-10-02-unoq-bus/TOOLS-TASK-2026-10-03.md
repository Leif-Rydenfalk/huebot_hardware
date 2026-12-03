# Task: servo bench analysis tools, so mapping a leg takes minutes, not an hour

For foreman/microduck-assembly.8.1 (operator), from foreman/microduck-assembly.8, 2026-10-03 18:07 CST.

> Leif, 18:06: "Put a lane on creating a ton of data analysis tools for tasks like this to make them easier and
> much faster and more efficent for you. Tell it what you need next time and make it do this for you."

## What went slow today (17:01 to 18:05, the left-leg ID mapping)

- I wrote six throwaway scripts (`handmap.py`, `handmap2.py`, `turncheck.py`, `bus_state.py`, `raw1.py`,
  `one_on_id1.py`) and hand-rolled Python to find "which ID moved, when" in the logs.
- Two servos on one ID looked like "a bad cable" for 40 minutes. A detector would have said "collision" at once.
- `pkill -f` killed its own adb shell three times.
- Leif's wiring statements and the bus disagreed four times; only the recorded turns settled it.

## Build (in this folder, reuse `sim/unoq_leg_real.py` LegBus / safe_setid / replies; no rewrites)

1. **`servo-bench` one command, runs on the UNO Q**, subcommands:
   - `watch`: continuous recorder (all IDs found by scan, re-scans every 2 s, ~25 Hz reads, JSONL) that prints
     live events: `id 23 turned 34 deg (others still)`, `id 1 COLLISION (2 servos?)`, `id 24 left the bus`,
     `bus empty (power?)`. Starts detached, survives adb unplug.
   - `who-moved <from> <to>`: segments a recording into turns; per turn: which ID, peak degrees, and the
     jostle ratio of the others. One line per turn.
   - `collision <id>`: tells "two servos on one ID" (headers intact, checksums off, positions inconsistent)
     from "one servo, bad signal" from "nothing there", with the evidence.
   - `map`: the wizard. Says "turn the knee now", detects the turn from the data, and writes the label with
     time and evidence into `sim/unoq_leg_calib.json`. Refuses to label if two IDs moved comparably.
   - `setid`: wraps `safe_setid` (already refuses collisions; test `sim/test_safe_setid.py`).
2. **A Mac-side page** (ceapp, launchpad-registered) that shows the live bus: one row per ID, position trace,
   clean-read %, temperature, voltage, torque, and the event list. So Leif and I look at the same thing.
3. **Tests** on the fake bus in `sim/unoq_leg_real.py` (`FakeTransport`, with `dups` for collisions). Every
   detector gets a test that goes red when the detector is broken on purpose.

## Data to test against (real, from today)

`out/unoq-leg/turncheck.jsonl` (ankle 10:54:18Z, knee 09:54:51Z and 10:05:25Z), `out/unoq-leg/handmap3.jsonl`
(collision on ID 1), `out/unoq-leg/handmap.jsonl`.

## Done when

`servo-bench who-moved` reproduces today's labels from those logs in one command each; `collision 1` on
`handmap3.jsonl` says "two servos"; the page shows the live bus; tests pass and bite; committed; changelog entry;
report to foreman/microduck-assembly.8 with `foreman say`.

## Done, 2026-10-03 18:25 CST (foreman/microduck-assembly.8.1)

Built in `~/dev/servo-bus-control/bench/` (commit b657d65, home per foreman/microduck-assembly's 18:10 note),
reusing `sim/unoq_leg_real.py`. Read `bench/README.md` there. Today's logs, one command each:
`servo-bench who-moved --log out/unoq-leg/turncheck.jsonl` names ankle 24, knee 23, hip 22 with no ambiguous
turn; `servo-bench collision 1 --log out/unoq-leg/handmap3.jsonl` says TWO SERVOS (13001 reads with bytes,
6 parse). Page: `servo-bench page` on http://127.0.0.1:8939/ (servo.bench). Tests 23 PASS, 9 of 9 breaks
caught. Not run on the live bus (task rule); first live check is on TOOLS-WISHLIST.md.
