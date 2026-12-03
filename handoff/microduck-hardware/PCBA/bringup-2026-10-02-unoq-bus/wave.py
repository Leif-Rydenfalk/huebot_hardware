"""90 deg motion for every servo on the bus until /tmp/microduck-swing.stop exists (10 min cap).
IDS empty: all servos share ID 1, so they swing together with broadcast writes (no reads possible).
IDS set (e.g. 1,2,3): a wave, each servo a third of a cycle behind the last, direction reversing.
Signed: foreman/microduck-assembly."""
import math, os, sys, time
IDS = [int(x) for x in (sys.argv[1].split(",") if len(sys.argv) > 1 and sys.argv[1] else [])]
sys.argv = ["x", "none"]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bus.py")).read().replace("\nmain()", ""))
STOP = "/tmp/microduck-swing.stop"; LO, HI = 1449, 2473; CAP = 600; PERIOD = float(os.environ.get("WAVE_PERIOD", 3.0))
if os.path.exists(STOP): os.remove(STOP)
b = Bus(); b.call("bus_begin", 1000000)
RAMP = 3.0; START = {}
for i in IDS:
    r = read(b, i, 56, 2)
    if r: START[i] = r["data"][0] | r["data"][1] << 8
sag = 0; t0 = time.time(); n = 0; why = "stop file or 10 min cap"
try:
    while not os.path.exists(STOP) and time.time() - t0 < CAP:
        t = time.time() - t0
        ramp = min(1.0, t / RAMP)  # 09:18: a full-speed jump to the first wave point sagged the bus to 6.4 V
        targets = []
        for k, i in enumerate(IDS or [0xFE]):
            ph = 2 * math.pi * (t / PERIOD - k / 3)
            wave = (LO + HI) / 2 + (HI - LO) / 2 * math.sin(ph)
            start = START.get(i, wave)
            targets.append((i, int(start + (wave - start) * ramp)))
        for i, tgt in targets:
            s = packet(i, 3, [42, tgt & 0xFF, tgt >> 8]); b.call("bus_send", list(s), 2)
        n += 1
        if IDS and n % 20 == 0:  # with distinct IDs, watch the supply and heat
            vt = [read(b, i, 62, 2) for i in IDS]
            vals = [(r["data"][0] / 10, r["data"][1]) for r in vt if r]
            sag = sag + 1 if vals and min(v for v, _ in vals) < 6.0 else 0
            if sag >= 2: why = "voltage sag twice %s (supply limit?)" % vals; break
            if vals and max(c for _, c in vals) >= 55: why = "hot %s" % vals; break
            if n % 200 == 0: print(time.strftime("%H:%M:%S"), "step", n, targets, "V/C", vals, flush=True)
        elif n % 100 == 1: print(time.strftime("%H:%M:%S"), "step", n, targets, flush=True)
        time.sleep(0.05)
finally:
    for i in IDS or [0xFE]:
        s = packet(i, 3, [40, 0]); b.call("bus_send", list(s), 2)
    print(time.strftime("%H:%M:%S"), "STOPPED after", round(time.time() - t0), "s,", why, "; torque off", flush=True)
