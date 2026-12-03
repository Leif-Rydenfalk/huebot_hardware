"""env.py: CPU MuJoCo vector env for the Microduck one-leg and dance tasks.

Same robot, actuators, 50 Hz loop and 61-wide observation as sim/run_policy.py, so an exported ONNX
runs there unchanged:
  obs = [gyro 3 | projected gravity 3 | q - DEFAULT_POSE 14 | qdot 14 | last action 14 | cmd 13]
  ctrl = DEFAULT_POSE + action; 4 x mj_step at 0.005 s.
Command slots: [vx vy wz | neck head_pitch head_yaw head_roll | 6 body slots].
  oneleg: cmd[0] = vx (0..0.15 m/s), cmd[2] = wz; nothing else (the warm start's normaliser has
          std 0.013 on the body slots, so a flag there would read as 77 sigma).
  dance:  cmd[7] = sin(2 pi phase), cmd[8] = cos(2 pi phase), cmd[9] = 1.0, cmd[10] = phase in [0, 1).

Tasks
  oneleg  the whole duck runs and balances on the LEFT foot. Right-foot ground contact is penalised and
          ends the episode after 5 control steps (0.1 s) of contact. Fall rule = run_policy.py.
  dance   DeepMimic-style tracking of the keyframed loop in dance.py (joint angles + balance).

Vectorised over worker processes (VecEnv), each holding a slice of the envs; workers run niced.
"""
import multiprocessing as mp
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, SIM)
sys.path.insert(0, HERE)
import common  # noqa: E402
from common import CMD_SIZE, DECIMATION, DEFAULT_POSE, NUM_JOINTS, OBS_SIZE  # noqa: E402

CTRL_DT = common.CTRL_DT
FALL_Z = 0.06
FALL_TILT = np.radians(60.0)
LEG_L = [0, 1, 2, 3, 4]
HEAD = [5, 6, 7, 8]
LEG_R = [9, 10, 11, 12, 13]
SCENE = os.path.join(HERE, "out", "scene_oneleg.xml")

# One-leg start pose (q - DEFAULT_POSE offsets), found by onelegpose.py: right foot lifted, trunk over the
# left foot. Overwritten from out/oneleg_pose.json when present.
ONELEG_OFFSET = np.zeros(NUM_JOINTS, np.float32)


def load_oneleg_offset():
    p = os.path.join(HERE, "out", "oneleg_pose.json")
    if os.path.exists(p):
        import json
        return np.array(json.load(open(p))["offset"], np.float32)
    return ONELEG_OFFSET


def quat_rot_inv(q, v):
    w, xyz = q[0], q[1:4]
    t = np.cross(xyz, v) * 2
    return v - w * t + np.cross(xyz, t)


class Duck:
    """One MuJoCo duck: reset, step, observe, reward."""

    def __init__(self, model, task, seed, dr=True):
        import mujoco
        self.mj = mujoco
        self.m0 = model
        self.m = model
        self.d = mujoco.MjData(model)
        self.task = task
        self.rng = np.random.default_rng(seed)
        self.dr = dr
        m = model
        self.trunk = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "trunk_base")
        self.gyro = int(m.sensor_adr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SENSOR, "imu_ang_vel")])
        self.qi = np.array([m.jnt_qposadr[m.actuator_trnid[i, 0]] for i in range(m.nu)])
        self.vi = np.array([m.jnt_dofadr[m.actuator_trnid[i, 0]] for i in range(m.nu)])
        self.floor = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "floor")
        self.lf = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "left_foot_collision")
        self.rf = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "right_foot_collision")
        self.lfs = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SITE, "left_foot")
        self.rfs = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SITE, "right_foot")
        self.key = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_KEY, "STAND")
        self.kp0 = m.actuator_gainprm[:, 0].copy()
        self.fric0 = m.geom_friction[:, 0].copy()
        self.mass0 = m.body_mass.copy()
        self.lo = np.array([m.jnt_range[m.actuator_trnid[i, 0], 0] for i in range(m.nu)])
        self.hi = np.array([m.jnt_range[m.actuator_trnid[i, 0], 1] for i in range(m.nu)])
        self.oneleg_off = load_oneleg_offset()
        self.max_steps = 1000
        if task == "dance":
            import dance
            self.dance = dance
        self.reset()

    # ------------------------------------------------------------------ reset
    def reset(self):
        mj, m, d, r = self.mj, self.m, self.d, self.rng
        if self.dr:   # domain randomisation: foot friction, kp, trunk mass (Pollen randomises the same three)
            k = r.uniform(0.9, 1.1)
            m.actuator_gainprm[:, 0] = self.kp0 * k
            m.actuator_biasprm[:, 1] = -self.kp0 * k
            m.geom_friction[:, 0] = self.fric0 * r.uniform(0.6, 1.2)
            m.body_mass[self.trunk] = self.mass0[self.trunk] * r.uniform(0.9, 1.1)
        mj.mj_resetDataKeyframe(m, d, self.key)
        self.t = 0
        self.phase0 = 0.0
        if self.task == "oneleg":
            q = DEFAULT_POSE + self.oneleg_off
            self.cmd_v = r.uniform(0.0, 0.15) if r.random() < 0.8 else 0.0
            self.cmd_w = r.uniform(-0.5, 0.5) if r.random() < 0.5 else 0.0
        else:
            self.phase0 = r.random()
            q = self.dance.ref_q(self.phase0 * self.dance.PERIOD)
            self.cmd_v = self.cmd_w = 0.0
        q = q + r.normal(0, 0.02, NUM_JOINTS)
        d.qpos[self.qi] = q
        d.ctrl[:] = q
        d.qpos[3:7] = [1, 0, 0, 0]
        yaw = r.uniform(-np.pi, np.pi)
        d.qpos[3:7] = [np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)]
        # settle the height so the stance foot just touches
        mj.mj_forward(m, d)
        foot = self.lfs if self.task == "oneleg" else None
        zmin = d.site_xpos[foot, 2] if foot is not None else min(d.site_xpos[self.lfs, 2], d.site_xpos[self.rfs, 2])
        d.qpos[2] -= zmin - 0.003
        mj.mj_forward(m, d)
        self.last_a = (q - DEFAULT_POSE).astype(np.float32)
        self.prev_a = self.last_a.copy()
        self.rcount = 0
        self.lair = 0.0
        self.push_t = r.integers(100, 300)
        return self.obs()

    def phase(self):
        return (self.phase0 + self.t * CTRL_DT / self.dance.PERIOD) % 1.0

    def cmd(self):
        c = np.zeros(CMD_SIZE, np.float32)
        if self.task == "oneleg":
            c[0], c[2] = self.cmd_v, self.cmd_w
        else:
            ph = 2 * np.pi * self.phase()
            c[7], c[8], c[9], c[10] = np.sin(ph), np.cos(ph), 1.0, self.phase()
        return c

    def obs(self):
        d = self.d
        q = d.xquat[self.trunk]
        o = np.concatenate([
            d.sensordata[self.gyro:self.gyro + 3],
            quat_rot_inv(q, np.array([0, 0, -1.0])),
            d.qpos[self.qi] - DEFAULT_POSE,
            d.qvel[self.vi],
            self.last_a,
            self.cmd(),
        ]).astype(np.float32)
        if self.dr:
            o[:3] += self.rng.normal(0, 0.05, 3)
            o[6:20] += self.rng.normal(0, 0.01, 14)
            o[20:34] += self.rng.normal(0, 0.1, 14)
        return o

    def contacts(self):
        d = self.d
        lc = rc = False
        for i in range(d.ncon):
            c = d.contact[i]
            g = (c.geom1, c.geom2)
            if self.floor in g:
                if self.lf in g:
                    lc = True
                if self.rf in g:
                    rc = True
        return lc, rc

    # ------------------------------------------------------------------ step
    def step(self, a):
        mj, m, d = self.mj, self.m, self.d
        a = np.clip(a, -3, 3).astype(np.float32)
        d.ctrl[:] = DEFAULT_POSE + a
        if self.dr and self.t == self.push_t:     # one random shove per episode
            d.qvel[0:2] += self.rng.normal(0, 0.15, 2)
        for _ in range(DECIMATION):
            mj.mj_step(m, d)
        self.prev_a, self.last_a = self.last_a, a
        self.t += 1
        mj.mj_forward(m, d)
        return self.reward(a)

    def reward(self, a):
        d = self.d
        q = d.xquat[self.trunk]
        g = quat_rot_inv(q, np.array([0, 0, -1.0]))
        tilt = np.arccos(np.clip(-g[2], -1, 1))
        z = d.qpos[2]
        fell = bool(z < FALL_Z or tilt > FALL_TILT or not np.all(np.isfinite(d.qpos)))
        lc, rc = self.contacts()
        # body-frame velocities
        v_body = quat_rot_inv(q, d.qvel[0:3])
        wz = d.qvel[5]
        jq = d.qpos[self.qi]
        rate = float(np.sum((a - self.prev_a) ** 2))
        info = {}
        if self.task == "oneleg":
            r_alive = 1.0
            r_up = 2.0 * np.exp(-(g[0] ** 2 + g[1] ** 2) / 0.05)
            r_v = 2.0 * np.exp(-((v_body[0] - self.cmd_v) ** 2 + v_body[1] ** 2) / 0.01)
            r_w = 1.0 * np.exp(-(wz - self.cmd_w) ** 2 / 0.5)
            self.rcount = self.rcount + 1 if rc else 0
            r_rc = -3.0 * float(rc)
            rz = d.site_xpos[self.rfs, 2]
            r_clear = 1.0 * float(np.clip(rz / 0.02, 0, 1))
            self.lair = self.lair + CTRL_DT if not lc else 0.0
            r_hop = 0.5 * float(0.0 < self.lair < 0.15) * float(self.cmd_v > 0.04)
            r_head = 0.5 * np.exp(-np.sum((jq[HEAD] - DEFAULT_POSE[HEAD]) ** 2) / 0.2)
            r_rate = -0.05 * rate
            r_lim = -1.0 * float(np.sum((jq < self.lo + 0.02) | (jq > self.hi - 0.02)))
            r = r_alive + r_up + r_v + r_w + r_rc + r_clear + r_hop + r_head + r_rate + r_lim
            done = fell or self.rcount >= 5
            info = dict(rc=float(rc), v=float(v_body[0]))
        else:
            ph = self.phase()
            qref = self.dance.ref_q(ph * self.dance.PERIOD)
            err = jq - qref
            r_pose = 3.0 * np.exp(-2.0 * np.sum(err ** 2))
            r_legs = 1.0 * np.exp(-5.0 * np.sum(err[LEG_L + LEG_R] ** 2))
            r_up = 1.5 * np.exp(-(g[0] ** 2 + g[1] ** 2) / 0.1)
            r_alive = 1.0
            r_drift = 0.5 * np.exp(-np.sum(d.qvel[0:2] ** 2) / 0.01)
            r_rate = -0.05 * rate
            r = r_pose + r_legs + r_up + r_alive + r_drift + r_rate
            done = fell
            info = dict(err=float(np.sqrt(np.mean(err ** 2))))
        if fell:
            r -= 10.0
        trunc = (not done) and self.t >= self.max_steps
        return float(r) * CTRL_DT, done, trunc, info


def _worker(remote, task, n, seed, nice):
    if nice:
        os.nice(nice)
    import mujoco
    os.makedirs(os.path.dirname(SCENE), exist_ok=True)
    model = mujoco.MjModel.from_xml_path(SCENE)
    ducks = []
    for i in range(n):
        ducks.append(Duck(model if i == 0 else mujoco.MjModel.from_xml_path(SCENE), task, seed + i))
    while True:
        cmd, data = remote.recv()
        if cmd == "reset":
            remote.send(np.stack([dk.reset() for dk in ducks]))
        elif cmd == "step":
            obs, rew, done, trunc, ep = [], [], [], [], []
            for dk, a in zip(ducks, data):
                r, dn, tr, info = dk.step(a)
                if dn or tr:
                    ep.append(dict(len=dk.t, **info))
                    o = dk.reset()
                else:
                    o = dk.obs()
                obs.append(o); rew.append(r); done.append(dn); trunc.append(tr)
            remote.send((np.stack(obs), np.array(rew, np.float32), np.array(done), np.array(trunc), ep))
        elif cmd == "close":
            remote.close()
            return


class VecEnv:
    def __init__(self, task, n_envs, n_workers, seed=0, nice=10):
        common.load_model("ours", SCENE)  # writes the scene file the workers read
        ctx = mp.get_context("spawn")
        per = [n_envs // n_workers + (1 if i < n_envs % n_workers else 0) for i in range(n_workers)]
        self.remotes, self.procs = [], []
        for w, k in enumerate(per):
            a, b = ctx.Pipe()
            p = ctx.Process(target=_worker, args=(b, task, k, seed + 1000 * w, nice), daemon=True)
            p.start()
            self.remotes.append(a)
            self.procs.append(p)
        self.per = per
        self.n = n_envs

    def reset(self):
        for r in self.remotes:
            r.send(("reset", None))
        return np.concatenate([r.recv() for r in self.remotes])

    def step(self, actions):
        i = 0
        for r, k in zip(self.remotes, self.per):
            r.send(("step", actions[i:i + k]))
            i += k
        out = [r.recv() for r in self.remotes]
        eps = [e for o in out for e in o[4]]
        return (np.concatenate([o[0] for o in out]), np.concatenate([o[1] for o in out]),
                np.concatenate([o[2] for o in out]), np.concatenate([o[3] for o in out]), eps)

    def close(self):
        for r in self.remotes:
            try:
                r.send(("close", None))
            except Exception:
                pass
        for p in self.procs:
            p.join(timeout=2)
