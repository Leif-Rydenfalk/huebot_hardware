"""Torque-off hand mapping: log positions of ids 1,2,3 every 0.1 s; print an event when one moves > 40 counts. No writes except torque-off."""
import sys, time, json; sys.path.insert(0, 'sim'); sys.argv = ['x']
import unoq_leg_real as u
tr = u.RouterTransport(); bus = u.LegBus(tr, [1, 2, 3])
print("torque off verified:", u.LegBus(tr, [2, 3]).torque_off_verified(), flush=True)
base = {}; last_evt = {}; t0 = time.time(); log = open('out/unoq-leg/handmap.jsonl', 'w')
while time.time() - t0 < float(sys.argv[1] if len(sys.argv) > 1 else 900):
    tel, _ = bus.tick()
    row = {"t": round(time.time() - t0, 2), "pos": {i: (t["pos"] if t else None) for i, t in tel.items()}}
    log.write(json.dumps(row) + "\n")
    for i, p in row["pos"].items():
        if p is None: continue
        base.setdefault(i, p)
        if abs(p - base[i]) > 40 and time.time() - last_evt.get(i, 0) > 2:
            print("%s MOVED id %d: %d -> %d (%+.1f deg)" % (time.strftime('%H:%M:%S'), i, base[i], p, (p - base[i]) * 360 / 4096), flush=True)
            last_evt[i] = time.time(); base[i] = p
    time.sleep(0.1)
print("done", flush=True)
