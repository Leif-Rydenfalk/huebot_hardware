"""onelegpose.py: find a start pose that stands on the LEFT foot alone with every servo holding its target
(no policy), by random search over 6 joint offsets. Scored by how long the duck stays up on one foot
(fall rule of run_policy.py, any right-foot contact ends the trial). Writes out/oneleg_pose.json.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import env as E  # noqa: E402
import common  # noqa: E402

# indices: 1 L hip roll, 2 L hip pitch, 4 L ankle, 10 R hip roll, 11 R hip pitch, 12 R knee
DIMS = [1, 2, 4, 10, 11, 12]


def trial(duck, off, seconds=3.0):
    duck.oneleg_off = off
    duck.reset()
    n = int(seconds / E.CTRL_DT)
    for k in range(n):
        _, done, _, info = duck.step(off.astype(np.float32))
        if done:
            return k, info
    return n, info


def main():
    import mujoco
    common.load_model("ours", E.SCENE)
    m = mujoco.MjModel.from_xml_path(E.SCENE)
    duck = E.Duck(m, "oneleg", 0, dr=False)
    # which sign lifts the right foot
    for j, s in [(11, 1), (11, -1), (12, 1), (12, -1)]:
        o = np.zeros(14, np.float32); o[j] = 0.6 * s
        duck.d.qpos[duck.qi] = common.DEFAULT_POSE + o
        mujoco.mj_forward(m, duck.d)
        print("joint", common.JOINT_NAMES[j], s, "rfoot z", round(duck.d.site_xpos[duck.rfs, 2], 4))
    rng = np.random.default_rng(0)
    best, bestk = None, -1
    scale = np.array([0.35, 0.4, 0.4, 0.35, 1.0, 1.2])
    centre = np.zeros(6)
    for it in range(400):
        x = centre + rng.normal(0, 1, 6) * scale * (0.5 if bestk > 0 else 1.0)
        off = np.zeros(14, np.float32); off[DIMS] = x
        off = np.clip(common.DEFAULT_POSE + off, duck.lo, duck.hi) - common.DEFAULT_POSE
        k, _ = trial(duck, off)
        # require the right foot clear of the floor at start
        if k > bestk:
            best, bestk, centre = off.copy(), k, off[DIMS].copy()
            print(it, "steps up", k, np.round(off[DIMS], 3), flush=True)
            if k >= 150:
                break
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    json.dump({"offset": [float(v) for v in best], "steps_up_hold_only": int(bestk), "dims": DIMS,
               "note": "q = DEFAULT_POSE + offset; servos hold it, no policy; 50 Hz steps until fall/right contact"},
              open(os.path.join(HERE, "out", "oneleg_pose.json"), "w"), indent=1)
    print("best", bestk, "steps")


if __name__ == "__main__":
    main()
