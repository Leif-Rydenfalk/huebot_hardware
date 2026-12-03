#!/usr/bin/env python3
"""Read the registers that define a servo's COUNT FRAME, so a saved zero can be trusted or not.

A zero_count is only meaningful in the frame the servo was reporting when it was measured. Three
registers move that frame, and when any of them changes, every count recorded before it is stale:

    9 / 11   minimum and maximum angle limit. These are the band a saved zero gets checked against,
             and they LIE when they were taken from a pose where the body blocked the limb --
             measured 2026-10-05: servo 121's band spanned 89 counts and its real travel is 754.
    31       position correction (offset). Changing this shifts every count the servo reports.
             This is the one that silently invalidates a zero.
    56       present position, so the reading and the frame come from the same moment.

    python3 sim/servo_regs.py                 # every mapped joint
    python3 sim/servo_regs.py --ids 13,23     # two servos
    python3 sim/servo_regs.py --json

Written because this was the third hand-rolled register read in one session
(`eeprom_limits.py`, `ranges.py`, and one more about to be). Signed foreman/microduck-assembly.34.9.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import unoq_leg_real as UL                                 # noqa: E402

COUNTS_PER_DEG = UL.COUNTS_PER_RAD * 3.141592653589793 / 180.0


def u16(b):
    return b[0] | (b[1] << 8)


def smag(v):
    """Sign-magnitude 16-bit -> signed int. This firmware puts the sign in bit 15, not two's
    complement: 0x8003 is -3, and reading it as two's complement gives -32765."""
    return -(v & 0x7FFF) if (v & 0x8000) else v



# The registers that decide how HARD a servo pushes and when it gives up, from the vendor's own
# memory table: research/hd1910-servo-2026-09-17/feetech-magnetic-memory-2026-10-01.txt. Read, not
# remembered -- every address and unit below is a line of that file.
#
# The one that matters most is the overload trio. Exceed reg 36 (default 80 % of max torque) for
# reg 35 (default 200 = 2.0 s) and the servo enters overload protection, after which it outputs
# only reg 34 (default 20 % of max torque) until the load goes away. A joint that stalls partway
# to a commanded pose and then refuses a fresh command looks exactly like that, and nothing in the
# position telemetry says it happened.
#
# Reg 16 is the EEPROM max torque and is COPIED INTO REG 48 AT POWER-UP. It is NOT a clamp on a
# later write to 48: measured 2026-10-05 with --cap-ladder, servo 13 (reg 16 = 300) accepts 700 in
# reg 48 exactly as servo 23 (reg 16 = 1000) does. Whether the servo's OUTPUT then honours 48 or 16
# is a different question and this tool cannot answer it -- that needs a stalled joint and reg 60.
TORQUE_REGS = [
    (16, 2, "max_torque",        "EEPROM 0..1000, 1000 = 100% of stall. Copied to reg 48 at power-up."),
    (48, 2, "torque_limit_ram",  "RAM 0..1000. This is what the raw door's `cap` writes."),
    (21, 1, "pos_P",             "position loop proportional coefficient"),
    (22, 1, "pos_D",             "position loop derivative coefficient"),
    (23, 1, "pos_I",             "position loop integral coefficient"),
    (24, 1, "min_startup_force", "0.001 of stall; 10 = 1%"),
    (25, 1, "integral_limit",    "max integral = value * 4; 0 disables"),
    (26, 1, "deadzone_cw",       "steps, default 1, max 32"),
    (27, 1, "deadzone_ccw",      "steps, default 1, max 32"),
    (28, 2, "protect_current",   "6.5 mA per unit, max 511"),
    (34, 1, "protect_torque",    "percent of max torque OUTPUT once overload protection trips"),
    (35, 1, "protect_time",      "10 ms per unit; default 200 = 2.0 s above the overload threshold"),
    (36, 1, "overload_torque",   "percent of max torque that STARTS the protection timer"),
    (38, 1, "overcurrent_time",  "10 ms per unit"),
]

# The vendor defaults, for spotting a servo that was changed. From the same table.
TORQUE_DEFAULTS = {"max_torque": 1000, "deadzone_cw": 1, "deadzone_ccw": 1,
                   "protect_torque": 20, "protect_time": 200, "overload_torque": 80,
                   "overcurrent_time": 200}


def read_torque_regs(bus, sid):
    """Every torque and protection register for one servo, by address, read-only."""
    row = {}
    for addr, n, name, _why in TORQUE_REGS:
        try:
            d = bus.read_reg(sid, addr, n)
            row[name] = u16(d) if n == 2 else int(d[0])
        except Exception as e:                             # noqa: BLE001
            row[name] = None
            row.setdefault("errors", {})[name] = repr(e)[:60]
    return row


# How high can the torque limit actually be set, per servo? Three ceilings sit between an ask and
# reg 48 and only a read-back separates them:
#   the tool's own refusal, the daemon's `raw_cap_max()` (servo-bus-control src/bus.rs:3022,
#   default 700), and the servo's EEPROM reg 16. The ladder asks for each value and reads 48 back.
# It needs torque ON, because servo-bus-control's raw door injects its cap write only in front of a
# torque-on (src/rawgate.rs:115). So the goal is set to WHERE THE JOINT ALREADY IS first: the servo
# holds its own position for the length of one read and cannot move anywhere.
CAP_LADDER = (150, 250, 300, 500, 700, 1000)


def cap_ladder(sid, asks=CAP_LADDER, settle=0.15):
    """Ask for each cap, read reg 48 back. Returns rows of {ask, got} and leaves torque OFF."""
    import time
    rows = []
    for ask in asks:
        tr = UL.DaemonTransport(cap=int(ask), who="servo_regs cap-ladder")
        bus = UL.LegBus(tr, [sid])
        try:
            pos = bus.read_reg(sid, 56, 2)
            if pos is None:
                rows.append({"ask": ask, "got": None, "why": "no position read; nothing was written"})
                continue
            # goal = present position, so torque-on holds still rather than moving to a stale goal
            bus.tr.batch(bus.sync(42, [(sid, [pos[0], pos[1]])]))
            bus.torque(True)
            time.sleep(settle)
            d = bus.read_reg(sid, 48, 2)
            rows.append({"ask": ask, "got": None if d is None else u16(d),
                         "held_at": u16(pos)})
        finally:
            bus.torque_off_verified()
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", default="", help="comma-separated servo ids; default is every mapped joint")
    ap.add_argument("--ladder", action="store_true",
                    help="ask for each cap in %s and read reg 48 BACK, so the real ceiling names "
                         "itself. Torque is turned on against the joint's OWN present position and "
                         "off again after each step; no goal moves and no EEPROM is written."
                         % (CAP_LADDER,))
    ap.add_argument("--torque", action="store_true",
                    help="read the torque, gain and OVERLOAD PROTECTION registers instead of the "
                         "count-frame ones, and say which differ between servos or from the "
                         "vendor default. Read-only.")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    UL.set_joints("all")
    calib = UL.load_calib()
    by_id = {}
    for n in UL.JOINTS:
        j = calib["joints"][n]
        if j.get("id") is not None:
            by_id[int(j["id"])] = (n, j)
    # a joint pulled out of the map still has an id and still has a frame worth reading
    for k, v in calib.get("joints", {}).items():
        pass
    for k, v in calib.items():
        if k.endswith("_removed") and isinstance(v, dict) and v.get("id") is not None:
            by_id.setdefault(int(v["id"]), (k, v))

    ids = [int(x) for x in a.ids.split(",") if x.strip()] if a.ids else sorted(by_id)
    tr = UL.DaemonTransport(cap=0, who="servo_regs")
    bus = UL.LegBus(tr, [])

    out = {}
    for sid in ids:
        nm, j = by_id.get(sid, ("unmapped", {}))
        row = {"joint": nm, "zero_count": j.get("zero_count"),
               "zero_in_calib": j.get("zero_count") is not None}
        try:
            lo = u16(bus.read_reg(sid, 9, 2))
            hi = u16(bus.read_reg(sid, 11, 2))
            off = smag(u16(bus.read_reg(sid, 31, 2)))
            pos = u16(bus.read_reg(sid, 56, 2))
            row.update(limit_lo=lo, limit_hi=hi, span=hi - lo,
                       span_deg=round((hi - lo) / COUNTS_PER_DEG, 1),
                       offset_reg31=off, pos=pos,
                       pos_inside_limits=bool(lo <= pos <= hi))
            z = j.get("zero_count")
            if z is not None:
                row["zero_inside_limits"] = bool(lo <= z <= hi)
                row["zero_minus_lo"] = z - lo
                row["zero_minus_hi"] = z - hi
        except Exception as e:                             # noqa: BLE001
            row["error"] = repr(e)
        out[sid] = row

    if a.ladder:
        lad = {}
        for sid in ids:
            lad[sid] = {"joint": out[sid]["joint"],
                        "max_torque_reg16": read_torque_regs(bus, sid).get("max_torque"),
                        "rows": cap_ladder(sid)}
        if a.json:
            print(json.dumps({"what": "what an ask for `cap` actually lands in reg 48",
                              "asks": list(CAP_LADDER), "servos": lad}, indent=1))
            return 0
        print("%-5s %-17s %-9s %s" % ("id", "joint", "reg16", " ".join("%6s" % x for x in CAP_LADDER)))
        for sid in ids:
            L = lad[sid]
            got = {r["ask"]: r["got"] for r in L["rows"]}
            print("%-5s %-17s %-9s %s" % (sid, L["joint"][:17], L["max_torque_reg16"],
                                          " ".join("%6s" % ("--" if got.get(x) is None else got[x])
                                                   for x in CAP_LADDER)))
        print()
        for sid in ids:
            L = lad[sid]
            tops = [r["got"] for r in L["rows"] if r["got"] is not None]
            if not tops:
                print("%-5s nothing read back; CANNOT DETERMINE" % sid)
                continue
            top = max(tops)
            binds = "reg 16" if top == L["max_torque_reg16"] else "something above reg 16"
            print("%-5s %-17s highest reg 48 reached %-5s -- the ceiling here is %s"
                  % (sid, L["joint"][:17], top, binds))
        return 0

    if a.torque:
        tq = {sid: read_torque_regs(bus, sid) for sid in ids}
        if a.json:
            print(json.dumps({"what": "torque and protection registers", "regs": TORQUE_REGS,
                              "defaults": TORQUE_DEFAULTS, "servos": tq}, indent=1))
            return 0
        cols = [n for _, _, n, _ in TORQUE_REGS]
        print("%-5s %-17s %s" % ("id", "joint", " ".join("%8s" % c[:8] for c in cols)))
        for sid in ids:
            r = tq[sid]
            print("%-5s %-17s %s" % (sid, out[sid]["joint"][:17],
                                     " ".join("%8s" % ("--" if r.get(c) is None else r[c]) for c in cols)))
        # A difference between servos is a finding even when every value is legal.
        odd = {c: sorted({r.get(c) for r in tq.values()}) for c in cols}
        dis = {c: v for c, v in odd.items() if len(v) > 1}
        print()
        if dis:
            for c, v in dis.items():
                print("DIFFERS across servos: %-18s %s" % (c, v))
        else:
            print("every servo agrees on all %d registers" % len(cols))
        off = {c: (TORQUE_DEFAULTS[c], odd[c]) for c in TORQUE_DEFAULTS
               if any(x is not None and x != TORQUE_DEFAULTS[c] for x in odd[c])}
        for c, (d, v) in off.items():
            print("NOT THE VENDOR DEFAULT: %-18s default %-6s found %s" % (c, d, v))
        if not off:
            print("every register that has a vendor default is AT its default")
        return 0

    if a.json:
        print(json.dumps(out, indent=1))
        return 0
    print("%-4s %-18s %6s %6s %6s %7s %7s %7s %6s" %
          ("id", "joint", "lo", "hi", "span", "deg", "off31", "pos", "zero"))
    for sid in ids:
        r = out[sid]
        if "error" in r:
            print("%-4s %-18s  %s" % (sid, r["joint"][:18], r["error"][:60]))
            continue
        print("%-4s %-18s %6d %6d %6d %7.1f %7d %7d %6s%s" %
              (sid, r["joint"][:18], r["limit_lo"], r["limit_hi"], r["span"], r["span_deg"],
               r["offset_reg31"], r["pos"], r["zero_count"],
               "" if r.get("zero_inside_limits", True) else "  <- ZERO OUTSIDE THE BAND"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
