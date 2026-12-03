#!/usr/bin/env python3
"""find_stop.py -- walk ONE servo to a mechanical stop and say which one it found.

Why this exists
---------------
Servos 112 and 13 are out of Huey's policy map because neither has a trustworthy zero, and a zero
is two mechanical stops and the midpoint between them. Every previous attempt to find 112's lower
stop failed the same way: the sweep ran out of EEPROM band, the daemon clamped it, and the clamp
looked exactly like a stop -- position stopped changing with the load still low. Measured
2026-10-05 02:46: it walked down to count 115 with loads of 124-140, 47 counts above the band
floor of 68. Nothing mechanical was touched.

So this tool refuses to report a stop it cannot tell apart from a clamp:

  STOP     position stopped following the goal AND the load rose. Both, or it is not a stop.
  CLAMP    position stopped within CLAMP_MARGIN of the EEPROM band edge. Says so, reports no stop.
  RANGE    walked the whole requested span without either. No stop here; widen and run again.

It also never leaves torque on. The servo is let go at the end, including on an exception, because
a limb held against its own end stop is a heater.

    python3 sim/find_stop.py 112 --down
    python3 sim/find_stop.py 13 --up --cap 250
    python3 sim/find_stop.py 13 --home --span 2600 --step 20     # both stops -> midpoint -> 2048

--home is the whole homing sequence in one command, and it refuses rather than guessing: it opens
the band, sweeps both ways, and only if BOTH ends answered STOP does it drive to the midpoint,
recentre there so the midpoint reads 2048, and set the band from the two real stops. On any refusal
it says that it left the band open.

Signed: foreman/microduck-assembly.34.9.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, "/Users/leifrydenfalk/dev/servo-bus-control/tools")
import fte  # noqa: E402

fte.DAEMON = "http://192.168.1.115:8938"

REG_MIN, REG_MAX = 9, 11
REG_TORQUE_ENABLE = 40
REG_GOAL = 42
REG_SPEED = 46
REG_TORQUE_LIMIT = 48
REG_PRESENT = 56           # 56-57 position, 58-59 speed, 60-61 load

CLAMP_MARGIN = 20          # counts: this close to the band edge, a halt is the daemon, not the robot
LAG_STOP = 25              # counts the position may trail the goal before it counts as not following
LOAD_STOP = 240            # |load10|: idle on this robot is 108-140, and a servo pushing into a
                           #            hard stop pins at its torque limit (measured: 250 at cap 250)


def rd(bus, sid, addr, n, tries=4):
    last = None
    for _ in range(tries):
        try:
            r, _c = bus.batch([fte.read_pkt(sid, addr, n)])
            v = fte.Bus.payload(bytes(r[0]), sid, n)
            if v is not None:
                return list(v)
        except Exception as e:                        # noqa: BLE001
            last = e
            time.sleep(0.3)
    raise RuntimeError("could not read %d bytes at reg %d on sid %d: %s" % (n, addr, sid, last))


def pos16(b, i=0):
    """Present position, decoded SIGNED. Feetech puts the sign in bit 15, sign-magnitude.

    Measured 2026-10-05: servo 112 reports 32952 read as an unsigned word, which is 0x80B8 --
    sign bit plus 184, so the joint is at count -184. The unsigned read made the sweep start its
    goal arithmetic 32 768 counts away from where the servo actually was, and every verdict it
    produced about 112 that night was computed from that number. The run loop in unoq_leg_real.py
    has always used s16 for this; this file did not.
    """
    v = b[i] | b[i + 1] << 8
    return -(v & 0x7FFF) if v & 0x8000 else v


def u16(b, i=0):
    return b[i] | (b[i + 1] << 8)


def release(bus, sid, tries=20, wait=4.0):
    """Let a servo go, and keep asking until it does.

    A one-shot torque-off is the same defect as the one that cost four runs tonight: the bus wedges
    for 45-70 s at a time, so the write that lets the limb go is exactly as likely to be eaten as
    any other. A limb left holding against a stop is a heater, so this is the one write worth
    retrying past patience. Measured 2026-10-05 05:1x: the first two attempts timed out and the
    third went through.
    """
    for attempt in range(tries):
        try:
            bus.batch([fte.write_pkt(sid, REG_TORQUE_ENABLE, [0])])
            return True, attempt + 1
        except Exception:                             # noqa: BLE001
            time.sleep(wait)
    return False, tries


def jog(bus, a):
    """Move one joint a stated number of counts with a camera frame either side.

    This is how a servo gets a NAME. Nothing in a servo knows which limb it is bolted to, and the
    only instrument that can say is the camera. The frames are kept side by side on purpose: a
    single after-frame invites a story, two frames force a comparison.
    """
    import subprocess
    band = rd(bus, a.sid, REG_MIN, 4)
    lo, hi = u16(band, 0), u16(band, 2)
    pos0 = pos16(rd(bus, a.sid, REG_PRESENT, 2))
    goal = max(lo, min(hi, pos0 + a.jog))
    before = os.path.join(a.frames, "j%d-before.jpg" % a.sid)
    after = os.path.join(a.frames, "j%d-after.jpg" % a.sid)
    cam = os.path.expanduser("~/dev/servo-bus-control/tools/mac_cam.sh")
    subprocess.run([cam, before], capture_output=True, timeout=90)
    print(json.dumps({"what": "jogging", "sid": a.sid, "band": [lo, hi], "from": pos0, "to": goal,
                      "asked": a.jog, "cap": a.cap,
                      "clipped": goal - pos0 != a.jog}), flush=True)
    land, load = pos0, None
    try:
        bus.batch([fte.write_pkt(a.sid, REG_TORQUE_LIMIT, [a.cap & 0xFF, a.cap >> 8])])
        bus.batch([fte.write_pkt(a.sid, REG_SPEED, [150, 0])])
        bus.batch([fte.write_pkt(a.sid, REG_GOAL, [pos0 & 0xFF, (pos0 >> 8) & 0xFF])])
        bus.batch([fte.write_pkt(a.sid, REG_TORQUE_ENABLE, [1])])
        time.sleep(0.3)
        bus.batch([fte.write_pkt(a.sid, REG_GOAL, [goal & 0xFF, (goal >> 8) & 0xFF])])
        # Wait until it STOPS MOVING, not for a fixed time. The first version slept 2.5 s, which
        # at REG_SPEED 150 does not cross 900 counts, so a servo still travelling read as a servo
        # that had given up -- and on 2026-10-05 05:1x I reported exactly that about 121: "moved
        # -62 of -900 with load 0, not driving at all". It was driving. A gradual sweep found hard
        # stops at both ends minutes later. The giveaway was 112 doing the same thing on the next
        # jog, 1200 asked and 173 moved, right after I had walked it 1800 counts in both
        # directions. A timeout of mine was reported as a property of the robot.
        land, load, still = pos0, None, 0
        t_end = time.perf_counter() + float(a.jog_timeout)
        while time.perf_counter() < t_end:
            time.sleep(0.25)
            d = rd(bus, a.sid, REG_PRESENT, 6)
            now, load = pos16(d, 0), abs(fte.load10(d[4], d[5]))
            still = still + 1 if abs(now - land) <= 2 else 0
            land = now
            if load >= LOAD_STOP and still >= 1:
                # Pinned AND not moving. The torque-limit test alone is wrong for a big step: the
                # servo saturates while ACCELERATING, so a 1000-count jog reads the limit in its
                # first 250 ms and the old test called that a stop. Measured 2026-10-05: servo 13
                # "pinned" at count 659 and again at 787 on the way to its midpoint, and the
                # gradual sweep had walked through both counts three times in the same pose.
                break
            if still >= 2 and abs(land - goal) > 2:
                break          # 0.5 s without moving and not at the goal: it is done
            if land == goal:
                break
        rec_still = still
    finally:
        ok, tries = release(bus, a.sid)
        print(json.dumps({"what": "torque off" if ok else "COULD NOT RELEASE TORQUE",
                          "sid": a.sid, "attempts": tries}), flush=True)
    subprocess.run([cam, after], capture_output=True, timeout=90)
    print(json.dumps({"verdict": "JOGGED", "sid": a.sid, "from": pos0, "asked_to": goal,
                      "landed": land, "load": load, "moved": land - pos0,
                      "stopped_moving": rec_still >= 2,
                 "pinned": (load or 0) >= LOAD_STOP and rec_still >= 1,
                      "before": before, "after": after,
                      "note": "which limb this is CANNOT be read off these numbers. Open both "
                              "frames and say what changed; a servo that landed where it was asked "
                              "may still have moved nothing a camera can see."}, indent=1))
    return 0


def _hunt(bus, a):
    """Walk one direction until a stop, a clamp or the span runs out -> (verdict, pos_end, why).

    ONE stop rule lives in this function. A second copy of this loop inside --home would be a
    second definition of the word "stop", and the two would drift the first time one was tuned.
    """
    band = rd(bus, a.sid, REG_MIN, 4)
    lo, hi = u16(band, 0), u16(band, 2)
    pos0 = pos16(rd(bus, a.sid, REG_PRESENT, 2))
    print(json.dumps({"what": "starting", "sid": a.sid, "band": [lo, hi], "pos": pos0,
                      "dir": "down" if a.down else "up", "cap": a.cap, "span": a.span}))

    sign = -1 if a.down else 1
    edge = lo if a.down else hi
    rows = []
    verdict, why = None, ""
    try:
        bus.batch([fte.write_pkt(a.sid, REG_TORQUE_LIMIT, [a.cap & 0xFF, a.cap >> 8])])
        bus.batch([fte.write_pkt(a.sid, REG_SPEED, [200, 0])])
        bus.batch([fte.write_pkt(a.sid, REG_GOAL, [pos0 & 0xFF, (pos0 >> 8) & 0xFF])])
        bus.batch([fte.write_pkt(a.sid, REG_TORQUE_ENABLE, [1])])
        time.sleep(0.3)

        goal = pos0
        for _ in range(a.span // a.step):
            goal = max(0, min(4095, goal + sign * a.step))
            bus.batch([fte.write_pkt(a.sid, REG_GOAL, [goal & 0xFF, (goal >> 8) & 0xFF])])
            time.sleep(a.settle)
            d = rd(bus, a.sid, REG_PRESENT, 6)
            # load10 is SIGNED -- it carries the direction the servo is pushing, not just how hard.
            # Measured 2026-10-05 05:0x: 112 sat hard against its upper stop at count 1976 with the
            # load pinned at -250, exactly the torque limit, and the first version of this loop
            # compared `load >= LOAD_STOP` and walked straight past it. A magnitude test has to
            # take a magnitude.
            pos, load = pos16(d, 0), abs(fte.load10(d[4], d[5]))
            rows.append({"goal": goal, "pos": pos, "load": load})
            lag = abs(goal - pos)
            if abs(pos - edge) <= CLAMP_MARGIN:
                verdict = "CLAMP"
                why = ("position %d is within %d counts of the EEPROM band edge %d, so whatever "
                       "stopped it is the daemon and not the robot. Widen the band and run again."
                       % (pos, CLAMP_MARGIN, edge))
                break
            if lag >= LAG_STOP and load >= LOAD_STOP:
                verdict = "STOP"
                why = ("position %d stopped following goal %d (lag %d counts) AND the load rose to "
                       "%d. Both conditions, which is what separates a stop from a clamp."
                       % (pos, goal, lag, load))
                break
        if verdict is None:
            verdict = "RANGE"
            why = ("walked %d counts from %d to %d without the position falling behind or the load "
                   "rising. There is no stop in this span." % (a.span, pos0, rows[-1]["pos"]))
    finally:
        try:
            bus.batch([fte.write_pkt(a.sid, REG_TORQUE_ENABLE, [0])])
            print(json.dumps({"what": "torque off", "sid": a.sid}))
        except Exception as e:                        # noqa: BLE001
            print(json.dumps({"what": "COULD NOT RELEASE TORQUE", "sid": a.sid, "why": repr(e),
                              "note": "a limb held against its end stop is a heater; check it"}))

    tail = rows[-6:]
    print(json.dumps({"verdict": verdict, "why": why, "sid": a.sid, "band": [lo, hi],
                      "pos_start": pos0, "pos_end": rows[-1]["pos"] if rows else pos0,
                      "steps": len(rows), "last_rows": tail}, indent=1))
    return verdict, (rows[-1]["pos"] if rows else pos0), why


def post(path, body, timeout=40):
    """One POST to the servo daemon, with the Mac's proxy explicitly out of the way.

    192.168.1.115 is not in NO_PROXY on this machine, so urllib sends daemon calls to the local
    proxy, which answers an empty-bodied 503 that looks exactly like the board being down.
    """
    import urllib.request
    req = urllib.request.Request(fte.DAEMON + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        return json.load(opener.open(req, timeout=timeout))
    except Exception as e:                            # noqa: BLE001
        return {"ok": False, "why": "%r" % e}


def sweep(bus, a, direction, span):
    """One _hunt in a stated direction, without disturbing the caller's args."""
    import copy
    b = copy.copy(a)
    b.down, b.up, b.span, b.jog, b.home = direction == "down", direction == "up", span, None, False
    return _hunt(bus, b)


def home(bus, a):
    """Find both stops and say what this joint's zero is. Refuses on one stop.

    The zero is the midpoint between the two mechanical stops. That is ARITHMETIC between two
    measurements, not a place the limb has to stand: this first version drove to the midpoint and
    refused when it could not get there, and on 2026-10-05 it refused servo 13 twice for a reason
    that had nothing to do with the zero -- the robot was lying on that leg, so the knee could not
    lift it past count 787 even at a torque cap of 600, while the gradual sweep had walked DOWN
    through the same counts at idle load minutes earlier. A joint that cannot currently reach its
    own middle still has one.

    Why the midpoint and not a stop: a zero AT a stop gives the joint all its clearance on one side
    and none on the other, and it means "pressed against something" rather than "the middle of what
    this joint can do".

    This REFUSES on one stop. A joint with one reachable stop has no midpoint, and inventing one
    from a band edge is exactly how the discarded zeros 2963 and 3422 got into this calib.

    A RECENTRE is offered, not assumed. Shifting reg 31 is only needed when the count space itself
    is cutting the travel short -- which is what a RANGE verdict at an end means -- and it is a
    permanent EEPROM write on a joint whose numbers are otherwise fine. --recentre asks for it.
    """
    pos0 = pos16(rd(bus, a.sid, REG_PRESENT, 2))
    print(json.dumps({"what": "homing", "sid": a.sid, "from": pos0, "span": a.span}), flush=True)

    # The band is opened first or every sweep ends CLAMP, which is the daemon answering and not the
    # robot. It is set from the real stops at the end, and every refusal below says out loud that it
    # left the band wide open, because a silently open band is a servo with no limits.
    wide = post("/api/limits/band", {"id": a.sid, "min": 0, "max": 4095})
    print(json.dumps({"what": "band opened for the sweep", "sid": a.sid, "reply": wide}), flush=True)

    vu, hi, wu = sweep(bus, a, "up", a.span)
    vd, lo, wd = sweep(bus, a, "down", a.span * 2)
    print(json.dumps({"what": "stops", "sid": a.sid, "upper": [vu, hi, wu],
                      "lower": [vd, lo, wd]}), flush=True)
    if vu != "STOP" or vd != "STOP":
        print(json.dumps({"verdict": "REFUSED", "sid": a.sid, "band_left_open": True,
                          "upper": [vu, hi], "lower": [vd, lo],
                          "why": "both stops are needed and the sweep found upper=%s lower=%s. A "
                                 "joint with one stop has no midpoint, and taking one from a band "
                                 "edge is how the discarded zeros got into this calib. A RANGE end "
                                 "at a count-space edge is what --recentre is for: shift the frame "
                                 "and sweep again." % (vu, vd)}, indent=1))
        return 2
    if hi - lo < 200:
        print(json.dumps({"verdict": "REFUSED", "sid": a.sid, "band_left_open": True,
                          "stops": [lo, hi], "travel_counts": hi - lo,
                          "why": "%d counts of travel is %0.1f degrees. A joint this blocked gets "
                                 "hold:true in the calib, not a zero -- see servo 121."
                                 % (hi - lo, (hi - lo) * 360.0 / 4096)}, indent=1))
        return 2

    mid = (hi + lo) // 2
    out = {"verdict": "HOMED", "sid": a.sid, "stops": [lo, hi], "zero_count": mid,
           "travel_counts": hi - lo, "travel_deg": round((hi - lo) * 360.0 / 4096, 1),
           "clearance_from_count_space": [lo, 4095 - hi]}

    if a.recentre:
        import argparse as _ap
        drive = fte.Bus(a.drive_cap, "foreman/microduck-assembly.34.9 find_stop home-drive")
        b = dict(vars(a)); b["cap"] = a.drive_cap
        b["jog"] = mid - pos16(rd(bus, a.sid, REG_PRESENT, 2))
        jog(drive, _ap.Namespace(**b))
        here = pos16(rd(bus, a.sid, REG_PRESENT, 2))
        if abs(here - mid) > 30:
            out["recentre"] = {"ok": False, "why": "wanted the midpoint %d, reached %d; the frame "
                                                   "was left alone" % (mid, here)}
        else:
            rc = post("/api/recentre", {"id": a.sid})
            after = pos16(rd(bus, a.sid, REG_PRESENT, 2))
            # The endpoint reporting ok is the door's opinion. This is the joint's.
            landed = rc.get("ok") and abs(after - 2048) <= 40
            out["recentre"] = {"ok": bool(landed), "reply": rc, "pos_after": after}
            if landed:
                shift = 2048 - mid
                lo, hi, mid = lo + shift, hi + shift, 2048
                out.update(stops=[lo, hi], zero_count=mid, shifted_by=shift)

    band = [max(0, lo + CLAMP_MARGIN), min(4095, hi - CLAMP_MARGIN)]
    out["band_set"] = band
    out["band_reply"] = post("/api/limits/band", {"id": a.sid, "min": band[0], "max": band[1]})
    out["calib_line"] = {"id": a.sid, "zero_count": mid, "hand_range_counts": [lo, hi],
                         "sign": "NOT MEASURED HERE -- which way the limb bends for a positive "
                                 "command is a camera question, not a bus question"}
    print(json.dumps(out, indent=1))
    return 0 if out["band_reply"].get("ok") else 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sid", type=int)
    ap.add_argument("--down", action="store_true")
    ap.add_argument("--up", action="store_true")
    ap.add_argument("--step", type=int, default=12)
    ap.add_argument("--span", type=int, default=600, help="how far to walk before giving up")
    ap.add_argument("--cap", type=int, default=250, help="torque limit; low on purpose, this pushes "
                                                         "into a hard stop on purpose")
    ap.add_argument("--settle", type=float, default=0.25)
    ap.add_argument("--jog", type=int, default=None,
                    help="instead of hunting a stop: move this many counts (signed), with one camera "
                         "frame before and one after, and name both files")
    ap.add_argument("--frames", default="/tmp", help="where the two jog frames go")
    ap.add_argument("--drive-cap", type=int, default=600,
                    help="torque limit for the drive to the midpoint, which is a POSITIONING move "
                         "and not a stop hunt. --cap is deliberately low so a sweep pins at a stop "
                         "instead of forcing it; that same low cap cannot lift a limb off the tile. "
                         "Measured 2026-10-05: servo 13 swept DOWN through count 659 at idle load "
                         "and then pinned at 250 at that exact count on the way back UP, because "
                         "going up it carries the leg's weight")
    ap.add_argument("--recentre", action="store_true",
                    help="with --home: also drive to the midpoint and shift reg 31 so it reads "
                         "2048. Only needed when the count space is cutting the travel short, and "
                         "it is a permanent EEPROM write, so it is asked for rather than assumed")
    ap.add_argument("--home", action="store_true",
                    help="the whole homing sequence: open the band, find both stops, drive to the "
                         "midpoint, recentre there so the midpoint reads 2048, set the band from "
                         "the two real stops. REFUSES unless both stops are found")
    ap.add_argument("--jog-timeout", type=float, default=25.0,
                    help="how long a jog may keep moving before it is called finished")
    a = ap.parse_args()
    if a.jog is None and not a.home and a.down == a.up:
        print("say --down or --up, not both and not neither")
        return 2

    bus = fte.Bus(a.cap, "foreman/microduck-assembly.34.9 find_stop")
    if a.home:
        return home(bus, a)
    if a.jog is not None:
        return jog(bus, a)
    verdict, _pos, _why = _hunt(bus, a)
    return 0 if verdict == "STOP" else (1 if verdict == "CLAMP" else 2)


if __name__ == "__main__":
    sys.exit(main())
