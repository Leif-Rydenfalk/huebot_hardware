"""Wait until exactly one servo answers ID 1 cleanly on 20 position reads in a row (the operator unplugged the others). No motion."""
import sys, time; sys.argv = ["x", "none"]
exec(open("bus.py").read().replace("\nmain()", ""))
b = Bus(); b.call("bus_begin", 1000000); t0 = time.time()
while time.time() - t0 < 1800:
    ok = 0
    for _ in range(20):  # 3 pings passed by luck at 09:12 with three servos on the bus
        s = packet(1, 2, [56, 2]); raw = b.xfer(s); r = replies(raw, s)
        ok += (len(r) == 1 and len(raw) == 8)
    if ok == 20: print("ONE", time.strftime("%H:%M:%S"), flush=True); sys.exit(0)
    time.sleep(2)
sys.exit(3)
