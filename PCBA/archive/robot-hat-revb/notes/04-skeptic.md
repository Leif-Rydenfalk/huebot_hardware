# 04. Skeptic review of rev B DESIGN.md

2026-09-17. Read-only review of `DESIGN.md` and notes 01 to 03. No board file exists yet, so
nothing here is a DRC result. Every number below is read from a named file or computed from
one, and the file is named beside it.

## Verdict: FAIL. Do not start layout from DESIGN.md as written.

- 2 blockers: the IMU address clashes with the codec (S1), and the 5 V module does not fit
  under the head's electronics shelf (S2).
- 7 major objections (S3 to S9).
- 9 minor objections (S10 to S18).
- 6 items DESIGN.md lists as CANNOT DETERMINE are settled by files already in the repo (section
  "Settled").
- 9 of 18 decisions survive unchanged. The table at the end says which.

## How this was checked

| source | what it gave |
|---|---|
| `reference/pollen-elec-rpi-robot-hat/elec_RPI_Robot_HAT.kicad_pcb` (PUB board file, commit 23eab119) | pad-to-net maps of U11 BMI088, U6/U7 buffers, Q1, TH1/D4/R33 on the servo data line, J4 header, U2 codec, FB1 |
| `ce-parts/bmi088/iterations/v0.0.1/electrical.chip.json` `i2c_address` | Bosch BST-BMI088-DS000-19 p.48 address table |
| `ce-parts/tlv320aic3104/iterations/v0.0.1/datasheet.pdf` (SLAS510G), text via `pdftotext` | 30 mW into 16 ohm per driver, reset timing, clock sources |
| `ce-parts/radxa-zero-3w/iterations/v0.0.1/docs/fetched/radxa_zero_3w_v1.12_schematic.pdf`, text via `pdftotext` | `GPIO3_C4_d`, R54/R55 2.2K on `GPIO1_A0_3V3`/`GPIO1_A1_3V3`, header pins 1 and 17 on `VCC3V3_SYS` |
| `ce-parts/radxa-zero-3w/iterations/v0.0.1/electrical.host.json` | header pin functions, U-Boot console warning, header body position |
| `ce-workshop/ce-parts/buck-module-d30v30f5/` records and `docs/pololu-4892-*.html` | dropout graph read, 700 kHz, 9 mm height |
| `notes/head_clearance_check.py` (new, this review) | room above and below the hat, from Pollen's meshes placed by `spec/mesh-placements.json` |

The clearance script is new, so it was checked two ways before it was trusted. The speaker box
comes out 65.4 mm behind the hat and the Radxa stand-in 8.1 mm in front of it. Both numbers agree
with N01 section G, which was measured by a different method. Run it with
`python3 notes/head_clearance_check.py` (numpy, about 20 s).

---

## Blockers

### S1. BMI088 straps put the accelerometer on 0x18, the codec's address (refutes R11)

- **Claim (R11, block list 2.4).** "SDO1 and SDO2 to GND", and "I2C3 addresses 0x18 codec, 0x19
  and 0x68 BMI088, 0x29 ToF: no collision."
- **Evidence.**
  - Bosch p.48, quoted in `ce-parts/bmi088/.../electrical.chip.json`: "SDO1 pin pulled to 'GND':
    0011000b (0x18) / SDO1 pin pulled to 'VDDIO': 0011001b (0x19)".
  - TLV320AIC3104 responds to "001 1000" (0x18), fixed, no address pins
    (`ce-parts/tlv320aic3104/.../electrical.chip.json` `i2c_address`).
  - PUB ties SDO1 high: R14 0R from `+3V3` to `Net-(U11-SDO1)`, and SDO2 low: R15 0R from `GND` to
    `Net-(U11-SDO2)` (PUB board file).
  - Rev A made the same mistake: its comment at `electronics/robot-hat/board.py` reads "15
    SDO1->'GND for default addr.'".
- **Result.** Two devices answer at 0x18. Codec register writes also reach the accelerometer, and
  reads collide. Audio and the IMU both fail.
- **Demand.**
  1. U4.15 SDO1 to HAT_3V3. Keep U4.10 SDO2 to GND. That gives 0x19 and 0x68, which is what
     `electronics/netlist.py` line 239 asserts.
  2. Fit the straps as 0402 0 ohm links, as PUB does (R14, R15), so the address can be moved
     without cutting copper.
  3. Add a binding check to rev B's `board.py`: derive each BMI088 address from the net on pads
     10 and 15 and compare it with the netlist's 0x19/0x68. Break it once on purpose. Today the
     netlist asserts 0x19 and nothing reads the strap.

### S2. The 5 V module sits under a 6.9 mm shelf and is at least 9 mm tall (refutes R6, R18, placement 3.2)

- **Claim.** U1 at (15.8, 11.0), courtyard x 6.60 to 25.00, y 0.55 to 21.45, top face. Section
  7.3 lists "height of U1 (7.7 mm) ... against the printed head" as CANNOT DETERMINE.
- **Evidence.**
  - `notes/head_clearance_check.py`: `motor_support` comes within **6.86 mm** of the top face at
    board (20.0, 14.3). The grid shows a flat shelf at 7 mm over x 0 to 22, y 8 to 16, and over
    x 18 to 22, y 0 to 8.
  - Pololu's product page (`ce-workshop/ce-parts/buck-module-d30v30f5/docs/pololu-4892-product-page.html`):
    "Compact size: 0.7″ × 0.8″ × 0.355″ (17.8 mm × 20.3 mm × 9 mm)", and its spec table says the size
    is "Without included optional headers". The 7.7 mm in DESIGN.md comes from rev A's
    `fp_buck(height=7.7)` and has no source.
  - The module mounts on six 1.02 mm holes (rev A `BUCK_CITE`), so it stands on header pins.
    The spacer height of Pololu's header is in no file read. It can only add height.
- **Result.** At least 2.1 mm of collision over about 15 x 8 mm of the module. The head does not
  close.
- **Same shelf, second part.** J5 at (3.3, 12.0), courtyard y 8.1 to 15.9, also sits under the
  7 mm shelf (S9).
- **Room above the top face, from the script (mm):**

  | region, board mm | room |
  |---|---|
  | x 0 to 22, y 8 to 16; x 18 to 22, y 0 to 8 | 7 |
  | x 0 to 18, y 0 to 8 | 43 |
  | x 22 to 50, y 0 to 16 | 12 to 17 |
  | x 50 to 64, y 0 to 16 | 17 to 25 |
  | y 16 to 30, away from the four corners | 35 to 80 |
  | corners at H3 and H4 (x < 4 or x > 60, y > 26) | 0 to 6, the shell touches the board edge |

- **Demand.** Pick one of these and write the choice into DESIGN.md before any placement work:
  1. Keep the D30V30F5 and move it where the room is 12 mm or more, for example x 22.5 to 42.8,
     y 0.5 to 18.3. V5_HAT to J1.2 then gets longer. Recompute R6's path resistance and repeat
     R18's trade.
  2. Replace the module with an on-board buck whose tallest part is 6.0 mm or less, placed under
     the shelf. PUB's `docs/` folder carries the datasheet of a candidate, AP63205. Its current
     rating has to be read against the Radxa draw first, and that draw is unmeasured (7.1).
  3. Add a height column to `notes/seed_placement_check.py`. Every part (and every mated plug)
     must fit the room grid from `head_clearance_check.py`. Break it once with U1 at its current
     position; it must FAIL.

---

## Major

### S3. A standard 2x20 socket makes the stack 3.7 mm taller than the head model (R3)

- **Claim.** J1 is KC `PinSocket_2x20_P2.54mm_Vertical` on the bottom face.
- **Evidence.**
  - In Pollen's model the Radxa stand-in's top face sits **7.31 mm** below the hat's bottom face,
    over the whole outline (`head_clearance_check.py`).
  - PUB does not use a through-hole socket. J4 is "Female Header 2x20 SMD", LCSC C2685112 (PUB BOM).
  - KC's `PinSocket_2x20_P2.54mm_Vertical` is the footprint of the common 8.5 mm tall socket.
    With a 2.5 mm header body on the Radxa, the gap becomes about 11 mm. Both heights are
    typical catalogue values that no file in the repo records.
  - `face_part` is 8.90 mm below the hat at (2.4, 27.1). A Radxa pushed 3.7 mm further out runs
    into it.
- **Demand.**
  1. Choose the socket by height. Socket body plus the Radxa's header body must equal 7.3 mm
     (tolerance to be set from the head CAD). Record the part number and the height, with a
     source.
  2. Read C2685112's drawing. If it fits, use PUB's part and land pattern.
  3. Keep the pin map. PUB puts J4 on the bottom with pin 1 8.37 mm from the left edge and the
     even row toward the header edge, which matches R3.

### S4. The servo data line leaves the board with no series resistor and no clamp (R8, R10)

- **Claim.** U2.4 Y, U3.2 A, R1 and J3.1/J4.1 are joined directly on `dxl/DATA`.
- **Evidence.**
  - PUB's data line runs U7.Y, then R33 **150 ohm**, then D4 **5V1 zener** to GND, then TH1
    **100 ohm thermistor**, then the connector (PUB board file nets `Net-(R32-Pad2)`,
    `Net-(D4-K)`, `Net-(J13-Pin_3)`).
  - The same 3-pin housing carries pack voltage on pin 2, up to 8.2 V (`netlist.py`
    `SERVO_V_BAND`). A crushed lead or a hand-made cable puts that on pin 1.
  - SCES224S, as summarised in N02: "Inputs accept voltages to 5.5V". 8.2 V is above that on both
    U2's output and U3's input.
- **Result.** One wiring fault kills both gates. The head has to come apart to change a SOT-23.
- **Demand.**
  1. Add an 0402 series resistor between the U2.Y/U3.A node and J3.1/J4.1. The default value is
     0 ohm until 6.2 has run.
  2. Add a clamp at the connector side: a 5.1 V zener as PUB's D4, or a low-capacitance TVS.
     Choose it by its capacitance, because 6.2 counts it as bus load.
  3. Add the resistor, the clamp capacitance and an optional PTC footprint to model 6.2. Run 6.2
     with 0, 33 and 150 ohm and choose the fitted value from the result.

### S5. The V5 riser runs inside the mounting-hole courtyard (R6)

- **Claim.** "The lane at the header's left end is x 6.36 to 7.32 (0.96 mm). Its left side is the
  hole courtyard (r 2.95 mm, KC) plus 0.2 mm." Riser 0.9 mm wide along x 6.84, from y 23.8 to J1.2
  at y 27.77.
- **Arithmetic.** With H3 at (3.5, 26.5) and r 2.95, the courtyard reaches x 6.45 at y 26.5, so
  courtyard plus 0.2 mm is x 6.65. The value 6.36 holds only at y 27.77. The riser's left edge is
  6.84 - 0.45 = **6.39**. Between y 26.0 and 27.0 it is inside the courtyard, and it is 0.26 mm
  inside the design's own margin.
- **Result.** A screw head, washer or hex standoff on either face lands on the 5 V copper, with only
  solder mask between. The head shell also touches the board edge 0.3 mm from this corner
  (`top_head_shell`, 0.32 mm at (0.7, 28.4); 0.77 mm below at (0.0, 27.9)).
- **Demand.**
  1. Lane x 6.65 to 7.32. Use a 0.60 mm track per layer (centre x 6.985).
  2. 0.60 mm carries 1.65 A at 10 degC rise (IPC-2221, same formula as `ipc2221_amps()`), so two
     layers carry 3.30 A against the design's 2.75 A. The class still passes.
  3. Name the fastener and the standoff (metal or plastic, hex or round) in DESIGN.md, because
     that part sets the keep-out.

### S6. The codec's drivers see 8.7 ohm each, against a 16 ohm rating (R15)

- **Claim.** "With 4.7 ohm each side the codec sees 17.4 ohm", treated as meeting the 16 ohm
  headphone rating.
- **Evidence.**
  - SLAS510G section 10.3.7: the drivers are "individually capable of driving 30 mW each into a
    16-Ω load in single-ended configuration", and they can be paired as a bridge (BTL).
  - In a bridge each driver sees half of the total load, 17.4 / 2 = **8.7 ohm**. That is 54 % of
    its rated minimum.
  - At the rated driver current (30 mW into 16 ohm is 43.3 mA rms), an 8 ohm speaker gets
    **15 mW**. That is 21 dB below the 2 W the speaker record names (`netlist.py` line 470).
  - PUB leaves HPLOUT/HPLCOM/HPROUT/HPRCOM unconnected. It drives the speaker from a PAM8406D
    on +5 V, fed from LEFT_LOP/RIGHT_LOP.
- **Demand.**
  1. For direct drive, set R8 and R9 to 12 ohm each. The bridge then totals 32 ohm, each driver
     sees 16 ohm, and the speaker gets 25 % of the power.
  2. Or put PUB's PAM8406D circuit on the board, fed from line out. Leave that choice to the operator
     (7.4), but lay out room and nets for it now. Adding an amplifier after placement moves
     every part in the codec zone.

### S7. Head-string return current can flow through the hat's ground (R4, R17)

- **Claim.** "No servo current on the hat". 6.1 sets a limit of 2.6 A in the hat's feed GND wire
  during a head stall.
- **Arithmetic.** J3.3 joins the head string's GND to the hat plane, and the plane reaches the
  star through J2.2 and the hat feed wire. Both the hat feed and the head-string feed run through
  the same neck (N02 section 2), so their resistances are of the same order. Split evenly, the
  hat path carries half the head string's return: **2.25 A** with 5 servos at rated current,
  **5.0 A** stalled (HD p.3/7 figures in N02).
- **Contact rating.** AMP CT gives 1 to 4 A per contact depending on wire gauge (N02 section 1),
  and the gauge is unmeasured. At 5.0 A the J3.3 contact exceeds even the best rating.
- **Demand.**
  1. Before placement, settle the harness topology. The head-string power and ground should
     join the hat feed at one splice in the head, so the neck carries one return pair.
  2. Then run 6.1 with the measured gauge.
  3. Size J2.2's thermal spokes and the plane path from J3.3 to J2.2 for 5 A until 6.1 has run.
     4 x 0.5 mm spokes carry 3.95 A (R17), which is short of 5 A.

### S8. GPIO TX-enable as the shipped default is unproven, and PUB ships auto-direction (R9)

- **Claim.** JP1 bridged to pin 7. Q1, R4 and R5 are not fitted.
- **Evidence.**
  - PUB fits Q1 MMBT3906 (base via R27 10k from TX, emitter +3V3, collector
    `Dynamixel_dir`), with R28 20k to GND. Its U6 and U7 enables come from that node, so Pollen's
    shipped board uses auto-direction only.
  - The servo reply delay and the Linux GPIO release latency are both CANNOT DETERMINE
    (DESIGN.md 7.3, N02 section 3). If the release is late, U2 still drives the line while the
    servo answers, and U3 misses the start bit.
- **Demand.**
  1. Fit Q1, R4 and R5 on every board. That costs 3 parts. The mode then changes with one
     solder-jumper cut, and nobody has to place a SOT-23 inside an assembled head.
  2. Fit R1 as the 1 k auto-mode value on a second 0402 pad in parallel with the 10 k, and
     leave it not fitted.
  3. Before ordering, run the scope test from R9 on a bench with the Radxa, two SOT-23 gates on
     a breakout and one HD-1910. It takes about 30 minutes and settles which mode ships.

### S9. The ToF connector points its cable into the 7 mm shelf (R16)

- **Claim.** J5 at (3.3, 12.0), top entry, "6.9 mm from the ToF cable point".
- **Evidence.**
  - Room over J5's courtyard is 7 mm (S2 grid).
  - A top-entry SH plug and its wires leave upward. The ToF cable arrives on the Radxa side
    (N01 section G), so it must also bend round the board edge.
  - PUB places the same part, BM04B-SRSS-TB, at board (4.26, 19.7). That comes from PUB POS J5
    (0.757, -6.8), mapped with J4 (29.0, 0.0) = board (32.5, 26.5). The room there is 55 to 60 mm.
- **Demand.** Move J5 to y 16 or higher, for example PUB's (4.26, 19.7). Re-derive hops 5 and 6
  and the west HAT_3V3 branch from the new position.

---

## Minor

| # | decision | objection and evidence | demand |
|---|---|---|---|
| S10 | 3.1 corridor | Corridor top y 24.2; J1 odd-row pad bottom edge 25.23 - 0.85 = 24.38. The gap is 0.18 mm, and BCLK, the top track, is class CLOCK with a 0.20 mm clearance (section 4). That is a DRC FAIL by 0.02 mm. | Move the band 0.05 mm down or put a DIGITAL track on top. Recheck the 2.8 mm band sum. |
| S11 | block 2.4 R12/R13 | The Radxa already has R54/R55 **2.2K** on `GPIO1_A0_3V3`/`GPIO1_A1_3V3` (schematic v1.12, CONNECTOR sheet). With the hat's 10 k the total is 1.80 k (1.61 mA at 0.4 V). If the ToF breakout adds 2.2 k it becomes 0.99 k (2.93 mA against I2C's 3 mA). | Fit R12/R13 as not-fitted by default. Read the ToF breakout's pull-ups when it is chosen. |
| S12 | R11 trunk IMU | `docs/BOARD-NOTES.md` "What is true about the head control board" says rev B moves "the IMU board ... to its own I²C or UART port". R11 does the opposite without naming the change. | The operator decides. Either R11 adds a port or that state section is updated with the reason. Both stay open until SYNC READ support is known. |
| S13 | R14 FB1 | "PUB FB1 row" is cited as the codec AVDD filter. In PUB, FB1 sits between `+5V` and `Net-(U1-VDD)`, the PAM8406D supply. PUB's codec pins 18, 24 and 25 are on raw `+3V3`. | Mark FB1, C20 and the AVDD_3V3 split as our own practice. Keep them only if 6.3 shows a gain. The 6.3 limit at the switching frequency can now use Pololu's "~700 kHz under heavy loads". |
| S14 | R3 holes against the header | The Radxa record measures its header centre 3.34 mm from the long edge and its holes 3.60 mm in (raster, SD 0.04 mm). Rev B has both at 3.50. That is a 0.26 mm relative shift, against about 0.25 mm of total M2.5 play in 2.7 and 2.8 mm holes. | Measure one real Radxa with calipers (hole centre to pin 1) before ordering. 5 minutes. |
| S15 | through-hole tails | `m12_lens_holder` comes within 3.68 mm of the bottom face over x 20 to 45, y 0 to 25. That zone holds the tails of U1's pins, J2, J3 and J4. The stand-in Radxa slab at 7.31 mm overlaps the lens holder, so Pollen's model is not self-consistent here. | Trim tails to 1.5 mm or less and list the tail length per part. Mark this CANNOT DETERMINE until the real camera and Radxa sit in the head CAD. |
| S16 | R13 clock | Pollen's overlay (`research/raw/deploy_audio_aic3104-i2c3.dts` lines 73-83) makes the CPU bit and frame master and pins its MCLK to 12.288 MHz, while the codec runs from its own 12 MHz Y1. Two free-running clocks slip against each other. SLAS510G allows PLLCLK_IN = BCLK (page 0 register 102). | No copper change. Write it in the software requirements: codec PLL from BCLK, or codec as I2S master. Keep Y1 fitted. |
| S17 | R9 boot | TXEN low at boot enables U3, so any byte on the bus reaches the U-Boot console. The Radxa record quotes: "input on the serial port will interrupt the boot process and the device may fail to boot". | Firmware rule for the trunk IMU board and any bus device: no transmission until polled. Add a boot test with the pack connected. |
| S18 | R5 C1 | "100 uF 25 V polymer" has no part number, so availability, surge rating and case height are CANNOT DETERMINE. | Name a part number with its datasheet, and prefer an aluminium polymer for hot-plug surge. |

---

## Settled: CANNOT DETERMINE items that the repo already answers

| DESIGN.md item | answer | file |
|---|---|---|
| 7.3 RK3566 default pull on GPIO3_C4 | pull-down. The ball is named `GPIO3_C4_d`, the same notation as `GPIO0_D0_u` for the UART pins. It agrees with R2 10 k. | Radxa schematic v1.12 text |
| 7.2 SN74LVC1G125 DBV pin order | 1 /OE, 2 A, 3 GND, 4 Y, 5 VCC. PUB U6 (SN74LVC1G125DBV) has pad 1 on the direction net and pad 2 on the bus node. | PUB board file |
| 7.2 MMBT3906 SOT-23 pin order | 1 B, 2 E, 3 C. PUB Q1 has pad 1 on `Net-(Q1-B)`, pad 2 on `+3V3` and pad 3 on the direction net. | PUB board file |
| 7.2 BMI088 KiCad pads against Bosch Table 14 | PUB uses the same KC footprint name. Pads 3/11 VDD, 7 PS on +3V3, 8 SCL, 9 SDA, 2/4/6 GND, which matches rev A's Table 14 transcription. | PUB board file; rev A `board.py` BMI088 comment |
| 7.2 and 6.1 D30V30F5 dropout and switching frequency | about 320 mV at 2.5 A (graph read, +/-50 mV). VIN needs 5.32 V, so a 6.6 V pack leaves 1.28 V for wire and fuse drop. Switching about 700 kHz. | `ce-workshop/ce-parts/buck-module-d30v30f5/electrical.part.json`; product page |
| header pin functions used by rev B | 1 and 17 `VCC3V3_SYS`; 3/5 I2C3_M0; 7 GPIO3_C4; 8/10 UART2_M0 TX/RX; 12 I2S3_SCLK; 35 LRCK; 38 I2S3_SDI (SoC input, so codec DOUT); 40 I2S3_SDO (codec DIN). All match block list 2.1. | `radxa-zero-3w` `header_40pin`, `buses_the_microduck_uses` |

## Decisions: what survives

| decision | verdict | note |
|---|---|---|
| R1 toolchain | survives | |
| R2 binding | survives with a change | add the strap-derived address check (S1) |
| R3 mechanics | survives with a change | pin map and bottom face stand; socket height refuted (S3); caliper check (S14) |
| R4 no servo current on the hat | survives with a change | return current through J3.3 unsolved (S7) |
| R5 feed | survives | F1 rating and dropout headroom check out; C1 needs a part number (S18) |
| R6 5 V path | refuted | module position collides (S2); lane inside the hole courtyard (S5) |
| R7 3.3 V from pin 1 | survives | |
| R8 TX driver and RX buffer | survives with a change | needs series R and clamp (S4) |
| R9 TX-enable on pin 7 | survives with a change | pin and pull-down confirmed; fit the auto parts, bench test decides (S8, S17) |
| R10 AMP CT headers | survives | still needs calipers and a mating test (7.1). J4 has 13 to 17 mm of room; the mated plug height is in no file |
| R11 BMI088 on I2C3 | refuted | SDO1 strap gives 0x18 (S1); trunk IMU port conflicts with stated state (S12) |
| R12 TLV70018 | survives | |
| R13 12 MHz oscillator | survives | software note (S16) |
| R14 codec supplies | survives with a change | FB1 source misattributed (S13) |
| R15 audio | refuted | driver load 8.7 ohm, 15 mW (S6) |
| R16 ToF connector | refuted as placed | part choice stands; position under the shelf (S9) |
| R17 stackup and plane | survives with a change | J2.2 spokes and the J3.3 path follow S7; riser keep-out follows S5 |
| R18 connector trade | void | S2 forces a new placement, so the trade has to be redone |

## Next action

Fix S1 in the block list (U4.15 to HAT_3V3 through a 0 ohm link). It takes 2 minutes and does
not depend on any other decision. Then ask the operator to choose between S2 options 1 and 2, because
every placement row waits on that choice.
