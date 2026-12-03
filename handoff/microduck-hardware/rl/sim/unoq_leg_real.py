#!/usr/bin/env python3
"""unoq_leg_real.py -- the Microduck walking policy on the real UNO Q, driving the real left leg.

Goal microduck-assembly-86 (Leif 2026-10-03 16:32: "Could you actually run the Microduck code on the
Arduino? ... I also hook up the left leg so you ... actually run it walking in real life").
Task: ~/dev/assembly-guide/agent/unoq-left-leg-real-task.md. Written by foreman/microduck-assembly.8.

Sim-in-the-loop, 50 Hz. Every tick, on the UNO Q's Linux side:
  1. obs(61) is built by sim/run_policy.Runner from a MuJoCo duck (trunk, IMU, right leg, head);
     with --obs-left real the 5 left-leg q/qdot slots come from the real servos instead.
  2. the walking ONNX (sim/policies/BEST_alpha_walking.onnx) runs on one A53 core (onnxruntime, 1 thread).
  3. ONE bus_batch RouterBridge call (MCU sketch servo-bus-control/mcu, D0/D1 -> URT-2 -> HD-1910s)
     carries one sync write of the left-leg goal positions + one 15-byte telemetry read per left servo.
  4. MuJoCo steps 4 x 5 ms with all 14 targets, so the policy keeps seeing a whole duck.
  Logged per tick: obs/inference/bus/sim/loop ms, target vs measured per joint, temperature, voltage.

Subcommands (real-bus ones run ON THE BOARD; `remote` runs them there from the Mac):
    dry         fake servos on a fake bus, same packets, same loop, on this machine.  No hardware.
    scan        PING every id 0..253 at 1 Mbit/s, read model/position/voltage/temp/return delay.  No motion.
    calib       torque off; Leif holds the leg in the STAND pose; reads every mapped servo's zero.  No motion.
    delay0      write return-delay (reg 7) = 0 on every mapped servo, EEPROM unlock/lock, read back.  No motion.
    timing      on-board timing: N policy inferences + obs build + read-only bus_batch round trips.  No motion.
    run         the staged powered run (25 % 10 s, 50 % 10 s, 100 % 20 s). Refuses without Leif's ticked GO.
    prep        (Mac) build the aarch64 python dir ahead of time (no board needed).
    deploy      (Mac) build the aarch64 python dir + the compiled MuJoCo model, push everything to the board.
    remote ...  (Mac) run a subcommand on the board over adb, stop the servo-bus-control daemon first
                (one bus owner, ever), pull the logs back to out/unoq-leg/.

    PY=/Applications/FreeCAD.app/Contents/Resources/bin/python
    $PY sim/unoq_leg_real.py dry --seconds 10                 # Mac, fake bus
    $PY sim/unoq_leg_real.py deploy                           # board on USB
    $PY sim/unoq_leg_real.py remote scan
    $PY sim/unoq_leg_real.py remote timing
    $PY sim/unoq_leg_real.py remote calib                     # Leif holds the leg in STAND
    $PY sim/unoq_leg_real.py remote run --go docs/UNOQ-LEFT-LEG-SAFETY-LEIF-2026-10-03.md

Calibration lives in sim/unoq_leg_calib.json. An id or zero that is null there was not measured; the joint
then runs in simulation only. Nothing is guessed: `run` refuses until at least one joint has id + zero.

Safety (memory servo-bench-power-first, task "Safety first"): torque off on Ctrl-C, on any servo >= 55 C,
on voltage < 6.0 V twice in a row, on 3 missed replies in a row, on |target - measured| > 0.6 rad for
0.5 s; every stop is verified by reading torque-enable back. Ramp to STAND over 3 s at a 600 step/s cap
before the policy takes over. Stages advance only when the stage before ended clean.
"""
import collections
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import common  # noqa: E402
from common import CTRL_DT, DECIMATION, DEFAULT_POSE, JOINT_NAMES  # noqa: E402

BUSDIR = os.path.join(ROOT, "electronics", "bringup-2026-10-02-unoq-bus")
CALIB = os.path.join(HERE, "unoq_leg_calib.json")
OUT = os.path.join(ROOT, "out", "unoq-leg")
POLICY = os.path.join(common.POLICY_DIR, "BEST_alpha_walking.onnx")
# The home pose EVERY number in this file is measured from: the obs offset, the ramp target and the
# base the policy's actions are added to. It is ours until load_policy() reads a different one out of
# the ONNX itself (xgoduck_getup.onnx trains around hip pitch +-0.349 / ankle -+0.349, not our
# +-0.457924 / -+0.452984; feeding it our pose is a 6 degree lie on four joints and then adds its
# actions to the wrong base). Nothing reads common.DEFAULT_POSE for control any more.
POSE0 = DEFAULT_POSE.astype(float)
LEFT = JOINT_NAMES[:5]                       # left_hip_yaw .. left_ankle, action/ctrl index 0..4
# Which joints this process may drive. JOINTS is always a prefix of JOINT_NAMES, so the index of a joint
# here IS its ctrl / action / obs index; nothing below has to translate. Default = the left leg alone, the
# 2026-10-03 bench. set_joints("all") widens it to the whole duck (both legs + head) for Huey walking.
JOINTS = list(LEFT)
HEAD = JOINT_NAMES[5:9]                      # neck_pitch, head_pitch, head_yaw, head_roll (ctrl index 5..8)
# Pollen's own numbering (electronics/bringup-2026-09-25/firmware/src/model.rs JOINT_IDS), and what the
# servo-bus-control registry calls each ID. Used only to pre-fill a blank calib: a zero still has to be read.
POLLEN_IDS = {"left_hip_yaw": 20, "left_hip_roll": 21, "left_hip_pitch": 22, "left_knee": 23, "left_ankle": 24,
              "neck_pitch": 30, "head_pitch": 31, "head_yaw": 32, "head_roll": 33,
              "right_hip_yaw": 10, "right_hip_roll": 11, "right_hip_pitch": 12, "right_knee": 13,
              "right_ankle": 14}
OBS_Q, OBS_QD = 6, 20                        # obs slots: q - POSE0 at 6..19, qdot at 20..33
OBS_GYRO, OBS_GRAV = 0, 3                    # obs slots: angular velocity rad/s at 0..2, projected gravity at 3..5
# How many ticks in a row the real IMU may fail before the run stops. At 50 Hz this is 0.2 s. The policy is
# the thing that decides which way up Huey is, so running it on a stale gravity vector is worse than stopping.
IMU_MISS_MAX = 10


MAX_QD = 9.7      # rad/s. HD-1910 no-load at 6.0 V is 92 rpm = 9.63 rad/s -- the fastest the motor
                  # can physically turn, so a derived velocity is CLAMPED here rather than reported
                  # above it.
BAD_READ_QD = 3 * MAX_QD   # A position that moved three times faster than the motor can turn did not
                  # move: it was read wrong. That is NaN, not a clamp. The two thresholds have to be
                  # different, and the first version of this had only one, set at MAX_QD -- which is
                  # exactly the per-tick rate cap (92 rpm x 0.02 s = 0.1927 rad), so every legitimate
                  # full-speed tick was thrown away as garbage. The dry selftest caught it: the duck
                  # stopped reaching BALANCE and WANDER because every fast joint reported no velocity.


def derive_qd(q_now, q_prev, dt):
    """Joint velocity from two measured POSITIONS, because the servo's speed register is not usable.

    Measured 2026-10-05 on act01_ticks.jsonl, 129 ticks of a live velstand run, comparing the speed
    register against the same joints' positions differentiated between ticks:

        servo      qd REPORTED      qd from d(pos)     ratio
        120            0.0000             0.0767        --      (register reads exactly zero)
        21             0.0506             4.9854         99x
        22             0.0153             1.9942        130x
        23             0.0522             5.6757        109x
        24             0.0368             5.2155        142x
        11             0.0476             6.1743        130x
        14             0.0506             5.7524        114x

    The legs were swinging at up to 6.2 rad/s and the register reported 0.05. The error is not a
    constant, so it is not a unit conversion anyone can correct -- it ranges from 99x to 142x and one
    servo reports a flat zero while it moves. In sim the same net peaks at 125 rpm (13 rad/s) and
    gets up in 0.58 s; on the robot it was being told every joint was standing still, and a get-up
    policy that cannot see motion will not commit to a dynamic move.

    NaN in, NaN out: a joint that did not answer this tick or last has no velocity, and a value
    faster than the motor can physically turn is discarded rather than passed on as a measurement.
    """
    q_now = np.asarray(q_now, float)
    q_prev = np.asarray(q_prev, float)
    if dt is None or dt <= 0:
        return np.full(q_now.shape, np.nan)
    qd = (q_now - q_prev) / dt
    qd[~np.isfinite(qd)] = np.nan
    qd[np.abs(qd) > BAD_READ_QD] = np.nan          # not a measurement: a misread position
    return np.clip(qd, -MAX_QD, MAX_QD)            # the motor cannot turn faster than this


def obs_from_body(obs, q_meas, qd_meas, home, nj, commanded=None):
    """Write Huey's OWN joints over the shadow duck's in a policy observation, in place.

    RunPolicy.obs() fills the joint block from `d.qpos`/`d.qvel` -- the MuJoCo shadow stepped beside
    the real robot. That shadow follows every command perfectly, because nothing in sim resists it.
    A loop that does not overwrite this block is closed on itself: small command, shadow obeys
    exactly, observation barely changes, small command. Measured 2026-10-05 on
    aboff002_ticks.jsonl -- 82 unbroken seconds, 4103 ticks, tracking error 1-5 counts, nothing
    clipped, and the widest thing velstand asked for was a 28.5 deg knee bend with a 1.5 deg
    standard deviation. The net was driving a duck that does not exist.

    This function exists so that there is ONE such path. run_loop had it behind --obs-left real and
    huey_alive_board never got it; both now call this.

    Three sources per joint, and the caller is told which it got:
      real    -- the servo answered. q_meas[i] is its measured angle.
      cmd     -- no measurement, but the caller passed what it commanded that joint to do. Used for
                 a held joint (121, hold:true) and for a joint with no servo in the map (13, 112).
                 Its VELOCITY goes in as 0.0, not as the shadow's: we commanded a position and we
                 did not measure a speed, so claiming it is moving is the one thing we know we
                 cannot support.
      shadow  -- neither. The sim value is left alone, and it is reported, never hidden.

    `home` is the pose the obs block is an offset from (RunPolicy.home / POSE0). Returns
    {"real": [...], "cmd": [...], "shadow": [...]} of joint indices.
    """
    q_meas = np.asarray(q_meas, float)
    qd_meas = np.asarray(qd_meas, float)
    home = np.asarray(home, float)
    cmd = None if commanded is None else np.asarray(commanded, float)
    got = {"real": [], "cmd": [], "shadow": []}
    for i in range(nj):
        if not np.isnan(q_meas[i]):
            obs[OBS_Q + i] = q_meas[i] - home[i]
            obs[OBS_QD + i] = 0.0 if np.isnan(qd_meas[i]) else qd_meas[i]
            got["real"].append(i)
        elif cmd is not None and not np.isnan(cmd[i]):
            obs[OBS_Q + i] = cmd[i] - home[i]
            obs[OBS_QD + i] = 0.0
            got["cmd"].append(i)
        else:
            got["shadow"].append(i)
    return got


def set_joints(which):
    """'left' (the 5 left-leg joints), 'legs' (both legs, head held), 'all' (both legs + head)."""
    global JOINTS
    if which == "left":
        JOINTS = list(LEFT)
    elif which == "legs":
        JOINTS = list(JOINT_NAMES)            # the head is in the map but held: see HOLD in run_loop
    elif which == "all":
        JOINTS = list(JOINT_NAMES)
    else:
        raise ValueError("--joints must be left, legs or all, not %r" % which)
    return JOINTS
COUNTS_PER_RAD = 4096 / (2 * np.pi)          # HD-1910 spec: 12 bit, 360 deg (electronics/bringup-2026-09-25/firmware/src/model.rs)
TEMP_MAX, V_MIN, MISS_MAX = 55, 6.0, 3
RAIL_EVERY = 250        # ticks between "rail ..." lines, 5 s at 50 Hz
# HD-1910 datasheet range is 4.8-8.4 V. Two 6.4 V LiFePO4 packs in series read about 13 V and would cook
# every servo on the bus, so this stop fires on ONE fresh read, cannot be switched off by --no-stops or
# --touch, and is checked read-only before anything is torqued (2026-10-04, .34 relaying .36's advice to
# Leif to put two packs in series).
V_MAX = 8.4
STALL_LOAD, STALL_S, STALL_CAP = 900, 1.0, 60   # load of 1000 for this long -> torque limit down, then off
TRACK_MAX_RAD, TRACK_MAX_S = 0.6, 0.5
RAMP_S, RAMP_SPEED = 3.0, 600                # steps/s cap during the ramp to STAND
READ_WAIT_US = 3000   # How long the daemon is asked to keep the read window open, microseconds.
#
# TESTED AT 5000 AND PUT BACK. The hypothesis was that 3000 was too short to read our own joints. A position read is ONE sync read
# (0xFE 0x82 [56,6]+ids): every servo answers in turn inside a single transaction, each after its
# own return delay. These servos report return_delay_us = 506 (reg 7, read back off the EEPROM
# 2026-10-05) and a position+speed+load row is 12 bytes = 120 us at 1 Mbit, so EIGHT joints need up
# to 8 x (506 + 120) = about 5 ms and sixteen need about 10 ms. We were asking 3 ms for all of them.
#
# A sync read TRUNCATES rather than corrupts: when the window closes, every servo after the cut is
# simply absent from the stream. That is the whole shape of what was measured on 2026-10-05 --
# 7.9 joints of 8 read while Huey held still, 1.5 to 2.5 while he moved (a working servo answers at
# the slow end of its spread), and a different "faulty" servo blamed each run, because it was never
# a servo, it was a POSITION IN THE CHAIN. Whoever was late in the order fell off the end.
#
# Found by foreman/microduck-assembly.34.5, who measured the bus from the daemon side during the
# same run and found it clean: every servo read every 20.1 ms, 98.9% clean, WHILE MOVING -- including
# servo 23, which read at 47.3/s throughout the second its 1.0 s "silence" killed one of these runs.
# It was answering them the whole time it was not answering us.
#
# MEASURED 2026-10-05, and it refutes that: widening the window to 5000 made it WORSE, twice.
#
#   wait 3000: 500 ticks, ran the full 10 s, 7.90 and 7.87 joints read on quiet ticks, 5.56 overall
#   wait 5000:  54 ticks, died at 1.06 s, 2.92 joints on quiet ticks, 1.85 overall
#   wait 5000:  52 ticks, died at 1.02 s, 2.58 joints on quiet ticks, 1.86 overall
#
# There is also an argument against truncation that needs no experiment: at 3000 us the loop reads
# 7.9 of 8 joints AT REST. A window structurally too short for eight servos would truncate at rest
# too, and it does not -- the loss is motion-dependent, so the window length is not what decides it.
# The daemon's own sweep reads every servo every 20.1 ms at 98.9% clean DURING the same motion
# (.34.5's measurement), so the bus is healthy and it is OUR sync read that loses servos. The
# remaining difference between rest and motion on our side is our own WRITE traffic: under motion
# every tick carries fresh goals, at rest it carries the same ones. That is the next thing to test.
#
# Keep this as a named constant: the value is now a measurement with a date, not a leftover literal.
RUN_SPEED = 0        # 0 = no cap (Leif 18:14 "full speed"; supply drew 0.3 A max on the capped run). Was 3000 steps/s. 0 (no cap) + acc 0 let three servos punch together and pulled the
                     # 5 A supply to 4.4 V on run leg_real_1 (2026-10-03 10:12Z)
RUN_ACC = 0          # 0 = servo maximum. Was 100 (x100 steps/s^2) after run leg_real_1's 4.4 V register reading
BOARD_DIR = "/home/arduino/microduck-leg"
ECHO = True      # does the URT-2 hand our own TX back on RX? Probed by RouterTransport: on the 10-03 bench it does NOT,
                 # and expecting 8 echo bytes made every frame wait out its timeout (bus 31 ms per tick, measured)
BOARD_SERIAL = os.environ.get("CE_UNOQ_SERIAL", "")

# ---- packets: reuse bus.py (bringup 2026-10-02), never rewrite it --------------------------------------
_ns = {"__file__": os.path.join(BUSDIR, "bus.py"), "__name__": "bus_lib"}
exec(open(os.path.join(BUSDIR, "bus.py")).read().replace("\nmain()", ""), _ns)
packet, replies = _ns["packet"], _ns["replies"]


def s16(lo, hi):
    v = lo | hi << 8
    return -(v & 0x7FFF) if v & 0x8000 else v           # Feetech sign bit 15 (servo_live.py)


def smag16(v):
    """A count -> the word this firmware expects. Sign-magnitude, sign in bit 15. Inverse of s16.

    `pos & 0xFFFF` was used for this in three places here and three more in servo-bus-control, and
    it is TWO'S COMPLEMENT: a joint at count -184 goes out as 0xFF48, which the servo reads back as
    -32584. The word it actually reported was 0x80B8. The comment beside one of those masks said it
    "writes back the EXACT raw word the servo just reported", which is the bug written down as the
    fix. Measured 2026-10-05 on servo 112; the same convention was measured on reg 31 by
    foreman/microduck-assembly.34.5 the same night.
    """
    v = int(v)
    return v if v >= 0 else (0x8000 | (-v & 0x7FFF))


def load10(lo, hi):
    """Load register: magnitude in bits 0-9 (0..1000, per mille of the torque limit), direction in bit 10.
    Measured 2026-10-03: raw 1224 = 1024 + 200 = -200 at a 200 torque limit; push vs load correlates 0.39-0.74."""
    v = lo | hi << 8
    return -(v & 0x3FF) if v & 0x400 else (v & 0x3FF)


def telemetry(d):
    """15 bytes from address 56, layout as servo_live.py / servo-bus-control feetech.rs."""
    # position is sign-magnitude too: the knee read 33040 = -272 past the encoder wrap (2026-10-03 09:55:21Z)
    return {"pos": s16(d[0], d[1]), "speed": s16(d[2], d[3]), "load": load10(d[4], d[5]), "volt": d[6] / 10,
            "temp": d[7], "status": d[9], "moving": d[10], "current": s16(d[13], d[14])}


# ---- transports -----------------------------------------------------------------------------------------
class RouterTransport:
    """The real thing: board/bridge.py on /var/run/arduino-router.sock, method bus_batch (MCU sketch
    servo-bus-control/mcu/sketch/sketch.ino). Frames go as msgpack bin, as agent.py sends bus_send's."""

    def __init__(self):
        sys.path.insert(0, os.path.join(BUSDIR, "board"))
        import bridge
        self.b = bridge.Bridge().connect()
        self.b.call("bus_begin", 1000000)
        self.echo = None

    def probe_echo(self, sid):
        global ECHO
        p = packet(sid, 0x01)
        raw = bytes(self.batch([(len(p) + 6, p)])[0])
        ECHO = raw.startswith(p)
        self.echo = ECHO
        return ECHO

    def batch(self, frames, wait_us=None):
        flat = bytearray()
        for expect, pkt in frames:
            flat += bytes([min(expect, 250)]) + pkt
        raw = self.b.call("bus_batch", bytes(flat), int(READ_WAIT_US if wait_us is None else wait_us), timeout=1.0)
        raw = bytes(raw) if not isinstance(raw, (bytes, bytearray)) else raw
        out, k = [], 0
        while k < len(raw):                      # [n, n bytes] per frame, one entry per frame even if n = 0
            n = raw[k]
            out.append(raw[k + 1:k + 1 + n])
            k += 1 + n
        return out


class DaemonTransport:
    """The bus through servo-bus-control's raw door (POST /api/batch), so the Rust daemon stays the only bus
    master and the live page, the saved angle limits and the LED face keep working while a tool drives.

    Same batch() shape as RouterTransport. The door (servo-bus-control src/rawgate.rs) passes ping, read and
    sync read, allows writes only to RAM 40..49, clamps every goal to the servo's SAVED limits, caps the torque
    limit at `cap`, refuses EEPROM, and turns off anything it torqued after 1 s of silence (RAW_QUIET).
    cap=0 is the read-only setting: no torque gets through it.
    """

    def __init__(self, cap=0, who="unoq_leg_real", url=None, timeout=2.0):
        self.cap, self.who = int(cap), who
        self.url = (url or os.environ.get("SERVO_BUS_URL", "http://127.0.0.1:8938")) + "/api/batch"
        self.timeout = timeout
        self.calls = self.clamped = self.retries = 0

    # Reasons the MCU router gives when it was simply busy, not when something is wrong. Each one has
    # been watched to come back on its own within a tick or two. A policy run is 9000 batches long at
    # 50 Hz, so a one-in-a-thousand transient that is not retried ends the run, and on 2026-10-05 at
    # 01:1x one of them ended it on its FIRST batch, 20 ms in, before a single servo moved.
    # Retrying is safe here because every frame this transport sends is idempotent: a goal position is
    # a target, not a step, and a read is a read.
    TRANSIENT = ("router read", "no reply", "router timeout", "EAGAIN", "answered 0 frames")
    # 02:2x: every huey_moving round died 3 to 9 s in on one 504 while the daemon soft-recovered the MCU,
    # which takes 1 to 3 s; 3 tries x 0.2 s gave up after 0.6 s and dropped him limp. Ride out 4 s.
    RETRIES, RETRY_S = 20, 0.2

    def batch(self, frames, wait_us=None):
        import urllib.request
        body = json.dumps({"frames": [bytes(p).hex() for _, p in frames],
                           "expects": [min(int(e), 250) for e, _ in frames],
                           "wait_us": int(READ_WAIT_US if wait_us is None else wait_us), "cap": self.cap, "who": self.who}).encode()
        req = urllib.request.Request(self.url, body, {"Content-Type": "application/json"})
        for attempt in range(self.RETRIES):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    d = json.load(r)
            except OSError as e:       # the daemon is restarting a wedged MCU app; it comes back
                d = {"ok": False, "why": "no reply: %r" % (e,)}
            why = str(d.get("why"))
            if d.get("ok") or not any(t in why for t in self.TRANSIENT):
                break
            self.retries += 1
            time.sleep(self.RETRY_S)
        if not d.get("ok"):
            raise RuntimeError("daemon refused the batch: %s" % d.get("why"))
        self.calls += 1
        self.clamped += int(d.get("clamped", 0))
        return [bytes.fromhex(h) for h in d["replies"]]

    def post_goals(self, goals):
        """The LATEST-WINS goal slot (servo-bus-control POST /api/goals, 9cd9053116d355c7).

        Why this exists, measured on this robot 2026-10-05: the control loop ticks every 20 ms and
        posts a goal-only sync WRITE that costs 29.9 ms, or 44.3 ms when a sync read rides with it.
        The loop holds 50 Hz only because it does not block -- it posts and moves on -- so it feeds
        50 batches a second into a path that serves 23, and the lost joint reads are the overflow.
        That is why 7.9 of 8 joints read back at rest and 1.5 to 2.5 read back while moving.

        This door does not queue. Posting twice before the bus writes REPLACES the value rather than
        scheduling a second write, and the daemon puts the newest goal on the wire as a sync write
        folded into the sweep it already runs. Measured by .34.5, 8 joints at 50 Hz for 4 s: 199
        posts accepted at 49.6 Hz, p50 4.17 ms, p95 5.93 ms flat across the run, 131 bus writes,
        536 posts coalesced away, bus loop 32.9 Hz.

        The reply carries every servo's newest SWEPT telemetry with `age_ms`, so the read comes back
        in the same call -- but `pos` is NULL, never 2048, for a servo the sweep has not reached yet.
        A null is "no reading" and must be treated like a stale one. Defaulting it to centre would
        drive the joint there.
        """
        import urllib.request
        body = json.dumps({"goals": {str(i): int(c) for i, c in goals.items()}, "who": self.who}).encode()
        req = urllib.request.Request(self.url.replace("/api/batch", "/api/goals"), body,
                                     {"Content-Type": "application/json"})
        for attempt in range(self.RETRIES):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    d = json.load(r)
            except OSError as e:
                d = {"ok": False, "why": "no reply: %r" % (e,)}
            why = str(d.get("why"))
            if d.get("ok") or not any(t in why for t in self.TRANSIENT):
                break
            self.retries += 1
            time.sleep(self.RETRY_S)
        if not d.get("ok"):
            raise RuntimeError("the goal door refused the post: %s" % d.get("why"))
        self.goal_posts = getattr(self, "goal_posts", 0) + 1
        return d

    def stop_all(self):
        import urllib.request
        req = urllib.request.Request(self.url.replace("/api/batch", "/api/cmd"),
                                     json.dumps({"op": "stopall"}).encode(), {"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=3).read()
            return True
        except Exception as e:          # noqa: BLE001 - the daemon's 1 s watchdog turns the torque off anyway
            print("STOP ALL did not reach the daemon (%r); its 1 s watchdog turns the torque off" % e, flush=True)
            return False


class FakeServo:
    def __init__(self, sid, pos):
        self.id, self.pos, self.goal, self.torque, self.speed = sid, float(pos), float(pos), 0, 0
        self.delay, self.lock, self.t = 0, 1, time.perf_counter()
        self.vel = 0.0        # PRESENT speed, steps/s -- what the servo just did. `self.speed` above is
                              # the GOAL-SPEED LIMIT from registers 46/47 and is a different quantity;
                              # conflating the two is how the real loop came to read a velocity that was
                              # 99x to 142x too small.

    def advance(self):
        now = time.perf_counter()
        dt, self.t = now - self.t, now
        if self.torque:
            vmax = (self.speed or 6280) * dt     # HD-1910 no-load 92 rpm at 7.4 V = 6280 steps/s (research/hd1910-servo-2026-09-17 README:60)
            step = float(np.clip((self.goal - self.pos) * min(1.0, dt / 0.03), -vmax, vmax))
            self.pos += step
            self.vel = step / dt if dt > 0 else 0.0
        else:
            self.vel = 0.0


class FakeTransport:
    """Fake servos behind the same wire bytes: echo + status packets, sync write 0x83, write 0x03, read 0x02.
    Round trip delay = --fake-rtt-ms (7 ms MEASURED for one RouterBridge call, sketch.ino header)."""

    def __init__(self, ids, start_counts, rtt_ms=7.0, fault=None):
        self.s = {i: FakeServo(i, c) for i, c in zip(ids, start_counts)}
        self.rtt = rtt_ms / 1000.0
        self.dups = {}                                     # id -> [FakeServo, FakeServo]: two servos sharing one id
        self.fault, self.t0 = fault, time.perf_counter()   # (kind, after_s): break on purpose to prove a stop fires

    def arm(self):
        """Start the fault clock HERE -- at the first tick, not at construction.

        Measured 2026-10-05 while biting the busquiet check: loading four ONNX nets and easing to
        the home pose costs about 7 s, and the fault clock had been running the whole time. A fault
        nominally set at 6 s was therefore already live on tick 0, for every kind. The faults still
        fired and were still caught, so nothing was passing that should not have -- but every
        "it took N s to notice" check was measuring from a start that had already gone by, which
        makes a timing assertion that cannot fail. A check that cannot go red is a decoration.

        run_loop and huey_alive_board both call this once, immediately before their first tick.
        """
        self.t0 = time.perf_counter()
        return self

    def faulted(self, kind):
        return self.fault and self.fault[0] == kind and time.perf_counter() - self.t0 > self.fault[1]

    def _status(self, sid, data=()):
        body = [sid, len(data) + 2, 0] + list(data)
        return bytes([0xFF, 0xFF] + body + [(~sum(body)) & 0xFF])

    def batch(self, frames, wait_us=None):
        t0 = time.perf_counter()
        out, wire_bytes = [], 0
        for s in self.s.values():
            s.advance()
        for expect, pkt in frames:
            sid, inst, p = pkt[2], pkt[4], list(pkt[5:-1])
            rx = bytes(pkt)                      # the URT-2 hears its own TX
            if inst == 0x83:
                addr, n = p[0], p[1]
                for k in range(2, len(p), n + 1):
                    sv = self.s.get(p[k])
                    if sv:
                        self._write(sv, addr, p[k + 1:k + 1 + n])
            elif inst == 0x82:
                addr, n = p[0], p[1]
                for i in p[2:]:
                    if i in self.s and not (self.faulted("miss") and i == min(self.s) and n == 4):
                        rx += self._status(i, self._read(self.s[i], addr, n))
            elif self.dups.get(sid) and inst in (0x01, 0x02):
                outs = [self._status(sid, self._read(sv, p[0], p[1]) if inst == 0x02 else ()) for sv in self.dups[sid]]
                n = min(len(o) for o in outs)
                rx += bytes(x & y for x, y in zip(outs[0][:n], outs[1][:n])) + outs[0][n:]   # wired-AND collision
            elif sid in self.s and not (self.faulted("miss") and sid == min(self.s) and inst == 0x02 and p[1] == 15):
                sv = self.s[sid]
                if inst == 0x01:
                    rx += self._status(sid)
                elif inst == 0x03:
                    self._write(sv, p[0], p[1:])
                    rx += self._status(sid)
                elif inst == 0x02:
                    rx += self._status(sid, self._read(sv, p[0], p[1]))
            out.append(rx[:250])
            wire_bytes += len(rx)
        lag = self.rtt + wire_bytes * 10e-6      # 1 Mbit/s 8N1
        while time.perf_counter() - t0 < lag:
            pass
        return out

    def _write(self, sv, addr, data):
        regs = dict(zip(range(addr, addr + len(data)), data))
        if 40 in regs:
            sv.torque = regs[40]
        if 42 in regs and 43 in regs:
            sv.goal = regs[42] | regs[43] << 8
        if 46 in regs and 47 in regs:
            sv.speed = regs[46] | regs[47] << 8
        if 7 in regs:
            sv.delay = regs[7]
        if 55 in regs:
            sv.lock = regs[55]
        if 5 in regs and not sv.lock and regs[5] != sv.id:   # EEPROM id write lands only when unlocked
            self.s.pop(sv.id, None)
            sv.id = regs[5]
            self.s[sv.id] = sv

    def _read(self, sv, addr, n):
        # Registers 58/59 are PRESENT SPEED, and until 2026-10-05 this map had no entry for them, so
        # `mem.get(a, 0)` answered every speed read with a flat ZERO. That is worth stating plainly: the
        # dry selftest could not test a velocity path at all. It fed the policy "nothing is moving" for
        # every joint of every tick and called that a pass -- which is exactly the defect found on the
        # real robot the same day, reproduced inside the test meant to catch it. An absent register that
        # reads 0 is the worst kind of fake: it is indistinguishable from a real measurement of stillness.
        p = int(round(sv.pos))
        v = int(round(max(-32768, min(32767, sv.vel)))) & 0xFFFF   # two's complement, because telemetry()
        #                                 decodes speed with s16(). NOTE: the REAL servo's encoding for
        #                                 this register is unverified -- position is sign-magnitude, so
        #                                 speed may be too. That is one reason the register is not used:
        #                                 the loop differentiates position instead (see derive_qd).
        mem = {3: 0x09, 4: 0x03, 5: sv.id, 7: sv.delay, 40: sv.torque, 55: sv.lock, 56: p & 0xFF, 57: p >> 8,
               58: v & 0xFF, 59: v >> 8,
               62: 55 if self.faulted("volt") else 74, 63: 60 if self.faulted("hot") else 33}
        return [mem.get(a, 0) for a in range(addr, addr + n)]


# ---- the left-leg bus ----------------------------------------------------------------------------------
class LegBus:
    JUMP_MAX = 300   # counts per tick. A DRIVEN servo can do ~126 (6280 steps/s x 20 ms), so anything past
                     # this is not the servo moving itself (2026-10-03 09:03:35: id 2 read pos 0 with a valid
                     # checksum while two servos shared id 1).
    STALE_MS = 60    # How old a swept reading may be and still count as a measurement of NOW, in ms.
                     # The loop ticks every 20 ms and the daemon's sweep runs about 30 Hz, so a
                     # healthy age_ms sits at 20-40 (measured 34 on the first run through this door).
                     # Past 60 the value is older than three of our own ticks, and because velocity
                     # here is DIFFERENTIATED from two positions, a stale pair does not merely report
                     # an old angle -- it invents a speed that never happened.
    GHOST_MAX = 12       # confirmed corrupt reads allowed INSIDE GHOST_WINDOW_S before the bus is broken
    GHOST_WINDOW_S = 5.0  # ...because a lifetime count is a timer, not a fault detector

    # A jump is NOT by itself a ghost, and treating it as one cost most of tonight's runs.
    #
    # ~126 counts/tick bounds what the servo can DRIVE. It says nothing about what gravity can do to a
    # limb: a leg dropping, or a body heaved over by a get-up net, moves faster than the servo could
    # ever turn it, and the encoder reads that perfectly correctly. So the old rule -- first jump
    # latches, run stops, torque off -- fired hardest exactly when the robot was finally doing the
    # thing we wanted. Measured 2026-10-05 02:57:40: roulade died 0.47 s in on "read jump id 24
    # 1492 -> 1061", which is a left ankle dropping 431 counts after torque came on. velstand ran the
    # full 30 s ten minutes earlier with the same settings. That was luck, not a difference between
    # the policies.
    #
    # The two cases are easy to tell apart, and the next read tells you for free:
    #   the limb really moved  -> the next good read is NEAR the jumped-to position
    #   the read was corrupt   -> the next good read SNAPS BACK to near where it was
    # So a jump is held as a question, the tick is still discarded (that value is never trusted), and
    # the following read answers it. Only confirmed corruption counts against GHOST_MAX, and only
    # running out of budget stops the run -- a bus corrupting reads that often is a real fault.
    #
    # Every other stop is untouched: over-voltage, temperature, voltage, missed replies, IMU, STOP file.

    def __init__(self, tr, ids, ghost_max=None):
        self.tr, self.ids = tr, list(ids)
        self.last = {}
        self.ghosts = 0                          # jumps the next read snapped back from: corrupt
        self.fast = 0                            # jumps the next read agreed with: the limb really moved
        self.pending = {}                        # id -> (from, to, tick): a jump waiting to be judged
        self.ghost_max = self.GHOST_MAX if ghost_max is None else ghost_max
        self.ghost_window_s = self.GHOST_WINDOW_S
        self.ghost_ticks = collections.deque()   # tick index of each confirmed corrupt read
        self.ghost_log = []                      # {tick, id, volt, from, to} per confirmed ghost
        self.goal_door = False                   # STEP 1: goals go to POST /api/goals, reads stay on /api/batch
        self.read_from_door = False              # STEP 2: positions come from the door's reply; no read of our own
        self.door = None                         # the last goal-door reply, or None if this tick did not post
        self.door_at = None                      # perf_counter when that reply arrived
        self.jump = None                         # (id, from, to): latched ONLY once the budget is spent

    @staticmethod
    def rd(sid, addr, n):
        p = packet(sid, 0x02, [addr, n])
        return ((len(p) if ECHO else 0) + 6 + n, p)

    # The MCU's bus_batch drops a frame longer than this and the daemon then answers
    # "bus_batch answered 0 frames for N", which looks exactly like a dead bus. Measured on the live
    # board 2026-10-05 01:2x by growing one sync write a servo at a time: 7 servos at reg 41 is 64
    # bytes and goes through, 8 servos is 72 bytes and does not. Sync READS are unaffected -- a read of
    # all 10 is an 18-byte frame asking for 120 bytes back, and that works.
    # This is why the whole duck never ran while one leg did: five joints fit in one frame, ten do not.
    MAX_FRAME = 64

    @classmethod
    def sync(cls, addr, entries):
        """One sync write, or SEVERAL when the servos do not fit in one frame. Returns a list."""
        n = len(entries[0][1])
        per = 1 + n                                   # bytes this frame spends per servo
        head = 6 + 2                                  # ff ff fe len instr checksum, plus addr and n
        fit = max(1, (cls.MAX_FRAME - head) // per)
        out = []
        for k in range(0, len(entries), fit):
            params = [addr, n]
            for sid, data in entries[k:k + fit]:
                params += [sid] + list(data)
            p = packet(0xFE, 0x83, params)
            out.append((len(p) if ECHO else 0, p))
        return out

    TEL_EVERY = 25   # ticks between volt/temp/status/current reads (2 per second at 50 Hz; 10 made the walk uneven, Leif 23:33)

    def tick(self, goals=None, speed=None, fast=True):
        """ONE bus_batch. Bytes are what costs (~0.08 ms each over the Linux->MCU bridge, measured 2026-10-03):
        goal-only sync write (2 bytes/servo; speed and acc registers are set when speed is given), then ONE
        sync read (0x82) of position + speed (4 bytes/servo), and every TEL_EVERY ticks voltage + temperature.
        fast=False: the old per-servo 15-byte reads. -> ({id: telemetry|None}, ms)."""
        frames = []
        # STEP 1 of the cutover (.34.5's order, one change at a time): the GOALS go through the
        # latest-wins door and the sync read stays exactly as it was. A goal carrying a speed limit
        # does not -- the door writes the goal register only, 2 bytes a servo, and the ramp needs
        # registers 41..47. The ramp is 3 s at startup and is not where the loop is starving.
        self.door = None
        if goals and speed is None and getattr(self, "goal_door", False) and hasattr(self.tr, "post_goals"):
            t_d = time.perf_counter()
            self.door = self.tr.post_goals(goals)
            self.door_at = time.perf_counter()     # when the reply ARRIVED, not when someone reads it
            self.door_ms = (self.door_at - t_d) * 1000
            self.door_posts = getattr(self, "door_posts", 0) + 1
            goals = None                       # they are on their way; do not also put them on the wire here
        if goals:
            if speed is None:
                frames += self.sync(42, [(i, [c & 0xFF, c >> 8]) for i, c in goals.items()])
            else:
                frames += self.sync(41, [(i, [RUN_ACC, c & 0xFF, c >> 8, 0, 0, speed & 0xFF, speed >> 8]) for i, c in goals.items()])
        self.n_ticks = getattr(self, "n_ticks", 0) + 1
        # STEP 2 of the cutover: the positions come back in the goal door's own reply, from the
        # sweep the daemon already runs, so the loop issues NO read of its own. That is the change
        # that removes the 50-into-23 queue -- the tick stops being a write AND a read on a path
        # that serves 23 a second, and becomes one 4-to-5 ms post.
        #
        # Two rules from .34.5, both of which bite if ignored:
        #   pos comes back NULL, never 2048, for a servo the sweep has not reached. A null is "no
        #   reading" and goes to judge() as one. Defaulting it to centre would DRIVE the joint there.
        #   age_ms is the freshness, not fresh_tel. A value older than STALE_MS is not a measurement
        #   of now, and the policy differentiates positions to get velocity, so a stale pair invents
        #   a speed that never happened.
        if self.door is not None and getattr(self, "read_from_door", False):
            got = {}
            stale = 0
            for s in self.door.get("servos", []):
                i = s.get("id")
                if i not in self.ids:
                    continue
                if s.get("pos") is None:
                    continue
                age = s.get("age_ms")
                if age is not None and age > self.STALE_MS:
                    stale += 1
                    continue
                got[i] = {"pos": int(s["pos"]), "speed": int(s.get("speed") or 0),
                          "load": s.get("load"), "volt": s.get("volt"), "temp": s.get("temp"),
                          "current": s.get("current"), "status": None, "moving": None,
                          "fresh_tel": True, "age_ms": age}
            self.door_stale = getattr(self, "door_stale", 0) + stale
            self.door_read_n = getattr(self, "door_read_n", 0) + len(got)
            self.door_read_ticks = getattr(self, "door_read_ticks", 0) + 1
            return {i: self.judge(i, got.get(i)) for i in self.ids}, getattr(self, "door_ms", 0.0)
        nw = len(frames)
        want_tel = not fast or self.n_ticks % self.TEL_EVERY == 1
        if fast:
            p = packet(0xFE, 0x82, [56, 6] + list(self.ids))       # position, speed, load (load = the torque sensor)
            frames.append((len(self.ids) * 12 + (len(p) if ECHO else 0), p))
            if want_tel:
                # 62 volt, 63 temp, 64 -, 65 status, 66 moving, 67-68 -, 69-70 current (LED matrix, Leif 22:26 "servo current")
                p2 = packet(0xFE, 0x82, [62, 9] + list(self.ids))
                frames.append((len(self.ids) * 15 + (len(p2) if ECHO else 0), p2))
        else:
            frames += [self.rd(i, 56, 15) for i in self.ids]
        t0 = time.perf_counter()
        raws = self.tr.batch(frames)
        ms = (time.perf_counter() - t0) * 1000
        got = {}
        if fast:
            for r in replies(bytes(raws[nw]), bytes(frames[nw][1])):
                if len(r["data"]) == 6:
                    d = r["data"]
                    got[r["id"]] = {"pos": s16(d[0], d[1]), "speed": s16(d[2], d[3]), "load": load10(d[4], d[5])}
            if want_tel and len(raws) > nw + 1:
                self.tel_cache = getattr(self, "tel_cache", {})
                for r in replies(bytes(raws[nw + 1]), bytes(frames[nw + 1][1])):
                    d = r["data"]
                    if len(d) in (2, 9):
                        self.tel_cache[r["id"]] = {"volt": d[0] / 10, "temp": d[1], "t_tick": self.n_ticks,
                                                   "status": d[3] if len(d) == 9 else None,
                                                   "moving": d[4] if len(d) == 9 else None,
                                                   "current": s16(d[7], d[8]) if len(d) == 9 else None}
            cache = getattr(self, "tel_cache", {})
            for i in list(got):
                c = cache.get(i, {})
                got[i].update(volt=c.get("volt"), temp=c.get("temp"), current=c.get("current"), status=c.get("status"),
                              moving=c.get("moving"),
                              fresh_tel=c.get("t_tick") == self.n_ticks)
        else:
            for (exp, pkt), raw in zip(frames[nw:], raws[nw:]):
                r = replies(bytes(raw), bytes(pkt))
                if r and len(r[0]["data"]) == 15:
                    got[pkt[2]] = dict(telemetry(r[0]["data"]), fresh_tel=True)
        tel = {}
        for i in self.ids:
            tel[i] = self.judge(i, got.get(i))
        return tel, ms

    def door_report(self):
        """What the goal door did, or why there is nothing to say about it."""
        if not self.goal_door:
            return {"used": False, "why": "the goal door was not switched on for this run"}
        d = self.door or {}
        return {"used": True, "posts": getattr(self, "door_posts", 0),
                "last_post_ms": round(getattr(self, "door_ms", 0.0), 2),
                # From the daemon's own reply, so these are its counters and not ours.
                "bus_writes": d.get("writes"), "write_fails": d.get("write_fails"),
                "coalesced_total": d.get("coalesced_total"), "bus_hz": d.get("hz"),
                "age_ms": None if not d.get("servos") else
                          sorted(x.get("age_ms") for x in d["servos"] if x.get("age_ms") is not None)[len(
                              [x for x in d["servos"] if x.get("age_ms") is not None]) // 2]
                          if any(x.get("age_ms") is not None for x in d["servos"]) else None,
                "read_from_door": bool(getattr(self, "read_from_door", False)),
                "joints_read_per_tick": (None if not getattr(self, "door_read_ticks", 0) else
                                         round(self.door_read_n / self.door_read_ticks, 2)),
                "readings_dropped_as_stale": getattr(self, "door_stale", 0),
                "stale_ms": self.STALE_MS,
                "note": "write_fails climbing means the MCU is refusing frames and nothing is moving "
                        "no matter what the post said; bus_hz collapsing while post latency stays "
                        "good is lock starvation (.34.5, both shipped and fixed 2026-10-05)"}

    def forget_telemetry(self):
        """Throw away cached volts and temps so the next tick judges only what it just read.

        tel_cache survives everything, which is right during a run -- telemetry comes back every
        TEL_EVERY ticks and the ticks in between reuse it with fresh_tel=False. It is wrong across
        the SETUP/RUN boundary: easing to the home pose fills this cache before the run starts, and
        tick 0 then stops on a reading taken seconds earlier. Measured 2026-10-05: --fake-fault hot
        --fake-fault-at 6 ended at 0.02 s even after FakeTransport.arm() moved the fault clock,
        because the 60 C had already been cached during the ramp.
        """
        self.tel_cache = {}

    def judge(self, i, t):
        """Decide what one servo's read is worth, and keep the ghost/fast books. Returns the
        telemetry to hand the policy, or None when this tick's value for `i` is not trustworthy.

        Separate from tick() so it can be tested without a bus: see sim/test_jump_verdict.py."""
        if t is not None and i in self.pending:
            frm, to, _ = self.pending.pop(i)
            if abs(t["pos"] - to) <= self.JUMP_MAX:
                # The limb really is where the jump said. It moved faster than the servo can drive,
                # which is what gravity does to a leg. Accept it and carry on.
                self.fast += 1
                self.last[i] = t["pos"]
                return t
            # It snapped back towards where it was, so the jumped-to value was corrupt. Fall through:
            # self.last[i] is still the pre-jump position, so t is judged against that.
            self.ghosts += 1
            # A RATE, not a lifetime total. Measured 2026-10-05 04:29: aliveleif6 ran 13.12 s and
            # ended on "13 corrupt reads, over the budget of 12" -- about one per second, on a bus
            # that was otherwise working, with the robot still being driven. A cumulative budget on
            # a loop that is meant to run forever is not a fault detector, it is a countdown: any
            # non-zero corruption rate exhausts it eventually, so the run length is set by the
            # budget rather than by anything about the robot. This is the same mistake the
            # missed-reply counter made (see Silence), found the same way, two hours apart.
            #
            # What a broken bus looks like is corruption ARRIVING FAST. So only the ghosts inside
            # the last GHOST_WINDOW_S count, and the run ends when that many land in that window.
            self.ghost_ticks.append(self.n_ticks)
            # The rail AT THE MOMENT the corruption was confirmed, so the next run can answer
            # whether power is what corrupts the line. The two roulade runs could not: 64 % and
            # 75 % of their ticks were already under 5 V, so a ghost landing under 5 V proves
            # nothing without the per-ghost reading, and nothing recorded one.
            self.ghost_log.append({"tick": self.n_ticks, "id": i,
                                   "volt": (t or {}).get("volt"), "from": frm, "to": to})
            horizon = self.n_ticks - int(round(self.ghost_window_s / CTRL_DT))
            while self.ghost_ticks and self.ghost_ticks[0] < horizon:
                self.ghost_ticks.popleft()
            if len(self.ghost_ticks) > self.ghost_max:
                self.jump = self.jump or (i, frm, to)
        if t and i in self.last and abs(t["pos"] - self.last[i]) > self.JUMP_MAX:
            # Not a verdict yet: a question for the next read. The value itself is never trusted.
            self.pending[i] = (self.last[i], t["pos"], self.n_ticks)
            t = None
        if t:
            self.last[i] = t["pos"]
        return t

    def torque(self, on):
        self.tr.batch(self.sync(40, [(i, [1 if on else 0]) for i in self.ids]))

    def read_reg(self, sid, addr, n):
        f = self.rd(sid, addr, n)
        r = replies(bytes(self.tr.batch([f])[0]), bytes(f[1]))
        return r[0]["data"] if r else None

    def write_reg(self, sid, addr, data):
        p = packet(sid, 0x03, [addr] + list(data))
        r = replies(bytes(self.tr.batch([(len(p) + 6, p)])[0]), bytes(p))
        return r[0]["err"] if r else None

    def torque_off_verified(self):
        for _ in range(3):
            self.torque(False)
            got = {i: self.read_reg(i, 40, 1) for i in self.ids}
            if all(v is not None and v[0] == 0 for v in got.values()):
                return True
        return False


def safe_setid(tr, old, new, allowed=(100,), n=30):
    """Re-ID ONE servo. Refuses (nothing written) unless: a ping scan finds old and only ids in allowed besides it,
    new is free, and old gives n of n clean 15-byte reads. A single checksum error or garbled reply means two
    servos answer on old (2026-10-03 17:43: a write to id 1 renumbered the hip AND the knee). Returns a report."""
    ping = lambda i: bool(replies(bytes(tr.batch([(20, packet(i, 1))], 1500)[0]), packet(i, 1)))
    on = [i for i in range(254) if ping(i)]
    def clean(i):
        f = LegBus.rd(i, 56, 15)
        r = replies(bytes(tr.batch([f])[0]), bytes(f[1]))
        return bool(r and len(r[0]["data"]) == 15)
    good = sum(clean(old) for _ in range(n))
    rep = {"on_bus": on, "old": old, "new": new, "clean_reads": "%d/%d" % (good, n)}
    if old not in on or any(i not in allowed and i != old for i in on):
        return dict(rep, written=False, why="bus is not {old} + %s" % list(allowed))
    if new in on:
        return dict(rep, written=False, why="id %d already answers" % new)
    if good < n:
        return dict(rep, written=False, why="two servos on this ID, unplug one (%d/%d clean)" % (good, n))
    b = LegBus(tr, [old])
    b.write_reg(old, 55, [0]); b.write_reg(old, 5, [new]); b.write_reg(new, 55, [1])
    after = sum(clean(new) for _ in range(n))
    return dict(rep, written=True, after_clean="%d/%d" % (after, n), old_gone=not ping(old), reg5=b.read_reg(new, 5, 1))


# ---- calibration ---------------------------------------------------------------------------------------
def blank_calib():
    return {"what": "left-leg servo map for sim/unoq_leg_real.py; null = not measured, joint runs in sim only",
            "counts_per_rad": COUNTS_PER_RAD, "counts_per_rad_source": "HD-1910 spec 12 bit / 360 deg, ASSUMED until a protractor photo",
            "joints": {j: {"id": None, "sign": 1, "zero_count": None, "zero_pose": "STAND", "id_source": None,
                           "zero_source": None} for j in JOINTS},
            "pollen_design_ids": {j: POLLEN_IDS[j] for j in JOINTS},
            "pollen_design_ids_source": "electronics/bringup-2026-09-25/firmware/src/model.rs JOINT_IDS (Pollen numbering)",
            "sign_source": "Pollen duck-control converts counts->rad with no per-joint sign (model.rs counts_to_rad): +1 ASSUMED"}


def load_calib():
    if os.path.exists(CALIB):
        return json.load(open(CALIB))
    return blank_calib()


def official_calib(ids, said=""):
    """The official Microduck convention, with nothing calibrated on top.

    electronics/bringup-2026-09-25/firmware/src/model.rs:206 counts_to_rad(raw) = 2*pi*raw/4096 - pi, so
    joint zero IS raw count 2048 for every joint, with no per-joint sign and no per-joint offset. This is
    only true of a servo that has been midpoint-calibrated in the zero pose (tools/official_zero.py); a
    horn put on at some other angle makes it a lie, which is why that tool reads 2048 back per servo.

    ids: {joint name: servo id}. A joint left out has no id and runs in simulation only.
    """
    c = blank_calib()
    c["what"] = ("official Microduck convention: count 2048 = 0 rad on every joint, per model.rs "
                 "counts_to_rad. Valid only after tools/official_zero.py read 2048 back from each servo.")
    c["counts_per_rad_source"] = "model.rs:206 counts_to_rad(raw) = 2*pi*raw/4096 - pi"
    for j, sid in ids.items():
        if j not in c["joints"]:
            raise ValueError("%r is not a joint: %s" % (j, ", ".join(c["joints"])))
        c["joints"][j].update(id=int(sid), sign=1, zero_count=2048, zero_pose="INIT",
                              id_source="official_zero map %s" % time.strftime("%Y-%m-%d %H:%M"),
                              zero_source="official convention, count 2048 = 0 rad (model.rs:206); the "
                                          "servo was midpoint-calibrated in the zero pose. Said: %s" % (said or "-"),
                              hand_range_counts=[2048 - 512, 2048 + 512])
    return c


def fake_calib():
    c = blank_calib()
    for k, j in enumerate(JOINTS):
        q0 = float(POSE0[k])
        c["joints"][j].update(id=POLLEN_IDS[j], zero_count=int(round(2048 + q0 * COUNTS_PER_RAD)), id_source="FAKE", zero_source="FAKE")
    return c


class LegMap:
    def __init__(self, calib):
        self.k = calib["counts_per_rad"]
        self.names = list(JOINTS)
        self.n = len(self.names)
        # A JOINT THAT IS DROPPED HERE SAYS SO. Until 2026-10-05 this filter kept the joints with
        # both an id and a zero_count and discarded the rest into a shorter dict, with no name, no
        # count and no event. The consequence was not theoretical: right_knee (servo 13) had an id
        # and no zero, so it was dropped, received nothing, and hung limp through every run this
        # robot has ever done -- while the get-up policy commanded both knees and every log showed
        # a policy that was "working". 9 of 14 joints were driven and nothing anywhere said 9.
        #
        # This is the same defect shape as servo 121's 89-count band and servo 13's withheld zero:
        # a refusal with no voice. The refusals are all correct. Making them silent is the bug.
        self.dropped = []
        self.j = []
        for i, n in enumerate(self.names):
            c = calib["joints"].get(n)
            if c is None:
                self.dropped.append((n, "not in the calibration at all"))
                continue
            missing = [f for f in ("id", "zero_count") if c.get(f) is None]
            if missing:
                self.dropped.append((n, "has no " + " and no ".join(missing)))
                continue
            self.j.append((i, n, c))
        self.ids = [c["id"] for _, _, c in self.j]
        self.start = {}
        # How often the policy asked for an angle the joint is not allowed to reach, and by how much.
        # Until 2026-10-05 this clip was silent: np.clip quietly truncated the command, nothing counted
        # it, and no run log had a field for it -- so "the net never commands a big enough hip roll"
        # and "the hip roll command is being cut off at the limit" looked identical in every record we
        # had. They are opposite problems. Measured that night: servo 21's EEPROM angle limits span
        # 541 counts (47.6 deg) against its mirror servo 11's 2073 (182.2 deg), leaving 5.4 deg of
        # positive travel on the left hip roll -- the lateral-balance joint.
        self.clips = {c["id"]: {"n": 0, "worst_counts": 0, "joint": n} for _, n, c in self.j}
        self.n_to_counts = 0

    def complaint(self):
        """What this map does NOT drive, named, or "" when it drives everything.

        Returned rather than printed so a caller can put it in a run report as well as on a
        terminal. It is never None and never a bare count: a reader needs the joint's name and the
        field that was missing to act on it, and "5 joints dropped" is not actionable.
        """
        if not self.dropped:
            return ""
        return ("DRIVES %d OF %d JOINTS. Commands to the rest go nowhere:\n" % (len(self.j), self.n)
                + "\n".join("  %-16s %s" % (n, why) for n, why in self.dropped))

    def q0(self, i, c):
        return float(POSE0[i]) if c["zero_pose"] == "STAND" else 0.0

    MARGIN = 40   # counts kept inside the hand-measured range

    def to_counts(self, q5):
        out = {}
        for i, _, c in self.j:
            if c.get("hold"):
                # A HELD joint: the net's command for it is thrown away and the goal is its zero,
                # every tick. This exists for a joint that is mechanically blocked to less travel
                # than the policy will ask for -- measured 2026-10-05, servo 121 has hard stops
                # 1302 and 1391, 89 counts, 7.8 degrees, in two different poses. Driving a net's
                # yaw command into that pins the servo at its torque limit, and a servo pinned at
                # its torque limit is a heater. Holding it costs the policy a degree of freedom it
                # barely uses for standing; driving it costs a servo.
                out[c["id"]] = int(c["zero_count"])
                continue
            v = round(c["zero_count"] + c["sign"] * (q5[i] - self.q0(i, c)) * self.k)
            lo, hi = c.get("hand_range_counts") or (0, 4095)   # measured by Leif's torque-off turn; never wider
            s0 = self.start.get(c["id"])          # where the joint really was at torque-on: the ramp may start there
            if s0 is not None:
                lo, hi = min(lo, s0 + self.MARGIN), max(hi, s0 - self.MARGIN)
            cv = int(np.clip(v, lo + self.MARGIN, hi - self.MARGIN))
            if cv != v:
                rec = self.clips[c["id"]]
                rec["n"] += 1
                rec["worst_counts"] = max(rec["worst_counts"], int(abs(v - cv)))
            out[c["id"]] = cv
        self.n_to_counts += 1
        return out

    def clip_report(self):
        """What the policy asked for and did not get. Empty dict means nothing was ever clipped."""
        n = max(1, self.n_to_counts)
        return {r["joint"]: {"id": i, "ticks_clipped": r["n"], "pct": round(100.0 * r["n"] / n, 1),
                             "worst_deg": round(r["worst_counts"] / self.k * 180.0 / np.pi, 1)}
                for i, r in self.clips.items() if r["n"]}

    def to_rad(self, tel):
        q = np.full(self.n, np.nan)
        qd = np.full(self.n, np.nan)
        for i, _, c in self.j:
            t = tel.get(c["id"])
            if t:
                q[i] = self.q0(i, c) + c["sign"] * (t["pos"] - c["zero_count"]) / self.k
                qd[i] = c["sign"] * t["speed"] / self.k
        return q, qd


# ---- the loop ------------------------------------------------------------------------------------------
def load_sim(args):
    import mujoco
    if args.mjb and os.path.exists(args.mjb):
        model = mujoco.MjModel.from_binary_path(args.mjb)
    else:
        model, _ = common.load_model(args.robot, os.path.join(OUT, "scene_%s.xml" % args.robot))
    data = mujoco.MjData(model)
    kid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "STAND")
    mujoco.mj_resetDataKeyframe(model, data, kid)
    mujoco.mj_forward(model, data)
    return mujoco, model, data


def go_ticked(path):
    if not path or not os.path.exists(path):
        return False, "no checklist at %r" % path
    txt = open(path).read()
    if not re.search(r"^- \[[xX]\] \*\*GO\*\*", txt, re.M):
        return False, "GO box not ticked in %s" % path
    return True, "GO ticked in %s" % path


def load_policy(path):
    """Our own nets go through the strict Policy, which refuses a file whose home pose is not ours.
    A file that carries a DIFFERENT home pose is loaded with that pose instead of being pretended
    into ours, and POSE0 follows it. A file for another ROBOT is still refused: joint_names must
    match either way."""
    global POSE0
    from run_policy import Policy
    pol = Policy(path, strict=False)
    POSE0 = np.asarray(pol.default_pose, float)
    if pol.foreign:
        print("policy %s carries its own home pose; using it: %s"
              % (os.path.basename(path), " ".join("%+.3f" % v for v in POSE0)), flush=True)
    return pol



DARK_SECONDS = 1.0       # one servo quiet while the others answer: that servo is unreadable
QUIET_SECONDS = 60.0     # every servo quiet at once: the bus, and it is bounded, not forgiven
WARM_QUIET_SECONDS = 5.0  # ...unless a servo was ALREADY warm when the bus went quiet
WARM_C = 45              # Leif's own resume threshold (2026-10-05, "resume under 45"), not a number of mine


class Silence:
    """Who stopped answering -- and is it a servo, or the bus?

    MISS_MAX used to be counted per TICK: any tick in which ANY servo of the set was missing bumped
    one shared counter, and three such ticks in a row dropped torque on all fourteen joints.

    Measured on a live run, 2026-10-05 03:42 (out/huey-alive/aliveleif3_ticks.jsonl, 209 ticks):
    the seven mapped servos answered 202, 203, 204, 204, 205, 207 and 208 ticks each -- 97 to 99
    per cent -- and NOT ONE ever went dark. The run still died at t=4.18 s, because at t=4.10 all
    seven went quiet in the same tick. The daemon's own counters for that moment: stalls 1,
    soft_recovers 1, a 48.4 s gap it then recovered from. The loop called that "3 missed replies in
    a row" and let the robot fall on camera.

    Seven servos at 98 per cent put at least one hole in about 13 per cent of ticks, so three such
    ticks in a row is a coin flip across a few hundred ticks even with a perfectly healthy bus. The
    counter was not measuring what its name said.

    The two cases are opposites, and one counter cannot hold both:

      ONE servo silent while the others answer -> nobody can read that servo. Not this loop, and
        not the TEMP_MAX stop, which works off exactly those rows. The stop and the risk disappear
        together, which is the one shape that must never be allowed to look healthy. Torque off,
        and now the servo and the seconds are named instead of a bare count.

      EVERY servo silent at once -> the bus hiccuped. 3ca34814 already decided this case for the
        other door into it, a 504 from /api/batch: losing contact is a contact stop that keeps the
        pose, because dropping a robot we have merely stopped hearing from is how a run ends with
        Huey face down for no reason.

    Bus-wide silence is still UNSUPERVISED time and is bounded, not forgiven: during a stall nobody
    reads temperature, the daemon included. QUIET_SECONDS is set from the thermal timescale that
    bound is protecting -- servos sitting at 38 C with a 55 C cap do not get there inside a minute
    under a get-up load -- and the first telemetry after the bus returns goes straight through the
    heat stop on the very next tick. Thresholds are in SECONDS for the same reason: what makes a
    quiet servo dangerous is an unread temperature, and 60 ms is not an unread temperature.

    Tested on its own, with the old rule as the bite: sim/test_silence_verdict.py.
    """

    def __init__(self, ids, dt=CTRL_DT, dark_s=DARK_SECONDS, quiet_s=QUIET_SECONDS,
                 warm_quiet_s=WARM_QUIET_SECONDS, warm_c=WARM_C):
        self.ids = list(ids)
        self.dt = dt
        self.dark_ticks = max(1, int(round(dark_s / dt)))
        self.quiet_ticks = max(1, int(round(quiet_s / dt)))
        self.warm_quiet_ticks = max(1, int(round(warm_quiet_s / dt)))
        self.warm_c = warm_c
        self.dark = {i: 0 for i in self.ids}
        self.quiet = 0
        self.last_temp = None        # the newest temperature seen while the bus was still talking
        self.worst_dark = 0          # for the run summary: how close we came, in ticks
        self.worst_quiet = 0

    def budget(self):
        """How many quiet ticks we may spend, given how hot things were when the lights went out.

        QUIET_SECONDS rests on an assumption .34.5 challenged and was right to: "a servo at 38 C
        cannot reach 55 C in a minute" is true of a servo that is not working, and a servo that has
        gone silent is the one most likely to be STALLED against a load, which makes it a resistive
        heater. Neither of us has measured the rise rate, so neither of us gets to assume one.

        So the budget does not rest on a rate at all. It rests on the last temperature actually
        READ: with everything comfortably cool there is room to wait out a stall, and with anything
        already warm there is not, and the cut-off is Leif's own resume threshold rather than a
        number invented here. The full 60 s is still UNMEASURED and is marked so; .34.5 has offered
        to measure the stall rise rate on a spare servo at cap 1000, and when that number exists it
        replaces this paragraph.
        """
        if self.last_temp is not None and self.last_temp >= self.warm_c:
            return self.warm_quiet_ticks
        return self.quiet_ticks

    def update(self, tel, temp_max=None):
        """Feed one tick of telemetry (id -> row or None). Returns (why, kind), both None if fine."""
        if temp_max is not None:
            self.last_temp = temp_max
        answered = [i for i in self.ids if tel.get(i)]
        if not answered:
            self.quiet += 1
            self.worst_quiet = max(self.worst_quiet, self.quiet)
            # Nobody is blamed for a bus-wide silence. A servo is only dark relative to servos that
            # ARE answering -- without that comparison there is no evidence about any one servo.
            if self.quiet >= self.budget():
                return ("the whole bus went quiet for %.1f s and did not come back (the last "
                        "temperature read before it did was %s): no servo answered at all, so this "
                        "is the bus and not a servo"
                        % (self.quiet * self.dt,
                           "unknown" if self.last_temp is None else "%d C" % self.last_temp),
                        "contact")
            return (None, None)
        self.quiet = 0
        for i in self.ids:
            self.dark[i] = 0 if tel.get(i) else self.dark[i] + 1
        worst = max(self.ids, key=lambda k: self.dark[k])
        self.worst_dark = max(self.worst_dark, self.dark[worst])
        if self.dark[worst] >= self.dark_ticks:
            # "while the others did" has to be TRUE before a servo is named. Measured 2026-10-05,
            # run noise60b: in the whole second before this stop fired, the bus returned 1 or 2
            # joints of 8 on EVERY tick -- 121 always, 11 sometimes, nobody else. Six servos were
            # equally unread and max() simply picked one of them, so the run died reporting a fault
            # in servo 120 that servo 120 did not have. At rest, minutes later, every one of the 16
            # servos answered 39-40 of 40 reads at 33-38 C. Blaming a servo for bus starvation sends
            # the next person to the wrong layer, and it is the layer with the screwdriver in it.
            #
            # One servo answering is not "the others". A servo is dark only relative to a bus that
            # is otherwise working, so when most of the bus is unread, the bus is the finding.
            also = [i for i in self.ids if i != worst and self.dark[i] * 2 >= self.dark_ticks]
            if len(also) + 1 > len(self.ids) / 2.0:
                # kind "contact", like the bus-wide case: the robot is fine and we stopped being
                # able to hear it, so he KEEPS his pose instead of going limp (see should_hold).
                return ("%d of %d servos went unread together (the worst, servo %d, for %.1f s): "
                        "nobody can read their temperature, and this many at once is the bus "
                        "starving rather than any one servo failing"
                        % (len(also) + 1, len(self.ids), worst, self.dark[worst] * self.dt),
                        "contact")
            return ("servo %d has not answered for %.1f s while the others did: nobody can read "
                    "its temperature, not this loop and not the %d C stop"
                    % (worst, self.dark[worst] * self.dt, TEMP_MAX), "dark")
        return (None, None)


def should_hold(end, stop):
    """Does this ending keep the pose, or let go?

    Three endings keep it: a clean finish, losing contact with the daemon, and a bug in our own
    code. Everything else lets go, and the reason is the same one every time -- a heat, voltage,
    over-current, tracking or STOP stop says the ROBOT is in trouble, and holding a pose is then the
    wrong answer. Losing the bus says only that we stopped being able to talk to a robot that is
    otherwise fine, and dropping him for that is how a run ends with Huey face down for no reason.

    kind == "code" is the same argument one step further out. A TypeError in a progress line (2026-
    10-05, a %5.1f on a tilt of None, 0.18 s from a clean 20 s finish) is a statement about this
    file, not about the robot: nothing was hot, nothing had browned out, nothing had gone silent.
    Letting go for it drops a healthy robot on the floor because we mis-typed a format string.

    Kept out of run_loop so the rule can be read and tested on its own: sim/test_hold_last_pose.py.
    """
    if end != "hold":
        return False
    return stop.get("why") is None or stop.get("kind") in ("contact", "code")


def hold_last_pose(bus, ids, cap):
    """Pin every joint where it is now and leave torque on, at a torque limit of `cap` out of 1000.

    Returns (held, events). `held` is True only when every servo READ BACK torque on afterwards --
    "I sent the write" is not "it is holding", and a run that reports a hold it did not get would
    leave a person thinking the robot is propped up when it is lying down.

    It refuses, and reports why, when a single joint does not say where it is. Pinning SOME joints
    and dropping the rest is worse than dropping all of them: the ones still holding take the whole
    weight of the robot through whatever is left.
    """
    cap = max(20, min(1000, int(cap)))
    # EVERY call below talks to a bus that stalls, and every one of them raises when it does.
    # Measured 2026-10-05 04:21: a live run reached its teardown during a stall and died in HERE,
    # on the first bus.tick(), with the traceback going all the way out of the process -- the
    # third time in one night that a lost bus became a crash, after run_loop (3ca34814) and
    # huey_alive_board (817f3c53). Both of those were fixed at the CALL SITE, which is why this
    # one was still open: the caller wrapped the function, the function did not wrap itself.
    # So it is caught here, once, for every caller that exists and every caller that does not
    # yet. A hold that could not be attempted reports exactly that, and the caller's retry loop
    # gets a (False, why) it can act on instead of an exception it has to have anticipated.
    try:
        tel, _ = bus.tick()
        here = {i: smag16(tel[i]["pos"]) for i in ids if tel.get(i)}
        if len(here) < len(ids):
            return False, [{"what": "hold refused",
                            "why": "only %d of %d joints answered when asked where they were"
                                   % (len(here), len(ids)),
                            "missing": [i for i in ids if i not in here]}]
        for i in ids:
            bus.write_reg(i, 48, [cap & 0xFF, cap >> 8])
        bus.tick(goals=here)
        back = {i: bus.read_reg(i, 40, 1) for i in ids}
    except RuntimeError as e:
        return False, [{"what": "hold could not be attempted",
                        "why": "the bus did not answer during the hold itself: %s" % e,
                        "note": "torque was NOT changed, so whatever the servos were doing they "
                                "are still doing; the caller should wait and ask again"}]
    held = all(v is not None and v[0] == 1 for v in back.values())
    ev = [{"what": "holding last pose %s" % ("VERIFIED" if held else "NOT VERIFIED"),
           "why": "stages done", "cap": cap, "pose": {str(i): here[i] for i in sorted(here)}}]
    if not held:
        ev.append({"what": "hold not verified, going limp",
                   "why": "these did not read back torque on: %s"
                          % [i for i in ids if not (back[i] and back[i][0] == 1)]})
    return held, ev


def run_loop(args, tr, calib, stages, name):
    from run_policy import Policy, Runner
    mujoco, model, data = load_sim(args)
    run = Runner(model, data)
    pol = load_policy(POLICY)
    run.home = POSE0.astype(np.float32)
    lm = LegMap(calib)
    if not lm.j:
        raise SystemExit("no left-leg joint has both id and zero_count in %s: run scan + calib first" % CALIB)
    # SAY IT BEFORE THE RUN, not in a post-mortem. A policy commanding a joint this map does not
    # carry produces a run that looks like a tuning problem for as long as nobody counts the joints.
    if lm.complaint():
        print(lm.complaint(), flush=True)
        run.legmap_dropped = [{"joint": n, "why": w} for n, w in lm.dropped]
    global RUN_ACC
    if getattr(args, "acc", None) is not None:
        RUN_ACC = args.acc
    bus = LegBus(tr, lm.ids, ghost_max=getattr(args, "ghost_max", None))
    if hasattr(tr, "probe_echo"):
        print("bus echo:", tr.probe_echo(lm.ids[0]), flush=True)
    nj = lm.n
    hold = set(range(5, 9)) if getattr(args, "head", "hold") == "hold" else set()   # head ctrl index 5..8
    lo, hi = run.jnt_range[:nj, 0], run.jnt_range[:nj, 1]
    os.makedirs(OUT, exist_ok=True)
    rows, events = [], []
    stop = {"why": None}
    signal.signal(signal.SIGINT, lambda *_: stop.update(why="Ctrl-C"))
    signal.signal(signal.SIGTERM, lambda *_: stop.update(why="SIGTERM"))
    stopfile = os.path.join(ROOT, "STOP")              # touch it to stop: no terminal needed (standalone run)
    if os.path.exists(stopfile):
        os.remove(stopfile)

    # 1. where is the leg now (torque off), then ramp to STAND with a speed cap
    tel, _ = bus.tick()
    missing = [i for i in lm.ids if tel.get(i) is None]
    if missing:
        raise SystemExit("servo ids %s do not answer; torque left off" % missing)
    q_now, _ = lm.to_rad(tel)
    lm.start = {i: tel[i]["pos"] for i in lm.ids}
    stand = POSE0[:nj].astype(float)
    events.append({"t": 0.0, "what": "start", "q_now": [None if np.isnan(v) else round(float(v), 4) for v in q_now]})
    for i, _, c in lm.j:
        # "goal = here, no jump". `pos` comes back through s16(), which is SIGNED: a servo past a
        # turn boundary has bit 15 set and reads negative, and `pos >> 8` on a negative is negative,
        # which ValueError'd out of packet() and killed the run before a single tick (2026-10-05
        # 01:1x). The first fix masked to 16 bits and claimed that wrote back the exact raw word.
        # It does not: the mask is two's complement and the servo speaks sign-magnitude, so -184
        # went out as 0xFF48 where the servo had said 0x80B8. smag16 writes back the word it said.
        here = smag16(tel[c["id"]]["pos"])
        bus.write_reg(c["id"], 42, [here & 0xFF, (here >> 8) & 0xFF])
    if getattr(args, "soft", None):
        for i in lm.ids:                                   # RAM torque limit: a hand can move the joint (restored at end)
            bus.write_reg(i, 48, [args.soft & 0xFF, args.soft >> 8])
        events.append({"t": 0.0, "what": "soft torque limit %d of 1000" % args.soft})
    soft_off = {i: 0.0 for i in lm.ids}                    # counts the hand pushed the goal, relaxes back to 0
    touched = {i: False for i in lm.ids}
    over = {i: 0 for i in lm.ids}                          # ticks in a row the push stayed above the touch bar
    prev_goals = {}
    bus.torque(True)
    t0 = time.perf_counter()
    n_ramp = int(RAMP_S / CTRL_DT)
    for k in range(n_ramp):
        a = (k + 1) / n_ramp
        q = np.where(np.isnan(q_now), stand, q_now + a * (stand - np.nan_to_num(q_now)))
        tel, bms = bus.tick(lm.to_counts(q), speed=RAMP_SPEED)
        if stop["why"]:
            break
        _sleep_to(t0 + (k + 1) * CTRL_DT)
    events.append({"t": round(time.perf_counter() - t0, 3), "what": "ramp done" if not stop["why"] else "ramp stopped: " + stop["why"]})

    # 2. staged policy run: MuJoCo duck + real left leg
    volt_low, track_bad = 0, 0.0
    silence = Silence(lm.ids)
    imu, imu_miss, row_imu = None, 0, None
    if getattr(args, "imu", "sim") == "mpu6050":
        import imu as imu_mod
        imu = imu_mod.Imu()
        print("IMU: the real MPU-6050 feeds obs[0:6]. %s" % (imu.note or "mounting rotation from imu_mount.json"), flush=True)
    # stall guard: a servo pushing at full load is not working, it is fighting something. Over STALL_LOAD
    # for STALL_S, drop its torque limit; keep stalling and it is released. Measured 2026-10-04 21:40: five
    # servos read load 104 % while holding a pose that did not match their horns.
    stall = {i: 0.0 for i in lm.ids}
    stall_capped, stall_off = set(), set()
    isrv = None
    if getattr(args, "intent_sock", None):
        sys.path.insert(0, os.path.join(ROOT, "pet", "duck"))
        import intent
        isrv = intent.Server(args.intent_sock)
        events.append({"t": 0.0, "what": "intent socket %s (deadman %.1f s)" % (args.intent_sock, intent.TTL_MAX_S)})
    tick = 0
    if hasattr(tr, "arm"):
        tr.arm()          # the fault clock starts at the first tick, not at import time
        bus.forget_telemetry()   # ...and so does what we believe about volts and temps
    tstart = time.perf_counter()
    stage_results = []
    live_t = [0.0]
    # not every tick: TEL_EVERY = 1 hung the MCU at the first tick of run forever_20261003_144928 (bus_batch timeout,
    # then every MCU call timed out until the app was restarted). 10 is what ran clean for a whole run.
    for amp, secs in stages:
        if stop["why"]:
            break
        n = int(round(secs / CTRL_DT))
        s_t0 = time.perf_counter()
        for k in range(n):
            ta = time.perf_counter()
            t_sim = tick * CTRL_DT
            if isrv is not None:     # pet v1: the command comes from pet/intent.py (deadman 0.5 s), not --vx
                icmd = isrv.poll()
                twist = (0.0, 0.0, 0.0) if t_sim < args.warmup else (icmd["vx"], icmd["vy"], icmd["wz"])
                run.head_target[:] = [icmd["head"][k] for k in intent.HEAD_KEYS]
            else:
                twist = (0.0, 0.0, 0.0) if t_sim < args.warmup else (args.vx, 0.0, 0.0)
            obs = run.obs(twist)
            if imu is not None:
                # the two things the simulated duck was standing in for: which way Huey is turning, and
                # which way is down. Measured on the body, not imagined beside it.
                got = imu.read()
                if got is None:
                    imu_miss += 1
                else:
                    imu_miss = 0
                    obs[OBS_GYRO:OBS_GYRO + 3] = got[0]
                    obs[OBS_GRAV:OBS_GRAV + 3] = got[1]
                row_imu = None if got is None else [round(float(v), 4) for v in np.concatenate(got)]
            if args.obs_left == "real" and rows:
                # One shared path with huey_alive_board, so the two loops cannot drift apart again
                # on the question of whether the policy is reading the robot or the shadow.
                qm, qdm = np.array(rows[-1]["q_meas"], float), np.array(rows[-1]["qd_meas"], float)
                obs_from_body(obs, qm, qdm, POSE0, nj)
            tb = time.perf_counter()
            act = pol(obs)
            tc = time.perf_counter()
            run.apply(act, pol.action_scale, base=POSE0)
            target = data.ctrl[:nj].astype(float)
            hw = np.clip(stand + amp * (target - stand), lo, hi)
            for h in hold:                      # the head does not walk: it holds its zero while the legs do
                if h < nj:
                    hw[h] = stand[h]
            goals = lm.to_counts(hw)
            if getattr(args, "soft", None):
                for i in goals:                            # Leif 18:49: soft muscle on top of Pollen's motion
                    goals[i] = int(round(goals[i] + soft_off[i]))
            try:
                tel, bus_ms = bus.tick(goals, speed=(args.speed if args.speed is not None else RUN_SPEED) if tick == 0 else None)
            except RuntimeError as e:
                # Losing the daemon is NOT a safety stop, and it must not be a crash either.
                #
                # It was a crash until now: tr.batch() raised straight out of bus.tick(), out of
                # run_loop and out of the process, so the teardown below never ran, no log was
                # written, and the caller's STOP ALL dropped Huey where he stood. Measured
                # 2026-10-05 03:17:36, velstand at cap 1000: "daemon refused the batch: no reply:
                # HTTPError 504" at t=19 s of 30, and he went limp on camera. That is most of what
                # Leif means by "why is it just passing out again" (02:22).
                #
                # So it becomes a stop with a reason, and it is marked as a CONTACT stop. The
                # difference matters at the teardown: heat, voltage and over-current mean the robot
                # is in danger and holding a pose is the wrong answer, but losing the bus means
                # nothing is wrong with the robot at all -- we just stopped being able to talk to
                # it. Torque-on survives a wedge (measured 02:53:38 held, bus died 02:54:52, camera
                # frame at 02:55 identical), so there is a held pose to keep rather than drop.
                stop["why"] = "lost contact with the daemon: %s" % e
                stop["kind"] = "contact"
                break
            mx_send(bus)   # the LED matrix rides in this tick's slack: one process talks to the MCU (Leif 23:33)
            td = time.perf_counter()
            for _ in range(DECIMATION):
                mujoco.mj_step(model, data)
            te = time.perf_counter()
            qm, qdm = lm.to_rad(tel)
            if getattr(args, "soft", None):
                for i in goals:
                    v = tel.get(i)
                    if not v:
                        continue
                    # the reply answers the goal sent one tick earlier; normal tracking lag must not count as a hand
                    push = v["pos"] - prev_goals.get(i, goals[i])
                    over[i] = over[i] + 1 if abs(push) > 60 else 0          # ~5 deg
                    is_touch = (over[i] >= 3) if not touched[i] else abs(push) > 30   # 3 ticks to start, hysteresis to end
                    is_touch = is_touch and tick > 10
                    if is_touch:
                        soft_off[i] += args.soft_follow * push   # give way: follow the hand (lower = pushes back more)
                    else:
                        soft_off[i] *= 0.96                # relax back into the walking motion (~1 s)
                    soft_off[i] = max(-400.0, min(400.0, soft_off[i]))
                    if is_touch != touched[i]:
                        touched[i] = is_touch
                        ev = {"t": round(t_sim, 2), "what": ("touch " if is_touch else "release ") + str(i),
                              "push_deg": round(push * 360 / 4096, 1)}
                        events.append(ev)
                        print(json.dumps(ev), flush=True)
            prev_goals = dict(goals) if getattr(args, "soft", None) else prev_goals
            # --- stall guard, before anything else looks at this tick ---
            for i, t in tel.items():
                if not t or t.get("load") is None or i in stall_off:
                    continue
                stall[i] = stall[i] + CTRL_DT if abs(t["load"]) >= STALL_LOAD else 0.0
                if stall[i] >= 2 * STALL_S and i not in stall_off:
                    bus.write_reg(i, 40, [0])              # released: it was still stalling at half torque
                    stall_off.add(i)
                    ev = {"t": round(t_sim, 2), "what": "stall release id %d" % i, "load": t["load"],
                          "seconds": round(stall[i], 2)}
                    events.append(ev)
                    print(json.dumps(ev), flush=True)
                elif stall[i] >= STALL_S and i not in stall_capped:
                    half = max(20, int(STALL_CAP))
                    bus.write_reg(i, 48, [half & 0xFF, half >> 8])
                    stall_capped.add(i)
                    ev = {"t": round(t_sim, 2), "what": "stall cap id %d to %d" % (i, half), "load": t["load"],
                          "seconds": round(stall[i], 2)}
                    events.append(ev)
                    print(json.dumps(ev), flush=True)
            ok_t = [t for t in tel.values() if t]
            row = {"t": round(t_sim, 3), "amp": amp, "obs_ms": (tb - ta) * 1e3, "infer_ms": (tc - tb) * 1e3,
                   "bus_ms": bus_ms, "sim_ms": (te - td) * 1e3, "robot_loop_ms": (td - ta) * 1e3,
                   "target": [round(float(v), 5) for v in target], "hw_target": [round(float(v), 5) for v in hw],
                   "q_meas": [None if np.isnan(v) else round(float(v), 5) for v in qm],
                   "qd_meas": [None if np.isnan(v) else round(float(v), 4) for v in qdm],
                   "q_sim": [round(float(v), 5) for v in data.qpos[run.qpos_idx[:nj]]],
                   "temp_max": max([t["temp"] for t in ok_t if t.get("temp") is not None], default=None),
                   "volt_min": min([t["volt"] for t in ok_t if t.get("volt") is not None], default=None),
                   "volt_max": max([t["volt"] for t in ok_t if t.get("volt") is not None], default=None),
                   "current": {i: (t["current"] if t else None) for i, t in tel.items()},
                   "load": {i: (t.get("load") if t else None) for i, t in tel.items()},
                   "goal_counts": dict(goals),
                   "pos_counts": {i: (t["pos"] if t else None) for i, t in tel.items()},
                   "twist": [round(float(v), 4) for v in twist]}
            if imu is not None:
                row["imu"] = row_imu           # [gx, gy, gz, downx, downy, downz], or null when the read failed
                row["imu_miss"] = imu_miss
            if isrv is not None:
                row["intent"] = icmd["why"]
                # phone -> servo goal: the door stamps sent_t (CLOCK_MONOTONIC, system-wide) when it turned the
                # request into a datagram; td is the moment this tick's goals were on the bus.
                row["cmd_ms"] = None if icmd.get("sent_t") is None else round((td - icmd["sent_t"]) * 1e3, 2)
            # A rail line every 5 s, during the run. The summary at the end is no use to a run that
            # never reaches it: the cap-550 run on 2026-10-05 died on a daemon 504 and left no
            # voltage number at all, so "what did the supply do" had no answer for that 19 seconds.
            if row["volt_min"] is not None and len(rows) % RAIL_EVERY == 0:
                print("rail t=%.1fs volt %.1f-%.1f V  hottest %s C  ticks %d"
                      % (t_sim, row["volt_min"], row["volt_max"], row["temp_max"], len(rows)), flush=True)

            # safety
            quiet_why, quiet_kind = silence.update(tel, temp_max=row.get("temp_max"))
            fresh = any(t.get("fresh_tel") for t in ok_t)
            vmin, vcount = (4.5, 3) if args.touch else (V_MIN, 2)
            if fresh:   # judged on fresh reads only; cached values repeat between them
                volt_low = volt_low + 1 if row["volt_min"] is not None and row["volt_min"] < vmin else 0
            # the reply in this batch was read right after this tick's goal went out: compare with the goal before
            prev = np.array(rows[-1]["hw_target"]) if rows else hw
            err = np.nanmax(np.abs(qm - prev)) if np.any(~np.isnan(qm)) else 0.0
            track_bad = track_bad + CTRL_DT if err > TRACK_MAX_RAD else 0.0
            # OVER-VOLTAGE comes before every other branch and before --no-stops / --touch can reach it: one
            # fresh read above V_MAX ends the run. There is no amount of walking worth 16 burnt servos.
            if fresh and row["volt_max"] is not None and row["volt_max"] > V_MAX:
                stop["why"] = "over-voltage %.1f V > %.1f V on the servo bus" % (row["volt_max"], V_MAX)
            elif args.no_stops and stop["why"] is None:    # Leif 18:19 "stop with the security stuff ... temporarily"
                bus.jump = None
                if row["temp_max"] is not None and row["temp_max"] >= TEMP_MAX:
                    stop["why"] = "servo at %d C" % row["temp_max"]
                elif os.path.exists(stopfile):
                    stop["why"] = "STOP file"
            elif imu_miss >= IMU_MISS_MAX:
                stop["why"] = ("the IMU failed %d reads in a row (%s): the policy decides which way up Huey is, "
                               "so it does not run on a stale one" % (imu_miss, imu.why if imu else "no reason"))
            elif quiet_why is not None:
                # One servo quiet while the others answer lets go; every servo quiet at once is the
                # bus, and holds the pose. Silence decides which; its docstring carries the run
                # that made the old per-tick counter indefensible.
                stop["why"] = quiet_why
                if quiet_kind == "contact":
                    stop["kind"] = "contact"
            elif row["temp_max"] is not None and row["temp_max"] >= TEMP_MAX:
                stop["why"] = "servo at %d C" % row["temp_max"]
            elif volt_low >= vcount:
                stop["why"] = "voltage %.1f V < %.1f V on %d fresh reads in a row" % (row["volt_min"], vmin, vcount)
            elif bus.jump:
                stop["why"] = ("the bus corrupted %d reads inside %.0f s, over the budget of %d "
                               "(%d in the whole run); the last was id %d, %d -> %d counts in one "
                               "tick, and the read after it snapped back"
                               % ((len(bus.ghost_ticks), bus.ghost_window_s, bus.ghost_max,
                                   bus.ghosts) + bus.jump))
            elif os.path.exists(stopfile):
                stop["why"] = "STOP file"
            elif track_bad >= TRACK_MAX_S and not args.touch:
                stop["why"] = "tracking error %.2f rad for %.1f s" % (err, track_bad)
            if time.perf_counter() - live_t[0] >= 0.04:   # in the slack BEFORE the sleep, never after it (Leif 23:33): live.json for the LED matrix, every tick up to 25/s (Leif 22:42 "real time")
                live_t[0] = time.perf_counter()
                live_write({"state": "walking", "name": name, "t": row["t"], "amp": amp, "time_s": time.time(),
                            "stage_s": secs, "stage_t": round(time.perf_counter() - s_t0, 2), "tick": tick,
                            "time_scale": args.time_scale, "loop_ms": round(rows[-1]["loop_ms"], 2) if rows else None,
                            **{k: round(row[k], 2) for k in ("infer_ms", "obs_ms", "bus_ms", "sim_ms", "robot_loop_ms")},
                            "hw_target": row["hw_target"], "q_meas": row["q_meas"], "q_sim": row["q_sim"],
                            "twist": row["twist"], "worst_dark_ticks": silence.worst_dark,
                            "worst_quiet_ticks": silence.worst_quiet, "volt_low": volt_low, "track_bad_s": round(track_bad, 2),
                            "servos": {str(i): (dict({k: v.get(k) for k in ("temp", "volt", "load", "current", "speed", "pos",
                                                                                 "status", "moving", "fresh_tel")},
                                                     goal=goals.get(i)) if v else None)
                                       for i, v in tel.items()},
                            "touched": [i for i, x in (touched.items() if getattr(args, "soft", None) else []) if x],
                            "intent": row.get("intent"), "cmd_ms": row.get("cmd_ms"),
                            "stall_capped": sorted(stall_capped), "stall_off": sorted(stall_off),
                            "volt_min": row["volt_min"], "temp_max": row["temp_max"],
                            "joints": list(JOINTS), "stop_why": stop["why"]})
            tick += 1
            _sleep_to(tstart + tick * CTRL_DT / args.time_scale)   # time_scale 0.1 = slow motion (Leif 18:46 'like 10% speed')
            row["loop_ms"] = (time.perf_counter() - ta) * 1e3
            rows.append(row)
            if stop["why"]:
                break
        stage_results.append({"amp": amp, "seconds_planned": secs, "seconds_run": round(time.perf_counter() - s_t0, 2),
                              "clean": stop["why"] is None})
    if isrv is not None:
        isrv.close()
    if getattr(args, "soft", None):
        for i in lm.ids:
            bus.write_reg(i, 48, [1000 & 0xFF, 1000 >> 8])
    # A run that finished its stages used to go limp, and on camera that reads exactly like passing
    # out: he holds a pose, the clock runs out, and he drops. Leif 2026-10-05 02:22: "Why is it just
    # passing out again?" -- half of those were daemon 504s, but the other half were this, the normal
    # ending. So a CLEAN end can pin the last pose instead. Only a clean end: every stop reason there
    # is -- heat, voltage, missed reads, stall, Ctrl-C, SIGTERM, STOP ALL -- still goes limp, because
    # the whole point of those is to stop holding. Opt-in (--end hold), because torque left on is
    # current drawn forever and nothing here knows when a person will next look at him.
    # ...and a CONTACT stop holds too. Losing the daemon says nothing is wrong with the robot, only
    # that we cannot talk to it, so dropping him is the one response that is certainly wrong. The
    # bus is usually back within seconds (stalls measured all night at 10 to 40 s), so the hold is
    # retried rather than attempted once.
    if should_hold(getattr(args, "end", "off"), stop):
        ok = False
        for attempt in range(3):
            ok, evs = hold_last_pose(bus, lm.ids, getattr(args, "hold_cap", 400))
            for e in evs:
                e["t"] = round(time.perf_counter() - tstart, 3)
                e["attempt"] = attempt + 1
                events.append(e)
                print(json.dumps(e), flush=True)
            if ok or stop.get("kind") != "contact":
                break
            time.sleep(5)        # the bus is wedged; it comes back
        if ok:
            return write_log(name, args, rows, events, stage_results, lm, calib)
    off = bus.torque_off_verified()
    events.append({"t": round(time.perf_counter() - tstart, 3), "what": "torque off %s" % ("VERIFIED" if off else "NOT VERIFIED"),
                   "why": stop["why"] or "stages done"})
    return write_log(name, args, rows, events, stage_results, lm, calib)


_MX = {"mt": 0}


def mx_send(bus):
    """Send the newest LED-matrix frame (out/unoq-leg/matrix_frame.bin: 104 pixel bytes + 3 x uint16 LED3 RGB,
    written by sim/unoq_matrix_stats.py) as fire-and-forget notifies on the leg's own bridge, right after the
    servo batch. While the leg walks it is the only process talking to the MCU: two processes calling at once made
    the steps uneven (tick 193-197 ms instead of 200, bus p99 31 ms instead of 18) and froze the MCU twice."""
    try:
        p = os.path.join(OUT, "matrix_frame.bin")
        mt = os.stat(p).st_mtime
        if mt == _MX["mt"]:
            return
        _MX["mt"] = mt
        raw = open(p, "rb").read()
        b = getattr(bus.tr, "b", None)
        if b is None or len(raw) != 110:
            return
        b.notify("mx_draw", raw[:104])
        b.notify("set_led3_color", *[int.from_bytes(raw[104 + 2 * k:106 + 2 * k], "little") for k in range(3)])
    except (OSError, ValueError):
        pass


def live_write(d):
    """out/unoq-leg/live.json, replaced atomically; read by sim/unoq_matrix_stats.py. Never stops the walk."""
    try:
        p = os.path.join(OUT, "live.json")
        with open(p + ".tmp", "w") as f:
            json.dump(d, f)
        os.replace(p + ".tmp", p)
    except OSError:
        pass


def _sleep_to(deadline):
    while True:
        d = deadline - time.perf_counter()
        if d <= 0:
            return
        if d > 0.003:
            time.sleep(d - 0.002)      # coarse sleep, then spin the last 2 ms: OS timers overshoot by ms


def pct(a, p):
    a = [x for x in a if x is not None]
    return round(float(np.percentile(a, p)), 3) if a else None


def write_log(name, args, rows, events, stages, lm, calib):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + "_ticks.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    period = CTRL_DT * 1000
    keys = ("obs_ms", "infer_ms", "bus_ms", "sim_ms", "robot_loop_ms", "loop_ms")
    timing = {k: {"p50": pct([r[k] for r in rows], 50), "p99": pct([r[k] for r in rows], 99),
                  "max": pct([r[k] for r in rows], 100)} for k in keys}
    track = {}
    for i, _, c in lm.j:
        # lag 1: the measured angle at tick k answers the goal sent at tick k-1 (same batch = write, then read)
        e = [abs(b["q_meas"][i] - a["hw_target"][i]) for a, b in zip(rows, rows[1:]) if b["q_meas"][i] is not None]
        # sim2real: at amplitude 1 the real joint and the MuJoCo joint got the same goals
        e_sim = [abs(r["q_meas"][i] - r["q_sim"][i]) for r in rows if r["amp"] == 1.0 and r["q_meas"][i] is not None]
        track[JOINTS[i]] = {"id": c["id"], "n": len(e), "lag1_abs_err_deg_p50": None if not e else round(float(np.degrees(np.percentile(e, 50))), 2),
                          "lag1_abs_err_deg_p99": None if not e else round(float(np.degrees(np.percentile(e, 99))), 2),
                          "vs_sim_joint_deg_p50": None if not e_sim else round(float(np.degrees(np.percentile(e_sim, 50))), 2),
                          "vs_sim_joint_deg_p99": None if not e_sim else round(float(np.degrees(np.percentile(e_sim, 99))), 2)}
    overruns = sum(1 for r in rows if r["robot_loop_ms"] > period)
    # The rail, as a number, every run. Three runs of a cap sweep on 2026-10-05 could not report a
    # minimum because nothing printed one: the voltage was in the per-tick rows and in the stop
    # reason and nowhere a reader would look. A run that cannot say what the supply did is a run that
    # measured nothing about the supply. Empty stays empty -- the servos are only polled for voltage
    # every TEL_EVERY ticks, and no sample is CANNOT DETERMINE, never 0.0.
    vs = [r["volt_min"] for r in rows if r.get("volt_min") is not None]
    rail = {"samples": len(vs), "min_v": None if not vs else round(min(vs), 1),
            "max_v": None if not vs else round(max(vs), 1),
            "p05_v": None if not vs else round(float(np.percentile(vs, 5)), 1),
            "note": ("no voltage sample in %d ticks: the servos answered no telemetry read, which is "
                     "CANNOT DETERMINE and not a healthy rail" % len(rows)) if not vs else
                    "min/max across %d sampled ticks of %d" % (len(vs), len(rows))}
    print("rail: samples %d, min %s V, max %s V, p05 %s V -- %s"
          % (rail["samples"], rail["min_v"], rail["max_v"], rail["p05_v"], rail["note"]), flush=True)
    s = {"name": name, "written_by": "foreman/microduck-assembly.8", "goal": "microduck-assembly-86",
         "host": os.uname().nodename, "machine": os.uname().machine, "transport": args.cmd,
         "policy": os.path.relpath(POLICY, ROOT), "obs_left": args.obs_left, "vx": args.vx,
         "period_ms": period, "ticks": len(rows), "stages": stages, "events": events,
         "timing_ms": timing, "robot_loop_overruns": overruns, "rail": rail,
         "robot_loop_note": "obs + inference + one bus_batch: what the real robot does per tick. sim_ms is the MuJoCo "
                            "stand-in for the missing right leg + trunk and would not exist on the full robot.",
         "tracking": track, "joints_on_hardware": [JOINTS[i] for i, _, _ in lm.j],
         "joints_sim_only": [j for j in JOINTS if j not in [JOINTS[i] for i, _, _ in lm.j]],
         "calib_sources": {JOINTS[i]: {"id": c["id_source"], "zero": c["zero_source"]} for i, _, c in lm.j}}
    json.dump(s, open(os.path.join(OUT, name + "_summary.json"), "w"), indent=1)
    print(json.dumps({k: s[k] for k in ("name", "machine", "ticks", "stages", "timing_ms", "robot_loop_overruns",
                                        "rail", "tracking", "events")}, indent=1))
    return s


# ---- subcommands ---------------------------------------------------------------------------------------
def parse_stages(txt):
    return [(float(a), float(b)) for a, b in (x.split(":") for x in txt.split(","))]


def cmd_dry(args):
    cal = fake_calib()
    lm = LegMap(cal)
    start = [c["zero_count"] + 120 for _, _, c in lm.j]      # leg starts away from STAND, as it will on the bench
    fault = (args.fake_fault, 5.0) if args.fake_fault else None
    tr = FakeTransport(lm.ids, start, rtt_ms=args.fake_rtt_ms, fault=fault)
    s = run_loop(args, tr, cal, parse_stages(args.stages), args.name or ("dry_fault_" + args.fake_fault if fault else "dry"))
    if fault:
        # the run must stop on its own, torque off verified, and say why
        assert s["events"][-1]["what"] == "torque off VERIFIED", s["events"][-1]
        assert s["events"][-1]["why"] != "stages done", s["events"][-1]
        assert not all(st["clean"] for st in s["stages"]), s["stages"]
        print("FAULT %s PASS: stopped at t=%.2f s: %s" % (args.fake_fault, s["events"][-1]["t"], s["events"][-1]["why"]))
        return
    # the dry run is a test: fail loud when the loop did not do what the real run must do
    assert s["ticks"] == int(round(sum(b for _, b in parse_stages(args.stages)) / CTRL_DT)), s["ticks"]
    assert s["events"][-1]["what"] == "torque off VERIFIED", s["events"][-1]
    assert all(st["clean"] for st in s["stages"]), s["stages"]
    assert all(v["n"] == s["ticks"] - 1 for v in s["tracking"].values()), s["tracking"]
    # plumbing check: a fake servo that follows its goals must show up as following them
    if not args.soft and args.obs_left == "sim":   # the plumbing bar holds for plain policy goals only
        assert all(v["lag1_abs_err_deg_p50"] < 3 for v in s["tracking"].values()), s["tracking"]
    if len(JOINTS) > 5:
        # every joint the calib maps must really be driven, and a held head must really hold. Both were watched
        # going red: dropping the `hold` loop made the head spread 0.30 rad, and `--joints left` makes this 5.
        assert len(s["joints_on_hardware"]) == len(JOINTS), s["joints_on_hardware"]
        ticks = [json.loads(l) for l in open(os.path.join(OUT, "%s_ticks.jsonl" % (args.name or "dry")))]
        legs = [i for i in range(len(JOINTS)) if i not in range(5, 9)]
        spans = {JOINTS[i]: max(r["hw_target"][i] for r in ticks) - min(r["hw_target"][i] for r in ticks)
                 for i in range(len(JOINTS))}
        assert all(spans[JOINTS[i]] > 0.02 for i in legs), spans          # every leg joint moved
        if args.head == "hold":
            assert all(spans[JOINTS[i]] == 0.0 for i in range(5, 9)), spans   # the head did not
        print("ALL-JOINT PASS: %d joints driven, leg spans deg %s, head held %s"
              % (len(JOINTS), {JOINTS[i]: round(np.degrees(spans[JOINTS[i]]), 1) for i in legs}, args.head == "hold"))
    print("DRY PASS: %d ticks, robot loop p99 %.2f ms of %.0f ms" % (s["ticks"], s["timing_ms"]["robot_loop_ms"]["p99"], s["period_ms"]))


def cmd_scan(args):
    tr = RouterTransport()
    found = []
    for sid in range(0, 254):
        p = packet(sid, 0x01)
        if replies(bytes(tr.batch([(len(p) + 6, p)], 1500)[0]), bytes(p)):
            found.append(sid)
    bus = LegBus(tr, found)
    rows = []
    for sid in found:
        model = bus.read_reg(sid, 3, 2)
        tel, _ = LegBus(tr, [sid]).tick()
        rows.append({"id": sid, "model": model and model[0] | model[1] << 8, "return_delay": (bus.read_reg(sid, 7, 1) or [None])[0],
                     "torque": (bus.read_reg(sid, 40, 1) or [None])[0], "telemetry": tel.get(sid)})
    res = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "baud": 1000000, "ids": found, "servos": rows,
           "duplicate_id_note": "two servos on one id answer as one with corrupted bytes (2026-10-02 09:09): a 15-byte read "
                                "failing 1 in 3 is the sign; re-ID with bus.py setid, one servo on the bus at a time"}
    os.makedirs(OUT, exist_ok=True)
    json.dump(res, open(os.path.join(OUT, "scan.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


def cmd_calib(args):
    """Torque off. Leif holds (or jigs) the leg in the STAND pose. Every mapped id: 20 reads, median = zero_count."""
    cal = load_calib()
    if args.ids:
        for j, sid in zip(JOINTS, args.ids.split(",")):
            if sid.strip() not in ("", "-"):
                cal["joints"][j].update(id=int(sid), id_source="calib --ids %s, %s, from scan.json + Leif" % (args.ids, time.strftime("%Y-%m-%d %H:%M")))
    ids = [c["id"] for c in cal["joints"].values() if c["id"] is not None]
    if not ids:
        raise SystemExit("no ids mapped: calib --ids <hip_yaw,hip_roll,hip_pitch,knee,ankle> (use - for a missing servo)")
    tr = RouterTransport()
    bus = LegBus(tr, ids)
    if not bus.torque_off_verified():
        raise SystemExit("torque-off not verified; nothing written")
    reads = {i: [] for i in ids}
    for _ in range(20):
        tel, _ = bus.tick()
        for i in ids:
            if tel.get(i):
                reads[i].append(tel[i]["pos"])
        time.sleep(0.05)
    for j, c in cal["joints"].items():
        if c["id"] in reads and len(reads[c["id"]]) >= 10:
            r = reads[c["id"]]
            c.update(zero_count=int(np.median(r)), zero_pose="STAND",
                     zero_source="calib %s: torque off, leg held in STAND, median of %d reads, spread %d counts"
                     % (time.strftime("%Y-%m-%d %H:%M"), len(r), max(r) - min(r)))
            k = JOINTS.index(j)
            pollen = int(round(2048 + float(DEFAULT_POSE[k]) * COUNTS_PER_RAD))
            c["pollen_convention_count"] = pollen
            c["horn_offset_counts_vs_pollen"] = c["zero_count"] - pollen
    json.dump(cal, open(CALIB, "w"), indent=1)
    print(json.dumps(cal["joints"], indent=1))


def cmd_delay0(args):
    cal = load_calib()
    ids = [c["id"] for c in cal["joints"].values() if c["id"] is not None]
    bus = LegBus(RouterTransport(), ids)
    out = {}
    for i in ids:
        before = bus.read_reg(i, 7, 1)
        if before and before[0] != 0:
            bus.write_reg(i, 55, [0])
            bus.write_reg(i, 7, [0])
            bus.write_reg(i, 55, [1])
        out[i] = {"before": before and before[0], "after": (bus.read_reg(i, 7, 1) or [None])[0]}
    print(json.dumps(out, indent=1))


def cmd_timing(args):
    from run_policy import Policy, Runner
    mujoco, model, data = load_sim(args)
    run = Runner(model, data)
    pol = load_policy(POLICY)
    run.home = POSE0.astype(np.float32)
    pc = time.perf_counter_ns
    obs_t, inf_t = [], []
    for k in range(args.n):
        t0 = pc()
        o = run.obs((0.25, 0.0, 0.0))
        t1 = pc()
        a = pol(o)
        t2 = pc()
        run.apply(a, pol.action_scale)
        for _ in range(DECIMATION):
            mujoco.mj_step(model, data)
        if k >= 200:
            obs_t.append((t1 - t0) / 1e6)
            inf_t.append((t2 - t1) / 1e6)
    res = {"host": os.uname().nodename, "machine": os.uname().machine, "n": len(inf_t), "label": "MEASURED on this host",
           "infer_ms": {p: pct(inf_t, q) for p, q in (("p50", 50), ("p99", 99), ("max", 100))},
           "obs_ms": {p: pct(obs_t, q) for p, q in (("p50", 50), ("p99", 99), ("max", 100))}}
    try:
        res["cpu"] = open("/proc/cpuinfo").read().count("processor")
        res["governor"] = open("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor").read().strip()
        res["max_khz"] = int(open("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq").read())
    except OSError:
        pass
    if args.bus:
        cal = load_calib()
        ids = [c["id"] for c in cal["joints"].values() if c["id"] is not None] or [int(x) for x in args.bus.split(",")]
        bus = LegBus(RouterTransport(), ids)
        bt = [bus.tick()[1] for _ in range(500)][20:]
        res["bus_batch_read_only_ms"] = {"ids": ids, "n": len(bt), "p50": pct(bt, 50), "p99": pct(bt, 99), "max": pct(bt, 100)}
    os.makedirs(OUT, exist_ok=True)
    json.dump(res, open(os.path.join(OUT, "timing_%s.json" % os.uname().machine), "w"), indent=1)
    print(json.dumps(res, indent=1))


def cmd_run(args):
    ok, why = go_ticked(args.go)
    if not ok:
        raise SystemExit("REFUSED: %s. Leif ticks GO in the safety checklist first." % why)
    print(why)
    run_loop(args, RouterTransport(), load_calib(), parse_stages(args.stages), args.name or time.strftime("leg_%Y%m%d_%H%M%S"))


# ---- Mac side: deploy + remote -------------------------------------------------------------------------
def adb(*a, check=True, capture=True):
    base = ["adb"] + (["-s", BOARD_SERIAL] if BOARD_SERIAL else [])
    r = subprocess.run(base + list(a), capture_output=capture, text=True)
    if check and r.returncode:
        raise SystemExit("adb %s failed: %s" % (" ".join(a), r.stderr))
    return r.stdout if capture else ""


def build_board_py(pyv):
    """aarch64 manylinux wheels for the board's python, unzipped into one dir pushed as PYTHONPATH
    (no pip, no venv needed on the board). mujoco pinned to this Mac's version so the .mjb loads."""
    import mujoco
    site = os.path.join(OUT, "board-py%s" % pyv)
    if os.path.exists(os.path.join(site, ".done")):
        return site
    wh = os.path.join(OUT, "wheels-py%s" % pyv)
    os.makedirs(wh, exist_ok=True)
    subprocess.run([sys.executable, "-m", "pip", "download", "--only-binary=:all:", "-d", wh,
                    "--platform", "manylinux_2_28_aarch64", "--platform", "manylinux2014_aarch64",
                    "--platform", "manylinux_2_17_aarch64", "--python-version", pyv,
                    "mujoco==%s" % mujoco.__version__, "onnxruntime"], check=True)
    import zipfile
    os.makedirs(site, exist_ok=True)
    for w in os.listdir(wh):
        if w.endswith(".whl"):
            zipfile.ZipFile(os.path.join(wh, w)).extractall(site)
    open(os.path.join(site, ".done"), "w").write(time.strftime("%F %T"))
    return site


def cmd_prep(args):
    print(build_board_py(args.pyv))


def cmd_deploy(args):
    import mujoco
    devs = [l for l in subprocess.run(["adb", "devices"], capture_output=True, text=True).stdout.splitlines()[1:] if l.strip()]
    if not devs:
        raise SystemExit("adb devices: empty. The board is not on USB.")
    pyv = adb("shell", "python3 -c 'import sys;print(\"%d%d\" % sys.version_info[:2])'").strip()
    site = build_board_py(pyv)
    model, _ = common.load_model(args.robot, os.path.join(OUT, "scene_%s.xml" % args.robot))
    mjb = os.path.join(OUT, "duck_%s.mjb" % args.robot)
    mujoco.mj_saveModel(model, mjb, None)
    adb("shell", "mkdir -p %s/sim/policies %s/electronics/bringup-2026-10-02-unoq-bus/board %s/out/unoq-leg" % ((BOARD_DIR,) * 3))
    for src, dst in [(os.path.join(HERE, f), "sim/") for f in ("common.py", "run_policy.py", "unoq_leg_real.py")] + \
                    [(POLICY, "sim/policies/"), (os.path.join(BUSDIR, "bus.py"), "electronics/bringup-2026-10-02-unoq-bus/")] + \
                    [(os.path.join(BUSDIR, "board", f), "electronics/bringup-2026-10-02-unoq-bus/board/") for f in ("bridge.py", "minipack.py")] + \
                    [(mjb, "out/unoq-leg/")] + ([(CALIB, "sim/")] if os.path.exists(CALIB) else []):
        adb("push", src, "%s/%s" % (BOARD_DIR, dst))
    if adb("shell", "test -d %s/py && echo y || echo n" % BOARD_DIR).strip() != "y" or args.repush_py:
        adb("push", site, "%s/py" % BOARD_DIR)
    print(adb("shell", "cd %s && PYTHONPATH=py python3 -c 'import mujoco, onnxruntime, numpy; print(\"board imports ok\", "
                       "mujoco.__version__, onnxruntime.__version__, numpy.__version__)'" % BOARD_DIR))
    have = adb("shell", "cd %s/electronics/bringup-2026-10-02-unoq-bus/board && python3 -c "
                        "'import bridge; b=bridge.Bridge().connect(); b.call(\"bus_begin\", 1000000); print(len(b.call(\"bus_batch\", b\"\", 100)))' 2>&1" % BOARD_DIR, check=False)
    print("bus_batch on the MCU:", "yes" if have.strip().isdigit() else "NO -> flash servo-bus-control/mcu (tools/deploy.sh mcu step): " + have.strip()[-200:])


def cmd_remote(args, rest):
    adb("shell", "systemctl --user stop servo-bus-control 2>/dev/null; pkill -f servo-bus-control; pkill -f servo_live.py; true", check=False)
    for f in ("unoq_leg_real.py", "run_policy.py", "common.py"):
        adb("push", os.path.join(HERE, f), "%s/sim/" % BOARD_DIR)
    if os.path.exists(CALIB):
        adb("push", CALIB, "%s/sim/" % BOARD_DIR)
    for r in rest:
        if r.endswith(".md") and os.path.exists(os.path.join(ROOT, r)):
            adb("shell", "mkdir -p %s/%s" % (BOARD_DIR, os.path.dirname(r)))
            adb("push", os.path.join(ROOT, r), "%s/%s" % (BOARD_DIR, r))
    mjb = "out/unoq-leg/duck_%s.mjb" % args.robot
    line = "cd %s && PYTHONPATH=py python3 -u sim/unoq_leg_real.py %s --mjb %s" % (BOARD_DIR, " ".join(rest), mjb)
    print("board$", line, flush=True)
    rc = subprocess.run(["adb"] + (["-s", BOARD_SERIAL] if BOARD_SERIAL else []) + ["shell", "-t", line]).returncode
    os.makedirs(OUT, exist_ok=True)
    adb("pull", "%s/out/unoq-leg/." % BOARD_DIR, OUT, check=False)
    adb("pull", "%s/sim/unoq_leg_calib.json" % BOARD_DIR, CALIB, check=False)
    sys.exit(rc)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["dry", "scan", "calib", "delay0", "timing", "run", "prep", "deploy", "remote"])
    ap.add_argument("--robot", default="ours", help="sim robot (common.ROBOT_FILES); 'ours' = our geometry")
    ap.add_argument("--mjb", default=None, help="compiled model (board: written by deploy)")
    ap.add_argument("--stages", default="0.25:10,0.5:10,1.0:20", help="amplitude:seconds,... around STAND")
    ap.add_argument("--vx", type=float, default=0.25, help="forward command m/s (run_policy default)")
    ap.add_argument("--warmup", type=float, default=0.5)
    ap.add_argument("--intent-sock", default=None, help="pet v1: take vx/vy/wz/head from pet/intent.py datagrams on this "
                    "unix socket (deadman 0.5 s -> stand) instead of --vx; docs/PET-SOFTWARE-DESIGN.md 1.3")
    ap.add_argument("--obs-left", choices=["sim", "real"], default="sim",
                    help="sim: policy sees MuJoCo's left leg (leg hangs free); real: measured servo q/qdot in the obs")
    ap.add_argument("--imu", choices=["sim", "mpu6050"], default="sim",
                    help="where obs[0:6] (angular velocity and projected gravity) comes from. sim = the "
                         "simulated duck beside the real one, which steps but cannot balance; mpu6050 = the "
                         "sensor on Huey's body plate, read through the servo daemon")
    ap.add_argument("--end", choices=("off", "hold"), default="off",
                    help="what a CLEAN end does: off = torque off (the old behaviour), hold = pin the last "
                         "pose at --hold-cap. Every stop reason still goes limp either way.")
    ap.add_argument("--hold-cap", type=int, default=400,
                    help="servo torque limit 0..1000 while holding the last pose after --end hold")
    ap.add_argument("--soft", type=int, default=None, help="soft muscle on top of the policy: servo torque limit 0..1000 "
                    "(e.g. 280) + hand-following offset that relaxes back (Leif 18:49)")
    ap.add_argument("--soft-follow", type=float, default=0.25, help="how much the goal follows a push per tick (lower = pushes back more)")
    ap.add_argument("--time-scale", type=float, default=1.0, help="wall-clock speed of the policy: 0.1 = 10 %% (slow motion; "
                    "the simulated duck keeps its own 20 ms steps)")
    ap.add_argument("--speed", type=int, default=None, help="servo speed cap, steps/s (default RUN_SPEED = no cap)")
    ap.add_argument("--acc", type=int, default=None, help="servo acceleration register (x100 steps/s^2), default RUN_ACC")
    ap.add_argument("--no-stops", action="store_true", help="Leif 18:19: no voltage/tracking/miss/jump stops for this run; "
                    "the 55 C stop, the STOP file and torque-off at the end stay")
    ap.add_argument("--touch", action="store_true", help="Leif 18:19 'touch it while it runs': no tracking stop, voltage "
                    "stop only below 4.5 V on 3 fresh reads in a row (~1.5 s); temperature, jump and STOP stay on")
    ap.add_argument("--ghost-max", type=int, default=None,
                    help="confirmed corrupt reads allowed before the run stops (default %d). A read that jumps "
                         "further than a servo can drive is held as a question, not a verdict: if the NEXT read "
                         "agrees, the limb really moved that fast (gravity does this) and the run carries on; "
                         "only a snap-back counts here." % LegBus.GHOST_MAX)
    ap.add_argument("--go", default=None, help="safety checklist .md whose '- [x] **GO**' line Leif ticked")
    ap.add_argument("--ids", default=None, help="calib: servo ids hip_yaw,hip_roll,hip_pitch,knee,ankle (- = none)")
    ap.add_argument("--n", type=int, default=3000, help="timing: inferences")
    ap.add_argument("--bus", default=None, help="timing: also time read-only bus_batch (ids if no calib)")
    ap.add_argument("--fake-rtt-ms", type=float, default=7.0)
    ap.add_argument("--fake-fault", choices=["miss", "hot", "volt"], default=None, help="dry: break the fake bus 5 s in")
    ap.add_argument("--repush-py", action="store_true")
    ap.add_argument("--pyv", default="313", help="prep: board python, e.g. 313 (Debian 13)")
    ap.add_argument("--name", default=None)
    ap.add_argument("--joints", choices=["left", "legs", "all"], default="left",
                    help="which joints this process may drive: left = the 5 left-leg joints (the 2026-10-03 bench), "
                         "legs = both legs with the head held at its zero, all = both legs and the head")
    ap.add_argument("--head", choices=["hold", "policy"], default="hold",
                    help="with --joints legs/all: hold holds the 4 head joints at their zero while the legs walk")
    ap.add_argument("--calib", default=None, help="calibration file (default sim/unoq_leg_calib.json)")
    if len(sys.argv) > 1 and sys.argv[1] == "remote":
        args = ap.parse_args(["remote"] + [a for a in sys.argv[2:] if a.startswith("--robot")])
        return cmd_remote(args, sys.argv[2:])
    args = ap.parse_args()
    set_joints(args.joints)
    if args.calib:
        global CALIB
        CALIB = args.calib
    {"dry": cmd_dry, "scan": cmd_scan, "calib": cmd_calib, "delay0": cmd_delay0, "timing": cmd_timing,
     "run": cmd_run, "prep": cmd_prep, "deploy": cmd_deploy}[args.cmd](args)


if __name__ == "__main__":
    main()
