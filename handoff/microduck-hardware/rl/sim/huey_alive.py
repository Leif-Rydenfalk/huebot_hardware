#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""huey_alive.py -- the behaviour loop in MuJoCo: get up, balance, wander, recover, get up again.

Leif, 2026-10-05 02:27: "He should balance, he should be intelligent. He should walk around, move
around. Why is he limp all the time? ... I want to see constant movement. I want to see it run
around and do stuff, not just be lying there."

    sim/huey_alive.py --seconds 60 --video out/sim/videos/huey-alive-60s.mp4
    sim/huey_alive.py --seconds 20 --no-video          # measure only, ~40 s of wall clock
    sim/huey_alive.py --selftest                       # the brain's own checks, no physics

The decisions are huey_brain.Brain and nothing here changes them, so what this video shows is what
the board runs (sim/huey_alive_board.py). This file supplies the senses (tilt and trunk height off
the simulated IMU body), the four ONNX sessions, the HD-1910 servo limits, and the knocks.

SERVO LIMITS, same two numbers policy_video.py uses, from the vendor sheet at the 6.0 V the pack
holds (research/hd1910-servo-2026-09-17/README.md:60, A/0 2026-09-07):
    torque  forcerange +-1.18 N m        speed  the position TARGET may travel 92 rpm
A real servo is slower than its no-load figure under load, so this is the optimistic end of honest.

THE KNOCKS. A behaviour loop that is never disturbed proves nothing, so the run starts with Huey on
his right side and he is hit twice: a shove big enough to make him wobble (he should catch it and
go back to balancing) and one big enough to put him down (he should get up again). Both are
xfrc_applied on the trunk, N for s, listed in the summary.

Outputs, under out/sim/alive/:
    <name>_traj.npz          every tick: qpos, qvel, ctrl, action, cmd, tilt, state, slot
    <name>_summary.json      what happened, measured off the simulation state
    <name>_transitions.jsonl one line per state change, with the reason and the tilt that caused it
    <name>.mp4               the video, each frame labelled with the state and the net driving it
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402
import getup_probe as GP  # noqa: E402
import huey_brain as HB  # noqa: E402
import run_policy as RP  # noqa: E402
from common import CTRL_DT, DECIMATION, DEFAULT_POSE, NUM_JOINTS  # noqa: E402

OUT = os.path.join(common.OUT_DIR, "alive")
HD1910_NM = 1.18        # stall at 6.0 V, vendor sheet A/0 2026-09-07
HD1910_RPM = 92.0       # no-load at 6.0 V, same sheet
# (t s, force N, seconds, axis) on the trunk, +y = a shove from his right.
#
# MEASURED 2026-10-05, sweeping force x duration x gait phase (t = 8.0, 12.5, 17.0 s, seed 7), and it
# decided both numbers below. BEST_alpha_walking has no middle: a sideways push is either absorbed
# with the trunk barely moving, or it goes all the way over. There is no force that reliably leans
# him to 30 deg and lets him catch it.
#     a 1.0 s lean at 1.5 / 1.8 / 2.0 N  -> peak tilt 0.9 to 5.2 deg, every phase, absorbed
#     the same lean at 2.2 N            -> absorbed at two phases (4.6 deg), over at the third (102 deg)
#     a 0.12 s shove at 4.5 to 6.0 N    -> 6 to 21 deg, absorbed
#     the same shove at 6.5 N           -> 87 to 121 deg, down, every phase
#     any push of 2.5 N or more held for 0.6 s or longer -> down, every phase, 85 to 172 deg
# So the two knocks are one of each KIND, not one of each size: a lean he holds (which is the
# balancing Leif asked to see) and a shove that puts him down (which is the getting up).
KNOCKS = [(22.0, 2.0, 1.00, 1), (38.0, 6.5, 0.12, 1)]


def load_slots(policy_dir=None):
    """One ONNX session per FILE (velstand fills two slots and is loaded once), strict: a net whose
    joint names or home pose are not ours is refused rather than reinterpreted."""
    policy_dir = policy_dir or common.POLICY_DIR
    byfile, slots = {}, {}
    for slot, fname in HB.SLOT_FILES.items():
        if fname not in byfile:
            byfile[fname] = RP.Policy(os.path.join(policy_dir, fname))
        slots[slot] = byfile[fname]
    scales = {p.action_scale for p in byfile.values()}
    assert len(scales) == 1, "the slots disagree on action_scale: %s" % scales
    homes = np.array([p.default_pose for p in byfile.values()])
    assert np.allclose(homes, homes[0], atol=1e-6), "the slots disagree on the home pose"
    return slots, byfile, float(scales.pop()), homes[0].astype(float)


def _knock_outcome(k, A, brain, states, window_s=5.0):
    """What the push actually did, read off the trajectory and the brain's own transitions -- not
    off what the push was meant to do."""
    (t, n, s, ax, tilt0, z0, state0) = k
    m = (A["time"] >= t) & (A["time"] < t + window_s)
    after = [x for x in brain.transitions if t <= x.t < t + window_s]
    # the clock that matters runs from the moment he was DOWN to the moment he was balancing again,
    # not from the moment the hand touched him: the first is what a get-up net is judged on
    down = [x.t for x in after if x.to == HB.FALLEN]
    back = [x.t for x in after if x.to == HB.BALANCE and x.frm in (HB.FALLEN, HB.RISING)]
    peak = float(A["tilt_deg"][m].max()) if m.any() else float("nan")
    out = {"t_s": t, "newtons": n, "seconds": s, "axis": "xyz"[ax], "state_at_hit": state0,
           "tilt_at_hit_deg": tilt0, "trunk_z_at_hit_m": z0,
           "peak_tilt_after_deg": round(peak, 1),
           "min_trunk_z_after_m": round(float(A["trunk_z"][m].min()), 4) if m.any() else None,
           "down_at_s": round(down[0], 2) if down else None,
           "balancing_again_at_s": round(back[0], 2) if down and back else None}
    if down and back:
        out["OUTCOME"] = ("knocked down at %.2f s, balancing again %.2f s later"
                          % (down[0], back[0] - down[0]))
    elif down:
        out["OUTCOME"] = "knocked down at %.2f s, still down %.0f s later" % (down[0], window_s)
    else:
        out["OUTCOME"] = "absorbed: peak tilt %.1f deg, never left %s" % (peak, state0)
    return out


def run(args):
    import mujoco
    os.makedirs(OUT, exist_ok=True)
    model, scene_path = common.load_model(args.robot, os.path.join(common.OUT_DIR, "scene_huey_alive.xml"))
    if not args.no_limits:
        model.actuator_forcerange[:] = [-HD1910_NM, HD1910_NM]
    cap = (HD1910_RPM * 2 * np.pi / 60.0) * CTRL_DT if not args.no_limits else None
    slots, byfile, action_scale, home = load_slots()
    brain = HB.Brain(HB.Config(), seed=args.seed, start_state=HB.FALLEN, home=home, action_scale=action_scale)

    data, runner = GP._place(model, args.start_pose, "default", home)
    runner.home = home.astype(np.float32)
    trunk_body = int(runner.trunk_id)
    knocks = [] if args.no_knocks else list(KNOCKS)

    n = int(round(args.seconds / CTRL_DT))
    keys = ("time", "qpos", "qvel", "ctrl", "action", "cmd", "ncon", "nself", "trunk_z", "roll", "pitch",
            "tau", "tilt_deg", "state_i", "slot_i", "blend_w", "vx", "wz", "knock_N")
    rec = {k: [] for k in keys}
    states = [HB.FALLEN, HB.RISING, HB.BALANCE, HB.WANDER]
    slot_names = list(HB.SLOT_FILES)
    prev_ctrl, t_wall = None, time.time()
    knocked = []

    for k in range(n):
        t = k * CTRL_DT
        roll, pitch = common.quat_to_roll_pitch(data.qpos[runner.root_qadr + 3:runner.root_qadr + 7])
        tilt = float(np.degrees(max(abs(roll), abs(pitch))))
        z = float(data.qpos[runner.root_qadr + 2])

        d = brain.decide(t, tilt, z if args.use_trunk_z else None)
        pol = slots[d.slot]
        la = brain.last_action[d.slot]
        runner.last_action = (np.zeros(NUM_JOINTS, np.float32) if la is None
                              else np.asarray(la, np.float32))
        runner.head_target[:] = d.head
        obs = runner.obs(d.twist, None)
        a = pol(obs)
        brain.last_action[d.slot] = [float(v) for v in a]
        raw = home + a * pol.action_scale
        ctrl = np.asarray(brain.commit(t, [float(v) for v in raw]), float)
        if cap is not None and prev_ctrl is not None:
            ctrl = np.clip(ctrl, prev_ctrl - cap, prev_ctrl + cap)
        prev_ctrl = ctrl.copy()
        data.ctrl[:] = ctrl

        data.xfrc_applied[:] = 0.0
        knock_now = 0.0
        for (kt, kn, ks, ax) in knocks:
            if kt <= t < kt + ks:
                data.xfrc_applied[trunk_body, ax] = kn
                knock_now = kn
                if not knocked or knocked[-1][0] != kt:
                    knocked.append((kt, kn, ks, ax, round(tilt, 1), round(z, 4), d.state))
        for _ in range(DECIMATION):
            mujoco.mj_step(model, data)

        for key, v in (("time", t), ("qpos", data.qpos.copy()), ("qvel", data.qvel.copy()),
                       ("ctrl", data.ctrl.copy()), ("action", a.copy()), ("cmd", runner.cmd.copy()),
                       ("ncon", data.ncon), ("nself", runner.self_contacts()), ("trunk_z", z),
                       ("roll", float(roll)), ("pitch", float(pitch)), ("tau", data.actuator_force.copy()),
                       ("tilt_deg", tilt), ("state_i", states.index(d.state)),
                       ("slot_i", slot_names.index(d.slot)), ("blend_w", d.blend_w),
                       ("vx", d.twist[0]), ("wz", d.twist[2]), ("knock_N", knock_now)):
            rec[key].append(v)
        if args.progress and k % int(5.0 / CTRL_DT) == 0:
            print("t=%5.1f s  %-7s %-22s tilt %5.1f deg  z %.3f m" %
                  (t, d.state, HB.SLOT_FILES[d.slot], tilt, z), flush=True)

    A = {k: np.asarray(v) for k, v in rec.items()}
    wall = time.time() - t_wall
    name = args.name
    # ---- measurements, all read off the simulation state -------------------------------------
    tl, zz = A["tilt_deg"], A["trunk_z"]
    up = (zz > HB.Config().upright_z_m) & (tl < HB.Config().upright_tilt_deg)
    xy = A["qpos"][:, runner.root_qadr:runner.root_qadr + 2]
    step = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    wander_mask = A["state_i"] == states.index(HB.WANDER)
    first_up = float(A["time"][np.argmax(up)]) if up.any() else None
    # NEVER LIMP, measured rather than asserted. Every tick must carry a finite target for all 14
    # joints, and no target may step further in one tick than the HD-1910 cap allows. The ticks where
    # the target does not change at all are the first tick of each cross-fade, where by definition the
    # output IS the held pose; the check is that they are all at a cross-fade start, not that there
    # are none.
    dctrl = np.abs(np.diff(A["ctrl"], axis=0))
    frozen = np.where(dctrl.sum(axis=1) == 0.0)[0] + 1
    cap_deg = np.degrees((HD1910_RPM * 2 * np.pi / 60.0) * CTRL_DT) if not args.no_limits else None
    summary = {
        "name": name, "seconds": round(n * CTRL_DT, 2), "wall_seconds": round(wall, 1),
        "robot": args.robot, "scene_file": os.path.relpath(scene_path, common.ROOT),
        "start_pose": args.start_pose, "seed": args.seed,
        "servo_limits": ("HD-1910 at 6.0 V: %.2f Nm, %.0f rpm target speed" % (HD1910_NM, HD1910_RPM))
        if not args.no_limits else "the MJCF's own XL330 actuator, no speed limit",
        "nets": {k: HB.SLOT_FILES[k] for k in HB.SLOT_FILES},
        "knocks": [_knock_outcome(k, A, brain, states) for k in knocked],
        "FIRST_UP_s": None if first_up is None else round(first_up, 2),
        "percent_of_run_upright": round(100.0 * float(up.mean()), 1),
        "percent_of_run_wandering": round(100.0 * float(wander_mask.mean()), 1),
        "distance_travelled_m": round(float(step.sum()), 3),
        "net_displacement_m": round(float(np.linalg.norm(xy[-1] - xy[0])), 3),
        "distance_while_wandering_m": round(float(step[wander_mask[:-1]].sum()), 3),
        "max_tilt_deg": round(float(tl.max()), 1), "end_tilt_deg": round(float(tl[-1]), 1),
        "end_trunk_z_m": round(float(zz[-1]), 4), "UP_AT_END": bool(up[-1]),
        "ticks": int(n),
        "ticks_with_a_finite_target_on_all_14_joints": int(np.sum(np.isfinite(A["ctrl"]).all(axis=1))),
        "max_target_step_deg": round(float(np.degrees(dctrl.max())), 3),
        "hd1910_target_step_cap_deg": None if cap_deg is None else round(float(cap_deg), 3),
        "frozen_target_ticks": {"n": int(len(frozen)),
                                "all_at_a_cross_fade_start": bool(np.all(A["blend_w"][frozen] == 0.0))
                                if len(frozen) else True},
        "peak_joint_vel_rpm": round(float(np.abs(A["qvel"][:, runner.qvel_idx]).max()) * 60 / (2 * np.pi), 1),
        "peak_torque_Nm": round(float(np.abs(A["tau"]).max()), 3),
        "max_self_contacts": int(A["nself"].max()),
        # keyed by SLOT, not by file: velstand fills two of them (get-up and balance) and keying by
        # file silently collapsed the two into one number
        "net_seconds": {"%s (%s)" % (s, HB.SLOT_FILES[s]): round(float(np.sum(A["slot_i"] == i)) * CTRL_DT, 2)
                        for i, s in enumerate(slot_names)},
        "blend_ticks": int(np.sum(A["blend_w"] < 1.0)),
        "policy_file": "huey_brain: " + " + ".join(sorted(set(HB.SLOT_FILES.values()))),
        **brain.report(),
    }
    np.savez_compressed(os.path.join(OUT, name + "_traj.npz"), scene=scene_path, robot=args.robot,
                        policy="alive", ctrl_dt=CTRL_DT, root_qadr=runner.root_qadr, **A)
    json.dump(summary, open(os.path.join(OUT, name + "_summary.json"), "w"), indent=1)
    open(os.path.join(OUT, name + "_transitions.jsonl"), "w").write(brain.transitions_jsonl())
    return summary, states, slot_names


def render(name, mp4, fps=20, size=(960, 544)):
    """Stream the frames straight into the encoder. render_video.render_traj keeps every frame in
    RAM, which is 550 MB for 200 frames of 720p and would be 3 GB for a 60 s run; this writes each
    frame as it is made and keeps the same two read-backs (frames are not blank, frames change)."""
    import imageio.v2 as iio
    import mujoco
    import render_video as RV
    A = np.load(os.path.join(OUT, name + "_traj.npz"), allow_pickle=False)
    summary = json.load(open(os.path.join(OUT, name + "_summary.json")))
    model = mujoco.MjModel.from_xml_path(str(A["scene"]))
    data = mujoco.MjData(model)
    qpos, times = A["qpos"], A["time"]
    root = int(A["root_qadr"])
    stride = max(1, int(round(1.0 / (fps * float(A["ctrl_dt"])))))
    fps_eff = 1.0 / (stride * float(A["ctrl_dt"]))
    states = [HB.FALLEN, HB.RISING, HB.BALANCE, HB.WANDER]
    slot_names = list(HB.SLOT_FILES)
    rend = RV.make_renderer(model, size)
    print("renderer:", rend.name, flush=True)
    os.makedirs(os.path.dirname(mp4), exist_ok=True)
    w = iio.get_writer(mp4, fps=fps_eff, codec="libx264", quality=8, pixelformat="yuv420p",
                       macro_block_size=8)
    means, prev, diffs, nf = [], None, [], 0
    t0 = time.time()
    for i in range(0, len(qpos), stride):
        data.qpos[:] = qpos[i]
        mujoco.mj_forward(model, data)
        trunk = data.qpos[root:root + 3]
        img = rend.frame(data, trunk)
        st = states[int(A["state_i"][i])]
        slot = slot_names[int(A["slot_i"][i])]
        blend = "" if A["blend_w"][i] >= 1.0 else "  cross-fade %.0f%%" % (100 * A["blend_w"][i])
        push = "" if not A["knock_N"][i] else "   << PUSHED %.1f N" % A["knock_N"][i]
        lines = ["HUEY ALIVE   %s   %s%s%s" % (st, HB.SLOT_FILES[slot], blend, push),
                 "t = %5.2f s   cmd vx %.2f m/s  wz %+.2f rad/s" % (times[i], A["vx"][i], A["wz"][i]),
                 "trunk z %.3f m   tilt %4.1f deg   x %+.3f m  y %+.3f m"
                 % (trunk[2], A["tilt_deg"][i], trunk[0], trunk[1]),
                 "HD-1910 limits  |  %d nets, one state machine" % len(set(HB.SLOT_FILES.values()))]
        img = RV.overlay(img, lines, bar=times[i] / times[-1])
        w.append_data(img)
        means.append(float(img.mean()))
        if prev is not None:
            diffs.append(float(np.abs(img.astype(np.int16) - prev).mean()))
        prev = img.astype(np.int16)
        nf += 1
    rend.close()
    w.close()
    assert min(means) > 5 and max(means) < 250, "blank frames: %.1f..%.1f" % (min(means), max(means))
    assert max(diffs) > 0.5, "frames do not change: max diff %.3f" % max(diffs)
    rd = iio.get_reader(mp4)
    n_back = rd.count_frames()
    f0 = rd.get_data(0)
    rd.close()
    assert n_back == nf, (n_back, nf)
    assert f0.mean() > 5, "mp4 reads back blank"
    out = {"mp4": os.path.relpath(mp4, common.ROOT), "bytes": os.path.getsize(mp4),
           "frames": nf, "frames_read_back": int(n_back), "fps": round(fps_eff, 2),
           "seconds": round(nf / fps_eff, 2), "renderer": rend.name,
           "frame_mean_intensity": [round(min(means), 1), round(max(means), 1)],
           "mean_interframe_diff": round(float(np.mean(diffs)), 3),
           "render_wall_s": round(time.time() - t0, 1)}
    summary["video"] = out
    json.dump(summary, open(os.path.join(OUT, name + "_summary.json"), "w"), indent=1)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--robot", default="ours_allcollisions")
    ap.add_argument("--start-pose", default="side_right", choices=sorted(GP.POSES))
    ap.add_argument("--name", default="huey-alive")
    ap.add_argument("--no-limits", action="store_true", help="the MJCF's own actuator, for comparison")
    ap.add_argument("--no-knocks", action="store_true")
    ap.add_argument("--use-trunk-z", action="store_true", default=True,
                    help="let the brain see the trunk height as well as the tilt (the board cannot)")
    ap.add_argument("--tilt-only", dest="use_trunk_z", action="store_false",
                    help="tilt alone, exactly what the board's IMU gives")
    ap.add_argument("--no-video", action="store_true")
    ap.add_argument("--video", default=None)
    ap.add_argument("--fps", type=int, default=20)
    ap.add_argument("--size", default="960x544")   # both divisible by 8: libx264 resizes otherwise
    ap.add_argument("--progress", action="store_true", default=True)
    ap.add_argument("--selftest", action="store_true", help="the brain's checks only, no physics")
    a = ap.parse_args()
    if a.selftest:
        raise SystemExit(HB.selftest() or HB.break_on_purpose())
    s, _, _ = run(a)
    print(json.dumps({k: s[k] for k in ("name", "seconds", "wall_seconds", "FIRST_UP_s",
                                        "percent_of_run_upright", "percent_of_run_wandering",
                                        "distance_travelled_m", "net_displacement_m", "transitions",
                                        "state_seconds", "net_seconds", "max_tilt_deg", "UP_AT_END",
                                        "peak_torque_Nm", "peak_joint_vel_rpm")}, indent=1), flush=True)
    print("transitions:", os.path.relpath(os.path.join(OUT, a.name + "_transitions.jsonl"), common.ROOT))
    if not a.no_video:
        mp4 = a.video or os.path.join(common.OUT_DIR, "videos", a.name + ".mp4")
        w, h = (int(v) for v in a.size.split("x"))
        print(json.dumps(render(a.name, mp4, a.fps, (w, h)), indent=1))


if __name__ == "__main__":
    main()
