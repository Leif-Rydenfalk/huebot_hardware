"""eval.py: run an exported one-leg or dance ONNX on CPU MuJoCo for 30 s in 8 seeds, with the fall rule of
sim/run_policy.py (trunk z < 0.06 m or tilt > 60 deg), and write per-seed trajectories in run_policy's npz
format so sim/render_video.py renders them.

    eval.py --task oneleg --onnx out/oneleg/policy.onnx [--video]
    eval.py --task dance  --onnx out/dance/policy.onnx  [--video]

Each seed draws its own start yaw, joint noise, foot friction, kp and trunk mass and gets one shove (env.py
domain randomisation, the same as training). The one-leg command is held for the whole run (seed k:
vx = 0.15, wz = 0 for even k; vx = 0.10, wz = +-0.3 for odd k), so "moving" is measured, not assumed.
Pass = no fall in 30 s AND (oneleg) right foot on the floor <= 5 % of the time and >= 0.5 m travelled
| (dance) joint tracking error RMS <= 0.15 rad.
Writes out/eval_<task>.json (+ out/eval_<task>_seed<k>_traj.npz / _summary.json).
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import common  # noqa: E402
import env as E  # noqa: E402


def run_seed(sess, task, seed, seconds, onnx_path):
    import mujoco
    m = mujoco.MjModel.from_xml_path(E.SCENE)
    dk = E.Duck(m, task, 10_000 + seed, dr=True)
    dk.max_steps = 10 ** 9
    o = dk.reset()
    if task == "oneleg":
        dk.cmd_v, dk.cmd_w = (0.15, 0.0) if seed % 2 == 0 else (0.10, 0.3 * (1 if seed % 4 == 1 else -1))
        o = dk.obs()
    n = int(round(seconds / E.CTRL_DT))
    rec = {k: [] for k in ("time", "qpos", "cmd", "roll", "pitch", "rc", "lc", "err", "action")}
    start_xy = dk.d.qpos[0:2].copy()
    path = 0.0
    prev = start_xy.copy()
    fell_at = None
    for k in range(n):
        a = sess.run(None, {"obs": o.reshape(1, -1)})[0][0]
        _, done, _, info = dk.step(a)
        lc, rc = dk.contacts()
        q = dk.d.qpos[3:7]
        roll, pitch = common.quat_to_roll_pitch(q)
        rec["time"].append((k + 1) * E.CTRL_DT); rec["qpos"].append(dk.d.qpos.copy()); rec["cmd"].append(dk.cmd())
        rec["roll"].append(roll); rec["pitch"].append(pitch); rec["rc"].append(rc); rec["lc"].append(lc)
        rec["action"].append(a)
        if task == "dance":
            rec["err"].append(info["err"])
        xy = dk.d.qpos[0:2].copy(); path += float(np.linalg.norm(xy - prev)); prev = xy
        z = dk.d.qpos[2]
        tilt = max(abs(roll), abs(pitch))
        if fell_at is None and (z < E.FALL_Z or tilt > E.FALL_TILT):
            fell_at = (k + 1) * E.CTRL_DT
            break
        o = dk.obs()
    A = {k: np.asarray(v) for k, v in rec.items()}
    res = {"seed": seed, "seconds_up": round(float(A["time"][-1]), 2), "fell": fell_at is not None, "fell_at_s": fell_at,
           "displacement_m": round(float(np.linalg.norm(A["qpos"][-1, 0:2] - start_xy)), 3),
           "path_m": round(path, 3), "max_tilt_deg": round(float(np.degrees(np.max(np.maximum(np.abs(A["roll"]), np.abs(A["pitch"]))))), 1)}
    if task == "oneleg":
        res.update(cmd_vx=dk.cmd_v, cmd_wz=dk.cmd_w,
                   right_foot_contact_pct=round(100 * float(A["rc"].mean()), 2),
                   left_foot_airborne_pct=round(100 * float(1 - A["lc"].mean()), 2),
                   mean_speed_m_s=round(path / max(A["time"][-1], 1e-9), 3))
        res["pass"] = (not res["fell"]) and res["right_foot_contact_pct"] <= 5.0 and res["path_m"] >= 0.5
    else:
        res.update(track_err_rms_rad=round(float(np.sqrt(np.mean(A["err"] ** 2))), 3))
        res["pass"] = (not res["fell"]) and res["track_err_rms_rad"] <= 0.15
    stem = os.path.join(HERE, "out", "eval_%s_seed%d" % (task, seed))
    np.savez_compressed(stem + "_traj.npz", scene=E.SCENE, robot="ours", policy=task, ctrl_dt=E.CTRL_DT, root_qadr=0,
                        time=A["time"], qpos=A["qpos"], cmd=A["cmd"], roll=A["roll"], pitch=A["pitch"])
    json.dump(dict(res, policy_file=os.path.relpath(onnx_path, common.ROOT)), open(stem + "_summary.json", "w"), indent=1)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["oneleg", "dance"], required=True)
    ap.add_argument("--onnx", required=True)
    ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--video", action="store_true", help="render the best passing seed to out/<task>.mp4")
    args = ap.parse_args()
    import onnxruntime as ort
    so = ort.SessionOptions(); so.intra_op_num_threads = 1
    sess = ort.InferenceSession(args.onnx, so, providers=["CPUExecutionProvider"])
    rows = []
    for s in range(args.seeds):
        r = run_seed(sess, args.task, s, args.seconds, args.onnx)
        rows.append(r)
        print(json.dumps(r), flush=True)
    npass = sum(r["pass"] for r in rows)
    out = {"task": args.task, "onnx": os.path.relpath(os.path.abspath(args.onnx), common.ROOT), "seconds": args.seconds,
           "seeds": args.seeds, "passed": npass, "done_rule": "pass in >= 6 of 8 seeds", "done": npass >= 6, "rows": rows}
    json.dump(out, open(os.path.join(HERE, "out", "eval_%s.json" % args.task), "w"), indent=1)
    print("PASSED %d of %d" % (npass, args.seeds))
    if args.video:
        best = max(rows, key=lambda r: (r["pass"], r["seconds_up"], r["path_m"]))
        import render_video
        tp = os.path.join(HERE, "out", "eval_%s_seed%d_traj.npz" % (args.task, best["seed"]))
        label = ("microduck  ONE LEG (left foot only)  |  CPU PPO" if args.task == "oneleg"
                 else "microduck  DANCE (8 s loop, 120 bpm)  |  CPU PPO")
        render_video.render_traj(tp, mp4=os.path.join(HERE, "out", "%s.mp4" % args.task), fps=25, size=(960, 720),
                                 png_dir=os.path.join(HERE, "out", "frames"), label=label)


if __name__ == "__main__":
    main()
