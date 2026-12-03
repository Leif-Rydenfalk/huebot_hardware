#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""unoq_leg_figures.py -- figures for docs/UNOQ-LEFT-LEG-REAL-2026-10-03.md, from the real runs in out/unoq-leg/.

    /Applications/FreeCAD.app/Contents/Resources/bin/python sim/unoq_leg_figures.py   -> docs/unoq-left-leg/*.png

fig1-tracking.png   goal vs measured angle, hip / knee / ankle, 6 s of run leg_full_30s (100 %, no speed cap)
fig2-loop.png       per-tick robot loop (obs + inference + bus) and its parts, run leg_full_30s, against 20 ms
fig3-temp-volt.png  servo temperature and lowest servo voltage over the touch runs (60 s and 100 s)
Every PNG is read back and refused if blank. Written by foreman/microduck-assembly.8.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IN = os.path.join(ROOT, "out", "unoq-leg")
FIG = os.path.join(ROOT, "docs", "unoq-left-leg")
BLUE, ORANGE, AQUA, YELLOW, CRIT = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#d03b3b"
INK, MUTED, GRID = "#1f1f1e", "#6b6a63", "#e4e3dc"
JOINTS = [(2, "hip pitch (id 22)"), (3, "knee (id 23)"), (4, "ankle (id 24)")]


def ticks(name):
    p = os.path.join(IN, name + "_ticks.jsonl")
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def style(ax):
    ax.grid(True, color=GRID, lw=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=8)


def save(fig, name):
    p = os.path.join(FIG, name)
    fig.savefig(p, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    img = plt.imread(p)
    assert img.size and float(np.std(img)) > 0.02, "blank figure " + p
    print("wrote", os.path.relpath(p, ROOT))


def fig_tracking():
    R = ticks("leg_full_30s")
    t = np.array([r["t"] for r in R])
    sel = (t >= 10) & (t < 16)
    fig, axs = plt.subplots(3, 1, figsize=(8, 6.4), sharex=True)
    for ax, (i, label) in zip(axs, JOINTS):
        goal = np.degrees([r["hw_target"][i] for r in R])
        meas = np.degrees([np.nan if r["q_meas"][i] is None else r["q_meas"][i] for r in R])
        ax.plot(t[sel], goal[sel], color=BLUE, lw=1.4, label="goal sent by the policy")
        ax.plot(t[sel], meas[sel], color=ORANGE, lw=1.4, label="measured by the servo")
        ax.set_ylabel(label + "\n[deg]", color=INK, fontsize=9)
        style(ax)
    axs[0].legend(fontsize=8, frameon=False, loc="upper right")
    axs[-1].set_xlabel("policy time [s]  (run leg_full_30s, 100 %, no speed cap)", color=INK, fontsize=9)
    fig.suptitle("The real left leg following the walking network on the UNO Q", color=INK, fontsize=11)
    save(fig, "fig1-tracking.png")


def fig_loop():
    R = ticks("leg_full_30s")
    keys = [("obs_ms", "observation (MuJoCo)", AQUA), ("infer_ms", "network inference", BLUE), ("bus_ms", "servo bus (one bus_batch)", ORANGE)]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    bottom = np.zeros(len(R))
    x = np.arange(len(R))
    for k, label, c in keys:
        v = np.array([r[k] for r in R])
        ax.fill_between(x, bottom, bottom + v, color=c, alpha=0.85, lw=0, label="%s, p50 %.1f ms" % (label, np.median(v)))
        bottom = bottom + v
    ax.axhline(20, color=CRIT, lw=1.2, ls="--")
    ax.text(len(R) * 0.995, 20.4, "20 ms = 50 Hz", color=CRIT, fontsize=8, ha="right")
    ax.set_ylim(0, 32)
    ax.set_xlabel("tick (run leg_full_30s, 1500 ticks)", color=INK, fontsize=9)
    ax.set_ylabel("ms per tick", color=INK, fontsize=9)
    ax.legend(fontsize=8, frameon=False, loc="upper left", ncol=1)
    style(ax)
    fig.suptitle("Where each 20 ms tick goes on the UNO Q (MEASURED on the board)", color=INK, fontsize=11)
    save(fig, "fig2-loop.png")


def fig_temp_volt():
    fig, axs = plt.subplots(2, 1, figsize=(8, 4.8), sharex=True)
    off = 0.0
    for name, c in (("leg_touch_60s", BLUE), ("leg_touch_100s", ORANGE)):
        R = ticks(name)
        if not R:
            continue
        t = np.array([r["t"] for r in R]) + off
        T = np.array([np.nan if r["temp_max"] is None else r["temp_max"] for r in R], float)
        V = np.array([np.nan if r["volt_min"] is None else r["volt_min"] for r in R], float)
        axs[0].plot(t, T, color=c, lw=1.4, label=name)
        axs[1].plot(t, V, color=c, lw=0.9, label=name)
        off = t[-1] + 5
    axs[0].axhline(55, color=CRIT, lw=1, ls="--")
    axs[0].text(1, 53.2, "55 C stop", color=CRIT, fontsize=8)
    axs[0].set_ylabel("hottest servo [C]", color=INK, fontsize=9)
    axs[1].set_ylabel("lowest servo\nvoltage [V]", color=INK, fontsize=9)
    axs[1].set_xlabel("time across both touch runs [s]", color=INK, fontsize=9)
    axs[0].legend(fontsize=8, frameon=False)
    for ax in axs:
        style(ax)
    fig.suptitle("Temperature and supply voltage while Leif touched the running leg", color=INK, fontsize=11)
    save(fig, "fig3-temp-volt.png")


if __name__ == "__main__":
    os.makedirs(FIG, exist_ok=True)
    fig_tracking()
    fig_loop()
    fig_temp_volt()
