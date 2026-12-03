"""The half-duplex servo bus of robot-hat rev B at 1 Mbps: DESIGN.md 6.2.

THE QUESTION. Fifteen Feetech HD-1910-C001 hang off one wire driven by an
SN74LVC1G126 on the hat. At 1 Mbps a bit is 1000 ns. Does the far servo see a
clean edge and legal levels, does the hat see the servo's reply, and what
happens in the moment both ends drive?

WHAT IS MODELLED, and where each number comes from, is in `const()` below.
Every figure is either quoted from a fetched datasheet in `research/`, measured
off the routed board in `out/microduck_head_board_revb.kicad_pcb`, or copied
from `wiring/CABLES.md`. The four numbers nobody has measured yet -- servo
input capacitance, cable Z0, cable delay and the clamp diode's capacitance --
are swept across the bounds DESIGN.md 6.2 states, and they are declared with
`assume()` so they print as ASSUMED and not as facts.

THE DRIVER MODEL, AND THE TWO WAYS IT IS DELIBERATELY CONSERVATIVE. U2's
output is a pair of conductances, one to VCC of 1/29.17 S and one to ground of
1/22.92 S, both read off SCES224S section 5.5 (VOH min 2.3 V at IOH = -24 mA
and VOL max 0.55 V at IOL = 24 mA, both at VCC = 3 V). Each conductance is
scaled by its control node's voltage, so a FET turning on over the control's
edge turns on over that edge here too, and with both controls at zero the
output is genuinely open. `driver-voh-check` and `driver-vol-check` run TI's
own load at TI's own 3.0 V and assert the model lands on TI's own number, so
the driver is calibrated before it is used for anything.

  1. Those two resistances are the 3.0 V figures and the bus runs at 3.3 V,
     where the real part is stronger. Every rise time here is therefore
     slower than the part's, not faster.
  2. The output's own transition time is not published anywhere in SCES224S:
     the sheet gives tpd (1 to 4.5 ns at 3.3 V) and an input slew limit, not
     an output slew. It is swept. A FAST edge is the pessimistic case for
     ringing on an unterminated line and the optimistic one for rise time,
     so both ends of the sweep are run and both are reported.

WHAT IS NOT MODELLED, so an absence is never read as a pass:
  * the servo's input structure beyond one capacitance. Whether it has a
    series resistor, a pull-up of its own or a Schmitt input is in no fetched
    document.
  * DC leakage on the bus. Fifteen unknown servo input currents cannot be
    simulated; the arithmetic bound they have to meet is in the report.
  * the connectors. Sixteen AMP 2.0-3P mates are 16 discontinuities this
    model draws as ideal joins.
  * crosstalk from SERVO_V in the same 3-wire jacket, and the ground return's
    inductance under a 30 A stall. Both need a coupled model, which is 6.1's
    job and not this file's.
"""

import math

from cespice import Circuit

# ---------------------------------------------------------------- the sources
SCES224 = ("TI SN74LVC1G126 datasheet SCES224S, revised August 2026, fetched "
           "to research/ti-lvc1g-buffers-2026-09-18/sn74lvc1g126-SCES224.pdf "
           "(sha256 c73611ec...89cadf)")
SCES223 = ("TI SN74LVC1G125 datasheet SCES223U, revised August 2026, fetched "
           "to research/ti-lvc1g-buffers-2026-09-18/sn74lvc1g125-SCES223.pdf "
           "(sha256 65afa3f9...994e4c)")
HD = ("Feetech HD-1910-C001 PRODUCT SPECIFICATION edition A/0 dated "
      "2026-09-07, research/hd1910-servo-2026-09-17/, page 7/7 section 12 "
      "'Interface Definition', control signal parameter table")
BOARD = ("measured 2026-09-18 off out/microduck_head_board_revb.kicad_pcb "
         "through ce-pcb/bin/pcb (pcbnew GetLength per track, summed per net)")
CABLES = ("wiring/CABLES.md, the 2026-09-02 measure.py run: hop lengths "
          "35, 60, 50, 165, 35, 120 mm down the head string and "
          "40, 65, 125, 20, 95 mm down each leg, 1155 mm of chain in all")
DESIGN62 = "electronics/robot-hat-revb/DESIGN.md section 6.2, pass limits"

# ------------------------------------------------------- the fixed electricals
VCC = 3.3                    # DESIGN.md R8: both gates at 3.3 V
BIT = 1e-6                   # 1 Mbps, HD research README section 3
EDGE = 2e-9                  # the driver's own output edge, swept; see header

# The 16 cable hops, in metres, as the wiring measurement wrote them.
HEAD = [0.035, 0.060, 0.050, 0.165, 0.035, 0.120]     # hat -> 34 33 32 31 30 -> hub
LEG = [0.040, 0.065, 0.125, 0.020, 0.095]             # hub -> 20 21 22 23 24
HEAD_IDS = ["n34", "n33", "n32", "n31", "n30", "hub"]
LEFT_IDS = ["n20", "n21", "n22", "n23", "n24"]
RIGHT_IDS = ["n10", "n11", "n12", "n13", "n14"]
SERVOS = HEAD_IDS[:5] + LEFT_IDS + RIGHT_IDS          # 15 taps, hub is the hub
CABLE_M = sum(HEAD) + 2 * sum(LEG)                    # 1.155 m


def _levels_pwl(levels, enable_to, bit=BIT, edge=EDGE, vcc=VCC):
    """The two gate-drive controls for a byte, as PWL point lists.

    `levels` is the line level per bit slot, so a 0x55 frame LSB-first is
    start 0, then 1 0 1 0 1 0 1 0, then stop 1. `enable_to` is when TXEN
    drops: after it, both controls are at zero and the output is open.
    `edge` is the driver's own output transition, and it is what these ramps
    carry into the conductances in `_driver`.
    """
    hi, lo = [], []

    def val(k):
        t = k * bit
        if t >= enable_to:
            return 0.0, 0.0
        return (vcc, 0.0) if levels[k] else (0.0, vcc)

    h0, l0 = val(0)
    hi.append((0.0, h0))
    lo.append((0.0, l0))
    for k in range(1, len(levels) + 1):
        t = k * bit
        nh, nl = val(k) if k < len(levels) else (0.0, 0.0)
        ph, pl = val(k - 1)
        if nh != ph:
            hi.append((t - edge / 2, ph))
            hi.append((t + edge / 2, nh))
        if nl != pl:
            lo.append((t - edge / 2, pl))
            lo.append((t + edge / 2, nl))
    end = (len(levels) + 1) * bit
    hi.append((end, hi[-1][1]))
    lo.append((end, lo[-1][1]))
    return hi, lo


def _driver(c, tag, out, ctl_hi, ctl_lo, rh, rl, vcc=VCC):
    """A push-pull CMOS output as two control-scaled conductances.

    High side: i = (V(mid) - V(out)) * V(ctl_hi)/vcc / rh, so at full control
    it is a resistor of `rh` and at zero control it is open. The low side is
    the mirror. The 0 V source `v<tag>_sense` sits in the high-side path so
    the current the gate sources reads back as i(v<tag>_sense) -- which is
    what the contention circuits grade against the 50 mA absolute maximum.
    """
    mid = f"{tag}_mid"
    c.V(f"{tag}_sense", "vcc", mid, dc=0)
    c.B(f"{tag}h", mid, out,
        i="(v(%s)-v(%s))*v(%s)/%.8g/%.8g" % (mid, out, ctl_hi, vcc, rh))
    c.B(f"{tag}l", out, "0",
        i="v(%s)*v(%s)/%.8g/%.8g" % (out, ctl_lo, vcc, rl))


def _common(name, why, vcc=VCC):
    c = Circuit(name, "robot-hat rev B servo bus at 1 Mbps", why=why)
    c.V("cc", "vcc", "0", dc=vcc)
    # SCES224S 5.5 and 5.3, quoted in place.
    rh = c.const("rdrv_high_ohm", (3.0 - 2.3) / 0.024, "ohm",
                 SCES224 + ", section 5.5: VOH min 2.3 V at IOH = -24 mA, "
                 "VCC = 3 V. (3.0 - 2.3) / 0.024")
    rl = c.const("rdrv_low_ohm", 0.55 / 0.024, "ohm",
                 SCES224 + ", section 5.5: VOL max 0.55 V at IOL = 24 mA, "
                 "VCC = 3 V. 0.55 / 0.024")
    c.const("ci_lvc_pF", 4.0, "pF",
            SCES224 + " and " + SCES223 + ", section 5.5: Ci = 4 pF typ at "
            "VI = VCC or GND, VCC = 3.3 V")
    c.const("vih_servo_V", 2.0, "V", HD + ": 'Signal high Voltage | 2V-5V'")
    c.const("vil_servo_V", 0.45, "V",
            HD + ": 'Signal Low Voltage | 0.0V-0.45V'")
    c.const("bit_ns", BIT * 1e9, "ns",
            "1 Mbps, HD-1910-C001 default baud "
            "(research/hd1910-servo-2026-09-17/README.md section 3)")
    return c, rh, rl


def _bus(c, rh, rl, ctl_hi, ctl_lo, *, r6, rpu, ctap_pF, cd1_pF,
         z0, delay_ns_m, distributed=True):
    """Build the hat end plus the cable tree. Returns nothing; nodes are named.

    Nodes: `y` is U2.Y = U3.A = R1 = the DATA_BUF copper. `data` is dxl/DATA
    after R6, where D1 sits. Then one node per servo, plus `hub` for the
    passive trunk hub where the legs branch (DESIGN.md R10).
    """
    _driver(c, "u2", "y", ctl_hi, ctl_lo, rh, rl)
    c.R("pu", "vcc", "y", rpu)
    # The DATA_BUF copper and U3.A's input, lumped: 22.23 mm of 0.25 mm track
    # is 0.13 ns of delay against a 20 ns edge, so it is a capacitance.
    cb = c.assume("c_board_pF", 1.4, "pF",
                  "22.23 + 9.97 = 32.20 mm of 0.25 mm track (" + BOARD + ") as "
                  "microstrip over the B.Cu pour: w/h = 0.25/1.53, er 4.3 "
                  "assumed for FR-4, Z0 = (87/sqrt(er+1.41))*ln(5.98h/(0.8w+t)) "
                  "= 133 ohm and eps_eff 3.0, so 43 pF/m x 32.2 mm = 1.4 pF. "
                  "The stackup and er are not from a fetched JLCPCB page")
    c.C("board", "y", "0", cb * 1e-12)
    c.C("u3in", "y", "0", 4e-12)
    c.R("6", "y", "data", max(r6, 1e-3))
    c.C("d1", "data", "0", cd1_pF * 1e-12)

    ct = ctap_pF * 1e-12
    if distributed:
        prev = "data"
        for hop, node in zip(HEAD, HEAD_IDS):
            c.tline(f"h{node}", prev, node, z0=z0, length=hop,
                    delay_per_m=delay_ns_m * 1e-9)
            prev = node
        for side, ids in (("l", LEFT_IDS), ("r", RIGHT_IDS)):
            prev = "hub"
            for hop, node in zip(LEG, ids):
                c.tline(f"{side}{node}", prev, node, z0=z0, length=hop,
                        delay_per_m=delay_ns_m * 1e-9)
                prev = node
        for node in SERVOS:
            c.C(f"t{node}", node, "0", ct)
    else:
        # The same cable as one lump: its whole capacitance, delay/Z0 per
        # metre, plus the 15 taps, on one node. `tree-lumped-worst` grades
        # this against the distributed answer.
        c_cable = CABLE_M * (delay_ns_m * 1e-9) / z0
        c.C("cable", "data", "0", c_cable + 15 * ct)
        for node in SERVOS:
            c.R(f"tie{node}", "data", node, 1e-3)


def _bus_consts(c, ctap_pF, cd1_pF, z0, delay_ns_m, r6, rpu):
    c.assume("c_servo_in_pF", ctap_pF, "pF",
             "the HD-1910-C001 spec sheet states no input capacitance (its "
             "page 7/7 gives levels and 1 kHz update rate only), so this is "
             "swept over 10 to 30 pF per DESIGN.md 6.2 and the task. An LCR "
             "meter on one servo lead replaces it")
    c.assume("c_clamp_pF", cd1_pF, "pF",
             "D1 is BZT52C5V1S-7-F, Diodes, SOD-323 (LCSC C151348 page "
             "fetched 2026-09-18). Its own datasheet was not obtained; the "
             "same maker's 500 mW SOD-123 family MMSZ5221B-MMSZ5259B "
             "(DS18010 Rev 28-2, research/bzt52c-zener-2026-09-18/, Figure 4 "
             "Total Capacitance vs Nominal Zener Voltage, TJ 25 C, f 1 MHz) "
             "puts a 5.1 V zener near 90 pF at VR = 1 V. Swept 0 to 100 pF")
    c.assume("cable_z0_ohm", z0, "ohm", DESIGN62 + ": Z0 swept 60 to 150 ohm. "
             "No TDR has been run on a servo lead")
    c.assume("cable_delay_ns_per_m", delay_ns_m, "ns/m",
             DESIGN62 + ": delay swept 4 to 6 ns/m")
    c.const("cable_length_m", CABLE_M, "m", CABLES)
    c.const("r6_ohm", r6, "ohm",
            "R6, the 0402 series link between the buffer node and J3.1/J4.1. "
            "notes/04-skeptic.md S4 demand 3: run 6.2 at 0, 33 and 150 ohm "
            "and choose the fitted value from the result")
    c.const("r_pullup_ohm", rpu, "ohm",
            "R1. DESIGN.md R8: 10 k in pin-7 mode, 1 k in auto mode")


# ----------------------------------------------------------- the driver checks
def _driver_check(high):
    """TI's own load condition, so the driver model is calibrated not guessed."""
    side = "voh" if high else "vol"
    vcc = 3.0                      # TI's own test condition for these rows
    c, rh, rl = _common(
        f"driver-{side}-check",
        f"the driver model must reproduce SCES224S's own {side.upper()} figure "
        f"under SCES224S's own load and its own 3.0 V, or nothing downstream "
        f"of it means anything",
        vcc=vcc)
    c.const("vcc_test_V", vcc, "V",
            SCES224 + ", section 5.5: the -24 mA and 24 mA rows are specified "
            "at VCC = 3 V, not at 3.3 V")
    load = c.const("load_ohm",
                   (2.3 / 0.024) if high else ((vcc - 0.55) / 0.024), "ohm",
                   SCES224 + ", section 5.5: the load that draws "
                   "%s24 mA at the stated %s. High side: 2.3 V across it to "
                   "ground. Low side: the rest of the 3.0 V rail above 0.55 V"
                   % ("-" if high else "", side.upper()))
    lvl = [1, 1] if high else [0, 0]
    hi, lo = _levels_pwl(lvl, enable_to=3 * BIT, vcc=vcc)
    c.V("ch", "ctlh", "0", pwl=hi)
    c.V("cl", "ctll", "0", pwl=lo)
    _driver(c, "u2", "y", "ctlh", "ctll", rh, rl, vcc=vcc)
    if high:
        c.R("load", "y", "0", load)
    else:
        c.V("src", "vsrc", "0", dc=vcc)
        c.R("load", "vsrc", "y", load)
    c.tran(1e-9, 1.5e-6, maxstep=5e-9)
    c.measure("v_out_V", "at_of('v(y)', 1.2e-6)", "V",
              why="the settled output into TI's stated load")
    c.measure("i_out_mA", "abs(at_of('v(y)', 1.2e-6) - %g) / %g * 1e3"
                          % (0.0 if high else vcc, load), "mA",
              why="the current that load actually drew, to prove the test "
                  "condition was met and not merely intended")
    c.assert_("v_out_V", "between", (2.25, 2.35) if high else (0.50, 0.60),
              why=SCES224 + ": the datasheet number is %s V. Outside 0.05 V "
                  "of it the driver model is not the part."
                  % ("2.3" if high else "0.55"))
    c.assert_("i_out_mA", "between", (23.0, 25.0),
              why="TI's condition is 24 mA. A model graded at the wrong "
                  "current is not calibrated at all")
    c.plot(f"{side} into TI's load", ["v(y)"], "volts")
    return c


# -------------------------------------------------------------- the bus corner
def _corner(name, why, *, ctap, cd1, z0, delay, r6=0.0, rpu=10e3,
            distributed=True, maxstep=4e-11, tedge=EDGE):
    """One rising and one falling edge in the middle of a 0x55 frame."""
    c, rh, rl = _common(name, why)
    _bus_consts(c, ctap, cd1, z0, delay, r6, rpu)
    c.assume("t_driver_edge_ns", tedge * 1e9, "ns",
             "SCES224S gives tpd (1 to 4.5 ns at 3.3 V) and an INPUT slew "
             "limit, and no output transition time. Swept 1 to 4 ns: a fast "
             "edge is the pessimistic case for ringing and the optimistic one "
             "for rise time, so both ends are run")
    levels = [0, 1, 0]
    hi, lo = _levels_pwl(levels, enable_to=10 * BIT, edge=tedge)
    c.V("ch", "ctlh", "0", pwl=hi)
    c.V("cl", "ctll", "0", pwl=lo)
    _bus(c, rh, rl, "ctlh", "ctll", r6=r6, rpu=rpu, ctap_pF=ctap,
         cd1_pF=cd1, z0=z0, delay_ns_m=delay, distributed=distributed)
    c.tran(1e-10, 2.6e-6, maxstep=maxstep)

    far = "v(n24)"
    c.measure("t_rise_far_ns", f"edge_of({far!r}, 0.33, 2.97, 0.9e-6, 1.95e-6)*1e9",
              "ns", why="10-90 % of 3.3 V at the end of the left leg, the "
                       "electrically farthest servo")
    c.measure("t_fall_far_ns", f"edge_of({far!r}, 2.97, 0.33, 1.9e-6, 2.6e-6)*1e9",
              "ns", why="90-10 % at the same node")
    c.measure("v_high_sample_V", f"at_of({far!r}, 1.5e-6)", "V",
              why="the level at the middle of the high bit, which is where a "
                  "UART actually samples it")
    c.measure("v_low_sample_V", f"at_of({far!r}, 2.5e-6)", "V",
              why="the same at the middle of the low bit")
    c.measure("v_high_far_V", f"min_of({far!r}, 1.80e-6, 1.95e-6)", "V",
              why="the worst of the last 150 ns of the high bit, a stricter "
                  "reading than the sample point")
    c.measure("v_low_far_V", f"max_of({far!r}, 2.45e-6, 2.60e-6)", "V",
              why="the worst of the second half of the low bit. If this is "
                  "far above the DC level the bus has not settled in a bit")
    c.measure("v_over_far_V", f"max_of({far!r}, 0, 2.6e-6)", "V",
              why="overshoot against the servo's stated 5 V ceiling")
    c.measure("v_under_far_V", f"min_of({far!r}, 0, 2.6e-6)", "V",
              why="undershoot against the gate's -0.5 V absolute minimum")
    c.measure("n_cross_vih", f"count_cross_of({far!r}, 2.0, 0.9e-6, 1.95e-6)",
              "", why="DESIGN.md 6.2: each edge crosses 2.0 V once, with no "
                      "re-crossing. A second crossing is a false bit")
    c.measure("n_cross_vil", f"count_cross_of({far!r}, 0.45, 1.9e-6, 2.6e-6)",
              "", why="the same on the way down, at the servo's own 0.45 V")
    # A crossing count says a threshold was re-crossed; it does not say by how
    # much, and how much is what decides whether a receiver with hysteresis
    # cares. These two are reported and NOT asserted, because the servo's
    # input hysteresis is in no fetched document.
    xr = f"cross_of({far!r}, 2.0, 0.9e-6, 1.95e-6, 'rise')"
    xf = f"cross_of({far!r}, 0.45, 1.9e-6, 2.6e-6, 'fall')"
    c.measure("v_dip_after_vih_V",
              f"min_of({far!r}, {xr}, {xr}+150e-9)", "V",
              why="the lowest the far servo falls back to in the 150 ns after "
                  "it first reaches 2.0 V. Above 2.0 V there is no re-crossing "
                  "at all; below it, this is the depth of the notch a receiver "
                  "has to ignore")
    c.measure("v_bump_after_vil_V",
              f"max_of({far!r}, {xf}, {xf}+150e-9)", "V",
              why="the same on the falling edge: the highest it comes back up "
                  "after first reaching 0.45 V. A bump past 0.45 V is what "
                  "could be read as the end of a start bit")
    c.measure("t_rise_near_ns",
              "edge_of('v(n34)', 0.33, 2.97, 0.9e-6, 1.95e-6)*1e9", "ns",
              why="the first servo on the string, for the spread across the bus")
    c.measure("skew_far_near_ns", "t_rise_far_ns - t_rise_near_ns", "ns",
              why="how much slower the far end is than the near end")

    c.assert_("t_rise_far_ns", "<=", 100.0,
              why=DESIGN62 + ": 10-90 % rise at most 100 ns, which is 10 % of "
                  "a 1000 ns bit. Slower and the sample point moves into the "
                  "edge")
    c.assert_("t_fall_far_ns", "<=", 100.0, why=DESIGN62 + ": the same on fall")
    c.assert_("v_high_sample_V", ">=", 2.0,
              why=HD + ": the level at the sample point is the one the servo's "
                  "UART turns into a bit")
    c.assert_("v_low_sample_V", "<=", 0.45, why=HD + ": the same for a zero")
    c.assert_("v_high_far_V", ">=", 2.0,
              why=HD + ": below 2 V the servo is not guaranteed to read a one")
    c.assert_("v_low_far_V", "<=", 0.45,
              why=HD + ": above 0.45 V the servo is not guaranteed to read a "
                  "zero. This is far stricter than LVC's own 0.8 V and it is "
                  "the servo that has to read the bus")
    c.assert_("v_over_far_V", "<=", 5.0,
              why=HD + ": 5 V is the top of the stated signal-high range")
    c.assert_("v_under_far_V", ">=", -0.5,
              why=SCES224 + ", section 5.1: VI minimum -0.5 V. Below it the "
                  "input clamp conducts and the gate's own rating is the limit")
    c.assert_("n_cross_vih", "==", 1.0, why=DESIGN62 + ": no re-crossing")
    c.assert_("n_cross_vil", "==", 1.0, why=DESIGN62 + ": no re-crossing")
    c.plot("the bus, hat end to far servo",
           ["v(y)", "v(data)", "v(n34)", "v(hub)", "v(n24)"], "volts")
    c.plot("the rising edge", ["v(y)", "v(n34)", "v(n24)"], "volts",
           xlim=(0.98e-6, 1.20e-6))
    return c


# ----------------------------------------------------------- the passive rise
def _passive(name, why, rpu, limit_ns, *, ctap, cd1, z0, delay, r6=0.0):
    """The driver goes high-Z out of a low bit and the pull-up does the work."""
    c, rh, rl = _common(name, why)
    _bus_consts(c, ctap, cd1, z0, delay, r6, rpu)
    hi, lo = _levels_pwl([0], enable_to=1 * BIT)     # low for a bit, then Hi-Z
    c.V("ch", "ctlh", "0", pwl=hi)
    c.V("cl", "ctll", "0", pwl=lo)
    _bus(c, rh, rl, "ctlh", "ctll", r6=r6, rpu=rpu, ctap_pF=ctap, cd1_pF=cd1,
         z0=z0, delay_ns_m=delay, distributed=False)
    c.tran(1e-9, 12e-6, maxstep=2e-9)
    c.measure("t_to_vih_ns",
              "(cross_of('v(n24)', 2.0, 1e-6, 12e-6, 'rise') - 1e-6)*1e9", "ns",
              why="from the release of the driver to the far servo reading a "
                  "one, which is what a turnaround has to fit inside")
    c.measure("t_to_vih_hat_ns",
              "(cross_of('v(y)', 2.0, 1e-6, 12e-6, 'rise') - 1e-6)*1e9", "ns",
              why="the same at U3.A, ahead of R6")
    c.assert_("t_to_vih_ns", "<=", limit_ns,
              why=DESIGN62 + ": the passive rising edge has to reach 2.0 V "
                  "inside %g ns. Longer and the first bit after a turnaround "
                  "is read as a zero" % limit_ns)
    c.plot("the pull-up doing the work", ["v(y)", "v(n24)"], "volts")
    return c


# ------------------------------------------------------------ the turnaround
def _turnaround():
    """TXEN drops after the stop bit. Does the line stay high for a bit?"""
    c, rh, rl = _common(
        "pin7-release-hold",
        "DESIGN.md 6.2: after TXEN release the line stays at 2.0 V or more "
        "for one bit, which is the window the servo's reply starts in")
    ctap, cd1, z0, delay, rpu = 30.0, 100.0, 60.0, 6.0, 10e3
    _bus_consts(c, ctap, cd1, z0, delay, 0.0, rpu)
    c.const("tdis_max_ns", 5.5, "ns",
            SCES224 + ", section 5.7: tdis(OE->Y) max 5.5 ns at VCC 3.3 V, "
            "-40 to 85 C")
    levels = [0, 1, 0, 1, 0, 1, 0, 1, 0, 1]      # 0x55 LSB-first, framed
    rel = 10 * BIT
    hi, lo = _levels_pwl(levels, enable_to=rel)
    c.V("ch", "ctlh", "0", pwl=hi)
    c.V("cl", "ctll", "0", pwl=lo)
    _bus(c, rh, rl, "ctlh", "ctll", r6=0.0, rpu=rpu, ctap_pF=ctap, cd1_pF=cd1,
         z0=z0, delay_ns_m=delay, distributed=False)
    c.tran(1e-9, 12e-6, maxstep=2e-9)
    c.measure("v_hold_far_V", "min_of('v(n24)', %g, %g)" % (rel + 6e-9, rel + BIT),
              "V", why="the lowest the far servo sees in the bit after the "
                      "driver lets go, starting after the 5.5 ns tdis")
    c.measure("v_hold_hat_V", "min_of('v(y)', %g, %g)" % (rel + 6e-9, rel + BIT),
              "V", why="the same at U3.A, which is what the hat would read as "
                      "an idle line")
    c.measure("v_stop_bit_V", "min_of('v(n24)', %g, %g)" % (rel - 0.15e-6, rel),
              "V", why="the stop bit itself, driven, for the step the release "
                      "is measured against")
    c.assert_("v_hold_far_V", ">=", 2.0,
              why=DESIGN62 + ": the line has to hold a one through the "
                  "turnaround or the servo sees a framing error")
    c.assert_("v_hold_hat_V", ">=", 2.0,
              why="U3 passes the bus to the RK3566's RX pin. A sag here is a "
                  "false start bit in the kernel's UART")
    c.plot("the whole frame and the release", ["v(y)", "v(n24)"], "volts")
    c.plot("the release", ["v(y)", "v(n24)"], "volts", xlim=(9.9e-6, 11.2e-6))
    return c


# --------------------------------------------------------------- the reply
def _reply(ron_serv):
    """The servo answers. The hat is high-Z and U3 has to read the edge."""
    c, rh, rl = _common(
        f"reply-from-servo-{int(ron_serv)}r",
        "the servo drives the bus and U3.A reads it. This is the direction "
        "nothing on the hat controls, and the direction LVC's input slew "
        "limit applies in")
    ctap, cd1, z0, delay, rpu = 30.0, 100.0, 60.0, 6.0, 10e3
    _bus_consts(c, ctap, cd1, z0, delay, 0.0, rpu)
    c.const("slew_max_ns_per_V", 10.0, "ns/V",
            SCES224 + ", section 5.3: input transition rise or fall rate, "
            "max 10 ns/V at VCC = 3.3 V +/- 0.3 V. Slower than this is "
            "outside the recommended operating conditions")
    c.const("vih_lvc_V", 2.0, "V",
            SCES224 + ", section 5.3: VIH 2 V min at VCC 3 to 3.6 V")
    c.const("vil_lvc_V", 0.8, "V",
            SCES224 + ", section 5.3: VIL 0.8 V max at VCC 3 to 3.6 V")
    rs = c.assume("r_servo_drv_ohm", ron_serv, "ohm",
                  "the servo's output drive is in no fetched document. HD "
                  "page 7/7 shows the servo side using the same 1G126/1G125 "
                  "pair, so this is swept about that pair's own 23 to 29 ohm")
    # Hat end high-Z for the whole run; the servo at the end of the left leg
    # drives the same 0x55 pattern back.
    hi, lo = _levels_pwl([0], enable_to=0.0)          # never enabled
    c.V("ch", "ctlh", "0", pwl=hi)
    c.V("cl", "ctll", "0", pwl=lo)
    # Distributed, because this is an EDGE question and tree-lumped-worst
    # measured the lumped cable understating the far-end edge threefold.
    _bus(c, rh, rl, "ctlh", "ctll", r6=0.0, rpu=rpu, ctap_pF=ctap, cd1_pF=cd1,
         z0=z0, delay_ns_m=delay, distributed=True)
    shi, slo = _levels_pwl([0, 1, 0], enable_to=10 * BIT)
    c.V("sh", "sctlh", "0", pwl=shi)
    c.V("sl", "sctll", "0", pwl=slo)
    _driver(c, "serv", "n24", "sctlh", "sctll", rs, rs)
    c.tran(1e-10, 2.6e-6, maxstep=4e-11)
    c.measure("t_rise_hat_ns",
              "edge_of('v(y)', 0.33, 2.97, 0.9e-6, 1.95e-6)*1e9", "ns",
              why="the edge U3.A actually gets, arriving from the far end")
    c.measure("slew_hat_ns_per_V", "t_rise_hat_ns / 2.64", "ns/V",
              why="the same edge as LVC states it: seconds per volt over the "
                  "10-90 % span of 3.3 V")
    c.measure("v_high_hat_V", "min_of('v(y)', 1.80e-6, 1.95e-6)", "V",
              why="does the reply's high level clear U3's VIH")
    c.measure("v_low_hat_V", "max_of('v(y)', 2.45e-6, 2.60e-6)", "V",
              why="does the reply's low level clear U3's VIL")
    c.measure("n_cross_vih_hat", "count_cross_of('v(y)', 2.0, 0.9e-6, 1.95e-6)",
              "", why="a re-crossing of U3's own threshold is a false byte in "
                      "the kernel's UART, not merely a wiggle")
    c.measure("v_over_hat_V", "max_of('v(y)', 0, 2.6e-6)", "V",
              why="the servo's reply arriving at U3.A, against the 5.5 V the "
                  "LVC input accepts")
    c.assert_("v_over_hat_V", "<=", 5.5,
              why=SCES224 + ": 'Inputs accept voltages to 5.5V'. Past it the "
                  "input protection conducts")
    c.assert_("v_high_hat_V", ">=", 2.0,
              why="below VIH the RX buffer's output is undefined and the "
                  "kernel's UART reads noise")
    c.assert_("v_low_hat_V", "<=", 0.8,
              why="above VIL the same, on the other rail")
    c.assert_("slew_hat_ns_per_V", "<=", 10.0,
              why=SCES224 + " section 5.3. A CMOS input crossing its "
                  "threshold slower than this can oscillate while it crosses, "
                  "and one oscillation is one false byte")
    c.plot("the servo answers", ["v(n24)", "v(data)", "v(y)"], "volts")
    return c


# ------------------------------------------------------------- the contention
def _contention(ron_serv, r6):
    """Both ends drive for one bit: the hat high, the far servo low."""
    c, rh, rl = _common(
        f"contention-{int(ron_serv)}r-r6-{int(r6)}",
        "if TXEN is still high when the servo starts its reply, the hat's "
        "high-side and the servo's low-side are a divider across 3.3 V for a "
        "whole bit. How much current, and does either end read the result")
    ctap, cd1, z0, delay, rpu = 30.0, 100.0, 60.0, 6.0, 10e3
    _bus_consts(c, ctap, cd1, z0, delay, r6, rpu)
    c.const("io_absmax_mA", 50.0, "mA",
            SCES224 + ", section 5.1 Absolute Maximum Ratings: IO continuous "
            "output current +/- 50 mA")
    rs = c.assume("r_servo_drv_ohm", ron_serv, "ohm",
                  "as in reply-from-servo: the servo's drive strength is not "
                  "published, so it is swept")
    hi, lo = _levels_pwl([1, 1, 1], enable_to=10 * BIT)   # hat drives high
    c.V("ch", "ctlh", "0", pwl=hi)
    c.V("cl", "ctll", "0", pwl=lo)
    _bus(c, rh, rl, "ctlh", "ctll", r6=r6, rpu=rpu, ctap_pF=ctap, cd1_pF=cd1,
         z0=z0, delay_ns_m=delay, distributed=False)
    shi, slo = _levels_pwl([1, 0, 1], enable_to=10 * BIT)  # servo drives low
    c.V("sh", "sctlh", "0", pwl=shi)
    c.V("sl", "sctll", "0", pwl=slo)
    _driver(c, "serv", "n24", "sctlh", "sctll", rs, rs)
    c.tran(1e-9, 2.4e-6, maxstep=2e-9)
    c.measure("i_buffer_mA", "absmax_of('i(vu2_sense)', 1.1e-6, 1.9e-6)*1e3", "mA",
              why="the current out of U2's high side while the servo holds "
                  "the bus down")
    c.measure("v_bus_contend_V", "mean_of('v(n24)', 1.1e-6, 1.9e-6)", "V",
              why="what the bus actually sits at during the clash: the "
                  "divider between the two drivers")
    c.measure("p_buffer_mW",
              "i_buffer_mA * (3.3 - mean_of('v(y)', 1.1e-6, 1.9e-6))", "mW",
              why="what U2's high-side FET dissipates for that bit")
    c.assert_("i_buffer_mA", "<=", 50.0,
              why=SCES224 + " section 5.1: 50 mA is the absolute maximum "
                  "continuous output current. Past it the part is out of "
                  "warranty for as long as the clash lasts")
    c.plot("both ends driving", ["v(y)", "v(n24)"], "volts")
    c.plot("the current out of the buffer", ["i(vu2_sense)"], "amps")
    return c


# --------------------------------------------------------------------- the run
def build():
    WORST = dict(ctap=30.0, cd1=100.0, z0=60.0, delay=6.0)
    NOM = dict(ctap=15.0, cd1=50.0, z0=100.0, delay=5.0)
    LIGHT = dict(ctap=10.0, cd1=0.0, z0=150.0, delay=4.0)
    return [
        _driver_check(True),
        _driver_check(False),
        _corner("tree-distributed-worst",
                "the measured 1155 mm tree with every hop as a transmission "
                "line, at the heavy end of all four unmeasured numbers",
                **WORST),
        _corner("tree-distributed-nominal",
                "the same tree at the middle of each sweep", **NOM),
        _corner("tree-distributed-light",
                "the light end: least load and least damping, which is where "
                "ringing and overshoot live rather than where slowness does",
                **LIGHT),
        _corner("tree-distributed-light-1ns-edge",
                "the same light tree driven with a 1 ns output edge instead "
                "of 2 ns. This is the worst ringing case the datasheet's "
                "silence about output slew allows",
                tedge=1e-9, **LIGHT),
        _corner("tree-lumped-worst",
                "the same worst case with the cable as one capacitance. If "
                "this agrees with tree-distributed-worst then the bus is "
                "electrically short at 1 Mbps and every later circuit may use "
                "the cheap model",
                distributed=False, maxstep=2e-9, **WORST),
        _corner("r6-33-worst",
                "skeptic S4 demand 3, 33 ohm: does the series link that "
                "survives a crushed lead still pass an edge",
                r6=33.0, **WORST),
        _corner("r6-33-nominal",
                "33 ohm against the middle of every sweep, so the choice of "
                "R6 is not made on the worst corner alone",
                r6=33.0, **NOM),
        _corner("r6-33-light",
                "33 ohm in the corner that rings: least load, least damping. "
                "This is the run that decides whether one resistor value can "
                "serve the whole sweep",
                r6=33.0, **LIGHT),
        _corner("r6-100-light",
                "100 ohm in the same corner, which is close to matching a "
                "150 ohm line at the source once the driver's own 29 ohm is "
                "counted. The price is the edge at the heavy end",
                r6=100.0, **LIGHT),
        _corner("r6-100-worst",
                "100 ohm at the heavy end: the other half of that price",
                r6=100.0, **WORST),
        _corner("r6-150-worst",
                "skeptic S4 demand 3, 150 ohm, which is what Pollen's public "
                "HAT fits", r6=150.0, **WORST),
        _passive("auto-mode-passive-rise",
                 "DESIGN.md R9: in auto-TXEN mode R1 becomes 1 k and every "
                 "rising edge is passive. DESIGN.md 6.2 allows 250 ns",
                 1e3, 250.0, **WORST),
        _passive("pin7-passive-rise",
                 "the same edge with the 10 k fitted as shipped. This is not "
                 "how pin-7 mode sends a one, but it is what happens if the "
                 "driver is released early, so the number is worth knowing",
                 10e3, 250.0, **WORST),
        _turnaround(),
        _reply(29.17),
        _contention(22.92, 0.0),
        _contention(22.92, 33.0),
        _contention(22.92, 150.0),
    ]
