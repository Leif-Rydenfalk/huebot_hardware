#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""unoq_policy_figures.py -- figures for docs/UNOQ-POLICY-SIM-2026-10-03.md, from out/sim/unoq/{timing,sweep}.json.

    PY=/Applications/FreeCAD.app/Contents/Resources/bin/python
    MUJOCO_GL=glfw $PY sim/unoq_policy_figures.py   -> docs/unoq-policy-sim/*.png

fig1-loop-budget.png   the 20 ms control period split into observation, inference, bridge RPC, bus wire time
fig2-walk-per-case.png forward distance over 30 s, one panel per friction/latency case (seed 0), falls marked
fig3-speed-falls.png   mean forward speed per case over 8 seeds, fall count written on each bar
fig4-sim-frame.png     one MuJoCo frame of the +50 % friction, 21 ms latency walk at t = 15 s
Every PNG is read back and refused if blank. Written by foreman/microduck-assembly.7.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

IN = os.path.join(common.OUT_DIR, "unoq")
FIG = os.path.join(common.ROOT, "docs", "unoq-policy-sim")
BLUE, ORANGE, AQUA, YELLOW = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
CRIT = "#d03b3b"
INK, MUTED, GRID = "#1f1f1e", "#6b6a63", "#e4e3dc"


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def check_png(p):
    img = plt.imread(p)
    assert img.size and float(img[..., :3].std()) > 0.02, "blank figure " + p
    return p


def label(c):
    lat = {"d0": "0 ms", "dtask": "21 ms", "dloop": "38 ms"}[c["name"].split("_")[-1]]
    return "joints x%g, feet x%g, latency %s" % (c["joint"], c["foot"], lat)


def fig1(t):
    infer = [t["a53_estimate"]["routeA_speed_ratio"]["p50_ms"][0], t["a53_estimate"]["inference_worst_ms"]]
    rows = ["central", "worst"]
    parts = [("observation (est.)", [t["loop"]["obs_build_ms_estimate"]] * 2, MUTED),
             ("inference on A53 (est.)", infer, BLUE),
             ("bridge RPC (measured)", [t["bus"]["rpc_round_trip_ms"]] * 2, ORANGE),
             ("14 reads + 1 sync write on wire (calc.)", [b - t["bus"]["rpc_round_trip_ms"] for b in t["bus"]["total_bus_ms"]], AQUA)]
    fig, ax = plt.subplots(figsize=(8, 2.6), dpi=150)
    left = np.zeros(2)
    for name, v, col in parts:
        ax.barh(rows, v, left=left, color=col, edgecolor="white", linewidth=2, height=0.5, label=name)
        left += np.array(v)
    ax.axvline(t["period_ms"], color=INK, lw=1.5, ls="--")
    ax.text(t["period_ms"], 1.42, " 20 ms period (50 Hz)", color=INK, fontsize=8, va="bottom")
    for i, tot in enumerate(left):
        ax.text(tot + 0.2, i, "%.1f ms" % tot, va="center", fontsize=8, color=INK)
    ax.set_xlim(0, 24)
    ax.set_xlabel("ms per control tick", color=MUTED, fontsize=8)
    ax.set_title("UNO Q loop budget for one policy tick", loc="left", fontsize=10, color=INK)
    style(ax)
    ax.legend(fontsize=7, frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.32))
    fig.tight_layout()
    p = os.path.join(FIG, "fig1-loop-budget.png")
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    return check_png(p)


def fig2(s):
    cs = s["cases"]
    n = len(cs)
    cols = 3
    rows = int(np.ceil(n / cols))
    fig, axs = plt.subplots(rows, cols, figsize=(11, 2.0 * rows), dpi=130, sharex=True, sharey=True)
    for ax, c in zip(axs.flat, cs):
        d = np.load(os.path.join(IN, c["name"] + "_traj.npz"))
        x = d["x"] - d["x"][0]
        ax.plot(d["t"], x, color=BLUE, lw=2)
        fallmask = (d["z"] < 0.06) | (d["tilt"] > 60)
        if fallmask.any():
            i = int(np.argmax(fallmask))
            ax.plot(d["t"][i], x[i], marker="X", ms=9, color=CRIT, mec="white")
            ax.text(d["t"][i], x[i] + 0.3, "fell %.1f s" % d["t"][i], color=INK, fontsize=7, ha="center")
        ax.set_title(label(c), fontsize=7.5, loc="left", color=INK)
        ax.text(0.98, 0.05, "falls %d/%d  v %.3f m/s" % (c["falls"], c["seeds"], c["forward_speed_m_s"][0]),
                transform=ax.transAxes, ha="right", fontsize=7, color=MUTED)
        style(ax)
    for ax in list(axs.flat)[n:]:
        ax.axis("off")
    for ax in axs[-1]:
        ax.set_xlabel("time (s)", fontsize=8, color=MUTED)
    for ax in axs[:, 0]:
        ax.set_ylabel("forward x (m)", fontsize=8, color=MUTED)
    fig.suptitle("Forward distance over 30 s per friction / latency case (seed 0; vx command 0.25 m/s)", x=0.01,
                 ha="left", fontsize=10, color=INK)
    fig.tight_layout()
    p = os.path.join(FIG, "fig2-walk-per-case.png")
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    return check_png(p)


def fig3(s):
    cs = s["cases"]
    v = [c["forward_speed_m_s"][0] for c in cs]
    e = [c["forward_speed_m_s"][1] for c in cs]
    fig, ax = plt.subplots(figsize=(8, 0.34 * len(cs) + 1), dpi=150)
    y = np.arange(len(cs))[::-1]
    cols = [CRIT if c["falls"] else BLUE for c in cs]
    ax.barh(y, v, xerr=e, color=cols, edgecolor="white", linewidth=2, height=0.7, error_kw=dict(ecolor=MUTED, lw=1))
    for yi, c, vi in zip(y, cs, v):
        txt = "fell %d/%d" % (c["falls"], c["seeds"]) if c["falls"] else "0/%d falls" % c["seeds"]
        ax.text(max(vi, 0) + 0.008, yi, txt, va="center", fontsize=7, color=INK)
    ax.set_yticks(y)
    ax.set_yticklabels([label(c) for c in cs], fontsize=7, color=INK)
    ax.set_xlabel("mean forward speed over 8 seeds (m/s); red bar = falls", fontsize=8, color=MUTED)
    ax.set_title("Walking speed and falls per case", loc="left", fontsize=10, color=INK)
    style(ax)
    fig.tight_layout()
    p = os.path.join(FIG, "fig3-speed-falls.png")
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    return check_png(p)


def fig4():
    import mujoco
    d = np.load(os.path.join(IN, "j1.5_f1.5_dtask_traj.npz"))
    model = mujoco.MjModel.from_xml_path(str(d["scene"]))
    data = mujoco.MjData(model)
    i = int(np.argmin(np.abs(d["t"] - 15.0)))
    data.qpos[:] = d["qpos"][i]
    mujoco.mj_forward(model, data)
    r = mujoco.Renderer(model, 480, 640)
    cam = mujoco.MjvCamera()
    cam.lookat[:] = data.qpos[:3]
    cam.lookat[2] = 0.08
    cam.distance, cam.azimuth, cam.elevation = 0.55, 135, -18
    r.update_scene(data, cam)
    img = r.render()
    p = os.path.join(FIG, "fig4-sim-frame.png")
    plt.imsave(p, img)
    return check_png(p)


def main():
    os.makedirs(FIG, exist_ok=True)
    t = json.load(open(os.path.join(IN, "timing.json")))
    s = json.load(open(os.path.join(IN, "sweep.json")))
    for f in (fig1(t), fig2(s), fig3(s), fig4()):
        print("wrote", os.path.relpath(f, common.ROOT))


if __name__ == "__main__":
    main()
