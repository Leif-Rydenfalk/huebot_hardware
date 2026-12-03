#!/usr/bin/env python3
"""huey_alive_board.py -- the behaviour loop on the UNO Q, with the servos. It does not end.

Leif, 2026-10-05 02:27: "Why is he limp all the time? It should act like an animal." and "I want to
see constant movement. I want to see it run around and do stuff, not just be lying there."

    # rehearse the whole thing with fake servos: NOTHING reaches the bus
    python3 sim/huey_alive_board.py --dry-run --seconds 30

    # on the board, once the bus is handed over
    python3 sim/huey_alive_board.py --send --i-have-the-bus --imu daemon

THE DECISIONS ARE NOT IN THIS FILE. huey_brain.Brain decides which of the four nets drives the
servos and what it is asked for, and sim/huey_alive.py runs the identical brain in MuJoCo. This
file is the body: the IMU, the servo bus, the safety, and the clock.

--dry-run IS THE DEFAULT and it cannot touch the bus: the transport is unoq_leg_real.FakeTransport,
fourteen simulated servos answering the same wire bytes in-process, and no socket is opened to
anything. Sending needs BOTH --send and --i-have-the-bus, because another operator owns the bus
most of the time and a flag typed by accident must not be enough.

WHAT STOPS HIM, and what does not. He never goes limp because a timer ran out -- that is the whole
point, and the end of a --seconds run pins the last pose instead (unoq_leg_real.hold_last_pose).
Torque comes off for these, and only these:
    bus over 8.4 V on one fresh read   (two packs in series would cook sixteen servos)
    any servo at 55 C
    the IMU missing 10 reads in a row  (the net decides which way up he is; not on a stale one)
    3 missed replies in a row, or a position read that jumped further than a servo can move
    the STOP file, Ctrl-C, SIGTERM, or STOP ALL from anyone
LOW VOLTAGE DOES NOT STOP HIM. Leif, 2026-10-05: a sagging pack slows Huey's moves, it does not end
them. Under V_MIN the wander commands are scaled down and the get-up nets are left alone, because
the one thing he must still be able to do on a tired pack is stand up.
"""
import argparse
import json
import math
import os
import signal
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402
import huey_brain as HB  # noqa: E402
import unoq_leg_real as UL  # noqa: E402
from common import CTRL_DT, DECIMATION  # noqa: E402

# --hold-still: how many joints may still be unread when the hold pose is locked, and the tick by
# which it locks anyway so a bus that never answers cannot hang the run at home forever.
# Printed as the FIRST line of a dry run and carried as the first key of its report. --dry-run is
# the DEFAULT and --send is what turns it off, so a dry run otherwise reads exactly like a real
# one: on 2026-10-05 three of them reported 400 ticks in 8.2 s, a clean 48.8 Hz, from 14 fake
# servos in this process, and the numbers were quoted before anyone read "dry_run": true.
DRY_BANNER = ("=== DRY RUN. NOTHING REACHED THE ROBOT. Fake servos in this process. "
              "Pass --send (and --i-have-the-bus) to drive the real one. ===")

SLEW_DT_MAX = 0.2             # --slew-deg-s: the longest tick the clamp will credit. A bus stall
                              # of 31 s was measured on 2026-10-05; crediting it would licence a
                              # jump of several whole turns in one step.
def _fixed_step_deg():
    """The old path's fixed step, in degrees, read from the constant rather than retyped."""
    import huey_alive as _ha
    return math.degrees((_ha.HD1910_RPM * 2 * math.pi / 60.0) * CTRL_DT)


HOLD_MAX_UNREAD = 2
HOLD_LOCK_DEADLINE = 50       # 1 s at 50 Hz

OUT = os.path.join(common.ROOT, "out", "huey-alive")
# below this the pack is tired: the wander slows down. It does NOT stop (Leif 2026-10-05)
V_SLOW = UL.V_MIN
SLOW_FLOOR = 0.35          # the slowest the wander is allowed to get, as a fraction of the command



def tilt_summary(tilts):
    """-> how far up he ever got, or an honest absence.

    `min_deg` is the headline: lying on a side reads about 87 deg, upright reads 0, and BALANCE needs
    under 20. `seconds_under` says how long he held each bar, because a single tick at 30 deg is a
    lurch and two seconds at 30 is a get-up that stalled. An empty list is NOT 0 deg -- 0 deg is
    perfectly upright, the most consequential reading there is -- so it returns nulls and says why.
    """
    if not tilts:
        return {"n": 0, "min_deg": None, "p05_deg": None, "median_deg": None, "max_deg": None,
                "seconds_under": {}, "why": "no tilt was ever measured in this run, which is not the "
                                            "same as a tilt of zero"}
    v = sorted(tilts)
    n = len(v)
    return {"n": n, "min_deg": round(v[0], 1), "p05_deg": round(v[max(0, n // 20)], 1),
            "median_deg": round(v[n // 2], 1), "max_deg": round(v[-1], 1),
            "seconds_under": {str(b): round(sum(1 for x in v if x < b) * CTRL_DT, 2)
                              for b in (20, 30, 45, 60)}}



def body_rotation_summary(gravs):
    """-> how far the body turned during the run, in degrees, independent of the IMU mounting.

    The mounting rotation R is applied to every gravity sample, and a rotation preserves angles, so
    the angle between sample t and sample 0 is the same number whatever R is loaded -- including the
    identity that was loaded for every run before 2026-10-05. That makes this the one score that can
    compare two candidate mountings fairly, and the one that answers "did he physically move" rather
    than "did the policy believe he moved".

    An empty list returns nulls. No samples is not zero rotation.

    *** DO NOT USE max_deg AS A SCORE. MEASURED 2026-10-05 AND IT IS MOSTLY VIBRATION. ***

    `gravs` comes off the ACCELEROMETER, which reads the body's acceleration as well as gravity.
    The servos shake the frame hard enough that the angle between two consecutive samples is
    dominated by that shaking rather than by any turning.

    The same IMU carries a GYRO -- a different physical sensor, measuring angular rate directly,
    blind to linear vibration. On the 20 s run of 2026-10-05 the raw gravity vector implied
    753 deg/s at p90 while the gyro said 31 deg/s at p90 and 59 at its maximum. A 24x
    disagreement, and 22x to 27x on every other run with ticks. Two sensors on one body cannot
    both be right about how fast it is turning, and for a rate it is the gyro that is trustworthy.

    Rescored against the gyro, every number this project reported collapses:

        door04 cap 500    21.4 deg reported ->  4.7 deg actual
        cap850            27.9 deg reported ->  6.7 deg actual
        fullrate1         ~22  deg reported ->  6.9 deg actual
        supply01          30.0 deg reported ->  6.6 deg actual

    A stand needs about 90 degrees, so those differences were never the signal anyone read them
    as -- a measured "8 degree gain" from clearing holding torque was retracted on this.

    The mount-independence argument above is still correct and is not what was wrong. A rotation
    does preserve angles. It just cannot tell rotation from shaking, because both reach this
    function as a change in the same vector.

    USE `sim/rail_report.py --profile` INSTEAD. It median-filters the gravity vector and picks the
    width by a rule rather than by taste -- the narrowest window whose implied rate agrees with
    the gyro within 1.5x -- and answers CANNOT DETERMINE when no width agrees, or when the run
    carries no gyro to check against at all.

    This function is left in place because the per-run reports already on disk were written with
    it and a reader needs to know what that field meant. It is a record, not a score.
    """
    if len(gravs) < 2:
        return {"n": len(gravs), "max_deg": None, "final_deg": None, "p95_deg": None,
                "why": "fewer than two gravity samples, so no rotation could be measured; that is "
                       "not the same as the body having stayed still"}

    def ang(a, b):
        na = math.sqrt(sum(x * x for x in a)) or 1.0
        nb = math.sqrt(sum(x * x for x in b)) or 1.0
        c = sum(x * y for x, y in zip(a, b)) / (na * nb)
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    g0 = gravs[0]
    d = [ang(g0, g) for g in gravs]
    sd = sorted(d)
    return {"n": len(gravs), "max_deg": round(max(d), 1), "final_deg": round(d[-1], 1),
            "p95_deg": round(sd[int(0.95 * (len(sd) - 1))], 1),
            "seconds_over": {str(b): round(sum(1 for x in d if x > b) * CTRL_DT, 2)
                             for b in (5, 15, 30, 60)}}


def tilt_from_gravity(grav):
    """Projected gravity -> degrees off level. Same arithmetic as sim/imu.py tilt_deg; repeated here
    so the board loop does not import the IMU module when it is running dry."""
    gx, gy, gz = (float(v) for v in grav)
    return math.degrees(math.atan2(math.hypot(gx, gy), -gz))


class SteadyFakeTransport(UL.FakeTransport):
    """The dry run's fake servos, advanced by the CONTROL TICK instead of by the wall clock.

    unoq_leg_real.FakeServo.advance() moves by however much real time has passed, which is right
    when it stands in for a servo on a bench. In a rehearsal on a loaded Mac it is not: a 48 ms
    hiccup lets a fake servo travel 301 counts between two reads, LegBus's ghost-read guard
    (JUMP_MAX 300 counts, there to catch two servos answering on one id) correctly refuses it, and
    the whole dry run ends with "read jump id 22 1717 -> 2028" (measured 2026-10-05) -- a true
    reading about the Mac and nothing at all about the loop. Pinning the clock to one tick per
    batch makes the rehearsal measure the loop. The guard itself is untouched: on the real bus a
    hiccup still cannot be told from a bad reply, and still stops him.
    """

    def batch(self, frames, wait_us=3000):
        now = time.perf_counter()
        for s in self.s.values():
            s.t = now - CTRL_DT
        # FakeTransport's own "miss" fault drops a reply only from a 4-byte sync read, and LegBus.tick
        # asks for 6 (position, speed, load). So the fault could never fire in this loop and the
        # missed-reply stop looked fine while being untested (measured 2026-10-05). Here the servo is
        # simply taken off the bus, which is what "stopped answering" means. Its own file is left
        # alone: another operator holds it open.
        if self.faulted("miss") and self.s:
            self._gone = getattr(self, "_gone", None) or self.s.pop(min(self.s))
        # busquiet is the OPPOSITE fault and the one that actually happened: every servo stops
        # answering in the same tick. On hardware 2026-10-05 03:42 all seven went quiet together
        # and the daemon logged it as one 48.4 s stall it recovered from. The old rule reported
        # that as "3 missed replies in a row" and dropped the robot, so this fault is the proof
        # that the two cases now end differently -- miss lets go, busquiet holds.
        # It is a WINDOW, not a deletion. The first version simply removed every servo and the
        # selftest went red -- correctly: with the servos gone from the fake bus for good, the
        # final hold can never read torque back, so the run ended limp and the check caught it.
        # But that is not the event this is modelling. The measured stall lasted 48.4 s and then
        # the bus CAME BACK (daemon: stalls 1, soft_recovers 1). A fault that never recovers tests
        # a robot we have never seen. It goes quiet for BUSQUIET_S and then answers again.
        if self.fault and self.fault[0] == "busquiet":
            since = time.perf_counter() - self.t0 - self.fault[1]
            if 0 < since < BUSQUIET_S:
                self._allgone = getattr(self, "_allgone", None) or dict(self.s)
                self.s.clear()
            elif since >= BUSQUIET_S and getattr(self, "_allgone", None):
                self.s.update(self._allgone)
                self._allgone = None
        return UL.FakeTransport.batch(self, frames, wait_us)


BUSQUIET_S = 4.0       # how long the selftest's bus-wide stall lasts before the bus answers again
START_WAIT_TRIES = 12  # measured stalls run 20 to 48 s, so 12 x 5 s waits out a long one
START_WAIT_S = 5.0


def through_stall(what, fn, tries=START_WAIT_TRIES, wait=START_WAIT_S):
    """Run one bus call, and wait out a stall rather than dying in the middle of setup.

    Fifth copy of the same crash, measured 2026-10-05 04:44 in roulade attempt 2: the startup
    guard covered the FIRST bus.tick() and nothing after it, so the 504 landed one line later in
    the home-pose ramp (huey_alive_board.py:328) and the attempt was lost with a stack trace.
    Setup is the one stretch where waiting costs nothing that matters: the goals are already at
    the measured pose, so holding still is exactly what a wait looks like from outside.
    """
    for attempt in range(tries):
        try:
            return fn()
        except RuntimeError as e:
            print(json.dumps({"what": "waiting for the bus", "during": what,
                              "attempt": attempt + 1, "of": tries, "why": str(e)}), flush=True)
            time.sleep(wait)
    raise SystemExit("the bus did not answer during %s in %.0f s of waiting; the run never "
                     "started properly" % (what, tries * wait))


class Senses:
    """Where the tilt and the first six obs slots come from. Two sources, one shape.

    shadow: a MuJoCo duck stepped beside the real one, which is what unoq_leg_real.run_loop has
            always done, and the only source a dry run has.
    imu:    the MPU-6050 on the body plate, through sim/imu.py. Its gyro and gravity REPLACE the
            shadow's in the obs, and its gravity is what the brain reads the tilt off.
    """

    def __init__(self, kind, robot="ours_allcollisions", start="side_right", home=None,
                 stale_limit=0.5):
        import mujoco
        self.mujoco = mujoco
        self.kind = kind
        model, _ = common.load_model(robot, os.path.join(OUT, "scene_%s.xml" % robot))
        # The shadow duck must carry the servos Huey has, not the ones the MJCF ships. Pollen's file
        # is a BAM-identified XL330: forcerange +-0.96 N m. Our HD-1910s stall at 1.18 N m at 6.0 V
        # (vendor sheet A/0 2026-09-07). Left at 0.96 the shadow fell over inside 2 s under the same
        # net that holds it up at 1.18 -- the shadow was weaker than the robot it stands in for.
        import huey_alive as _HA
        model.actuator_forcerange[:] = [-_HA.HD1910_NM, _HA.HD1910_NM]
        self.model = model
        # WHERE THE SHADOW STARTS, and why it is on the floor by default. The bare STAND keyframe is
        # marginally stable in this model: standing on it, the loop's own rounding is enough to send
        # the duck over inside 2 s, while the identical nets and the identical brain run 60 s with
        # 94.6 % of the time upright when he starts on his side and velstand picks him up
        # (sim/huey_alive.py, measured 2026-10-05). Settling the keyframe first is worse, not better:
        # with ctrl pinned at the home pose and no net running, the servos' own position loops cannot
        # hold him and he reads 83 deg after 1 s. So the shadow starts where a cold Huey really is,
        # on the floor, and the first thing the loop does is get him up.
        import getup_probe as GP
        self.start = start
        if start in GP.POSES:
            self.data, self.runner = GP._place(model, start, "default", home)
        else:
            from run_policy import Runner
            self.data = mujoco.MjData(model)
            kid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "STAND")
            mujoco.mj_resetDataKeyframe(model, self.data, kid)
            mujoco.mj_forward(model, self.data)
            self.runner = Runner(model, self.data)
        self.imu = None
        self.miss = 0
        self.last = None
        # When the sample last CHANGED, which is the only staleness this loop can measure without a
        # second HTTP call per tick. Measured 2026-10-05 03:55 on Huey lying still: 107 reads in
        # 4.0 s gave 107 DISTINCT accel_lsb triples and zero repeats, so a value that stops moving
        # is a frozen snapshot and not a still robot. Repeats alone are not enough, because polling
        # at 50 Hz can outrun the sampler; only a repeat that OUTLASTS the staleness window counts.
        # This matters because the MPU-6050 stops sampling after every MCU app restart until
        # something asks it to, and the recovery ladder's cure for a stall IS an MCU app restart
        # (foreman/microduck-assembly.34.5, 03:43: began false, bus -1, snapshot 7 minutes old
        # while the sampler loop had run 21251 times). Its daemon-side re-arm closes the other end.
        # A sample handed to us by the goal door's reply, instead of one we fetch ourselves.
        # (sample dict, perf_counter when the reply arrived). The daemon has had the IMU in
        # imu_cache the whole time with no way out that did not queue a command behind the bus
        # thread -- that queue IS the 17.46 ms this loop was paying per tick for one sample
        # (.34.5, 2026-10-05). Carried on the reply it costs nothing extra on the wire.
        self.door_imu = None
        self.door_ages = []
        self.own_reads = 0
        self.door_reads = 0
        self.door_too_old = 0
        self.fresh_at = None
        self.raw_prev = None
        self.stale_s = 0.0
        self.stale_limit = stale_limit
        if kind == "daemon":
            import imu as imu_mod
            self.imu = imu_mod.Imu()

    # How old a door-carried sample may be by the time WE use it, in ms. The daemon's own age_ms
    # covers the sensor to the daemon; this adds the time since the reply reached us, which is one
    # loop period because the reply arrives at the END of the previous tick. Both halves are counted
    # against one budget, because the policy cannot tell them apart and neither can the robot.
    DOOR_IMU_MAX_MS = 60.0

    def offer(self, door, arrived_at=None):
        """Take the IMU sample off a goal-door reply. None, or no `imu` key, offers nothing.

        `arrived_at` is when the REPLY came back, not when this is called. Reading the clock here
        would understate the age by a whole loop period, and the loop period is the larger half.
        """
        s = (door or {}).get("imu")
        self.door_imu = None if not s else (s, arrived_at if arrived_at is not None else time.perf_counter())

    def offered(self):
        """-> (gyro, gravity) from the door's sample, or None to go and fetch one ourselves.

        NEVER fabricates. The door answers "imu": null when it has no sample, and a missing gravity
        vector must not become [0, 0, -1] for exactly the reason a missing position must not become
        2048: a policy handed a level reading while the robot is falling will drive it off a table.
        """
        if self.imu is None or not self.door_imu:
            return None
        s, at = self.door_imu
        self.door_imu = None                       # one sample is used once; the next tick gets its own
        age = float(s.get("age_ms") or 0.0) + (time.perf_counter() - at) * 1000.0
        if age > self.DOOR_IMU_MAX_MS:
            self.door_too_old += 1
            return None
        # `convert` is the one decoder for this sensor, shared with sim/imu.py, so the two ends of
        # the robot cannot start disagreeing about which way is up. It gates on sample["ok"], which
        # is this transport's envelope rather than the sensor's: the door states a missing sample as
        # null, so a dict carrying accel_lsb and gyro_lsb IS a sample.
        import imu as imu_mod
        got = imu_mod.convert(dict(s, ok=True), self.imu.R, self.imu.bias)
        if got is None:
            return None
        self.door_reads += 1
        self.door_ages.append(age)
        return got

    def imu_source_report(self):
        a = sorted(self.door_ages)
        return {"from_the_door": self.door_reads, "fetched_ourselves": self.own_reads,
                "door_samples_too_old": self.door_too_old,
                "door_age_ms_p50": None if not a else round(a[len(a) // 2], 1),
                "door_age_ms_p99": None if not a else round(a[min(len(a) - 1, int(0.99 * len(a)))], 1),
                "budget_ms": self.DOOR_IMU_MAX_MS,
                "note": "age is the daemon's own age_ms PLUS the time since its reply reached us, "
                        "which is one loop period: the reply arrives at the end of the previous tick"}

    def step(self):
        for _ in range(DECIMATION):
            self.mujoco.mj_step(self.model, self.data)

    def sense(self):
        """-> (tilt_deg, trunk_z or None, gyro or None, gravity or None). The trunk height is a
        simulation number and is None whenever the IMU is the source: the board cannot measure it,
        and the brain works off the tilt alone (huey_brain selftest check 7)."""
        r = self.runner
        q = self.data.qpos[r.root_qadr + 3:r.root_qadr + 7]
        roll, pitch = common.quat_to_roll_pitch(q)
        sim_tilt = math.degrees(max(abs(float(roll)), abs(float(pitch))))
        sim_z = float(self.data.qpos[r.root_qadr + 2])
        if self.imu is None:
            return sim_tilt, sim_z, None, None
        now = time.perf_counter()
        got = self.offered()
        if got is None:
            self.own_reads += 1
            got = self.imu.read()
        if got is None:
            self.miss += 1
            self.stale_s = 0.0 if self.fresh_at is None else now - self.fresh_at
            # A tilt we have not been able to refresh is not a tilt. The old line handed back
            # self.last[0] for as long as the reads kept failing, so a stale number was presented
            # as the current one with nothing marking it.
            return (None, None, None, None)
        self.miss = 0
        gyro, grav = got
        raw = (tuple(float(v) for v in gyro), tuple(float(v) for v in grav))
        if raw != self.raw_prev or self.fresh_at is None:
            self.fresh_at = now
            self.raw_prev = raw
        self.stale_s = now - self.fresh_at
        self.last = (tilt_from_gravity(grav), None, gyro, grav)
        if self.stale_s > self.stale_limit:
            return (None, None, None, None)
        return self.last


def live_write(path, d):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f)
    os.replace(tmp, path)


def run(args):
    os.makedirs(OUT, exist_ok=True)
    UL.set_joints(args.joints)
    name = args.name or time.strftime("alive_%Y%m%d_%H%M%S")
    tick_path = os.path.join(OUT, name + "_ticks.jsonl")
    tr_path = os.path.join(OUT, name + "_transitions.jsonl")
    live_path = os.path.join(OUT, name + "_live.json")

    # ---- the bus, or a convincing imitation of it -------------------------------------------
    calib = UL.fake_calib() if args.dry_run else UL.load_calib()
    lm = UL.LegMap(calib)
    if not lm.j:
        raise SystemExit("no joint in %s has both an id and a zero_count: run scan + calib first" % UL.CALIB)
    if args.dry_run:
        # fourteen fake servos in this process. No socket, no daemon, no bus.
        start = [c["zero_count"] + 120 for _, _, c in lm.j]
        fault = (args.fake_fault, args.fake_fault_at) if getattr(args, "fake_fault", None) else None
        tr = SteadyFakeTransport(lm.ids, start, rtt_ms=args.fake_rtt_ms, fault=fault)
        bus_note = "FakeTransport: %d simulated servos in this process, nothing on the wire" % len(lm.ids)
    else:
        if not args.i_have_the_bus:
            raise SystemExit("--send needs --i-have-the-bus. Another operator owns the servo bus most of "
                             "the time; two bus masters is how servos get renumbered.")
        tr = UL.DaemonTransport(cap=args.cap, who="huey_alive")
        bus_note = "DaemonTransport cap %d via %s" % (args.cap, tr.url)
    bus = UL.LegBus(tr, lm.ids)
    bus.goal_door = bool(getattr(args, "goal_door", False)) and not args.dry_run
    bus.read_from_door = bool(getattr(args, "read_from_door", False)) and bus.goal_door

    # ---- the nets and the brain ---------------------------------------------------------------
    import huey_alive as HA
    slots, byfile, action_scale, home = HA.load_slots()
    UL.POSE0 = home
    senses = Senses(args.imu, args.robot, args.shadow_start, home,
                    stale_limit=args.imu_stale_seconds)
    runner = senses.runner
    runner.home = home.astype(np.float32)
    nj = lm.n
    lo, hi = runner.jnt_range[:nj, 0], runner.jnt_range[:nj, 1]
    # Where he IS when the process starts, not where a default says he is. Huey on his stand is
    # upright and must not have a get-up net run on him; Huey on the floor must. One reading decides.
    tilt0, z0, _, _ = senses.sense()
    start_state = HB.BALANCE if (tilt0 is not None and tilt0 < HB.Config().upright_tilt_deg) else HB.FALLEN
    print(json.dumps({"what": "first reading", "tilt_deg": None if tilt0 is None else round(tilt0, 1),
                      "trunk_z_m": None if z0 is None else round(z0, 4), "starting_in": start_state}),
          flush=True)
    cfg = HB.Config()
    if args.only_net:
        # .34, 2026-10-05 05:0x: one bounded test of roulade with nothing else interfering. A
        # timeout of 999 s is how huey_brain's own selftest pins a single net (its bite list
        # already carries "never swaps get-up nets"), so this uses the mechanism that is tested
        # rather than inventing a second one.
        cfg = HB.Config(getup_timeout_s=999.0)
    brain = HB.Brain(cfg, seed=args.seed, start_state=start_state, home=home,
                     action_scale=action_scale, disabled=args.disable_net)
    if args.only_net:
        brain.slot = args.only_net
        print(json.dumps({"what": "one net only", "net": HB.SLOT_FILES[args.only_net],
                          "why": "net switching is off for this run and the get-up timeout is "
                                 "999 s, so nothing takes the robot away from it"}), flush=True)
    cap_rad = (HA.HD1910_RPM * 2 * np.pi / 60.0) * CTRL_DT

    stop = {"why": None}
    signal.signal(signal.SIGINT, lambda *_: stop.update(why="Ctrl-C"))
    signal.signal(signal.SIGTERM, lambda *_: stop.update(why="SIGTERM"))
    stopfile = os.path.join(common.ROOT, "STOP")
    if os.path.exists(stopfile):
        os.remove(stopfile)
    print(json.dumps({"what": "huey_alive starting", "bus": bus_note, "imu": args.imu,
                      "joints": len(UL.JOINTS), "nets": HB.SLOT_FILES,
                      "seconds": args.seconds or "forever", "ticks": tick_path}), flush=True)

    # ---- where is he now, then ease to the home pose -------------------------------------------
    # The FOURTH place in one night where a stalled bus became a traceback: 04:36, this very line,
    # before the loop had run a single tick. The run loop was fixed (3ca34814), then this file's
    # copy of it (817f3c53), then hold_last_pose in the teardown (c5390ebb) -- and the startup read
    # was still bare. Measured stalls run 20 to 48 s and arrive every 3 to 4 minutes, so a run
    # STARTING inside one is not an edge case, it is most of the attempts in a bad stretch.
    #
    # Dying is also the wrong answer here specifically, because at startup nothing is torqued yet:
    # there is no robot to drop and nothing to protect. Waiting is free. It waits out one full
    # stall and gives up with a reason rather than a stack trace.
    tel = None
    for attempt in range(START_WAIT_TRIES):
        try:
            tel, _ = bus.tick()
            break
        except RuntimeError as e:
            print(json.dumps({"what": "waiting for the bus before starting",
                              "attempt": attempt + 1, "of": START_WAIT_TRIES, "why": str(e)}),
                  flush=True)
            time.sleep(START_WAIT_S)
    if tel is None:
        raise SystemExit("the bus never answered in %.0f s of waiting, so the run never started; "
                         "nothing was torqued" % (START_WAIT_TRIES * START_WAIT_S))
    missing = [i for i in lm.ids if tel.get(i) is None]
    if missing:
        raise SystemExit("servo ids %s do not answer; torque left off" % missing)
    q_now, _ = lm.to_rad(tel)
    lm.start = {i: tel[i]["pos"] for i in lm.ids}
    for _, _, c in lm.j:                       # goal = here, no jump, in the servo's own encoding
        here = UL.smag16(tel[c["id"]]["pos"])
        through_stall("writing the start goals",
                      lambda i=c["id"], h=here: bus.write_reg(i, 42, [h & 0xFF, (h >> 8) & 0xFF]))
    stand = home[:nj].astype(float)
    through_stall("switching torque on", lambda: bus.torque(True))
    t0 = time.perf_counter()
    n_ramp = int(UL.RAMP_S / CTRL_DT)
    for k in range(n_ramp):
        a = (k + 1) / n_ramp
        q = np.where(np.isnan(q_now), stand, q_now + a * (stand - np.nan_to_num(q_now)))
        through_stall("easing to the home pose",
                      lambda: bus.tick(lm.to_counts(q), speed=UL.RAMP_SPEED))
        if stop["why"]:
            break
        UL._sleep_to(t0 + (k + 1) * CTRL_DT)
    brain.ctrl = [float(v) for v in home]      # the pose the first cross-fade starts from
    print(json.dumps({"what": "at the home pose", "t": round(time.perf_counter() - t0, 2)}), flush=True)

    # ---- the loop that does not end --------------------------------------------------------------
    ticks = open(tick_path, "w")
    silence = UL.Silence(lm.ids, dark_s=args.dark_seconds, quiet_s=args.quiet_seconds)
    d_prev = None
    tilt_unknown = False
    n_unknown_ticks = 0
    # HOW FAR UP HE EVER GOT. The state log is a step function -- BALANCE needs tilt under 20 deg for
    # up_hold_s, so a run that lifts him from 87 deg to 30 scores exactly the same zero as one where
    # he never moves. Measured 2026-10-05: four IMU mountings 3.4, 41.2 and 138.8 deg apart all
    # returned FALLEN 4.0 / RISING 15.98 / BALANCE 0.0, byte for byte, which says nothing about
    # whether any of them helped. Keeping the tilt samples turns that binary into a measurement.
    tilts = []
    # HOW FAR HIS BODY ACTUALLY ROTATED, and the only score in this file that does NOT depend on the
    # IMU mounting. `tilt` is computed FROM the mounting, so ranking mountings by tilt compares
    # different measuring sticks. The ANGLE between the gravity vector now and at the start is
    # invariant under any rotation R, so it measures the real movement of the body in the chip's own
    # frame whatever mounting is loaded. Lying still reads ~0; rolling onto his feet reads ~90.
    gravs = []
    slow = 1.0
    n_slow_ticks = 0
    tick = 0
    if hasattr(tr, "arm"):
        tr.arm()          # the fault clock starts at the first tick, not at import time
        bus.forget_telemetry()   # ...and so does what we believe about volts and temps
    ta_prev = None            # previous tick's start, for the real-time slew clamp
    dt_real = CTRL_DT
    tstart = time.perf_counter()
    # .copy() is load-bearing. np.asarray on an array that is already float64 hands back THE SAME
    # ARRAY, so `prev_ctrl[:nj] = hw` below was writing into `home` itself: the base every net's
    # actions are added to drifted to last tick's target, and the duck thrashed to the joint limits
    # inside 0.6 s and never got up (2026-10-05). The MuJoCo harness never saw it because it starts
    # prev_ctrl at None and assigns `prev_ctrl = ctrl.copy()`.
    prev_ctrl = np.array(home, float, copy=True)
    # The last joint state READ BACK off Huey, in radians, NaN for a joint that did not answer.
    # It starts all-NaN so the first tick cannot present a fabricated measurement as one; with
    # commanded= passed, the first obs falls back to the home pose we are holding, which is true.
    q_meas = np.full(len(home), np.nan)
    hold_pose = None          # --hold-still: the one pose commanded for the whole run
    hold_locked_tick = None   # the tick it locked on; ticks before it are a move, not a hold
    hold_from_home = 0        # how many joints of it came from home because they did not read
    qd_meas = np.full(len(home), np.nan)
    t_meas = None            # when q_meas was read, so velocity can be differentiated from it
    obs_src = {"real": [], "cmd": [], "shadow": list(range(lm.n))}
    last_written = 0
    try:
        while not stop["why"]:
            ta = time.perf_counter()
            # The REAL period of the previous tick. The slew clamp below is a step per loop
            # ITERATION, so without this it silently tracks the loop rate instead of limiting a
            # speed: measured 2026-10-05, the same 11.04 deg step is 536 deg/s at 48.5 Hz and
            # 178 deg/s at 16 Hz. 39 of 51 real runs ran at 1.9-16.8 Hz.
            dt_real = CTRL_DT if ta_prev is None else min(max(ta - ta_prev, 1e-3), SLEW_DT_MAX)
            ta_prev = ta
            t = tick * CTRL_DT
            if args.seconds and t >= args.seconds:
                break
            senses.offer(bus.door, bus.door_at)     # the IMU rode in on the goal door's last reply
            tilt, z, gyro, grav = senses.sense()
            if tilt is not None:
                tilts.append(float(tilt))
            if grav is not None:
                gravs.append(tuple(float(v) for v in grav))
            if tilt is None:
                # TILT UNKNOWN. The old line put 0.0 here, which does not mean "unknown", it means
                # PERFECTLY UPRIGHT -- the most consequential reading there is, handed to a brain
                # whose every branch keys off tilt. A stale or missing sample would have read as
                # "he is standing" and could have walked a robot lying on its side.
                #
                # Instead the last decision stands: same net, same twist, same head. He keeps
                # moving under whatever he was already doing, and no state change and no net
                # switch is made on a number nobody measured (.34 03:52). The getup timeout does
                # not advance either, because brain.decide is not called at all.
                if d_prev is None:
                    tick += 1                  # nothing has ever been decided; stay at the home pose
                    UL._sleep_to(tstart + tick * CTRL_DT)
                    continue
                if not tilt_unknown:
                    print(json.dumps({"t": round(t, 2), "what": "tilt unknown",
                                      "why": "the IMU sample has not changed in %.2f s (limit %.2f): "
                                             "holding %s and not switching nets"
                                             % (senses.stale_s, senses.stale_limit, d_prev.state),
                                      "imu_why": senses.imu.why if senses.imu else ""}), flush=True)
                tilt_unknown = True
                n_unknown_ticks += 1
                d = d_prev
            else:
                if tilt_unknown:
                    print(json.dumps({"t": round(t, 2), "what": "tilt measured again",
                                      "tilt_deg": round(tilt, 1)}), flush=True)
                tilt_unknown = False
                n_unknown_ticks = 0        # CONSECUTIVE blind time, not a lifetime total: a tilt
                                           # that comes back resets the budget, or a run with many
                                           # brief gaps would end for a blindness it never had
                d = brain.decide(t, tilt, z if args.imu == "shadow" else None)
            d_prev = d
            twist = d.twist
            if slow < 1.0 and d.state == HB.WANDER:
                twist = (twist[0] * slow, twist[1] * slow, twist[2] * slow)
            pol = slots[d.slot]
            la = brain.last_action[d.slot]
            runner.last_action = (np.zeros(len(home), np.float32) if la is None
                                  else np.asarray(la, np.float32))
            runner.head_target[:] = d.head
            obs = runner.obs(twist, None)
            if grav is not None:
                obs[UL.OBS_GYRO:UL.OBS_GYRO + 3] = gyro
                obs[UL.OBS_GRAV:UL.OBS_GRAV + 3] = grav
            # Huey's own joints, over the shadow duck's. Until 2026-10-05 this loop overwrote gyro
            # and gravity only, so every one of the 28 joint numbers the net read came from a
            # simulated duck that obeys perfectly -- and the policy answered with a 28.5 deg knee
            # bend at 1.5 deg sd across 82 unbroken seconds. See UL.obs_from_body.
            if not args.obs_shadow:
                obs_src = UL.obs_from_body(obs, q_meas, qd_meas, runner.home, nj,
                                           commanded=prev_ctrl[:nj])
            else:
                obs_src = {"real": [], "cmd": [], "shadow": list(range(nj))}
            tb = time.perf_counter()
            a = pol(obs)
            tc = time.perf_counter()
            brain.last_action[d.slot] = [float(v) for v in a]
            raw = home + a * pol.action_scale
            if args.hold_still:
                # Command ONE fixed pose and nothing else, inside this same 50 Hz loop, on this
                # same transport, with the policy still evaluated so the tick costs what it always
                # costs. A hold and a policy run then differ in exactly one thing: what is asked
                # for. Any buzz left in the gyro here is the servos' own, not ours.
                #
                # The pose is Huey's MEASURED pose at the first tick, so nothing moves at the
                # start. A joint whose position did not read falls back to home, and the count of
                # those is reported -- a hold built on an unread joint is not a hold.
                # Lock onto the pose only once the joints have actually READ. At tick 1 every
                # q_meas is still NaN, so an unconditional lock holds HOME and the first second is
                # a move to home -- motion, in the one test whose whole point is that nothing
                # moves. Measured 2026-10-05: hold_joints_from_home was 14 of 14.
                if hold_pose is None:
                    n_nan = int(np.count_nonzero(np.isnan(q_meas[:nj])))
                    if n_nan <= HOLD_MAX_UNREAD or tick >= HOLD_LOCK_DEADLINE:
                        hold_pose = np.asarray(raw, float).copy()
                        hold_pose[:nj] = np.where(np.isnan(q_meas[:nj]), home[:nj], q_meas[:nj])
                        hold_from_home = n_nan
                        hold_locked_tick = tick
                if hold_pose is None:
                    raw = np.asarray(home, float).copy()   # still waiting for a read
                else:
                    raw = hold_pose
            ctrl = np.asarray(brain.commit(t, [float(v) for v in raw]), float)
            hw = np.clip(ctrl[:nj], lo, hi)
            # --slew-deg-s makes this a real speed limit: the step allowed is the rate times the
            # time that actually passed. Without it the old fixed-step path runs, unchanged, so
            # the two can be compared on one robot in one session.
            cap_now = (math.radians(args.slew_deg_s) * dt_real) if args.slew_deg_s else cap_rad
            hw = np.clip(hw, prev_ctrl[:nj] - cap_now, prev_ctrl[:nj] + cap_now)
            prev_ctrl[:nj] = hw
            goals = lm.to_counts(hw)
            try:
                tel, bus_ms = bus.tick(goals, speed=(args.speed if args.speed is not None else UL.RUN_SPEED)
                                       if tick == 0 else None)
            except RuntimeError as e:
                # Same fix as unoq_leg_real.run_loop (3ca34814), because this loop is a second copy
                # of that tick call and the first fix did not reach it. Measured 03:35:48: a live
                # 180 s run died at t=7 s on "daemon refused the batch: no reply: HTTPError 504",
                # the traceback went all the way out, the teardown never ran and Huey dropped.
                #
                # Losing the daemon is not a safety stop and must not be a crash. It becomes a stop
                # with kind=contact, and should_hold() keeps the pose for it while still letting go
                # for heat, voltage, missed replies and STOP.
                stop["why"] = "lost contact with the daemon: %s" % e
                stop["kind"] = "contact"
                break
            td = time.perf_counter()
            # Read Huey's joints back off the SAME reply that carried the goals. A joint that did
            # not answer stays NaN and obs_from_body falls back for it by name, rather than
            # silently keeping the shadow's number.
            q_prev, t_prev = q_meas, t_meas
            q_meas, _reg_qd = lm.to_rad(tel)
            t_meas = time.perf_counter()
            # The servo's own speed register is 99x to 142x too small and reads a flat zero on 120,
            # so velocity comes from differentiating the positions we just read. UL.derive_qd carries
            # the measurement that established that.
            qd_meas = (_reg_qd if args.obs_qd == "register"
                       else UL.derive_qd(q_meas, q_prev,
                                         None if t_prev is None else t_meas - t_prev))
            runner.data.ctrl[:nj] = hw
            # THE SHADOW IS ONLY STEPPED WHEN SOMETHING READS IT. With the IMU as the source and the
            # joints read off the bus, the MuJoCo duck's tilt is discarded, its trunk height is
            # already returned as None, and the obs joint block comes from the robot -- so stepping
            # it costs 5.7 ms a tick (p50 over 1000 ticks, 2026-10-05) and nothing reads the result.
            # At a 20 ms budget that is a quarter of the tick spent simulating a duck nobody asks.
            #
            # It is NOT dead code: --obs-shadow reads its joints, a shadow-sourced run reads its
            # tilt, and a dry run has no other robot at all. So the condition is "does anything read
            # it", not "is this a real run".
            if args.obs_shadow or senses.imu is None:
                senses.step()
            te = time.perf_counter()

            ok_t = [x for x in tel.values() if x]
            volt_min = min([x["volt"] for x in ok_t if x.get("volt") is not None], default=None)
            volt_max = max([x["volt"] for x in ok_t if x.get("volt") is not None], default=None)
            temp_max = max([x["temp"] for x in ok_t if x.get("temp") is not None], default=None)
            fresh = any(x.get("fresh_tel") for x in ok_t)
            quiet_why, quiet_kind = silence.update(tel, temp_max=temp_max)

            # LOW VOLTAGE SLOWS, IT DOES NOT STOP (Leif 2026-10-05)
            #
            # --no-sag-slow removes the SLOWING for one bounded test and nothing else. Leif's rule
            # is that low voltage must slow him and never stop him; this does not make low voltage
            # stop him, it stops low voltage from slowing him, which is a different switch. It
            # exists because every roulade attempt tonight sagged the rail to 4.5-5.0 V and was
            # therefore scaled to 35 % exactly while it was trying to lift -- so whether roulade
            # can lift this robot has never been tested at full rate, at any cap. The 55 C and
            # 8.4 V stops are untouched and still fire. .34 approved it for 3 attempts of 8 s.
            if fresh and volt_min is not None and not args.no_sag_slow:
                want = 1.0 if volt_min >= V_SLOW else max(SLOW_FLOOR, (volt_min - 4.8) / (V_SLOW - 4.8))
                if abs(want - slow) > 0.05:
                    print(json.dumps({"t": round(t, 2), "what": "pack at %.1f V: wander scaled to %d%%"
                                      % (volt_min, round(100 * want))}), flush=True)
                slow = want

            n_slow_ticks += slow < 1.0

            # the stops, over-voltage first and unconditionally
            if fresh and volt_max is not None and volt_max > UL.V_MAX:
                stop["why"] = "over-voltage %.1f V > %.1f V on the servo bus" % (volt_max, UL.V_MAX)
            elif temp_max is not None and temp_max >= UL.TEMP_MAX:
                stop["why"] = "servo at %d C" % temp_max
            elif n_unknown_ticks * CTRL_DT >= args.imu_unknown_seconds and tilt_unknown:
                # Holding the last state is right for a moment and wrong forever. A frozen IMU
                # answers every read, so senses.miss stays 0 and the guard below cannot see it.
                # Ending on kind=contact keeps the pose, which is the low-harm answer either way:
                # if he is standing, dropping him makes him fall; if he is lying down, holding
                # costs nothing. What we must not do is keep driving nets off a number nobody
                # measured.
                stop["why"] = ("the tilt has been unknown for %.1f s (the IMU sample has not "
                               "changed): holding the last pose rather than driving blind"
                               % (n_unknown_ticks * CTRL_DT))
                stop["kind"] = "contact"
            elif senses.imu is not None and senses.miss >= UL.IMU_MISS_MAX:
                stop["why"] = ("the IMU failed %d reads in a row (%s): the nets decide which way up he is"
                               % (senses.miss, senses.imu.why))
            elif quiet_why is not None:
                # One servo quiet while the others answer lets go; the whole bus quiet holds the
                # pose. UL.Silence decides which, and says so in the kind. See its docstring for
                # the measurement that replaced the old per-tick counter.
                stop["why"] = quiet_why
                if quiet_kind == "contact":
                    stop["kind"] = "contact"
            elif bus.jump:
                # LegBus.judge holds a jump as a QUESTION and only latches bus.jump once the
                # confirmed-corruption budget is spent (unoq_leg_real, 55e0883f). A limb thrown by a
                # get-up net reads faster than a servo can drive and is not a ghost; a bus corrupting
                # this many reads is a real fault.
                stop["why"] = ("%d corrupt reads inside %.0f s, over the budget of %d (%d in the "
                               "whole run); the last was id %d %d -> %d"
                               % ((len(bus.ghost_ticks), bus.ghost_window_s, bus.ghost_max,
                                   bus.ghosts) + bus.jump))
            elif os.path.exists(stopfile):
                stop["why"] = "STOP file"

            row = {"t": round(t, 3), "state": d.state, "net": HB.SLOT_FILES[d.slot],
                   "blend_w": round(d.blend_w, 3), "whim": d.whim,
                   "tilt_deg": None if tilt is None else round(tilt, 1),
                   "twist": [round(float(v), 3) for v in twist], "slow": round(slow, 2),
                   "volt_min": volt_min, "volt_max": volt_max, "temp_max": temp_max,
                   "bus_ms": round(bus_ms, 2), "loop_ms": None,
                   # our own work, with the bus taken out: the bus costs what the bus costs
                   # (31 ms a tick measured over the real URT-2 on 2026-10-03) and no amount of
                   # tuning here changes it, so the budget this loop is judged on is this number.
                   "obs_ms": round((tb - ta) * 1e3, 2), "infer_ms": round((tc - tb) * 1e3, 2),
                   "sim_ms": round((te - td) * 1e3, 2),
                   "brain_ms": round(((tb - ta) + (tc - tb) + (te - td)) * 1e3, 2),
                   "hw_target": [round(float(v), 5) for v in hw],
                   # The gravity vector the policy actually read, in the BODY frame. It decides
                   # which way up velstand thinks it is and therefore which way it rolls, and until
                   # now nothing recorded it: the log carried tilt_deg, which is an angle and throws
                   # away the side. The IMU's mount yaw has never been verified, so if this vector
                   # is mirrored the net is rolling away from the floor instead of into it.
                   "grav": None if grav is None else [round(float(v), 4) for v in grav],
                   "gyro": None if gyro is None else [round(float(v), 4) for v in gyro],
                   # The net's RAW output, before home and action_scale, and the joint velocity it
                   # was fed. In sim velstand drives this to the rails and gets up in 0.58 s; on the
                   # robot the same net has never asked for more than a quarter of its envelope, and
                   # neither number was recorded, so there was no way to see which input differs.
                   # Load per servo WHILE TORQUE IS ON. Read between runs it is always 0, because a
                   # servo with torque off carries nothing, so the only moment this answers "which
                   # side is he lying on" is mid-run: the limb underneath holds the body up and the
                   # limb on top does not.
                   "load": {str(k): (v or {}).get("load") for k, v in tel.items() if v},
                   # PER-SERVO volts. This column was added on 2026-10-05 to chase a WIRING drop:
                   # at t=1.12 s of loadprobe01 one servo read 4.6 V while another read 6.2 V in
                   # the same tick, which looks exactly like volts lost in a lead.
                   # THAT READING WAS WRONG, and the column is what disproved it. The servos on
                   # this bus are read ONE AT A TIME, so a tick's min and max come from different
                   # INSTANTS, and a rail swinging on a millisecond timescale manufactures the
                   # spread by itself. Measured over cap850, 896 ticks: the most frequent low servo
                   # held that place 26% of the time, servo 121 was the lowest in 151 ticks and the
                   # HIGHEST in 163, and servo 21 alone spans 4.8-6.9 V. One servo cannot be both
                   # starved and fat. There is one rail and it swings about 1.3 V inside a tick.
                   # Read this column with `sim/rail_report.py`, which refuses to name a spatial
                   # cause without a servo that owns the bottom in over 80% of ticks.
                   "volt": {str(k): (v or {}).get("volt") for k, v in tel.items() if v},
                   "act": [round(float(v), 4) for v in a],
                   "qd_meas": [None if np.isnan(v) else round(float(v), 4) for v in qd_meas[:nj]],
                   # which joints the policy actually SAW this tick, by source. A run whose
                   # obs_real is empty is a run the robot was not in.
                   "obs_real": obs_src["real"], "obs_cmd": obs_src["cmd"],
                   "obs_shadow": obs_src["shadow"],
                   "goal_counts": dict(goals),
                   "pos_counts": {i: (x["pos"] if x else None) for i, x in tel.items()}}
            if len(brain.transitions) > last_written:
                with open(tr_path, "w") as f:
                    f.write(brain.transitions_jsonl())
                for x in brain.transitions[last_written:]:
                    # The rail goes beside the transition because the rail is the most likely reason
                    # a transition did not happen. Measured 2026-10-05: a 30 s run at cap 700 held
                    # 6.4-6.8 V, the same run at cap 1000 sagged to 4.3 V (p05 4.3 across 411 of 422
                    # ticks). That is past where these servos' torque falls away, so asking for more
                    # cap can buy LESS force. Reading "RISING -> FALLEN at 4.3 V" and "RISING ->
                    # BALANCE at 6.6 V" off the same log is how that gets settled instead of argued.
                    print(json.dumps({"TRANSITION": "%s -> %s" % (x.frm, x.to), "t": x.t,
                                      "net": x.slot_to, "why": x.why, "cap": args.cap,
                                      "tilt_deg": x.tilt_deg if x.tilt_deg == x.tilt_deg else None,
                                      "volt_min": volt_min, "volt_max": volt_max,
                                      "temp_max": temp_max, "slow": row["slow"]}), flush=True)
                last_written = len(brain.transitions)
            if tick % 2 == 0:
                live_write(live_path, {"state": d.state, "net": HB.SLOT_FILES[d.slot], "t": row["t"],
                                       "tilt_deg": row["tilt_deg"], "twist": row["twist"],
                                       "slow": row["slow"], "whim": d.whim, "volt_min": volt_min,
                                       "temp_max": temp_max, "time_s": time.time(),
                                       "transitions": len(brain.transitions), "stop_why": stop["why"]})
            tick += 1
            UL._sleep_to(tstart + tick * CTRL_DT)
            row["loop_ms"] = round((time.perf_counter() - ta) * 1e3, 2)
            ticks.write(json.dumps(row) + "\n")
            # tick 1 as well as every 250: at 50 Hz, % 250 alone is one line every 5 s, so on an
            # 8 s run the first sign of life arrives 5 s in. Somebody standing next to Huey with a
            # multimeter needs to know the instant the lift STARTS, not once it is nearly over.
            if tick == 1 or tick % 250 == 0:
                ticks.flush()
                # A PROGRESS LINE MUST NEVER BE ABLE TO DROP THE ROBOT. Measured 2026-10-05: tilt
                # came back None when the IMU timed out at t=19.82 of a 20 s run, this %5.1f raised
                # TypeError, the exception escaped run() past the ending block that holds the pose,
                # and Huey went limp on the floor 0.18 s from a clean finish. Every other value on
                # this line was already guarded; tilt was not. An unknown tilt is a thing to PRINT,
                # not a thing to crash on.
                print("t=%5.1f s  %-7s %-22s tilt %s  %s  %s" %
                      (t, d.state, HB.SLOT_FILES[d.slot],
                       "%5.1f deg" % tilt if tilt is not None else "  unknown",
                       "%.1f V" % volt_min if volt_min is not None else "no volts yet",
                       "slow %d%%" % round(100 * slow) if slow < 1.0 else ""), flush=True)
    except Exception as e:                        # noqa: BLE001
        # A BUG IN THIS FILE IS NOT A REASON TO DROP HUEY. Before 2026-10-05 any exception raised in
        # the loop escaped run() past the ending block below, so the pose was never held and the
        # torque was never even turned off deliberately -- the process just died and the daemon's
        # 1 s watchdog let him fall. The one that proved it was a `%5.1f` on a tilt of None in a
        # PROGRESS LINE, 0.18 s from a clean 20 s finish.
        #
        # A code fault says nothing about the robot's condition: no heat, no brownout, no silence.
        # So it ends like a clean end -- it holds the pose -- and the traceback goes in the report
        # where it can be read, instead of into a terminal nobody is watching.
        import traceback
        stop.update(why="the run hit a bug in huey_alive_board: %r" % (e,), kind="code")
        stop["traceback"] = traceback.format_exc()
        print(json.dumps({"what": "the loop raised, holding the pose anyway", "why": repr(e),
                          "where": traceback.format_exc().strip().splitlines()[-3:]}), flush=True)
    finally:
        ticks.close()
        with open(tr_path, "w") as f:
            f.write(brain.transitions_jsonl())

    # ---- the ending. A clean end holds the pose, and so does losing the bus; every stop that says
    # the ROBOT is in trouble -- heat, voltage, missed replies, STOP -- still lets go. The rule is
    # UL.should_hold, shared with unoq_leg_real so the two loops cannot drift apart on it. ---------
    held, evs = False, []
    if UL.should_hold("hold", stop):
        for attempt in range(3):
            held, evs = UL.hold_last_pose(bus, lm.ids, args.hold_cap)
            for e in evs:
                e["attempt"] = attempt + 1
                print(json.dumps(e), flush=True)
            if held or stop.get("kind") != "contact":
                break
            time.sleep(5)        # a wedged bus comes back; these stalls run 10 to 40 s
    if not held:
        # Same reason as hold_last_pose: this is the last thing the process does and it talks to a
        # bus that stalls. An exception here loses the report as well as the robot.
        try:
            off = bus.torque_off_verified()
            why_off = "VERIFIED" if off else "NOT VERIFIED"
        except RuntimeError as e:
            why_off = "NOT VERIFIED (the bus did not answer: %s)" % e
        print(json.dumps({"what": "torque off %s" % why_off,
                          "why": stop["why"] or "hold not verified"}), flush=True)

    rep = {"DRY": DRY_BANNER if args.dry_run else None,
           "name": name, "bus": bus_note, "imu": args.imu, "dry_run": bool(args.dry_run),
           "ticks": tick, "seconds": round(tick * CTRL_DT, 2),
           "slew_deg_s": args.slew_deg_s,
           "slew_path": "real-time" if args.slew_deg_s else "fixed-step-per-iteration",
           "hold_still": bool(args.hold_still),
           "hold_joints_from_home": hold_from_home if args.hold_still else None,
           "hold_locked_tick": hold_locked_tick if args.hold_still else None,
           "wall_seconds": round(time.perf_counter() - tstart, 1),
           "ended": stop["why"] or ("held the last pose" if held else "stages done"),
           "went_limp": not held, "ticks_the_pack_was_slowing_him": int(n_slow_ticks),
           # Every confirmed corrupt read with the rail AT that moment, so "power corrupts the
           # serial line" becomes answerable instead of arguable. Capped: the budget stops the run
           # long before this grows, and a report nobody can open answers nothing either.
           "ghosts": bus.ghost_log[:200],
           # What the net asked for and the joint was not allowed to reach. An empty dict means the
           # limits never bit; a joint in here means the policy is being overruled by an angle limit
           # and the run is not a test of the policy on that joint.
           "clipped": lm.clip_report(),
           "tilt": tilt_summary(tilts),
           "body_rotation": body_rotation_summary(gravs),
           "goal_door": bus.door_report(),
           "imu_source": senses.imu_source_report(),
           "transitions_file": os.path.relpath(tr_path, common.ROOT),
           "ticks_file": os.path.relpath(tick_path, common.ROOT),
           **brain.report()}
    json.dump(rep, open(os.path.join(OUT, name + "_report.json"), "w"), indent=1)
    if args.dry_run:
        print(DRY_BANNER, flush=True)
    print(json.dumps({k: rep[k] for k in (("DRY",) if args.dry_run else ()) + ("name", "ticks", "seconds", "wall_seconds", "ended",
                                          "went_limp", "transitions", "state_seconds", "end_state", "clipped", "tilt", "body_rotation", "goal_door", "imu_source")},
                     indent=1), flush=True)
    return rep


def selftest(args):
    """A dry run is the test: the loop must survive the clock, make every state change it should,
    and finish holding the pose rather than limp. Nothing reaches the bus."""
    args.dry_run, args.seconds, args.imu = True, args.seconds or 30.0, "shadow"
    args.name = "selftest"
    rep = run(args)
    fails = []
    want = int(round(args.seconds / CTRL_DT))
    if abs(rep["ticks"] - want) > 2:
        fails.append("ran %d ticks, wanted %d" % (rep["ticks"], want))
    if rep["went_limp"]:
        fails.append("ended limp: %s" % rep["ended"])
    if rep["ended"] != "held the last pose":
        fails.append("a clean end must hold the pose, not %r" % rep["ended"])
    states = {k for k, v in rep["state_seconds"].items() if v > 0}
    if not {HB.BALANCE, HB.WANDER} <= states:
        fails.append("never reached balance and wander: %s" % sorted(states))
    rows = [json.loads(l) for l in open(os.path.join(OUT, "selftest_ticks.jsonl"))]
    # The budget is OUR work per tick -- obs, inference, the shadow duck -- not the bus. The bus
    # costs 31 ms a tick over the real URT-2 (measured 2026-10-03) and nothing in this file can
    # change that; counting it here would be a test of the wire, not of the loop.
    p99 = sorted(r["brain_ms"] for r in rows)[int(0.99 * len(rows))]
    bus99 = sorted(r["bus_ms"] for r in rows)[int(0.99 * len(rows))]
    if p99 > 1000 * CTRL_DT:
        fails.append("the loop's own work is p99 %.1f ms, over the %.0f ms tick" % (p99, 1000 * CTRL_DT))
    span = [max(r["hw_target"][i] for r in rows) - min(r["hw_target"][i] for r in rows)
            for i in range(len(rows[0]["hw_target"]))]
    if min(span) <= 0.02:
        fails.append("a joint never moved: %s" % [round(float(np.degrees(s)), 1) for s in span])
    # A joint sitting BELOW count zero must get its start goal back in the servo's own encoding.
    # Measured 2026-10-05: servo 112 reported 0x80B8, which is -184 in sign-magnitude, and this
    # file wrote the start goal with `pos & 0xFFFF` -- two's complement, 0xFF48, which the servo
    # reads back as -32584. The comment beside that mask said it wrote back the exact raw word.
    if UL.smag16(-184) != 0x80B8:
        fails.append("a start goal for a joint at count -184 goes out as 0x%04X, not the 0x80B8 "
                     "the servo itself reported" % UL.smag16(-184))

    # --- the four faults, broken on purpose. These are the rules, not opinions about them. ---
    # FIXED, having been written down here first: fake_fault_at used to be counted from the
    # TRANSPORT's construction rather than the first tick, and loading four ONNX nets and easing to
    # the home pose costs about 7 s -- so a fault nominally set at 6 s was already live on tick 0,
    # for all four kinds. Every fault still fired and was still caught, so nothing passed that
    # should not have, but the "it took N s to notice" arm was measuring from a start that had
    # already gone by, which is a timing assertion that cannot fail. FakeTransport.arm() now starts
    # the clock at the first tick and both run loops call it, so these numbers mean what they say.
    import copy as _copy
    for kind, want_limp, what in (("volt", False, "a pack sagging to 5.5 V must SLOW him, never stop him"),
                                  ("hot", True, "a servo at 60 C must drop the torque"),
                                  ("miss", True, "a servo that stops answering must drop the torque"),
                                  ("busquiet", False, "the whole bus going quiet must HOLD the pose, "
                                                      "because that is the bus and not a servo")):
        b = _copy.copy(args)
        b.fake_fault, b.fake_fault_at, b.seconds, b.name = kind, 6.0, 12.0, "selftest_" + kind
        r = run(b)
        if r["went_limp"] != want_limp:
            fails.append("%s: ended %r, went_limp=%s" % (what, r["ended"], r["went_limp"]))
        if kind == "volt":
            if r["ticks_the_pack_was_slowing_him"] < 50:
                fails.append("%s: only %d ticks were slowed" % (what, r["ticks_the_pack_was_slowing_him"]))
            if abs(r["ticks"] - int(round(b.seconds / CTRL_DT))) > 2:
                fails.append("%s: he stopped early, at %d ticks" % (what, r["ticks"]))
        elif kind == "busquiet":
            # It must NOT notice: the whole point is that it rides the stall out. The quiet budget
            # is UL.QUIET_SECONDS, far longer than this run, so it should reach the end still
            # holding, with the tilt and the nets still being driven off the shadow.
            if abs(r["ticks"] - int(round(b.seconds / CTRL_DT))) > 2:
                fails.append("%s: it stopped at %d ticks instead of riding out the stall"
                             % (what, r["ticks"]))
            if r["ended"] != "held the last pose":
                fails.append("%s: ended %r" % (what, r["ended"]))
            qrows = [json.loads(l) for l in open(os.path.join(OUT, "selftest_busquiet_ticks.jsonl"))]
            blind = [r2 for r2 in qrows if r2["volt_min"] is None]
            if len(blind) < int(0.8 * BUSQUIET_S / CTRL_DT):
                fails.append("%s: only %d ticks were actually blind, so the stall never happened"
                             % (what, len(blind)))
        elif r["seconds"] > b.fake_fault_at + (UL.DARK_SECONDS + 0.5 if kind == "miss" else 1.0):
            # miss is allowed DARK_SECONDS to notice, because that IS the rule now: a servo is
            # dark when it has been unreadable long enough for its temperature to be unknown, and
            # that is a second, not the 60 ms the old per-tick counter used.
            fails.append("%s: it took %.1f s to notice (fault started at %.1f s)"
                         % (what, r["seconds"], b.fake_fault_at))
        print("  fault %-5s -> %s" % (kind, r["ended"]))

    for f in fails:
        print("FAIL", f)
    print("huey_alive_board dry-run selftest: %d checks, %d FAIL  (our work p99 %.2f ms of the %.0f ms "
          "tick; the fake bus took p99 %.2f ms on top)" % (12, len(fails), p99, 1000 * CTRL_DT, bus99))
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", default=True,
                    help="fake servos in this process; nothing reaches the bus. THE DEFAULT.")
    ap.add_argument("--send", dest="dry_run", action="store_false",
                    help="drive the real servos. Needs --i-have-the-bus as well.")
    ap.add_argument("--i-have-the-bus", action="store_true",
                    help="say that no other operator is driving the servo bus right now")
    ap.add_argument("--seconds", type=float, default=0.0, help="0 = forever, which is the point")
    ap.add_argument("--obs-qd", default="derived", choices=("derived", "register"),
                    help="where the policy's joint VELOCITY comes from. derived differentiates the "
                         "positions we just read; register reads the servo's own speed word, which "
                         "measured 99x to 142x too small on 2026-10-05 and a flat zero on servo 120 "
                         "while the legs swung at 6.2 rad/s. register exists to measure what the "
                         "old behaviour did, not to drive the robot.")
    ap.add_argument("--obs-shadow", action="store_true",
                    help="feed the policy the MuJoCo shadow's joint angles instead of Huey's own. "
                         "This was the only behaviour until 2026-10-05 and it is why velstand "
                         "commanded a 28.5 deg knee bend across 82 unbroken seconds: the shadow "
                         "obeys every command perfectly, so the observation never told the net "
                         "that nothing had moved. Real joints are the default now; this flag is "
                         "for reproducing that result, not for driving the robot.")
    ap.add_argument("--imu", default="shadow", choices=("shadow", "daemon"),
                    help="shadow = the MuJoCo duck beside him (the only option when dry); "
                         "daemon = the MPU-6050 on the body plate")
    ap.add_argument("--joints", default="all", choices=("left", "legs", "all"))
    ap.add_argument("--robot", default="ours_allcollisions")
    ap.add_argument("--shadow-start", default="side_right",
                    help="where the shadow duck starts: a getup_probe pose (side_right, side_left, face_down, face_up, back_flat) or 'stand'. Only the shadow; it never moves the real robot.")
    ap.add_argument("--slew-deg-s", type=float, default=None,
                    help="limit the commanded target to N deg/s of REAL elapsed time. The default "
                         "(off) keeps the old path: a fixed %.2f deg step per loop ITERATION, from "
                         "HD1910_RPM at no load and 6.0 V, which is a different speed at every "
                         "loop rate. Measured loaded: fastest joint p99 131 deg/s, median joint "
                         "p99 98 deg/s, max seen 148 deg/s." % _fixed_step_deg())
    ap.add_argument("--hold-still", action="store_true",
                    help="command ONE fixed pose (Huey's measured pose at tick 1) for the whole "
                         "run instead of the policy's output, with everything else identical. "
                         "Separates 'the servos buzz on their own' from 'the buzz is in what we "
                         "ask for'. The policy still runs, so the tick costs the same.")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--cap", type=int, default=400, help="torque limit the raw door enforces, of 1000")
    ap.add_argument("--hold-cap", type=int, default=400, help="torque limit for the pose held at the end")
    ap.add_argument("--goal-door", action="store_true",
                    help="send goals to servo-bus-control's latest-wins POST /api/goals instead of a "
                         "sync write on /api/batch. The read path is unchanged. Measured 4.17 ms a post "
                         "against 29.9 ms for the raw write, and it never queues.")
    ap.add_argument("--read-from-door", action="store_true",
                    help="step 2: take positions from the goal door's reply (the daemon's own sweep, "
                         "with age_ms) and issue no read of our own. Needs --goal-door.")
    ap.add_argument("--dark-seconds", type=float, default=UL.DARK_SECONDS,
                    help="one servo quiet this long WHILE OTHERS ANSWER drops the torque and names it")
    ap.add_argument("--quiet-seconds", type=float, default=UL.QUIET_SECONDS,
                    help="every servo quiet at once this long ends the run holding the pose; cut to "
                         "UL.WARM_QUIET_SECONDS when the last temperature read was at or above 45 C")
    ap.add_argument("--disable-net", action="append", default=[],
                    choices=("getup_a", "getup_b", "balance", "walk"),
                    help="a slot the brain may never switch TO. Repeatable. Measured 2026-10-05: "
                         "getup_b (roulade) holds the rail at 4.5-5.0 V for about eleven seconds, "
                         "and 75%% of the night's confirmed corrupt reads landed under 5.0 V "
                         "against a 35%% baseline, so it is bad for the BUS rather than bad at its "
                         "job. A disabled slot is refused by name, never quietly unloaded")
    ap.add_argument("--only-net", default=None,
                    choices=("getup_a", "getup_b", "balance", "walk"),
                    help="run ONE net and never switch away from it (get-up timeout set to 999 s)")
    ap.add_argument("--no-sag-slow", action="store_true",
                    help="do not scale the policy down when the pack sags. The heat and "
                         "over-voltage stops are untouched. For bounded tests only.")
    ap.add_argument("--imu-unknown-seconds", type=float, default=10.0,
                    help="how long the tilt may stay unknown before the run ends holding the pose")
    ap.add_argument("--imu-stale-seconds", type=float, default=0.5,
                    help="an IMU sample that has not CHANGED in this long makes the tilt unknown, and "
                         "an unknown tilt holds the state instead of deciding from a stale number")
    ap.add_argument("--speed", type=int, default=None)
    ap.add_argument("--fake-rtt-ms", type=float, default=7.0)
    ap.add_argument("--fake-fault", default=None, choices=("volt", "hot", "miss", "busquiet"),
                    help="break the fake bus on purpose: volt = the pack sags to 5.5 V (he must SLOW, "
                         "not stop), hot = a servo reads 60 C (he must go limp), miss = a servo stops "
                         "answering (he must go limp)")
    ap.add_argument("--fake-fault-at", type=float, default=6.0, help="seconds before the fault starts")
    ap.add_argument("--name", default=None)
    ap.add_argument("--selftest", action="store_true", help="a 30 s dry run, checked")
    a = ap.parse_args()
    # FIRST line of output, before anything else can scroll it away.
    if a.dry_run and not a.selftest:
        print(DRY_BANNER, flush=True)
    if a.selftest:
        raise SystemExit(selftest(a))
    # --hold-still asks "do the servos buzz on their own", and only the MPU-6050 on the body plate
    # can answer it. With --imu shadow the gyro is the simulated duck's and every row is null, so
    # the run completes, writes 400 ticks and looks like a success while measuring nothing.
    # Measured 2026-10-05: two 400-tick holds, 400 None gyros each, before this refusal existed.
    # The NOTE below was already printed and was not enough -- a warning is not a control.
    if a.hold_still and a.imu != "daemon" and not a.dry_run:
        ap.error("--hold-still needs --imu daemon: with --imu %s the gyro comes from the shadow "
                 "duck, so nothing measures whether the real robot buzzed." % a.imu)
    if not a.dry_run and a.imu == "shadow":
        print("NOTE: --send with --imu shadow drives real servos off a SIMULATED duck's idea of which "
              "way up he is. Fine on a stand, wrong on the floor.", flush=True)
    run(a)


if __name__ == "__main__":
    main()
