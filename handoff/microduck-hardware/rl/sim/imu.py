#!/usr/bin/env python3
"""Which way is up: the MPU-6050 on Huey, turned into the two things the walking policy was missing.

Leif soldered an MPU-6050 onto the body plate on 2026-10-04 (wiring:
`docs/IMU-MPU6050-WIRING-LEIF-2026-10-04.md`). Before it, the policy took its angular velocity and its
gravity direction from a simulated duck running beside the real one, so Huey could step but could not
balance: nothing told him which way up he was.

The policy's observation starts with exactly those six numbers (`sim/run_policy.py`, `obs()`):

    obs[0:3]  angular velocity, rad/s, body frame
    obs[3:6]  projected gravity, a unit vector, body frame, [0, 0, -1] when level

This module produces that pair from the sensor, and nothing else. It never guesses: a read that failed
returns None, and a caller that cannot tell a failed read from a level robot is the bug this prevents.

Three facts that decide the maths, each with where it comes from:

  - The daemon reports RAW LSB and the two scales beside them (`servo-bus-control src/bus.rs`,
    IMU_GYRO_LSB_PER_DPS 65.5 at +/-500 dps, IMU_ACCEL_LSB_PER_G 8192 at +/-4 g). The conversion lives
    here, the way the servo register map lives on the Linux side and not in the sketch.
  - An accelerometer at rest measures specific force, which points UP, so projected gravity is the
    NEGATIVE of the normalised acceleration. Flat on a bench the chip reads about +1 g on Z and this
    returns [0, 0, -1].
  - The board's orientation on the plate is not known from a drawing, so a mounting rotation sits in
    `sim/imu_mount.json` and `learn` measures it from a level robot rather than assuming identity.

Commands, none of which move anything:

    python3 sim/imu.py scan              what answers on the I2C bus
    python3 sim/imu.py check             one sample, raw and converted, with a verdict
    python3 sim/imu.py tilt              roll and pitch live: tilt Huey and watch the numbers follow
    python3 sim/imu.py calibrate         2 s still -> gyro bias, written to sim/imu_mount.json
    python3 sim/imu.py learn             2 s still and LEVEL -> the mounting rotation, same file
    python3 sim/imu.py yaw               2 s still and NOSE DOWN -> the one thing `learn` cannot see

The body frame is MuJoCo's trunk_base, measured off the model and not assumed: X forward (the neck sits
at x +0.026), Y LEFT (the left leg chain starts at y +0.0175, the right at y -0.0175), Z up. The site the
policy's gyro is attached to carries quat 1 0 0 0, so the sensor frame IS that body frame.

`learn` rotates the chip's measured down direction onto [0, 0, -1], which fixes roll and pitch and leaves
the heading of the chip's X arrow unknown. A chip screwed on a quarter turn out still passes `learn`,
still reads level when Huey is level, and then feeds the policy roll where pitch belongs: it corrects
sideways and falls over. `yaw` is the measurement that closes that, and it needs a nose-down tilt because
a level robot carries no heading information at all. Until it has run, the mount file says
`yaw_measured: false` and the balance gate (servo-bus-control tools/huey_balance.sh) refuses the real IMU.

Signed: foreman/microduck-assembly.34.5, yaw and the body-frame signs by foreman/microduck-assembly.34.9.
"""
import argparse
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MOUNT = os.path.join(HERE, "imu_mount.json")
DAEMON = os.environ.get("SERVO_BUS_URL", "http://127.0.0.1:8938")
DEG = math.pi / 180.0
# A still robot: the gyro of an MPU-6050 at rest wanders a few tenths of a degree per second, and 1 g of
# acceleration is 8192 LSB, so these are generous enough for a hand-held body and tight enough to catch
# someone still adjusting a leg.
# HZ is what a still window POLLS at, and it is 10 and not 50 because 50 is not reachable: the daemon
# serves the IMU over the same single-threaded MCU link that sweeps 16 servos, and asking for 100
# samples in 2 s on 2026-10-05 returned 83 in 10 s and refused the window that a person had held
# perfectly still. A rate the hardware cannot deliver turns every good hold into a failure.
STILL_DPS, STILL_G, STILL_S, HZ = 2.0, 0.05, 2.0, 10.0

# The waiter's clock, as two names rather than two calls, so a test can run it without waiting. It used to
# read the wall clock, which made how many samples a hold collected depend on how fast this Mac answered:
# two of the arm tests failed about one run in three on sample starvation, which is a flaky test telling the
# truth about a real robot and lying about the code. Production passes nothing and gets the wall clock.
NOW, SLEEP = time.time, time.sleep
# `yaw` needs a real lean to read a heading off: at 10 degrees of tilt a 0.05 wobble in the gravity
# direction is already 15 degrees of heading error, so it refuses below this and says so.
YAW_MIN_TILT_DEG = 15.0


# The daemon is on this LAN (the UNO Q) or on loopback, and this Mac exports HTTP_PROXY=127.0.0.1:10809
# for xray with NO_PROXY=localhost,127.0.0.1,::1 only. urllib honours that variable and curl does not,
# which on 2026-10-05 00:0x made `imu.py check` report "HTTP 503" against a board whose own curl answered
# 200 three times in a row: the 503 came from the proxy, not from the daemon, and the daemon emits no 503
# anywhere in its source. A proxy can never help reach a device on the same wire, so never use one.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _get(url, timeout):
    """GET through OPENER, so no proxy can stand between us and the board."""
    with OPENER.open(url, timeout=timeout) as r:
        return json.load(r)


class DaemonImu:
    """One sample from the servo daemon, which is the single owner of the MCU RPC."""

    def __init__(self, url=None, timeout=2.0):
        self.url = (url or DAEMON).rstrip("/")
        self.timeout = timeout
        self.fails = 0
        self.reads = 0

    def raw(self):
        """-> dict from the daemon, or {'ok': False, 'why': ...}. Never raises on a dead daemon."""
        try:
            return _get(self.url + "/api/imu", self.timeout)
        except urllib.error.HTTPError as e:
            return {"ok": False, "why": "HTTP %d" % e.code}
        except Exception as e:                                     # noqa: BLE001
            return {"ok": False, "why": "the servo daemon did not answer: %r" % e}

    def scan(self):
        try:
            return _get(self.url + "/api/imu/scan", self.timeout)
        except Exception as e:                                     # noqa: BLE001
            return {"ok": False, "why": "the servo daemon did not answer: %r" % e}


def load_mount(path=MOUNT):
    """-> (R 3x3, gyro bias rad/s 3, the note). Identity and zero bias when there is no file yet."""
    if not os.path.exists(path):
        return np.eye(3), np.zeros(3), "no %s yet: mounting rotation assumed identity and gyro bias zero, " \
                                       "which is a guess. Run `imu.py learn` with Huey level and still." % os.path.basename(path)
    d = json.load(open(path))
    R = np.array(d["R"], float)
    if R.shape != (3, 3):
        raise ValueError("%s: R must be 3x3, not %s" % (path, R.shape))
    # a rotation and nothing else: a scaling or a reflection here would quietly rescale the gyro
    if not np.allclose(R @ R.T, np.eye(3), atol=1e-6) or abs(np.linalg.det(R) - 1.0) > 1e-6:
        raise ValueError("%s: R is not a rotation (R R^T != I or det != 1): %s" % (path, R.tolist()))
    note = d.get("note", "")
    if not d.get("yaw_measured"):
        note = ("the chip's HEADING is still unmeasured, so roll and pitch may be swapped: run "
                "`imu.py yaw --write` nose down. " + note)
    # `calibrate` writes this file to record a gyro bias, and it saves whatever R it loaded -- which is
    # IDENTITY when no mounting has ever been measured. Without this flag the mere existence of the file
    # turns "nobody has ever measured the rotation" into "only the heading is unmeasured", which is a
    # much smaller and much more reassuring claim. Measured 2026-10-05: no imu_mount.json had ever
    # existed, so every run fed the policy the raw chip frame as projected gravity.
    if not d.get("r_measured"):
        note = ("THE MOUNTING ROTATION ITSELF IS UNMEASURED: R here is whatever was loaded when this file "
                "was written, and with no prior measurement that is IDENTITY -- the chip's own axes used "
                "as the body frame. Run `imu.py learn`/`arm`. " + note)
    return R, np.array(d.get("gyro_bias_rad_s") or [0, 0, 0], float), note


def mount_state(path=MOUNT):
    """-> dict for a gate to read: does the file exist, and has the heading been measured.

    A balance run on an unmeasured heading is a run that may correct sideways, so the gate that calls this
    refuses rather than warns. Never raises: a broken file is reported, not thrown at the shell.
    """
    st = {"path": path, "exists": os.path.exists(path), "yaw_measured": False, "r_measured": False,
          "why": "", "when": None}
    if not st["exists"]:
        st["why"] = "no %s: the mounting rotation would be identity, which nobody measured" % path
        return st
    try:
        d = json.load(open(path))
        load_mount(path)                                   # the same validation the reader does
    except Exception as e:                                 # noqa: BLE001
        st["why"] = "%s could not be read: %r" % (path, e)
        return st
    st["yaw_measured"] = bool(d.get("yaw_measured"))
    st["r_measured"] = bool(d.get("r_measured"))
    st["when"] = d.get("when")
    if not st["r_measured"]:
        # Worse than a missing heading and reported first: an unmeasured R means the body frame IS the
        # chip frame, so roll, pitch and every gravity component can be on the wrong axis entirely.
        st["why"] = ("%s carries NO MEASURED MOUNTING ROTATION (r_measured is not true): its R is the "
                     "identity that `calibrate` saved alongside the gyro bias, not a measurement" % path)
    else:
        st["why"] = "" if st["yaw_measured"] else ("%s has no measured heading (yaw_measured is not true): "
                                                   "`learn` cannot see it, `yaw` can" % path)
    return st


def save_mount(R, bias, note, path=MOUNT, yaw_measured=None, r_measured=None):
    """yaw_measured=None keeps whatever the file already claimed: `calibrate` must not grant a heading it
    never measured, and must not take one away that `yaw` measured earlier. `r_measured` works the same
    way and for the same reason: `calibrate` passes the R it loaded straight back out, so it must not
    turn an identity nobody measured into a mounting the file appears to vouch for."""
    old = {}
    if os.path.exists(path):
        try:
            old = json.load(open(path))
        except Exception:                                  # noqa: BLE001
            old = {}
    if yaw_measured is None:
        yaw_measured = bool(old.get("yaw_measured"))
    if r_measured is None:
        r_measured = bool(old.get("r_measured"))
    json.dump({"what": "Huey's MPU-6050 as mounted: the rotation from the chip's axes to the body frame "
                       "(X forward, Y left, Z up), and the gyro bias measured while still. Produced by "
                       "sim/imu.py, never hand-written.",
               "R": [list(map(float, r)) for r in np.asarray(R)],
               "gyro_bias_rad_s": list(map(float, np.asarray(bias))),
               "yaw_measured": bool(yaw_measured),
               "r_measured": bool(r_measured),
               "when": time.strftime("%F %T %Z"), "note": note}, open(path, "w"), indent=1)
    return path


def convert(sample, R=None, bias=None):
    """Raw daemon sample -> (gyro rad/s body frame, projected gravity unit vector body frame).

    Returns None when the sample is not a sample. A level robot and a dead sensor must never look alike.
    """
    if not sample or not sample.get("ok"):
        return None
    a, g = sample.get("accel_lsb"), sample.get("gyro_lsb")
    k_g, k_a = sample.get("gyro_lsb_per_dps"), sample.get("accel_lsb_per_g")
    if not (a and g and k_g and k_a) or len(a) != 3 or len(g) != 3:
        return None
    R = np.eye(3) if R is None else np.asarray(R, float)
    bias = np.zeros(3) if bias is None else np.asarray(bias, float)
    w = R @ (np.array(g, float) / float(k_g) * DEG) - bias
    acc = R @ (np.array(a, float) / float(k_a))
    n = float(np.linalg.norm(acc))
    if n < 0.1:                      # free fall, or a chip answering zeros: there is no down to report
        return None
    return w.astype(np.float32), (-acc / n).astype(np.float32)


def roll_pitch_deg(grav):
    """Projected gravity -> (roll, pitch) in degrees, both 0 when level. For a person to read.

    Positive roll is RIGHT SIDE DOWN and positive pitch is NOSE DOWN. Both are right-hand rotations about
    the body axes, and the body frame is MuJoCo's: X forward, Y LEFT, Z up. The nose-down sign surprises
    anyone carrying the aerospace convention over, where Y points right and the same formula reads nose
    up; it is the Y axis that differs, not the arithmetic. Said wrong in this file until 2026-10-04
    23:5x, which mattered because step 4 of HOW-TO-START-HUEY asks a person to tilt Huey and believe
    these two numbers. The policy never reads this function: it takes the vector itself.
    """
    gx, gy, gz = (float(v) for v in grav)
    return math.degrees(math.atan2(-gy, -gz)), math.degrees(math.atan2(gx, math.hypot(gy, gz)))


def tilt_deg(grav):
    """How far from level, in degrees, whatever direction it leans. 0 is level, 90 is on its side."""
    gx, gy, gz = (float(v) for v in grav)
    return math.degrees(math.atan2(math.hypot(gx, gy), -gz))


def solve_yaw(grav):
    """Mean projected gravity measured with Huey held NOSE DOWN -> (yaw error rad, Rz, tilt deg).

    Nose down puts the down direction into the body's +X half: a correctly mounted chip reports
    (gx > 0, gy = 0). Whatever heading it does report is the angle the chip is screwed on by, and
    `Rz @ R` is the R that puts the chip's X arrow back on Huey's nose. This is the only mounting
    degree of freedom `learn` cannot see, and the one that makes a balancing robot fall sideways.
    """
    gx, gy = float(grav[0]), float(grav[1])
    psi = math.atan2(gy, gx)
    c, s = math.cos(-psi), math.sin(-psi)
    return psi, np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]), tilt_deg(grav)


class Imu:
    """The policy's source of obs[0:3] and obs[3:6], from the real sensor.

    `read()` returns (gyro, gravity) or None, and counts its failures. The caller decides what a failure
    means; this never substitutes a plausible value, because a policy fed a level reading while the robot
    is falling will walk it off a table.
    """

    def __init__(self, src=None, mount=MOUNT):
        self.src = src or DaemonImu()
        self.R, self.bias, self.note = load_mount(mount)
        self.reads, self.fails = 0, 0
        self.last = None
        self.why = ""

    def read(self):
        s = self.src.raw()
        out = convert(s, self.R, self.bias)
        if out is None:
            self.fails += 1
            self.why = s.get("why", "the sample was not usable") if isinstance(s, dict) else "no sample"
            return None
        self.reads += 1
        self.last = out
        self.why = ""
        return out

    def still_window(self, seconds=STILL_S, hz=HZ):
        """Collect while refusing to call a moving robot still. -> (gyro array, accel-direction array, note)."""
        n = max(4, int(seconds * hz))
        gyro, grav = [], []
        t_end = time.time() + seconds * 4 + 2
        while len(gyro) < n and time.time() < t_end:
            r = self.read()
            if r is not None:
                gyro.append(r[0])
                grav.append(r[1])
            time.sleep(1.0 / hz)
        if len(gyro) < n:
            return None, None, "only %d of %d samples came back in %.0f s: %s" % (
                len(gyro), n, seconds * 4 + 2, self.why or "no reason given")
        gyro, grav = np.array(gyro), np.array(grav)
        spin = float(np.max(np.abs(gyro))) / DEG
        wob = float(np.max(np.linalg.norm(grav - grav.mean(0), axis=1)))
        if spin > STILL_DPS or wob > STILL_G:
            return None, None, ("not still: up to %.1f deg/s of rotation and %.3f of wobble in the gravity "
                                "direction, over %.1f deg/s or %.3f. Hold Huey still." % (spin, wob, STILL_DPS, STILL_G))
        return gyro, grav, "still: %.2f deg/s of rotation, %.4f of wobble, over %.1f s" % (spin, wob, seconds)


def cmd_scan(a):
    """Which bus, and which address. Both matter: the same sensor on the header and on the Qwiic socket is
    two different I2C buses with one address, and Leif wired it to the header because he had no Qwiic cable."""
    r = DaemonImu(a.url).scan()
    if not r.get("ok"):
        print(json.dumps(r, indent=1))
        return 2
    names = r.get("bus_names") or []
    pairs = r.get("found") or [[0, x] for x in (r.get("addrs") or [])]
    for b, addr in pairs:
        print("0x%02x on %s" % (addr, names[b] if b < len(names) else "bus %d" % b))
    hit = [(b, addr) for b, addr in pairs if addr in (0x68, 0x69)]
    if not hit:
        print("\nFAIL: no MPU-6050. Nothing answered at 0x68 or 0x69 on any bus. Check the four wires, that VCC "
              "is 3.3 V and not 5 V, that SDA and SCL are not swapped, and that they are on the header pins "
              "D20 and D21 and not on D0/D1, which is the servo bus.")
        return 1
    b, addr = hit[0]
    print("\nPASS: an MPU-6050 answers at 0x%02x on %s." % (addr, names[b] if b < len(names) else "bus %d" % b))
    return 0


def cmd_check(a):
    imu = Imu(DaemonImu(a.url), a.mount)
    if imu.note:
        print("note:", imu.note)
    s = imu.src.raw()
    print("raw:", json.dumps(s)[:300])
    if s.get("bus_name"):
        print("bus:", s["bus_name"])
    out = convert(s, imu.R, imu.bias)
    if out is None:
        print("\nFAIL: no usable sample. %s" % s.get("why", ""))
        return 1
    w, g = out
    roll, pitch = roll_pitch_deg(g)
    print("\ngyro   %7.3f %7.3f %7.3f rad/s" % tuple(w))
    print("down   %7.3f %7.3f %7.3f (unit, body frame; [0, 0, -1] is level)" % tuple(g))
    print("tilt   roll %+6.1f deg, pitch %+6.1f deg" % (roll, pitch))
    return 0


def cmd_tilt(a):
    """Live roll and pitch, so a person can tilt Huey and watch the numbers follow."""
    imu = Imu(DaemonImu(a.url), a.mount)
    if imu.note:
        print("note:", imu.note)
    print("Tilt Huey by hand. The numbers should follow him. Ctrl-C to stop.\n")
    t_end = time.time() + a.secs
    bad = 0
    try:
        while time.time() < t_end:
            r = imu.read()
            if r is None:
                bad += 1
                print("\rno sample: %-60s" % imu.why[:60], end="", flush=True)
            else:
                w, g = r
                roll, pitch = roll_pitch_deg(g)
                bar = "#" * int(min(20, abs(roll) / 3)) if abs(roll) > abs(pitch) else "=" * int(min(20, abs(pitch) / 3))
                print("\rroll %+6.1f  pitch %+6.1f  spin %5.2f rad/s  %-22s" % (roll, pitch, float(np.linalg.norm(w)), bar),
                      end="", flush=True)
            time.sleep(1.0 / a.hz)
    except KeyboardInterrupt:
        pass
    print("\n\n%d samples, %d failures." % (imu.reads, imu.fails))
    return 1 if imu.reads == 0 else 0


def motion_verdict(peak_deg, peak_spin, reads, fails, want_deg):
    """-> (exit code, line). The question `tilt` cannot answer on its own.

    `tilt` prints live numbers, and a person reading them can see the sensor follow the robot. A log
    cannot: on 2026-10-05 00:0x two 45 s windows came back 302 samples, 0 failures, 1.3 deg of roll,
    which says the link is perfect and says NOTHING about whether the IMU tracks movement, because
    nobody picked Huey up. A still robot and a frozen sensor read identically. So this refuses to call
    either one a pass:

      PASS              the tilt exceeded `want_deg` AND the gyro saw it turn
      FAIL              samples arrived and nothing moved
      CANNOT DETERMINE  no samples, or every one of them failed
    """
    if reads == 0:
        return 2, "CANNOT DETERMINE: no sample came back (%d failed reads), so nothing was measured" % fails
    if peak_deg < want_deg:
        return 1, ("FAIL: %d samples, %d failures, but the tilt only reached %.1f deg of %.0f and the gyro "
                   "peaked at %.2f rad/s. A still robot and a dead sensor look the same from here - "
                   "move Huey and run it again." % (reads, fails, peak_deg, want_deg, peak_spin))
    if peak_spin < 0.3:
        return 1, ("FAIL: the tilt reached %.1f deg but the gyro never exceeded %.2f rad/s. Gravity moved and "
                   "the rate sensor did not, so one of the two halves is not working." % (peak_deg, peak_spin))
    return 0, ("PASS: %d samples, %d failures, the tilt reached %.1f deg and the gyro followed it to "
               "%.2f rad/s. Both halves of the observation track the real robot." % (reads, fails, peak_deg, peak_spin))


def cmd_motion(a):
    """Wait for a person to actually move Huey, and say whether the IMU followed. One line per new peak,
    so it can be watched from a log instead of a terminal."""
    imu = Imu(DaemonImu(a.url), a.mount)
    if imu.note:
        print("note:", imu.note, flush=True)
    first = None
    t_end = time.time() + a.secs
    peak_deg, peak_spin, shown = 0.0, 0.0, 0.0
    print("waiting up to %.0fs for someone to tilt Huey at least %.0f deg" % (a.secs, a.deg), flush=True)
    while time.time() < t_end:
        r = imu.read()
        if r is not None:
            w, g = r
            rp = np.array(roll_pitch_deg(g))
            if first is None:
                first = rp
                print("resting at roll %+.1f pitch %+.1f" % (first[0], first[1]), flush=True)
            dev = float(np.max(np.abs(rp - first)))
            peak_deg = max(peak_deg, dev)
            peak_spin = max(peak_spin, float(np.linalg.norm(w)))
            if peak_deg - shown >= 2.0:
                shown = peak_deg
                print("moved %+.1f deg from rest (roll %+.1f pitch %+.1f), spin %.2f rad/s"
                      % (dev, rp[0], rp[1], float(np.linalg.norm(w))), flush=True)
                if peak_deg >= a.deg and peak_spin >= 0.3:
                    break
        time.sleep(1.0 / a.hz)
    code, line = motion_verdict(peak_deg, peak_spin, imu.reads, imu.fails, a.deg)
    print(line, flush=True)
    return code


def wait_window(imu, still, secs, hz, accept=None):
    """Wait for `still` seconds of real stillness that `accept` is happy with.

    -> (gyro, grav, down, note) on success, (None, None, None, why) when the time ran out. `accept(down)`
    returns None to take the window or a sentence saying why not, which is what gets printed while waiting
    and what the refusal quotes afterwards. A caller that cannot tell "nobody held it" from "held it wrong"
    would ask a person to repeat the wrong thing.
    """
    buf, t_end, said, why = [], NOW() + secs, 0.0, "no sample arrived"
    while NOW() < t_end:
        r = imu.read()
        now = NOW()
        if r is not None:
            buf.append((now, r[0], r[1]))
        # Keep half a window more than the hold needs and then demand the FULL hold. Pruning to exactly
        # `still` makes the newest span `still - 1/hz`, which at 5 Hz over 5 s never quite reaches it and
        # turned a real hold into a refusal one run in three.
        buf = [b for b in buf if now - b[0] <= still * 1.5]
        # "collecting (0.0 s of 3)" over a sensor that answered nothing reads like a robot nobody held.
        # It happened for real at 01:29 on 2026-10-05: 0 samples, 50 failed reads, because the UNO Q was
        # unplugged. A hold and a dead link must never print the same sentence.
        if not buf:
            why = ("no sample arrived at all (%d failed reads). That is the sensor or the link, not the pose"
                   % imu.fails)
        elif buf[-1][0] - buf[0][0] < still:
            why = "collecting (%.1f s of %.0f)" % (buf[-1][0] - buf[0][0], still)
        else:
            gyro = np.array([b[1] for b in buf]); grav = np.array([b[2] for b in buf])
            spin = float(np.max(np.abs(gyro))) / DEG
            wob = float(np.max(np.linalg.norm(grav - grav.mean(0), axis=1)))
            v = grav.mean(0); v = v / np.linalg.norm(v)
            if spin > STILL_DPS or wob > STILL_G:
                why = "moving: %.1f deg/s, %.3f of wobble" % (spin, wob)
            else:
                no = accept(v) if accept else None
                if no is None:
                    return gyro, grav, v, "%.1f deg/s of rotation, %.4f of wobble" % (spin, wob)
                why = no
        if now - said >= 5.0:
            said = now
            print("waiting: %s" % why, flush=True)
        SLEEP(1.0 / hz)
    return None, None, None, why


def cmd_arm(a):
    """Wait for the robot to be held still in the stand pose, then measure the mounting and the gyro bias
    and save, with no second command and no second hold.

    Leif holds Huey once. Everything that needs a still robot has to come off that one hold, so this arms
    itself and fires on the first window that qualifies: `--still` seconds of stillness, and - when
    `--expect` is given - a gravity direction within `--within` degrees of where it should point when he
    is upright. Without `--expect` ANY still pose is accepted, which means a robot held still upside down
    would be written down as level, and the line below says so rather than hiding it.
    """
    imu = Imu(DaemonImu(a.url), a.mount)
    if imu.note:
        print("note:", imu.note, flush=True)
    expect = None
    if a.expect:
        expect = np.array([float(x) for x in a.expect.split(",")])
        expect = expect / np.linalg.norm(expect)
        print("armed: the first %.0f s still window whose gravity is within %.0f deg of %s is the one that "
              "counts." % (a.still, a.within, np.round(expect, 3).tolist()), flush=True)
    else:
        print("armed: the first %.0f s still window counts. NO --expect was given, so a pose that is still "
              "but not upright would be written down as upright. That is a guess, not a measurement."
              % a.still, flush=True)

    def upright(v):
        if expect is None:
            return None
        off = angle_between_deg(v, expect)
        return None if off <= a.within else "still, but %.0f deg off the upright pose (limit %.0f)" % (off, a.within)

    gyro, grav, v, why = wait_window(imu, a.still, a.secs, a.hz, upright)
    if gyro is None:
        print("CANNOT DETERMINE: %.0f s passed and no %.0f s still window in the right pose ever arrived "
              "(%s; %d samples, %d failures). Nothing was written."
              % (a.secs, a.still, why, imu.reads, imu.fails), flush=True)
        return 2
    R = level_rotation(v) @ imu.R
    bias = rebias(R, imu.R, imu.bias, gyro.mean(0))
    note = "%.0f s still hold, %s" % (a.still, why)
    print("FIRED: %s" % note, flush=True)
    print("down was %s, roll %+.1f pitch %+.1f" % (np.round(v, 4).tolist(), *roll_pitch_deg(v)), flush=True)
    print("R =", np.round(R, 4).tolist(), flush=True)
    print("gyro bias %7.4f %7.4f %7.4f rad/s (%.2f %.2f %.2f deg/s)" % (*bias, *(bias / DEG)), flush=True)
    if not a.write:
        print("READ ONLY. Rerun with --write.", flush=True)
        return 0
    print("written to", save_mount(R, bias, note, a.mount, yaw_measured=False, r_measured=True), flush=True)
    if not getattr(a, "with_yaw", False):
        print("YAW IS STILL NOT MEASURED: a level hold says nothing about which way the chip's X arrow "
              "points. `imu.py yaw --write`, nose down, is the one that settles it.", flush=True)
        return 0

    # Second hold, same command. A level hold CANNOT give a heading - there is no horizontal direction in
    # it to compare against - so the only way to measure one is to ask for a tilted pose. Asking inside the
    # same command is the difference between interrupting Leif once and interrupting him twice.
    print("\nNOW TIP HUEY NOSE DOWN about 30 deg (beak toward the floor, no roll) and hold still for "
          "%.0f s. I am waiting and will fire by myself." % a.still, flush=True)
    imu2 = Imu(DaemonImu(a.url), a.mount)          # reload: R has just changed on disk

    def leaning(vv):
        tilt = solve_yaw(vv)[2]
        return None if tilt >= YAW_MIN_TILT_DEG else ("still, but only %.0f deg of tilt: a heading needs "
                                                      "%.0f" % (tilt, YAW_MIN_TILT_DEG))

    gyro2, grav2, v2, why2 = wait_window(imu2, a.still, a.secs, a.hz, leaning)
    if gyro2 is None:
        print("CANNOT DETERMINE: the mounting and the bias ARE written, but no nose-down hold arrived in "
              "%.0f s (%s). The heading is still unmeasured." % (a.secs, why2), flush=True)
        return 2
    psi, Rz, tilt = solve_yaw(v2)
    Ry = Rz @ imu2.R
    near = round(math.degrees(psi) / 90.0) * 90
    print("tilt %.1f deg, leaning %+.1f deg off the nose%s" % (
        tilt, math.degrees(psi), " (a %d degree turn, so it is screwed on square)" % near
        if abs(math.degrees(psi) - near) < 8 else " (not a right angle: it is glued on skew)"), flush=True)
    print("R =", np.round(Ry, 4).tolist(), flush=True)
    bias2 = rebias(Ry, imu2.R, imu2.bias, gyro2.mean(0))
    print("written to", save_mount(Ry, bias2, "heading from a %.0f deg nose-down tilt: %s" % (tilt, why2),
                                   a.mount, yaw_measured=True, r_measured=True), flush=True)
    return 0


def cmd_calibrate(a):
    imu = Imu(DaemonImu(a.url), a.mount)
    print("Hold Huey STILL for %.0f s. Any pose will do: this measures the gyro's own drift." % STILL_S)
    gyro, _, note = imu.still_window()
    print(note)
    if gyro is None:
        return 1
    bias = imu.bias + gyro.mean(0)
    print("gyro bias %7.4f %7.4f %7.4f rad/s (%.2f %.2f %.2f deg/s)"
          % (*bias, *(bias / DEG)))
    if not a.write:
        print("\nREAD ONLY. Rerun with --write.")
        return 0
    print("written to", save_mount(imu.R, bias, "gyro bias from %s" % note, a.mount))
    return 0


def rebias(R_new, R_old, b_old, mean_measured):
    """The gyro bias, re-expressed for a mounting rotation that has just CHANGED.

    `convert` subtracts the bias AFTER rotating: w = R @ raw - b. So a bias measured under R_old is a
    vector in the OLD body frame, and writing it beside a new R silently rotates it away from the thing it
    cancels. Measured on the board 2026-10-05 00:36: `arm` wrote a 55 deg rotation beside a bias collected
    under identity, and a robot standing perfectly still then read 2.2 deg/s - just over the 2.0 deg/s
    stillness gate, so the next hold could never fire and Leif would have held the pose for ever.

      mean_measured = R_old @ raw_mean - b_old   ->   raw_mean = R_old^T (mean_measured + b_old)
      b_new = R_new @ raw_mean
    """
    R_new, R_old = np.asarray(R_new, float), np.asarray(R_old, float)
    return R_new @ R_old.T @ (np.asarray(mean_measured, float) + np.asarray(b_old, float))


def level_rotation(v):
    """The rotation that takes the measured down direction `v` onto [0, 0, -1], about the axis between
    them. It fixes roll and pitch and leaves YAW undetermined, because a level robot gives no heading."""
    v = np.asarray(v, float)
    v = v / np.linalg.norm(v)
    want = np.array([0.0, 0.0, -1.0])
    axis = np.cross(v, want)
    s, c = float(np.linalg.norm(axis)), float(v @ want)
    if s < 1e-9:
        return np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    k = axis / s
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + K * s + K @ K * (1 - c)


def angle_between_deg(a, b):
    """Degrees between two directions. Used to refuse a still window that is still in the WRONG pose."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b)
    return float(math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b))))))


def cmd_learn(a):
    """Measure the mounting rotation from a level robot. Yaw stays unknown, and this says so."""
    imu = Imu(DaemonImu(a.url), a.mount)
    print("Stand Huey LEVEL on a flat surface and hold him STILL for %.0f s." % STILL_S)
    gyro, grav, note = imu.still_window()
    print(note)
    if gyro is None:
        return 1
    # the rotation that takes the measured down direction onto [0, 0, -1], about the axis between them.
    # It fixes roll and pitch and leaves YAW undetermined, because a level robot gives no heading.
    v = grav.mean(0)
    v = v / np.linalg.norm(v)
    R = level_rotation(v) @ imu.R
    bias = rebias(R, imu.R, imu.bias, gyro.mean(0))
    tilt_was = roll_pitch_deg(v)
    print("the chip was mounted %+.1f deg of roll and %+.1f deg of pitch off level" % tilt_was)
    print("R =", np.round(R, 4).tolist())
    print("gyro bias %7.4f %7.4f %7.4f rad/s" % tuple(bias))
    print("\nYAW IS NOT MEASURED by this: a level robot tells you nothing about which way the chip's X arrow\n"
          "points. Measure it with `imu.py yaw --write`, holding Huey nose down. This write clears any\n"
          "heading measured before it, because it has just changed the rotation that heading was measured on.")
    if not a.write:
        print("\nREAD ONLY. Rerun with --write.")
        return 0
    print("written to", save_mount(R, bias, "mounting rotation and gyro bias from %s" % note, a.mount,
                                   yaw_measured=False, r_measured=True))
    return 0


def cmd_yaw(a):
    """Measure the heading of the chip from a nose-down tilt. Nothing is torqued and nothing moves."""
    imu = Imu(DaemonImu(a.url), a.mount)
    if imu.note:
        print("note:", imu.note)
    secs = float(getattr(a, "still_s", None) or STILL_S)     # a test shortens the window; a person does not
    hz = float(getattr(a, "still_hz", None) or HZ)
    print("Tip Huey NOSE DOWN by about %.0f degrees (beak toward the floor, no roll) and hold STILL for "
          "%.0f s." % (30.0, secs))
    gyro, grav, note = imu.still_window(secs, hz)
    print(note)
    if gyro is None:
        return 1
    v = grav.mean(0)
    v = v / np.linalg.norm(v)
    psi, Rz, tilt = solve_yaw(v)
    print("tilt %.1f deg from level, leaning toward %+.1f deg off the nose" % (tilt, math.degrees(psi)))
    if tilt < YAW_MIN_TILT_DEG:
        print("\nFAIL: %.1f deg of tilt is not enough to read a heading from (need %.0f). Tip him further "
              "nose down and run it again. Nothing was written." % (tilt, YAW_MIN_TILT_DEG))
        return 1
    R = Rz @ imu.R
    near = round(math.degrees(psi) / 90.0) * 90
    print("the chip is mounted %+.1f deg about Z from pointing at the nose%s" % (
        math.degrees(psi), " (a %d degree turn, so it is screwed on square)" % near
        if abs(math.degrees(psi) - near) < 8 else " (not a right angle: it is glued on skew)"))
    print("R =", np.round(R, 4).tolist())
    chk = Rz @ v                              # the same measurement, through the new R
    print("with this R the nose-down lean lands on %+.3f %+.3f %+.3f, which should be +X and near-zero Y"
          % tuple(chk))
    if not a.write:
        print("\nREAD ONLY. Rerun with --write.")
        return 0
    print("written to", save_mount(R, rebias(R, imu.R, imu.bias, gyro.mean(0)),
                                   "heading from a %.0f deg nose-down tilt: %s" % (tilt, note),
                                   a.mount, yaw_measured=True, r_measured=True))
    return 0


def cmd_state(a):
    """What the gate sees. Exit 0 measured, 1 not measured, so a shell can gate on it."""
    st = mount_state(a.mount)
    print(json.dumps(st, indent=1))
    if not st["r_measured"] or not st["yaw_measured"]:
        print("\nNOT MEASURED: %s" % st["why"])
        return 1
    print("\nmeasured %s" % st["when"])
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["scan", "check", "tilt", "motion", "arm", "calibrate", "learn", "yaw", "state"])
    ap.add_argument("--url", default=DAEMON)
    ap.add_argument("--mount", default=MOUNT)
    ap.add_argument("--write", action="store_true", help="calibrate/learn: save the result")
    ap.add_argument("--secs", type=float, default=120.0, help="tilt: how long to run")
    ap.add_argument("--hz", type=float, default=10.0, help="tilt: refresh rate")
    ap.add_argument("--deg", type=float, default=15.0, help="motion: how far Huey must be tilted to count")
    ap.add_argument("--still", type=float, default=5.0, help="arm: how long the hold must be")
    ap.add_argument("--within", type=float, default=30.0, help="arm: degrees from the expected upright")
    ap.add_argument("--with-yaw", action="store_true", help="arm: ask for a second, nose-down hold and measure the heading too")
    # In the SENSOR's own frame, not the trunk's, and before the first calibration nobody knows what that is:
    # measured 2026-10-05 01:25, a still Huey read gravity (-0.868, -0.470, -0.160), 81 deg off (0,0,-1),
    # because the chip sits on a face that is not horizontal. "--expect 0,0,-1" would have waited forever and
    # called it "no still window", which reads like a moving robot. Leave it off until a mount file exists.
    ap.add_argument("--expect", default=None, help="arm: the SENSOR-frame down vector when Huey stands, x,y,z. "
                    "Omit it before the first calibration: the sensor frame is the unknown being measured")
    a = ap.parse_args(argv)
    return {"scan": cmd_scan, "check": cmd_check, "tilt": cmd_tilt, "motion": cmd_motion, "arm": cmd_arm, "calibrate": cmd_calibrate,
            "learn": cmd_learn, "yaw": cmd_yaw, "state": cmd_state}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
