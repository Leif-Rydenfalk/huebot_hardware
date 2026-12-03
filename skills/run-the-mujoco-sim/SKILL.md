---
name: run-the-mujoco-sim
description: Run Huebot's MuJoCo walk, sit and stand checks with Pollen's ONNX policies from a fresh clone, and read the results. Use for simulation, policy or mass questions.
---

# Run the MuJoCo simulation

Run on 2026-12-03 from a fresh clone on Linux arm64: Python 3.11, mujoco 4.1.0, onnxruntime 1.32.0, with `microduck_rl` at `e3b30dd`. The macOS FreeCAD Python in the script headers is not required.

## Setup (from the repository root)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install mujoco onnxruntime numpy imageio imageio-ffmpeg

# Pollen's robot model is not in this repository. rl/reference/ is git-ignored.
git clone https://github.com/pollen-robotics/microduck_rl ../microduck_rl
mkdir -p rl/reference/pollen-microduck-rl
SRC=../microduck_rl/src/mjlab_microduck/robot/microduck
cp -r $SRC/assets $SRC/robot_walk.xml $SRC/robot_allcollisions.xml rl/reference/pollen-microduck-rl/
```

Microduck's files have their own licence terms; do not commit them here.

## Run

```bash
cd rl
python sim/run_policy.py --policy walking --robot ours --seconds 8 --vx 0.25
python sim/run_policy.py --policy walking --robot sim/microduck_hd1910.xml --seconds 8 --vx 0.25
python sim/run_policy.py --policy sitstand --robot ours_allcollisions --seconds 8
python sim/run_policy.py --policy stand --robot ours_allcollisions --start SIT --seconds 6
python sim/run_policy.py --all          # standard set
```

Each run writes `rl/out/sim/<name>_summary.json` and `<name>_traj.npz`.

Video (slow on a machine without a GPU, about 2 minutes for 8 s):

```bash
MUJOCO_GL=egl python sim/render_video.py --traj out/sim/walking_ours_traj.npz --mp4 out/sim/walk.mp4
```

## Read the result

Look at `walked_m`, `fell`, `max_tilt_deg`, `trunk_z_m`. From the run above:

| Run | walked_m | max_tilt_deg | fell |
| --- | ---: | ---: | --- |
| walking, `ours`, vx 0.25 | 0.73 | 4.0 | false |
| walking, `microduck_hd1910.xml`, vx 0.25 | 0.74 | 3.9 | false |

- `fell` is true for `sitstand` because the commanded sit lowers the trunk under the 0.06 m rule. Look at the video before calling it a fall.
- Below about vx 0.20 to 0.25 the walking policy mostly stands still. That is not a bug in your change.

## What this does and does not prove

- `--robot ours` swaps only **visual** meshes. Collision shapes and inertials stay Pollen's, so a changed STL does not change the physics.
- `microduck_hd1910.xml` adds the heavier servo mass but keeps Pollen's actuator model. The measured Feetech model (25 ms latency) has not been run.
- A pass in simulation is not a walking robot.

## Change masses or models

`sim/make_hd1910_model.py` regenerates `microduck_hd1910*.xml` from `microduck_ours*.xml`; it **rewrites those files** when run, even with `--help`. Do not hand-edit generated XML. `sim/swap_meshes.py` needs internal files that are not published, so it does not run here.

Many other scripts in `rl/sim/` are bench or one-off analyses with hardware or private paths. Read a script's header before running it.
