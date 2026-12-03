# Microduck electronics and custom PCB, status 2026-09-24

`huebot-team` · repo `ce-designs/microduck` · folder `electronics/rev-c/`

This page merges four passes made today into one picture: the two-board design
(`../TWO-BOARDS-REV-C.md`), the signal and pin budget (`../SIGNALS-PIN-BUDGET-REV-C.md`),
the power tree and the parts and price work, and the order-readiness verdict
(`../order-2026-09-24/`). Those files belong to other sessions and were read, not changed.

Companion sheet: **[DATASHEET.md](DATASHEET.md)** — ratings, every pinout, the bus timing, the
BOM with LCSC codes.
Diagrams: **[block diagram](block-diagram.svg)** · **[power tree](power-tree.svg)** ·
**[neck cable pinout](neck-cable-pinout.svg)**.

---

## 1. The answer first

**Leif's question was "is this amount of pins enough?". It is, with room. Pins were never the
problem. Current through the connectors is, and the fix costs one extra socket and one custom
cable.**

| | verdict | the number |
|---|---|---|
| One data wire driving 16 devices at 50 Hz | **WORKS** | 301 bytes per 20 ms tick = 3.81 ms = 19.1 % duty. Ceiling 262 Hz. **5.2x margin.** |
| The Radxa's 40-pin header | **WORKS** | 16 of 27 usable signal pins used. 11 free. |
| The trunk MCU's 20-pin package | **WORKS** | 12 of 20 used. 8 free. |
| Three **power** pins on the same 3-pin lead | **WILL NOT WORK** | the neck carries 6.28 A rated / 12.78 A stall through one 4 A contact = **157 % / 320 %** |
| The fix | **WORKS** | 6-pin neck cable (power doubled) + head board first in the chain = 3.14 A per contact, **79 %** |

**Nothing can be ordered today.** `robot-hat-revc/` has not been drawn and the trunk board has
not been drawn. §7 lists what has to happen first, in order.

---

## 2. What the electronics are

Fifteen Feetech HD-1910-C001 serial-bus servos, one Radxa Zero 3W running the walking policy, a
camera, a ToF, a speaker, a microphone, an IMU and one NP-F550 camera battery. Two custom boards
tie them together.

![Block diagram](block-diagram.png)

| # | subsystem | what it is | verdict | why |
|---|---|---|---|---|
| 1 | Servo bus (data) | one half-duplex wire, Feetech SCS at 1 Mbps, 15 servos + the trunk MCU as ID 200 | **WORKS** | 301 B/tick of a 2000 B budget; three free settings make it true (§4) |
| 2 | Radxa 40-pin header | RK3568, UART2 + I2S3 + I2C3 + a handful of GPIO | **WORKS** | 16 of 27 usable signal pins; the audio swap adds zero pins |
| 3 | Trunk MCU (STM32G031F6P6) | IMU reader, bus slave ID 200, the only real battery measurement | **WORKS** | 12 of 20 pins; single-wire USART2 needs no buffer chip |
| 4 | IMU (LSM6DSV16X) | the sensor the policy was trained on, in the trunk where the policy expects it | **WORKS** | SPI1 + INT1, four pins, already drawn in `imu-to-dxl/board.py` |
| 5 | Audio (MAX98357A + ICS-43434) | I2S amp and I2S MEMS mic, replacing the TLV320AIC3104 codec | **WORKS** | both share the four I2S3 pins; mainline Linux drivers; no MCLK, no I2C setup |
| 6 | ToF (VL53L8CX) | off-board breakout on a 6-way JST SH | **WORKS** | < 40 mA, I2C3 + INT + LPn |
| 7 | Neck cable | the only cable through the neck: 2x VBAT, 2x GND, DATA, spare | **WORKS as redesigned** | 3.14 A per contact = 79 %. The 3-pin version is 157 %. |
| 8 | Head feed connector (as drawn in rev C) | one TE 292133-3, 4 A per contact | **WILL NOT WORK** | 6.28 A rated, 12.78 A stall through it |
| 9 | Head 5 V converter | Pololu D30V30F5 in rev B | **WILL NOT WORK, replacement not chosen** | its input range starts at 5.0 V and the bus sags to 4.26–3.68 V in a fall. Three candidates in §5. |
| 10 | Per-branch PTC fuses | one polyfuse per port | **WORKS only as harness protection** | a PTC cannot give selectivity here; a head-servo short trips the neck PTC and takes the Radxa down |
| 11 | Reverse polarity + main switch | nothing in rev B | **WILL NOT WORK as drawn** | one P-FET cannot be both; two AON6407 back-to-back can (§5) |
| 12 | Battery pack (NP-F550) | 2S, 6.6–8.4 V, 18.7 Wh | **CANNOT DETERMINE** | no vendor publishes its max discharge or its protection trip. Everything in the fall table hangs on it. |
| 13 | HD-1910 lead and plug | AMP 2.0-3P per Feetech's text, 5264 2.5 mm in its own schematic | **CANNOT DETERMINE** | no servo in hand; the 15 are pre-ordered from a factory that has not started |
| 14 | Battery spring contacts | custom stamped, on the trunk board | **CANNOT DETERMINE** | the 4.000 mm pitch in `banana-contact/` is derived from a printed window, never measured on a pack |
| 15 | Bus direction control | rev B ships Hi-Z at boot; no software drives TXEN | **FIXABLE, fix known** | Feetech's own auto-direction circuit (spec p.7/7) + R6 = 33 R |

### What blocks ordering the PCB

| # | blocker | who or what settles it | how long |
|---|---|---|---|
| B1 | **`robot-hat-revc/` does not exist.** Rev B is drawn and fails its own checks (layout meter 3 FAIL, power sim FAIL in 17 of 18). | fork `robot-hat-revb/board.py`, swap the audio block, drop the BMI088, 4 layers | a working session |
| B2 | **The trunk board does not exist.** `imu-to-dxl/board.py` is the starting point and is missing the battery contacts and the fused ports. | extend that file | a working session |
| B3 | **The 5 V converter is not chosen** (§5). It decides the head board's floorplan. | one USB power meter inline with the Radxa while the policy runs | 15 min |
| B4 | **The pack's internal resistance is unmeasured.** Every voltage in the fall table hangs on it. | a 3-servo stall step with a DMM on the pack terminals; R = dV/dI | 20 min |
| B5 | **The Radxa header pitch is unverified.** The V1.12 schematic names the symbol `2X20-F-2MM`; the board places a 2.54 mm socket. If it is really 2.0 mm the whole hat is scrap. | one caliper across pins 1 and 3 of the board Leif already has | 1 min |
| B6 | **The HD-1910 lead pitch is unmeasured.** Six connectors on the order are drawn 2.0 mm. | one servo in hand, or a photo from Feetech with a scale | blocked until a servo exists |
| B7 | **Joey has not answered.** Twelve questions in `../order-2026-09-24/JOEY-INSPECTION.md`; nine are things our own tools flagged and we cannot settle alone. | Joey | his turnaround |

B5 and B3 are the two that cost minutes and unblock the most. Do them first.

---

## 3. How it works — the signal path

**One wire, sixteen devices, twenty milliseconds.**

The Radxa's UART2 (`/dev/ttyS2`, header pins 8 and 10) runs at 1 Mbps, 8N1 — **10.0 µs per byte**,
so 2000 bytes fit in a 20 ms tick. The line is half duplex: an SN74LVC1G126 drives it when TXEN
is high, an SN74LVC1G125 listens when TXEN is low, and a 33 Ω series resistor (R6) tames the edge.
That one wire runs down the neck, reaches the trunk board's star point, and fans out to three
branches. Every servo and the trunk MCU sits on it, each answering to its own ID.

Per tick, the policy does exactly two transactions:

| step | packet | bytes | time |
|---|---|---|---|
| 1 | SYNC WRITE `0x83`, 15 goal positions in one frame | 53 | 530 µs |
| 2 | SYNC READ `0x82` of all 16 devices, 8-byte block at address 56 (position, velocity, load, voltage, temperature) — 24 B out, 16 × 14 B back | 248 | 2480 µs |
| 3 | 16 × 50 µs bus turnaround between each reply | — | 800 µs |
| | **total** | **301 B** | **3.81 ms of 20 ms = 19.1 %** |

Ceiling: **262 Hz**. Against a 50 Hz tick that is **5.2x margin**. Even the pessimistic variants
stay clear: add the current register and it is 413 B and 203 Hz; drop SYNC READ entirely and do
16 individual reads and it is 4.85 ms and 206 Hz; assume double the turnaround and it is 217 Hz.

Three settings make this true and all three are free:

1. Baud stays at the factory 1 Mbps (register 6 = 0).
2. Status return level (register 8) = 0, so sync writes draw no replies.
3. Read the 8-byte block at address 56, not Pollen's 12 bytes at 124.

The only way to break 50 Hz on data is USB latency, and only on the bring-up path: the FE-URT-1's
FTDI chip defaults to a 16 ms latency timer, and 16 individual reads through it is 256 ms per tick
= 3.9 Hz, fatal. The production path is the native UART through the head board's buffers and has
no USB stack in it. Keep the FE-URT-1 as a bench tool; it never goes in the robot.

**The trap on this path** (nobody had written it down before today): Radxa's own hardware page
says UART2_M0 on pins 8/10 is the U-Boot console at 1500000n8, and "is not recommended for use as
a normal UART … input on the serial port will interrupt the boot process and the device may fail
to boot." Two real consequences: boot console output lands on the servo bus unless TXEN is held
off (fix: a hard 10 kΩ pull-down on header pin 7, one resistor, so the driver is disabled at
reset before any GPIO is configured), and servo traffic during U-Boot is console input (fix:
Radxa's own — set `prompt` and `timeout` to 0 in `/etc/default/u-boot`, run `u-boot-update`, mask
`serial-getty@ttyS2`). Pollen ran the bus on `/dev/ttyS2` and shipped, so this works. It is the
single most likely bring-up failure and it belongs in the build book.

**What comes back.** Each servo reports its position, velocity, load, input voltage and
temperature in the same block the policy already reads, and its current on register 69 if we ask
for it. The trunk MCU answers as ID 200 with the IMU and, new in rev C, with the real pack
voltage from its own ADC. That last one matters more than it sounds: `robotd` today derives
battery percent from `present_input_voltage` read through the servos (`model.rs:99-128`, mapping
6.6 V empty to 8.2 V full), and that register reads the sagged rail, not the pack. During a walk
the same pack reads 6.37 V under a five-servo stall and 7.17 V a moment later, so the gauge
reports "empty" every time the robot takes a hard step. A true pack sense on the trunk board
fixes it.

## 3b. How it works — the power path

![Power tree](power-tree.png)

Battery in the trunk, converter in the head, and the servo bus carries the power both ways. Rev C
turned rev B's flow around: rev B ran a battery cable up through the neck to the head and the
servo bus back down, so both neck cables carried the current of all fifteen servos. Rev C has one
cable through the neck.

```
NP-F550 2S (6.6-8.4 V)
  -> spring contacts
  -> Q1 + Q2 AON6407 back-to-back (reverse block AND main switch), gates via SW1 + 100k + 100nF
  -> F1 10 A fuse (hard shorts only)
  -> D1 SMBJ8.5A TVS (spike clamp, not a regulator)
  -> star: 470 uF polymer + 2 x 22 uF
      |- LP2985A-33 -> +3V3 for the IMU, the MCU and the divider (cap the load at 40 mA)
      |- R1/R2 100k/47k -> PA0 ADC, the robot's only real battery measurement
      |- J1 neck (6 contacts, power doubled) -> head board
      |     -> 5 V converter -> Radxa header pins 2 and 4
      |     -> J3 head branch A: id30, id31, id32
      |     -> J4 head branch B: id33, id34
      |- J2 left leg (5 contacts on the first lead) -> id20..id24
      |- J3 right leg (5 contacts on the first lead) -> id10..id14
```

Five things in that tree are decisions, not copies of rev B, and each is in §5.

---

## 4. Leif's question, answered plainly

> *"how will this cable with this amount of pins from the hat control all of the 16 servos and get
> the information from them in 50 hz — is it enough?"* and *"im not sure that this amount of pins
> is enough"*

**Data: yes, with 5.2x to spare.** The HD-1910 is a serial-bus servo, not a PWM servo. It does not
need a pin each. Sixteen devices share three wires — ground, power, one data line — and each one
answers to its ID. The whole 50 Hz conversation is 301 bytes, which at 1 Mbps takes 3.81 ms of
every 20 ms tick. The bus is idle 81 % of the time. You could run the robot at 262 Hz on the same
wire before the bytes ran out.

**Pins on the Radxa: yes, 11 spare.** The 40-pin header has 8 grounds, two 5 V pins, two 3.3 V
pins and one that is not connected on this board — 27 usable signal pins. Rev C uses 16 of them.
The audio change everyone worried about costs nothing: the I2S amplifier and the I2S microphone
share the same four I2S3 pins the codec used, and both take their channel assignment from a strap
resistor instead of a GPIO. Two of the free pins (16 and 18) are held in reserve so the bus can be
moved off the U-Boot console if that fight is not worth having.

**Pins on the trunk MCU: yes, 8 spare.** 12 of 20 used on the STM32G031F6P6.

**Current: no, and this is the real answer to the worry.** The pin the head feed runs through is
rated 4 A (TE's own product page for the 292133-3). The head needs five servos at rated torque
(4.50 A) plus the Radxa referred to the bus (1.78 A) = **6.28 A rated, 12.78 A at stall**. Through
one 3-pin lead that is **157 % at rated load and 320 % at stall**, on a connector that also has to
survive 340° of neck yaw. Every leg's first lead has the same problem at a smaller scale: 4.50 A
through one 4 A contact.

![Neck cable pinout](neck-cable-pinout.png)

**The fix is two changes and both are cheap:**

1. **Double the power contacts.** Six-pin neck cable (2 × VBAT, 2 × GND, DATA, spare) and a
   five-pin first lead per leg. Two contacts per rail is 8 A: the neck runs at 79 % and the legs
   at 56 %. Only the *first* lead of each leg needs this — segment two carries 3.60 A and every
   segment after that is lower, so the stock 3-pin leads are fine from the second servo on. That
   is one custom lead per leg, not a second cable through the hip bay (which the mechanical
   census says has 0.00–0.50 mm of plug clearance at six seats already).
2. **Put the head board FIRST in the head chain.** Rev C as drawn chains
   `trunk → id30 → id31 → id32 → id33 → id34 → head board`, which pushes the Radxa's whole 1.78 A
   through five servo bodies and ten of their sockets. Reversed —
   `trunk → head board → {A: id30,31,32} + {B: id33,34}` — no servo's internal link ever sees more
   than 2.70 A. Cost: one extra 3-pin socket on the head board. It also removes the worst unknown
   in the design, because no Feetech document states the through-current rating of a servo's own
   daisy-chain link.

**A footnote on a reviewer's answer.** A reviewer noted on 2026-09-24: *"PCA9685 is the i2c servo driver
chip for the ducklings, 16 servos total on the i2c bus - 2 MCU pins."* He is right and it is the
right chip for the Ducklings, whose servos are PWM. Microduck's HD-1910 is already a bus servo, so
it needs one data pin rather than two. Both routes land in the same place: **you do not spend a
pin per servo.**

---

## 5. The five decisions in the power tree

Each of these came out of today's arithmetic and each replaces something rev B carried.

**5.1 A plain 5 V buck will not work.** Model the fall with the rev B SPICE deck's own stalled
servo (3.70 Ω): ten servos stalled pulls the rail to 5.59 V at a 0.12 Ω pack and 4.42 V at 0.25 Ω;
fifteen stalled reaches 3.68 V. A TPS563201-class buck needs Vin ≥ 4.5 V plus dropout to hold 5 V
out, so it loses regulation and the Radxa reboots mid-fall, with SD-card corruption as the
second-order damage. Three candidates, all in stock at LCSC today, and the passes disagree:

| candidate | LCSC | input range | out | stock | $ @10 | covers the fall? | hand-solderable? |
|---|---|---|---|---|---|---|---|
| TPS63070 buck-boost | C109322 | **2.0 – 16 V** | 2 A | 26 284 | 0.858 | yes, all the way to 3.68 V | VQFN-15-HR, stencil only |
| TPS62933 buck | C3200405 | 3.8 – 30 V | 3 A | 41 022 | 0.504 | yes, to 3.8 V | SOT-583, 0.5 mm pitch, hardest part on the board |
| SY8205FCC buck | C111875 | 4.5 – 30 V | 5 A | 22 852 | 0.348 | **no** — quits below 4.5 V | SOIC-8-EP, easy |
| (rev B) Pololu D30V30F5 | — | 5.0 – 45 V | 3.4 A | — | **29.95** | no | through-hole module, cannot be machine-placed |

**Unresolved, and the deciding measurement is one meter reading.** The TPS63070's 2 A output is
5 V × 2 A = 10 W, and the Radxa's assumed load is 12 W (2.4 A) — over the part. But that 12 W is
the vendor's "5 V/2 A or higher" adapter recommendation plus 2 W for camera and audio, not a
measurement. **Put a USB power meter inline with the Radxa while the policy runs.** If it draws
under about 1.8 A the TPS63070 is the answer and the whole fall range is covered. If it draws more,
the TPS62933 at 3 A is the answer and the 3.68 V corner is accepted as a reboot case. Either way
the $29.95 Pololu module goes — it is 82 % of the head board's actives bill and cannot be
machine-placed.

**5.2 Capacitors cannot fix the sag, so stop sizing them as if they could.** C = 2·P·t/(V1²−V2²):
riding 12 W for 20 ms from 7.0 V down to 2.5 V needs 11 228 µF; for 200 ms, 112 mF. Conversely
2200 µF lasts **3.92 ms** and a fall-stall lasts 100 ms and up. The rev B sim found this
independently — its minimum voltage is the same to four digits with 470 µF, 1000 µF and none at
all. So bulk C is sized for hot-plug and ripple: 470 µF polymer + 2 × 22 µF X7R at the star.

**5.3 Soft-start is mandatory, not optional.** 470 µF on 100 nH of lead is Z = √(L/C) = 14.6 mΩ:
an undamped hot-plug peak of 576 A ringing to 2 × 8.4 = 16.8 V, against a servo whose absolute
maximum is 8.4 V. 100 nF on the P-FET gate with 100 kΩ ramps in 10 ms: 840 V/s, 0.39 A inrush,
16.6 mJ in the FET.

**5.4 One P-FET cannot be both the reverse-polarity block and the main switch.** In the blocking
orientation its body diode keeps the load connected when the gate is off. Two AON6407
common-source back-to-back do both, and the gates are pulled low by a 59-cent slide switch
carrying **84 µA** — so no 10 A mechanical switch is needed anywhere in the robot. At the realistic
4.3 A peak the pair burns 0.37 W (18–30 °C rise). At 10 A it burns 2.00 W, which is why a stall
must not be held.

**5.5 Per-branch PTCs do not do what the rev C text says they do.** They are not selective. A
short on a head servo lead trips the 6 A neck PTC and takes the Radxa down with it, and a
2920L600 also puts 20 mΩ in the neck path — 0.126 V and 0.79 W at the rated case. Size them as
harness protection and say so on the schematic. The real branch protection is in firmware: the
servo current register at address 69 is readable for all 16 devices inside the 50 Hz tick with 5x
margin, and register 48 sets a torque limit. Keep one 10 A main fuse for hard shorts and one 3 A
PTC on the head board's converter feed, where the legitimate maximum is 2.02 A and a PTC cannot
nuisance-trip.

**One more thing worth telling Leif.** Pollen's "~1 h" runtime back-computes to 18.7 W = 2.53 A,
which matches the servos alone and leaves no room for the computer. With the Radxa on the same
pack it is **35 minutes**, not an hour. 18.7 Wh ÷ 31.8 W.

---

## 6. The two boards and the cable between them

### Head board rev C — 65 × 30 mm, 4 layers, sits on the Radxa header

Forked from `robot-hat-revb/`, which failed five layout rounds. Three of the four joins that
stayed open longest were codec nets, so rev C deletes the codec: out go the TLV320AIC3104, its
1.8 V LDO and its 12 MHz oscillator, and out goes the BMI088 (the IMU belongs in the trunk, where
the walking policy reads it). In come a MAX98357A I2S amplifier and an ICS-43434 I2S microphone,
which share the four I2S3 pins and need no MCLK and no I2C setup. Both have mainline Linux drivers
(`sound/soc/codecs/max98357a.c`, `ics43432.c`, checked in torvalds/linux master today).

Kept from rev B: the bus buffers, the ToF socket, the 40-pin socket. Changed: 2 layers → 4
(rev B's own conclusion — it turns two of its three failing meter rows green together), R6 0 Ω →
33 Ω, the Pololu module → an LCSC converter, and the head feed connector → 6-pin.

Three parts carried over from rev B are wrong for rev C and were caught this morning:

- **FB1** (Murata BLM15AG601SN1D) is rated **300 mA**, not the "1.3 A" the rev B BOM labelled it.
  It was fine filtering the codec's analog pins. Filtering a 3.2 W amplifier that peaks near 1.6 A
  it is 5x over. Delete it, or specify a 2 A bead.
- **F1** (Littelfuse 1812L260) — every variant in stock at LCSC is rated **8 V maximum working
  voltage** and a full NP-F550 2S pack is 8.4 V. It is over its voltage rating at the top of every
  charge, before any current question. 1812L400/12GR (C7542976, 4 A hold, 12 V, $0.106 @10) fixes
  both at once.
- **R8/R9** 12 Ω 0402 (C270650) shows **1 in stock**. Substitute C17445 in 0805, or pick another
  0402 at draw time.

And one question that was carried open can be closed: the **0.150 mm annular ring** on 148 vias
meets JLCPCB's stated absolute minimum for multilayer (0.15 mm) exactly. Widen the via pad to
0.65 mm in the rev C draw and stop carrying the question — it costs nothing.

### Trunk board — new, replaces `imu-to-dxl/` and `banana-contact/`

Three custom boards become two. It holds the NP-F550 spring contacts, the whole power tree of §5,
the LSM6DSV16X IMU at the site the policy expects (−21, 0, 105.3), an STM32G031F6P6 answering as
bus ID 200 in the servos' own protocol, and four ports: neck, left leg, right leg, bench.
`imu-to-dxl/board.py` already builds most of it. Rev C drops that file's 74LVC1G125 because the
G0's USART does single-wire half duplex itself.

It has to fit a trunk cavity of 37.5 cm³ whose largest free cube is 12 mm, so the board is long
and thin rather than square. Outline not drawn.

### The neck cable

200 mm, six conductors, TE 292133-6 at both ends, straight through 1-to-1. Two 22 AWG for VBAT,
two 22 AWG for GND, one 26 AWG for DATA, one 26 AWG spare. See the pinout diagram above.

Voltage drop is not what sizes it — heat is. At 6.28 A over a 400 mm loop even 26 AWG drops only
0.336 V, inside the 1.10 V budget, but it dissipates 2.11 W inside a 25 mm neck and runs at three
times its chassis rating. What sizes this cable is the ampacity of each conductor and the
per-contact rating of the housing.

---

## 7. Readiness to order

**Verdict: NOT READY.** In order:

| step | what | who |
|---|---|---|
| 1 | Caliper across Radxa header pins 1 and 3 (B5) | Leif, 1 minute |
| 2 | USB power meter inline with the Radxa while the policy runs (B3) | Leif, 15 minutes |
| 3 | DMM on a freshly charged NP-F550; if it reads above 8.4 V a series Schottky goes in the tree | Leif, 60 seconds |
| 4 | 3-servo stall step, log pack volts, R = dV/dI (B4) | Leif, 20 minutes — needs one servo |
| 5 | Joey answers `../order-2026-09-24/JOEY-INSPECTION.md` | Joey |
| 6 | Draw `robot-hat-revc/` and the trunk board; meter + KiCad DRC + gerbers | next session |
| 7 | Upload gerbers to JLCPCB for the real bare-board and stencil price | after 6 |

### What Joey inspects

His list is already written, twelve items, nine of them things our own tools flagged and could not
settle. The three that decide whether the board is scrap: the **header pitch**, the **bus
direction circuit** (does Feetech's auto-direction circuit hold at 1 Mbps on a 1.15 m branched bus
with 15 taps, or do we need a real transceiver with a driven DE?), and **R6 = 33 Ω** (our sim says
63.3 mA of contention and −1.65 V undershoot at 0 Ω; 33 Ω turns all three rows green). Then power:
the 5 V converter choice of §5.1, F1's size, the ground return, reverse polarity, and the shared
5 V node. Then the fab questions. Add one more to his list that is new today: **is the doubled
6-pin neck connector the right answer to §4, or does he want a different connector family?**

### What Leif hand-assembles at the workshop

`../order-2026-09-24/HAND-ASSEMBLY.md` is the sequence. Short version: order a frameless
0.12 mm stencil with the boards, one reflow pass for the whole top side, then through-hole by
hand, then the socket. The hard parts in rev C:

| part | package | why it is hard | method |
|---|---|---|---|
| MAX98357A | TQFN-16-EP 3×3, 0.5 mm, exposed pad | no leads to touch, and the pad under it has to wet | stencil, paste, hot plate |
| ICS-43434 | LGA-6, bottom port | leadless, and the acoustic port must stay free of paste and flux — **never wash or ultrasonic-clean it** | stencil with the port aperture removed, no cleaning |
| LSM6DSV16X | LGA-14 2.5×3, 0.5 mm | leadless | stencil + hot plate, loupe before reflow |
| TPS62933 (if chosen) | SOT-583, 0.5 mm pitch | smallest pitch on the board | stencil + hot plate only |
| ~30 × 0402 | 0402 | not hard to solder, hard to *place* | stencil + curved ESD tweezers + microscope |
| J1 2×20 socket | through hole | it is the mechanical reference; the stack must land on 7.3 mm | two opposite corners, check square against a real Radxa, then the other 38 |

Everything else — SOT-23, TSSOP-20, 0805, 1206, 1812 — is iron work.

### Cost, as far as it is known

| | qty 1 | qty 10 |
|---|---|---|
| Head board actives + passives (with an LCSC buck) | — | **$6.82** |
| Head board keeping the Pololu module | — | $36.42 |
| Trunk board | — | **$6.86** |
| **Both boards, one robot** | — | **$13.68** |
| Power-tree parts alone (inside the above) | $7.06 | — |
| Bare boards + stencil | **CANNOT DETERMINE** | — |

Bare-board price could not be fetched. JLCPCB publishes no price API — four endpoint shapes
returned 404 and the quote page is a JS app with no price route — and the only published rate is
their 4-layer area rate of $70.6/m². At that rate five head boards is $0.69 of area and five trunk
boards $0.40, so at prototype quantity the price is set entirely by the order minimum, the ENIG
surcharge (~$0.61 for five) and shipping. The number appears after a gerber upload, and rev C's
gerbers do not exist.

---

## 8. Open items, and what settles each

| # | open item | verdict today | what settles it | how long |
|---|---|---|---|---|
| 1 | NP-F550 internal resistance | CANNOT DETERMINE | 3-servo stall step, DMM on the terminals, R = dV/dI | 20 min |
| 2 | NP-F550 protection trip current | CANNOT DETERMINE | current-limited electronic load ramp on a real pack; destructive-ish on a cheap part | 30 min |
| 3 | Pack terminal voltage at full charge vs the servo's 8.4 V absolute max | CANNOT DETERMINE | DMM across a freshly charged pack | 60 s |
| 4 | Radxa actual current draw — decides §5.1, the neck gauge and the runtime claim | CANNOT DETERMINE | USB power meter inline while the policy runs | 15 min |
| 5 | Radxa 40-pin header pitch — if it is 2.0 mm the hat is scrap | CANNOT DETERMINE | caliper across pins 1 and 3 | 1 min |
| 6 | HD-1910 lead conductor gauge and plug pitch | CANNOT DETERMINE | one servo in hand (OpenELAB restock est. 2026-10-23), or a Feetech photo with a scale | blocked |
| 7 | Is Feetech's "AMP2.0-3P" a genuine TE AMP CT? The 4 A figure is TE's, for TE's part; a clone housing may be 2 A | CANNOT DETERMINE | same servo, same question to Feetech | blocked |
| 8 | Through-current rating of a servo's internal daisy-chain link | CANNOT DETERMINE | ask Feetech; §4's head-board-first change makes it not matter above 2.70 A | — |
| 9 | TE 292133 crimp wire range — the cable table assumes 22 AWG fits | CANNOT DETERMINE | TE's drawing, not yet fetched | 10 min |
| 10 | Radxa's own 3.3 V rail budget from header pin 17 | CANNOT DETERMINE | nothing fetched states it; if it is small the head board needs its own LDO off 5 V | ask Joey |
| 11 | Stall duration — the fall analysis treats a stall as indefinite | not written | choose a firmware torque-limit timeout; if it cuts within ~50 ms the pack never nears its trip and half the risk disappears | design decision |
| 12 | NP-F550 spring contact pitch and part | CANNOT DETERMINE | caliper on a pack; no LCSC line exists for the contact | 5 min |
| 13 | 100 µF 25 V polymer cap (C1) has no order code — open since rev B (decision S18) | open | pick one at draw time | 5 min |
| 14 | STM32G031F6P6 vs G030F6P6 — $1.61 cheaper, 8× the stock, same package | open | check ST's G030 alternate-function table for half-duplex USART on PA2 | 15 min |
| 15 | ICS-43434 is bottom-ported and no mic hole exists in any measured head interface | real problem | a printed-part change in the same week as the parts order | CAD session |
| 16 | `head_yaw` servo lead needs 169 mm; stock is 150 mm | real problem | one custom lead, or move the connector seat | CAD session |
| 17 | The neck has no cable feature at all — nothing retains or routes the 6-way cable | real problem | add it in CAD | CAD session |
| 18 | A Feetech SCS driver does not exist; `robotd` speaks Dynamixel 2.0 | real problem | port it; bench-test with the FE-URT-1 before the robot exists | firmware session |
| 19 | LCSC's own API is Akamai-403 (`wmsc.lcsc.com`), reconfirmed today. JLCPCB's parts endpoint is open and returns LCSC code, stock, library type and the full price ladder | tooling gap | land the working script in `parts.find` (`bin/parts`) and record it in ce-changelog so the next pass does not rediscover it | 30 min |

### The three that matter most

1. **The pack.** Items 1, 2 and 3. Every voltage in the fall table, F1's size, the converter
   choice and the neck gauge hang on a battery nobody has metered. Three measurements, under
   30 minutes total, on a pack Leif already has.
2. **The Radxa's current.** Item 4. It decides the converter, and the converter decides the head
   board's floorplan. One meter, 15 minutes.
3. **A servo in hand.** Items 6, 7 and 8 close together, and one question sent with the servo order
   closes all three: *what is the conductor gauge of the supplied lead, what is the per-circuit
   current rating of the AMP2.0-3P housing you fit, and what current may pass through the servo's
   internal link between its two sockets?*

---

## 9. Files

| file | what |
|---|---|
| [STATUS.md](STATUS.md) | this page |
| [DATASHEET.md](DATASHEET.md) | ratings, pinouts, bus timing, power budget, BOM |
| [block-diagram.svg](block-diagram.svg) | the whole system |
| [power-tree.svg](power-tree.svg) | every power stage with its current and rating |
| [neck-cable-pinout.svg](neck-cable-pinout.svg) | every conductor in the neck cable |
| [diagrams.py](diagrams.py) | regenerates all three, stdlib only |

Read-only sources this page merges, all in `../`: `TWO-BOARDS-REV-C.md`,
`SIGNALS-PIN-BUDGET-REV-C.md`, `CONTROLLER-PARTS-REV-C.md`, `robot-hat-revb/`, `imu-to-dxl/`,
`banana-contact/`, `order-2026-09-24/`, and `../../docs/ELECTRONICS-AND-SOFTWARE.md`. Part facts
come from `ce-parts/feetech-hd-1910-c001`, `ce-parts/radxa-zero-3w`, `ce-parts/np-f550` and
`ce-parts/lsm6dsv16x`. Prices and stock were fetched from LCSC through the JLCPCB parts API on
2026-09-24.
