#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""unoq_friction_sweep.py -- does the walking policy still walk with paint friction and UNO Q latency?

    PY=/Applications/FreeCAD.app/Contents/Resources/bin/python
    $PY sim/unoq_policy_timing.py          # first: writes out/sim/unoq/timing.json (the latency used here)
    $PY sim/unoq_friction_sweep.py         # -> out/sim/unoq/sweep.json + <case>_traj.npz

Goal microduck-assembly-10031525-84 (Leif 2026-10-03 15:25: "simulate with a little extra friction because
we have paint"). Written by foreman/microduck-assembly.7.

Robot: sim/microduck_hd1910.xml (Microduck V1: our meshes, HD-1910 servo mass, Pollen's open-duck-mini /
microduck collision geoms and BAM-identified XL330 actuator class, which BEST_alpha_walking was trained on).
Policy: sim/policies/BEST_alpha_walking.onnx, 50 Hz, the loop of sim/run_policy.py (Runner, Policy reused).

Each case walks forward 30 s at vx 0.25 m/s (the browser simulator's VEL_FWD; below 0.20 the policy stands
still, out/sim/vx_sweep.json) after 0.5 s standing. Friction knobs, all multiplied on the compiled model:
  joints: dof_frictionloss and dof_damping of the 14 actuated joints (paint in the printed joints)
  feet:   sliding friction of left_foot_collision / right_foot_collision (MuJoCo takes the max of the pair,
          the floor is 1.0, so the foot value is the contact value)
Latency: the action computed from the observation at tick k is applied D ms later, at physics-step (5 ms)
resolution. D = 0 (sim as trained), D_task = A53 worst inference + one control period, D_loop = the full
worst UNO Q loop (bus + inference) + one control period.

Measured per case: fell (sim/run_policy.py rule: trunk z < 0.06 m or |roll|,|pitch| > 60 deg) and when,
forward speed (x displacement / commanded time), heading drift (yaw end - yaw at command start), lateral drift
(y end - y at command start), joint tracking error RMS (ctrl - q, 10 leg joints, commanded window),
max tilt, mean |torque| / forcerange.
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from common import CTRL_DT, DECIMATION, JOINT_NAMES, NUM_JOINTS, TIMESTEP  # noqa: E402
from run_policy import FALL_TILT_DEG, FALL_Z, Policy, Runner  # noqa: E402

OUT = os.path.join(common.OUT_DIR, "unoq")
ROBOT = os.path.join(common.HERE, "microduck_hd1910.xml")
SECONDS = 30.0
WARMUP = 0.5
VX = 0.25
SEEDS = 8          # per case; seed 0 starts exactly on STAND, others add N(0, 0.02 rad) to the 14 joints
JOINT_NOISE = 0.02
LEG = [i for i, n in enumerate(JOINT_NAMES) if not n.startswith(("neck", "head"))]


def cases(timing):
    infer = timing["a53_estimate"]["inference_worst_ms"]
    loop = timing["loop"]["worst_ms"]
    period = timing["period_ms"]
    d_task = infer + period
    d_loop = loop + period
    C = []
    # the asked set: nominal, +20 %, +50 % (joints and feet together), each without and with latency
    for f in (1.0, 1.2, 1.5):
        for dname, d in (("d0", 0.0), ("dtask", d_task)):
            C.append(dict(name="j%.1f_f%.1f_%s" % (f, f, dname), joint=f, foot=f, delay_ms=d, set="asked"))
    # isolate: joints only and feet only at +50 % with latency
    C.append(dict(name="j1.5_f1.0_dtask", joint=1.5, foot=1.0, delay_ms=d_task, set="isolate"))
    C.append(dict(name="j1.0_f1.5_dtask", joint=1.0, foot=1.5, delay_ms=d_task, set="isolate"))
    # stress: the whole worst-case UNO Q loop as latency, and joint friction far beyond +50 %
    C.append(dict(name="j1.5_f1.5_dloop", joint=1.5, foot=1.5, delay_ms=d_loop, set="stress"))
    for f in (2.0, 3.0, 5.0, 10.0):
        C.append(dict(name="j%.0f_f1.5_dloop" % f, joint=f, foot=1.5, delay_ms=d_loop, set="stress"))
    # the break point without the bus: is it friction or latency
    for f in (2.0, 3.0):
        C.append(dict(name="j%.0f_f1.5_dtask" % f, joint=f, foot=1.5, delay_ms=d_task, set="stress"))
        C.append(dict(name="j%.0f_f1.5_d0" % f, joint=f, foot=1.5, delay_ms=0.0, set="stress"))
    return C


def yaw_of(q):
    w, x, y, z = q
    return np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def run_case(c, pol, seed=0):
    import mujoco
    model, scene = common.load_model(ROBOT, os.path.join(OUT, "scene_hd1910.xml"))
    dof = [int(model.jnt_dofadr[model.actuator_trnid[i, 0]]) for i in range(model.nu)]
    base_fl = model.dof_frictionloss[dof].copy()
    base_dmp = model.dof_damping[dof].copy()
    model.dof_frictionloss[dof] = base_fl * c["joint"]
    model.dof_damping[dof] = base_dmp * c["joint"]
    feet = [mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, n) for n in ("left_foot_collision", "right_foot_collision")]
    assert min(feet) >= 0
    model.geom_friction[feet, 0] *= c["foot"]
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data, mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "STAND"))
    if seed:
        qadr = [int(model.jnt_qposadr[model.actuator_trnid[i, 0]]) for i in range(model.nu)]
        data.qpos[qadr] += np.random.default_rng(seed).normal(0, JOINT_NOISE, NUM_JOINTS)
    mujoco.mj_forward(model, data)
    r = Runner(model, data)
    delay_steps = int(round(c["delay_ms"] / 1000.0 / TIMESTEP))
    pending = []                     # (physics step index to apply at, action)
    n_ctrl = int(round(SECONDS / CTRL_DT))
    T, X, Y, YAW, Z, TILT, ERR, TAU, QP = [], [], [], [], [], [], [], [], []
    step = 0
    t0 = time.time()
    for k in range(n_ctrl):
        t = k * CTRL_DT
        twist = (0.0, 0.0, 0.0) if t < WARMUP else (VX, 0.0, 0.0)
        o = r.obs(twist)
        a = pol(o)
        r.last_action = a.copy()      # the policy sees the action it sent, as on the robot
        pending.append((step + delay_steps, a))
        for _ in range(DECIMATION):
            while pending and pending[0][0] <= step:
                data.ctrl[:] = common.DEFAULT_POSE + pending.pop(0)[1] * pol.action_scale
            mujoco.mj_step(model, data)
            step += 1
        q = data.qpos[r.root_qadr + 3:r.root_qadr + 7]
        roll, pitch = common.quat_to_roll_pitch(q)
        T.append((k + 1) * CTRL_DT)
        QP.append(data.qpos.copy())
        X.append(float(data.qpos[r.root_qadr]))
        Y.append(float(data.qpos[r.root_qadr + 1]))
        YAW.append(float(yaw_of(q)))
        Z.append(float(data.qpos[r.root_qadr + 2]))
        TILT.append(float(np.degrees(max(abs(roll), abs(pitch)))))
        ERR.append((data.ctrl - data.qpos[r.qpos_idx])[LEG].copy())
        TAU.append(np.abs(data.actuator_force) / model.actuator_forcerange[:, 1])
    wall = time.time() - t0
    T, X, Y, YAW, Z, TILT = map(np.asarray, (T, X, Y, YAW, Z, TILT))
    ERR, TAU = np.asarray(ERR), np.asarray(TAU)
    fallmask = (Z < FALL_Z) | (TILT > FALL_TILT_DEG)
    fell = bool(fallmask.any())
    t_fall = float(T[np.argmax(fallmask)]) if fell else None
    cm = T >= WARMUP
    if fell:
        cm &= T < t_fall
    i0 = int(np.argmax(cm))
    i1 = int(len(cm) - 1 - np.argmax(cm[::-1]))
    dt = T[i1] - T[i0]
    yaw_unw = np.unwrap(YAW)
    res = dict(c, seed=seed, seconds=SECONDS, vx_cmd=VX, delay_physics_steps=delay_steps, wall_s=round(wall, 2),
               fell=fell, first_fall_s=t_fall,
               forward_speed_m_s=round(float((X[i1] - X[i0]) / dt), 4) if dt > 0 else None,
               forward_m=round(float(X[i1] - X[i0]), 3),
               heading_drift_deg=round(float(np.degrees(yaw_unw[i1] - yaw_unw[i0])), 2),
               lateral_drift_m=round(float(Y[i1] - Y[i0]), 3),
               tracking_rms_deg=round(float(np.degrees(np.sqrt(np.mean(ERR[cm] ** 2)))), 3),
               tracking_p99_abs_deg=round(float(np.degrees(np.percentile(np.abs(ERR[cm]), 99))), 3),
               max_tilt_deg=round(float(TILT.max()), 2), min_trunk_z_m=round(float(Z.min()), 4),
               mean_torque_frac=round(float(TAU[cm][:, LEG].mean()), 3),
               frictionloss_Nm=round(float(model.dof_frictionloss[dof][0]), 5),
               damping_Nms=round(float(model.dof_damping[dof][0]), 5),
               foot_mu=round(float(model.geom_friction[feet[0], 0]), 3))
    if seed == 0:
        np.savez_compressed(os.path.join(OUT, c["name"] + "_traj.npz"), t=T, x=X, y=Y, yaw=YAW, z=Z, tilt=TILT,
                            err=ERR, qpos=np.asarray(QP), scene=scene, case=json.dumps(c))
    return res


def main():
    os.makedirs(OUT, exist_ok=True)
    tp = os.path.join(OUT, "timing.json")
    if not os.path.exists(tp):
        raise SystemExit("run sim/unoq_policy_timing.py first (needs %s)" % tp)
    timing = json.load(open(tp))
    pol = Policy(os.path.join(common.POLICY_DIR, "BEST_alpha_walking.onnx"))
    rows, agg = [], []
    for c in cases(timing):
        rs = [run_case(c, pol, sd) for sd in range(SEEDS)]
        rows += rs

        def ms(key):
            v = np.array([r[key] for r in rs if r[key] is not None], float)
            return [round(float(v.mean()), 4), round(float(v.std()), 4)] if len(v) else None
        a = dict(c, seeds=SEEDS, falls=sum(r["fell"] for r in rs),
                 first_fall_s=[r["first_fall_s"] for r in rs if r["fell"]],
                 forward_speed_m_s=ms("forward_speed_m_s"), heading_drift_deg=ms("heading_drift_deg"),
                 abs_heading_drift_deg=[round(float(np.mean([abs(r["heading_drift_deg"]) for r in rs])), 2),
                                        round(float(np.max([abs(r["heading_drift_deg"]) for r in rs])), 2)],
                 lateral_drift_m=ms("lateral_drift_m"), tracking_rms_deg=ms("tracking_rms_deg"),
                 max_tilt_deg=round(float(max(r["max_tilt_deg"] for r in rs)), 2),
                 mean_torque_frac=ms("mean_torque_frac"), frictionloss_Nm=rs[0]["frictionloss_Nm"],
                 damping_Nms=rs[0]["damping_Nms"], foot_mu=rs[0]["foot_mu"])
        agg.append(a)
        print("%-16s falls %d/%d  v %.3f+-%.3f  |drift| %.1f (max %.1f) deg  track %.2f deg" % (
            a["name"], a["falls"], SEEDS, a["forward_speed_m_s"][0], a["forward_speed_m_s"][1],
            a["abs_heading_drift_deg"][0], a["abs_heading_drift_deg"][1], a["tracking_rms_deg"][0]), flush=True)
    out = {"written_by": "foreman/microduck-assembly.7", "goal": "microduck-assembly-10031525-84",
           "robot": os.path.relpath(ROBOT, common.ROOT), "policy": "sim/policies/BEST_alpha_walking.onnx",
           "label": "MEASURED in simulation (MuJoCo %s); latencies come from timing.json (ESTIMATE)" % __import__("mujoco").__version__,
           "fall_rule": "trunk z < %.2f m or |roll|,|pitch| > %.0f deg" % (FALL_Z, FALL_TILT_DEG),
           "latency_ms": {"dtask": agg[1]["delay_ms"], "dloop": [a for a in agg if a["name"].endswith("dloop")][0]["delay_ms"]},
           "seeds": SEEDS, "joint_noise_rad": JOINT_NOISE, "cases": agg, "runs": rows}
    json.dump(out, open(os.path.join(OUT, "sweep.json"), "w"), indent=1)
    print("wrote", os.path.relpath(os.path.join(OUT, "sweep.json"), common.ROOT))


if __name__ == "__main__":
    main()
