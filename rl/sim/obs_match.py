#!/usr/bin/env python3
"""Put the simulated Microduck and the real Huey side by side and compare what the network would see.

Leif 2026-10-06 14:45: "Get the values in the simulation of the real Microduck and try to match that with the
values that we get out from our sensors and servos. The data being fed to the neural network is not right, and
that's why it's passing out."

The sim duck stands at its home pose (POSE0) for --settle seconds under its own position servos; the real one
stands where huey_joint holds it (Leif's zero). Both go through the SAME conversions the balance run uses
(LegMap.to_rad with the run's calib, imu.Imu with imu_mount.json), and the 34 slots that come from the body
are printed per slot: sim, real, difference. Nothing is written to a servo.

  PYTHONPATH=../py python3 obs_match.py [--calib unoq_huey_calib.json] [--secs 2] [--json out.json]
"""
import argparse, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import unoq_leg_real as U  # noqa: E402

DAEMON = os.environ.get("SERVO_BUS_URL", "http://127.0.0.1:8938")


def pk(sid, ins, pars):
    b = [sid, len(pars) + 2, ins] + pars
    return bytes([0xFF, 0xFF] + b + [(~sum(b)) & 0xFF])


def read_servos(ids):
    """pos and speed of every id in one sync read through the daemon, signed the Feetech way."""
    import urllib.request
    p = pk(0xFE, 0x82, [56, 6] + list(ids))
    body = json.dumps({"frames": [p.hex()], "expects": [min(len(ids) * 12, 250)], "wait_us": 8000,
                       "cap": 700, "who": "obs_match"}).encode()
    d = json.load(urllib.request.urlopen(urllib.request.Request(DAEMON + "/api/batch", body,
                                                                 {"Content-Type": "application/json"}), timeout=3))
    if not d.get("ok"):
        raise RuntimeError(d.get("why"))
    out = {}
    for r in U.replies(bytes.fromhex(d["replies"][0]), p):
        x = r["data"]
        if len(x) == 6:
            out[r["id"]] = {"pos": U.s16(x[0], x[1]), "speed": U.s16(x[2], x[3])}
    return out


def real_obs(calib, secs):
    import imu as imu_mod
    U.set_joints("all")
    lm = U.LegMap(calib)
    imu = imu_mod.Imu()
    qs, qds, gy, gr, n_imu = [], [], [], [], 0
    t_end = time.time() + secs
    while time.time() < t_end:
        tel = read_servos(lm.ids)
        q, qd = lm.to_rad(tel)
        qs.append(q), qds.append(qd)
        g = imu.read()
        if g is not None:
            gy.append(g[0]), gr.append(g[1])
            n_imu += 1
        time.sleep(0.02)
    q = np.nanmean(np.array(qs), 0)
    qd = np.nanmean(np.array(qds), 0)
    return {"gyro": np.mean(gy, 0) if gy else np.full(3, np.nan), "grav": np.mean(gr, 0) if gr else np.full(3, np.nan),
            "q": q - U.POSE0, "qd": qd, "q_abs": q, "n": len(qs), "n_imu": n_imu, "imu_note": imu.note}


def sim_obs(settle):
    import mujoco
    import common
    import run_policy as RP
    model, _ = common.load_model("ours", os.path.join("/tmp", "scene_obs_match.xml"))   # the robot the balance run uses
    data = mujoco.MjData(model)
    run = RP.Runner(model, data)
    mujoco.mj_resetDataKeyframe(model, data, mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "STAND"))
    data.ctrl[:] = U.POSE0
    mujoco.mj_forward(model, data)
    # drop to the floor and settle under the position servos at home
    z_lo = min(data.geom_xpos[:, 2]) if model.ngeom else 0
    for _ in range(int(settle / model.opt.timestep)):
        mujoco.mj_step(model, data)
    o = run.obs((0, 0, 0))
    return {"gyro": o[0:3], "grav": o[3:6], "q": o[6:20], "qd": o[20:34], "q_abs": data.qpos[run.qpos_idx].copy(),
            "trunk_z": float(data.xpos[run.trunk_id][2]), "z_lo": float(z_lo)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calib", default=os.path.join(HERE, "unoq_huey_calib.json"))
    ap.add_argument("--secs", type=float, default=2.0)
    ap.add_argument("--settle", type=float, default=0.0)   # the STAND keyframe itself: with no policy the sim duck falls within 1 s
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    calib = json.load(open(a.calib))
    s = sim_obs(a.settle)
    r = real_obs(calib, a.secs)
    rows = []
    for k, names in (("gyro", ["gyro_x", "gyro_y", "gyro_z"]), ("grav", ["grav_x", "grav_y", "grav_z"]),
                     ("q", ["q-home " + n for n in U.JOINT_NAMES]), ("qd", ["qd " + n for n in U.JOINT_NAMES])):
        for i, n in enumerate(names):
            sv, rv = float(s[k][i]), float(r[k][i])
            rows.append({"slot": n, "sim": round(sv, 4), "real": None if np.isnan(rv) else round(rv, 4),
                         "diff": None if np.isnan(rv) else round(rv - sv, 4)})
    print("%-24s %9s %9s %9s" % ("slot", "sim", "real", "real-sim"))
    for x in rows:
        flag = "  <--" if x["diff"] is not None and abs(x["diff"]) > (0.15 if not x["slot"].startswith("q") else 0.1) else ""
        print("%-24s %9.3f %9s %9s%s" % (x["slot"], x["sim"], x["real"], x["diff"], flag))
    print("real: %d servo reads, %d imu reads; %s" % (r["n"], r["n_imu"], r["imu_note"]))
    print("sim trunk height %.3f m after %.1f s at home" % (s["trunk_z"], a.settle))
    if a.json:
        json.dump({"at": time.strftime("%F %T"), "calib": a.calib, "rows": rows,
                   "sim_q_abs": [float(v) for v in s["q_abs"]], "real_q_abs": [None if np.isnan(v) else float(v) for v in r["q_abs"]]},
                  open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
