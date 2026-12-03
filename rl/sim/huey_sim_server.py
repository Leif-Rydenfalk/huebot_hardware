"""Huey sim pose server: the simulated joint angles over HTTP, for the servo app's Simulator panel.

Replays a trajectory written by sim/run_policy.py (default out/sim/huey/huey_walk_traj.npz) at its own
50 Hz clock, looping. Read-only: it never talks to a servo or to the UNO Q. Spec: sim/HUEY-SIM-PANEL-SPEC.md.

  $PY sim/huey_sim_server.py [--port 8942] [--traj out/sim/huey/huey_walk_traj.npz]

GET /api/sim/health    {"ok", "app": "huey-sim", "traj", "frames", "hz"}
GET /api/sim/pose      the frame now: {"t", "frame", "joints": [{"joint", "id", "rad", "deg", "ctrl_deg"}], "trunk"}
GET /api/sim/pose?frame=N   one fixed frame
GET /api/sim/summary   the run's *_summary.json (the numbers read off the sim)
GET /api/sim/map       joint name -> bus ID, from servo-bus-control's registry seed
"""
import argparse
import json
import math
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

# policy joint -> HD-1910 bus ID. Source: ~/dev/servo-bus-control/registry/servo-ids.json (2026-10-04 seed).
# None = no servo with that joint on the bus yet. 112 is the temporary ID of the right hip pitch.
JOINT_IDS = {
    "left_hip_yaw": None, "left_hip_roll": 21, "left_hip_pitch": 22, "left_knee": 23, "left_ankle": 24,
    "neck_pitch": 30, "head_pitch": 31, "head_yaw": 32, "head_roll": 33,
    "right_hip_yaw": 10, "right_hip_roll": 11, "right_hip_pitch": 112, "right_knee": 13, "right_ankle": 14,
}


def load(traj):
    d = np.load(traj, allow_pickle=True)
    adr = int(d["root_qadr"]) + 7
    summ = traj.replace("_traj.npz", "_summary.json")
    return {
        "time": d["time"], "q": d["qpos"][:, adr:adr + common.NUM_JOINTS], "ctrl": d["ctrl"],
        "z": d["trunk_z"], "roll": d["roll"], "pitch": d["pitch"], "dt": float(d["ctrl_dt"]),
        "summary": json.load(open(summ)) if os.path.exists(summ) else None,
    }


def frame_doc(T, i):
    joints = []
    for j, name in enumerate(common.JOINT_NAMES):
        r = float(T["q"][i, j])
        joints.append({"joint": name, "id": JOINT_IDS[name], "rad": round(r, 4),
                       "deg": round(math.degrees(r), 2), "ctrl_deg": round(math.degrees(float(T["ctrl"][i, j])), 2)})
    return {"t": round(float(T["time"][i]), 3), "frame": i, "frames": len(T["time"]), "joints": joints,
            "trunk": {"z_m": round(float(T["z"][i]), 4), "roll_deg": round(math.degrees(float(T["roll"][i])), 2),
                      "pitch_deg": round(math.degrees(float(T["pitch"][i])), 2)},
            "source": "sim replay, read-only"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8942)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--traj", default=os.path.join(common.OUT_DIR, "huey", "huey_walk_traj.npz"))
    a = ap.parse_args()
    T = load(a.traj)
    t0 = time.monotonic()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass

        def send(self, code, obj):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            n = len(T["time"])
            if u.path == "/api/sim/health":
                return self.send(200, {"ok": True, "app": "huey-sim", "traj": a.traj, "frames": n, "hz": 1 / T["dt"]})
            if u.path == "/api/sim/pose":
                if "frame" in q:
                    i = int(q["frame"][0])
                    if not 0 <= i < n:
                        return self.send(400, {"error": f"frame {i} outside 0..{n - 1}"})
                else:
                    i = int((time.monotonic() - t0) / T["dt"]) % n
                return self.send(200, frame_doc(T, i))
            if u.path == "/api/sim/summary":
                return self.send(200 if T["summary"] else 404, T["summary"] or {"error": "no summary beside traj"})
            if u.path == "/api/sim/map":
                return self.send(200, JOINT_IDS)
            self.send(404, {"error": "no such path", "path": u.path})

    print(f"huey-sim on http://{a.host}:{a.port}/api/sim/pose  ({len(T['time'])} frames from {a.traj})", flush=True)
    ThreadingHTTPServer((a.host, a.port), H).serve_forever()


if __name__ == "__main__":
    main()
