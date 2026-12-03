"""soft_leg.py -- the left leg as a soft muscle that feels touch. Runs ON the UNO Q.

Leif 18:48: "make it so it senses my touch and gives me real time feedback. so it doesnt just go and it should
simulate softness and real muscle".

Per joint, 50 Hz:
  * softness: the servo's RAM torque limit (register 48) is lowered (default 280 of 1000), so a hand can move it;
    restored to 1000 at exit (and it resets at power-off anyway).
  * muscle: goal = rest + spring/damper in software. While a hand pushes the joint off its goal, the goal follows the
    hand (admittance, FOLLOW per tick); with no push the goal relaxes back to rest (RELAX per tick, ~1.5 s).
  * touch: a joint is "touched" when |measured - goal| > TOUCH_COUNTS or |load| > TOUCH_LOAD; one JSON line per
    tick on stdout (10 Hz) with angle, push and load per joint, plus an event line when a touch starts and ends.
Stops on: STOP file, Ctrl-C, any servo >= 55 C, or --seconds. Torque off at the end, read back.
    PYTHONPATH=py python3 -u soft_leg.py [--seconds 600] [--soft 280] [--pose stand|zero]
Signed: foreman/microduck-assembly.8, 2026-10-03.
"""
import argparse, json, math, os, signal, sys, time
sys.path.insert(0, "sim"); argv, sys.argv = sys.argv, ["x"]
import unoq_leg_real as u   # noqa: E402
sys.argv = argv
from common import DEFAULT_POSE   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--seconds", type=float, default=600)
ap.add_argument("--soft", type=int, default=280, help="torque limit 0..1000 while soft (1000 = stock)")
ap.add_argument("--pose", choices=["stand", "zero"], default="stand")
args = ap.parse_args()

TOUCH_COUNTS, TOUCH_LOAD = 25, 250       # ~2.2 deg off goal, or servo load reading
FOLLOW, RELAX = 0.25, 0.04               # per 20 ms tick: follow the hand / relax back to rest
NAMES = {22: "hip", 23: "knee", 24: "ankle"}

cal = u.load_calib()
lm = u.LegMap(cal)
tr = u.RouterTransport(); tr.probe_echo(lm.ids[0])
bus = u.LegBus(tr, lm.ids)
q_rest = DEFAULT_POSE[:5].astype(float) if args.pose == "stand" else [0.0] * 5
rest = lm.to_counts(q_rest)
stopfile = os.path.join(u.ROOT, "STOP")
if os.path.exists(stopfile):
    os.remove(stopfile)
stop = {"why": None}
signal.signal(signal.SIGINT, lambda *_: stop.update(why="Ctrl-C"))
signal.signal(signal.SIGTERM, lambda *_: stop.update(why="SIGTERM"))

def out(obj):
    print(json.dumps(obj), flush=True)

tel, _ = bus.tick(fast=False)
goal = {i: tel[i]["pos"] for i in lm.ids}
for i in lm.ids:
    bus.write_reg(i, 42, [goal[i] & 0xFF, goal[i] >> 8])
    bus.write_reg(i, 48, [args.soft & 0xFF, args.soft >> 8])
bus.torque(True)
out({"event": "start", "soft": args.soft, "pose": args.pose, "rest": rest})
touched = {i: False for i in lm.ids}
t0 = time.perf_counter(); k = 0
ramp = 2.5                                   # s: glide from where it is to the rest pose
start = dict(goal)
while time.perf_counter() - t0 < args.seconds and not stop["why"]:
    t = time.perf_counter() - t0
    tel, _ = bus.tick(goal, speed=1200 if k == 0 else None)
    if os.path.exists(stopfile):
        stop["why"] = "STOP file"
    state = {}
    for i in lm.ids:
        v = tel.get(i)
        if not v:
            continue
        if t < ramp:                         # gentle glide to the rest pose first
            a = t / ramp
            goal[i] = int(round(start[i] + a * (rest[i] - start[i])))
            continue
        push = v["pos"] - goal[i]
        load = v.get("load") or 0
        is_touch = abs(push) > TOUCH_COUNTS or abs(load) > TOUCH_LOAD
        if is_touch:
            goal[i] = int(round(goal[i] + FOLLOW * push))          # give way: the goal follows the hand
        else:
            goal[i] = int(round(goal[i] + RELAX * (rest[i] - goal[i])))   # muscle relaxes back to rest
        if is_touch != touched[i]:
            touched[i] = is_touch
            out({"event": "touch" if is_touch else "release", "joint": NAMES.get(i, i), "t": round(t, 2),
                 "deg_from_rest": round((v["pos"] - rest[i]) * 360 / 4096, 1)})
        state[NAMES.get(i, i)] = {"deg": round((v["pos"] - rest[i]) * 360 / 4096, 1),
                                  "push_deg": round(push * 360 / 4096, 1), "touch": is_touch,
                                  "temp": v.get("temp"), "volt": v.get("volt")}
        if v.get("temp") is not None and v["temp"] >= 55:
            stop["why"] = "servo %s at %d C" % (NAMES.get(i, i), v["temp"])
    if k % 5 == 0 and state:
        out({"t": round(t, 2), "joints": state})
    k += 1
    u._sleep_to(t0 + k * u.CTRL_DT)
for i in lm.ids:
    bus.write_reg(i, 48, [1000 & 0xFF, 1000 >> 8])
out({"event": "end", "why": stop["why"] or "time", "torque_off": bus.torque_off_verified()})
