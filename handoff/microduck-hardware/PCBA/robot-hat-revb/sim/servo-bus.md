# Rev B's servo bus at 1 Mbps: the simulation

2026-09-18. DESIGN.md section 6.2, run. The circuit file is
`sim/spice-servo-bus.py`, the evidence is `sim/out/spice-servo-bus/`
(20 decks, 125 asserts, 18.3 s of ngspice-47 in all), and the command is at the
bottom of this page.

## Verdict: FAIL

Rev B as the schematic stands (R6 = 0 ohm, R1 = 10 k, TXEN on header pin 7)
fails four of DESIGN.md 6.2's own limits. Two of them are fixed by one resistor
value, one is fixed in software, and one cannot be closed without a
measurement on a real servo lead.

| what | limit | measured | verdict |
|---|---|---|---|
| 10-90 % rise and fall at the far servo | 100 ns | 13.5 ns worst corner, 251 ns with R6 = 150 | **PASS** at R6 = 0 and 33 |
| level at the servo's sample point | high >= 2 V, low <= 0.45 V | 3.25 to 3.29 V high, 19 to 56 mV low, every corner | **PASS** |
| overshoot | 5.0 V | 4.55 V worst | **PASS** |
| undershoot | -0.5 V | **-1.65 V** with R6 = 0 | **FAIL** |
| each edge crosses the threshold once | 1 crossing | **3** on the falling edge with R6 = 0 | **FAIL** |
| the line holds a one through the turnaround | >= 2.0 V for a bit | 3.3 V | **PASS** |
| auto-TXEN passive rise (R1 = 1 k) | 250 ns to 2.0 V | **610 ns** | **FAIL** |
| contention current out of the buffer | 50 mA absolute maximum | **63.3 mA** at R6 = 0 | **FAIL** |

The single change that clears the undershoot, the re-crossing and the
contention current is **R6 = 33 ohm**. At 33 ohm the worst corner's rise is
72.4 ns and the contention current is 38.7 mA, both inside the limits, and the
light corner passes every assert. Two corners still re-cross a threshold at
33 ohm and section 5 says by how much and what decides whether it matters.

## 1. What was simulated

The hat end, the whole cable, and 15 servo inputs.

```
U2.Y ─┬─ U3.A (4 pF)          R6        D1        16 hops of AMP 2.0-3P lead
      ├─ R1 to 3.3 V      ─────────┬──────── 35 ─ n34 ─ 60 ─ n33 ─ 50 ─ n32 ─ 165 ─ n31 ─ 35 ─ n30 ─ 120 ─┐
      └─ 1.4 pF of copper          │                                                                       │
                                  CT                        hub (the passive trunk hub, DESIGN.md R10) ────┤
                                                              ├─ 40 ─ n20 ─ 65 ─ n21 ─ 125 ─ n22 ─ 20 ─ n23 ─ 95 ─ n24
                                                              └─ 40 ─ n10 ─ 65 ─ n11 ─ 125 ─ n12 ─ 20 ─ n13 ─ 95 ─ n14
```

Every hop is a transmission line with its own length, not a lump. The hop
lengths are the ones `wiring/CABLES.md` measured on 2026-09-02 (1155 mm of
chain in all), so this is the robot's real branched bus and not a 15-in-a-row
idealisation. `n24` is the end of the left leg and is the electrically
farthest servo.

### The numbers, and where each comes from

| quantity | value | source |
|---|---|---|
| driver high-side resistance | 29.17 ohm | SCES224S 5.5: VOH min 2.3 V at IOH = -24 mA, VCC = 3 V |
| driver low-side resistance | 22.92 ohm | SCES224S 5.5: VOL max 0.55 V at IOL = 24 mA, VCC = 3 V |
| buffer input capacitance | 4 pF | SCES224S 5.5 and SCES223U 5.5: Ci typ at VI = VCC or GND, 3.3 V |
| gate disable time | 5.5 ns max | SCES224S 5.7: tdis(OE to Y) at 3.3 V, -40 to 85 C |
| output continuous current, absolute max | 50 mA | SCES224S 5.1 |
| input voltage, absolute min | -0.5 V | SCES224S 5.1 |
| servo signal high | 2 V to 5 V | HD-1910-C001 spec A/0, page 7/7 |
| servo signal low | 0.0 V to 0.45 V | the same table |
| bit period | 1000 ns | 1 Mbps, the servo's default baud |
| board copper on the data net | 22.23 mm DATA_BUF + 9.97 mm dxl/DATA, both 0.25 mm wide | measured off `out/microduck_head_board_revb.kicad_pcb` through `ce-pcb/bin/pcb` on 2026-09-18 |
| cable hop lengths | 35, 60, 50, 165, 35, 120 mm and 40, 65, 125, 20, 95 mm per leg | `wiring/CABLES.md` |

Both datasheets were fetched into the repo on 2026-09-18:
`research/ti-lvc1g-buffers-2026-09-18/sn74lvc1g126-SCES224.pdf`
(sha256 `c73611ec...89cadf`, the hash N02 already recorded) and
`sn74lvc1g125-SCES223.pdf` (sha256 `65afa3f9...994e4c`).

### The four numbers nobody has measured, and how they were swept

| quantity | swept | why it is a sweep |
|---|---|---|
| servo input capacitance | 10, 15, 30 pF each | page 7/7 gives levels and a 1 kHz update rate and no input capacitance |
| cable Z0 | 60, 100, 150 ohm | no TDR has been run on a servo lead |
| cable delay | 4, 5, 6 ns/m | the same |
| D1 clamp capacitance | 0, 50, 100 pF | see below |
| the driver's own output edge | 1 ns and 2 ns | SCES224S gives tpd and an input slew limit, and no output transition time |

D1 is BZT52C5V1S-7-F, Diodes, SOD-323 (LCSC C151348, page fetched 2026-09-18).
Its own datasheet was not obtained. The same maker's 500 mW SOD-123 family
MMSZ5221B-MMSZ5259B (DS18010 Rev 28-2, saved to
`research/bzt52c-zener-2026-09-18/`, Figure 4, TJ 25 C, f 1 MHz) puts a 5.1 V
zener near 90 pF of total capacitance at VR = 1 V. That is a different part in
a different package, so it fixes the order of magnitude and nothing more, and
it is the reason the sweep runs to 100 pF. **A clamp of 100 pF is 15 % of the
worst-case bus capacitance on its own.**

Those three corners come to:

| corner | cable | 15 taps | D1 | board + U3 | total bus C |
|---|---|---|---|---|---|
| worst (30 pF taps, 100 pF clamp, 60 ohm, 6 ns/m) | 115.5 pF | 450 pF | 100 pF | 5.4 pF | **670.9 pF** |
| nominal (15, 50, 100 ohm, 5 ns/m) | 57.8 pF | 225 pF | 50 pF | 5.4 pF | **338.1 pF** |
| light (10, 0, 150 ohm, 4 ns/m) | 30.8 pF | 150 pF | 0 pF | 5.4 pF | **186.2 pF** |

### The driver model is calibrated before it is used

`driver-voh-check` and `driver-vol-check` run TI's own load at TI's own 3.0 V
and land on TI's own numbers: **2.300 V at 24.000 mA** and **0.550 V at
24.000 mA**. Those two circuits run on every invocation, so if anyone edits the
resistances the calibration fails first and nothing downstream is believed.

Two ways the model is deliberately conservative, both stated in the circuit
file's header: the resistances are the 3.0 V figures and the bus runs at 3.3 V
where the real part is stronger, and the output edge is swept rather than
assumed.

## 2. Rise and fall against the 1000 ns bit

Every number is at `n24`, the end of the left leg, on the rising edge at 1 us
and the falling edge at 2 us of a 0x55 frame.

| circuit | R6 | rise | fall | high at sample | low at sample | over | under | x2.0V | x0.45V | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| tree-distributed-worst | 0 | 13.5 ns | 11.4 ns | 3.286 V | 37 mV | 3.41 V | -0.155 V | 3 | 3 | FAIL |
| tree-distributed-nominal | 0 | 8.6 ns | 4.0 ns | 3.285 V | 30 mV | 3.94 V | **-1.076 V** | 1 | 3 | FAIL |
| tree-distributed-light | 0 | 2.9 ns | 2.6 ns | 3.272 V | 31 mV | 4.53 V | **-1.628 V** | 1 | 3 | FAIL |
| tree-distributed-light, 1 ns edge | 0 | 2.6 ns | 2.4 ns | 3.260 V | 45 mV | 4.55 V | **-1.651 V** | 1 | 3 | FAIL |
| r6-33-worst | 33 | 72.4 ns | 70.1 ns | 3.290 V | 25 mV | 3.33 V | -0.039 V | 3 | 1 | FAIL |
| r6-33-nominal | 33 | 30.9 ns | 30.3 ns | 3.290 V | 24 mV | 3.37 V | -0.090 V | 1 | 3 | FAIL |
| **r6-33-light** | 33 | 9.3 ns | 8.8 ns | 3.281 V | 23 mV | 3.37 V | -0.105 V | 1 | 1 | **PASS** |
| r6-100-light | 100 | 40.8 ns | 40.5 ns | 3.288 V | 19 mV | 3.32 V | -0.016 V | 1 | 3 | FAIL |
| r6-100-worst | 100 | 179.2 ns | 168.6 ns | 3.283 V | 25 mV | 3.31 V | -0.008 V | 1 | 1 | FAIL |
| r6-150-worst | 150 | 251.1 ns | 250.2 ns | 3.245 V | 56 mV | 3.31 V | 0.007 V | 1 | 3 | FAIL |

Read it as three separate findings.

**The edge is fast enough, and R6 is what spends that margin.** Rev A's problem
was the opposite one: N02 section 3 measured a 10 k passive edge as good only
below 26.8 pF of bus capacitance, and the bus is 186 to 671 pF. On the RC
arithmetic (rise = 2.197 x R x C, which `tree-lumped-worst` reproduces to
43.0 ns against 42.85 ns measured), a 24 mA push-pull driver clears 100 ns up
to 1560 pF with R6 = 0 and up to 732 pF with R6 = 33, against a worst case of
671 pF. **R6 = 100 and R6 = 150 both fail the edge at the heavy end** (179 ns
and 251 ns), so Pollen's 150 ohm is not transferable to this bus.

**The undershoot is the real defect at R6 = 0.** The falling edge at the far
servo swings to **-1.65 V** in the light corner and **-1.08 V** at nominal,
against SCES224S's -0.5 V absolute minimum input. That is an unterminated line
reflecting off an open end with a 23 ohm driver at the other. It is not a small
effect and it is not a model artefact: it survives both ends of the
output-edge sweep, 2.877 ns and 2.571 ns, changing the undershoot by 23 mV.
R6 = 33 takes it to -0.105 V.

**The lumped-cable model is wrong here by threefold, in the optimistic
direction.** `tree-lumped-worst` is the same worst corner with the cable as one
capacitor. It reports a 42.9 ns rise and a clean single crossing, and it
PASSES. The distributed model of the same case reports 13.5 ns and three
crossings. So DESIGN.md 6.2's fallback of a lumped cable would have declared
this bus fine. **Do not use a lumped cable for any edge question on this
bus.** The one-way delay of 1155 mm at 6 ns/m is 6.9 ns against a 2 to 13 ns
edge, which is exactly the region where the line is neither short nor long.
The lumped model is still right for the turnaround, the passive rise and the
contention current, all of which are questions about hundreds of nanoseconds.

## 3. Logic levels against the servo's own thresholds

The servo's thresholds are stricter than the buffer's in one direction: page
7/7 says signal low is 0.0 to 0.45 V, where LVC's own VIL is 0.8 V. So the
servo's 0.45 V is the number that has to be met, and it is met with room to
spare in every corner. At the sample point, the middle of the bit, **the worst
low anywhere is 56 mV and the worst high is 3.245 V** against a 2 V floor. The
DC low level is 7.5 mV (3.3 V across the 10 k pull-up and the driver's
22.92 ohm); the worst reading in the last 150 ns of a low bit is 83 mV, at
R6 = 150 where the bus is still settling, and every figure above 7.5 mV is an
unsettled tail rather than a level.

What fails is not the level, it is the **number of times the edge crosses the
level**. A crossing count says the threshold was re-crossed and says nothing
about depth, so both were measured:

| corner | crossings of 2.0 V | lowest dip back after reaching 2.0 V | crossings of 0.45 V | highest bump back after reaching 0.45 V |
|---|---|---|---|---|
| tree-distributed-worst, R6 = 0 | 3 | 1.959 V (41 mV below) | 3 | 0.467 V (17 mV above) |
| tree-distributed-nominal, R6 = 0 | 1 | 2.018 V | 3 | 0.614 V (164 mV above) |
| tree-distributed-light, R6 = 0 | 1 | 2.009 V | 3 | 0.654 V (204 mV above) |
| r6-33-worst | 3 | 1.909 V (91 mV below) | 1 | 0.450 V |
| r6-33-nominal | 1 | 2.004 V | 3 | **0.744 V (294 mV above)** |
| r6-33-light | 1 | 2.001 V | 1 | 0.441 V |

The rising-edge re-crossings are all grazings of 41 to 91 mV. The
falling-edge bumps are not: at R6 = 33 with nominal loading the line comes
back up to **0.744 V, 294 mV above the servo's stated low ceiling**, for a few
nanoseconds inside the edge. Whether that matters is **CANNOT DETERMINE**, and
it turns on one number nobody has: the servo's input hysteresis. A UART samples
at the middle of the bit, 500 ns away from this, so the bump cannot corrupt a
data bit. It sits on a falling edge, which is where a receiver looks for the
start of a frame, so it can in principle cost a framing error. Section 6 says
what settles it.

## 4. The turnaround, both directions

**The buffer releasing the line: PASS.** `pin7-release-hold` runs the whole
0x55 frame and drops TXEN after the stop bit, at the heaviest corner. Starting
6 ns after the release, past SCES224S's 5.5 ns tdis, the far servo sits at
**3.300 V** and U3.A sits at **3.300 V** for the whole following bit. The stop
bit leaves the line charged and the 10 k has nothing to do. The limit was
2.0 V for one bit.

**The servo answering: PASS.** `reply-from-servo-29r` puts the hat in high-Z
and has `n24` drive the bus back through the same 23 to 29 ohm a 1G126 pair
gives. At U3.A the reply arrives with an **11.98 ns** 10-90 % edge, which is
**4.54 ns/V** against SCES224S 5.3's 10 ns/V input slew limit, one crossing of
2.0 V, 3.297 V high, 13 mV low, and a 3.611 V peak against the 5.5 V the LVC
input accepts. Run with a lumped cable instead, the same case reports 16.2 ns/V
and FAILS that limit, which is the third place the lumped model gave the wrong
answer.

**What is still open in the turnaround is the timing, not the electricals.**
Three numbers decide whether TXEN is ever still high when the servo starts to
talk, and none of them is in a fetched document:

* the servo's reply delay, which is a register in the Feetech memory table
  Feetech has not sent (research README section 4),
* the Linux latency between the last stop bit and the GPIO falling,
* the RK3566's default pull on GPIO3_C4 at boot.

Section 5 of DESIGN.md already asks for a scope on TXEN and DATA together. This
simulation does not replace that and says so.

## 5. Contention: both ends driving for one bit

The hat holds the bus high through 29.17 ohm and R6, the far servo holds it low
through 22.92 ohm. For one bit that is a resistive divider across 3.3 V.

| R6 | current out of U2 | bus sits at | U2's high side dissipates | verdict |
|---|---|---|---|---|
| 0 | **63.3 mA** | 1.454 V | 116.8 mW | **FAIL**, past the 50 mA absolute maximum |
| 33 | 38.7 mA | 0.890 V | 43.7 mW | PASS |
| 150 | 16.3 mA | 0.375 V | 7.7 mW | PASS |

At R6 = 0 the clash is **1.27x the part's absolute maximum continuous output
current**, for as long as the software leaves TXEN high. SCES224S 5.1 is an
absolute maximum, not a rating to design to, so this is not a margin question.
R6 = 33 brings it to 38.7 mA, which is inside the 50 mA maximum and above the
24 mA the output is specified at.

Note the middle column. At R6 = 0 the bus during a clash sits at 1.454 V, which
is **between** the servo's 0.45 V and its 2.0 V. Neither end can read the
other while it lasts, so a clash costs the packet whatever the current does.

## 6. Auto-TXEN cannot be used at 1 Mbps

DESIGN.md R9 keeps Feetech's auto-TXEN circuit as a fallback on JP1 with R1
changed from 10 k to 1 k. In that mode every rising edge is passive.

| pull-up | time from release to 2.0 V at the far servo | limit | verdict |
|---|---|---|---|
| 1 k (auto mode) | **609.8 ns** | 250 ns | **FAIL** |
| 10 k (as shipped) | **6234.5 ns**, 6.2 bits | 250 ns | **FAIL** |

N02's arithmetic said 1 k holds a quarter bit up to 268 pF. The worst-case bus
is 670.9 pF, so 1 k gives 610 ns, which is 61 % of a bit. **The JP1 auto
position is not usable at 1 Mbps with this bus.** It stays on the board as a
rework option for a lower baud; the jumper's default, bridged 1-2 on pin 7, is
the right default and this is the number that says so.

The 10 k row is the other warning worth having: if the software ever drops TXEN
while the line is low, the bus needs **6.2 bit times** to come back. The driver
must release only after a bit whose level is high, which is what releasing
after the stop bit does.

## 7. What this says to change

1. **Fit R6 = 33 ohm, 0402.** It is the only value in the sweep that clears the
   undershoot (-0.105 V against -0.5 V), the contention current (38.7 mA
   against 50 mA) and the edge at the heavy end (72.4 ns against 100 ns) at
   once. 0 ohm fails two limits, 100 and 150 ohm fail the edge.
2. **Keep JP1 bridged 1-2, pin-7 mode.** Do not fit the auto circuit for
   1 Mbps operation. Record the 610 ns beside it.
3. **Choose D1 by its capacitance and write the figure down.** At 100 pF the
   clamp is 15 % of the bus. The part fitted, BZT52C5V1S-7-F, has no published
   capacitance that was found, and a low-capacitance TVS is the alternative
   skeptic S4 demand 2 already allows.
4. **The software must release TXEN after a high bit and never during a low
   one**, and it must release it before the servo's reply delay elapses. Both
   are firmware requirements and both now have numbers: 6.2 bits of recovery
   if the first is broken, 63.3 mA if the second is.
5. **Do not model this cable as a lump.** Three results flipped between the
   lumped and distributed models, and all three flipped the wrong way.

Rev B's declared R6 default is 0 ohm until 6.2 had run. 6.2 has now run and it
says 33.

## 8. CANNOT DETERMINE, and what settles each

| open | what it blocks | what settles it, and how long |
|---|---|---|
| servo input capacitance | the whole capacitance sweep collapses from 186-671 pF to one number | an LCR meter across pin 1 and pin 3 of one servo with the servo unpowered. 5 minutes |
| cable Z0 and delay per metre | the reflection amplitude, which is what R6 is sized against | a scope and a fast edge into one 150 mm lead, reading the round trip. 15 minutes |
| D1's total capacitance at 3.3 V reverse | 100 pF of the worst case | the Diodes BZT52C series datasheet, or the same LCR meter across one part |
| the servo's input hysteresis | whether the 294 mV bump above 0.45 V on a falling edge costs a framing error | ask Feetech with the memory table request, or send 10^8 bytes at 1 Mbps into one servo and count the errors |
| the servo's reply delay register | whether TXEN can be dropped in time at all | the Feetech memory table (WeChat 13423889397 on the spec sheet) |
| the driver's output transition time | 23 mV of undershoot and 0.3 ns of rise | swept 1 to 2 ns and the result barely moves, so this one is closed enough to leave |
| DC leakage on 15 servo inputs | whether the 10 k can hold the idle level | arithmetic bound below. A microammeter on one powered servo's signal pin settles it |

**The leakage bound, since it is arithmetic and not a simulation.** For the
idle line to stay above the servo's 2.0 V through a 10 k pull-up, the whole bus
may leak no more than (3.3 - 2.0) / 10 k = **130 uA**. U3's input takes up to
5 uA (SCES224S 5.5, II +/-5 uA) and a 5.1 V zener of this class takes about
5 uA at 2 V reverse (DS18010 Rev 28-2, the MMSZ5231B row: IR 5.0 uA max at
VR = 2.0 V, a different package to the part fitted). That leaves under **8 uA
for each of the 15 servo inputs**. Nothing measured says whether they meet it.

## 9. What is outside this simulation

So an absence here is never read as a pass:

* the 16 AMP 2.0-3P connector mates, drawn as ideal joins,
* the servo's input beyond one capacitance, so no series resistor, no internal
  pull-up and no Schmitt input,
* crosstalk from SERVO_V in the same three-wire jacket, and the ground
  return's inductance under the 30 A stall that section 6.1 covers,
* the IMU board at the trunk hub, which a Feetech bus cannot address anyway
  (research README section 3) and whose capacitance is not counted,
* anything at a baud other than 1 Mbps.

## 10. Running it

```bash
export CE_TRIAD_ROOT="/Users/leifrydenfalk/dev/ce-workshop/ce-designs/microduck:/Users/leifrydenfalk/dev/ce-workshop"
cd /Users/leifrydenfalk/dev/ce-workshop/ce-designs/microduck/electronics/robot-hat-revb
~/dev/ce-workshop/ce-spice/bin/spice run sim/spice-servo-bus.py ; echo $?
```

Exit 0 is PASS, 1 FAIL, 2 CANNOT DETERMINE. It writes
`sim/out/spice-servo-bus/` with one deck, one log and one PNG per circuit, plus
`measurements.json` and `verdict.json`. Twenty circuits, 18.3 s on this Mac.

Two capabilities were added to ce-spice to run this, per PROTOCOLS.md P11, and
both are graded by `ce-spice/bin/spice self-test` group `tline` against closed
form on every invocation:

* `Circuit.tline(name, n1, n2, z0=, td=)` or `(length=, delay_per_m=)`, which
  is ngspice's lossless `T` element. The self-test measures the far end
  arriving one TD late (5.004 ns against 5.000 ns), an open far end doubling
  the incident step, and the reflection returning at 2xTD.
* `edge_of`, `cross_of`, `count_cross_of` and `crossings_of` in the measurement
  namespace, every crossing interpolated between the two samples that bracket
  it. The self-test grades `edge_of` against ln(9)xRC on an RC whose answer is
  known, and checks that it refuses an edge that never completes rather than
  returning a small number.
