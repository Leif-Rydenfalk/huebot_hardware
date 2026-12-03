#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""huey_day.py: a day in Huey's life, in a MuJoCo kitchen, driven by Huey's own pet brain (Leif 2026-10-04 18:23).

"i want to see it running around in a kitchen playing with a cat and getting petted and doing rolls and running
and sleeping and asking for a charger - just like how a cat goes crazy when its hungry huey should go crazy when
the battery is dying"

What is real and what is scripted:
  Huey      REAL. OUR model (sim/microduck_ours_allcollisions.xml) in the colours of Leif's painted Huey, under
            Pollen's published walking + sitstand networks at 50 Hz. Nothing about Huey is keyframed. Its
            decisions come from pet/brain/engine.py (the code that runs on the UNO Q) at 10 Hz, through
            pet/duck/intent.py's Arbiter, exactly as on the robot.
  senses    SIMULATED from the physics state: camera = objects inside 70 deg / 3 m (dock marker 4.5 m) with a
            ray-cast occlusion check; ToF = a ray straight ahead at 6 cm height; IMU gyro = MuJoCo's gyro
            sensor; touch = the hand's geoms in contact with Huey OR the 4.3 head-servo rule; battery =
            pet/brain/world.Battery (12.8 Wh pack from Leif, ESTIMATED draw), time-compressed per scene and said on screen.
  world     SCRIPTED: the cat (mocap bodies with a procedural walk, sit, loaf and paw-bat; its paw physically
            hits the real ball), the person's hand, the clock and each scene's starting needs.
  sounds    pet/brain/beeps.py, the same procedural sounds the robot plays, mixed into each clip's audio at the
            moment the brain asked for them (a fresh variation each time).

    $PY sim/huey_day.py --list
    $PY sim/huey_day.py --sim [--only morning,cat]       # physics + brain, out/sim/huey/day/<key>_traj.npz
    $PY sim/huey_day.py --render [--only ...] [--sizes 16x9,9x16]   # HEAVY: through mac-room
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time
import wave
import xml.etree.ElementTree as ET

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "pet", "duck"))
sys.path.insert(0, os.path.join(ROOT, "pet", "brain"))
import common  # noqa: E402
import huey_clips as hc  # noqa: E402   Sim (policy loop), faces, fonts
import beeps  # noqa: E402
from engine import Brain, Senses, wrap  # noqa: E402
from routine import Routine  # noqa: E402
from world import Battery  # noqa: E402
from common import CTRL_DT  # noqa: E402

OUT = os.path.join(ROOT, "out", "sim", "huey", "day")

# Leif's painted Huey, 2026-10-04 (docs/img/huey-painted-2026-10-04/IMG_7700-7702): poured marble paint in
# orange, mint, pink, lilac, sunflower yellow and white over every printed shell; black servos. MuJoCo's meshes
# carry no UVs, so each printed part gets one of these colours (solid), not the marbling itself.
PAINT = [(0.95, 0.47, 0.13), (0.50, 0.85, 0.78), (0.96, 0.64, 0.75), (0.60, 0.48, 0.85), (0.97, 0.77, 0.10),
         (0.98, 0.97, 0.94), (0.95, 0.47, 0.13), (0.50, 0.85, 0.78)]

# kitchen layout (m). Huey stands about 0.2 m tall, the cat 0.25 m at the shoulder.
DOCK = (-0.70, -0.25)            # charging pads centre; the dock's back post is against the left wall (x = -1.0)
BALL0 = (0.55, -0.15)
TABLE = (1.15, -0.55)
FOV = math.radians(70)

FACES = dict(hc.FACES)
FACES.update({
    "hungry": hc._face([".............", "..##.....##..", ".####...####.", ".####...####.", ".............",
                        ".....###.....", "....#...#....", ".....###....."]),
    "battery": hc._face([".............", ".##########..", ".#........#..", ".###......###", ".###......###",
                         ".#........#..", ".##########..", "............."]),
    "frantic": hc._face(["#...........#", ".##.......##.", "...#.....#...", ".##.......##.", "#...........#",
                         ".............", "....#####....", "...#.....#..."]),
    "dead": hc._face([".............", ".#.#.....#.#.", "..#.......#..", ".#.#.....#.#.", ".............",
                      ".............", "....#####....", "............."]),
})


# ---------------------------------------------------------------- scene

def _sub(parent, tag, **kw):
    return ET.SubElement(parent, tag, **{k: (" ".join(str(round(x, 4)) for x in v) if isinstance(v, (tuple, list)) else str(v))
                                         for k, v in kw.items()})


def box(wb, name, pos, size, rgba, coll=True, mat=None):
    kw = dict(name=name, type="box", pos=pos, size=size, rgba=rgba)
    if mat:
        kw["material"] = mat
    if not coll:
        kw.update(contype=0, conaffinity=0)
    return _sub(wb, "geom", **kw)


def paint(root):
    k = 0
    for m in root.iter("material"):
        r, g, b, a = [float(x) for x in m.get("rgba", "1 1 1 1").split()]
        name = m.get("name", "")
        if "xl330" in name or "hd1910" in name or "servo" in name:
            m.set("rgba", "0.07 0.07 0.08 1")
        elif min(r, g, b) > 0.6 and max(r, g, b) - min(r, g, b) < 0.15:    # the grey/white printed shells
            c = PAINT[k % len(PAINT)]
            k += 1
            m.set("rgba", "%.3f %.3f %.3f 1" % c)
            m.set("specular", "0.35")
            m.set("shininess", "0.6")


def build_scene():
    from compare_render import studio_scene
    root = ET.fromstring(studio_scene(common.robot_file("ours_allcollisions")))
    for kf in root.findall("keyframe"):
        root.remove(kf)
    paint(root)
    asset = root.find("asset")
    for t in asset.findall("texture"):
        if t.get("type") == "skybox":
            t.set("rgb1", "0.93 0.91 0.87"), t.set("rgb2", "0.93 0.91 0.87")
    _sub(asset, "texture", type="2d", name="tile_tex", builtin="checker", mark="edge", markrgb="0.80 0.78 0.74",
         rgb1="0.95 0.93 0.89", rgb2="0.90 0.87 0.82", width=512, height=512)
    _sub(asset, "material", name="tile_mat", texture="tile_tex", texuniform="true", texrepeat="3.3 3.3", reflectance="0.06")
    _sub(asset, "material", name="wall_mat", rgba="0.96 0.93 0.86 1")
    _sub(asset, "material", name="cab_mat", rgba="0.55 0.68 0.60 1", specular="0.3")       # sage cabinets
    _sub(asset, "material", name="top_mat", rgba="0.93 0.92 0.90 1", specular="0.5", reflectance="0.1")
    _sub(asset, "material", name="wood_mat", rgba="0.62 0.45 0.30 1", specular="0.2")
    _sub(asset, "material", name="steel_mat", rgba="0.78 0.79 0.80 1", specular="0.9", shininess="0.9", reflectance="0.2")
    vis = root.find("visual")
    for h in vis.findall("rgba"):
        h.set("haze", "0.93 0.91 0.87 1")
    for g in vis.findall("global"):
        g.set("offwidth", "1920"), g.set("offheight", "1920")
    for q in vis.findall("quality"):
        q.set("shadowsize", "4096")
    wb = root.find("worldbody")
    _sub(wb, "light", name="window", pos=(1.5, -1.5, 2.2), dir=(-0.5, 0.6, -1), directional="true",
         diffuse=(0.45, 0.43, 0.38), castshadow="true")
    _sub(wb, "light", name="ceiling", pos=(0.4, 0.0, 2.4), dir=(0, 0, -1), diffuse=(0.25, 0.25, 0.25), castshadow="false")
    _sub(wb, "geom", name="floor", type="plane", size=(0, 0, 0.05), material="tile_mat", rgba="1 1 1 1")
    # walls
    box(wb, "wall_back", (0.6, 1.45, 1.2), (1.8, 0.05, 1.2), "1 1 1 1", mat="wall_mat")
    box(wb, "wall_left", (-1.05, 0.2, 1.2), (0.05, 1.7, 1.2), "1 1 1 1", mat="wall_mat")
    box(wb, "skirt_back", (0.6, 1.39, 0.04), (1.8, 0.012, 0.04), "0.85 0.83 0.80 1")
    box(wb, "skirt_left", (-0.99, 0.2, 0.04), (0.012, 1.7, 0.04), "0.85 0.83 0.80 1")
    # lower cabinets along the back wall: carcass, toe kick, doors with gaps and handles, counter top
    box(wb, "cab_body", (0.75, 1.10, 0.47), (1.2, 0.30, 0.37), "1 1 1 1", mat="cab_mat")
    box(wb, "toe_kick", (0.75, 1.12, 0.05), (1.2, 0.28, 0.05), "0.25 0.27 0.26 1")
    for i in range(6):
        x = -0.25 + 0.4 * i
        box(wb, "door_gap%d" % i, (x + 0.2, 0.795, 0.47), (0.004, 0.006, 0.36), "0.30 0.36 0.32 1", coll=False)
        _sub(wb, "geom", name="handle%d" % i, type="capsule", fromto=(x + 0.17, 0.78, 0.70, x + 0.17, 0.78, 0.55),
             size=0.007, material="steel_mat", contype=0, conaffinity=0)
    box(wb, "counter", (0.75, 1.07, 0.865), (1.24, 0.34, 0.02), "1 1 1 1", mat="top_mat")
    # tall fridge, left of the cabinets
    box(wb, "fridge", (-0.7, 1.08, 0.9), (0.32, 0.33, 0.9), "1 1 1 1", mat="steel_mat")
    box(wb, "fridge_gap", (-0.7, 0.745, 1.15), (0.31, 0.004, 0.004), "0.4 0.4 0.42 1", coll=False)
    # table and two chairs (legs are what Huey meets at its height)
    tx, ty = TABLE
    box(wb, "table_top", (tx, ty, 0.74), (0.45, 0.32, 0.02), "1 1 1 1", mat="wood_mat")
    for i, (dx, dy) in enumerate([(-0.4, -0.27), (0.4, -0.27), (-0.4, 0.27), (0.4, 0.27)]):
        box(wb, "table_leg%d" % i, (tx + dx, ty + dy, 0.36), (0.022, 0.022, 0.36), "1 1 1 1", mat="wood_mat")
    for ci, (cx, cy) in enumerate([(tx - 0.2, ty - 0.55), (tx + 0.25, ty + 0.5)]):
        box(wb, "chair_seat%d" % ci, (cx, cy, 0.45), (0.2, 0.2, 0.02), "1 1 1 1", mat="wood_mat")
        for j, (dx, dy) in enumerate([(-0.17, -0.17), (0.17, -0.17), (-0.17, 0.17), (0.17, 0.17)]):
            box(wb, "chair%d_leg%d" % (ci, j), (cx + dx, cy + dy, 0.22), (0.015, 0.015, 0.22), "1 1 1 1", mat="wood_mat")
    # the cat's food bowl and a rug
    _sub(wb, "geom", name="bowl", type="cylinder", pos=(0.15, 0.62, 0.025), size=(0.07, 0.025), rgba="0.85 0.30 0.30 1")
    _sub(wb, "geom", name="rug", type="box", pos=(0.45, -0.1, 0.001), size=(0.55, 0.38, 0.001), rgba="0.80 0.62 0.48 1",
         contype=0, conaffinity=0)
    # Huey's dock: a thin base plate with two copper pads, a post with a lit marker against the left wall
    dx, dy = DOCK
    dock = _sub(wb, "body", name="dock", pos=(dx, dy, 0))
    _sub(dock, "geom", name="dock_plate", type="box", pos=(-0.09, 0, 0.003), size=(0.20, 0.10, 0.003),
         rgba="0.97 0.96 0.94 1", contype=0, conaffinity=0)
    for k, oy in enumerate((-0.035, 0.035)):
        _sub(dock, "geom", name="dock_pad%d" % k, type="box", pos=(0.0, oy, 0.0065), size=(0.04, 0.012, 0.0008),
             rgba="0.80 0.50 0.25 1", contype=0, conaffinity=0)
    _sub(dock, "geom", name="dock_post", type="box", pos=(-0.265, 0, 0.09), size=(0.035, 0.09, 0.09), rgba="0.97 0.96 0.94 1")
    _sub(dock, "geom", name="dock_marker", type="box", pos=(-0.229, 0, 0.12), size=(0.002, 0.05, 0.025),
         rgba="0.50 0.95 0.85 1", contype=0, conaffinity=0)
    _sub(dock, "geom", name="dock_heart", type="sphere", pos=(-0.228, 0, 0.065), size=0.012, rgba="1.0 0.45 0.25 1",
         contype=0, conaffinity=0)
    # the ball: a free body (cat paws and Huey's feet both push it)
    ball = _sub(wb, "body", name="toy_ball", pos=(BALL0[0], BALL0[1], 0.035))
    _sub(ball, "freejoint", name="toy_ball_free")
    _sub(ball, "geom", name="toy_ball", type="sphere", size=0.035, mass=0.015, rgba="0.93 0.33 0.18 1",
         friction="0.6 0.01 0.004", condim=6, contype=7, conaffinity=3)     # condim 6: it rolls to a stop
    # the open side of the kitchen: a fence only the ball meets (collision bit 4, which only the ball's contype
    # carries), so the ball stays in the room without a wall in front of the camera. It was bit 2 until
    # 2026-10-05, and Huey's trunk carries bit 2 (for the cat): Huey walked into the invisible fence at y = -1.3
    # (sim/huey_transitions.py, beg -> zoomies stalled against fence_front).
    for nm, pos, size in (("fence_front", (0.6, -1.3, 0.1), (1.8, 0.02, 0.1)), ("fence_right", (2.15, 0.0, 0.1), (0.02, 1.4, 0.1))):
        _sub(wb, "geom", name=nm, type="box", pos=pos, size=size, rgba="0 0 0 0", contype=0, conaffinity=4, group=3)
    _sub(ball, "geom", name="toy_ball_stripe", type="cylinder", size=(0.0355, 0.006), rgba="0.98 0.95 0.9 1",
         contype=0, conaffinity=0)
    build_cat(wb)
    build_hand(wb)
    return ET.tostring(root, encoding="unicode")


CAT_FUR, CAT_WHITE = "0.52 0.50 0.47 1", "0.96 0.95 0.92 1"
CAT_LEGS = ("fl", "fr", "bl", "br")


def build_cat(wb):
    """a tabby, about 0.45 m long: torso, head, three tail segments and four legs, each a mocap body.
    contype 2: it touches the ball (3) but passes through Huey (1), which the script keeps at a distance."""
    c = dict(contype=2, conaffinity=2)
    t = _sub(wb, "body", name="cat_torso", mocap="true", pos=(3, 3, 0.2))
    _sub(t, "geom", name="cat_torso", type="ellipsoid", size=(0.19, 0.085, 0.085), rgba=CAT_FUR, **c)
    _sub(t, "geom", type="ellipsoid", pos=(0.12, 0, -0.03), size=(0.07, 0.06, 0.06), rgba=CAT_WHITE, contype=0, conaffinity=0)
    for k, x in enumerate((-0.10, -0.03, 0.04)):
        _sub(t, "geom", type="ellipsoid", pos=(x, 0, 0.07), size=(0.012, 0.07, 0.02), rgba="0.36 0.34 0.31 1",
             contype=0, conaffinity=0)                                   # tabby stripes
    h = _sub(wb, "body", name="cat_head", mocap="true", pos=(3, 3, 0.3))
    _sub(h, "geom", name="cat_head", type="sphere", size=0.06, rgba=CAT_FUR, **c)
    _sub(h, "geom", type="ellipsoid", pos=(0.045, 0, -0.018), size=(0.03, 0.035, 0.022), rgba=CAT_WHITE, contype=0, conaffinity=0)
    _sub(h, "geom", type="sphere", pos=(0.07, 0, -0.005), size=0.007, rgba="0.92 0.55 0.6 1", contype=0, conaffinity=0)
    for sy in (-1, 1):
        _sub(h, "geom", type="ellipsoid", pos=(0.048, 0.024 * sy, 0.016), size=(0.006, 0.011, 0.013), rgba="0.55 0.75 0.25 1",
             contype=0, conaffinity=0)
        _sub(h, "geom", type="ellipsoid", pos=(0.053, 0.024 * sy, 0.016), size=(0.002, 0.004, 0.011), rgba="0.05 0.05 0.05 1",
             contype=0, conaffinity=0)
        _sub(h, "geom", type="ellipsoid", pos=(0.0, 0.035 * sy, 0.06), size=(0.012, 0.024, 0.032),
             euler=(0.35 * sy, 0, 0), rgba=CAT_FUR, contype=0, conaffinity=0)
        _sub(h, "geom", type="ellipsoid", pos=(0.004, 0.035 * sy, 0.058), size=(0.006, 0.016, 0.024),
             euler=(0.35 * sy, 0, 0), rgba="0.9 0.65 0.65 1", contype=0, conaffinity=0)
    for k in range(3):
        tb = _sub(wb, "body", name="cat_tail%d" % k, mocap="true", pos=(3, 3, 0.2))
        _sub(tb, "geom", type="capsule", fromto=(0, 0, 0, -0.085, 0, 0), size=0.018 - 0.003 * k,
             rgba=CAT_FUR if k < 2 else "0.36 0.34 0.31 1", contype=0, conaffinity=0)
    for leg in CAT_LEGS:
        lb = _sub(wb, "body", name="cat_leg_" + leg, mocap="true", pos=(3, 3, 0.2))
        _sub(lb, "geom", type="capsule", fromto=(0, 0, 0, 0, 0, -0.15), size=0.022, rgba=CAT_FUR, contype=0, conaffinity=0)
        _sub(lb, "geom", name="cat_paw_" + leg, type="sphere", pos=(0, 0, -0.165), size=0.024, rgba=CAT_WHITE, **c)


def build_hand(wb):
    """a person's hand and forearm, coming down from above. contype 1: it really touches Huey."""
    skin = "0.93 0.76 0.64 1"
    hb = _sub(wb, "body", name="hand", mocap="true", pos=(4, -4, 1.0))
    soft = dict(solref="0.06 1", solimp="0.5 0.9 0.01")              # skin: a soft, low-force contact
    _sub(hb, "geom", name="palm", type="ellipsoid", size=(0.05, 0.042, 0.014), rgba=skin, friction="0.3 0.01 0.001", **soft)
    for k, y in enumerate((-0.03, -0.01, 0.01, 0.03)):
        ln = (0.075, 0.085, 0.08, 0.065)[k]
        _sub(hb, "geom", name="finger%d" % k, type="capsule", fromto=(0.045, y, -0.002, 0.045 + ln, y, -0.012),
             size=0.0085, rgba=skin, friction="0.3 0.01 0.001", **soft)
    _sub(hb, "geom", name="thumb", type="capsule", fromto=(0.0, -0.045, -0.004, 0.04, -0.075, -0.01), size=0.01, rgba=skin, **soft)
    _sub(hb, "geom", name="forearm", type="capsule", fromto=(-0.04, 0, 0.01, -0.30, 0, 0.30), size=0.03,
         rgba="0.30 0.42 0.62 1", contype=0, conaffinity=0)          # a blue sleeve


def quat_yaw_pitch(yaw, pitch=0.0, roll=0.0):
    cy, sy, cp, sp, cr, sr = (math.cos(yaw / 2), math.sin(yaw / 2), math.cos(pitch / 2), math.sin(pitch / 2),
                              math.cos(roll / 2), math.sin(roll / 2))
    return [cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy]


# ---------------------------------------------------------------- the cat (scripted, procedural animation)

class Cat:
    """a cat that walks (diagonal-pair trot of the legs, head bob, tail sway), sits, loafs, sleeps and bats the ball."""

    def __init__(self, sim, x=3.0, y=3.0, yaw=math.pi):
        self.sim, self.x, self.y, self.yaw = sim, x, y, yaw
        self.mode, self.phase, self.bat_t, self.look = "hidden", 0.0, None, 0.0
        self.speed = 0.0

    def goto(self, tx, ty, speed=0.35, stop=0.05, dt=CTRL_DT):
        d = math.hypot(tx - self.x, ty - self.y)
        if d < stop:
            self.speed = 0.0
            return True
        want = math.atan2(ty - self.y, tx - self.x)
        self.yaw += max(-3 * dt, min(3 * dt, wrap(want - self.yaw)))
        self.speed = speed
        self.x += speed * math.cos(self.yaw) * dt
        self.y += speed * math.sin(self.yaw) * dt
        return False

    def face(self, tx, ty, dt=CTRL_DT):
        want = math.atan2(ty - self.y, tx - self.x)
        self.yaw += max(-2 * dt, min(2 * dt, wrap(want - self.yaw)))

    def pose(self, t):
        """write every cat mocap body for this instant."""
        m = self.sim
        c, s = math.cos(self.yaw), math.sin(self.yaw)

        def world(px, py, pz):
            return [self.x + c * px - s * py, self.y + s * px + c * py, pz]
        if self.mode == "hidden":
            for n in ["cat_torso", "cat_head", "cat_tail0", "cat_tail1", "cat_tail2"] + ["cat_leg_" + l for l in CAT_LEGS]:
                m.place(n, [5, 5, -1])
            return
        walking = self.speed > 0.01
        if walking:
            self.phase += 2 * math.pi * (1.6 + 3.0 * self.speed) * CTRL_DT
        ph = self.phase
        mode = self.mode
        if mode in ("loaf", "sleep"):
            z, pitch = 0.075, 0.0
        elif mode == "sit":
            z, pitch = 0.14, -0.55
        elif mode == "crouch":
            z, pitch = 0.13, 0.12
        else:
            z, pitch = 0.205 + (0.008 * math.sin(2 * ph) if walking else 0), 0.0
        m.place("cat_torso", world(0, 0, z), quat_yaw_pitch(self.yaw, pitch))
        # head: forward of the torso, looking at self.look (rad, relative), bobbing when walking
        hx = 0.21 if mode != "sit" else 0.15
        hz = z + (0.07 if mode not in ("loaf", "sleep") else 0.035) + (0.24 if mode == "sit" else 0) * 0.5
        if mode == "sleep":
            hz, hx = 0.06, 0.2
        m.place("cat_head", world(hx, 0, hz + (0.01 * math.sin(2 * ph) if walking else 0)),
                quat_yaw_pitch(self.yaw + self.look, 0.25 if mode == "sleep" else 0.0, 0.4 if mode == "sleep" else 0.0))
        # tail: three segments from the rump, sway
        sway = 0.5 * math.sin(t * (1.2 if mode != "crouch" else 4.0))
        bx, bz, a_up = -0.18, z + 0.03, 0.6 if walking else (0.0 if mode in ("loaf", "sleep") else 0.3)
        if mode == "sit":
            bx, bz, a_up = -0.12, 0.05, -0.1
        px, py, pz = world(bx, 0, bz)
        a = self.yaw
        for k in range(3):
            a += 0.35 * sway * (k + 1) / 2
            elev = a_up - 0.2 * k if mode not in ("loaf", "sleep") else 0.0
            if mode in ("loaf", "sleep"):
                a += 0.5
            m.place("cat_tail%d" % k, [px, py, pz], quat_yaw_pitch(a + math.pi, -elev))
            px -= 0.085 * math.cos(a) * math.cos(elev)
            py -= 0.085 * math.sin(a) * math.cos(elev)
            pz += 0.085 * math.sin(elev)
        # legs: mocap at the shoulder/hip, the capsule hangs 0.15 m; swing = rotation about the body's y axis
        hip = {"fl": (0.12, 0.05), "fr": (0.12, -0.05), "bl": (-0.12, 0.05), "br": (-0.12, -0.05)}
        for leg, (lx, ly) in hip.items():
            diag = 0 if leg in ("fl", "br") else math.pi
            swing = 0.45 * math.sin(ph + diag) if walking else 0.0
            sz = z - 0.03
            roll = 0.0
            if mode in ("loaf", "sleep"):
                swing, sz = (-1.45 if leg[0] == "f" else 1.45), z - 0.04
            if mode == "sit":
                if leg[0] == "b":
                    swing, sz, lx = -1.3, 0.06, -0.06
                else:
                    sz, lx, swing = 0.19, 0.1, 0.05
            if mode == "crouch":
                swing = 0.5 if leg[0] == "b" else -0.25
            if leg == "fr" and self.bat_t is not None:
                u = (t - self.bat_t) / 0.45
                if 0 <= u <= 1:
                    swing = -1.6 * math.sin(math.pi * u)            # paw comes up and sweeps forward
                    roll = 0.5 * math.sin(math.pi * u)
                    sz = z - 0.02
            m.place("cat_leg_" + leg, world(lx, ly, sz), quat_yaw_pitch(self.yaw, -swing, roll))

    def bat(self, t):
        self.bat_t = t

    def xy(self):
        return (self.x, self.y)


# ---------------------------------------------------------------- the kitchen sim: physics + brain + senses

class Kitchen(hc.Sim):
    def __init__(self, key, clock, soc=0.8, bat_speed=1.0, routine=None, seed=1):
        import mujoco
        hc.build_scene = build_scene            # hc.Sim builds whatever scene this module defines
        self.mj = mujoco
        self.xml = build_scene()
        self.model = mujoco.MjModel.from_xml_string(self.xml, {})
        self.data = mujoco.MjData(self.model)
        m, d = self.model, self.data
        self.run = hc.Runner(m, d)
        self.bid = lambda n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, n)
        self.gid = lambda n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, n)
        self.mocap = {}
        for b in range(m.nbody):
            if m.body_mocapid[b] >= 0:
                self.mocap[mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, b)] = int(m.body_mocapid[b])
        bj = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, "toy_ball_free")
        self.ball_q = int(m.jnt_qposadr[bj])
        self.head_bid = self.bid("head") if self.bid("head") >= 0 else self.run.trunk_id
        # Huey's own bodies: everything under the trunk (for contacts and ray-cast exclusion)
        self.robot_bodies = {b for b in range(m.nbody) if self._under(b, self.run.trunk_id)}
        self.hand_geoms = {self.gid(n) for n in ("palm", "finger0", "finger1", "finger2", "finger3", "thumb")}
        self.pol = {k: hc.Policy(os.path.join(common.POLICY_DIR, hc.POLICY_FILES[k])) for k in ("walking", "sitstand")}
        self.t = 0.0
        import intent as pet_intent
        self.arb = pet_intent.Arbiter(clock=lambda: self.t)
        self.mode, self.sit_flag, self.sit_req_t, self.stand_req_t = "walking", 0, None, None
        self.face, self.caption = "open", ""
        self.sound_t = self.sound_pos = None
        self.rec, self.events, self.touch_err = [], [], []
        # Huey's brain, battery, clock
        self.key = key
        self.clock = float(clock)
        self.bat = Battery(soc)
        self.bat_speed = bat_speed
        self.brain = Brain(routine=routine, seed=seed)
        self.out = None
        self.pads_s = 0.0
        self.charging = False
        self.sounds = []              # (t, cue, seed)
        self.cat = Cat(self)
        self.hand_on = False
        self.touch_src = ""
        self.place("hand", [4, -4, 1.0])
        self.cat.pose(0.0)
        self.set_huey(0.0, -0.3, 0.0)

    def _under(self, b, root):
        while b > 0:
            if b == root:
                return True
            b = int(self.model.body_parentid[b])
        return False

    def set_huey(self, x, y, yaw):
        d, ra = self.data, self.run.root_qadr
        d.qpos[ra:ra + 7] = [x, y, 0.12] + quat_yaw_pitch(yaw)
        d.qpos[self.run.qpos_idx] = common.DEFAULT_POSE
        d.ctrl[:] = common.DEFAULT_POSE
        self.mj.mj_forward(self.model, d)

    def sit_huey_now(self):
        """start a scene already sitting (as if it had been asleep for a while)."""
        self.mode, self.sit_flag, self.sit_req_t = "sitstand", 1, -5.0
        for _ in range(100):                    # 2 s settle under the sitstand network, before t = 0
            o = self.run.obs(sit_flag=1)
            self.run.apply(self.pol["sitstand"](o), self.pol["sitstand"].action_scale)
            for _ in range(hc.DECIMATION):
                self.mj.mj_step(self.model, self.data)

    def place(self, name, pos, quat=None):
        i = self.mocap[name]
        self.data.mocap_pos[i] = pos
        if quat is not None:
            self.data.mocap_quat[i] = quat

    # --- senses (simulated)
    def ray(self, p, v, maxd):
        g = np.zeros(1, np.int32)
        geomgroup = np.array([1, 1, 1, 0, 1, 1], np.uint8)     # group 3 = the ball fence: no sensor sees it
        dist = self.mj.mj_ray(self.model, self.data, np.asarray(p, float), np.asarray(v, float), geomgroup, 1, -1, g)
        if dist < 0 or dist > maxd:
            return None, -1
        return dist, int(self.model.geom_bodyid[g[0]])

    def see(self):
        x, y, yaw = self.trunk_xy_yaw()
        hp = self.data.xpos[self.head_bid].copy()
        head_yaw = float(self.data.qpos[self.run.qpos_idx[hc.J["head_yaw"]]])     # the camera is in the head
        objs = [("dock", (DOCK[0] - 0.228, DOCK[1], 0.12), DOCK, 4.5), ("ball", tuple(self.ball_pos()), None, 3.0)]
        if self.cat.mode != "hidden":
            objs.append(("cat", (self.cat.x, self.cat.y, 0.2), None, 3.0))
        if self.hand_on:
            hpos = self.data.mocap_pos[self.mocap["hand"]]
            if hpos[2] < 0.7:
                objs.append(("hand", tuple(hpos), None, 3.0))
        out = []
        for kind, p, ground, rng in objs:
            gx, gy = (ground or p[:2])
            dx, dy = gx - x, gy - y
            dist = math.hypot(dx, dy)
            b = wrap(math.atan2(dy, dx) - yaw)
            if abs(wrap(b - head_yaw)) > FOV / 2 or dist > rng:
                continue
            v = np.array(p, float) - hp
            L = float(np.linalg.norm(v))
            v /= max(L, 1e-9)
            start = hp + 0.06 * v
            hit, body = self.ray(start, v, L)
            name = self.mj.mj_id2name(self.model, self.mj.mjtObj.mjOBJ_BODY, body) if body >= 0 else ""
            if hit is not None and hit < L - 0.12 and not (name or "").startswith(kind[:3]) and body not in self.robot_bodies:
                continue                    # something is in the way
            out.append({"kind": kind, "bearing": b, "dist": dist})
        return out

    def tof(self):
        """a multizone ToF (VL53L5-class, 45 deg field): three rays at -20, 0, +20 deg, 6 cm up; nearest wins."""
        x, y, yaw = self.trunk_xy_yaw()
        best = None
        for da in (-0.35, 0.0, 0.35):
            a = yaw + da
            p = np.array([x + 0.09 * math.cos(a), y + 0.09 * math.sin(a), 0.06])
            hit, body = self.ray(p, [math.cos(a), math.sin(a), 0.0], 1.2)
            if hit is not None and body not in self.robot_bodies:
                d = (hit + 0.09) * math.cos(da)
                best = d if best is None else min(best, d)
        return best

    def touched(self):
        d = self.data
        for i in range(d.ncon):
            c = d.contact[i]
            g1, g2 = int(c.geom1), int(c.geom2)
            b1, b2 = int(self.model.geom_bodyid[g1]), int(self.model.geom_bodyid[g2])
            if (g1 in self.hand_geoms and b2 in self.robot_bodies) or (g2 in self.hand_geoms and b1 in self.robot_bodies):
                return True
        return False

    # --- one 50 Hz tick: world, senses -> brain (10 Hz) -> arbiter -> policy -> physics
    def tick(self):
        if hc.every(self, 10):
            x, y, yaw = self.trunk_xy_yaw()
            # enter at 8 cm, stay within 15 cm: sitting on the dock moves the trunk back about 10 cm, and a
            # single 8 cm circle dropped the charger every 0.3-1.6 s (feeding/hungry clips flapped beg<->dock,
            # 2026-10-05). On the robot the pads are under the feet and stay in contact when it sits.
            on_pads = math.hypot(x - DOCK[0], y - DOCK[1]) < (0.15 if self.charging else 0.08)
            self.pads_s = self.pads_s + 0.1 if on_pads else 0.0
            self.charging = self.pads_s >= 0.3 and (self.bat.soc < 0.95 or (self.charging and self.bat.soc < 0.999))
            contact = self.touched()
            rule, _ex = self.head_touch()
            # the 4.3 head-servo rule fired in 426 frames of zoomies with no hand anywhere (cat scene, 19:20):
            # it is logged as evidence, and touch is the hand's contact (the hat's touch pad, simulated)
            touch = contact
            self.touch_src = ("contact" if contact else "") + ("+rule" if rule else "")
            s = Senses(t=self.t, clock=self.clock, battery=self.bat.soc, charging=self.charging, touch=touch,
                       gyro=self.gyro_norm(), tof=self.tof(), seen=self.see(), heard=False, odom=(x, y, yaw))
            o = self.brain.tick(s)
            self.out = o
            for cue in o.sounds:
                self.sounds.append((round(self.t, 2), cue, len(self.sounds) + 17))
            it = dict(o.intent)
            self.send(it)
            self.face = o.face
            self.caption = self.caption_for(o)
            moving = abs(it.get("vx", 0)) >= 0.2 or abs(it.get("wz", 0)) >= 1.0
            self.bat.step(0.1 * self.bat_speed, moving and it.get("posture") == "walk", it.get("posture"), self.charging)
        self.step()
        self.clock += CTRL_DT

    CAPTIONS = {
        "sleep": "asleep", "wake": "waking up", "idle": "standing around", "explore": "exploring the kitchen",
        "avoid": "something in the way: turns", "play": "chasing the ball", "play_cat": "playing with the cat",
        "seek_pet": "wants attention: goes to the hand", "call": "mews for attention", "petted": "being petted: purrs",
        "startled": "startled", "zoomies": "zoomies!", "roll": "a happy spin",
        "dock": "on the charger: nom nom", "dying": "battery empty: lies down",
    }

    def caption_for(self, o):
        if o.state == "beg":
            return {0: "asks for its charger", 1: "hungry: looks around, beeps", 2: "hungry: mews, walks to the dock",
                    3: "battery dying: frantic, runs to the dock", 4: "empty"}[o.hunger_level] + \
                ("" if not o.why.startswith("routine") and "routine" not in self.brain.hunger_level(Senses(
                    battery=self.bat.soc, clock=self.clock, charging=self.charging))[1] else " (its usual charging time)")
        return self.CAPTIONS.get(o.state, o.state)

    def record(self, cmd):
        d = self.data
        ra = self.run.root_qadr
        roll, pitch = common.quat_to_roll_pitch(d.qpos[ra + 3:ra + 7])
        o = self.out
        self.rec.append({
            "t": round(self.t, 3), "qpos": d.qpos.copy(), "mocap": d.mocap_pos.copy(), "mquat": d.mocap_quat.copy(),
            "face": self.face, "caption": self.caption, "mode": self.mode, "sit": self.sit_flag,
            "state": o.state if o else "", "level": o.hunger_level if o else 0,
            "needs": {k: round(v, 3) for k, v in (o.needs if o else {}).items()},
            "battery": round(self.bat.soc, 4), "charging": self.charging, "clock": round(self.clock, 1),
            "touch": self.touch_src, "z": float(d.qpos[ra + 2]), "roll": float(roll), "pitch": float(pitch),
        })


# ---------------------------------------------------------------- scenes: set up the world, then let Huey be Huey

def hm(h, m=0):
    return h * 3600 + m * 60


def sc_morning(k):
    """07:00, asleep on its charger, full. Wakes up, yawns, steps off, has a look round the kitchen."""
    k.set_huey(DOCK[0], DOCK[1], 0.0)
    k.sit_huey_now()
    k.brain.state, k.brain.state_t = "sleep", -56.0         # it has slept all night; wakes about 4 s in
    k.brain.needs.update(sleepy=0.0, curiosity=0.9, play=0.2, social=0.2)
    while k.t < 24:
        yield


def sc_cat(k):
    """the cat comes in and bats the ball about; Huey chases the ball, then plays with the cat."""
    k.set_huey(0.05, -0.55, 1.0)
    k.brain.go("idle", Senses(t=0.0), "scene start")
    k.brain.needs.update(play=0.95, curiosity=0.3, social=0.2, sleepy=0.1)
    cat = k.cat
    cat.mode, cat.x, cat.y, cat.yaw = "walk", 1.5, 0.45, math.pi
    k.place_ball((0.75, 0.15))
    import random
    rng = random.Random(3)
    dof = k.model.jnt_dofadr[k.mj.mj_name2id(k.model, k.mj.mjtObj.mjOBJ_JOINT, "toy_ball_free")]
    gone = False
    while k.t < 36:
        b = k.ball_pos()
        hx, hy, _ = k.trunk_xy_yaw()
        d_huey = math.hypot(cat.x - hx, cat.y - hy)
        if cat.mode == "walk":
            # go to the ball's far side (as seen from Huey), 0.18 m off it; keep 0.3 m from Huey
            ang = math.atan2(b[1] - hy, b[0] - hx)
            tx, ty = b[0] + 0.18 * math.cos(ang), b[1] + 0.18 * math.sin(ang)
            if d_huey < 0.3:
                tx, ty = cat.x + (cat.x - hx), cat.y + (cat.y - hy)
            tx, ty = max(-0.8, min(2.0, tx)), max(-1.0, min(0.6, ty))
            if cat.goto(tx, ty, 0.32, 0.05) or (math.hypot(b[0] - cat.x, b[1] - cat.y) < 0.24 and d_huey > 0.3):
                cat.mode, cat.wait = "crouch", k.t
        elif cat.mode == "crouch":
            cat.face(b[0], b[1])
            if k.t - cat.wait > 0.8:
                cat.bat(k.t)
                cat.mode, cat.wait = "batting", k.t
        elif cat.mode == "batting":
            if 0.22 < k.t - cat.bat_t < 0.3 and math.hypot(b[0] - cat.x, b[1] - cat.y) < 0.32 \
                    and np.linalg.norm(k.data.qvel[dof:dof + 2]) < 0.25:
                # a swipe sends the ball 0.6-1.0 m/s, off to one side, toward the open floor
                a = cat.yaw + rng.uniform(-0.6, 0.6)
                k.data.qvel[dof:dof + 2] = rng.uniform(0.6, 1.0) * np.array([math.cos(a), math.sin(a)])
                k.events.append({"t": round(k.t, 2), "event": "cat bats the ball"})
            if k.t - cat.wait > 1.0:
                cat.mode = "walk" if k.t < 20 else "sit"
        elif cat.mode == "sit":
            cat.face(hx, hy)
            if not gone:
                # the last swipe sends the ball under the fridge: Huey loses it and turns to the cat
                k.place_ball((3, 3))
                gone = True
                k.events.append({"t": round(k.t, 2), "event": "ball rolls under the fridge"})
        cat.pose(k.t)
        yield


def sc_petted(k):
    """evening, Leif is home; Huey wants company, walks to the hand, gets its head stroked, purrs."""
    k.set_huey(0.4, -0.2, math.pi * 0.8)
    k.brain.go("idle", Senses(t=0.0), "scene start")
    k.brain.needs.update(social=0.95, play=0.1, curiosity=0.1, sleepy=0.1)
    k.hand_on = True
    hand_base = np.array([0.05, 0.05, 0.32])
    stroke_t = None
    while k.t < 26:
        hp = k.data.xpos[k.head_bid].copy()
        tx, ty, yaw = k.trunk_xy_yaw()
        if stroke_t is None:
            # the hand waits low, palm down, fingers toward Huey ("come here")
            pos = hand_base + [0.02 * math.sin(k.t * 3), 0, 0.02 * math.sin(k.t * 2)]
            k.place("hand", pos, quat_yaw_pitch(math.atan2(hp[1] - pos[1], hp[0] - pos[0]), 0.25))
            if math.hypot(hp[0] - pos[0], hp[1] - pos[1]) < 0.22 and k.t > 3:
                stroke_t = k.t
                k.events.append({"t": round(k.t, 2), "event": "hand starts stroking"})
        else:
            u = k.t - stroke_t
            if u < 9:
                # stroke front to back over the head and neck, 1.5 s per stroke. The hand is compliant like a
                # real one: it sinks 1.5 mm per tick until it touches, then rises, so it rests on the surface
                s = (u % 1.5) / 1.5
                along = -0.04 + 0.1 * s
                k.hz = getattr(k, "hz", 0.08) + (0.0015 if k.touched() else -0.0015)
                k.hz = max(0.0, min(0.12, k.hz))
                pos = hp + [-along * math.cos(yaw), -along * math.sin(yaw), k.hz]
                k.place("hand", pos, quat_yaw_pitch(yaw + math.pi, 0.15))
            else:
                k.place("hand", hp + [0.0, 0.0, 0.35 + 0.1 * (u - 9)], quat_yaw_pitch(yaw + math.pi, 0.15))
        yield


def sc_zoomies(k):
    """full of beans with nobody to play with: zoomies and happy spins across the kitchen."""
    k.set_huey(-0.2, -0.4, 0.3)
    k.place_ball((3, 3))
    k.brain.go("idle", Senses(t=0.0), "scene start")
    k.brain.needs.update(play=1.0, curiosity=0.0, social=0.0, sleepy=0.0)
    while k.t < 26:
        k.brain.needs["play"] = max(k.brain.needs["play"], 0.75)        # it keeps the zoomies for the whole clip
        yield


def sc_nap(k):
    """afternoon: sleepy, it sits down on the rug and naps; the cat curls up next to it."""
    k.set_huey(0.35, -0.15, -0.6)
    k.brain.go("idle", Senses(t=0.0), "scene start")
    k.brain.needs.update(sleepy=0.95, play=0.1, social=0.1, curiosity=0.1)
    cat = k.cat
    cat.mode, cat.x, cat.y, cat.yaw = "walk", 1.6, 0.4, math.pi
    while k.t < 22:
        hx, hy, _ = k.trunk_xy_yaw()
        if cat.mode == "walk" and cat.goto(hx + 0.32, hy - 0.05, 0.25, 0.04):
            cat.mode, cat.wait = "sit", k.t
        elif cat.mode == "sit" and k.t - cat.wait > 3:
            cat.mode = "loaf"
        elif cat.mode == "loaf" and k.t - cat.wait > 8:
            cat.mode = "sleep"
        if cat.mode in ("sit", "loaf"):
            cat.face(hx, hy)
        cat.pose(k.t)
        yield


def sc_hungry(k):
    """the battery runs down (time x60): asks, then mews, then goes frantic and runs to its dock and eats."""
    # 1.25 m from the dock: from 1.75 m it stood asking (level 1) for 17 s and died 0.3-0.75 m short (2026-10-05)
    k.set_huey(0.5, 0.05, math.pi * 0.9)
    k.place_ball((3, 3))
    k.brain.go("idle", Senses(t=0.0), "scene start")
    k.brain.needs.update(play=0.3, curiosity=0.6, social=0.2, sleepy=0.1)
    k.brain.dock_world = DOCK                 # it lives here: it knows where its dock is
    fed_t = None
    while k.t < 48 or (fed_t is not None and k.t - fed_t < 10 and k.t < 70):
        if k.charging:
            k.bat_speed = 20.0                    # charging shown at x20 so the clip ends
            fed_t = k.t if fed_t is None else fed_t
        yield


def sc_feeding_time(k):
    """a week of 08:00/19:00 charges taught Huey its meal times. Today 08:00 comes and nobody plugs it in:
    it starts asking with 62 % left, gets louder when it is late, goes and sits at its dock."""
    k.set_huey(0.6, -0.5, math.pi * 0.7)
    k.place_ball((3, 3))
    k.brain.go("idle", Senses(t=0.0), "scene start")
    k.brain.needs.update(play=0.2, curiosity=0.5, social=0.3, sleepy=0.1)
    k.brain.dock_world = DOCK
    while k.t < 30:
        k.clock += CTRL_DT * 59              # time runs x60 here: 30 s of clip = 30 min of morning
        yield


def week_routine():
    import random
    r, rng = Routine(), random.Random(7)
    for d in range(7):
        for hh in (8, 19):
            r.observe("charge", d * 86400 + hh * 3600 + rng.gauss(0, 420))
    return r


SCENES = {  # key: (title <= 6 words, fn, clock, soc, bat_speed, routine)
    "morning": ("Good morning, Huey", sc_morning, hm(7, 0), 1.0, 1.0, None),
    "cat": ("Playing with the cat", sc_cat, hm(9, 30), 0.85, 1.0, None),
    "petted": ("Petted, then it purrs", sc_petted, hm(18, 40), 0.8, 1.0, None),
    "zoomies": ("Zoomies and happy spins", sc_zoomies, hm(11, 0), 0.9, 1.0, None),
    "nap": ("Afternoon nap with the cat", sc_nap, hm(14, 30), 0.7, 1.0, None),
    "hungry": ("Battery dying: it goes crazy", sc_hungry, hm(16, 0), 0.33, 60.0, None),
    "feeding": ("It knows its charging time", sc_feeding_time, 7 * 86400 + hm(7, 52), 0.62, 1.0, "week"),
}


def run_scene(key):
    title, fn, clock, soc, bs, rout = SCENES[key]
    k = Kitchen(key, clock, soc, bs, week_routine() if rout == "week" else None)
    t0 = time.time()
    for _ in fn(k):
        k.tick()
        if not np.isfinite(k.data.qpos).all():
            raise SystemExit("%s: NaN at t=%.2f" % (key, k.t))
    os.makedirs(OUT, exist_ok=True)
    zs = np.array([r["z"] for r in k.rec])
    tilt = np.degrees(np.maximum(np.abs([r["roll"] for r in k.rec]), np.abs([r["pitch"] for r in k.rec])))
    ra = k.run.root_qadr
    path = np.array([r["qpos"][ra:ra + 2] for r in k.rec])
    states = [r["state"] for r in k.rec]
    from collections import Counter
    summ = {"key": key, "title": title, "seconds": round(k.t, 2), "frames_50hz": len(k.rec),
            "path_m": round(float(np.sum(np.linalg.norm(np.diff(path, axis=0), axis=1))), 3),
            "trunk_z_min_m": round(float(zs.min()), 4), "max_tilt_deg": round(float(tilt.max()), 1),
            "fell": bool(any(r["z"] < 0.06 and r["mode"] == "walking" for r in k.rec) or tilt.max() > 60),
            "states_s": {s: round(n * CTRL_DT, 1) for s, n in Counter(states).items()},
            "behaviour_log": k.brain.events, "sounds": [(t, c) for t, c, _ in k.sounds],
            "touch_by": dict(Counter(r["touch"] for r in k.rec if r["touch"])),
            "battery": [k.rec[0]["battery"], min(r["battery"] for r in k.rec), k.rec[-1]["battery"]],
            "max_hunger_level": max(r["level"] for r in k.rec), "charged": any(r["charging"] for r in k.rec),
            "events": k.events, "wall_s": round(time.time() - t0, 2),
            "driver": "pet/brain/engine.py Brain 10 Hz -> pet/duck/intent.py Arbiter -> walking/sitstand ONNX 50 Hz",
            "model": "sim/microduck_ours_allcollisions.xml, painted"}
    np.savez_compressed(os.path.join(OUT, key + "_traj.npz"),
                        t=np.array([r["t"] for r in k.rec]), qpos=np.array([r["qpos"] for r in k.rec]),
                        mocap=np.array([r["mocap"] for r in k.rec]), mquat=np.array([r["mquat"] for r in k.rec]),
                        meta=json.dumps({"rec": [{x: r[x] for x in ("face", "caption", "state", "level", "needs", "battery",
                                                                      "charging", "clock", "touch")} for r in k.rec],
                                         "sounds": k.sounds, "summary": summ}))
    json.dump(summ, open(os.path.join(OUT, key + "_summary.json"), "w"), indent=1)
    return summ


# ---------------------------------------------------------------- render: video + HUD + audio

SIZES = {"16x9": (1280, 720), "9x16": (720, 1280)}
INK = (28, 27, 25)


def hud(img, title, r, W, H):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img, "RGBA")
    s = min(W, H) / 720.0
    pad = int(26 * s)
    F = hc._font
    d.rounded_rectangle([pad - 12 * s, pad - 10 * s, pad + 620 * s, pad + 86 * s], radius=int(14 * s), fill=(255, 253, 248, 200))
    d.text((pad, pad), title, font=F(int(34 * s), True), fill=INK)
    d.text((pad, pad + int(44 * s)), r["caption"], font=F(int(24 * s)), fill=(110, 70, 40))
    # clock + battery, top right
    c = r["clock"] % 86400
    clk = "%02d:%02d" % (int(c // 3600), int(c % 3600 // 60))
    bw, bh = int(150 * s), int(46 * s)
    x0, y0 = W - pad - bw, pad
    d.rounded_rectangle([x0 - 120 * s, y0 - 8 * s, W - pad + 10 * s, y0 + bh + 34 * s], radius=int(14 * s), fill=(255, 253, 248, 200))
    d.text((x0 - 108 * s, y0 + 4 * s), clk, font=F(int(30 * s), True), fill=INK)
    soc = r["battery"]
    col = (60, 170, 90) if soc > 0.3 else (230, 160, 30) if soc > 0.1 else (220, 50, 40)
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=int(8 * s), outline=INK, width=max(2, int(3 * s)))
    d.rectangle([x0 + bw, y0 + bh * 0.3, x0 + bw + 8 * s, y0 + bh * 0.7], fill=INK)
    d.rectangle([x0 + 5 * s, y0 + 5 * s, x0 + 5 * s + (bw - 10 * s) * soc, y0 + bh - 5 * s], fill=col)
    d.text((x0 + 8 * s, y0 + bh + 4 * s), "%d %%%s" % (round(100 * soc), "  charging" if r["charging"] else ""),
           font=F(int(20 * s), True), fill=INK)
    # needs, bottom left
    n = r["needs"]
    rows = [("hunger", n.get("hunger", 0)), ("play", n.get("play", 0)), ("company", n.get("social", 0)),
            ("sleepy", n.get("sleepy", 0))]
    bx, by = pad, H - pad - len(rows) * int(30 * s) - int(10 * s)
    d.rounded_rectangle([bx - 10 * s, by - 10 * s, bx + 300 * s, H - pad + 6 * s], radius=int(12 * s), fill=(255, 253, 248, 200))
    for i, (lab, v) in enumerate(rows):
        yy = by + i * int(30 * s)
        d.text((bx, yy), lab, font=F(int(18 * s)), fill=INK)
        d.rounded_rectangle([bx + 95 * s, yy + 4 * s, bx + 285 * s, yy + 20 * s], radius=int(6 * s), fill=(220, 214, 205))
        d.rounded_rectangle([bx + 95 * s, yy + 4 * s, bx + 95 * s + 190 * s * max(0.02, v), yy + 20 * s], radius=int(6 * s),
                            fill=(235, 120, 40) if lab == "hunger" else (90, 160, 200))
    # LED face, bottom right
    cell, gap = int(11 * s), max(1, int(2 * s))
    pw, ph = 13 * cell + pad, 8 * cell + pad + int(22 * s)
    x0, y0 = W - pw - pad, H - ph - pad
    d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=int(14 * s), fill=(22, 22, 24, 235))
    gx, gy = x0 + pad // 2, y0 + pad // 2
    for ri, row in enumerate(FACES.get(r["face"], FACES["open"])):
        for ci, on in enumerate(row):
            cx, cy = gx + ci * cell, gy + ri * cell
            d.rectangle([cx + gap, cy + gap, cx + cell - gap, cy + cell - gap], fill=(255, 150, 60) if on else (60, 58, 56))
    d.text((gx, gy + 8 * cell + int(4 * s)), "LED face", font=F(int(14 * s)), fill=(200, 196, 190))


VOICE_DIR = os.path.join(ROOT, "pet", "sounds", "jokes", "voice")  # Leif 19:29: jokes only, beeps on the speaker
VOICE_GAP_S = 9.0
VOICE_AFTER = {"hungry_1": "hungry_1", "hungry_2": "hungry_2", "hungry_3": "hungry_3", "dying": "dying",
               "nom": "fed", "attention": "attention", "petted": "petted", "play": "play", "wake": "morning",
               "sleep": "night"}


# Leif 19:29: "please not that girl voice. its too sexy haha ... just beeps is fine but keep it as a joke for later".
# Off by default; HUEY_VOICE=1 brings the lines back for the joke.
VOICE_ON = os.environ.get("HUEY_VOICE") == "1"


def voice_line(cue):
    """the Squeak-voice line that follows this beep (pet/voice/needy_lines.py), or None. Off unless HUEY_VOICE=1."""
    if not VOICE_ON:
        return None
    key = VOICE_AFTER.get(cue)
    f = key and os.path.join(VOICE_DIR, key + ".wav")
    if not f or not os.path.exists(f):
        return None
    with wave.open(f) as w:
        if w.getframerate() != beeps.SR or w.getsampwidth() != 2:
            raise ValueError("%s: want %d Hz 16-bit" % (f, beeps.SR))
        a = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32767
    return a * (0.8 / max(1e-6, float(np.abs(a).max())))


def audio_track(sounds, seconds, path):
    """mix every sound the brain asked for at its time; a fresh procedural variation per play (seeded, so a
    re-render is identical)."""
    n = int((seconds + 3) * beeps.SR)
    buf = np.zeros(n, np.float32)
    said = -99.0
    for t, cue, seed in sounds:
        smp = np.array(beeps.make(cue, seed), np.float32)
        smp *= 0.8 / max(1e-6, float(np.abs(smp).max()))
        i0 = int(t * beeps.SR)
        j = min(n, i0 + len(smp))
        buf[i0:j] += smp[:j - i0] * (0.55 if cue in ("purr", "petted", "nom") else 0.7)
        line = voice_line(cue)
        if line is not None and t - said >= VOICE_GAP_S:      # words after the beep, not on every beep
            said = t
            k0 = j + int(0.15 * beeps.SR)
            k1 = min(n, k0 + len(line))
            if k1 > k0:
                buf[k0:k1] += line[:k1 - k0] * 0.85
    peak = float(np.abs(buf).max())
    if peak > 0.98:
        buf *= 0.98 / peak
    with wave.open(path, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(beeps.SR)
        w.writeframes((buf * 32767).astype("<i2").tobytes())
    return path


def cam_blocked(model, data, cam, target, trunk):
    """True when something other than Huey sits between the camera and his trunk (a ray cast in the scene)."""
    import mujoco
    az, el = math.radians(cam.azimuth), math.radians(cam.elevation)
    fwd = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    eye = np.array(cam.lookat) - cam.distance * fwd
    vec = np.asarray(target, float) - eye
    dist = float(np.linalg.norm(vec))
    u = vec / dist
    seen = np.array([1, 1, 1, 0, 0, 0], np.uint8)        # the groups the renderer draws (fences and colliders are 3+)
    gid = np.array([-1], dtype=np.int32)
    start, gone = eye.copy(), 0.0
    for _ in range(6):                                    # cast past fully transparent geoms (invisible walls)
        hit = mujoco.mj_ray(model, data, start, u, seen, 1, -1, gid)
        if gid[0] < 0 or hit < 0 or gone + hit > dist - 0.03:
            return False
        if model.body_rootid[model.geom_bodyid[gid[0]]] == model.body_rootid[trunk]:
            return False
        if model.geom_rgba[gid[0], 3] > 0.05 and model.mat_rgba[model.geom_matid[gid[0]], 3] > 0.05 \
                if model.geom_matid[gid[0]] >= 0 else model.geom_rgba[gid[0], 3] > 0.05:
            return True
        gone += hit + 1e-3
        start = eye + gone * u
    return False


def render(key, sizes=("16x9",), fps=25):
    import imageio.v2 as imageio
    import mujoco
    from PIL import Image
    z = np.load(os.path.join(OUT, key + "_traj.npz"))
    meta = json.loads(str(z["meta"]))
    recs, summ, sounds = meta["rec"], meta["summary"], meta["sounds"]
    model = mujoco.MjModel.from_xml_string(build_scene(), {})
    data = mujoco.MjData(model)
    trunk = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "trunk_base")
    cat_t = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "cat_torso")
    step = max(1, int(round(1 / (fps * CTRL_DT))))
    idx = list(range(0, len(recs), step))
    wav = audio_track(sounds, summ["seconds"], os.path.join(OUT, key + ".wav"))
    title = SCENES[key][0]
    res = {}
    for tag in sizes:
        W, H = SIZES[tag]
        r = mujoco.Renderer(model, H, W)
        cam = mujoco.MjvCamera()
        opt = mujoco.MjvOption()
        silent = os.path.join(OUT, "%s_%s_silent.mp4" % (key, tag))
        wr = imageio.get_writer(silent, fps=fps, codec="libx264", quality=8, macro_block_size=8,
                                ffmpeg_params=["-pix_fmt", "yuv420p"])
        look, dist_s, az = None, None, None
        means, poster = [], None
        moved = occluded = 0
        for n_, i in enumerate(idx):
            data.qpos[:] = z["qpos"][i]
            data.mocap_pos[:] = z["mocap"][i]
            data.mocap_quat[:] = z["mquat"][i]
            mujoco.mj_forward(model, data)
            tp = data.xpos[trunk].copy()
            target, want_d = tp.copy(), 0.75
            cp = data.xpos[cat_t]
            if cp[2] > 0 and np.hypot(*(cp[:2] - tp[:2])) < 1.2:
                target = 0.6 * tp + 0.4 * cp           # keep the cat in the shot
                want_d = 0.75 + 0.6 * np.hypot(*(cp[:2] - tp[:2]))
            look = target if look is None else look + 0.08 * (target - look)
            dist_s = want_d if dist_s is None else dist_s + 0.04 * (want_d - dist_s)
            want_az = 210.0 + 25 * math.sin(n_ / len(idx) * math.pi)
            az = want_az if az is None else az + 0.05 * (want_az - az)
            cam.lookat[:] = [look[0], look[1], 0.11]
            cam.azimuth, cam.elevation = az, -17
            cam.distance = dist_s * (1.45 if H > W else 1.0)
            # keep Huey in sight: a ray from the camera to the trunk that hits anything not Huey's means a cabinet or
            # wall is in the way (the transitions tour hid him behind one during zoomies, 2026-10-05); move in and up
            blocked_now = False
            for _try in range(8):
                if not cam_blocked(model, data, cam, tp, trunk):
                    break
                blocked_now = True
                cam.distance *= 0.82
                cam.elevation = max(-60.0, cam.elevation - 6.0)
            still = cam_blocked(model, data, cam, tp, trunk)
            moved += blocked_now
            occluded += still
            r.update_scene(data, cam, opt)
            img = Image.fromarray(r.render())
            hud(img, title, recs[i], W, H)
            arr = np.asarray(img)
            means.append(float(arr.mean()))
            wr.append_data(arr)
            if n_ == len(idx) // 2:
                poster = img
        wr.close()
        r.close()
        mp4 = os.path.join(OUT, "%s_%s.mp4" % (key, tag))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "96k", "-shortest", "-movflags", "+faststart", mp4], check=True)
        os.remove(silent)
        png = os.path.join(OUT, "%s_%s.png" % (key, tag))
        poster.convert("RGB").save(png)
        # read back: frame count, not blank, not frozen, has an audio stream
        # streamed, one frame held at a time: a list of every decoded frame was ~5 GB for a 75 s video and mem-cap
        # killed the transitions tour at 2.2 GB (2026-10-05)
        rd = imageio.get_reader(mp4)
        nframes, diffs, prev = 0, [], None
        for q, f in enumerate(rd):
            f = np.asarray(f)
            if prev is not None:
                diffs.append(float(np.abs(f.astype(np.int16) - prev.astype(np.int16)).mean()))
            prev = f if q % 10 == 0 else None
            nframes += 1
        rd.close()
        frames = range(nframes)
        probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_name",
                                "-of", "csv=p=0", mp4], capture_output=True, text=True).stdout.strip()
        ok = abs(len(frames) - len(idx)) <= 2 and min(means) > 40 and max(diffs) > 0.05 and probe == "aac" \
            and occluded <= 0.02 * len(idx)
        res[tag] = {"mp4": mp4, "poster": png, "frames": len(frames), "expected": len(idx), "audio": probe,
                    "frames_camera_moved_for_sight": moved, "frames_huey_hidden": occluded,
                    "bytes": os.path.getsize(mp4), "max_frame_diff": round(max(diffs), 3), "readback_ok": ok}
        print(key, tag, res[tag], flush=True)
        if not ok:
            raise SystemExit("%s %s failed read-back" % (key, tag))
    return {"key": key, "title": title, "summary": summ, "videos": res}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", default=None)
    ap.add_argument("--sizes", default="16x9")
    ap.add_argument("--fps", type=int, default=25)
    a = ap.parse_args()
    keys = a.only.split(",") if a.only else list(SCENES)
    if a.list:
        for k, v in SCENES.items():
            print(k, "|", v[0], "|", v[1].__doc__.strip().splitlines()[0])
        return
    if a.sim:
        for k in keys:
            s = run_scene(k)
            print(json.dumps({x: s[x] for x in ("key", "seconds", "path_m", "max_tilt_deg", "fell", "states_s",
                                                "battery", "max_hunger_level", "charged", "touch_by", "wall_s")}), flush=True)
    if a.render:
        p = os.path.join(OUT, "render.json")
        res = json.load(open(p)) if os.path.exists(p) else {}
        for k in keys:
            res[k] = render(k, tuple(a.sizes.split(",")), a.fps)
            json.dump(res, open(p, "w"), indent=1)


if __name__ == "__main__":
    main()
