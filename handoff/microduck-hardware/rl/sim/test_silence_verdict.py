#!/usr/bin/env python3
"""test_silence_verdict.py -- a quiet servo and a quiet bus are opposite faults.

The rule being tested, from UL.Silence.update():

    one servo quiet for DARK_SECONDS while others answer -> torque off, name the servo
      (nobody can read it, including the TEMP_MAX stop, which reads exactly those rows)
    every servo quiet at once                            -> kind=contact, hold the pose
      (that is the bus; the 504 case already decided this in 3ca34814)
    bus-wide quiet past QUIET_SECONDS                    -> still stops, because a stall is
      unsupervised time and is bounded, not forgiven

Why it matters, measured on hardware 2026-10-05 03:42 (209 ticks, aliveleif3): seven servos
answered 97-99% each, none ever went dark, and the run died at t=4.18 s anyway because the old
counter bumped on any tick with any hole in it. All seven went quiet together at t=4.10 -- a
48.4 s bus stall the daemon logged and recovered from -- and the loop reported "3 missed replies
in a row" and dropped the robot on camera.

    python3 sim/test_silence_verdict.py          # expect every check green, exit 0
    python3 sim/test_silence_verdict.py --bite   # the old per-tick rule; every guard must go red

Signed: foreman/microduck-assembly.34.9.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unoq_leg_real as UL  # noqa: E402

IDS = [11, 14, 21, 22, 23, 24, 120]
DT = 0.02

# CONTROLS must survive the bite: they describe behaviour the old rule had too, and if one of them
# goes red the bite broke something it was not aiming at.
CONTROLS = {"a bus answering everything is never a fault",
            "a servo that answers again clears its own count"}

# SHARED: behaviour BOTH rules have. They are worth keeping and they cannot go red under the bite,
# so counting them as guards would claim a mutation score this file has not earned. The first bite
# run listed five survivors; three were these, and the other two were weak checks that passed for
# the wrong reason and have been rewritten rather than reclassified.
SHARED = {"a servo quiet for a full second stops the run",      # old rule stops too, for a wrong reason
          "the run carries on when the bus returns",            # one good tick resets either counter
          "a bus that never comes back stops the run",          # both bound it; only the KIND differs
          # The scattered holes alone do NOT kill the old rule -- measured here, and worth knowing,
          # because it means the 97-99% answer rate was never the thing that ended aliveleif3. The
          # stall was. The guard is the line after this one, which replays both halves.
          "the measured 98% part of the run is clean",
          # Both rules stop inside five seconds of a warm silence -- the old one because it stops
          # inside five seconds of ANY silence. What separates them is the kind and the reason,
          # and those are guards of their own, two lines below this one.
          "47 C before the silence cuts the wait to five seconds"}


def row(pos=1000):
    return {"pos": pos, "volt": 6.6, "temp": 38, "load": 0}


def tel(answering):
    return {i: (row() if i in answering else None) for i in IDS}


def bitten_update(self, t, temp_max=None):
    """The rule as it was before this change: one counter, bumped by ANY hole in ANY tick.

    temp_max is accepted and ignored, which is itself the point: the old rule had no notion that
    how hot things were could change how long it is safe to wait."""
    if len([i for i in self.ids if t.get(i)]) < len(self.ids):
        self.quiet += 1
    else:
        self.quiet = 0
    if self.quiet >= 3:
        return ("%d missed replies in a row" % self.quiet, None)
    return (None, None)


def main():
    bite = "--bite" in sys.argv
    if bite:
        UL.Silence.update = bitten_update

    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    def sil(dark_s=1.0, quiet_s=60.0):
        return UL.Silence(IDS, dt=DT, dark_s=dark_s, quiet_s=quiet_s)

    # --- the healthy bus ------------------------------------------------------------------------
    s = sil()
    why = kind = None
    for _ in range(500):
        why, kind = s.update(tel(IDS))
    ck("a bus answering everything is never a fault", why is None, "why=%s" % why)

    # --- THE MEASURED RUN, replayed whole ---------------------------------------------------------
    # aliveleif3's actual shape, both halves, because the first draft of this check replayed only
    # the scattered holes and the OLD rule survived it -- which meant the check did not reproduce
    # the failure it was written about. The run was 209 ticks of 97-99% answers (holes one tick
    # wide, never two of the same servo running together) and then, at t=4.10, every servo quiet at
    # once for the 48.4 s the daemon logged as one stall. The new rule must sail through all of it.
    s = sil()
    why = None
    for k in range(209):                                       # the healthy part, as measured
        drop = {IDS[k % len(IDS)]} if k % 7 == 0 else set()
        why, kind = s.update(tel([i for i in IDS if i not in drop]))
        if why:
            break
    ck("the measured 98% part of the run is clean", why is None, "died with %s" % why)
    for _ in range(int(48.4 / DT)):                            # the stall that actually killed it
        if why:
            break
        why, kind = s.update(tel([]))
    if not why:
        why, kind = s.update(tel(IDS))                         # and the bus comes back
    ck("the whole measured run, stall included, survives", why is None, "died with %s" % why)

    # --- one servo goes dark while the rest answer ------------------------------------------------
    s = sil(dark_s=1.0)                       # 50 ticks at 20 ms
    alive = [i for i in IDS if i != 23]
    for k in range(49):
        why, kind = s.update(tel(alive))
    ck("a servo quiet for under a second does not stop the run", why is None, "why=%s" % why)
    why, kind = s.update(tel(alive))
    ck("a servo quiet for a full second stops the run", why is not None, "why=%s" % why)
    ck("the dark servo is named", why is not None and "servo 23" in why, "why=%s" % why)
    ck("a dark servo lets go, it does not hold", kind == "dark", "kind=%s" % kind)

    # --- the bus goes quiet: the opposite verdict -------------------------------------------------
    s = sil(quiet_s=60.0)
    for _ in range(49):                       # the same 49 ticks that were safe above
        why, kind = s.update(tel([]))
    ck("a short bus-wide quiet is not a fault at all", why is None, "why=%s" % why)
    for _ in range(100):                      # 2 s, well past DARK_SECONDS
        why, kind = s.update(tel([]))
    ck("two seconds of bus-wide quiet still blames no servo", why is None, "why=%s" % why)

    # the real stall from the hardware run: 48.4 s of nothing, then the bus comes back
    s = sil(quiet_s=60.0)
    for _ in range(int(48.4 / DT)):
        why, kind = s.update(tel([]))
    ck("the measured 48.4 s stall is survived", why is None, "why=%s" % why)
    why, kind = s.update(tel(IDS))
    ck("the run carries on when the bus returns", why is None and s.quiet == 0,
       "why=%s quiet=%s" % (why, s.quiet))

    # --- but it is BOUNDED: a bus that never comes back is still a stop ----------------------------
    s = sil(quiet_s=60.0)
    why = None
    for _ in range(int(60.0 / DT)):
        why, kind = s.update(tel([]))
    ck("a bus that never comes back stops the run", why is not None, "why=%s" % why)
    ck("a bus stop holds the pose, it does not drop him", kind == "contact", "kind=%s" % kind)
    # Not "it does not say servo" -- the old message does not say servo either, so that version
    # passed for the wrong reason. It must positively say the bus went quiet.
    ck("a bus stop says the BUS went quiet",
       why is not None and "the whole bus went quiet" in why, "why=%s" % why)

    # --- the quiet budget shrinks when something was already warm ----------------------------------
    # .34.5's objection: a silent servo is the one most likely to be STALLED, and a stalled servo is
    # a resistive heater. Neither of us has measured the rise rate, so the budget keys off the last
    # temperature actually read, at Leif's own 45 C resume threshold.
    s = sil(quiet_s=60.0)
    for _ in range(int(10.0 / DT)):
        why, kind = s.update(tel([]), temp_max=None)
    ck("a cool robot waits out a ten second stall", why is None, "why=%s" % why)

    s = sil(quiet_s=60.0)
    s.update(tel(IDS), temp_max=38)                        # cool when the lights were on
    why = None
    for _ in range(int(10.0 / DT)):
        why, kind = s.update(tel([]))
    ck("38 C before the silence still buys the full wait", why is None, "why=%s" % why)

    s = sil(quiet_s=60.0)
    s.update(tel(IDS), temp_max=47)                        # already warm
    why = None
    for _ in range(int(5.0 / DT)):
        why, kind = s.update(tel([]))
    ck("47 C before the silence cuts the wait to five seconds", why is not None, "why=%s" % why)
    ck("a warm bus stop still holds rather than drops", kind == "contact", "kind=%s" % kind)
    ck("the stop says what the last temperature was",
       why is not None and "47 C" in why, "why=%s" % why)

    s = sil(quiet_s=60.0)
    s.update(tel(IDS), temp_max=47)
    why = None
    for _ in range(int(4.0 / DT)):
        why, kind = s.update(tel([]))
    ck("four seconds is still inside the warm budget", why is None, "why=%s" % why)

    # --- the counters are per servo, not shared ----------------------------------------------------
    # Six servos each quiet for 40 ticks, in turn, must NOT add up to one dark servo.
    s = sil(dark_s=1.0)
    why = None
    for n, victim in enumerate(IDS[:6]):
        for _ in range(40):
            why, kind = s.update(tel([i for i in IDS if i != victim]))
            if why:
                break
        if why:
            break
    ck("six servos quiet in turn is not one servo quiet six times", why is None,
       "died on %s" % why)

    s = sil(dark_s=1.0)
    for _ in range(40):
        s.update(tel([i for i in IDS if i != 23]))
    for _ in range(40):
        why, kind = s.update(tel(IDS))
    ck("a servo that answers again clears its own count", why is None and s.dark[23] == 0,
       "dark23=%s why=%s" % (s.dark.get(23), why))

    # --- a dark servo is still caught after the bus recovers ----------------------------------------
    # The case that would be easy to lose: the bus stalls, comes back, and ONE servo stays dead.
    s = sil(dark_s=1.0)
    for _ in range(100):
        s.update(tel([]))
    why = None
    for _ in range(50):
        why, kind = s.update(tel([i for i in IDS if i != 14]))
    ck("a servo that dies during a stall is caught once the bus returns",
       why is not None and "servo 14" in why, "why=%s" % why)

    npass = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        print("%-4s %s%s" % ("ok" if ok else "FAIL", name, "" if ok else "   <- " + detail))
    print("\n%d/%d" % (npass, len(checks)))

    if bite:
        guards = [(n, ok) for n, ok, _ in checks if n not in CONTROLS and n not in SHARED]
        red = sum(1 for _, ok in guards if not ok)
        ctl_ok = sum(1 for n, ok, _ in checks if n in CONTROLS and ok)
        print("bite: %d of %d guards went red; %d of %d controls still pass; %d shared-behaviour "
              "check(s) not counted, because the old rule passes them too and claiming them would "
              "inflate this number" % (red, len(guards), ctl_ok, len(CONTROLS), len(SHARED)))
        if red != len(guards):
            print("A guard the OLD rule already satisfies is not testing this change. Still green: %s"
                  % [n for n, ok in guards if ok])
            return 1
        if ctl_ok != len(CONTROLS):
            print("A control went red under the bite, so it was never a control.")
            return 1
        return 0
    return 0 if npass == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
