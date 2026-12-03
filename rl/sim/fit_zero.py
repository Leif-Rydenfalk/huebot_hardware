#!/usr/bin/env python3
"""Does each joint's POLICY range fit inside the travel the joint actually has, and where must its
zero sit for that to be true?

The policy does not ask for arbitrary angles. Every joint has an MJCF range -- left_hip_roll is
[-22, +22] degrees, left_hip_yaw is [-25, +30] -- and the net was trained inside it. A zero_count
decides where that window lands in servo counts. Put the zero in the wrong place and the window
hangs off the end of the joint's travel, the command is silently truncated, and the robot is asked
to balance with a joint that cannot reach.

Measured 2026-10-05: left_hip_roll's zero sat at 1392 (the count read while Huey was held in a stand
pose by hand). Its MJCF window lands at 1198..1699 counts. Its measured hard stops are 919 and 1528.
205 counts of the window -- 18 degrees of lateral balance -- were off the end of the joint.

This reads the measured stops and the MJCF ranges and answers three things per joint:

  FITS            the window is inside the travel with the zero it has         -> nothing to do
  NEEDS A ZERO    the window fits, but not where the zero currently puts it    -> the zero printed
  CANNOT FIT      the travel is smaller than the window, at any zero           -> say so, never pretend

It never writes the calib on its own. It prints the arithmetic; writing is `--write`, which refuses
any joint it could not measure and marks what it writes ASSUMED-FIT with the numbers that produced
it, because a zero derived from a range is NOT a zero somebody measured on the joint.

    sim/fit_zero.py                     # the table
    sim/fit_zero.py --write left_hip_roll,left_hip_yaw
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

CALIB = os.path.join(HERE, "unoq_leg_calib.json")
MJCF = os.path.join(ROOT, "reference", "pollen-microduck-rl", "robot_walk.xml")
MARGIN = 40          # LegMap.MARGIN: counts kept off each measured stop. Imported below if possible.

# The HOME pose the obs is measured from, joint order as JOINT_NAMES. A joint whose zero_pose is
# STAND has its zero_count AT this angle, not at 0 rad, and getting that backwards moves the whole
# window by the home angle -- 5 degrees on a hip roll.
HOME = [0.0, -0.087, -0.458, -0.005, 0.453, 0.349, 0.349, 0.0, 0.0, 0.0, 0.087, 0.458, 0.005, -0.453]


def mjcf_ranges(path=MJCF):
    out = {}
    s = open(path).read()
    for m in re.finditer(r"<joint\b[^>]*>", s):
        t = m.group(0)
        n = re.search(r'name="([^"]+)"', t)
        r = re.search(r'range="([-\d.eE]+)\s+([-\d.eE]+)"', t)
        if n and r:
            out[n.group(1)] = (float(r.group(1)), float(r.group(2)))
    return out


def stops_for(name, j):
    """The joint's real travel in counts, and where that number came from.

    hand_range_counts is whatever was last written there, and its range_source says whether that was
    a MEASURED mechanical stop or an EEPROM register somebody saved. Both are usable; which one it
    is changes how much of MARGIN has already been spent, so it is carried through and printed.
    """
    r = j.get("hand_range_counts")
    if not r:
        return None, "no hand_range_counts: this joint's travel was never measured"
    return (float(r[0]), float(r[1])), (j.get("range_source") or "range_source not recorded")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calib", default=CALIB)
    ap.add_argument("--mjcf", default=MJCF)
    ap.add_argument("--margin", type=int, default=None)
    ap.add_argument("--write", default="", help="comma-separated joint names to write a fitted zero for")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--force-over-measured", action="store_true",
                    help="overwrite a zero that was measured on the joint. Say why in the commit.")
    a = ap.parse_args()

    margin = a.margin
    if margin is None:
        try:
            import unoq_leg_real as UL
            margin = UL.LegMap.MARGIN
        except Exception:                       # noqa: BLE001 - numpy/onnx may be absent off the board
            margin = MARGIN

    calib = json.load(open(a.calib))
    k = calib["counts_per_rad"]
    rng = mjcf_ranges(a.mjcf)
    names = list(calib["joints"])
    rows = []

    for idx, (n, j) in enumerate(calib["joints"].items()):
        if j["id"] is None or j["zero_count"] is None:
            continue
        if n not in rng:
            rows.append({"joint": n, "id": j["id"], "verdict": "CANNOT DETERMINE",
                         "why": "no joint called %r in %s" % (n, os.path.basename(a.mjcf))})
            continue
        stops, src = stops_for(n, j)
        lo_rad, hi_rad = rng[n]
        sign = j["sign"]
        home = HOME[idx] if j.get("zero_pose") == "STAND" else 0.0
        # The count at 0 rad, given that zero_count is the count at `home`.
        at0 = j["zero_count"] + sign * (0.0 - home) * k
        # Where the policy window lands, in counts, with the zero it has now.
        a_c = at0 + sign * lo_rad * k
        b_c = at0 + sign * hi_rad * k
        w_lo, w_hi = min(a_c, b_c), max(a_c, b_c)
        need = w_hi - w_lo
        row = {"joint": n, "id": j["id"], "sign": sign, "zero_pose": j.get("zero_pose"),
               "zero_count": j["zero_count"], "home_deg": round(math.degrees(home), 1),
               "policy_deg": [round(math.degrees(lo_rad), 1), round(math.degrees(hi_rad), 1)],
               "window_counts": [round(w_lo), round(w_hi)], "needs_counts": round(need),
               "stops": None if not stops else [round(stops[0]), round(stops[1])],
               "range_source": src}
        if not stops:
            row.update(verdict="CANNOT DETERMINE", why=src)
            rows.append(row)
            continue
        u_lo, u_hi = stops[0] + margin, stops[1] - margin
        have = u_hi - u_lo
        row["usable_counts"] = [round(u_lo), round(u_hi)]
        row["have_counts"] = round(have)
        row["margin"] = margin
        if have < need:
            short = need - have
            row.update(verdict="CANNOT FIT",
                       why=("the joint has %.0f counts (%.1f deg) of usable travel and the policy "
                            "window is %.0f counts (%.1f deg): short by %.0f counts (%.1f deg) at "
                            "ANY zero" % (have, have / k * 180 / math.pi, need,
                                          need / k * 180 / math.pi, short, short / k * 180 / math.pi)))
            # Still say where the least-bad zero is, split in the window's own proportions, so the
            # clipping is shared between the two ends instead of landing entirely on one.
            frac = (0.0 - lo_rad) / (hi_rad - lo_rad)             # where 0 rad sits inside the window
            best0 = u_lo + have * (frac if sign > 0 else 1.0 - frac)
            row["least_bad_zero_count"] = round(best0 + sign * home * k)
            row["least_bad_reach_deg"] = [round(math.degrees((u_lo - best0) / k / sign if sign < 0 else (u_lo - best0) / k), 1),
                                          round(math.degrees((u_hi - best0) / k / sign if sign < 0 else (u_hi - best0) / k), 1)]
        elif w_lo >= u_lo and w_hi <= u_hi:
            # "Fits" inside WHAT? A range read back off EEPROM registers 9/11 is a value somebody
            # saved, not a stop anybody found, and this file has measured one of them (servo 21's)
            # to be 34 counts NARROWER than where the servo demonstrably went. A window that fits
            # inside an unmeasured band has not been shown to fit inside the joint.
            if "EEPROM" in src and "MEASURED" not in src and "DERIVED" not in src:
                row.update(verdict="FITS (UNMEASURED)",
                           why=("the window sits inside %d..%d, but that band was read off EEPROM "
                                "regs 9/11 and no stop was ever measured on this joint, so this is "
                                "not evidence that the window fits the JOINT" % (round(u_lo), round(u_hi))))
            else:
                row.update(verdict="FITS", why="the window sits inside the measured travel as it is")
        else:
            # Centre the window in the travel, keeping 0 rad at the same proportion of the window.
            slack = have - need
            new_lo = u_lo + slack / 2.0
            new_at0 = new_lo + (abs(0.0 - lo_rad) * k if sign > 0 else abs(hi_rad - 0.0) * k)
            row.update(verdict="NEEDS A ZERO",
                       why=("the window fits (%.0f counts of travel for %.0f needed) but the current "
                            "zero puts it at %d..%d, outside the usable %d..%d"
                            % (have, need, round(w_lo), round(w_hi), round(u_lo), round(u_hi))),
                       new_zero_count=round(new_at0 + sign * home * k),
                       moves_by_counts=round(new_at0 + sign * home * k - j["zero_count"]),
                       moves_by_deg=round((new_at0 + sign * home * k - j["zero_count"]) / k * 180 / math.pi, 1),
                       new_window_counts=[round(new_lo), round(new_lo + need)])
        rows.append(row)

    if a.json:
        print(json.dumps({"margin": margin, "counts_per_rad": k, "joints": rows}, indent=1))
    else:
        print("%-16s %4s %-14s %-9s %-13s %-13s %s"
              % ("joint", "id", "verdict", "zero", "window", "usable", "note"))
        for r in rows:
            print("%-16s %4s %-14s %-9s %-13s %-13s %s"
                  % (r["joint"], r["id"], r["verdict"], r.get("zero_count"),
                     "%s..%s" % tuple(r["window_counts"]) if r.get("window_counts") else "-",
                     "%s..%s" % tuple(r["usable_counts"]) if r.get("usable_counts") else "-",
                     r.get("why", "")[:90]))
        for r in rows:
            if r["verdict"] == "NEEDS A ZERO":
                print("\n%s (id %s): zero %s -> %s, a move of %s counts (%s deg). New window %s..%s "
                      "inside usable %s..%s."
                      % (r["joint"], r["id"], r["zero_count"], r["new_zero_count"],
                         r["moves_by_counts"], r["moves_by_deg"],
                         r["new_window_counts"][0], r["new_window_counts"][1],
                         r["usable_counts"][0], r["usable_counts"][1]))
            if r["verdict"] == "CANNOT FIT":
                print("\n%s (id %s): CANNOT FIT. %s\n  least-bad zero %s reaches %s deg against a "
                      "policy window of %s deg -- the rest WILL clip and the run report will say so."
                      % (r["joint"], r["id"], r["why"], r["least_bad_zero_count"],
                         r["least_bad_reach_deg"], r["policy_deg"]))

    want = [s.strip() for s in a.write.split(",") if s.strip()]
    if want:
        by = {r["joint"]: r for r in rows}
        bad = [w for w in want if w not in by]
        if bad:
            raise SystemExit("no such joint in the calib: %s" % ", ".join(bad))
        wrote = []
        for w in want:
            r = by[w]
            # A zero SOMEBODY MEASURED ON THE JOINT outranks a zero derived from a range, always.
            # Without this guard the tool happily proposed moving left_hip_pitch by 78 degrees and
            # left_ankle by 66, over zeros the operator set by hand on 2026-10-03 with the joints in the zero
            # pose and a spread of 0 counts across 40 reads. Centring is a convenience; those were a
            # measurement. The rule: refit only a zero that is itself unmeasured, inherited from a
            # hand-held pose, or refuted by the joint's own travel.
            src = (calib["joints"][w].get("zero_source") or "")
            measured = ("torque off" in src or "median of" in src) and "ASSUMED" not in src
            if measured and not a.force_over_measured:
                print("REFUSING %s: its zero was MEASURED on the joint (%s...). A fitted zero does "
                      "not overrule a measured one; pass --force-over-measured with a reason if the "
                      "measurement itself is in doubt." % (w, src[:70]))
                continue
            if r["verdict"] == "FITS":
                print("skipping %s: it already fits, and a zero nobody needed is a zero nobody checked" % w)
                continue
            if r["verdict"] == "CANNOT DETERMINE":
                print("REFUSING %s: %s" % (w, r["why"]))
                continue
            new = r.get("new_zero_count", r.get("least_bad_zero_count"))
            j = calib["joints"][w]
            old = j["zero_count"]
            j["zero_count"] = int(new)
            j["zero_source"] = (
                "ASSUMED-FIT %s, NOT measured on this joint. Chosen so the MJCF policy window %s deg "
                "lands inside the joint's own measured travel %s..%s counts with a %d-count margin. "
                "Previous zero %s came from %r and put the window at %s..%s, which is outside that "
                "travel. Verdict %s; arithmetic from sim/fit_zero.py."
                % (__import__("time").strftime("%Y-%m-%d %H:%M"), r["policy_deg"],
                   r["stops"][0], r["stops"][1], r["margin"], old,
                   (calib["joints"][w].get("zero_source") or "")[:60],
                   r["window_counts"][0], r["window_counts"][1], r["verdict"]))
            wrote.append((w, old, int(new), r["verdict"]))
        if wrote:
            bak = a.calib + ".bak." + __import__("time").strftime("%Y%m%d-%H%M%S")
            json.dump(json.load(open(a.calib)), open(bak, "w"), indent=1)
            json.dump(calib, open(a.calib, "w"), indent=1)
            print("\nwrote %s (backup %s)" % (a.calib, os.path.basename(bak)))
            for w, old, new, v in wrote:
                print("  %-16s %s -> %s   [%s]" % (w, old, new, v))
    return 0


if __name__ == "__main__":
    sys.exit(main())
