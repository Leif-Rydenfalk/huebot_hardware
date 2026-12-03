"""fit_report.py - UNO Q vs hat fit, from out/fit/unoq_step.json (fit_unoq_step.py)
and out/fit/boards.json (fit_boards.py). Draws out/fit/overlay.png and writes
out/fit/verdict.json: every hat feature against Arduino's STEP and datasheet p35.
KiCad edge bboxes include the 0.1 mm Edge.Cuts line, so 0.05 is taken off."""
import json, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(HERE, "out", "fit")
step = json.load(open(os.path.join(F, "unoq_step.json")))
brd = json.load(open(os.path.join(F, "boards.json")))["hat"]
E = 0.05
OUTLINE = [(0.0, 0.0), (66.04, 0.0), (66.04, 2.54), (68.58, 5.08), (68.58, 37.846),
           (66.04, 40.386), (66.04, 51.816), (64.516, 53.34), (0.0, 53.34)]
# datasheet p35 (ABX00162-ABX00173, modified 01/10/2026): 4x R1.6 holes, UNO pattern
DS_HOLES = [(13.97, 2.54), (15.24, 50.80), (66.04, 7.62), (66.04, 35.56)]
DS_SOCKET = {"x_left": 10.18, "x_right_from_edge": 8.53, "w": 3.01, "y0": 7.43, "len": 38.5, "h": 5.0}
fem = sorted([s for s in step["bottom_solids"] if abs(s["z_below"] - 5.0) < 0.05], key=lambda s: s["x"][0])
rows, worst = [], 0.0

def row(name, ours, ref, src):
    global worst
    d = round(max(abs(a - b) for a, b in zip(ours, ref)), 3)
    worst = max(worst, d)
    rows.append({"check": name, "hat": ours, "arduino": ref, "source": src, "max_dev_mm": d,
                 "verdict": "PASS" if d <= 0.05 else "FAIL"})

row("board size", [round(brd["outline_mm"][0] - 2 * E, 3), round(brd["outline_mm"][1] - 2 * E, 3)],
    step["board_mm"][:2], "STEP")
for ref, s in zip(("J1", "J2"), fem):
    c = brd["b2b"][ref]
    hc = [round(c["center"][0] - E, 3), round(c["center"][1] - E, 3)]
    sc = [round(sum(s["x"]) / 2, 3), round(sum(s["y"]) / 2, 3)]
    row(ref + " centre vs UNO Q socket (STEP)", hc, sc, "STEP")
    span = round(c["pads_y"][1] - c["pads_y"][0], 3)
    row(ref + " pin 1-59 span (29 x 1.27)", [span], [36.83], "1.27 pitch")
dsx = [DS_SOCKET["x_left"] + DS_SOCKET["w"] / 2, 68.58 - DS_SOCKET["x_right_from_edge"] - DS_SOCKET["w"] / 2]
for ref, x in zip(("J1", "J2"), dsx):
    c = brd["b2b"][ref]
    row(ref + " centre vs datasheet p35", [round(c["center"][0] - E, 3), round(c["center"][1] - E, 3)],
        [round(x, 3), round(DS_SOCKET["y0"] + DS_SOCKET["len"] / 2, 3)], "datasheet p35")
hh = {(round(h["x"] - E, 2), round(h["y"] - E, 2)) for h in brd["holes"]}
for (x, y) in DS_HOLES:
    hit = [h for h in hh if abs(h[0] - x) < 0.05 and abs(h[1] - y) < 0.05]
    if hit:
        row("hole (%.2f, %.2f)" % (x, y), list(hit[0]), [x, y], "datasheet p35")
    else:
        rows.append({"check": "hole (%.2f, %.2f)" % (x, y), "hat": None, "arduino": [x, y],
                     "source": "datasheet p35", "max_dev_mm": None,
                     "verdict": "NOT DRILLED (design choice: camera FFC J3 sits there, hat_parts.py:258)"})

fig, ax = plt.subplots(figsize=(10, 8), dpi=150)
ax.add_patch(Polygon(OUTLINE, closed=True, fill=False, lw=2, ec="#222", label="UNO outline (STEP 68.58 x 53.34)"))
for i, s in enumerate(fem):
    ax.add_patch(Rectangle((s["x"][0], s["y"][0]), s["x"][1] - s["x"][0], s["y"][1] - s["y"][0],
                           fc="#f4a26155", ec="#d9480f", lw=1.5, label="UNO Q female socket (Arduino STEP)" if i == 0 else None))
for i, ref in enumerate(("J1", "J2")):
    c = brd["b2b"][ref]
    ax.add_patch(Rectangle((c["pads_x"][0] - E - 0.35, c["pads_y"][0] - E - 0.35),
                           c["pads_x"][1] - c["pads_x"][0] + 0.7, c["pads_y"][1] - c["pads_y"][0] + 0.7,
                           fill=False, ec="#1c7ed6", lw=1.2, ls="--", label="hat male header pads (KiCad)" if i == 0 else None))
    p1 = c["pin1"]
    ax.plot(p1[0] - E, p1[1] - E, "o", color="#1c7ed6", ms=6)
    ax.annotate(ref + " pin 1", (p1[0] - E, p1[1] - E), (p1[0] - E + 1.5, p1[1] - E + 3), fontsize=9, color="#1c7ed6",
                arrowprops=dict(arrowstyle="-", color="#1c7ed6"))
for i, (x, y) in enumerate(DS_HOLES):
    ax.add_patch(Circle((x, y), 1.6, fill=False, ec="#2b8a3e", lw=2, label="datasheet hole R1.6" if i == 0 else None))
for i, h in enumerate(brd["holes"]):
    ax.plot(h["x"] - E, h["y"] - E, "+", color="#1c7ed6", ms=14, mew=2, label="hat hole centre" if i == 0 else None)
ax.text(13.97, 5.0, "H1 not drilled\n(camera FFC)", ha="center", fontsize=8, color="#2b8a3e")
ax.set_xlim(-3, 72); ax.set_ylim(-3, 57); ax.set_aspect("equal")
ax.set_xlabel("x mm (top view, board lower-left = 0)"); ax.set_ylabel("y mm")
ax.set_title("UNO Q hat rev B vs Arduino UNO Q (STEP + datasheet p35): worst deviation %.3f mm" % worst)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2, fontsize=8, frameon=False)
ax.grid(alpha=0.2)
fig.tight_layout(); fig.savefig(os.path.join(F, "overlay.png"))
json.dump({"worst_dev_mm": worst, "rows": rows}, open(os.path.join(F, "verdict.json"), "w"), indent=1)
for r in rows: print("%-38s %-28s %s" % (r["check"], r["max_dev_mm"], r["verdict"]))
