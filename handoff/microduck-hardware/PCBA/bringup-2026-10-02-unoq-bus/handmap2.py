"""Torque-off hand mapping v2: ids 1, 2, 100 read in one bus_batch per sample (~25 Hz); logs decoded positions AND the raw id-1 bytes
(two servos on id 1 collide; their raw bytes still change when either turns). Prints an event per id when it moves > 25 counts."""
import sys, time, json; sys.path.insert(0, 'sim'); sys.argv = ['x']
import unoq_leg_real as u
tr = u.RouterTransport(); ids = [1, 2, 100]
log = open('out/unoq-leg/handmap2.jsonl', 'w'); base = {}; t0 = time.time(); last_raw1 = None; raw1_changes = 0
while time.time() - t0 < float(sys.argv[1] if len(sys.argv) > 1 else 1500):
    frames = [u.LegBus.rd(i, 56, 15) for i in ids]
    raws = [bytes(r) for r in tr.batch(frames, 3000)]
    row = {"t": round(time.time() - t0, 3), "pos": {}, "raw1": raws[0].hex()}
    for (e, p), raw, i in zip(frames, raws, ids):
        r = u.replies(raw, bytes(p)); row["pos"][i] = (r[0]["data"][0] | r[0]["data"][1] << 8) if r and len(r[0]["data"]) == 15 else None
    log.write(json.dumps(row) + "\n"); log.flush()
    for i, p in row["pos"].items():
        if p is None: continue
        base.setdefault(i, p)
        if abs(p - base[i]) > 25:
            print("%s MOVED id %d: %d -> %d (%+.1f deg)" % (time.strftime('%H:%M:%S'), i, base[i], p, (p - base[i]) * 360 / 4096), flush=True); base[i] = p
    # id-1 pair: raw reply bytes (after the 8 echo bytes, if any) changing means one of the pair is turning
    sig = raws[0][-16:]
    if last_raw1 is not None and sig != last_raw1:
        raw1_changes += 1
        if raw1_changes % 10 == 1: print("%s ID1-PAIR raw changing (%d)" % (time.strftime('%H:%M:%S'), raw1_changes), flush=True)
    last_raw1 = sig
print("done", flush=True)
