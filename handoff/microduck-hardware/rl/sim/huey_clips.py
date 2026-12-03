#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""huey_clips.py: short showcase clips of Huey in MuJoCo, driven the way the real pet software drives the legs.

Every clip is a physics run of OUR model (sim/microduck_ours_allcollisions.xml, rebuilt meshes, product
materials) under Pollen's published policies (walking, sitstand). Nothing is keyframed: the legs, the sit and
the balance are whatever the networks did. Motion comes from a scene script that sends intents in the pet
software's own format into the pet software's own Arbiter (pet/duck/intent.py, priority + deadman + clipping),
at 10 Hz, exactly as pet/duck/behaviours.py does on the UNO Q. The arbiter's winning command is what the
policy gets. The posture field selects the policy: walk/stand -> walking network, sit -> sitstand network
(held standing for 1 s under sitstand before the sit flag, as game.js does).

Senses are simulated from the sim state: the toy's bearing stands in for duck.eyes, the touch rule is
docs/PET-SOFTWARE-DESIGN.md 4.3 (|ctrl - q| on the head servos over its baseline for 0.3 s), the startle is a
gyro spike, a sound is an event (one mic: no direction, so Huey turns until it sees something).
The LED face is the UNO Q's 8 x 13 matrix, drawn as an overlay from the face state the script sets.

    $PY sim/huey_clips.py --sim [--only walk,poke]     # light: physics only, out/sim/huey/clips/<key>_traj.npz
    $PY sim/huey_clips.py --render [--only ...]        # heavy (mac-room): 1280x720 + 720x1280 mp4 + poster
    $PY sim/huey_clips.py --list
"""
import argparse
import json
import math
import os
import sys
import time
import xml.etree.ElementTree as ET

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "pet", "duck"))
import common  # noqa: E402
import intent as pet_intent  # noqa: E402  the pet software's own arbiter
from common import CTRL_DT, DECIMATION, NUM_JOINTS  # noqa: E402
from run_policy import POLICY_FILES, Policy, Runner  # noqa: E402
UNWIND_S = 1.0     # s of zero twist after the sit-stand network hands back to the walk network

OUT = os.path.join(ROOT, "out", "sim", "huey", "clips")
J = {n: i for i, n in enumerate(common.JOINT_NAMES)}
HEAD_J = [J[n] for n in ("neck_pitch", "head_pitch", "head_yaw", "head_roll")]
LIGHT_BG = "0.973 0.969 0.957"          # #f8f7f4, the Huey site's light theme

# ---------------------------------------------------------------- scene


def build_scene():
    from compare_render import studio_scene
    root = ET.fromstring(studio_scene(common.robot_file("ours_allcollisions")))
    for kf in root.findall("keyframe"):
        root.remove(kf)                      # the toy's free joint changes nq; state is set by hand
    asset = root.find("asset")
    for t in asset.findall("texture"):
        if t.get("type") == "skybox":
            t.set("rgb1", LIGHT_BG); t.set("rgb2", LIGHT_BG)
    ET.SubElement(asset, "texture", type="2d", name="floor_tex", builtin="checker", mark="none",
                  rgb1="0.66 0.65 0.63", rgb2="0.635 0.625 0.605", width="512", height="512")
    ET.SubElement(asset, "material", name="floor_mat", texture="floor_tex", texuniform="true", texrepeat="8 8",
                  reflectance="0", specular="0.05", shininess="0.1")
    vis = root.find("visual")
    for hl in vis.findall("headlight"):
        hl.set("diffuse", "0.38 0.38 0.38"); hl.set("ambient", "0.30 0.30 0.30")
    for h in vis.findall("rgba"):
        h.set("haze", LIGHT_BG + " 1")
    for g in vis.findall("global"):
        g.set("offwidth", "1920"); g.set("offheight", "1920")
    wb = root.find("worldbody")
    ET.SubElement(wb, "light", pos="0.3 -0.3 1.5", dir="-0.2 0.2 -1", directional="true",
                  diffuse="0.35 0.35 0.35", castshadow="true")
    ET.SubElement(wb, "geom", name="floor", type="plane", size="0 0 0.05", material="floor_mat",
                  rgba="1 1 1 1")
    # toy ball: a real free body the duck can bump (15 g, 35 mm radius)
    ball = ET.SubElement(wb, "body", name="toy_ball", pos="2 2 0.035")
    ET.SubElement(ball, "freejoint", name="toy_ball_free")
    ET.SubElement(ball, "geom", name="toy_ball", type="sphere", size="0.035", mass="0.015",
                  rgba="0.93 0.33 0.18 1", friction="0.6 0.01 0.001")
    # wand toy: mocap, a pom-pom on a stick held by someone off screen
    wand = ET.SubElement(wb, "body", name="wand", mocap="true", pos="3 3 0.3")
    ET.SubElement(wand, "geom", type="sphere", size="0.025", rgba="0.20 0.45 0.90 1", contype="0", conaffinity="0")
    ET.SubElement(wand, "geom", type="capsule", fromto="0 0 0.02 0.06 0 0.35", size="0.004",
                  rgba="0.55 0.42 0.30 1", contype="0", conaffinity="0")
    # finger: mocap, collides, for pats and pokes
    fing = ET.SubElement(wb, "body", name="finger", mocap="true", pos="3 -3 0.5")
    ET.SubElement(fing, "geom", name="finger", type="capsule", fromto="0 0 0 0 0 0.12", size="0.009",
                  rgba="0.96 0.80 0.69 1", friction="0.3 0.01 0.001")
    # sound rings: mocap, visual only; sizes and alphas changed per frame at render time
    snd = ET.SubElement(wb, "body", name="sound", mocap="true", pos="5 5 0.002")
    for k in range(3):
        ET.SubElement(snd, "geom", name="ring%d" % k, type="cylinder", size="0.05 0.0008",
                      rgba="0.20 0.45 0.90 0", contype="0", conaffinity="0")
    ET.SubElement(snd, "geom", name="speaker", type="box", size="0.03 0.03 0.04", pos="0 0 0.04",
                  rgba="0.25 0.25 0.27 1", contype="0", conaffinity="0")
    return ET.tostring(root, encoding="unicode")


# ---------------------------------------------------------------- LED faces (8 rows x 13 cols, UNO Q matrix)

def _face(rows):
    return [[c == "#" for c in r] for r in rows]


FACES = {
    "open": _face([".............", "..##.....##..", ".####...####.", ".####...####.", ".####...####.",
                   "..##.....##..", ".............", "............."]),
    "look_l": _face([".............", ".##.....##...", "####...####..", "####...####..", "####...####..",
                     ".##.....##...", ".............", "............."]),
    "look_r": _face([".............", "...##.....##.", "..####...####", "..####...####", "..####...####",
                     "...##.....##.", ".............", "............."]),
    "happy": _face([".............", ".............", "..##.....##..", ".#..#...#..#.", "#....#.#....#",
                    ".............", "....#...#....", ".....###....."]),
    "surprised": _face([".###.....###.", "#...#...#...#", "#...#...#...#", "#...#...#...#", ".###.....###.",
                        ".............", ".....###.....", ".....###....."]),
    "sleepy": _face([".............", ".............", ".............", ".####...####.", ".............",
                     ".............", ".........###.", "..........#.."]),
    "sleep": _face(["..........###", "...........#.", "..........###", ".####...####.", ".............",
                    ".............", ".............", "............."]),
    "curious": _face([".............", "..##......#..", ".####....###.", ".####...#####", ".####....###.",
                      "..##......#..", ".............", "............."]),
    "love": _face([".............", ".##.#...##.#.", "#######.#####", "#######.#####", ".#####...###.",
                   "..###.....#..", "...#.........", "............."]),
}

# ---------------------------------------------------------------- the sim


class Sim:
    def __init__(self):
        import mujoco
        self.mj = mujoco
        self.xml = build_scene()
        self.model = mujoco.MjModel.from_xml_string(self.xml, {})
        self.data = mujoco.MjData(self.model)
        m, d = self.model, self.data
        self.run = Runner(m, d)
        ra = self.run.root_qadr
        d.qpos[ra:ra + 7] = [0, 0, 0.12, 1, 0, 0, 0]
        d.qpos[self.run.qpos_idx] = common.DEFAULT_POSE
        d.ctrl[:] = common.DEFAULT_POSE
        self.bid = lambda n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, n)
        self.mocap = {n: int(m.body_mocapid[self.bid(n)]) for n in ("wand", "finger", "sound")}
        bj = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, "toy_ball_free")
        self.ball_q = int(m.jnt_qposadr[bj])
        self.head_bid = self.bid("jaw_soft")          # the head's last body in our MJCF
        assert self.head_bid >= 0
        self.finger_gid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "finger")
        mujoco.mj_forward(m, d)
        self.pol = {k: Policy(os.path.join(common.POLICY_DIR, POLICY_FILES[k])) for k in ("walking", "sitstand")}
        self.t = 0.0
        self.arb = pet_intent.Arbiter(clock=lambda: self.t)
        self.mode = "walking"          # walking | sitstand
        self.sit_flag = 0
        self.sit_req_t = None
        self.stand_req_t = None
        self.face = "open"
        self.caption = ""
        self.sound_t = None
        self.sound_pos = None
        self.rec = []
        self.events = []
        self.touch_err = []           # head servo error history for the 4.3 rule

    # --- senses
    def trunk_xy_yaw(self):
        d = self.data
        ra = self.run.root_qadr
        w, x, y, z = d.qpos[ra + 3:ra + 7]
        yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
        return d.qpos[ra], d.qpos[ra + 1], yaw

    def bearing(self, p):
        """bearing (rad, + = left) and distance from the trunk to world point p, plus head-relative elevation."""
        x, y, yaw = self.trunk_xy_yaw()
        dx, dy = p[0] - x, p[1] - y
        b = math.atan2(dy, dx) - yaw
        b = (b + math.pi) % (2 * math.pi) - math.pi
        hz = float(self.data.xpos[self.head_bid][2])
        dist = math.hypot(dx, dy)
        el = math.atan2(p[2] - hz, max(dist, 1e-3))
        return b, dist, el

    def ball_pos(self):
        return self.data.qpos[self.ball_q:self.ball_q + 3].copy()

    def head_touch(self):
        """PET-SOFTWARE-DESIGN 4.3: per head servo |ctrl - q| above its walking baseline for 0.3 s = a hand on it."""
        e = np.abs(self.data.ctrl[HEAD_J] - self.data.qpos[np.array(self.run.qpos_idx)[HEAD_J]])
        self.touch_err.append(float(e.max()))
        if len(self.touch_err) < 60:
            return False, 0.0
        base = float(np.median(self.touch_err[:-15][-250:]))
        recent = self.touch_err[-15:]                     # 0.3 s at 50 Hz
        return all(v > base + 0.035 for v in recent), float(recent[-1] - base)

    def finger_contact(self):
        d = self.data
        return any(self.finger_gid in (d.contact[i].geom1, d.contact[i].geom2) for i in range(d.ncon))

    def gyro_norm(self):
        g = self.run.gyro_adr
        return float(np.linalg.norm(self.data.sensordata[g:g + 3]))

    # --- actuation
    def send(self, msg):
        self.arb.offer(dict(msg, ttl_s=0.5))

    def place(self, name, pos):
        self.data.mocap_pos[self.mocap[name]] = pos

    def place_ball(self, pos):
        q = self.ball_q
        self.data.qpos[q:q + 7] = [pos[0], pos[1], 0.035, 1, 0, 0, 0]
        self.data.qvel[self.model.jnt_dofadr[self.mj.mj_name2id(self.model, self.mj.mjtObj.mjOBJ_JOINT,
                                                                  "toy_ball_free")]:][:6] = 0

    def step(self):
        """one 50 Hz tick: arbiter -> posture/policy -> obs -> ONNX -> ctrl -> 4 physics steps."""
        cmd = self.arb.command()
        posture = cmd["posture"]
        self.run.head_target[:] = [cmd["head"][k] for k in pet_intent.HEAD_KEYS]
        # Rising under the sit-stand network, the head stays home: a roll's tilted head (head_roll 0.3, yaw -0.4)
        # fed to it mid-rise tipped Huey over backwards, 106 deg (sim/huey_transitions.py sleep -> roll,
        # 2026-10-05). Pollen's manifest notes the same failure for its sit-stand net before v6.
        if self.mode == "sitstand" and posture != "sit":
            self.run.head_target[:] = 0.0
        if posture == "sit":
            if self.mode == "walking":
                self.mode, self.sit_req_t, self.sit_flag = "sitstand", self.t, 0
            if self.sit_req_t is not None and self.t - self.sit_req_t >= 1.0:
                self.sit_flag = 1
            self.stand_req_t = None
        elif self.mode == "sitstand":
            self.sit_flag = 0
            if self.stand_req_t is None:
                self.stand_req_t = self.t
            if self.t - self.stand_req_t > 3.0:
                self.mode, self.sit_req_t = "walking", None
                self.walk_from_t = self.t
        if self.mode == "walking":
            twist = (0.0, 0.0, 0.0) if posture == "stand" else (cmd["vx"], cmd["vy"], cmd["wz"])
            # Pollen's manifest gives sitstand unwind_s 1.0: the walk network gets a still second after taking
            # over from the sit-stand network. Without it a 1.5 rad/s spin straight off a stand-up tipped Huey
            # over (sim/huey_transitions.py, sleep -> roll, 96 deg, 2026-10-05).
            if self.t - getattr(self, "walk_from_t", -9.0) < UNWIND_S:
                twist = (0.0, 0.0, 0.0)
            o = self.run.obs(twist)
            a = self.pol["walking"](o)
            self.run.apply(a, self.pol["walking"].action_scale)
        else:
            o = self.run.obs(sit_flag=self.sit_flag)
            a = self.pol["sitstand"](o)
            self.run.apply(a, self.pol["sitstand"].action_scale)
        for _ in range(DECIMATION):
            self.mj.mj_step(self.model, self.data)
        self.t += CTRL_DT
        self.record(cmd)

    def record(self, cmd):
        d = self.data
        ra = self.run.root_qadr
        roll, pitch = common.quat_to_roll_pitch(d.qpos[ra + 3:ra + 7])
        self.rec.append({
            "t": round(self.t, 3), "qpos": d.qpos.copy(), "mocap": d.mocap_pos.copy(), "face": self.face,
            "caption": self.caption, "mode": self.mode, "sit": self.sit_flag, "why": cmd.get("why", ""),
            "sound_age": None if self.sound_t is None else self.t - self.sound_t,
            "z": float(d.qpos[ra + 2]), "roll": float(roll), "pitch": float(pitch),
        })


# ---------------------------------------------------------------- scene scripts (each yields once per 50 Hz tick)

def every(sim, hz=10):
    return int(round(sim.t / CTRL_DT)) % int(round(1 / (hz * CTRL_DT))) == 0


def look_at(sim, p, gain=1.0):
    b, dist, el = sim.bearing(p)
    yaw = max(-1.2, min(1.2, gain * b))
    pitch = max(-0.6, min(0.6, -el))
    return {"head_yaw": yaw, "head_pitch": pitch}, b, dist


def sc_walk(sim):
    sim.caption, sim.face = "walking network, 0.25 m/s", "open"
    while sim.t < 9:
        if every(sim):
            sim.send({"source": "behaviour:walk", "vx": 0.25 if sim.t > 0.5 else 0.0})
        yield


def sc_turn(sim):
    sim.face = "open"
    while sim.t < 9:
        wz = 1.0 if sim.t < 4.5 else -1.0
        sim.caption = "turn left" if wz > 0 else "turn right"
        sim.face = "look_l" if wz > 0 else "look_r"
        if every(sim):
            sim.send({"source": "behaviour:turn", "wz": wz if sim.t > 0.5 else 0, "vx": 0.05,
                      "head": {"head_yaw": 0.4 * np.sign(wz)}})
        yield


def sc_idle(sim):
    sim.caption = "idle: standing, breathing"
    while sim.t < 8:
        sim.face = "sleepy" if (sim.t % 3.0) < 0.15 else "open"     # blink
        if every(sim):
            sim.send({"source": "behaviour:idle", "posture": "stand",
                      "head": {"neck_pitch": 0.06 * math.sin(sim.t * 1.3), "head_roll": 0.05 * math.sin(sim.t * 0.7)}})
        yield


def sc_look(sim):
    sim.caption = "look around"
    seq = [(0.0, 0, 0), (1.0, 1.0, 0.1), (2.6, -1.0, 0.1), (4.2, 0.0, -0.4), (5.6, 0.6, 0.3), (7.0, 0, 0)]
    while sim.t < 8.5:
        k = max(i for i, s in enumerate(seq) if s[0] <= sim.t)
        _, yaw, pitch = seq[k]
        sim.face = "look_l" if yaw > 0.3 else "look_r" if yaw < -0.3 else "curious" if pitch else "open"
        if every(sim):
            sim.send({"source": "behaviour:look", "posture": "stand", "head": {"head_yaw": yaw, "head_pitch": pitch}})
        yield


def sc_sitstand(sim):
    while sim.t < 11:
        sit = 1.0 <= sim.t < 6.0
        sim.caption = "sit" if sit else "stand"
        sim.face = "sleepy" if sit and sim.t > 3 else "open"
        if every(sim):
            sim.send({"source": "behaviour:sit", "posture": "sit" if sit else "stand"})
        yield


def sc_attention(sim):
    """head tracks a pom-pom on a stick; the body turns when it leaves +/-35 deg (follow law, design 4.1)."""
    sim.caption = "attention: tracks the toy"
    while sim.t < 11:
        a = 0.35 * sim.t
        p = np.array([0.30 * math.cos(1.1 * math.sin(a)), 0.32 * math.sin(1.1 * math.sin(a)),
                      0.17 + 0.07 * math.sin(2.3 * a)])
        sim.place("wand", p)
        head, b, _ = look_at(sim, p)
        sim.face = "look_l" if b > 0.35 else "look_r" if b < -0.35 else "curious"
        # turning in place needs |wz| >= 1.0: 0.8 sits in the walking network's stand-still band (measured)
        wz = math.copysign(1.0, b) if abs(b) > 0.6 else 0.0
        if every(sim):
            sim.send({"source": "behaviour:attention", "wz": wz, "head": head})
        yield


def sc_approach(sim):
    """sees a ball, walks to it with the follow law (wz = 1.5 b, vx from distance), nudges it."""
    sim.place_ball((0.75, 0.30))
    reached = False
    while sim.t < 14:
        bp = sim.ball_pos()
        head, b, d = look_at(sim, bp + [0, 0, 0.0])
        if sim.t < 1.2:
            sim.caption, sim.face = "spots a ball", "surprised" if sim.t > 0.5 else "open"
            msg = {"source": "behaviour:approach", "posture": "stand", "head": head}
        elif d > 0.17 and not reached:
            sim.caption, sim.face = "goes to the ball (%.2f m)" % d, "curious"
            vx = max(0.0, min(0.25, 0.4 * (d - 0.10) + 0.18))
            msg = {"source": "behaviour:approach", "vx": vx, "wz": max(-1, min(1, 1.5 * b)), "head": head}
        else:
            if not reached:
                sim.events.append({"t": round(sim.t, 2), "event": "reached ball", "d_m": round(d, 3)})
            reached = True
            sim.caption, sim.face = "got it!", "happy"
            msg = {"source": "behaviour:approach", "posture": "stand", "head": {"head_pitch": 0.35}}
        if every(sim):
            sim.send(msg)
        yield


def sc_poke(sim):
    """a finger pats the head 3 times (4.3 touch rule fires -> happy), then a push on the trunk (gyro -> startled).
    The finger comes straight down over the head until it touches, presses 15 mm more, lifts: a real contact."""
    state, t_state = "wait", 0.0
    pat = {"xy": None, "z": None, "touched_at": None}
    n_pats = 0
    while sim.t < 12:
        hp = sim.data.xpos[sim.head_bid].copy()
        if 1.2 <= sim.t < 6.0 and n_pats < 3:
            if pat["xy"] is None:
                pat.update(xy=hp[:2].copy(), z=hp[2] + 0.12, touched_at=None)
            if pat["touched_at"] is None:
                pat["z"] -= 0.25 * CTRL_DT
                if sim.finger_contact():
                    pat["touched_at"] = pat["z"]
            else:
                # a stroke, not a tap: press 12 mm over 0.6 s, then lift (4.3 needs 0.3 s of error)
                pat["z"] -= 0.02 * CTRL_DT
                if pat["z"] < pat["touched_at"] - 0.012:
                    n_pats += 1
                    pat["xy"] = None
            if pat["xy"] is not None:
                sim.place("finger", [pat["xy"][0], pat["xy"][1], pat["z"]])
            else:
                sim.place("finger", hp + [0, 0, 0.12])
        else:
            sim.place("finger", hp + [0.0, 0.0, 0.12 if sim.t < 5.5 else 0.6])
        touched, excess = sim.head_touch()
        if touched and state == "wait":
            state, t_state = "petted", sim.t
            sim.events.append({"t": round(sim.t, 2), "event": "touch rule 4.3 fired", "excess_rad": round(excess, 3),
                               "finger_in_contact": sim.finger_contact()})
        if 7.0 <= sim.t < 7.1:
            sim.data.xfrc_applied[sim.run.trunk_id] = [0, 6.0, 0, 0, 0, 0]
        else:
            sim.data.xfrc_applied[sim.run.trunk_id] = 0
        if sim.gyro_norm() > 1.5 and state != "startled" and sim.t > 6.9:
            state, t_state = "startled", sim.t
            sim.events.append({"t": round(sim.t, 2), "event": "startle (gyro)", "gyro_rad_s": round(sim.gyro_norm(), 2)})
        if state == "petted" and sim.t - t_state > 4.0:
            state = "calm"
        if state == "startled" and sim.t - t_state > 3.0:
            state = "calm"
        head = {"head_pitch": -0.25}
        if state == "wait":
            sim.caption = "a hand comes closer" if sim.t > 0.8 else "standing"
            sim.face = "curious" if sim.t > 0.8 else "open"
        elif state == "petted":
            sim.caption, sim.face = "petted: happy quack", "love" if sim.t - t_state < 1.5 else "happy"
            head = {"head_pitch": -0.25, "head_roll": 0.15}
        elif state == "startled":
            sim.caption, sim.face = "pushed: startled, looks round", "surprised"
            head = {"head_yaw": -0.9, "neck_pitch": 0.15}
        else:
            sim.caption, sim.face = "calm again", "open"
        if every(sim):
            src = "hand:touch" if state in ("petted", "startled") else "behaviour:idle"
            sim.send({"source": src, "posture": "stand", "head": head})
        yield


def sc_sound(sim):
    """a sound off to the left: ears perk (head up), one mic has no direction, so it turns in place until it
    SEES the source (bearing within 20 deg), then looks at it."""
    spk = np.array([0.05, 0.55, 0.0])
    sim.place("sound", spk)
    state = "quiet"
    while sim.t < 12:
        if 1.5 <= sim.t and sim.sound_t is None:
            sim.sound_t = sim.t
            sim.events.append({"t": round(sim.t, 2), "event": "sound"})
            state = "heard"
        b, d, _ = sim.bearing(spk + [0, 0, 0.04])
        head = {}
        wz = 0.0
        if state == "quiet":
            sim.caption, sim.face = "quiet", "open"
        elif state == "heard":
            sim.caption, sim.face = "hears a sound", "surprised"
            head = {"head_pitch": -0.3, "neck_pitch": -0.1}
            if sim.t - sim.sound_t > 1.0:
                state = "search"
        elif state == "search":
            sim.caption, sim.face = "turns to find it", "curious"
            wz = 1.0
            if abs(b) < 0.35:
                state = "found"
                sim.events.append({"t": round(sim.t, 2), "event": "sees the source", "bearing_deg": round(math.degrees(b), 1)})
        else:
            sim.caption, sim.face = "found it", "happy"
            head, _, _ = look_at(sim, spk + [0, 0, 0.04])
        if every(sim):
            sim.send({"source": "behaviour:sound", "wz": wz, "posture": "walk" if wz else "stand", "head": head})
        yield


def sc_sleep(sim):
    """nap: sit, head down, Z face; a sound wakes it: eyes open, stands, looks round."""
    spk = np.array([0.35, -0.35, 0.0])
    sim.place("sound", spk)
    while sim.t < 15:
        if sim.t < 1.0:
            sim.caption, sim.face, msg = "sleepy", "sleepy", {"posture": "stand", "head": {"head_pitch": -0.3}}
        elif sim.t < 8.0:
            sim.caption = "nap"
            sim.face = "sleep" if (sim.t % 1.6) < 0.8 else "sleepy"
            msg = {"posture": "sit", "head": {"neck_pitch": -0.4, "head_pitch": -0.5}}
        else:
            if sim.sound_t is None:
                sim.sound_t = sim.t
                sim.events.append({"t": round(sim.t, 2), "event": "wake sound"})
            age = sim.t - sim.sound_t
            if age < 1.2:
                sim.caption, sim.face = "a sound wakes it", "surprised"
                msg = {"posture": "sit", "head": {"head_pitch": 0.1}}
            else:
                sim.caption = "awake"
                sim.face = "look_r" if age > 4.5 else "open"
                msg = {"posture": "stand", "head": {"head_yaw": -0.7 if age > 4.5 else 0.0}}
        if every(sim):
            sim.send(dict(msg, source="behaviour:nap"))
        yield


def sc_faces(sim):
    """the LED face moods while Huey stands and gestures with its head."""
    seq = [("open", {}), ("happy", {"head_roll": 0.2}), ("curious", {"head_pitch": -0.3, "head_roll": -0.2}),
           ("surprised", {"neck_pitch": 0.2}), ("love", {"head_roll": 0.25}), ("sleepy", {"head_pitch": -0.4}),
           ("look_l", {"head_yaw": 0.8}), ("look_r", {"head_yaw": -0.8}), ("open", {})]
    while sim.t < 13.5:
        face, head = seq[min(len(seq) - 1, int(sim.t / 1.5))]
        sim.face, sim.caption = face, "LED face: " + face.replace("_", " ")
        if every(sim):
            sim.send({"source": "behaviour:faces", "posture": "stand", "head": head})
        yield


CLIPS = {
    "walk": ("Huey walks", sc_walk, "a"),
    "turn": ("Turning on the spot", sc_turn, "a"),
    "idle": ("Just standing around", sc_idle, "a"),
    "look": ("Looking around", sc_look, "a"),
    "sitstand": ("Sit down, stand up", sc_sitstand, "a"),
    "attention": ("Eyes on the toy", sc_attention, "b"),
    "approach": ("Goes for the ball", sc_approach, "b"),
    "poke": ("Pat it, push it", sc_poke, "b"),
    "sound": ("What was that sound?", sc_sound, "b"),
    "sleep": ("Nap, then wake up", sc_sleep, "b"),
    "faces": ("Its LED face", sc_faces, "b"),
}


def run_clip(key):
    sim = Sim()
    title, fn, group = CLIPS[key]
    t0 = time.time()
    for _ in fn(sim):
        sim.step()
        if not np.isfinite(sim.data.qpos).all():
            raise SystemExit("%s: NaN at t=%.2f" % (key, sim.t))
    os.makedirs(OUT, exist_ok=True)
    zs = np.array([r["z"] for r in sim.rec])
    tilt = np.degrees(np.maximum(np.abs([r["roll"] for r in sim.rec]), np.abs([r["pitch"] for r in sim.rec])))
    ra = sim.run.root_qadr
    q0, q1 = sim.rec[0]["qpos"], sim.rec[-1]["qpos"]
    summ = {"key": key, "title": title, "group": group, "seconds": round(sim.t, 2), "frames_50hz": len(sim.rec),
            "walked_m": round(float(np.hypot(*(q1[ra:ra + 2] - q0[ra:ra + 2]))), 3),
            "trunk_z_min_m": round(float(zs.min()), 4), "max_tilt_deg": round(float(tilt.max()), 1),
            "fell_outside_sit": bool(any(r["z"] < 0.06 and r["mode"] == "walking" for r in sim.rec) or tilt.max() > 60),
            "sat_min_z_m": (round(float(min(r["z"] for r in sim.rec if r["sit"])), 4) if any(r["sit"] for r in sim.rec) else None),
            "events": sim.events, "wall_s": round(time.time() - t0, 2),
            "driver": "pet/duck/intent.py Arbiter, 10 Hz intents; policies walking + sitstand (sim/policies)",
            "model": "sim/microduck_ours_allcollisions.xml"}
    np.savez_compressed(os.path.join(OUT, key + "_traj.npz"),
                        t=np.array([r["t"] for r in sim.rec]), qpos=np.array([r["qpos"] for r in sim.rec]),
                        mocap=np.array([r["mocap"] for r in sim.rec]),
                        meta=json.dumps({"rec": [{k: r[k] for k in ("face", "caption", "mode", "sound_age")}
                                                  for r in sim.rec], "summary": summ}))
    open(os.path.join(OUT, "scene.xml"), "w").write(sim.xml)
    json.dump(summ, open(os.path.join(OUT, key + "_summary.json"), "w"), indent=1)
    return summ


# ---------------------------------------------------------------- render

SIZES = {"16x9": (1280, 720), "9x16": (720, 1280)}
CAM = {  # azimuth, elevation, distance (landscape); portrait gets 1.25x distance
    "walk": (150, -14, 0.62), "turn": (160, -16, 0.55), "idle": (155, -10, 0.45), "look": (175, -8, 0.42),
    "sitstand": (120, -12, 0.50), "attention": (200, -14, 0.75), "approach": (100, -22, 0.85),
    "poke": (140, -26, 0.62), "sound": (150, -24, 0.80), "sleep": (130, -14, 0.52), "faces": (180, -6, 0.42),
}
FOCUS = {
    "approach": lambda m, d: d.xpos[_bid(m, "toy_ball")],
    "sound": lambda m, d: d.xpos[_bid(m, "sound")],
}


def _bid(m, n):
    import mujoco
    return mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, n)


INK = (28, 27, 25)
ACC = (200, 80, 30)


def _font(px, bold=False):
    from PIL import ImageFont
    for p in ("/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            return ImageFont.truetype(p, px, index=1 if bold else 0)
        except Exception:  # noqa: BLE001
            continue
    return ImageFont.load_default()


def draw_overlay(img, title, caption, face, W, H):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img, "RGBA")
    s = min(W, H) / 720.0
    pad = int(28 * s)
    d.text((pad, pad), title, font=_font(int(34 * s), True), fill=INK)
    d.text((pad, pad + int(44 * s)), caption, font=_font(int(24 * s)), fill=(90, 86, 80))
    # LED matrix panel, bottom right
    cell = int(11 * s)
    gap = max(1, int(2 * s))
    pw, ph = max(13 * cell + pad, int(215 * s)), 8 * cell + pad + int(26 * s)
    x0, y0 = W - pw - pad, H - ph - pad
    d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=int(14 * s), fill=(22, 22, 24, 235))
    gx, gy = x0 + pad // 2, y0 + pad // 2
    for r, row in enumerate(FACES[face]):
        for c, on in enumerate(row):
            cx, cy = gx + c * cell, gy + r * cell
            d.rectangle([cx + gap, cy + gap, cx + cell - gap, cy + cell - gap],
                        fill=(255, 150, 60, 255) if on else (60, 58, 56, 255))
    d.text((gx, gy + 8 * cell + int(6 * s)), "LED face (UNO Q matrix)", font=_font(int(15 * s)), fill=(200, 196, 190))
    d.text((pad, H - pad - int(22 * s)), "Huey in MuJoCo, real physics, real walking network",
           font=_font(int(17 * s)), fill=(120, 116, 110))


def render_clip(key, fps=25):
    import imageio.v2 as imageio
    import mujoco
    from PIL import Image
    z = np.load(os.path.join(OUT, key + "_traj.npz"))
    meta = json.loads(str(z["meta"]))
    recs, summ = meta["rec"], meta["summary"]
    model = mujoco.MjModel.from_xml_path(os.path.join(OUT, "scene.xml")) if False else \
        mujoco.MjModel.from_xml_string(build_scene(), {})
    data = mujoco.MjData(model)
    rings = [mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "ring%d" % k) for k in range(3)]
    trunk = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "trunk_base")
    step = max(1, int(round(1 / (fps * CTRL_DT))))
    idx = list(range(0, len(recs), step))
    out = {}
    title = CLIPS[key][0]
    for tag, (W, H) in SIZES.items():
        r = mujoco.Renderer(model, H, W)
        cam = mujoco.MjvCamera()
        az, el, dist = CAM[key]
        cam.azimuth, cam.elevation = az, el
        cam.distance = dist * 1.2 * ((1.7 if key in FOCUS else 1.1) if H > W else 1.0)
        opt = mujoco.MjvOption()
        look = None
        mp4 = os.path.join(OUT, "%s_%s.mp4" % (key, tag))
        wr = imageio.get_writer(mp4, fps=fps, codec="libx264", quality=8, macro_block_size=8,
                                ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
        means = []
        poster = None
        for n, i in enumerate(idx):
            data.qpos[:] = z["qpos"][i]
            data.mocap_pos[:] = z["mocap"][i]
            sa = recs[i]["sound_age"]
            for k, g in enumerate(rings):
                a = None if sa is None else sa - 0.25 * k
                if a is None or a < 0 or a > 1.6:
                    model.geom_rgba[g][3] = 0
                else:
                    model.geom_size[g][0] = 0.05 + 0.22 * (a % 0.8) / 0.8
                    model.geom_rgba[g][3] = 0.55 * (1 - (a % 0.8) / 0.8)
            mujoco.mj_forward(model, data)
            tp = data.xpos[trunk].copy()
            if key in FOCUS:               # keep the prop in frame: look between Huey and it
                tp = 0.5 * (tp + FOCUS[key](model, data))
            look = tp.copy() if look is None else look + 0.12 * (tp - look)
            cam.lookat[:] = [look[0], look[1], 0.15]
            r.update_scene(data, cam, opt)
            px = r.render()
            img = Image.fromarray(px)
            draw_overlay(img, title, recs[i]["caption"], recs[i]["face"], W, H)
            arr = np.asarray(img)
            means.append(float(arr.mean()))
            wr.append_data(arr)
            if n == len(idx) // 2:
                poster = img
        wr.close()
        r.close()
        png = os.path.join(OUT, "%s_%s.png" % (key, tag))
        poster.save(png)
        # read the video back: frame count and not blank / not frozen
        rd = imageio.get_reader(mp4)
        frames = [np.asarray(f) for f in rd]
        rd.close()
        diffs = [float(np.abs(frames[k + 1].astype(int) - frames[k].astype(int)).mean()) for k in range(0, len(frames) - 1, 10)]
        ok = len(frames) == len(idx) and min(means) > 40 and max(diffs) > 0.05
        out[tag] = {"mp4": mp4, "poster": png, "frames": len(frames), "expected": len(idx), "fps": fps,
                    "bytes": os.path.getsize(mp4), "max_frame_diff": round(max(diffs), 3), "readback_ok": ok}
        print(key, tag, out[tag], flush=True)
        if not ok:
            raise SystemExit("%s %s failed read-back" % (key, tag))
    return {"key": key, "title": title, "summary": summ, "videos": out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", default=None)
    ap.add_argument("--fps", type=int, default=25)
    a = ap.parse_args()
    keys = a.only.split(",") if a.only else list(CLIPS)
    if a.list:
        for k, (t, _, g) in CLIPS.items():
            print(g, k, t)
        return
    if a.sim:
        for k in keys:
            s = run_clip(k)
            print(json.dumps({x: s[x] for x in ("key", "seconds", "walked_m", "trunk_z_min_m", "max_tilt_deg",
                                                "fell_outside_sit", "sat_min_z_m", "events", "wall_s")}), flush=True)
    if a.render:
        res = {}
        p = os.path.join(OUT, "render.json")
        if os.path.exists(p):
            res = json.load(open(p))
        for k in keys:
            res[k] = render_clip(k, a.fps)
            json.dump(res, open(p, "w"), indent=1)


if __name__ == "__main__":
    main()
