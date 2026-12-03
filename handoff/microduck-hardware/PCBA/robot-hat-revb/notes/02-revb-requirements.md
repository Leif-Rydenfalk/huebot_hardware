# Robot hat rev B: requirements for the Feetech HD-1910-C001

2026-09-17. Read-only study. Nothing in `electronics/robot-hat/` (rev A) was changed.
Every number below is quoted from a named file or computed by the script in Appendix B.
Nothing was measured on hardware.

## The six decisions

| # | requirement | rev A | decision for rev B |
|---|---|---|---|
| 1 | servo connector and ports | FAIL: JST B3B-EH-A, drawn for XL330 | 2 x TE AMP CT 2.0 mm 3-pin vertical header (292133-3 pattern: pitch 2.0, drill 0.85). Port 1 = bus, port 2 = bench/spare. Leg branches split in a trunk hub, off this board. Test-mate a servo lead first. |
| 2 | servo power | FAIL: VBAT to SERVO_V through R1 0 ohm on 0.8 mm copper (2.76 A at 20 degC rise) | Servo current does not cross this board. The hat takes its own feed (3.8 A max) through a Littelfuse 1812L260/16 PTC. Servo power goes pack, fuse, trunk star point, chains. |
| 3 | half-duplex bus | CANNOT DETERMINE: one 74LVC1G125, 10 k pull-up makes every rising edge | SN74LVC1G126 TX driver + SN74LVC1G125 RX buffer, TXEN from header pin 7 (GPIO3_C4) with a 10 k pull-down. Solder jumper for Feetech's auto-TXEN transistor as the fallback. |
| 4 | IMU | FAIL: imu_to_dxl as Dynamixel ID 200 cannot share a Feetech bus | BMI088 stays on I2C3 as the head IMU. It does not become the control IMU. The trunk IMU stays in the trunk and moves to Feetech framing on the same bus. |
| 5 | codec 1.8 V DVDD | FAIL: rail ends on TP1 | TI TLV70018DDC (SOT-23-THIN 5), EN tied to IN, 1 uF X5R/X7R in and out. |
| 6 | J5 JST SH 4-pin side entry | FAIL: land length and anchor position wrong | SM04B-SRSS-TB lands per JST eSH p.1: signal 0.6 x 1.55, anchors 1.2 x 1.8 at x = +/-2.80, 3.875 below the signal row. |

---

## 1. Servo connector and number of bus ports

### What the vendor says

- `HD-1910-C001-spec-A0-20260907.pdf` p.3/7 item 6-7: type "AMP2.0-3P", PVC lead 15 +/-0.5 cm.
  Pin 1 Signal (TTL), pin 2 Vcc, pin 3 GND. All three wires are listed as black, so the housing key is
  the only polarity guard.
- Same PDF p.7/7 reference schematic: servo ports P2 and P5, each "1 DATA, 2 DC6-9V, 3 GND", symbol
  label "5264". Two ports.

### A conflict to settle before ordering

The spec table says AMP 2.0 (2.0 mm pitch). The reference schematic symbol says 5264, and Waveshare's
ST3215 wiki page calls Feetech's 3-pin plug "5264" at 2.54 mm. The schematic also says "DC6-9V", which is
outside this servo's 4 to 8.4 V range (item 5-1), so that drawing is a generic Feetech sheet reused for this
model. The spec table is the model-specific source and wins until a part in hand says otherwise.

**Check, 2 minutes:** calipers across the three contacts of one servo lead. 4.0 mm centre to centre means
2.0 pitch. 5.0 mm means 2.5 pitch and this whole section changes.

### Footprint (TE AMP CT, the family the name "AMP 2.0" refers to)

Source: TE customer drawing 292133 rev P, "POST HEADER ASS'Y (BOX-V TYPE) W/O KINK, AMP CT CONNECTOR 2mm
PITCH", sha256 `da351fc1...79672a`, fetched 2026-09-17.

| item | value | from |
|---|---|---|
| part, 3 positions, natural | 292133-3 | drawing table, POS 3 |
| pitch | 2.0 +/-0.1, not accumulated | "RECOMMENDABLE P.C. BOARD LAYOUT" |
| hole | dia 0.85 +0.05/-0 drilled (dia 0.8 +0.1/-0 punched) | same |
| post | 0.6 square | "dia 0.6 CIRCUIT NO.1" |
| body | A 4.0, B 7.8, D 7.0; depth 5.8; 6.8 above board | table row POS 3, section E-E |
| body overhang | 1.6 past circuit 1, 2.2 past circuit 3 | top view |
| PCB thickness | 0.8 to 1.6 | layout note |
| product spec | 108-60016 (= spec A: 3 A at 24 AWG, 2 A at 26 AWG, 1 A at 28 AWG, 125 V) | drawing title block; AMP CT series catalogue p.7 |
| mating crimp housing | 179228-3, spec D: 4 A at 22 AWG, 2.5 A at 26 AWG | catalogue p.5 and p.7 |

Pad diameter 1.5 mm over the 0.85 drill is our choice (0.325 mm ring). Pin 1 square pad = Signal.

The servo lead's wire gauge is not in the Feetech PDF. So the contact rating that applies is somewhere
between 1 A (28 AWG) and 4 A (22 AWG): CANNOT DETERMINE until a lead is measured or Feetech answers.

### How many ports

The chain in `wiring/README.md` section 1 runs hat, 34 mouth, 33 head_roll, 32 head_yaw, 31 head_pitch,
30 neck_pitch, then the imu_to_dxl board in the trunk, which was the only device with 3 or more bus
connectors, so it was the branch point for the two legs.

Rev B keeps one bus cable through the neck and moves the branch into the trunk:

- **Hat port 1, bus.** Hat to the head string (5 servos), which continues down to a trunk hub.
- **Hat port 2, bench and spare.** Same DATA and GND. Every servo arrives as ID 1 (research README section 3,
  item 4). A new servo plugged in here can be given its ID without unplugging the chain.
- **Trunk hub, off this board.** Passive: 4 AMP 2.0 headers bussed together (head string in, left leg, right
  leg, trunk IMU) plus the servo power star point (section 2).

Why not 3 or 4 ports on the hat: every extra port on the hat is one more cable through the neck's 340 degrees
of yaw, which `wiring/README.md` section 2 already names as the routing problem. Pollen's public HAT carried
two motor connectors, J13 and J14 (`electronics/netlist.py` segment `dxl` note). Feetech's reference also
shows two.

---

## 2. Servo power

### Currents

Source: HD-1910 spec p.3/7, 7.4 V column (the pack is 6.6 to 8.2 V, `netlist.py` SERVO_V_BAND): idle 20 mA,
no-load running 210 mA, rated 900 mA, stall 2 A +/-10 %. The sheet has no column for 8.2 V.

| case | A | basis |
|---|---|---|
| all 15 idle | 0.30 | 15 x 20 mA |
| typical walking | 6.6 | 5 leg servos at rated, the other 10 at no-load. This is a stated basis. The servos report present current (item 7-10), so a walking log replaces it. |
| design continuous | 13.5 | all 15 at rated |
| worst case | 30.0 | all 15 stalled (a fall into a jam) |
| worst case +10 % | 33.0 | stall tolerance, item 5-6 |
| one 5-servo branch, rated / stalled | 4.5 / 10.0 | |

Over-current protection is off by default (research README section 3). So 30 to 33 A is a real case.

### Copper, IPC-2221 external layer

Same formula and constants as `robot-hat/board.py` `ipc2221_amps()`. Width in mm.

| A | 1 oz, 10 degC | 1 oz, 20 degC | 2 oz, 10 degC | 2 oz, 20 degC | case |
|---|---|---|---|---|---|
| 6.6 | 4.06 | 2.66 | 2.03 | 1.33 | typical |
| 13.5 | 10.88 | 7.15 | 5.44 | 3.57 | design continuous |
| 30.0 | 32.74 | 21.50 | 16.37 | 10.75 | all stalled |
| 33.0 | 37.34 | 24.52 | 18.67 | 12.26 | all stalled +10 % |
| 4.5 | 2.39 | 1.57 | 1.20 | 0.79 | one branch rated |
| 10.0 | 7.19 | 4.72 | 3.60 | 2.36 | one branch stalled |
| 3.79 | 1.89 | 1.24 | 0.94 | 0.62 | hat's own VBAT input, worst |

Rev A routes VBAT, SERVO_V and V5_HAT at 0.8 mm, which `board.py` computes as 2.760 A at a 20 degC rise.
That is 20 % of the design continuous current.

### Decision: the servo current does not pass through this board

1. **Copper.** The all-stall case needs 10.75 mm of 2 oz copper at a 20 degC rise, out and back. The board is
   30 mm wide and also carries the 40-pin header, the codec, the IMU and the buck module.
2. **Connector.** The best AMP CT rating is 4 A per contact (22 AWG). One 5-servo branch at rated current is
   4.5 A. One port cannot feed a branch even without a stall.
3. **Cable.** The hat is in the head. The trunk-to-head feed is 340 mm through 720 degrees of joint range
   (`wiring/README.md` section 2). Sending 30 A up to the head and back down to the legs doubles that path.

What rev B does instead:

- **Port pin 2 (Vcc).** On the two hat ports, pin 2 of port 1 and pin 2 of port 2 are joined to each other
  and to nothing else. A bench servo on port 2 then gets chain power. Size that link for 2 A stall: 0.51 mm at
  1 oz, 20 degC. Rev B draws 1.0 mm. There is no path from VBAT to pin 2.
- **Hat feed.** A 2-pin input for the hat's own supply only: the D30V30F5 buck, 4 A max out (Pololu product
  4892 page). At 80 % efficiency and a 6.6 V empty pack, that is 3.79 A in. Draw it at 1.3 mm, 1 oz
  (3.79 A needs 1.24 mm at 20 degC).
- **Fuse on the hat feed.** Littelfuse 1812L260/16 PPTC: hold 2.60 A, trip 5.00 A, 16 V max, 100 A max fault
  current (Littelfuse 1812L datasheet, revised 01/10/23, electrical characteristics). Hold drops to 2.30 A at
  40 degC and 2.15 A at 50 degC. At 40 degC that leaves 2.43 A at 5 V for the Radxa and the hat. The
  1812L300 (hold 3.00 A) is rated 6 V max and fails against an 8.2 V pack. The Radxa's real draw is not
  measured. If a USB meter shows more than 2.4 A, change to a fast-blow fuse sized from that measurement.
- **Bulk capacitance at the hat feed.** 100 uF polymer or low-ESR electrolytic plus 10 uF X7R across the
  buck input, rated 25 V. This value is our practice with no vendor source. The 25 V rating comes from
  arithmetic: an undamped LC step at plug-in rings to 2 x 8.2 V = 16.4 V. Scope VBAT at plug-in to confirm.

### Requirements handed to the wiring lane (outside this board)

- A trunk star point: pack, one fuse, then separate feeds to the left leg, the right leg and the head string.
  The fuse value is CANNOT DETERMINE. It must sit above 13.5 A design continuous and below the ampacity of
  the feed wire, and that wire is not chosen yet.
- No AMP 2.0 contact carries more than its rating at rated load. With 5 servos per branch and 3 to 4 A per
  contact, each branch needs power injected at its middle servo by a soldered splice on the lead wires, never
  through an extra AMP contact. Then each contact carries at most 2 servos: 1.8 A rated, 4 A stalled.
- Bulk capacitance at the star point: 470 to 1000 uF low-ESR, rated 25 V. Our practice, unsourced. Confirm
  it by logging servo-reported voltage during a 3-servo stall test.
- One ground star. The hat's GND reaches the pack through its feed wire and also through the bus cable's pin 3.
  Measure the current in the hat's feed GND wire during a head-string stall. It must stay under the PTC hold
  current.
- Turn on the servos' over-current protection once the memory table is known.

---

## 3. Half-duplex bus

### Rev A's scheme and why it depends on something unmeasured

Rev A (D3): one 74LVC1G125 with A = GND, OE = UART TX, Y = DATA, RX taken from DATA through 0 ohm. A low bit
enables the gate and pulls DATA to 0 V. A high bit disables it, and the 10 k pull-up alone raises the line.

Arithmetic (Appendix B): the edge must reach 2.0 V. That is VIH at 3.3 V for the LVC family (SN74LVC1G126,
SCES224S section 5.3) and the servo's "Signal high 2V-5V" (spec p.7/7). The time from 0 to 2.0 V is
R x C x 0.9316. A bit at 1 Mbps (item 7-4) is 1 us.

| pull-up | bus C allowed, edge within 1/4 bit | edge within 1/2 bit |
|---|---|---|
| 10 k (rev A) | 26.8 pF | 53.7 pF |
| 4.7 k | 57.1 pF | 114.2 pF |
| 1 k | 268.4 pF | 536.7 pF |
| push-pull, 24 mA source | 1000 pF gives 83 ns, 8.3 % of a bit | |

The bus is 15 servo inputs plus the cable: 1155 mm of chain in `wiring/README.md` section 1. Neither the
servo pin capacitance nor the cable capacitance is in a fetched document. Verdict on rev A at 1 Mbps:
**CANNOT DETERMINE**. It works only if the whole bus is under 54 pF, which leaves 3.4 pF per device with
zero cable. A push-pull driver works up to 1000 pF.

Rev A's RX path also puts the servo's output level straight onto an RK3566 pin. The Radxa's GPIO maximum is
3.63 V (`ce-parts/radxa-zero-3w` electrical.host.json, `[wiki]` GPIO voltage table). The servo's output-high
level is not in the Feetech PDF. The LVC buffer input takes up to 5.5 V ("Inputs accept voltages to 5.5V",
SCES224S features).

### Three reference designs agree

1. Feetech, spec p.7/7. U1 SN74LVC1G126: OE = TXEN, A = TXD, Y = DATA. U2 SN74LVC1G125: /OE = TXEN,
   A = DATA, Y = RXD. R3 10 k DATA pull-up to VCC. C1 and C2 100 nF. VCC = the MCU's UART level. An
   optional auto-TXEN: TXD through R1 10 k to the base of Q1 (PNP, emitter at VCC), collector = TXEN,
   R2 20 k to GND.
2. Pollen's public HAT, commit 23eab119. BOM U5 74LVC1G08, U6 SN74LVC1G125DBV, U7 SN74LVC1G126DBVR
   (`netlist.py` segment `dxl` note).
3. ROBOTIS: 74LVC2G241 with a TX-enable (rev A README, CANNOT DETERMINE list).

Feetech's auto-TXEN turns the driver on only while TXD is low. So it has rev A's passive rising edge. Only a
TXEN held high for the whole outgoing packet gives push-pull edges.

### Decision

- **U-TX** SN74LVC1G126DBV and **U-RX** SN74LVC1G125DBV, both at 3.3 V from header pins 1/17, 100 nF each.
  Wired exactly as Feetech's U1 and U2.
- **DATA pull-up** 10 k to 3.3 V. It only holds the idle level during turnaround.
- **TXEN** from header **pin 7, GPIO3_C4 / PWM14_M0** (`radxa-zero-3w` electrical.host.json
  `header_40pin.7`). It is used by nothing in `netlist.py` or rev A, and it is not one of the pins with
  on-board I2C pull-ups (3, 5, 27, 28, per the `[wiki]` tip in the same record).
- **10 k pull-down on TXEN.** UART2_M0 is the U-Boot console at 1500000n8 (same record,
  `servo_bus_uart2_m0`). With TXEN held low at boot, console bytes never reach the servos. The RK3566's own
  default pull on GPIO3_C4 is not in the record: CANNOT DETERMINE.
- **Solder jumper, 3 pads**: TXEN from pin 7 (default), or from Feetech's R1/Q1/R2 auto circuit (populated).
  If auto is used, fit 1 k in place of the 10 k pull-up. That holds to 268 pF at a quarter bit, with
  3.3 mA pull-up current against the gate's 24 mA sink.
- **UART** stays UART2_M0, pins 8 (TX) and 10 (RX). The only other UART on the listed pins, UART3_M0 on
  pins 3/5, is I2C3.

### Software requirement and the open timing number

The driver must assert TXEN before the first byte and release it before the servo answers. Enable and disable
times of the gates are 5.3 ns and 5.5 ns max at 3.3 V (SCES224S switching table). The servo's reply delay
comes from a register in a memory table Feetech has not sent yet (research README section 4). The Linux
latency of dropping a GPIO after the last stop bit is not measured. Both are CANNOT DETERMINE. **Scope TXEN
and DATA together on one servo.** If TXEN overlaps the reply, move the jumper to auto and fit 1 k.

---

## 4. IMU

### Facts

- The control IMU is `imu_to_dxl` v2, LSM6DSV16X, **in the trunk** at world (-21, 0, 105.3). The runtime reads
  it first in every sync_read and uses it for fall detection (`docs/ELECTRONICS-AND-SOFTWARE.md` 4.1).
- A Feetech bus cannot carry that Dynamixel Protocol 2.0 read (research README section 3, item 2).
- The hat's BMI088 at 0x19/0x68 is a **second, head** IMU, "dormant", "unused but still connected"
  (same doc 4.2, `i2c3-pihat.dts:11,31`).
- I2C3 addresses in rev A: codec 0x18, BMI088 0x19 and 0x68, ToF 0x29. No collision.

### Decision

1. **BMI088 stays on I2C3 as the head IMU.** It needs no extra pins and has no address clash.
2. **It does not become the control IMU.** It sits behind neck_pitch, head_pitch, head_yaw and head_roll. The
   trunk frame would have to be rebuilt from 4 encoder angles every tick, carrying up to 4 x 0.5 degrees of
   backlash (item 6-11), and the walking policy was trained on a trunk IMU. That is a policy change, and a
   board revision should not make it.
3. **The trunk IMU stays in the trunk and speaks Feetech packets** on the same bus, as one more device on the
   trunk hub. Its board is ours (`electronics/imu-to-dxl/`), so the firmware is ours to change. This costs no
   hat port and no extra wire through the neck. Open: whether the HD-1910 supports Feetech SYNC READ, so the
   IMU can sit in the servos' read. That is in the memory table: CANNOT DETERMINE.
4. **Rejected.** A spare UART on pins 3/5 would give up I2C3 (codec, BMI088, ToF). I2C over a 340 mm cable
   through the neck exceeds what I2C is specified for. The full 40-pin table was not read for another UART.

---

## 5. Codec 1.8 V DVDD

### Load

`ce-parts/tlv320aic3104/electrical.chip.json`: DVDD 1.525 to 1.95 V (SLAS510 section 8.3). Absolute maximum
DVDD to DVSS 2.5 V. IDVDD 2.3 mA playback, 2.45 mA record (p.12). Pollen's public HAT uses an XC6206P182MR
(`wiring/README.md`, rail reconciliation 2026-09-08). That is a 3-pin part, not SOT-23-5.

### Decision: TI TLV70018DDC

Source: TI SLVSA00E, revised April 2015, sha256 `89ae8164...0099b8`, fetched 2026-09-17.

| item | value | datasheet place |
|---|---|---|
| orderable | TLV70018DDCR (3000/reel), TLV70018DDCT (250) | orderable addendum, "SOT-23-THIN (DDC) 5", marking ODK |
| package | SOT-23-THIN 5, body 2.90 x 1.60 mm | Device Information |
| pins | 1 IN, 2 GND, 3 EN, 4 NC, 5 OUT | section 5, DDC package |
| input range | 2 to 5.5 V | 6.5 |
| output accuracy | +/-2 %, TJ -40 to 125 degC, so 1.764 to 1.836 V, inside 1.525 to 1.95 | 6.5 |
| max output | 200 mA; current limit 220 to 860 mA | 6.5 |
| dropout | 175 mV typ, 250 mV max at 200 mA | 6.5 |
| ground current | 31 uA typ, 55 uA max at no load | 6.5 |
| EN | high above 0.9 V; tie to IN | 6.5 |
| capacitors | 1 uF X5R/X7R on OUT (stable to 0.1 uF effective), 1 uF on IN recommended | 8.2.2.1, pin table |
| start-up | 100 us with 1 uF, 200 mA | 6.5 |

At 2.45 mA the part dissipates 3.67 mW. Headroom is 1.5 V against a 250 mV dropout. Use a 1 uF 0402 X7R
rated 10 V on each side, both within 1 mm of the pins, with OUT's ground going straight to the GND pin
(8.2 layout text). Delete TP1. The 12 MHz Y1 and IOVDD stay on 3.3 V.

Overshoot: the datasheet shows a VIN ramp response (Figure 20) and gives no overshoot figure. The 2.5 V
absolute maximum is 0.66 V above the LDO's highest output. Scope DVDD at power-on once: PASS if it stays
under 1.95 V.

---

## 6. J5, JST SH 4-pin side entry (SM04B-SRSS-TB)

Source: JST eSH.pdf (jst-mfg.com, InDesign 2024-10-04), sha256 `ea3071ca...a0f5de`, fetched 2026-09-17.
p.1 "PC board layout and Assembly layout", side entry type; p.3 header table
"4 | BM04B-SRSS-TB | SM04B-SRSS-TB | 3.0 | 6.0".

### The drawing, resolved (all +/-0.1 unless noted)

| feature | drawing | resolved for 4 circuits |
|---|---|---|
| signal land width | 0.6 +/-0.05 | 0.6 |
| pitch | 1.0 +/-0.05, not accumulated past +/-0.1 | 1.0 |
| signal span A | 3.0 | centres at x = -1.5, -0.5, 0.5, 1.5 |
| anchor land | 1.2 wide, 1.8 tall | 1.2 x 1.8 |
| anchor inner edge | 0.7 from the outermost signal centre | anchor centre x = +/-2.80 |
| anchor bottom to signal land bottom | 4.0 | |
| anchor bottom to signal land top | 5.55 | signal land length = 1.55 |
| signal row centre to anchor centre | | 3.875 in y |
| land extent | | 6.80 x 5.55 |
| body outline | 0.4 inside the anchor outer edge, 0.2 above its bottom | 6.80 - 0.8 = 6.00, matches B = 6.0 |
| height | (2.95) | |

The B = 6.0 match is an independent check that the anchor x position is read right.

### Rev A against it (`robot-hat/board.py` `fp_jst_sh4`)

| item | rev A | JST | verdict |
|---|---|---|---|
| signal width, pitch | 0.6, 1.0 | 0.6, 1.0 | PASS |
| signal land length | 1.2 | 1.55 | FAIL. Rev A read the anchor's 1.2 width as the land length. |
| anchor size | 1.2 x 1.8 | 1.2 x 1.8 | PASS |
| anchor x | +/-2.8 | +/-2.80 | PASS |
| anchor y | 0.0, on the signal row | 3.875 from the signal row | FAIL |
| courtyard | 7.4 x 4.7 | must enclose 6.80 x 5.55 of copper | FAIL |

Rev B: signal lands at y = +1.9375, anchors at y = -1.9375 (origin at the land-pattern centre). Courtyard
7.3 x 6.05 (0.25 margin, our choice). Pin order stays Qwiic (rev A D7: GND, 3V3, SDA, SCL).
Mating direction: the side view shows the wire entering on the anchor side, so the anchor edge faces the board
edge. Confirm with one part in hand before placement.

---

## What to measure before rev B layout (4 checks, about 40 minutes)

1. Calipers on a servo lead: 4.0 mm across three contacts (2.0 pitch) or 5.0 mm (2.5 pitch). 2 minutes.
2. Plug a servo lead into a TE 292133-3 or any "AMP2.0" 3-pin header. Snug and keyed: PASS. 5 minutes.
3. USB meter on the Radxa running the walk stack: peak 5 V current. It decides between the PTC and a fuse.
   15 minutes.
4. Wire gauge of the servo lead, read off the jacket or stripped and measured. It fixes the contact rating.
   5 minutes.

Also found, outside the six: rev A `board.py` line 498 still routes MCLK on header pin 13. The 2026-09-08
correction in `wiring/README.md` says J4.13 is NC and MCLK comes from Y1. Rev B should not copy that net.

---

## Appendix A. Sources

| file or URL | what | sha256 (first 8...last 6) |
|---|---|---|
| `research/hd1910-servo-2026-09-17/HD-1910-C001-spec-A0-20260907.pdf` | servo spec, pages 3/7 and 7/7 read as text and as renders | c2b622f3...87cd8a (research README) |
| te.com DocumentDelivery, customer drawing 292133 rev P | AMP CT 2 mm vertical header, PCB layout | da351fc1...79672a |
| my.avnet.com TE AMP CT Connector Series datasheet | ratings table p.7, part families p.5 | 8366672b...73a1e1 |
| https://www.ti.com/lit/ds/symlink/sn74lvc1g126.pdf SCES224S, rev August 2026 | VIH, IOH, 5.5 V inputs, ten/tdis | c73611ec...89cadf |
| https://www.ti.com/lit/ds/symlink/tlv700.pdf SLVSA00E | TLV70018 | 89ae8164...0099b8 |
| https://www.jst-mfg.com/product/pdf/eng/eSH.pdf | SH land pattern and table | ea3071ca...a0f5de |
| CERN mirror of Littelfuse 1812L PolySwitch datasheet, revised 01/10/23 | PPTC ratings and temperature derating | 8d2f7805...91a1bd |
| https://www.pololu.com/product/4892 | D30V30F5 current and input range; read through a page summariser, so re-read before ordering | none |
| https://www.waveshare.com/wiki/ST3215_Servo | "5264" naming for Feetech's plug; search-result text only | none |
| `electronics/netlist.py`, `electronics/robot-hat/board.py`, `wiring/README.md`, `docs/ELECTRONICS-AND-SOFTWARE.md`, `ce-parts/radxa-zero-3w/iterations/v0.0.1/electrical.host.json`, `ce-parts/tlv320aic3104/electrical.chip.json` | repo facts, cited in place | in git |

The downloaded PDFs sit in the session scratchpad only. If rev B cites them in `board.py`, copy them into
`research/` first.

## Appendix B. The arithmetic

Run with `python3`. Output reproduced in the tables above.

```python
import math

def ipc_width_mm(I, oz, dT, external=True):          # IPC-2221 6.2, board.py constants
    k = 0.048 if external else 0.024
    area_mil2 = (I / (k * dT ** 0.44)) ** (1 / 0.725)
    return area_mil2 / (1.378 * oz) * 0.0254

IDLE, NOLOAD, RATED, STALL = 0.020, 0.210, 0.900, 2.0   # HD-1910 p.3/7, 7.4 V column
cases = {"typical": 5*RATED + 10*NOLOAD, "design": 15*RATED, "worst": 15*STALL,
         "worst+10%": 15*STALL*1.1, "branch rated": 5*RATED, "branch stall": 5*STALL,
         "bench stall": STALL, "hat VBAT 4A/80%/6.6V": 5.0*4.0/0.80/6.6}
for name, I in cases.items():
    print(name, round(I, 3), [round(ipc_width_mm(I, oz, dT), 2) for oz in (1, 2) for dT in (10, 20)])

ln = math.log(3.3 / (3.3 - 2.0))                        # 0 -> VIH 2.0 V on a 3.3 V pull-up
for R in (10e3, 4.7e3, 1e3):
    print(R, [round(f * 1e-6 / (R * ln) * 1e12, 1) for f in (0.25, 0.5)], "pF")
for C in (100e-12, 300e-12, 1e-9):
    print("push-pull", C, C * 2.0 / 0.024 * 1e9, "ns")   # SN74LVC1G126 IOH 24 mA

for T, hold in ((20, 2.60), (40, 2.30), (50, 2.15)):     # 1812L260/16 derating
    print(T, "degC ->", round(hold * 6.6 * 0.80 / 5.0, 2), "A at 5 V")

print(1.8 * 0.98, 1.8 * 1.02, (3.3 - 1.8) * 2.45e-3)      # TLV70018 window, dissipation

A = 3.0; L = 5.55 - 4.0                                 # SM04B-SRSS-TB
print("land", L, "anchor x", A/2 + 0.7 + 0.6, "dy", 4.0 + L/2 - 0.9, "B", A + 2*1.9 - 0.8)
```
