#!/usr/bin/env python3
"""Move ONE joint, by itself, a few degrees, with the camera watching. The missing measurement.

Every row of `docs/HUEY-JOINT-TABLE.md` has a column that says PENDING, and it is the only column
that matters when a map is wrong: **has anyone watched this servo move this joint, alone?** Servo 13
was named "right knee" from a camera jog, servo 112 from another, and servo 121 by elimination --
which is not a measurement, it is what is left over. A map that is one swap out drives the knee with
the ankle's command and nothing in any log says so.

What one run does, for one joint:

  1. refuses if someone else is on the bus, if the daemon is unhealthy, or if the joint is not still
  2. reads the joint's position three times and requires it to agree with itself
  3. works out a target a few degrees away, clamped into the servo's own band AND its reg 9/11 band
  4. takes a BEFORE frame on the Mac camera
  5. torques ON AT A LOW CAP, writes the goal, waits, reads the position back
  6. takes an AFTER frame
  7. drives back to where it started and verifies torque is OFF
  8. writes a verdict

Two verdicts, and they are not the same question:

  encoder   FOLLOWED / PARTIAL / DID NOT FOLLOW -- did the servo's own encoder go where it was told
  camera    always PENDING REVIEW when the run ends. This program cannot tell which limb moved in a
            photograph, so it does not claim to. It measures how much of the frame changed and WHERE,
            saves the pair, and leaves the identification to whoever looks. A camera verdict written
            by the thing that commanded the move would be the exact failure that put "right knee" on
            servo 13 in the first place.

**Delete any frame with a person in it.** Nothing here can see one. The run prints every frame path
and `--purge <dir> --why "..."` deletes them with the reason recorded.

    python3 sim/joint_solo.py --selftest                      # no board, no camera
    python3 sim/joint_solo.py --joint right_knee --dry-run    # the plan, nothing driven
    no_proxy='*' SERVO_BUS_URL=http://192.168.1.115:8938 \
        python3 sim/joint_solo.py --joint right_knee --deg 6 --cap 150
    python3 sim/joint_solo.py --purge out/joint-solo/20261005-1200-right_knee --why "Leif in frame 2"

Exit 0 measured, 1 the joint did not follow, 2 CANNOT DETERMINE, 3 REFUSED before anything moved.

Signed foreman/microduck-assembly.34.12.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

OUT = os.path.join(ROOT, "out", "joint-solo")
LEDGER = os.path.join(OUT, "LEDGER.jsonl")
MAC_CAM = os.path.expanduser("~/dev/servo-bus-control/tools/mac_cam.sh")
DAEMON = os.environ.get("SERVO_BUS_URL", "http://192.168.1.115:8938")
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

CAP_MAX = 250        # the highest torque limit this tool will ever ask for. A solo joint carries one
                     # limb, not a robot, and a cap that could lift the body could also pin a servo
                     # against a stop it has not measured.
DEG_MAX = 12.0       # the largest step. Past this a joint can reach a stop it was never homed against.
STILL_SPREAD = 6     # counts. Three reads must agree this closely or the joint is not still, and a
                     # moving joint makes every number after it meaningless.
FOLLOW_OK = 0.60     # fraction of the commanded move the encoder must cover to read as FOLLOWED
FOLLOW_NONE = 0.20   # below this it did not follow at all; between the two is PARTIAL
BAND_MARGIN = 40     # counts kept off each end, the same margin LegMap uses
OWNER_IDLE_S = 20.0  # how long the raw door must have been quiet before this tool calls the bus free


def get(url, timeout=6):
    with _OPENER.open(url, timeout=timeout) as r:
        return json.load(r)


# ---- the two things that touch the world, behind one seam each so the selftest needs neither ------
class Bus:
    """The real bus, through servo-bus-control's raw door at a LOW torque cap."""

    def __init__(self, sid, cap, who):
        import unoq_leg_real as UL
        self.UL = UL
        self.sid = sid
        self.tr = UL.DaemonTransport(cap=cap, who=who, url=DAEMON)
        self.bus = UL.LegBus(self.tr, [sid])

    def pos(self):
        d = self.bus.read_reg(self.sid, 56, 2)
        return None if d is None else (d[0] | (d[1] << 8))

    def goal(self, count):
        self.bus.tr.batch(self.bus.sync(42, [(self.sid, [count & 0xFF, (count >> 8) & 0xFF])]))

    def torque(self, on):
        self.bus.torque(bool(on))

    def torque_off_verified(self):
        return self.bus.torque_off_verified()


def mac_frame(path):
    """One frame from the Mac camera. Returns (path, why). path is None when there is no picture.

    mac_cam.sh exits 3 when the room is too dark to read even with the screen used as a lamp. That
    is not a frame and it is not returned as one.
    """
    if not os.path.exists(MAC_CAM):
        return None, "no mac_cam.sh at %s" % MAC_CAM
    p = subprocess.run(["sh", MAC_CAM, path], capture_output=True, text=True, timeout=120)
    note = (p.stderr or "").strip()
    if p.returncode == 3:
        return None, "STILL DARK after lighting: %s" % note
    if p.returncode != 0 or not os.path.exists(path) or os.path.getsize(path) == 0:
        return None, "mac_cam.sh exited %d: %s" % (p.returncode, note[:200])
    return path, note


def gray(path, w=64, h=36):
    """A tiny grayscale array of a frame, through ffmpeg. None if it cannot be decoded."""
    import numpy as np
    p = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path,
                        "-vf", "scale=%d:%d" % (w, h), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       capture_output=True, timeout=60)
    if p.returncode != 0 or len(p.stdout) != w * h:
        return None
    return np.frombuffer(p.stdout, dtype=np.uint8).reshape(h, w).astype(float)


def frame_change(a, b, cells=4):
    """How much of the picture changed and WHERE, as numbers. Not an identification of anything.

    Returns {mean_abs, max_cell, cell_grid}. `max_cell` names the coarse cell that changed most, so
    a reviewer is told where to look rather than being handed two photographs and good luck.
    """
    import numpy as np
    if a is None or b is None or a.shape != b.shape:
        return None
    d = np.abs(a - b)
    h, w = d.shape
    ch, cw = h // cells, w // cells
    grid = [[round(float(d[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw].mean()), 2)
             for c in range(cells)] for r in range(cells)]
    flat = [(grid[r][c], r, c) for r in range(cells) for c in range(cells)]
    v, r, c = max(flat)
    return {"mean_abs": round(float(d.mean()), 2), "max_cell": {"row": r, "col": c, "mean_abs": v},
            "cell_grid": grid, "cells": cells}


# ---- the guard ------------------------------------------------------------------------------------
def bus_is_free(state, health, me, now=None):
    """(ok, why). Refuses rather than guesses: an unreadable owner is not an absent one."""
    now = time.time() if now is None else now
    if not health:
        return False, "the daemon did not answer /api/health, so who owns the bus is unknown"
    if not health.get("ok"):
        return False, "the daemon reports NOT ok: %s" % (health.get("why") or health.get("last_error"))
    hz = health.get("hz")
    if hz is None:
        return False, "the daemon reports no bus rate, so a stalled bus and a healthy one look alike"
    if hz < 20:
        return False, "the bus is running at %.1f Hz: something is already driving it, or it is stalling" % hz
    raw = (state or {}).get("bus", {}).get("raw")
    if raw is None:
        return False, "/api/state carries no raw-door owner field"
    who, last_t = raw.get("who") or "", raw.get("last_t") or 0
    idle = now - last_t
    if who and who != me and idle < OWNER_IDLE_S:
        return False, ("the raw door belongs to %r, last call %.1f s ago. Only one thing drives this "
                       "bus at a time." % (who, idle))
    return True, ("bus free: %.1f Hz, raw door last used by %r %.0f s ago"
                  % (hz, who or "nobody", idle))


def plan_move(pos, zero, deg, counts_per_rad, band, reg_band, sign=1):
    """Where to drive to, or why not. Clamps into BOTH bands and refuses a move the clamp ate.

    `deg` is in the JOINT's own frame, the same frame `sim/pose.py`, the calibration and the policy
    use, so `sign` has to be applied here. It was not until 2026-10-05, and on the three joints
    whose calibrated sign is -1 (left_hip_pitch 22, right_knee 13, right_ankle 14) a positive --deg
    therefore drove the joint NEGATIVE. The encoder verdicts those runs produced are still true
    about the servo -- it went where it was sent -- and false about the joint, which is exactly the
    confusion the camera column exists to catch and could not, because 6 deg is invisible.

    Returns (target, commanded_counts, why). target None means do not drive.
    """
    if pos is None:
        return None, 0, "the joint's position could not be read"
    if abs(deg) > DEG_MAX:
        return None, 0, "%.1f deg is past the %.1f deg this tool will ask for" % (abs(deg), DEG_MAX)
    if sign not in (1, -1):
        return None, 0, "the joint's calibrated sign is %r, which is neither 1 nor -1" % (sign,)
    step = sign * deg * math.pi / 180.0 * counts_per_rad
    lo, hi = band
    if reg_band:
        lo, hi = max(lo, reg_band[0]), min(hi, reg_band[1])
    lo, hi = lo + BAND_MARGIN, hi - BAND_MARGIN
    if lo >= hi:
        return None, 0, "the joint's bands leave no room once a %d-count margin is kept off each end" % BAND_MARGIN
    want = pos + step
    target = int(round(min(max(want, lo), hi)))
    got = target - pos
    # The clamp may not turn the move round. A joint sitting past its own band gets clamped BACK
    # THROUGH its start, and a +6 deg request then drives -3 deg: the run would record a move that
    # went the other way and call it a follow. Found by the selftest's two-band case, 2026-10-05.
    if got * step < 0:
        return None, int(got), ("the clamp reverses the move: %d counts were asked for and the band "
                                "%d..%d only allows %d, which is the other way" % (int(step), lo, hi, int(got)))
    if abs(got) < abs(step) / 3.0:
        return None, int(got), ("the clamp ate the move: %d counts wanted, %d available inside "
                                "%d..%d" % (int(step), int(got), lo, hi))
    return target, int(got), "target %d, %d counts inside %d..%d" % (target, got, lo, hi)


def verdict_of(commanded, moved):
    """FOLLOWED / PARTIAL / DID NOT FOLLOW, from the encoder alone."""
    if commanded == 0:
        return "CANNOT DETERMINE", "nothing was commanded"
    f = moved / float(commanded)
    if f >= FOLLOW_OK:
        return "FOLLOWED", "the encoder covered %.0f%% of the %d counts commanded" % (100 * f, commanded)
    if f <= FOLLOW_NONE:
        return "DID NOT FOLLOW", ("the encoder covered %.0f%% of the %d counts commanded: this servo "
                                  "did not move this joint" % (100 * f, commanded))
    return "PARTIAL", ("the encoder covered %.0f%% of the %d counts commanded: it moved and did not "
                       "arrive" % (100 * f, commanded))


# ---- one run ---------------------------------------------------------------------------------------
def run(joint, calib, state, health, bus, camera, deg=6.0, settle=1.2, outdir=None,
        me="foreman/microduck-assembly.34.12", sleep=time.sleep, now=time.time, diff=None):
    """One joint, one there-and-back move, two frames, one record. Never raises past the torque-off."""
    c = (calib.get("joints") or {}).get(joint) or {}
    rec = {
        "joint": joint, "servo_id": c.get("id"), "who": me,
        "t": time.strftime("%Y-%m-%d %H:%M:%S %Z", time.localtime(now())),
        "deg_asked": deg, "encoder_verdict": "CANNOT DETERMINE",
        # The camera half NEVER ends a run as a pass. A reviewer closes it.
        "camera_verdict": "PENDING REVIEW",
        "camera_note": "nobody has looked at these frames yet; this program cannot tell which limb "
                       "moved in a photograph and does not guess",
        "frames": [], "refused": None,
    }
    ok, why = bus_is_free(state, health, me, now=now())
    rec["bus_guard"] = why
    if not ok:
        rec["refused"] = why
        return rec
    if c.get("id") is None:
        rec["refused"] = "%s has no servo id in the calibration" % joint
        return rec

    reads = []
    for _ in range(3):
        reads.append(bus.pos())
        sleep(0.05)
    if any(r is None for r in reads):
        rec["refused"] = "the joint did not answer a position read"
        return rec
    spread = max(reads) - min(reads)
    rec["start_reads"], rec["start_spread"] = reads, spread
    if spread > STILL_SPREAD:
        rec["refused"] = ("the joint is not still: three reads spread %d counts, and a joint that is "
                          "already moving makes every number after this meaningless" % spread)
        return rec
    start = reads[-1]

    band = (c.get("hand_range_counts") or [0, 4095])
    lim = ((state.get("bus", {}).get("rows") or [{}]))
    reg_band = None
    for r in state.get("bus", {}).get("rows", []):
        if r.get("id") == c["id"] and r.get("ee"):
            reg_band = (r["ee"].get("min_angle"), r["ee"].get("max_angle"))
    target, commanded, note = plan_move(start, c.get("zero_count"), deg,
                                        calib.get("counts_per_rad"), band, reg_band,
                                        sign=c.get("sign", 1))
    rec.update(start=start, band=list(band), reg_band=list(reg_band) if reg_band else None,
               target=target, commanded_counts=commanded, plan=note,
               sign=c.get("sign", 1), deg_frame="the joint's own calibrated frame, sign applied")
    if target is None:
        rec["refused"] = note
        return rec

    before = os.path.join(outdir, "01-before.jpg") if outdir else None
    if before:
        p, w = camera(before)
        rec["frames"].append({"path": p, "which": "before", "why": w})

    moved = None
    try:
        bus.torque(True)
        bus.goal(target)
        sleep(settle)
        end = bus.pos()
        moved = None if end is None else end - start
        rec["end"] = end
    finally:
        after = os.path.join(outdir, "02-after.jpg") if outdir else None
        if after:
            p, w = camera(after)
            rec["frames"].append({"path": p, "which": "after", "why": w})
        try:
            bus.goal(start)
            sleep(settle)
            rec["returned_to"] = bus.pos()
        except Exception as e:                                     # noqa: BLE001
            rec["return_error"] = repr(e)
        rec["torque_off_verified"] = bool(bus.torque_off_verified())

    if moved is None:
        rec["encoder_verdict"] = "CANNOT DETERMINE"
        rec["encoder_note"] = "the joint did not answer a position read after the move"
    else:
        rec["moved_counts"] = moved
        rec["moved_deg"] = round(moved / calib["counts_per_rad"] * 180.0 / math.pi, 2)
        rec["encoder_verdict"], rec["encoder_note"] = verdict_of(commanded, moved)

    paths = [f["path"] for f in rec["frames"] if f["path"]]
    if diff is not None and len(paths) == 2:
        rec["frame_change"] = diff(paths[0], paths[1])
    elif len(paths) < 2:
        rec["frame_change"] = None
        rec["camera_note"] = ("no usable frame pair: %s. The encoder verdict stands on its own and the "
                              "camera question stays open."
                              % "; ".join(f["why"] or "?" for f in rec["frames"]) or "no camera")
    return rec


def purge(d, why):
    """Delete every frame in a run directory, with the reason recorded beside the record."""
    n = []
    for f in sorted(os.listdir(d)):
        if f.lower().endswith((".jpg", ".jpeg", ".png")):
            os.remove(os.path.join(d, f))
            n.append(f)
    open(os.path.join(d, "PURGED.txt"), "a").write(
        "%s  deleted %s  reason: %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), ", ".join(n), why))
    return n



# What a person can conclude from the frame pair, and nothing else. The program never writes one
# of these: it cannot tell which limb moved in a photograph, which is the whole reason the column
# exists. Measured 2026-10-05: at 6 deg, from where the Mac camera sits, before and after are
# indistinguishable for all 10 joints -- so NOT RESOLVABLE is the common answer, and it is a fact
# about the method, not about the servo.
CAMERA_VERDICTS = ("MOVED", "NOT RESOLVABLE", "WRONG LIMB", "NOTHING MOVED")


def review(d, verdict, saw, who):
    """Record what a person saw in a run's frames, into that run's own result.json.

    Without this the camera verdict stays PENDING REVIEW for ever and the only record of anyone
    having looked is a chat message, which no tool can read and no later agent will find.
    """
    if verdict not in CAMERA_VERDICTS:
        return None, "verdict must be one of %s" % (CAMERA_VERDICTS,)
    if not saw:
        return None, "say what you saw; a verdict with no description is not a review"
    rp = os.path.join(d, "result.json")
    if not os.path.exists(rp):
        return None, "no result.json in %s" % d
    j = json.load(open(rp))
    j["camera_verdict"] = verdict
    j["camera_note"] = saw
    j.setdefault("reviews", []).append(
        {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "who": who, "verdict": verdict, "saw": saw,
         "frames_present": sorted(f for f in os.listdir(d) if f.lower().endswith((".jpg", ".png")))})
    json.dump(j, open(rp, "w"), indent=1)
    return j, None


# ---- selftest ---------------------------------------------------------------------------------------
class FakeBus:
    """A servo that follows a fraction of what it is told, and remembers what was done to it."""

    def __init__(self, start=1000, follow=1.0, dead=False):
        self.p, self.follow, self.dead = start, follow, dead
        self.torqued, self.goals, self.torque_off_calls = [], [], 0

    def pos(self):
        return None if self.dead else self.p

    def goal(self, count):
        self.goals.append(count)
        if not self.dead:
            self.p = int(round(self.p + (count - self.p) * self.follow))

    def torque(self, on):
        self.torqued.append(bool(on))

    def torque_off_verified(self):
        self.torque_off_calls += 1
        return True


CAL = {"counts_per_rad": 651.8986469044033,
       "joints": {"right_knee": {"id": 13, "zero_count": 1248, "hand_range_counts": [150, 2300]},
                  "nameless": {"id": None}}}
ST = {"bus": {"raw": {"who": "", "last_t": 0}, "rows": [{"id": 13, "ee": {"min_angle": 0, "max_angle": 4095}}]}}
HE = {"ok": True, "hz": 49.8}


def selftest():
    fails = []

    total = [0]

    def ck(name, cond, why=""):
        total[0] += 1
        if cond:
            print("  PASS  %s" % name)
        else:
            fails.append(name)
            # str(why): a caller passing a number here is normal (a count, a measurement), and a
            # reporter that raises TypeError on a FAILING check takes the whole selftest down at
            # exactly the moment it has something to say. Measured 2026-10-05, breaking a guard on
            # purpose crashed this line instead of printing the failure.
            print("  FAIL  %s%s" % (name, (" -- " + str(why)) if why != "" else ""))

    cam_calls = []

    def cam(path):
        cam_calls.append(path)
        return path, ""

    nosleep = lambda s: None
    T = lambda: 1791172000.0

    b = FakeBus(follow=1.0)
    r = run("right_knee", CAL, ST, HE, b, cam, deg=6.0, outdir="/tmp/x", sleep=nosleep, now=T)
    ck("a servo that follows reads FOLLOWED", r["encoder_verdict"] == "FOLLOWED", r["encoder_verdict"])
    ck("the camera verdict is PENDING REVIEW even on a clean run",
       r["camera_verdict"] == "PENDING REVIEW", r["camera_verdict"])
    ck("it went there and came back", b.goals[-1] == r["start"], str(b.goals))
    ck("torque was verified off at the end", r["torque_off_verified"] and b.torque_off_calls >= 1)
    ck("two frames were asked for", len(cam_calls) == 2, str(cam_calls))

    b = FakeBus(follow=0.0)
    r = run("right_knee", CAL, ST, HE, b, cam, deg=6.0, sleep=nosleep, now=T)
    ck("a servo that does not move reads DID NOT FOLLOW",
       r["encoder_verdict"] == "DID NOT FOLLOW", r["encoder_verdict"])
    ck("torque still went off after a failure", r["torque_off_verified"])

    b = FakeBus(follow=0.4)
    r = run("right_knee", CAL, ST, HE, b, cam, deg=6.0, sleep=nosleep, now=T)
    ck("a partial follow is PARTIAL, not a pass", r["encoder_verdict"] == "PARTIAL", r["encoder_verdict"])

    owned = {"bus": {"raw": {"who": "huey_alive", "last_t": T() - 2}, "rows": ST["bus"]["rows"]}}
    b = FakeBus()
    r = run("right_knee", CAL, owned, HE, b, cam, deg=6.0, sleep=nosleep, now=T)
    ck("REFUSES while another owner is on the raw door", r["refused"] and "huey_alive" in r["refused"])
    ck("and drives nothing when it refuses", not b.goals and not b.torqued, str(b.goals))

    stale = {"bus": {"raw": {"who": "huey_alive", "last_t": T() - 600}, "rows": ST["bus"]["rows"]}}
    r = run("right_knee", CAL, stale, HE, FakeBus(), cam, deg=6.0, sleep=nosleep, now=T)
    ck("NEGATIVE CONTROL: an owner idle for 10 minutes does not block it", r["refused"] is None,
       str(r["refused"]))

    r = run("right_knee", CAL, ST, {"ok": True, "hz": 4.0}, FakeBus(), cam, sleep=nosleep, now=T)
    ck("REFUSES on a stalling bus", r["refused"] and "4.0 Hz" in r["refused"], str(r["refused"]))
    r = run("right_knee", CAL, ST, None, FakeBus(), cam, sleep=nosleep, now=T)
    ck("an unreadable daemon is a refusal, not a free bus", r["refused"] is not None)

    class Jitter(FakeBus):
        def pos(self):
            self.p += 50
            return self.p
    b = Jitter()
    r = run("right_knee", CAL, ST, HE, b, cam, sleep=nosleep, now=T)
    ck("REFUSES a joint that is not still", r["refused"] and "not still" in r["refused"])
    ck("and drives nothing then either", not b.goals)

    r = run("right_knee", CAL, ST, HE, FakeBus(dead=True), cam, sleep=nosleep, now=T)
    ck("a silent servo is a refusal, never a zero", r["refused"] and "did not answer" in r["refused"])

    r = run("nameless", CAL, ST, HE, FakeBus(), cam, sleep=nosleep, now=T)
    ck("a joint with no servo id is refused by name", r["refused"] and "no servo id" in r["refused"])

    r = run("right_knee", CAL, ST, HE, FakeBus(), cam, deg=40.0, sleep=nosleep, now=T)
    ck("REFUSES a step past the %.0f deg ceiling" % DEG_MAX, r["refused"] and "past the" in r["refused"])

    # The clamp: a joint already at its high stop has nowhere to go and must say so, not drive 2 counts.
    tight = {"counts_per_rad": CAL["counts_per_rad"],
             "joints": {"right_knee": {"id": 13, "zero_count": 1000, "hand_range_counts": [900, 1050]}}}
    r = run("right_knee", tight, ST, HE, FakeBus(start=1005), cam, deg=6.0, sleep=nosleep, now=T)
    ck("REFUSES when the band clamp eats the move", r["refused"] and "clamp ate" in r["refused"],
       str(r.get("refused")))

    t, got, why = plan_move(1000, 1248, 6.0, CAL["counts_per_rad"], [150, 2300], [0, 4095])
    ck("a 6 deg step is 68 counts", got == 68, str(got))
    t2, _, _ = plan_move(1000, 1248, -6.0, CAL["counts_per_rad"], [150, 2300], [0, 4095])
    ck("the step is signed", t2 < 1000 < t, "%r %r" % (t2, t))
    t3, _, w3 = plan_move(1000, 1248, 6.0, CAL["counts_per_rad"], [150, 2300], [0, 1010])
    ck("the tighter of the two bands wins, and the clamp never reverses the move",
       t3 is None and "reverses the move" in w3, "%r %s" % (t3, w3))
    # The sign is the joint's own, and a sign of -1 has to turn the move round. Without this the
    # tool silently drove three of Huey's ten joints backwards for a whole session.
    tp, _, _ = plan_move(1000, 1248, 6.0, CAL["counts_per_rad"], [150, 2300], [0, 4095], sign=1)
    tn, _, _ = plan_move(1000, 1248, 6.0, CAL["counts_per_rad"], [150, 2300], [0, 4095], sign=-1)
    ck("a positive ask on a sign +1 joint drives up", tp is not None and tp > 1000, tp)
    ck("the SAME ask on a sign -1 joint drives down", tn is not None and tn < 1000, tn)
    ck("the two are mirror images about the start", tp is not None and tn is not None
       and abs((tp - 1000) + (tn - 1000)) <= 1, (tp, tn))
    tb, _, wb = plan_move(1000, 1248, 6.0, CAL["counts_per_rad"], [150, 2300], [0, 4095], sign=0)
    ck("a sign that is neither 1 nor -1 is refused, not guessed", tb is None and "sign" in wb, wb)
    t4, _, w4 = plan_move(1000, 1248, 6.0, CAL["counts_per_rad"], [150, 2300], [0, 1050])
    ck("a clamp that leaves under a third of the step is refused as eaten",
       t4 is None and "clamp ate" in w4, "%r %s" % (t4, w4))

    ck("a frame pair that could not be decoded is None, not a zero change",
       frame_change(None, None) is None)
    try:
        import numpy as np
        a = np.zeros((36, 64))
        bimg = np.zeros((36, 64))
        bimg[0:9, 0:16] = 255
        fc = frame_change(a, bimg)
        ck("frame_change names the cell that changed",
           fc["max_cell"] == {"row": 0, "col": 0, "mean_abs": 255.0}, str(fc["max_cell"]))
        ck("frame_change measures the whole-frame change", abs(fc["mean_abs"] - 255 / 16.0) < 0.1,
           str(fc["mean_abs"]))
    except ImportError:
        ck("numpy present for frame_change", False, "numpy is not installed")

    # --review: a person's verdict must reach the record, and a bad one must not.
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        json.dump({"joint": "right_knee", "camera_verdict": "PENDING REVIEW"},
                  open(os.path.join(td, "result.json"), "w"))
        open(os.path.join(td, "01-before.jpg"), "w").write("x")
        j, err = review(td, "NOT A VERDICT", "something", "me")
        ck("review refuses a verdict off the list", j is None and "must be one of" in (err or ""), str(err))
        j, err = review(td, "MOVED", "", "me")
        ck("review refuses a verdict with no description", j is None and "not a review" in (err or ""), str(err))
        j, err = review(td, "NOT RESOLVABLE", "before and after look identical", "foreman/x")
        ck("review writes the verdict", err is None and j["camera_verdict"] == "NOT RESOLVABLE", str(err))
        ck("review keeps what was seen", j["camera_note"] == "before and after look identical")
        ck("review records who and when", j["reviews"][0]["who"] == "foreman/x" and j["reviews"][0]["t"])
        ck("review records which frames were there",
           j["reviews"][0]["frames_present"] == ["01-before.jpg"], str(j["reviews"][0]["frames_present"]))
        j2, _ = review(td, "MOVED", "the right knee visibly bent", "foreman/y")
        ck("a second review appends, never overwrites", len(j2["reviews"]) == 2, len(j2["reviews"]))
        ck("the latest review is the verdict", j2["camera_verdict"] == "MOVED")
        ck("it survives a reload", json.load(open(os.path.join(td, "result.json")))["camera_verdict"] == "MOVED")
        j3, err3 = review(os.path.join(td, "nope"), "MOVED", "x", "me")
        ck("review refuses a directory with no result", j3 is None and "no result.json" in (err3 or ""), str(err3))

    print("\n%d of %d checks pass" % (total[0] - len(fails), total[0]))
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--joint", help="a joint name from sim/unoq_leg_calib.json")
    ap.add_argument("--deg", type=float, default=6.0)
    ap.add_argument("--cap", type=int, default=150, help="torque limit, never above %d" % CAP_MAX)
    ap.add_argument("--settle", type=float, default=1.2)
    ap.add_argument("--dry-run", action="store_true", help="print the plan, drive nothing")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--review", help="a run directory whose frames a PERSON has now looked at")
    ap.add_argument("--verdict", help="one of %s, for --review" % (CAMERA_VERDICTS,))
    ap.add_argument("--saw", default="", help="what you actually saw in the frames, for --review")
    ap.add_argument("--purge", help="a run directory whose frames to delete")
    ap.add_argument("--why", default="", help="the reason for --purge, recorded")
    ap.add_argument("--me", default="foreman/microduck-assembly.34.12")
    a = ap.parse_args()

    if a.selftest:
        return selftest()
    if a.review:
        j, err = review(a.review, a.verdict, a.saw, a.me)
        if err:
            print("REFUSED: %s" % err)
            return 3
        print("%s camera_verdict -> %s" % (j["joint"], j["camera_verdict"]))
        return 0
    if a.purge:
        if not a.why:
            print("REFUSED: --purge needs --why, because a deleted frame with no reason is a gap")
            return 3
        print("deleted: %s" % ", ".join(purge(a.purge, a.why)))
        return 0
    if not a.joint:
        print("REFUSED: name a joint with --joint, or run --selftest")
        return 3
    if a.cap > CAP_MAX:
        print("REFUSED: --cap %d is above the %d ceiling this tool keeps" % (a.cap, CAP_MAX))
        return 3

    calib = json.load(open(os.path.join(HERE, "unoq_leg_calib.json")))
    try:
        state, health = get(DAEMON + "/api/state"), get(DAEMON + "/api/health")
    except Exception as e:                                         # noqa: BLE001
        print("CANNOT DETERMINE: the daemon at %s did not answer: %r" % (DAEMON, e))
        return 2

    ok, why = bus_is_free(state, health, a.me)
    print("bus guard: %s" % why)
    if a.dry_run:
        c = calib["joints"].get(a.joint) or {}
        print(json.dumps({"joint": a.joint, "servo_id": c.get("id"), "deg": a.deg, "cap": a.cap,
                          "band": c.get("hand_range_counts"), "bus_free": ok, "why": why}, indent=1))
        return 0 if ok else 3
    if not ok:
        print("REFUSED: %s" % why)
        return 3

    stamp = time.strftime("%Y%m%d-%H%M") + "-" + a.joint
    outdir = os.path.join(OUT, stamp)
    os.makedirs(outdir, exist_ok=True)
    bus = Bus(calib["joints"][a.joint]["id"], a.cap, a.me)
    rec = run(a.joint, calib, state, health, bus, mac_frame, deg=a.deg, settle=a.settle,
              outdir=outdir, me=a.me,
              diff=lambda p, q: frame_change(gray(p), gray(q)))
    rec["dir"] = os.path.relpath(outdir, ROOT)
    open(os.path.join(outdir, "result.json"), "w").write(json.dumps(rec, indent=1) + "\n")
    os.makedirs(OUT, exist_ok=True)
    open(LEDGER, "a").write(json.dumps(rec) + "\n")
    print(json.dumps(rec, indent=1))
    print("\nLOOK AT EVERY FRAME IN %s. Delete any with a person in it:" % rec["dir"])
    print("  python3 sim/joint_solo.py --purge %s --why \"...\"" % rec["dir"])
    if rec.get("refused"):
        return 3
    return {"FOLLOWED": 0, "PARTIAL": 1, "DID NOT FOLLOW": 1}.get(rec["encoder_verdict"], 2)


if __name__ == "__main__":
    sys.exit(main())
