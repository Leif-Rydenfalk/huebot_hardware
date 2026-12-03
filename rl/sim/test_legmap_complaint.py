#!/usr/bin/env python3
"""A joint LegMap drops must be named, not silently absent.

Right_knee (servo 13) had an id and no zero_count, so LegMap dropped it into a shorter dict with
no name, no count and no event. It received nothing and hung limp through every run this robot has
ever done, while the get-up policy commanded both knees and every log showed a policy that was
"working". 9 of 14 joints were driven and nothing anywhere said 9.

    python3 sim/test_legmap_complaint.py        # exit 0 PASS, 1 FAIL
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load():
    spec = importlib.util.spec_from_file_location("ulr", os.path.join(HERE, "unoq_leg_real.py"))
    m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
    except SystemExit:
        pass
    return m


def main():
    m = load()
    fails = []

    # 1. A complete map complains about nothing. A complaint that is always on is noise.
    cal = m.fake_calib()
    lm = m.LegMap(cal)
    if lm.dropped or lm.complaint():
        fails.append("a complete map must say nothing, got %r" % lm.complaint())

    # 2. A joint with an id and no zero_count is dropped AND named, with the field that was missing.
    name = list(cal["joints"])[0]
    cal2 = m.fake_calib()
    cal2["joints"][name]["zero_count"] = None
    lm2 = m.LegMap(cal2)
    if not any(n == name for n, _ in lm2.dropped):
        fails.append("%s was dropped without being named: %r" % (name, lm2.dropped))
    c = lm2.complaint()
    for must in (name, "zero_count", "go nowhere"):
        if must not in c:
            fails.append("the complaint must contain %r: %r" % (must, c))
    if str(len(lm2.j)) not in c or str(lm2.n) not in c:
        fails.append("the complaint must say how many of how many are driven: %r" % c)

    # 3. A missing id is a DIFFERENT reason and must read differently.
    cal3 = m.fake_calib()
    cal3["joints"][name]["id"] = None
    lm3 = m.LegMap(cal3)
    if "id" not in lm3.complaint():
        fails.append("a missing id must be named as such: %r" % lm3.complaint())

    # 4. A joint absent from the calibration entirely is its own third reason.
    cal4 = m.fake_calib()
    del cal4["joints"][name]
    lm4 = m.LegMap(cal4)
    if not any(n == name and "not in the calibration" in w for n, w in lm4.dropped):
        fails.append("a joint missing from the calibration must say so: %r" % lm4.dropped)

    for f in fails:
        print("FAIL:", f)
    print("PASS: a dropped joint is named with the field it is missing" if not fails
          else "%d FAILURE(S)" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
