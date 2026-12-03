#!/usr/bin/env python3
"""Tests for hold_last_pose: a run that ends cleanly pins the pose instead of dropping the robot.

Leif 2026-10-05 02:22, watching Huey on the floor: "Why is it just passing out again?" Some of those
were daemon timeouts. The rest were the normal ending -- the stages finished, the runner torqued off,
and on camera a robot going limp because it succeeded looks exactly like a robot going limp because
it failed.

What has to be true, and what each test here breaks on purpose (run with --bite):
  1. a clean end holds, and the hold is READ BACK off the servos, not merely written;
  2. a servo that does not read back torque on is reported NOT VERIFIED and the caller goes limp;
  3. one joint that will not say where it is refuses the whole hold -- pinning some and dropping the
     rest puts the robot's weight through whatever is left;
  4. the goal written is where the joint IS, to the raw 16-bit word, so nothing jumps at the pin;
  5. the hold cap is what is written to reg 48, clamped into 20..1000, not the run's cap.

    python3 sim/test_hold_last_pose.py
    python3 sim/test_hold_last_pose.py --bite      # break all five, every test must go red

Signed: foreman/microduck-assembly.34.9.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unoq_leg_real as U  # noqa: E402

BITE = "--bite" in sys.argv


class FakeBus:
    """Just enough bus to answer the three questions hold_last_pose asks."""

    def __init__(self, ids, pos=None, torque_after=1, silent=()):
        self.ids = list(ids)
        self.pos = dict(pos or {i: 1000 + i for i in ids})
        self.torque_after = torque_after
        self.silent = set(silent)          # ids that never report a position
        self.reg48 = {}
        self.goals = None
        self.ticks = 0

    def tick(self, goals=None, speed=None, fast=True):
        self.ticks += 1
        if goals is not None:
            self.goals = dict(goals)
        return {i: (None if i in self.silent else {"pos": self.pos[i]}) for i in self.ids}, 1.0

    def write_reg(self, sid, addr, data):
        if addr == 48:
            self.reg48[sid] = data[0] | (data[1] << 8)
        return None

    def read_reg(self, sid, addr, n):
        if addr == 40:
            t = self.torque_after
            return None if t is None else [t if not callable(t) else t(sid)]
        return None


def bitten(bus, ids, cap):
    """hold_last_pose with all five guards removed, one per test above.

    This is what the function would be if somebody wrote it the obvious way: write the torque limit,
    write the goals, say it is holding. No read-back, so a servo that never took the torque reports
    VERIFIED. No refusal, so a joint that did not answer is silently left out and the rest take the
    weight. The run's cap instead of the hold cap, unclamped. The position used raw, so a negative
    word past a turn boundary goes out as a goal.
    """
    tel, _ = bus.tick()
    here = {i: tel[i]["pos"] for i in ids if tel.get(i)}
    for i in here:
        bus.write_reg(i, 48, [cap & 0xFF, (cap >> 8) & 0xFF])
    bus.tick(goals=here)
    return True, [{"what": "holding last pose VERIFIED", "why": "stages done", "cap": cap,
                   "pose": {str(i): here[i] for i in sorted(here)}}]


if BITE:
    U.hold_last_pose = bitten


# Two of these are positive controls, not guards: they assert the function does its job at all, so a
# version with every guard removed still passes them. Saying that out loud is the point -- a bite run
# that claimed 9 of 9 went red would be counting the controls as guards.
CONTROLS = {"a clean end holds and reads back VERIFIED",
            "the hold cap is written to reg 48 on every joint"}


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else "   " + str(detail)))
    return (name, bool(cond))



# The should_hold() rule is a DIFFERENT rule from hold_last_pose(), and --bite only replaces
# hold_last_pose. These checks therefore cannot go red under the bite, so they are named here and
# excluded from the guard count rather than counted -- counting them would claim a mutation score
# this file has not earned. (Same reasoning as SHARED in sim/test_jump_verdict.py.)
OTHER_RULE = {"a clean end holds",
              "losing the daemon holds, because nothing is wrong with the robot",
              "a heat stop lets go",
              "a voltage stop lets go",
              "a STOP file lets go",
              "--end off never holds, whatever happened",
              # The bitten hold_last_pose makes fewer than six bus calls, so it never reaches the
              # read-back and never raises there -- it passes this one by not getting that far.
              # Its sibling, "reports it could not hold", does go red and is the real guard. Said
              # out loud rather than quietly counted, because a bite score is only worth what its
              # classification is worth.
              "a bus that dies at the read-back does not raise"}


def should_hold_checks():
    """Which endings keep the pose. One line in run_loop decides whether a run ends with Huey in a
    pose or face down on the concrete, so the rule is read here on its own."""
    sh = U.should_hold
    return [
        check("a clean end holds", sh("hold", {"why": None}) is True),
        check("losing the daemon holds, because nothing is wrong with the robot",
              sh("hold", {"why": "lost contact with the daemon: 504", "kind": "contact"}) is True),
        # A bug in our own code says nothing about the robot. Measured 2026-10-05: a %5.1f on a
        # tilt of None in a PROGRESS LINE raised TypeError 0.18 s from a clean 20 s finish, the
        # exception escaped past the ending block, and Huey went limp for a format string.
        check("a bug in our code holds, because nothing is wrong with the robot",
              sh("hold", {"why": "the run hit a bug: TypeError(...)", "kind": "code"}) is True),
        check("a heat stop lets go EVEN IF it arrived as an exception",
              sh("hold", {"why": "servo at 56 C", "kind": "heat"}) is False),
        check("a heat stop lets go", sh("hold", {"why": "servo at 56 C"}) is False),
        check("a voltage stop lets go", sh("hold", {"why": "voltage 4.1 V < 4.5 V"}) is False),
        check("a STOP file lets go", sh("hold", {"why": "STOP file"}) is False),
        check("--end off never holds, whatever happened",
              sh("off", {"why": None}) is False and sh("off", {"why": "x", "kind": "contact"}) is False
              and sh("off", {"why": "x", "kind": "code"}) is False),
    ]


def main():
    ids = [22, 23, 24]
    ok = []

    # 1 -- a clean end holds, and says VERIFIED
    bus = FakeBus(ids)
    held, evs = U.hold_last_pose(bus, ids, 400)
    ok.append(check("a clean end holds and reads back VERIFIED",
                    held and evs[-1]["what"] == "holding last pose VERIFIED", evs))

    # 2 -- a servo that does not read back torque on is NOT a hold
    bus = FakeBus(ids, torque_after=0)
    held, evs = U.hold_last_pose(bus, ids, 400)
    ok.append(check("torque that does not read back is NOT VERIFIED and goes limp",
                    (not held) and evs[0]["what"] == "holding last pose NOT VERIFIED"
                    and any("going limp" in e["what"] for e in evs), evs))

    # 2b -- one of three not holding is still not a hold
    bus = FakeBus(ids, torque_after=lambda sid: 0 if sid == 23 else 1)
    held, evs = U.hold_last_pose(bus, ids, 400)
    ok.append(check("one joint of three not holding fails the whole hold",
                    not held, evs))

    # 3 -- a joint that will not say where it is refuses the hold, and NOTHING is written
    bus = FakeBus(ids, silent=[24])
    held, evs = U.hold_last_pose(bus, ids, 400)
    ok.append(check("a silent joint refuses the hold and writes no torque limit",
                    (not held) and evs[0]["what"] == "hold refused" and bus.reg48 == {}
                    and bus.goals is None, (evs, bus.reg48, bus.goals)))
    ok.append(check("the refusal names which joint did not answer",
                    (not held) and evs[0].get("missing") == [24], evs))

    # 4 -- the goal is the raw word the servo reported, including past a turn boundary where the
    #      daemon's s16() hands back a NEGATIVE position
    bus = FakeBus(ids, pos={22: 1234, 23: -3, 24: 4095})
    held, evs = U.hold_last_pose(bus, ids, 400)
    # The expectation here USED to be 0xFFFD, and that was the bug written into the test. 0xFFFD is
    # TWO'S COMPLEMENT; this firmware encodes a position sign-magnitude, sign in bit 15, so -3 goes
    # on the wire as 0x8003 = 32771. Checked both directions just now: s16(smag16(-3)) == -3, while
    # s16(0xFFFD) == -32765, which is where a joint pinned with the old mask would have been told to
    # go. Measured on servo 112 on 2026-10-05, and on reg 31 by .34.5 the same night.
    ok.append(check("the pinned goal is exactly where the joint is, in the firmware's sign-magnitude",
                    bus.goals == {22: 1234, 23: U.smag16(-3), 24: 4095}
                    and bus.goals[23] == 0x8003, bus.goals))

    # 5 -- the hold cap, not the run's cap, and clamped into the register's range
    bus = FakeBus(ids)
    U.hold_last_pose(bus, ids, 250)
    ok.append(check("the hold cap is written to reg 48 on every joint",
                    bus.reg48 == {i: 250 for i in ids}, bus.reg48))
    bus = FakeBus(ids)
    U.hold_last_pose(bus, ids, 9999)
    ok.append(check("a hold cap above the register's range is clamped to 1000",
                    bus.reg48 == {i: 1000 for i in ids}, bus.reg48))
    bus = FakeBus(ids)
    U.hold_last_pose(bus, ids, 0)
    ok.append(check("a hold cap of zero is raised to 20, because a hold at no torque is not a hold",
                    bus.reg48 == {i: 20 for i in ids}, bus.reg48))

    # --- a bus that raises must not take the process with it ---------------------------------
    # Measured 2026-10-05 04:21: a live run reached its teardown during a stall and
    # hold_last_pose died on its OWN first bus.tick(), traceback out of the process and the robot
    # dropped. Two earlier fixes that night had wrapped the CALL SITES -- run_loop in 3ca34814 and
    # huey_alive_board in 817f3c53 -- and the function still did not wrap itself, so a third
    # caller was all it took. Every bus call inside it can raise, so all three are probed.
    class Raising:
        """A bus that answers normally until the Nth call, then fails the way the daemon fails."""

        def __init__(self, at):
            self.at, self.n = at, 0

        def _boom(self):
            self.n += 1
            if self.n >= self.at:
                raise RuntimeError("daemon refused the batch: no reply: TimeoutError('timed out')")

        def tick(self, goals=None, speed=None):
            self._boom()
            return {i: {"pos": 1000, "volt": 6.6, "temp": 35, "load": 0} for i in ids}, 1.0

        def write_reg(self, i, reg, data):
            self._boom()

        def read_reg(self, i, reg, n):
            self._boom()
            return [1]

    for at, where in ((1, "the first read"), (2, "the torque-limit write"), (6, "the read-back")):
        raised, held, evs = False, None, [{}]
        try:
            held, evs = U.hold_last_pose(Raising(at), ids, 400)
        except Exception:                       # noqa: BLE001
            raised = True
        ok.append(check("a bus that dies at %s does not raise" % where, not raised))
        ok.append(check("a bus that dies at %s reports it could not hold" % where,
                        not raised and held is False
                        and evs[0].get("what") == "hold could not be attempted",
                        evs[0]))

    ok.extend(should_hold_checks())

    n = sum(c for _, c in ok)
    print("\n%d/%d" % (n, len(ok)))
    if BITE:
        guards = [(k, c) for k, c in ok if k not in CONTROLS and k not in OTHER_RULE]
        survived = [k for k, c in guards if c]
        controls_ok = all(c for k, c in ok if k in CONTROLS)
        print("--bite: %d of %d guards went red; %d positive control(s) still pass, as they must."
              % (len(guards) - len(survived), len(guards), len(ok) - len(guards)))
        if survived:
            print("  these guards did NOT go red, so they are decoration: %s" % survived)
        return 0 if not survived and controls_ok else 1
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
