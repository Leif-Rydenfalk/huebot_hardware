#!/usr/bin/env python3
"""huey_keep_moving.py -- run Huey in segments, forever, and only speak when something happens.

Leif wants constant movement. A single long run is the wrong shape for that: the bus stalls for
45-70 s several times an hour, and a run that dies at minute three leaves the robot still until a
person notices. Segments restart themselves, and each one is short enough that a lost segment costs
minutes rather than a night.

What one segment is:

    1. a 60 s camera clip starts
    2. huey_alive_board runs for --segment seconds on the board, with the 8-joint map, cap 700,
       and roulade DISABLED by name -- measured 2026-10-05, it holds the rail at 4.5-5.0 V and
       75 % of the night's confirmed corrupt reads landed under 5.0 V against a 35 % baseline
    3. the run's own report is read: ticks, how it ended, whether it went limp, the state clock,
       the ghost log with each ghost's rail, and the tilt trace
    4. one end frame is pulled out of the clip and KEPT, always
    5. the clip itself is kept ONLY if something happened, and deleted otherwise

Between segments it can also PROBE a joint that has no zero yet. One servo per segment, swept both
ways while the policy is stopped. A stop found in one pose is the floor -- measured 2026-10-05,
servo 13's upper "stop" read 2244, 2243, 2200 and then 1557 once a sweep rearranged the heap he is
lying in. A stop that comes back in poses that differ is the servo's own. So the probe records the
stop WITH the pose it was found in, and says nothing until the same value has returned in three
poses that are not the same pose.

What counts as an event, and nothing else does:

    TORSO LIFTED   the report says ever_up, or the tilt went below --upright-deg
    STOP CONFIRMED a probed joint's stop has returned in three different poses
    FAULT          the run went limp, crashed, or ended on anything but its own clock
    MAP CHANGED    the joint map gained or lost a joint since the last segment

Everything else is written to the segment log and not spoken about. A watcher that reports every
segment is a watcher nobody reads.

    python3 sim/huey_keep_moving.py                 # forever, 10 minute segments
    python3 sim/huey_keep_moving.py --segments 2 --segment 60   # a short rehearsal

Signed: foreman/microduck-assembly.34.9.
"""
import argparse
import json
import os
import subprocess
import sys
import time

BOARD = "192.168.1.115"
LEG = "/home/arduino/microduck-leg"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "out", "huey-alive")
PROOF = os.path.join(OUT, "keep-moving")
CAM = os.path.expanduser("~/dev/servo-bus-control/tools/mac_cam.sh")
REC = os.path.expanduser("~/dev/servo-bus-control/tools/mac_rec.sh")


def board(cmd, timeout=900):
    p = subprocess.run(["ce-dev", "--lan", "huey", cmd], capture_output=True, text=True,
                       timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def say(**kw):
    print(json.dumps(kw), flush=True)


def joint_map():
    """-> (list of driven ids, why) read off the board, or (None, why)."""
    rc, out = board("cd %s && PYTHONPATH=py python3 -c '"
                    "import sys; sys.path.insert(0, \"sim\"); "
                    "import unoq_leg_real as UL; UL.set_joints(\"legs\"); "
                    "import json; print(json.dumps(UL.LegMap(UL.load_calib()).ids))'" % LEG,
                    timeout=120)
    for line in reversed(out.splitlines()):
        line = line.strip()
        if line.startswith("["):
            try:
                return json.loads(line), ""
            except Exception:                         # noqa: BLE001
                pass
    return None, "could not read the joint map: %s" % out[-200:]


def open_band(sid):
    """Open a non-driven joint's band for the sweep, and say what came back.

    A band only protects a joint the policy DRIVES. Servo 13's band was 73..2180, set from stops
    that turned out to be the floor, and the first probe of it came back CLAMP in both directions:
    the daemon answering, not the robot. A joint outside the map has nothing to protect it from.
    """
    import urllib.request
    req = urllib.request.Request("http://192.168.1.115:8938/api/limits/band",
                                 data=json.dumps({"id": sid, "min": 0, "max": 4095}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        return json.load(urllib.request.build_opener(
            urllib.request.ProxyHandler({})).open(req, timeout=40)).get("ok")
    except Exception as e:                            # noqa: BLE001
        return "failed: %r" % e


def probe(sid, a, tilt):
    """Sweep one joint both ways with the policy stopped -> a row for the stop log.

    Not a verdict. One sweep in one pose cannot tell a servo's own limit from the floor it is
    lying on, and this function's whole job is to stop pretending otherwise: it records what it
    found and the pose it found it in, and recurrence does the judging.
    """
    row = {"sid": sid, "tilt": tilt, "t": time.strftime("%H:%M:%S")}
    if sid not in (a._map or []):
        row["band_opened"] = open_band(sid)
    for d in ("up", "down"):
        p = subprocess.run([sys.executable, os.path.join(HERE, "find_stop.py"), str(sid),
                            "--" + d, "--span", "2600", "--step", "20", "--settle", "0.08",
                            "--cap", "250"], capture_output=True, text=True, timeout=400)
        t = p.stdout
        i = t.rfind('{\n "verdict"')
        if i < 0:
            row[d] = {"verdict": "NO OUTPUT", "why": (p.stderr or t)[-160:]}
            continue
        try:
            got = json.loads(t[i:])
            row[d] = {"verdict": got.get("verdict"), "pos": got.get("pos_end"),
                      "from": got.get("pos_start")}
        except Exception as e:                        # noqa: BLE001
            row[d] = {"verdict": "UNREADABLE", "why": repr(e)}
    return row


def recurred(rows, sid, direction, counts=50, poses=3, tilt_apart=12.0):
    """-> (value, n) if this joint's stop in this direction has come back in `poses` DIFFERENT
    poses, else (None, n). `counts` is 50 because servo 13's three same-pose readings spanned 44
    counts, 3.9 degrees: a window tighter than the noise would reject the real case too. Two rows count as different poses only if the torso tilt they were
    taken at differs by more than `tilt_apart` degrees: three readings taken while nothing moved
    are one reading written down three times, which is exactly the mistake this exists to catch.
    """
    hits = [r for r in rows if r.get("sid") == sid
            and (r.get(direction) or {}).get("verdict") == "STOP"
            and r.get("tilt") is not None]
    for i, h in enumerate(hits):
        v = h[direction]["pos"]
        near = [g for g in hits if abs(g[direction]["pos"] - v) <= counts]
        spread = []
        for g in near:
            if all(abs(g["tilt"] - s["tilt"]) > tilt_apart for s in spread):
                spread.append(g)
        if len(spread) >= poses:
            return v, len(spread)
    return None, len(hits)


def segment(n, a, clip, last_map):
    name = "%s%03d" % (a.name, n)
    rec = {"segment": n, "name": name, "t0": time.strftime("%H:%M:%S")}

    ids, why = joint_map()
    rec["ids"] = ids
    if ids is None:
        rec["map_why"] = why

    cam = subprocess.Popen([REC, str(a.clip_s), clip],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    nets = " ".join("--disable-net %s" % d for d in a.disable)
    cmd = ("cd %s && PYTHONPATH=py timeout %d python3 -u sim/huey_alive_board.py --send "
           "--i-have-the-bus --imu daemon --seconds %d --cap %d %s --name %s "
           "> out/huey-alive/%s.console 2>&1; echo RC=$?"
           % (LEG, int(a.segment) + a.slack, int(a.segment), a.cap, nets, name, name))
    t0 = time.time()
    rc, out = board(cmd, timeout=int(a.segment) + a.slack + 120)
    rec["wall_s"] = round(time.time() - t0, 1)
    rec["rc"] = rc

    rc2, rep = board("cd %s && cat out/huey-alive/%s_report.json" % (LEG, name), timeout=120)
    d = {}
    try:
        d = json.loads(rep)
    except Exception as e:                            # noqa: BLE001
        rec["report_why"] = "no report: %r" % e
    rec["ticks"] = d.get("ticks")
    rec["ended"] = d.get("ended")
    rec["went_limp"] = d.get("went_limp")
    rec["ever_up"] = d.get("ever_up")
    rec["state_seconds"] = d.get("state_seconds")
    ghosts = d.get("ghosts") or []
    rec["ghosts"] = len(ghosts)
    gv = [g["volt"] for g in ghosts if g.get("volt") is not None]
    rec["ghosts_under_5v"] = sum(1 for v in gv if v < 5.0)

    # The tilt trace decides "did the torso lift", not the state machine's opinion of it.
    rc3, tl = board("cd %s && python3 -c '"
                    "import json; vs=[]\n"
                    "for l in open(\"out/huey-alive/%s_ticks.jsonl\"):\n"
                    "    try: d=json.loads(l)\n"
                    "    except Exception: continue\n"
                    "    if d.get(\"tilt_deg\") is not None: vs.append(d[\"tilt_deg\"])\n"
                    "print(json.dumps([min(vs), max(vs), vs[-1]]) if vs else \"null\")'"
                    % (LEG, name), timeout=120)
    for line in reversed(tl.splitlines()):
        line = line.strip()
        if line.startswith("["):
            try:
                rec["tilt_min"], rec["tilt_max"], rec["tilt_last"] = json.loads(line)
            except Exception:                         # noqa: BLE001
                pass
            break

    cam.wait(timeout=a.clip_s + 60)

    events = []
    if rec.get("ever_up"):
        events.append("TORSO LIFTED: the run's own report says ever_up")
    if rec.get("tilt_min") is not None and rec["tilt_min"] < a.upright_deg:
        events.append("TORSO LIFTED: tilt reached %.1f deg, under the %.0f deg bar"
                      % (rec["tilt_min"], a.upright_deg))
    if rec.get("went_limp"):
        events.append("FAULT: the run went limp (%s)" % rec.get("ended"))
    if rec.get("ticks") is None:
        events.append("FAULT: no report, so the run did not finish (rc %s)" % rc)
    elif rec.get("ended") and "held the last pose" not in str(rec["ended"]):
        events.append("FAULT: ended on %s" % rec["ended"])
    if ids is not None and last_map is not None and ids != last_map:
        events.append("MAP CHANGED: %s -> %s" % (last_map, ids))
    # The probe runs with the policy stopped, every listed joint in the same gap. Same gap means
    # the same pose for all of them, which is the point: the comparison that places a knee's zero
    # is between joints, and it is only a comparison if they were read in one pose.
    rec["probes"] = []
    for sid in a.probe:
        try:
            row = probe(sid, a, rec.get("tilt_last"))
            row["segment"] = n
            rec["probes"].append(row)
            a._probes.append(row)
            for d in ("up", "down"):
                v, cnt = recurred(a._probes, sid, d)
                if v is not None and (sid, d) not in a._confirmed:
                    a._confirmed.add((sid, d))
                    events.append("STOP CONFIRMED: servo %d's %s stop is %d, seen in %d poses that "
                                  "differ. That one is the servo's, not the floor's." % (sid, d, v, cnt))
        except Exception as e:                        # noqa: BLE001
            rec["probes"].append({"sid": sid, "why": "the probe raised %r" % e})

    rec["events"] = events

    # The end frame is kept whatever happened: it is the cheapest possible record of where he
    # actually is, and a segment with no frame cannot be checked later by anyone.
    os.makedirs(PROOF, exist_ok=True)
    end_frame = os.path.join(PROOF, "%s-end.jpg" % name)
    if os.path.exists(clip):
        subprocess.run(["ffmpeg", "-v", "error", "-sseof", "-2", "-i", clip,
                        "-frames:v", "1", "-y", end_frame], capture_output=True, timeout=120)
        if not os.path.exists(end_frame):             # the clip may be unreadable; ask the camera
            subprocess.run([CAM, end_frame], capture_output=True, timeout=120)
        # A clip is kept for what a CAMERA can answer. The recurring bus stall is not that: the
        # footage of one shows a robot holding still while an HTTP call goes unanswered, which the
        # report already says in one line. Measured 2026-10-05: every segment that night ended on
        # this fault, so "keep the clip on an event" was keeping a 3 MB video of nothing every few
        # minutes on a Mac with 6 GiB free. Torso lifts, map changes and any OTHER fault still keep
        # theirs, because for those the picture is the evidence.
        worth_filming = [e for e in events if "lost contact with the daemon" not in e]
        if worth_filming:
            keep = os.path.join(PROOF, "%s-clip.mp4" % name)
            os.replace(clip, keep)
            rec["clip_kept"] = keep
        else:
            os.remove(clip)
            rec["clip_kept"] = None
            if events:
                rec["clip_dropped"] = ("the only event was the bus stall, which a camera cannot "
                                       "show: %s" % events[0][:80])
    else:
        subprocess.run([CAM, end_frame], capture_output=True, timeout=120)
        rec["clip_why"] = "the recorder left no file"
    rec["end_frame"] = end_frame if os.path.exists(end_frame) else None
    return rec


def selftest(bite=False):
    """Prove recurrence does the judging, and that holding the pose still cannot fake it.

    --bite drops the tilt-spread requirement, which is the whole guard: three readings taken while
    nothing moved then confirm a stop, which is the mistake that produced 2244, 2243 and 2200 and
    the conclusion that servo 13's upper stop was reproducible.
    """
    global recurred
    if bite:
        real = recurred

        def recurred(rows, sid, d, counts=50, poses=3, tilt_apart=12.0):   # noqa: F811
            return real(rows, sid, d, counts, poses, tilt_apart=-1.0)

    def row(sid, tilt, up=None, down=None):
        r = {"sid": sid, "tilt": tilt}
        if up is not None:
            r["up"] = {"verdict": "STOP", "pos": up}
        if down is not None:
            r["down"] = {"verdict": "STOP", "pos": down}
        return r

    checks = []

    def ck(name, ok, detail="", guard=True):
        checks.append((name, bool(ok), detail, guard))

    same_pose = [row(13, 90.0, up=2244), row(13, 90.5, up=2243), row(13, 91.0, up=2200)]
    v, n = recurred(same_pose, 13, "up")
    ck("three readings taken in ONE pose do not confirm a stop", v is None,
       "confirmed %s from %d" % (v, n))

    moved = [row(13, 90.0, up=2244), row(13, 60.0, up=2243), row(13, 20.0, up=2200)]
    v, n = recurred(moved, 13, "up")
    ck("the same stop in three poses that differ IS confirmed", v is not None and n >= 3,
       "got %s in %d poses" % (v, n), guard=False)

    scattered = [row(13, 90.0, up=2244), row(13, 60.0, up=1557), row(13, 20.0, up=900)]
    v, _ = recurred(scattered, 13, "up")
    ck("stops that move with the pose are not confirmed", v is None, "confirmed %s" % v,
       guard=False)

    mixed = moved + [row(112, 90.0, up=1976), row(112, 60.0, up=1975)]
    v, _ = recurred(mixed, 112, "up")
    ck("two poses are not three", v is None, "confirmed %s" % v, guard=False)

    nostop = [{"sid": 13, "tilt": t, "up": {"verdict": "RANGE", "pos": 4095}}
              for t in (90.0, 60.0, 20.0)]
    v, _ = recurred(nostop, 13, "up")
    ck("a RANGE end is never a stop, however often it repeats", v is None, "confirmed %s" % v,
       guard=False)

    for name, ok, detail, _ in checks:
        print("%-4s %s%s" % ("ok" if ok else "FAIL", name, "" if ok else "   <- " + detail))
    npass = sum(1 for _, ok, _, _ in checks if ok)
    print("\n%d/%d" % (npass, len(checks)))
    if bite:
        guards = [(nm, ok) for nm, ok, _, g in checks if g]
        red = sum(1 for _, ok in guards if not ok)
        ctl = [(nm, ok) for nm, ok, _, g in checks if not g]
        print("bite: %d of %d guard(s) went red; %d of %d controls still pass"
              % (red, len(guards), sum(1 for _, ok in ctl if ok), len(ctl)))
        if red != len(guards):
            print("Still green under the bite: %s" % [nm for nm, ok in guards if ok])
            return 1
        if not all(ok for _, ok in ctl):
            print("A control went red under the bite: %s" % [nm for nm, ok in ctl if not ok])
            return 1
        return 0
    return 0 if npass == len(checks) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--segment", type=float, default=600.0, help="seconds of policy per segment")
    ap.add_argument("--segments", type=int, default=0, help="0 = forever")
    ap.add_argument("--cap", type=int, default=700)
    ap.add_argument("--clip-s", type=int, default=60)
    ap.add_argument("--slack", type=int, default=240,
                    help="extra wall seconds for the board's timeout. The home-pose ramp takes "
                         "about 65 s when a bus stall lands in it, measured 2026-10-05, and a "
                         "timeout tighter than that kills healthy runs")
    ap.add_argument("--upright-deg", type=float, default=45.0)
    ap.add_argument("--disable", action="append", default=["getup_b"])
    ap.add_argument("--probe", action="append", type=int, default=[],
                    help="a servo to sweep between segments -- repeatable, and all of them are "
                         "swept in the same gap so they share one pose. Nothing is said about any "
                         "of them until its stop has returned in three poses that differ")
    ap.add_argument("--name", default="km")
    ap.add_argument("--log", default=os.path.join(OUT, "keep-moving.jsonl"))
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--bite", action="store_true")
    a = ap.parse_args()
    if a.selftest or a.bite:
        return selftest(a.bite)

    os.makedirs(OUT, exist_ok=True)
    os.makedirs(PROOF, exist_ok=True)
    # A segment killed mid-recording leaves its clip behind unclassified, and nothing ever decides
    # whether to keep it. Three of those had already accumulated by 06:22. The end frames are the
    # proof and they are never touched.
    orphans = [f for f in os.listdir(PROOF)
               if f.endswith(".mp4") and not f.endswith("-clip.mp4")]
    for f in orphans:
        os.remove(os.path.join(PROOF, f))
    if orphans:
        say(what="cleared clips from segments that were killed before they could be judged",
            files=sorted(orphans))
    say(what="keep-moving starting", segment_s=a.segment, cap=a.cap, disabled=a.disable,
        forever=a.segments == 0, log=a.log,
        note="only events are spoken: a torso lift, a fault, or the joint map changing")

    a._probes, a._confirmed, a._map = [], set(), []
    last_map, n = None, 0
    while a.segments == 0 or n < a.segments:
        n += 1
        clip = os.path.join(PROOF, "%s%03d.mp4" % (a.name, n))
        try:
            rec = segment(n, a, clip, last_map)
        except Exception as e:                        # noqa: BLE001
            rec = {"segment": n, "events": ["FAULT: the segment runner itself raised %r" % e]}
            time.sleep(10)
        if rec.get("ids"):
            last_map = a._map = rec["ids"]
        with open(a.log, "a") as f:
            f.write(json.dumps(rec) + "\n")
        for e in rec.get("events") or []:
            say(segment=n, event=e, ticks=rec.get("ticks"), tilt_min=rec.get("tilt_min"),
                ghosts=rec.get("ghosts"), frame=rec.get("end_frame"), clip=rec.get("clip_kept"))
    say(what="keep-moving finished", segments=n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
