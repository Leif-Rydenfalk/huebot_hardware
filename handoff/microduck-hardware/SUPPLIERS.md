---
author: foreman/microduck.supply
written: 2026-11-07 CST
goal: lead-11070840-1127 (Leif 15:39 CST: "a link to send to him and other engineers to instantly get quotes from all suppliers we have and a registry for it ... with a list of all the supplliers and parts with images and data with templaes for quotas in exaclty the formats they want")
for: engineers at TroubleMaker and Tesla, Leif
---

# Huebot parts: every supplier, every price, and how to ask for a quote

Version 1: the Huebot parts with the real quotes we hold today. It's the first page of the parts and supplier registry; other products follow on the same pattern. Prices come from mails, invoices and listings on file, and the date and source are on every row. **Q** = written quote to us, **P** = paid, **L** = public list price, **E** = estimate.

To ask for a quote, copy the template under the part and send it through the contact channel in that row. Each template is in the format that supplier has asked for before. Messages to suppliers go out in Leif's voice: questions only, with no payment, quantity or date promised.

## Summary

| part | per robot | best price we hold | from | at |
|---|---:|---|---|---|
| [Bus servo HD-1910-C001](#1-bus-servo-feetech-hd-1910-c001) | 15 | USD 10.22 (Q), CNY 45 listed | Feetech | 150k |
| [Bearings MR1622-ZZ + 10×15×3](#2-bearings) | 11 + 2 | USD 0.35 / 0.12 (Q) | Zoty | 33k / 9k |
| [Screw bag](#3-screw-bag) | 1 | price pending | Kojo | - |
| [UNO Q hat PCBA rev F](#4-uno-q-hat-pcba-rev-f) | 1 | USD 42.90 at 5 (Q) | JLCPCB | 5 |
| [ToF VL53L8CX](#5-tof-vl53l8cx) | 1 | USD 4.80 reel (L), 6.15 (Q) | ST/Future, LCSC | 3.6k / 10k |
| [Camera IMX219 + M12](#6-camera-imx219--m12-lens) | 1 | USD 9.00 (Q), CNY 30.5 listed | Huiber / HBV | 5-15k |
| [Cable set](#7-cable-set-and-servo-leads) | 1 | USD 3.80 (Q) | Hooha | 1k |
| [2S1P 18650 pack](#8-battery-2s1p-18650) | 1 | USD 5.21 (Q) | CM Batteries | 10k |
| [Speaker + mic](#9-speaker-and-mic) | 1 + 1 | USD 0.035 mic (Q) | qq 2719301425 / Jiachuan | 2k |
| [Arduino UNO Q 2 GB](#10-arduino-uno-q-2-gb) | 1 (assembled) | USD 48.00 at 1k (L) | Onlinecomponents | 1k |
| [Printed set](#11-printed-set-36-parts) | 1 | USD 24.00 (Q) | Quixotic Quest | 5k |
| [Box](#12-box) | 1 | USD 0.39 (Q) | Packshion | 5k |

Full cost and price by volume: [COST-AND-PRICE.md](COST-AND-PRICE.md). Parts for 100 kits: [orders/PARTS-100-KITS-2026-11-07.md](orders/PARTS-100-KITS-2026-11-07.md).

---

## 1. Bus servo Feetech HD-1910-C001

34 × 20 × 23 mm, 21 g, 25T spline, TTL half duplex 1 Mbit, 12-bit magnetic encoder. Sheet: 15 kg·cm and 2.0 A stall at 7.4 V. Measured by DSServo on 26 Oct: 7.5 kg·cm real, 2.4 A stall.

| supplier | kind | price | MOQ / lead | contact | record |
|---|---|---|---|---|---|
| Feetech (Shenzhen Feite Model), Rose Li | Q | CNY 84 at 75 (PI W0021); USD 10.90 / 10.53 / 10.22 at 15k / 75k / 150k | stock ~1-2 days after payment; 3,000 a day from Dec | roseli@feetechrc.com.cn, WeChat 18420235102 | PI W0021 4 Nov (unpaid); quotes 13 + 15 Oct; refused a price match to USD 9.00 (23 Oct). **Pay only to the company account** (BOC 东门支行) |
| Feetech's own 1688 shop | L | CNY 45 | 7-day presale (15-17 Oct) | [1688 offer 1090857748997](http://detail.1688.com/offer/1090857748997.html) | 2 bought for a bench test ([test](docs/SERVO-1688-BENCH-TEST-2026-11-07.md)); is it the same part? asked |
| DSServo, Yunie (ASM28 clone) | Q | USD 8.17 / 8.04 / 7.88 at 15k / 75k / 150k ex VAT; sample CNY 62 | 15 days | dsservo_yunie@126.com | PI HY017. **On hold (Leif 23 Oct): 4 A stall** |
| Hiwonder (幻尔), HTS-20L | L | CNY 22 (other size) | - | [1688 offer 617286724420](http://detail.1688.com/offer/617286724420.html) | not asked |

**Feetech template** (they answer tiers by part number; they want the quantity and where it ships):
> Hi Rose, could you quote the HD-1910-C001 at [Q1] / [Q2] / [Q3] pieces, shipped to Shenzhen, with lead time for each? Please also say if IDs 1-15 can be set per set of 15. /Leif

## 2. Bearings

MR1622-ZZ 16 × 22 × 4 mm, 11 per robot. Ankle 10 × 15 × **3** mm ZZ, 2 per robot (not MR6700, which is 4 mm wide).

| supplier | kind | price | MOQ / lead | contact | record |
|---|---|---|---|---|---|
| Dongguan Zoty Bearing, Rita Leung | Q | MR1622-ZZ USD 0.38 at 7.5k, 0.35 at 33k; MR6700-ZZ 0.125 at 2k, 0.12 at 9k | 10-15 days, partial shipments | sales02@zotybearing.com, +86 158 9962 9554 | samples arrived 28 Oct and checked OK, **USD 15 owed** (PI ZTR202610231) |
| Fuzhou FreeRun, Lucy | Q | MR1622ZZ USD 0.48 / 0.45 / 0.42 at 1k / 5k / 50k | 15-20 days | (mail uid 2434) | 16 Oct |
| ZMS, Emily | Q | MR1622-ZZ CNY 3.685-4.51 incl. VAT | 30-70 days | (mail) | 23 Oct |

**Zoty template** (size, seal, material, quantity tiers):
> Hi Rita, could you quote [size] ZZ, chrome steel, at [Q1] and [Q2] pieces, with lead time? /Leif

## 3. Screw bag

One bag per robot: 116 M2×5 pan PH0 black (head ≤ Ø3.8), 11 M2×8 PH0, 4 M2.5×6 PH1, 3 M2×6+5 F-M brass standoffs, 3 nylon washers 2.2×5×1.0, PH0 + PH1 driver.

| supplier | kind | price | contact | record |
|---|---|---|---|---|
| Beijing KOJO (Kojo Fastening), Gary Zhu | - | bag price asked 1 Nov (100 / 500 / 1,000 / 10,000) | WeChat zjl, jiali.zhu@kojofastening.com | 5 drawings approved 1 Nov ([docs/suppliers/kojo-2026-10-30](docs/suppliers/kojo-2026-10-30/REVIEW.md)); terms 50/50 T/T |
| Taobao / Tmall | P | USD 0.55 a set (older, smaller bag) | - | paid small lot |

**Kojo template** (they work from their own drawings; name the drawing and the bag):
> Hi Gary, could you quote the bag on your 5 drawings (116 M2×5, 11 M2×8, 4 M2.5×6, 3 standoffs, 3 washers, 1 driver) at [Q1] / [Q2] bags? /Leif

## 4. UNO Q hat PCBA rev F

4 layers, both sides, two 2x30 1.27 mm board-to-board headers to the UNO Q (C191721). Design: walking-robot-kit `foreman/devkit-pcb` b870092, BOM `build-book/hat-revF/unoq_hat-bom.csv`.

| supplier | kind | price | lead | contact | record |
|---|---|---|---|---|---|
| JLCPCB | Q | 5 assembled USD 214.49 incl. shipping (42.90 each) | 3-4 days + shipping | jlcpcb.com, Leif's account; support@jlcpcb.com | bare boards W2026101916538830 paid; volume quote not asked yet |
| szlcsc.com (parts, for hand build at 405) | Q | 5 sets ≈ USD 64 (22 Oct cart) | next day in Shenzhen | Leif's account (sign-in by WeChat QR) | 10 sets: [orders/szlcsc-hat-revF-x10-2026-11-07](orders/szlcsc-hat-revF-x10-2026-11-07/README.md) |
| PCBWay, Gloria / Bittele, Deepa | - | no price yet | - | mail | want Gerber, BOM, pick-and-place |

**PCBA template** (every PCBA house asks for the same three files):
> Hi, could you quote this 4-layer board assembled on both sides at [Q1] / [Q2] / [Q3], panelised? Gerber, BOM and CPL are attached; DNP parts stay unfitted. Please list the unit price and the one-off costs (stencil, setup, fixture) separately. /Leif

## 5. ToF VL53L8CX

On our carrier board rev A (JLC PCBA), or Pololu 3419.

| supplier | kind | price | contact | record |
|---|---|---|---|---|
| LCSC, Marian | Q | USD 7.44 at 1k, 6.15 at 10k (valid to 27 Oct) | LCSC | renew |
| ST via Future Electronics | L | USD 4.80 at a 3,600 reel | - | search snippet |
| element14 China | L | CNY 43.29 at 500 | - | - |
| JLCPCB PCBA (our carrier) | P | 2 assembled USD 78.64 | Leif's account | held in batch W2026102422472609 |
| Pololu 3419 | L | USD 24.95 at 1, 19.43 at 100 | - | - |

## 6. Camera IMX219 + M12 lens

Raspberry Pi v2 board format, 15-pin 1.0 mm FFC socket, plus the FFC 22p 0.5 mm → 15p 1.0 mm (Pi 5 camera cable).

| supplier | kind | price | contact | record |
|---|---|---|---|---|
| Huiber Vision (HBV), Joanna Liu | Q | Pi v2 board USD 10.00 at 1k, 9.00 at 5-15k; samples USD 12 | mail, Longhua Shenzhen | bare FPC module USD 6.00 at 1k |
| HBV 1688 shop | L | CNY 30.5 | [1688 offer 595063981954](http://detail.1688.com/offer/595063981954.html) | - |
| Dechuangxin (德创信) | L | CNY 31.8 | [1688 offer 647747783610](http://detail.1688.com/offer/647747783610.html) | - |
| CK Vision, Frank (FK-011) | Q | ~USD 9.80; under 9 at 5-10k | mail | drawing on file; 20-25 working days |
| Waveshare IMX219-D160 | L | USD 9.79 at 10, 9.63 at 50 | - | - |

**Camera template:**
> Hi, we need the IMX219 module in the Raspberry Pi v2 board format with an M12 lens mount and a 15-pin 1.0 mm FFC socket. What is the price at [Q1] / [Q2] / [Q3]? /Leif

## 7. Cable set and servo leads

**Lengths changed 8 Nov** (dev-1 wiring validation, VALIDATION-REPORT.md §4: the leads through the neck need a service loop while walking). Order lengths now: servo leads (HD-1910 AMP2.0 plug → genuine JST PHR-3) leg chain L **290**, leg chain R **300**, neck pitch chain **320**, head yaw **250**, head roll 95, jaw 65 mm; 2S pack in **350**; trunk IMU SH4 **220**; ToF SH6 **110**; touch pad SH2 **90**; mic 80; speaker 150; camera FFC 125 mm; XT30 F-F lead with a KCD1-101 rocker in +. Use these in every harness quote. **Don't order 5 sets until robot #1 confirms them** with the head held at its corner poses.

| supplier | kind | price | contact | record |
|---|---|---|---|---|
| Hooha Harness (Dongguan), Deco Yiu | Q | USD 25 a sample set; 5.62 / 4.40 / 3.80 at 100 / 500 / 1k, EXW | deco@hoohawirecable.com, WeChat/WhatsApp +86 135 3274 7009 | 2 sample sets at 405, **USD 50 owed** (invoice 4 Nov); still quoted with the dropped foot leads |
| Huamao, Linda | Q | SH6 + SH4 + 2 × SH2 + PH2 USD 0.85 / 0.81 / 0.765 at 1k / 5k / 10k, EXW | mail | no XT30 lead, no FFC |
| Kaweei, Peter Kim | Q | 15 servo leads USD 1.62 a set at 1k | mail | KW20261015-AAA |

**Harness template** (Hooha wants a drawing, both ends named, and whether Chinese alternatives to JST are OK):
> Hi Deco, could you quote this set at [Q1] / [Q2] sets: [lead list with length, wire gauge, connector at each end]? Genuine JST on the ends that mate with JST sockets; same-fit alternatives are fine elsewhere. /Leif

## 8. Battery 2S1P 18650

Must fit 20.6 × 38.4 × 71 mm with the wrap, XT30 male on the 20.6 × 38.4 end, BMS ≥ 15 A continuous / 30 A peak. **No batteries ship to the US** (Leif 26 Oct).

| supplier | kind | price | contact | record |
|---|---|---|---|---|
| CM Batteries, Cherry | Q | EVE 25P USD 5.61 / 5.33 / 5.21 at 1k / 5k / 10k; Samsung 25R 6.59 / 6.15 / 5.93 | cherry@cmbatteries.com | 25-30 working days, 50/50 T/T |
| Ufine, Clara | Q | Tenpower 30PG USD 8.50 at 5, 7.20 at 1k, 6.90 at 5k | clara@ufinebattery.com, WhatsApp +86 190 2149 4352 | 7 days, SF |
| DNK Power, Lisa | Q | CNY 44 / 41 at 1k / 5k incl. VAT | mail | 0.6-1 mm over the box |

## 9. Speaker and mic

| supplier | kind | price | contact | record |
|---|---|---|---|---|
| Changzhou Jiachuan, Hu | L | speaker USD 0.20-0.25 at 1k; free samples | mail | 2 versions asked 23 Oct |
| qq 2719301425 (mic 9745) | Q | CNY 0.25 at 2k, no wire | QQ | 15 Oct |
| Taobao (speaker) | P | CNY 3.5 | - | - |

## 10. Arduino UNO Q 2 GB

ABX00162. Only in the assembled robot; the kit buyer brings their own.

| supplier | kind | price | record |
|---|---|---|---|
| Arduino Store | Q | EUR 59.90 (×4 quoted 5 Nov) | authorised |
| Onlinecomponents | L | USD 52.59 at 1, 48.00 at 1,000 | findchips, 16 Oct |
| RS Components | L | USD 44.00 at 1 | likely from before the July price rise |

## 11. Printed set (36 parts)

Print set v0.7.4, PLA + TPU, ~365 g, ~30 h on an A1. Files: `print-set/`.

| supplier | kind | price | record |
|---|---|---|---|
| our farm (H2D, X1C, A1) | E | ~USD 9 a set | 1 set not yet measured |
| Quixotic Quest Printing (Pittsburgh), Kevin | Q | USD 27.00 / 25.50 / 24.00 a set at 50 / 500 / 5,000 | 15 sets a week |
| HLH Prototypes, Daisy (injection moulding) | - | files sent, no quote yet | MOULDING-DFM |

## 12. Box

| supplier | kind | price | record |
|---|---|---|---|
| Chief Color | Q | kit mailer 203 × 123 × 68 USD 0.628 / 0.469 at 1k / 5k, EXW Xiamen | 23 Oct |
| Packshion | Q | mailer USD 0.69 / 0.39 at 1k / 5k; retail box + B-flute cradle sample USD 100 refundable | dielines in huebot-launch-set `packaging/` |

---

*Not yet on this page:* part photos (none on file for most parts; the bench test adds servo photos), and the live LCSC/szlcsc catalogue (needs their public API from a box with web access). Next version: the same rows as typed cells (a supplier registry and a part registry), with search and a "quote this BOM" button.
