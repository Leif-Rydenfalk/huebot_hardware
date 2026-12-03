#!/usr/bin/env python3
"""roulade_probe.py -- can roulade lift Huey when nothing is throttling it?

Every roulade attempt on 2026-10-05 was throttled twice and neither throttle was visible from the
other side:

  1. our own voltage-slow rule scaled it to 35 % whenever the pack sagged, which is exactly when
     it was trying to lift. Measured six for six in alivefinal: every roulade switch sat at
     4.5-5.0 V and every velstand switch at 6.6-6.7 V, same cap, same pack, minutes apart.
  2. the servo daemon's own V_MIN stop cut torque on every raw caller after two ticks under 5.5 V
     (foreman/microduck-assembly.34.5). Roulade holds 4.5-5.0 V for about eleven seconds, so this
     fired under every attempt and left no trace except servos going quiet.

So whether roulade can lift this robot has never been tested. This runs it bounded and measures the
three things that decide it, rather than watching and forming an impression:

    rail minimum per attempt          -- how far down it actually pulls
    torque enable read back after     -- whether anything cut it, and which joints
    the camera frame at the end       -- the only thing allowed to say he stood

.34 approved three attempts of eight seconds, cap 700, on camera, with the 55 C and 8.4 V stops
kept, and the slowdown put back afterwards. This script does not remove any stop by itself: it
passes --no-sag-slow to huey_alive_board, which removes the SLOWING and nothing else.

    python3 sim/roulade_probe.py --dry-run        # rehearse: no bus, no camera
    python3 sim/roulade_probe.py                  # the real thing, 3 x 8 s

Exit 0 when all three attempts ran and were measured, 1 when an attempt could not be run, 2 when
something could not be measured. A refusal to measure is never reported as a result.

Signed: foreman/microduck-assembly.34.9.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

BOARD = "192.168.1.115"
DAEMON = "http://%s:8938" % BOARD
LEG = "/home/arduino/microduck-leg"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "out", "huey-alive")

# Direct, never through this Mac's HTTP proxy: 192.168.1.115 is not in NO_PROXY, and the proxy
# answers a LAN address with an empty-bodied 503 that reads exactly like a dead daemon.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

sys.path.insert(0, "/Users/leifrydenfalk/dev/servo-bus-control/tools")
import fte  # noqa: E402

# fte defaults to loopback, which is right when it runs ON the board and silently wrong from here:
# every read comes back "Connection refused", which this tool reports as unread rather than as
# torque off. Point it at the board once, out loud.
fte.DAEMON = DAEMON

# The seven joints the policy map actually drives. 112 and 13 are still out of the map, and 121 has
# no zero, so a torque read-back over all sixteen would mix "nothing cut it" with "we never set it".
MAPPED = [11, 14, 21, 22, 23, 24, 120]


def board(cmd, timeout=120):
    """Run a command on the board. -> (rc, stdout+stderr)."""
    p = subprocess.run(["ce-dev", "--lan", "huey", cmd], capture_output=True, text=True,
                       timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def get(path, timeout=8):
    try:
        return json.load(_OPENER.open(DAEMON + path, timeout=timeout))
    except Exception as e:                            # noqa: BLE001
        return {"ok": False, "why": "%r" % e}


REG_TORQUE_ENABLE = 40        # 1 byte: 1 = holding, 0 = limp


def torque_on():
    """-> (list of mapped ids reading torque ON, why) or (None, why) if it could not be read.

    There is no /api/roster on this daemon -- measured, it answers "no such path", and the health
    route reports `servos` as a COUNT (16) rather than a list, which would have read as a perfectly
    plausible empty torque set if taken at face value. So the state is read where it actually
    lives: register 40 on each servo, through the raw door, with cap 0 because this is a read-only
    tool and fte refuses motion writes at cap 0 by name.
    """
    try:
        bus = fte.Bus(0, "foreman/microduck-assembly.34.9 roulade_probe")
    except Exception as e:                            # noqa: BLE001
        return None, "could not open the raw door: %r" % e
    on, unread = [], []
    for i in MAPPED:
        try:
            # batch returns (replies, clamped) -- [0] is the LIST, [0][0] is this frame's reply.
            replies, _clamped = bus.batch([fte.read_pkt(i, REG_TORQUE_ENABLE, 1)])
            v = fte.Bus.payload(bytes(replies[0]), i, 1)
        except Exception as e:                        # noqa: BLE001
            unread.append((i, "%r" % e))
            continue
        if v is None:
            unread.append((i, "no reply or a reply that failed its checksum"))
        elif v[0]:
            on.append(i)
    if unread:
        # A servo that did not answer is NOT a servo with torque off. Saying so is the whole point:
        # tonight was lost to exactly this conflation, in the other direction.
        return None, "%d of %d joints did not answer a torque read: %s" % (
            len(unread), len(MAPPED), unread[:3])
    return sorted(on), ""


def rail():
    """-> (ok, why). The health route carries no voltage, so this only says the bus is turning."""
    h = get("/api/health")
    return bool(h.get("ok")) and (h.get("hz") or 0) >= 20, (
        "hz %s ok %s why %s" % (h.get("hz"), h.get("ok"), h.get("why") or h.get("last_error") or ""))


def attempt(n, args):
    """One bounded roulade attempt. -> dict of what was measured."""
    name = "%s%d" % (args.name, n)
    rec = {"attempt": n, "name": name, "cap": args.cap, "seconds": args.seconds}

    before, why = torque_on()
    rec["torque_before"] = before
    if before is None:
        rec["torque_before_why"] = why

    cmd = ("cd %s && PYTHONPATH=py timeout %d python3 -u sim/huey_alive_board.py "
           "--send --i-have-the-bus --imu daemon --seconds %s --cap %d --only-net getup_b "
           "--no-sag-slow --name %s > out/huey-alive/%s.console 2>&1; echo RC=$?"
           % (LEG, int(args.seconds) + 60, args.seconds, args.cap, name, name))
    if args.dry_run:
        cmd = cmd.replace("--send --i-have-the-bus --imu daemon", "--dry-run --imu shadow")
    t0 = time.time()
    rc, out = board(cmd, timeout=int(args.seconds) + 120)
    rec["wall_s"] = round(time.time() - t0, 1)
    rec["rc"] = rc

    rc2, body = board("cd %s && cat out/huey-alive/%s.console" % (LEG, name))
    lines = [l for l in body.splitlines() if l.strip().startswith("{")]
    rec["volt_min"] = None
    for l in lines:
        try:
            d = json.loads(l)
        except Exception:                             # noqa: BLE001
            continue
        if d.get("volt_min") is not None:
            v = d["volt_min"]
            rec["volt_min"] = v if rec["volt_min"] is None else min(rec["volt_min"], v)
    rec["console_tail"] = lines[-1][:300] if lines else body[-300:]

    # The run's summary is pretty-printed over many lines, so scanning the console line by line
    # silently found nothing and the first dry run reported "0 of 2 attempts ran" for two attempts
    # that had both run perfectly. The run writes its own report file; read that instead of
    # re-deriving it from a log shape that was never promised.
    rc3, rep = board("cd %s && cat out/huey-alive/%s_report.json" % (LEG, name))
    try:
        d = json.loads(rep)
        rec["ended"], rec["went_limp"] = d.get("ended"), d.get("went_limp")
        rec["ticks"], rec["policy_seconds"] = d.get("ticks"), d.get("seconds")
        rec["state_seconds"] = d.get("state_seconds")
    except Exception as e:                            # noqa: BLE001
        rec["report_why"] = "could not read %s_report.json: %r" % (name, e)

    after, why = torque_on()
    rec["torque_after"] = after
    if after is None:
        rec["torque_after_why"] = why
    elif before:
        rec["torque_lost"] = sorted(set(before) - set(after))
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--seconds", type=float, default=8.0)
    ap.add_argument("--cap", type=int, default=700)
    ap.add_argument("--name", default="roulade")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if not a.dry_run:
        ok, why = rail()
        if not ok:
            print("CANNOT DETERMINE: the daemon is not turning, so nothing was run (%s)" % why)
            return 2
        print(json.dumps({"what": "starting", "bus": why, "tries": a.tries,
                          "seconds_each": a.seconds, "cap": a.cap,
                          "note": "roulade only, no sag-slow; the 55 C and 8.4 V stops are kept"}))

    recs = []
    for n in range(1, a.tries + 1):
        r = attempt(n, a)
        recs.append(r)
        print(json.dumps(r), flush=True)

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, a.name + "_probe.json")
    json.dump(recs, open(path, "w"), indent=1)

    ran = [r for r in recs if r.get("ticks")]
    vmins = [r["volt_min"] for r in recs if r.get("volt_min") is not None]
    lost = [r for r in recs if r.get("torque_lost")]
    unread = [r for r in recs if r.get("torque_after") is None]
    print("\n%d of %d attempts ran. rail min across them: %s"
          % (len(ran), a.tries, ("%.1f V" % min(vmins)) if vmins else "NOT MEASURED"))
    print("torque lost during: %s" % ([r["attempt"] for r in lost] or "none"))
    print("written: %s" % path)
    print("\nWhether the torso left the floor is NOT in this file. Only a camera frame says that, "
          "and it has to be looked at.")
    if unread:
        print("CANNOT DETERMINE on %d attempt(s): torque could not be read back (%s)"
              % (len(unread), unread[0].get("torque_after_why")))
        return 2
    if len(ran) < a.tries:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
