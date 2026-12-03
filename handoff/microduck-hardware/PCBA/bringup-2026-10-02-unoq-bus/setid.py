"""setid.py <old> <new> [allowed,ids]: re-ID ONE servo on the UNO Q via sim/unoq_leg_real.safe_setid.
Refuses (writes nothing) unless old answers alone with 30/30 clean reads, the bus holds only old + allowed ids
(default 100, the bench adapter) and new is free. Test: sim/test_safe_setid.py. Signed: foreman/microduck-assembly.8."""
import json, sys
old, new = int(sys.argv[1]), int(sys.argv[2])
allowed = tuple(int(x) for x in sys.argv[3].split(",")) if len(sys.argv) > 3 else (100,)
sys.path.insert(0, "sim"); sys.argv = ["x"]
import unoq_leg_real as u
r = u.safe_setid(u.RouterTransport(), old, new, allowed=allowed)
print(json.dumps(r)); sys.exit(0 if r["written"] and r["after_clean"].startswith("30/") else 1)
