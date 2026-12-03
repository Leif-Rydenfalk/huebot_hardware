#!/usr/bin/env python3
"""Does a run say when the policy was overruled by an angle limit?

Until 2026-10-05 it did not. `LegMap.to_counts` ended in `np.clip(v, lo + MARGIN, hi - MARGIN)` and
threw the difference away, so two opposite situations wrote the same thing into every run log --
nothing:

    the net never commanded a big enough hip roll      -> the policy is too timid
    the hip roll command was cut off at the limit       -> the policy is being overruled

That matters because the limits on this robot are NOT symmetric. Read live off the servos that
night: servo 21 (left hip roll) carries EEPROM angle limits spanning 541 counts, 47.6 degrees, while
its mirror servo 11 spans 2073 counts, 182.2 degrees. With the left hip roll's zero at 1392 and a
ceiling of 1494, the lateral-balance joint had 5.4 degrees of positive travel, and no run log on
disk could have told anyone.

    python3 sim/test_clip_report.py          # all green
    python3 sim/test_clip_report.py --bite   # throw the clip away again; the guards must go red
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unoq_leg_real as UL        # noqa: E402


def calib_with(ranges):
    """A calib where every joint is mapped. `ranges` gives (zero_count, lo, hi) for the odd ones out."""
    UL.set_joints("all")
    c = UL.blank_calib()
    for k, n in enumerate(UL.JOINTS):
        zero, lo, hi = ranges.get(n, (2048, 0, 4095))
        c["joints"][n].update(id=100 + k, sign=1, zero_count=zero, zero_pose="INIT",
                              hand_range_counts=[lo, hi], id_source="TEST", zero_source="TEST")
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bite", action="store_true")
    a = ap.parse_args()

    guards, controls = [], []

    def ck(name, ok, detail="", kind="guard"):
        (guards if kind == "guard" else controls).append((name, bool(ok), detail))

    # left_hip_roll carries servo 21's own numbers, read off the robot 2026-10-05: zero_count 1392
    # with EEPROM angle limits 953..1494. Inside MARGIN that leaves 62 counts, 5.4 degrees, of
    # positive travel on the joint a balance policy leans with. Everything else is wide open.
    tight, Z, LO, HI = "left_hip_roll", 1392, 953, 1494
    lm = UL.LegMap(calib_with({tight: (Z, LO, HI)}))
    headroom_deg = (HI - lm.MARGIN - Z) / lm.k * 180.0 / np.pi
    i_tight = [i for i, n, _ in lm.j if n == tight][0]
    if a.bite:
        lm.to_counts = lambda q5, _lm=lm: {c["id"]: int(np.clip(
            round(c["zero_count"] + c["sign"] * (q5[i] - _lm.q0(i, c)) * _lm.k),
            (c.get("hand_range_counts") or (0, 4095))[0] + _lm.MARGIN,
            (c.get("hand_range_counts") or (0, 4095))[1] - _lm.MARGIN)) for i, _, c in _lm.j}

    # ---- 1. nothing asked for, nothing reported ------------------------------------------------
    q = np.zeros(lm.n)
    for i, _, c in lm.j:
        q[i] = lm.q0(i, c)
    lm.to_counts(q)
    ck("a pose inside every limit reports no clipping", lm.clip_report() == {},
       "reported %s" % lm.clip_report(), kind="control")

    # ---- 2. a command past the ceiling is COUNTED and NAMED -------------------------------------
    q2 = q.copy()
    q2[i_tight] += np.radians(30.0)          # 30 deg where about 5 are available
    sent = lm.to_counts(q2)
    rep = lm.clip_report()
    ck("a command past the limit is reported at all", bool(rep), "clip_report stayed empty")
    ck("the clipped joint is named", tight in rep, "named %s instead" % list(rep))
    ck("the goal that went out is inside the limit",
       sent[100 + UL.JOINTS.index(tight)] <= HI - lm.MARGIN,
       "sent %s past a ceiling of %d" % (sent.get(100 + UL.JOINTS.index(tight)), HI - lm.MARGIN))
    ck("how far it was overruled is reported in degrees, not counts",
       bool(rep) and abs(rep[tight]["worst_deg"] - (30.0 - headroom_deg)) < 0.2,
       "worst_deg %s, wanted %.1f" % (rep.get(tight, {}).get("worst_deg"), 30.0 - headroom_deg))
    ck("the measured headroom on the real left hip roll is under 6 degrees",
       headroom_deg < 6.0, "headroom_deg %.2f" % headroom_deg, kind="control")

    # ---- 3. the count is ticks, and the percentage is of ticks ASKED ----------------------------
    for _ in range(9):
        lm.to_counts(q2)
    rep = lm.clip_report()
    ck("every clipped tick is counted, not just the first",
       bool(rep) and rep[tight]["ticks_clipped"] == 10,
       "counted %s" % (rep.get(tight, {}).get("ticks_clipped")))
    ck("the percentage is out of the ticks that were asked for",
       bool(rep) and abs(rep[tight]["pct"] - 100.0 * 10 / 11) < 0.2,
       "pct %s over %d calls" % (rep.get(tight, {}).get("pct"), lm.n_to_counts))

    # ---- 4. a joint that was never overruled stays OUT of the report ----------------------------
    ck("a joint inside its limits is not listed",
       all(n == tight for n in lm.clip_report()), "listed %s" % list(lm.clip_report()))

    # ---- 5. the run report actually carries it --------------------------------------------------
    board = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "huey_alive_board.py")).read()
    ck("the run report carries the clip report", '"clipped": lm.clip_report()' in board,
       "a run can still end without saying it was overruled", kind="control")

    bad_g = [(n, d) for n, ok, d in guards if not ok]
    bad_c = [(n, d) for n, ok, d in controls if not ok]
    for n, ok, d in guards + controls:
        print("%-4s %s%s" % ("ok" if ok else "FAIL", n, "" if ok else "  -- " + d))
    print("\nguards %d/%d green, controls %d/%d green"
          % (len(guards) - len(bad_g), len(guards), len(controls) - len(bad_c), len(controls)))

    if a.bite:
        if bad_g and not bad_c:
            print("BITE OK: %d/%d guards went red with the silent clip put back." % (len(bad_g), len(guards)))
            return 0
        print("BITE FAILED: guards red %d/%d, controls red %d/%d." % (len(bad_g), len(guards),
                                                                      len(bad_c), len(controls)))
        return 1
    return 1 if (bad_g or bad_c) else 0


if __name__ == "__main__":
    sys.exit(main())
