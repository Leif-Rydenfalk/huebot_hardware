"""Room above and below the robot hat inside the head, measured from Pollen's published meshes.

Run: python3 notes/head_clearance_check.py          (numpy, no KiCad, about 20 s, one process)
Used by notes/04-skeptic.md, 2026-09-17.

Every mesh is placed with its spec/mesh-placements.json row (all in body jaw_soft), then moved into the
hat mesh's local frame. Rev B board frame = hat mesh local + (3.5, 26.5). Top face = z 0.84, the face away
from the Radxa (the Radxa stand-in sits at negative z). Points are STL vertices plus each triangle
subdivided to about 1 mm, so a clearance can be up to about 1 mm optimistic between samples.

Output 1: per mesh, the nearest point over the 65 x 30 outline on each side.
Output 2: a 2 mm grid of the smallest clearance above the top face (the room a part and its mated
plug and cable bend have).
Scope: Pollen's meshes in the MJCF zero pose. The printed rebuild of motor_support matches its mesh to
p95 0.36 mm (ce-parts/microduck-motor-support v0.1.0 README). The Radxa is Pollen's Pi Zero 2 W stand-in
slab, which has no components.
"""
import json, struct
import numpy as np

ROOT = "/Users/leifrydenfalk/dev/ce-workshop/ce-designs/microduck"
PL = json.load(open(f"{ROOT}/spec/mesh-placements.json"))


def stl(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[80:84])[0]
    assert 84 + n * 50 == len(b), "binary STL expected: " + path
    a = np.frombuffer(b[84:], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), count=n)
    return a["v"].reshape(-1, 3, 3).astype(float)


def rot(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def dense(tris, step=1.0):
    pts = [tris.reshape(-1, 3)]
    edge = np.max(np.linalg.norm(tris[:, [1, 2, 0]] - tris, axis=2), axis=1)
    for t, L in zip(tris, edge):
        k = int(np.ceil(L / step))
        if k <= 1:
            continue
        u = np.linspace(0, 1, k + 1)
        U, V = np.meshgrid(u, u)
        m = (U + V) <= 1
        pts.append(t[0] + np.outer(U[m], t[1] - t[0]) + np.outer(V[m], t[2] - t[0]))
    return np.vstack(pts)


def placed(name):
    p = PL[name][0]
    tris = stl(f"{ROOT}/reference/pollen-microduck-rl/assets/{name}.stl")
    if np.ptp(tris) < 1.0:
        tris = tris * 1000.0
    return tris, rot(p["quat_wxyz"]), np.array(p["pos_mm"])


_, HR, HP = placed("elec_rpi_robot_hat_pcb")


def board_frame(name):
    tris, r, p = placed(name)
    pts = (dense(tris) @ r.T + p - HP) @ HR
    pts[:, 0] += 3.5
    pts[:, 1] += 26.5
    return pts


def over(pts):
    return pts[(pts[:, 0] > 0) & (pts[:, 0] < 65) & (pts[:, 1] > 0) & (pts[:, 1] < 30)]


if __name__ == "__main__":
    names = ["pcb__raspberry_pi_zero_2_w", "motor_support", "top_head_shell", "bottom_head_shell", "face_part",
             "speaker", "m12_lens_holder", "lens", "jaw", "noenoeil", "soft_mouth_top"]
    cache = {n: board_frame(n) for n in names}
    for n in names:
        q = over(cache[n])
        if len(q) == 0:
            print(f"{n}: nothing over the outline")
            continue
        s = f"{n}:"
        a = q[q[:, 2] > 0.84]
        b = q[q[:, 2] < 0.0]
        if len(a):
            i = np.argmin(a[:, 2])
            s += f" nearest above top face {a[i, 2] - 0.84:.2f} mm at ({a[i, 0]:.1f}, {a[i, 1]:.1f})"
        if len(b):
            i = np.argmax(b[:, 2])
            s += f" | nearest below bottom face {-b[i, 2]:.2f} mm at ({b[i, 0]:.1f}, {b[i, 1]:.1f})"
        print(s)
    top = np.vstack([over(cache[n]) for n in ("motor_support", "top_head_shell", "speaker", "face_part")])
    top = top[top[:, 2] > 0.84]
    G = np.full((15, 33), np.inf)
    for x, y, z in top:
        i, j = int(y // 2), int(x // 2)
        G[i, j] = min(G[i, j], z - 0.84)
    print("\nroom above the top face, mm, 2 mm cells; row label = cell y min, column label = cell x min")
    print("     " + "".join(f"{2 * j:>3d}" for j in range(33)))
    for i in range(14, -1, -1):
        print(f"y{2 * i:02d}  " + "".join(f"{v:3.0f}" if v < 99 else "  ." for v in G[i]))
