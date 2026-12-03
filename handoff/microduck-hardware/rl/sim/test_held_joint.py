#!/usr/bin/env python3
"""test_held_joint.py -- a joint that cannot travel is held, not driven.

The rule, from LegMap.to_counts(): a calib entry carrying "hold": true gets its goal set to its
zero_count every tick and the policy's command for it is discarded.

Why it exists, measured 2026-10-05 05:1x on Huey: servo 121 has two hard mechanical stops at 1302
and 1391 -- 89 counts, 7.8 degrees -- with the load pinned at the torque limit at both ends, in two
different poses. Folding the limb clear of the floor did not open it up, so the block is at the
joint. A walking policy asks a hip yaw for far more than 8 degrees, and a servo driven past its stop
sits at its torque limit indefinitely, which is a heater, not a joint.

    python3 sim/test_held_joint.py          # expect every check green, exit 0
    python3 sim/test_held_joint.py --bite   # hold ignored; every guard must go red

Signed: foreman/microduck-assembly.34.9.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unoq_leg_real as UL  # noqa: E402

# CONTROLS describe behaviour that has nothing to do with hold. If one goes red under the bite, the
# bite broke something it was not aiming at.
CONTROLS = {"a driven joint still tracks the command",
            "a driven joint still respects its hand range"}

# SHARED: behaviour the OLD rule has too. Counting these as guards would claim a mutation score this
# file has not earned. The first bite run left four green; these three are genuinely shared and the
# fourth was a weak check that passed for the wrong reason and has been rewritten below.
SHARED = {# hand_range_counts is the pair of measured stops, and the clamp already keeps every goal
          # inside it. So "inside the stops" is what the clamp does, not what hold adds.
          "the held goal is inside the measured stops 1302..1391",
          # to_rad is not touched by hold at all, which is the point of checking it: holding is about
          # what we COMMAND. Both rules read the joint identically.
          "a held joint is still measured and reported to the policy",
          # The old rule drives everything, so of course it drives a joint whose hold is false.
          "hold false means driven, same as no hold at all"}

HELD_ID, DRIVEN_ID = 121, 13
HELD_ZERO, DRIVEN_ZERO = 1346, 640


def calib(hold=True):
    names = list(UL.JOINTS)
    j = {n: {"id": None, "sign": 1, "zero_count": None, "zero_pose": "INIT"} for n in names}
    j[names[0]] = {"id": HELD_ID, "sign": 1, "zero_count": HELD_ZERO, "zero_pose": "INIT",
                   "hold": hold, "hand_range_counts": [1302, 1391]}
    j[names[1]] = {"id": DRIVEN_ID, "sign": 1, "zero_count": DRIVEN_ZERO, "zero_pose": "INIT",
                   "hand_range_counts": [10, 1286]}
    return {"counts_per_rad": UL.COUNTS_PER_RAD, "joints": j}


def bitten_to_counts(self, q5):
    """to_counts as it was before hold existed: every mapped joint is driven."""
    out = {}
    for i, _, c in self.j:
        v = round(c["zero_count"] + c["sign"] * (q5[i] - self.q0(i, c)) * self.k)
        lo, hi = c.get("hand_range_counts") or (0, 4095)
        s0 = self.start.get(c["id"])
        if s0 is not None:
            lo, hi = min(lo, s0 + self.MARGIN), max(hi, s0 - self.MARGIN)
        out[c["id"]] = int(np.clip(v, lo + self.MARGIN, hi - self.MARGIN))
    return out


def main():
    bite = "--bite" in sys.argv
    if bite:
        UL.LegMap.to_counts = bitten_to_counts

    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    lm = UL.LegMap(calib())
    n = lm.n

    # A yaw command a walking policy would plausibly produce: 0.5 rad is 28.6 degrees, against a
    # joint with 7.8 degrees of travel.
    q = np.zeros(n)
    q[0], q[1] = 0.5, 0.3
    out = lm.to_counts(q)
    ck("a held joint is commanded to its zero, not to the policy's angle",
       out[HELD_ID] == HELD_ZERO, "got %s, zero is %d" % (out.get(HELD_ID), HELD_ZERO))
    ck("a driven joint still tracks the command",
       abs(out[DRIVEN_ID] - (DRIVEN_ZERO + 0.3 * UL.COUNTS_PER_RAD)) <= 1,
       "got %s" % out.get(DRIVEN_ID))

    # The sign of the command must not matter, and neither must its size.
    for v in (-2.0, -0.5, 0.0, 0.5, 2.0):
        q = np.zeros(n)
        q[0] = v
        got = lm.to_counts(q)[HELD_ID]
        if got != HELD_ZERO:
            break
    ck("no commanded angle moves a held joint, in either direction",
       got == HELD_ZERO, "command %s gave %s" % (v, got))

    # The held goal must sit INSIDE the measured stops, or holding is its own kind of stall.
    ck("the held goal is inside the measured stops 1302..1391",
       1302 < lm.to_counts(np.zeros(n))[HELD_ID] < 1391,
       "goal %s" % lm.to_counts(np.zeros(n))[HELD_ID])

    # The MARGIN clamp must not drag a held joint off its zero. The first version of this check used
    # the centre zero 1346, which the clamp window [1342, 1351] happens to contain, so it passed
    # under the old rule too and proved nothing. A zero deliberately near a stop is what separates
    # them: hold must put the goal exactly there, and the clamp would push it to 1342.
    tight = calib()
    tight["joints"][list(UL.JOINTS)[0]]["zero_count"] = 1310
    lmt = UL.LegMap(tight)
    ck("the margin clamp does not drag a held joint off a zero near its stop",
       lmt.to_counts(np.zeros(n))[HELD_ID] == 1310,
       "goal %s, wanted 1310" % lmt.to_counts(np.zeros(n))[HELD_ID])

    # A held joint is still READ: holding is about what we command, never about what we measure.
    tel = {HELD_ID: {"pos": HELD_ZERO + 20, "speed": 0}, DRIVEN_ID: {"pos": DRIVEN_ZERO, "speed": 0}}
    qr, _qd = lm.to_rad(tel)
    ck("a held joint is still measured and reported to the policy",
       not np.isnan(qr[0]) and abs(qr[0] - 20 / UL.COUNTS_PER_RAD) < 1e-6, "q=%s" % qr[0])

    # hold:false and a missing hold must both mean driven, or the flag is a trap.
    lm2 = UL.LegMap(calib(hold=False))
    q = np.zeros(n)
    q[0] = 0.02
    ck("hold false means driven, same as no hold at all",
       lm2.to_counts(q)[HELD_ID] != HELD_ZERO, "got %s" % lm2.to_counts(q)[HELD_ID])

    q = np.zeros(n)
    q[1] = 9.0                                   # far past the joint's range
    ck("a driven joint still respects its hand range",
       lm.to_counts(q)[DRIVEN_ID] <= 1286 - lm.MARGIN, "got %s" % lm.to_counts(q)[DRIVEN_ID])

    npass = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        print("%-4s %s%s" % ("ok" if ok else "FAIL", name, "" if ok else "   <- " + detail))
    print("\n%d/%d" % (npass, len(checks)))

    if bite:
        guards = [(n_, ok) for n_, ok, _ in checks if n_ not in CONTROLS and n_ not in SHARED]
        red = sum(1 for _, ok in guards if not ok)
        ctl = sum(1 for n_, ok, _ in checks if n_ in CONTROLS and ok)
        print("bite: %d of %d guards went red; %d of %d controls still pass; %d shared-behaviour "
              "check(s) not counted, because the old rule passes them too"
              % (red, len(guards), ctl, len(CONTROLS), len(SHARED)))
        if red != len(guards):
            print("Still green under the bite, so not testing this change: %s"
                  % [n_ for n_, ok in guards if ok])
            return 1
        if ctl != len(CONTROLS):
            print("A control went red under the bite, so it was never a control.")
            return 1
        return 0
    return 0 if npass == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
