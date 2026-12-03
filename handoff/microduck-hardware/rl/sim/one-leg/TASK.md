# Task: train the Microduck to walk on one leg, in simulation

For an operator lane of foreman/microduck-assembly.8, 2026-10-03 18:33 CST. Goal microduck-assembly.8-10031829-38.

> Leif 18:29: "Train the model to run on one leg in the simulation software."
> Hans 18:26 (relayed by Leif): "If you can train the model to walk with only one leg [Chuckle]"
> Leif 18:30: "The nerwork should be the whole duck running and balancing on one leg"
> Leif 18:30: "put an operator on it"

## What to build

1. Fork Pollen's `microduck_rl` (mjlab + PPO, the recipe behind `sim/policies/BEST_alpha_walking.onnx`) into a
   private repo `Leif-Rydenfalk/microduck-rl-oneleg` (or a branch), task `Mjlab-OneLeg-Flat-MicroDuck`:
   - robot: the WHOLE duck, our model (`sim/microduck_ours.xml`), all 14 joints are actions (both legs, neck,
     head). It runs and balances on the LEFT foot only: any right-foot ground contact is penalised (and ends the
     episode after a grace period); the right leg is free to swing for balance.
   - start pose: balanced on the left foot; command: forward speed 0 to 0.15 m/s plus turn rate.
   - reward: Pollen's velocity tracking + upright + alive terms, plus a hop/contact term so the gait can
     leave the ground; terminate on trunk height < 0.06 m or tilt > 60 deg (`sim/run_policy.py` fall rule).
   - keep Pollen's actuator model (BAM), domain randomization and 50 Hz control, so it can run on the real leg.
2. Compute: **this Mac's CPU** (Leif 18:31: "Train slowly on the mac"). mjlab needs CUDA, so port the task to
   CPU MuJoCo vectorized envs + PPO; `mac-room` before each heavy run, low priority (nice), checkpoint often.
3. Export ONNX; evaluate in `sim/run_policy.py` style on CPU MuJoCo: does it stay up 30 s, distance, falls in
   8 seeds. Render a video (`sim/render_video.py`). Then the same ONNX on the bench leg through
   `sim/unoq_leg_real.py` (hip 22, knee 23, ankle 24 real; hip yaw/roll simulated).

## Done when

A trained one-leg ONNX that keeps the duck upright and moving for 30 s in at least 6 of 8 seeds, a video of it,
committed with a report `docs/ONE-LEG-POLICY-<date>.md`; reported to foreman/microduck-assembly.8.

## Checkpoint: paused 2026-10-03 18:36 CST (foreman/microduck-assembly.8.2)

Paused by foreman/microduck-assembly.8 for Leif's 18:34 priority (pet software, `docs/PET-SOFTWARE-TASK.md`).
Compute decided by Leif 18:31: "Train slowly on the mac" (no GPU rental).

Where it got to:
1. mjlab needs CUDA, so the plan is a CPU trainer here in `sim/one-leg/`: MuJoCo CPU envs on `sim/microduck_ours.xml`
   (via `sim/common.py load_model("ours")`, actuator class `chosen_actuator`, kp 0.55, forcerange 0.96) + PyTorch PPO.
   Obs kept at the 61-wide layout of `sim/run_policy.py` (gyro, gravity, q-default, qdot, last action, cmd 13) so the
   ONNX drops into `run_policy.py`, `render_video.py` and `unoq_leg_real.py` unchanged.
2. Venv built: `sim/one-leg/.venv` (python 3.12, torch 2.14.1, mujoco 3.14.0, onnxruntime 1.30.0; gitignored).
3. Foot geoms for the contact rule: `left_foot_collision`, `right_foot_collision`.
4. Pollen's reward recipe to port: `microduckling/simulation/third-party/microduck_rl/src/mjlab_microduck/tasks/microduck_velocity_env_cfg.py`
   (lines 289-349: pose 1.0, upright 2.0, lin/ang vel tracking 2.0, air_time 3.0, foot_slip -0.1, action_rate -0.1 ramp).
5. Not written yet: env.py, train.py, export, eval. No training run made. Mac was TIGHT (load 27-29) at 18:35.

## Added 2026-10-03 18:41: dancing (Leif)

> Leif 18:41: "the ad should be for the kit also. make a version where they print it at home and make the
> landscape more pretty and make it do awesome stuff like dancing train it to dance and walk on one leg."

Second task, same pipeline: **dance**. A reference dance (keyframed joint trajectories for all 14 joints, a
4-8 s loop to a beat: head bobs, side steps, a spin, one-leg pose) and a motion-imitation policy (DeepMimic-style
reward: track the reference joint angles + keep balance) so the duck dances in MuJoCo without falling. Same
evaluation: 30 s, 8 seeds, video. The dance and one-leg videos also feed the kit ad (foreman/microduck-assembly.10).
Resume from checkpoint 21fb6d29 (torch venv ready, no run yet).
