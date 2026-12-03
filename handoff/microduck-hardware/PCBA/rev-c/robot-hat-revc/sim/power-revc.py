"""The rev C head power path, pack to servo terminal, and the row 8/9/11 limits.

    ce-spice/bin/spice run sim/power-revc.py

Forked from robot-hat-revb/sim/spice-servo-power.py (same author lane, same
model shape, same scenario grid) and re-topologised for rev C, which turns
rev B's power flow around:

  rev B  a battery cable ran UP the neck to the hat and the servo bus chain
         ran back DOWN, so BOTH neck cables carried the whole head's current
         and F1 (2.60 A hold) saw 2.83 to 4.37 A in every scenario. 17 of its
         18 power scenarios failed.
  rev C  ONE cable through the neck, six ways, power doubled: 2 x VBAT and
         2 x GND at 18 AWG through JST VH contacts, DATA and a spare at
         26 AWG. On the board the feed passes Q2 and Q3 (two AON6407 back to
         back, row 11), then splits three ways: head branch A, head branch B
         and, through a 3 A PTC, the TPS62933 5 V converter (row 9).

WHAT EACH ASSERT IS FOR
  v_head_servo_V     the walk has the torque its policy was trained with
  v_conv_in_V        >= 3.80 V, the TPS62933's own minimum input. THIS IS
                     ROW 9: the Pololu D30V30F5 it replaces starts at 5.0 V
  i_neck_contact_A   <= 7.00 A, JST's VH rating with #18 wire. THIS IS ROW 8:
                     the TE 292133 it replaces is 4 A and saw 6.39 A
  i_f1_A             <= 3.00 A, the SMD1812P300TF/16's hold current
  i_branch_a_A/b     <= 4.00 A, TE 292133-3's rated contact current
  p_fets_W           <= 2.00 W in the two AON6407 together

Every number is a const (a document says it), an assume (no document does,
and the assumption is printed with what would settle it), or a measurement
this deck makes. Nothing is asserted that is not measured.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WS = "/Users/leifrydenfalk/dev/ce-workshop"
sys.path.insert(0, os.path.join(WS, "ce-spice"))
sys.path.insert(0, os.path.join(WS, "ce-cad"))

from cespice import Circuit                                   # noqa: E402

try:
    from cecad.harness import awg_resistance_ohm_per_m, AWG_FORMULA_CITE
except Exception:                                             # pragma: no cover
    AWG_FORMULA_CITE = ("ASTM B258 d(n)=0.127*92^((36-n)/39) with 1.7241e-8 "
                        "ohm.m (IEC 60228), recomputed here because "
                        "cecad.harness did not import")

    def awg_resistance_ohm_per_m(awg):
        d = 0.127 * 92.0 ** ((36 - int(awg)) / 39.0) * 1e-3
        return 1.7241e-8 / (math.pi * d * d / 4.0)


HD = ("research/hd1910-servo-2026-09-17/README.md section 2, from "
      "HD-1910-C001-spec-A0-20260907.pdf p.3/7, the 7.4 V column")
BAND = ("electronics/netlist.py SERVO_V_BAND = (6.6, 8.2), quoting "
        "duck-control model.rs:109,113 BATTERY_FULL_V / BATTERY_EMPTY_V")
VH = ("JST VH series page, quoted in ../../SIGNALS-PIN-BUDGET-REV-C.md "
      "section 6: '10 A (AWG #16), 7 A shrouded (#18), 250 V, #22-#16'. "
      "Rev C's neck power conductors are 18 AWG, so 7 A is the number this "
      "deck asserts against")
AMP4 = ("te.com product page 292133-3, fetched 2026-09-24 and quoted in "
        "../../SIGNALS-PIN-BUDGET-REV-C.md section 6: 4 A per contact")
PTC = ("Bourns SMD1812P300TF/16, LCSC C702820, fetched 2026-09-24: 3.0 A "
       "hold, 16 V. It sits in the CONVERTER feed only, where the "
       "legitimate maximum is 2.02 A, so it cannot nuisance-trip on a "
       "servo transient")
TPS = ("TPS62933 datasheet SLUSEA4D, Recommended Operating Conditions: "
       "supply voltage at VIN 3.8 V to 30 V, and section 6 Device "
       "Comparison Table: 3 A output")
AON = ("AON6407 datasheet, Product Summary: RDS(ON) < 6.0 mOhm at "
       "VGS = -6 V. Two in series, common source, is 12 mOhm")
LIMIT_6V = ("robot-hat-revb/DESIGN.md 6.1: at rated torque every servo "
            "terminal at 6.0 V or more, which is HD-1910 p.3/7's 6 V torque "
            "column. Below it the walk does not have the torque its policy "
            "was trained with")
LIMIT_48 = ("robot-hat-revb/DESIGN.md 6.1: at stall every servo terminal at "
            "4.8 V or more, HD-1910 p.3/7's lowest characterised column")

I_RATED = 0.9              # A per servo, rated torque at 7.4 V (HD)
ALPHA_CU = 0.00393
N_LEG, N_A, N_B = 10, 3, 2   # legs, head branch A (id30-32), B (id33-34)


def _common(c, temp_c, emf, rint):
    tf = 1.0 + ALPHA_CU * (temp_c - 20.0)
    v_emf = c.const("emf_V", emf, "V", BAND)
    r_int = c.assume("r_pack_ohm", rint, "ohm",
                     "NO SOURCE ON DISK for the NP-F550 pack's internal "
                     "resistance; verdict row 12 is CANNOT DETERMINE and "
                     "stays so. 0.05 / 0.12 / 0.25 ohm bracket a 2S pack of "
                     "protected cells with its protection FETs and the "
                     "spring contacts in the path. Settled by ONE "
                     "measurement: log the pack's terminal volts while a "
                     "3-servo stall steps the current, R = dV/dI")
    r_trunk = c.assume("r_trunk_fuse_ohm", 0.005, "ohm",
                       "the trunk board's 10 A fuse and holder; its own "
                       "resistance has not been read off the Littelfuse "
                       "sheet")
    c.V("cell", "vcell", "0", dc=v_emf)
    c.V("ipack", "vcell", "vcellb", dc=0)
    c.R("int", "vcellb", "vpack", r_int)
    c.R("trunk", "vpack", "vstar", r_trunk)

    awg_lead = c.assume("awg_lead", 22, "AWG",
                        "the HD-1910's own lead gauge is not in its spec "
                        "sheet - verdict row 13, CANNOT DETERMINE, and no "
                        "servo is in hand to measure. 22 AWG is what a 2 mm "
                        "3-pin servo lead usually carries. " +
                        AWG_FORMULA_CITE)
    ohm_m_lead = awg_resistance_ohm_per_m(awg_lead) * tf
    len_leg = c.assume("len_leg_m", 0.250, "m",
                       "the trunk-to-leg feed is a requirement handed to the "
                       "wiring lane, not a measured route")
    r_leg = ohm_m_lead * len_leg

    # THE NECK, rev C: one cable, six ways, power doubled.
    awg_neck = c.const("awg_neck", 18, "AWG",
                       "rev C raises the neck's four power conductors from "
                       "22 to 18 AWG with the connector change, because JST "
                       "rates the VH contact 7 A with #18 and 10 A with #16. "
                       + AWG_FORMULA_CITE)
    len_neck = c.const("len_neck_m", 0.200, "m",
                       "../../rev-c/DATASHEET.md section 3.5: 'Length "
                       "200 mm, straight through 1-to-1, must survive 340 "
                       "deg of neck yaw'")
    ohm_m_neck = awg_resistance_ohm_per_m(awg_neck) * tf
    r_contact = c.assume("r_vh_contact_ohm", 0.010, "ohm",
                         "JST publishes VH's current rating but this repo "
                         "has not read a contact-resistance row off it. "
                         "10 milliohm per mated contact is the pessimistic "
                         "end for a 3.96 mm power contact")
    # two conductors in parallel each way, each with its own contact
    r_neck_hot = ohm_m_neck * len_neck / 2.0 + r_contact / 2.0
    r_neck_ret = ohm_m_neck * len_neck / 2.0 + r_contact / 2.0
    c.R("legout", "vstar", "vlegs", r_leg)
    c.R("legret", "glegs", "0", r_leg)
    c.V("ineck", "vstar", "vnecka", dc=0)          # sense the neck current
    c.R("neckhot", "vnecka", "vhead", r_neck_hot)
    c.R("neckret", "ghead", "gns", r_neck_ret)
    c.V("ineckret", "gns", "0", dc=0)

    # THE BOARD: the two FETs, then the plane, then the three branches.
    r_fets = c.const("r_fets_ohm", 2 * 0.006, "ohm", AON)
    c.R("fets", "vhead", "vsw", r_fets)
    r_plane = c.assume("r_plane_ohm", 0.0012, "ohm",
                       "the In2.Cu VBAT_SW plane from Q3's drain to J3.2: "
                       "45 mm of a 15.7 mm wide inner pour at 17.4 um is "
                       "1.2 milliohm by rho*L/(w*t). ce-pcb/bin/netres "
                       "solves tracks, not pours, so this is arithmetic on "
                       "the pour's own outline rather than a nodal solve")
    c.R("planea", "vsw", "j3v", r_plane)
    c.R("planeb", "vsw", "j4v", r_plane)
    c.R("ca", "j3v", "va", r_contact)
    c.R("cb", "j4v", "vb", r_contact)

    r_f1 = c.assume("r_f1_ohm", 0.050, "ohm",
                    "the SMD1812P300TF/16's R1max was not read off the "
                    "Bourns sheet; 50 milliohm is the pessimistic end for a "
                    "3 A 1812 PTC. Replace with R1max")
    c.R("f1", "vsw", "f1b", r_f1)
    c.V("if1", "f1b", "convin", dc=0)              # sense the PTC current

    p_conv = c.const(
        "p_conv_in_W", 5.0 * 2.0 / 0.88, "W",
        "../../rev-c/DATASHEET.md: the Radxa at 5 V / 2.0 A is the vendor's "
        "own '5V/2A or higher' figure and is NOT a measurement (blocker B3). "
        "0.88 is an assumed TPS62933 efficiency at 7.4 V in / 5 V out; its "
        "efficiency curves have not been read")
    c.B("conv", "convin", "ghead",
        i="%.6f/sqrt((v(convin)-v(ghead))*(v(convin)-v(ghead))+1)" % p_conv)

    c.E("head_a", "vheada", "0", "va", "ghead", 1.0)
    c.E("head_b", "vheadb", "0", "vb", "ghead", 1.0)
    c.E("conv_d", "convd", "0", "convin", "ghead", 1.0)
    c.note("Each branch's servos draw at ONE node rather than distributed "
           "along the chain: optimistic for the servos further down, "
           "binding for the neck and the connector currents, which is what "
           "rows 8 and 9 turn on.")
    c.note("Copper and wire at %g C: resistances scaled by %.4f from their "
           "20 C values, 0.393 %%/K." % (temp_c, tf))
    return tf


def r_stall(c):
    return c.const("r_servo_stall_ohm", 7.4 / 2.0, "ohm",
                   HD + ": 2 A stall at 7.4 V, so 3.70 ohm of winding, "
                   "driver and internal wiring. Per servo")


def steady(temp_c, emf, rint, case, name, why):
    c = Circuit(name, "rev C head power path at one operating point, " + case,
                why=why)
    _common(c, temp_c, emf, rint)
    stalled = {"cont": (), "stall": ("legs", "a", "b"),
               "headstall": ("a", "b")}[case]
    rs = r_stall(c) if stalled else None
    for tag, hot, ret, n in (("legs", "vlegs", "glegs", N_LEG),
                             ("a", "va", "ghead", N_A),
                             ("b", "vb", "ghead", N_B)):
        if tag in stalled:
            c.R(tag + "stall", hot, ret, rs / n)
        else:
            c.I(tag, hot, ret, dc=n * I_RATED)
    c.tran(2e-6, 400e-6)
    t = 350e-6
    c.measure("v_star_V", "at_of('v(vstar)', %g)" % t, "V",
              why="the trunk star, where pack, legs and neck meet")
    c.measure("v_head_servo_V", "at_of('v(vheada)', %g)" % t, "V",
              why="head branch A's servo terminals against the head board's "
                  "own ground")
    c.measure("v_conv_in_V", "at_of('v(convd)', %g)" % t, "V",
              why="THE ROW 9 MEASUREMENT: what the TPS62933 sees at VIN, "
                  "past the neck, the two FETs and the PTC")
    c.measure("i_neck_A", "abs(at_of('i(vineck)', %g))" % t, "A",
              why="the whole head feed: five servos plus the converter")
    c.measure("i_neck_contact_A", "i_neck_A / 2", "A",
              why="THE ROW 8 MEASUREMENT: the feed is doubled over two VH "
                  "contacts, so each carries half")
    c.measure("i_f1_A", "abs(at_of('i(vif1)', %g))" % t, "A",
              why="the PTC in the converter feed")
    c.measure("i_branch_a_A",
              "(at_of('v(j3v)', %g) - at_of('v(va)', %g)) / r_vh_contact_ohm"
              % (t, t), "A",
              why="head branch A's TE contact current, from the drop across "
                  "it over its own modelled resistance")
    c.measure("i_branch_b_A",
              "(at_of('v(j4v)', %g) - at_of('v(vb)', %g)) / r_vh_contact_ohm"
              % (t, t), "A", why="head branch B's, the same way")
    c.measure("p_fets_W",
              "(at_of('v(vhead)', %g) - at_of('v(vsw)', %g)) ** 2 / "
              "r_fets_ohm" % (t, t), "W",
              why="THE ROW 11 MEASUREMENT: what the back-to-back pair burns, "
                  "V^2/R over the pair's own resistance")
    c.measure("i_pack_A", "abs(at_of('i(vipack)', %g))" % t, "A",
              why="what the pack delivers")
    if case == "cont":
        c.assert_("v_head_servo_V", ">=", 6.0, why=LIMIT_6V)
    else:
        c.assert_("v_head_servo_V", ">=", 4.8, why=LIMIT_48)
    c.assert_("v_conv_in_V", ">=", 3.80, why=TPS)
    c.assert_("i_neck_contact_A", "<=", 7.00, why=VH)
    c.assert_("i_f1_A", "<=", 3.00, why=PTC)
    c.assert_("i_branch_a_A", "<=", 4.00, why=AMP4)
    c.assert_("i_branch_b_A", "<=", 4.00, why=AMP4)
    c.assert_("p_fets_W", "<=", 2.00,
              why="AON6407 is an 83 W package, but 2 W in the pair is where "
                  "STATUS.md 5.4 puts the line: 'at 10 A it burns 2.00 W, "
                  "which is why a stall must not be held'")
    c.plot("the rail, pack to head servo terminal",
           ["v(vstar)", "v(vhead)", "v(vsw)", "v(vheada)", "v(convd)"],
           "volts")
    return c


def build():
    out = []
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
                      why="rated torque with every copper and wire at 60 C"))
    for rint in (0.05, 0.12, 0.25):
        out.append(steady(20, 6.6, rint, "stall",
                          "stall-emf66-rint%d" % round(rint * 1000),
                          why="all 15 stalled on an empty pack, pack "
                              "resistance %g ohm" % rint))
    out.append(steady(20, 7.4, 0.12, "stall", "stall-emf74-rint120",
                      why="all 15 stalled at the nominal pack voltage"))
    out.append(steady(60, 6.6, 0.12, "stall", "stall-emf66-hot60",
                      why="all 15 stalled with the harness and copper hot"))
    out.append(steady(20, 6.6, 0.12, "headstall", "headstall-emf66-rint120",
                      why="the five head servos stalled, the legs at rated "
                          "torque: the case the neck and the PTC limits are "
                          "written for"))
    out.append(steady(20, 6.6, 0.25, "headstall", "headstall-emf66-rint250",
                      why="the same, on the pessimistic pack"))
    return out
