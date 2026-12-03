#!/usr/bin/env python3
"""Is Huey strong enough, on paper, to get up?

Arithmetic only. No MuJoCo, no kernel, no Mac load. It answers one question with a number:
given his mass, his leg geometry, the HD-1910's datasheet torque and the torque cap we actually
run at, can the hip and the knee produce what rising demands?

Everything it uses is READ, not typed:

  mass, link lengths    sim/microduck_ours_allcollisions.xml, the model the policy was trained
                        against. This is the DESIGN mass. Nobody has put Huey on a scale, so
                        every answer here inherits that; --mass overrides it and the output says
                        which was used.
  training forcerange   sim/microduck_hd1910.xml, the chosen_actuator class. What training
                        assumed the joint could produce.
  datasheet stall       --stall-nm / --stall-volt, default 1.47 N m at 7.4 V, the figure cited in
                        sim/make_hd1910_model.py from the HD-1910-C001 datasheet.

Two assumptions, both stated because neither is measured here:

  1. Stall torque scales linearly with supply voltage. True for a brushed DC motor at fixed
     winding resistance, and it is what the datasheet's own voltage rows imply. APPROXIMATE.
  2. The Feetech torque-limit register scales available torque linearly, so cap 500 of 1000 is
     half. APPROXIMATE: not measured on this servo.

The requirement is a BOUND, not an inverse-dynamics solution. It takes the worst static instant
of each posture -- the limb horizontal, the longest moment arm it can present -- so the number is
the most the joint could be asked for, and clearing it means clearing every lesser instant. A
posture that needs MORE than this bound does not exist for these link lengths. Dynamics (the
acceleration of actually rising, rather than holding) are NOT included and make it harder.

    python3 sim/torque_budget.py                      # the table
    python3 sim/torque_budget.py --cap 1000 --volt 7
    python3 sim/torque_budget.py --selftest

Exit 0 strong enough at the stated cap and volt, 1 not strong enough, 2 CANNOT DETERMINE.
"""
import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
G = 9.80665

MODEL = "microduck_ours_allcollisions.xml"      # mass + geometry: what the policy trained against
ACTUATOR_MODEL = "microduck_hd1910.xml"         # the chosen_actuator forcerange

# The HD-1910-C001 datasheet figure quoted in sim/make_hd1910_model.py. Not re-derived here.
STALL_NM = 1.47
STALL_VOLT = 7.4


def read_model(path):
    """Mass and the two leg link lengths, measured off the MJCF body tree.

    A link length is the distance between a body's own origin and its child's, which for this
    model is the joint-to-joint offset. Returns CANNOT DETERMINE rather than a guess if the
    bodies it needs are not there, because a silently-wrong link length produces a torque budget
    that looks fine.
    """
    root = ET.parse(path).getroot()
    bodies, total = {}, 0.0
    parent = {}

    def walk(e, par=None):
        nonlocal total
        for b in e.findall("body"):
            nm = b.get("name")
            m = 0.0
            for i in b.findall("inertial"):
                m = float(i.get("mass", 0))
            if not m:
                for g in b.findall("geom"):
                    if g.get("mass"):
                        m += float(g.get("mass"))
            total += m
            bodies[nm] = tuple(float(v) for v in (b.get("pos") or "0 0 0").split())
            parent[nm] = par
            walk(b, nm)

    walk(root.find("worldbody"))

    def length_of(child):
        p = bodies.get(child)
        if p is None:
            return None
        return (p[0] ** 2 + p[1] ** 2 + p[2] ** 2) ** 0.5

    # upper_leg_* -> leg* is hip to knee; leg* -> ankle_* is knee to ankle.
    thigh = length_of("leg")            # child of upper_leg_left
    shank = length_of("ankle_left")     # child of leg
    if thigh is None or shank is None or total <= 0:
        return None
    return {"mass_kg": total, "thigh_m": thigh, "shank_m": shank,
            "bodies": len(bodies), "source": os.path.basename(path)}


def read_forcerange(path):
    """The training actuator's forcerange, from the chosen_actuator default class."""
    root = ET.parse(path).getroot()
    for d in root.iter("default"):
        if d.get("class") == "chosen_actuator":
            for p in d.findall("position"):
                fr = p.get("forcerange")
                if fr:
                    lo, hi = (float(v) for v in fr.split())
                    return abs(hi), float(p.get("kp", "nan"))
    return None, None


def available_nm(stall_nm, stall_volt, volt, cap, cap_full=1000.0):
    """Torque the servo can produce at this supply and this torque-limit register.

    Linear in both, which is assumption 1 and 2 in the docstring. Neither is measured here.
    """
    if volt <= 0 or cap <= 0:
        return None
    return stall_nm * (volt / stall_volt) * (cap / cap_full)


def requirements(mass_kg, thigh_m, shank_m):
    """The worst static moment each posture can demand, as a BOUND.

    crouch     both feet down, so each leg carries half the weight. The knee's longest arm is the
               thigh laid horizontal; the hip's is the whole leg laid out.
    from_side  one limb levers the whole body, so it carries all of it at the full leg length.
               This is the posture every run tonight was stuck in.
    """
    w = mass_kg * G
    leg = thigh_m + shank_m
    return {
        "crouch_knee": (w / 2.0) * thigh_m,
        "crouch_hip": (w / 2.0) * leg,
        "side_hip": w * leg,
        "weight_N": w,
        "leg_m": leg,
    }


def budget(cap, volt, mass_kg=None, stall_nm=STALL_NM, stall_volt=STALL_VOLT):
    g = read_model(os.path.join(HERE, MODEL))
    if g is None:
        return {"verdict": "CANNOT DETERMINE",
                "why": "could not read mass and link lengths from %s" % MODEL}
    force_nm, kp = read_forcerange(os.path.join(HERE, ACTUATOR_MODEL))
    mass = mass_kg if mass_kg else g["mass_kg"]
    req = requirements(mass, g["thigh_m"], g["shank_m"])
    have = available_nm(stall_nm, stall_volt, volt, cap)
    if have is None:
        return {"verdict": "CANNOT DETERMINE", "why": "volt and cap must both be positive"}
    worst = req["side_hip"]
    out = {
        "mass_kg": round(mass, 4),
        "mass_source": "--mass" if mass_kg else ("%s (DESIGN mass; nobody has weighed Huey)" % g["source"]),
        "thigh_m": round(g["thigh_m"], 5), "shank_m": round(g["shank_m"], 5),
        "cap": cap, "volt": volt,
        "available_nm": round(have, 4),
        "required_nm": {k: round(v, 4) for k, v in req.items() if k.endswith(("knee", "hip"))},
        "training_forcerange_nm": force_nm, "training_kp": kp,
        "margin_vs_worst": round(have / worst, 3) if worst else None,
        "worst_case": "side_hip",
    }
    if force_nm:
        # The voltage at which this cap could produce what training assumed the joint had.
        out["volt_to_reach_training_forcerange"] = round(
            force_nm * stall_volt / (stall_nm * (cap / 1000.0)), 2)
        out["reaches_training_forcerange"] = bool(have >= force_nm)
    out["verdict"] = "STRONG ENOUGH" if have >= worst else "NOT STRONG ENOUGH"
    out["why"] = ("%.3f N m available at %.1f V and cap %d against %.3f N m for the worst instant "
                  "of rising from his side" % (have, volt, cap, worst))
    return out


def selftest():
    fails = []

    def ck(name, cond, got=""):
        if not cond:
            fails.append("%s %s" % (name, got))

    g = read_model(os.path.join(HERE, MODEL))
    ck("model reads", g is not None)
    if g:
        ck("mass is the 737 g design figure", abs(g["mass_kg"] - 0.7372) < 0.002, g["mass_kg"])
        ck("thigh is tens of mm, not metres", 0.02 < g["thigh_m"] < 0.08, g["thigh_m"])
        ck("shank is tens of mm, not metres", 0.02 < g["shank_m"] < 0.08, g["shank_m"])
    fr, kp = read_forcerange(os.path.join(HERE, ACTUATOR_MODEL))
    ck("forcerange read", fr == 0.96, fr)
    ck("kp read", kp == 0.55, kp)

    # torque scales the way the assumptions say, and says so
    ck("half the volts, half the torque",
       abs(available_nm(1.47, 7.4, 3.7, 1000) - 0.735) < 1e-9)
    ck("half the cap, half the torque",
       abs(available_nm(1.47, 7.4, 7.4, 500) - 0.735) < 1e-9)
    ck("zero volts is not a torque", available_nm(1.47, 7.4, 0, 500) is None)
    ck("zero cap is not a torque", available_nm(1.47, 7.4, 6.0, 0) is None)

    # the requirement bound behaves
    r = requirements(1.0, 0.1, 0.1)
    ck("crouch knee is half the weight on the thigh", abs(r["crouch_knee"] - G * 0.05) < 1e-9)
    ck("side hip is the whole weight on the whole leg", abs(r["side_hip"] - G * 0.2) < 1e-9)
    ck("side is harder than crouch", r["side_hip"] > r["crouch_hip"])
    ck("heavier needs more", requirements(2.0, 0.1, 0.1)["side_hip"] >
       requirements(1.0, 0.1, 0.1)["side_hip"])
    ck("longer leg needs more", requirements(1.0, 0.2, 0.1)["side_hip"] >
       requirements(1.0, 0.1, 0.1)["side_hip"])

    # the verdict flips, in both directions, and is not a constant
    lo = budget(cap=500, volt=4.5)
    hi = budget(cap=1000, volt=7.4)
    ck("weak supply is not strong enough", lo["verdict"] == "NOT STRONG ENOUGH", lo["verdict"])
    ck("full cap at 7.4 V is strong enough", hi["verdict"] == "STRONG ENOUGH", hi["verdict"])
    ck("margin rises with volts", budget(500, 7.0)["margin_vs_worst"] >
       budget(500, 4.5)["margin_vs_worst"])
    ck("margin rises with cap", budget(1000, 6.0)["margin_vs_worst"] >
       budget(500, 6.0)["margin_vs_worst"])
    ck("cap 500 cannot reach the training forcerange at any sane voltage",
       budget(500, 7.4)["volt_to_reach_training_forcerange"] > 9.0)
    ck("mass override is honoured and reported",
       budget(500, 6.0, mass_kg=1.5)["mass_source"] == "--mass")
    ck("a heavier robot has less margin",
       budget(500, 6.0, mass_kg=1.5)["margin_vs_worst"] < budget(500, 6.0)["margin_vs_worst"])
    ck("CANNOT DETERMINE on a bad voltage", budget(500, 0)["verdict"] == "CANNOT DETERMINE")

    for f in fails:
        print("FAIL " + f)
    print("torque_budget selftest: %d checks, %d FAIL" % (22, len(fails)))
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cap", type=int, default=500, help="torque-limit register, of 1000")
    ap.add_argument("--volt", type=float, default=7.0, help="supply at the servo")
    ap.add_argument("--mass", type=float, default=None,
                    help="measured mass in kg. Without it the DESIGN mass from the model is used "
                         "and the output says so.")
    ap.add_argument("--stall-nm", type=float, default=STALL_NM)
    ap.add_argument("--stall-volt", type=float, default=STALL_VOLT)
    ap.add_argument("--table", action="store_true", help="every cap and voltage we actually run")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        raise SystemExit(selftest())
    if selftest() != 0:
        print("REFUSING to report: the selftest above failed.", file=sys.stderr)
        raise SystemExit(2)

    if a.table:
        g = read_model(os.path.join(HERE, MODEL))
        req = requirements(a.mass or g["mass_kg"], g["thigh_m"], g["shank_m"])
        print("mass %.4f kg (%s), thigh %.1f mm, shank %.1f mm"
              % (a.mass or g["mass_kg"], "--mass" if a.mass else "DESIGN mass, never weighed",
                 g["thigh_m"] * 1000, g["shank_m"] * 1000))
        print("needs: crouch knee %.3f, crouch hip %.3f, from his side %.3f N m"
              % (req["crouch_knee"], req["crouch_hip"], req["side_hip"]))
        print()
        print("%-6s %-8s %-10s %-10s %s" % ("cap", "volt", "available", "margin", "verdict"))
        for cap in (300, 500, 700, 1000):
            for volt in (4.5, 6.0, 7.0, 7.4):
                b = budget(cap, volt, a.mass, a.stall_nm, a.stall_volt)
                print("%-6d %-8.1f %-10.3f %-10.2f %s"
                      % (cap, volt, b["available_nm"], b["margin_vs_worst"], b["verdict"]))
        raise SystemExit(0)

    b = budget(a.cap, a.volt, a.mass, a.stall_nm, a.stall_volt)
    print(json.dumps(b, indent=1))
    raise SystemExit({"STRONG ENOUGH": 0, "NOT STRONG ENOUGH": 1}.get(b["verdict"], 2))


if __name__ == "__main__":
    main()
