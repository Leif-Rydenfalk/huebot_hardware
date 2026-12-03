"""Ping the bus until a servo answers (or 30 min). Exits 0 with the hit. No motion."""
import sys, time; sys.argv=["x","none"]
exec(open("bus.py").read().replace("\nmain()",""))
b = Bus(); t0 = time.time(); last = None
while time.time() - t0 < 1800:
    for baud in (1000000, 500000, 115200):
        b.call("bus_begin", baud)
        s = packet(0xFE, 1); raw = b.xfer(s, 20); r = replies(raw, s)
        if r:
            print("FOUND", time.strftime("%H:%M:%S"), baud, r, flush=True); sys.exit(0)
        sig = (baud, raw.hex())
        if baud == 115200 and sig != last:
            print(time.strftime("%H:%M:%S"), "rx at 115200:", raw.hex(" "), flush=True); last = sig
    time.sleep(2)
print("TIMEOUT no servo reply in 30 min"); sys.exit(3)
