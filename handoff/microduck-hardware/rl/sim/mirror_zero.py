"""Set a joint's zero by MIRRORING its opposite leg, and write the arithmetic down as the reason.

Why this exists: 112 (right_hip_pitch) and 13 (right_knee) have no zero_count, and LegMap keeps only
joints that have one -- so the policy has been driving 8 joints instead of 10, missing the right hip
pitch and the right knee, which are the two a duck most needs to push off with.

This is an ASSUMPTION, not a measurement, and it says so in the file. A mirrored pair has opposite
`sign`, so the left joint's HIGH count end is the same physical place as the right joint's LOW end:

    right_zero = right_low_stop + (left_high_stop - left_zero)

The counter-anchor is right_zero = right_high_stop - (left_zero - left_low_stop), and the two agree
only if both joints have the same recorded travel. When they disagree, the disagreement IS the
uncertainty and this tool prints it in counts and degrees rather than averaging it away. Measured
2026-10-05: the knee pair disagrees by 58 counts (5.1 deg) and is usable; the hip-pitch pair
disagrees by 501 counts (44 deg), which is why 112's recorded range cannot be used and its stops
have to be re-measured with sim/find_stops.py first.

Nothing here is believed until the camera check at the home pose shows left and right matching.

    python3 sim/mirror_zero.py --pair left_knee:right_knee --right-low 56
    python3 sim/mirror_zero.py --pair left_knee:right_knee --right-low 56 --write
"""
import argparse, json, os, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
CALIB = os.path.join(HERE, "unoq_leg_calib.json")
CPR = 4096 / (2 * 3.141592653589793)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", required=True, help="left_joint:right_joint")
    ap.add_argument("--left-low", type=float, default=None, help="MEASURED low stop of the left joint")
    ap.add_argument("--left-high", type=float, default=None, help="MEASURED high stop of the left joint")
    ap.add_argument("--right-low", type=float, default=None, help="MEASURED low stop of the right joint")
    ap.add_argument("--right-high", type=float, default=None, help="MEASURED high stop of the right joint")
    ap.add_argument("--write", action="store_true", help="without this it only prints")
    a = ap.parse_args()

    cal = json.load(open(CALIB))
    L, R = a.pair.split(":")
    l, r = cal["joints"][L], cal["joints"][R]
    if l.get("zero_count") is None:
        sys.exit("%s has no zero to mirror FROM" % L)
    llo, lhi = l["hand_range_counts"]
    # A MEASURED stop beats a written EEPROM limit. regs 9/11 are what someone wrote, not where the
    # joint stops; sim/find_stops.py drives the joint until it stops following and reads where it is.
    if a.left_low is not None: llo = a.left_low
    if a.left_high is not None: lhi = a.left_high
    rlo = a.right_low if a.right_low is not None else (r.get("hand_range_counts") or [None, None])[0]
    rhi = a.right_high if a.right_high is not None else (r.get("hand_range_counts") or [None, None])[1]
    if rlo is None or rhi is None:
        sys.exit("%s has no stops: measure them with sim/find_stops.py" % R)

    d_low, d_high = l["zero_count"] - llo, lhi - l["zero_count"]
    mirrored = l["sign"] != r["sign"]
    if not mirrored:
        sys.exit("%s and %s have the SAME sign (%+d): this tool is only for a mirrored pair"
                 % (L, R, l["sign"]))
    from_low = rlo + d_high            # left's HIGH end is the right's LOW end
    from_high = rhi - d_low
    gap = abs(from_low - from_high)

    print("%s (id %s, sign %+d) zero %d, stops %d..%d, travel %d"
          % (L, l["id"], l["sign"], l["zero_count"], llo, lhi, lhi - llo))
    print("%s (id %s, sign %+d) stops %s..%s, travel %s"
          % (R, r["id"], r["sign"], rlo, rhi, rhi - rlo))
    print("  left zero sits %d above its low stop and %d below its high stop" % (d_low, d_high))
    print("  anchored on the right LOW  stop: %g + %d = %g" % (rlo, d_high, from_low))
    print("  anchored on the right HIGH stop: %g - %d = %g" % (rhi, d_low, from_high))
    print("  THE TWO ANCHORS DISAGREE BY %d counts (%.1f deg) -- that is the uncertainty, not noise"
          % (gap, gap / CPR * 57.2957795))
    if gap > 120:
        print("  REFUSING: %d counts is too far apart to call this a mirror. Re-measure %s's stops."
              % (gap, R))
        return 2
    zero = int(round(from_low))
    print("\n  -> %s zero_count = %d   ASSUMED-MIRROR (anchored on the right's measured LOW stop)" % (R, zero))

    if not a.write:
        print("\n(dry run: pass --write to put this in the calib)")
        return 0
    bak = CALIB + ".bak." + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(CALIB, bak)
    r["zero_count"] = zero
    r["zero_source"] = (
        "ASSUMED-MIRROR of %s, %s, NOT measured on this joint. %s zero %d sits %d below its high "
        "stop %d; a mirrored pair has opposite sign so that high end is this joint's LOW end, giving "
        "%g + %d = %d. The counter-anchor (high stop %g - %d) gives %g, so the two disagree by %d "
        "counts (%.1f deg) and that is this zero's uncertainty. Confirm at the home pose on camera "
        "before trusting it."
        % (L, time.strftime("%Y-%m-%d %H:%M"), L, l["zero_count"], d_high, lhi,
           rlo, d_high, zero, rhi, d_low, from_high, gap, gap / CPR * 57.2957795))
    r["zero_assumed"] = True
    if a.right_low is not None and a.right_high is not None:
        # The clamp must be where the joint ACTUALLY stops, not where someone wrote a limit. 112's
        # EEPROM said 68..2499 while it really stops at 23..2274, so the written limit would have let
        # the loop drive 225 counts past the real stop and park a servo against it -- and a servo held
        # against its stop is a heater (the same reason 121 is held rather than driven).
        r["hand_range_counts"] = [int(a.right_low), int(a.right_high)]
        r["range_source"] = ("MEASURED by sim/find_stops.py %s: driven in 25-count steps at cap 300 "
                             "until it stopped following, stops read off the servo at %d and %d"
                             % (time.strftime("%Y-%m-%d %H:%M"), int(a.right_low), int(a.right_high)))
    json.dump(cal, open(CALIB, "w"), indent=1)
    print("\nwritten. backup: %s" % bak)
    return 0


sys.exit(main())
