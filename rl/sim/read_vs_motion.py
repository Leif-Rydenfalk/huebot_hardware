"""Is it our WRITE TRAFFIC that costs us reads, or the motors actually MOVING?

Measured 2026-10-05: the policy reads 7.9 of 8 joints while Huey holds still and 1.5-2.5 while he
moves. Two explanations survived that day:

  (a) our own sync WRITE crowds our sync READ inside the tick
  (b) the motors turning cost the reads (noise, current, something physical)

They are separable, and this is the experiment that separates them, because BOTH phases send
exactly the same traffic -- one sync write plus one sync read, every tick, at the same rate and the
same torque cap. The ONLY difference is whether the goals change:

  frozen : every tick writes the SAME goal (where the joint already is) -> no movement
  moving : every tick writes a goal on a slow sweep                     -> movement

If reads stay high in `frozen` and collapse in `moving`, the write traffic is innocent and movement
is the cause. If reads collapse in BOTH, it is our own traffic and has nothing to do with the motors.

Not a policy run: no net, no IMU, no state machine. Just the bus.

    python3 sim/read_vs_motion.py --seconds 10 --cap 500
"""
import argparse, json, sys, time

sys.path.insert(0, "sim")
import unoq_leg_real as UL

AMPL = 200          # counts, about 17 deg -- small, and he is lying down
PERIOD = 2.0        # s per sweep cycle


def phase(bus, ids, home, seconds, moving, dt=UL.CTRL_DT):
    import math
    n_read, n_tick, t0 = 0, 0, time.perf_counter()
    per_id = {i: 0 for i in ids}
    while time.perf_counter() - t0 < seconds:
        t = time.perf_counter() - t0
        goals = {}
        for i in ids:
            g = home[i]
            if moving:
                g = int(home[i] + AMPL * math.sin(2 * math.pi * t / PERIOD))
            goals[i] = max(100, min(3995, int(g)))
        try:
            tel, _ = bus.tick(goals)
        except Exception:
            tel = {}
        got = [i for i in ids if tel.get(i)]
        for i in got:
            per_id[i] += 1
        n_read += len(got)
        n_tick += 1
        rest = dt - ((time.perf_counter() - t0) - t)
        if rest > 0:
            time.sleep(rest)
    return n_tick, (n_read / n_tick if n_tick else 0), per_id


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--cap", type=int, default=500)
    a = ap.parse_args()

    cal = UL.load_calib()
    UL.set_joints("all")
    lm = UL.LegMap(cal)
    ids = lm.ids
    tr = UL.DaemonTransport(cap=a.cap, who="read_vs_motion")
    bus = UL.LegBus(tr, ids)

    tel, _ = bus.tick()
    home = {i: (tel[i]["pos"] if tel.get(i) else 2048) for i in ids}
    missing = [i for i in ids if not tel.get(i)]
    if missing:
        print("note: no starting position for %s, parked at 2048" % missing)
    bus.torque(True)
    time.sleep(0.3)

    out = {}
    for moving in (False, True):
        name = "moving" if moving else "frozen"
        nt, avg, per_id = phase(bus, ids, home, a.seconds, moving)
        out[name] = {"ticks": nt, "joints_read_per_tick": round(avg, 2),
                     "per_id_pct": {str(i): round(100.0 * c / nt, 1) for i, c in per_id.items()}}
        print("%-7s %4d ticks  %.2f of %d joints read per tick" % (name, nt, avg, len(ids)))
        time.sleep(1.0)

    # leave him where he started, then let go
    bus.tick(home)
    time.sleep(0.3)
    bus.torque(False)

    print("\n" + json.dumps(out, indent=1))
    f, m = out["frozen"]["joints_read_per_tick"], out["moving"]["joints_read_per_tick"]
    print("\nSAME traffic both phases; only the goals changed.")
    if f > m + 1.0:
        print("VERDICT: movement costs the reads. Our write traffic is NOT the cause "
              "(frozen %.2f vs moving %.2f)." % (f, m))
    elif m > f - 1.0 and f < len(ids) * 0.7:
        print("VERDICT: reads are low even FROZEN, so this is our own traffic, not the motors "
              "(frozen %.2f vs moving %.2f)." % (f, m))
    else:
        print("VERDICT: CANNOT DETERMINE from these two numbers (frozen %.2f, moving %.2f)." % (f, m))


main()
