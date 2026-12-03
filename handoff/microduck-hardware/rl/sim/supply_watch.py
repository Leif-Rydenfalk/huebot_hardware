#!/usr/bin/env python3
"""Watch for the supply changing under Huey, without anyone having to tell us.

Huey's blocker on 2026-10-05 is a brown-out: asking for real work drops the rail to 4.6 V and eight
of ten servos stop answering. Leif has been asked to raise the supply limit or move him to his own
battery. Nobody will announce it. This polls for it.

The measurement is a ONE-LEG LOAD PROBE at cap 500 -- the same shape as `halfleg1` this morning,
which read 5.15 V. An idle read is worthless here: unloaded the rail sits at 6.4 V whatever the
supply is doing, so a watcher that reads volts without commanding work would fire on the first
poll. The leg has to pull.

    python3 sim/supply_watch.py --selftest       # 0 servos touched
    python3 sim/supply_watch.py --probe          # one probe, prints a verdict, leaves torque off
    python3 sim/supply_watch.py --watch --every 600 --max 18     # until it changes, or 3 hours

Three verdicts and CHANGED is the only one that stops the watch:

    CHANGED           every driven joint answered AND the loaded rail held at --threshold or above
    UNCHANGED         every driven joint answered and the rail sagged below it
    CANNOT DETERMINE  a joint went silent, the bus was held by someone else, or a guard refused

Between probes the leg is LIMP -- every probe ends in `pose.py --release`, so nothing is held
against gravity for ten minutes at a time.

Signed foreman/microduck-assembly.34.9.
"""
import argparse
import json
import os
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# One leg. Five joints, enough to pull the rail down the way a real move does, few enough that a
# brown-out here is a supply result and not fourteen servos fighting each other.
LEGS = {"left":  ["left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle"],
        "right": ["right_hip_yaw", "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle"]}
LEG = LEGS["left"]            # the watch probes the left leg, because the 5.15 V baseline is the left
PROBE_DEG = 20.0
PROBE_CAP = 500               # the cap this morning's 5.15 V reading was taken at; do not raise it
PROBE_HOLD = 3.0
SAMPLE_EVERY = 0.4

THRESHOLD_V = 6.0             # "when it holds at 6.0 V or above, the supply has changed"
# Heat. The hard stop is 55 C. These two numbers are the margin under it, and they REFUSE rather
# than record: the first version of this file put hot servos in a list and probed anyway, and
# left_hip_pitch -- which sits saturated at the cap for the whole hold and rails its own current
# register -- reached 51 C on poll 1. A guard that writes a number down is not a guard.
HOT_C = 50                    # do not START a probe with any leg servo this warm; wait instead
STOP_C = 53                   # end the watch entirely; nothing is worth the last two degrees
COOL_C = 45                   # and do not resume until everything is back under this
OVER_VOLT = 8.4               # refuse outright, and say so loudly
LOG = os.path.join(ROOT, "out", "supply-watch", "probes.jsonl")
LEG_IDS = [11, 13, 14, 21, 22, 23, 24, 112, 120, 121]
TEMP_REG = 63                 # vendor table decimal row 63: present temperature, 1 byte, deg C


def pose_cmd(cap=PROBE_CAP, deg=PROBE_DEG, hold=PROBE_HOLD, leg=None):
    """The exact argv of one probe. A function so the selftest can read it without running it."""
    sets = ",".join("%s=%g" % (j, deg) for j in (leg or LEG))
    return [sys.executable, os.path.join("sim", "pose.py"), "--i-have-the-bus",
            "--set", sets, "--cap", str(cap), "--ramp", "2",
            "--hold", str(hold), "--sample-every", str(SAMPLE_EVERY), "--release"]


def parse(out):
    """Every JSON object pose.py printed, in order. Non-JSON lines (bus-stall notes) are kept
    separately rather than dropped, because a probe that stalled is a probe that measured a stall."""
    objs, notes = [], []
    for line in (out or "").splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                objs.append(json.loads(line))
                continue
            except ValueError:
                pass
        if line:
            notes.append(line[:200])
    return objs, notes


def score(objs, notes=(), threshold=THRESHOLD_V, driven=None):
    """Turn one probe's output into a verdict. Pure: the selftest drives it with canned rows.

    The rail figure is the MINIMUM volt across the driven servos on each sample, then the median
    over samples. Minimum because a brown-out starves one servo first, median because a single tick
    catches the sag at an arbitrary moment.
    """
    driven = set(driven or LEG)
    samples = [o for o in objs if o.get("what") in ("sample", "reached", "held")]
    if not samples:
        return {"verdict": "CANNOT DETERMINE", "why": "pose.py printed no read-back at all",
                "notes": list(notes)}
    mins, silent, hot, over = [], set(), [], []
    # Register 69 is the motor's WINDING current, sampled during the PWM on-phase -- NOT what the
    # servo draws from the supply. Measured 2026-10-05: summed raw, four joints read above the
    # HD-1910's own stall current (left_hip_pitch 2.51x), and a servo cannot pull 2.5x its stall
    # current from a supply. Register 60 is defined by the vendor as the PWM duty cycle
    # (当前控制输出驱动电机的电压占空比), so  supply = duty x winding.  Both are reported, named.
    per = {}          # joint -> list of winding mA
    per_sup = {}      # joint -> list of supply mA (winding x duty)
    loads = {}        # joint -> list of |load|
    draw_sum = []     # the leg's WINDING sum on each sample
    sup_sum = []      # the leg's SUPPLY sum on each sample
    no_duty = set()   # a joint that gave a current but no load, so its duty is unknown
    suspect = set()
    for s in samples:
        vs, tot, tot_sup, sample_ok = [], [], [], True
        for r in s.get("where", []):
            if r.get("joint") not in driven:
                continue
            if r.get("volt") is None:
                silent.add(r.get("joint"))
                continue
            vs.append(r["volt"])
            if r.get("mA") is not None:
                per.setdefault(r["joint"], []).append(r["mA"])
                tot.append(r["mA"])
                if r.get("mA_suspect"):
                    suspect.add(r["joint"])
                if r.get("load") is None:
                    # No duty, no conversion. The sample's supply total is unknowable, and a
                    # missing term is not a zero term.
                    no_duty.add(r["joint"])
                    sample_ok = False
                else:
                    sup = r["mA"] * abs(r["load"]) / 1000.0
                    per_sup.setdefault(r["joint"], []).append(round(sup, 1))
                    tot_sup.append(sup)
            if r.get("load") is not None:
                loads.setdefault(r["joint"], []).append(abs(r["load"]))
            if r.get("temp") is not None and r["temp"] >= HOT_C:
                hot.append((r["joint"], r["temp"]))
            if r["volt"] >= OVER_VOLT:
                over.append((r["joint"], r["volt"]))
        if vs:
            mins.append(min(vs))
        if tot:
            draw_sum.append(sum(tot))
        if tot_sup and sample_ok:
            sup_sum.append(sum(tot_sup))
    if over:
        return {"verdict": "CANNOT DETERMINE", "why": "OVER-VOLTAGE %s -- stop and tell a person"
                % over, "over_volt": over, "notes": list(notes)}
    if not mins:
        return {"verdict": "CANNOT DETERMINE",
                "why": "not one driven joint reported a voltage; all %d went silent" % len(driven),
                "silent": sorted(silent), "notes": list(notes)}
    rail = statistics.median(mins)
    # What each motor pulls, and what the leg pulls together. Peak and median per servo, because a
    # mean over a move that starts and stops says nothing about either end of it.
    amps = {j: {"peak_winding_mA": max(v), "median_winding_mA": round(statistics.median(v), 1),
                "n": len(v)}
            for j, v in sorted(per.items())}
    for j, v in per_sup.items():
        if j in amps:
            amps[j]["peak_supply_mA"] = max(v)
            amps[j]["median_supply_mA"] = round(statistics.median(v), 1)
    for j, v in loads.items():
        if j in amps:
            amps[j]["peak_load"] = max(v)
            amps[j]["median_load"] = round(statistics.median(v), 1)
    out = {"rail_v": round(rail, 2), "samples": len(mins), "threshold_v": threshold,
           "silent": sorted(silent), "hot": hot, "notes": list(notes), "per_servo": amps,
           "leg_peak_winding_mA": round(max(draw_sum), 1) if draw_sum else None,
           "leg_median_winding_mA": round(statistics.median(draw_sum), 1) if draw_sum else None,
           "leg_peak_supply_mA": round(max(sup_sum), 1) if sup_sum else None,
           "leg_median_supply_mA": round(statistics.median(sup_sum), 1) if sup_sum else None,
           "mA_suspect": sorted(suspect)}
    if no_duty:
        out["supply_mA_unknown_for"] = sorted(no_duty)
        out["supply_mA_note"] = ("%s reported a current but no load, so their duty is unknown and "
                                 "the leg's supply total excludes every sample they appear in"
                                 % ", ".join(sorted(no_duty)))
    if suspect:
        out.setdefault("supply_mA_note", "")
        out["supply_mA_note"] = (out["supply_mA_note"] + " " if out["supply_mA_note"] else "") + (
            "%s sit on the register's 3250 mA ceiling, so their winding current -- and the supply "
            "current derived from it -- are LOWER BOUNDS" % ", ".join(sorted(suspect)))
    if silent:
        # A servo that stops answering is the brown-out itself. It is never a pass, and it is not
        # an UNCHANGED either -- we did not measure the rail, we measured it failing.
        out["verdict"] = "CANNOT DETERMINE"
        out["why"] = ("%d of %d driven joints stopped answering (%s): that is the brown-out, not a "
                      "reading of it" % (len(silent), len(driven), ", ".join(sorted(silent))))
        return out
    if rail >= threshold:
        out["verdict"] = "CHANGED"
        out["why"] = ("the loaded rail held at %.2f V, at or above %.1f V, with all %d joints "
                      "answering. The supply is not what it was this morning." % (rail, threshold, len(driven)))
    else:
        out["verdict"] = "UNCHANGED"
        out["why"] = ("the loaded rail sagged to %.2f V, below %.1f V. Same supply."
                      % (rail, threshold))
    return out


def bus_free(state):
    """Nobody else is driving. A probe that fights another master renumbers servos."""
    if not isinstance(state, dict):
        return False, "no state to read"
    b = state.get("bus") or state
    who = b.get("who")
    if who:
        return False, "the bus is held by %r" % (who,)
    pol = (state.get("policy") or {})
    if pol.get("running"):
        return False, "the walking policy is running"
    rows = b.get("rows") or []
    if len(rows) < 10:
        return False, "only %d servos on the bus" % len(rows)
    return True, "%d servos, nobody holding" % len(rows)


def heat_gate(t, cooling=False):
    """(may_probe, must_stop, why) from a {id: deg C} reading. Pure, so the selftest can drive it.

    A missing temperature is NOT permission: it is a servo that did not answer, and this probe
    drives a joint to saturation, so an unread temperature refuses like a hot one.
    """
    if not t:
        return False, False, "no temperature was read from any servo"
    missing = sorted(i for i, v in t.items() if v is None)
    if missing:
        return False, False, "servos %s did not report a temperature, and an unread servo is not a cool one" % missing
    hot = sorted(((v, i) for i, v in t.items()), reverse=True)
    top_v, top_i = hot[0]
    if top_v >= STOP_C:
        return False, True, "servo %d is at %d C, at or past the %d C stop" % (top_i, top_v, STOP_C)
    limit = COOL_C if cooling else HOT_C
    if top_v >= limit:
        return False, False, ("servo %d is at %d C; waiting for every servo to come back under %d C"
                              % (top_i, top_v, COOL_C))
    return True, False, "hottest servo is %d at %d C" % (top_i, top_v)


def probe(run=None, state=None, cap=PROBE_CAP, threshold=THRESHOLD_V, temps=None, cooling=False,
          leg=None):
    """One probe end to end. `run`, `state` and `temps` are seams so the selftest touches no servo."""
    st = state() if state else None
    ok, why = bus_free(st)
    if not ok:
        return {"verdict": "CANNOT DETERMINE", "why": "did not probe: " + why}
    if temps is not None:
        t = temps()
        may, stop, twhy = heat_gate(t, cooling=cooling)
        if not may:
            return {"verdict": "CANNOT DETERMINE", "why": "did not probe: " + twhy,
                    "too_hot": True, "must_stop": stop, "temps": t}
    out = run(pose_cmd(cap=cap, leg=leg)) if run else ""
    objs, notes = parse(out)
    v = score(objs, notes, threshold=threshold, driven=leg)
    v["leg"] = leg or LEG
    v["t"] = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    v["cap"] = cap
    return v


# ---------------------------------------------------------------- the real world, behind one seam
def real_state():
    import urllib.request
    url = os.environ.get("SERVO_BUS_URL", "http://127.0.0.1:8938") + "/api/state"
    with urllib.request.urlopen(url, timeout=8) as r:
        return json.loads(r.read().decode())


def real_temps():
    """Reg 63 on every leg servo, torque untouched. cap=0 so nothing can be driven by this read."""
    sys.path.insert(0, HERE)
    import unoq_leg_real as UL
    tr = UL.DaemonTransport(cap=0, who="supply_watch heat gate")
    bus = UL.LegBus(tr, LEG_IDS)
    out = {}
    for i in LEG_IDS:
        try:
            d = bus.read_reg(i, TEMP_REG, 1)
            out[i] = None if d is None else int(d[0])
        except Exception:                                  # noqa: BLE001
            out[i] = None
    return out


def real_run(argv):
    p = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=180)
    return (p.stdout or "") + "\n" + (p.stderr or "")


def append(rec, path=LOG):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(rec) + "\n")


# ------------------------------------------------------------------------------------- selftest
def selftest():
    fails, ran = [], []     # the total is COUNTED, never typed: a hardcoded 34 sat here while 44
                            # checks ran, so ten new checks reported themselves as nothing

    def ck(name, cond, why=""):
        ran.append(name)
        if cond:
            print("  PASS  %s" % name)
        else:
            print("  FAIL  %s%s" % (name, (" -- " + str(why)) if why != "" else ""))
            fails.append(name)

    def rows(volt, temp=35, silent=(), cur=40):
        return [{"joint": j, "volt": None if j in silent else volt,
                 "temp": None if j in silent else temp, "load": 100,
                 "mA": None if j in silent else round(cur * 6.5, 1),
                 "mA_suspect": False} for j in LEG]

    sag = [{"what": "sample", "where": rows(5.15)} for _ in range(5)]
    ck("a sagging rail is UNCHANGED", score(sag)["verdict"] == "UNCHANGED", score(sag))
    good = [{"what": "sample", "where": rows(6.4)} for _ in range(5)]
    ck("a held rail is CHANGED", score(good)["verdict"] == "CHANGED", score(good))
    edge = [{"what": "sample", "where": rows(6.0)} for _ in range(5)]
    ck("exactly at the threshold counts as CHANGED", score(edge)["verdict"] == "CHANGED")
    just = [{"what": "sample", "where": rows(5.99)} for _ in range(5)]
    ck("a hundredth below it does not", score(just)["verdict"] == "UNCHANGED")

    sil = [{"what": "sample", "where": rows(6.4, silent=("left_knee",))} for _ in range(5)]
    v = score(sil)
    ck("a silent joint is never a pass, even on a high rail", v["verdict"] == "CANNOT DETERMINE", v)
    ck("and it names which joint", v.get("silent") == ["left_knee"], v.get("silent"))
    allsil = [{"what": "sample", "where": rows(6.4, silent=LEG)} for _ in range(3)]
    ck("every joint silent is CANNOT DETERMINE", score(allsil)["verdict"] == "CANNOT DETERMINE")
    ck("no read-back at all is CANNOT DETERMINE", score([])["verdict"] == "CANNOT DETERMINE")

    ov = [{"what": "sample", "where": rows(8.5)} for _ in range(3)]
    v = score(ov)
    ck("over-voltage refuses rather than celebrating a high rail",
       v["verdict"] == "CANNOT DETERMINE" and "OVER-VOLTAGE" in v["why"], v)

    hot = [{"what": "sample", "where": rows(6.4, temp=52)} for _ in range(3)]
    ck("a hot servo is reported on the record", score(hot).get("hot"), score(hot))

    # the minimum, not the mean: one starved servo is the finding
    mixed = [{"what": "sample",
              "where": [{"joint": j, "volt": 4.6 if j == "left_knee" else 6.5, "temp": 35}
                        for j in LEG]} for _ in range(3)]
    ck("the rail figure is the MINIMUM across servos, not the average",
       score(mixed)["rail_v"] == 4.6, score(mixed))

    amp = [{"what": "sample", "where": rows(6.0, cur=c)} for c in (10, 40, 100)]
    v = score(amp)
    ck("per-servo current is reported per joint", len(v["per_servo"]) == len(LEG), v.get("per_servo"))
    ck("the peak is the peak, not the mean",
       v["per_servo"]["left_knee"]["peak_winding_mA"] == 650.0, v["per_servo"]["left_knee"])
    ck("the median is the middle sample",
       v["per_servo"]["left_knee"]["median_winding_mA"] == 260.0, v["per_servo"]["left_knee"])
    ck("the leg's own winding draw is the SUM across its servos",
       v["leg_peak_winding_mA"] == 650.0 * len(LEG), v["leg_peak_winding_mA"])

    # ---- the correction of 2026-10-05: reg 69 is WINDING current, reg 60 is the PWM duty ----
    # rows() uses load=100, a duty of 0.10, so the supply figure must be a tenth of the winding
    # one. A field that reported the same number under both names would be the original defect.
    ck("supply current is the winding current times the duty, not the winding current",
       v["per_servo"]["left_knee"]["peak_supply_mA"] == 65.0,
       v["per_servo"]["left_knee"])
    ck("and the leg's supply total is a tenth of its winding total at 10% duty",
       v["leg_peak_supply_mA"] == 65.0 * len(LEG), v["leg_peak_supply_mA"])
    ck("the two totals are never the same number",
       v["leg_peak_supply_mA"] != v["leg_peak_winding_mA"])
    # The negative control the original defect would have failed: at full duty the two agree, and
    # that is the ONLY case where summing reg 69 gives the supply current.
    full = [{"what": "sample", "where": [dict(r, load=1000) for r in rows(6.0, cur=100)]}]
    v2 = score(full)
    ck("at duty 1.000 and only there, supply equals winding",
       v2["leg_peak_supply_mA"] == v2["leg_peak_winding_mA"] == 650.0 * len(LEG), v2)
    # A current with no duty beside it cannot be converted, and a missing term is not a zero term.
    nod = [{"what": "sample",
            "where": [dict(r, load=None) if r["joint"] == "left_knee" else r
                      for r in rows(6.0, cur=100)]}]
    v3 = score(nod)
    ck("a joint reporting current but no load leaves the supply total unknown, not short",
       v3["leg_peak_supply_mA"] is None and v3["supply_mA_unknown_for"] == ["left_knee"], v3)
    ck("and it says so in words", "duty is unknown" in v3.get("supply_mA_note", ""), v3)
    sus = [{"what": "sample", "where": [dict(r, mA_suspect=True) for r in rows(6.0)]}]
    ck("a current outside the measurable range is flagged, not quietly believed",
       score(sus)["mA_suspect"] == sorted(LEG), score(sus)["mA_suspect"])
    # A railed register is the instrument running out of room, not a reading. 500 counts is the
    # vendor's stated maximum measurable, and a guard written `> 500` lets the ceiling itself pass.
    rail = [{"what": "sample", "where": [dict(r, mA=3250.0, mA_suspect=True) for r in rows(6.0)]}]
    v = score(rail)
    ck("a reading sitting ON the 3250 mA ceiling is suspect, not a number",
       v["mA_suspect"] == sorted(LEG)
       and v["per_servo"]["left_knee"]["peak_winding_mA"] == 3250.0, v["mA_suspect"])
    ck("and a supply current derived from a railed reading is called a lower bound",
       "LOWER BOUNDS" in v.get("supply_mA_note", ""), v.get("supply_mA_note"))

    cool = {i: 35 for i in LEG_IDS}

    def with22(v):
        d = dict(cool)
        d[22] = v
        return d

    ck("a cool bus may probe", heat_gate(cool)[0])
    warm = with22(51)
    ck("51 C refuses the probe", not heat_gate(warm)[0], heat_gate(warm))
    ck("51 C does not end the watch", not heat_gate(warm)[1])
    stop = with22(53)
    ck("53 C ends the watch", heat_gate(stop)[1], heat_gate(stop))
    ck("once cooling, 46 C still refuses", not heat_gate(with22(46), cooling=True)[0])
    ck("once cooling, 44 C may resume", heat_gate(with22(44), cooling=True)[0])
    ck("an unread temperature refuses like a hot one",
       not heat_gate(with22(None))[0], heat_gate(with22(None)))
    ck("no temperatures at all refuses", not heat_gate({})[0])
    ck("a hot bus is never probed: the run seam is not even reached",
       probe(run=lambda a: (_ for _ in ()).throw(AssertionError("probed anyway")),
             state=lambda: {"bus": {"rows": [1] * 16}},
             temps=lambda: with22(54))["must_stop"] is True)

    o, n = parse('{"what": "sample", "where": []}\nbus stalled 31 s\n{"bad json\n')
    ck("non-JSON lines are kept as notes, not dropped", len(o) == 1 and len(n) == 2, (o, n))

    ck("the bus gate refuses a held bus", not bus_free({"bus": {"who": "someone", "rows": [1] * 16}})[0])
    ck("the bus gate refuses a running policy",
       not bus_free({"bus": {"rows": [1] * 16}, "policy": {"running": True}})[0])
    ck("the bus gate refuses a half-present bus", not bus_free({"bus": {"rows": [1] * 4}})[0])
    ck("the bus gate passes a free one", bus_free({"bus": {"rows": [1] * 16}})[0])
    ck("probe refuses without touching anything when the bus is held",
       probe(run=lambda a: (_ for _ in ()).throw(AssertionError("ran anyway")),
             state=lambda: {"bus": {"who": "x", "rows": [1] * 16}})["verdict"] == "CANNOT DETERMINE")

    cmd = pose_cmd()
    ck("the probe never asks for more than cap %d" % PROBE_CAP,
       str(PROBE_CAP) == cmd[cmd.index("--cap") + 1], cmd)
    ck("the probe always releases, so the leg is limp between polls", "--release" in cmd)
    ck("the probe drives exactly one leg", all(j.startswith("left_") for j in LEG))
    ck("the right leg is five joints too and shares no joint with the left",
       len(LEGS["right"]) == 5 and not (set(LEGS["right"]) & set(LEGS["left"])))
    rc = pose_cmd(leg=LEGS["right"])
    ck("--leg right drives the right leg and nothing else",
       all(j in rc[rc.index("--set") + 1] for j in LEGS["right"])
       and not any(j in rc[rc.index("--set") + 1] for j in LEGS["left"]), rc)

    print("\n%d of %d checks pass" % (len(ran) - len(fails), len(ran)))
    return 1 if fails else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--probe", action="store_true", help="one probe, then stop")
    ap.add_argument("--watch", action="store_true", help="probe until CHANGED or --max polls")
    ap.add_argument("--every", type=float, default=600.0, help="seconds between probes (default 600)")
    ap.add_argument("--max", type=int, default=18, help="most probes to run before giving up")
    ap.add_argument("--leg", choices=sorted(LEGS), default="left",
                    help="which leg to probe. The watch baseline is the LEFT leg; --leg right is "
                         "for measuring the side nobody has measured, not for the watch.")
    ap.add_argument("--threshold", type=float, default=THRESHOLD_V)
    ap.add_argument("--cap", type=int, default=PROBE_CAP)
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()
    if a.cap > PROBE_CAP:
        print("REFUSED: --cap %d is above the %d this watcher probes at. A watcher is not the "
              "experiment; raising its cap changes the quantity it is watching." % (a.cap, PROBE_CAP))
        return 2
    if not (a.probe or a.watch):
        ap.error("give --probe, --watch or --selftest")

    n = 1 if a.probe else a.max
    cooling = False
    for i in range(n):
        if i:
            time.sleep(a.every)
        r = probe(run=real_run, state=real_state, cap=a.cap, threshold=a.threshold,
                  temps=real_temps, cooling=cooling, leg=LEGS[a.leg])
        r["poll"] = i + 1
        append(r)
        print(json.dumps(r), flush=True)
        if r.get("too_hot"):
            if r.get("must_stop"):
                print("\n*** TOO HOT, WATCH ENDED: %s ***" % r["why"], flush=True)
                return 2
            cooling = True        # from here the bar is COOL_C, so it does not oscillate on the limit
            continue
        cooling = False
        if r["verdict"] == "CHANGED":
            print("\n*** THE SUPPLY CHANGED: %s ***" % r["why"], flush=True)
            print("Next: sim/pose.py --i-have-the-bus --set all=20 --cap 700 --ramp 4 --hold 4 "
                  "--sample-every 0.4 --release   (pass = all ten answer, none sitting on the cap)",
                  flush=True)
            return 0
        if "OVER-VOLTAGE" in (r.get("why") or ""):
            return 2
    print("\n%d polls, no change." % n, flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
