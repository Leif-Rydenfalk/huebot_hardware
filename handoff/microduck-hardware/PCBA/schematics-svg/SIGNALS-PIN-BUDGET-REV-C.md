# Signals, pin budget and cables — Microduck electronics rev C

2026-09-24 · answers Leif's question of the day, verbatim: *"how will this cable with this amount
of pins from the hat control all of the 16 servos and get the information from them in 50 hz — is
it enough?"* and *"im not sure that this amount of pins is enough"*.

Built on `TWO-BOARDS-REV-C.md` and `CONTROLLER-PARTS-REV-C.md` (foreman/win-f048, same day),
which this file does not modify. Every figure below names the file or the URL it came from.
Arithmetic is reproducible: `scratchpad/cables.py` in this session prints every number in §3 and §7.

---

## 1. The answer in four lines

| question | verdict | the number |
|---|---|---|
| Is 1 data wire enough to drive 16 devices at 50 Hz? | **WORKS** | 301 bytes per tick = 3.81 ms of 20 ms = 19.1 % duty, ceiling 262 Hz, 5.2× margin |
| Is the Radxa's 40-pin header enough for every signal? | **WORKS** | 16 signal pins used of 27 usable, 7 still free with NFC fitted on SPI, 11 free without |
| Is the STM32G0's 20-pin package enough for the trunk board? | **WORKS** | 12 of 20 used, 8 free |
| Are 3 **power** pins enough on the same cable? | **WILL NOT WORK as drawn** | the neck segment carries 6.28 A rated / 12.78 A stall through one 4 A contact = 157 % / 320 % |

So the pin count is not the problem and never was. **Current is.** The fix is in §8: doubled power
contacts on two cables, the head board moved to the front of the head chain, and one PTC per port.

---

## 2. Every signal, both boards

### 2.1 Head board rev C ↔ Radxa Zero 3W

| # | signal | direction | where it goes | pins it costs on the header |
|---|---|---|---|---|
| 1 | servo bus TX | Radxa → 74LVC1G126 → DATA | 15 servos + trunk MCU | 1 |
| 2 | servo bus RX | DATA → 74LVC1G125 → Radxa | same | 1 |
| 3 | TXEN (bus direction) | Radxa → both buffers | — | 1 |
| 4 | I²S BCLK | Radxa → amp + mic | MAX98357A pin 16, mic SCK | 1 |
| 5 | I²S LRCLK | Radxa → amp + mic | MAX98357A pin 14, mic WS | 1 |
| 6 | I²S SDO (playback) | Radxa → amp | MAX98357A pin 1 DIN | 1 |
| 7 | I²S SDI (capture) | mic → Radxa | mic SD | 1 |
| 8 | I²S MCLK | **not needed** | MAX98357A: *"The ICs eliminate the need for the external MCLK signal"* | 0 |
| 9 | amp SD_MODE | Radxa → amp | mute + channel select, MAX98357A pin 4 | 1 |
| 10 | amp GAIN_SLOT | strap | resistor to GND/VDD, MAX98357A pin 2 | 0 |
| 11 | mic L/R select | strap | resistor, fixes which half-frame the mic drives | 0 |
| 12 | I²C3 SDA / SCL | bidirectional | ToF VL53L8CX (and NFC if it goes on I²C) | 2 |
| 13 | ToF INT | ToF → Radxa | data-ready | 1 |
| 14 | ToF LPn / reset | Radxa → ToF | — | 1 |
| 15 | buck power-good | head board → Radxa | D30V30F5 PG | 1 |
| 16 | REC LED | Radxa → LED | PWM-capable pin | 1 |
| 17 | NFC (if kept) | SPI3_M1 + IRQ + VEN, or I²C3 + IRQ + VEN | ST25R3916 or PN7150 | 6 (SPI) or 2 (I²C) |
| 18 | battery sense | **0 pins** | no ADC exists on the 40-pin header; voltage arrives over the bus (servo reg 62, MCU ID 200) | 0 |
| 19 | camera CSI | 22-pin FPC on the Radxa's own connector | IMX219 | 0 |
| 20 | USB | the Radxa's two USB-C ports | host + OTG/power | 0 |
| 21 | debug UART | **shares pins 8/10 with the servo bus** — see §9.1 | U-Boot + login console | 0 extra |
| 22 | 5 V in | head board buck → Radxa | pins 2 and 4 in parallel | 2 |
| 23 | 3.3 V | Radxa → head board logic | pin 17 | 1 |
| 24 | GND | — | 8 header grounds, all bonded | 8 |

### 2.2 Trunk board (STM32G031F6P6)

| signal | pins | note |
|---|---|---|
| servo bus DATA (half-duplex) | 1 | USART2 single-wire on PA2; the G0 USART does half-duplex itself, so rev C drops rev B's external buffer |
| IMU LSM6DSV16X over SPI1 | 4 | NSS / SCK / MISO / MOSI |
| IMU INT1 | 1 | data-ready, so the MCU does not poll |
| battery sense | 1 | divider from VBAT into ADC_IN0 (PA0) — **this is the robot's only real voltage measurement** |
| SWD | 2 | SWDIO/SWCLK, brought to pads |
| NRST | 1 | |
| VDD / VSS | 2 | |
| **total** | **12 of 20** | 8 free for port-fault sense, a status LED or a load-switch enable |

---

## 3. Radxa Zero 3W 40-pin map, as rev C allocates it

Pin → function read off Radxa's own hardware-interface page,
`ce-parts/radxa-zero-3w/iterations/v0.0.1/docs/fetched/docs.radxa.com_zero3_hardware-interface.html`
(CC BY 4.0, fetched 2026-09-02), cross-checked against the Product Brief RAD-DOC-0084 Rev 1.10 §6.1.1
as recorded in `ce-parts/radxa-zero-3w/electrical.host.json` header_40pin (verdict PASS, two
independent vendor pages agree).

| pin | Radxa function | rev C use | pin | Radxa function | rev C use |
|---|---|---|---|---|---|
| 1 | +3.3V | — | 2 | +5.0V | **5 V IN** from the head buck |
| 3 | GPIO1_A0 / I2C3_SDA_M0 | **i2c3 SDA** (ToF) | 4 | +5.0V | **5 V IN** (parallel with 2) |
| 5 | GPIO1_A1 / I2C3_SCL_M0 | **i2c3 SCL** (ToF) | 6 | GND | GND |
| 7 | GPIO3_C4 / PWM14_M0 | **TXEN** (10 k pull-down, §9.1) | 8 | GPIO0_D1 / UART2_TX_M0 | **bus TX** |
| 9 | GND | GND | 10 | GPIO0_D0 / UART2_RX_M0 | **bus RX** |
| 11 | GPIO3_A1 | **ToF INT** | 12 | GPIO3_A3 / I2S3_SCLK_M0 | **I²S BCLK** |
| 13 | GPIO3_A2 / I2S3_MCLK_M0 | free (no MCLK needed) | 14 | GND | GND |
| 15 | GPIO3_B0 | **ToF LPn** | 16 | GPIO3_B1 / UART4_RX_M1 / PWM8_M0 | reserved: bus RX if it moves off the console |
| 17 | +3.3V | **3V3** for the head logic | 18 | GPIO3_B2 / UART4_TX_M1 / PWM9_M0 | reserved: bus TX if it moves |
| 19 | GPIO4_C3 / SPI3_MOSI_M1 | NFC MOSI, else free | 20 | GND | GND |
| 21 | GPIO4_C5 / SPI3_MISO_M1 | NFC MISO, else free | 22 | GPIO3_C1 | **amp SD_MODE** |
| 23 | GPIO4_C2 / SPI3_CLK_M1 | NFC CLK, else free | 24 | GPIO4_C6 / SPI3_CS0_M1 | NFC CS, else free |
| 25 | GND | GND | 26 | **N.C.** | nothing — see §9.2 |
| 27 | GPIO4_B2 / I2C4_SDA_M0 | free (USB2_HOST2_DP option) | 28 | GPIO4_B3 / I2C4_SCL_M0 | free (USB2_HOST2_DM option) |
| 29 | GPIO3_B3 / I2C5_SCL_M0 | free | 30 | GND | GND |
| 31 | GPIO3_B4 / I2C5_SDA_M0 | **NFC IRQ** | 32 | GPIO3_C2 | free |
| 33 | GPIO3_C3 | **NFC VEN** | 34 | GND | GND |
| 35 | GPIO3_A4 / I2S3_LRCK_M0 | **I²S LRCLK** | 36 | GPIO3_A7 | **buck PG** |
| 37 | GPIO1_A4 | **REC LED** | 38 | GPIO3_A6 / I2S3_SDI_M0 | **I²S SDI** (mic) |
| 39 | GND | GND | 40 | GPIO3_A5 / I2S3_SDO_M0 | **I²S SDO** (amp) |

**Budget.** 40 pins − 8 GND − 2 × +5 V − 2 × +3.3 V − 1 N.C. = **27 usable signal pins**.
Rev C without NFC uses 16 (pins 3, 5, 7, 8, 10, 11, 12, 15, 22, 35, 36, 37, 38, 40, plus the two
reserves 16/18 held back). With NFC on SPI it uses 20 and **7 stay free**; with NFC on I²C3 it uses
18 and **11 stay free**. Verdict **WORKS**, with room.

Two pins deliberately left alone: **3 and 5 carry the board's own I²C pull-ups** (Radxa's wiki tip,
verbatim: *"Pin 3, Pin 5, Pin 27, and Pin 28 add extra pull-up resistors for I2C device power supply,
so they work abnormally when used as GPIOs"*) — so they are I²C or nothing, and rev B's R12/R13
10 k pull-ups sit in parallel with them and should come off the BOM.

---

## 4. STM32G031F6P6 TSSOP-20 map

Pinout from ST DS12992 Rev 4 Figure 5, as already transcribed in
`electronics/imu-to-dxl/board.py:186-200` (with alternate functions from Table 13 of the same sheet).

| pin | port | rev C use | pin | port | rev C use |
|---|---|---|---|---|---|
| 1 | PB7/PB8 | free (port-fault sense) | 20 | PB3…PB6 | free (status LED) |
| 2 | PB9/PC14 | free | 19 | PA15/PA14-BOOT0 | **SWCLK** |
| 3 | PC15 | free | 18 | PA13 | **SWDIO** |
| 4 | VDD/VDDA | **3V3** | 17 | PA12[PA10] | free |
| 5 | VSS/VSSA | **GND** | 16 | PA11[PA9] | free |
| 6 | PF2-NRST | **NRST** | 15 | PB0/PB1/PB2/PA8 | free (load-switch EN) |
| 7 | PA0 | **VBAT sense, ADC_IN0** | 14 | PA7 | **SPI1_MOSI** → IMU |
| 8 | PA1 | **IMU INT1** | 13 | PA6 | **SPI1_MISO** → IMU |
| 9 | PA2 | **USART2 half-duplex = the bus** | 12 | PA5 | **SPI1_SCK** → IMU |
| 10 | PA3 | free (USART2_RX, unused in half-duplex) | 11 | PA4 | **SPI1_NSS** → IMU |

**12 of 20 used, 8 free.** Verdict **WORKS**.

---

## 5. Is the DATA question closed? Yes.

Reused verbatim from this session's `inv[key=bus-50hz]` computation, which is the first time anyone
here did the arithmetic (the electronics validation pass never computed a byte budget):

- 1 Mbps, 8N1 ⇒ **10.0 µs per byte**, 2000 bytes fit in a 20 ms tick.
- One SYNC WRITE 0x83 of 15 goal positions = **53 B = 530 µs**.
- One SYNC READ 0x82 of all 16 devices, 8-byte block at address 56 (position, velocity, load,
  voltage, temperature) = 24 B request + 16 × 14 B replies = **248 B = 2480 µs**.
- Plus 50 µs per-device turnaround ⇒ **301 B, 3810 µs of 20000 µs = 19.1 % duty, 262 Hz ceiling.**

Even the pessimistic variants stay clear: reading current too (413 B, 203 Hz); no SYNC READ at all,
16 individual READs (4850 µs, 206 Hz); 100 µs turnaround (4610 µs, 217 Hz).

The only way to break 50 Hz on data is USB latency, and only on the FE-URT-1 bring-up path (FTDI's
default 16 ms latency timer × 16 individual reads = 256 ms per tick = 3.9 Hz, fatal). The production
path is the native UART through the head board's buffers and has no USB stack.

**Three settings make this true and all three are free:** keep baud at the factory 1 Mbps (reg 6 = 0),
set status return level (reg 8) = 0 so sync-writes draw no replies, and read the 8-byte block at
address 56 rather than Pollen's 12 bytes at 124.

---

## 6. Connector list

Ratings are the vendor's own, fetched 2026-09-24. **TE's own product page for 292133-3 prints
"4" amps per contact** — a third to double what the earlier ampacity pass assumed ("a 2-3 A per-circuit
class of connector"), and it changes the branch arithmetic in §7.

| family | pitch | rated current | wire range | source |
|---|---|---|---|---|
| **TE AMP CT 292133** | 2.00 mm | **4 A**, 125 V | see §10 open item 3 | te.com/usa-en/product-292133-3.html |
| JST PH | 2.00 mm | 2 A AC/DC (AWG #24), 100 V | #32–#24 | jst-mfg.com detail_e.php?series=199 |
| JST XH | 2.50 mm | 3 A AC/DC (AWG #22), 250 V | #30–#22 | …?series=277 |
| JST VH | 3.96 mm | 10 A (AWG #16), 7 A shrouded (#18), 250 V | #22–#16 | …?series=262 |
| JST SH | 1.00 mm | 1 A AC/DC (AWG #28), 50 V | #32–#28 | …?series=231 |
| JST ZH | 1.50 mm | 1 A AC/DC (AWG #26), 50 V | #32–#26 | …?series=287 |

### Head board rev C

| ref | connector | positions | carries | max current (rated case) |
|---|---|---|---|---|
| J1 | 2×20 socket, 2.54 mm | 40 | the whole header, §3 | 5 V at 2.0 A over pins 2+4 |
| J2 | TE 292133-6 | **6** | neck cable in: VBAT ×2, GND ×2, DATA, spare | 6.28 A over 2 contacts = 3.14 A each, **79 %** |
| J3 | TE 292133-3 | 3 | head sub-branch A → id30, id31, id32 | 2.70 A, **68 %** |
| J4 | TE 292133-3 | 3 | head sub-branch B → id33, id34 | 1.80 A, **45 %** |
| J5 | JST SH BM06B-SRSS-TB | **6** (was 4) | ToF: GND, 3V3, SDA, SCL, INT, LPn | < 40 mA |
| J6 | JST PH-2 | 2 | speaker, 8 Ω | 0.46 A rms, 0.65 A peak, **33 %** |
| J7 | TE 292133-3 | 3 | bench / bring-up bus tap | bus only |

J5 grows from rev B's 4-pin to 6-pin because the ToF needs INT and LPn as well as I²C.

### Trunk board

| ref | connector | positions | carries | rated | PTC |
|---|---|---|---|---|---|
| BT1/2 | spring contacts | 2 | NP-F550 in | 15.28 A theoretical (§7) | — |
| J1 | TE 292133-6 | 6 | neck → head board | 6.28 A | 2920L600/16GR, hold 6 A |
| J2 | TE 292133-5 | **5** | left leg chain, doubled power (§8) | 4.50 A | 2920L600/16GR, hold 6 A |
| J3 | TE 292133-5 | 5 | right leg chain, doubled power | 4.50 A | 2920L600/16GR, hold 6 A |
| J4 | TE 292133-3 | 3 | bench port | bus only | 1812L300 |
| — | 4 pads | — | SWD | — | — |

---

## 7. Cable list, with the current in each case

Per-servo current at 7.4 V from `ce-parts/feetech-hd-1910-c001/electrical.part.json` current_cases:
idle 0.02 A, no-load 0.21 A, rated 0.90 A, stall nominal 2.00 A × 1.10 tolerance = **2.20 A**.
Radxa at 5 V / 2 A (Product Brief §5.1) through a 90 % buck = **1.50 A** at bus voltage.
MAX98357A driving 1.7 W into 8 Ω at 92 % = **0.28 A** at bus voltage.

| branch | devices | idle | no-load | **rated** | stall |
|---|---|---|---|---|---|
| neck, whole head | 5 servos + Radxa + amp | 1.88 A | 2.83 A | **6.28 A** | 12.78 A |
| head sub-branch A | id30, id31, id32 | 0.06 | 0.63 | **2.70** | 6.60 |
| head sub-branch B | id33, id34 | 0.04 | 0.42 | **1.80** | 4.40 |
| head electronics only | Radxa + amp | 1.78 | 1.78 | **1.78** | 1.78 |
| leg, 5-servo chain, first segment | id20…24 or id10…14 | 0.10 | 1.05 | **4.50** | 11.00 |
| leg, second segment onwards | 4 servos | 0.08 | 0.84 | **3.60** | 8.80 |
| trunk total | everything | 2.08 | 4.93 | **15.28** | 34.78 |

### Cables

| cable | conductors | gauge | length | current it must carry | verdict |
|---|---|---|---|---|---|
| **neck** | 6: VBAT ×2, GND ×2, DATA, spare | 22 AWG power, 26 AWG signal | 200 mm | 3.14 A per power conductor | **WORKS** — 22 AWG chassis rating 7 A; drop 0.067 V, 0.42 W total |
| **leg first lead** (trunk → first servo) | 5 at the trunk end, 3 at the servo end | 22 AWG power | ~90 mm | 2.25 A per power conductor | **WORKS** |
| **servo-to-servo lead** | 3 | stock Feetech lead | 40–170 mm | ≤ 3.60 A | **CANNOT DETERMINE** — the lead's conductor gauge has never been measured (§10) |
| **head sub-branch leads** | 3 | stock | ≤ 169 mm (head_yaw needs 169, stock is 150) | ≤ 2.70 A | **WORKS** on a 4 A contact, but the 150 mm stock lead is 19 mm short |
| **ToF** | 6 | 28 AWG | ~80 mm | < 40 mA | **WORKS** |
| **speaker** | 2 | 26 AWG | ~60 mm | 0.65 A peak | **WORKS** |

Wire ampacity and resistance: powerstream.com/Wire_Size.htm, "Maximum amps for chassis wiring"
16 A / 11 A / 7 A / 3.5 A / 2.2 A and "Ohms per 1000 ft." 6.385 / 10.15 / 16.14 / 25.67 / 40.81 for
AWG 18 / 20 / 22 / 24 / 26.

**Voltage drop is not the binding constraint, heat is.** At 6.28 A over a 400 mm loop even 26 AWG
drops only 0.336 V, well inside the 1.10 V budget (pack empty 6.6 V, D30V30F5 needs 4.5 V in, 1.0 V
margin) — but it dissipates 2.11 W inside a 25 mm neck and exceeds 26 AWG's 2.2 A chassis rating by
three times. What sizes the neck wire is the ampacity of each conductor and the per-contact rating
of the housing, not the drop.

---

## 8. What to change, and why each change is the smallest one that works

### 8.1 Put the head board FIRST in the head chain, not last

Rev C as drawn chains `trunk → id30 → id31 → id32 → id33 → id34 → head board`. That means the
Radxa's whole 1.78 A flows through five servo bodies and ten of their sockets, and the trunk→id30
segment carries 6.28 A. Reversed — `trunk → head board → {A: id30,31,32} + {B: id33,34}` — the same
6.28 A arrives on a doubled 6-pin connector and no servo's internal link ever sees more than 2.70 A.

Cost: one extra 3-pin socket on the head board. It removes the worst unknown in the design (the
through-current rating of the servo's own daisy-chain link, which no Feetech document states).

### 8.2 Double the power contacts on the neck and on the leg's first lead

One TE 292133 contact is 4 A. The neck needs 6.28 A and a leg's first segment needs 4.50 A. Two
contacts per rail gives 8 A: neck 79 % loaded, legs 56 %. Only the *first* lead of each leg needs
this — segment two carries 3.60 A and every segment after that is lower, so the stock 3-pin leads
are fine from the second servo on. That is **one custom 5-pin-to-3-pin lead per leg**, not a second
cable through the hip bay (which the mechanical census says has 0.00–0.50 mm of plug clearance at
six seats already).

### 8.3 Number of bus branches (ports) and their fuses

Four ports on the trunk board: neck, left leg, right leg, bench. Two sub-branch ports on the head
board. PTCs as listed in §6.

Say it plainly: a PTC is slow and coarse and **cannot give selectivity here**. A short on a head
servo lead will trip the 6 A neck PTC and take the Radxa down with it. The 2920L600 also puts
20 mΩ in the neck path = 0.126 V and 0.79 W at the rated case. If Joey wants the brain to survive a
servo short, the answer is an eFuse with a defined trip on the head feed plus ~470 µF of bulk on the
5 V rail to ride out the transient, not a bigger PTC. That is a decision, flagged, not a finding.

---

## 9. Four things found while doing this that nobody had written down

### 9.1 The servo bus shares its pins with the U-Boot console — and Radxa says don't

Radxa's own hardware-interface page, verbatim: *"The debug serial port of ZERO 3 uses UART2_M0
(40-pin GPIO Pin 8: TX, Pin 10: RX), with a default baud rate of 1500000n8"* and *"UART2_M0 is not
recommended for use as a normal UART … UART2_M0 is also the default U-Boot console. If you enable
UART2_M0 as a normal serial port through the rsetup overlay, input on the serial port will interrupt
the boot process and the device may fail to boot."*

Two consequences, both real:

1. **Boot console output at 1.5 Mbps lands on the servo bus** unless TXEN holds the driver off.
   Fix: a hard 10 k pull-down on TXEN (header pin 7) so the 74LVC1G126 is disabled at reset, before
   any GPIO is configured. Costs one resistor.
2. **Servo traffic can stop the boot.** Any byte the bus puts on RX during U-Boot is console input.
   Fix A (Radxa's own): update the bootloader through rsetup, set `prompt` and `timeout` to 0 in
   `/etc/default/u-boot`, run `u-boot-update`, and mask `serial-getty@ttyS2`. Fix B (cleaner but
   unverified): move the bus to **UART4_M1, header pin 18 TX / pin 16 RX**, and leave 8/10 as the
   console — pins already reserved for it in §3. Whether Armbian's rk3568 overlay set ships a
   `uart4-m1` overlay is not checked; that is one `ls /boot/dtb/rockchip/overlay/` on a real board.

Pollen ran the bus on /dev/ttyS2 and shipped, so fix A demonstrably works. It is still the single
most likely bring-up failure and belongs in the build book, not in someone's memory.

### 9.2 Header pin 26 is N.C. on this board

Radxa's table prints `GND | 25 | 26 | NC`. On a Raspberry Pi that pin is GPIO7/CE1. Any Pi HAT or
Pi example that uses pin 26 does nothing here. Rev B never touched it, so nothing is broken — it is
a trap for whoever adapts a Pi design.

### 9.3 There is no ADC on the 40-pin header

`SARADC_IN5` appears only in Radxa's "GPIO voltage" table with no pin number; none of the 40 pins
carries an ADC function. **The robot cannot measure its own battery from the Radxa.** Rev C already
has the right answer without knowing it: the STM32G0's PA0 reads a divider off VBAT and serves it
over the bus as ID 200, and the servos report input voltage at register 62. Nothing to add, but
the trunk MCU's ADC is now load-bearing rather than optional.

### 9.4 The microphone is the most expensive chip on the head board

JLCPCB parts API, fetched 2026-09-24:

| part | LCSC | stock | $ @1 |
|---|---|---|---|
| MAX98357AETE+T (I²S amp) | C910544 | 28 173 | 1.3141 |
| **ICS-43434 (I²S mic)** | C5656610 | 3 144 | **4.2265** |
| STM32G031F6P6 | C529333 | 1 511 | 3.2438 |
| TE 292133-3 (3-pin, 4 A) | C590678 | 19 239 | 0.0704 |
| JST B6B-XH-A(LF)(SN) | C144397 | 39 717 | 0.0910 |
| 2920L600/16GR PTC, hold 6 A | C20627124 | 11 381 | 0.1749 |
| 1812L300/16V PTC, hold 3 A | C49318466 | 923 | 0.0845 |

The mic costs 3.2× the amplifier. On the pin budget every I²S MEMS mic is identical — VDD, GND, SCK,
WS, SD, L/R — so this is a pure price choice, not a design one. The Knowles **SPH0645LM4H-B** is the
documented alternative (datasheet fetched: bottom port, 3.50 × 2.65 × 0.98 mm, 600 µA typ, SEL pin
decides which half-frame it drives, 2.048–4.096 MHz clock ⇒ 32–64 kHz sample rates) but LCSC has 1
in stock at $3.18. Worth a Huaqiangbei counter walk before the BOM is frozen — SEG is downstairs.

---

## 10. What is still CANNOT DETERMINE

1. **The HD-1910's lead conductor gauge.** Unmeasured. It bounds every `servo-to-servo lead` row in
   §7. Needs a servo in hand; the 15 are pre-ordered and not made yet.
2. **Whether Feetech's "AMP2.0-3P" is a genuine TE AMP CT.** The 4 A figure is TE's, for TE's part.
   A clone housing may be 2 A. Physical mate is already recorded as unverified in
   `ce-parts/feetech-hd-1910-c001/electrical.part.json` (`physical_mate_verified: false`).
3. **The TE 292133 crimp's wire range.** The §7 cable table assumes 22 AWG fits. TE's drawing
   settles it; not fetched.
4. **The through-current rating of a servo's internal daisy-chain link.** No Feetech document states
   it. §8.1 makes it not matter above 2.70 A, which is why §8.1 is the recommendation.
5. **The Radxa's own 3.3 V rail budget.** Nothing fetched states how much a HAT may draw from
   header pin 17. If it is small, the head board needs its own 3.3 V LDO off the 5 V rail.
6. **The NP-F550's maximum continuous discharge.** Neither fetched vendor page states it
   (`ce-parts/np-f550/electrical.part.json` unknowns). The 15.28 A "everything at rated" row in §7 is
   ~5.9 C from a 2600 mAh pack and probably trips the pack's own protection before any PTC moves —
   which is a safety net, not a design.

**One question to send Feetech with the servo order** closes items 1, 2 and 4 at once:
*what is the conductor gauge of the supplied lead, what is the per-circuit current rating of the
AMP2.0-3P housing you fit, and what current may pass through the servo's internal link between its
two sockets?*

---

## 11. Diagram

```
                NP-F550 2S, 6.6-8.4 V
                        |
        ┌───────────────┴─────────────────────┐
        │ TRUNK BOARD                         │
        │  spring contacts                    │
        │  LSM6DSV16X + STM32G031F6P6 (ID 200)│
        │  PA0 = the only battery measurement │
        │                                     │
        │  J1 [6] PTC 6 A ──► neck            │
        │  J2 [5] PTC 6 A ──► left leg        │
        │  J3 [5] PTC 6 A ──► right leg       │
        │  J4 [3] bench                       │
        └───┬──────────┬──────────────┬───────┘
            │          │              │
   6 cond   │   5→3    │      5→3     │
   2xVBAT   │  doubled │     doubled  │
   2xGND    │   power  │      power   │
   DATA     │          │              │
   spare    │          ▼              ▼
            │      id20─21─22─23─24  id10─11─12─13─14
            │      4.50 A on segment 1, 0.90 A on segment 5
            ▼
   ┌─────────────────────────────────────┐
   │ HEAD BOARD rev C  (FIRST in the      │   6.28 A rated
   │ chain, §8.1)                         │   3.14 A per contact
   │   D30V30F5 5 V buck ──► Radxa pins 2,4│
   │   74LVC1G125/126 ──► bus, TXEN pin 7 │
   │   MAX98357A ──► speaker  (I²S 4 wires)│
   │   I²S mic   ◄── same 4 wires          │
   │   J5 [6] ──► ToF  (I²C + INT + LPn)  │
   │                                       │
   │   J3 [3] ──► id30 ─ id31 ─ id32  2.70 A
   │   J4 [3] ──► id33 ─ id34         1.80 A
   └───────────────┬───────────────────────┘
                   │ 40-pin header: 16 signals used, 11 free
                   ▼
            Radxa Zero 3W  ──22-pin CSI──► IMX219
                           ──USB-C──────► host / power
```

One DATA wire, 16 devices, 3.81 ms of every 20 ms tick. Two cables of six and five conductors where
there used to be one of three, because 6.28 A does not go through a 4 A contact.
