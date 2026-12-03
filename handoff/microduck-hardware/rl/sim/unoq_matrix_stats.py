#!/usr/bin/env python3
"""Huey leg debug values on the UNO Q's own 13 x 8 LED matrix and RGB LED3, while the leg walks.

Leif 2026-10-03 19:07: "use the aurdino led matrix as a output device for me to see statistics and power and
torque and forces". 22:26: "put as much info as you can on the matrix ... like servo current". 22:38: "i want
every single led to show an actual debug value. no useless animation. and gradients. proper blinking of them
based on something valuable".

So: all 104 pixels are values. Brightness 0..7 is the value on its scale (the gradient). A pixel blinks (2 Hz,
on/off) only when its value is past a limit, and nothing else moves. Rows 6-7 scroll because they are history.
Map: TABLE below, one line per pixel; the legend doc is generated from the same TABLE
(docs/UNOQ-LED-MATRIX-STATS-2026-10-03.md, `--legend`).

Runs ON the board (systemd user unit microduck-matrix.service), redraws the moment live.json changes (up to 20/s). Read-only on the leg: it reads
out/unoq-leg/live.json (unoq_leg_real.py writes it every 10 ticks) and /proc; it never touches the servo bus.
LED3: green = walking (live data < 2 s old), blue = resting between runs, white = stopped for good, red = any
pixel is blinking. Signed: foreman/microduck-assembly, 2026-10-03.
"""
import collections
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "out", "unoq-leg")
W, H = 13, 8
IDS = ["22", "23", "24"]
JOINT = {"22": "hip", "23": "knee", "24": "ankle"}

# (row, col) -> (label, lo, hi, blink-if) ; value is mapped lo..hi -> 0..7; blink-if is a test on the raw value
SERVO_COLS = [
    ("temperature C", 25, 55, lambda v: v >= 50),
    ("voltage V", 4.0, 7.4, lambda v: v < 5.0),
    ("torque |load| %", 0, 100, lambda v: v >= 90),
    ("current A", 0, 1.5, lambda v: v >= 1.5),
    ("speed |steps/s|", 0, 3000, None),
    ("tracking error |goal-pos| deg", 0, 20, lambda v: v > 20),
    ("position in its swing (last 10 s)", 0, 1, None),
    ("goal in the same swing", 0, 1, None),
    ("peak torque last 2 s %", 0, 100, lambda v: v >= 90),
    ("peak current last 2 s A", 0, 1.5, lambda v: v >= 1.5),
    ("heating: C gained last 30 s", 0, 5, lambda v: v >= 3),
    ("moving flag (servo says it moves)", 0, 1, None),
    ("status register (fault bits)", 0, 1, lambda v: v > 0),
]
LOOP_COLS = [
    ("robot loop ms (blinks past the tick budget: 20 ms at full speed, 200 ms in 10 % slow motion)", 0, 25, lambda v: v > BUDGET[0]),
    ("whole tick ms", 0, 30, None),
    ("network inference ms", 0, 3, lambda v: v > 3),
    ("observation build ms", 0, 5, None),
    ("servo bus ms", 0, 25, None),
    ("simulated half ms", 0, 5, None),
    ("ticks over the tick budget, last 2 s %", 0, 50, lambda v: v > 20),
    ("missed servo replies in a row", 0, 3, lambda v: v >= 1),
    ("low-voltage reads in a row", 0, 2, lambda v: v >= 1),
    ("tracking-bad seconds", 0, 1, lambda v: v > 0.5),
    ("run progress (of the 30 s stage)", 0, 1, None),
    ("walk amplitude", 0, 1, None),
    ("speed (time scale, 1 = full)", 0, 1, None),
]
NET_COLS = ([("network target %s rad" % j, -1, 1, None) for j in ("hip yaw", "hip roll", "hip pitch", "knee", "ankle")]
            + [("measured %s rad" % j, -1, 1, None) for j in ("hip yaw*", "hip roll*", "hip pitch", "knee", "ankle")]
            + [("walk command %s" % a, -0.5, 0.5, None) for a in ("forward", "sideways", "turn")])
BOARD_COLS = [
    ("CPU core 0 %", 0, 100, None), ("CPU core 1 %", 0, 100, None), ("CPU core 2 %", 0, 100, None),
    ("CPU core 3 %", 0, 100, None),
    ("load average / 4 cores", 0, 1.5, lambda v: v > 1.2),
    ("memory used %", 0, 100, lambda v: v > 90),
    ("swap used %", 0, 100, lambda v: v > 50),
    ("SoC temperature C", 30, 85, lambda v: v > 80),
    ("disk / used %", 0, 100, lambda v: v > 90),
    ("Arduino apps running", 0, 7, None),
    ("python processes", 0, 14, None),
    ("network traffic kB/s", 0, 200, None),
    ("live data age s (0 = fresh)", 0, 3, None),
]
HIST = [("history: total servo current A, newest right, 0.5 s per column (9 servos since 2026-10-04)", 0, 5.0, lambda v: v >= 6),
        ("history: robot loop ms, newest right, 0.5 s per column", 0, 25, lambda v: v > BUDGET[0])]


BUDGET = [20.0]   # ms one control tick may take: 20 / time_scale (Leif 23:02 "red error led is blinking": 24 ms in slow motion is fine)


def level(v, lo, hi):
    if v is None:
        return 0
    x = (v - lo) / (hi - lo)
    return max(0, min(7, int(round(x * 7))))


class Board:
    def __init__(self):
        self.prev_cpu = None
        self.prev_net = None
        self.apps = (0, 0)

    def cpu(self):
        rows = [l.split() for l in open("/proc/stat") if re.match(r"cpu\d", l)]
        now = [(sum(map(int, r[1:])), int(r[4]) + int(r[5])) for r in rows]
        out = [None] * 4
        if self.prev_cpu:
            for k, ((t, i), (t0, i0)) in enumerate(zip(now, self.prev_cpu)):
                if k < 4 and t > t0:
                    out[k] = 100 * (1 - (i - i0) / (t - t0))
        self.prev_cpu = now
        return out

    def mem(self):
        m = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}
        used = 100 * (1 - m["MemAvailable"] / m["MemTotal"])
        swap = 100 * (1 - m["SwapFree"] / m["SwapTotal"]) if m.get("SwapTotal") else 0
        return used, swap

    def soc(self):
        try:
            return int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000
        except (OSError, ValueError):
            return None

    def disk(self):
        s = os.statvfs("/")
        return 100 * (1 - s.f_bavail / s.f_blocks)

    def net(self):
        tot = 0
        for l in open("/proc/net/dev").readlines()[2:]:
            name, rest = l.split(":", 1)
            if name.strip() != "lo":
                f = rest.split()
                tot += int(f[0]) + int(f[8])
        now = (time.time(), tot)
        r = None
        if self.prev_net and now[0] > self.prev_net[0]:
            r = (now[1] - self.prev_net[1]) / (now[0] - self.prev_net[0]) / 1000
        self.prev_net = now
        return r

    def apps_running(self):
        if time.time() - self.apps[0] > 15:
            n = self.apps[1]
            try:
                out = subprocess.run(["arduino-app-cli", "app", "list"], capture_output=True, text=True, timeout=10).stdout
                n = sum(1 for l in out.splitlines() if re.search(r"\brunning\b", l))
            except (OSError, subprocess.SubprocessError):
                pass
            self.apps = (time.time(), n)
        return self.apps[1]

    def pythons(self):
        n = 0
        for p in os.listdir("/proc"):
            if p.isdigit():
                try:
                    if b"python" in open("/proc/%s/comm" % p, "rb").read():
                        n += 1
                except OSError:
                    pass
        return n


class Stats:
    def __init__(self):
        self.board = Board()
        self.win = collections.deque()          # (time, live) for the last 30 s
        self.hist = [collections.deque([None] * W, maxlen=W), collections.deque([None] * W, maxlen=W)]
        self.t_hist = 0
        self.slow = {}
        self.t_slow = 0

    def values(self, live, now):
        """-> 8 rows x 13 raw values, plus the specs."""
        fresh = bool(live) and now - live.get("time_s", 0) < 2.0
        if fresh and (not self.win or self.win[-1][1].get("tick") != live.get("tick")):
            self.win.append((now, live))
        while self.win and now - self.win[0][0] > 30:
            self.win.popleft()
        recent = [l for t, l in self.win if now - t <= 2]
        swing = [l for t, l in self.win if now - t <= 10]
        sv = (live or {}).get("servos") or {}
        rows = []
        ids = [str(x) for x in ((live or {}).get("ids_shown") or IDS)][:3]
        ids += IDS[len(ids):]
        self.ids = ids
        for i in ids:
            s = sv.get(i) or {}
            pos, goal = s.get("pos"), s.get("goal")
            ps = [((l.get("servos") or {}).get(i) or {}).get("pos") for l in swing]
            ps = [p for p in ps + [goal] if p is not None]
            lo, hi = (min(ps), max(ps)) if ps else (0, 1)
            span = max(hi - lo, 1)
            pk_load = max([abs(((l.get("servos") or {}).get(i) or {}).get("load") or 0) for l in recent] or [0]) / 10
            pk_cur = max([abs(((l.get("servos") or {}).get(i) or {}).get("current") or 0) for l in recent] or [0]) * 0.0065
            old = [((l.get("servos") or {}).get(i) or {}).get("temp") for t, l in self.win if now - t >= 25]
            heat = (s["temp"] - old[0]) if (s.get("temp") is not None and old and old[0] is not None) else None
            rows.append([
                s.get("temp"), s.get("volt"),
                abs(s["load"]) / 10 if s.get("load") is not None else None,
                abs(s["current"]) * 0.0065 if s.get("current") is not None else None,
                abs(s["speed"]) if s.get("speed") is not None else None,
                abs(goal - pos) * 360 / 4096 if (goal is not None and pos is not None) else None,
                (pos - lo) / span if pos is not None else None,
                (goal - lo) / span if goal is not None else None,
                pk_load if recent else None, pk_cur if recent else None, heat,
                1 if s.get("moving") else 0, s.get("status") or 0])
        L = live or {}
        BUDGET[0] = 20.0 / (L.get("time_scale") or 1.0) if fresh else 20.0
        over = [l for l in recent if (l.get("robot_loop_ms") or 0) > BUDGET[0]]
        rows.append([L.get("robot_loop_ms"), L.get("loop_ms"), L.get("infer_ms"), L.get("obs_ms"), L.get("bus_ms"),
                     L.get("sim_ms"), 100 * len(over) / len(recent) if recent else None, L.get("miss"),
                     L.get("volt_low"), L.get("track_bad_s"),
                     (L.get("stage_t") or 0) / L["stage_s"] if L.get("stage_s") else None, L.get("amp"),
                     L.get("time_scale")])
        if not fresh:                            # resting: loop values are from the last run, so blank them
            rows[3] = [None] * W
        tg = (L.get("hw_target") or [None] * 5)[:5]
        qm = (L.get("q_meas") or [None] * 5)[:5]
        tw = (L.get("twist") or [None] * 3)[:3]
        rows.append((tg + [None] * 5)[:5] + (qm + [None] * 5)[:5] + (tw + [None] * 3)[:3] if fresh else [None] * W)
        if now - self.t_slow > 1.0:              # board values once a second
            self.t_slow = now
            b = self.board
            c = b.cpu()
            mem, swap = b.mem()
            self.slow = dict(cpu=c, mem=mem, swap=swap, soc=b.soc(), disk=b.disk(), apps=b.apps_running(),
                             py=b.pythons(), net=b.net(), load=float(open("/proc/loadavg").read().split()[0]) / 4)
        S = self.slow
        age = min(3.0, now - L["time_s"]) if L.get("time_s") else 3.0
        rows.append((S["cpu"] + [None] * 4)[:4] + [S["load"], S["mem"], S["swap"], S["soc"], S["disk"], S["apps"],
                                                  S["py"], S["net"], age])
        if now - self.t_hist >= 0.5:
            self.t_hist = now
            cur = [abs(((sv.get(i) or {}).get("current")) or 0) * 0.0065 for i in sv]
            self.hist[0].append(sum(cur) if fresh else None)
            self.hist[1].append(L.get("robot_loop_ms") if fresh else None)
        rows.append(list(self.hist[0]))
        rows.append(list(self.hist[1]))
        return rows, fresh


SPECS = [SERVO_COLS, SERVO_COLS, SERVO_COLS, LOOP_COLS, NET_COLS, BOARD_COLS, [HIST[0]] * W, [HIST[1]] * W]


def render(rows, blink_phase):
    f = bytearray(W * H)
    alarm = False
    for r in range(H):
        for c in range(W):
            label, lo, hi, bad = SPECS[r][c]
            v = rows[r][c]
            px = level(v, lo, hi)
            if v is not None and bad and bad(v):
                alarm = True
                px = 7 if blink_phase else 0
            f[r * W + c] = px
    return bytes(f), alarm


def legend():
    names = ["servo 22 (%s)" % JOINT["22"], "servo 23 (%s)" % JOINT["23"], "servo 24 (%s)" % JOINT["24"],
             "control loop", "network in/out", "board", "history", "history"]
    print("| row | what | col: value (empty .. full; blinks when) |\n|---|---|---|")
    for r in range(H):
        if r >= 6:
            label, lo, hi, _ = SPECS[r][0]
            print("| %d | %s | all 13 columns: %s, %g .. %g |" % (r, names[r], label, lo, hi))
            continue
        cells = "; ".join("%d %s %g..%g" % (c, SPECS[r][c][0], SPECS[r][c][1], SPECS[r][c][2]) for c in range(W))
        print("| %d | %s | %s |" % (r, names[r], cells))


def rgb_for(alarm, fresh, now):
    # Leif 2026-10-04 04:58 "always have the led blink animation": LED3 always blinks 1 Hz in its state colour.
    if int(now * 2) % 2:
        return (0, 0, 0)
    if alarm:
        return (4095, 0, 0)
    if fresh:
        return (0, 2500, 0)
    if os.path.exists(os.path.join(ROOT, "STOP_FOREVER")):
        return (1500, 1500, 1500)
    return (0, 0, 1500)


def main():
    if "--legend" in sys.argv:
        return legend()
    sys.path.insert(0, os.path.join(ROOT, "electronics", "bringup-2026-10-02-unoq-bus", "board"))
    import bridge
    st = Stats()
    b = None
    tick = 0
    mtime = [0]
    fresh_prev = [False]
    while True:
        try:
            if b is None:
                b = bridge.Bridge().connect()
            now = time.time()
            try:
                live = json.load(open(os.path.join(OUT, "live.json")))
            except (OSError, ValueError):
                live = None
            rows, fresh = st.values(live, now)
            fresh_prev[0] = fresh
            f, alarm = render(rows, int(now * 4) % 2 == 0)        # 2 Hz blink by the clock, not by frame count
            rgb = rgb_for(alarm, fresh, now)
            if fresh:   # the leg is walking: it sends this frame itself between servo steps; we never call the MCU
                tmp = os.path.join(OUT, "matrix_frame.bin.tmp")
                with open(tmp, "wb") as fh:
                    fh.write(f + b"".join(int(v).to_bytes(2, "little") for v in rgb))
                os.replace(tmp, os.path.join(OUT, "matrix_frame.bin"))
            else:       # resting: nobody else is on the bus except the 1/min temperature probe (file lock)
                b.call("mx_draw", f, timeout=1.0)
                b.call("set_led3_color", *rgb, timeout=1.0)
            if tick % 40 == 0:   # what the panel showed, for checks without a camera
                with open(os.path.join(OUT, "matrix_last.json.tmp"), "w") as fh:
                    json.dump({"time_s": now, "fresh": fresh, "alarm": alarm, "rows": rows, "pixels": list(f)}, fh)
                os.replace(os.path.join(OUT, "matrix_last.json.tmp"), os.path.join(OUT, "matrix_last.json"))
        except Exception as e:                      # noqa: BLE001  never die: the app may be restarting
            print(time.strftime("%F %T"), "matrix:", repr(e), flush=True)
            try:
                b and b.close()
            except Exception:                       # noqa: BLE001
                pass
            b = None
            time.sleep(5)
        tick += 1
        # a new frame as soon as the leg writes new values (every tick, up to 50/s); 10/s while resting
        t_end = time.time() + (0.02 if fresh_prev[0] else 0.1)
        while time.time() < t_end:
            try:
                mt = os.stat(os.path.join(OUT, "live.json")).st_mtime
            except OSError:
                mt = 0
            if mt != mtime[0]:
                mtime[0] = mt
                break
            time.sleep(0.01)


if __name__ == "__main__":
    main()
