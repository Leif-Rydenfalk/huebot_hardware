"""dance.py: the Microduck's reference dance, keyframed joint angles for all 14 joints, an 8 s loop at
120 bpm (16 beats of 0.5 s). Smoothstep between keyframes, periodic. Offsets are added to DEFAULT_POSE.

Beats (0.5 s each):
   0-3  head bobs on every beat (neck + head pitch) while the knees bounce
   4-5  sway left then right (hip roll, both legs), head tilts with it
   6-7  look left, look right (head yaw), body twist (hip yaw both legs)
   8-9  deep knee dip and rise, head up
  10-11 right toe tap: right foot lifts and taps forward, trunk shifts left
  12-13 twist the other way, head yaw follows
  14-15 one-leg pose: right foot up and held for a beat, then down
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from common import DEFAULT_POSE, JOINT_NAMES, NUM_JOINTS  # noqa: E402

BEAT = 0.5
PERIOD = 16 * BEAT
J = {n: i for i, n in enumerate(JOINT_NAMES)}


def pose(**kw):
    o = np.zeros(NUM_JOINTS)
    for k, v in kw.items():
        if k == "bounce":      # knee bend on both legs, the sign pattern of DEFAULT_POSE (left -, right +)
            o[J["left_hip_pitch"]] -= v; o[J["left_knee"]] += 2 * v; o[J["left_ankle"]] -= v
            o[J["right_hip_pitch"]] += v; o[J["right_knee"]] -= 2 * v; o[J["right_ankle"]] += v
        elif k == "sway":      # both hip rolls the same way: the trunk slides sideways over the feet
            o[J["left_hip_roll"]] += v; o[J["right_hip_roll"]] += v
        elif k == "twist":     # both hip yaws the same way: the trunk turns on planted feet
            o[J["left_hip_yaw"]] += v; o[J["right_hip_yaw"]] += v
        elif k == "rlift":     # right foot up (hip pitch -, knee +), measured sign in onelegpose.py
            o[J["right_hip_pitch"]] -= v; o[J["right_knee"]] += v
        elif k == "nod":
            o[J["neck_pitch"]] += v; o[J["head_pitch"]] -= 0.5 * v
        else:
            o[J[k]] += v
    return o


# (beat, offsets). Keyframe at every half beat where needed; the loop closes at beat 16 = beat 0.
KEYS = [
    (0.0, pose()),
    (0.5, pose(nod=0.35, bounce=0.12)),
    (1.0, pose()),
    (1.5, pose(nod=0.35, bounce=0.12)),
    (2.0, pose()),
    (2.5, pose(nod=0.35, bounce=0.12)),
    (3.0, pose()),
    (3.5, pose(nod=0.35, bounce=0.12)),
    (4.0, pose(sway=0.18, head_roll=0.3)),
    (5.0, pose(sway=-0.18, head_roll=-0.3)),
    (6.0, pose(head_yaw=0.8, twist=0.2)),
    (7.0, pose(head_yaw=-0.8, twist=-0.2)),
    (8.0, pose()),
    (8.5, pose(bounce=0.3, nod=-0.2)),
    (9.5, pose(head_pitch=-0.3)),
    (10.0, pose(sway=0.2, left_hip_roll=0.15)),
    (10.5, pose(sway=0.2, left_hip_roll=0.15, rlift=0.6)),
    (11.0, pose(sway=0.2, left_hip_roll=0.15)),
    (11.5, pose(sway=0.2, left_hip_roll=0.15, rlift=0.6)),
    (12.0, pose(twist=-0.2, head_yaw=-0.8)),
    (13.0, pose(twist=0.2, head_yaw=0.8)),
    (14.0, pose(sway=0.2, left_hip_roll=0.2)),
    (14.5, pose(sway=0.2, left_hip_roll=0.2, rlift=0.9, nod=0.3, head_yaw=0.5)),
    (15.0, pose(sway=0.2, left_hip_roll=0.2, rlift=0.9, nod=0.3, head_yaw=-0.5)),
    (15.5, pose(sway=0.1)),
    (16.0, pose()),
]
_T = np.array([k[0] * BEAT for k in KEYS])
_Q = np.stack([k[1] for k in KEYS])


def ref_off(t):
    t = t % PERIOD
    i = int(np.searchsorted(_T, t, side="right") - 1)
    i = min(i, len(_T) - 2)
    s = (t - _T[i]) / (_T[i + 1] - _T[i])
    s = s * s * (3 - 2 * s)
    return (1 - s) * _Q[i] + s * _Q[i + 1]


def ref_q(t):
    return (DEFAULT_POSE + ref_off(t)).astype(np.float32)


TABLE_N = int(round(PERIOD / 0.02))   # one row per 50 Hz control step


def table():
    """-> (TABLE_N, 14) offsets, row k = ref_off(k * 0.02). The ONNX carries this table."""
    return np.stack([ref_off(k * PERIOD / TABLE_N) for k in range(TABLE_N)]).astype(np.float32)
