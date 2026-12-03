"""Does the silence stop blame the right thing: one servo, or the bus?

Measured 2026-10-05 (run noise60b): the run died saying "servo 120 has not answered for 1.0 s while
the others did". The others had NOT. In the second before the stop, the bus returned 1 or 2 joints of
8 on every tick; six servos were equally unread and max() picked one. Minutes later, at rest, all 16
servos answered 39-40 of 40 reads at 33-38 C. The servo was never the problem.

    python3 sim/test_silence_blame.py          # all green
    python3 sim/test_silence_blame.py --bite   # restore the old blame-one-servo rule; guards go red
"""
import argparse, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unoq_leg_real as UL        # noqa: E402

IDS = [120, 21, 22, 23, 24, 121, 11, 14]


def run(answering, ticks, dark_s=1.0, quiet_s=60.0):
    """Feed `ticks` ticks where only `answering` reply. -> (why, kind)"""
    s = UL.Silence(IDS, dark_s=dark_s, quiet_s=quiet_s)
    why = kind = None
    for _ in range(ticks):
        tel = {i: ({"pos": 1000} if i in answering else None) for i in IDS}
        why, kind = s.update(tel, temp_max=35)
        if why:
            break
    return why, kind


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bite", action="store_true")
    a = ap.parse_args()
    if a.bite:
        # the old rule: name the worst servo, whatever the rest of the bus is doing
        def patched(self, tel, temp_max=None):
            if temp_max is not None:
                self.last_temp = temp_max
            if not [i for i in self.ids if tel.get(i)]:
                return (None, None)
            for i in self.ids:
                self.dark[i] = 0 if tel.get(i) else self.dark[i] + 1
            worst = max(self.ids, key=lambda k: self.dark[k])
            if self.dark[worst] >= self.dark_ticks:
                return ("servo %d has not answered while the others did" % worst, "dark")
            return (None, None)
        UL.Silence.update = patched

    guards, controls = [], []

    def ck(name, ok, detail="", kind="guard"):
        (guards if kind == "guard" else controls).append((name, bool(ok), detail))

    # ---- 1. the measured case: only 121 (and sometimes 11) answers -----------------------------
    why, kind = run({121}, 120)
    ck("starvation is not blamed on one servo", why is not None and "starving" in why,
       "said: %s" % why)
    ck("and it is reported as a CONTACT loss, so Huey keeps his pose instead of dropping",
       kind == "contact", "kind=%s" % kind)
    ck("the message says how many servos went unread", why is not None and "7 of 8" in why,
       "said: %s" % why)

    # ---- 2. a real single-servo fault must STILL be named --------------------------------------
    why2, kind2 = run(set(IDS) - {23}, 120)
    ck("one silent servo on a healthy bus is still named",
       why2 is not None and "servo 23" in why2 and "starving" not in why2, "said: %s" % why2)
    ck("and that one is kind 'dark', which lets go, because the robot may be in trouble",
       kind2 == "dark", "kind=%s" % kind2)

    # ---- 3. the boundary: half the bus is not a majority ---------------------------------------
    why3, _ = run(set(IDS) - {23, 24, 11, 14}, 120)        # 4 of 8 dark
    ck("exactly half the bus dark is NOT called starvation (it needs a majority)",
       why3 is not None and "starving" not in why3, "said: %s" % why3)
    why4, _ = run(set(IDS) - {23, 24, 11, 14, 22}, 120)    # 5 of 8 dark
    ck("five of eight IS called starvation", why4 is not None and "starving" in why4,
       "said: %s" % why4)

    # ---- controls -------------------------------------------------------------------------------
    why5, kind5 = run(set(), 120, quiet_s=1.0)   # the bus-wide budget is its own clock
    ck("a totally silent bus is still the bus, not a servo",
       why5 is not None and "no servo answered at all" in why5 and kind5 == "contact",
       "said: %s / %s" % (why5, kind5), kind="control")
    why6, _ = run(set(IDS), 200)
    ck("a healthy bus stops nothing", why6 is None, "said: %s" % why6, kind="control")

    bad_g = [(n, d) for n, ok, d in guards if not ok]
    bad_c = [(n, d) for n, ok, d in controls if not ok]
    for n, ok, d in guards + controls:
        print("%-4s %s%s" % ("ok" if ok else "FAIL", n, "" if ok else "  -- " + d))
    print("\nguards %d/%d green, controls %d/%d green"
          % (len(guards) - len(bad_g), len(guards), len(controls) - len(bad_c), len(controls)))
    if a.bite:
        if bad_g:
            print("BITE OK: %d/%d guards went red with the old rule restored." % (len(bad_g), len(guards)))
            return 0
        print("BITE FAILED: the old rule changed nothing, so these guards guard nothing.")
        return 1
    return 1 if (bad_g or bad_c) else 0


sys.exit(main())
