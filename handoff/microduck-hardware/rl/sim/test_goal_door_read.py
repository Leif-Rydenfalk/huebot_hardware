#!/usr/bin/env python3
"""When positions come from the goal door's reply, what happens to the readings that are not there?

The door (servo-bus-control POST /api/goals, .34.5, 2026-10-05) answers every post with the newest
SWEPT telemetry for every servo, each carrying an `age_ms`. That removes the loop's own sync read --
the measured 26.6 ms a tick that was overflowing a bus serving 23 calls a second. It also introduces
two values that a raw sync read never produces, and both are dangerous in the same specific way:

    "pos": null     the sweep has not reached that servo yet. It is NOT 2048. A loop that fills a
                    missing position with the centre of travel will DRIVE THE JOINT TO THE CENTRE,
                    because the next thing that happens to a position in this code is that it
                    becomes an observation and then a goal.

    "age_ms": 240   the reading is real but old. Velocity here is DIFFERENTIATED from two positions
                    (the speed register was measured 99x to 142x wrong), so a stale pair does not
                    merely report an old angle, it invents a speed that never happened.

    python3 sim/test_goal_door_read.py          # all green
    python3 sim/test_goal_door_read.py --bite   # fill the gaps with 2048 and trust every age
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unoq_leg_real as UL        # noqa: E402

IDS = [11, 21, 22, 23]
CENTRE = 2048


class DoorTransport:
    """A transport that only ever answers the goal door, with a reply we dictate."""

    def __init__(self, reply):
        self.reply = reply
        self.batches = 0

    def post_goals(self, goals):
        return self.reply

    def batch(self, frames, wait_us=None):
        self.batches += 1
        raise AssertionError("the loop issued a read of its own while reading from the door")


def reply(servos):
    return {"ok": True, "servos": servos, "writes": 1, "write_fails": 0,
            "coalesced_total": 0, "hz": 30.0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bite", action="store_true")
    a = ap.parse_args()

    guards, controls = [], []

    def ck(name, ok, detail="", kind="guard"):
        (guards if kind == "guard" else controls).append((name, bool(ok), detail))

    servos = [
        {"id": 11, "pos": 1000, "speed": 5, "load": 0, "temp": 36, "volt": 6.1, "current": 10, "age_ms": 30},
        {"id": 21, "pos": None, "speed": 0, "load": 0, "temp": 36, "volt": 6.1, "current": 0, "age_ms": 12},
        {"id": 22, "pos": 1500, "speed": 0, "load": 0, "temp": 36, "volt": 6.1, "current": 0, "age_ms": 240},
        {"id": 23, "pos": 1700, "speed": -3, "load": 0, "temp": 36, "volt": 6.1, "current": 0, "age_ms": None},
    ]
    tr = DoorTransport(reply(servos))
    bus = UL.LegBus(tr, IDS)
    bus.goal_door = bus.read_from_door = True
    if a.bite:
        # The bug, written in: a missing position becomes the centre of travel, and age is ignored.
        def bitten(goals=None, speed=None, fast=True):
            bus.door = tr.post_goals(goals)
            got = {}
            for s in bus.door["servos"]:
                got[s["id"]] = {"pos": CENTRE if s.get("pos") is None else int(s["pos"]),
                                "speed": int(s.get("speed") or 0), "load": s.get("load"),
                                "volt": s.get("volt"), "temp": s.get("temp"),
                                "current": s.get("current"), "status": None, "moving": None,
                                "fresh_tel": True}
            return {i: bus.judge(i, got.get(i)) for i in IDS}, 1.0
        bus.tick = bitten

    tel, ms = bus.tick({i: 1000 for i in IDS})

    ck("a servo the sweep has read comes through", tel.get(11) is not None and tel[11]["pos"] == 1000,
       "got %s" % (tel.get(11),))
    ck("a NULL position is no reading, not the centre of travel",
       tel.get(21) is None or tel[21].get("pos") != CENTRE,
       "servo 21 came back at %s, which is where a defaulted null would put it -- and the next thing "
       "this code does with a position is turn it into a goal" % ((tel.get(21) or {}).get("pos"),))
    ck("a reading older than STALE_MS is dropped",
       tel.get(22) is None,
       "servo 22 was %d ms old and came through as %s" % (240, (tel.get(22) or {}).get("pos")))
    ck("a reading with no age at all is still used, because no age is not an old age",
       tel.get(23) is not None and tel[23]["pos"] == 1700, "got %s" % (tel.get(23),))
    ck("no read of our own went out while reading from the door", tr.batches == 0,
       "%d batches went to /api/batch" % tr.batches, kind="control")
    ck("the stale one is COUNTED, not silently dropped",
       a.bite or bus.door_report()["readings_dropped_as_stale"] == 1,
       "counted %s" % bus.door_report().get("readings_dropped_as_stale"))
    ck("the report says how many joints the door actually answered for",
       a.bite or abs(bus.door_report()["joints_read_per_tick"] - 2.0) < 1e-9,
       "reported %s, and 2 of 4 is the truth here" % bus.door_report().get("joints_read_per_tick"))

    # STALE_MS must be a real threshold, not a number that lets everything through.
    ck("STALE_MS is tighter than three of our own ticks", UL.LegBus.STALE_MS <= 3 * 20,
       "STALE_MS is %s ms" % UL.LegBus.STALE_MS, kind="control")
    ck("the door path is off unless it is switched on", not UL.LegBus(DoorTransport(reply([])), IDS).read_from_door,
       "reading from the door is the default", kind="control")

    bad_g = [(n, d) for n, ok, d in guards if not ok]
    bad_c = [(n, d) for n, ok, d in controls if not ok]
    for n, ok, d in guards + controls:
        print("%-4s %s%s" % ("ok" if ok else "FAIL", n, "" if ok else "  -- " + d))
    print("\nguards %d/%d green, controls %d/%d green"
          % (len(guards) - len(bad_g), len(guards), len(controls) - len(bad_c), len(controls)))
    if a.bite:
        if bad_g and not bad_c:
            print("BITE OK: %d/%d guards went red." % (len(bad_g), len(guards)))
            return 0
        print("BITE FAILED: guards red %d/%d, controls red %d/%d." % (len(bad_g), len(guards),
                                                                      len(bad_c), len(controls)))
        return 1
    return 1 if (bad_g or bad_c) else 0


if __name__ == "__main__":
    sys.exit(main())
