"""train.py: PPO on CPU for the Microduck one-leg and dance tasks (env.py), checkpoint often, export ONNX.

    train.py --task oneleg --init-onnx ../policies/BEST_alpha_walking.onnx --minutes 120
    train.py --task dance --minutes 120
    train.py --task oneleg --resume out/oneleg/ckpt.pt --minutes 60

Actor = Pollen's shape (obs normaliser -> 512-256-128 ELU -> 14), so the walking policy's weights load as a
warm start. The dance actor adds the reference table: action = table[floor(cmd[10] * N)] + mlp(obs).
Writes out/<task>/ckpt.pt every --ckpt-every iterations, out/<task>/log.jsonl every iteration, and
out/<task>/policy.onnx (input "obs" [1, 61], output "actions" [1, 14], run_policy.py metadata).
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import torch
import torch.nn as nn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import common  # noqa: E402
import env as E  # noqa: E402

torch.set_num_threads(2)


def mlp(sizes):
    layers = []
    for i in range(len(sizes) - 1):
        layers.append(nn.Linear(sizes[i], sizes[i + 1]))
        if i < len(sizes) - 2:
            layers.append(nn.ELU())
    return nn.Sequential(*layers)


class Actor(nn.Module):
    def __init__(self, dance_table=None):
        super().__init__()
        self.register_buffer("mean", torch.zeros(1, 61))
        self.register_buffer("std", torch.ones(1, 61))
        self.mlp = mlp([61, 512, 256, 128, 14])
        if dance_table is not None:
            self.register_buffer("table", torch.as_tensor(dance_table))
        else:
            self.table = None

    def forward(self, obs):
        a = self.mlp((obs - self.mean) / self.std)
        if self.table is not None:
            n = self.table.shape[0]
            idx = torch.clamp(torch.floor(obs[:, 50 + 10] * n), 0, n - 1).long()
            a = a + self.table[idx]
        return a


class RunningNorm:
    def __init__(self):
        self.n, self.mean, self.m2 = 1e-4, np.zeros(61), np.ones(61)

    def update(self, x):
        b = x.shape[0]
        bm, bv = x.mean(0), x.var(0)
        d = bm - self.mean
        tot = self.n + b
        self.mean = self.mean + d * b / tot
        self.m2 = self.m2 + bv * b + d ** 2 * self.n * b / tot
        self.n = tot

    @property
    def std(self):
        return np.sqrt(self.m2 / self.n) + 1e-2


def load_onnx_into(actor, path):
    import onnx
    from onnx import numpy_helper as nh
    I = {i.name: nh.to_array(i) for i in onnx.load(path).graph.initializer}
    sd = actor.state_dict()
    for k in ["mlp.0.weight", "mlp.0.bias", "mlp.2.weight", "mlp.2.bias", "mlp.4.weight", "mlp.4.bias",
              "mlp.6.weight", "mlp.6.bias"]:
        sd[k] = torch.as_tensor(I[k].copy())
    sd["mean"] = torch.as_tensor(I["obs_normalizer._mean"].copy())
    div = [k for k in I if "Div" in k][0]
    sd["std"] = torch.as_tensor(I[div].copy())
    actor.load_state_dict(sd)


def export_onnx(actor, path, task):
    actor = actor.eval()
    dummy = torch.zeros(1, 61)
    dummy[0, 50 + 10] = 0.3
    torch.onnx.export(actor, dummy, path, input_names=["obs"], output_names=["actions"], opset_version=17,
                      dynamo=False)
    import onnx
    m = onnx.load(path)
    meta = {"joint_names": ",".join(common.JOINT_NAMES),
            "default_joint_pos": ",".join("%.6f" % v for v in common.DEFAULT_POSE),
            "action_scale": "1.0", "task": task, "trainer": "sim/one-leg/train.py (CPU PPO)",
            "command": ("cmd[0]=vx 0..0.15, cmd[2]=wz" if task == "oneleg"
                        else "cmd[7]=sin(2pi ph) cmd[8]=cos(2pi ph) cmd[9]=1 cmd[10]=ph, ph=t/8s mod 1")}
    for k, v in meta.items():
        p = m.metadata_props.add(); p.key, p.value = k, v
    onnx.save(m, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["oneleg", "dance"], required=True)
    ap.add_argument("--envs", type=int, default=48)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--steps", type=int, default=48, help="rollout length per env per iteration")
    ap.add_argument("--minutes", type=float, default=60)
    ap.add_argument("--init-onnx")
    ap.add_argument("--resume")
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--init-std", type=float, default=0.3)
    ap.add_argument("--ckpt-every", type=int, default=20)
    ap.add_argument("--nice", type=int, default=10)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    os.nice(args.nice)
    out = os.path.join(HERE, "out", args.task)
    os.makedirs(out, exist_ok=True)
    torch.manual_seed(args.seed)

    table = None
    if args.task == "dance":
        import dance
        table = dance.table()
    actor = Actor(table)
    critic = mlp([61, 256, 256, 128, 1])
    log_std = nn.Parameter(torch.full((14,), float(np.log(args.init_std))))
    norm = RunningNorm()
    freeze_norm = False
    it0, steps0 = 0, 0
    if args.init_onnx:
        load_onnx_into(actor, args.init_onnx)
        freeze_norm = True
    elif args.task == "dance":
        with torch.no_grad():
            actor.mlp[-1].weight.mul_(0.01); actor.mlp[-1].bias.zero_()
    opt = torch.optim.Adam(list(actor.parameters()) + list(critic.parameters()) + [log_std], lr=args.lr)
    if args.resume:
        ck = torch.load(args.resume, weights_only=False)
        actor.load_state_dict(ck["actor"]); critic.load_state_dict(ck["critic"])
        log_std.data[:] = ck["log_std"]; opt.load_state_dict(ck["opt"])
        norm.__dict__.update(ck["norm"]); freeze_norm = ck["freeze_norm"]
        it0, steps0 = ck["it"], ck["steps"]
    lr = args.lr

    venv = E.VecEnv(args.task, args.envs, args.workers, seed=args.seed * 7919 + it0, nice=0)
    obs = venv.reset()
    N, T = args.envs, args.steps
    gamma, lam, clip, epochs, nmb = 0.99, 0.95, 0.2, 5, 4
    t_start = time.time()
    it, steps = it0, steps0
    eps_hist = []
    logf = open(os.path.join(out, "log.jsonl"), "a")
    while time.time() - t_start < args.minutes * 60:
        if not freeze_norm:
            norm.update(obs)
            actor.mean[:] = torch.as_tensor(norm.mean, dtype=torch.float32)
            actor.std[:] = torch.as_tensor(norm.std, dtype=torch.float32)
        B_obs = np.zeros((T, N, 61), np.float32); B_act = np.zeros((T, N, 14), np.float32)
        B_logp = np.zeros((T, N), np.float32); B_rew = np.zeros((T, N), np.float32)
        B_done = np.zeros((T, N), np.float32); B_val = np.zeros((T + 1, N), np.float32)
        t0 = time.time()
        with torch.no_grad():
            for t in range(T):
                o = torch.as_tensor(obs)
                mu = actor(o)
                std = log_std.exp()
                a = mu + std * torch.randn_like(mu)
                logp = (-0.5 * ((a - mu) / std) ** 2 - log_std - 0.9189385).sum(-1)
                v = critic((o - actor.mean) / actor.std).squeeze(-1)
                nobs, r, d, tr, eps = venv.step(a.numpy())
                B_obs[t], B_act[t], B_logp[t], B_rew[t] = obs, a.numpy(), logp.numpy(), r
                B_done[t] = (d | tr).astype(np.float32)
                B_val[t] = v.numpy()
                eps_hist.extend(eps)
                obs = nobs
            o = torch.as_tensor(obs)
            B_val[T] = critic((o - actor.mean) / actor.std).squeeze(-1).numpy()
        t_roll = time.time() - t0
        adv = np.zeros((T, N), np.float32); last = 0
        for t in reversed(range(T)):
            nd = 1 - B_done[t]
            delta = B_rew[t] + gamma * B_val[t + 1] * nd - B_val[t]
            last = delta + gamma * lam * nd * last
            adv[t] = last
        ret = adv + B_val[:T]
        fo = torch.as_tensor(B_obs.reshape(-1, 61)); fa = torch.as_tensor(B_act.reshape(-1, 14))
        flp = torch.as_tensor(B_logp.reshape(-1)); fadv = torch.as_tensor(adv.reshape(-1))
        fret = torch.as_tensor(ret.reshape(-1))
        fadv = (fadv - fadv.mean()) / (fadv.std() + 1e-8)
        n = fo.shape[0]; mb = n // nmb
        kls = []
        for ep in range(epochs):
            perm = torch.randperm(n)
            for k in range(nmb):
                idx = perm[k * mb:(k + 1) * mb]
                mu = actor(fo[idx]); std = log_std.exp()
                lp = (-0.5 * ((fa[idx] - mu) / std) ** 2 - log_std - 0.9189385).sum(-1)
                ratio = (lp - flp[idx]).exp()
                pl = -torch.min(ratio * fadv[idx], ratio.clamp(1 - clip, 1 + clip) * fadv[idx]).mean()
                v = critic((fo[idx] - actor.mean) / actor.std).squeeze(-1)
                vl = ((v - fret[idx]) ** 2).mean()
                ent = log_std.sum()
                loss = pl + 1.0 * vl - 0.002 * ent
                opt.zero_grad(); loss.backward()
                nn.utils.clip_grad_norm_(list(actor.parameters()) + list(critic.parameters()) + [log_std], 1.0)
                opt.step()
                with torch.no_grad():
                    log_std.clamp_(np.log(0.05), np.log(1.0))
                    kl = (flp[idx] - lp).mean().item()
                kls.append(kl)
        kl = float(np.mean(kls))
        lr = max(5e-5, lr / 1.5) if kl > 0.02 else (min(1e-3, lr * 1.5) if kl < 0.005 else lr)
        for g in opt.param_groups:
            g["lr"] = lr
        it += 1; steps += N * T
        recent = eps_hist[-200:]
        rec = {"it": it, "steps": steps, "min": round((time.time() - t_start) / 60, 2),
               "rew_per_step": round(float(B_rew.mean() / common.CTRL_DT), 3),
               "ep_len": round(float(np.mean([e["len"] for e in recent])), 1) if recent else None,
               "kl": round(kl, 4), "lr": round(lr, 6), "std": round(float(log_std.exp().mean()), 3),
               "sps": int(N * T / (time.time() - t0)), "roll_s": round(t_roll, 2)}
        if recent and args.task == "oneleg":
            rec["v"] = round(float(np.mean([e["v"] for e in recent])), 3)
            rec["rc_end"] = round(float(np.mean([e["rc"] for e in recent])), 3)
        if recent and args.task == "dance":
            rec["err_rad"] = round(float(np.mean([e["err"] for e in recent])), 3)
        eps_hist = recent
        logf.write(json.dumps(rec) + "\n"); logf.flush()
        if it % 5 == 0:
            print(json.dumps(rec), flush=True)
        if it % args.ckpt_every == 0:
            save(out, actor, critic, log_std, opt, norm, freeze_norm, it, steps, args.task)
    save(out, actor, critic, log_std, opt, norm, freeze_norm, it, steps, args.task)
    venv.close()


def save(out, actor, critic, log_std, opt, norm, freeze_norm, it, steps, task):
    ck = dict(actor=actor.state_dict(), critic=critic.state_dict(), log_std=log_std.data.clone(),
              opt=opt.state_dict(), norm=dict(norm.__dict__), freeze_norm=freeze_norm, it=it, steps=steps)
    torch.save(ck, os.path.join(out, "ckpt.tmp")); os.replace(os.path.join(out, "ckpt.tmp"), os.path.join(out, "ckpt.pt"))
    if it % 100 == 0:
        torch.save(ck, os.path.join(out, "ckpt_%06d.pt" % it))
    import copy
    export_onnx(copy.deepcopy(actor), os.path.join(out, "policy.onnx"), task)


if __name__ == "__main__":
    main()
