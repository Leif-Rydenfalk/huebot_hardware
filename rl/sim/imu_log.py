#!/usr/bin/env python3
"""imu_log.py - write every IMU sample down with a wall clock on it, so a pose seen on camera can be
looked up afterwards instead of being caught live.

Why this exists (2026-10-05 02:17). The mounting rotation needs one reading taken while a camera shows
Huey upright. Twice tonight the two missed each other: at 02:14 he sat upright and read 15 degrees off
level, and by 02:16:55, when I finally took a frame and a reading together, he had fallen over and read
92. Nobody is going to hold him (Leif: "i will not hold him"), and a human cannot be asked to re-stage a
pose for the convenience of a measurement.

So stop trying to be present at the right moment. Reading the IMU is free since the sample started riding
the servo sweep (/api/imu answers from the daemon's cache, no RPC, measured 50.3 Hz with this running at
10 Hz), which means it can simply run for hours. Then any camera frame, any video timestamp, any run log
becomes a query:

    python3 sim/imu_log.py record --hz 10 --secs 7200 &
    python3 sim/imu_log.py at out/evidence/imu-20261005.jsonl 02:14:47 --window 3

`at` REFUSES rather than averaging nonsense: no samples in the window is CANNOT DETERMINE, and a window
the robot was moving through is named as moving, with the peak rotation, because a gravity vector
averaged over a fall is a direction nothing was ever pointing.

Exit codes are the house three: 0 PASS, 1 FAIL, 2 CANNOT DETERMINE.
"""

import argparse
import datetime
import json
import math
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_URL = "http://192.168.1.115:8938"
# The local HTTP proxy takes loopback out of NO_PROXY but not this LAN address, and urllib obeys it where
# curl does not: measured 2026-10-04, imu.py reported "HTTP 503" while curl got 200 from the same door.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# How the "was he moving?" question is actually asked. NOT the raw gyro: this chip's own drift reads
# 1.5 to 2.2 deg/s while sitting motionless on a concrete floor, and gating on that called a fallen-over
# robot "MOVING" at 02:19 (peak 2.15 against a 2.0 limit). Bias is not motion. The accelerometer says it
# without any calibration: if the robot turned, the direction of gravity moved within the window, so the
# test is how far each sample's gravity sits from the window's mean. A fall swings it by tens of degrees.
# The gyro spread (each sample against the window mean, which removes the bias) is reported beside it.
STILL_WOBBLE_DEG = 3.0
ACCEL_LSB_PER_G = 8192.0
GYRO_LSB_PER_DPS = 65.5


def now_hms():
    return datetime.datetime.now().strftime("%H:%M:%S")


def parse_hms(s):
    """'02:14:47' or '2026-10-05 02:14:47' -> seconds since midnight. Raises on anything else, because a
    silently misread timestamp would point the answer at the wrong second of the night."""
    s = s.strip()
    if " " in s:
        s = s.split(" ", 1)[1]
    parts = s.split(":")
    if len(parts) != 3:
        raise ValueError("want HH:MM:SS, got %r" % s)
    h, m, sec = (float(p) for p in parts)
    return h * 3600 + m * 60 + sec


def secs_of_day(ts):
    d = datetime.datetime.fromtimestamp(ts)
    return d.hour * 3600 + d.minute * 60 + d.second + d.microsecond / 1e6


def gravity(accel):
    """Projected gravity from one accel sample, normalised. An accelerometer at rest measures specific
    force, which points UP, so gravity is the NEGATIVE of it."""
    m = math.sqrt(sum(float(v) ** 2 for v in accel))
    if m <= 0:
        return None, 0.0
    return [-float(v) / m for v in accel], m / ACCEL_LSB_PER_G


def tilt_deg(g):
    """Angle between this gravity direction and straight down in the policy's frame, (0, 0, -1)."""
    return math.degrees(math.acos(max(-1.0, min(1.0, -g[2]))))


def read_once(url, timeout=3.0):
    with OPENER.open(url + "/api/imu", timeout=timeout) as r:
        return json.load(r)


def cmd_record(a):
    out = a.out or os.path.join(HERE, "..", "out", "evidence",
                                "imu-%s.jsonl" % datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    print("recording to %s at %.0f Hz for %.0f s, from %s" % (out, a.hz, a.secs, now_hms()), flush=True)
    t_end = time.time() + a.secs
    n, bad = 0, 0
    with open(out, "a", buffering=1) as f:
        while time.time() < t_end:
            tick = time.time()
            try:
                d = read_once(a.url)
                if d.get("ok"):
                    f.write(json.dumps({"t": tick, "hms": datetime.datetime.fromtimestamp(tick).strftime("%H:%M:%S.%f")[:-3],
                                        "accel": d["accel_lsb"], "gyro": d["gyro_lsb"], "via": d.get("via")}) + "\n")
                    n += 1
                else:
                    bad += 1
                    f.write(json.dumps({"t": tick, "hms": datetime.datetime.fromtimestamp(tick).strftime("%H:%M:%S.%f")[:-3],
                                        "bad": d.get("why", "")[:120]}) + "\n")
            except Exception as e:
                bad += 1
                f.write(json.dumps({"t": tick, "hms": datetime.datetime.fromtimestamp(tick).strftime("%H:%M:%S.%f")[:-3],
                                    "bad": "%s: %s" % (type(e).__name__, e)}) + "\n")
            time.sleep(max(0.0, 1.0 / a.hz - (time.time() - tick)))
    print("stopped at %s: %d samples, %d failures" % (now_hms(), n, bad), flush=True)
    return 0 if n else 2


def load(path):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    return rows


def window(rows, centre_sod, half):
    """Rows whose wall clock is within `half` seconds of `centre_sod` (seconds since midnight)."""
    return [r for r in rows if "accel" in r and abs(secs_of_day(r["t"]) - centre_sod) <= half]


def angle_deg(a, b):
    d = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na <= 0 or nb <= 0:
        return 0.0
    return math.degrees(math.acos(max(-1.0, min(1.0, d / (na * nb)))))


def summarise(got):
    """-> (gravity, magnitude in g, wobble deg, gyro spread deg/s, n). No usable samples -> (None, 0, 0, 0, 0).

    `wobble` is the widest angle between any one sample's gravity and the mean: the motion test, and the
    one that needs no gyro calibration. `spread` is the gyro's own deviation from its window mean, which
    is motion with the bias taken out, reported so a reader can see both agree."""
    if not got:
        return None, 0.0, 0.0, 0.0, 0
    gs, ms = [], []
    for r in got:
        g, m = gravity(r["accel"])
        if g:
            gs.append(g)
            ms.append(m)
    if not gs:
        return None, 0.0, 0.0, 0.0, 0
    mean = [sum(g[i] for g in gs) / len(gs) for i in range(3)]
    norm = math.sqrt(sum(v * v for v in mean))
    if norm <= 0:
        return None, 0.0, 0.0, 0.0, 0
    mean = [v / norm for v in mean]
    wobble = max(angle_deg(g, mean) for g in gs)
    ws = [[float(v) for v in r["gyro"]] for r in got if "gyro" in r]
    spread = 0.0
    if ws:
        wmean = [sum(w[i] for w in ws) / len(ws) for i in range(3)]
        spread = max(max(abs(w[i] - wmean[i]) for i in range(3)) for w in ws) / GYRO_LSB_PER_DPS
    return mean, sum(ms) / len(ms), wobble, spread, len(got)


def cmd_at(a):
    if not os.path.exists(a.log):
        print("CANNOT DETERMINE: no log at %s. Nothing was recorded, which is not the same as nothing "
              "happening." % a.log, flush=True)
        return 2
    rows = load(a.log)
    centre = parse_hms(a.at)
    got = window(rows, centre, a.window)
    g, mag, wobble, spread, n = summarise(got)
    if g is None:
        span = ""
        stamped = [r for r in rows if "t" in r]
        if stamped:
            span = " The log runs %s to %s." % (stamped[0].get("hms", "?"), stamped[-1].get("hms", "?"))
        print("CANNOT DETERMINE: no sample within %.1f s of %s in %s (%d rows).%s"
              % (a.window, a.at, os.path.basename(a.log), len(rows), span), flush=True)
        return 2
    t = tilt_deg(g)
    print("%s +/- %.1f s: %d samples, |a| %.3f g, wobble %.2f deg, gyro spread %.2f deg/s"
          % (a.at, a.window, n, mag, wobble, spread), flush=True)
    print("gravity %+.4f %+.4f %+.4f, tilt %.1f deg from (0, 0, -1)" % (*g, t), flush=True)
    if wobble > STILL_WOBBLE_DEG:
        print("FAIL: he was MOVING through that window (gravity swung %.1f deg, still is under %.1f). A "
              "gravity vector averaged over a fall is a direction nothing was ever pointing."
              % (wobble, STILL_WOBBLE_DEG), flush=True)
        return 1
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record", help="log every sample with a wall clock on it")
    r.add_argument("--url", default=DEFAULT_URL)
    r.add_argument("--hz", type=float, default=10.0)
    r.add_argument("--secs", type=float, default=7200.0)
    r.add_argument("--out", default=None)
    q = sub.add_parser("at", help="what gravity was at a wall-clock time a camera frame shows")
    q.add_argument("log")
    q.add_argument("at", help="HH:MM:SS, as the camera frame or the video names it")
    q.add_argument("--window", type=float, default=2.0, help="seconds either side (default 2)")
    a = ap.parse_args(argv)
    return {"record": cmd_record, "at": cmd_at}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
