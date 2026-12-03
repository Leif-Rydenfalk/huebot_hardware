"""Hard evidence on the connectors: 200 position reads of each id, TORQUE OFF, nothing moving.

Asked for by foreman/microduck-assembly.34 on 2026-10-05 after correctly pointing out that
"112 and 13 are never read in any run" was an artifact: LegMap filters out any joint whose
zero_count is null, so the run loop never ASKS them. Never asked is not never answered.

Torque off and still, so this measures the link alone -- no motor current, no movement.
"""
import json, sys, time
sys.path.insert(0, "sim")
import unoq_leg_real as UL

IDS = [112, 13, 11, 14, 121, 120, 21, 22, 23, 24]
N = 200

tr = UL.DaemonTransport(cap=0, who="readtest")
bus = UL.LegBus(tr, IDS)
bus.torque(False)                      # nothing is driven: this is a link test, not a load test
time.sleep(0.5)

clean = {i: 0 for i in IDS}
for _ in range(N):
    for i in IDS:
        try:
            d = bus.read_reg(i, 56, 2)
            if d is not None and len(d) == 2:
                clean[i] += 1
        except Exception:
            pass

print("200 position reads per id, torque OFF, nothing moving")
print("%-6s %-18s %8s" % ("id", "joint", "clean %"))
NAME = {120: "left_hip_yaw", 21: "left_hip_roll", 22: "left_hip_pitch", 23: "left_knee",
        24: "left_ankle", 121: "right_hip_yaw", 11: "right_hip_roll", 112: "right_hip_pitch",
        13: "right_knee", 14: "right_ankle"}
for i in IDS:
    print("%-6s %-18s %7.1f%%" % (i, NAME.get(i, "?"), 100.0 * clean[i] / N))
