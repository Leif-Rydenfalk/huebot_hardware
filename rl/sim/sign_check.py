#!/usr/bin/env python3
"""Which way does each leg joint really turn? Ask the sim and the robot the same small question.

For one joint at a time: bend it by +DELTA rad from the standing pose, and watch which way the body tilts
(the change in projected gravity, the network's obs[3:6]). The sim duck does it from its STAND keyframe. Huey
does it from Leif's zero, through huey_joint's pose door. Goal = zero_count + sign * DELTA * 651.9, so
the calib's sign is what is being tested. If a joint's real tilt goes the opposite way to the sim's, its sign
is wrong.

Leif 2026-10-06 14:45: "Try to match the data and figure out how we can feed it correct data."

  PYTHONPATH=../py python3 sign_check.py [--delta 0.08] [--joints left_ankle,right_ankle] [--json out]
"""
import argparse, json, os, sys, time, urllib.request
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import unoq_leg_real as U  # noqa: E402

LEGS = ["left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle",
        "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle"]
POSES = "/home/arduino/huey-poses.json"
TIP = 0.06   # 3.4 deg of body tilt: past this the step is undone at once
HOLDER = "http://127.0.0.1:8941/?"


def sim_tilt(joint, delta, secs):
    import mujoco, common, run_policy as RP
    model, _ = common.load_model("ours", "/tmp/scene_sign_check.xml")
    d = mujoco.MjData(model)
    run = RP.Runner(model, d)
    mujoco.mj_resetDataKeyframe(model, d, mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "STAND"))
    d.ctrl[:] = U.POSE0
    for _ in range(int(0.1 / model.opt.timestep)):
        mujoco.mj_step(model, d)
    g0 = run.projected_gravity().copy()
    d.ctrl[U.JOINT_NAMES.index(joint)] += delta
    for _ in range(int(secs / model.opt.timestep)):
        mujoco.mj_step(model, d)
    return run.projected_gravity() - g0


def holder(q):
    return urllib.request.urlopen(HOLDER + q, timeout=5).read().decode()


def grav(imu, secs=0.4):
    v = []
    t = time.time() + secs
    while time.time() < t:
        r = imu.read()
        if r is not None:
            v.append(r[1])
        time.sleep(0.02)
    return np.mean(v, 0)


def real_tilt(joint, delta, secs, calib, imu):
    c = calib["joints"][joint]
    sid, z = c["id"], int(c["zero_count"])
    goal = int(round(z + c["sign"] * delta * calib["counts_per_rad"]))
    poses = json.load(open(POSES))
    poses["_sign_check"] = {str(sid): goal}
    json.dump(poses, open(POSES, "w"), indent=1)
    g0 = grav(imu)
    holder("pose+_sign_check+0+%d" % sid)
    # Leif 14:58: "try to keep it standing while calibrating". Watch the tilt the whole time and put the
    # joint back the moment the body moves more than TIP from where it started.
    seen, t_end, tipped = [], time.time() + secs, False
    while time.time() < t_end:
        r = imu.read()
        if r is not None:
            seen.append(r[1])
            if np.max(np.abs(r[1][:2] - g0[:2])) > TIP:
                tipped = True
                break
        time.sleep(0.01)
    holder("pose+zero+0.2+%d" % sid)
    g1 = np.mean(seen[-5:], 0) if seen else g0
    time.sleep(0.6)
    return g1 - g0, sid, z, goal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--delta", type=float, default=0.05)
    ap.add_argument("--secs", type=float, default=0.3)
    ap.add_argument("--joints", default=",".join(LEGS))
    ap.add_argument("--calib", default=os.path.join(HERE, "unoq_huey_calib.json"))
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    import imu as imu_mod
    imu = imu_mod.Imu()
    calib = json.load(open(a.calib))
    rows = []
    print("%-16s %6s %6s %-22s %-22s %s" % ("joint", "id", "goal", "sim d(grav x,y)", "real d(grav x,y)", "verdict"))
    for j in a.joints.split(","):
        s = sim_tilt(j, a.delta, a.secs)
        r, sid, z, goal = real_tilt(j, a.delta, a.secs, calib, imu)
        # the bigger of the two horizontal components in the sim decides; too small to read = no verdict
        k = int(np.argmax(np.abs(s[:2])))
        if abs(s[k]) < 0.004 or abs(r[k]) < 0.004:
            v = "too small to tell"
        else:
            v = "sign OK" if np.sign(s[k]) == np.sign(r[k]) else "SIGN FLIPPED"
        rows.append({"joint": j, "id": sid, "zero": z, "goal": goal, "sim": [round(float(x), 4) for x in s],
                     "real": [round(float(x), 4) for x in r], "axis": "xy"[k], "verdict": v})
        print("%-16s %6d %6d %+.3f %+.3f          %+.3f %+.3f          %s" % (j, sid, goal, s[0], s[1], r[0], r[1], v))
    if a.json:
        json.dump({"at": time.strftime("%F %T"), "delta_rad": a.delta, "rows": rows}, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
