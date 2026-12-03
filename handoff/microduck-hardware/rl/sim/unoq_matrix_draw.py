#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""Draw the UNO Q LED matrix from the board's own readback (out/unoq-leg/matrix_bus_last.json): every pixel at its
brightness, its label and its raw value. A drawing, not a photo. foreman/microduck-assembly.33, 2026-10-04.

    unoq_matrix_draw.py matrix_bus_last.json out.png
"""
import json
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SYS_SHORT = [["reads/s", "rpc ms", "rpc max", "fails", "restarts", "found", "dups", "greyed", "weak"],
             ["min V", "V spread", "total A", "hottest", "max load", "torque on", "held", "events/60s", "clean %"],
             ["CPU %", "load/4", "mem %", "swap %", "SoC C", "disk %", "python", "net kB/s", "age s"]]
ROWS = ["temp C", "load %", "current A", "temp C", "load %", "current A", "position", "current hist"]


def main(src, dst):
    d = json.load(open(src))
    px, V, ids = d["pixels"], d["rows"], d["ids"]
    fig, ax = plt.subplots(figsize=(16, 11), facecolor="#111")
    ax.set_facecolor("#111")
    ax.set_xlim(-2.2, 13); ax.set_ylim(8.6, -1.6); ax.set_aspect("equal"); ax.axis("off")
    when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(d["time_s"]))
    alarm = " A pixel blinks only past its limit (blinking now: %s)." % ("yes" if d["alarm"] else "none")
    fig.suptitle("Huey's servo bus on the UNO Q LED matrix: drawn from the board's own frame %s CST (not a photo).\n"
                 "Brightness = value on its scale.%s" % (when, alarm), color="#ddd", fontsize=12)
    for r in range(8):
        ax.text(-0.6, r, ROWS[r], color="#ddd", ha="right", va="center", fontsize=10)
        for c in range(13):
            p = px[r * 13 + c]
            col = (0.14, 0.16, 0.2) if p == 0 else (0.25 + 0.05 * p, 0.45 + 0.07 * p, 1.0)
            ax.add_patch(plt.Circle((c, r), 0.26, color=col))
            v = V[r][c]
            ax.text(c, r + 0.36, "-" if v is None else ("%.3g" % v), color="#999", ha="center", va="center", fontsize=8)
            if r in (3, 4, 5) and c >= 4:
                ax.text(c, r - 0.37, SYS_SHORT[r - 3][c - 4], color="#bbb", ha="center", va="center", fontsize=7)
            elif r in (3,) and c < 4:
                n, i = ids[13 + c]
                ax.text(c, r - 0.37, "ID %s" % (i or "-"), color="#bbb", ha="center", va="center", fontsize=7)
    for c in range(13):
        n, i = ids[c]
        ax.text(c, -0.75, "%s\nID %s" % (n, i if i is not None else "absent"), color="#ccc", ha="center", va="center", fontsize=8)
    ax.text(6, 8.25, "row 7: newest right, 0.5 s per column.  Map: python3 sim/unoq_matrix_bus.py --legend",
            color="#999", ha="center", fontsize=9)
    fig.savefig(dst, dpi=90, facecolor="#111")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
