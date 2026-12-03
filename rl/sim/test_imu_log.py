#!/usr/bin/env python3
"""Tests for imu_log.py. The whole point of the tool is that a pose seen on camera can be looked up
afterwards, so every test here is about the lookup refusing to invent an answer: an empty window, a
window the robot moved through, a log that does not exist.

Run: python3 sim/test_imu_log.py       Bite: python3 sim/test_imu_log.py --bite
"""

import argparse
import datetime
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imu_log as L  # noqa: E402

G = 8192.0
DPS = 65.5


def row(hms, accel, gyro=(0, 0, 0)):
    """One log line at a wall-clock time today, written the way `record` writes it."""
    h, m, s = (float(x) for x in hms.split(":"))
    d = datetime.datetime.now().replace(hour=int(h), minute=int(m), second=int(s), microsecond=0)
    return {"t": d.timestamp(), "hms": d.strftime("%H:%M:%S.%f")[:-3],
            "accel": list(accel), "gyro": list(gyro), "via": "poll_get"}


def write_log(rows):
    f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
    for r in rows:
        f.write(json.dumps(r) + "\n")
    f.close()
    return f.name


def run_at(log, at, window=2.0):
    out = io.StringIO()
    with redirect_stdout(out):
        code = L.main(["at", log, at, "--window", str(window)])
    return code, out.getvalue()


class Gravity(unittest.TestCase):
    def test_a_level_chip_reads_straight_down(self):
        # an accelerometer at rest measures specific force, which points UP: level is az = +1 g
        g, m = L.gravity([0, 0, G])
        self.assertAlmostEqual(g[2], -1.0, places=9)
        self.assertAlmostEqual(m, 1.0, places=9)
        self.assertAlmostEqual(L.tilt_deg(g), 0.0, places=6)

    def test_lying_on_its_side_is_ninety_degrees(self):
        g, _ = L.gravity([G, 0, 0])
        self.assertAlmostEqual(L.tilt_deg(g), 90.0, places=6)

    def test_upside_down_is_not_quietly_called_level(self):
        g, _ = L.gravity([0, 0, -G])
        self.assertAlmostEqual(L.tilt_deg(g), 180.0, places=6)

    def test_a_dead_sample_of_all_zeros_has_no_direction(self):
        g, m = L.gravity([0, 0, 0])
        self.assertIsNone(g, "zero acceleration is not a direction, and must not be normalised into one")
        self.assertEqual(m, 0.0)

    def test_the_magnitude_is_reported_so_a_bad_scale_is_visible(self):
        # the real chip read 1.073 g on 2026-10-05, 7 percent high: uncalibrated offset, worth seeing
        _, m = L.gravity([0, 0, G * 1.073])
        self.assertAlmostEqual(m, 1.073, places=6)


class Lookup(unittest.TestCase):
    def test_it_answers_the_second_the_camera_names(self):
        log = write_log([row("02:14:45", [0, 0, G]), row("02:14:46", [0, 0, G]), row("02:14:47", [0, 0, G])])
        code, txt = run_at(log, "02:14:46", 2.0)
        self.assertEqual(code, 0, txt)
        self.assertIn("tilt 0.0 deg", txt)
        self.assertIn("3 samples", txt)

    def test_a_window_with_nothing_in_it_is_CANNOT_DETERMINE_not_zero(self):
        log = write_log([row("02:14:45", [0, 0, G])])
        code, txt = run_at(log, "03:30:00", 2.0)
        self.assertEqual(code, 2, txt)
        self.assertIn("CANNOT DETERMINE", txt)
        self.assertIn("no sample within", txt)

    def test_an_empty_window_says_what_the_log_DOES_cover(self):
        """Otherwise the reader cannot tell a mistyped time from a recorder that was not running."""
        log = write_log([row("02:14:45", [0, 0, G]), row("02:20:00", [0, 0, G])])
        _, txt = run_at(log, "05:00:00", 2.0)
        self.assertIn("02:14:45", txt)
        self.assertIn("02:20:00", txt)

    def test_a_missing_log_is_refused_by_name(self):
        code, txt = run_at("/nonexistent/imu.jsonl", "02:14:46")
        self.assertEqual(code, 2)
        self.assertIn("CANNOT DETERMINE", txt)

    def test_a_window_he_moved_through_FAILS_rather_than_averaging_a_fall(self):
        spin = int(40 * DPS)      # 40 deg/s: a robot going over
        log = write_log([row("02:16:50", [0, 0, G], (spin, 0, 0)),
                         row("02:16:51", [G, 0, 0], (spin, 0, 0))])
        code, txt = run_at(log, "02:16:50", 2.0)
        self.assertEqual(code, 1, txt)
        self.assertIn("MOVING", txt)
        self.assertIn("45.0 deg", txt, "it names how far gravity swung, which is what it measured")

    def test_gyro_bias_on_a_motionless_robot_is_not_called_motion(self):
        """The measured failure, 2026-10-05 02:19: Huey lay motionless on a concrete floor and his own
        gyro drift read 2.15 deg/s, which a raw-gyro gate called MOVING. Bias is not motion, and the
        accelerometer says so without any calibration."""
        bias = int(2.2 * DPS)     # steady, every sample, every axis: drift and nothing else
        log = write_log([row("02:19:0%d" % i, [0, 0, G], (bias, bias, bias)) for i in range(3)])
        code, txt = run_at(log, "02:19:01", 2.0)
        self.assertEqual(code, 0, txt)
        self.assertIn("wobble 0.00 deg", txt)
        self.assertIn("gyro spread 0.00 deg/s", txt, "a constant bias has no spread, which is the point")

    def test_a_slow_steady_roll_is_caught_even_though_the_gyro_spread_is_zero(self):
        """A constant rotation has a constant gyro reading, so a spread test alone would miss it. Gravity
        does not miss it: it points somewhere different in every sample."""
        rate = int(10 * DPS)
        log = write_log([row("02:30:00", [0, 0, G], (rate, 0, 0)),
                         row("02:30:01", [0, int(G * 0.17), int(G * 0.985)], (rate, 0, 0))])
        code, txt = run_at(log, "02:30:00", 2.0)
        self.assertEqual(code, 1, txt)
        self.assertIn("MOVING", txt)

    def test_the_window_is_a_window_and_not_the_whole_log(self):
        log = write_log([row("02:14:45", [0, 0, G]), row("02:14:55", [G, 0, 0])])
        code, txt = run_at(log, "02:14:45", 2.0)
        self.assertEqual(code, 0, txt)
        self.assertIn("1 samples", txt)
        self.assertIn("tilt 0.0 deg", txt, "the sample ten seconds later must not drag the mean sideways")

    def test_rows_that_record_a_failure_are_not_read_as_samples(self):
        log = write_log([{"t": row("02:14:45", [0, 0, G])["t"], "hms": "02:14:45.000", "bad": "router timeout"},
                         row("02:14:45", [0, 0, G])])
        code, txt = run_at(log, "02:14:45", 2.0)
        self.assertEqual(code, 0, txt)
        self.assertIn("1 samples", txt)


class Timestamps(unittest.TestCase):
    def test_it_takes_the_time_a_video_name_carries(self):
        self.assertEqual(L.parse_hms("02:14:47"), 2 * 3600 + 14 * 60 + 47)
        self.assertEqual(L.parse_hms("2026-10-05 02:14:47"), 2 * 3600 + 14 * 60 + 47)

    def test_a_time_it_cannot_read_raises_rather_than_guessing(self):
        for bad in ("021447", "2:14", "half past two", ""):
            with self.assertRaises(ValueError, msg=bad):
                L.parse_hms(bad)


BITES = [
    ("an empty window is averaged into a zero instead of refused",
     "    if g is None:", "    if False:"),
    ("a fall is averaged as if it were a pose",
     "    if wobble > STILL_WOBBLE_DEG:", "    if False:"),
    ("the motion test stops looking at how far gravity swung",
     "    wobble = max(angle_deg(g, mean) for g in gs)", "    wobble = 0.0"),
    ("the window stops being a window",
     "abs(secs_of_day(r[\"t\"]) - centre_sod) <= half", "True"),
    ("a zero sample is normalised into a direction",
     "    if m <= 0:", "    if False:"),
]


def bite():
    """Break each guard on purpose and watch the suite go red. A guard nobody has seen fail is a comment."""
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "imu_log.py")
    good = open(src).read()
    red = 0
    try:
        for name, old, new in BITES:
            if old not in good:
                print("STALE  %-62s anchor not found: %r" % (name, old[:40]))
                continue
            open(src, "w").write(good.replace(old, new, 1))
            r = subprocess.run([sys.executable, __file__], capture_output=True, text=True)
            ok = r.returncode != 0
            red += ok
            print("%s %s" % ("RED   " if ok else "GREEN ", name))
    finally:
        open(src, "w").write(good)
    print("%d of %d bites turned the suite red" % (red, len(BITES)))
    return 0 if red == len(BITES) else 1


if __name__ == "__main__":
    if "--bite" in sys.argv:
        sys.exit(bite())
    unittest.main()
