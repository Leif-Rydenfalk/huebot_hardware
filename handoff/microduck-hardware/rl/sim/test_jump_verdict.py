#!/usr/bin/env python3
"""test_jump_verdict.py -- a read that jumps is a question, and the NEXT read answers it.

The rule being tested, from LegBus.judge():

    a jump bigger than JUMP_MAX is never trusted on its own, and it is never a verdict on its own
      -> the next good read lands NEAR the jumped-to value : the limb really moved (gravity), carry on
      -> the next good read SNAPS BACK towards the old one : the read was corrupt, count it
    the run stops only when confirmed corrupt reads pass --ghost-max

Why it matters: the old rule latched the FIRST jump and stopped the run with torque off, which fired
hardest exactly when the robot was finally moving. roulade died 0.47 s in at 02:57:40 on "read jump
id 24 1492 -> 1061", a left ankle dropping 431 counts, while velstand had run a full 30 s ten minutes
earlier on identical settings.

    python3 sim/test_jump_verdict.py          # expect 11/11, exit 0
    python3 sim/test_jump_verdict.py --bite   # every guard must go red; the controls must not

Signed: foreman/microduck-assembly.34.9.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unoq_leg_real as UL  # noqa: E402

# Three kinds of check, kept apart on purpose, because the first bite run showed why.
#
# CONTROLS assert the ordinary path still works and MUST survive --bite.
# SHARED assert behaviour BOTH rules have. They are worth keeping and they cannot go red under the
#   bite, so counting them as guards would have claimed a mutation score this test has not earned.
#   The first run of this file called six of them guards and the bite correctly refused the result.
# Everything else is a new-rule guard and must go red, or it is not testing tonight's change.
CONTROLS = {"an ordinary small move is accepted"}
SHARED = {"a jump is withheld from the policy on the tick it arrives",
          "a snap-back is counted as corrupt",
          "the read after a corrupt one is accepted",
          "corruption past the budget stops the run",
          "the jumped-to value never reaches the policy",
          "the question is answered by the next read that arrives",
          # These two fire under the LIFETIME budget as well as the windowed one, so --bite cannot
          # separate them: a bus corrupting 13 or 20 reads quickly blows either budget. The guard
          # that actually tests the window is "one corrupt read a second survives a minute", which
          # the lifetime budget fails at second twelve. Kept because they are the positive half --
          # a rate rule that stopped catching fast corruption would be worse than what it replaced.
          "twenty corrupt reads in a second is a fault",
          "thirteen corrupt reads in one window is still a fault"}


def bus(ghost_max=12, window_s=5.0):
    import collections
    b = UL.LegBus.__new__(UL.LegBus)
    b.tr, b.ids = None, [24]
    b.last, b.pending = {}, {}
    b.ghosts = b.fast = 0
    b.n_ticks = 0
    b.ghost_max = ghost_max
    b.ghost_window_s = window_s
    b.ghost_ticks = collections.deque()
    b.jump = None
    return b


def p(n):
    return {"pos": n, "volt": 6.8, "temp": 35, "load": 0}


def bitten(self, i, t):
    """The rule as it was before tonight: the first jump is a verdict and the run is over."""
    if t and i in self.last and abs(t["pos"] - self.last[i]) > self.JUMP_MAX:
        self.ghosts += 1
        self.jump = self.jump or (i, self.last[i], t["pos"])
        t = None
    if t:
        self.last[i] = t["pos"]
    return t


def main():
    bite = "--bite" in sys.argv
    if bite:
        UL.LegBus.judge = bitten

    out, checks = [], []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    # --- the normal path still works -------------------------------------------------------------
    b = bus()
    b.judge(24, p(1000))
    got = b.judge(24, p(1050))
    ck("an ordinary small move is accepted", got is not None and b.last[24] == 1050 and b.jump is None,
       "got=%s last=%s jump=%s" % (got is not None, b.last.get(24), b.jump))

    # --- a real fall: the next read agrees --------------------------------------------------------
    b = bus()
    b.judge(24, p(1492))
    held = b.judge(24, p(1061))                      # 431 counts: the ankle dropping, the real case
    ck("a jump is withheld from the policy on the tick it arrives", held is None, "got %s" % held)
    ck("a jump is remembered as a question, not a verdict", 24 in b.pending and b.jump is None,
       "pending=%s jump=%s" % (bool(b.pending), b.jump))
    got = b.judge(24, p(1055))                       # it stayed there: the limb really moved
    ck("a limb that really fell is accepted on the next read",
       got is not None and b.last[24] == 1055 and b.fast == 1 and b.ghosts == 0,
       "fast=%d ghosts=%d last=%s" % (b.fast, b.ghosts, b.last.get(24)))
    ck("a real fall does not stop the run", b.jump is None, "jump=%s" % (b.jump,))

    # --- a corrupt read: the next read snaps back -------------------------------------------------
    b = bus()
    b.judge(24, p(1492))
    b.judge(24, p(60))                               # a garbled frame
    got = b.judge(24, p(1495))                       # back where it was: that value was corrupt
    ck("a snap-back is counted as corrupt", b.ghosts == 1 and b.fast == 0,
       "ghosts=%d fast=%d" % (b.ghosts, b.fast))
    ck("the read after a corrupt one is accepted", got is not None and b.last[24] == 1495,
       "got=%s last=%s" % (got is not None, b.last.get(24)))
    ck("one corrupt read does not stop the run", b.jump is None, "jump=%s" % (b.jump,))

    # --- a bus that corrupts constantly IS a fault ------------------------------------------------
    b = bus(ghost_max=3)
    for _ in range(10):
        b.last[24] = 1492
        b.pending.clear()
        b.judge(24, p(1492))
        b.judge(24, p(60))
        b.judge(24, p(1492))
    ck("corruption past the budget stops the run", b.jump is not None and b.ghosts > 3,
       "ghosts=%d budget=3 jump=%s" % (b.ghosts, b.jump))

    # ...and a budget that has NOT been spent must leave the run alive. This is the half the old rule
    # cannot pass, which is what makes the budget mean anything at all.
    b = bus(ghost_max=3)
    for _ in range(3):
        b.last[24] = 1492
        b.pending.clear()
        b.judge(24, p(1492))
        b.judge(24, p(60))
        b.judge(24, p(1492))
    ck("corruption inside the budget leaves the run alive", b.ghosts == 3 and b.jump is None,
       "ghosts=%d jump=%s" % (b.ghosts, b.jump))

    # --- the budget is a RATE, not a countdown -----------------------------------------------------
    # Measured 2026-10-05 04:29: aliveleif6 ran 13.12 s on hardware and ended on "13 corrupt reads,
    # over the budget of 12" -- about one per second, on a bus that was otherwise working and with
    # the robot still being driven. A cumulative budget on a loop meant to run forever is a
    # countdown, not a fault detector: any non-zero corruption rate exhausts it, so the run length
    # ends up set by the budget rather than by anything about the robot.
    s = bus(ghost_max=12, window_s=5.0)
    for k in range(60 * 50):                     # 60 s at 50 Hz, one corrupt read per second
        s.n_ticks = k
        if k % 50 == 0:
            s.last[24] = 1492
            s.pending.clear()
            s.judge(24, p(1492))
            s.judge(24, p(60))
            s.judge(24, p(1492))
        else:
            s.judge(24, p(1492))
    ck("one corrupt read a second survives a minute", s.jump is None and s.ghosts >= 50,
       "ghosts=%d jump=%s" % (s.ghosts, s.jump))

    s = bus(ghost_max=12, window_s=5.0)
    for k in range(50):                          # 20 corrupt reads inside one second: a broken bus
        s.n_ticks = k
        s.last[24] = 1492
        s.pending.clear()
        s.judge(24, p(1492))
        s.judge(24, p(60))
        s.judge(24, p(1492))
    ck("twenty corrupt reads in a second is a fault", s.jump is not None,
       "ghosts=%d jump=%s" % (s.ghosts, s.jump))

    s = bus(ghost_max=12, window_s=5.0)
    for k in range(13):                          # 13 in a row, which the OLD lifetime budget caught
        s.n_ticks = k
        s.last[24] = 1492
        s.pending.clear()
        s.judge(24, p(1492))
        s.judge(24, p(60))
        s.judge(24, p(1492))
    ck("thirteen corrupt reads in one window is still a fault", s.jump is not None,
       "ghosts=%d jump=%s" % (s.ghosts, s.jump))

    # --- the jumped-to value is never handed to the policy, in either case -------------------------
    b = bus()
    b.judge(24, p(1492))
    ck("the jumped-to value never reaches the policy", b.judge(24, p(60)) is None and b.last[24] == 1492,
       "last=%s" % b.last.get(24))

    # --- a missing read does not resolve a pending question ---------------------------------------
    b = bus()
    b.judge(24, p(1492))
    b.judge(24, p(60))
    b.judge(24, None)                                # servo did not answer this tick
    ck("a missed reply leaves the question open", 24 in b.pending and b.ghosts == 0 and b.fast == 0,
       "pending=%s ghosts=%d fast=%d" % (bool(b.pending), b.ghosts, b.fast))
    got = b.judge(24, p(1490))
    ck("the question is answered by the next read that arrives", b.ghosts == 1 and got is not None,
       "ghosts=%d got=%s" % (b.ghosts, got is not None))

    # --- report -----------------------------------------------------------------------------------
    npass = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        out.append("%-4s %s%s" % ("ok" if ok else "FAIL", name, "" if ok else "   <- " + detail))
    print("\n".join(out))
    print("\n%d/%d" % (npass, len(checks)))

    if bite:
        guards = [(n, ok) for n, ok, _ in checks if n not in CONTROLS and n not in SHARED]
        red = sum(1 for _, ok in guards if not ok)
        ctl_ok = sum(1 for n, ok, _ in checks if n in CONTROLS and ok)
        print("bite: %d of %d new-rule guards went red; %d positive control(s) still pass, as they "
              "must; %d shared-behaviour check(s) are not counted, because the old rule passes them "
              "too and claiming them would inflate this number"
              % (red, len(guards), ctl_ok, len(SHARED)))
        if red != len(guards):
            print("A guard that survives the old rule is not testing the new one. Still green: %s"
                  % [n for n, ok in guards if ok])
            return 1
        if ctl_ok != len(CONTROLS):
            print("A positive control went red under the bite, so it was never a control.")
            return 1
        return 0
    return 0 if npass == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
