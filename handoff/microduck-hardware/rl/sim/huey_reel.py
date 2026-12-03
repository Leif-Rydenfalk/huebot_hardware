#!/usr/bin/env python3
"""huey_reel.py: cut the rendered kitchen scenes (sim/huey_day.py --render) into one 20-40 s highlight reel.

Goal 297/301 done-when (foreman/microduck-assembly.40, 2026-10-05): "MuJoCo kitchen scene with Huey running the pet
brain (wander, come to person, beg at learned feeding time, low-battery beeps), a 20-40 s video committed".

Each segment is chosen from the scene's own measured state and sound log (out/sim/huey/day/<key>_summary.json), and
the script checks that the behaviour it names really happens inside the window before it cuts: a segment whose state
or sound is missing is refused, never cut anyway. Then the reel is read back (duration, audio, frames move).

    python3 sim/huey_reel.py            # writes out/sim/huey/day/huey-kitchen-day.mp4 + .png + .json
Needs ffmpeg and ffprobe. No MuJoCo: it only cuts videos that already exist.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAY = os.path.join(ROOT, "out", "sim", "huey", "day")
OUT = os.path.join(DAY, "huey-kitchen-day")
FADE = 0.3

# (scene, start s, end s, label, states that must occur in the window, sounds that must occur in the window)
SEGMENTS = [
    ("morning", 5.5, 13.5, "wakes up and wanders the kitchen", {"explore"}, {"curious"}),
    ("petted", 2.5, 11.5, "walks to a person's hand and purrs", {"seek_pet", "petted"}, {"attention", "purr"}),
    ("feeding", 12.5, 22.5, "begs at its learned feeding time, then eats", {"beg", "dock"}, {"hungry_2", "nom"}),
    ("hungry", 16.0, 28.0, "battery dying: frantic beeps, runs to its dock", {"beg", "dock"}, {"hungry_3", "nom"}),
]


def states_in(key, a, b):
    """states the brain was in between a and b seconds, from the run's own 50 Hz record (behaviour_log)."""
    d = json.load(open(os.path.join(DAY, key + "_summary.json")))
    seen = set()
    log = d.get("behaviour_log") or []
    # behaviour_log rows: [t, state, why] (pet/brain/engine.py Brain.events); the state at a is the last one before a
    cur = None
    for row in log:
        t, to = row[0], row[1]
        if t <= a:
            cur = to
        elif t < b:
            seen.add(to)
    if cur:
        seen.add(cur)
    sounds = {c for t, c in d["sounds"] if a <= t < b}
    return seen, sounds, d


def check():
    rows = []
    for key, a, b, label, need_st, need_snd in SEGMENTS:
        mp4 = os.path.join(DAY, key + "_16x9.mp4")
        if not os.path.exists(mp4):
            raise SystemExit("REFUSED: %s is not rendered (%s); run sim/huey_day.py --render --only %s" % (key, mp4, key))
        st, snd, d = states_in(key, a, b)
        miss = (need_st - st) | (need_snd - snd)
        if miss:
            raise SystemExit("REFUSED: %s %.1f-%.1f s should show %s but the run's log lacks %s (states %s, sounds %s)"
                             % (key, a, b, label, sorted(miss), sorted(st), sorted(snd)))
        if b > d["seconds"]:
            raise SystemExit("REFUSED: %s ends at %.1f s, the window asks for %.1f" % (key, d["seconds"], b))
        rows.append({"scene": key, "from_s": a, "to_s": b, "label": label, "states": sorted(st), "sounds": sorted(snd),
                     "fell": d["fell"], "max_tilt_deg": d["max_tilt_deg"]})
    return rows


def cut(rows):
    args, fil = ["ffmpeg", "-y", "-loglevel", "error"], []
    for i, r in enumerate(rows):
        args += ["-i", os.path.join(DAY, r["scene"] + "_16x9.mp4")]
        dur = r["to_s"] - r["from_s"]
        fil.append("[%d:v]trim=%.2f:%.2f,setpts=PTS-STARTPTS,fade=in:d=%.2f,fade=out:st=%.2f:d=%.2f[v%d]"
                   % (i, r["from_s"], r["to_s"], FADE, dur - FADE, FADE, i))
        fil.append("[%d:a]atrim=%.2f:%.2f,asetpts=PTS-STARTPTS,afade=in:d=%.2f,afade=out:st=%.2f:d=%.2f[a%d]"
                   % (i, r["from_s"], r["to_s"], FADE, dur - FADE, FADE, i))
    fil.append("".join("[v%d][a%d]" % (i, i) for i in range(len(rows))) + "concat=n=%d:v=1:a=1[v][a]" % len(rows))
    args += ["-filter_complex", ";".join(fil), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "24",
             "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
             OUT + ".mp4"]
    subprocess.run(args, check=True)
    mid = sum(r["to_s"] - r["from_s"] for r in rows[:2]) + 4.0      # a frame from the feeding segment
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "%.2f" % mid, "-i", OUT + ".mp4", "-frames:v", "1",
                    OUT + ".png"], check=True)


def readback(rows):
    pr = lambda *a: subprocess.run(["ffprobe", "-v", "error", *a, OUT + ".mp4"], capture_output=True, text=True).stdout
    dur = float(pr("-show_entries", "format=duration", "-of", "csv=p=0").strip())
    aud = pr("-select_streams", "a", "-show_entries", "stream=codec_name", "-of", "csv=p=0").strip()
    # mean luma per frame: a black video reads ~16, a frozen one has no spread
    sc = subprocess.run(["ffmpeg", "-v", "error", "-i", OUT + ".mp4", "-vf",
                         "signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-"],
                        capture_output=True, text=True).stdout
    yavg = [float(l.split("=")[1]) for l in sc.splitlines() if "YAVG" in l]
    want = sum(r["to_s"] - r["from_s"] for r in rows)
    # the fades between segments are meant to be dark: allow those frames (2 x FADE per segment) and no more
    dark = sum(1 for y in yavg if y < 30)
    fade_frames = int(len(rows) * 2 * FADE * 25) + 4
    med = sorted(yavg)[len(yavg) // 2] if yavg else 0
    ok = 20 <= dur <= 40 and abs(dur - want) < 0.6 and aud == "aac" and len(yavg) > 0 and dark <= fade_frames \
        and med > 60 and max(yavg) - min(yavg) > 1
    res = {"mp4": os.path.relpath(OUT + ".mp4", ROOT), "poster": os.path.relpath(OUT + ".png", ROOT),
           "duration_s": round(dur, 2), "expected_s": want, "audio": aud, "frames": len(yavg),
           "luma_min": round(min(yavg), 1) if yavg else None, "luma_max": round(max(yavg), 1) if yavg else None,
           "luma_median": round(med, 1), "dark_frames": dark, "dark_allowed": fade_frames,
           "bytes": os.path.getsize(OUT + ".mp4"), "readback_ok": ok, "segments": rows,
           "made_by": "sim/huey_reel.py"}
    json.dump(res, open(OUT + ".json", "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "segments"}))
    if not ok:
        raise SystemExit("FAIL: the reel did not read back")
    return res


if __name__ == "__main__":
    rows = check()
    cut(rows)
    readback(rows)
    sys.exit(0)
