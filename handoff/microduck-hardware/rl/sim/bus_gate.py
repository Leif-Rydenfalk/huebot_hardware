#!/usr/bin/env python3
"""Wait until Huey's servo bus is healthy ENOUGH TO RUN ON, or say exactly why it never was.

    python3 sim/bus_gate.py --host huey                  # block until healthy, exit 0
    python3 sim/bus_gate.py --host huey --once           # one check, print the line, exit
    python3 sim/bus_gate.py --selftest                   # prove the gate can go both ways

WHY. A run on a wedged bus is a run you throw away, and it does not fail loudly -- it comes back
as the ROBOT having done nothing. One was already lost that way on 2026-10-05 (knee1248: bus_hz
0.3, 445 of 446 slow ticks, write_fails 7, went limp), and it was scored as a null result before
anyone looked at the bus. So the bus is checked before the robot is driven, by a thing that can
say no.

WHAT COUNTS AS HEALTHY, and why it is not just `ok`:

  ok == true                 the daemon's own verdict
  fail_streak == 0           no call is currently failing
  stalls did not increase    across the whole streak. This is the one that matters: a daemon that
                             restarts the MCU app flips `ok` true for a few seconds between
                             wedges, so a single green check proves nothing. Requiring N
                             consecutive checks with no NEW stall is what distinguishes recovered
                             from mid-bounce.

It refuses rather than guesses. Health that cannot be read at all is CANNOT DETERMINE and exits 2,
because "I could not reach the daemon" is not "the bus is broken" and must not be recorded as one.

Signed foreman/microduck-assembly.34.9.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CE_DEV = os.path.expanduser("~/.local/bin/ce-dev")
PORT = 8938


def fetch(host, port=PORT, timeout=12):
    """The daemon's health, or (None, why). Never invents a verdict it could not read."""
    url = "http://127.0.0.1:%d/api/health" % port
    try:
        if host:
            p = subprocess.run([CE_DEV, "--lan", host, "curl -s -m 10 " + url],
                               capture_output=True, text=True, timeout=timeout)
            body = p.stdout
        else:
            import urllib.request
            op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            body = op.open(url, timeout=timeout).read().decode()
    except Exception as e:                                 # noqa: BLE001
        return None, "could not reach the daemon: %s" % e
    body = body.strip()
    if not body:
        return None, "the daemon answered with nothing"
    try:
        return json.loads(body), None
    except Exception as e:                                 # noqa: BLE001
        return None, "the daemon's health is not JSON (%s): %.120s" % (e, body)


def judge(h, stalls_at_streak_start):
    """One check's verdict. Pure, so the selftest can drive it without a robot."""
    if h is None:
        return "UNREADABLE", "health could not be read"
    ok = h.get("ok")
    fs = h.get("fail_streak")
    st = h.get("stalls")
    if ok is not True:
        return "UNHEALTHY", (h.get("why") or "the daemon says ok is %r" % (ok,))
    if fs:
        return "UNHEALTHY", "fail_streak is %s, so a call is failing right now" % fs
    if stalls_at_streak_start is not None and st is not None and st > stalls_at_streak_start:
        return "BOUNCED", ("a NEW stall landed during the streak (%s, was %s), so this is a daemon "
                           "between wedges and not a recovered bus"
                           % (st, stalls_at_streak_start))
    return "HEALTHY", ""


def line(i, h, verdict, why):
    bits = ["%s check %-3d %-10s" % (time.strftime("%H:%M:%S"), i, verdict)]
    if h:
        bits.append("ok=%-5s fail_streak=%-3s stalls=%-3s hz=%-5s up_s=%-6s timeouts=%s"
                    % (h.get("ok"), h.get("fail_streak"), h.get("stalls"),
                       round(h.get("hz") or 0, 1), h.get("up_s"), h.get("timeouts")))
    if why:
        bits.append("| " + str(why)[:160])
    return "  ".join(bits)


def selftest(verbose=True):
    """Prove the gate can say yes AND no. A gate that can only say yes is a decoration."""
    fails = []

    def ck(name, got, want):
        if got != want:
            fails.append("%s: got %r, wanted %r" % (name, got, want))
        if verbose:
            print("  %-42s %s" % (name, "ok" if got == want else "FAIL  got %r" % (got,)))

    good = {"ok": True, "fail_streak": 0, "stalls": 2, "hz": 48.0, "up_s": 900}
    ck("a healthy daemon passes", judge(good, 2)[0], "HEALTHY")
    ck("ok false is refused", judge(dict(good, ok=False), 2)[0], "UNHEALTHY")
    ck("ok missing is refused", judge({"fail_streak": 0, "stalls": 2}, 2)[0], "UNHEALTHY")
    ck("a failing call is refused", judge(dict(good, fail_streak=5), 2)[0], "UNHEALTHY")
    ck("unreadable health is its own state", judge(None, 2)[0], "UNREADABLE")
    ck("a NEW stall breaks the streak", judge(dict(good, stalls=3), 2)[0], "BOUNCED")
    ck("an OLD stall does not", judge(dict(good, stalls=2), 2)[0], "HEALTHY")
    ck("first check has no stall baseline", judge(good, None)[0], "HEALTHY")
    ck("the refusal carries the daemon's why",
       "RPC thread" in judge({"ok": False, "why": "the MCU's RPC thread is WEDGED"}, 2)[1], True)

    # The streak itself: six healthy checks with a stall in the middle must NOT pass.
    seq = [good, good, dict(good, stalls=3), good, good, good, good, good]
    streak, base, passed = 0, None, False
    for h in seq:
        v, _ = judge(h, base)
        if v == "HEALTHY":
            if streak == 0:
                base = h.get("stalls")
            streak += 1
        else:
            streak, base = 0, None
        if streak >= 6:
            passed = True
            break
    ck("a stall mid-streak resets the count", passed, False)
    seq = [good] * 6
    streak, base, passed = 0, None, False
    for h in seq:
        v, _ = judge(h, base)
        if v == "HEALTHY":
            if streak == 0:
                base = h.get("stalls")
            streak += 1
        else:
            streak, base = 0, None
        if streak >= 6:
            passed = True
    ck("six clean checks do pass", passed, True)

    if verbose:
        print("selftest: %s" % ("all cases pass" if not fails else "%d FAILED" % len(fails)))
        for f in fails:
            print("  - " + f)
    return 0 if not fails else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default=None, help="ce-dev device; omit when running on the board")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--checks", type=int, default=6, help="consecutive healthy checks required")
    ap.add_argument("--every", type=float, default=30.0, help="seconds between checks")
    ap.add_argument("--max-minutes", type=float, default=40.0)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()
    if selftest(verbose=False) != 0:
        print("REFUSING to gate: the selftest fails, so this gate cannot be trusted to say no.")
        return 2

    deadline = time.time() + a.max_minutes * 60
    streak, base, i, unreadable, last = 0, None, 0, 0, None
    while time.time() < deadline:
        i += 1
        h, why = fetch(a.host, a.port)
        verdict, vwhy = judge(h, base)
        print(line(i, h, verdict, vwhy or why), flush=True)
        last = h
        if verdict == "UNREADABLE":
            unreadable += 1
            streak, base = 0, None
        elif verdict == "HEALTHY":
            if streak == 0:
                base = h.get("stalls")
            streak += 1
            if streak >= a.checks:
                print("\nBUS HEALTHY: %d consecutive checks, no new stall, hz %.1f. Safe to run."
                      % (streak, h.get("hz") or 0), flush=True)
                return 0
        else:
            streak, base = 0, None
        if a.once:
            return 0 if verdict == "HEALTHY" else (2 if verdict == "UNREADABLE" else 1)
        time.sleep(a.every)

    if unreadable == i:
        print("\nCANNOT DETERMINE: health was unreadable on all %d checks. That is not the same as "
              "a broken bus and must not be recorded as one." % i, flush=True)
        return 2
    print("\nNOT HEALTHY after %.0f minutes and %d checks. Last: %s"
          % (a.max_minutes, i, json.dumps({k: (last or {}).get(k)
                                           for k in ("ok", "fail_streak", "stalls", "hz", "why")})),
          flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
