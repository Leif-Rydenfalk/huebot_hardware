#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""policy_video.py -- every downloadable Open Duck policy, run on OUR duck, on video.

Leif, 2026-10-05 01:27: "Talk to the research about the 515 open duck projects. Run them in
simulation. Let me see them in simulation. Like show me. Send me a video."

    sim/policy_video.py --list                 # the clip list, nothing rendered
    sim/policy_video.py                        # render every clip + stitch the reel
    sim/policy_video.py --only velstand_getup  # one clip

Two scenarios, both 10 s:
  getup  the duck is dropped on its right side, settles 1 s under gravity, then the policy runs
         with all 13 command slots at zero. Standing = trunk above 0.105 m and tilt under 20 deg.
  walk   the duck starts at the STAND keyframe, is SHOVED sideways at t = 2.0 s (0.9 N for 0.1 s
         on the trunk), then commanded vx 0.25 m/s. Walked = it is still up at 10 s and moved.

SERVO LIMITS, and why they are not the file's. The MJCF ships Pollen's BAM-identified XL330
actuator: kp 0.55 N m/rad, forcerange +-0.96 N m, and NO speed limit at all, so a position
target can jump as far as it likes in one 20 ms tick. We bought Feetech HD-1910s. This script
sets both ends of what they can do, from the vendor sheet (research/hd1910-servo-2026-09-17/
README.md:60, A/0 2026-09-07), at the 6.0 V the pack actually holds:
    torque  forcerange +-1.18 N m   (stall at 6.0 V; 0.88 at 4.8 V, 1.47 at 7.4 V)
    speed   the position TARGET may travel 92 rpm            (no-load at 6.0 V)
A real servo is slower than its no-load figure under load, so this is still the optimistic end
of honest. --no-limits runs the file's own actuator for comparison.

Output: out/sim/videos/<clip>.mp4 per clip, then one stitched reel. Every clip is read back
(frames non-blank and changing) by render_video.render_traj before it counts.

Policies under sim/policies/ are Apache-2.0 (pollen-robotics/microduck-policies) and committed.
Policies given with an absolute path outside the repo are NOT committed: xgoduck's repo states
no licence at all, and the two community stand-ups state none either. They are measured here
and named in the results table; the weights stay out of git.
"""
import argparse
import json
import os
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402
import getup_probe as GP  # noqa: E402
import run_policy as RP  # noqa: E402
from common import CTRL_DT, DECIMATION, DEFAULT_POSE, JOINT_NAMES, NUM_JOINTS  # noqa: E402

VIDEO_DIR = os.path.join(common.OUT_DIR, "videos")
HD1910_NM = 1.18        # stall at 6.0 V, vendor sheet A/0 2026-09-07
HD1910_RPM = 92.0       # no-load at 6.0 V, same sheet
PUSH_AT, PUSH_S, PUSH_N = 2.0, 0.1, 0.9

SCRATCH = os.environ.get("DUCK_SCRATCH", "")

# (clip name, scenario, onnx path or sim/policies stem, who made it, licence)
CLIPS = [
    ("velstand_getup", "getup", "velstand.onnx", "Pollen Robotics, HF microduck-policies v5", "Apache-2.0"),
    ("alpha_stand_getup", "getup", "BEST_alpha_stand.onnx", "Pollen Robotics, Mjlab-StandUp", "Apache-2.0"),
    ("alpha_walking_getup", "getup", "BEST_alpha_walking.onnx", "Pollen Robotics, the net Huey ran until today", "Apache-2.0"),
    ("alpha_sitstand_getup", "getup", "BEST_alpha_sitstand.onnx", "Pollen Robotics, Mjlab-SitStand", "Apache-2.0"),
    ("roulade_getup", "getup", "roulade.onnx", "Pollen Robotics, Mjlab-Roulade", "Apache-2.0"),
    ("xgoduck_getup", "getup", "$S/xgo/python/xgoduck_getup.onnx",
     "LuwuDynamics XGO-Duck, UNO Q + Feetech 1910, our hardware", "NONE STATED, not committed"),
    ("witcheer_standup_getup", "getup", "$S/hf/witcheer_microduck-standup.onnx",
     "witcheer, HF microduck-standup v2", "NONE STATED, not committed"),
    ("qingmu_hd1910_standup_getup", "getup", "$S/hf/QingMuLYL_microduck-standup.onnx",
     "QingMuLYL, HF microduck-standup, exported as standup_hd1910.onnx", "NONE STATED, not committed"),
    ("velstand_walk", "walk", "velstand.onnx", "Pollen Robotics, the default walk slot from v5", "Apache-2.0"),
    ("alpha_walking_walk", "walk", "BEST_alpha_walking.onnx", "Pollen Robotics, the superseded gait", "Apache-2.0"),
    ("xgoduck_walk", "walk", "$S/xgo/python/xgoduck_walk.onnx",
     "LuwuDynamics XGO-Duck walk, Feetech 1910", "NONE STATED, not committed"),
]


def resolve(spec):
    p = spec.replace("$S", SCRATCH)
    return p if os.path.isabs(p) else os.path.join(common.POLICY_DIR, p)


def run_clip(clip, robot="ours_allcollisions", seconds=10.0, limits=True, out=VIDEO_DIR):
    """Simulate one clip, write <name>_traj.npz + <name>_summary.json, return the measurements."""
    import mujoco
    name, scen, spec, who, lic = clip
    path = resolve(spec)
    if not os.path.exists(path):
        return {"clip": name, "ERROR": "no file at %s" % path}
    model, scene_path = common.load_model(robot, os.path.join(common.OUT_DIR, "scene_policy_video.xml"))
    if limits:
        model.actuator_forcerange[:] = [-HD1910_NM, HD1910_NM]
    pol = GP._load(name, path)
    home = getattr(pol, "default_pose", None)
    if home is not None:                      # a foreign export trained around its own home pose
        RP.DEFAULT_POSE = common.DEFAULT_POSE = home
    try:
        if scen == "getup":
            data, run = GP._place(model, "side_right", "default", home)
        else:
            data = mujoco.MjData(model)
            mujoco.mj_resetDataKeyframe(model, data, mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "STAND"))
            run = RP.Runner(model, data)
            base = np.asarray(DEFAULT_POSE if home is None else home, float)
            for i, adr in enumerate(run.qpos_idx):
                data.qpos[adr] = base[i]
            data.ctrl[:] = base
            mujoco.mj_forward(model, data)
        trunk_body = int(run.trunk_id)     # Runner resolves it by name (trunk_base) and asserts it exists
        cap = (HD1910_RPM * 2 * np.pi / 60.0) * CTRL_DT if limits else None
        n = int(round(seconds / CTRL_DT))
        rec = {k: [] for k in ("time", "qpos", "qvel", "ctrl", "action", "cmd", "ncon", "nself",
                               "trunk_z", "roll", "pitch", "tau")}

        def record(t, a):
            roll, pitch = common.quat_to_roll_pitch(data.qpos[run.root_qadr + 3:run.root_qadr + 7])
            for k, v in (("time", t), ("qpos", data.qpos.copy()), ("qvel", data.qvel.copy()),
                         ("ctrl", data.ctrl.copy()), ("action", a.copy()), ("cmd", run.cmd.copy()),
                         ("ncon", data.ncon), ("nself", run.self_contacts()),
                         ("trunk_z", float(data.qpos[run.root_qadr + 2])),
                         ("roll", float(roll)), ("pitch", float(pitch)), ("tau", data.actuator_force.copy())):
                rec[k].append(v)

        prev, x0 = None, float(data.qpos[run.root_qadr])
        record(0.0, np.zeros(NUM_JOINTS, np.float32))
        t_wall = time.time()
        for k in range(n):
            t = k * CTRL_DT
            twist = (0.0, 0.0, 0.0) if scen == "getup" or t < PUSH_AT + PUSH_S else (0.25, 0.0, 0.0)
            a = pol(run.obs(twist, None))
            run.apply(a, pol.action_scale)
            if cap is not None:
                c = data.ctrl.copy()
                if prev is not None:
                    c = np.clip(c, prev - cap, prev + cap)
                data.ctrl[:] = c
                prev = c
            data.xfrc_applied[:] = 0.0
            if scen == "walk" and PUSH_AT <= t < PUSH_AT + PUSH_S:
                data.xfrc_applied[trunk_body, 1] = PUSH_N      # a shove along +y
            for _ in range(DECIMATION):
                mujoco.mj_step(model, data)
            record((k + 1) * CTRL_DT, a)
    finally:
        RP.DEFAULT_POSE = common.DEFAULT_POSE = DEFAULT_POSE
    A = {k: np.asarray(v) for k, v in rec.items()}
    tilt = np.degrees(np.maximum(np.abs(A["roll"]), np.abs(A["pitch"])))
    up = (A["trunk_z"] > GP.UP_Z) & (tilt < GP.UP_TILT)
    stays = len(up)
    for k in range(len(up) - 1, -1, -1):
        if up[k]:
            stays = k
        else:
            break
    qd = A["qvel"][:, run.qvel_idx]
    res = {"clip": name, "scenario": scen, "policy_file": os.path.basename(path), "author": who,
           "licence": lic, "robot": robot, "seconds": seconds,
           "servo_limits": ("HD-1910 at 6.0 V: %.2f Nm, %.0f rpm" % (HD1910_NM, HD1910_RPM)) if limits
           else "the MJCF's own XL330 actuator, no speed limit",
           "home_pose": "its own" if home is not None else "ours",
           "start_trunk_z_m": round(float(A["trunk_z"][0]), 4),
           "end_trunk_z_m": round(float(A["trunk_z"][-1]), 4),
           "max_trunk_z_m": round(float(A["trunk_z"].max()), 4),
           "end_tilt_deg": round(float(tilt[-1]), 1),
           "t_up_and_stays_s": round(stays * CTRL_DT, 2) if stays < len(up) else None,
           "moved_x_m": round(float(A["qpos"][-1, run.root_qadr] - x0), 3),
           "peak_joint_vel_rpm": round(float(np.abs(qd).max()) * 60 / (2 * np.pi), 1),
           "peak_torque_Nm": round(float(np.abs(A["tau"]).max()), 3),
           "wall_s": round(time.time() - t_wall, 1),
           "UP_AT_END": bool(A["trunk_z"][-1] > GP.UP_Z and tilt[-1] < GP.UP_TILT)}
    res["VERDICT"] = ("WALKED %.2f m" % res["moved_x_m"]) if (scen == "walk" and res["UP_AT_END"]) \
        else ("STOOD UP in %.2f s" % res["t_up_and_stays_s"] if res["UP_AT_END"] and res["t_up_and_stays_s"] is not None
              else ("STAYED UP" if res["UP_AT_END"] else "DID NOT GET UP"))
    os.makedirs(out, exist_ok=True)
    # render_video.render_traj reads exactly these keys and <stem>_summary.json["policy_file"]
    np.savez_compressed(os.path.join(out, name + "_traj.npz"), scene=scene_path, robot=robot,
                        policy="walking" if scen == "walk" else "getup",
                        ctrl_dt=CTRL_DT, root_qadr=run.root_qadr, **A)
    json.dump(res, open(os.path.join(out, name + "_summary.json"), "w"), indent=1)
    return res


def label_for(res):
    return "%s  |  %s  |  %s" % (res["policy_file"], res["author"], res["VERDICT"])


def stitch(mp4s, dest, fps=20):
    """One H.264 720p reel. ffmpeg concat needs identical streams, which they are: same encoder,
    same size, same fps. The list file is written beside the clips."""
    lst = dest + ".txt"
    with open(lst, "w") as f:
        for m in mp4s:
            f.write("file '%s'\n" % os.path.abspath(m))
    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:v", "libx264",
           "-pix_fmt", "yuv420p", "-vf", "scale=1280:720", "-r", str(fps), "-movflags", "+faststart", dest]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit("ffmpeg concat failed:\n" + p.stderr[-2000:])
    # read the reel back: frame count and duration, from ffprobe, not from what we asked for
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                        "-show_entries", "stream=nb_read_frames,width,height,duration",
                        "-of", "json", dest], capture_output=True, text=True)
    return json.loads(q.stdout)["streams"][0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", default=None, help="one clip name, or a comma-separated list")
    ap.add_argument("--robot", default="ours_allcollisions")
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--fps", type=int, default=20)
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--no-limits", action="store_true", help="the MJCF's own actuator, for comparison")
    ap.add_argument("--no-render", action="store_true", help="simulate and measure only, no pictures")
    ap.add_argument("--stitch-only", action="store_true",
                    help="every clip mp4 is already on disk: just concat them. One clip per process is "
                         "how this is run, because render_video holds every frame of a clip in RAM "
                         "(200 frames of 1280x720 is 550 MB) and ce-mem-cap kills the second clip.")
    ap.add_argument("--out", default=VIDEO_DIR)
    ap.add_argument("--reel", default=os.path.join(VIDEO_DIR, "open-duck-policies-2026-10-05.mp4"))
    a = ap.parse_args()
    clips = CLIPS if not a.only else [c for c in CLIPS if c[0] in a.only.split(",")]
    if a.list:
        for c in clips:
            print("%-28s %-6s %-46s %s" % (c[0], c[1], os.path.basename(resolve(c[2])), c[4]))
        return
    w, h = (int(v) for v in a.size.split("x"))
    rows, mp4s = [], []
    if a.stitch_only:
        for c in clips:
            p = os.path.join(a.out, c[0] + ".mp4")
            s = os.path.join(a.out, c[0] + "_summary.json")
            if os.path.exists(p) and os.path.exists(s):
                mp4s.append(p)
                rows.append(json.load(open(s)))
            else:
                print("missing, left out of the reel:", c[0], flush=True)
        json.dump(rows, open(os.path.join(a.out, "results.json"), "w"), indent=1)
        info = stitch(mp4s, a.reel, a.fps)
        print(json.dumps({"reel": a.reel, "bytes": os.path.getsize(a.reel), "clips": len(mp4s),
                          "ffprobe": info}, indent=1))
        return
    for c in clips:
        r = run_clip(c, a.robot, a.seconds, not a.no_limits, a.out)
        rows.append(r)
        print(json.dumps(r), flush=True)
        if r.get("ERROR") or a.no_render:
            continue
        import render_video as RV
        mp4 = os.path.join(a.out, c[0] + ".mp4")
        RV.render_traj(os.path.join(a.out, c[0] + "_traj.npz"), mp4=mp4, fps=a.fps, size=(w, h),
                       label=label_for(r))
        mp4s.append(mp4)
    json.dump(rows, open(os.path.join(a.out, "results.json"), "w"), indent=1)
    if mp4s and not a.no_render:
        info = stitch(mp4s, a.reel, a.fps)
        print(json.dumps({"reel": a.reel, "bytes": os.path.getsize(a.reel), "clips": len(mp4s),
                          "ffprobe": info}, indent=1))
    ok = sum(1 for r in rows if r.get("UP_AT_END"))
    print("%d of %d clips ended with the duck up" % (ok, len(rows)), flush=True)


if __name__ == "__main__":
    main()
