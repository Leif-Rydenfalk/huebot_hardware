# Robot hat rev B: design

2026-09-17. Status: design only. No board file, no Gerbers, no DRC. Rev A in
`electronics/robot-hat/` is unchanged and stays as the superseded version (`AGENTS.md`).

Rev B is our own 65 x 30 mm 2-layer hat for the Radxa Zero 3W, redrawn for 15 Feetech
HD-1910-C001 bus servos. It carries the 5 V supply for the Radxa, the half-duplex servo bus,
the TLV320AIC3104 codec with its own 1.8 V and 12 MHz clock, the BMI088 head IMU, the ToF
connector and one audio connector. Servo current does not cross it.

Frame for every coordinate: board mm, origin at the lower-left corner, y up, seen from the
top (F.Cu) face. KiCad uses y down, so y_kicad = 30 - y.

Sources, cited by tag:

| tag | file |
|---|---|
| N01 | `notes/01-reva-critique.md` (rev A measured) |
| N02 | `notes/02-revb-requirements.md` (datasheet numbers and Appendix B arithmetic) |
| N03 | `notes/03-tooling-survey.md` |
| SEED | `notes/seed_placement_check.py` (the placement table below, checked) |
| HD | `research/hd1910-servo-2026-09-17/README.md` and the vendor PDF beside it |
| NET | `electronics/netlist.py` |
| PUB | `reference/pollen-elec-rpi-robot-hat/production/ASE01187-C1_elec_RPI_Robot_HAT_BOM.csv` and `_POS.csv` (Pollen's public HAT, commit 23eab119) |
| KC | KiCad footprint library `/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints`, pads and F.CrtYd read 2026-09-17 |
| JLC | `ce-cad/cecad/data/fab_rules.json` profile `jlcpcb_2l_standard`, confirmed against JLCPCB's page 2026-08-20 |
| BUCK | `ce-parts/buck-module-d30v30f5/` (shelf record) |
| RA | `electronics/robot-hat/board.py` (rev A) |

---

## 1. Decisions

### R1. Toolchain: ce-pcb on KiCad's kernel, judged by KiCad DRC

- **Choice.** Build rev B with `ce-pcb` (`cepcb.Board`, `bin/pcb --cli pcb drc`). The layout
  verdict is KiCad's DRC plus the meter rows in N03 section 4 (unrouted, DRC by class,
  decoupling, power width, pour islands, courtyards). Do not route with `cecad.pcbroute`.
- **Number.** Rev A's router wrote 1759 segments of which 180 are unique; KiCad 10.0.6 refuses
  rev A's file with exit 3 (`B.Silk` not in fixed layer hash). N01 D1, I1; N03 section 1.
- **Rev A.** `cecad.pcb` + `cecad.pcbcheck`; no KiCad DRC ever ran.
- **Order of work.** The meter, route plan and placer in N03 sections 4 to 6 come before this
  board. Until they exist every layout row below is CANNOT DETERMINE.

### R2. Binding: one netlist, updated first

- **Choice.** `board.py` binds to `electronics/netlist.py` with `bind()`, as rev A did. Before
  binding, the netlist changes in four places: the 15 servo views become the HD-1910-C001
  (Feetech packet bus, pin 1 DATA, 2 Vcc, 3 GND); `SERVO_V` leaves the hat record; a `TXEN`
  signal joins the servo segment; `imu200` becomes a Feetech-framed device off the hat.
- **Number.** The netlist already carries `hat_y1` (12 MHz) on `HAT:Y1_OUT` and J4.13 NC
  (NET lines 379-387, commit 47448ff). Rev A's `board.py` never followed it: 4 binding rows
  CANNOT DETERMINE and J1.13 on no net (N01 I5).
- **Gap.** `ce-parts/feetech-hd-1910-c001/` has `component.json` and no electrical record, so
  the servo view cannot be bound yet.

### R3. Mechanics kept from rev A

- **Choice.** 65.0 x 30.0 mm, corner radius 3.5 mm, 4 x M2.5 NPTH (KC
  `MountingHole_2.7mm_M2.5`) at (3.5, 3.5), (61.5, 3.5), (3.5, 26.5), (61.5, 26.5). 40-pin
  field: pin 1 at (8.37, 25.23), pin 2 at (8.37, 27.77), pin 40 at (56.63, 27.77), 2.54 mm
  pitch, odd row inboard. 1.6 mm FR-4, 1 oz, JLCPCB 2-layer standard.
- **Number.** Outline, corner and holes measured off Pollen's HAT mesh (RA lines 115-205).
  Pin positions checked against rev A's B.Cu Gerber (N01 "How this was measured"). The
  printed head parts are cut to this pattern.
- **Change.** J1 moves to the **bottom** face (the Radxa face). KC `PinSocket_2x20_P2.54mm_Vertical`
  has the even row at -2.54 mm from the odd row seen from its own top; mounted on the bottom
  and rotated, it puts pin 2 at +y and pin 3 at +x of pin 1, which is the map above. The build
  must read pads 1, 2 and 40 back and refuse any other position. PUB puts its J4 socket on the
  bottom too.
- **Rev A.** J1 on the top face, all 28 parts on F.Cu (N01 C9).

### R4. Servo power: no servo current on the hat

- **Choice.** No path from the pack to any servo Vcc pin on this board. Servo power goes pack,
  one fuse, a trunk star point, then separate feeds to left leg, right leg and head string
  (wiring lane).
- **Number.** 15 x 0.9 A rated = 13.5 A; 15 x 2.0 A stall = 30 A, 33 A at +10 % (HD p.3/7).
  30 A needs 10.75 mm of 2 oz or 21.50 mm of 1 oz copper at 20 degC rise (N02 section 2). The
  best AMP CT contact rating is 4 A and one 5-servo branch draws 4.5 A at rated torque
  (N02 section 2).
- **Rev A.** VBAT to SERVO_V through R1 0 ohm on 0.8 mm (2.76 A at 20 degC), not even
  connected to J3 (N01 D3, E).
- **What stays on the hat.** J3.2 and J4.2 (servo Vcc) join each other and nothing else, on
  1.0 mm copper, so a bench servo on J4 takes chain power through J3. 1.0 mm carries 2.39 A at
  10 degC rise against one servo's 2.0 A stall.

### R5. Hat feed: fuse, bulk capacitance, the 5 V module

- **Choice.**
  - J2: two solder-wire pads, KC `SolderWire-0.75sqmm_1x02_P4.8mm_D1.25mm_OD2.3mm`
    (2.6 mm pad, 1.6 mm drill). Pad 1 VBAT_IN, pad 2 GND. "+" on silk.
  - F1: Littelfuse 1812L260/16 PPTC, KC `Fuse_1812_4532Metric`. VBAT_IN to VBAT_F.
  - C1: 100 uF 25 V polymer, KC `CP_EIA-7343-31_Kemet-D`, VBAT_F to GND.
  - C2: 10 uF 25 V X7R, KC `C_1206_3216Metric`, 3.1 mm from the module VIN pin.
  - U1: Pololu D30V30F5 module, rev A's `fp_buck` land (confirmed against the Pololu drawing,
    RA line 654), VIN = VBAT_F, VOUT = V5_HAT, EN and PG not connected.
  - VBAT_IN and VBAT_F copper 2.0 mm on F.Cu, no vias.
- **Numbers.**
  - F1 holds 2.60 A, trips 5.00 A, rated 16 V (Littelfuse 1812L sheet, N02 section 2).
  - 1812L300 is rated 6 V and fails against the 8.2 V pack.
  - Hold at 40 degC is 2.30 A, which is 2.43 A at 5 V with the 80 % efficiency N02 assumes.
  - The module gives 3.4 A continuous (BUCK) and the vendor states reverse-voltage protection
    to -40 V (BUCK), so a reversed feed wire does not reach the Radxa.
  - Worst module input from N02: 3.79 A (4 A out, 80 %, 6.6 V). 2.0 mm carries 3.95 A at
    10 degC rise; 3.79 A needs 1.89 mm.
- **Bulk value.** 100 uF + 10 uF is our practice, unsourced (N02). The 25 V rating follows
  N02's arithmetic: an undamped plug-in ring reaches 2 x 8.2 = 16.4 V. **That is above F1's
  16 V rating**, so C1 must damp it; section 6.1 has the limit.
- **Rev A.** JST XH, no fuse, no bulk capacitor on the feed.

### R6. 5 V to the Radxa: short, on the J1.2/J1.4 end

> **REWRITTEN 2026-09-18, round 5, from the built board.** This section was
> written for U1 at the left end of the board, and skeptic S2 moved it to the
> middle because the head's shelf is 6.86 mm above the top face over x 0-22
> and the module is 9 mm tall. The paragraphs below describe the intent; the
> numbers that follow them are the path as built, measured on
> `out/microduck_head_board_revb.kicad_pcb`.
>
> **As built:** U1's VOUT pad is at (39.130, 19.780) and J1 pin 2 at
> (8.370, 27.770). V5_HAT is **51.1 mm of copper in all** (`out/meter.md`
> `longest_nets`), of which one 1.5 mm segment runs 32.145 mm from
> (6.985, 19.780) to (39.130, 19.780). At the standard 0.5 milliohm per
> square for 1 oz copper that trunk is **10.7 milliohm** (32.145 / 1.5 x
> 0.0005) and it drops **29 mV at 2.75 A**; with the 0.6 mm two-layer lane
> beside H3 in series (3.57 mm of 0.6 mm on two layers, 1.5 milliohm) the
> whole path is about **12.2 milliohm and 34 mV**. Computed here from the
> measured geometry, not read from a datasheet. Rev A's rejected path was
> 53.6 mm. The 27 mm and 8.3 milliohm this section used to claim were for
> U1 at x < 25, which is a position the head does not have room for.

- **Choice.** U1 sits at the left end, rotated 180 degrees, pins on its right edge, VOUT at the
  top: VOUT (23.43, 19.88), GND2 (23.43, 17.34), GND1 (23.43, 14.80), VIN (23.43, 12.26),
  EN (23.43, 9.72), PG (22.16, 7.18). V5_HAT path, laid by hand before routing:
  1. VOUT up to y 20.5, then west on F.Cu at 1.5 mm to x 7.2.
  2. Via array to B.Cu, B.Cu riser 1.5 mm up to y 23.5, then 0.9 mm along x 6.84 to J1.2.
  3. F.Cu riser 0.9 mm along x 6.84 from y 23.8 to J1.2, stitched to B.Cu by 3 vias at
     y 23.8, 24.9 and 26.0.
  4. J1.2 to J1.4 on F.Cu at 1.5 mm along y 27.77.
- **Numbers.**
  - The lane at the header's left end is x 6.36 to 7.32 (0.96 mm). Its left side is the hole
    courtyard (r 2.95 mm, KC) plus 0.2 mm; its right side is J1.1's 1.7 mm pad (KC) minus
    0.2 mm.
  - **CORRECTED 2026-09-18, round 4, from the board and not from this page.** The riser as
    built is **0.6 mm per layer**, two layers in parallel, not 0.9 mm. The 0.9 mm above is the
    arithmetic width of the gap; the V5 netclass clearance is 0.20 mm and the lane passes
    J1.1's pad 0.235 mm away, so 0.9 mm of copper does not fit in it. Measured on
    `out/microduck_head_board_revb.kicad_pcb`: 5 V5_HAT segments at 0.600 mm, 12.81 mm of
    copper, at x 6.985 on both layers. `board.py` CLASSES declares the V5 class at 0.60 mm
    for that reason and the meter grades it against the number in the .kicad_pro.
  - 1.5 mm carries 3.21 A at 10 degC rise; **2 x 0.6 mm carries 3.30 A** (IPC-2221, 1 oz
    external, dT 10), against the 2.75 A the module's output sees. Thermally adequate with
    0.55 A to spare, and less margin than this page claimed for three revisions.
  - Path resistance on 1 oz: 8.3 milliohm, so 23 mV at 2.75 A (F1 hold at 20 degC, at 5 V).
- **Rev A.** U2 at the far end: V5_HAT 53.6 mm on B.Cu including a 23.4 mm diagonal (N01 C1, D5).
  Rev A's path at 0.8 mm is 32.9 milliohm.
- **Test access.** The J1.2 solder joint on the top face.

### R7. 3.3 V from header pin 1 only

- **Choice.** HAT_3V3 comes from J1.1. J1.17 is not connected. The 3.3 V trunk is 0.4 mm,
  branches 0.3 mm.
- **Why pin 17 is dropped.** J1.17 at (28.69, 25.23) sits above the signal corridor
  (section 3). Its drop would cross SDA, SCL and BCLK. Pin 1 enters the corridor as its
  lowest track and crosses nothing.
- **Number.** 0.4 mm carries 1.23 A at 10 degC rise. Known loads: codec 6.7 mA (DRVDD + AVDD,
  headphone playback, no signal) and 2.45 mA (DVDD), from `ce-parts/tlv320aic3104`. ToF,
  BMI088, Y1 and buffer currents are not tabled: the total is CANNOT DETERMINE. The per-pin
  current rating of the socket is CANNOT DETERMINE.
- **Rev A.** HAT_3V3 had 19 pads and 0 joins; J5_3V3 ran 49.7 mm from pin 17 (N01 D2, C7).

### R8. Servo bus: TX driver plus RX buffer

- **Choice.**
  - U2 SN74LVC1G126DBV: OE = TXEN, A = uart2/TX, Y = dxl/DATA.
  - U3 SN74LVC1G125DBV: /OE = TXEN, A = dxl/DATA, Y = uart2/RX.
  - Both at 3.3 V, 100 nF each (C4, C5).
  - R1 10 k pull-up on dxl/DATA.
  - R3 10 k pull-up on uart2/RX.
  - UART2_M0 on J1.8 and J1.10.
- **Numbers.**
  - A push-pull 24 mA driver reaches 2.0 V in 83 ns into 1 nF (N02 Appendix B).
  - Rev A's 10 k passive rising edge meets a quarter bit at 1 Mbps only below 26.8 pF of total
    bus capacitance (N02 section 3).
  - Feetech's reference (HD p.7/7) and PUB (U6 1G125, U7 1G126) use this pair.
- **R3 is new.** While TXEN is high U3's output is off, so uart2/RX would float. 10 k holds it
  high. This is our choice; the RK3566's own pull on that pin is not in any record read.
- **Rev A.** One 74LVC1G125 with A tied low and a 10 k pull-up for every rising edge. Its RX
  path put the servo's level straight on an RK3566 pin rated 3.63 V max (N02 section 3).

### R9. TX-enable on header pin 7

- **Choice.**
  - J1.7 (GPIO3_C4 / PWM14_M0, `ce-parts/radxa-zero-3w` `header_40pin.7`) drives TXEN_GPIO.
  - JP1 3-pad solder jumper, KC `SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm`: pad 1
    TXEN_GPIO, pad 2 TXEN, pad 3 TXEN_AUTO. Bridged 1-2 as shipped.
  - R2 10 k pulls TXEN low.
  - Auto-TXEN fallback, not fitted as shipped: Q1 MMBT3906 (the part PUB uses as its Q1),
    R4 10 k from uart2/TX to Q1 base, R5 20 k from TXEN_AUTO to GND, emitter on HAT_3V3,
    collector on TXEN_AUTO. That is Feetech's R1/Q1/R2 (HD p.7/7).
  - In auto mode R1 changes from 10 k to 1 k.
- **Numbers.**
  - UART2_M0 is also the U-Boot console at 1 500 000 baud (N02 section 3). R2 keeps TXEN low at
    boot, so console bytes never reach the servos.
  - The gates enable in 5.3 ns and disable in 5.5 ns max at 3.3 V (SCES224S, N02).
  - With 1 k the passive edge holds a quarter bit up to 268 pF.
- **Rev A.** No TX-enable.

### R10. Servo connectors: two AMP CT 3-pin headers

- **Choice.** J3 (head string) and J4 (bench and spare, same bus). TE 292133-3 pattern: 2.0 mm
  pitch, 0.85 mm drill, 1.5 mm pads, square pad 1. Pin 1 dxl/DATA, pin 2 SERVO_V, pin 3 GND.
  Custom footprint from TE drawing 292133 rev P (N02 section 1); KC has no AMP CT footprint
  (library searched 2026-09-17). Courtyard -3.85 to +4.45 mm along the pins from pin 2, and
  +/-3.15 mm across.
- **Numbers.** HD p.3/7: "AMP2.0-3P", pin 1 Signal, 2 Vcc, 3 GND. Body 7.8 x 5.8 mm, 6.8 mm tall
  (TE drawing, N02). Two ports match Feetech's reference (P2, P5) and PUB (J13, J14). The leg
  branch lives in a passive trunk hub, so one bus cable crosses the 340 degree neck yaw.
- **Rev A.** One JST B3B-EH-A with 1 GND, 2 VDD, 3 DATA: different family, reversed order.
- **Before layout.** Calipers across one servo lead (4.0 mm over 3 contacts = 2.0 mm pitch) and
  one test mate. HD's own reference schematic says "5264", which is 2.5 mm (N02 section 1).

### R11. IMU: BMI088 stays as the head IMU on I2C3

- **Choice.** U4 BMI088 on i2c3 at 0x19 and 0x68, KC
  `Bosch_LGA-16_4.5x3mm_P0.5mm_LayoutBorder7x1y_ClockwisePinNumbering` (the footprint PUB uses).
  Straps: PS to 3.3 V for I2C, **SDO1 to 3.3 V through R15 (0 ohm) and SDO2 to GND through
  R16 (0 ohm)**, CSB1 to 3.3 V, INT pins open (Bosch Table 14 via RA lines 245-251).
  **CORRECTED 2026-09-18: this line said "SDO1 and SDO2 to GND" and rev A built it that way.**
  BST-BMI088-DS000-19 p.48: SDO1 pulled to GND is address **0x18**, which is the
  TLV320AIC3104's own fixed address, and SDO1 pulled to VDDIO is 0x19. Two devices at 0x18 on
  i2c3 is a bus clash, not a layout detail. Pollen's own board ties SDO1 to +3V3. The board
  straps SDO1 to HAT_3V3 and `board.py`'s `check_addresses()` works the address out from the
  strap nets and compares it with netlist.py's 0x19/0x68; `--self-test` break 1 straps SDO1 to
  GND on purpose and requires that check to fail. The hat has no IMU port. The trunk IMU stays in the
  trunk and is re-flashed to Feetech framing as one more device on the trunk hub (N02 section 4).
- **Numbers.** I2C3 addresses 0x18 codec, 0x19 and 0x68 BMI088, 0x29 ToF: no collision. The
  BMI088 sits behind 4 head joints with up to 0.5 degrees of backlash each (HD).
- **Rev A.** Same chip; the trunk IMU as Dynamixel ID 200 on the servo bus, which a Feetech
  bus cannot carry (HD section 3).

### R12. Codec 1.8 V: TI TLV70018DDC

- **Choice.** U6 TLV70018DDC, KC `TSOT-23-5`. Pin 1 IN = HAT_3V3, 2 GND, 3 EN = HAT_3V3,
  4 NC, 5 OUT = HAT_1V8. C15 and C16 1 uF X7R 10 V 0402, 1.41 mm pad to pin (SEED). TP1 on
  HAT_1V8 for the power-on scope check.
- **Numbers.** Output 1.764 to 1.836 V over -40 to 125 degC, inside the codec's 1.525 to 1.95 V
  DVDD window. 200 mA max against 2.45 mA load. Dissipation 3.67 mW (N02 section 5).
- **Rev A.** HAT_1V8 ended on a test point with 0 mm of copper (N01 D8).

### R13. MCLK from an on-board 12 MHz oscillator

- **Choice.** Y1 YXC OT3EL89CJI-111YLC-12M, KC
  `Oscillator_SMD_Abracon_ASDMB-4Pin_2.5x2.0mm` (PUB Y1 uses this land). Pin 1 TRISTATE =
  HAT_3V3, 2 GND, 3 OUT = HAT:Y1_OUT, 4 VDD = HAT_3V3. C17 100 nF, 1.20 mm pad to pin. J1.13
  not connected.
- **Numbers.** Y1.3 to codec pin 1 is 2.84 mm (SEED pad positions). VDD 1.8 to 3.3 V
  (`ce-parts/microduck-public-hat-y1`). Pin 1 and 4 on 3.3 V and pin 3 to codec MCLK is NET's
  reading of PUB, lines 380-387.
- **Rev A.** MCLK taken from J1.13, which the Radxa side leaves unconnected (N01 I5).

### R14. Codec supplies, filter and reset

- **Choice.**
  - FB1, 600 ohm at 100 MHz, 1.3 A, 0402 (PUB FB1 row, LCSC C76884): HAT_3V3 to AVDD_3V3.
  - AVDD_3V3 feeds DRVDD pins 18 and 24 and AVDD pin 25.
  - IOVDD pin 7 stays on HAT_3V3.
  - C20 1 uF on AVDD_3V3.
  - One 100 nF per supply pin: C10 IOVDD, C11 pin 18, C12 pin 24, C8 AVDD, C13 DVDD.
  - C14 10 uF 1206 on HAT_3V3 in the codec zone.
  - RESET pin 31 through R14 10 k to HAT_3V3, C19 100 nF to GND.
  - Exposed pad to GND through the KC `_ThermalVias` land.
- **Numbers.** Every codec decoupling cap is 1.51 to 2.55 mm pad to pin (SEED), against 4.46 to
  8.72 mm on rev A (N01 C5).
- **Unsourced values.** The 1 uF, 10 uF and the reset RC are our practice. The codec's reset
  timing requirement has not been read out of SLAS510.
- **Rev A.** All supplies on raw HAT_3V3, one cap serving three pins, RESET tied high.

### R15. Audio: one 5-pin connector, series resistors, no amplifier

- **Choice.**
  - J6 JST PH, KC `JST_PH_B5B-PH-K_1x05_P2.00mm_Vertical`. Pin 1 MICBIAS, 2 MIC_RAW, 3 GND,
    4 SPK_P, 5 SPK_N.
  - R8 and R9, **0402** (see S6 and section 7), in series with HPLOUT (pin 19) and HPLCOM (pin 20).
  - R10 2.2 k from MICBIAS to MIC_RAW, for a bare electret; not fitted for a mic module that
    takes pin 1.
  - C18 1 uF from MIC_RAW to MIC_IN (pin 16).
- **Numbers.**
  - The codec's headphone drivers are specified into 16 ohm (`ce-parts/tlv320aic3104`).
  - The speaker record is a representative 8 ohm 2 W (NET line 470). With 4.7 ohm each side the
    codec sees 17.4 ohm and the speaker gets 46 % of the power. Fit 0 ohm for a speaker of
    16 ohm or more.
  - Pin order: MICBIAS and MIC leave the codec's west side, the speaker pair leaves its south
    side. With this order the four tracks reach J6 without crossing.
- **Unsourced values.** 2.2 k and 1 uF are our practice.
- **Open.** PUB drives its speaker from a PAM8406D amplifier. Whether the codec alone is loud
  enough is CANNOT DETERMINE.
- **Rev A.** J6 PH-2 28.4 mm from the codec with SPK_N open, plus a separate J7 PH-3
  (N01 C3).

### R16. ToF connector: JST SH vertical, at the left edge

- **Choice.** J5 JST BM04B-SRSS-TB top entry, KC `JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical`
  (PUB uses BM04B-SRSS-TB for J5 to J8). Pin 1 GND, 2 HAT_3V3, 3 i2c3/SDA, 4 i2c3/SCL (Qwiic
  order, rev A D7). Anchor pads to the GND pour.
- **Number.** Centre (3.3, 12.0) is 6.9 mm from where the ToF cable meets the board plane,
  (10.1, 13.1) (N01 G). The part fits the strip x 0.70 to 5.90 between the module and the edge.
- **Rev A.** Side entry SM04B with signal lands 0.35 mm short and anchors 3.875 mm out of place
  (N02 section 6).

### R17. Stackup and the ground plane

> **MEASURED AGAINST THIS RULE, 2026-09-18, round 5, and it FAILS.** The rule
> asks for at most 30 mm of non-GND copper on B.Cu outside the header's pin
> field. The board carries **104.57 mm**, longest single run 7.21 mm
> (`out/meter.md` `layer_budget/B.Cu`; the limit on a single run, 7.5 mm, is
> met). The ground plane is in **3 pieces**: 1447.24 mm2 plus two 5.97 mm2
> strips between the header's two pin rows, each holding a through-hole
> ground pad.
>
> **The rule is not being loosened.** What follows is where the copper goes,
> so the number can be argued with rather than guessed at:
>
> | what | mm of B.Cu | deliberate? |
> |---|---|---|
> | six hops over the 1.5 mm 5 V run at y 19.78 | 17.1 | yes, R6 and skeptic S2 put U1 in the middle |
> | i2s3/WCLK's crossing at y 19.60 | 2.8 | yes, named in board.py |
> | i2s3/BCLK's crossing at y 22.30 | 4.8 | yes |
> | i2s3/DIN's crossing at y 21.00 | 1.2 | yes |
> | AVDD_3V3 under the two speaker pins at y 9.65 | 3.1 | yes |
> | i2c3/SDA down to y 21.00, south of BCLK's lane | 2.6 | yes |
> | everything the router added | about 73 | no |
>
> So about 32 mm of it is drawn on purpose and named, and about 73 mm is the
> router preferring a hop to a longer path on a 65 x 30 mm two-layer board
> with a 40-pin socket across a third of it. Round 5 measured the obvious
> lever: raising the router's price for B.Cu and for a via from 40 to 110
> moved the total only to 103.75 mm, because most of those hops are the only
> way past the header, and it cost `uart2/RX` 84.9 mm of copper for an
> 18.9 mm need (a 4.5x detour) because the router would rather walk round the
> board than pay for a barrel. The price is back at 40.
>
> **The decision this forces is the operator's, and it is the same one skeptic S2
> named:** a 4-layer board turns this row and the `pour_islands` row green
> together, and nothing else on this floorplan will.

- **Choice.** 2 layers, 1 oz. B.Cu is one GND plane, poured last. Non-ground copper on B.Cu only
  where section 5 names it:
  - the V5 riser, 7.3 mm
  - 6 signal hops, about 18 mm in total
  - no single run longer than 7.5 mm, no more than 30 mm in total
  - every surface GND pad gets its own via within 1.0 mm
  - THT GND pads on thermal reliefs, 4 spokes of 0.5 mm
- **Number.** Rev A had 228.9 mm of non-ground copper on B.Cu and 18 pour islands (N01 D4, F).
  2 oz copper buys nothing once servo current is off the board (R4). 4 spokes of 0.5 mm give
  2.0 mm of copper, 3.95 A at 10 degC rise, for J2.2.
- **Pour keep-out.** West of the V5 riser (x < 6.2, y > 20) so the strip beside the hole cannot
  become an island.

### R18. Connector positions: the trade this layout makes

The 5 V entry (J1.2, J1.4) and three of the cable arrival points (N01 G) are all at the left
end. Rev B gives the left end to power and pays in cable length:

| connector | rev B position | distance to cable point | rev A | PUB |
|---|---|---|---|---|
| J5 ToF | (3.3, 12.0) | 6.9 mm | 5.9 mm | |
| J3 servo, pin 1 | (38.3, 19.7) | 25.5 mm to (13.8, 12.6) | 17.1 mm | 11.4 and 6.7 mm |
| J6 speaker pins 4-5 | (54.9, 3.4) | 25.1 mm to (31.8, 13.1) | 10.8 mm | |
| J2 feed | bottom edge, x 27.2 to 32.0 | lateral point CANNOT DETERMINE | | |

- **Why.** A servo header left of the module needs dxl/DATA to cross the V5 path, or run 20 mm
  under the switching module. The speaker stays beside the codec so the analogue tracks are
  short, under 12 mm.
- **Rejected alternative.** Module mid-board with V5 along the bottom and left edges: about
  51 mm of V5, 16.7 milliohm, 46 mV at 2.75 A. The connectors could then sit near their cable
  points, but the left zone would be about 86 % courtyard.
- **Owner.** This is a product choice for the operator, listed in section 7. Wiring re-derives
  `dxl-hat-id34` and the speaker cable from these positions.

---

## 2. Block list

Every part, its value, its footprint and the net on each pin. "NC" = not connected. Nets
spelled as in NET where NET has them; board-only nets are marked (b).

### 2.1 Header and mounting

| ref | part | value | footprint | pins |
|---|---|---|---|---|
| J1 | 2x20 female socket, bottom face | 2.54 mm | KC `PinSocket_2x20_P2.54mm_Vertical` | 1 HAT_3V3; 2, 4 V5_HAT; 3 i2c3/SDA; 5 i2c3/SCL; 7 TXEN_GPIO (b); 8 uart2/TX; 10 uart2/RX; 12 i2s3/BCLK; 35 i2s3/WCLK; 38 i2s3/DOUT; 40 i2s3/DIN; 6, 9, 14, 20, 25, 30, 34, 39 GND; all others NC (13 and 17 included) |
| H1-H4 | mounting hole | M2.5 | KC `MountingHole_2.7mm_M2.5` | none |

### 2.2 Power

| ref | part | value | footprint | pins |
|---|---|---|---|---|
| J2 | wire pads | 0.75 mm2 | KC `SolderWire-0.75sqmm_1x02_P4.8mm_D1.25mm_OD2.3mm` | 1 VBAT_IN (b), 2 GND |
| F1 | Littelfuse 1812L260/16 | 2.60 A hold | KC `Fuse_1812_4532Metric` | 1 VBAT_IN, 2 VBAT_F (b) |
| C1 | polymer capacitor | 100 uF 25 V | KC `CP_EIA-7343-31_Kemet-D` | + VBAT_F, - GND |
| C2 | X7R | 10 uF 25 V | KC `C_1206_3216Metric` | VBAT_F, GND |
| U1 | Pololu D30V30F5 | 5 V | custom, rev A `fp_buck` | VIN VBAT_F; GND1, GND2 GND; VOUT V5_HAT; EN NC; PG NC |

### 2.3 Servo bus

| ref | part | value | footprint | pins |
|---|---|---|---|---|
| U2 | SN74LVC1G126DBV | | KC `SOT-23-5` | 1 OE TXEN (b); 2 A uart2/TX; 3 GND; 4 Y dxl/DATA; 5 VCC HAT_3V3 |
| U3 | SN74LVC1G125DBV | | KC `SOT-23-5` | 1 /OE TXEN; 2 A dxl/DATA; 3 GND; 4 Y uart2/RX; 5 VCC HAT_3V3 |
| C4, C5 | X7R | 100 nF | KC `C_0402_1005Metric` | HAT_3V3, GND (C4 at U2, C5 at U3) |
| R1 | resistor | 10 k (1 k in auto mode) | KC `R_0402_1005Metric` | dxl/DATA, HAT_3V3 |
| R2 | resistor | 10 k | 0402 | TXEN, GND |
| R3 | resistor | 10 k | 0402 | uart2/RX, HAT_3V3 |
| JP1 | solder jumper, bridged 1-2 | | KC `SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm` | 1 TXEN_GPIO, 2 TXEN, 3 TXEN_AUTO (b) |
| Q1 | MMBT3906, not fitted | PNP | KC `SOT-23` | B Q1_B (b), E HAT_3V3, C TXEN_AUTO |
| R4 | resistor, not fitted | 10 k | 0402 | uart2/TX, Q1_B |
| R5 | resistor, not fitted | 20 k | 0402 | TXEN_AUTO, GND |
| J3, J4 | TE AMP CT 3-pin vertical | 292133-3 pattern | custom (TE 292133 rev P) | 1 dxl/DATA; 2 SERVO_V (b); 3 GND |

### 2.4 I2C devices

| ref | part | value | footprint | pins |
|---|---|---|---|---|
| R12, R13 | resistor | 10 k | 0402 | R12 i2c3/SDA to HAT_3V3; R13 i2c3/SCL to HAT_3V3 (designators kept from the overlay comment, RA line 281) |
| J5 | JST BM04B-SRSS-TB | 4-pin | KC `JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical` | 1 GND; 2 HAT_3V3; 3 i2c3/SDA; 4 i2c3/SCL; MP GND |
| U4 | BMI088 | | KC `Bosch_LGA-16_4.5x3mm_P0.5mm_LayoutBorder7x1y_ClockwisePinNumbering` | 2 GND; 3 VDD HAT_3V3; 4 GND; 6 GNDIO GND; 7 PS HAT_3V3; 8 SCL; 9 SDA; 10 SDO2 to GND through R16 0R; 11 VDDIO HAT_3V3; 14 CSB1 HAT_3V3; **15 SDO1 to HAT_3V3 through R15 0R** (accel 0x19; SDO1 to GND would be 0x18, the codec's address); 1, 5, 12, 13, 16 NC |
| C6, C7 | X7R | 100 nF | 0402 | C6 VDD, C7 VDDIO; other pad GND |

### 2.5 Codec, clock, 1.8 V, audio

| ref | part | value | footprint | pins |
|---|---|---|---|---|
| U5 | TLV320AIC3104IRHB | | KC `Texas_RHB0032E_VQFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm_ThermalVias` | 1 MCLK HAT:Y1_OUT; 2 BCLK; 3 WCLK; 4 DIN; 5 DOUT; 6 GND; 7 IOVDD HAT_3V3; 8 SCL; 9 SDA; 10-14 NC; 15 MICBIAS; 16 MIC_IN; 17 GND; 18 AVDD_3V3 (b); 19 SPK_P_C (b); 20 SPK_N_C (b); 21 GND; 22, 23 NC; 24 AVDD_3V3; 25 AVDD_3V3; 26 GND; 27-30 NC; 31 AIC_RESET (b); 32 HAT_1V8; EP GND |
| FB1 | ferrite bead | 600 ohm at 100 MHz, 1.3 A | 0402 | HAT_3V3, AVDD_3V3 |
| C20 | X7R | 1 uF | 0402 | AVDD_3V3, GND |
| C10, C11, C12, C8, C13 | X7R | 100 nF | 0402 | C10 pin 7, C11 pin 18, C12 pin 24, C8 pin 25, C13 pin 32 (HAT_1V8); other pad GND |
| C14 | X7R | 10 uF 10 V | KC `C_1206_3216Metric` | HAT_3V3, GND |
| R14 | resistor | 10 k | 0402 | HAT_3V3, AIC_RESET |
| C19 | X7R | 100 nF | 0402 | AIC_RESET, GND |
| U6 | TLV70018DDC | 1.8 V | KC `TSOT-23-5` | 1 IN HAT_3V3; 2 GND; 3 EN HAT_3V3; 4 NC; 5 OUT HAT_1V8 |
| C15, C16 | X7R | 1 uF 10 V | 0402 | C15 HAT_3V3, C16 HAT_1V8; other pad GND |
| TP1 | test pad | 1.0 mm | KC `TestPoint_Pad_D1.0mm` | HAT_1V8 |
| Y1 | YXC OT3EL89CJI-111YLC-12M | 12 MHz | KC `Oscillator_SMD_Abracon_ASDMB-4Pin_2.5x2.0mm` | 1 TRISTATE HAT_3V3; 2 GND; 3 OUT HAT:Y1_OUT; 4 VDD HAT_3V3 |
| C17 | X7R | 100 nF | 0402 | HAT_3V3, GND |
| R8, R9 | resistor | **12 ohm** (skeptic S6; 4.7 ohm 0603 was this table's first answer and is not what is fitted) | KC `R_0402_1005Metric` | R8 SPK_P_C to SPK_P; R9 SPK_N_C to SPK_N |
| R10 | resistor | 2.2 k | 0402 | MICBIAS, MIC_RAW (b) |
| C18 | X7R | 1 uF | 0402 | MIC_RAW, MIC_IN |
| J6 | JST B5B-PH-K | 5-pin | KC `JST_PH_B5B-PH-K_1x05_P2.00mm_Vertical` | 1 MICBIAS; 2 MIC_RAW; 3 GND; 4 SPK_P; 5 SPK_N |

Count: 47 placed parts plus 4 holes, 3 of them not fitted as shipped (Q1, R4, R5).

---

## 3. Placement

Checked by SEED (`python3 notes/seed_placement_check.py`, exit 0):

- 0 courtyard overlaps
- 0 parts outside the outline
- 0 parts inside a hole courtyard (r 2.95) or the J1 courtyard
- every decoupling cap within 3.0 mm, pad centre to pin centre

The script was broken on purpose 3 ways and reported 3 violations. It checks the seed table
only. The layout verdict is KiCad's DRC and the meter on the built board.

Rotation is degrees counter-clockwise in this frame. Centre = footprint origin. For J2 the
origin is pad 1; for J6 it is pin 1; for J3/J4 it is pin 2.

### 3.1 Zones and 3.2 Table: SUPERSEDED BY THE GENERATED TABLE

> **READ `out/NUMBERS.md` INSTEAD, 2026-09-18, round 5.** The two tables that
> follow are the *intent* this design started from, and they describe a
> different board from the one `board.py` builds. Measured differences the
> round 4 checker found: U1 at (31.500, 10.950) against this page's
> (15.80, 11.00); J5 at (4.550, 15.650) against (3.30, 12.00); J6 pin 1 at
> (60.955, 9.000) against (47.90, 3.40); J3 at (9.650, 5.000) against
> (40.30, 19.70); the bus zone documented at x 25 to 45 and built at
> x 9 to 19.
>
> **Every position of all 56 parts is now GENERATED into
> `out/NUMBERS.md` by the same build step that writes the meter table**, read
> back out of the `.kicad_pcb`, so the document cannot drift from the board
> again. This page keeps the intent and the reasons; the board keeps the
> coordinates. Where they disagree, `out/NUMBERS.md` is the board.

### 3.1 Zones (intent)

| zone | x | contents | reason |
|---|---|---|---|
| power | 0 to 25 | U1, V5 path, J5 in the strip x 0.7 to 5.9 | J1.2/J1.4 are at x 8.37/10.91. VOUT to J1.2 is about 27 mm of copper |
| feed | 25 to 38, y below 10 | J2, F1, C2, C1 | the feed wire enters at the bottom edge (N01 G); VIN is on U1's right edge |
| bus | 25 to 45, y 9 to 23 | U2, U3, JP1, R1-R5, Q1, J3, J4 | UART pins J1.7/8/10 are at x 16 to 19; TX, RX and TXEN run the corridor east |
| I2C and IMU | 38 to 50 | R12, R13, U4 | column x 44.8 to 50.0 carries SDA, SCL and 3.3 V down to U4 |
| codec | 50 to 65 | U5, U6, Y1, FB1, caps, R8-R10, C18, J6 | I2S pins J1.35/38/40 are at x 51.55 to 56.63; Y1 and U6 beside the pins they feed |

- **Separation.** The codec (x 50.07 to 56.33) is 25 mm from the module's right edge (x 25.0).
  No servo current is on the board.
- **The corridor.** A band y 21.4 to 24.2, x 6.4 to 52, on F.Cu, holds no pads.
  - Top to bottom: BCLK, RX, TX, TXEN_GPIO, SCL, SDA, HAT_3V3. That is the reverse of their
    pin order, so the escapes from J1 do not cross.
  - Tracks are 0.15 mm on 0.15 mm, with 3.3 V at 0.4 mm: 2.35 mm of the 2.8 mm band.
  - It sits above the V5 run (top edge y 21.25). Every part below it keeps its pads at
    y 21.2 or lower.

### 3.2 Table (intent; superseded by out/NUMBERS.md)

**FIVE PARTS THIS PAGE NEVER TABLED, added 2026-09-18 round 5.** The block
list names them inline and no table row carried them, which is how section 2
counted 47 parts while the board places 56:

| ref | value | fitted | why | where it comes from |
|---|---|---|---|---|
| D1 | 5V1 zener, SOD-323 (LCSC C151348) | yes | clamps the servo bus data line at the connector | skeptic S4 |
| R6 | 0 ohm, 0402 | yes | series link between the buffer node and J3.1/J4.1, so the clamp and the bus can be separated on a reworked board | skeptic S4 |
| R7 | 1 k, 0402 | **no (DNF)** | second pull-up pad in parallel with R1, for auto-direction mode | skeptic S8 |
| R15 | 0 ohm, 0402 | yes | straps BMI088 SDO1 to 3.3 V, which sets the accelerometer to 0x19 | skeptic S1 |
| R16 | 0 ohm, 0402 | yes | straps BMI088 SDO2 to GND, which sets the gyroscope to 0x68 | skeptic S1 |

R15 and R16 are the two parts skeptic S1 exists for: with SDO1 on GND the
accelerometer answers at 0x18, which is the codec's fixed address, and the
bus has two devices on one address. `board.py` derives both addresses from
the strap nets and compares them with `electronics/netlist.py`, and
`--self-test` break 1 ties SDO1 to GND on purpose and watches the check fail.


| ref | x | y | rot | side | courtyard x | courtyard y | reason |
|---|---|---|---|---|---|---|---|
| J1 | pin 1 at 8.37 | 25.23 | see R3 | bottom | 6.60..58.40 | 23.46..29.54 | fixed by the Radxa header |
| H1-H4 | 3.5 / 61.5 | 3.5 / 26.5 | 0 | both | r 2.95 | | fixed by the head parts |
| U1 | 15.80 | 11.00 | 180 | top | 6.60..25.00 | 0.55..21.45 | VOUT 17.0 mm from J1.2, about 27 mm of copper |
| J5 | 3.30 | 12.00 | 90 | top | 0.70..5.90 | 8.10..15.90 | 6.9 mm from the ToF cable point |
| J2 | 27.20 | 2.30 | 0 | top | 25.30..33.90 | 0.50..4.10 | bottom edge, feed wire |
| F1 | 27.00 | 7.10 | 90 | top | 25.05..28.95 | 4.15..10.05 | in line J2.1 to VIN |
| C2 | 26.30 | 12.60 | 90 | top | 25.15..27.45 | 10.30..14.90 | 3.1 mm from U1 VIN |
| C1 | 33.50 | 6.90 | 0 | top | 29.09..37.91 | 4.50..9.30 | + pad 4.1 mm from F1.2 |
| C4 | 25.60 | 18.60 | 90 | top | 25.13..26.07 | 17.67..19.53 | 1.63 mm to U2.5 |
| U2 | 28.30 | 19.60 | 180 | top | 26.25..30.35 | 17.90..21.30 | under the TX/TXEN peel-off |
| JP1 | 28.20 | 16.20 | 0 | top | 25.90..30.50 | 14.95..17.45 | between U2 and the auto-TXEN parts |
| U3 | 33.00 | 19.60 | 0 | top | 30.95..35.05 | 17.90..21.30 | under the RX peel-off |
| C5 | 35.60 | 20.30 | 90 | top | 35.13..36.07 | 19.37..21.23 | 1.49 mm to U3.5 |
| R1 | 35.60 | 17.80 | 90 | top | 35.13..36.07 | 16.87..18.73 | on dxl/DATA between U3 and J3 |
| R2 | 31.60 | 15.20 | 0 | top | 30.67..32.53 | 14.73..15.67 | at JP1.2 |
| R3 | 33.90 | 15.20 | 0 | top | 32.97..34.83 | 14.73..15.67 | under U3.4 |
| Q1 | 32.00 | 11.60 | 0 | top | 30.07..33.93 | 9.90..13.30 | auto-TXEN, not fitted |
| R4 | 34.80 | 11.60 | 90 | top | 34.33..35.27 | 10.67..12.53 | auto-TXEN, not fitted |
| R5 | 29.50 | 11.60 | 90 | top | 29.03..29.97 | 10.67..12.53 | auto-TXEN, not fitted |
| J3 | 40.30 | 19.70 | 0 | top | 36.45..44.75 | 16.55..22.85 | head string; pin 1 nearest U2.4 |
| J4 | 40.30 | 12.50 | 0 | top | 36.45..44.75 | 9.35..15.65 | bench port; pin 2 to J3.2 is 7.2 mm |
| R12 | 45.70 | 20.30 | 90 | top | 45.23..46.17 | 19.37..21.23 | where SDA leaves the corridor |
| R13 | 46.90 | 20.30 | 90 | top | 46.43..47.37 | 19.37..21.23 | where SCL leaves the corridor |
| U4 | 41.70 | 6.50 | 0 | top | 39.10..44.30 | 4.65..8.35 | I2C pads 8/9 face the free column |
| C6 | 40.90 | 8.85 | 0 | top | 39.97..41.83 | 8.38..9.32 | 1.11 mm to U4.3 |
| C7 | 42.40 | 4.15 | 0 | top | 41.47..43.33 | 3.68..4.62 | 1.13 mm to U4.11 |
| U5 | 53.20 | 17.00 | -90 | top | 50.07..56.33 | 13.87..20.13 | I2S pins (y 19.44) face J1.35/38/40; supply pins face U6 and FB1 |
| C10 | 49.40 | 19.80 | 90 | top | 48.93..49.87 | 18.87..20.73 | 2.55 mm to U5.7 |
| C11 | 51.30 | 12.80 | 0 | top | 50.37..52.23 | 12.33..13.27 | 1.77 mm to U5.18 |
| C12 | 55.00 | 12.80 | 0 | top | 54.07..55.93 | 12.33..13.27 | 1.82 mm to U5.24 |
| C8 | 57.10 | 15.40 | 90 | top | 56.63..57.57 | 14.47..16.33 | 1.51 mm to U5.25 |
| C13 | 57.10 | 18.60 | 90 | top | 56.63..57.57 | 17.67..19.53 | 1.51 mm to U5.32 |
| C20 | 55.40 | 11.75 | 0 | top | 54.47..56.33 | 11.28..12.22 | AVDD_3V3 node after FB1 |
| FB1 | 57.30 | 12.90 | 0 | top | 56.37..58.23 | 12.43..13.37 | between C14 and C8 |
| C14 | 58.70 | 10.60 | 0 | top | 56.40..61.00 | 9.45..11.75 | 3.3 V entry to the codec zone |
| U6 | 59.80 | 15.60 | 90 | top | 58.10..61.50 | 13.55..17.65 | OUT pad 3.79 mm from U5.32 |
| C15 | 59.30 | 13.05 | 0 | top | 58.37..60.23 | 12.58..13.52 | 1.41 mm to U6.1 |
| C16 | 59.30 | 18.15 | 0 | top | 58.37..60.23 | 17.68..18.62 | 1.41 mm to U6.5 |
| TP1 | 63.30 | 10.00 | 0 | top | 62.30..64.30 | 9.00..11.00 | HAT_1V8 probe at the edge |
| Y1 | 58.40 | 21.30 | 180 | top | 56.90..59.90 | 19.85..22.75 | OUT pad 2.84 mm from U5.1 |
| C17 | 60.40 | 21.30 | 90 | top | 59.93..60.87 | 20.37..22.23 | 1.20 mm to Y1.4 |
| R14 | 60.30 | 19.30 | 0 | top | 59.37..61.23 | 18.83..19.77 | reset RC east of U5.31 |
| C19 | 62.60 | 19.30 | 90 | top | 62.13..63.07 | 18.37..20.23 | reset RC |
| R8 | 52.50 | 9.70 | 90 | top | 51.77..53.23 | 8.22..11.18 | under HPLOUT |
| R9 | 54.10 | 9.70 | 90 | top | 53.37..54.83 | 8.22..11.18 | under HPLCOM |
| R10 | 48.80 | 7.00 | 0 | top | 47.87..49.73 | 6.53..7.47 | above J6.1/J6.2 |
| C18 | 51.00 | 7.00 | 0 | top | 50.07..51.93 | 6.53..7.47 | above J6.2 |
| J6 | 47.90 | 3.40 | 0 | top | 45.45..58.35 | 0.10..5.60 | bottom edge below the codec; pins at x 47.9 to 55.9 |

Courtyards cover 908 mm2 of about 1470 mm2 of board below the J1 courtyard (62 %). The module
alone takes 26 %.

---

## 4. Net classes

Rules floor: JLCPCB 2-layer 1 oz, 0.10 mm track, 0.10 mm space, 0.30 mm via drill, 0.80 mm via
pad, 0.20 mm to the routed edge, 0.45 mm hole to hole (JLC). Every class below sits above it.
Current figures are IPC-2221 external, 1 oz, formula as RA `ipc2221_amps()`.

| class | nets | width | clearance | vias | current basis |
|---|---|---|---|---|---|
| FEED | VBAT_IN, VBAT_F | 2.0 mm, F.Cu only | 0.30 mm | none | 3.95 A at 10 degC against 3.79 A worst module input |
| V5 | V5_HAT | 1.5 mm trunk; **0.6 mm per layer** in the header lane (corrected round 4 from the board) | 0.20 mm | 3 vias of 0.30/0.80 in the lane, count set by the via current check | 3.21 A (1.5 mm) and **3.30 A (2 x 0.6 mm)** against 2.75 A |
| LINK | SERVO_V | 1.0 mm, F.Cu | 0.25 mm | none | 2.39 A against 2.0 A stall of one bench servo |
| TRUNK3V3 | HAT_3V3 | **0.26 mm** in the 0.8 mm channel between the header's two pin rows, 0.30 mm elsewhere, 0.40 mm at the header drop (corrected round 4 from the board) | 0.15 mm | 0.30/0.80 | 0.90 A at 0.26 mm against tabled loads near 10 mA. 0.4 mm does not fit the channel: JLCPCB asks 0.28 mm from a through-hole pad to a track |
| RAIL_MINOR | HAT_3V3 branches, AVDD_3V3, HAT_1V8 | 0.3 mm | 0.15 mm | 0.30/0.80 | 1.00 A |
| CLOCK | HAT:Y1_OUT, i2s3/BCLK, i2s3/WCLK | 0.15 mm | 0.20 mm | only the 2 named hops | kept 1.0 mm from AUDIO (our practice) |
| DIGITAL | i2s3/DIN, i2s3/DOUT, uart2/TX, uart2/RX, TXEN*, Q1_B, i2c3/SDA, i2c3/SCL, AIC_RESET | 0.15 mm | 0.15 mm | only named hops | |
| BUS | dxl/DATA | 0.25 mm | 0.20 mm | none | leaves the board on a cable |
| AUDIO | SPK_P_C, SPK_N_C, SPK_P, SPK_N | 0.3 mm, paired | 0.20 mm | none | 1.00 A |
| AUDIO_IN | MIC_RAW, MIC_IN, MICBIAS | 0.2 mm | 0.20 mm | none | kept 1.0 mm from CLOCK and DIGITAL (our practice) |
| GND | GND | B.Cu pour, F.Cu fill after routing | 0.25 mm pour to other nets | stub via within 1.0 mm of every SMD GND pad | THT pads: 4 x 0.5 mm spokes |

---

## 5. Routing order

Power and fixed copper first, then clocks, then everything else. A class never routes before a
wider one (N03 section 6, rule 1). B.Cu carries a "no tracks" rule area everywhere except the
hop windows named below, so the router cannot put signals on the plane.

1. **Hand-laid power, before any router.**
   - V5_HAT exactly as R6.
   - VBAT_IN/VBAT_F: J2.1 to F1.1, F1.2 to C1.+ and C2.1, then to U1 VIN along y 12.26.
   - SERVO_V: J3.2 to J4.2, straight, 7.2 mm.
   - Check: meter `power_width` with `expect_current` on V5_HAT 2750 mA, VBAT_F 3790 mA,
     SERVO_V 2000 mA. The via current check on each array.
2. **Ground stubs.** Codec exposed pad with its thermal vias. One stub via per SMD GND pad.
   Nothing else on GND yet.
3. **Clocks.**
   - HAT:Y1_OUT: Y1.3 to U5.1, F.Cu, 2.84 mm straight line.
   - i2s3/BCLK: corridor top track to x about 51, hop 1 on B.Cu (about 4 mm) to U5.2.
   - i2s3/WCLK: leaves J1.35's barrel on B.Cu, hop 2 (about 5 mm) to U5.3.
   - Why the hops: the header order is WCLK, DOUT, DIN and the codec's top edge reads DOUT,
     DIN, WCLK, BCLK. The two orders cannot be joined on one layer without a crossing.
4. **I2S data.** i2s3/DOUT from J1.38 through the gap at x 52.82 to U5.5. i2s3/DIN from J1.40
   through the gap at x 55.36 to U5.4. F.Cu only.
5. **Rails.**
   - HAT_3V3: J1.1 to the corridor bottom track, east to C4/U2, C5/U3, R1, R3, R12, R13,
     C10/U5.7, C14, FB1, U6.1/C15, Y1/C17, R14.
   - HAT_3V3 west: from J1.1's drop west to J5.2.
   - AVDD_3V3: FB1 to C20, C8/U5.25, C11/U5.18, C12/U5.24.
   - HAT_1V8: U6.5, C16, U5.32, C13, TP1.
6. **Servo bus.**
   - TXEN_GPIO, uart2/TX and uart2/RX peel south from the corridor to JP1, U2 and U3.
   - Hops 3 and 4: SDA and SCL cross under those three peel-offs on B.Cu, about 1.5 mm each.
   - dxl/DATA: U2.4, U3.2, R1, J3.1, J4.1.
   - Then TXEN, TXEN_AUTO, Q1_B.
7. **I2C.**
   - East: SDA/SCL from the corridor to R12/R13, U5.8/U5.9, then down the column x 44.8 to 50.0
     to U4.8/U4.9.
   - West to J5.3/J5.4, with hop 5 for SDA under J1.1's drop (about 1.5 mm) and hop 6 for SCL
     under the J1.1 and J1.3 drops (about 4 mm).
8. **Audio.**
   - U5.19/20 to R8/R9 to J6.4/J6.5, as a pair.
   - U5.16 to C18 to J6.2, U5.15 to R10 and J6.1.
9. **Reset.** U5.31 to R14/C19.
10. **Pour.**
    - B.Cu GND pour over the whole board except the keep-out west of the V5 riser (R17).
    - F.Cu GND fill last, with stitching vias every 5 mm along the board edges and around U1.
11. **Judge.**
    - `bin/pcb --cli pcb drc`: 0 errors and 0 unconnected items.
    - Meter:
      - `pour_islands` = 1 on B.Cu
      - B.Cu non-GND length at most 30 mm, no run over 7.5 mm
      - decoupling at most 3.0 mm
      - courtyards 0 mm2 of overlap
    - Look at the top and bottom renders.

Router: ce-pcb's freerouting seam (`cepcb/route.py` `route()`), judged by KiCad's own
`unconnected_items` before and after (N03 section 3). If the seam cannot honour per-net layer
rules, steps 3 and 7 hops are hand-laid and the router runs F.Cu only.

---

## 6. Simulation and pass limits

All in `ce-spice` (`bin/spice run sim/spice-*.py`, exit code = verdict) unless named. None has
run yet.

### 6.1 Servo rail droop and the hat feed (wiring model)

- **Model.**
  - Pack: EMF 6.6, 7.4 and 8.2 V (NET `SERVO_V_BAND`), internal resistance swept.
  - Fuse and star point.
  - Three feeds with wire resistance from each cable's length (`wiring/CABLES.md`) and each
    candidate gauge.
  - 15 servos as current sinks.
  - Star bulk capacitance 470 and 1000 uF with ESR.
  - The hat as a 3.79 A sink behind F1, C1 and C2.
  - The hat's GND reaches the star through its feed wire and, in parallel, through J3.3 and the
    head-string GND conductor.
- **Cases.**
  - 13.5 A continuous (all at rated torque).
  - Step to 33 A (all stalled +10 %).
  - One branch stalled at 10 A.
  - Hat plug-in onto a charged star, feed-wire inductance swept 0.2 to 0.6 uH.
- **Pass limits.**
  - At 13.5 A with EMF 6.6 V: every servo terminal at 6.0 V or more (HD's 6 V torque column).
  - At 33 A: every servo terminal at 4.8 V or more (HD's lowest characterised column).
  - During a 10 A head-string stall: current in the hat's feed GND wire under 2.6 A (F1 hold).
  - At hat plug-in: J2 peak under 16.0 V (F1's rating) and under 25 V (C1, C2).
  - U1 input at 2.75 A output: above the module's minimum input. CANNOT DETERMINE until the
    dropout is read off the vendor curve (BUCK).
- **Inputs missing.** Pack internal resistance and harness gauge, so every run is a sweep until
  they are measured.

### 6.2 Bus edges at 1 Mbps, 15 loads, 1.5 m of cable

- **Model.**
  - U2 as a 3.3 V source with output resistance taken from SCES224S (VOH at IOH -24 mA, to be
    read).
  - 1.5 m of cable as a transmission line: Z0 swept 60 to 150 ohm, delay swept 4 to 6 ns/m.
    ngspice has a lossless line element; if `cespice.Circuit` lacks it, add it (P11) or use
    30 LC sections.
  - 15 taps at equal spacing, each tap's input capacitance swept 5 to 20 pF.
  - R1 pull-up 10 k (pin 7 mode) and 1 k (auto mode).
  - U3 input at the hat end.
- **Stimulus.** 0x55 bytes at 1 Mbps (bit 1000 ns), then TXEN release after the stop bit.
- **Pass limits, at the far servo and at U3.A.**
  - 10-90 % rise and fall at most 100 ns (10 % of a bit, our limit).
  - Each edge crosses 0.8 V and 2.0 V once, with no re-crossing (LVC levels; HD "Signal high
    2V-5V").
  - Overshoot at most 5.0 V (HD signal high maximum).
  - Undershoot no lower than -0.5 V (LVC absolute minimum input, to be read from SCES224S).
  - After TXEN release the line stays at 2.0 V or more for 1 bit.
  - Auto mode (R1 = 1 k, passive rising edge): 0 to 2.0 V in at most 250 ns.
- **Inputs missing.** Servo pin capacitance and cable Z0. The sweep bounds are ours; a TDR or
  scope step on one real lead replaces them.

### 6.3 Codec supply noise

- **Model.** AC transfer from HAT_3V3 to AVDD_3V3 through FB1, C20, C8, C11, C12, with C14 at
  the input. DVDD: TLV70018 PSRR from SLVSA00E.
- **Pass limits.**
  - Attenuation of 20 dB or more from 100 kHz to 100 MHz.
  - 20 dB or more at the D30V30F5 switching frequency (read it first).
- **Estimate or not.** The ratio can be simulated once FB1's impedance curve (LCSC C76884
  datasheet) is fetched. The absolute noise on AVDD cannot, because the ripple on the Radxa's
  own 3.3 V is unpublished. A scope on HAT_3V3 at the hat under walking load gives the input.

### 6.4 Copper current on the routed board

`ce-board-sim` or `cecad.pcbcheck` `ipc_width` on the built board: V5_HAT at 2.75 A, VBAT_F at
3.79 A, SERVO_V at 2.0 A, each segment at 10 degC rise.

- **Pass.** Every segment's width at or above the IPC figure.
- **Also.** ce-board-sim reads `pcb/board.json` triad folders. Whether it reads this board is
  CANNOT DETERMINE; if not, the meter's `power_width` row stands in.

### 6.5 On the bench after assembly (measurements)

- DVDD at power-on stays under 1.95 V (N02).
- TXEN and DATA on one scope with one servo: TXEN low before the servo's reply starts.
- J2 at plug-in against 16 V.
- Radxa 5 V peak current against 2.43 A.

---

## 7. CANNOT DETERMINE, and what settles each

### 7.1 Parts in hand (about 40 minutes)

| item | settles it |
|---|---|
| AMP 2.0 pitch (HD table says AMP 2.0, HD schematic says 5264) | calipers: 4.0 mm across 3 contacts |
| J3/J4 mating | plug one servo lead into a 292133-3 |
| servo lead wire gauge, so the contact rating | read the jacket or strip and measure |
| Radxa 5 V peak draw (PTC or fuse; socket pin rating) | USB meter while the walk stack runs |
| speaker impedance (R8/R9 value) and mic type (R10 fitted or not) | meter across the speaker; look at the mic |

### 7.2 Documents to read before layout

| item | where |
|---|---|
| SN74LVC1G125 DBV pin order (only the 1G126 sheet was fetched) | TI SN74LVC1G125 datasheet |
| BMI088 KiCad pad numbers against Bosch Table 14 | Bosch BST-BMI088-DS000-19 Fig. 11 against the KC file |
| MMBT3906 SOT-23 pin order | the fitted part's datasheet |
| D30V30F5 dropout at 2.75 A, switching frequency, what is on the module's underside | Pololu product page and dimension drawing (BUCK) |
| codec reset timing; FB1 impedance curve; AMP CT body offset from the pin row | SLAS510; LCSC C76884; TE 292133 section E-E |

### 7.3 On the robot

| item | settles it |
|---|---|
| Feetech reply delay and SYNC READ | Feetech memory table (asked from Feetech) |
| servo input capacitance and cable Z0 (inputs to 6.2) | LCR meter or scope step on one lead |
| pack internal resistance and harness gauge (inputs to 6.1) | load step on the pack; wiring lane choice |
| height of U1 (7.7 mm), C1, J3/J4 (6.8 mm) and the J1 stack against the printed head | the CAD head assembly with the rev B board solid |
| RK3566 default pull on GPIO3_C4 at boot | scope J1.7 through a U-Boot boot |

### 7.4 Decisions and prerequisites

| item | owner |
|---|---|
| R18: accept 25.5 mm (servo) and 25.1 mm (speaker) of extra cable, or move the module mid-board and take 46 mV of 5 V drop | the operator, product choice |
| codec alone into the speaker, or PUB's PAM8406D amplifier | the operator, after a loudness test on rev A parts or a bench codec |
| netlist update (R2) and an electrical record for `feetech-hd-1910-c001` | netlist lane |
| meter, route plan and placer in ce-pcb (N03) | tooling lane; every layout row is CANNOT DETERMINE until they exist |
| JLCPCB rules re-read before ordering (profile confirmed 2026-08-20) | whoever orders |

---

## 8. Revisions made in round 2 (2026-09-18)

Every rule below was changed because the board could not be built to the old
one. Each carries the measurement that forced it. The rules not listed here
stand as written.

### R7 revised: the 3.3 V trunk is 0.26 mm where it crosses the header

The trunk runs east on B.Cu between the header's two pin rows. The rows are
2.54 mm apart and the pads are 1.7 mm, so the channel is 0.84 mm wide, and
JLCPCB's capability page asks 0.28 mm from a through-hole pad to a track
(`ce-pcb/data/pages/jlcpcb-capabilities.txt`, "PTH to Track 0.28mm"). That
leaves 0.28 mm of track. 0.26 mm carries 0.90 A at 10 degC rise (IPC-2221,
1 oz outer) against the tabled loads of about 10 mA in R7. The 0.4 mm figure in
R7 holds for the trunk's exit and its branches.

Why this channel at all: on F.Cu the trunk would be crossed by the TXEN, TX and
RX drops, and a crossing there costs a hop on the plane. Between the pin rows
the plane is already cut by 40 through-hole pads.

### R15 revised: the speaker series resistors are 0402 at 0.25 mm

Two 0603 bodies cannot sit under two codec pins 0.5 mm apart: their pads are
0.8 mm wide. 43 mA into a 32 ohm bridge load is 22 mW against the 0402's 62 mW.
The AUDIO class is 0.25 mm, not 0.3 mm: a 0.3 mm track with the 0.20 mm audio
clearance needs 0.51 mm of the 0.50 mm pin pitch to leave pins 19 and 20, and
builds 1 to 5 of round 2 measured "no legal path" for SPK_P_C every time.
0.25 mm carries 1.00 A at 10 degC rise.

### R17 revised: two exemptions from the 1.0 mm ground via rule

The rule stands: every surface ground pad gets a via within 1.0 mm of its
copper. Two lands cannot meet it and both are named in the meter's `gnd_via`
row with their measured distance:

- **U4 pins 4 and 6.** The BMI088's north row reads NC, GND, 3V3, GND, NC, GND,
  3V3 on a 0.5 mm pitch. A via of its own for each ground pin leaves 0.4 mm
  between the via pads, and pin 3's 3.3 V escape needs 0.45 mm to thread them.
  All three ground pins stub north into the solid F.Cu ground fill, and two
  vias flank the row 0.65 and 1.05 mm from the outer pins' copper.
- **J5's two mounting tabs.** They are solder anchors, not a return path: the
  ToF cable's ground is J5 pad 1. The nearest via is 1.05 mm from the tab's
  copper, which is as close as a 1.2 x 1.8 mm pad allows.

The rule is also now *measured*, which it was not in round 1: the distance is
from the via's centre to the pad's copper edge, and the centre-to-centre
distance is printed beside it. A via centre cannot come within 1.0 mm of the
centre of C1's 2.07 x 2.59 mm tantalum pad without sitting in the pad, and a
via in a hand-soldered pad wicks solder away from the joint.

### Section 4 revised: via sizes, and the via current check

0.3 mm drill with a 0.6 mm pad for signals and ground, 0.3/0.8 on the 5 V lane.
JLCPCB's page allows 0.15/0.25 and charges more only below a 0.45 mm pad, so
0.6 mm is inside the standard process. The three vias on the 5 V lane are
checked by the meter's `via_current` row against 1.375 A, which is what the
B.Cu half of that lane carries: the two 0.6 mm lanes are the same length and
width between the same two nodes. Each 0.3 mm barrel at JLCPCB's stated 18 um
average hole plating carries 0.74 A (IPC-2221 on the plating ring, internal
conductor), so three carry 2.21 A.

### Placement revised: the codec sits 0.05 mm off a round number

U5 is at (53.25, 13.55), not (53.20, 13.50). The router works on a 0.1 mm grid;
a 0.5 mm pitch pin at x 51.95 forces a 0.3 mm rail 0.05 mm off its escape
centre line, which leaves 0.39 mm against the 0.44 mm the class needs. Builds 1
to 5 reported "no legal path" out of pins 7, 18 and 19 for that reason.

### Placement revised: C6 decouples pin 7, not pin 3

U4 pin 3 (VDD) cannot have a 0402 within 3.0 mm of it. South of the part the
nearest spot a 0402 fits is 3.06 mm from that pad, H1's screw room takes the
corner below, and the strip north of the part is 1.0 mm wide and carries the
3.3 V rail that feeds pins 3 and 7. C6 sits 2.21 mm from pin 7 (VDDIO) instead,
and C7 2.18 mm from pin 11 on the south row, so each of the BMI088's two I/O
supplies has a capacitor beside it and the two VDD pins are 1 to 2 mm from one.

### Section 3 revised: the feed capacitors moved west

C1 (100 uF) went from x 47.5 to 45.9 and C2 (10 uF) from y 14.1 to 15.6. The
band x 48.3 to 50.0 is the codec zone's only west approach, and the 2.0 mm
VBAT_F run from F1 to the module's VIN pin needs the whole gap between the
module's pin column and F1.
