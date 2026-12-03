#!/usr/bin/env python3
"""Tests for ce-unoq — a fake adb runner, no hardware, no network.

The `Board` takes a `runner` that stands in for adb: it returns canned output
for the exact argv the code builds, so these tests pin the commands as well as
the parsing. `main.build_ops` is exercised with a fake authorizer to prove the
actuate ops are gated and the read ops are not.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import unoq  # noqa: E402


DEVICES_ONE = (0, "List of devices attached\n377556175\tdevice\n\n", "")


def fake_runner(script):
    """Build a runner from {shell-command-substring: (rc, out, err)}; `devices`
    is matched on argv[0]."""
    def run(argv):
        if argv and argv[0] == "devices":
            return script.get("__devices__", DEVICES_ONE)
        # shell command is the last argv element
        cmd = argv[-1] if argv else ""
        for needle, resp in script.items():
            if needle != "__devices__" and needle in cmd:
                return resp
        return (1, "", f"no fake for: {cmd}")
    return run


class TestTransport(unittest.TestCase):
    def test_resolve_serial_single(self):
        b = unoq.Board(runner=fake_runner({}), env={})
        self.assertEqual(b.resolve_serial(), "377556175")

    def test_resolve_serial_none_refuses(self):
        b = unoq.Board(runner=fake_runner({"__devices__": (0, "List of devices attached\n\n", "")}), env={})
        with self.assertRaises(unoq.BoardError):
            b.resolve_serial()

    def test_resolve_serial_many_refuses(self):
        many = (0, "List of devices attached\nAAA\tdevice\nBBB\tdevice\n\n", "")
        b = unoq.Board(runner=fake_runner({"__devices__": many}), env={})
        with self.assertRaises(unoq.BoardError):
            b.resolve_serial()

    def test_explicit_serial_wins(self):
        b = unoq.Board(serial="BBB", runner=fake_runner({"__devices__": DEVICES_ONE}), env={})
        self.assertEqual(b.resolve_serial(), "BBB")

    def test_reachable_true(self):
        b = unoq.Board(runner=fake_runner({}), env={})
        r = b.reachable()
        self.assertTrue(r["reachable"])
        self.assertEqual(r["devices"][0]["serial"], "377556175")

    def test_reachable_false_when_offline(self):
        off = (0, "List of devices attached\nCCC\toffline\n\n", "")
        b = unoq.Board(runner=fake_runner({"__devices__": off}), env={})
        self.assertFalse(b.reachable()["reachable"])


class TestReads(unittest.TestCase):
    def test_identity(self):
        out = ("M:Arduino UnoQ\nH:CPH08\nK:7.0.0-x\nA:aarch64\n"
               "O:Debian GNU/Linux 13 (trixie)\nU:187.42\nR:3712\n")
        b = unoq.Board(serial="X", runner=fake_runner({"/proc/device-tree/model": (0, out, "")}), env={})
        idy = b.identity()
        self.assertEqual(idy["model"], "Arduino UnoQ")
        self.assertEqual(idy["arch"], "aarch64")
        self.assertEqual(idy["ram_mb"], 3712)
        self.assertAlmostEqual(idy["uptime_s"], 187.42)

    def test_temperature(self):
        out = ("mapss-thermal 35700\ncpuss0-thermal 37000\ncpuss1-thermal 37300\n"
               "gpu-thermal 36000\n")
        b = unoq.Board(serial="X", runner=fake_runner({"thermal_zone": (0, out, "")}), env={})
        t = b.temperature()
        self.assertEqual(t["celsius"]["cpu0"], 37.0)
        self.assertEqual(t["celsius"]["gpu"], 36.0)
        self.assertEqual(t["raw_zones"], 4)

    def test_leds(self):
        out = ("unoq:user-red1 0\nunoq:user-green1 1\nunoq:user-blue1 0\n")
        b = unoq.Board(serial="X", runner=fake_runner({"/sys/class/leds": (0, out, "")}), env={})
        st = b.leds()["leds"]
        self.assertFalse(st["red"]["on"])
        self.assertTrue(st["green"]["on"])

    def test_gpio(self):
        b = unoq.Board(serial="X", runner=fake_runner({"gpioget": (0, "1\n", "")}), env={})
        self.assertEqual(b.gpio("gpiochip1", 5)["value"], 1)

    def test_gpio_bad_chip_refused(self):
        b = unoq.Board(serial="X", runner=fake_runner({}), env={})
        with self.assertRaises(unoq.BoardError):
            b.gpio("gpiochip1; rm -rf /", 0)


class TestActuate(unittest.TestCase):
    def test_set_led_on(self):
        b = unoq.Board(serial="X", runner=fake_runner({"brightness": (0, "", "")}), env={})
        r = b.set_led("green", True)
        self.assertTrue(r["on"])
        self.assertEqual(r["sysfs"], "unoq:user-green1")

    def test_set_led_unknown_refused(self):
        b = unoq.Board(serial="X", runner=fake_runner({}), env={})
        with self.assertRaises(unoq.BoardError):
            b.set_led("purple", True)

    def test_blink_bounds_count(self):
        b = unoq.Board(serial="X", runner=fake_runner({"seq 1": (0, "", "")}), env={})
        self.assertEqual(b.blink("red", 999)["blinked"], 50)


class FakeReq:
    def __init__(self, sender="", cap=""):
        self.sender = sender
        self.envelope = {"cap": cap} if cap else {}


class FakeAuth:
    def __init__(self, ok):
        self.ok = ok

    def authorize(self, cap, action, requester, on_node):
        if self.ok == "throw":
            raise RuntimeError("boom")
        return self.ok


class TestOpsGating(unittest.TestCase):
    def setUp(self):
        import main
        self.main = main
        self.board = unoq.Board(serial="X",
                                runner=fake_runner({"brightness": (0, "", ""),
                                                    "thermal_zone": (0, "gpu-thermal 36000\n", "")}),
                                env={})

    def test_read_open(self):
        ops = self.main.build_ops(self.board, FakeAuth(False), "node1")
        self.assertIn("celsius", ops["temp"]({}))

    def test_actuate_denied_without_cap(self):
        ops = self.main.build_ops(self.board, FakeAuth(False), "node1")
        with self.assertRaises(SystemExit):
            ops["led"]({"name": "green", "on": True}, FakeReq("stranger"))

    def test_actuate_denied_when_authorizer_throws(self):
        ops = self.main.build_ops(self.board, FakeAuth("throw"), "node1")
        with self.assertRaises(SystemExit):
            ops["led"]({"name": "green", "on": True}, FakeReq("x"))

    def test_actuate_allowed_with_cap(self):
        ops = self.main.build_ops(self.board, FakeAuth(True), "node1")
        r = ops["led"]({"name": "green", "on": True}, FakeReq("friend"))
        self.assertTrue(r["on"])


if __name__ == "__main__":
    unittest.main()
