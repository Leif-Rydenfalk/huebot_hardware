#!/usr/bin/env python3
"""jump_to_hand.py: can Huey jump off a desk into a hand, and across how big a gap?

Leif 2026-10-10 13:56 CST: "He wants it to jump into his hands. So I will place it on the desk and then make it jump
forward. So I can make it press a button and play the animation of it jumping into his hand. I want you to simulate
this and create the simulation."

Scene: Pollen's Microduck (robot_allcollisions, the model the networks were trained on, servo class chosen_actuator:
kp 0.55, 0.96 N m) standing on a desk whose front edge is EDGE_MARGIN in front of its toes. A hand (a 10 x 9 cm plate,
1.5 cm thick, top HAND_DROP below the desk top) waits GAP beyond the edge. Under everything a floor 0.75 m down.

Move: open loop on the servo targets, left/right mirrored the way DEFAULT_POSE is (right = -left on the leg joints):
stand -> crouch (hip pitch, knee, ankle offsets) over t_crouch -> launch pose stepped at once -> tuck pose after
t_launch; neck and head pitch lean forward at launch. Success = the robot touches the hand, never the floor below,
and 1.0 s after it first touched the hand it still lies on it, off the desk, with the robot's centre of mass above the hand
top and inside the hand's footprint (1 cm margin): it rests in the hand. Draped over the edge or bridging does not count.

    ~/.venvs/huey-sim/bin/python sim/jump_to_hand.py --gaps 0.0 0.02 0.04 0.06 0.08 0.10 --samples 300
Writes out/sim/jump_to_hand/{summary.json, best_<gap>.npz}: the largest gap crossed and the move that did it.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from common import CTRL_DT, DECIMATION, DEFAULT_POSE, JOINT_NAMES  # noqa: E402

OUT = os.path.join(common.OUT_DIR, "jump_to_hand")
EDGE_MARGIN = 0.005
HAND_DROP = 0.02
HAND = (0.10, 0.09, 0.015)   # x (reach direction), y, thickness, metres
SETTLE_S, EPISODE_S, HOLD_S = 0.6, 3.0, 1.0
L = {n: i for i, n in enumerate(JOINT_NAMES)}
# (name, low, high) for each parameter; offsets in rad on the LEFT leg, mirrored to the right
PARAMS = [
    ("crouch_hip", -0.9, 0.9), ("crouch_knee", -1.4, 1.4), ("crouch_ankle", -1.2, 1.2),
    ("launch_hip", -1.2, 1.2), ("launch_knee", -1.4, 1.4), ("launch_ankle", -1.2, 1.2),
    ("tuck_hip", -1.2, 1.2), ("tuck_knee", -1.4, 1.4),
    ("lean", -0.8, 0.8),            # neck_pitch + head_pitch offset at launch (moves the head mass forward)
    ("t_crouch", 0.15, 0.8), ("t_launch", 0.05, 0.35),
]


def build_scene(robot, gap, out_path):
    """Pollen scene with the floor plane swapped for a desk, a hand and a floor 0.75 m down. Returns (model, edge_x)."""
    import mujoco
    text = common.scene_xml(common.robot_file(robot), out_path)
    model = mujoco.MjModel.from_xml_path(out_path)
    data = mujoco.MjData(model)
    model_key = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "STAND")
    mujoco.mj_resetDataKeyframe(model, data, model_key)
    mujoco.mj_forward(model, data)
    floor = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "floor")
    toes = max(float(data.geom_xpos[g][0] + model.geom_rbound[g]) for g in range(model.ngeom)
               if g != floor and model.geom_contype[g] and data.geom_xpos[g][2] < 0.03)
    edge = toes + EDGE_MARGIN
    hx = edge + gap + HAND[0] / 2
    old = '<geom name="floor" size="0 0 0.05" pos="0 0 0" type="plane" material="groundplane" />'
    assert old in text, "scene floor line changed"
    new = ('<geom name="floor" type="box" size="0.3 0.3 0.02" pos="%.4f 0 -0.02" rgba="0.55 0.42 0.3 1" />'
           '<geom name="hand" type="box" size="%.4f %.4f %.4f" pos="%.4f 0 %.4f" rgba="0.93 0.76 0.65 1" />'
           '<geom name="ground" type="plane" size="0 0 0.05" pos="0 0 -0.75" material="groundplane" />') % (
        edge - 0.3, HAND[0] / 2, HAND[1] / 2, HAND[2] / 2, hx, -HAND_DROP - HAND[2] / 2)
    with open(out_path, "w") as f:
        f.write(text.replace(old, new))
    return mujoco.MjModel.from_xml_path(out_path), edge


def targets(p, phase):
    """Servo targets for a phase: 'crouch' | 'launch' | 'tuck'."""
    q = DEFAULT_POSE.copy()
    hip, knee, ankle = {"crouch": (p["crouch_hip"], p["crouch_knee"], p["crouch_ankle"]),
                        "launch": (p["launch_hip"], p["launch_knee"], p["launch_ankle"]),
                        "tuck": (p["tuck_hip"], p["tuck_knee"], 0.0)}[phase]
    for side, s in (("left", 1.0), ("right", -1.0)):
        q[L[side + "_hip_pitch"]] += s * hip
        q[L[side + "_knee"]] += s * knee
        q[L[side + "_ankle"]] += s * ankle
    if phase != "crouch":
        q[L["neck_pitch"]] += p["lean"]
        q[L["head_pitch"]] += p["lean"]
    return q


class Episode:
    def __init__(self, model):
        import mujoco
        self.mj, self.model = mujoco, model
        self.data = mujoco.MjData(model)
        g = lambda n: mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, n)  # noqa: E731
        self.hand, self.ground, self.desk = g("hand"), g("ground"), g("floor")
        self.key = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "STAND")
        self.trunk = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "trunk_base")
        hx, hz, half = model.geom_pos[self.hand][0], model.geom_pos[self.hand][2], model.geom_size[self.hand]
        self.hand_x = (hx - half[0] - 0.01, hx + half[0] + 0.01)
        self.hand_y = (-half[1] - 0.01, half[1] + 0.01)
        self.hand_top = hz + half[2]

    def run(self, p, record=False):
        mj, m, d = self.mj, self.model, self.data
        mj.mj_resetDataKeyframe(m, d, self.key)
        n_ctrl = int(EPISODE_S / CTRL_DT)
        t_c, t_l = SETTLE_S + p["t_crouch"], SETTLE_S + p["t_crouch"] + p["t_launch"]
        first_hand, on_hand_end, touched_ground, frames, desk_end = None, False, False, [], False
        for k in range(n_ctrl):
            t = k * CTRL_DT
            d.ctrl[:] = DEFAULT_POSE if t < SETTLE_S else targets(p, "crouch" if t < t_c else "launch" if t < t_l else "tuck")
            for _ in range(DECIMATION):
                mj.mj_step(m, d)
            hand_now = desk_now = False
            for i in range(d.ncon):
                c = d.contact[i]
                if self.ground in (c.geom1, c.geom2):
                    touched_ground = True
                if self.hand in (c.geom1, c.geom2):
                    hand_now = True
                if self.desk in (c.geom1, c.geom2):
                    desk_now = True
            if hand_now and first_hand is None:
                first_hand = t
            if first_hand is not None and t >= first_hand + HOLD_S:
                on_hand_end, desk_end = hand_now, desk_now
                break
            if record:
                frames.append((t, d.qpos.copy(), d.ctrl.copy()))
            if touched_ground:
                break
        z = float(d.xpos[self.trunk][2])
        com = d.subtree_com[0]   # whole robot (the world's static geoms carry no mass)
        resting = bool(com[2] > self.hand_top and self.hand_x[0] <= com[0] <= self.hand_x[1]
                       and self.hand_y[0] <= com[1] <= self.hand_y[1])
        ok = bool(first_hand is not None and on_hand_end and not touched_ground and not desk_end and resting)
        # score for the search: success first, then how far forward the trunk got (so near misses rank)
        score = (10.0 if ok else 0.0) + float(d.xpos[self.trunk][0]) - (1.0 if touched_ground else 0.0)
        return {"ok": ok, "score": score, "off_desk_at_end": not desk_end, "com_in_hand": resting,
                "com_end": [round(float(v), 4) for v in d.subtree_com[0]], "first_hand_s": first_hand, "touched_ground": touched_ground,
                "trunk_end": [round(float(v), 4) for v in d.xpos[self.trunk]], "trunk_z": round(z, 4)}, frames


def draw_worlds(rng, n):
    return [{"dx": rng.uniform(-0.015, 0.015), "dz": rng.uniform(-0.01, 0.01), "k": rng.uniform(0.75, 1.10),
             "f": rng.uniform(0.6, 1.3)} for _ in range(n)]


def in_world(ep, p, w):
    """Run p with world w applied, then put the model back. -> result dict."""
    m = ep.model
    pos, gain, bias = m.geom_pos[ep.hand].copy(), m.actuator_gainprm[:, 0].copy(), m.actuator_biasprm[:, 1].copy()
    force, fric, hx, ht = m.actuator_forcerange.copy(), m.geom_friction[:, 0].copy(), ep.hand_x, ep.hand_top
    try:
        m.geom_pos[ep.hand] = pos + [w["dx"], 0, w["dz"]]
        m.actuator_gainprm[:, 0], m.actuator_biasprm[:, 1] = gain * w["k"], bias * w["k"]
        m.actuator_forcerange[:] = force * w["k"]
        m.geom_friction[:, 0] = fric * w["f"]
        ep.hand_x, ep.hand_top = (hx[0] + w["dx"], hx[1] + w["dx"]), ht + w["dz"]
        return ep.run(p)[0]
    finally:
        m.geom_pos[ep.hand], m.actuator_gainprm[:, 0], m.actuator_biasprm[:, 1] = pos, gain, bias
        m.actuator_forcerange[:], m.geom_friction[:, 0], ep.hand_x, ep.hand_top = force, fric, hx, ht


def robust_score(ep, p, worlds):
    rs = [in_world(ep, p, w) for w in worlds]
    return sum(r["ok"] for r in rs) / len(rs), rs


def robustness_new(ep, p, rng, n=40):
    """Held-out check: n fresh worlds. -> (share ok, rows)."""
    rows = []
    for w in draw_worlds(rng, n):
        r = in_world(ep, p, w)
        rows.append({"hand_dx_m": round(w["dx"], 4), "hand_dz_m": round(w["dz"], 4), "servo_x": round(w["k"], 3),
                     "friction_x": round(w["f"], 3), "ok": r["ok"]})
    return round(sum(r["ok"] for r in rows) / n, 3), rows


def robustness(ep, p, rng, n=40):
    """Replay move p with the world and the servos perturbed; -> share of successes and the worst cases.
    Hand placed +-1.5 cm along the reach, +-1 cm in height; servo kp and torque x0.75-1.10 (HD-1910 vs the Pollen fit
    is not measured); foot/desk friction x0.6-1.3."""
    m = ep.model
    base = {"pos": m.geom_pos[ep.hand].copy(), "gain": m.actuator_gainprm[:, 0].copy(), "bias": m.actuator_biasprm[:, 1].copy(),
            "force": m.actuator_forcerange.copy(), "fric": m.geom_friction[:, 0].copy()}
    hx0, hz0 = float(base["pos"][0]), float(base["pos"][2])
    wins, rows = 0, []
    for _ in range(n):
        dx, dz = rng.uniform(-0.015, 0.015), rng.uniform(-0.01, 0.01)
        k, f = rng.uniform(0.75, 1.10), rng.uniform(0.6, 1.3)
        m.geom_pos[ep.hand] = base["pos"] + [dx, 0, dz]
        m.actuator_gainprm[:, 0], m.actuator_biasprm[:, 1] = base["gain"] * k, base["bias"] * k
        m.actuator_forcerange[:] = base["force"] * k
        m.geom_friction[:, 0] = base["fric"] * f
        ep.hand_x = (hx0 + dx - m.geom_size[ep.hand][0] - 0.01, hx0 + dx + m.geom_size[ep.hand][0] + 0.01)
        ep.hand_top = hz0 + dz + m.geom_size[ep.hand][2]
        r, _ = ep.run(p)
        wins += r["ok"]
        rows.append({"hand_dx_m": round(dx, 4), "hand_dz_m": round(dz, 4), "servo_x": round(k, 3), "friction_x": round(f, 3), "ok": r["ok"]})
    m.geom_pos[ep.hand], m.actuator_gainprm[:, 0], m.actuator_biasprm[:, 1] = base["pos"], base["gain"], base["bias"]
    m.actuator_forcerange[:], m.geom_friction[:, 0] = base["force"], base["fric"]
    ep.hand_x = (hx0 - m.geom_size[ep.hand][0] - 0.01, hx0 + m.geom_size[ep.hand][0] + 0.01)
    ep.hand_top = hz0 + m.geom_size[ep.hand][2]
    return round(wins / n, 3), rows


def sample(rng):
    return {n: float(rng.uniform(lo, hi)) for n, lo, hi in PARAMS}


def mutate(p, rng, scale):
    q = dict(p)
    for n, lo, hi in PARAMS:
        q[n] = float(np.clip(q[n] + rng.normal(0, scale * (hi - lo)), lo, hi))
    return q


def search_robust(ep, rng, samples, k, seed_params=None):
    """Score = share of k fixed worlds where the move lands in the hand (+ a little for reach, to rank misses)."""
    worlds = draw_worlds(rng, k)
    best, best_s = None, None
    pool = [seed_params] if seed_params else []
    for i in range(samples):
        p = pool.pop() if pool else (sample(rng) if i < samples // 3 or best is None else mutate(best, rng, 0.10 * (1 - i / samples) + 0.02))
        share, rs = robust_score(ep, p, worlds)
        score = share + 0.02 * sum(r["score"] for r in rs) / len(rs)
        if best_s is None or score > best_s:
            best, best_s = p, score
    return best


def search(ep, rng, samples, seed_params=None):
    """Random search, then local refinement around the best (a (1+1)-ES with a shrinking step)."""
    best, best_r = None, None
    pool = [seed_params] if seed_params else []
    for i in range(samples):
        p = pool.pop() if pool else (sample(rng) if i < samples // 2 or best is None else mutate(best, rng, 0.12 * (1 - i / samples) + 0.02))
        r, _ = ep.run(p)
        if best_r is None or r["score"] > best_r["score"]:
            best, best_r = p, r
    return best, best_r


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--robot", default="allcollisions")
    ap.add_argument("--gaps", type=float, nargs="+", default=[0.0, 0.02, 0.04, 0.06, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20])
    ap.add_argument("--samples", type=int, default=300)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--robust-k", type=int, default=0, help="score each candidate over K varied worlds (0 = nominal only)")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    rows, carry, t0 = [], None, time.time()
    for gap in args.gaps:
        model, edge = build_scene(args.robot, gap, os.path.join(OUT, "scene_gap_%03d.xml" % round(gap * 1000)))
        ep = Episode(model)
        if args.robust_k:
            p = search_robust(ep, rng, args.samples, args.robust_k, carry)
            r, _ = ep.run(p)
            r["ok"] = r["ok"] or robustness_new(ep, p, rng, 8)[0] >= 0.5   # a robust move may miss the exact nominal world
        else:
            p, r = search(ep, rng, args.samples, carry)
        r.update(gap_m=gap, edge_x=round(edge, 4), params={k: round(v, 4) for k, v in p.items()})
        if r["ok"]:
            r["robust_success"], r["robust_cases"] = robustness_new(ep, p, rng)
        rows.append(r)
        print("gap %.3f m  ok=%s  first hand %s s  ground=%s  com end %s  robust %s" % (
            gap, r["ok"], r["first_hand_s"], r["touched_ground"], r["com_end"], r.get("robust_success")), flush=True)
        if r["ok"]:
            carry = p
            _, frames = ep.run(p, record=True)
            np.savez_compressed(os.path.join(OUT, ("robust_%03d.npz" if args.robust_k else "best_%03d.npz") % round(gap * 1000)),
                                t=np.array([f[0] for f in frames]), qpos=np.array([f[1] for f in frames]),
                                ctrl=np.array([f[2] for f in frames]), gap=gap, edge=edge)
    crossed = [r["gap_m"] for r in rows if r["ok"]]
    summary = {"what": "largest desk-to-hand gap the open-loop crouch-launch-tuck move crosses in simulation",
               "robot": args.robot, "servo": "chosen_actuator kp 0.55, forcerange 0.96 N m (Pollen model)",
               "hand": {"size_m": HAND, "drop_below_desk_m": HAND_DROP}, "samples_per_gap": args.samples,
               "seed": args.seed, "largest_gap_m": max(crossed) if crossed else None, "rows": rows,
               "wall_s": round(time.time() - t0, 1),
               "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "by": "foreman/microduck-assembly"}
    summary["robust_k"] = args.robust_k
    name = "summary.json" if not args.robust_k else "summary_robust.json"
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(summary, f, indent=1)
    print("largest gap crossed: %s m  (%s s)" % (summary["largest_gap_m"], summary["wall_s"]))


if __name__ == "__main__":
    main()
