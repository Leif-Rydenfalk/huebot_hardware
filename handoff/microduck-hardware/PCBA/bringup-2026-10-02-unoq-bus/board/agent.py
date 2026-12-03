"""Runs ON the UNO Q. One JSON call per stdin line -> one JSON reply per stdout line.
{"m": "bus_send", "a": [[255,255,254,2,1,254], 20]}  ->  {"ok": true, "r": 6}"""
import json, sys, bridge
ALLOWED = {"bus_begin", "bus_send", "bus_rx", "bus_baud"}
b = bridge.Bridge(); b.connect()
print(json.dumps({"ok": True, "ready": True}), flush=True)
for line in sys.stdin:
    try:
        q = json.loads(line)
        if q["m"] not in ALLOWED:
            raise ValueError("not allowed: %s" % q["m"])
        a = q.get("a", [])
        if q["m"] == "bus_send":
            a = [bytes(a[0]), a[1]]
        print(json.dumps({"ok": True, "r": b.call(q["m"], *a)}), flush=True)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "err": str(e)}), flush=True)
