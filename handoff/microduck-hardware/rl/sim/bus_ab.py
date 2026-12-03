#!/usr/bin/env python3
"""bus_ab.py -- does the between-segment probe burst change how often the bus falls over?

Two arms of equal WALL time, not equal segment count, because segments die at wildly different
lengths (94, 1011 and 1581 ticks in one night) and a rate per minute is what the question needs.
Arm A runs the keep-moving loop with no probe; arm B runs it with the probe. The daemon's own
counters are read at the start and end of each arm and differenced.

Two things this refuses to do, both learned the hard way on 2026-10-05:

1. **It will not start measuring on a young daemon.** foreman/microduck-assembly.34.5 built a wedge
   detector that fired on "stalls=0 wedges=0 timeouts=0" -- it had caught its own daemon starting
   up, because this daemon spends its first half-minute reading ok=false with a stall already
   counted, and only reaches ok=true at about 34 s. An instrument that cannot tell startup from the
   fault will dutifully find the fault. So T0 waits for up_s past --settle-s AND ok=true.

2. **It will not report a difference its counts cannot support.** Stalls arrive at roughly 0.22 a
   minute, so a twelve-minute arm sees about three, and three against three decides nothing. The
   headline is TIMEOUTS, which arrive at about 9.7 a minute -- a hundred-odd per arm, enough to see
   a fifth of a difference. Every rate is printed with its own sqrt(n) uncertainty and any
   comparison the counts cannot support comes back CANNOT DETERMINE, by name.

    python3 sim/bus_ab.py --arm-min 12          # the pair, about 25 minutes
    python3 sim/bus_ab.py --selftest            # the arithmetic and the refusals, no bus

Signed: foreman/microduck-assembly.34.9.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "out", "huey-alive")
HEALTH = "http://192.168.1.115:8938/api/health"
FIELDS = ("timeouts", "stalls", "router_wedges", "recovers", "low_volt_events")


def health(timeout=15):
    """The daemon's counters, with the Mac's proxy out of the way -- 192.168.1.115 is not in
    NO_PROXY here, and the proxy answers an empty-bodied 503 that looks like the board being down."""
    try:
        return json.load(urllib.request.build_opener(urllib.request.ProxyHandler({}))
                         .open(HEALTH, timeout=timeout))
    except Exception as e:                            # noqa: BLE001
        return {"_why": repr(e)}


def say(**kw):
    print(json.dumps(kw), flush=True)


def wait_settled(settle_s, patience_s=240):
    """-> the first health reading taken on a daemon that is past its startup, or None.

    A young daemon reads ok=false with a stall already counted and recovers at about 34 s. Starting
    a window inside that puts the startup's own stall in arm A and not in arm B.
    """
    t_end = time.time() + patience_s
    while time.time() < t_end:
        h = health()
        if h.get("up_s", 0) >= settle_s and h.get("ok"):
            return h
        time.sleep(5)
    return None


def rate(n, minutes):
    """-> (per minute, its 1-sigma). Counting noise on a count is sqrt(count); that is the whole
    reason a three-event arm cannot answer anything."""
    if minutes <= 0:
        return None, None
    return n / minutes, math.sqrt(max(n, 0)) / minutes


def compare(a, b, field, mins_a, mins_b):
    """-> (verdict, line). CANNOT DETERMINE whenever the counts cannot support a call."""
    na, nb = a.get(field, 0), b.get(field, 0)
    ra, sa = rate(na, mins_a)
    rb, sb = rate(nb, mins_b)
    if ra is None or rb is None:
        return "CANNOT DETERMINE", "%s: an arm had no time in it" % field
    sig = math.sqrt(sa * sa + sb * sb)
    d = rb - ra
    line = ("%-16s off %5.2f/min (n=%d)   on %5.2f/min (n=%d)   diff %+6.2f +- %.2f"
            % (field, ra, na, rb, nb, d, sig))
    if na + nb < 10:
        return "CANNOT DETERMINE", line + "   <- %d events in total; this cannot answer anything" % (na + nb)
    if abs(d) <= sig:
        return "NO DIFFERENCE", line + "   <- inside the counting noise"
    if abs(d) <= 2 * sig:
        return "CANNOT DETERMINE", line + "   <- between one and two sigma; suggestive, not a result"
    return "DIFFERENT", line + "   <- past two sigma"


def delta(h0, h1):
    """-> the counter deltas between two health readings, or a refusal naming why there are none."""
    if "_why" in h1:
        return {"refused": "the daemon did not answer at the end of the arm: %s" % h1["_why"]}
    if h1.get("up_s", 0) < h0.get("up_s", 0):
        return {"refused": "the daemon RESTARTED inside this arm -- uptime went %d -> %d and every "
                           "counter reset, so there is no delta. Nothing is reported from a window "
                           "someone else moved." % (h0.get("up_s", 0), h1.get("up_s", 0))}
    d = {k: h1.get(k, 0) - h0.get(k, 0) for k in FIELDS}
    if any(d[k] < 0 for k in FIELDS):
        return {"refused": "a counter went BACKWARDS without the uptime doing so (%s); this daemon "
                           "is not the one the window started on"
                           % {k: d[k] for k in FIELDS if d[k] < 0}}
    d["minutes"] = (h1["up_s"] - h0["up_s"]) / 60.0
    d["up_s"] = [h0["up_s"], h1["up_s"]]
    return d


def arm(name, probe, minutes, a):
    """Run the loop one way for `minutes` of wall time -> the counter deltas, or a refusal."""
    cmd = [sys.executable, "-u", os.path.join(HERE, "huey_keep_moving.py"),
           "--segments", "0", "--segment", "600", "--clip-s", "60", "--cap", str(a.cap),
           "--name", name]
    for sid in (a.probe_ids if probe else []):
        cmd += ["--probe", str(sid)]
    log = open(os.path.join(OUT, "bus-ab-%s.console" % name), "w")
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=os.path.dirname(HERE))
    try:
        h0 = wait_settled(a.settle_s)
        if h0 is None:
            return {"refused": "the daemon never reached ok=true past %d s of uptime, so there was "
                               "no settled baseline to measure from" % a.settle_s}
        say(what="arm started", arm=name, probe=probe, up_s=h0["up_s"],
            t0={k: h0.get(k) for k in FIELDS})
        t_end = time.time() + minutes * 60
        while time.time() < t_end:
            time.sleep(10)
        return delta(h0, health())
    finally:
        p.terminate()
        try:
            p.wait(timeout=30)
        except Exception:                             # noqa: BLE001
            p.kill()
        subprocess.run(["ce-dev", "--lan", "huey", "pkill -9 -f huey_alive_board"],
                       capture_output=True, timeout=120)
        log.close()


def selftest():
    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    r, s = rate(100, 10.0)
    ck("a rate is the count over the minutes", abs(r - 10.0) < 1e-9, "got %s" % r)
    ck("its uncertainty is sqrt(count) over the minutes", abs(s - 1.0) < 1e-9, "got %s" % s)

    v, line = compare({"timeouts": 2}, {"timeouts": 3}, "timeouts", 10, 10)
    ck("a handful of events answers nothing", v == "CANNOT DETERMINE", line)

    v, _ = compare({"timeouts": 100}, {"timeouts": 104}, "timeouts", 10, 10)
    ck("a difference inside the counting noise is NO DIFFERENCE", v == "NO DIFFERENCE", v)

    v, _ = compare({"timeouts": 100}, {"timeouts": 115}, "timeouts", 10, 10)
    ck("one to two sigma is CANNOT DETERMINE, not a result", v == "CANNOT DETERMINE", v)

    v, _ = compare({"timeouts": 100}, {"timeouts": 200}, "timeouts", 10, 10)
    ck("a doubling past two sigma is DIFFERENT", v == "DIFFERENT", v)

    # The refusal that matters most, and the one that actually bit tonight: a restart inside an arm.
    # The first version of this check asserted `"RESTARTED" in arm.__doc__ or True`, which cannot
    # fail. A check that cannot fail is a decoration, and it was in a file whose whole subject is
    # instruments that find what they were built to find.
    d = delta({"up_s": 2474, "timeouts": 347}, {"up_s": 11, "timeouts": 0})
    ck("a restart inside an arm is refused, not differenced",
       "refused" in d and "RESTARTED" in d["refused"], "got %s" % d)

    d = delta({"up_s": 100, "timeouts": 50}, {"up_s": 800, "timeouts": 40})
    ck("a counter going backwards without the uptime is refused too",
       "refused" in d and "BACKWARDS" in d["refused"], "got %s" % d)

    d = delta({"up_s": 100, "timeouts": 50, "stalls": 2},
              {"up_s": 820, "timeouts": 170, "stalls": 5})
    ck("a clean pair differences to counts and minutes",
       d.get("timeouts") == 120 and d.get("stalls") == 3 and abs(d["minutes"] - 12.0) < 1e-9,
       "got %s" % d)

    d = delta({"up_s": 100}, {"_why": "TimeoutError()"})
    ck("a daemon that does not answer at the end is refused",
       "refused" in d and "did not answer" in d["refused"], "got %s" % d)
    for name, ok, detail in checks:
        print("%-4s %s%s" % ("ok" if ok else "FAIL", name, "" if ok else "   <- " + detail))
    n = sum(1 for _, ok, _ in checks if ok)
    print("\n%d/%d" % (n, len(checks)))
    return 0 if n == len(checks) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm-min", type=float, default=12.0, help="wall minutes per arm")
    ap.add_argument("--cap", type=int, default=700)
    ap.add_argument("--probe-ids", type=int, nargs="*", default=[13, 112, 23])
    ap.add_argument("--settle-s", type=float, default=60.0,
                    help="how much daemon uptime must be behind us before T0 is taken. This "
                         "daemon reads ok=false with a stall already counted for its first half "
                         "minute, which is a startup that looks exactly like the fault")
    ap.add_argument("--name", default="ab")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    os.makedirs(OUT, exist_ok=True)
    say(what="bus A/B starting", arm_minutes=a.arm_min, probe_ids=a.probe_ids,
        note="timeouts are the headline because stalls are too rare to answer in one arm")

    off = arm(a.name + "off", False, a.arm_min, a)
    say(what="arm finished", arm="probe OFF", **{k: off.get(k) for k in list(FIELDS) + ["minutes", "refused"]})
    on = arm(a.name + "on", True, a.arm_min, a)
    say(what="arm finished", arm="probe ON", **{k: on.get(k) for k in list(FIELDS) + ["minutes", "refused"]})

    out = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "off": off, "on": on, "rows": []}
    if off.get("refused") or on.get("refused"):
        out["verdict"] = "CANNOT DETERMINE"
        out["why"] = "off: %s | on: %s" % (off.get("refused", "ok"), on.get("refused", "ok"))
        print("\nCANNOT DETERMINE: %s" % out["why"])
    else:
        print()
        worst = "NO DIFFERENCE"
        for f in FIELDS:
            v, line = compare(off, on, f, off["minutes"], on["minutes"])
            print("%-18s %s" % (v, line))
            out["rows"].append({"field": f, "verdict": v, "line": line})
            if f == "timeouts":
                worst = v
        out["verdict"] = worst
        print("\nHeadline (timeouts): %s" % worst)
    with open(os.path.join(OUT, "bus-ab.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("written to %s" % os.path.join(OUT, "bus-ab.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
