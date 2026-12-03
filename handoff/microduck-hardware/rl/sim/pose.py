#!/usr/bin/env python3
"""Put named joints at named angles and HOLD them, so a pose can be photographed and checked.

Why this exists: every calibration question on this robot ends in "drive it there and look at it" --
is 112's mirrored zero right, are the two legs symmetric, does this joint reach where the net will
ask it to -- and until 2026-10-05 the only way to drive a joint was to run a NEURAL NET at it and
hope the pose it chose was the one you wanted. `find_stops.py` can move one servo but only in a
search; `huey_alive_board.py` moves all of them but only under a policy. Neither can answer "put the
right hip pitch at 25 degrees and keep it there while I take a picture."

It drives through the same LegMap the policy uses, so an angle here means the same thing an angle
means to the net: the calibrated sign, zero_count and hand_range_counts all apply, and a joint the
calib refuses to map is refused here too. A pose that pose.py cannot reach is a pose the policy
cannot reach either, and that is the point.

    sim/pose.py --i-have-the-bus --set right_hip_pitch=25,left_hip_pitch=25 --hold 6
    sim/pose.py --i-have-the-bus --set all=0 --hold 6 --cap 300      # home, both legs
    sim/pose.py --list                                               # what can be driven, and where it is

Angles are DEGREES, measured from each joint's calibrated zero, positive in the joint's own sign
convention -- so the same number on a left and a right joint is the MIRRORED pose, not the parallel
one. That is what makes it a mirror check.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unoq_leg_real as UL        # noqa: E402

DEG = np.pi / 180.0
SETTLE_TICKS = 25                 # ticks held at the target before the read-back is believed (0.5 s)
CTRL_DT = 0.02


def through_stall(what, fn, tries=20, wait=0.2):
    """The daemon soft-recovers a wedged MCU in 1 to 3 s. Dying inside that window drops the robot."""
    last = None
    for k in range(tries):
        try:
            return fn()
        except RuntimeError as e:
            last = e
            print(json.dumps({"what": "waiting out a bus stall", "during": what,
                              "attempt": k + 1, "of": tries, "why": str(e)}), flush=True)
            time.sleep(wait)
    raise SystemExit("%s never got through: %s" % (what, last))


def parse_set(txt, names):
    """'right_hip_pitch=25,left_knee=-10' or 'all=0' -> {joint index: degrees}."""
    out = {}
    for piece in txt.split(","):
        piece = piece.strip()
        if not piece:
            continue
        if "=" not in piece:
            raise SystemExit("--set wants name=degrees, got %r" % piece)
        k, v = piece.split("=", 1)
        k, v = k.strip(), float(v)
        if k == "all":
            for i in range(len(names)):
                out[i] = v
            continue
        matches = [i for i, n in enumerate(names) if n == k]
        if not matches:
            near = [n for n in names if k in n]
            raise SystemExit("no joint called %r. joints: %s%s"
                             % (k, ", ".join(names), ("  did you mean: %s" % ", ".join(near)) if near else ""))
        out[matches[0]] = v
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="", help="name=degrees,... from each joint's calibrated zero; 'all=0' is home")
    ap.add_argument("--joints", default="all")
    ap.add_argument("--sample-every", type=float, default=0.0, metavar="SECONDS",
                    help="during the hold, emit a full read-back this often, so the rail and the "
                         "loads come back as a series rather than one end-of-hold tick. 0 = off.")
    ap.add_argument("--cap", type=int, default=300, help="torque limit; 500 is the pack's measured ceiling")
    ap.add_argument("--hold", type=float, default=5.0, help="seconds to hold the pose after reaching it")
    ap.add_argument("--ramp", type=float, default=2.0, help="seconds spent travelling there")
    ap.add_argument("--list", action="store_true", help="print the drivable joints and where they are now, then exit")
    ap.add_argument("--i-have-the-bus", action="store_true")
    ap.add_argument("--release", action="store_true", help="turn torque off at the end instead of holding")
    a = ap.parse_args()

    UL.set_joints(a.joints)
    calib = UL.load_calib()
    lm = UL.LegMap(calib)
    if not lm.j:
        raise SystemExit("no joint has both an id and a zero_count: run scan + calib first")
    names = [n for _, n, _ in lm.j]
    if not a.list and not a.set:
        raise SystemExit("nothing to do: give --set, or --list to see what is drivable")
    if not a.i_have_the_bus:
        raise SystemExit("this moves servos: pass --i-have-the-bus. Two bus masters is how servos get renumbered.")

    tr = UL.DaemonTransport(cap=0 if a.list else a.cap, who="pose")
    bus = UL.LegBus(tr, lm.ids)
    tel, _ = through_stall("reading where he is", bus.tick)
    missing = [i for i in lm.ids if tel.get(i) is None]
    if missing:
        raise SystemExit("servo ids %s do not answer; torque left off" % missing)

    def report():
        t, _ = through_stall("reading back", bus.tick)
        rows = []
        for i, n, c in lm.j:
            r = t.get(c["id"])
            pos = None if not r else r["pos"]
            deg = None if pos is None else round(c["sign"] * (pos - c["zero_count"]) / UL.COUNTS_PER_RAD / DEG, 1)
            # load (reg 60) is how hard the servo is actually pushing, as a signed duty cycle in
            # thousandths, already decoded by load10() in unoq_leg_real. Without it a joint that
            # stops short reads exactly like a joint that was never asked to move: the position
            # tells you it did not arrive and only the load tells you whether it tried. It is also
            # the only way to see what the torque limit (reg 48) does to the OUTPUT rather than to
            # the register -- a servo pinned at its limit reports |load| sitting on that number.
            # Current, reg 69, 2 bytes, read-only, 6.5 mA per unit, the vendor's own table: "maximum
            # measurable current is 500 * 6.5 mA = 3250 mA". unoq_leg_real already reads it on the
            # telemetry tick -- it was simply never reported. mA is the MAGNITUDE: the register's
            # direction convention is not documented and I am not going to invent one.
            #
            # AT 500 the register is RAILED, not reading. Measured 2026-10-05: left_hip_pitch sat on
            # exactly 500 counts for every sample of a probe, which is the ceiling the vendor states,
            # so the true current is "3250 mA or more" and nothing narrower. A guard written as
            # `> 500` let that through as a measurement; the ceiling itself has to be suspect, which
            # is the difference between a reading and the instrument running out of room.
            cur = None if not r else r.get("current")
            mA = None if cur is None else round(abs(cur) * 6.5, 1)
            rows.append({"joint": n, "id": c["id"], "zero_count": c["zero_count"], "pos": pos, "deg": deg,
                         "load": None if not r else r.get("load"),
                         "current": cur, "mA": mA,
                         "mA_suspect": None if cur is None else bool(abs(cur) >= 500),
                         "volt": None if not r else r.get("volt"),
                         "temp": None if not r else r.get("temp"),
                         "range": c.get("hand_range_counts"), "held": bool(c.get("hold"))})
        return rows

    if a.list:
        print(json.dumps({"what": "drivable joints", "n": len(lm.j), "where": report()}, indent=1), flush=True)
        return 0

    want = parse_set(a.set, names)
    # q is in the net's joint space: q0(i, c) is "this joint at its calibrated zero".
    q = np.zeros(lm.n)
    for i, _, c in lm.j:
        q[i] = lm.q0(i, c)
    for idx, deg in want.items():
        _, _, c = lm.j[idx]
        q[lm.j[idx][0]] = lm.q0(lm.j[idx][0], c) + deg * DEG

    goals = lm.to_counts(q)
    asked = {}
    for idx in sorted(want):
        i, n, c = lm.j[idx]
        raw = c["zero_count"] + c["sign"] * (want[idx] * DEG) * lm.k
        asked[n] = {"id": c["id"], "deg": want[idx], "counts_wanted": int(round(raw)),
                    "counts_sent": goals[c["id"]],
                    "clipped_by": int(goals[c["id"]] - round(raw)) if abs(goals[c["id"]] - raw) > 1 else 0,
                    "held_at_zero_by_calib": bool(c.get("hold"))}
    print(json.dumps({"what": "pose asked for", "cap": a.cap, "joints": asked}), flush=True)

    # goal = here first, so torque-on does not snap anything
    for _, _, c in lm.j:
        here = UL.smag16(tel[c["id"]]["pos"])
        through_stall("writing the start goals",
                      lambda i=c["id"], h=here: bus.write_reg(i, 42, [h & 0xFF, (h >> 8) & 0xFF]))
    through_stall("switching torque on", lambda: bus.torque(True))

    q_now, _ = lm.to_rad(tel)
    lm.start = {i: tel[i]["pos"] for i in lm.ids}
    n_ramp = max(1, int(a.ramp / CTRL_DT))
    try:
        for k in range(n_ramp):
            f = (k + 1) / n_ramp
            qk = np.where(np.isnan(q_now), q, np.nan_to_num(q_now) + f * (q - np.nan_to_num(q_now)))
            through_stall("travelling", lambda: bus.tick(lm.to_counts(qk), speed=UL.RAMP_SPEED))
            time.sleep(CTRL_DT)
        for _ in range(SETTLE_TICKS):
            through_stall("settling", lambda: bus.tick(goals))
            time.sleep(CTRL_DT)
        rows = report()
        print(json.dumps({"what": "reached", "where": rows}), flush=True)
        # A single read at the end of a hold is one sample of a quantity that moves: the rail sags
        # as the joints take up load and recovers when they stop. --sample-every turns the hold into
        # a time series so a watcher can take a median instead of betting on one tick.
        t_end = time.time() + a.hold
        t_next = time.time() + a.sample_every if a.sample_every else None
        while time.time() < t_end:
            through_stall("holding", lambda: bus.tick(goals))
            if t_next is not None and time.time() >= t_next:
                print(json.dumps({"what": "sample", "t": round(time.time() - (t_end - a.hold), 2),
                                  "where": report()}), flush=True)
                t_next = time.time() + a.sample_every
            time.sleep(CTRL_DT)
        print(json.dumps({"what": "held", "seconds": a.hold, "where": report()}), flush=True)
    finally:
        if a.release:
            try:
                bus.torque(False)
                print(json.dumps({"what": "torque off", "why": "--release"}), flush=True)
            except RuntimeError as e:
                print(json.dumps({"what": "torque off FAILED", "why": str(e)}), flush=True)
        else:
            # The daemon's RAW_QUIET watchdog drops torque 1 s after the last batch, so "holding"
            # ends when this process does. Say so rather than letting a reader think it is clamped.
            print(json.dumps({"what": "leaving", "note": "the daemon's 1 s watchdog releases torque "
                                                         "shortly after this process stops writing"}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
