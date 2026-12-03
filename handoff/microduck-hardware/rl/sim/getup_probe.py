#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""getup_probe.py -- does a policy get the duck up off the GROUND, and what would that cost a real servo?

Leif, 2026-10-05 01:00: "Just run the neural network. These are pre-trained movements. Run the standard
neural networks and just make a stand up using the official software."

run_policy.py can only start from a keyframe in sim/common.py KEYFRAMES (STAND, SIT, FOLD, INIT), and all
four are upright crouches. Huey is lying on his SIDE on a concrete floor. This probe puts the duck in the
five poses a fallen duck is actually in, lets it settle under gravity, then runs a policy and measures
whether the trunk comes up and stays up.

    sim/getup_probe.py                       # 5 poses x 4 policies, the table
    sim/getup_probe.py --pose side_right --policy stand --detail    # torque and speed demand

Verdict per run: STOOD_UP is true only when the trunk is above 0.105 m AND tilt is under 20 deg at the END
of the run, so a duck that pops up and falls over again reads false.

WHAT THIS DOES NOT PROVE. The MJCF actuators are plain MuJoCo position servos, kp 0.55 Nm/rad, kv 0,
forcerange +-0.96 Nm. pollen-robotics/microduck_rl trains against the BAM M6 actuator model (voltage
control law, back-EMF, Coulomb/Stribeck friction, voltage sag), which is slower and weaker. A PASS here
says the POLICY knows how to get up on our geometry. It does not say our HD-1910s on a sagging bench
supply can follow it. Read --detail's peak_joint_vel_rpm against the HD-1910's 73/92/113 rpm no-load
(research/hd1910-servo-2026-09-17/README.md:60) before anyone powers a leg.

Measured 2026-10-05 by foreman/microduck-assembly.34, robot ours_allcollisions, uncapped / at
--vel-cap-rpm 92 (the HD-1910 no-load figure at 6.0 V):
    velstand (Pollen HF, Apache-2.0)  5/5 / 5/5, up in 0.30-0.66 s capped   <- the one to run
    stand = BEST_alpha_stand          5/5 / 5/5, up in 1.32-2.24 s capped
    sitstand 0/5    walking 0/5    hold 0/5
    QingMuLYL/microduck-standup       5/5 / 5/5, peak 95.8 rpm, but its HF repo states no licence
    witcheer/microduck-standup 0/5, xgoduck_getup 0/5 (both trained elsewhere, see the doc)
Findings: docs/OPEN-DUCK-OFFICIAL-SOFTWARE-2026-10-05.md
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402
import run_policy as RP  # noqa: E402
from common import CTRL_DT, DECIMATION, DEFAULT_POSE, JOINT_NAMES, NUM_JOINTS  # noqa: E402

UP_Z, UP_TILT = 0.105, 20.0          # trunk_z m, tilt deg: the bar for "standing"
SETTLE_S = 1.0                       # gravity settles the placed pose before the policy is given the duck


def _quat(axis, deg):
    a = np.radians(deg) / 2.0
    v = np.asarray(axis, float)
    return np.array([np.cos(a), *(np.sin(a) * v / np.linalg.norm(v))])


# (trunk quaternion, drop height m). Dropped from just above the floor, then settled, so the contact set is
# the real one and not a pose the solver had to push apart.
POSES = {
    "side_right": (_quat([1, 0, 0], 90), 0.055),
    "side_left": (_quat([1, 0, 0], -90), 0.055),
    "face_down": (_quat([0, 1, 0], 90), 0.055),
    "face_up": (_quat([0, 1, 0], -90), 0.055),
    "back_flat": (_quat([1, 0, 0], 180), 0.055),
}


def _place(model, pose, joints, home=None):
    import mujoco
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data, mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "STAND"))
    r = RP.Runner(model, data)
    q, z = POSES[pose]
    data.qpos[r.root_qadr:r.root_qadr + 3] = [0, 0, z]
    data.qpos[r.root_qadr + 3:r.root_qadr + 7] = q
    jq = np.zeros(NUM_JOINTS) if joints == "zeros" else np.asarray(
        DEFAULT_POSE if home is None else home, float)
    for i, adr in enumerate(r.qpos_idx):
        data.qpos[adr] = jq[i]
    data.qvel[:] = 0
    data.ctrl[:] = jq
    mujoco.mj_forward(model, data)
    for _ in range(int(SETTLE_S / model.opt.timestep)):
        mujoco.mj_step(model, data)
    return data, r


class ForeignPolicy(RP.Policy):
    """An ONNX whose joint_names match ours but whose default_joint_pos does NOT.

    run_policy.Policy asserts both, which is right for a policy we ship. A community export can be
    trained around a different home pose (xgoduck_getup.onnx: hip pitch +-0.349 and ankle -+0.349,
    where ours are +-0.457924 and -+0.452984), and running it against OUR default pose would feed it
    a 6 degree lie on four joints and then add its actions to the wrong base. This class keeps the
    joint-name assert, reads the file's own default pose, and the probe uses that pose everywhere:
    the start pose, the obs offset and the action base.
    """

    def __init__(self, path):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = 1
        so.inter_op_num_threads = 1
        self.sess = ort.InferenceSession(path, so, providers=["CPUExecutionProvider"])
        self.in_name = self.sess.get_inputs()[0].name
        self.out_name = self.sess.get_outputs()[0].name
        assert self.sess.get_inputs()[0].shape == [1, 61], self.sess.get_inputs()[0].shape
        md = dict(self.sess.get_modelmeta().custom_metadata_map)
        self.meta = md
        names = md.get("joint_names", "").split(",")
        assert names == JOINT_NAMES, names          # a different robot is still refused
        self.default_pose = np.array([float(x) for x in md["default_joint_pos"].split(",")], np.float32)
        self.action_scale = float(md.get("action_scale", 1.0))


def _load(policy, onnx=None):
    """A named policy from sim/policies, or any ONNX on disk via --onnx. Our own files go through
    run_policy.Policy, which asserts joint_names AND default_joint_pos. A file whose default pose
    differs falls back to ForeignPolicy, which carries its own pose instead of pretending."""
    if policy == "hold" and not onnx:
        return RP.HoldPolicy()
    path = onnx or os.path.join(common.POLICY_DIR, RP.POLICY_FILES.get(policy) or (policy + ".onnx"))
    if onnx and not os.path.isabs(onnx):
        path = os.path.join(common.POLICY_DIR, onnx)
    try:
        return RP.Policy(path)
    except AssertionError:
        return ForeignPolicy(path)


def probe(pose, policy, robot="ours_allcollisions", seconds=10.0, joints="default", detail=False, out=None,
          onnx=None, vel_cap_rpm=None):
    import mujoco
    out = out or common.OUT_DIR
    model, _ = common.load_model(robot, os.path.join(out, "scene_getup_probe.xml"))
    # A speed cap is the honest way to ask "could an HD-1910 do this". MuJoCo position actuators have
    # no speed limit, so instead we cap how far the TARGET may travel in one control tick. It is still
    # optimistic (a real servo is slower under load) but it is the right direction.
    pol = _load(policy, onnx)
    home = getattr(pol, "default_pose", None)
    if home is not None:
        RP.DEFAULT_POSE = home          # Runner.obs subtracts it and Runner.apply adds it
        common.DEFAULT_POSE = home
    data, r = _place(model, pose, joints, home)
    z0 = float(data.qpos[r.root_qadr + 2])
    roll0, pitch0 = common.quat_to_roll_pitch(data.qpos[r.root_qadr + 3:r.root_qadr + 7])
    cap_rad = (vel_cap_rpm * 2 * np.pi / 60.0) * CTRL_DT if vel_cap_rpm else None
    prev_ctrl = None
    n = int(seconds / CTRL_DT)
    zs, tl = np.zeros(n), np.zeros(n)
    acts, ctrls, qd, tau = (np.zeros((n, NUM_JOINTS)) for _ in range(4))
    for k in range(n):
        a = pol(r.obs((0.0, 0.0, 0.0), None))
        r.apply(a, pol.action_scale)
        if cap_rad is not None:
            c = data.ctrl.copy()
            if prev_ctrl is not None:
                c = np.clip(c, prev_ctrl - cap_rad, prev_ctrl + cap_rad)
            data.ctrl[:] = c
            prev_ctrl = c
        for _ in range(DECIMATION):
            mujoco.mj_step(model, data)
        zs[k] = data.qpos[r.root_qadr + 2]
        rr, pp = common.quat_to_roll_pitch(data.qpos[r.root_qadr + 3:r.root_qadr + 7])
        tl[k] = np.degrees(max(abs(rr), abs(pp)))
        acts[k], ctrls[k], qd[k], tau[k] = a, data.ctrl, data.qvel[r.qvel_idx], data.actuator_force
    ok = (zs > UP_Z) & (tl < UP_TILT)
    stays = n
    for k in range(n - 1, -1, -1):
        if ok[k]:
            stays = k
        else:
            break
    res = {"pose": pose, "policy": policy, "policy_file": onnx or RP.POLICY_FILES.get(policy, policy + ".onnx"),
           "robot": robot, "vel_cap_rpm": vel_cap_rpm,
           "joints_at_start": joints, "settle_s": SETTLE_S, "seconds": seconds,
           "start_trunk_z_m": round(z0, 4),
           "start_tilt_deg": round(float(np.degrees(max(abs(roll0), abs(pitch0)))), 1),
           "end_trunk_z_m": round(float(zs[-1]), 4), "max_trunk_z_m": round(float(zs.max()), 4),
           "end_tilt_deg": round(float(tl[-1]), 2),
           "t_up_and_stays_s": round(stays * CTRL_DT, 2) if stays < n else None,
           "home_pose": "own" if home is not None else "ours",
           "STOOD_UP": bool(zs[-1] > UP_Z and tl[-1] < UP_TILT)}
    RP.DEFAULT_POSE = common.DEFAULT_POSE = DEFAULT_POSE
    if detail:
        lo, hi = r.jnt_range[:, 0], r.jnt_range[:, 1]
        res["demand"] = {
            "peak_abs_action": round(float(np.abs(acts).max()), 3),
            "ctrl_beyond_joint_limit_frames": int(np.sum((ctrls < lo) | (ctrls > hi))),
            "peak_joint_vel_rad_s": round(float(np.abs(qd).max()), 2),
            "peak_joint_vel_rpm": round(float(np.abs(qd).max()) * 60 / (2 * np.pi), 1),
            "peak_torque_Nm": round(float(np.abs(tau).max()), 3),
            "actuator_forcerange_Nm": [round(float(v), 3) for v in model.actuator_forcerange[0]],
            "per_joint_peak_vel_rad_s": {JOINT_NAMES[i]: round(float(np.abs(qd[:, i]).max()), 2)
                                         for i in range(NUM_JOINTS)},
            "per_joint_peak_torque_Nm": {JOINT_NAMES[i]: round(float(np.abs(tau[:, i]).max()), 3)
                                         for i in range(NUM_JOINTS)}}
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pose", choices=sorted(POSES), default=None, help="default: every pose")
    ap.add_argument("--policy", default=None,
                    help="stand | sitstand | walking | hold | velstand | roulade | any stem in sim/policies; "
                         "default: stand, sitstand, walking, hold")
    ap.add_argument("--onnx", default=None, help="any ONNX on disk, for a policy we may not keep (no licence)")
    ap.add_argument("--vel-cap-rpm", type=float, default=None,
                    help="cap how fast a position TARGET may travel, to ask whether a real servo could "
                         "follow. 92 = HD-1910 no-load at 6.0 V (research/hd1910-servo-2026-09-17/README.md:60)")
    ap.add_argument("--robot", default="ours_allcollisions",
                    help="a model WITH body collisions: robot_walk has no trunk contacts, so a fallen duck "
                         "sinks through the floor and every verdict is meaningless")
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--joints", choices=["default", "zeros"], default="default")
    ap.add_argument("--detail", action="store_true", help="also report the torque and speed the run demanded")
    ap.add_argument("--out", default=common.OUT_DIR)
    ap.add_argument("--json", default=None, help="write every row to this file")
    a = ap.parse_args()
    poses = [a.pose] if a.pose else sorted(POSES)
    pols = [a.policy or (a.onnx and os.path.basename(a.onnx)[:-5])] if (a.policy or a.onnx) \
        else ["stand", "sitstand", "walking", "hold"]
    rows = []
    for p in poses:
        for q in pols:
            rows.append(probe(p, q, a.robot, a.seconds, a.joints, a.detail or bool(a.policy and a.pose),
                              a.out, a.onnx, a.vel_cap_rpm))
            print(json.dumps(rows[-1]), flush=True)
    up = sum(1 for r in rows if r["STOOD_UP"])
    print("%d of %d runs ended standing" % (up, len(rows)), flush=True)
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        json.dump(rows, open(a.json, "w"), indent=1)
    return rows


if __name__ == "__main__":
    main()
