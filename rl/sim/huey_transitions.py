#!/Applications/FreeCAD.app/Contents/Resources/bin/python
"""huey_transitions.py: every pet state into every other state, physically, in the kitchen sim (goal 327).

Leif 2026-10-05 14:05: "we want to see the transitions between all of them because if we can't transition between
the states it's useless ... walking around and fucking around and then switching to being sleepy and how does the
transitions work? ... Why doesn't it work like the official? Walk from Pollen Robotics. Use the official trained
neural networks if you can."

What runs: Huey's own brain (pet/brain/engine.py) PINNED to one state at a time. The brain's own act() makes the
intent for that state, as on the robot; only its choice of state is taken over. The intent goes through the
Arbiter (pet/duck/intent.py) to Pollen's networks at 50 Hz (sim/huey_clips.py Sim.step: walk network, and the
sit-stand network for any sitting posture). Nothing is teleported: each pair starts standing, spends A_S seconds in
state A, then switches to B and runs B_S seconds, all one continuous physics run.

Walkers (--walker):
  velstand  Pollen's DEFAULT walk since v5 (huggingface.co/pollen-robotics/microduck-policies manifest: "walking gait
            that also stands still at zero command"), Apache-2.0. The official one.
  alpha     BEST_alpha_walking.onnx, the older walk huey_day.py used until today.

    $PY sim/huey_transitions.py --matrix [--walker velstand|alpha]   # 72 pairs, writes out/sim/huey/transitions/
    $PY sim/huey_transitions.py --speeds                             # slowest vx each walker really walks at
    $PY sim/huey_transitions.py --tour [--render]                    # one continuous run through every state + video
"""
import argparse
import gc
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402
import huey_day as hd  # noqa: E402
import huey_clips as hc  # noqa: E402
from common import CTRL_DT  # noqa: E402

OUT = os.path.join(hd.ROOT, "out", "sim", "huey", "transitions")

# One ONNX session per file for the whole run. Every Kitchen loads its own, and the 72-pair matrix built 72 kitchens
# with 3 sessions each and freed none: svc-mem-guard killed it at 2.58 GB (14:29, 2026-10-05). The policies are
# stateless (the last action lives in the Runner), so sharing a session changes no number.
_POLICIES = {}
_Policy = hc.Policy


def _cached_policy(path, strict=True):
    if (path, strict) not in _POLICIES:
        _POLICIES[(path, strict)] = _Policy(path, strict)
    return _POLICIES[(path, strict)]


hc.Policy = _cached_policy


def _free(k):
    """drop a finished kitchen: its brain closures point back at it, so only the cycle collector frees it."""
    k.brain.go = k.brain.choose = None
    k.rec.clear()
    gc.collect()
WALKERS = {"velstand": "velstand.onnx", "alpha": "BEST_alpha_walking.onnx"}

# the states, as the brain names them, and what a person would call them
STATES = [("idle", "standing"), ("explore", "walking"), ("zoomies", "zoomies"), ("roll", "spinning"),
          ("beg", "begging"), ("petted", "being petted"), ("dock", "sitting"), ("sleep", "sleepy, lying down"),
          ("wake", "getting up")]
LABEL = dict(STATES)
SITTING = {"dock", "sleep"}          # act() asks for posture "sit"
MOVING = {"explore": "travel", "zoomies": "travel", "roll": "turn", "beg": "any"}
A_S, B_S = 5.0, 8.0                  # getting up takes 3 s + 1 s unwind before a move can start
SETTLE_S = 0.5                       # a condition must hold this long to count as reached


class Pinned(hd.Kitchen):
    """the kitchen with the brain's choice of state taken over; everything else is the brain's own."""

    # open floor 2 m in front of the kitchen: in the kitchen itself beg -> explore walked into the food bowl,
    # 5 cm tall, under the ToF ray at 6 cm (a world finding, not a transition one)
    def __init__(self, walker="velstand", soc=0.15, x=0.4, y=-2.0, yaw=-math.pi / 2):
        super().__init__("transitions", hd.hm(15), soc=soc, bat_speed=0.0)
        self.pol["walking"] = _cached_policy(os.path.join(common.POLICY_DIR, WALKERS[walker]))
        self.walker = walker
        self.pin = None
        b = self.brain
        go0 = b.go

        def go(state, s, why):
            # the pinned state, and the brain's own ToF dodge (it returns to the pinned state by itself)
            if self.pin is None or state in (self.pin, "avoid") or (b.state == "avoid" and state == self.pin):
                go0(state, s, why)
                if state == "explore" and self.pin == "explore":
                    b.sub.update(leg_end=1e9, wz=0.0, pause=False)     # walk, do not stop to look around
        b.go = go
        b.choose = lambda s: go(self.pin, s, "pinned") if self.pin and b.state not in (self.pin, "avoid") else None
        self.set_huey(x, y, yaw)
        self.hand_far()

    def hand_far(self):
        self.place("hand", [4, -4, 1.0])

    def hand_on_head(self):
        """petted: the person's hand rests on Huey's head (a mocap body, so contact is real). While Huey is still
        getting up the person waits with the hand away: a fixed hand in the way of a rising head pushed Huey over
        backwards (sleep -> petted, 127 deg; still 99 deg with the hand 15 cm up, the fingers hang below the palm,
        2026-10-05)."""
        p = self.data.xpos[self.head_bid]
        if self.mode == "walking" and self.t - getattr(self, "walk_from_t", -9.0) > 1.5:
            self.place("hand", [p[0], p[1], p[2] + 0.06])
        else:
            self.hand_far()

    def set_pin(self, state):
        self.pin = state
        self.brain.choose(self._senses_stub())

    def _senses_stub(self):
        return hd.Senses(t=self.t, clock=self.clock, battery=self.bat.soc, charging=False)

    def run_for(self, seconds, caption=None):
        n = int(round(seconds / CTRL_DT))
        for _ in range(n):
            if self.pin == "petted":
                self.hand_on_head()
            self.tick()
            if caption is not None:
                self.caption = caption
                self.rec[-1]["caption"] = caption
            if not np.isfinite(self.data.qpos).all():
                raise RuntimeError("NaN at t=%.2f" % self.t)


def tilt_deg(r):
    return math.degrees(max(abs(r["roll"]), abs(r["pitch"])))


def yaw_of(q, ra):
    w, x, y, z = q[ra + 3:ra + 7]
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def judge(k, i0, b, z_stand, z_sit):
    """did state b take hold after the switch at rec index i0? -> dict of measurements and a verdict."""
    rec = k.rec[i0:]
    ra = k.run.root_qadr
    fell = any(tilt_deg(r) > 60 or (r["z"] < 0.06 and r["mode"] == "walking") for r in rec)
    hold = int(SETTLE_S / CTRL_DT)

    def ok(j):
        r = rec[j]
        if b in SITTING:
            return r["mode"] == "sitstand" and r["sit"] == 1 and r["z"] < 0.5 * (z_stand + z_sit)
        return r["mode"] == "walking" and r["z"] > 0.5 * (z_stand + z_sit)
    reached = None
    run = 0
    for j in range(len(rec)):
        run = run + 1 if ok(j) else 0
        if run >= hold:
            reached = round((j - hold + 1) * CTRL_DT, 2)
            break
    # motion over the last 2 s of B
    tail = rec[-int(2.0 / CTRL_DT):]
    p0, p1 = tail[0]["qpos"][ra:ra + 2], tail[-1]["qpos"][ra:ra + 2]
    travel = float(np.hypot(*(p1 - p0)))
    yaws = np.unwrap([yaw_of(r["qpos"], ra) for r in tail])
    turn = float(abs(yaws[-1] - yaws[0]))
    moved = None
    if b in MOVING:
        need = MOVING[b]
        moved = (travel > 0.08) if need == "travel" else (turn > 0.8) if need == "turn" else (travel > 0.08 or turn > 0.8)
    states = {r["state"] for r in rec}
    verdict = "PASS" if (not fell and reached is not None and moved is not False) else "FAIL"
    why = [] if verdict == "PASS" else (["fell"] if fell else []) + (["never reached %s" % ("sitting" if b in SITTING else "standing")]
                                                                   if reached is None else []) + (["did not move"] if moved is False else [])
    return {"verdict": verdict, "why": why, "fell": fell, "reached_s": reached,
            "max_tilt_deg": round(max(tilt_deg(r) for r in rec), 1),
            "z_end_m": round(rec[-1]["z"], 4), "travel_last2s_m": round(travel, 3), "turn_last2s_rad": round(turn, 2),
            "brain_states": sorted(states)}


def references(walker):
    """standing and sitting trunk heights for this walker, measured, not assumed."""
    k = Pinned(walker)
    k.set_pin("idle")
    k.run_for(4.0)
    z_stand = float(np.median([r["z"] for r in k.rec[-50:]]))
    k.set_pin("dock")
    k.run_for(5.0)
    z_sit = float(np.median([r["z"] for r in k.rec[-50:]]))
    return z_stand, z_sit


def matrix(walker):
    os.makedirs(OUT, exist_ok=True)
    z_stand, z_sit = references(walker)
    print("walker %s: stand z %.4f m, sit z %.4f m" % (walker, z_stand, z_sit), flush=True)
    if z_stand - z_sit < 0.01:
        raise SystemExit("REFUSED: sitting and standing heights differ by %.1f mm; the judge could not tell them apart"
                         % (1000 * (z_stand - z_sit)))
    rows = []
    t0 = time.time()
    for a, _ in STATES:
        for b, _ in STATES:
            if a == b:
                continue
            k = Pinned(walker)
            k.set_pin(a)
            k.run_for(A_S)
            pre = judge(k, 0, a, z_stand, z_sit)          # was A itself reached before the switch?
            i0 = len(k.rec)
            k.set_pin(b)
            if b != "petted":
                k.hand_far()
            k.run_for(B_S)
            j = judge(k, i0, b, z_stand, z_sit)
            j.update({"from": a, "to": b, "from_reached": pre["verdict"] == "PASS" or (a in MOVING and not pre["fell"]
                                                                                      and pre["reached_s"] is not None)})
            rows.append(j)
            _free(k)
            print("%-8s -> %-8s %s %s reach %s s tilt %.0f" % (a, b, j["verdict"], ",".join(j["why"]), j["reached_s"],
                                                              j["max_tilt_deg"]), flush=True)
    res = {"walker": walker, "policy": WALKERS[walker], "sitstand": hc.POLICY_FILES["sitstand"],
           "z_stand_m": round(z_stand, 4), "z_sit_m": round(z_sit, 4), "a_s": A_S, "b_s": B_S, "settle_s": SETTLE_S,
           "states": STATES, "pass": sum(r["verdict"] == "PASS" for r in rows), "pairs": len(rows),
           "wall_s": round(time.time() - t0, 1), "rows": rows, "made_by": "sim/huey_transitions.py --matrix"}
    json.dump(res, open(os.path.join(OUT, "matrix_%s.json" % walker), "w"), indent=1)
    print("walker %s: %d/%d pairs PASS in %.0f s" % (walker, res["pass"], res["pairs"], res["wall_s"]), flush=True)
    return res


def speeds():
    """slowest forward command each walker turns into real walking (the old walk ignored 0.22 m/s, 2026-10-05)."""
    out = {}
    for w in WALKERS:
        rows = []
        for vx in (0.05, 0.10, 0.15, 0.20, 0.22, 0.23, 0.25):
            k = Pinned(w)
            k.set_pin("idle")
            k.run_for(2.0)
            ra = k.run.root_qadr
            p0 = k.data.qpos[ra:ra + 2].copy()
            k.pin = None
            for _ in range(int(6.0 / CTRL_DT)):
                k.send({"source": "hand", "vx": vx, "posture": "walk"})
                k.step()
            v = float(np.hypot(*(k.data.qpos[ra:ra + 2] - p0))) / 6.0
            rows.append({"vx_cmd": vx, "v_measured": round(v, 3), "fell": any(tilt_deg(r) > 60 for r in k.rec)})
            _free(k)
            print(w, rows[-1], flush=True)
        out[w] = rows
    os.makedirs(OUT, exist_ok=True)
    json.dump({"made_by": "sim/huey_transitions.py --speeds", "seconds": 6.0, "walkers": out},
              open(os.path.join(OUT, "speeds.json"), "w"), indent=1)
    return out


# the tour: one continuous run, every state once, each change labelled
TOUR = [("sleep", 6.0), ("wake", 5.0), ("idle", 4.0), ("explore", 7.0), ("zoomies", 7.0), ("roll", 5.0),
        ("idle", 3.0), ("petted", 6.0), ("dock", 6.0), ("explore", 5.0), ("sleep", 7.0), ("wake", 5.0), ("beg", 9.0)]


def tour(walker):
    os.makedirs(OUT, exist_ok=True)
    k = Pinned(walker, x=0.2, y=0.1, yaw=math.pi)
    k.sit_huey_now()
    prev = None
    marks = []
    for st, s in TOUR:
        cap = ("%s  >  %s" % (LABEL[prev], LABEL[st])) if prev else LABEL[st]
        marks.append((round(k.t, 2), prev, st))
        k.set_pin(st)
        if st != "petted":
            k.hand_far()
        k.run_for(s, caption=cap)
        prev = st
    zs = [r["z"] for r in k.rec]
    summ = {"key": "tour", "walker": walker, "policy": WALKERS[walker], "seconds": round(k.t, 2),
            "marks": marks, "max_tilt_deg": round(max(tilt_deg(r) for r in k.rec), 1),
            "fell": any(tilt_deg(r) > 60 or (r["z"] < 0.06 and r["mode"] == "walking") for r in k.rec),
            "trunk_z_min_m": round(min(zs), 4), "behaviour_log": k.brain.events,
            "sounds": [(t, c) for t, c, _ in k.sounds], "made_by": "sim/huey_transitions.py --tour"}
    np.savez_compressed(os.path.join(OUT, "tour_traj.npz"),
                        t=np.array([r["t"] for r in k.rec]), qpos=np.array([r["qpos"] for r in k.rec]),
                        mocap=np.array([r["mocap"] for r in k.rec]), mquat=np.array([r["mquat"] for r in k.rec]),
                        meta=json.dumps({"rec": [{x: r[x] for x in ("face", "caption", "state", "level", "needs", "battery",
                                                                      "charging", "clock", "touch")} for r in k.rec],
                                         "sounds": k.sounds, "summary": summ}))
    json.dump(summ, open(os.path.join(OUT, "tour_summary.json"), "w"), indent=1)
    print(json.dumps({x: summ[x] for x in ("seconds", "max_tilt_deg", "fell", "trunk_z_min_m")}), flush=True)
    return summ


def report():
    """print the matrix of every walker that has one, as markdown, from the JSON the runs wrote (no simulation)."""
    for w in WALKERS:
        f = os.path.join(OUT, "matrix_%s.json" % w)
        if not os.path.exists(f):
            print("\n%s: no matrix on disk (run --matrix --walker %s)" % (w, w))
            continue
        d = json.load(open(f))
        cell = {(r["from"], r["to"]): r for r in d["rows"]}
        names = [n for n, _ in d["states"]]
        print("\n**%s** (%s): %d/%d pairs PASS, %d s A then %d s B, run took %.0f s wall\n"
              % (w, os.path.basename(d["policy"]), d["pass"], d["pairs"], d["a_s"], d["b_s"], d["wall_s"]))
        print("| from \\ to | " + " | ".join(names) + " |")
        print("|---" * (len(names) + 1) + "|")
        for a in names:
            row = []
            for b in names:
                r = cell.get((a, b))
                row.append("" if r is None else "ok" if r["verdict"] == "PASS" else "**%s**" % ",".join(r["why"]) or r["verdict"])
            print("| %s | %s |" % (a, " | ".join(row)))
        bad = [r for r in d["rows"] if r["verdict"] != "PASS"]
        for r in bad:
            print("- %s > %s: %s, tilt %.0f deg, reached %s" % (r["from"], r["to"], r["verdict"], r["max_tilt_deg"],
                                                               r["reached_s"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true", help="markdown matrix from the JSON on disk, no sim")
    ap.add_argument("--matrix", action="store_true")
    ap.add_argument("--speeds", action="store_true")
    ap.add_argument("--tour", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--walker", default="velstand", choices=list(WALKERS))
    ap.add_argument("--title", help="title bar text for --render (the public cut names no outside project)")
    a = ap.parse_args()
    if a.report:
        report()
    if a.speeds:
        speeds()
    if a.matrix:
        matrix(a.walker)
    if a.tour:
        tour(a.walker)
    if a.render:
        hd.OUT = OUT
        title = a.title or ("Huey: every move into the next, %s walk" % ("Pollen's official" if a.walker == "velstand"
                                                                          else "old"))
        hd.SCENES["tour"] = (title, None, 0, 0, 0, None)
        r = hd.render("tour", ("16x9",), 25)
        json.dump(r, open(os.path.join(OUT, "tour_render.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
