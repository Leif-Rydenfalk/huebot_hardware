"""Reads only. Prints ONE when id 1 answers 20 clean 15-byte reads in a row (a single servo on id 1), with which ids are present."""
import sys, time; sys.path.insert(0, 'sim'); sys.argv = ['x']
import unoq_leg_real as u
tr = u.RouterTransport(); t0 = time.time(); last = None
while time.time() - t0 < 1700:
    ok = 0
    for _ in range(20):
        f = u.LegBus.rd(1, 56, 15); r = u.replies(bytes(tr.batch([f], 3000)[0]), bytes(f[1]))
        ok += bool(r and len(r[0]['data']) == 15)
    present = [i for i in (2, 3) if u.replies(bytes(tr.batch([(20, u.packet(i, 1))], 2000)[0]), u.packet(i, 1))]
    st = "id1 clean %d/20, present %s" % (ok, present)
    if st != last: print(time.strftime('%H:%M:%S'), st, flush=True); last = st
    if ok == 20: print("ONE", flush=True); break
    time.sleep(1)
