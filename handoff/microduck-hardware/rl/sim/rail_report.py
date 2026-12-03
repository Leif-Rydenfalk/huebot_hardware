#!/usr/bin/env python3
"""Where is Huey's voltage going? Reads run tick files and says whether the SOURCE is weak or the
WIRING is eating it. No bus traffic, no robot: it reads files that already exist.

    python3 sim/rail_report.py out/huey-alive/cap850_ticks.jsonl
    python3 sim/rail_report.py --all                  # every run in out/huey-alive
    python3 sim/rail_report.py --selftest             # prove the verdicts before trusting one

WHY THIS EXISTS, AND THE MISTAKE IT IS BUILT AROUND. Twice on 2026-10-05 this tick data was read
as a WIRING drop: one servo at 4.7 V beside another at 6.1 V in the same tick looks exactly like
volts being lost in a lead. It is not. **The servos on this bus are read ONE AT A TIME**, so the
min and the max within a tick come from different INSTANTS, up to the width of the read window
apart. When the rail swings on a millisecond timescale, sampling it sequentially manufactures a
spread that has nothing to do with where a servo sits in the harness.

The test that settles it is in SWING below: ask whether the SAME servo is the low one every tick.
Measured on cap850, 896 ticks: the most frequent low servo held that place 26% of the time, and
servo 121 was the lowest in 17% of ticks and the HIGHEST in 18% of them. One servo cannot be both
starved and fat. Every servo individually spans about 4.4 to 6.2 V. There is one rail, and it is
swinging.

So this tool reports the swing, and REFUSES to name a spatial cause. Signed off that way after
foreman/microduck-assembly.34 caught the claim a second time.

THE THREE QUESTIONS, and what each answer means:

  SWING    volt_max - volt_min within one tick, read as the rail moving DURING the tick, because
           that is what sequential reads of one rail produce. Plus who was low and who was high:
           a servo that is often both is proof the spread is temporal.
  SHAPE    how long until the rail is under 5.5 V, and does it keep sinking afterwards. A cliff in
           tens of milliseconds down to a flat floor is what a bench supply does when it hits its
           current limit and crosses into constant current. A pack sags gradually instead.
  DEMAND   correlation between how far the command moved that tick and the rail. Near zero means
           the sag is not per-tick demand; the servos are drawing their cap whether or not the goal
           moved, which is what a stalled servo does, and what a supply pinned at CC looks like.

It refuses rather than guesses. A file with too few usable ticks is CANNOT DETERMINE and says how
many it found; a missing volt_max means SWING is not computed rather than assumed to be zero.

Exit 0 if every file was scored, 2 if any was CANNOT DETERMINE. Signed foreman/microduck-assembly.34.9.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "out", "huey-alive")

V_FLOOR = 5.5        # under this the loop is scaling the command hard
V_GOOD = 6.0         # UL.V_MIN: at or above this it stops scaling
MIN_TICKS = 20       # fewer than this and no median means anything


def med(v):
    s = sorted(v)
    return s[len(s) // 2] if s else None


def pct(v, p):
    s = sorted(v)
    return s[int(p * (len(s) - 1))] if s else None


def read_ticks(path):
    """Every tick that carries a usable rail reading. A non-positive voltage is a sensor that did
    not answer and is dropped and counted, never averaged in as a rail at 0 V."""
    ticks, dropped, bad_lines = [], 0, 0
    with open(path) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:                              # noqa: BLE001
                bad_lines += 1
                continue
            lo = r.get("volt_min")
            if lo is None:
                continue
            lo = float(lo)
            if lo <= 0:
                dropped += 1
                continue
            hi = r.get("volt_max")
            hi = float(hi) if hi not in (None, 0) else None
            per = r.get("volt")
            per = {k: float(v) for k, v in per.items() if v} if isinstance(per, dict) else {}
            ticks.append({"t": r.get("t"), "lo": lo, "hi": hi, "slow": r.get("slow"),
                          "state": r.get("state"), "goals": r.get("goal_counts") or {},
                          "per": per})
    return ticks, dropped, bad_lines


def analyse(path):
    name = os.path.basename(path)
    if not os.path.exists(path):
        return {"file": name, "verdict": "CANNOT DETERMINE", "why": "no such file"}
    ticks, dropped, bad = read_ticks(path)
    if len(ticks) < MIN_TICKS:
        return {"file": name, "verdict": "CANNOT DETERMINE",
                "why": "only %d usable ticks (%d non-positive readings dropped, %d unparsable "
                       "lines); a median over that says nothing" % (len(ticks), dropped, bad)}

    los = [x["lo"] for x in ticks]
    out = {"file": name, "ticks": len(ticks), "dropped_nonpositive": dropped,
           "volt_min_median": round(med(los), 2), "volt_min_worst": round(min(los), 2),
           "seconds": round(ticks[-1]["t"], 1) if ticks[-1]["t"] else None}

    # SWING -- how far the rail moves inside one tick, and whether any servo owns the bottom.
    both = [x for x in ticks if x["hi"] is not None]
    if not both:
        out["swing"] = {"verdict": "CANNOT DETERMINE",
                        "why": "this run recorded no volt_max, so the rail's movement within a "
                               "tick was not measured"}
    else:
        gaps = [x["hi"] - x["lo"] for x in both]
        per = [x for x in ticks if len(x["per"]) >= 4]
        d = {"median_v": round(med(gaps), 2), "p95_v": round(pct(gaps, 0.95), 2),
             "worst_v": round(max(gaps), 2),
             "volt_max_median": round(med([x["hi"] for x in both]), 2)}
        if not per:
            d["verdict"] = (
                "CANNOT DETERMINE whether this %.2f V median swing is the rail moving during the "
                "tick or one servo sitting lower than the others: this run has no per-servo volt "
                "column, and min and max come from servos read at DIFFERENT INSTANTS. Do not read "
                "it as a wiring drop." % med(gaps))
        else:
            lowc, highc, spans = {}, {}, {}
            for x in per:
                v = x["per"]
                lo_id = min(v, key=lambda k: v[k])
                hi_id = max(v, key=lambda k: v[k])
                lowc[lo_id] = lowc.get(lo_id, 0) + 1
                highc[hi_id] = highc.get(hi_id, 0) + 1
                for k, val in v.items():
                    a, b = spans.get(k, (val, val))
                    spans[k] = (min(a, val), max(b, val))
            n, nserv = len(per), len(spans)
            top_id, top_n = max(lowc.items(), key=lambda kv: kv[1])
            # A servo that is often the lowest AND often the highest cannot be the starved one.
            both_ends = sorted(((k, lowc.get(k, 0), highc.get(k, 0)) for k in spans),
                               key=lambda t: -min(t[1], t[2]))[0]
            widest = max(spans.items(), key=lambda kv: kv[1][1] - kv[1][0])
            d.update(per_servo_ticks=n, servos=nserv,
                     lowest_servo=top_id, lowest_share=round(top_n / n, 3),
                     random_share=round(1.0 / nserv, 3),
                     both_ends={"id": both_ends[0], "lowest_ticks": both_ends[1],
                                "highest_ticks": both_ends[2]},
                     widest_single_servo={"id": widest[0],
                                          "min_v": widest[1][0], "max_v": widest[1][1]})
            spatial = top_n / n > 0.8 and min(both_ends[1], both_ends[2]) < 0.05 * n
            d["verdict"] = (
                ("SPATIAL: servo %s was the lowest in %.0f%% of ticks and no servo was both ends, "
                 "so one of them really is behind a drop" % (top_id, 100 * top_n / n))
                if spatial else
                ("ONE RAIL SWINGING, NOT A WIRING DROP: the low servo rotates (the most frequent "
                 "held it %.0f%% of %d ticks against %.0f%% at random), servo %s was the lowest in "
                 "%d ticks and the HIGHEST in %d, and servo %s alone spans %.1f-%.1f V. Min and "
                 "max inside a tick come from servos read at different instants, so this %.2f V "
                 "is the rail moving during the read window."
                 % (100 * top_n / n, n, 100.0 / nserv, both_ends[0], both_ends[1], both_ends[2],
                    widest[0], widest[1][0], widest[1][1], med(gaps))))
        out["swing"] = d

    # SHAPE -- cliff against decay.
    first_under = next((x for x in ticks if x["lo"] < V_FLOOR), None)
    by_sec = {}
    for x in ticks:
        by_sec.setdefault(int(x["t"] or 0), []).append(x["lo"])
    secs = sorted(by_sec)
    meds = [round(med(by_sec[k]), 2) for k in secs]
    trend = None
    if len(meds) >= 4:
        half = len(meds) // 2
        trend = round(med(meds[half:]) - med(meds[:half]), 2)
    out["shape"] = {
        "first_tick_under_%.1fv" % V_FLOOR: (
            {"tick_index": ticks.index(first_under), "t_s": first_under["t"]}
            if first_under else None),
        "ticks_at_or_above_%.1fv" % V_GOOD: sum(1 for v in los if v >= V_GOOD),
        "median_by_second": dict(zip(secs, meds)),
        "second_half_minus_first_half_v": trend,
        "verdict": None}
    if first_under is None:
        out["shape"]["verdict"] = "the rail never went under %.1f V" % V_FLOOR
    elif trend is None:
        out["shape"]["verdict"] = ("CANNOT DETERMINE: only %d seconds of run, too short to tell a "
                                   "cliff from a decay" % len(meds))
    elif trend <= -0.3:
        out["shape"]["verdict"] = ("DECAY: it kept sinking, %.2f V lower in the second half. That "
                                   "is chemistry or heat, not a fixed limit" % trend)
    else:
        out["shape"]["verdict"] = ("CLIFF: under %.1f V at t=%.2f s and %+0.2f V between the "
                                   "halves after that, so it hit a floor and sat on it. A current "
                                   "limit or a series resistance, not a pack draining"
                                   % (V_FLOOR, first_under["t"] or 0.0, trend))

    # DEMAND -- is the sag even about what we asked for this tick?
    steps, volts, prev = [], [], None
    for x in ticks:
        g = x["goals"]
        if g and prev:
            steps.append(sum(abs(g[k] - prev[k]) for k in g if k in prev))
            volts.append(x["lo"])
        if g:
            prev = g
    if len(steps) < MIN_TICKS:
        out["demand"] = {"verdict": "CANNOT DETERMINE",
                         "why": "only %d ticks carried goal_counts, so demand was not measured"
                                % len(steps)}
    else:
        n = len(steps)
        mx, my = sum(steps) / n, sum(volts) / n
        sx = math.sqrt(sum((x - mx) ** 2 for x in steps))
        sy = math.sqrt(sum((y - my) ** 2 for y in volts))
        r = (sum((x - mx) * (y - my) for x, y in zip(steps, volts)) / (sx * sy)) if sx and sy \
            else None
        q = n // 4
        order = sorted(zip(steps, volts))
        out["demand"] = {
            "n": n, "correlation": None if r is None else round(r, 3),
            "quietest_quarter_v": round(med([v for _, v in order[:q]]), 2) if q else None,
            "busiest_quarter_v": round(med([v for _, v in order[3 * q:]]), 2) if q else None,
            "verdict":
            ("CANNOT DETERMINE: the command never moved across %d ticks, so there was no demand "
             "to correlate against" % n) if not sx else
            ("NOT PER-TICK DEMAND, in its strongest form: the commanded step ranged %.0f-%.0f "
             "counts and the rail did not move off %.2f V at all" % (min(steps), max(steps),
                                                                     volts[0])) if not sy else
            ("NOT PER-TICK DEMAND: correlation %+.3f, and the quietest quarter of ticks sat within "
             "%.2f V of the busiest. The servos draw their cap whether or not the goal moved"
             % (r, abs(med([v for _, v in order[:q]]) - med([v for _, v in order[3 * q:]]))))
            if abs(r) < 0.2 else
            ("TRACKS DEMAND: correlation %+.3f, so the rail follows what is being asked for" % r)}

    # STATISTIC -- the throttle keys on volt_min, the worst of however many servos answered. How
    # much of the number it reacts to is the rail, and how much is the choice of statistic?
    full = [x["per"] for x in ticks if len(x["per"]) >= 6]
    if len(full) < 50:
        out["statistic"] = {"verdict": "CANNOT DETERMINE",
                            "why": "only %d ticks carry 6 or more per-servo readings, too few to "
                                   "resample" % len(full)}
    else:
        import random
        rng = random.Random(7)
        k_all = min(len(d) for d in full)
        curve = {}
        for k in sorted({1, 2, 3, 5, k_all}):
            if k > k_all:
                continue
            curve[k] = round(med([min(rng.sample(list(d.values()), k)) for d in full]), 2)
        one, allk = curve[1], curve[k_all]
        out["statistic"] = {
            "ticks": len(full), "median_of_min_of_k": curve, "servos_polled": k_all,
            "verdict":
                ("the typical servo reading is %.2f V; taking the WORST of %d of them gives "
                 "%.2f V, so %.2f V of what the throttle reacts to comes from the choice of "
                 "statistic rather than from the rail. Both are real -- the minimum answers 'did "
                 "any servo see a dip in this read window', the median answers 'what was the rail "
                 "typically'. Which one should scale the command is a design decision, not a "
                 "measurement. NOT a licence to loosen the guard -- and on Huey it is SETTLED: "
                 "foreman/microduck-assembly.34 decided 2026-10-05 to keep volt_min, because the "
                 "`--no-sag-slow` run already removed the throttle entirely (scale 1.0, the "
                 "stronger version of this change) and produced the same rate of body rotation, "
                 "24.2 deg in 8 s. Going from 0.35 to 0.58 cannot beat a 1.0 that did not help. "
                 "Do not reopen this as a lever; the supply is the lever."
                 % (one, k_all, allk, one - allk)) if one - allk >= 0.2 else
                ("the worst of %d readings is within %.2f V of a typical one, so volt_min is a "
                 "fair summary of this rail" % (k_all, one - allk))}

    sub = [out[k].get("verdict", "") for k in ("swing", "shape", "demand", "statistic")]
    out["verdict"] = "CANNOT DETERMINE" if any(s.startswith("CANNOT DETERMINE") for s in sub) \
        else "scored"
    return out


# ---------------------------------------------------------------- rail history
#
# The rail at the START of a run, before the policy has asked for anything, is the closest thing
# the night's archive holds to a resting measurement. It is NOT the same quantity as a true limp
# read off an idle bus: the servos are already powered and most of them are already holding
# torque, so this series is "rail with the robot energised and still", not "rail with nothing
# drawing". The two must never be put in one column and called resting. This function produces
# the archive series; supply_watch.resting() produces the true one.

SIM_RAIL = 7.4   # what huey_alive_board reports when no bus answered. Measured 2026-10-05: every
                 # run that reads a flat 7.4 is a dry or selftest run (drytest, dryroul1/2,
                 # selftest_*, armcheck). It is a placeholder, not a pack.


LIVE_LEVELS = 3  # Measured on all 66 board runs 2026-10-05: the 9 dry runs sit at exactly 1
                 # distinct rail level, the synthetic selftest_volt fixture at 2, and the
                 # quietest REAL run (kmtest001, 2000 ticks) at 3. Nothing real lands under 3,
                 # so this cut separates them without touching a live run.


def is_dry(ticks):
    """A rail that barely moves across a long run is not a steady supply, it is no supply being
    read. Measured 2026-10-05: scoring these as real manufactured a 7.4 V -> 5.9 V 'monotonic
    pack decline' out of dry runs interleaved with live ones, and that wrong series nearly went
    to Leif as a reason to charge the pack."""
    if len(ticks) < MIN_TICKS:
        return False, ""
    vals = {t["lo"] for t in ticks}
    if len(vals) >= LIVE_LEVELS:
        return False, ""
    v = min(vals)
    if len(vals) == 1:
        return True, ("the rail reads a flat %.1f V for all %d ticks%s, so no bus was answering"
                      % (v, len(ticks), " (the dry-run placeholder)"
                         if abs(v - SIM_RAIL) < 0.05 else ""))
    return True, ("the rail takes only %d distinct values across %d ticks (from %.1f V), and "
                  "nothing real measured here sits under %d, so this is a fixture not a pack"
                  % (len(vals), len(ticks), v, LIVE_LEVELS))


def scan_run(path):
    """One run's rail summary from its tick file. Start rail = the highest servo on the first
    tick that carries a reading, because the lowest is whichever servo happened to be polled
    mid-draw."""
    name = os.path.basename(path).replace("_ticks.jsonl", "")
    try:
        st = os.stat(path)
    except OSError as e:
        return {"run": name, "verdict": "CANNOT DETERMINE", "why": str(e)}
    ticks, _dropped, _bad = read_ticks(path)
    if not ticks:
        return {"run": name, "when": time.strftime("%F %T", time.localtime(st.st_mtime)),
                "verdict": "CANNOT DETERMINE",
                "why": "the file carries no tick with a usable rail reading"}
    dry, why = is_dry(ticks)
    if dry:
        return {"run": name, "when": time.strftime("%F %T", time.localtime(st.st_mtime)),
                "mtime": st.st_mtime, "ticks": len(ticks), "verdict": "DRY", "why": why}
    first = ticks[0]
    start = first["hi"] if first["hi"] else first["lo"]
    return {"run": name,
            "mtime": st.st_mtime,
            "when": time.strftime("%F %T", time.localtime(st.st_mtime)),
            "hour": time.strftime("%H", time.localtime(st.st_mtime)),
            "ticks": len(ticks),
            "start_v": round(start, 2),
            "min_v": round(min(t["lo"] for t in ticks), 2),
            "med_v": round(med([t["lo"] for t in ticks]), 2),
            "verdict": "MEASURED"}


def scan_dir(d):
    if not os.path.isdir(d):
        return []
    return [scan_run(os.path.join(d, f)) for f in sorted(os.listdir(d))
            if f.endswith("_ticks.jsonl")]


def history_rows(host, remote_dir="microduck-leg/out/huey-alive"):
    """Scan the board's own archive by running this same file there. No second script."""
    ce_dev = os.path.expanduser("~/.local/bin/ce-dev")
    me = os.path.abspath(__file__)
    dst = "rail_report.py"
    r = subprocess.run([ce_dev, "--lan", host, "cp", me, ":" + dst],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return None, "could not copy the scanner to %s: %s" % (host, (r.stderr or r.stdout)[-300:])
    r = subprocess.run([ce_dev, "--lan", host,
                        "python3 %s --scan %s --json" % (dst, remote_dir)],
                       capture_output=True, text=True, timeout=300)
    body = r.stdout.strip()
    i = body.find("[")
    if i < 0:
        return None, "the board returned no JSON: %s" % ((r.stderr or body)[-300:])
    try:
        return json.loads(body[i:]), ""
    except Exception as e:                                 # noqa: BLE001
        return None, "the board's JSON did not parse: %s" % e


def render_history(rows):
    rows = sorted(rows, key=lambda r: r.get("mtime") or 0)
    ok = [r for r in rows if r.get("verdict") == "MEASURED"]
    dry = [r for r in rows if r.get("verdict") == "DRY"]
    bad = [r for r in rows if r.get("verdict") == "CANNOT DETERMINE"]
    print("RAIL AT THE START OF EACH RUN  (%d live runs, %d dry, %d CANNOT DETERMINE)"
          % (len(ok), len(dry), len(bad)))
    print("This is the rail with the servos ENERGISED AND STILL. It is not a limp resting read.")
    print()
    print("  %-26s %-5s %7s %7s %7s" % ("run", "ticks", "start V", "med V", "min V"))
    for r in ok:
        print("  %-26s %-5s %7.2f %7.2f %7.2f"
              % (r["when"][5:], r["ticks"], r["start_v"], r["med_v"], r["min_v"]))
    for r in dry:
        print("  %-26s DRY, not counted: %s" % (r["when"][5:], r["why"]))
    for r in bad:
        print("  %-26s CANNOT DETERMINE: %s" % (r.get("when", r["run"])[5:], r.get("why")))
    if not ok:
        return
    print()
    # By hour, in the order the night ran, and by MEDIAN: one run's start rail depends on what
    # pose he was left in, so a first-to-last comparison of two single runs is noise.
    print("  by hour, in clock order through the night")
    print("  %-7s %-5s %8s %8s %8s" % ("hour", "runs", "med", "best", "worst"))
    hours = sorted({r["hour"] for r in ok}, key=lambda h: (int(h) < 12, int(h)))
    meds = []
    for h in hours:
        g = [r for r in ok if r["hour"] == h]
        m = med([r["start_v"] for r in g])
        meds.append((h, m, len(g)))
        print("  %-7s %-5d %8.2f %8.2f %8.2f"
              % (h + ":00", len(g), m, max(r["start_v"] for r in g),
                 min(r["start_v"] for r in g)))
    print()
    drop = meds[0][1] - meds[-1][1]
    span = "%s:00 (%d runs) to %s:00 (%d runs)" % (meds[0][0], meds[0][2], meds[-1][0], meds[-1][2])
    if drop > 0.3:
        print("  FALLING: hourly median %.2f V -> %.2f V, %s. A drop of %.2f V."
              % (meds[0][1], meds[-1][1], span, drop))
    elif drop < -0.3:
        print("  RISING: hourly median %.2f V -> %.2f V, %s." % (meds[0][1], meds[-1][1], span))
    else:
        print("  FLAT: hourly median %.2f V -> %.2f V, %s. The whole night's spread is %.2f V, "
              "which is a couple of the 0.1 V steps this sensor quantises to."
              % (meds[0][1], meds[-1][1], span,
                 max(m for _, m, _ in meds) - min(m for _, m, _ in meds)))


# ------------------------------------------------------- when does the lift stop
#
# foreman/microduck-assembly.34.5 noticed 27.9 deg of body rotation over 20 s against 30.0 over
# 8 s, and read it as: whatever Huey does, he does in the first seconds and then holds. If that
# is right the lift is not ENERGY-limited over time, it is limited at the instant of peak demand,
# and those are different failures with different fixes. This measures it instead of agreeing
# with it.
#
# body_rotation is the angle between the gravity vector now and at tick 0. It is mount
# independent: any fixed rotation of the sensor cancels out of the angle between two of its own
# readings. tilt is NOT, which is why it is not used here.

def _ang(a, b):
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na <= 0 or nb <= 0:
        return None
    c = sum(x * y for x, y in zip(a, b)) / (na * nb)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def _smooth(vecs, w):
    """Centred median filter, per axis. Median not mean, so one wild sample cannot drag the
    orientation the way vibration spikes would."""
    if w <= 1:
        return list(vecs)
    out = []
    for i in range(len(vecs)):
        lo, hi = max(0, i - w // 2), min(len(vecs), i + w // 2 + 1)
        seg = [vecs[j] for j in range(lo, hi)]
        out.append([sorted(c[k] for c in seg)[len(seg) // 2] for k in range(3)])
    return out


def _implied_rate(vecs, dt=0.02, p=0.9):
    steps = [_ang(vecs[i - 1], vecs[i]) / dt for i in range(1, len(vecs))]
    steps = [x for x in steps if x is not None]
    return pct(steps, p) if steps else None


# The gravity vector is read off an ACCELEROMETER, so it carries the body's acceleration as well
# as gravity. Servos shaking the frame put vibration straight into it, and an angle taken between
# two raw samples reads that vibration as rotation. Measured 2026-10-05 on the 20 s run: the raw
# vector implied 753 deg/s at p90 while the GYRO -- a separate sensor measuring that exact
# quantity -- said 31 deg/s at p90 and 59 deg/s at its maximum. A 24x disagreement. Two sensors on
# one body cannot both be right, and for a rate it is the gyro that is trustworthy.
#
# So the orientation is filtered, and the filter width is not chosen by taste: it is the narrowest
# window whose implied rate agrees with the gyro. If no window agrees, the answer is CANNOT
# DETERMINE rather than whichever number looks reasonable.
RATE_TOLERANCE = 1.5   # how far above the gyro's own p90 an implied rate may sit and still agree
WINDOWS = (1, 5, 11, 25, 51, 101)


def rotation_profile(path, reach=0.9):
    """Body rotation against time, and the moment it stops growing.

    Returns the time by which `reach` of the FINAL maximum was already reached. Refuses rather
    than guesses when the ticks carry no gravity vector, or when the robot never rotated at all
    (a fraction of nothing is not a time)."""
    name = os.path.basename(path)
    rows = []
    try:
        with open(path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:                          # noqa: BLE001
                    continue
                g = r.get("grav")
                if isinstance(g, (list, tuple)) and len(g) == 3:
                    gy = r.get("gyro")
                    gy = [float(x) for x in gy] if isinstance(gy, (list, tuple)) and len(gy) == 3 \
                        else None
                    rows.append((r.get("t"), [float(x) for x in g], gy))
    except OSError as e:
        return {"file": name, "verdict": "CANNOT DETERMINE", "why": str(e)}
    if len(rows) < MIN_TICKS:
        return {"file": name, "verdict": "CANNOT DETERMINE",
                "why": ("only %d ticks carry a gravity vector, so there is no rotation curve to "
                        "read. This is not a robot that did not move." % len(rows))}
    # Pick the filter by agreeing with the gyro, not by taste.
    gyros = [math.degrees(math.sqrt(sum(x * x for x in gy))) for _t, _g, gy in rows if gy]
    gyro_p90 = pct(gyros, 0.9) if gyros else None
    vecs = [g for _t, g, _gy in rows]
    tried = []
    chosen, chosen_rate = None, None
    for w in WINDOWS:
        sm = _smooth(vecs, w)
        rate = _implied_rate(sm)
        tried.append((w, round(rate) if rate else None))
        if gyro_p90 is not None and rate is not None and rate <= RATE_TOLERANCE * gyro_p90:
            chosen, chosen_rate = w, rate
            break
    if gyro_p90 is None:
        return {"file": name, "verdict": "CANNOT DETERMINE",
                "why": ("no tick carries a gyro, so there is nothing to check the gravity vector "
                        "against. An accelerometer alone cannot tell rotation from vibration.")}
    if chosen is None:
        return {"file": name, "verdict": "CANNOT DETERMINE", "gyro_p90_deg_s": round(gyro_p90),
                "windows_tried": tried,
                "why": ("no filter width agreed with the gyro. The gyro says %.0f deg/s at p90 and "
                        "even a %.2f s window implies %s deg/s from the gravity vector, so what is "
                        "in that vector is vibration and no rotation can be read out of it."
                        % (gyro_p90, WINDOWS[-1] * 0.02, tried[-1][1]))}
    sm = _smooth(vecs, chosen)
    rows = [(rows[i][0], sm[i]) for i in range(len(rows))]
    g0 = rows[0][1]
    curve = []
    for t, g in rows:
        a = _ang(g0, g)
        if a is not None and t is not None:
            curve.append((t, a))
    if not curve:
        return {"file": name, "verdict": "CANNOT DETERMINE",
                "why": "every gravity vector had zero length, so no angle could be taken"}
    peak = max(a for _t, a in curve)
    dur = curve[-1][0] - curve[0][0]
    if peak < 2.0:
        return {"file": name, "verdict": "CANNOT DETERMINE", "peak_deg": round(peak, 1),
                "seconds": round(dur, 1),
                "why": ("he rotated %.1f deg in total, which is inside the noise of this IMU, so "
                        "there is no 'when did it stop' to answer" % peak)}
    # MAX IS THE WRONG SCORE AND THIS IS WHERE IT SHOWS. Measured 2026-10-05 on the 20 s run:
    # the angle reached 90% of its maximum at t = 0.96 s and then swung between 2 and 19 deg for
    # the remaining 19 s without ever climbing. A maximum over that is the biggest WOBBLE, not how
    # far he got up, and every score in this project has been reading it as the latter. `sustained`
    # is where he actually ended: the median over the last tenth of the run.
    tail = [a for t, a in curve if t >= curve[-1][0] - 0.1 * dur]
    sustained = med(tail) if tail else None
    # A swing is a reversal of more than 5 deg, which is far outside this IMU's noise.
    # A REVERSAL, not a direction. Setting out is not turning round: a monotonic climb must count
    # zero, which is what the "a steady climb has no reversals" case failed on when the first
    # upward move was counted against direction 0.
    swings, last, direction = 0, curve[0][1], 0
    for _t, a in curve:
        d = 1 if a > last + 5 else (-1 if a < last - 5 else 0)
        if not d:
            continue
        if direction and d != direction:
            swings += 1
        direction, last = d, a
    want = reach * peak
    t_reach = next((t for t, a in curve if a >= want), None)
    # How much of the run was spent after the lift had effectively finished.
    held = dur - (t_reach - curve[0][0]) if t_reach is not None else None
    return {"file": name, "verdict": "MEASURED", "seconds": round(dur, 1),
            "filter_ticks": chosen, "filter_s": round(chosen * 0.02, 2),
            "gyro_p90_deg_s": round(gyro_p90), "implied_rate_deg_s": round(chosen_rate),
            "raw_rate_deg_s": tried[0][1], "windows_tried": tried,
            "peak_deg": round(peak, 1), "reach": reach,
            "sustained_deg": round(sustained, 1) if sustained is not None else None,
            "swings": swings,
            "t_reach_s": round(t_reach, 2) if t_reach is not None else None,
            "held_after_s": round(held, 2) if held is not None else None,
            "deg_per_s_to_reach": round(want / (t_reach - curve[0][0]), 1)
            if t_reach and t_reach > curve[0][0] else None,
            "curve": [(round(t, 2), round(a, 1)) for t, a in curve[::max(1, len(curve) // 40)]]}


def render_profile(r):
    print("ROTATION PROFILE  %s" % r["file"])
    if r["verdict"] != "MEASURED":
        print("  CANNOT DETERMINE: %s" % r["why"])
        return
    print("  filtered over %.2f s, the narrowest window that agrees with the gyro: it implies "
          "%d deg/s against the gyro's %d deg/s at p90." % (r["filter_s"],
                                                            r["implied_rate_deg_s"],
                                                            r["gyro_p90_deg_s"]))
    if r["raw_rate_deg_s"] and r["raw_rate_deg_s"] > 3 * r["gyro_p90_deg_s"]:
        print("  UNFILTERED, THIS RUN IMPLIES %d deg/s -- %.0fx the gyro. Any body-rotation number "
              "taken from the raw gravity vector is mostly VIBRATION."
              % (r["raw_rate_deg_s"], r["raw_rate_deg_s"] / r["gyro_p90_deg_s"]))
    print("  peak %.1f deg over %.1f s; %d%% of it was reached by t = %.2f s, and he then held "
          "for %.1f s more" % (r["peak_deg"], r["seconds"], round(100 * r["reach"]),
                               r["t_reach_s"], r["held_after_s"]))
    print("  sustained %.1f deg at the end against a %.1f deg peak, with %d reversals over 5 deg"
          % (r["sustained_deg"], r["peak_deg"], r["swings"]))
    if r["swings"] >= 4 and r["sustained_deg"] < 0.7 * r["peak_deg"]:
        print("  OSCILLATING, NOT LIFTING. He reversed %d times and ended at %.0f%% of his own "
              "peak, so that peak is the biggest WOBBLE and not how far he got up. A score that "
              "reports the maximum reports the thrash." % (r["swings"],
                                                           100 * r["sustained_deg"] / r["peak_deg"]))
    elif r["held_after_s"] and r["held_after_s"] > 2 * r["t_reach_s"]:
        print("  STALLS EARLY, THEN HOLDS. He spent %.0f%% of the run no longer gaining angle, so "
              "the limit is not energy over time." % (100 * r["held_after_s"] / r["seconds"]))
    else:
        print("  STILL GAINING. The angle was still growing late in the run, so a longer run is "
              "worth trying before blaming the instant of peak demand.")
    print("  t, deg:  " + "  ".join("%.1f:%.0f" % (t, a) for t, a in r["curve"]))


# ----------------------------------------------------------------- the buzz
#
# Asked by foreman/microduck-assembly.34 after the vibration turned up: is the shaking in the
# GOALS we send (policy chatter, which a low-pass on the action would fix) or only in the
# POSITIONS that come back (the servos oscillating around a steady goal, which is a gain or
# deadband problem in the servo and must not be papered over in software)?
#
# They are distinguishable from the logs alone. A commanded step is what we asked for between one
# tick and the next; a position step is what the joint actually did. If the command is smooth and
# the joint is not, the servo is ringing. If the command itself jitters, we are the ones shaking
# him.

def _dft_peak(x, dt, fmin=0.5, fmax=None):
    """Dominant frequency of x by a direct DFT. Stdlib only, and O(n*k) with k bounded, so it
    stays cheap on a 1000-tick run. Returns (hz, power_fraction) or (None, None)."""
    n = len(x)
    if n < 32:
        return None, None
    fmax = fmax or (0.5 / dt)                       # Nyquist
    mean = sum(x) / n
    y = [v - mean for v in x]
    total = sum(v * v for v in y)
    if total <= 0:
        return None, None
    best, best_p = None, 0.0
    k_lo = max(1, int(fmin * n * dt))
    k_hi = min(n // 2, int(fmax * n * dt))
    for k in range(k_lo, max(k_lo + 1, k_hi)):
        w = 2 * math.pi * k / n
        re = sum(y[i] * math.cos(w * i) for i in range(n))
        im = sum(y[i] * math.sin(w * i) for i in range(n))
        pwr = (re * re + im * im) / n
        if pwr > best_p:
            best, best_p = k / (n * dt), pwr
    return (round(best, 2), round(2 * best_p / total, 3)) if best else (None, None)


def buzz_report(path, dt=0.02):
    """Where the shaking lives: in what we command, or in what comes back."""
    name = os.path.basename(path)
    ticks = []
    try:
        with open(path) as f:
            for line in f:
                try:
                    ticks.append(json.loads(line))
                except Exception:                          # noqa: BLE001
                    continue
    except OSError as e:
        return {"file": name, "verdict": "CANNOT DETERMINE", "why": str(e)}
    if len(ticks) < MIN_TICKS:
        return {"file": name, "verdict": "CANNOT DETERMINE",
                "why": "only %d ticks, too few to see a frequency" % len(ticks)}

    out = {"file": name, "ticks": len(ticks), "verdict": "MEASURED"}

    # 1. What we COMMAND, tick to tick. hw_target is the joint angle actually asked for.
    cmd_steps, cmd_span = [], []
    for j in range(14):
        col = [t["hw_target"][j] for t in ticks
               if isinstance(t.get("hw_target"), list) and len(t["hw_target"]) == 14
               and t["hw_target"][j] is not None]
        if len(col) < MIN_TICKS:
            continue
        st = [abs(col[i] - col[i - 1]) for i in range(1, len(col))]
        cmd_steps.append((j, math.degrees(med(st)), math.degrees(pct(st, 0.9))))
        cmd_span.append((j, math.degrees(max(col) - min(col))))
    out["commanded"] = [{"joint": j, "med_step_deg": round(m, 3), "p90_step_deg": round(p, 3)}
                        for j, m, p in sorted(cmd_steps, key=lambda r: -r[2])[:5]]
    out["commanded_span_deg"] = [{"joint": j, "span_deg": round(v, 1)}
                                 for j, v in sorted(cmd_span, key=lambda r: -r[1])[:5]]

    # 2. What COMES BACK. pos_counts is sparse and often null, so count what was readable and
    #    never average a missing reading in as zero.
    pos_steps, pos_seen = {}, {}
    prev = {}
    for t in ticks:
        pc = t.get("pos_counts") or {}
        for sid, v in pc.items():
            if v is None:
                continue
            pos_seen[sid] = pos_seen.get(sid, 0) + 1
            if sid in prev:
                pos_steps.setdefault(sid, []).append(abs(v - prev[sid]))
            prev[sid] = v
    out["position_read_ticks"] = {k: v for k, v in sorted(pos_seen.items())}
    out["position"] = [{"servo": sid, "med_step_counts": round(med(v), 1),
                        "p90_step_counts": round(pct(v, 0.9), 1), "n": len(v)}
                       for sid, v in sorted(pos_steps.items(), key=lambda kv: -pct(kv[1], 0.9))[:5]
                       if len(v) >= MIN_TICKS]
    if not out["position"]:
        out["position_why"] = ("no servo returned a position on %d or more ticks, so the joints' "
                               "own motion was never measured. The command side below stands; the "
                               "comparison does not." % MIN_TICKS)

    # 3. LOAD sign flips: opposing joints fighting show up as load reversing at the buzz rate.
    flips, loads = {}, {}
    for t in ticks:
        for sid, v in (t.get("load") or {}).items():
            if v is None:
                continue
            loads.setdefault(sid, []).append(v)
    for sid, vs in loads.items():
        f = sum(1 for i in range(1, len(vs)) if vs[i] * vs[i - 1] < 0)
        if len(vs) >= MIN_TICKS:
            flips[sid] = {"flips": f, "n": len(vs), "per_s": round(f / (len(vs) * dt), 1)}
    out["load_sign_flips"] = dict(sorted(flips.items(), key=lambda kv: -kv[1]["per_s"])[:6])

    # 4. The gyro's own frequency.
    gm = [math.degrees(math.sqrt(sum(x * x for x in t["gyro"])))
          for t in ticks if isinstance(t.get("gyro"), list) and len(t["gyro"]) == 3]
    if len(gm) >= 32:
        hz, frac = _dft_peak(gm, dt)
        out["gyro_peak_hz"] = hz
        out["gyro_peak_power_fraction"] = frac
        out["gyro_med_deg_s"] = round(med(gm), 1)
    else:
        out["gyro_why"] = "fewer than 32 gyro samples, so no frequency can be read"
    return out


def render_buzz(r):
    print("BUZZ  %s" % r["file"])
    if r["verdict"] != "MEASURED":
        print("  CANNOT DETERMINE: %s" % r["why"])
        return
    print("  %d ticks. Gyro median %s deg/s, peak at %s Hz carrying %s of the power."
          % (r["ticks"], r.get("gyro_med_deg_s"), r.get("gyro_peak_hz"),
             r.get("gyro_peak_power_fraction")))
    print("  COMMANDED, biggest tick-to-tick step (deg):")
    for c in r["commanded"]:
        print("    joint %-3d med %7.3f   p90 %7.3f" % (c["joint"], c["med_step_deg"],
                                                        c["p90_step_deg"]))
    if r.get("position"):
        print("  CAME BACK, biggest tick-to-tick step (counts; 11.38 counts = 1 deg):")
        for c in r["position"]:
            print("    servo %-4s med %7.1f   p90 %7.1f   over %d reads"
                  % (c["servo"], c["med_step_counts"], c["p90_step_counts"], c["n"]))
    else:
        print("  CAME BACK: %s" % r.get("position_why"))
    if r.get("load_sign_flips"):
        print("  LOAD sign reversals per second:")
        for sid, v in r["load_sign_flips"].items():
            print("    servo %-4s %5.1f/s over %d samples" % (sid, v["per_s"], v["n"]))
    worst = max((c["p90_step_deg"] for c in r["commanded"]), default=0.0)
    print()
    if worst > 1.0:
        print("  THE COMMAND ITSELF JITTERS: %.2f deg of step between consecutive ticks at p90, "
              "which at 50 Hz is %.0f deg/s of commanded motion. We are shaking him."
              % (worst, worst / 0.02))
    else:
        print("  THE COMMAND IS SMOOTH: %.3f deg p90 between ticks, %.1f deg/s. If the body is "
              "buzzing, it is not because of what we asked for." % (worst, worst / 0.02))


# ------------------------------------------------- how fast a joint actually moves
#
# huey_alive.py:50 sets the slew limit from HD1910_RPM = 92.0, commented "no-load at 6.0 V, same
# sheet". Huey lifts at 4.6 V with the joints loaded, so that number describes conditions that
# never hold. This measures the speed the joints ACTUALLY reach, from the position readings in
# runs already on disk, so the limit can be a measurement instead of a datasheet line.
#
# Rate is taken over a WINDOW, not between consecutive samples: a single position read can be
# late, aliased or wrong, and dividing one bad sample by 0.02 s turns it into a huge rate. A
# window of SPEED_WINDOW ticks is long enough that one bad sample cannot dominate it and short
# enough to still catch a real fast move.
COUNTS_PER_RAD = 4096 / (2 * math.pi)
SPEED_WINDOW = 10          # 0.2 s at 50 Hz


def joint_speed(path, dt_nominal=0.02):
    name = os.path.basename(path)
    ser = {}
    try:
        with open(path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:                          # noqa: BLE001
                    continue
                t = r.get("t")
                if t is None:
                    continue
                for sid, v in (r.get("pos_counts") or {}).items():
                    if v is not None:
                        ser.setdefault(sid, []).append((t, v))
    except OSError as e:
        return {"file": name, "verdict": "CANNOT DETERMINE", "why": str(e)}
    out = []
    for sid, s in sorted(ser.items()):
        if len(s) < 5 * SPEED_WINDOW:
            continue
        rates = []
        for i in range(SPEED_WINDOW, len(s)):
            d = s[i][0] - s[i - SPEED_WINDOW][0]
            if d > 0:
                rates.append(abs(s[i][1] - s[i - SPEED_WINDOW][1]) / COUNTS_PER_RAD / d)
        if not rates:
            continue
        out.append({"servo": sid, "n": len(s),
                    "span_deg": round(math.degrees((max(v for _t, v in s)
                                                    - min(v for _t, v in s)) / COUNTS_PER_RAD), 1),
                    "p50_deg_s": round(math.degrees(pct(rates, 0.5)), 1),
                    "p99_deg_s": round(math.degrees(pct(rates, 0.99)), 1),
                    "max_deg_s": round(math.degrees(max(rates)), 1)})
    if not out:
        return {"file": name, "verdict": "CANNOT DETERMINE",
                "why": ("no servo returned a position on %d or more ticks, so no joint speed was "
                        "measured. This is not a robot that did not move." % (5 * SPEED_WINDOW))}
    out.sort(key=lambda r: -r["p99_deg_s"])
    fastest = out[0]["max_deg_s"]
    return {"file": name, "verdict": "MEASURED", "joints": out,
            "fastest_observed_deg_s": fastest,
            "median_joint_p99_deg_s": med([r["p99_deg_s"] for r in out]),
            "window_s": round(SPEED_WINDOW * dt_nominal, 2)}


def render_speed(r):
    print("JOINT SPEED  %s" % r["file"])
    if r["verdict"] != "MEASURED":
        print("  CANNOT DETERMINE: %s" % r["why"])
        return
    print("  rate over a %.2f s window, so one late position read cannot invent a fast move" %
          r["window_s"])
    print("  %-6s %-6s %9s %9s %9s %9s" % ("servo", "reads", "span deg", "p50 d/s", "p99 d/s",
                                           "max d/s"))
    for j in r["joints"]:
        print("  %-6s %-6d %9.1f %9.1f %9.1f %9.1f"
              % (j["servo"], j["n"], j["span_deg"], j["p50_deg_s"], j["p99_deg_s"],
                 j["max_deg_s"]))
    cap = 552.0
    print()
    print("  Fastest any joint reached: %.0f deg/s. Median joint's p99: %.0f deg/s."
          % (r["fastest_observed_deg_s"], r["median_joint_p99_deg_s"]))
    print("  The board's slew cap permits %.0f deg/s -- %.1fx the fastest thing measured here."
          % (cap, cap / r["fastest_observed_deg_s"]))


def render(res):
    print("%s  %s ticks, %s s" % (res["file"], res.get("ticks", "?"), res.get("seconds", "?")))
    if "volt_min_median" in res:
        print("  rail at the worst servo: median %.2f V, worst %.2f V"
              % (res["volt_min_median"], res["volt_min_worst"]))
    for k in ("swing", "shape", "demand", "statistic"):
        d = res.get(k)
        if not d:
            continue
        print("  %-7s %s" % (k.upper(), d.get("verdict") or d.get("why")))
    if res["verdict"] == "CANNOT DETERMINE" and "why" in res:
        print("  CANNOT DETERMINE: %s" % res["why"])
    print()


def selftest(verbose=True):
    """Build runs whose answer is known and check each verdict. A report that cannot tell wiring
    from a weak source is worse than no report, because it reads like a measurement."""
    import tempfile
    fails = []

    def ck(name, got, want):
        ok = (want in got) if isinstance(want, str) else (got == want)
        if not ok:
            fails.append("%s: got %r" % (name, got))
        if verbose:
            print("  %-38s %s" % (name, "ok" if ok else "FAIL  got %r" % (got,)))

    def write(path, rows):
        with open(path, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")

    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.jsonl")

        # Too little data is refused, not averaged.
        write(p, [{"t": i * 0.02, "volt_min": 5.0} for i in range(5)])
        ck("5 ticks -> CANNOT DETERMINE", analyse(p)["verdict"], "CANNOT DETERMINE")

        # A rail at 0 V is a sensor that did not answer.
        write(p, [{"t": i * 0.02, "volt_min": 0} for i in range(100)])
        r = analyse(p)
        ck("all-zero rail -> CANNOT DETERMINE", r["verdict"], "CANNOT DETERMINE")
        ck("zeros are counted", str(r["why"]), "100 non-positive")

        # A wide spread with NO per-servo column must not be called a wiring drop. This is the
        # exact shape of data that was misread twice tonight.
        write(p, [{"t": i * 0.02, "volt_min": 4.7, "volt_max": 6.1} for i in range(200)])
        ck("wide spread, no per-servo column", analyse(p)["swing"]["verdict"],
           "CANNOT DETERMINE")
        ck("and it says not a wiring drop", analyse(p)["swing"]["verdict"], "wiring drop")

        # SPATIAL: id 14 is the lowest in every single tick and never the highest.
        write(p, [{"t": i * 0.02, "volt_min": 4.7, "volt_max": 6.1,
                   "volt": {"14": 4.7, "13": 6.0, "11": 6.1, "21": 6.0, "22": 6.1}}
                  for i in range(200)])
        ck("one servo always lowest -> SPATIAL", analyse(p)["swing"]["verdict"], "SPATIAL")

        # NOT SPATIAL: the identity rotates and one servo is both ends. Tonight's real shape.
        rot = []
        ids = ["11", "13", "14", "21", "22"]
        for i in range(200):
            v = {k: 6.1 for k in ids}
            v[ids[i % 5]] = 4.7                       # low one rotates
            v[ids[(i + 2) % 5]] = 6.3                 # so does the high one
            rot.append({"t": i * 0.02, "volt_min": 4.7, "volt_max": 6.3, "volt": v})
        write(p, rot)
        r = analyse(p)["swing"]["verdict"]
        ck("rotating low servo -> ONE RAIL", r, "ONE RAIL SWINGING")
        ck("and it names the both-ends servo", r, "and the HIGHEST in")

        # No volt_max at all is refused, not read as a swing of zero.
        write(p, [{"t": i * 0.02, "volt_min": 4.7} for i in range(200)])
        ck("no volt_max -> CANNOT DETERMINE", analyse(p)["swing"]["verdict"], "CANNOT DETERMINE")

        # STATISTIC: a noisy rail read many times makes volt_min fall without the rail falling.
        noisy = []
        rr = __import__("random").Random(3)
        for i in range(300):
            v = {str(j): round(rr.choice([4.4, 5.0, 5.5, 5.5, 6.0, 6.2]), 2) for j in range(10)}
            noisy.append({"t": i * 0.02, "volt_min": min(v.values()),
                          "volt_max": max(v.values()), "volt": v})
        write(p, noisy)
        ck("noisy rail -> statistic explains it", analyse(p)["statistic"]["verdict"],
           "choice of statistic")
        ck("and it refuses to license loosening", analyse(p)["statistic"]["verdict"],
           "NOT a licence")

        # A quiet rail must NOT be blamed on the statistic.
        quiet = [{"t": i * 0.02, "volt_min": 4.7, "volt_max": 4.8,
                  "volt": {str(j): 4.75 for j in range(10)}} for i in range(300)]
        write(p, quiet)
        ck("quiet rail -> volt_min is fair", analyse(p)["statistic"]["verdict"], "fair summary")

        # CLIFF: drops at once, then flat for 10 s.
        write(p, [{"t": i * 0.02, "volt_min": 6.6 if i < 3 else 4.7, "volt_max": 6.1}
                  for i in range(500)])
        ck("drops at once then flat -> CLIFF", analyse(p)["shape"]["verdict"], "CLIFF")

        # DECAY: sinks steadily across the run.
        write(p, [{"t": i * 0.02, "volt_min": round(6.6 - 2.0 * i / 500, 2), "volt_max": 6.6}
                  for i in range(500)])
        ck("sinks steadily -> DECAY", analyse(p)["shape"]["verdict"], "DECAY")

        # DEMAND: rail follows the commanded step.
        write(p, [{"t": i * 0.02, "volt_min": round(6.6 - (i % 50) * 0.04, 2), "volt_max": 6.6,
                   "goal_counts": {"11": 1000 + (i % 50) * 20}} for i in range(500)])
        ck("rail follows the ask -> TRACKS", analyse(p)["demand"]["verdict"], "TRACKS DEMAND")

        # DEMAND: flat rail whatever is asked.
        write(p, [{"t": i * 0.02, "volt_min": 4.7, "volt_max": 6.1,
                   "goal_counts": {"11": 1000 + (i % 50) * 20}} for i in range(500)])
        ck("flat rail whatever the ask", analyse(p)["demand"]["verdict"], "NOT PER-TICK DEMAND")

        # The command never moving is a different refusal from the rail never moving.
        write(p, [{"t": i * 0.02, "volt_min": round(4.7 + (i % 7) * 0.1, 2), "volt_max": 6.1,
                   "goal_counts": {"11": 1000}} for i in range(200)])
        ck("command never moved -> refused", analyse(p)["demand"]["verdict"],
           "the command never moved")

        # No goal_counts means demand is unmeasured, not uncorrelated.
        write(p, [{"t": i * 0.02, "volt_min": 4.7, "volt_max": 6.1} for i in range(200)])
        ck("no goals -> demand CANNOT DETERMINE", analyse(p)["demand"]["verdict"],
           "CANNOT DETERMINE")

    # Joint speed must come from a window, and must refuse when nothing was read.
    with tempfile.TemporaryDirectory() as d:
        q = os.path.join(d, "s_ticks.jsonl")

        def sp(rows):
            with open(q, "w") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
            return joint_speed(q)

        ck("no positions -> CANNOT DETERMINE",
           sp([{"t": i * 0.02} for i in range(400)])["verdict"], "CANNOT DETERMINE")
        ck("and it is not called a still robot",
           "not a robot that did not move" in sp([{"t": i * 0.02} for i in range(400)])["why"],
           True)
        # 100 deg/s for 400 ticks: 100/50 = 2 deg a tick = 22.76 counts a tick.
        steady = [{"t": i * 0.02, "pos_counts": {"11": i * 2.0 * COUNTS_PER_RAD * 0.02 / 1.0}}
                  for i in range(400)]
        steady = [{"t": i * 0.02,
                   "pos_counts": {"11": math.radians(100.0) * COUNTS_PER_RAD * i * 0.02}}
                  for i in range(400)]
        r = sp(steady)
        ck("a steady 100 deg/s is measured as 100", round(r["joints"][0]["p50_deg_s"]), 100)
        ck("and its max is not inflated", round(r["joints"][0]["max_deg_s"]), 100)
        # ONE bad sample must not become a 5000 deg/s reading.
        spike = list(steady)
        spike[200] = {"t": 200 * 0.02, "pos_counts": {"11": 99999.0}}
        r2 = sp(spike)
        ck("one bad sample cannot invent a huge rate", r2["joints"][0]["p50_deg_s"] < 200, True)

    # The buzz split: a jittery command must be called jittery, a smooth one smooth, and the DFT
    # must find a frequency that was actually put there.
    hz, frac = _dft_peak([math.sin(2 * math.pi * 7.0 * i * 0.02) for i in range(1000)], 0.02)
    ck("the DFT finds a 7 Hz tone", abs(hz - 7.0) < 0.3, True)
    ck("and says it carries nearly all the power", frac > 0.9, True)
    ck("a flat signal has no frequency", _dft_peak([1.0] * 1000, 0.02)[0], None)
    ck("too few samples -> no frequency", _dft_peak([1.0, 2.0, 1.0], 0.02)[0], None)
    with tempfile.TemporaryDirectory() as d:
        q = os.path.join(d, "b_ticks.jsonl")

        def bz(rows):
            with open(q, "w") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
            return buzz_report(q)

        smooth_cmd = [{"hw_target": [0.001 * i] * 14, "gyro": [0.0, 0.0, 0.0]} for i in range(400)]
        r = bz(smooth_cmd)
        ck("a smooth command is MEASURED", r["verdict"], "MEASURED")
        ck("a smooth command's step is small", r["commanded"][0]["p90_step_deg"] < 0.1, True)
        jitter = [{"hw_target": [0.3 if i % 2 else 0.0] * 14, "gyro": [0.0, 0.0, 0.0]}
                  for i in range(400)]
        ck("a jittering command shows a big step", bz(jitter)["commanded"][0]["p90_step_deg"] > 10,
           True)
        ck("too few ticks -> CANNOT DETERMINE", bz(smooth_cmd[:5])["verdict"], "CANNOT DETERMINE")
        # A position never read is said so, never averaged in as zero motion.
        nopos = [dict(x, pos_counts={"11": None}) for x in smooth_cmd]
        ck("unread positions are refused, not zeroed", bz(nopos).get("position"), [])
        ck("and it says the comparison does not stand",
           "comparison does not" in bz(nopos)["position_why"], True)

    # The rotation profile refuses rather than inventing a "when did it stop".
    with tempfile.TemporaryDirectory() as d:
        q = os.path.join(d, "p_ticks.jsonl")

        def prof(rows, **kw):
            with open(q, "w") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
            return rotation_profile(q, **kw)

        def gv(a_deg, w=0.0):
            a = math.radians(a_deg)
            return {"grav": [9.8 * math.sin(a), 0.0, 9.8 * math.cos(a)],
                    "gyro": [0.0, math.radians(w), 0.0]}

        ck("no gravity vector -> CANNOT DETERMINE",
           prof([{"t": i * 0.02, "volt_min": 5.0} for i in range(200)])["verdict"],
           "CANNOT DETERMINE")
        # An accelerometer with no gyro beside it cannot tell rotation from shaking.
        ck("no gyro -> CANNOT DETERMINE",
           prof([{"t": i * 0.02, "grav": [0.0, 0.0, 9.8]} for i in range(400)])["verdict"],
           "CANNOT DETERMINE")
        ck("and it says why there is nothing to check against",
           "vibration" in prof([{"t": i * 0.02, "grav": [0.0, 0.0, 9.8]}
                                for i in range(400)])["why"], True)
        # Pure vibration: the gravity vector jumps 20 deg every tick, the gyro says the body is
        # nearly still. No window may agree, so no rotation may be reported.
        buzz = [dict({"t": i * 0.02}, **gv(20.0 if i % 2 else 0.0, 5.0)) for i in range(400)]
        rb = prof(buzz)
        ck("pure vibration -> CANNOT DETERMINE", rb["verdict"], "CANNOT DETERMINE")
        ck("and it names the gyro disagreement", "vibration" in rb["why"], True)
        still = [dict({"t": i * 0.02}, **gv(0.0, 0.0)) for i in range(400)]
        ck("a robot that never moved -> CANNOT DETERMINE", prof(still)["verdict"],
           "CANNOT DETERMINE")
        ck("and it says the rotation was inside the noise",
           "inside the noise" in prof(still)["why"], True)
        # Rotates to 30 deg over the first 2 s of a 20 s run, then holds.
        early = []
        for i in range(1000):
            t = i * 0.02
            early.append(dict({"t": t}, **gv(min(30.0, 15.0 * t), 15.0 if t < 2 else 0.0)))
        r = prof(early)
        ck("an early stall is MEASURED", r["verdict"], "MEASURED")
        ck("its peak is right", round(r["peak_deg"]), 30)
        ck("it reaches 90% inside the first 2 s", r["t_reach_s"] < 2.0, True)
        ck("it reports the long hold", r["held_after_s"] > 17.0, True)
        # Rotates steadily the whole way: must NOT be called an early stall.
        steady = []
        for i in range(1000):
            t = i * 0.02
            steady.append(dict({"t": t}, **gv(1.5 * t, 1.5)))
        r2 = prof(steady)
        ck("a steady climb reaches 90% late", r2["t_reach_s"] > 15.0, True)
        ck("and is not called an early stall", r2["held_after_s"] < 2 * r2["t_reach_s"], True)
        ck("a steady climb sustains near its peak", r2["sustained_deg"] > 0.9 * r2["peak_deg"], True)
        ck("a steady climb has no reversals", r2["swings"], 0)
        # An oscillation: swings 0 -> 20 -> 2 -> 20 deg repeatedly, ending low.
        osc = []
        for i in range(1000):
            t = i * 0.02
            osc.append(dict({"t": t}, **gv(11.0 + 9.0 * math.sin(t * 3.0), 27.0)))
        r3 = prof(osc)
        ck("an oscillation is counted in reversals", r3["swings"] >= 4, True)
        ck("an oscillation's peak is not where it ends",
           r3["sustained_deg"] < r3["peak_deg"], True)

    # A dry run's rail is a placeholder, and scoring it as real manufactured a fake pack decline.
    T = [{"lo": 7.4, "hi": 7.4} for _ in range(60)]
    ck("a flat 7.4 rail is DRY", is_dry(T)[0], True)
    ck("DRY says it is the placeholder", "dry-run placeholder" in is_dry(T)[1], True)
    ck("a flat 6.5 rail is also DRY", is_dry([{"lo": 6.5} for _ in range(60)])[0], True)
    ck("a flat rail under MIN_TICKS is not judged", is_dry([{"lo": 7.4}] * 5)[0], False)
    V = [{"lo": 6.5} for _ in range(59)] + [{"lo": 6.4}]
    F = [{"lo": 7.4} for _ in range(300)] + [{"lo": 5.5} for _ in range(276)]
    ck("a two-level fixture is DRY too", is_dry(F)[0], True)
    ck("DRY names the level count", "only 2 distinct values" in is_dry(F)[1], True)
    L = [{"lo": 6.5 - 0.1 * (i % 3)} for i in range(2000)]
    ck("three levels is live (the quietest real run)", is_dry(L)[0], False)

    if verbose:
        print("selftest: %s" % ("all cases pass" if not fails else "%d FAILED" % len(fails)))
        for f in fails:
            print("  - " + f)
    return 0 if not fails else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--all", action="store_true", help="every *_ticks.jsonl in out/huey-alive")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--scan", metavar="DIR",
                    help="summarise every run in DIR (one row per run), for the archive series")
    ap.add_argument("--speed", action="store_true",
                    help="how fast the joints ACTUALLY move, for setting the slew limit")
    ap.add_argument("--buzz", action="store_true",
                    help="is the shaking in the goals we send or the positions that come back?")
    ap.add_argument("--profile", action="store_true",
                    help="body rotation against time: when does the lift stop growing?")
    ap.add_argument("--history", metavar="HOST",
                    help="run --scan on that board over ce-dev and render the series")
    a = ap.parse_args()

    if a.selftest:
        return selftest()
    if a.scan:
        rows = scan_dir(a.scan)
        if a.json:
            print(json.dumps(rows))
        else:
            render_history(rows)
        return 0 if rows else 2
    if a.history:
        rows, why = history_rows(a.history)
        if rows is None:
            print("CANNOT DETERMINE the rail history: %s" % why)
            return 2
        if a.json:
            print(json.dumps(rows, indent=1))
        else:
            render_history(rows)
        return 0
    files = list(a.files)
    if a.all:
        files += [os.path.join(OUT, f) for f in sorted(os.listdir(OUT))
                  if f.endswith("_ticks.jsonl")] if os.path.isdir(OUT) else []
    if not files:
        ap.error("name at least one *_ticks.jsonl, or pass --all")
    if selftest(verbose=False) != 0:
        print("REFUSING to report: the selftest fails, so these verdicts would be the tool's "
              "defect dressed as a measurement of the robot. Run --selftest.")
        return 2

    if a.speed:
        rs = [joint_speed(f) for f in files]
        if a.json:
            print(json.dumps(rs, indent=1))
        else:
            for r in rs:
                render_speed(r)
        return 2 if any(r["verdict"] != "MEASURED" for r in rs) else 0

    if a.buzz:
        rs = [buzz_report(f) for f in files]
        if a.json:
            print(json.dumps(rs, indent=1))
        else:
            for r in rs:
                render_buzz(r)
        return 2 if any(r["verdict"] != "MEASURED" for r in rs) else 0

    if a.profile:
        prof = [rotation_profile(f) for f in files]
        if a.json:
            print(json.dumps(prof, indent=1))
        else:
            for r in prof:
                render_profile(r)
        return 2 if any(r["verdict"] != "MEASURED" for r in prof) else 0

    res = [analyse(f) for f in files]
    if a.json:
        print(json.dumps(res, indent=1))
    else:
        for r in res:
            render(r)
    return 2 if any(r["verdict"] == "CANNOT DETERMINE" for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
