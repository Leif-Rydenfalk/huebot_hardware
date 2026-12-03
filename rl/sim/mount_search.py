#!/usr/bin/env python3
"""Search for the IMU mounting rotation by trying candidates on the robot and watching what he does.

Why this exists. `sim/imu_mount.json` had never been written (measured 2026-10-05), so the policy
read the raw MPU-6050 chip frame as the body frame in every run Huey has ever done. The two
measurements that would settle it -- `imu.py learn` (level) and `imu.py yaw` (nose down) -- both need
the body held in a known attitude, and the design cannot answer it either: no CAD file states the
chip's orientation, and the only record of it anywhere is an INSTRUCTION nobody wrote the answer to
(`docs/IMU-MPU6050-WIRING-OPERATOR-2026-10-04.md:37`). See
`docs/IMU-MOUNT-NEVER-MEASURED-2026-10-05.md`.

So: enumerate candidate rotations, and score them by what the ROBOT does, which needs nobody.

    python3 sim/mount_search.py rank                 # measure down, rank candidates, move nothing
    python3 sim/mount_search.py run --top 4          # try the best few on the robot, 20 s each
    python3 sim/mount_search.py restore              # put the original mount file back

TWO KINDS OF CANDIDATE, and the difference matters:

  square      the 24 proper axis-aligned rotations -- a chip screwed down square on the plate.
  skew        Rz(theta) for the theta that puts the measured down vector on a chosen body axis.
              This is what a chip glued on at an angle looks like, and `imu.py yaw` prints
              "not a right angle: it is glued on skew" for exactly this case.

WHAT THE RANKING ASSUMES, stated out loud because the ranking is worthless without it: that Huey is
lying on a SIDE, so body down is -Y (left side) or +Y (right side). The run score does NOT rest on
that -- "did he reach BALANCE" is independent of how he happens to be lying -- which is why a
candidate that ranks badly is still worth running if the good ones fail.

A TRAP THIS TOOL REFUSES TO FALL INTO. Every candidate is written with `r_measured: false` and a note
naming it a SEARCH CANDIDATE, so no trial can leave behind a file that looks measured. The gyro bias
from the original file is carried into every candidate, because the bias IS measured and has nothing
to do with the rotation. `restore` is also run automatically when `run` finishes or raises.
"""
import argparse
import itertools
import json
import math
import os
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import imu as I                                            # noqa: E402

BACKUP = os.path.join(HERE, "imu_mount.json.before-search")
DEG = math.pi / 180.0


def square_rotations():
    """The 24 proper rotations that map each axis to +/- an axis -- a chip screwed on square."""
    out = []
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            R = np.zeros((3, 3))
            for row, col in enumerate(perm):
                R[row, col] = signs[row]
            if abs(np.linalg.det(R) - 1.0) < 1e-9:         # proper rotations only: no reflections
                out.append(R)
    return out


def rz(theta):
    c, s = math.cos(theta), math.sin(theta)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def name_of(R):
    """A square rotation as 'X<-+x, Y<--z, Z<-+y', which says where each BODY axis comes from."""
    lab = "xyz"
    bits = []
    for row in range(3):
        col = int(np.argmax(np.abs(R[row])))
        bits.append("%s<-%s%s" % ("XYZ"[row], "+" if R[row, col] > 0 else "-", lab[col]))
    return " ".join(bits)


def measure_down(url, n, hz):
    """-> (unit down vector in CHIP frame, |g|, per-axis sd, n). Never fabricates: raises if nothing."""
    import urllib.request
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    got = []
    for _ in range(n):
        try:
            s = json.load(op.open(url, timeout=5))
            if s.get("accel_lsb"):
                got.append(s)
        except Exception:                                  # noqa: BLE001
            pass
        time.sleep(1.0 / hz)
    if len(got) < max(5, n // 4):
        raise SystemExit("CANNOT DETERMINE: only %d of %d IMU samples came back from %s. Nothing was "
                         "ranked and nothing was written." % (len(got), n, url))
    k = got[0]["accel_lsb_per_g"]
    a = np.array([[s["accel_lsb"][i] / k for i in range(3)] for s in got])
    m = a.mean(0)
    mag = float(np.linalg.norm(m))
    return -m / mag, mag, a.std(0), len(got)


def last_report(stdout):
    """-> the run's final report dict, or None.

    `huey_alive_board` prints its progress lines as one-line JSON but its FINAL report with
    `indent=1`, so it spans many lines and no single line parses. Reading this per-line scored four
    finished runs as CANNOT DETERMINE on 2026-10-05 -- the robot had answered and the tool could not
    hear it. A search whose failure looks like the robot's failure is worse than no search.
    """
    lines = stdout.splitlines()
    starts = [i for i, s in enumerate(lines) if s.rstrip() == "{"]
    for i in reversed(starts):
        for j in range(len(lines) - 1, i, -1):
            if lines[j].rstrip() != "}":
                continue
            try:
                d = json.loads("\n".join(lines[i:j + 1]))
            except Exception:                              # noqa: BLE001
                continue
            if isinstance(d, dict) and "state_seconds" in d:
                return d
    for s in reversed(lines):                              # a one-line report is still a report
        try:
            d = json.loads(s)
        except Exception:                                  # noqa: BLE001
            continue
        if isinstance(d, dict) and "state_seconds" in d:
            return d
    return None


def selftest():
    """Break the parser on purpose. `--selftest` is run before any search that matters."""
    pretty = json.dumps({"name": "x", "state_seconds": {"BALANCE": 3.5, "RISING": 1.0},
                         "end_state": "BALANCE"}, indent=1)
    noise = '{"t": 1.0, "what": "tilt unknown"}\nt=  1.0 FALLEN  velstand  tilt  12.0 deg\n'
    cases = [
        ("the pretty-printed final report is found", noise + pretty + "\nLOOP RATE: 48.5 Hz", 3.5),
        ("a one-line report is still found", '{"state_seconds": {"BALANCE": 2.0}}', 2.0),
        ("progress lines are not mistaken for the report", noise, None),
        ("the LAST report wins when a run prints two",
         json.dumps({"state_seconds": {"BALANCE": 0.0}}, indent=1) + "\n" + pretty, 3.5),
        ("no output is not a report", "", None),
    ]
    bad = []
    for name, text, want in cases:
        got = last_report(text)
        val = None if got is None else got["state_seconds"].get("BALANCE")
        ok = (val == want)
        print("%-4s %s" % ("ok" if ok else "FAIL", name))
        if not ok:
            bad.append((name, val, want))
    print("\n%d/%d green" % (len(cases) - len(bad), len(cases)))
    return 1 if bad else 0


def angle_deg(u, v):
    c = float(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v)))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def candidates(down):
    """-> [(kind, name, R)] -- the 24 square mountings plus the skew ones the measurement implies."""
    out = [("square", name_of(R), R) for R in square_rotations()]
    # A pure heading error about Z: the one `learn` cannot see and the one that makes a balancing
    # robot push sideways of where it meant to. Solve it directly from the measured vector.
    psi = math.atan2(down[1], down[0])
    for target, lab in ((-90.0, "left side"), (90.0, "right side")):
        theta = target * DEG - psi
        out.append(("skew", "Rz(%+.1f deg), down -> body %s" % (theta / DEG, lab), rz(theta)))
    return out


def rank(down, mag, sd, n):
    rows = []
    for kind, nm, R in candidates(down):
        b = R @ down
        rows.append({"kind": kind, "name": nm, "R": R,
                     "body_down": [round(float(x), 4) for x in b],
                     "off_left": round(angle_deg(b, np.array([0.0, -1.0, 0.0])), 1),
                     "off_right": round(angle_deg(b, np.array([0.0, 1.0, 0.0])), 1),
                     "on_body_z": round(abs(float(b[2])), 4)})
    for r in rows:
        r["best_side"] = min(r["off_left"], r["off_right"])
    rows.sort(key=lambda r: r["best_side"])
    return rows


def write_candidate(R, nm, path):
    """Write a trial mount. r_measured is FALSE: a trial must never look like a measurement."""
    bias = np.zeros(3)
    if os.path.exists(BACKUP):
        bias = np.array(json.load(open(BACKUP)).get("gyro_bias_rad_s") or [0, 0, 0], float)
    I.save_mount(R, bias, "SEARCH CANDIDATE, NOT A MEASUREMENT: %s, written by sim/mount_search.py. "
                          "The gyro bias is carried over from the measured file; only R is a guess." % nm,
                 path, yaw_measured=False, r_measured=False)


def restore(path):
    if os.path.exists(BACKUP):
        shutil.copyfile(BACKUP, path)
        return "restored %s from %s" % (path, os.path.basename(BACKUP))
    if os.path.exists(path):
        os.remove(path)
        return "removed %s (there was nothing to restore)" % path
    return "nothing to restore"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["rank", "run", "restore", "selftest"])
    ap.add_argument("--url", default="http://127.0.0.1:8938/api/imu")
    ap.add_argument("--mount", default=I.MOUNT)
    ap.add_argument("--samples", type=int, default=60)
    ap.add_argument("--hz", type=float, default=10.0)
    ap.add_argument("--top", type=int, default=4, help="run: how many candidates to try")
    ap.add_argument("--seconds", type=float, default=20.0, help="run: length of each trial")
    ap.add_argument("--kind", default="", help="run: only 'skew' or only 'square'")
    ap.add_argument("--out", default="/tmp/mount-search.json")
    a = ap.parse_args()

    if a.cmd == "selftest":
        return selftest()

    if a.cmd == "restore":
        print(restore(a.mount))
        return 0

    if a.cmd == "run" and selftest() != 0:
        print("REFUSING to run: the report parser is broken, so every trial would score CANNOT "
              "DETERMINE whatever the robot did.")
        return 2

    down, mag, sd, n = measure_down(a.url, a.samples, a.hz)
    print(json.dumps({"what": "down measured in the chip's own frame", "n": n,
                      "down": [round(float(x), 4) for x in down], "g": round(mag, 4),
                      "sd_g": [round(float(x), 4) for x in sd],
                      "chip_z_off_horizontal_deg": round(math.degrees(math.asin(abs(float(down[2])))), 2)},
                     indent=1), flush=True)
    rows = rank(down, mag, sd, n)
    if a.kind:
        rows = [r for r in rows if r["kind"] == a.kind]

    print("\n%-5s %-34s %-24s %7s %7s %8s" % ("kind", "candidate", "body down", "off L", "off R", "|z|"))
    for r in rows[:12]:
        print("%-5s %-34s %-24s %7.1f %7.1f %8.4f"
              % (r["kind"], r["name"][:34], str(r["body_down"]), r["off_left"], r["off_right"],
                 r["on_body_z"]))
    if a.cmd == "rank":
        print("\nRanking ASSUMES he is lying on a side. The run score does not: 'did he reach BALANCE' "
              "is independent of how he is lying.")
        return 0

    if not os.path.exists(BACKUP) and os.path.exists(a.mount):
        shutil.copyfile(a.mount, BACKUP)
        print("\nbacked up %s -> %s" % (a.mount, os.path.basename(BACKUP)), flush=True)

    results = []
    try:
        for r in rows[:a.top]:
            print("\n=== %s | %s ===" % (r["kind"], r["name"]), flush=True)
            write_candidate(r["R"], r["name"], a.mount)
            cmd = ["python3", os.path.join(HERE, "huey_alive_board.py"), "--send", "--i-have-the-bus",
                   "--imu", "daemon", "--seconds", str(a.seconds), "--cap", "500", "--hold-cap", "350",
                   "--disable-net", "getup_b", "--goal-door", "--read-from-door",
                   "--name", "mount-%s" % r["name"].replace(" ", "")[:16]]
            env = dict(os.environ, PYTHONPATH="py")
            p = subprocess.run(cmd, capture_output=True, text=True, cwd=os.path.dirname(HERE), env=env)
            rep = last_report(p.stdout)
            if rep is None:
                row = {"candidate": r["name"], "kind": r["kind"], "verdict": "CANNOT DETERMINE",
                       "why": "the run printed no report (exit %d)" % p.returncode,
                       "tail": p.stdout[-400:] + p.stderr[-400:]}
            else:
                ss = rep.get("state_seconds", {})
                ti = rep.get("tilt") or {}
                # The GRADED score. BALANCE is a step function -- it needs tilt under 20 deg held for
                # up_hold_s -- so a mount that lifts him from 87 deg to 30 scores the same zero as one
                # that never moves him. min_deg separates those, and it is the number to rank on.
                row = {"candidate": r["name"], "kind": r["kind"],
                       "balance_s": ss.get("BALANCE"), "wander_s": ss.get("WANDER"),
                       "rising_s": ss.get("RISING"), "fallen_s": ss.get("FALLEN"),
                       "tilt_min_deg": ti.get("min_deg"), "tilt_p05_deg": ti.get("p05_deg"),
                       "tilt_median_deg": ti.get("median_deg"),
                       "seconds_under": ti.get("seconds_under"),
                       "end_state": rep.get("end_state"), "ended": rep.get("ended"),
                       "off_left": r["off_left"], "off_right": r["off_right"],
                       "verdict": "STOOD" if (ss.get("BALANCE") or 0) > 0 else "did not stand"}
                if ti.get("min_deg") is None:
                    row["verdict"] = "CANNOT DETERMINE"
                    row["why"] = ti.get("why") or "the run reported no tilt, so nothing was scored"
            results.append(row)
            print(json.dumps(row), flush=True)
            if row.get("verdict") == "STOOD":
                print("\nSTOP: this candidate reached BALANCE. Leaving it in place for a camera frame; "
                      "run `mount_search.py restore` when done looking.", flush=True)
                json.dump({"down": [float(x) for x in down], "results": results}, open(a.out, "w"), indent=1)
                return 0
    finally:
        if not results or results[-1].get("verdict") != "STOOD":
            print("\n" + restore(a.mount), flush=True)
    json.dump({"down": [float(x) for x in down], "results": results}, open(a.out, "w"), indent=1)
    stood = [r for r in results if r.get("verdict") == "STOOD"]
    cd = [r for r in results if r.get("verdict") == "CANNOT DETERMINE"]
    graded = sorted([r for r in results if r.get("tilt_min_deg") is not None],
                    key=lambda r: r["tilt_min_deg"])
    if graded:
        print("\nRANKED BY HOW FAR UP HE GOT (lower is better; lying on a side is about 87 deg, "
              "BALANCE needs under 20):", flush=True)
        print("%-38s %9s %9s %9s  %s" % ("candidate", "min deg", "p05 deg", "median", "s under 45"))
        for r in graded:
            print("%-38s %9.1f %9.1f %9.1f  %s"
                  % (r["candidate"][:38], r["tilt_min_deg"], r["tilt_p05_deg"] or -1,
                     r["tilt_median_deg"] or -1, (r.get("seconds_under") or {}).get("45")))
        spread = graded[-1]["tilt_min_deg"] - graded[0]["tilt_min_deg"]
        print("\nspread between best and worst mounting: %.1f deg of minimum tilt. A spread near zero "
              "says the mounting is not what is stopping him." % spread, flush=True)
    print("\n%d tried, %d stood, %d could not be measured" % (len(results), len(stood), len(cd)), flush=True)
    return 0 if stood else (2 if cd else 1)


if __name__ == "__main__":
    sys.exit(main())
