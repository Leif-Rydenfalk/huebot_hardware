"""Find a servo's mechanical stops BY DRIVING IT, slowly, and reading where it stops moving.

Why not the EEPROM: regs 9/11 are the limits someone WROTE, not where the joint actually stops.
For 112 they disagree with reality -- its count_at_default_pose (3721) sits outside its own recorded
range [68, 2499], which is how the frame offset was noticed in the first place.

Safety, because a servo held against its stop is a heater (the calib says so for 121):
  - torque cap is low and settable, default 300 of 1000
  - the goal is walked in SMALL steps, and the moment the joint stops following, that is the stop
  - temperature is read every step and the sweep aborts over TEMP_STOP
  - the joint is left back at the middle of what was found, never parked on a stop
"""
import argparse, json, sys, time
sys.path.insert(0, "sim")
import unoq_leg_real as UL

TEMP_STOP = 50
STEP = 25            # counts per step
SETTLE = 0.12        # s to let it move
STUCK_COUNTS = 6     # moved less than this = it is against something
STUCK_N = 3          # that many steps in a row


def sweep(bus, sid, start, direction, lo=0, hi=4095):
    goal, last, stuck, hit = start, start, 0, None
    while 0 <= goal <= 4095:
        goal += direction * STEP
        goal = max(lo, min(hi, goal))
        bus.write_reg(sid, 42, [goal & 0xFF, goal >> 8])
        time.sleep(SETTLE)
        d = bus.read_reg(sid, 56, 2)
        if d is None:
            continue
        pos = d[0] | d[1] << 8
        t = bus.read_reg(sid, 63, 1)
        if t and t[0] >= TEMP_STOP:
            print("  ABORT: %d C" % t[0]); return None, pos
        moved = abs(pos - last)
        print("  goal %4d  pos %4d  moved %3d %s" % (goal, pos, moved, "C" if t else ""))
        if moved < STUCK_COUNTS:
            stuck += 1
            if stuck >= STUCK_N:
                hit = pos; break
        else:
            stuck = 0
        last = pos
        if goal in (lo, hi):
            hit = pos; break
    return hit, last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="+", type=int)
    ap.add_argument("--cap", type=int, default=300)
    a = ap.parse_args()
    tr = UL.DaemonTransport(cap=a.cap, who="find_stops")
    bus = UL.LegBus(tr, a.ids)
    out = {}
    for sid in a.ids:
        d = bus.read_reg(sid, 56, 2)
        here = d[0] | d[1] << 8
        print("\nid %d starts at %d, cap %d" % (sid, here, a.cap))
        bus.torque(True)
        print(" sweeping DOWN")
        lo_hit, _ = sweep(bus, sid, here, -1)
        print(" sweeping UP")
        d = bus.read_reg(sid, 56, 2); here2 = d[0] | d[1] << 8
        hi_hit, _ = sweep(bus, sid, here2, +1)
        out[sid] = {"low_stop": lo_hit, "high_stop": hi_hit,
                    "span": (hi_hit - lo_hit) if (lo_hit is not None and hi_hit is not None) else None}
        if lo_hit is not None and hi_hit is not None:
            mid = (lo_hit + hi_hit) // 2
            bus.write_reg(sid, 42, [mid & 0xFF, mid >> 8]); time.sleep(0.4)
        bus.torque(False)
        print(" id %d -> %s" % (sid, out[sid]))
    print("\n" + json.dumps(out, indent=1))


main()
