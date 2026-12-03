#!/usr/bin/env python3
"""Does the policy read Huey, or does it read the duck beside him?

On 2026-10-05 the answer was the duck. `RunPolicy.obs()` fills the joint block of the observation
from the MuJoCo shadow's qpos/qvel, `huey_alive_board` overwrote gyro and gravity only, and so all
28 joint numbers the net read were simulated. The shadow obeys every command perfectly, so the loop
closed on itself: small command, shadow obeys, observation barely changes, small command. Measured
over 82 unbroken seconds with 1-5 counts of tracking error and nothing clipped, velstand's widest
leg command was a 28.5 degree knee bend with a 1.5 degree standard deviation.

This file is the guard. It runs without the bus, without the board and without MuJoCo.

    python3 sim/test_obs_from_body.py          # all green
    python3 sim/test_obs_from_body.py --bite   # break the helper on purpose; the guards must go red
"""
import argparse
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unoq_leg_real as UL        # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
NJ = 14
SHADOW = -7.0          # a value no measurement and no command in this file ever produces, so
                       # "the obs still holds the shadow" is detectable by eye in a failure line


def bitten_obs_from_body(obs, q_meas, qd_meas, home, nj, commanded=None):
    """The bug, written back in: leave the joint block alone and report success anyway."""
    return {"real": [i for i in range(nj) if not np.isnan(np.asarray(q_meas, float)[i])],
            "cmd": [], "shadow": []}


def fresh_obs():
    o = np.full(64, 0.0)
    o[UL.OBS_Q:UL.OBS_Q + NJ] = SHADOW
    o[UL.OBS_QD:UL.OBS_QD + NJ] = SHADOW
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bite", action="store_true")
    a = ap.parse_args()
    fn = bitten_obs_from_body if a.bite else UL.obs_from_body

    guards, controls = [], []

    def ck(name, ok, detail="", kind="guard"):
        (guards if kind == "guard" else controls).append((name, bool(ok), detail))

    home = np.linspace(0.1, 1.4, NJ)

    # ---- 1. a joint that answered must carry its MEASUREMENT, never the shadow ------------------
    q = home + 0.5                      # every joint measured half a radian off home
    qd = np.full(NJ, 0.25)
    obs = fresh_obs()
    src = fn(obs, q, qd, home, NJ)
    stuck = [i for i in range(NJ) if obs[UL.OBS_Q + i] == SHADOW]
    ck("no mapped joint is left holding the shadow's angle", not stuck,
       "joints still reading the shadow: %s" % stuck)
    stuck_d = [i for i in range(NJ) if obs[UL.OBS_QD + i] == SHADOW]
    ck("no mapped joint is left holding the shadow's velocity", not stuck_d,
       "joints still reading the shadow: %s" % stuck_d)
    wrong = [i for i in range(NJ) if abs(obs[UL.OBS_Q + i] - 0.5) > 1e-9]
    ck("the angle written is the measurement minus home", not wrong,
       "wrong at %s (got %s)" % (wrong, [round(float(obs[UL.OBS_Q + i]), 4) for i in wrong[:4]]))
    ck("every joint is reported as real", src["real"] == list(range(NJ)), str(src))

    # ---- 2. a joint that did NOT answer falls back to what we commanded ------------------------
    q2 = home + 0.5
    q2[3] = np.nan                       # the knee went quiet
    q2[9] = np.nan                       # and a joint with no servo in the map
    cmd = home + 0.2
    obs2 = fresh_obs()
    src2 = fn(obs2, q2, np.full(NJ, 0.25), home, NJ, commanded=cmd)
    ck("a quiet joint is not left on the shadow",
       obs2[UL.OBS_Q + 3] != SHADOW and obs2[UL.OBS_Q + 9] != SHADOW,
       "q[3]=%s q[9]=%s" % (obs2[UL.OBS_Q + 3], obs2[UL.OBS_Q + 9]))
    ck("a quiet joint carries the COMMANDED angle",
       abs(obs2[UL.OBS_Q + 3] - 0.2) < 1e-9 and abs(obs2[UL.OBS_Q + 9] - 0.2) < 1e-9,
       "q[3]=%.4f q[9]=%.4f, wanted 0.2" % (obs2[UL.OBS_Q + 3], obs2[UL.OBS_Q + 9]))
    ck("a quiet joint claims ZERO velocity, because none was measured",
       obs2[UL.OBS_QD + 3] == 0.0 and obs2[UL.OBS_QD + 9] == 0.0,
       "qd[3]=%s qd[9]=%s" % (obs2[UL.OBS_QD + 3], obs2[UL.OBS_QD + 9]))
    ck("the fallback joints are reported as cmd, not as real",
       src2["cmd"] == [3, 9] and 3 not in src2["real"] and 9 not in src2["real"], str(src2))

    # ---- 3. with no measurement AND no command, the shadow is kept and SAID ---------------------
    obs3 = fresh_obs()
    src3 = fn(obs3, np.full(NJ, np.nan), np.full(NJ, np.nan), home, NJ)
    ck("with nothing to go on the shadow is kept", obs3[UL.OBS_Q + 0] == SHADOW,
       "q[0]=%s" % obs3[UL.OBS_Q + 0], kind="control")
    ck("and every joint is REPORTED as shadow rather than counted as real",
       src3["shadow"] == list(range(NJ)) and src3["real"] == [], str(src3))

    # ---- 4. a measured joint with an unreadable SPEED keeps its angle ---------------------------
    obs4 = fresh_obs()
    src4 = fn(obs4, home + 0.5, np.full(NJ, np.nan), home, NJ)
    ck("an angle is still used when the speed is missing",
       obs4[UL.OBS_Q + 0] != SHADOW and obs4[UL.OBS_QD + 0] == 0.0,
       "q[0]=%s qd[0]=%s" % (obs4[UL.OBS_Q + 0], obs4[UL.OBS_QD + 0]))

    # ---- 4b. velocity is DIFFERENTIATED, because the speed register is unusable ------------------
    # Measured: the legs swung at up to 6.2 rad/s while the register reported 0.05, the error
    # ranging 99x to 142x with one servo flat at zero. A constant would be a unit bug; this is not.
    h0 = np.zeros(NJ)
    h1 = np.full(NJ, 0.1)                       # 0.1 rad in 0.02 s = 5 rad/s, a real leg speed
    qd = UL.derive_qd(h1, h0, 0.02)
    ck("velocity is derived from two positions, not read off the servo",
       np.allclose(qd, 5.0), "got %s" % qd[:3])
    ck("a joint that did not answer gets no velocity",
       np.isnan(UL.derive_qd(np.array([np.nan] * NJ), h0, 0.02)).all(), "", kind="control")
    ck("a position jump that could only be a misread is discarded, not passed on",
       np.isnan(UL.derive_qd(np.full(NJ, 100.0), h0, 0.02)).all(),
       "a 100 rad step in one tick came back as a velocity")
    # The two thresholds must differ. MAX_QD is the per-tick rate cap, so a single threshold there
    # throws away every legitimate full-speed tick -- which is what the first version did, and what
    # the board's dry selftest caught by no longer reaching BALANCE.
    fast = UL.derive_qd(np.full(NJ, 0.19), h0, 0.02)          # 9.5 rad/s: legal, at the rate cap
    ck("a joint moving at the motor's own top speed still reports a velocity",
       np.isfinite(fast).all() and np.abs(fast).max() > 9.0, "got %s" % fast[:3])
    ck("a velocity is clamped to what the motor can do, never reported above it",
       np.abs(UL.derive_qd(np.full(NJ, 0.4), h0, 0.02)).max() <= UL.MAX_QD + 1e-9,
       "reported faster than the motor turns")
    ck("no previous reading means no velocity", np.isnan(UL.derive_qd(h1, h0, None)).all(),
       "", kind="control")
    ck("huey_alive_board differentiates rather than trusting the register",
       "UL.derive_qd(" in open(os.path.join(HERE, "huey_alive_board.py")).read(),
       "it is feeding the net the speed register again", kind="control")

    # ---- 4c. the FAKE bus must be able to report motion at all ---------------------------------
    # Until 2026-10-05 FakeTransport._read had no entry for registers 58/59, so present speed came
    # back as a flat 0 for every fake servo on every tick -- `mem.get(a, 0)`. The dry selftest was
    # therefore telling the policy "nothing is moving", which is the exact defect found on the real
    # robot that day, reproduced inside the test built to catch it. Without these two checks, a
    # velocity path can be "tested" against a bus that is physically incapable of reporting one.
    ft = UL.FakeTransport([1], [1000], rtt_ms=0.0)
    sv = ft.s[1]
    sv.torque, sv.goal = 1, 3000.0
    sv.t -= 0.02                                  # pretend 20 ms passed, so the step is a tick's worth
    sv.advance()
    ck("a driven fake servo reports a non-zero PRESENT speed", abs(sv.vel) > 1.0,
       "the fake servo moved %.1f steps and reported vel %.3f" % (sv.pos - 1000.0, sv.vel))
    spd = UL.s16(*ft._read(sv, 58, 2))
    ck("present speed reaches the wire from registers 58/59, not a default zero",
       abs(spd) > 1.0 and abs(spd - sv.vel) <= 1.0,
       "register read %s while the servo moved at %.1f steps/s" % (spd, sv.vel))
    sv.torque = 0
    sv.t -= 0.02
    sv.advance()
    ck("a servo with torque off reports zero speed, because it is not being driven",
       sv.vel == 0.0 and UL.s16(*ft._read(sv, 58, 2)) == 0, "vel=%s" % sv.vel, kind="control")

    # ---- 5. the two loops still share the one path, and real is the DEFAULT ---------------------
    board = open(os.path.join(HERE, "huey_alive_board.py")).read()
    real = open(os.path.join(HERE, "unoq_leg_real.py")).read()
    ck("huey_alive_board calls the shared helper", "UL.obs_from_body(" in board,
       "it does not; it is reading the shadow again", kind="control")
    ck("unoq_leg_real calls the same helper", "obs_from_body(obs, qm, qdm" in real,
       "the two loops have drifted apart again", kind="control")
    ck("neither loop writes the obs joint block by hand any more",
       not re.search(r"obs\[(UL\.)?OBS_Q[:\]]", board + real.replace("obs[OBS_Q + i]", "")),
       "a second, unshared path exists", kind="control")
    ck("real joints are the DEFAULT and the shadow needs a flag",
       '"--obs-shadow", action="store_true"' in board,
       "the shadow is still on by default", kind="control")

    bad_g = [(n, d) for n, ok, d in guards if not ok]
    bad_c = [(n, d) for n, ok, d in controls if not ok]
    for n, ok, d in guards + controls:
        print("%-4s %s%s" % ("ok" if ok else "FAIL", n, "" if ok else "  -- " + d))
    print("\nguards %d/%d green, controls %d/%d green"
          % (len(guards) - len(bad_g), len(guards), len(controls) - len(bad_c), len(controls)))

    if a.bite:
        if bad_g and not bad_c:
            print("BITE OK: %d/%d guards went red with the bug put back, and every control stayed "
                  "green." % (len(bad_g), len(guards)))
            return 0
        print("BITE FAILED: guards red %d/%d, controls red %d/%d. A guard that does not go red "
              "when the bug is restored is not a guard." % (len(bad_g), len(guards),
                                                            len(bad_c), len(controls)))
        return 1
    return 1 if (bad_g or bad_c) else 0


if __name__ == "__main__":
    sys.exit(main())
