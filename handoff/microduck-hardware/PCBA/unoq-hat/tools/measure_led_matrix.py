"""Measure the UNO Q's 8 x 13 LED matrix off Arduino's own top-view drawing.

Source: ref/ABX00162-ABX00173-datasheet.pdf page 35 (12 Mechanical Information, top view), rendered at 1200 dpi.
Frame: UNO board frame, origin at the outline's bottom-left, x along the 68.58 edge, y up (the frame
hat_parts.py uses for H1..H4). Scale comes from the drawn outline (68.58 x 53.34). Check: Arduino's dimensioned
hole H2 (15.24, 50.80) is read back from its crosshair and printed next to the expected value.
This is a datasheet drawing, not a fab file: trust it to about +-0.2 mm, not to the pixel.
Run: python3 tools/measure_led_matrix.py  ->  out/led-matrix/led-matrix.json + out/led-matrix/top-view.png
"""
import json, os, subprocess, tempfile
import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PDF = os.path.join(ROOT, "ref", "ABX00162-ABX00173-datasheet.pdf"); OUT = os.path.join(ROOT, "out", "led-matrix")
CROP = dict(x=2700, y=5700, W=2200, H=1800)   # the top view on page 35 at 1200 dpi

def render():
    d = tempfile.mkdtemp(); base = os.path.join(d, "top")
    subprocess.run(["pdftoppm", "-r", "1200", "-f", "35", "-l", "35", "-gray", "-x", str(CROP["x"]), "-y", str(CROP["y"]),
                    "-W", str(CROP["W"]), "-H", str(CROP["H"]), PDF, base], check=True)
    return Image.open(base + "-35.pgm")

def mid(mask, lo, hi):
    idx = [i for i in range(lo, hi) if mask[i]]
    if not idx: raise SystemExit(f"CANNOT DETERMINE: no outline line in {lo}..{hi}; the drawing moved")
    return (min(idx) + max(idx)) / 2

def clusters(v, gap=1.0):
    v = np.sort(v); return [g.mean() for g in np.split(v, np.where(np.diff(v) > gap)[0] + 1)]

def main():
    im = render(); a = np.array(im) < 128
    xl = mid(a[300:1600].sum(0) > 1100, 140, 170); xr = mid(a[300:1600].sum(0) > 1100, 2005, 2030)
    yt = mid(a[:, 300:1900].sum(1) > 1500, 190, 210); yb = mid(a[:, 300:1900].sum(1) > 1500, 1640, 1665)
    sx, sy = (xr - xl) / 68.58, (yb - yt) / 53.34
    sub = a[1080:1530, 990:1760]; lab, _ = nd.label(sub); leds = []
    for i, o in enumerate(nd.find_objects(lab)):
        h, w = o[0].stop - o[0].start, o[1].stop - o[1].start
        if 25 < h < 60 and 25 < w < 60:
            cy, cx = nd.center_of_mass(lab[o] == i + 1)
            leds.append(((o[1].start + cx + 990 - xl) / sx, (yb - (o[0].start + cy + 1080)) / sy))
    leds = np.array(leds); cols = clusters(leds[:, 0]); rows = clusters(leds[:, 1])
    ok = len(leds) == 104 and len(cols) == 13 and len(rows) == 8
    # H2 crosshair: the vertical and horizontal centre lines through the hole, searched near the expected spot
    ex, ey = xl + 15.24 * sx, yb - 50.80 * sy
    r = 30   # +-1.1 mm: the board top edge is 2.54 mm away, outside the window
    win = a[int(ey) - r:int(ey) + r, int(ex) - r:int(ex) + r]
    hx = int(ex) - r + int(np.argmax(win.sum(0))); hy = int(ey) - r + int(np.argmax(win.sum(1)))
    h2 = [round((hx - xl) / sx, 2), round((yb - hy) / sy, 2)]
    res = {
        "verdict": "PASS" if ok and abs(h2[0] - 15.24) < 0.2 and abs(h2[1] - 50.80) < 0.2 else "CANNOT DETERMINE",
        "source": "ABX00162-ABX00173-datasheet.pdf p35 top view, 1200 dpi", "frame": "UNO board, origin bottom-left, y up, mm",
        "scale_px_per_mm": [round(sx, 3), round(sy, 3)], "check_H2_expected": [15.24, 50.80], "check_H2_read": h2,
        "leds_found": len(leds), "cols": len(cols), "rows": len(rows),
        "col_centres_mm": [round(c, 2) for c in cols], "row_centres_mm": [round(r, 2) for r in rows],
        "pitch_mm": [round(float(np.diff(cols).mean()), 3), round(float(np.diff(rows).mean()), 3)],
        "grid_centre_mm": [round((cols[0] + cols[-1]) / 2, 2), round((rows[0] + rows[-1]) / 2, 2)],
        "led_outline_extent_mm": [round(cols[0] - 1.03, 2), round(rows[0] - 1.03, 2), round(cols[-1] + 1.03, 2), round(rows[-1] + 1.03, 2)],
        "board_centre_mm": [34.29, 26.67], "trust": "datasheet drawing, about +-0.2 mm",
    }
    os.makedirs(OUT, exist_ok=True)
    json.dump(res, open(os.path.join(OUT, "led-matrix.json"), "w"), indent=1)
    im.resize((im.width // 2, im.height // 2)).save(os.path.join(OUT, "top-view.png"))
    print(json.dumps(res, indent=1)); return 0 if res["verdict"] == "PASS" else 2

if __name__ == "__main__":
    raise SystemExit(main())
