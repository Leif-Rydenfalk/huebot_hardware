#!/usr/bin/env python3
"""One row per leg joint, every value with where it came from, generated from live data.

Written after the arm-session review (`ce-fleet/docs/incidents/2026-09-29-arm-session-no-screw.md`):
the minutes went to setup, and the setup was not written down anywhere a person could read before a
session. This is that page for Huey's legs. It is generated, never hand-typed, because a hand-typed
table goes stale the first time somebody writes a band from the bus page.

Four sources, and the table says which one every number came from:

  calib      sim/unoq_leg_calib.json -- the map the policy actually uses (id, sign, zero, range)
  daemon     /api/state, /api/limits, /api/registry on the board: what the bus can SEE right now
  regs       servo registers 9 / 11 / 31 / 56, read READ-ONLY off each servo. Reg 31 is the one
             that silently invalidates a zero: it is a position CORRECTION in sign-magnitude, so a
             non-zero value means every count recorded before it was written is in a different
             frame. Servo 13 reads -1042 (`sim/servo_regs.py`).
  fit        sim/fit_zero.py -- does the joint's MJCF policy window fit inside its travel, at this
             zero or at any zero

Nothing here drives a servo. `--regs` is the only part that touches the bus, and it reads.

    python3 sim/joint_table.py --selftest              # no board needed
    python3 sim/joint_table.py --snap out/joint-table/snap-20261005   # from a saved snapshot
    SERVO_BUS_URL=http://192.168.1.115:8938 no_proxy='*' python3 sim/joint_table.py --live --regs

Exit 0 the table was built, 2 CANNOT DETERMINE (no snapshot and no daemon).

Signed foreman/microduck-assembly.34.12.
"""
import argparse
import json
import math
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

CALIB = os.path.join(HERE, "unoq_leg_calib.json")
SNAP = os.path.join(ROOT, "out", "joint-table", "snap-20261005")
DOC = os.path.join(ROOT, "docs", "HUEY-JOINT-TABLE.md")
DOCJSON = os.path.join(ROOT, "docs", "HUEY-JOINT-TABLE.json")
DAEMON = os.environ.get("SERVO_BUS_URL", "http://192.168.1.115:8938")

# This Mac proxies everything that is not loopback and the proxy answers 503 with an empty body for
# the board's LAN address (measured 2026-10-05 03:06). Never go through it.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# The ten leg joints in policy order. The head is on the same bus and is not a leg joint, so it is
# listed separately rather than mixed in: a reader looking for "which joint does the net drive"
# must not have to filter.
LEG_ORDER = ["left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle",
             "right_hip_yaw", "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle"]

COUNTS_PER_REV = 4096

# Which IDs are temporary, and what the registry says they are meant to become. An ID written to a
# servo is taken until somebody changes it, so a temporary ID is a thing that will move, and every
# count recorded against it is recorded against a name that will not exist.
TEMP_IDS = {
    112: "temporary; the registry's own plan is 112 -> 12, and 12 has been free since 2026-10-04 15:22",
    120: "temporary; set on the bus page 2026-10-04 16:02 from factory ID 1, never renamed to 20",
    121: "temporary; set on the bus page 2026-10-04 16:11 from factory ID 1, never renamed to 10",
}


def trust_of(src):
    """One word for how much a zero_source is worth, from the words the writer used.

    The calib's zero_source fields are prose and they are honest prose: every one of them says
    MEASURED, ASSUMED, DERIVED or ASSUMED-FIT in its own first line. This reads that rather than
    grading the joints itself, so the table cannot be more confident than the file it reads.
    """
    if not src:
        return "NONE"
    s = src.upper()
    if "ASSUMED-FIT" in s:
        return "ASSUMED-FIT"
    if "ASSUMED-MIRROR" in s or "ASSUMED: BACK-CALCULATED" in s or s.startswith("ASSUMED"):
        return "ASSUMED"
    if "DERIVED, NOT MEASURED" in s or s.startswith("DERIVED"):
        return "DERIVED"
    if "NOT MEASURED" in s:
        return "ASSUMED"
    return "MEASURED"


def get(url, timeout=6):
    with _OPENER.open(url, timeout=timeout) as r:
        return json.load(r)


def load_daemon(live, snap):
    """Return (payloads, how). Never a half-filled dict passed off as a full one."""
    if live:
        out = {}
        for name in ("state", "limits", "registry", "health"):
            out[name] = get("%s/api/%s" % (DAEMON, name))
        return out, "live from %s" % DAEMON
    if not snap or not os.path.isdir(snap):
        return None, "no snapshot directory at %r and --live was not given" % snap
    out = {}
    for name in ("state", "limits", "registry", "health"):
        p = os.path.join(snap, name + ".json")
        if not os.path.exists(p):
            return None, "snapshot %r has no %s.json" % (snap, name)
        out[name] = json.load(open(p))
    regs = os.path.join(snap, "regs.json")
    if os.path.exists(regs):
        out["regs"] = json.load(open(regs))
    return out, "snapshot %s" % os.path.relpath(snap, ROOT)


def read_regs(ids):
    """Registers 9 / 11 / 31 / 56 off each servo, READ-ONLY, through sim/servo_regs.py's own path."""
    import subprocess
    cmd = [sys.executable, os.path.join(HERE, "servo_regs.py"), "--json",
           "--ids", ",".join(str(i) for i in ids)]
    env = dict(os.environ, SERVO_BUS_URL=DAEMON, no_proxy="*")
    p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=300)
    if p.returncode != 0:
        return None, "servo_regs.py exited %d: %s" % (p.returncode, p.stderr.strip()[:200])
    return json.loads(p.stdout), "read off the servos 9/11/31/56"


def fit_table(calib_path):
    """The FITS / NEEDS A ZERO / CANNOT FIT verdict per joint, from fit_zero's own main path."""
    import subprocess
    cmd = [sys.executable, os.path.join(HERE, "fit_zero.py"), "--json", "--calib", calib_path]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if p.returncode not in (0, 1):
        return None, "fit_zero.py exited %d: %s" % (p.returncode, p.stderr.strip()[:200])
    try:
        raw = json.loads(p.stdout)
    except Exception as e:                                         # noqa: BLE001
        return None, "fit_zero.py --json did not parse: %r" % e
    out = {}
    for j in raw.get("joints", []):
        out[j["joint"]] = {"verdict": j.get("verdict"), "note": j.get("why"),
                           "window_deg": j.get("policy_deg"),
                           "least_bad_reach_deg": j.get("least_bad_reach_deg")}
    return out, "sim/fit_zero.py against reference/pollen-microduck-rl/robot_walk.xml"


def build(calib, daemon, regs, fits, how, regs_how, fits_how):
    rows = []
    state = daemon["state"]
    limits = daemon["limits"]
    registry = daemon["registry"]
    bus_rows = {int(r["id"]): r for r in state.get("bus", {}).get("rows", [])}
    assigned = {int(k): v for k, v in registry.get("assigned", {}).items()}
    lim = {int(k): v for k, v in limits.get("servos", {}).items()}
    cpr = calib.get("counts_per_rad")
    cpd = cpr * math.pi / 180.0 if cpr else None

    for name in LEG_ORDER:
        c = calib["joints"].get(name) or {}
        sid = c.get("id")
        r = {
            "joint": name,
            "servo_id": sid,
            "sign": c.get("sign"),
            "sign_source": c.get("sign_status") or calib.get("sign_source", {}).get("what"),
            "zero_count": c.get("zero_count"),
            "zero_pose": c.get("zero_pose"),
            "zero_trust": trust_of(c.get("zero_source")),
            "zero_source": c.get("zero_source"),
            "range_counts": c.get("hand_range_counts"),
            "range_source": c.get("range_source"),
            "held_by_calib": bool(c.get("hold")),
            # The one column nothing here can fill. A joint that was never watched move by itself
            # has not been identified, however many registers agree about it.
            "moved_alone_on_camera": "PENDING",
            "moved_alone_evidence": c.get("id_source") if "camera" in (c.get("id_source") or "") else None,
            "flags": [],
        }
        if r["range_counts"] and cpd:
            lo, hi = r["range_counts"]
            r["range_deg"] = round((hi - lo) / cpd, 1)
        else:
            r["range_deg"] = None

        if sid is None:
            r["flags"].append("NO SERVO ID in the calibration: the policy's command for this joint "
                              "goes nowhere and LegMap drops it")
            rows.append(r)
            continue

        br = bus_rows.get(sid)
        r["on_bus"] = br is not None
        r["daemon_name"] = (assigned.get(sid) or {}).get("joint")
        r["registered"] = sid in assigned
        if br:
            r["pos_now"] = br.get("pos")
            r["volt_now"] = round(br.get("volt", 0), 1) if br.get("volt") is not None else None
            r["temp_now"] = br.get("temp")
            r["bus_verdict"] = br.get("verdict")
            r["bus_why"] = br.get("why") or None
        else:
            r["flags"].append("REGISTERED BUT NOT ON THE BUS: the daemon's roster has no row for "
                              "this ID, so nothing reads it and nothing drives it")

        lr = lim.get(sid)
        if lr:
            r["daemon_band"] = [lr.get("min"), lr.get("max")]
            r["daemon_band_source"] = lr.get("source")
            r["daemon_band_when"] = lr.get("when")
            r["daemon_band_who"] = lr.get("who")

        g = (regs or {}).get(str(sid)) or (regs or {}).get(sid)
        if g and "error" not in g:
            r["reg9_min_angle"] = g.get("limit_lo")
            r["reg11_max_angle"] = g.get("limit_hi")
            r["reg31_offset"] = g.get("offset_reg31")
            r["reg56_pos"] = g.get("pos")
            r["zero_inside_reg_band"] = g.get("zero_inside_limits")
            if g.get("offset_reg31"):
                r["flags"].append(
                    "REG 31 IS %d, NOT 0: that is a position correction in sign-magnitude, so every "
                    "count recorded on this servo before it was written is in a different frame"
                    % g["offset_reg31"])
            if g.get("zero_inside_limits") is False:
                r["flags"].append("THE ZERO IS OUTSIDE THE SERVO'S OWN REG 9/11 BAND")
        elif g:
            r["flags"].append("registers unreadable: %s" % g["error"][:120])

        f = (fits or {}).get(name)
        if f:
            r["fit_verdict"] = f.get("verdict")
            r["fit_note"] = f.get("note")
            r["policy_window_deg"] = f.get("window_deg")
            r["least_bad_reach_deg"] = f.get("least_bad_reach_deg")
            if f.get("verdict") == "CANNOT FIT":
                r["flags"].append("CANNOT FIT: %s" % (f.get("note") or "")[:200])

        if sid in TEMP_IDS:
            r["temporary_id"] = TEMP_IDS[sid]
            r["flags"].append("TEMPORARY ID: %s" % TEMP_IDS[sid])
        if r["zero_trust"] != "MEASURED":
            r["flags"].append("ZERO IS %s, not a reading taken on this joint" % r["zero_trust"])
        if (c.get("sign_status") or "").upper().startswith("+1 ASSUMED") or \
           (c.get("sign_status") or "").upper().startswith("-1 ASSUMED"):
            r["flags"].append("SIGN ASSUMED by mirror, never measured on this joint")
        rows.append(r)

    # Registered IDs that claim a leg joint and are not in the map at all.
    orphans = []
    mapped = {r["servo_id"] for r in rows if r["servo_id"] is not None}
    for sid, a in sorted(assigned.items()):
        jn = (a.get("joint") or "").lower()
        if sid in mapped:
            continue
        if any(w in jn for w in ("hip", "knee", "ankle")):
            orphans.append({
                "servo_id": sid, "registry_name": a.get("joint"), "since": a.get("since"),
                "source": a.get("source"), "on_bus": sid in bus_rows,
                "why": "registered as a leg joint, not in sim/unoq_leg_calib.json"
                       + ("" if sid in bus_rows else ", and NOT ON THE BUS"),
            })
    return {
        "what": "Huey's leg joints: one row per joint, every value with where it came from.",
        "generated_by": "sim/joint_table.py, foreman/microduck-assembly.34.12",
        "daemon": how,
        "registers": regs_how,
        "fits": fits_how,
        "counts_per_rev": COUNTS_PER_REV,
        "counts_per_rad": cpr,
        "counts_per_rad_source": calib.get("counts_per_rad_source"),
        "position_encoding": "sign-magnitude 16 bit (smag16): bit 15 is the sign, not two's "
                             "complement. 0x8412 is -1042, not -31726. sim/servo_regs.py smag().",
        "calib_built_at": calib.get("built_at"),
        "rows": rows,
        "orphans": orphans,
    }


def md(t):
    L = []
    A = L.append
    A("# Huey's leg joints: the table, with where every number came from")
    A("")
    A("Generated by `sim/joint_table.py` (foreman/microduck-assembly.34.12). Do not hand-edit it:")
    A("regenerate it. Positions on these servos are **sign-magnitude 16 bit** -- bit 15 is the sign,")
    A("not two's complement, so `0x8412` is `-1042` and reading it as two's complement gives -31726.")
    A("")
    A("| source | what it gave |")
    A("|---|---|")
    A("| daemon | %s |" % t["daemon"])
    A("| registers 9 / 11 / 31 / 56 | %s |" % t["registers"])
    A("| fit verdicts | %s |" % t["fits"])
    A("| map | `sim/unoq_leg_calib.json`, built %s |" % t["calib_built_at"])
    A("| counts per rad | %.4f -- %s |" % (t["counts_per_rad"], t["counts_per_rad_source"]))
    A("")
    A("## The joints")
    A("")
    A("| id | joint | sign | zero | zero is | range (counts) | deg | reg31 | fit | moved alone on camera |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for r in t["rows"]:
        rng = "%d..%d" % tuple(r["range_counts"]) if r.get("range_counts") else "-"
        A("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["servo_id"] if r["servo_id"] is not None else "NONE",
            r["joint"],
            "%+d" % r["sign"] if r.get("sign") is not None else "-",
            r.get("zero_count") if r.get("zero_count") is not None else "-",
            r.get("zero_trust"),
            rng,
            r.get("range_deg") if r.get("range_deg") is not None else "-",
            r.get("reg31_offset") if r.get("reg31_offset") is not None else "-",
            r.get("fit_verdict") or "-",
            r.get("moved_alone_on_camera"),
        ))
    A("")
    A("`sign` maps policy radians to counts: `count = zero + sign * (q - home) * counts_per_rad`.")
    A("`zero is` grades the zero from the calibration's own words: MEASURED is a reading taken on")
    A("that joint, DERIVED is arithmetic from one, ASSUMED-FIT was chosen so the policy window would")
    A("land inside the travel, ASSUMED is a mirror of the other leg.")
    A("")
    A("**The last column is PENDING on every row and that is the honest state.** No joint on this")
    A("robot has been watched moving BY ITSELF on camera since the current map was written. Until it")
    A("has, a row says which servo the map believes drives this joint, not which one does.")
    A("`sim/joint_solo.py` is the measurement; it needs a bus window.")
    A("")
    A("## What is open")
    A("")
    seen = set()
    n = 0
    for r in t["rows"]:
        for f in r["flags"]:
            key = (r["servo_id"], f[:40])
            if key in seen:
                continue
            seen.add(key)
            n += 1
            A("%d. **%s (id %s)** -- %s" % (n, r["joint"], r["servo_id"], f))
    for o in t["orphans"]:
        n += 1
        A("%d. **id %s, \"%s\"** -- %s. Registered %s, source: %s" % (
            n, o["servo_id"], o["registry_name"], o["why"], o["since"], o["source"]))
    A("")
    A("## Every row in full")
    A("")
    for r in t["rows"]:
        A("### %s -- servo %s" % (r["joint"], r["servo_id"]))
        A("")
        A("| field | value | where it came from |")
        A("|---|---|---|")
        A("| sign | %s | %s |" % (r.get("sign"), (r.get("sign_source") or "-").replace("|", "/")))
        A("| zero count | %s (pose %s) | %s |" % (
            r.get("zero_count"), r.get("zero_pose"),
            (r.get("zero_source") or "-").replace("|", "/").replace("\n", " ")))
        A("| range, counts | %s | %s |" % (
            r.get("range_counts"), (r.get("range_source") or "-").replace("|", "/").replace("\n", " ")))
        A("| daemon band | %s | %s, %s by %s |" % (
            r.get("daemon_band"), (r.get("daemon_band_source") or "-").replace("|", "/"),
            r.get("daemon_band_when"), r.get("daemon_band_who")))
        A("| regs 9 / 11 | %s / %s | read off the servo, read-only |" % (
            r.get("reg9_min_angle"), r.get("reg11_max_angle")))
        A("| reg 31 offset | %s | read off the servo, smag16 |" % r.get("reg31_offset"))
        A("| reg 56 position | %s | read off the servo at the same moment as the band |"
          % r.get("reg56_pos"))
        A("| on the bus now | %s | daemon /api/state |" % r.get("on_bus"))
        A("| registry name | %s | daemon /api/registry |" % r.get("daemon_name"))
        A("| fit | %s | %s |" % (r.get("fit_verdict"),
                                 (r.get("fit_note") or "-").replace("|", "/")))
        A("| moved alone on camera | PENDING | nothing has measured it |")
        A("")
    A("Signed foreman/microduck-assembly.34.12.")
    return "\n".join(L) + "\n"


# ---- selftest ------------------------------------------------------------------------------------
FIXTURE_CALIB = {
    "counts_per_rad": 651.8986469044033,
    "counts_per_rad_source": "spec, ASSUMED",
    "built_at": "fixture",
    "joints": {
        "left_hip_yaw": {"id": 120, "sign": 1, "zero_count": 755, "zero_pose": "STAND",
                         "zero_source": "ASSUMED-FIT 2026-10-05, NOT measured on this joint",
                         "hand_range_counts": [550, 993], "range_source": "sweep"},
        "left_hip_roll": {"id": 21, "sign": 1, "zero_count": 1165, "zero_pose": "STAND",
                          "zero_source": "ASSUMED-FIT, NOT measured", "hand_range_counts": [916, 1528],
                          "range_source": "stop"},
        "left_hip_pitch": {"id": 22, "sign": -1, "zero_count": 1259, "zero_pose": "INIT",
                           "zero_source": "Leif 2026-10-03, torque off, median of 40 reads",
                           "sign_status": "-1 MEASURED from two hand-set poses",
                           "hand_range_counts": [686, 3618], "range_source": "EEPROM"},
        "left_knee": {"id": 23, "sign": 1, "zero_count": 1195, "zero_pose": "INIT",
                      "zero_source": "Leif 2026-10-03, torque off", "hand_range_counts": [34, 2660],
                      "range_source": "EEPROM"},
        "left_ankle": {"id": 24, "sign": 1, "zero_count": 1229, "zero_pose": "INIT",
                       "zero_source": "Leif 2026-10-03, torque off", "hand_range_counts": [516, 3448],
                       "range_source": "EEPROM"},
        "right_hip_yaw": {"id": 121, "sign": 1, "zero_count": 1058, "zero_pose": "INIT",
                          "zero_source": "ASSUMED-FIT, NOT measured", "hand_range_counts": [653, 1407],
                          "range_source": "find_stops"},
        "right_hip_roll": {"id": 11, "sign": 1, "zero_count": 817, "zero_pose": "STAND",
                           "zero_source": "count read off servo 11 while Huey was held in the stand pose",
                           "hand_range_counts": [34, 2107], "range_source": "EEPROM"},
        "right_hip_pitch": {"id": 112, "sign": 1, "zero_count": 1790, "zero_pose": "INIT",
                            "zero_source": "ASSUMED-MIRROR of left_hip_pitch, NOT measured",
                            "sign_status": "+1 ASSUMED by mirror of left_hip_pitch, not measured",
                            "hand_range_counts": [23, 2274], "range_source": "find_stops",
                            "id_source": "camera: jogged +1300 counts"},
        "right_knee": {"id": 13, "sign": -1, "zero_count": 1248, "zero_pose": "INIT",
                       "zero_source": "DERIVED, NOT MEASURED, 2026-10-05",
                       "sign_status": "-1 ASSUMED by mirror of left_knee, not measured",
                       "hand_range_counts": [150, 2300], "range_source": "find_stops"},
        "right_ankle": {"id": 14, "sign": -1, "zero_count": 533, "zero_pose": "INIT",
                        "zero_source": "ASSUMED: back-calculated from the hand-held stand count",
                        "hand_range_counts": [34, 2812], "range_source": "EEPROM"},
    },
}
FIXTURE_DAEMON = {
    "state": {"bus": {"rows": [
        {"id": i, "pos": 1000, "volt": 6.8, "temp": 33, "verdict": "ok", "why": ""}
        for i in (11, 13, 14, 21, 22, 23, 24, 112, 120, 121)]}},
    "limits": {"servos": {"11": {"min": 34, "max": 2107, "source": "homing", "when": "t", "who": "w"}}},
    "registry": {"assigned": {
        "10": {"joint": "Right hip yaw", "since": "2026-10-04 13:20 CST", "source": "SERVO-IDS.md"},
        "11": {"joint": "Right hip roll", "since": "t", "source": "s"},
        "13": {"joint": "Right knee", "since": "t", "source": "s"},
        "14": {"joint": "Right ankle", "since": "t", "source": "s"},
        "21": {"joint": "Left hip roll", "since": "t", "source": "s"},
        "22": {"joint": "Left hip pitch", "since": "t", "source": "s"},
        "23": {"joint": "Left knee", "since": "t", "source": "s"},
        "24": {"joint": "Left ankle", "since": "t", "source": "s"},
        "112": {"joint": "Right hip pitch (temporary)", "since": "t", "source": "s"},
        "120": {"joint": "Left hip (temp 120)", "since": "t", "source": "s"},
        "121": {"joint": "spare / unknown joint (temp 121)", "since": "t", "source": "s"}}},
    "health": {"hz": 49.8},
}
FIXTURE_REGS = {
    "11": {"limit_lo": 34, "limit_hi": 2107, "offset_reg31": 0, "pos": 791, "zero_inside_limits": True},
    "13": {"limit_lo": 0, "limit_hi": 4095, "offset_reg31": -1042, "pos": 1270, "zero_inside_limits": True},
    "112": {"limit_lo": 0, "limit_hi": 4095, "offset_reg31": -518, "pos": 2054, "zero_inside_limits": True},
    "120": {"limit_lo": 584, "limit_hi": 952, "offset_reg31": 0, "pos": 755, "zero_inside_limits": True},
}
FIXTURE_FITS = {
    "left_hip_yaw": {"verdict": "CANNOT FIT",
                     "note": "the joint has 363 counts (31.9 deg) of usable travel and the policy "
                             "window is 626 counts (55.0 deg): short by 263 counts (23.1 deg) at ANY zero"},
    "left_hip_roll": {"verdict": "FITS", "note": "inside the measured travel"},
}


def selftest():
    """Eleven checks, no board, no network. Each one fails on a specific way this could lie."""
    fails = []

    total = [0]

    def ck(name, cond, why=""):
        total[0] += 1
        if cond:
            print("  PASS  %s" % name)
        else:
            fails.append(name)
            print("  FAIL  %s%s" % (name, (" -- " + why) if why else ""))

    t = build(FIXTURE_CALIB, FIXTURE_DAEMON, FIXTURE_REGS, FIXTURE_FITS,
              "fixture", "fixture", "fixture")
    by = {r["joint"]: r for r in t["rows"]}

    ck("ten leg joints, no more and no fewer", len(t["rows"]) == 10, "got %d" % len(t["rows"]))
    ck("every row keeps the PENDING camera column",
       all(r["moved_alone_on_camera"] == "PENDING" for r in t["rows"]))
    ck("servo 13's reg 31 of -1042 is flagged, not averaged away",
       any("REG 31 IS -1042" in f for f in by["right_knee"]["flags"]))
    ck("servo 112's reg 31 of -518 is flagged too",
       any("REG 31 IS -518" in f for f in by["right_hip_pitch"]["flags"]))
    ck("a reg 31 of 0 raises no flag",
       not any("REG 31" in f for f in by["right_hip_roll"]["flags"]))
    ck("120 CANNOT FIT and the degrees short are in the flag",
       any("CANNOT FIT" in f and "23.1 deg" in f for f in by["left_hip_yaw"]["flags"]))
    ck("112, 120 and 121 are all called temporary",
       all(by[j].get("temporary_id") for j in ("right_hip_pitch", "left_hip_yaw", "right_hip_yaw")))
    ck("ID 10 is reported as registered, not on the bus, not in the map",
       any(o["servo_id"] == 10 and not o["on_bus"] for o in t["orphans"]),
       "orphans: %r" % t["orphans"])
    ck("a measured zero is not graded ASSUMED",
       by["left_hip_pitch"]["zero_trust"] == "MEASURED", by["left_hip_pitch"]["zero_trust"])
    ck("an ASSUMED-FIT zero keeps its own word",
       by["left_hip_yaw"]["zero_trust"] == "ASSUMED-FIT", by["left_hip_yaw"]["zero_trust"])
    ck("a mirrored sign is called out",
       any("SIGN ASSUMED" in f for f in by["right_knee"]["flags"]))

    # The negative control: break one input and the table must change its mind about it. A check
    # that cannot go red is decoration.
    broken = json.loads(json.dumps(FIXTURE_REGS))
    broken["13"]["offset_reg31"] = 0
    t2 = build(FIXTURE_CALIB, FIXTURE_DAEMON, broken, FIXTURE_FITS, "f", "f", "f")
    by2 = {r["joint"]: r for r in t2["rows"]}
    ck("NEGATIVE CONTROL: with reg 31 back at 0 the flag goes away",
       not any("REG 31" in f for f in by2["right_knee"]["flags"]))

    text = md(t)
    ck("the markdown names smag16", "sign-magnitude" in text)
    ck("the markdown carries all ten joints", all(j in text for j in LEG_ORDER))

    print("\n%d of %d checks pass" % (total[0] - len(fails), total[0]))
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--live", action="store_true", help="read the daemon now")
    ap.add_argument("--snap", default=SNAP, help="a saved snapshot directory to read instead")
    ap.add_argument("--regs", action="store_true", help="read registers 9/11/31/56 off the servos (READ-ONLY)")
    ap.add_argument("--calib", default=CALIB)
    ap.add_argument("--write", action="store_true", help="write docs/HUEY-JOINT-TABLE.{md,json}")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    calib = json.load(open(a.calib))
    daemon, how = load_daemon(a.live, a.snap)
    if daemon is None:
        print("CANNOT DETERMINE: %s" % how)
        return 2

    regs, regs_how = daemon.get("regs"), "from the snapshot taken with the bus idle"
    if a.regs:
        ids = [c["id"] for c in calib["joints"].values()
               if isinstance(c, dict) and c.get("id") is not None]
        regs, regs_how = read_regs(sorted(ids))
        if regs is None:
            regs_how = "CANNOT DETERMINE: " + regs_how
    elif regs is None:
        regs_how = "CANNOT DETERMINE: not read, and the snapshot has no regs.json"

    fits, fits_how = fit_table(a.calib)
    if fits is None:
        fits_how = "CANNOT DETERMINE: " + fits_how

    t = build(calib, daemon, regs, fits, how, regs_how, fits_how)
    text = md(t)
    if a.write:
        open(DOCJSON, "w").write(json.dumps(t, indent=1) + "\n")
        open(DOC, "w").write(text)
        print("wrote %s and %s" % (os.path.relpath(DOC, ROOT), os.path.relpath(DOCJSON, ROOT)))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
