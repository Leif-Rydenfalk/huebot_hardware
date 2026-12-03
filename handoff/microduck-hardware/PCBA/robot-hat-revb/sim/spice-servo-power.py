"""The servo power path of robot hat rev B, pack to servo terminal.

    ce-spice/bin/spice run sim/spice-servo-power.py

DESIGN.md section 6.1 states the model and the pass limits; this file is that
model. What it answers:

  * rail droop at the servo port (J4.2) at rated torque and at stall
  * the drop and the dissipation in the board's own servo copper
  * the current in the hat's feed GND wire during a head-string stall, against
    F1's 2.60 A hold
  * what the star bulk capacitor does to a 10 ms stall step

THE BOARD COPPER IS MEASURED, NOT ESTIMATED. Every track resistance here comes
from `ce-pcb/bin/netres` reading `out/microduck_head_board_revb.kicad_pcb`,
whose copper fingerprint is b19fc3aac6502421 (out/meter.md). SERVO_V is ONE
6.300 mm segment of 1.000 mm F.Cu between J3.2 and J4.2, no vias: 3.1032
milliohm at 20 C, 3.5910 milliohm at 60 C.

THE HARNESS IS NOT. The pack's internal resistance, the servo lead gauge, the
AMP contact resistance and the trunk fuse are in no file in this repo, so they
are `assume()`d, their bounds are stated, and the pack resistance is swept
0.05 / 0.12 / 0.25 ohm. Every verdict that turns on them says so.

A RUNNING servo is a current sink: its controller sets the current for the
torque it is asked for. A STALLED servo is not — it is a winding and a driver
across the rail, drawing less as the rail falls. So the stall is a resistance
here (3.70 ohm per servo, from the servo's own 2 A at 7.4 V row) and the stall
CURRENT is a result rather than an input. Modelling a stall as an ideal 2.2 A
sink drove the solver to a negative rail at 0.25 ohm of pack resistance, which
is not a droop figure but an impossible operating point.

Topology, one node per real conductor:

  vcell -Vipack- vcellb -Rint- vpack -Rtrunk- vstar        pack, its IR, fuse
  vstar -Rlegout- vlegs =10 servos=> glegs -Rlegret- 0     the legs
  vstar -Rheadout- vhead =4 servos=> ghat                  the head chain
  vhead -Rc3- j3v -Rboard- j4v -Rc4- j4term =1 servo=> ghat  through the board
  vstar -Rhatout- vhatin -Rvbat- f1a -Rf1- f1b -Rvbatf- u1vin
        =Bhat, constant power=> ghat                       the hat's own 5 V
  ghat -Rchainret- 0      the chain cable's GND conductor
  ghat -Rhatret -Vhatgnd- 0   the hat feed's GND wire, its current sensed

`ghat` is ONE node because it is one piece of copper: the ground pour ties
J3.3, J4.3, J2.2 and the buck's ground together (DESIGN.md R17). That is why
the hat's feed GND wire ends up in parallel with the chain cable's GND
conductor, which is the thing DESIGN.md 6.1 asks to have measured.
"""
import sys

sys.path.insert(0, "/Users/leifrydenfalk/dev/ce-workshop/ce-cad")

from cespice import Circuit                                  # noqa: E402

try:
    from cecad.harness import awg_resistance_ohm_per_m, AWG_FORMULA_CITE
except Exception:                                            # pragma: no cover
    import math
    AWG_FORMULA_CITE = ("ASTM B258 d(n)=0.127*92^((36-n)/39) with 1.7241e-8 "
                        "ohm.m (IEC 60228), recomputed here because "
                        "cecad.harness did not import")

    def awg_resistance_ohm_per_m(awg):
        d = 0.127 * 92.0 ** ((36 - int(awg)) / 39.0) * 1e-3
        return 1.7241e-8 / (math.pi * d * d / 4.0)


# ---------------------------------------------------------------- the sources
NETRES = ("ce-pcb/bin/netres out/microduck_head_board_revb.kicad_pcb "
          "--net %s --pair %s: nodal solve over the net's real copper; board "
          "copper fingerprint b19fc3aac6502421 (out/meter.md)")
HD = ("research/hd1910-servo-2026-09-17/README.md section 2, from "
      "HD-1910-C001-spec-A0-20260907.pdf p.3/7, the 7.4 V column")
BAND = ("electronics/netlist.py SERVO_V_BAND = (6.6, 8.2), quoting "
        "duck-control model.rs:109,113 BATTERY_FULL_V / BATTERY_EMPTY_V")
FUSE = ("notes/02-revb-requirements.md section 2, Littelfuse 1812L "
        "PolySwitch datasheet revised 01/10/23: 1812L260/16 hold 2.60 A at "
        "20 C, 2.30 A at 40 C, trip 5.00 A, 16 V max")
WIRE075 = ("DESIGN.md R5: J2 is KiCad footprint "
           "SolderWire-0.75sqmm_1x02_P4.8mm_D1.25mm_OD2.3mm, so the hat's own "
           "feed wire is 0.75 mm2 by the footprint chosen for it")
HEAD_LEN = ("notes/02-revb-requirements.md section 2: 'the trunk-to-head feed "
            "is 340 mm through 720 degrees of joint range (wiring/README.md "
            "section 2)'")
LIMIT_6V = ("DESIGN.md 6.1: at 13.5 A with EMF 6.6 V every servo terminal at "
            "6.0 V or more, which is HD-1910 p.3/7's 6 V torque column. Below "
            "it the walk does not have the torque its policy was trained with")
LIMIT_48 = ("DESIGN.md 6.1: at stall every servo terminal at 4.8 V or more, "
            "HD-1910 p.3/7's lowest characterised column. Below it the "
            "servo's own behaviour is not characterised at all")
LIMIT_GND = ("DESIGN.md 6.1: 'During a 10 A head-string stall: current in the "
             "hat's feed GND wire under 2.6 A (F1 hold)'. F1 sits in the + "
             "leg only, so nothing on the board limits this current")

I_RATED = 0.9              # A per servo, rated torque at 7.4 V (HD)
ALPHA_CU = 0.00393         # 1/K, in AWG_FORMULA_CITE
N_LEG, N_CHAIN, N_BENCH = 10, 4, 1

# The step levels for the capacitor study are the currents the STALL scenarios
# above actually reached, read out of this same run's measurements.json (the
# numbers are quoted in sim/power-path.md beside the scenario that produced
# them). They are inputs only to the linear step circuits, whose job is to
# time-resolve what the capacitor does, not to decide how much current a stall
# draws.
STALL_LEVELS = {     # scenario stall-emf66-rint120, run 2026-09-18, 20 C
    "legs": 10.332,          # i_legs_A   10.331955906070975
    "chain": 4.268,          # i_chain_A   4.267766039358594
    "bench": 1.057,          # i_board_A   1.0574804324741505
}


def _common(c, temp_c, emf, rint):
    """Pack, harness and board copper. Everything that is not the load."""
    tf = 1.0 + ALPHA_CU * (temp_c - 20.0)
    v_emf = c.const("emf_V", emf, "V", BAND)
    r_int = c.assume("r_pack_ohm", rint, "ohm",
                     "NO SOURCE ON DISK for the NP-F550-shape 2S pack's "
                     "internal resistance: this repo has no cell datasheet "
                     "and the pack has never been load-stepped. 0.05 / 0.12 / "
                     "0.25 ohm bracket a 2S pack of protected cells with its "
                     "protection FETs and the banana contacts in the path. "
                     "Settled by one measurement: log the pack's terminal "
                     "volts while a 3-servo stall steps the current, "
                     "R = dV/dI")
    r_trunk = c.assume("r_trunk_fuse_ohm", 0.005, "ohm",
                       "the trunk fuse value is CANNOT DETERMINE in "
                       "notes/02-revb-requirements.md ('The fuse value is "
                       "CANNOT DETERMINE'), so this stands in for a 30 A "
                       "class device and its holder")
    c.V("cell", "vcell", "0", dc=v_emf)
    c.V("ipack", "vcell", "vcellb", dc=0)          # sense the pack current
    c.R("int", "vcellb", "vpack", r_int)
    c.R("trunk", "vpack", "vstar", r_trunk)

    awg_lead = c.assume("awg_lead", 22, "AWG",
                        "the HD-1910's lead gauge is not in its spec sheet "
                        "(DESIGN.md 7.1 lists it as CANNOT DETERMINE). 22 AWG "
                        "is what a 2 mm 3-pin servo lead usually carries and "
                        "is wiring/CABLES.md's second modelled run. " +
                        AWG_FORMULA_CITE)
    ohm_m_lead = awg_resistance_ohm_per_m(awg_lead) * tf
    len_head = c.const("len_head_m", 0.340, "m", HEAD_LEN)
    len_leg = c.assume("len_leg_m", 0.250, "m",
                       "the star-to-leg feed is not drawn: rev B's trunk hub "
                       "is a requirement handed to the wiring lane, not a "
                       "measured route. 250 mm is shorter than the head feed "
                       "and so the optimistic direction")
    r_head = ohm_m_lead * len_head
    r_leg = ohm_m_lead * len_leg
    r_hat_wire = c.const("r_hat_wire_ohm",
                         1.7241e-8 / 0.75e-6 * tf * 0.340, "ohm",
                         WIRE075 + "; 340 mm, the same run as the head feed "
                         "(" + HEAD_LEN + "); resistivity and the 0.393 %/K "
                         "correction from " + AWG_FORMULA_CITE)
    r_contact = c.assume("r_amp_contact_ohm", 0.015, "ohm",
                         "TE's AMP CT datasheet is cited in "
                         "notes/02-revb-requirements.md for its 4 A rating "
                         "only; no contact resistance was read from it. "
                         "15 milliohm per mated contact is the pessimistic "
                         "end for a 2 mm power-and-signal contact")
    c.R("legout", "vstar", "vlegs", r_leg)
    c.R("legret", "glegs", "0", r_leg)
    c.R("headout", "vstar", "vhead", r_head)
    c.R("chainret", "ghat", "0", r_head)
    c.R("hatout", "vstar", "vhatin", r_hat_wire)
    c.R("hatret", "ghat", "hgs", r_hat_wire)
    c.V("hatgnd", "hgs", "0", dc=0)

    r_board = c.const(
        "r_board_servo_v_ohm",
        (3.1032 if temp_c <= 20 else 3.5910) * 1e-3, "ohm",
        NETRES % ("SERVO_V", "J3.2:J4.2") + "; one 6.300 mm segment of "
        "1.000 mm F.Cu, no vias; 3.1032 milliohm at 20 C, 3.5910 at 60 C")
    r_vbat = c.const("r_board_vbat_ohm", 0.7050e-3, "ohm",
                     NETRES % ("VBAT", "J2.1:F1.1") + "; 2.862 mm of 2.0 mm "
                     "F.Cu")
    r_vbatf = c.const("r_board_vbatf_ohm", 1.6236e-3, "ohm",
                      NETRES % ("VBAT_F", "F1.2:U1.VIN") + "; 13.800 mm of "
                      "2.0 mm F.Cu in all, 1.6236 milliohm between F1.2 and "
                      "the module's VIN")
    r_f1 = c.assume("r_f1_ohm", 0.045, "ohm",
                    "the 1812L260's own series resistance was never read: "
                    "notes/02 quotes the datasheet's hold, trip and voltage "
                    "rows only. Tens of milliohm is this family's initial "
                    "resistance and 45 milliohm is the pessimistic end. "
                    "Replace with R1max off the Littelfuse sheet")
    c.R("c3", "vhead", "j3v", r_contact)
    c.R("board", "j3v", "j4v", r_board)
    c.R("c4", "j4v", "j4term", r_contact)
    c.R("vbat", "vhatin", "f1a", r_vbat)
    c.R("f1", "f1a", "f1b", r_f1)
    c.R("vbatf", "f1b", "u1vin", r_vbatf)
    c.V("hatfeed", "u1vin", "u1in", dc=0)          # sense the fuse current

    p_hat = c.const("p_hat_in_W", 5.0 * 2.75 / 0.80, "W",
                    "DESIGN.md R6: 2.75 A at 5 V out. "
                    "notes/02-revb-requirements.md section 2 takes the "
                    "D30V30F5 at 80 % efficiency; the vendor's efficiency "
                    "curve has not been read, so 0.80 is that note's stated "
                    "basis and not a datasheet figure")
    # A buck draws constant POWER: as the rail droops its INPUT CURRENT RISES,
    # which is the whole reason F1's margin has to be asked at 6.6 V rather
    # than at 8.2 V. sqrt(v^2+1) is a smooth stand-in for v that keeps the
    # solver away from a divide by zero; above 1 V the two agree to 1 %.
    c.B("hat", "u1in", "ghat",
        i="%.6f/sqrt((v(u1in)-v(ghat))*(v(u1in)-v(ghat))+1)" % p_hat)

    # what the servo actually sees: its own two terminals, with the ground
    # under it moved by the return current
    c.E("bench_diff", "vbench", "0", "j4term", "ghat", 1.0)
    c.E("head_diff", "vheadd", "0", "vhead", "ghat", 1.0)
    c.note("Every branch's servos draw at ONE node, not distributed along the "
           "chain. For the hat's GND wire that is the binding case (its tap "
           "sees the whole head-string return); for the servos further down "
           "the chain it is optimistic, since their own lead resistance is "
           "not in this model.")
    c.note("Copper and wire at %g C: resistances scaled by %.4f from their "
           "20 C values, 0.393 %%/K." % (temp_c, tf))
    return tf


def r_stall(c):
    return c.const("r_servo_stall_ohm", 7.4 / 2.0, "ohm",
                   HD + ": 2 A stall at 7.4 V, so 3.70 ohm of winding, driver "
                   "and internal wiring at the rotor position that row was "
                   "measured at. Per servo")


def steady(temp_c, emf, rint, case, name, why):
    """One operating point, constant excitation. No switching, so the solver
    has nothing to chase: each of these converges in about 0.03 s."""
    c = Circuit(name, "servo power path at one operating point, " + case,
                why=why)
    _common(c, temp_c, emf, rint)
    stalled = {"cont": (), "stall": ("legs", "chain", "bench"),
               "headstall": ("chain", "bench")}[case]
    rs = r_stall(c) if stalled else None
    for tag, hot, ret, n in (("legs", "vlegs", "glegs", N_LEG),
                             ("chain", "vhead", "ghat", N_CHAIN),
                             ("bench", "j4term", "ghat", N_BENCH)):
        if tag in stalled:
            c.R(tag + "stall", hot, ret, rs / n)
        else:
            c.I(tag, hot, ret, dc=n * I_RATED)
    # A capacitor carries no steady current, so the star bulk is not in these
    # circuits at all. It is in the step circuits below, where it does work.
    c.tran(2e-6, 400e-6)
    t = 350e-6
    c.measure("v_star_V", "at_of('v(vstar)', %g)" % t, "V",
              why="the star point, where the three feeds meet")
    c.measure("v_port_V", "at_of('v(j4v)', %g) - at_of('v(ghat)', %g)"
              % (t, t), "V",
              why="the J4.2 pad against the hat's own ground: the rail droop "
                  "at the servo port that DESIGN.md 6.1 asks for")
    c.measure("v_servo_V", "at_of('v(vbench)', %g)" % t, "V",
              why="across the bench servo's own two terminals, one AMP "
                  "contact past the pad")
    c.measure("v_head_V", "at_of('v(vheadd)', %g)" % t, "V",
              why="the head chain node, which the other four head servos "
                  "hang off")
    c.measure("i_pack_A", "at_of('i(vipack)', %g)" % t, "A",
              why="what the pack delivers: servos plus the hat")
    c.measure("board_drop_mV",
              "(at_of('v(j3v)', %g) - at_of('v(j4v)', %g)) * 1e3" % (t, t),
              "mV", why="what the board's 6.300 mm of 1.000 mm copper costs")
    c.measure("i_board_A", "board_drop_mV * 1e-3 / r_board_servo_v_ohm", "A",
              why="current in the board's servo copper, from the measured "
                  "drop and the measured resistance")
    c.measure("board_watt_W",
              "(board_drop_mV * 1e-3) ** 2 / r_board_servo_v_ohm", "W",
              why="dissipation in the board's servo copper, V^2/R over the "
                  "resistance netres measured on the real segment")
    c.measure("i_hat_feed_A", "at_of('i(vhatfeed)', %g)" % t, "A",
              why="current through F1 and the hat's feed copper, against the "
                  "PTC's hold current")
    c.measure("i_hat_gnd_A", "abs(at_of('i(vhatgnd)', %g))" % t, "A",
              why="current in the hat's feed GND WIRE, which is in parallel "
                  "with the chain cable's GND conductor because both land on "
                  "the same ground pour")
    if "legs" in stalled:
        c.measure("i_legs_A",
                  "(at_of('v(vlegs)', %g) - at_of('v(glegs)', %g)) / %.6f"
                  % (t, t, (7.4 / 2.0) / N_LEG), "A",
                  why="the leg branch's own current at stall, from its node "
                      "voltage over its stall resistance. This is where the "
                      "step circuits' current levels come from")
    if "chain" in stalled:
        c.measure("i_chain_A", "at_of('v(vheadd)', %g) / %.6f"
                  % (t, (7.4 / 2.0) / N_CHAIN), "A",
                  why="the head chain's own current at stall, the same way")
    if case == "cont":
        c.assert_("v_servo_V", ">=", 6.0, why=LIMIT_6V)
    else:
        c.assert_("v_servo_V", ">=", 4.8, why=LIMIT_48)
        c.assert_("v_head_V", ">=", 4.8,
                  why=LIMIT_48 + " (measured at the chain node)")
    c.assert_("i_hat_feed_A", "<=", 2.60,
              why=FUSE + ". Above the hold current the PTC heats and "
                         "eventually latches, and the Radxa reboots mid-walk")
    c.assert_("i_hat_gnd_A", "<=", 2.60, why=LIMIT_GND)
    c.plot("the rail, pack to servo terminal",
           ["v(vstar)", "v(vhead)", "v(j3v)", "v(j4v)", "v(vbench)"], "volts")
    return c


def step(cstar, name, why):
    """The 10 ms stall step, and what the star bulk capacitance does to it.

    LINEAR on purpose. The load steps between two CURRENT levels: rated
    torque, and the currents the stall scenarios above actually reached
    (STALL_LEVELS). A resistive stall plus a time-varying element made ngspice
    take 2.5e-17 s timesteps and write a 553 MB rawfile without finishing; a
    current step over a linear network answers the capacitor question in
    0.03 s and answers it exactly.
    """
    c = Circuit(name, "10 ms stall step at the star", why=why)
    _common(c, 20, 6.6, 0.12)
    if cstar > 0:
        c_star = c.assume("c_star_F", cstar, "F",
                          "notes/02-revb-requirements.md: 'Bulk capacitance "
                          "at the star point: 470 to 1000 uF low-ESR, rated "
                          "25 V. Our practice, unsourced.'")
        esr = c.assume("c_star_esr_ohm", 0.030, "ohm",
                       "no part chosen, so no datasheet ESR. 30 milliohm is "
                       "a low-ESR aluminium electrolytic of this size; a "
                       "polymer part would be lower and would only help")
        c.R("cesr", "vstar", "cmid", esr)
        c.C("star", "cmid", "csense", c_star)
        c.V("cstar", "csense", "0", dc=0)
    else:
        c.note("THE CONTROL: no star bulk capacitance at all. Not 1 pF as a "
               "stand-in, which is a stiff node ngspice refuses; absent.")
    tr = c.assume("t_stall_edge_s", 10e-6, "s",
                  "how fast a stalled winding's current rises is not "
                  "published for this servo. 10 us is fast for a motor and "
                  "makes the capacitor's job as easy as it can be")
    t0, t1, tend = 5e-3, 15e-3, 25e-3
    for tag, hot, ret, n in (("legs", "vlegs", "glegs", N_LEG),
                             ("chain", "vhead", "ghat", N_CHAIN),
                             ("bench", "j4term", "ghat", N_BENCH)):
        lo = n * I_RATED
        hi = STALL_LEVELS[tag]
        c.I(tag, hot, ret,
            pwl=[(0, lo), (t0, lo), (t0 + tr, hi), (t1, hi), (t1 + tr, lo),
                 (tend, lo)])
    c.tran(5e-6, tend, maxstep=10e-6)
    c.measure("v_servo_pre_V", "at_of('v(vbench)', %g)" % (t0 - 0.5e-3), "V",
              why="the bench servo's terminals at rated torque, before the "
                  "step")
    c.measure("v_servo_min_V", "min_of('v(vbench)', %g, %g)" % (t0, t1), "V",
              why="the lowest the bench servo's terminals reach in the 10 ms")
    c.measure("v_servo_end_V", "at_of('v(vbench)', %g)" % (t1 - 1e-6), "V",
              why="where they have settled by the end of the 10 ms: the "
                  "capacitor can only bridge the beginning")
    c.measure("v_star_min_V", "min_of('v(vstar)', %g, %g)" % (t0, t1), "V",
              why="the star point at its lowest")
    c.measure("i_cap_peak_A", "absmax_of('i(vcstar)', %g, %g)" % (t0, t1),
              "A", optional=True,
              why="peak current out of the star bulk capacitor. Absent in "
                  "the control, which is the point of the control")
    c.measure("q_cap_mC",
              "abs(mean_of('i(vcstar)', %g, %g)) * %g * 1e3"
              % (t0, t1, t1 - t0), "mC", optional=True,
              why="charge the capacitor delivered over the whole 10 ms "
                  "(time-weighted mean current times the window)")
    c.measure("q_step_mC",
              "abs(mean_of('i(vipack)', %g, %g) - at_of('i(vipack)', %g)) "
              "* %g * 1e3" % (t0, t1, t0 - 0.5e-3, t1 - t0), "mC",
              why="the extra charge the step itself asks for over its 10 ms. "
                  "The ratio of the two is what the bulk capacitance is worth "
                  "on this timescale")
    c.measure("t_cap_holds_us",
              "abs(settle_of('v(vbench)', v_servo_end_V, 0.02, %g, %g) - %g)"
              " * 1e6" % (t0, t1, t0), "us", optional=True,
              why="how long the servo terminals stay within 2 % of their "
                  "settled value after the step begins: the window the "
                  "capacitor actually covers")
    c.assert_("v_servo_min_V", ">=", 4.8, why=LIMIT_48)
    c.assert_("v_servo_pre_V", ">=", 6.0, why=LIMIT_6V)
    c.plot("the 10 ms stall step at the servo",
           ["v(vbench)", "v(vheadd)", "v(vstar)"], "volts",
           xlim=(4.8e-3, 16e-3))
    c.plot("what the capacitor and the wires carry",
           ["i(vipack)", "i(vhatgnd)", "i(vhatfeed)"], "amps",
           xlim=(4.8e-3, 16e-3))
    return c


def plugin():
    """Plug the hat's feed onto a charged star: the bulk capacitor's OTHER job.

    C1 is uncharged, the star is at 8.2 V, and the feed wire's inductance
    rings with C1 through whatever resistance is in the loop. DESIGN.md R5
    says an undamped ring reaches 2 x 8.2 = 16.4 V, which is over F1's 16 V
    rating, and that C1 must damp it. This asks whether it does.
    """
    c = Circuit("plugin", "hat plug-in onto a charged star",
                why="DESIGN.md R5: 'an undamped plug-in ring reaches "
                    "2 x 8.2 = 16.4 V. That is above F1's 16 V rating, so C1 "
                    "must damp it'")
    emf = c.const("emf_V", 8.2, "V", BAND + " (full pack, the worst case)")
    c.V("star", "vstar", "0", dc=emf)
    lw = c.assume("l_feed_H", 0.6e-6, "H",
                  "DESIGN.md 6.1 sweeps the feed wire 0.2 to 0.6 uH; 0.6 uH "
                  "is the end that rings hardest. Not measured")
    rw = c.const("r_hat_wire_ohm", 1.7241e-8 / 0.75e-6 * 0.340, "ohm",
                 WIRE075 + ", 340 mm, one conductor")
    c.model_sw("plug", ron=0.01, roff=1e9, vt=0.5)
    c.V("gate", "gate", "0", pulse=(0, 1, 1e-6, 1e-9, 1e-9, 1.0, 2.0))
    c.switch("plug", "vstar", "lin", "gate", "0", "plug")
    c.L("feed", "lin", "j2", lw)
    c.R("wire", "j2", "j2b", rw * 2)                 # out and back
    c.R("vbat", "j2b", "f1a", 0.7050e-3)
    c.R("f1", "f1a", "f1b", 0.045)
    c1 = c.assume("c1_F", 100e-6, "F",
                  "DESIGN.md R5: C1 100 uF polymer plus C2 10 uF X7R, 'our "
                  "practice, unsourced'")
    esr1 = c.assume("c1_esr_ohm", 0.025, "ohm",
                    "no part number chosen; 25 milliohm is a 7343 polymer's "
                    "order of magnitude")
    c.R("c1esr", "f1b", "c1m", esr1)
    c.C("c1", "c1m", "0", c1, ic=0)
    c.R("c2esr", "f1b", "c2m", 0.005)
    c.C("c2", "c2m", "0", 10e-6, ic=0)
    c.R("load", "f1b", "0", 2.5)          # the buck before it starts up
    c.tran(50e-9, 200e-6, uic=True)
    c.measure("v_j2_peak_V", "max_of('v(j2)', 0, 200e-6)", "V",
              why="the peak at the hat's own input pad, which F1 sees")
    c.measure("v_c1_peak_V", "max_of('v(c1m)', 0, 200e-6)", "V",
              why="the peak across C1 and C2")
    c.assert_("v_j2_peak_V", "<=", 16.0,
              why="F1 is a 1812L260/16 and 16 V is its rated voltage (" +
                  FUSE + "). Above it the PTC is out of specification")
    c.assert_("v_c1_peak_V", "<=", 25.0,
              why="DESIGN.md R5 picks 25 V parts for C1 and C2")
    c.plot("plug-in transient at J2", ["v(j2)", "v(c1m)", "v(vstar)"],
           "volts")
    return c


def build():
    out = []
    # 0.02 and 0.03 ohm are below the bracket: they are there to FIND the pack
    # resistance at which DESIGN.md's 6.0 V limit is met, rather than
    # extrapolating it from the rows above.
    for rint in (0.02, 0.03, 0.05, 0.12, 0.25):
        out.append(steady(20, 6.6, rint, "cont",
                          "cont-emf66-rint%d" % round(rint * 1000),
                          why="rated torque on all 15, empty pack, pack "
                              "resistance %g ohm" % rint))
    out.append(steady(20, 7.4, 0.12, "cont", "cont-emf74-rint120",
                      why="rated torque at the nominal pack voltage the "
                          "servo's own numbers are quoted at"))
    out.append(steady(20, 8.2, 0.12, "cont", "cont-emf82-rint120",
                      why="rated torque on a full pack"))
    out.append(steady(60, 6.6, 0.12, "cont", "cont-emf66-hot60",
                      why="rated torque with every copper and wire at 60 C, "
                          "15.7 % more resistance than at 20 C"))
    for rint in (0.05, 0.12, 0.25):
        out.append(steady(20, 6.6, rint, "stall",
                          "stall-emf66-rint%d" % round(rint * 1000),
                          why="all 15 stalled on an empty pack, pack "
                              "resistance %g ohm" % rint))
    out.append(steady(20, 7.4, 0.12, "stall", "stall-emf74-rint120",
                      why="all 15 stalled at the nominal pack voltage"))
    out.append(steady(60, 6.6, 0.12, "stall", "stall-emf66-hot60",
                      why="all 15 stalled with the harness and the copper at "
                          "60 C"))
    out.append(steady(20, 6.6, 0.12, "headstall", "headstall-emf66-rint120",
                      why="DESIGN.md 6.1's third case: the head string "
                          "stalled, the legs at rated torque. The case its "
                          "GND-wire limit is written for"))
    out.append(step(470e-6, "step-bulk470",
                    why="the 10 ms stall step with the bottom of notes/02's "
                        "470 to 1000 uF range"))
    out.append(step(1000e-6, "step-bulk1000",
                    why="the same step with the top of that range"))
    out.append(step(0.0, "step-nobulk",
                    why="THE CONTROL: the same step with no star bulk "
                        "capacitance, so the capacitor's contribution is "
                        "measured rather than assumed"))
    out.append(plugin())
    return out
