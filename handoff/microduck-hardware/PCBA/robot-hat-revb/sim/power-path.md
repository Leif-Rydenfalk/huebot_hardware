# Rev B servo power path: simulated

2026-09-18. Verdict: **FAIL**, 17 of 18 scenarios. One scenario passes: the plug-in
transient. Run it yourself:

```bash
export CE_TRIAD_ROOT="/Users/leifrydenfalk/dev/ce-workshop/ce-designs/microduck:/Users/leifrydenfalk/dev/ce-workshop"
ce-pcb/bin/netres electronics/robot-hat-revb/out/microduck_head_board_revb.kicad_pcb \
    --net SERVO_V --pair J3.2:J4.2 --current 2.0 --temp 20,60
ce-spice/bin/spice run electronics/robot-hat-revb/sim/spice-servo-power.py
```

Deck, log, plot and measurements per scenario: `sim/out/spice-servo-power/`.
Model: `sim/spice-servo-power.py`. Limits judged against: `DESIGN.md` section 6.1.

## 1. The four things asked, answered

| question | answer | against | verdict |
|---|---|---|---|
| rail droop at the servo port, rated torque | 6.6 V pack becomes **5.549 V** at J4.2 with a 0.05 ohm pack, **4.264 V** with 0.12 ohm | 6.0 V or more (DESIGN.md 6.1) | **FAIL** unless the pack is under 0.022 ohm |
| dissipation in the board copper | **2.51 mW** at rated, **5.84 mW** at the bench servo's stall | no limit stated | PASS, 2 orders of margin |
| temperature rise by IPC-2221 | **1.08 C** at 0.900 A, **6.66 C** at the datasheet's 2.0 A stall | 10 C rise, the class basis | **PASS** |
| fuse margin, F1 on the hat feed | hat input reaches **2.83 A to 4.37 A** in the runs where the buck can still regulate | 2.60 A hold at 20 C, 2.30 A at 40 C | **FAIL** in every scenario |
| bulk capacitor on a 10 ms stall step | covers **220 us** of the 10 ms and **0.59 %** of its charge at 470 uF; the minimum voltage is the same to 4 digits with 470 uF, 1000 uF and none at all | no limit stated | it does not change the outcome |

Two findings that were not asked for and matter more than the ones that were:

1. **The hat's own feed GND wire carries 5.11 A to 7.14 A**, against DESIGN.md's
   2.6 A limit. It is a parallel path for the head string's return current and
   nothing in the + leg can protect it. Section 6.
2. **The board's servo link is sized for one servo and the connector allows five.**
   At 4.5 A the 1.0 mm link runs 42 C over ambient by IPC-2221, at 10 A it runs
   258 C over. Section 5.

## 2. The copper, measured off the built board

Extracted with `ce-pcb/bin/netres`, a tool written for this job: it reads the
net's tracks, vias and pads through the same `cepcb.meter` reader the layout
meter uses, builds one resistor per segment and one barrel per via, and solves
the network between two named pads. An open net comes back CANNOT DETERMINE
with the island each pad landed in, never as a number. 13 self-tests, all
passing: `ce-pcb/bin/netres --self-test`.

Board: `out/microduck_head_board_revb.kicad_pcb`, copper fingerprint
b19fc3aac6502421 (`out/meter.md`). 1 oz, 2 layers, JLCPCB standard.

| net | copper | pads | resistance 20 C | resistance 60 C |
|---|---|---|---|---|
| SERVO_V | 1 segment, 6.300 mm of 1.000 mm F.Cu, no vias | J3.2, J4.2 | **3.1032 milliohm** | **3.5910 milliohm** |
| VBAT | 2 segments, 2.862 mm of 2.0 mm F.Cu | J2.1, F1.1 | 0.7050 milliohm | 0.8158 milliohm |
| VBAT_F | 5 segments, 13.800 mm of 2.0 mm F.Cu | F1.2, C1.1, C2.1, U1.VIN | 1.6236 milliohm (F1.2 to U1.VIN) | 1.8789 milliohm |
| V5_HAT | 8 segments, 51.065 mm, 0.6 and 1.5 mm, 3 vias, both layers | U1.VOUT, J1.2, J1.4 | 14.5265 milliohm | 16.8100 milliohm |

Sheet resistance used: 0.4926 milliohm per square at 20 C, 0.5700 at 60 C
(1.724e-8 ohm.m annealed copper, 35.0 um for 1 oz, 0.393 %/K). DESIGN.md R6
rounds this to 0.5 and the two agree to 1.5 %.

**Three things the extraction found that DESIGN.md states differently.**

- **The servo supply net on this board is 6.300 mm long, not 7.2 mm.** R4 and
  section 5 both say "SERVO_V: J3.2 to J4.2, straight, 7.2 mm". The copper runs
  (9.65, 5.00) to (15.95, 5.00) on F.Cu.
- **There is no fuse and no link in the servo supply net.** R4's decision holds
  exactly: SERVO_V touches J3.2 and J4.2 and nothing else. The fuse F1 is on
  the hat's own feed (VBAT to VBAT_F) and carries no servo current. The trunk
  fuse that does protect the servos is off-board and its value is still
  CANNOT DETERMINE in `notes/02-revb-requirements.md`.
- **V5_HAT is 14.53 milliohm, not the 12.2 milliohm R6 claims**, and it drops
  39.9 mV at 2.75 A, not 34 mV. R6's figure adds a 10.7 milliohm trunk to a
  1.5 milliohm lane and stops there; the nodal solve includes the risers, the
  three vias and the J1.2 to J1.4 hop. 19 % low, in the direction that flatters
  the design. Nothing fails on it: 39.9 mV out of 5000 mV is 0.8 %.

## 3. The model

15 servos on a star: 10 in the legs, 4 on the head chain, 1 on the hat's bench
port J4. The hat's own 5 V supply hangs off the same star through its own wire,
its own fuse and its own copper. One deck, `stall-emf66-rint120.cir`, in full:

```spice
vcell  vcell 0 DC 6.6
vipack vcell vcellb DC 0            * sense the pack current
rint     vcellb vpack  0.12         * pack internal resistance (ASSUMED)
rtrunk   vpack  vstar  0.005        * trunk fuse (ASSUMED, value unchosen)
rlegout  vstar  vlegs  0.0132405548359    * 22 AWG, 250 mm (ASSUMED)
rlegret  glegs  0      0.0132405548359
rheadout vstar  vhead  0.0180071545768    * 22 AWG, 340 mm
rchainret ghat  0      0.0180071545768    * the chain cable's GND conductor
rhatout  vstar  vhatin 0.00781592         * 0.75 mm2, 340 mm, from J2's footprint
rhatret  ghat   hgs    0.00781592         * the hat feed's GND wire
vhatgnd  hgs    0      DC 0               * sense its current
rc3      vhead  j3v    0.015         * AMP CT contact (ASSUMED)
rboard   j3v    j4v    0.0031032     * MEASURED: SERVO_V, 6.300 mm of 1.000 mm
rc4      j4v    j4term 0.015         * AMP CT contact (ASSUMED)
rvbat    vhatin f1a    0.000705      * MEASURED: VBAT copper
rf1      f1a    f1b    0.045         * F1's own resistance (ASSUMED)
rvbatf   f1b    u1vin  0.0016236     * MEASURED: VBAT_F copper
vhatfeed u1vin  u1in   DC 0          * sense the fuse current
bhat u1in ghat i=17.187500/sqrt((v(u1in)-v(ghat))*(v(u1in)-v(ghat))+1)
ebench_diff vbench 0 j4term ghat 1   * what the bench servo sees across itself
ehead_diff  vheadd 0 vhead  ghat 1
rlegsstall  vlegs  glegs  0.37       * 10 stalled servos, 3.70 ohm each
rchainstall vhead  ghat   0.925      * 4 stalled servos
rbenchstall j4term ghat   3.7        * 1 stalled servo
.tran 2e-06 0.0004 0
```

Three modelling decisions, each of which changes the answer.

- **A stalled servo is a resistance, not a current sink.** 3.70 ohm, from the
  servo's own row: 2 A at 7.4 V (HD-1910-C001 spec p.3/7). An ideal 2.2 A sink
  per servo drove the solver to a negative rail at 0.25 ohm of pack resistance,
  which is not a droop figure but an impossible operating point. So the stall
  current is a **result** here. It never reaches DESIGN.md's 30 A: the pack
  cannot source it. Measured peak pack current at stall is 23.6 A with a
  0.05 ohm pack and 20.0 A with 0.12 ohm.
- **The buck draws constant power, 17.19 W in.** 2.75 A at 5 V out at 80 %
  efficiency, DESIGN.md R6's own numbers. Its input current therefore **rises**
  as the rail droops, which is the whole fuse question and the thing R5's
  arithmetic missed.
- **`ghat` is one node.** The ground pour ties J3.3, J4.3, J2.2 and the buck's
  ground together (R17), so the hat's feed GND wire and the chain cable's GND
  conductor are two conductors in parallel between that pour and the pack minus.

The plug-in scenario is a separate circuit: a switch closing 8.2 V onto an
uncharged C1 through 0.6 uH of feed wire.

## 4. What is assumed, and what settles each

Every number below is `assume()`d in the deck, not `const()`ed, so it prints as
ASSUMED on every plot and in `measurements.json`. The board copper is the only
part of this path that is measured.

| assumed | value | what settles it | minutes |
|---|---|---|---|
| pack internal resistance | 0.02 / 0.03 / 0.05 / 0.12 / 0.25 ohm, swept | log pack terminal volts while a 3-servo stall steps the current, R = dV/dI | 20 |
| servo lead gauge | 22 AWG | strip one 15 cm lead and measure the conductor | 5 |
| AMP CT contact resistance | 15 milliohm per mated contact | 4-wire measurement across one mated pair | 15 |
| F1's own series resistance | 45 milliohm | read R1max off the Littelfuse 1812L sheet | 5 |
| trunk fuse resistance | 5 milliohm | choose the device first: still CANNOT DETERMINE in notes/02 | - |
| star bulk ESR | 30 milliohm | choose the part | - |
| leg feed length | 250 mm | the wiring lane has not drawn the trunk hub | - |
| buck efficiency | 0.80 | read the D30V30F5 efficiency curve at 6.6 V in | 10 |
| stall current rise time | 10 us | scope one servo's current at stall | 15 |

The pack resistance is the one that decides the verdict. **DESIGN.md's 6.0 V
limit is met at 0.020 ohm (6.041 V) and missed at 0.030 ohm (5.875 V)**, so the
whole rated-torque case turns on whether a 2S NP-F550-shape pack with banana
contacts is under about 22 milliohm. Nothing on disk says. One load step
settles it.

One more caveat on the limit itself: `netlist.py`'s 6.6 V is what the servos
**report** through their own voltage register, not the pack's open-circuit EMF.
DESIGN.md 6.1 spends it as an EMF. Read as an EMF it is the stricter reading,
which is what is simulated here.

## 5. The board's own copper: drop, watts, degrees

The board carries one servo. This is the design working as R4 intends.

| case | current in the link | drop | dissipation | IPC-2221 dT |
|---|---|---|---|---|
| rated torque, 20 C | 0.900 A | 2.793 mV | 2.51 mW | 1.08 C |
| rated torque, 60 C copper | 0.900 A | 3.232 mV | 2.91 mW | 1.08 C |
| bench servo stalled, 0.05 ohm pack | 1.372 A | 4.257 mV | 5.84 mW | 2.83 C |
| bench servo stalled, 0.12 ohm pack | 1.057 A | 3.282 mV | 3.47 mW | 1.56 C |
| the datasheet's 2.0 A stall, if the rail held 7.4 V | 2.000 A | 6.21 mV | 12.41 mW | 6.66 C |

1.000 mm of 1 oz external copper carries 2.392 A at a 10 C rise. **PASS** on
every row, and PASS on DESIGN.md's own sizing case of 2.0 A with 0.39 A spare.
The meter's `power_width` row agrees: 2000 mA needs 0.781 mm, the board draws
1.000 mm.

**The risk is not the copper, it is what can be plugged into it.** J3 and J4 are
the same 3-pin part on the same net. R4 sizes the link for one bench servo, but
a five-servo head string plugged into J4 puts its whole current through those
6.3 mm:

| what is plugged into J4 | current | IPC-2221 dT on 1.000 mm | width needed at dT 10 |
|---|---|---|---|
| 1 servo, rated | 0.9 A | 1.08 C | 0.260 mm |
| 1 servo, stalled | 2.0 A | 6.66 C | 0.781 mm |
| 5 servos, rated | 4.5 A | **42.06 C** | 2.391 mm |
| 5 servos, stalled | 10.0 A | **258.26 C** | 7.194 mm |

At 10 A the link burns 0.31 W in 6.3 mm of track. Nothing on the board prevents
this and nothing on the board is fused for it. Either the two ports stop being
interchangeable (a keyed or different connector on J4, or a silkscreen limit
plus a build note), or the link is drawn at 2.4 mm and the 4 A contact rating
becomes the binding limit instead. The connector's own rating is 4 A per
contact (`notes/02` section 2), which the 5-servo rated case already exceeds.

## 6. The hat's feed GND wire: the finding

DESIGN.md 6.1 asks for one number here: "during a 10 A head-string stall,
current in the hat's feed GND wire under 2.6 A". Measured, in every scenario:

| scenario | hat feed GND wire |
|---|---|
| rated torque, 0.02 ohm pack | 5.110 A |
| rated torque, 0.12 ohm pack | 5.953 A |
| all 15 stalled, 0.05 ohm pack | **7.140 A** |
| head string stalled, legs rated | 6.787 A |

**FAIL, by 2.0x to 2.7x.** The mechanism is arithmetic, not simulation:

- the hat's feed GND wire is 0.75 mm2 by its footprint, 340 mm: **7.816 milliohm**
- the chain cable's GND conductor is 22 AWG, 340 mm: **18.007 milliohm**
- they are in parallel between the hat's ground pour and the pack minus, so the
  hat's wire takes **69.7 %** of any return current that arrives at the pour

The head string's servos return through that pour, and so does the hat's own
2.8 A. F1 sits in the + leg, so it neither sees nor limits this. What it costs:
a shared return means the servo bus's ground reference moves with leg current,
and the 5 V return the Radxa sits on carries several amps of servo noise.

Three ways out, none of them a layout change to the board:

1. Feed the hat from the star with a **thin** wire on purpose, so the chain's
   GND is the low-resistance path. Thin is the wrong direction for the + leg.
2. Do not run a separate GND wire to the hat at all: take the hat's ground from
   J3.3 only, one conductor, no loop. Then the chain cable carries everything
   and must be sized for the hat's 2.8 A as well.
3. Keep both and accept a ground loop, with the wire sized for 7 A and the
   2.6 A limit in DESIGN.md corrected to say what it is really protecting.

Whichever is chosen, DESIGN.md 6.1's limit as written cannot be met with two
equal-length conductors where the hat's is the thicker one.

## 7. The fuse margin

F1 is a Littelfuse 1812L260/16: hold 2.60 A at 20 C, 2.30 A at 40 C, trip
5.00 A, 16 V (`notes/02` section 2).

| scenario | star volts | hat input current | against 2.60 A |
|---|---|---|---|
| rated torque, 0.02 ohm pack | 6.192 V | 2.827 A | over by 8.7 % |
| rated torque, full pack 8.2 V | 6.157 V | 2.844 A | over by 9.4 % |
| rated torque, 0.12 ohm pack | 4.408 V | 4.037 A | over by 55 % |
| all 15 stalled, 0.05 ohm pack | 5.301 V | 3.331 A | over by 28 % |

**FAIL in all 18 scenarios.** The reason is in R5's own arithmetic: it computed
the buck's input current at a **6.6 V input** and got 2.60 A, which is exactly
the hold current. But the input is not 6.6 V while the robot walks. The star
sits at 5.3 V to 6.2 V under a 13.5 A servo load, and a constant-power load at
5.5 V draws 3.13 A. The fuse was sized against a rail that only exists at
no load.

Below about 5 V of star voltage the constant-power model overstates the case:
a 5 V buck cannot regulate from a 1 V input, so the `rint250` rows (17.1 A
through F1) are not a fuse current, they are a Radxa brownout. The rows above
are the honest ones, and they all exceed the hold current.

What would fix it, in order of preference:

1. **Measure the Radxa's real 5 V draw** (DESIGN.md 7.1 already asks for this,
   with a USB meter, 15 minutes). 2.75 A at 5 V is F1's own hold current
   converted back through 80 %, not a measurement of the load. If the Radxa
   draws 1.5 A the whole problem goes away.
2. If it really draws 2.75 A, F1 is the wrong device: the 1812L300 is 6 V rated
   and fails against the pack, so it has to be a fast-blow fuse sized from the
   measurement, or no PTC at all.
3. Feed the buck from the pack side of the star rather than behind 340 mm of
   0.75 mm2 wire, so its input does not fall with leg current.

## 8. The bulk capacitor on a 10 ms stall step

| star bulk | servo minimum | peak capacitor current | charge delivered | share of the step's charge | window covered |
|---|---|---|---|---|---|
| none | 3.91273 V | - | - | - | 10 us, the edge itself |
| 470 uF | 3.91273 V | 1.680 A | 0.1463 mC | 0.59 % | 220 us |
| 1000 uF | 3.91273 V | 1.735 A | 0.3114 mC | 1.27 % | 460 us |

The step asks the pack for **24.7 mC** over its 10 ms. 470 uF holds 0.15 mC of
that. The three minima agree to five digits, so **the capacitor does not change
the droop a stall produces.** What it does is cover the first 0.2 ms to 0.5 ms,
which is the right job for a PWM edge or a plug-in and the wrong job for a
stall. To hold the rail within 0.2 V for 10 ms at 20 A would take about 1 farad.

notes/02's "470 to 1000 uF at the star point, our practice, unsourced" is
therefore fine as written and should stop being described as stall protection.
The thing that limits stall droop is the pack's internal resistance and the
harness, in that order.

The capacitor's other job does work. Plug-in, 8.2 V star onto an uncharged C1
through 0.6 uH: **J2 peaks at 9.742 V and C1 at 8.584 V**, against F1's 16 V
rating and C1's 25 V. **PASS.** R5's worry about a 16.4 V ring is answered: the
loop's own resistance (45 milliohm of PTC plus 16 milliohm of wire) damps it to
a Q of about 1, so the peak lands 19 % over the pack voltage instead of 100 %.
The 25 V parts are not wasted, but 16 V parts would also survive this
transient. Both numbers move with the 0.6 uH feed inductance, which is assumed.

## 9. Verdict, limit by limit

DESIGN.md 6.1's pass limits, each against the run that tests it:

| limit | measured | verdict |
|---|---|---|
| 13.5 A at EMF 6.6 V: every servo terminal at 6.0 V or more | 5.536 V at 0.05 ohm; 6.041 V at 0.020 ohm | **FAIL**, unless the pack is under 0.022 ohm |
| at stall: every servo terminal at 4.8 V or more | 5.076 V at 0.05 ohm, 3.913 V at 0.12 ohm, 4.482 V at 7.4 V and 0.12 ohm | **FAIL** except with the most optimistic pack |
| 10 A head-string stall: hat feed GND wire under 2.6 A | 5.11 A to 7.14 A | **FAIL** |
| hat plug-in: J2 under 16.0 V and under 25 V | 9.742 V and 8.584 V | **PASS** |
| U1 input above the module's minimum at 2.75 A out | star at 4.4 V to 6.2 V; the module's dropout curve has not been read | **CANNOT DETERMINE** |
| board copper at IPC-2221 dT 10 | 1.08 C at rated, 6.66 C at the 2.0 A sizing case | **PASS** |

Not tested here, and stated so rather than left silent: the module's dropout
voltage, the Radxa's real current, the bus edges at 1 Mbps (DESIGN.md 6.2), the
codec supply noise (6.3), and any thermal behaviour beyond IPC-2221's algebra.
ce-spice grades none of those and does not pretend to.

## 10. What to change in rev B

Ordered by what the numbers show, not by effort.

1. **Measure the pack** with one load step. Every voltage verdict above moves
   with it and nothing else in the model matters as much.
2. **Measure the Radxa's 5 V draw** and re-size F1 from the measurement, at the
   star voltage the simulation gives rather than at 6.6 V.
3. **Decide the hat's ground**: one conductor from J3.3, or a sized wire and a
   corrected limit. Two equal conductors with the hat's the thicker one fails
   the limit as written.
4. **Stop J3 and J4 being interchangeable**, or widen the link to 2.4 mm. A
   five-servo string in J4 puts 42 C into 6.3 mm of track and there is nothing
   on the board to stop it.
5. **Correct three numbers in DESIGN.md**: SERVO_V is 6.300 mm not 7.2 mm,
   V5_HAT is 14.53 milliohm not 12.2, and the 470 uF star capacitor is not
   stall protection.
