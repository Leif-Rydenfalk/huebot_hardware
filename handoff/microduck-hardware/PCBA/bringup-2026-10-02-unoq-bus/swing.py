"""Swing ID 1 between A and A+1024 (90 deg) until the stop file exists or a limit trips.
Stop: touch /tmp/microduck-swing.stop  (torque goes off at the end). Signed: foreman/microduck-assembly."""
import os, sys, time; sys.argv = ["x", "none"]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bus.py")).read().replace("\nmain()", ""))
STOP = "/tmp/microduck-swing.stop"; A, B = 1449, 2473; TEMP_MAX, V_MIN = 55, 60
if os.path.exists(STOP): os.remove(STOP)
b = Bus(); b.call("bus_begin", 1000000)
def rd(addr, n):
    for _ in range(8):
        r = read(b, 1, addr, n)
        if r: return r["data"]
n, why, t0 = 0, "stop file", time.time()
try:
    while not os.path.exists(STOP):
        tgt = B if n % 2 == 0 else A
        s = packet(1, 3, [42, tgt & 0xFF, tgt >> 8]); b.xfer(s)
        time.sleep(1.0)
        p = rd(56, 2); vt = rd(62, 2)
        if p is None or vt is None:
            fails = globals().get("fails", 0) + 1; globals()["fails"] = fails
            if fails >= 5: why = "no reply 5 times in a row"; break
            n += 1; continue
        globals()["fails"] = 0
        pos = p[0] | p[1] << 8; v, temp = vt[0], vt[1]
        n += 1
        if n % 10 == 1: print(time.strftime("%H:%M:%S"), "swing", n, "target", tgt, "pos", pos, "V", v / 10, "C", temp, flush=True)
        if temp >= TEMP_MAX: why = "temperature %d C" % temp; break
        if v < V_MIN: why = "voltage %.1f V" % (v / 10); break
        if abs(pos - tgt) > 40: why = "missed target by %d counts (blocked?)" % (pos - tgt); break
finally:
    s = packet(1, 3, [40, 0]); b.xfer(s)
    print(time.strftime("%H:%M:%S"), "STOPPED after", n, "swings,", round(time.time() - t0), "s:", why, "; torque off", flush=True)
