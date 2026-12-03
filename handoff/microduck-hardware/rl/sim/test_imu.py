#!/usr/bin/env python3
"""Tests for the MPU-6050 reader: the maths, the refusals, and the runtime wiring.

    python3 sim/test_imu.py            the tests
    python3 sim/test_imu.py --bite     break each guard on purpose and watch its test go red

The fake stands in for the whole chain below this module, which is the daemon's /api/imu, the MCU's
imu_read RPC and the I2C bus itself. It speaks raw LSB with the scales attached, exactly as the daemon
does, so a test here is a test of the arithmetic a real sample goes through.

Why these particular cases: a level robot and a dead sensor must never produce the same answer, because
the policy that reads this decides which way up Huey is. Every refusal below exists to keep those two
apart. Signed: foreman/microduck-assembly.34.5.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import imu as I  # noqa: E402

G, DPS = 8192.0, 65.5     # LSB per g and LSB per deg/s, the scales the sketch is configured to
# The one command that stands Huey up and balances him. It lives in the daemon's repo, next to the tools it
# chains, and it is tested from here because the gate it has to carry is this module's measurement.
BALANCE = os.path.expanduser("~/dev/servo-bus-control/tools/huey_balance.sh")


def _run_cmd(fn, args, src):
    """Run one imu.py command against a fake chip instead of the daemon, and give back its exit code."""
    real = I.DaemonImu
    I.DaemonImu = lambda *a, **k: src
    try:
        return fn(args)
    finally:
        I.DaemonImu = real


def sample(ax=0.0, ay=0.0, az=1.0, gx=0.0, gy=0.0, gz=0.0, ok=True, **kw):
    """A daemon reply built from physical units: g and deg/s."""
    d = {"ok": ok, "accel_lsb": [ax * G, ay * G, az * G], "temp_lsb": 0,
         "gyro_lsb": [gx * DPS, gy * DPS, gz * DPS],
         "gyro_lsb_per_dps": DPS, "accel_lsb_per_g": G, "addr": 0x68, "reads": 1}
    d.update(kw)
    return d


class FakeI2C:
    """The chain below imu.py: hands back whatever sample it was given, or a failure."""

    def __init__(self, *samples):
        self.samples = list(samples) or [sample()]
        self.n = 0

    def raw(self):
        s = self.samples[min(self.n, len(self.samples) - 1)]
        self.n += 1
        return s

    def scan(self):
        return {"ok": True, "addrs": [0x68]}


class Maths(unittest.TestCase):
    def test_flat_on_a_bench_reads_level(self):
        """An accelerometer at rest measures specific force, which points UP. Down is its negative."""
        w, g = I.convert(sample(az=1.0))
        np.testing.assert_allclose(g, [0, 0, -1], atol=1e-6)
        np.testing.assert_allclose(w, [0, 0, 0], atol=1e-6)

    def test_upside_down_reads_upside_down(self):
        _, g = I.convert(sample(az=-1.0))
        np.testing.assert_allclose(g, [0, 0, 1], atol=1e-6)

    def test_gravity_comes_back_as_a_unit_vector(self):
        # a sensor reading 2 g during a shake still only has one down direction
        _, g = I.convert(sample(ax=1.2, az=1.6))
        self.assertAlmostEqual(float(np.linalg.norm(g)), 1.0, places=5)

    def test_degrees_per_second_become_radians_per_second(self):
        w, _ = I.convert(sample(gz=90.0))
        self.assertAlmostEqual(float(w[2]), math.pi / 2, places=4)

    def test_tilting_nose_up_shows_as_negative_pitch(self):
        """Body frame X forward, Y LEFT, Z up (measured off microduck_ours.xml: the neck sits at x +0.026,
        the left leg chain at y +0.0175, the right at y -0.0175, and the policy's gyro site carries
        quat 1 0 0 0). Nose UP tips the body X axis toward the sky, so the specific force the chip feels
        gains a POSITIVE X component, and the formula returns a negative pitch. This case was named
        nose-down until 2026-10-04 23:5x and the numbers in it never changed."""
        a = [math.sin(math.radians(30)), 0.0, math.cos(math.radians(30))]
        _, g = I.convert(sample(ax=a[0], az=a[2]))
        roll, pitch = I.roll_pitch_deg(g)
        self.assertAlmostEqual(pitch, -30.0, places=1)
        self.assertAlmostEqual(roll, 0.0, places=1)

    def test_tilting_nose_down_is_positive_pitch(self):
        """The other half, and the one a person acts on: HOW-TO-START-HUEY step 4 has Leif tilt Huey and
        believe these two numbers."""
        _, g = I.convert(sample(ax=-math.sin(math.radians(30)), az=math.cos(math.radians(30))))
        roll, pitch = I.roll_pitch_deg(g)
        self.assertAlmostEqual(pitch, +30.0, places=1)
        self.assertAlmostEqual(roll, 0.0, places=1)
        self.assertAlmostEqual(I.tilt_deg(g), 30.0, places=1)

    def test_the_docstring_says_which_way_positive_pitch_points(self):
        """A sign stated wrong in prose is a sign a person will act on. The frame is Y LEFT, not the
        aerospace Y right, and in it the same formula reads nose DOWN as positive."""
        d = I.roll_pitch_deg.__doc__
        self.assertIn("NOSE DOWN", d)
        self.assertIn("RIGHT SIDE DOWN", d)
        self.assertNotIn("positive pitch is nose up", d)

    def test_rolling_right_shows_as_roll(self):
        """Right side down is positive roll, and the accelerometer reading for a 20 degree right roll is
        (0, sin 20, cos 20) in body axes."""
        a = [0.0, math.sin(math.radians(20)), math.cos(math.radians(20))]
        _, g = I.convert(sample(ay=a[1], az=a[2]))
        roll, pitch = I.roll_pitch_deg(g)
        self.assertAlmostEqual(roll, 20.0, places=1)
        self.assertAlmostEqual(pitch, 0.0, places=1)

    def test_the_mounting_rotation_is_applied_to_both(self):
        """The chip screwed on 90 degrees out must not make Huey think he is lying down."""
        R = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])   # chip rotated 90 deg about Z
        w, g = I.convert(sample(ax=1.0, az=0.0, gx=10.0), R=R)
        np.testing.assert_allclose(g, [0, -1, 0], atol=1e-6)
        np.testing.assert_allclose(w, [0, 10 * math.pi / 180, 0], atol=1e-6)

    def test_the_gyro_bias_is_subtracted(self):
        w, _ = I.convert(sample(gz=1.0), bias=np.array([0, 0, 1.0 * math.pi / 180]))
        self.assertAlmostEqual(float(w[2]), 0.0, places=6)

    def test_the_bias_is_not_subtracted_from_gravity(self):
        # a gyro offset says nothing about which way is down, and taking it off gravity would tilt the world
        _, g = I.convert(sample(az=1.0), bias=np.array([0.5, 0.5, 0.5]))
        np.testing.assert_allclose(g, [0, 0, -1], atol=1e-6)


def nose_down_sample(theta_deg, chip_yaw_deg=0.0, roll_deg=0.0):
    """A daemon reply from a robot tipped nose down, with the chip screwed on `chip_yaw_deg` off the nose.

    Built from the physics, not from the solver: down in BODY coords for a nose-down pitch theta is
    (sin theta, 0, -cos theta) in a frame with X forward, Y left, Z up. The chip's own coords are the body
    turned by the mounting yaw, and an accelerometer at rest reports the NEGATIVE of down.
    """
    th, al, ph = (math.radians(x) for x in (theta_deg, chip_yaw_deg, roll_deg))
    d_body = np.array([math.sin(th) * math.cos(ph), -math.sin(ph) * math.cos(th), -math.cos(th) * math.cos(ph)])
    d_body = d_body / np.linalg.norm(d_body)
    Rz_minus = np.array([[math.cos(al), math.sin(al), 0], [-math.sin(al), math.cos(al), 0], [0, 0, 1.0]])
    d_chip = Rz_minus @ d_body
    a = -d_chip
    return sample(ax=a[0], ay=a[1], az=a[2])


class Yaw(unittest.TestCase):
    """The one mounting degree of freedom `learn` cannot see. A chip a quarter turn out passes `learn`,
    reads level when Huey is level, and hands the policy roll where pitch belongs."""

    def solved_R(self, chip_yaw_deg, theta_deg=30.0):
        _, g = I.convert(nose_down_sample(theta_deg, chip_yaw_deg))
        psi, Rz, tilt = I.solve_yaw(g)
        return psi, Rz, tilt, g

    def test_a_square_mount_needs_no_correction(self):
        psi, _, tilt, _ = self.solved_R(0.0)
        self.assertAlmostEqual(math.degrees(psi), 0.0, places=3)
        self.assertAlmostEqual(tilt, 30.0, places=3)

    def test_a_quarter_turn_is_measured_and_undone(self):
        for yaw in (90.0, -90.0, 180.0, 37.0):
            psi, Rz, _, g = self.solved_R(yaw)
            self.assertAlmostEqual((math.degrees(psi) + 180) % 360 - 180, -yaw, places=2,
                                   msg="mounting yaw %g was not read back" % yaw)
            fixed = Rz @ g
            self.assertGreater(fixed[0], 0.0, "after the fix the nose-down lean is not on +X (yaw %g)" % yaw)
            self.assertAlmostEqual(float(fixed[1]), 0.0, places=5,
                                   msg="after the fix the lean still has a sideways part (yaw %g)" % yaw)

    def test_the_correction_is_a_rotation(self):
        _, Rz, _, _ = self.solved_R(53.0)
        np.testing.assert_allclose(Rz @ Rz.T, np.eye(3), atol=1e-9)
        self.assertAlmostEqual(float(np.linalg.det(Rz)), 1.0, places=9)

    def test_a_level_robot_carries_no_heading(self):
        """The whole reason this command asks for a tilt: at 0 degrees there is nothing to measure, and
        the refusal has to come from the tilt, not from whatever atan2 does with noise."""
        _, g = I.convert(sample(az=1.0))
        _, _, tilt = I.solve_yaw(g)
        self.assertLess(tilt, I.YAW_MIN_TILT_DEG)

    def test_a_small_tilt_is_below_the_bar(self):
        _, _, tilt, _ = self.solved_R(90.0, theta_deg=5.0)
        self.assertLess(tilt, I.YAW_MIN_TILT_DEG)
        _, _, tilt_ok, _ = self.solved_R(90.0, theta_deg=30.0)
        self.assertGreater(tilt_ok, I.YAW_MIN_TILT_DEG)

    def test_the_command_refuses_a_tilt_too_small_to_measure(self):
        """End to end through cmd_yaw with a fake chip: it must exit non-zero and write nothing."""
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "imu_mount.json")
            a = argparse.Namespace(url="http://127.0.0.1:1", mount=path, write=True, still_s=0.1, still_hz=200)
            src = FakeI2C(nose_down_sample(4.0))
            rc = _run_cmd(I.cmd_yaw, a, src)
            self.assertEqual(rc, 1)
            self.assertFalse(os.path.exists(path), "a tilt too small to measure still wrote a mount file")

    def test_the_command_writes_a_measured_heading(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "imu_mount.json")
            a = argparse.Namespace(url="http://127.0.0.1:1", mount=path, write=True, still_s=0.1, still_hz=200)
            rc = _run_cmd(I.cmd_yaw, a, FakeI2C(nose_down_sample(30.0, 90.0)))
            self.assertEqual(rc, 0)
            st = I.mount_state(path)
            self.assertTrue(st["yaw_measured"], st["why"])
            R, _, _ = I.load_mount(path)
            _, g = I.convert(nose_down_sample(30.0, 90.0), R=R)
            self.assertGreater(float(g[0]), 0.0)
            self.assertAlmostEqual(float(g[1]), 0.0, places=4)

    def test_read_only_without_write(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "imu_mount.json")
            a = argparse.Namespace(url="http://127.0.0.1:1", mount=path, write=False, still_s=0.1, still_hz=200)
            self.assertEqual(_run_cmd(I.cmd_yaw, a, FakeI2C(nose_down_sample(30.0, 90.0))), 0)
            self.assertFalse(os.path.exists(path), "a read-only run wrote the mount file")


class Gate(unittest.TestCase):
    """What the balance script asks before it lets the real IMU drive 16 servos."""

    def test_no_file_is_not_measured(self):
        st = I.mount_state("/nonexistent/imu_mount.json")
        self.assertFalse(st["yaw_measured"])
        self.assertIn("identity", st["why"])

    def test_learn_alone_does_not_grant_a_heading(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "imu_mount.json")
            I.save_mount(np.eye(3), np.zeros(3), "learned level", path, yaw_measured=False)
            self.assertFalse(I.mount_state(path)["yaw_measured"])
            _, _, note = I.load_mount(path)
            self.assertIn("HEADING", note)

    def test_calibrate_keeps_a_heading_it_did_not_touch(self):
        """A gyro-bias write must not quietly revoke the yaw measurement, and must not grant one."""
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "imu_mount.json")
            I.save_mount(np.eye(3), np.zeros(3), "yaw measured", path, yaw_measured=True)
            I.save_mount(np.eye(3), np.array([0.01, 0, 0]), "bias only", path)      # no yaw_measured arg
            self.assertTrue(I.mount_state(path)["yaw_measured"])

    def test_a_bias_write_does_not_launder_an_unmeasured_rotation(self):
        """`calibrate` saves the R it loaded. With no prior measurement that R is IDENTITY.

        Before 2026-10-05 the file it wrote looked exactly like a measured mounting: `exists` went
        true and the only complaint left was about the heading. Measured that day: no imu_mount.json
        had ever existed on this robot, so every run fed the policy the chip's own axes as the body
        frame -- and the first thing anyone would have done to fix the gyro bias would have hidden it.
        """
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "imu_mount.json")
            I.save_mount(np.eye(3), np.array([-0.0282, -0.0231, -0.0135]), "gyro bias only", path)
            st = I.mount_state(path)
            self.assertFalse(st["r_measured"], "an identity R nobody measured came back as measured")
            self.assertIn("NO MEASURED MOUNTING ROTATION", st["why"])
            _, bias, note = I.load_mount(path)
            self.assertAlmostEqual(float(bias[0]), -0.0282, places=6)   # the bias IS kept
            self.assertIn("UNMEASURED", note)

    def test_measuring_the_rotation_is_what_grants_it(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "imu_mount.json")
            I.save_mount(np.eye(3), np.zeros(3), "learned level", path,
                         yaw_measured=False, r_measured=True)
            st = I.mount_state(path)
            self.assertTrue(st["r_measured"])
            self.assertFalse(st["yaw_measured"], "a level hold cannot see a heading")
            self.assertIn("heading", st["why"])

    def test_a_bias_write_does_not_revoke_a_measured_rotation(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "imu_mount.json")
            I.save_mount(np.eye(3), np.zeros(3), "learned", path, yaw_measured=True, r_measured=True)
            I.save_mount(np.eye(3), np.array([0.01, 0, 0]), "bias only", path)   # neither flag passed
            st = I.mount_state(path)
            self.assertTrue(st["r_measured"])
            self.assertTrue(st["yaw_measured"])

    def test_a_broken_file_is_not_measured(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "imu_mount.json")
            open(path, "w").write("{not json")
            st = I.mount_state(path)
            self.assertFalse(st["yaw_measured"])
            self.assertIn("could not be read", st["why"])

    def test_a_non_rotation_is_not_measured_even_when_it_claims_to_be(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "imu_mount.json")
            json.dump({"R": [[2, 0, 0], [0, 1, 0], [0, 0, 1]], "yaw_measured": True}, open(path, "w"))
            self.assertFalse(I.mount_state(path)["yaw_measured"])

    def test_the_balance_script_refuses_an_unmeasured_heading(self):
        """The gate is in the shell script that runs the thing, so read it there."""
        import re
        sh = open(BALANCE).read()
        # the script quotes its paths ("$MD/sim/imu.py" state), so match the call, not one spelling of it
        m = re.search(r'imu\.py"?\s+state', sh)
        self.assertTrue(m, "huey_balance.sh never asks whether the heading was measured")
        tail = sh[m.end():m.end() + 1200]
        self.assertIn("refuse ", tail, "the state check does not refuse the run")
        self.assertIn("--in-air", tail, "the only way past the gate is not named where it is checked")


    def test_a_low_supply_slows_the_run_and_does_not_refuse_it(self):
        """Leif, 2026-10-05 00:53: "it should run even when the voltage is low. It should just run
        slower." A sag used to be a refusal, which is why he said it. The refusal that stays is an
        UNREADABLE voltage, because an unread voltage is not a low one, it is an unknown one and
        nothing downstream can slow down for it."""
        sh = open(BALANCE).read()
        self.assertIn("SAG=1", sh, "a sag sets no flag, so nothing downstream can slow down")
        i = sh.index("read_volts >")
        gate = sh[i:i + 400]
        self.assertNotIn('refuse "the bus voltage is not safe to stand on."', sh,
                         "a low supply still refuses the run")
        self.assertIn("could not be read", gate, "an unreadable voltage no longer refuses")
        j = sh.index("if [ \"$SAG\" = 1 ]")
        slow = sh[j:j + 300]
        self.assertIn("RAMP_S=80", slow, "a sag does not lengthen the ramp")
        self.assertIn("CAP=", slow, "a sag does not bring the torque cap down")

    def test_the_voltage_gate_cannot_leak_its_exit_code_under_set_e(self):
        """read_volts returns 1 and 2 on purpose, and the script runs under `set -e`. Catching the
        code with a bare `cmd; VCODE=$?` would exit the script before the assignment, so the gate
        would look like a refusal for every reading."""
        sh = open(BALANCE).read()
        self.assertIn("read_volts > \"$EV/volts-verdict-$STAMP.txt\" 2>&1 || VCODE=$?", sh,
                      "the voltage gate's exit code is not caught, so set -e would kill the run")
        self.assertNotIn('[ "$VCODE" = 2 ] && refuse', sh,
                         "a bare && refuse returns 1 when it does not fire, which set -e turns into an exit")

    def test_the_scripts_refusal_actually_exits(self):
        """`refuse` is the one exit path every gate uses, so it has to turn the torque off and stop."""
        sh = open(BALANCE).read()
        self.assertIn("refuse() { echo \"REFUSED: $*\"", sh)
        i = sh.index("refuse() {")
        self.assertIn("exit 1", sh[i:i + 200])
        self.assertIn("trap 'stopall' INT TERM EXIT", sh, "an exit does not turn the torque off")


class Refusals(unittest.TestCase):
    def test_a_failed_sample_is_none_not_level(self):
        self.assertIsNone(I.convert({"ok": False, "why": "nothing answered"}))

    def test_an_empty_reply_is_none(self):
        self.assertIsNone(I.convert({}))
        self.assertIsNone(I.convert(None))

    def test_a_sample_missing_its_scales_is_none(self):
        s = sample()
        del s["accel_lsb_per_g"]
        self.assertIsNone(I.convert(s), "a sample with no scale was converted using some default")

    def test_a_short_vector_is_none(self):
        s = sample()
        s["gyro_lsb"] = [0, 0]
        self.assertIsNone(I.convert(s))

    def test_free_fall_has_no_down_to_report(self):
        self.assertIsNone(I.convert(sample(az=0.0)), "zero acceleration was given a gravity direction")

    def test_a_reader_counts_its_failures_and_keeps_the_reason(self):
        imu = I.Imu(FakeI2C({"ok": False, "why": "the servo daemon did not answer"}), mount="/nonexistent")
        self.assertIsNone(imu.read())
        self.assertEqual(imu.fails, 1)
        self.assertIn("daemon", imu.why)

    def test_a_missing_mount_file_says_it_is_guessing(self):
        _, _, note = I.load_mount("/nonexistent/imu_mount.json")
        self.assertIn("guess", note)

    def test_a_mount_that_is_not_a_rotation_is_refused(self):
        """A scaling here would quietly rescale every gyro reading, and nothing downstream would notice."""
        import json
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"R": [[2, 0, 0], [0, 1, 0], [0, 0, 1]], "gyro_bias_rad_s": [0, 0, 0]}, f)
        with self.assertRaises(ValueError):
            I.load_mount(f.name)
        os.unlink(f.name)


class Stillness(unittest.TestCase):
    def test_a_still_robot_is_accepted(self):
        imu = I.Imu(FakeI2C(sample()), mount="/nonexistent")
        g, _, note = imu.still_window(seconds=0.1, hz=50)
        self.assertIsNotNone(g, note)
        self.assertIn("still:", note)

    def test_a_spinning_robot_is_refused(self):
        imu = I.Imu(FakeI2C(sample(gz=30.0)), mount="/nonexistent")
        g, _, note = imu.still_window(seconds=0.1, hz=50)
        self.assertIsNone(g)
        self.assertIn("not still", note)

    def test_a_sensor_that_does_not_answer_is_not_called_still(self):
        imu = I.Imu(FakeI2C({"ok": False, "why": "no chip"}), mount="/nonexistent")
        g, _, note = imu.still_window(seconds=0.1, hz=50)
        self.assertIsNone(g)
        self.assertIn("samples came back", note)


class Runtime(unittest.TestCase):
    """The wiring into the walking loop, read out of the source: importing it needs mujoco and onnx."""

    SRC = os.path.join(HERE, "unoq_leg_real.py")

    def setUp(self):
        self.src = open(self.SRC).read()

    def test_the_imu_feeds_the_first_six_observation_slots(self):
        self.assertIn("obs[OBS_GYRO:OBS_GYRO + 3] = got[0]", self.src)
        self.assertIn("obs[OBS_GRAV:OBS_GRAV + 3] = got[1]", self.src)

    def test_those_slots_are_where_the_policy_expects_them(self):
        """run_policy.obs() concatenates gyro(3), projected gravity(3), then the joints."""
        self.assertIn("OBS_GYRO, OBS_GRAV = 0, 3", self.src)
        rp = open(os.path.join(HERE, "run_policy.py")).read()
        i_gyro = rp.index("sensordata[self.gyro_adr")
        i_grav = rp.index("self.projected_gravity()")
        i_q = rp.index("d.qpos[self.qpos_idx]")
        self.assertLess(i_gyro, i_grav)
        self.assertLess(i_grav, i_q)

    def test_a_run_of_failed_reads_stops_the_run(self):
        """The whole branch, not a fragment: `elif False and imu_miss >= ...` keeps the fragment and kills
        the stop."""
        self.assertIn("\n            elif imu_miss >= IMU_MISS_MAX:\n", self.src)

    def test_a_failed_read_never_reuses_the_last_one(self):
        """If a failure left obs[0:6] untouched, the policy would steer on a stale gravity vector."""
        i = self.src.index("if got is None:")
        block = self.src[i:i + 400]
        self.assertIn("imu_miss += 1", block)
        self.assertNotIn("obs[OBS_GRAV", block.split("else:")[0])

    def test_the_source_is_a_flag_with_sim_as_the_default(self):
        self.assertIn('"--imu", choices=["sim", "mpu6050"], default="sim"', self.src)


class Motion(unittest.TestCase):
    """`motion` is the only command that can tell a still robot from a frozen sensor, so it is the one
    that must never say PASS by accident."""

    def test_no_samples_is_cannot_determine(self):
        code, line = I.motion_verdict(0.0, 0.0, 0, 7, 15.0)
        self.assertEqual(code, 2)
        self.assertIn("CANNOT DETERMINE", line)

    def test_a_still_robot_fails_however_clean_the_link(self):
        # 302 perfect samples and 1.3 deg of movement: measured on the board, 2026-10-05 00:0x.
        code, line = I.motion_verdict(1.3, 0.04, 302, 0, 15.0)
        self.assertEqual(code, 1)
        self.assertIn("FAIL", line)

    def test_gravity_moving_without_the_gyro_is_a_fail(self):
        code, line = I.motion_verdict(40.0, 0.05, 200, 0, 15.0)
        self.assertEqual(code, 1)
        self.assertIn("rate sensor did not", line)

    def test_a_real_tilt_passes(self):
        code, line = I.motion_verdict(31.0, 1.2, 150, 1, 15.0)
        self.assertEqual(code, 0)
        self.assertIn("PASS", line)

    def test_the_threshold_is_the_one_asked_for(self):
        self.assertEqual(I.motion_verdict(20.0, 1.0, 50, 0, 15.0)[0], 0)
        self.assertEqual(I.motion_verdict(20.0, 1.0, 50, 0, 30.0)[0], 1)


class FakeClock:
    """Time that only moves when the code under test sleeps. Without it, how many samples a hold collects
    depends on how fast this Mac answers, and the two arm tests below failed about one run in three on
    sample starvation - a flaky test that says nothing about the code."""

    def __init__(self, t=1000.0):
        self.t = t

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


class Arm(unittest.TestCase):
    """`arm` fires by itself on the one hold Leif gives us, so the thing it must never do is fire on the
    wrong hold."""

    def ns(self, **kw):
        d = dict(url="http://x", mount=self.mount, write=True, secs=1.5, hz=50.0,
                 deg=15.0, still=0.2, within=30.0, expect=None)
        d.update(kw)
        return argparse.Namespace(**d)

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.mount = os.path.join(self.dir, "imu_mount.json")
        self.real = I.DaemonImu
        # the same fake clock as ArmWithYaw, for the same reason: a hold's sample count must be arithmetic
        self.clock = FakeClock()
        self.real_clock = (I.NOW, I.SLEEP)
        I.NOW, I.SLEEP = self.clock.now, self.clock.sleep

    def tearDown(self):
        I.DaemonImu = self.real
        I.NOW, I.SLEEP = self.real_clock

    def arm_with(self, src, **kw):
        I.DaemonImu = lambda *a, **k: src
        return I.cmd_arm(self.ns(**kw))

    def test_a_level_still_hold_fires_and_writes(self):
        # an accelerometer at rest measures specific force, which points UP: level is az = +1 g.
        code = self.arm_with(FakeI2C(sample(az=1.0)))
        self.assertEqual(code, 0)
        d = json.load(open(self.mount))
        self.assertAlmostEqual(np.linalg.det(np.array(d["R"])), 1.0, places=6)
        self.assertFalse(d["yaw_measured"], "a level hold measures no heading and must not claim one")

    def test_a_moving_robot_never_fires(self):
        code = self.arm_with(FakeI2C(sample(az=1.0, gx=90.0)))
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(self.mount), "a wobbling hold must write nothing")

    def test_a_still_hold_in_the_wrong_pose_is_refused(self):
        """Still is not enough: upside down is perfectly still."""
        code = self.arm_with(FakeI2C(sample(az=1.0)), expect="0,0,1")
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(self.mount))

    def test_the_expected_pose_lets_the_right_hold_through(self):
        code = self.arm_with(FakeI2C(sample(az=1.0)), expect="0,0,-1")
        self.assertEqual(code, 0)

    def test_dead_sensor_writes_nothing(self):
        code = self.arm_with(FakeI2C(sample(ok=False)))
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(self.mount))

    def test_level_rotation_puts_down_where_the_policy_expects_it(self):
        for v in ([0, 0, -1], [-0.868, 0.426, 0.254], [1, 0, 0], [0.3, -0.4, 0.5]):
            got = I.level_rotation(v) @ (np.array(v, float) / np.linalg.norm(v))
            np.testing.assert_allclose(got, [0, 0, -1], atol=1e-9)

    def test_angle_between_deg(self):
        self.assertAlmostEqual(I.angle_between_deg([0, 0, -1], [0, 0, 1]), 180.0, places=6)
        self.assertAlmostEqual(I.angle_between_deg([0, 0, -1], [0, 0, -1]), 0.0, places=6)
        self.assertAlmostEqual(I.angle_between_deg([1, 0, 0], [0, 1, 0]), 90.0, places=6)


class DeadLink(unittest.TestCase):
    """A sensor that never answers and a robot nobody held must not print the same sentence. Measured
    2026-10-05 01:29: `arm` refused with "collecting (0.0 s of 3)" while the UNO Q was simply unplugged."""

    def setUp(self):
        self.clock = FakeClock()
        self.real_clock = (I.NOW, I.SLEEP)
        I.NOW, I.SLEEP = self.clock.now, self.clock.sleep

    def tearDown(self):
        I.NOW, I.SLEEP = self.real_clock

    class Dead:
        """What DaemonImu returns when nothing answers: a refusal with a reason, never a sample."""

        def raw(self):
            return {"ok": False, "why": "connection refused"}

    def test_a_sensor_that_never_answers_says_so_and_does_not_blame_the_pose(self):
        imu = I.Imu(self.Dead(), "/nonexistent/imu_mount.json")
        g, _, _, why = I.wait_window(imu, 3.0, 2.0, 5.0)
        self.assertIsNone(g)
        self.assertIn("no sample arrived", why)
        self.assertIn("failed reads", why)
        self.assertNotIn("collecting", why)
        self.assertGreater(imu.fails, 0, "the failures were counted, not swallowed")


class ArmWithYaw(unittest.TestCase):
    """One command, two holds. The second one is the only thing that can measure a heading, and it must
    not be allowed to claim one from a hold that was not tilted."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.mount = os.path.join(self.dir, "imu_mount.json")
        self.real = I.DaemonImu
        self.clock = FakeClock()
        self.real_clock = (I.NOW, I.SLEEP)
        I.NOW, I.SLEEP = self.clock.now, self.clock.sleep

    def tearDown(self):
        I.DaemonImu = self.real
        I.NOW, I.SLEEP = self.real_clock

    def ns(self, **kw):
        d = dict(url="http://x", mount=self.mount, write=True, secs=1.2, hz=50.0, deg=15.0,
                 still=0.2, within=30.0, expect=None, with_yaw=True)
        d.update(kw)
        return argparse.Namespace(**d)

    def test_a_level_hold_then_a_nose_down_hold_measures_the_heading(self):
        # level first, then 30 deg nose down along the chip's -Y, i.e. the chip is turned 90 deg.
        # On the fake clock the waiter collects exactly hz samples a second, so 0.2 s of hold is 10 of them
        # and the counts below are arithmetic rather than a race with this Mac.
        level = [sample(az=1.0)] * 12
        down = [sample(ax=0.0, ay=-0.5, az=0.866)] * 400
        shared = FakeI2C(*(level + down))     # ONE stream across both holds, as a real sensor is
        I.DaemonImu = lambda *a, **k: shared
        self.assertEqual(I.cmd_arm(self.ns()), 0)
        d = json.load(open(self.mount))
        self.assertTrue(d["yaw_measured"], "a nose-down hold DID measure the heading")

    def test_a_second_level_hold_measures_no_heading(self):
        """Still is not tilted: a flat second hold has no horizontal direction to read."""
        I.DaemonImu = lambda *a, **k: FakeI2C(sample(az=1.0))
        self.assertEqual(I.cmd_arm(self.ns()), 2)
        d = json.load(open(self.mount))
        self.assertFalse(d["yaw_measured"], "the mounting is written, the heading is NOT claimed")

    def test_without_with_yaw_it_stops_after_one_hold(self):
        I.DaemonImu = lambda *a, **k: FakeI2C(sample(az=1.0))
        self.assertEqual(I.cmd_arm(self.ns(with_yaw=False)), 0)
        self.assertFalse(json.load(open(self.mount))["yaw_measured"])

    def test_the_waiter_says_WHY_it_is_still_waiting(self):
        """"nobody held it" and "held it wrong" send a person to do different things."""
        imu = I.Imu(FakeI2C(sample(az=1.0, gx=90.0)), self.mount)
        g, _, _, why = I.wait_window(imu, 0.2, 0.8, 50.0)
        self.assertIsNone(g)
        self.assertIn("moving", why)
        imu2 = I.Imu(FakeI2C(sample(az=1.0)), self.mount)
        g2, _, _, why2 = I.wait_window(imu2, 0.2, 0.8, 50.0, accept=lambda v: "wrong pose on purpose")
        self.assertIsNone(g2)
        self.assertEqual(why2, "wrong pose on purpose")


class Bias(unittest.TestCase):
    """A bias is a vector in whichever frame it was measured in. Change the rotation without carrying it
    across and a perfectly still robot reads 2.2 deg/s, which is what happened on the board at 00:36."""

    def still_reading(self, R, b, raw):
        """What convert() would report for a constant raw gyro: w = R @ raw - b."""
        return np.asarray(R, float) @ np.asarray(raw, float) - np.asarray(b, float)

    def test_a_still_sensor_still_reads_zero_after_the_rotation_changes(self):
        raw = np.array([-0.027, -0.025, -0.012])          # the real chip's drift, rad/s, sensor frame
        R_old, b_old = np.eye(3), np.zeros(3)
        m = self.still_reading(R_old, b_old, raw)
        R_new = I.level_rotation([-0.868, 0.426, 0.254])  # the 55 deg mounting the board measured
        b_new = I.rebias(R_new, R_old, b_old, m)
        np.testing.assert_allclose(self.still_reading(R_new, b_new, raw), np.zeros(3), atol=1e-12)

    def test_it_works_from_an_already_calibrated_mounting_too(self):
        raw = np.array([0.01, -0.03, 0.02])
        R_old = I.level_rotation([0.1, -0.2, -0.9])
        b_old = np.array([0.001, -0.002, 0.003])
        m = self.still_reading(R_old, b_old, raw)
        R_new = I.level_rotation([-0.3, 0.4, -0.8])
        b_new = I.rebias(R_new, R_old, b_old, m)
        np.testing.assert_allclose(self.still_reading(R_new, b_new, raw), np.zeros(3), atol=1e-12)

    def test_the_naive_sum_is_what_it_replaces(self):
        """b_old + mean is right only when the rotation does not change, and that is the trap."""
        raw = np.array([-0.027, -0.025, -0.012])
        R_new = I.level_rotation([-0.868, 0.426, 0.254])
        m = self.still_reading(np.eye(3), np.zeros(3), raw)
        naive = self.still_reading(R_new, np.zeros(3) + m, raw)
        # 1.62 deg/s of invented rotation on a robot that is not moving, from this drift and this
        # mounting alone. On the board the same mistake read 2.2 deg/s, over the 2.0 gate, and no hold
        # could ever fire. The number depends on the mounting; that it is not zero does not.
        self.assertGreater(float(np.linalg.norm(naive)) / I.DEG, 1.5)
        self.assertAlmostEqual(float(np.linalg.norm(naive)) / I.DEG, 1.62, places=2)


BITES = {
    "the gyro bias not carried across a new rotation":
        ("sim/imu.py", "    return R_new @ R_old.T @ (np.asarray(mean_measured, float) + np.asarray(b_old, float))",
         "    return np.asarray(mean_measured, float) + np.asarray(b_old, float)"),
    "arm --with-yaw claims a heading from a flat hold":
        ("sim/imu.py", "        return None if tilt >= YAW_MIN_TILT_DEG else", "        return None if tilt >= 0.0 else"),
    "arm fires on a moving robot":
        ("sim/imu.py", "            if spin > STILL_DPS or wob > STILL_G:", "            if False:"),
    "arm fires in the wrong pose":
        ("sim/imu.py", "        return None if off <= a.within else", "        return None if True else"),
    "arm claims a heading it never measured":
        ("sim/imu.py", "save_mount(R, bias, note, a.mount, yaw_measured=False), flush=True)",
         "save_mount(R, bias, note, a.mount, yaw_measured=True), flush=True)"),
    "a still robot called a passing tilt":
        ("sim/imu.py", "    if peak_deg < want_deg:", "    if False:"),
    "a tilt with no gyro response accepted":
        ("sim/imu.py", "    if peak_spin < 0.3:", "    if False:"),
    "no samples called a measurement":
        ("sim/imu.py", "    if reads == 0:", "    if False:"),
    "gravity not negated, so a level robot reads upside down":
        ("sim/imu.py", "return w.astype(np.float32), (-acc / n).astype(np.float32)",
         "return w.astype(np.float32), (acc / n).astype(np.float32)"),
    "degrees passed through as radians":
        ("sim/imu.py", "/ float(k_g) * DEG", "/ float(k_g)"),
    "gravity left unnormalised":
        ("sim/imu.py", "(-acc / n).astype(np.float32)", "(-acc).astype(np.float32)"),
    "the mounting rotation ignored":
        ("sim/imu.py", "acc = R @ (np.array(a, float) / float(k_a))", "acc = np.array(a, float) / float(k_a)"),
    "the gyro bias ignored":
        ("sim/imu.py", "* DEG) - bias", "* DEG) - bias * 0"),
    "a failed sample turned into a level reading":
        ("sim/imu.py", "    if not sample or not sample.get(\"ok\"):\n        return None",
         "    if False:\n        return None"),
    "free fall given a down direction":
        ("sim/imu.py", "    if n < 0.1:", "    if n < 0.0:"),
    "a non-rotation mount accepted":
        ("sim/imu.py", '        raise ValueError("%s: R is not a rotation', '        pass  # bite\n        _ = ("%s: R is not a rotation'),
    "a moving robot called still":
        ("sim/imu.py", "    if spin > STILL_DPS or wob > STILL_G:", "    if False:"),
    "the IMU failure stop removed":
        ("sim/unoq_leg_real.py", "elif imu_miss >= IMU_MISS_MAX:", "elif False and imu_miss >= IMU_MISS_MAX:"),
}


def bite():
    survived = []
    for name, (rel, old, new) in BITES.items():
        path = os.path.join(os.path.dirname(HERE), rel)
        src = open(path).read()
        if old not in src:
            print("STALE %-62s (the text it breaks is gone: fix this bite)" % name)
            survived.append(name)
            continue
        try:
            open(path, "w").write(src.replace(old, new, 1))
            r = subprocess.run([sys.executable, __file__], capture_output=True, text=True)
            red = r.returncode != 0
            print("%-5s %s" % ("RED" if red else "GREEN", name))
            if not red:
                survived.append(name)
        finally:
            open(path, "w").write(src)
    print("\n%d of %d bites turned the suite red" % (len(BITES) - len(survived), len(BITES)))
    if survived:
        print("SURVIVED (a guard nothing tests): %s" % survived)
    return 1 if survived else 0


if __name__ == "__main__":
    if "--bite" in sys.argv:
        raise SystemExit(bite())
    unittest.main(verbosity=2)
