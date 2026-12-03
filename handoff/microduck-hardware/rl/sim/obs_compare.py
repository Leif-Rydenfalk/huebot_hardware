#!/usr/bin/env python3
"""The 61 numbers the net sees on the robot, beside the 61 it sees in the sim, for the same pose.

The policy is a function of its observation and nothing else. It was trained on the simulator's
observation; it runs on the board's. Everything that has gone wrong with Huey this week lived in the
gap between those two vectors, and every one of them was invisible from inside a run:

  - the speed register read 0.05 rad/s while the joint swung at 6.2: a SCALE error of 99x to 142x
    (`sim/unoq_leg_real.py` derive_qd). The run log said the robot was standing still.
  - the projected gravity was fed in in the MPU-6050's own chip frame because the mounting rotation
    was never measured: a FRAME error (`docs/IMU-MOUNT-NEVER-MEASURED-2026-10-05.md`).
  - four joints were filled from the MuJoCo shadow rather than the robot, and the shadow obeys
    perfectly: a SOURCE error (`obs_from_body`).

Each one is a field that is wrong by a factor, a sign or a frame rather than by a little. This puts
them side by side, with units, and flags any field that is off by more than a stated tolerance, or
has the wrong sign, or is off by a consistent factor.

It is READ-ONLY on hardware: it reads a tick log that a run already wrote and never opens the bus.

    python3 sim/obs_compare.py --selftest                 # no MuJoCo, no board
    python3 sim/obs_compare.py --log out/huey-alive/supply01_ticks.jsonl --tick 500
    python3 sim/obs_compare.py --newest --md docs/OBS-VS-SIM-2026-10-05.md

MuJoCo is heavy on this Mac: ask `mac-room` before a run that loads it.

Three verdicts per field: AGREES, DIFFERS (with the factor, the sign or the offset named), or
NOT COMPARABLE (stated, with why, never scored as agreement).

Exit 0 every field agrees or is honestly not comparable, 1 at least one DIFFERS, 2 CANNOT DETERMINE.

Signed foreman/microduck-assembly.34.12.
"""
import argparse
import glob
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

OUT = os.path.join(ROOT, "out", "huey-alive")
CALIB = os.path.join(HERE, "unoq_leg_calib.json")

# obs slots, from sim/run_policy.py Runner.obs() and sim/unoq_leg_real.py OBS_*.
OBS_GYRO, OBS_GRAV, OBS_Q, OBS_QD = 0, 3, 6, 20
NJ = 14

# What "the same" means per field, and WHY that number. A tolerance with no reason behind it is a
# place for a real error to hide.
TOL = {
    # The joint block is the control: both sides are the SAME measured angle, one converted from
    # counts and one written into qpos. One count is 0.088 deg = 0.0015 rad, so anything past a few
    # counts is an index, a sign or a home-pose error, not rounding.
    "q": (0.005, "rad", "3 counts of encoder resolution; past this it is a mapping error"),
    # Velocity on the board is DIFFERENTIATED from two positions 20 ms apart, so one count of read
    # noise is already 0.077 rad/s. The sim's qvel is exact.
    "qd": (0.20, "rad/s", "one count of position noise over a 20 ms tick is 0.077 rad/s"),
    # A unit vector. 0.05 is about 3 degrees of attitude.
    "grav": (0.05, "unit", "0.05 of a unit vector is about 3 degrees of attitude"),
    "gyro": (0.05, "rad/s", "the measured gyro bias is 0.028 rad/s; this is just above it"),
}


def load_calib(path=CALIB):
    return json.load(open(path))


def board_obs(tick, calib, joint_names):
    """Rebuild the observation the BOARD handed the net on this tick, from what the run logged.

    Only from logged fields. Nothing here is recomputed from the sim, and a joint the log does not
    carry stays NaN rather than becoming a plausible zero.
    """
    k = calib["counts_per_rad"]
    q = np.full(NJ, np.nan)
    qd = np.full(NJ, np.nan)
    # A servo that did not answer logs null. That is NOT a position, and it must not become one:
    # it stays out of the dict so the joint ends as NaN rather than as count 0, which would read as
    # a joint standing at a wild angle. (Hit on the real log, 2026-10-05.)
    pos = {int(i): v for i, v in (tick.get("pos_counts") or {}).items() if v is not None}
    for i, name in enumerate(joint_names):
        c = (calib["joints"].get(name) or {})
        sid = c.get("id")
        if sid is None or sid not in pos or c.get("zero_count") is None:
            continue
        q0 = HOME[i] if c.get("zero_pose") == "STAND" else 0.0
        q[i] = q0 + c["sign"] * (pos[sid] - c["zero_count"]) / k
    for i, v in enumerate(tick.get("qd_meas") or []):
        if i < NJ and v is not None:
            qd[i] = float(v)
    return {
        "gyro": np.array(tick.get("gyro") or [np.nan] * 3, float),
        "grav": np.array(tick.get("grav") or [np.nan] * 3, float),
        "q": q,
        "qd": qd,
        "sources": {"real": tick.get("obs_real"), "cmd": tick.get("obs_cmd"),
                    "shadow": tick.get("obs_shadow")},
    }


# The home pose the obs block is an offset from, joint order as JOINT_NAMES. `common.DEFAULT_POSE`
# is the authority and main() replaces this list with it; the literal is the rounded copy that
# sim/fit_zero.py also carries, kept here so the selftest runs with no toolchain and so a drift
# between the two is caught (HOME_TOL) rather than quietly tolerated.
HOME = [0.0, -0.087, -0.458, -0.005, 0.453, 0.349, 0.349, 0.0, 0.0, 0.0, 0.087, 0.458, 0.005, -0.453]
HOME_TOL = 1e-3     # the literal above is quoted to 3 decimals; past this it is a different pose


def quat_from_gravity(g):
    """A body orientation whose projected gravity is g. Roll and pitch only: a gravity vector
    carries no heading, so the yaw of this quaternion is arbitrary and is reported as unknown."""
    g = np.asarray(g, float)
    n = np.linalg.norm(g)
    if not np.isfinite(n) or n < 1e-6:
        return None
    g = g / n
    down = np.array([0.0, 0.0, -1.0])
    # Rotation taking `down` (the body's gravity when level) to g, about their common perpendicular.
    v = np.cross(down, g)
    c = float(np.dot(down, g))
    s = float(np.linalg.norm(v))
    if s < 1e-9:
        return np.array([1.0, 0, 0, 0]) if c > 0 else np.array([0.0, 1.0, 0, 0])
    axis = v / s
    ang = math.atan2(s, c)
    # The body quaternion is the INVERSE of that rotation: projected gravity is world -Z expressed
    # in the body frame, so the body turns the other way.
    h = -ang / 2.0
    return np.array([math.cos(h), axis[0] * math.sin(h), axis[1] * math.sin(h), axis[2] * math.sin(h)])


def sim_obs(q, grav, robot="ours"):
    """What the SIMULATOR's observation is at this pose and this attitude. Needs MuJoCo.

    The joint block is set from the board's own measured angles, so if it comes back different the
    fault is in the index map or the home pose, which is exactly the thing worth knowing.
    """
    import mujoco                                                  # noqa: F401
    import common
    import run_policy
    model, _ = common.load_model(robot, os.path.join(ROOT, "out", "sim", "scene_%s.xml" % robot))
    data = mujoco.MjData(model)
    kid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "STAND")
    if kid >= 0:
        mujoco.mj_resetDataKeyframe(model, data, kid)
    r = run_policy.Runner(model, data)
    for i, adr in enumerate(r.qpos_idx):
        if i < len(q) and np.isfinite(q[i]):
            data.qpos[adr] = q[i]
    for adr in r.qvel_idx:
        data.qvel[adr] = 0.0
    quat = quat_from_gravity(grav)
    if quat is not None:
        data.qpos[r.root_qadr + 3:r.root_qadr + 7] = quat
    data.qvel[r.root_vadr:r.root_vadr + 6] = 0.0
    mujoco.mj_forward(model, data)
    return {
        "gyro": data.sensordata[r.gyro_adr:r.gyro_adr + 3].astype(float).copy(),
        "grav": np.asarray(r.projected_gravity(), float).copy(),
        "q": np.array([data.qpos[a] for a in r.qpos_idx], float),
        "qd": np.array([data.qvel[a] for a in r.qvel_idx], float),
        "heading": "UNKNOWN: set from a gravity vector, which carries no heading",
        "model": robot,
    }


def compare_field(name, a, b, tol, unit, why, note=None):
    """One row. AGREES / DIFFERS / NOT COMPARABLE, and when it differs, HOW."""
    a, b = np.atleast_1d(np.asarray(a, float)), np.atleast_1d(np.asarray(b, float))
    row = {"field": name, "unit": unit, "tol": tol, "tol_why": why,
           "board": [None if not np.isfinite(x) else round(float(x), 4) for x in a],
           "sim": [None if not np.isfinite(x) else round(float(x), 4) for x in b]}
    m = np.isfinite(a) & np.isfinite(b)
    if not m.any():
        row.update(verdict="NOT COMPARABLE",
                   why=note or "neither side carries a finite value for this field")
        return row
    d = np.abs(a[m] - b[m])
    row["max_abs_diff"] = round(float(d.max()), 4)
    row["n_compared"] = int(m.sum())
    if note:
        row.update(verdict="NOT COMPARABLE", why=note)
        return row
    bad = d > tol
    # A consistent factor is a different fault from a consistent offset, and only one of them is a
    # calibration. Report whichever the numbers support rather than only "they differ".
    hints = []
    nz = m & (np.abs(b) > 1e-6)
    if nz.any():
        ratio = a[nz] / b[nz]
        if np.all(ratio < 0):
            hints.append("WRONG SIGN on every compared element")
        r_abs = np.abs(ratio)
        if r_abs.size > 1 and float(r_abs.min()) > 1e-9 and float(r_abs.max() / r_abs.min()) < 1.15 \
                and not (0.9 < float(np.median(r_abs)) < 1.1):
            hints.append("a consistent SCALE of %.3gx (spread %.0f%%)"
                         % (float(np.median(ratio)), 100 * (float(r_abs.max() / r_abs.min()) - 1)))
        row["ratio_median"] = round(float(np.median(ratio)), 4)
    off = a[m] - b[m]
    if off.size > 1 and float(np.std(off)) < tol / 2 and abs(float(np.mean(off))) > tol:
        hints.append("a consistent OFFSET of %+.4g %s" % (float(np.mean(off)), unit))
    row["hints"] = hints
    row["verdict"] = "DIFFERS" if bad.any() else "AGREES"
    if bad.any():
        idx = [int(i) for i in np.flatnonzero(m)[np.flatnonzero(bad)]]
        row["why"] = ("%d of %d elements past %.4g %s (worst %.4g)%s"
                      % (int(bad.sum()), int(m.sum()), tol, unit, float(d.max()),
                         "; " + "; ".join(hints) if hints else ""))
        row["bad_indices"] = idx
    else:
        row["why"] = "every compared element within %.4g %s" % (tol, unit)
    return row


def compare(bo, so, joint_names):
    rows = []
    rows.append(compare_field(
        "gyro (obs[0:3])", bo["gyro"], so["gyro"], *TOL["gyro"],
        note="NOT THE SAME QUANTITY. The board's gyro is a live MPU-6050 reading in the CHIP frame "
             "(the mounting rotation has never been measured), and the sim's is a static pose with "
             "no motion in it, so it is zero by construction. Both numbers are printed because the "
             "board's magnitude against the measured bias of 0.028 rad/s is still worth reading."))
    rows.append(compare_field(
        "projected gravity (obs[3:6])", bo["grav"], so["grav"], *TOL["grav"],
        note="CIRCULAR BY CONSTRUCTION on this path: the sim's attitude was SET from the board's "
             "gravity vector, because nothing else measures Huey's attitude. The row proves the "
             "frame conversion round-trips and proves nothing about the mounting. The mounting "
             "rotation is still unmeasured (docs/IMU-MOUNT-NEVER-MEASURED-2026-10-05.md), which "
             "means both vectors are in the CHIP frame and the policy was trained on the BODY one."))
    for i, n in enumerate(joint_names[:NJ]):
        rows.append(compare_field("q[%d] %s" % (i, n), bo["q"][i], so["q"][i], *TOL["q"]))
    for i, n in enumerate(joint_names[:NJ]):
        rows.append(compare_field("qd[%d] %s" % (i, n), bo["qd"][i], so["qd"][i], *TOL["qd"],
                                  note="the sim pose is static, so its qvel is zero by construction; "
                                       "the board's is differentiated from two measured positions"))
    return rows


def trained_range_sweep(ticks, calib, joint_names, mjcf_ranges):
    """Across the WHOLE log: how often each joint sat outside the range the net was trained in.

    This is the one part of this file that is not circular. The sim's joint block was SET from the
    board's, so it agrees by construction; whether the board's angle is a pose the policy ever saw
    in training is a separate question, and the MJCF range is the only record of the answer. A net
    asked to balance from a pose outside its training range is extrapolating, and nothing in a run
    log has ever said so.
    """
    out = {}
    for i, name in enumerate(joint_names[:NJ]):
        r = mjcf_ranges.get(name)
        if r is None:
            out[name] = {"range_rad": None, "verdict": "CANNOT DETERMINE",
                         "why": "no joint named %r in the MJCF" % name}
            continue
        n = lo = hi = 0
        worst = 0.0
        for t in ticks:
            q = t.get("_q")
            if q is None or not np.isfinite(q[i]):
                continue
            n += 1
            if q[i] < r[0]:
                lo += 1
                worst = max(worst, r[0] - q[i])
            elif q[i] > r[1]:
                hi += 1
                worst = max(worst, q[i] - r[1])
        row = {"range_rad": [round(r[0], 4), round(r[1], 4)],
               "range_deg": [round(math.degrees(r[0]), 1), round(math.degrees(r[1]), 1)],
               "ticks_measured": n, "below": lo, "above": hi,
               "worst_outside_deg": round(math.degrees(worst), 2)}
        if n == 0:
            row.update(verdict="CANNOT DETERMINE", why="this joint was never read in this log")
        elif lo + hi == 0:
            row.update(verdict="INSIDE", why="every one of %d measured ticks is inside the "
                                             "trained range" % n)
        else:
            row.update(verdict="OUTSIDE",
                       why="%d of %d ticks (%.1f%%) sat outside the trained range, worst by "
                           "%.2f deg" % (lo + hi, n, 100.0 * (lo + hi) / n,
                                         math.degrees(worst)))
        out[name] = row
    return out


def newest_log(d=OUT):
    """The newest tick log that is a REAL run. A selftest fixture is not a run of the robot."""
    cands = [p for p in glob.glob(os.path.join(d, "*_ticks.jsonl"))
             if "selftest" not in os.path.basename(p) and "dbg" not in os.path.basename(p)]
    return max(cands, key=os.path.getmtime) if cands else None


def md(doc):
    L = []
    A = L.append
    A("# The board's observation beside the simulator's, for the same pose")
    A("")
    A("Generated by `sim/obs_compare.py` (foreman/microduck-assembly.34.12). Read-only on hardware:")
    A("it reads a tick log a run already wrote and never opens the bus.")
    A("")
    A("| | |")
    A("|---|---|")
    A("| log | `%s` |" % doc["log"])
    A("| tick | %s of %s, t = %s s, state %s |"
      % (doc["tick_index"], doc["ticks"], doc["t"], doc["state"]))
    A("| sim model | %s |" % doc["model"])
    A("| sim heading | %s |" % doc["heading"])
    A("| verdict | **%s** |" % doc["verdict"])
    A("")
    A("Counts: %d AGREES, %d DIFFERS, %d NOT COMPARABLE."
      % (doc["n_agree"], doc["n_differ"], doc["n_nc"]))
    A("")
    A("## Field by field")
    A("")
    A("| field | unit | board | sim | max diff | tol | verdict |")
    A("|---|---|---|---|---|---|---|")
    for r in doc["rows"]:
        bo = ", ".join("-" if v is None else "%g" % v for v in r["board"])
        si = ", ".join("-" if v is None else "%g" % v for v in r["sim"])
        A("| %s | %s | %s | %s | %s | %g | %s |"
          % (r["field"], r["unit"], bo, si,
             "-" if r.get("max_abs_diff") is None else "%g" % r["max_abs_diff"],
             r["tol"], r["verdict"]))
    A("")
    A("## What each verdict means here")
    A("")
    for r in doc["rows"]:
        if r["verdict"] == "AGREES":
            continue
        A("- **%s** (%s): %s" % (r["field"], r["verdict"], r["why"]))
    A("")
    A("## Was this pose one the net was trained on? (every tick in the log)")
    A("")
    A("The joint rows above agree by construction: the simulator's pose was SET from the board's.")
    A("This section is not circular. The MJCF range is the window the policy was trained inside, and")
    A("a joint outside it is a pose the net has never seen.")
    A("")
    A("| joint | trained range (deg) | ticks read | below | above | worst outside | verdict |")
    A("|---|---|---|---|---|---|---|")
    for n, r in (doc.get("trained_range") or {}).items():
        A("| %s | %s | %s | %s | %s | %s deg | %s |"
          % (n, r.get("range_deg"), r.get("ticks_measured"), r.get("below"), r.get("above"),
             r.get("worst_outside_deg"), r["verdict"]))
    A("")
    A("## Where this tick's joint block came from")
    A("")
    s = doc["sources"]
    A("- read off a servo: %s" % (s.get("real") or []))
    A("- filled from what was COMMANDED, because no servo answered: %s" % (s.get("cmd") or []))
    A("- left as the MuJoCo shadow's value: %s" % (s.get("shadow") or []))
    A("")
    A("A joint in the second list is one the net is told about by the thing that commanded it, and")
    A("a joint in the third is one the net is told about by a duck that does not exist.")
    A("")
    A("## Tolerances, and why each is what it is")
    A("")
    A("| field | tolerance | why |")
    A("|---|---|---|")
    for k, (t, u, w) in TOL.items():
        A("| %s | %g %s | %s |" % (k, t, u, w))
    A("")
    A("Signed foreman/microduck-assembly.34.12.")
    return "\n".join(L) + "\n"


# ---- selftest ----------------------------------------------------------------------------------
def selftest():
    fails = []

    total = [0]

    def ck(name, cond, why=""):
        total[0] += 1
        if cond:
            print("  PASS  %s" % name)
        else:
            fails.append(name)
            print("  FAIL  %s%s" % (name, (" -- " + why) if why else ""))

    t, u, w = TOL["q"]
    r = compare_field("q", [0.1, 0.2], [0.1, 0.2], t, u, w)
    ck("identical vectors AGREE", r["verdict"] == "AGREES", r["verdict"])

    r = compare_field("q", [0.1, 0.2], [0.1, 0.9], t, u, w)
    ck("one bad element is DIFFERS", r["verdict"] == "DIFFERS" and r["bad_indices"] == [1],
       str(r.get("bad_indices")))

    r = compare_field("qd", [4.99, 1.99, 5.68], [0.0506, 0.0153, 0.0522], *TOL["qd"])
    ck("the real 99x-142x speed-register error is caught", r["verdict"] == "DIFFERS")
    ck("and it is NOT called a consistent scale, because it is not one",
       not any("SCALE" in h for h in r["hints"]), str(r["hints"]))

    r = compare_field("qd", [2.0, 4.0, 6.0], [0.02, 0.04, 0.06], *TOL["qd"])
    ck("a genuine 100x scale IS named as one",
       any("SCALE of 100x" in h for h in r["hints"]), str(r["hints"]))

    r = compare_field("q", [-0.1, -0.2, -0.3], [0.1, 0.2, 0.3], t, u, w)
    ck("a flipped sign is named", any("WRONG SIGN" in h for h in r["hints"]), str(r["hints"]))

    r = compare_field("q", [0.11, 0.21, 0.31], [0.01, 0.11, 0.21], t, u, w)
    ck("a constant offset is named", any("OFFSET" in h for h in r["hints"]), str(r["hints"]))

    r = compare_field("x", [1.0], [1.0], t, u, w, note="not the same quantity")
    ck("a NOT COMPARABLE field is never scored as agreement", r["verdict"] == "NOT COMPARABLE")

    r = compare_field("x", [float("nan")], [1.0], t, u, w)
    ck("a NaN on one side is NOT COMPARABLE, not a zero", r["verdict"] == "NOT COMPARABLE")

    g = quat_from_gravity([0, 0, -1])
    ck("a level robot gives the identity quaternion", np.allclose(g, [1, 0, 0, 0], atol=1e-6), str(g))
    q = quat_from_gravity([-0.9759, -0.2115, 0.0536])
    ck("a lying-on-its-side gravity gives a unit quaternion",
       q is not None and abs(np.linalg.norm(q) - 1) < 1e-9, str(q))
    ck("an all-zero gravity has no attitude in it", quat_from_gravity([0, 0, 0]) is None)

    # The round trip: a quaternion built from a gravity vector must reproduce it.
    try:
        import common
        for vec in ([0, 0, -1], [-0.9759, -0.2115, 0.0536], [0.3, -0.5, -0.81]):
            v = np.array(vec, float)
            v /= np.linalg.norm(v)
            qq = quat_from_gravity(v)
            back = common.quat_rotate_inverse(np.array(qq, np.float32),
                                              np.array([0, 0, -1], np.float32))
            ok = np.allclose(back, v, atol=1e-5)
            if not ok:
                ck("gravity round-trips through the quaternion for %s" % vec, False,
                   "%s -> %s" % (v, back))
                break
        else:
            ck("gravity round-trips through the quaternion for three attitudes", True)
    except Exception as e:                                         # noqa: BLE001
        ck("gravity round-trip (needs common.quat_rotate_inverse)", False, repr(e))

    # board_obs on a synthetic tick: counts in, radians out, with the sign and zero applied.
    cal = {"counts_per_rad": 651.8986469044033,
           "joints": {"left_knee": {"id": 23, "sign": 1, "zero_count": 1195, "zero_pose": "INIT"},
                      "right_knee": {"id": 13, "sign": -1, "zero_count": 1248, "zero_pose": "INIT"}}}
    names = ["left_knee", "right_knee"] + ["x%d" % i for i in range(12)]
    tick = {"pos_counts": {"23": 1195 + 652, "13": 1248 + 652}, "qd_meas": [1.0, None],
            "gyro": [0, 0, 0], "grav": [0, 0, -1]}
    bo = board_obs(tick, cal, names)
    ck("a count above the zero is +1 rad with sign +1", abs(bo["q"][0] - 1.0) < 1e-3, str(bo["q"][0]))
    ck("the same count is -1 rad with sign -1", abs(bo["q"][1] + 1.0) < 1e-3, str(bo["q"][1]))
    ck("a joint with no logged velocity stays NaN, not 0", np.isnan(bo["qd"][1]))
    ck("a joint with no servo id stays NaN", np.isnan(bo["q"][5]))
    nullpos = dict(tick, pos_counts={"23": None, "13": 1248})
    ck("a null position stays NaN and never becomes count 0",
       np.isnan(board_obs(nullpos, cal, names)["q"][0]))

    # The whole document, on a stubbed sim, so md() is exercised without MuJoCo.
    so = {"gyro": np.zeros(3), "grav": np.array([0, 0, -1.0]),
          "q": bo["q"].copy(), "qd": np.zeros(NJ),
          "heading": "UNKNOWN", "model": "stub"}
    rows = compare(bo, so, names)
    tick["_q"] = bo["q"]
    tr = trained_range_sweep([tick], cal, names,
                             {"left_knee": (-1.5, 1.5), "right_knee": (-0.5, 0.5)})
    ck("a joint inside its trained range reads INSIDE", tr["left_knee"]["verdict"] == "INSIDE",
       str(tr["left_knee"]))
    ck("a joint outside it reads OUTSIDE with the degrees named",
       tr["right_knee"]["verdict"] == "OUTSIDE" and tr["right_knee"]["worst_outside_deg"] > 28,
       str(tr["right_knee"]))
    ck("a joint with no MJCF range is CANNOT DETERMINE, not INSIDE",
       tr["x3"]["verdict"] == "CANNOT DETERMINE", str(tr.get("x3")))
    doc = summarise(rows, bo, so, "stub.jsonl", 0, 1, 0.0, "TEST", trained=tr)
    text = md(doc)
    ck("the joint block agrees with itself when nothing is wrong",
       all(r["verdict"] == "AGREES" for r in rows if r["field"].startswith("q[") and
           r.get("n_compared")), [r["field"] for r in rows if r["verdict"] == "DIFFERS"])
    ck("the markdown states the circular-gravity caveat", "CIRCULAR BY CONSTRUCTION" in text)
    ck("the markdown says which section is NOT circular", "This section is not circular" in text)
    ck("the markdown states every tolerance's reason",
       all(w in text for _, _, w in TOL.values()))

    # NEGATIVE CONTROL: break one joint's sign in the calibration and the document must go red.
    cal2 = json.loads(json.dumps(cal))
    cal2["joints"]["left_knee"]["sign"] = -1
    bo2 = board_obs(tick, cal2, names)
    rows2 = compare(bo2, so, names)
    ck("NEGATIVE CONTROL: a flipped sign in the calib turns q[0] red",
       any(r["field"].startswith("q[0]") and r["verdict"] == "DIFFERS" for r in rows2))

    print("\n%d of %d checks pass" % (total[0] - len(fails), total[0]))
    return 1 if fails else 0


def summarise(rows, bo, so, log, idx, ticks, t, state, trained=None):
    n_a = sum(1 for r in rows if r["verdict"] == "AGREES")
    n_d = sum(1 for r in rows if r["verdict"] == "DIFFERS")
    n_n = sum(1 for r in rows if r["verdict"] == "NOT COMPARABLE")
    return {"log": log, "tick_index": idx, "ticks": ticks, "t": t, "state": state,
            "trained_range": trained,
            "model": so.get("model"), "heading": so.get("heading"),
            "rows": rows, "n_agree": n_a, "n_differ": n_d, "n_nc": n_n,
            "sources": bo.get("sources") or {},
            "verdict": "DIFFERS" if n_d else ("CANNOT DETERMINE" if n_a == 0 else "AGREES")}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", help="a *_ticks.jsonl written by sim/huey_alive_board.py")
    ap.add_argument("--newest", action="store_true", help="the newest real run in out/huey-alive")
    ap.add_argument("--tick", type=int, default=None, help="which tick; default the middle one")
    ap.add_argument("--robot", default="ours")
    ap.add_argument("--md", help="write the document here")
    ap.add_argument("--json", help="write the raw comparison here")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    log = a.log or (newest_log() if a.newest else None)
    if not log or not os.path.exists(log):
        print("CANNOT DETERMINE: no tick log (give --log, or --newest)")
        return 2
    rows_in = [json.loads(l) for l in open(log) if l.strip()]
    if not rows_in:
        print("CANNOT DETERMINE: %s is empty" % log)
        return 2
    idx = a.tick if a.tick is not None else len(rows_in) // 2
    if not 0 <= idx < len(rows_in):
        print("CANNOT DETERMINE: tick %d is not in 0..%d" % (idx, len(rows_in) - 1))
        return 2
    tick = rows_in[idx]

    try:
        import common
        names = list(common.JOINT_NAMES)
        authoritative = np.asarray(common.DEFAULT_POSE, float)
        if not np.allclose(np.asarray(HOME, float), authoritative, atol=HOME_TOL):
            print("CANNOT DETERMINE: this file's rounded HOME no longer matches "
                  "common.DEFAULT_POSE within %g rad" % HOME_TOL)
            return 2
        globals()["HOME"] = list(authoritative)   # the exact pose, now that common has loaded
    except Exception as e:                                         # noqa: BLE001
        print("CANNOT DETERMINE: common did not import (%r); the joint order is not known" % e)
        return 2

    calib = load_calib()
    bo = board_obs(tick, calib, names)
    try:
        so = sim_obs(bo["q"], bo["grav"], robot=a.robot)
    except Exception as e:                                         # noqa: BLE001
        print("CANNOT DETERMINE: the simulator did not load (%r). MuJoCo is heavy on this Mac: "
              "ask mac-room first." % e)
        return 2

    rows = compare(bo, so, names)
    for row in rows_in:
        row["_q"] = board_obs(row, calib, names)["q"]
    try:
        import fit_zero
        mjr = fit_zero.mjcf_ranges()
    except Exception as e:                                         # noqa: BLE001
        mjr = {}
        print("CANNOT DETERMINE the trained ranges: %r" % e)
    trained = trained_range_sweep(rows_in, calib, names, mjr)
    doc = summarise(rows, bo, so, os.path.relpath(log, ROOT), idx, len(rows_in),
                    tick.get("t"), tick.get("state"), trained=trained)
    text = md(doc)
    if a.md:
        open(a.md, "w").write(text)
        print("wrote %s" % a.md)
    else:
        print(text)
    if a.json:
        open(a.json, "w").write(json.dumps(doc, indent=1, default=float) + "\n")
    return 1 if doc["n_differ"] else 0


if __name__ == "__main__":
    sys.exit(main())
