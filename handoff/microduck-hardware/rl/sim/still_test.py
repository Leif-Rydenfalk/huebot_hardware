#!/usr/bin/env python3
"""Hold ONE fixed goal and measure what still shakes.

Asked by foreman/microduck-assembly.34 after the body-rotation score turned out to be mostly
vibration: post one fixed goal (wherever he is lying) at a given torque cap, with NO policy, and
record the gyro buzz and the summed current.

    buzz and current while holding still -> the SERVOS oscillate
    quiet while holding still            -> the shaking came from the POLICY

It runs ON the board, because it needs the daemon on 127.0.0.1:8938 at 50 Hz.

It never invents a number. A tick whose IMU or bus read failed is counted as unread, not averaged
in as zero, and the achieved tick rate is REPORTED rather than assumed -- a loop that only managed
20 Hz cannot see a 25 Hz buzz, and saying "50 Hz" when it ran at 20 would hide exactly that.

Signed foreman/microduck-assembly.34.9.
"""
import argparse
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request

PORT = 8938
CTRL_DT = 0.02


def call(path, payload=None, timeout=3.0):
    url = "http://127.0.0.1:%d%s" % (PORT, path)
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"} if data else {})
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return json.loads(op.open(req, timeout=timeout).read().decode())


# THE REAL SHAPES, read off the live daemon 2026-10-05 11:30, not assumed. The first version of
# this file looked for d["bus"]["rows"] and r["current_ma"] and d["gyro"], and found none of them,
# so every tick came back unread and the run reported CANNOT DETERMINE at 0.3 Hz. That refusal was
# correct and it is the only reason this cost nothing. Third parser this session to match a shape
# nobody had opened; the fixtures below are copied from the actual responses.
#
#   GET  /api/imu    -> {"ok":true,"gyro_lsb":[-101,-95,-56],"gyro_lsb_per_dps":65.5, ...}
#   POST /api/goals  -> {"ok":true,"servos":[{"id":11,"current":47,"load":28,"speed":0, ...}]}

def rows_of(d):
    """Servo rows from either shape, so a daemon change does not silently zero the reading.

    It checks the SHAPE, not just the key name. /api/state carries BOTH a top-level "servos"
    (empty) and the real rows under bus.rows, so a parser that trusted the name alone returned []
    and the run died with "no servo reported a position" on a healthy bus. Measured 2026-10-05."""
    d = d or {}
    for cand in (d.get("servos"), (d.get("bus") or {}).get("rows")):
        if isinstance(cand, list) and cand and isinstance(cand[0], dict) and "id" in cand[0]:
            return cand
    return []


def current_of(row):
    for k in ("current", "current_ma"):
        if row.get(k) is not None:
            return abs(float(row[k]))
    return None


def gyro_deg_s(d):
    """-> |w| in deg/s, or None. The daemon reports raw LSB plus its own scale; multiplying by a
    scale we remembered instead of the one it sent is how a wrong number looks right."""
    d = d or {}
    g = d.get("gyro_lsb")
    per = d.get("gyro_lsb_per_dps")
    if isinstance(g, (list, tuple)) and len(g) == 3 and per:
        return math.sqrt(sum(float(x) ** 2 for x in g)) / float(per)
    g = d.get("gyro") or (d.get("imu") or {}).get("gyro")
    if isinstance(g, (list, tuple)) and len(g) == 3:
        return math.degrees(math.sqrt(sum(float(x) ** 2 for x in g)))
    return None


def summarise(samples, unread, seconds, achieved_hz, cap, held):
    """The verdict, as a pure function so the selftest can drive every branch without a robot."""
    out = {"seconds": seconds, "cap": cap, "ticks": len(samples), "unread_ticks": unread,
           "achieved_hz": round(achieved_hz, 1), "goals_held": held}
    if not samples:
        out["verdict"] = "CANNOT DETERMINE"
        out["why"] = ("not one tick returned both a gyro and a bus reading, so nothing was "
                      "measured. This is not a quiet robot.")
        return out
    gy = sorted(s["gyro_deg_s"] for s in samples if s.get("gyro_deg_s") is not None)
    cur = sorted(s["sum_abs_ma"] for s in samples if s.get("sum_abs_ma") is not None)
    if not gy or not cur:
        out["verdict"] = "CANNOT DETERMINE"
        out["why"] = ("%d ticks carried a gyro and %d carried a current, and the question needs "
                      "both at once." % (len(gy), len(cur)))
        return out
    out["gyro_med_deg_s"] = round(gy[len(gy) // 2], 2)
    out["gyro_p90_deg_s"] = round(gy[int(0.9 * (len(gy) - 1))], 2)
    out["gyro_max_deg_s"] = round(gy[-1], 2)
    out["current_med_ma"] = round(cur[len(cur) // 2])
    out["current_p90_ma"] = round(cur[int(0.9 * (len(cur) - 1))])
    if achieved_hz < 20:
        out["verdict"] = "CANNOT DETERMINE"
        out["why"] = ("the loop only managed %.1f Hz, so it cannot see a buzz faster than %.1f Hz "
                      "and cannot say the robot was quiet." % (achieved_hz, achieved_hz / 2))
        return out
    # The thresholds are the numbers the moving runs produced, so the comparison is like for like.
    noisy = out["gyro_p90_deg_s"] >= 10.0
    pulling = out["current_med_ma"] >= 800
    if noisy and pulling:
        out["verdict"] = "SERVOS OSCILLATE"
        out["why"] = ("holding ONE fixed goal, the gyro still reads %.1f deg/s at p90 and the bus "
                      "still draws %d mA. Nothing was asked to move, so this shaking is the "
                      "servos' own." % (out["gyro_p90_deg_s"], out["current_med_ma"]))
    elif noisy:
        out["verdict"] = "SHAKING WITHOUT DRAWING"
        out["why"] = ("gyro %.1f deg/s at p90 but only %d mA. Something is moving him that is not "
                      "these servos' torque." % (out["gyro_p90_deg_s"], out["current_med_ma"]))
    elif pulling:
        out["verdict"] = "DRAWING WITHOUT SHAKING"
        out["why"] = ("%d mA held against a fixed goal with the gyro quiet at %.1f deg/s. That is "
                      "holding torque, not oscillation." % (out["current_med_ma"],
                                                            out["gyro_p90_deg_s"]))
    else:
        out["verdict"] = "QUIET"
        out["why"] = ("gyro %.1f deg/s at p90 and %d mA while holding one fixed goal. The shaking "
                      "seen during a run did NOT come from the servos."
                      % (out["gyro_p90_deg_s"], out["current_med_ma"]))
    return out


def selftest(verbose=True):
    fails = []

    def ck(name, got, want):
        ok = got == want
        if not ok:
            fails.append("%s: got %r want %r" % (name, got, want))
        if verbose:
            print("  %-46s %s" % (name, "ok" if ok else "FAIL  got %r" % (got,)))

    def s(g, c, n=400):
        return [{"gyro_deg_s": g, "sum_abs_ma": c} for _ in range(n)]

    # The shapes the LIVE daemon actually returns, pasted from it.
    ck("gyro comes from gyro_lsb and the scale IT sent",
       round(gyro_deg_s({"gyro_lsb": [-101, -95, -56], "gyro_lsb_per_dps": 65.5}), 2), 2.28)
    ck("a missing scale is refused, not assumed",
       gyro_deg_s({"gyro_lsb": [-101, -95, -56]}), None)
    ck("no gyro at all -> None", gyro_deg_s({"ok": True}), None)
    ck("servo rows are found under 'servos'",
       len(rows_of({"servos": [{"id": 11, "current": 47}, {"id": 13, "current": -18}]})), 2)
    ck("and still under bus.rows", len(rows_of({"bus": {"rows": [{"id": 11}]}})), 1)
    # /api/state carries an EMPTY top-level "servos" beside the real rows. Trusting the name
    # alone returned [] on a healthy bus and killed the run.
    ck("an empty 'servos' does not hide bus.rows",
       len(rows_of({"servos": [], "bus": {"rows": [{"id": 11, "pos": 582}]}})), 1)
    ck("a non-row list under 'servos' is not taken",
       len(rows_of({"servos": [1, 2, 3], "bus": {"rows": [{"id": 11}]}})), 1)
    ck("neither shape present -> empty", rows_of({"ok": True}), [])
    ck("current is read from 'current'", current_of({"current": -18}), 18.0)
    ck("a row with no current is None, not 0", current_of({"id": 11}), None)

    ck("nothing read -> CANNOT DETERMINE", summarise([], 400, 8, 50, 500, True)["verdict"],
       "CANNOT DETERMINE")
    ck("and it is not called quiet",
       "not a quiet robot" in summarise([], 400, 8, 50, 500, True)["why"], True)
    ck("a slow loop cannot say quiet", summarise(s(1.0, 100), 0, 8, 12, 500, True)["verdict"],
       "CANNOT DETERMINE")
    ck("and it says what it could not have seen",
       "cannot see a buzz faster" in summarise(s(1.0, 100), 0, 8, 12, 500, True)["why"], True)
    ck("quiet and cheap -> QUIET", summarise(s(1.0, 100), 0, 8, 50, 500, True)["verdict"], "QUIET")
    ck("buzzing and drawing -> SERVOS OSCILLATE",
       summarise(s(30.0, 2000), 0, 8, 50, 500, True)["verdict"], "SERVOS OSCILLATE")
    ck("drawing but still -> DRAWING WITHOUT SHAKING",
       summarise(s(1.0, 2000), 0, 8, 50, 500, True)["verdict"], "DRAWING WITHOUT SHAKING")
    ck("buzzing but cheap -> SHAKING WITHOUT DRAWING",
       summarise(s(30.0, 100), 0, 8, 50, 500, True)["verdict"], "SHAKING WITHOUT DRAWING")
    ck("gyro present, current missing -> CANNOT DETERMINE",
       summarise([{"gyro_deg_s": 1.0, "sum_abs_ma": None}] * 400, 0, 8, 50, 500, True)["verdict"],
       "CANNOT DETERMINE")
    ck("unread ticks are reported, not hidden",
       summarise(s(1.0, 100), 37, 8, 50, 500, True)["unread_ticks"], 37)
    if verbose:
        print("selftest: %s" % ("all cases pass" if not fails else "%d FAILED" % len(fails)))
        for f in fails:
            print("  - " + f)
    return 0 if not fails else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seconds", type=float, default=8.0)
    ap.add_argument("--cap", type=int, default=500)
    ap.add_argument("--out", default="out/huey-alive/still01")
    ap.add_argument("--goal-every", type=int, default=12,
                    help="re-post the fixed goal every N ticks. The daemon holds the last goal, "
                         "so posting it every tick spends half the bandwidth on a command that "
                         "has not changed -- which halves the gyro sample rate and with it the "
                         "fastest buzz this test can see.")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if selftest(verbose=False) != 0:
        print("REFUSING to run: the selftest fails, so a verdict would be this tool's defect "
              "dressed as a measurement of the robot. Run --selftest.")
        return 2

    st = call("/api/state")
    rows = rows_of(st)
    goals = {str(r["id"]): r["pos"] for r in rows if r.get("pos") is not None}
    if not goals:
        print(json.dumps({"verdict": "CANNOT DETERMINE",
                          "why": "no servo reported a position, so there is no pose to hold"}))
        return 2
    print("holding %d joints at their CURRENT positions for %.0f s at cap %d"
          % (len(goals), a.seconds, a.cap), flush=True)

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    samples, unread = [], 0
    t0 = time.time()
    tick = 0
    with open(a.out + "_ticks.jsonl", "w") as f:
        while time.time() - t0 < a.seconds:
            tick += 1
            g = cur = load = None
            ms_goals = ms_imu = None
            post = (tick % max(1, a.goal_every) == 1) or a.goal_every <= 1
            try:
                _a = time.time()
                rep = call("/api/goals", {"goals": goals if post else {}, "cap": a.cap})
                ms_goals = round((time.time() - _a) * 1000, 1)
                cs = [c for c in (current_of(r) for r in rows_of(rep)) if c is not None]
                cur = sum(cs) if cs else None
                lds = [abs(float(r["load"])) for r in rows_of(rep) if r.get("load") is not None]
                load = max(lds) if lds else None
            except Exception:                              # noqa: BLE001
                pass
            try:
                _a = time.time()
                g = gyro_deg_s(call("/api/imu"))
                ms_imu = round((time.time() - _a) * 1000, 1)
            except Exception:                              # noqa: BLE001
                pass
            if g is None or cur is None:
                unread += 1
            else:
                samples.append({"gyro_deg_s": g, "sum_abs_ma": cur, "max_load": load})
            # Where the tick actually went. Without this the only symptom of a slow transport is a
            # low achieved_hz, which says the loop was slow but not WHICH call was slow -- and the
            # verdict floor then refuses with no way to act on the refusal.
            f.write(json.dumps({"t": round(time.time() - t0, 3), "gyro_deg_s": g,
                                "sum_abs_ma": cur, "max_load": load,
                                "ms_goals": ms_goals, "ms_imu": ms_imu, "posted": post}) + "\n")
            nxt = t0 + tick * CTRL_DT
            if nxt > time.time():
                time.sleep(nxt - time.time())
    dur = time.time() - t0
    res = summarise(samples, unread, round(dur, 1), tick / dur if dur else 0.0, a.cap, True)
    with open(a.out + "_report.json", "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res), flush=True)
    return 0 if res["verdict"] != "CANNOT DETERMINE" else 2


if __name__ == "__main__":
    sys.exit(main())
