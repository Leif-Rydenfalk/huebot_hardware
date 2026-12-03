#!/usr/bin/env python3
"""Huey's whole servo bus on the UNO Q LED matrix: the stats face of 2026-10-03, mapped to today's servos.

Leif 2026-10-04 17:56: "fix the animation on the led matrix its borken we need the old one that one is fucking
awesome with the statistics. it showed real useful info and it looked so cool". The old face
(sim/unoq_matrix_stats.py, docs/UNOQ-LED-MATRIX-STATS-2026-10-03.md) read the walking leg's live.json; since
05:03 the sweep showed only the 3 hottest servos, and since the bus moved to servo-bus-control nothing fed it.

Same rules as the old face: all 104 pixels are values, brightness 0..7 is the value on its scale, a pixel blinks
(2 Hz) only past its limit, row 7 scrolls because it is history. Columns are servos in body order (fixed, so a pixel
always means the same joint), rows are what is measured. TABLE / `--legend` is the map.

Feed: GET http://127.0.0.1:8938/api/bus (servo-bus-control's document, read-only). This process never talks to the
servo bus and, by default, never calls the MCU either: it writes the frame to out/unoq-leg/matrix_frame.bin
(104 pixel bytes 0..7 row-major, then LED3 r, g, b as uint16 little-endian 0..4095; 110 bytes, written atomically)
and servo-bus-control sends it with mx_draw / set_led3_color on its own tick, so the MCU has one caller.
Measured 2026-10-04 18:06: a second router client calling mx_draw at 4/s stalled every MCU method within 14 s
(daemon note "bus stopped answering at 18:06:40", recovered 18:07:03 after this stopped). `--direct` keeps the old
direct calls for a board with no daemon. Runs ON the board as microduck-matrix.service. foreman/microduck-assembly.33.
"""
import collections
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import unoq_matrix_stats as old       # Board (/proc readers), level(), W, H, ROOT, OUT

W, H, ROOT, OUT = old.W, old.H, old.ROOT, old.OUT
BUS = os.environ.get("BUS_URL", "http://127.0.0.1:8938/api/bus")
FPS = 4.0
FRAME = os.path.join(OUT, "matrix_frame.bin")

# Body order, one column each (bank A, rows 0..2 and 6). A slot lists the IDs that can stand for that joint;
# the temporary IDs of 2026-10-04 (112, 120) count for their joint until they get their final ID.
BANK_A = [("R hip yaw", [10, 121]), ("R hip roll", [11]), ("R hip pitch", [12, 112]), ("R knee", [13]),
          ("R ankle", [14]), ("L hip yaw", [20, 120]), ("L hip roll", [21]), ("L hip pitch", [22]),
          ("L knee", [23]), ("L ankle", [24]), ("neck pitch", [30]), ("head pitch", [31]), ("head yaw", [32])]
# 2026-10-05: 120 was listed under "L hip pitch" and 121 was absent entirely, so the matrix drew servo
# 120's temperature, load and current in the wrong joint's column and never drew 121 at all. The live
# sim/unoq_leg_calib.json is the authority and says left_hip_yaw id 120, right_hip_yaw id 121 -- both
# carrying an id_source line naming how they were identified (121 by bus scan and elimination, with the
# camera confirming 11, 13 and 14). A display that labels a servo with the wrong joint is worse than one
# that omits it: it invites a correct reading to be blamed on the wrong limb.
# Bank B, rows 3..5 cols 0..3: the rest of the head, the bench adapter, then any other ID the scan finds.
BANK_B = [("head roll", [33]), ("mouth", [34]), ("bench adapter", [100]), ("first other ID", [])]

TEMP = ("temperature C", 25, 55, lambda v: v >= 50)
LOAD = ("load |%|", 0, 100, lambda v: v >= 90)
CURR = ("current A", 0, 1.5, lambda v: v >= 1.5)
POS = ("position in its band (saved limits, else full turn); blinks outside the limits or link not ok", 0, 1,
       lambda v: v < 0 or v > 1)
# rows 3..5, cols 4..12: bus, power, board (9 each)
SYS = [
    [("bus reads/s", 0, 50, lambda v: v < 10), ("bus RPC ms", 0, 30, lambda v: v > 25),
     ("bus RPC max ms", 0, 60, None), ("failed RPCs in a row", 0, 5, lambda v: v >= 3),
     ("MCU app restarts by the daemon", 0, 5, lambda v: v >= 1), ("servos found by the scan", 0, 17, None),
     ("duplicate IDs", 0, 2, lambda v: v >= 1), ("servos greyed (no clean read 2 s)", 0, 3, lambda v: v >= 1),
     ("servos with weak replies", 0, 4, None)],
    # "supply V spread" HAD the fault line `lambda v: v > 0.4`, and on 2026-10-05 that number was quoted
    # as corroboration for a wiring voltage drop that does not exist. It cannot support that claim: each
    # row's `volt` is whenever THAT servo was last read, the rows carry only `seen_ago` at 1 s resolution,
    # and the pack swings 4.4-6.7 V tick to tick at 50 Hz. So max-min across rows mixes sample TIMES, not
    # places, and a healthy robot produces a large spread during any fast swing. Measured the same day:
    # correlation between a servo's distance from the hub and its voltage offset was +0.509 -- the wrong
    # sign for a drop. The spread is still worth SHOWING, because a persistently large one is a reason to
    # go measure properly, but it no longer raises a fault on its own. The actionable number is the cell
    # beside it: the lowest servo's supply.
    [("supply V (lowest servo)", 4.0, 7.4, lambda v: v < 5.5),
     ("supply V spread (max-min; MIXES SAMPLE TIMES, not a wiring drop)", 0, 2.5, None),
     ("total current A", 0, 5, lambda v: v >= 6), ("hottest servo C", 25, 55, lambda v: v >= 50),
     ("highest load %", 0, 100, lambda v: v >= 90), ("servos with torque on", 0, 17, None),
     ("servos held by the page", 0, 17, None), ("bus events last 60 s", 0, 10, lambda v: v >= 10),
     ("clean replies %, all servos", 80, 100, lambda v: v < 90)],
    [("CPU % (4 cores)", 0, 100, None), ("load average / 4", 0, 1.5, lambda v: v > 1.5),
     ("memory used %", 0, 100, lambda v: v > 90), ("swap used %", 0, 100, None),
     ("SoC temperature C", 30, 85, lambda v: v >= 80), ("disk / used %", 0, 100, lambda v: v > 95),
     ("python processes", 0, 14, None), ("network kB/s", 0, 200, None),
     ("bus document age s (0 = fresh)", 0, 3, lambda v: v > 2)],
]
HIST = ("history: total servo current A, newest right, 0.5 s per column", 0, 3.0, lambda v: v >= 6)


def fetch():
    with urllib.request.urlopen(BUS, timeout=1.0) as r:
        return json.load(r)


def pick(slots, rows, taken):
    out = []
    for name, ids in slots:
        r = None
        if ids:
            r = next((rows[i] for i in ids if i in rows), None)
        else:
            rest = sorted(i for i in rows if i not in taken and i < 200)
            r = rows[rest[0]] if rest else None
        if r:
            taken.add(r["id"])
        out.append((name, r))
    return out


def band(r):
    ee = r.get("ee") or {}
    lo, hi = ee.get("min_angle", 0), ee.get("max_angle", 4095)
    if hi <= lo or (lo, hi) == (0, 4095):
        lo, hi = 0, 4095
    return lo, hi


def pos01(r):
    if r.get("pos") is None:
        return None
    lo, hi = band(r)
    x = (r["pos"] - lo) / (hi - lo)
    if r.get("stale") or r.get("verdict") not in ("ok", "weak"):
        return -1 if x <= 0.5 else 2         # link not ok: force the blink
    return x


class Face:
    def __init__(self):
        self.board = old.Board()
        self.hist = collections.deque([None] * W, maxlen=W)
        self.t_hist = 0
        self.ids = []

    def values(self, doc, now):
        """-> (8 x 13 raw values, 8 x 13 specs, fresh)."""
        rows = {r["id"]: r for r in (doc or {}).get("rows", [])}
        age = now - doc["t"] if doc else None
        fresh = age is not None and age < 2.0
        taken = set()
        a = pick(BANK_A, rows, taken)
        b = pick(BANK_B, rows, taken)
        self.ids = [(n, r and r["id"]) for n, r in a + b]
        g = lambda r, k: None if (r is None or not fresh) else r.get(k)   # noqa: E731
        amp = lambda r: None if g(r, "current_ma") is None else abs(r["current_ma"]) / 1000.0   # noqa: E731
        absl = lambda r: None if g(r, "load_pct") is None else abs(r["load_pct"])  # noqa: E731
        V, S = [], []
        for spec, fn in ((TEMP, lambda r: g(r, "temp")), (LOAD, absl), (CURR, amp)):
            V.append([fn(r) for _, r in a]); S.append([spec] * W)
        for k, (spec, fn) in enumerate(((TEMP, lambda r: g(r, "temp")), (LOAD, absl), (CURR, amp))):
            V.append([fn(r) for _, r in b] + [None] * 9); S.append([spec] * 4 + SYS[k])
        V.append([pos01(r) if (r and fresh) else None for _, r in a]); S.append([POS] * W)
        live = [r for r in rows.values() if not r.get("stale")] if fresh else []
        h = (doc or {}).get("health") or {}
        volts = [r["volt"] for r in live if r.get("volt")]
        tot_a = sum(abs(r.get("current_ma") or 0) for r in live) / 1000.0
        reads = sum(r.get("reads") or 0 for r in live)
        evts = [e for e in (doc or {}).get("events", []) if now - e.get("t", 0) <= 60]
        sysv = [
            [h.get("hz"), h.get("rpc_ms"), h.get("rpc_max_ms"), h.get("fail_streak"), h.get("recovers"),
             len(((doc or {}).get("scan") or {}).get("found", [])), len((doc or {}).get("dups") or []),
             sum(1 for r in rows.values() if r.get("stale")), sum(1 for r in live if r.get("verdict") == "weak")],
            [min(volts) if volts else None, (max(volts) - min(volts)) if volts else None, tot_a,
             max((r["temp"] for r in live if r.get("temp") is not None), default=None),
             max((abs(r.get("load_pct") or 0) for r in live), default=None),
             sum(1 for r in live if r.get("torque")), sum(1 for r in live if r.get("held")), len(evts),
             100.0 * sum(r.get("clean") or 0 for r in live) / reads if reads else None],
        ]
        cpu = [c for c in self.board.cpu() if c is not None]
        mem, swap = self.board.mem()
        sysv.append([sum(cpu) / len(cpu) if cpu else None, os.getloadavg()[0] / 4, mem, swap, self.board.soc(),
                     self.board.disk(), self.board.pythons(), self.board.net(), age])
        if not fresh:
            sysv[0] = [None] * 9; sysv[1] = [None] * 9
            sysv[2][8] = age if age is not None else 99
        for k in range(3):
            V[3 + k][4:] = sysv[k]
        if now - self.t_hist >= 0.5:
            self.t_hist = now
            self.hist.append(tot_a if fresh else None)
        V.append(list(self.hist)); S.append([HIST] * W)
        return V, S, fresh


def render(V, S, blink_phase):
    f = bytearray(W * H)
    alarm = False
    for r in range(H):
        for c in range(W):
            label, lo, hi, bad = S[r][c]
            v = V[r][c]
            px = old.level(v, lo, hi)
            if v is not None and bad and bad(v):
                alarm = True
                px = 7 if blink_phase else 0
            f[r * W + c] = px
    return bytes(f), alarm


def legend():
    print("| row | cols 0..12 |\n|---|---|")
    a = ", ".join("%d %s (%s)" % (c, n, "/".join(map(str, ids))) for c, (n, ids) in enumerate(BANK_A))
    b = ", ".join("%d %s (%s)" % (c, n, "/".join(map(str, ids)) or "next ID found") for c, (n, ids) in enumerate(BANK_B))
    sc = lambda s: "%s %g..%g" % (s[0], s[1], s[2])   # noqa: E731
    print("| columns, rows 0-2 and 6 | %s |" % a)
    print("| columns 0-3, rows 3-5 | %s |" % b)
    for r, spec in enumerate((TEMP, LOAD, CURR)):
        print("| %d | per servo (bank A): %s |" % (r, sc(spec)))
    for k, spec in enumerate((TEMP, LOAD, CURR)):
        cells = "; ".join("%d %s" % (4 + i, sc(s)) for i, s in enumerate(SYS[k]))
        print("| %d | cols 0-3 per servo (bank B): %s; %s |" % (3 + k, sc(spec), cells))
    print("| 6 | per servo (bank A): %s |" % sc(POS))
    print("| 7 | all 13 columns: %s |" % sc(HIST))


def main():
    if "--legend" in sys.argv:
        return legend()
    sys.path.insert(0, os.path.join(ROOT, "electronics", "bringup-2026-10-02-unoq-bus", "board"))
    direct = "--direct" in sys.argv
    if direct:
        import bridge
    face = Face()
    b, tick, last_rgb = None, 0, None
    while True:
        t0 = time.time()
        try:
            try:
                doc = fetch()
            except Exception:                  # noqa: BLE001  daemon restarting: the face says so (age pixel)
                doc = None
            now = time.time()
            V, S, fresh = face.values(doc, now)
            f, alarm = render(V, S, int(now * 4) % 2 == 0)
            rgb = old.rgb_for(alarm, fresh, now)
            if direct:
                if b is None:
                    b = bridge.Bridge().connect()
                b.call("mx_draw", f, timeout=1.0)
                if rgb != last_rgb:            # LED3 only on change: the router link is the bus's bottleneck
                    b.call("set_led3_color", *rgb, timeout=1.0)
                    last_rgb = rgb
            else:
                os.makedirs(OUT, exist_ok=True)
                tmp = FRAME + ".tmp"
                with open(tmp, "wb") as fh:
                    fh.write(f + b"".join(int(v).to_bytes(2, "little") for v in rgb))
                os.replace(tmp, FRAME)
            if tick % 8 == 0:                  # what the panel showed, for checks without a camera
                os.makedirs(OUT, exist_ok=True)
                tmp = os.path.join(OUT, "matrix_bus_last.json.tmp")
                with open(tmp, "w") as fh:
                    json.dump({"time_s": now, "fresh": fresh, "alarm": alarm, "ids": face.ids, "rows": V,
                               "labels": [[s[0] for s in row] for row in S], "pixels": list(f), "rgb": rgb}, fh)
                os.replace(tmp, os.path.join(OUT, "matrix_bus_last.json"))
        except Exception as e:                 # noqa: BLE001  never die: the MCU app may be restarting
            print(time.strftime("%F %T"), "matrix:", repr(e), flush=True)
            try:
                b and b.close()
            except Exception:                  # noqa: BLE001
                pass
            b, last_rgb = None, None
            time.sleep(5)
        tick += 1
        time.sleep(max(0.0, 1.0 / FPS - (time.time() - t0)))


if __name__ == "__main__":
    main()
