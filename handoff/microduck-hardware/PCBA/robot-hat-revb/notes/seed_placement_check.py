"""Seed-placement check for electronics/robot-hat-revb/DESIGN.md section 3.

Run: python3 notes/seed_placement_check.py [--table]   (stdlib only, no KiCad)
It checks the SEED table only: courtyard overlap, board outline, hole keep-out (r 2.95),
J1 courtyard, and decoupling distance pad centre to pin centre. It is NOT the layout
verdict; KiCad DRC and the ce-pcb meter on the built board are.
Break test run 2026-09-17: a cap moved onto U3, a test point past the edge and a cap onto
a hole gave 3 violations, one per break.
 Board frame: mm, origin lower-left, y up, top view.
Courtyards are KiCad F.CrtYd extents read 2026-09-17 (y-down in the file, flipped here), or custom (marked)."""
import math, itertools, sys

W, H = 65.0, 30.0
HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 26.5), (61.5, 26.5)]
HOLE_R = 2.95   # MountingHole_2.7mm_M2.5 F.CrtYd circle
J1_RECT = (6.6, 58.4, 23.46, 29.54)   # PinSocket_2x20 courtyard, THT: blocks both faces

# name: (xmin,xmax,ymin,ymax) in KiCad local (y down), pads {name:(x,y)} KiCad local
FP = {
 "module":  ((-9.2, 9.2, -10.45, 10.45), {}),  # custom, rev A fp_buck courtyard 18.4 x 20.9
 "wire2":   ((-1.9, 6.7, -1.8, 1.8), {"1": (0, 0), "2": (4.8, 0)}),
 "f1812":   ((-2.95, 2.95, -1.95, 1.95), {"1": (-2.1375, 0), "2": (2.1375, 0)}),
 "c1206":   ((-2.3, 2.3, -1.15, 1.15), {"1": (-1.475, 0), "2": (1.475, 0)}),
 "c7343":   ((-4.41, 4.41, -2.4, 2.4), {"1": (-3.12, 0), "2": (3.12, 0)}),
 "c0402":   ((-0.93, 0.93, -0.47, 0.47), {"1": (-0.51, 0), "2": (0.51, 0)}),
 "r0603":   ((-1.48, 1.48, -0.73, 0.73), {"1": (-0.825, 0), "2": (0.825, 0)}),
 "sot235":  ((-2.05, 2.05, -1.7, 1.7), {"1": (-1.1375, -0.95), "2": (-1.1375, 0), "3": (-1.1375, 0.95),
                                        "4": (1.1375, 0.95), "5": (1.1375, -0.95)}),
 "sot23":   ((-1.93, 1.93, -1.7, 1.7), {"1": (-0.9375, -0.95), "2": (-0.9375, 0.95), "3": (0.9375, 0)}),
 "amp3":    ((-3.85, 4.45, -3.15, 3.15), {"1": (-2, 0), "2": (0, 0), "3": (2, 0)}),  # custom from TE 292133 rev P
 "jp3":     ((-2.3, 2.3, -1.25, 1.25), {}),
 "sh4v":    ((-3.9, 3.9, -2.6, 2.6), {"1": (-1.5, 1.325), "4": (1.5, 1.325)}),
 "ph5":     ((-2.45, 10.45, -2.2, 3.3), {"1": (0, 0), "5": (8, 0)}),   # read: JST_PH_B5B-PH-K_1x05_P2.00mm_Vertical
 "bmi":     ((-2.6, 2.6, -1.85, 1.85), {"3": (-0.5, -1.2625), "11": (0.5, 1.2625)}),
 "qfn32":   ((-3.13, 3.13, -3.13, 3.13), {}),
 "osc":     ((-1.5, 1.5, -1.45, 1.45), {"1": (-0.825, 0.775), "2": (0.825, 0.775), "3": (0.825, -0.775),
                                        "4": (-0.825, -0.775)}),
 "tp":      ((-1.0, 1.0, -1.0, 1.0), {"1": (0, 0)}),
}
# QFN pads, KiCad Texas_RHB0032E: left 1-8 top->bottom (screen), bottom 9-16, right 17-24, top 25-32
q = {}
for i in range(8):
    q[str(1 + i)] = (-2.4375, -1.75 + 0.5 * i)
    q[str(9 + i)] = (-1.75 + 0.5 * i, 2.4375)
    q[str(17 + i)] = (2.4375, 1.75 - 0.5 * i)
    q[str(25 + i)] = (1.75 - 0.5 * i, -2.4375)
FP["qfn32"] = (FP["qfn32"][0], q)

def xf(fp, at, rot, local):
    x, y = local[0], -local[1]            # KiCad y-down -> board y-up
    a = math.radians(rot)
    return (at[0] + x * math.cos(a) - y * math.sin(a), at[1] + x * math.sin(a) + y * math.cos(a))

def rect(fp, at, rot):
    x0, x1, y0, y1 = FP[fp][0]
    pts = [xf(fp, at, rot, (x, y)) for x in (x0, x1) for y in (y0, y1)]
    return (min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts))

def pad(parts, ref, name):
    fp, at, rot = parts[ref][:3]
    return xf(fp, at, rot, FP[fp][1][name])

PARTS = {
 "U1": ("module", (15.8, 11.0), 180, "power: 5 V buck module"),
 "J2": ("wire2", (27.2, 2.3), 0, "power: hat feed"),
 "F1": ("f1812", (27.0, 7.1), 90, "power: hat feed"),
 "C2": ("c1206", (26.3, 12.6), 90, "power: hat feed"),
 "C1": ("c7343", (33.5, 6.9), 0, "power: hat feed"),
 "C4": ("c0402", (25.6, 18.6), 90, "bus"),
 "U2": ("sot235", (28.3, 19.6), 180, "bus"),
 "JP1": ("jp3", (28.2, 16.2), 0, "bus"),
 "U3": ("sot235", (33.0, 19.6), 0, "bus"),
 "C5": ("c0402", (35.6, 20.3), 90, "bus"),
 "R1": ("c0402", (35.6, 17.8), 90, "bus"),
 "R2": ("c0402", (31.6, 15.2), 0, "bus"),
 "R3": ("c0402", (33.9, 15.2), 0, "bus"),
 "Q1": ("sot23", (32.0, 11.6), 0, "bus: auto-TXEN, DNP"),
 "R4": ("c0402", (34.8, 11.6), 90, "bus: auto-TXEN, DNP"),
 "R5": ("c0402", (29.5, 11.6), 90, "bus: auto-TXEN, DNP"),
 "J3": ("amp3", (40.3, 19.7), 0, "bus"),
 "J4": ("amp3", (40.3, 12.5), 0, "bus"),
 "R12": ("c0402", (45.7, 20.3), 90, "i2c"),
 "R13": ("c0402", (46.9, 20.3), 90, "i2c"),
 "J5": ("sh4v", (3.3, 12.0), 90, "tof"),
 "U4": ("bmi", (41.7, 6.5), 0, "imu"),
 "C6": ("c0402", (40.9, 8.85), 0, "imu"),
 "C7": ("c0402", (42.4, 4.15), 0, "imu"),
 "J6": ("ph5", (47.9, 3.4), 0, "audio"),
 "U5": ("qfn32", (53.2, 17.0), -90, "codec"),
 "C10": ("c0402", (49.4, 19.8), 90, "codec"),
 "C11": ("c0402", (51.3, 12.8), 0, "codec"),
 "C12": ("c0402", (55.0, 12.8), 0, "codec"),
 "C8": ("c0402", (57.1, 15.4), 90, "codec"),
 "C13": ("c0402", (57.1, 18.6), 90, "codec"),
 "C14": ("c1206", (58.7, 10.6), 0, "codec"),
 "R8": ("r0603", (52.5, 9.7), 90, "audio"),
 "R9": ("r0603", (54.1, 9.7), 90, "audio"),
 "FB1": ("c0402", (57.3, 12.9), 0, "codec analog filter"),
 "C20": ("c0402", (55.4, 11.75), 0, "codec analog filter"),
 "R10": ("c0402", (48.8, 7.0), 0, "audio"),
 "C18": ("c0402", (51.0, 7.0), 0, "audio"),
 "U6": ("sot235", (59.8, 15.6), 90, "1V8"),
 "C15": ("c0402", (59.3, 13.05), 0, "1V8"),
 "C16": ("c0402", (59.3, 18.15), 0, "1V8"),
 "TP1": ("tp", (63.3, 10.0), 0, "test: HAT_1V8"),
 "Y1": ("osc", (58.4, 21.3), 180, "clock"),
 "C17": ("c0402", (60.4, 21.3), 90, "clock"),
 "R14": ("c0402", (60.3, 19.3), 0, "codec reset"),
 "C19": ("c0402", (62.6, 19.3), 90, "codec reset"),
}

def dist_circle_rect(c, r, R):
    x = min(max(c[0], R[0]), R[1]); y = min(max(c[1], R[2]), R[3])
    return math.hypot(c[0] - x, c[1] - y) - r

def main():
    rects = {k: rect(v[0], v[1], v[2]) for k, v in PARTS.items()}
    bad = 0
    for k, R in rects.items():
        if R[0] < 0 or R[1] > W or R[2] < 0 or R[3] > H:
            print(f"OUTSIDE {k} {tuple(round(v,2) for v in R)}"); bad += 1
        for h in HOLES:
            d = dist_circle_rect(h, HOLE_R, R)
            if d < 0: print(f"HOLE {k} {h} overlap {-d:.2f}"); bad += 1
        o = (min(R[1], J1_RECT[1]) - max(R[0], J1_RECT[0]), min(R[3], J1_RECT[3]) - max(R[2], J1_RECT[2]))
        if o[0] > 0 and o[1] > 0: print(f"J1 {k} overlap {o[0]:.2f}x{o[1]:.2f}"); bad += 1
    for a, b in itertools.combinations(sorted(rects), 2):
        A, B = rects[a], rects[b]
        ox = min(A[1], B[1]) - max(A[0], B[0]); oy = min(A[3], B[3]) - max(A[2], B[2])
        if ox > 0 and oy > 0: print(f"OVERLAP {a} {b} {ox:.2f} x {oy:.2f}"); bad += 1
    print("violations", bad)
    if "--table" in sys.argv:
        for k, (fp, at, rot, blk) in PARTS.items():
            R = rects[k]
            print(f"| {k} | {fp} | {at[0]:.2f} | {at[1]:.2f} | {rot} | {blk} | {R[0]:.2f}..{R[1]:.2f} x {R[2]:.2f}..{R[3]:.2f} |")
    return bad, rects

def decoupling():
    import math
    P = PARTS
    pd = lambda r, n: pad(P, r, n)
    pairs = [("C4","U2","5"),("C5","U3","5"),("C10","U5","7"),("C11","U5","18"),("C12","U5","24"),
             ("C8","U5","25"),("C13","U5","32"),("C15","U6","1"),("C16","U6","5"),("C17","Y1","4"),
             ("C6","U4","3"),("C7","U4","11")]
    worst = 0
    for cap, ref, pin in pairs:
        d = min(math.dist(pd(cap, n), pd(ref, pin)) for n in ("1", "2"))
        worst = max(worst, d)
        print(f"{cap} -> {ref}.{pin}: {d:.2f} mm {'PASS' if d <= 3.0 else 'FAIL'} (limit 3.0)")
    return worst

if __name__ == "__main__":
    bad, _ = main()
    worst = decoupling()
    sys.exit(1 if bad or worst > 3.0 else 0)
