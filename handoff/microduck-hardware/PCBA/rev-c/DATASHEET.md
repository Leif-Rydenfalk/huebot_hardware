# Microduck electronics rev C — datasheet

`foreman/win-3f6c` · 2026-09-24 · `ce-designs/microduck/electronics/rev-c/`

The reference sheet for the two custom boards, the bus they share and the battery that feeds
them. Status, decisions and what blocks an order are in **[STATUS.md](STATUS.md)**.

Every number here names the file, the datasheet section or the URL it came from. Stock and price
were fetched from LCSC through the JLCPCB SMT parts API
(`POST https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList`)
on 2026-09-24. **A blank is a blank, never a plausible default.**

---

## 1. Board summary

| | head board rev C | trunk board |
|---|---|---|
| job | sits on the Radxa, makes 5 V, buffers the bus, drives audio, hosts the ToF | battery in, protection, IMU, bus slave ID 200, three servo ports |
| outline | **65.0 × 30.0 mm** (gerber job file says 65.1 × 30.1 including the cut) | **not drawn**; derived floor ≈ 45.8 × 25 mm |
| layers | **4** | 2 is probably enough; 4 if it shares the head panel |
| thickness / copper | 1.6 mm, 1 oz outer, 0.5 oz inner | same |
| finish | **ENIG** (leadless parts at 0.5 mm pitch) | ENIG (LGA-14 IMU) |
| mask / silk | green / white; **all 56 references must carry a designator** (37 have none in rev B) | green / white |
| mounting | 4 × M2.5 (Ø2.7), corner radius 3.5 mm | open |
| populated height | 12.68 mm measured on rev B | open |
| fit in the printed head | rev C 65 × 30 fits Pollen's HAT slot; 4.2536 mm³ interference with the top shell at 0°, 0.1452 mm³ at 180° | trunk cavity 37.5 cm³, largest free cube 12 mm |
| min track / space used | 0.15 / 0.15 mm (JLCPCB allows 0.09 / 0.09 on multilayer) | — |
| smallest via | 0.300 mm hole in a 0.600 mm pad = **0.150 mm ring**, 148 hits — exactly JLCPCB's absolute minimum; widen the pad to 0.65 mm | — |
| status | **not drawn** (`robot-hat-revc/` does not exist; `robot-hat-revb/` is the fork source) | **not drawn** (`imu-to-dxl/board.py` is the fork source) |

---

## 2. Absolute maximum and recommended ratings

Exceeding an absolute maximum damages something. Recommended is where the design is meant to live.

| rail / port | absolute max | recommended | source |
|---|---|---|---|
| VBAT (pack) | **8.4 V** — set by the servo, not by us | 6.6 – 8.4 V | HD-1910 spec §5-1 p.2/7, "Working Voltage Range 4V-8.4V"; `ce-parts/feetech-hd-1910-c001` |
| VBAT reverse | 0 V (blocked by Q1/Q2) | — | AON6407, −30 V Vds |
| +5V (Radxa) | 5.5 V | 5.0 V ±5 % | Radxa Product Brief RAD-DOC-0084 §5.1 |
| +3V3 (trunk logic) | 3.6 V | 3.3 V, **load capped at 40 mA** | LP2985A thermal, §6.4 |
| Servo bus DATA | −0.5 to +3.6 V at the buffers | 3.3 V logic, 1 Mbps | SN74LVC1G125/126, 1.65–5.5 V |
| Servo bus current, one AMP 2.0-3P contact | **4 A** | ≤ 3.2 A (80 %) | te.com product page, 292133-3, fetched 2026-09-24 |
| Head branch A / B | 4 A per contact | 2.70 A / 1.80 A rated | §5.2 |
| Neck, per power contact (doubled) | 4 A | 3.14 A (79 %) | §5.2 |
| Ambient | −30 … +85 °C at the connectors, −40 … +85 °C for most actives | room temperature at TroubleMaker | part rows in §7 |
| Q1+Q2 continuous | 24 A device, **~10 A thermal** in this layout | ≤ 4.3 A | 2 × 10 mΩ, 2.00 W at 10 A = 100–160 °C rise |

**Two ratings with no headroom, say them out loud:**

- The servo's 8.4 V maximum is the *same number* as a fully charged 2S pack. A 2S protection IC
  typically cuts overcharge at 4.25–4.35 V/cell = 8.5–8.7 V, so a charger can legitimately leave a
  pack above the servo's limit. **Meter a freshly charged pack before the first power-up.** If it
  reads above 8.4 V the fix is a series Schottky (SS34, C8678, $0.0348, 4.6 M in stock) costing
  ~0.4 V, not a TVS.
- D1 (SMBJ8.5A) is a spike clamp. Vrwm 8.5 V, Vbr min 9.44 V, clamping 15.3 V at 41.7 A. It
  conducts nothing at 8.4 V and clamps far above the servo's limit. **It does not regulate
  anything.** Keep it for inductive kick from back-driven servos and for ESD.

---

## 3. Pinouts

### 3.1 Radxa Zero 3W 40-pin header, as rev C allocates it

Functions read off Radxa's own hardware-interface page
(`ce-parts/radxa-zero-3w/.../docs.radxa.com_zero3_hardware-interface.html`, CC BY 4.0, fetched
2026-09-02), cross-checked against Product Brief RAD-DOC-0084 Rev 1.10 §6.1.1 in
`ce-parts/radxa-zero-3w/electrical.host.json` (verdict PASS, two independent vendor pages agree).

| pin | Radxa function | rev C use | pin | Radxa function | rev C use |
|---|---|---|---|---|---|
| 1 | +3.3V | — | 2 | +5.0V | **5 V IN** from the head converter |
| 3 | GPIO1_A0 / I2C3_SDA_M0 | **I2C3 SDA** (ToF) | 4 | +5.0V | **5 V IN** (parallel with 2) |
| 5 | GPIO1_A1 / I2C3_SCL_M0 | **I2C3 SCL** (ToF) | 6 | GND | GND |
| 7 | GPIO3_C4 / PWM14_M0 | **TXEN** — 10 k pull-down, §4.3 | 8 | GPIO0_D1 / UART2_TX_M0 | **bus TX** |
| 9 | GND | GND | 10 | GPIO0_D0 / UART2_RX_M0 | **bus RX** |
| 11 | GPIO3_A1 | **ToF INT** | 12 | GPIO3_A3 / I2S3_SCLK_M0 | **I2S BCLK** |
| 13 | GPIO3_A2 / I2S3_MCLK_M0 | free — no MCLK needed | 14 | GND | GND |
| 15 | GPIO3_B0 | **ToF LPn** | 16 | GPIO3_B1 / UART4_RX_M1 | reserved: bus RX if it moves off the console |
| 17 | +3.3V | **3V3** for the head logic | 18 | GPIO3_B2 / UART4_TX_M1 | reserved: bus TX if it moves |
| 19 | GPIO4_C3 / SPI3_MOSI_M1 | NFC MOSI, else free | 20 | GND | GND |
| 21 | GPIO4_C5 / SPI3_MISO_M1 | NFC MISO, else free | 22 | GPIO3_C1 | **amp SD_MODE** |
| 23 | GPIO4_C2 / SPI3_CLK_M1 | NFC CLK, else free | 24 | GPIO4_C6 / SPI3_CS0_M1 | NFC CS, else free |
| 25 | GND | GND | 26 | **N.C.** | nothing — see the note |
| 27 | GPIO4_B2 / I2C4_SDA_M0 | free | 28 | GPIO4_B3 / I2C4_SCL_M0 | free |
| 29 | GPIO3_B3 / I2C5_SCL_M0 | free | 30 | GND | GND |
| 31 | GPIO3_B4 / I2C5_SDA_M0 | NFC IRQ, else free | 32 | GPIO3_C2 | free |
| 33 | GPIO3_C3 | NFC VEN, else free | 34 | GND | GND |
| 35 | GPIO3_A4 / I2S3_LRCK_M0 | **I2S LRCLK** | 36 | GPIO3_A7 | **converter power-good** |
| 37 | GPIO1_A4 | **REC LED** | 38 | GPIO3_A6 / I2S3_SDI_M0 | **I2S SDI** (mic) |
| 39 | GND | GND | 40 | GPIO3_A5 / I2S3_SDO_M0 | **I2S SDO** (amp) |

**Budget:** 40 − 8 GND − 2 × +5 V − 2 × +3.3 V − 1 N.C. = **27 usable signal pins**. Rev C without
NFC uses **16** (pins 3, 5, 7, 8, 10, 11, 12, 15, 22, 35, 36, 37, 38, 40, plus 16 and 18 held in
reserve). With NFC on SPI, 20 used and 7 free; with NFC on I2C3, 18 used and 11 free.

Three traps on this header:

- **Pins 3 and 5 carry the board's own I2C pull-ups.** Radxa's wiki, verbatim: *"Pin 3, Pin 5,
  Pin 27, and Pin 28 add extra pull-up resistors for I2C device power supply, so they work
  abnormally when used as GPIOs."* They are I2C or nothing, and rev B's R12/R13 10 k pull-ups sit
  in parallel with them — take them off the BOM.
- **Pin 26 is N.C. on this board.** On a Raspberry Pi it is GPIO7/CE1. Any Pi HAT or Pi example
  that uses pin 26 does nothing here.
- **There is no ADC on the header.** `SARADC_IN5` appears only in Radxa's "GPIO voltage" table
  with no pin number. The robot cannot measure its own battery from the Radxa; the trunk MCU's
  PA0 does it and serves it over the bus as ID 200.

### 3.2 STM32G031F6P6, TSSOP-20 (trunk board)

Pinout from ST DS12992 Rev 4 Figure 5 as transcribed in `../imu-to-dxl/board.py:186-200`;
alternate functions from Table 13 of the same sheet.

| pin | port | rev C use | pin | port | rev C use |
|---|---|---|---|---|---|
| 1 | PB7/PB8 | free (port-fault sense) | 20 | PB3…PB6 | free (status LED) |
| 2 | PB9/PC14 | free | 19 | PA15/PA14-BOOT0 | **SWCLK** |
| 3 | PC15 | free | 18 | PA13 | **SWDIO** |
| 4 | VDD/VDDA | **+3V3** | 17 | PA12[PA10] | free |
| 5 | VSS/VSSA | **GND** | 16 | PA11[PA9] | free |
| 6 | PF2-NRST | **NRST** | 15 | PB0/PB1/PB2/PA8 | free (load-switch EN) |
| 7 | PA0 | **VBAT sense, ADC_IN0** | 14 | PA7 | **SPI1_MOSI** → IMU |
| 8 | PA1 | **IMU INT1** | 13 | PA6 | **SPI1_MISO** → IMU |
| 9 | PA2 | **USART2 half-duplex = the servo bus** | 12 | PA5 | **SPI1_SCK** → IMU |
| 10 | PA3 | free (USART2_RX, unused in half duplex) | 11 | PA4 | **SPI1_NSS** → IMU |

**12 of 20 used, 8 free.**

### 3.3 Connectors — head board rev C

| ref | connector | pos | carries | worst case | % of rating |
|---|---|---|---|---|---|
| J1 | 2×20 socket, 2.54 mm, 8.5 mm body | 40 | the whole header | 5 V at 2.0 A over pins 2+4 | 2.5 A/pin rating |
| J2 | TE 292133-6 | **6** | neck cable in: VBAT ×2, GND ×2, DATA, spare | 6.28 A rated over 2 contacts = 3.14 A each | **79 %** |
| J3 | TE 292133-3 | 3 | head branch A → id30, id31, id32 | 2.70 A | 68 % |
| J4 | TE 292133-3 | 3 | head branch B → id33, id34 | 1.80 A | 45 % |
| J5 | JST SH BM06B-SRSS-TB | **6** | ToF: GND, 3V3, SDA, SCL, INT, LPn | < 40 mA | — |
| J6 | JST PH-2 | 2 | speaker, 8 Ω | 0.46 A rms, 0.65 A peak | 33 % |
| J7 | TE 292133-3 | 3 | bench / bring-up tap | bus only | — |

J5 grows from rev B's 4-pin because the ToF needs INT and LPn as well as I2C.

### 3.4 Connectors — trunk board

| ref | connector | pos | carries | rated current | protection |
|---|---|---|---|---|---|
| BT1/2 | NP-F550 spring contacts (**no LCSC line, pitch unmeasured**) | 2 | pack in | 15.28 A theoretical all-rated | F1 10 A main fuse |
| J1 | TE 292133-6 | 6 | neck → head board, power doubled | 6.28 A | PTC, harness only |
| J2 | TE 292133-5 | 5 | left leg chain, power doubled | 4.50 A | PTC, harness only |
| J3 | TE 292133-5 | 5 | right leg chain, power doubled | 4.50 A | PTC, harness only |
| J4 | TE 292133-3 | 3 | bench port | bus only | PTC |
| — | 4 pads | — | SWD | — | — |

### 3.5 Neck cable, conductor by conductor

| # | signal | gauge | carries | worst case | rating | verdict |
|---|---|---|---|---|---|---|
| 1 | VBAT | 22 AWG | half the head feed | 3.14 A rated / 6.39 A stall | 7 A chassis, 4 A contact | WORKS 79 % |
| 2 | VBAT | 22 AWG | half the head feed | 3.14 A rated / 6.39 A stall | 7 A chassis, 4 A contact | WORKS 79 % |
| 3 | GND | 22 AWG | half the return | 3.14 A rated / 6.39 A stall | 7 A chassis, 4 A contact | WORKS 79 % |
| 4 | GND | 22 AWG | half the return | 3.14 A rated / 6.39 A stall | 7 A chassis, 4 A contact | WORKS 79 % |
| 5 | DATA | 26 AWG | half duplex, 1 Mbps, 16 devices | < 40 mA | 2.2 A chassis | WORKS |
| 6 | spare | 26 AWG | unassigned | 0 A | 2.2 A chassis | held back on purpose |

Length 200 mm, straight through 1-to-1, must survive 340° of neck yaw. Wire ampacity and
resistance from powerstream.com/Wire_Size.htm ("Maximum amps for chassis wiring" 7 A for 22 AWG,
2.2 A for 26 AWG; "Ohms per 1000 ft." 16.14 / 40.81).

### 3.6 All the other cables

| cable | conductors | gauge | length | current | verdict |
|---|---|---|---|---|---|
| leg first lead (trunk → first servo) | 5 at the trunk end, 3 at the servo end | 22 AWG power | ~90 mm | 2.25 A per power conductor | WORKS |
| servo-to-servo lead | 3 | stock Feetech | 40–170 mm | ≤ 3.60 A | **CANNOT DETERMINE** — the lead's gauge has never been measured |
| head branch leads | 3 | stock | ≤ 169 mm | ≤ 2.70 A | WORKS on a 4 A contact, but `head_yaw` needs 169 mm and stock is 150 mm |
| ToF | 6 | 28 AWG | ~80 mm | < 40 mA | WORKS |
| speaker | 2 | 26 AWG | ~60 mm | 0.65 A peak | WORKS |
| camera CSI | 22-pin FPC | — | — | — | WORKS, own connector |

---

## 4. Bus protocol and timing

### 4.1 Settings

| setting | value | register | why |
|---|---|---|---|
| protocol | Feetech SCS/STS | — | the HD-1910's own; **`robotd` speaks Dynamixel 2.0 today and must be ported** |
| baud | **1 000 000** (factory default) | 6 = 0 | 10.0 µs per byte, 8N1 |
| status return level | **0** | 8 | so sync writes draw no replies |
| read block | 8 bytes at address **56** | — | position, velocity, load, voltage, temperature in one read; Pollen read 12 bytes at 124 |
| torque limit | set it | 48 | the real branch protection (§5.4) |
| current readback | optional, +112 B/tick | 69 | still 203 Hz ceiling with it |
| IDs | 10–14 right leg, 20–24 left leg, 30–34 head, **200 = trunk MCU** | 5 | — |
| direction | TXEN on header pin 7, 10 k pull-down, or Feetech's auto-direction circuit | — | §4.3 |
| host port | `/dev/ttyS2` (UART2_M0), native — **never the FE-URT-1 in the robot** | — | §4.4 |

### 4.2 Per-tick budget at 50 Hz

| step | packet | bytes | µs |
|---|---|---|---|
| 1 | SYNC WRITE `0x83`, 15 goal positions | 53 | 530 |
| 2 | SYNC READ `0x82` of 16 devices, 8 B block at 56: 24 B out + 16 × 14 B back | 248 | 2 480 |
| 3 | 16 × 50 µs turnaround | — | 800 |
| | **total** | **301** | **3 810 of 20 000 = 19.1 %** |

| variant | bytes | µs | ceiling |
|---|---|---|---|
| as above | 301 | 3 810 | **262 Hz** |
| + current register (69) | 413 | 4 930 | 203 Hz |
| no SYNC READ, 16 individual reads | — | 4 850 | 206 Hz |
| 100 µs turnaround | — | 4 610 | 217 Hz |
| **through the FE-URT-1 (FTDI 16 ms latency timer × 16 reads)** | — | 256 000 | **3.9 Hz — fatal** |

### 4.3 Electrical layer

| item | value | why |
|---|---|---|
| driver | SN74LVC1G126 (OE active high), 32 mA, 3.7 ns at 3.3 V/15 pF | drives DATA when TXEN is high |
| receiver | SN74LVC1G125 (OE active low) | listens when TXEN is low |
| series resistor R6 | **33 Ω** — rev B ships 0 Ω | at 0 Ω the sim reads 63.3 mA of contention against the '126's 50 mA absolute max, −1.65 V undershoot at the far servo against −0.5 V, and three threshold crossings on a falling edge. 33 Ω → 38.7 mA, −0.105 V, one crossing. 100 Ω and 150 Ω fail at the heavy end. |
| TXEN default | **10 k pull-down on header pin 7** | the driver must be disabled at reset, before any GPIO is configured, or the U-Boot console at 1.5 Mbps lands on the servo bus |
| auto-direction alternative | MMBT3906 + 1 k + 10 k + 20 k, Feetech's own circuit from the HD-1910 spec p.7/7 | needed if no GPIO drives TXEN. Our SPICE deck says the passive rise is 609.8 ns against a 250 ns target — **Joey's question A2** |
| bus length | ~1.15 m branched, 15 taps | the reason A2 is a real question |

### 4.4 The boot conflict

Radxa, verbatim: *"The debug serial port of ZERO 3 uses UART2_M0 (40-pin GPIO Pin 8: TX, Pin 10:
RX), with a default baud rate of 1500000n8"* and *"UART2_M0 is not recommended for use as a normal
UART … If you enable UART2_M0 as a normal serial port through the rsetup overlay, input on the
serial port will interrupt the boot process and the device may fail to boot."*

Fix A (Radxa's own, and Pollen shipped on it): update the bootloader through `rsetup`, set
`prompt` and `timeout` to 0 in `/etc/default/u-boot`, run `u-boot-update`, mask
`serial-getty@ttyS2`.
Fix B (cleaner, unverified): move the bus to UART4_M1 on header pins 18 (TX) and 16 (RX), which
§3.1 already reserves. Whether Armbian's rk3568 overlay set ships a `uart4-m1` overlay is one
`ls /boot/dtb/rockchip/overlay/` on a real board.

---

## 5. Power budget

### 5.1 Per-servo current, Feetech HD-1910-C001

Spec sheet §5-4 / 5-6 / 5-7 / 5-9 p.2/7, recorded in
`ce-parts/feetech-hd-1910-c001/electrical.part.json` `current_cases`. The 7.4 V column is the
sheet's; the others are scaled and labelled as such.

| case | 6.6 V | **7.4 V (spec)** | 8.4 V (extrapolated) |
|---|---|---|---|
| idle | 0.020 A | **0.020 A** | 0.020 A |
| no-load max | 0.187 A | **0.210 A** | 0.238 A |
| rated | 0.803 A | **0.900 A** | 1.022 A |
| stall | 1.784 A | **2.000 A** | 2.270 A |
| stall × 1.10 tolerance | — | **2.200 A** | — |

### 5.2 Branch currents

Radxa at 5 V / 2 A through a 90 % converter = 1.50 A at bus voltage; the MAX98357A driving 1.7 W
into 8 Ω at 92 % = 0.28 A. Head electronics together = **1.78 A**.

| branch | devices | idle | no-load | **rated** | stall |
|---|---|---|---|---|---|
| neck / whole head | 5 servos + Radxa + amp | 1.88 A | 2.83 A | **6.28 A** | 12.78 A |
| head branch A | id30, id31, id32 | 0.06 | 0.63 | **2.70** | 6.60 |
| head branch B | id33, id34 | 0.04 | 0.42 | **1.80** | 4.40 |
| head electronics only | Radxa + amp | 1.78 | 1.78 | **1.78** | 1.78 |
| leg, first segment | id20…24 or id10…14 | 0.10 | 1.05 | **4.50** | 11.00 |
| leg, second segment on | 4 servos | 0.08 | 0.84 | **3.60** | 8.80 |
| **whole robot** | everything | 2.08 | 4.93 | **15.28** | 34.78 |

### 5.3 Runtime

| | value |
|---|---|
| pack energy | 18.7 Wh (Duracell DR5 page, "Watt Hours 18.7") |
| walking draw | 2.5 A servos + 1.8 A Radxa = 4.3 A at 7.4 V = **31.8 W** |
| **runtime** | **35 minutes** |
| Pollen's published claim | "~1 h" = 18.7 W = 2.53 A — consistent with servos alone, no room for the computer |

### 5.4 Fall behaviour (a stalled servo = 3.70 Ω, from `../robot-hat-revb/sim/spice-servo-power.py`)

| servos stalled | rail V, pack 0.12 Ω | pack current | rail V, pack 0.25 Ω | pack current | plain 5 V buck | buck-boost |
|---|---|---|---|---|---|---|
| 1 | 7.17 V | 1.9 A | 6.93 V | 1.9 A | yes | yes |
| 2 | 6.95 V | 3.8 A | 6.52 V | 3.5 A | yes | yes |
| 3 | 6.74 V | 5.5 A | 6.15 V | 5.0 A | yes | yes |
| 5 | 6.37 V | 8.6 A | 5.53 V | 7.5 A | marginal | yes |
| 10 | 5.59 V | 15.1 A | 4.42 V | 11.9 A | **no** | yes |
| 15 | 4.98 V | 20.2 A | 3.68 V | 14.9 A | **no** | marginal |

At 10–15 stalled, the pack current (11.9–20.2 A) is at or above the pack's own protection trip,
and that trip is unpublished. No capacitor on our board helps: 2200 µF buys 3.92 ms and a
fall-stall lasts 100 ms and up. The answer is a firmware torque limit plus a read-only rootfs on
the Radxa, so a hard cut costs a reboot and not the SD card.

### 5.5 Sizing arithmetic

| question | computation | answer |
|---|---|---|
| Hold-up C for 12 W, buck-boost down to 2.5 V | C = 2·P·t/(V1²−V2²), 7.0 → 2.5 V | 1 123 µF per 2 ms; 11 228 µF per 20 ms; **112 mF per 200 ms — abandon hold-up** |
| Hold-up C with a plain buck (7.0 → 5.5 V) | same | 2 560 µF per 2 ms — 2.3× worse |
| What 2200 µF actually buys | t = C(V1²−V2²)/2P | **3.92 ms** |
| Hot-plug into 470 µF on 100 nH | Z = √(L/C) = 14.6 mΩ | Ipk 576 A undamped, Vpk 16.8 V — **soft-start required** |
| Soft-start inrush | I = C·dV/dt, 8.4 V / 10 ms = 840 V/s | 0.39 A, 16.6 mJ in the FET |
| Q1+Q2 dissipation, 2 × 10 mΩ | I²R | 0.135 W @2.6 A (7–11 °C); **0.370 W @4.3 A** (18–30 °C); 2.00 W @10 A (100–160 °C) |
| LDO 8.4 → 3.3 V, θja 230 °C/W | (8.4−3.3)·I·θja | 6 °C @5 mA; 23 °C @20 mA; 47 °C @40 mA; 176 °C @150 mA — **cap +3V3 at 40 mA** |
| ADC divider 100 k / 47 k | 8.4 × 47/147 | 2.686 V @8.4 V, 2.366 V @7.4 V, 2.110 V @6.6 V; 57 µA; Zth 32 kΩ; **2.52 mV/LSB** |
| Star trace width, 2 oz outer, ΔT 20 °C (IPC-2221) | — | 0.45 mm @3 A; 0.91 mm @5 A; 2.36 mm @10 A; 5.31 mm @18 A |

---

## 6. Key parameters of every active part

| part | supply | current | interface | key rating | datasheet |
|---|---|---|---|---|---|
| MAX98357AETE+T | 2.5–5.5 V | 2.4 mA quiescent, 92 % eff. | I2S in (BCLK/LRCLK/DIN); no I2C, channel set by a resistor on SD_MODE | 3.2 W into 4 Ω, filterless class D, −40…+85 °C | `lcsc_datasheet_2201242100_…MAX98357AETE-T_C910544.pdf` |
| ICS-43434 | 1.65–3.63 V | 550 µA | I2S out, 24-bit; L/R pin picks the slot; no address | −26 dBFS, 64 dB SNR, 3.5 × 2.65 × 0.98 mm, **bottom port** | `2312010321_TDK-InvenSense-ICS-43434_C5656610.pdf` |
| STM32G031F6P6 | 1.7–3.6 V | — | USART2 single-wire half duplex on PA2; SPI1 on PA4–PA7; SWD PA13/PA14 | 64 MHz M0+, 32 KB flash, 8 KB RAM, **18 I/O**, 12-bit ADC | `…STM32G031F6P6_C529333.pdf` |
| LSM6DSV16XTR | 1.71–3.6 V | 2.6 µA low power, 0.65 mA high perf. (DS13510 Tab. 4) | SPI **or** I2C; `imu-to-dxl/board.py` wires SPI1 | ±16 g, ±4000 dps, LGA-14 2.5 × 3 mm | `2309061516_…LSM6DSV16XTR_C5267406.pdf` |
| LP2985A-33DBVR | up to **16 V** in, 3.3 V out | 150 mA max, 850 µA quiescent | enable, OCP, OTP | 575 mV dropout at 150 mA, Tj to +125 °C | `…LP2985A-33DBVR_C89826.pdf` |
| SN74LVC1G126DBVR | 1.65–5.5 V | 10 µA | tri-state buffer, OE **active high** | 32 mA drive, 3.7 ns at 3.3 V/15 pF | `…SN74LVC1G126DBVR_C7834.pdf` |
| SN74LVC1G125DBVR | 1.65–5.5 V | 10 µA | tri-state buffer, OE **active low** | 32 mA drive, 3.7 ns | `…SN74LVC1G125DBVR_C23654.pdf` |
| TPS63070RNMR | **2.0–16 V** in | 2 A out, 3.6 A switch limit | buck-boost, automatic transition | 2.5–9 V out, 95 % | ti.com product page, fetched 2026-09-24 |
| TPS62933DRLR | **3.8–30 V** in | 3 A, 12 µA quiescent | adjustable 0.8–22 V, 2.2 MHz | SOT-583, Tj to +150 °C | `2302220500_…TPS62933DRLR_C3200405.pdf` |
| SY8205FCC | **4.5–30 V** in | 5 A, 200 µA quiescent | adjustable, 500 kHz, internal FETs | SOIC-8-EP, −40…+85 °C | JLCPCB parts API parametrics, C111875 |
| AON6407 | −30 V Vds | −24 A, ~10 mΩ | P-channel, PDFN-8 5.8 × 4.9 | Vgs ±20 V, so no gate clamp is needed at 8.4 V | JLCPCB parts API, C13899 |
| SMBJ8.5A | — | 41.7 A at 10/1000 µs | TVS, DO-214AA | Vrwm 8.5 V, Vbr min 9.44 V, Vclamp 15.3 V | JLCPCB parts API, C294862 |
| 1812L400/12GR | 12 V max | **4 A hold, 7 A trip**, 25 mΩ | PTC | 1812, −40…+85 °C, 4 s trip | JLCPCB parts API, C7542976 |
| TE 292133-3 / -5 / -6 | 125 V | **4 A per contact** | 2.00 mm pitch, through hole | −30…+105 °C, brass / PA66 | `2302011530_TE-Connectivity-292133-3_C590678.pdf` |
| 2.54-2×20P socket | — | **2.5 A per contact** | 40P female, 8.5 mm body | −55…+105 °C, gold, square hole | JLCPCB parts API, C5124634 |
| VL53L8CXV0GC/1 (off-board) | — | low-power mode, INT out | I2C, 8×8 zones | LGA-16 | st.com/resource/en/datasheet/vl53l8cx.pdf |

Connector family ratings for comparison (vendor's own, fetched 2026-09-24): TE AMP CT 292133
2.00 mm **4 A**; JST PH 2.00 mm 2 A (AWG #24); JST XH 2.50 mm 3 A (#22); JST VH 3.96 mm 10 A
(#16); JST SH 1.00 mm 1 A (#28); JST ZH 1.50 mm 1 A (#26).

---

## 7. BOM

### 7.1 Head board rev C

Price at 10 pieces unless the column says otherwise. `base` = a JLCPCB basic part (no extra
feeder charge).

| ref | part | LCSC | pkg | lib | stock | $ @1 | $ @10 | qty | line |
|---|---|---|---|---|---|---|---|---|---|
| U1 | SY8205FCC buck | C111875 | SOIC-8-EP | ext | 22 852 | 0.3477 | 0.3477 | 1 | 0.35 |
| U1 alt | TPS62933DRLR buck, 3.8–30 V | C3200405 | SOT-583 | ext | 41 022 | 0.5036 | 0.5036 | 1 | 0.50 |
| U1 alt | TPS63070RNMR buck-boost, 2.0–16 V | C109322 | VQFN-15-HR | ext | 26 284 | 1.3044 | 0.8577 | 1 | 0.86 |
| U1 rev B | Pololu D30V30F5 module | — | TH module | — | — | 29.95 | 29.95 | 1 | **29.95** |
| U2 | SN74LVC1G126DBVR | C7834 | SOT-23-5 | ext | 72 005 | 0.0748 | 0.0748 | 1 | 0.07 |
| U3 | SN74LVC1G125DBVR | C23654 | SOT-23-5 | ext | 106 889 | 0.0980 | 0.0980 | 1 | 0.10 |
| U4 | MAX98357AETE+T I2S amp | C910544 | TQFN-16-EP 3×3 | ext | 28 173 | 1.3141 | 1.1501 | 1 | 1.15 |
| U5 | ICS-43434 I2S mic | C5656610 | LGA-6 3.5×2.7 | ext | 3 146 | 4.2265 | 3.7019 | 1 | **3.70** |
| L1 | FNR6028S1R5MT 1.5 µH, 6.6 A (buck-boost only) | C168024 | SMD 6×6 | ext | 1 608 | 0.0678 | 0.0541 | 1 | 0.05 |
| D1 | BZT52C5V1S-7-F 5V1 zener | C151348 | SOD-323 | ext | 71 567 | — | 0.0351 | 1 | 0.04 |
| Q1 | MMBT3906 (auto-direction) | C727128 | SOT-23 | ext | 398 609 | — | 0.0083 | 1 | 0.01 |
| F1 | 1812L400/12GR PTC 4 A, 12 V | C7542976 | 1812 | ext | 3 698 | — | 0.1063 | 1 | 0.11 |
| C | 100 nF 50 V X7R | C307331 | 0402 | **base** | 11 915 251 | — | 0.0087 | 11 | 0.10 |
| C | 1 µF 25 V X5R | C52923 | 0402 | **base** | 6 726 838 | — | 0.0099 | 4 | 0.04 |
| C | 10 µF 25 V X5R | C77090 | 1206 | ext | 20 595 | — | 0.1658 | 1 | 0.17 |
| C | 10 µF 25 V X5R | C15850 | 0805 | **base** | 5 663 826 | — | 0.0788 | 1 | 0.08 |
| C1 | 100 µF 25 V polymer | **open** | 7343-31 | — | — | — | — | 1 | — |
| R | 10 k | C25744 | 0402 | **base** | 24 134 711 | — | 0.0034 | 5 | 0.02 |
| R | 20 k | C25765 | 0402 | **base** | 1 341 136 | — | 0.0022 | 1 | 0.00 |
| R | 0 Ω | C17168 | 0402 | **base** | 10 491 999 | — | 0.0025 | 3 | 0.01 |
| R | 2.2 k | C25879 | 0402 | **base** | 1 207 571 | — | 0.0053 | 1 | 0.01 |
| R6 | **33 Ω** bus series | C25105 | 0402 | **base** | 1 598 301 | — | 0.0035 | 1 | 0.00 |
| R8, R9 | 12 Ω | C17445 | 0805 | ext | 57 698 | — | 0.0041 | 2 | 0.01 |
| J1 | 2.54 2×20P female socket, 2.5 A/pin | C5124634 | TH P=2.54 | ext | 10 788 | — | 0.3276 | 1 | 0.33 |
| J2 | TE 292133-6, 6P (neck, doubled power) | — (family C590678) | TH P=2.0 | ext | — | — | — | 1 | — |
| J3, J4, J7 | TE 292133-3, 3P, 4 A | C590678 | TH P=2.0 | ext | 19 239 | — | 0.0704 | 3 | 0.21 |
| J5 | JST BM06B-SRSS-TB, ToF | C160390 (4P shown) | SMD P=1.0 | ext | 58 437 | — | 0.2528 | 1 | 0.25 |
| J6 | JST B2B-PH-K-S-GW, 2P speaker | C5251182 | TH P=2.0 | ext | 37 131 | — | 0.1419 | 1 | 0.14 |
| | **head subtotal, SY8205, no polymer cap** | | | | | | | | **$6.82** |
| | **head subtotal keeping the Pololu module** | | | | | | | | $36.42 |

**Deleted from rev B:** TLV320AIC3104 codec (C181753), TLV70018 1.8 V LDO, 12 MHz oscillator (Y1),
BMI088 IMU (C194919), battery wire pads J2, R12/R13 10 k I2C pull-ups (the Radxa has its own),
FB1 ferrite (C76884 is rated 300 mA — 5× under a 3.2 W amplifier's peak).

### 7.2 Trunk board

| ref | part | LCSC | pkg | lib | stock | $ @1 | $ @10 | qty | line |
|---|---|---|---|---|---|---|---|---|---|
| U1 | LSM6DSV16XTR IMU | C5267406 | LGA-14 2.5×3 | ext | 6 679 | 3.4793 | 3.0327 | 1 | 3.03 |
| U2 | STM32G031F6P6 | C529333 | TSSOP-20 | ext | 1 511 | 3.2438 | 2.8540 | 1 | 2.85 |
| U2 alt | STM32G030F6P6 (**check USART2 AF on PA2 first**) | C724040 | TSSOP-20 | ext | 11 770 | — | 1.2394 | 1 | 1.24 |
| U3 | LP2985A-33DBVR LDO | C89826 | SOT-23-5 | ext | 27 664 | 0.3145 | 0.3145 | 1 | 0.31 |
| Q1, Q2 | AON6407 P-ch, back-to-back | C13899 | PDFN-8 5.8×4.9 | ext | 8 763 | 0.7651 | 0.4597 | 2 | 0.92 |
| Q alt | AOD4185 (DPAK, 14 mΩ) | C400894 | TO-252 | ext | 69 239 | 0.3850 | 0.2242 | 2 | 0.45 |
| SW1 | SS-12D00-G3 slide switch (84 µA only) | C22355741 | plugin 3P | ext | 9 538 | 0.0589 | 0.0369 | 1 | 0.04 |
| F1 | Littelfuse 0154010.DR 10 A fuse + holder | C206921 | SMD 9.7×5 | ext | 2 341 | 2.7598 | 1.8372 | 1 | **1.84** |
| D1 | SMBJ8.5A TVS | C294862 | DO-214AA | ext | 1 568 | 0.0610 | 0.0488 | 1 | 0.05 |
| C1 | 470 µF 16 V polymer | C19270649 | D6.3×12 | ext | 3 805 | 0.1591 | 0.1248 | 1 | 0.12 |
| C2, C3 | 22 µF 25 V X7R | C52306 | 1210 | ext | 305 825 | 0.3049 | 0.2102 | 2 | 0.42 |
| F2–F4 | 1812L400/12GR PTC per port | C7542976 | 1812 | ext | 3 698 | — | 0.1063 | 3 | 0.32 |
| F_head | SMD1812P300TF/16 PTC 3 A, 16 V (head converter feed) | C702820 | 1812 | ext | 9 221 | 0.1964 | 0.1522 | 1 | 0.15 |
| J1 | TE 292133-6, neck | — (family C590678) | TH P=2.0 | ext | — | — | — | 1 | — |
| J2, J3 | TE 292133-5, legs | — (family C590678) | TH P=2.0 | ext | — | — | — | 2 | — |
| J4 | TE 292133-3, bench | C590678 | TH P=2.0 | ext | 19 239 | — | 0.0704 | 1 | 0.07 |
| R1, R2 | 100 k / 47 k ADC divider | C25803 / C25819 class | 0402 | base | — | — | 0.0034 | 2 | 0.01 |
| R | 100 k gate pull | C25803 class | 0402 | base | — | — | 0.0034 | 1 | 0.00 |
| C | 100 nF | C307331 | 0402 | **base** | 11 915 251 | — | 0.0087 | 5 | 0.04 |
| C | 1 µF (LDO in) | C52923 | 0402 | **base** | 6 726 838 | — | 0.0099 | 1 | 0.01 |
| C | 10 µF (LDO out) | C15850 | 0805 | **base** | 5 663 826 | — | 0.0788 | 1 | 0.08 |
| BT1/2 | NP-F550 spring contacts | **no LCSC line exists** | — | — | — | — | — | 2–3 | — |
| | **trunk subtotal, without battery contacts and the TE 5/6-pin housings** | | | | | | | | **$6.86** |
| | **both boards, one robot** | | | | | | | | **$13.68** |

### 7.3 Off-board electrical parts

Radxa Zero 3W (4 GB / 32 GB) · 15 × Feetech HD-1910-C001 · 2 × NP-F550 2S 2600 mAh and a dual
charger · IMX219 camera with M12 lens and a 22-pin CSI ribbon · VL53L8CX ToF breakout · 2 W 8 Ω
speaker · Bluetooth gamepad · USB-C cable · servo extension leads (AMP 2.0 3-pin) · Feetech
FE-URT-1 USB adapter (**bench tool only, never in the robot**).

### 7.4 What could not be priced

| item | reason |
|---|---|
| Bare boards, 5 pcs | JLCPCB publishes no price API (four endpoint shapes returned 404; the quote page is a JS app with no price route). Only the 4-layer area rate is published: **$70.6/m²**, so 5 head boards is $0.69 of area and 5 trunk boards $0.40. The real number is the order minimum + ENIG + shipping, and it appears after a gerber upload. |
| ENIG surcharge | $0.8992/m² per 1 % of area above 30 %; at full coverage on 0.00975 m² that is **$0.61** for five head boards. |
| Stencil | Only the extras are published: electro-polishing $7.25, cutting $1 per 5×5 cm sheet / $2 per 10×10 cm, panelisation $4.20 per extra design, apertures $1.50 per 1000 spots above 5000. |
| NP-F550 spring contacts | No catalogue line exists and the pitch has never been measured on a pack. |
| TE 292133-5 and -6 housings | The 3-pin (C590678) is priced; the 5- and 6-pin members of the same family were not fetched. |

---

## 8. Mechanical notes

| item | measurement | source |
|---|---|---|
| Head board outline | 65.0 × 30.0 mm, 1.6 mm, corner radius 3.5 mm, 4 × M2.5 (Ø2.7) | `robot-hat-revb/out/fab/*-job.gbrjob`, `ORDER-NOTES.txt` |
| Populated height | 12.68 mm (rev B) | works-and-fits pass, 2026-09-24 |
| Head shell interference | 4.2536 mm³ at 0°, 0.1452 mm³ at 180° | same |
| Radxa mount pattern | 57.84 × 22.87 mm, on the face part | same |
| Trunk cavity | 37.5 cm³ free; **largest free cube 12 mm** | same |
| Leg connector bays | **0.00–0.50 mm** plug clearance at six seats | same |
| `head_yaw` lead | needs **169 mm**; stock lead is 150 mm | same |
| Neck | **no cable feature of any kind** — nothing routes or retains the 6-way cable | same |
| Mic port | the ICS-43434 is bottom-ported and **no mic hole exists** in any measured head interface | `TWO-BOARDS-REV-C.md` open check 3 |
| IMU site the policy expects | (−21, 0, 105.3) in the trunk | `SPEC.md` §5 |

The 12 mm free cube is why the trunk board is long and thin rather than square, and the
0.00–0.50 mm connector bays are why the fix in STATUS.md §4 doubles contacts inside the existing
cable rather than adding a second cable through the hip.

---

## 9. Verification status of this sheet

| claim class | status |
|---|---|
| Header pin functions | PASS — two independent Radxa documents agree |
| Bus byte budget | computed today from packet sizes; no bus has ever been run |
| Servo currents | the spec sheet's own rows; no servo has been metered |
| Fall voltages | simulated (`spice-servo-power.py`); the pack's internal resistance is assumed, not measured |
| Stock and price | fetched 2026-09-24, valid that day |
| Connector ratings | vendor pages, fetched 2026-09-24 |
| Board outlines | head: measured from released gerbers. Trunk: **not drawn** |
| Anything about the HD-1910's plug or lead | **CANNOT DETERMINE** — no servo exists yet |

Nothing in this folder has been sent to a fab and nothing has been bought.
