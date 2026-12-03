---
author: foreman/microduck.supply
written: 2026-11-06 11:0x CST
goal: Leif 2026-11-06 10:11 CST, his words: "yes 249 is scrapted. find the reasonable price as we scale and find better ceahper suppliers."
for: Leif (picks a price), foreman/lead, foreman/business (sends section 4), foreman/microduck.manager
---

# Huebot v0.7.3: cost and price at 10 / 100 / 1,000 / 10,000 robots

**No price from this page goes on any site or to any buyer until Leif approves one.** Nothing here was sent, ordered or promised.

## Answer

1. **At 1,000 robots, the components kit costs USD 206 in parts and lands in the US at USD 259.** The lowest price that never loses money is **USD 444**. At 10,000 it's USD 407. Section 2 has the floor at each volume.
2. **The assembled robot can't sit under Pollen's USD 399.** At 1,000 it costs USD 291 in parts (no battery, per Leif's 26 Oct "We cant ship batteries to the us"). That gives a floor of **USD 624**, or USD 584 at 10,000.
3. **Don't sell at 10.** One-off costs come to USD 2,400 (FCC scan, customs broker, US responsible party), which is USD 240 a robot. That puts the 10-unit kit floor at USD 1,165. Keep the first 10 as prototypes and start selling at about 100, where the kit floor is USD 620.
4. **The servos are 79 % of the kit's parts** (15 × USD 10.90 = USD 163.50 at 1,000). The biggest lever: **Feetech's own 1688 shop lists the HD-1910-C001 part number at CNY 45 (USD 6.34)** (same part not yet confirmed), which is 42 % under the USD 10.90 Feetech quoted us by mail. If that holds for our volume, the kit floor at 1,000 falls from USD 444 to **USD 311**, and to **USD 290** with the cheaper camera, ToF and cables. Feetech has had the question since 17 Oct and no answer is on file. It's draft 1 in section 4.
5. **The second lever is a lower-current DSServo ASM28.** DSServo's own bench test (26 Oct) measured our HD-1910 at **2.4 A stall and 7.5 kg·cm real output**, not the 15 kg·cm on the sheet. Leif turned down the ASM28 because it draws about 4 A for twice the real torque. An ASM28 wound for the HD-1910's real output at 2.4 A or less would be a like-for-like part at USD 8.17 (15k). That's draft 2. It needs Leif's go before it is sent, because he ruled on the ASM28 on 23 Oct.

**My recommendation** for Leif's pick, using today's quotes and 12.5 % US duty:

| | at 100 | at 1,000 | at 10,000 |
|---|---:|---:|---:|
| components kit (no UNO Q, no battery, no printed parts) | **USD 629** | **USD 449** | **USD 409** |
| assembled robot (UNO Q and printed parts included, no battery) | USD 789 | USD 629 | USD 589 |

USD 449 at 1,000 is the price KITS.md already carries for the full kit. It now clears the 1.6× floor instead of keeping USD 18. Once Feetech confirms the 1688 price, the 1,000 kit can drop to **USD 319**, and to USD 299 with the cheaper camera, ToF and cables. Until a written quote exists, it stays at 449. If customs classes the robot as a machine (40 % duty, see the CBP ruling request), the 1,000 kit floor becomes USD 543.

## 1. Unit cost by volume, line by line (USD per robot)

Volume = robots. Servos are 15 per robot, so 1,000 robots = 15k servos. CNY 7.1 = USD 1 (the rate in HUEY-QUOTES-COMPARE; Feetech PI W0021, CNY 6,375 ≈ USD 890, implies 7.16).

Flags: **Q** = written quote to us, **P** = what we paid, **L** = public list price (marketplace or distributor page, read on the date given), **E** = my estimate, with its basis in the source column. Every E is a question in section 4.

| # | line (v0.7.3, per robot) | 10 | 100 | 1,000 | 10,000 | source |
|---|---|---:|---:|---:|---:|---|
| 1 | 15 × Feetech HD-1910-C001 | 177.46 Q | 177.46 Q | 163.50 Q | 153.30 Q | 10/100: PI W0021 CNY 84 at 75 pcs (Rose, 4 Nov, REPLIES.md:27546). There's no 1,500-pc tier, so 100 uses the 75-pc price. 1k: USD 10.90 at 15k (uid 2171, 13 Oct). 10k: USD 10.22 at 150k (uid 2285). Feetech said no 100-150k/month, so 150k spreads over months |
| 2 | bearings: 11 × MR1622-ZZ + 2 × MR6700-ZZ | 6.53 P | 5.53 Q | 4.43 Q | 4.09 Q | 10: Taobao set, paid. 100: FreeRun USD 0.48 at 1k (uid 2434) + Zoty MR6700 USD 0.125 at 2k. 1k: Zoty USD 0.38 at 7.5k (m:f27d6623). 10k: Zoty USD 0.35 at 33k + 0.12 at 9k. v0.7.3 needs 2 ankle bearings, which the caliper says are 10×15×**3**, not MR6700's ×4. Re-ask Zoty |
| 3 | screw bag (116 M2×5, 11 M2×8, 4 M2.5×6, 3 standoffs, 3 washers, driver) | 1.04 E | 1.04 E | 0.71 E | 0.71 E | COST-DOWN row 8 estimate. Kojo's bag price at 100/500/1000 has been asked since 1 Nov, no reply on file |
| 4 | hat rev F, assembled | 46.70 Q | 25.00 E | 12.00 E | 10.00 E | 10: JLC cart SMT026101662699, 5 assembled incl. shipping, USD 214.49 = 42.90 each (CARTS.md), + hand-fit connectors from LCSC WM2610220847, ~USD 19 / 5. 100-10k: the LCSC parts are USD 12.80 a set at 5-set breaks (USD 64.02 / 5, PRICES-2026-11-02), plus a 4-layer board and SMT. **No PCBA quote at volume exists.** Draft 5 |
| 5 | trunk IMU board (PCB + LSM6DSV16X + SH4) | 4.52 Q | 4.00 E | 1.50 E | 1.50 E | 10: PCB USD 4.10 / 5 (JLC Y11) + LSM6DSV16X USD 3.40 (LCSC cart priced 24 Oct, CARTS-X1.md:49) + ~0.30 socket and cap. Volume: COST-DOWN row 10 estimate |
| 6 | ToF VL53L8CX on our carrier | 39.32 P | 19.43 L | 8.94 Q | 7.15 Q | 10: JLC PCBA, 2 boards for USD 78.64 (paid). 100: Pololu 3419 at 100, list. 1k/10k: LCSC chip USD 7.44 at 1k / 6.15 at 10k (uid 2175, valid to 27 Oct, so it needs renewing) + carrier PCB + SMT, est 1.50 / 1.00 |
| 7 | camera IMX219 + M12 lens + FFC 22p→15p | 10.78 L | 10.62 L | 10.50 Q | 9.30 Q | 10/100: Waveshare IMX219-D160 USD 9.79 at 10 / 9.63 at 50 + Bulovb FFC USD 0.99. 1k: Huiber Pi-v2 board USD 10.00 at 1k (uid 2447). 10k: Huiber USD 9.00 at 5-15k (uid 2460) + JASSTA FFC 0.20-0.50, list |
| 8 | speaker 28 mm 8 Ω + mic 9745, with leads | 0.69 P | 0.69 P | 0.29 L | 0.29 L | 10/100: Taobao speaker CNY 3.5 paid + LCSC mic ~0.20. 1k+: Jiachuan USD 0.20-0.25 list (top used) + mic CNY 0.25 quote (qq 2719301425, MOQ 2k). Jiachuan's 5-set price asked 5 Nov |
| 9 | cable set: ToF SH6, IMU SH4, touch SH2, XT30 F-F + KCD1 rocker | 25.00 Q | 5.62 Q | 3.80 Q | 3.80 Q | Hooha (Deco): sample USD 25 a set, USD 5.62 at 100, 4.40 at 500, 3.80 at 1k, EXW (REPLIES.md:25280). That quote still includes the 2 foot leads dropped on 5 Nov, so a re-quote comes in lower. No 10k tier |
| 10 | 6 servo leads, HD-1910 AMP2.0 plug to JST PHR-3 | 1.00 E | 1.62 E | 0.65 E | 0.65 E | 10: made at 405 from the LCSC housings and crimps. Volume: Kaweei quoted USD 1.62 for 15 leads at 1k robots (KW20261015-AAA). 6 of 15 pro rata is an estimate. The servo-native plug end is new (cable plan item 6), so re-quote |
| 11 | red 5 mm LED, copper foil | 0.10 E | 0.10 E | 0.10 E | 0.10 E | cents (PRICES-2026-11-02) |
| | **kit parts (rows 1-11)** | **313.14** | **251.11** | **206.42** | **190.89** | |
| 12 | Arduino UNO Q 2 GB, assembled only | 52.59 L | 52.59 L | 48.00 L | 48.00 L | Onlinecomponents USD 52.59 at 1, 48.00 at 1,000 (findchips, 16 Oct). Mouser USD 59. Arduino OEM quote asked, no answer. No 10k break, so 10k uses the 1k price |
| 13 | printed set, 36 pcs, ~365 g PLA + TPU, assembled only | 9.00 E | 9.00 E | 25.50 Q | 24.00 Q | 10/100: our farm, filament ~USD 1.70 + ~30 printer-h at ~USD 0.20/h + clean-up (COST-DOWN row 12 method). 1k/10k: Quixotic Quest USD 12,750 / 500 and 120,000 / 5,000 (QUOTES-FOR-MING, 15 Oct). 1k robots on our farm is 30,000 printer-h. Moulding (HLH files, MOULDING-DFM) has no quote yet |
| 14 | assembly 1.5 h + servo ID + 2-min walk test, assembled only | 11.30 E | 11.30 E | 11.30 E | 11.30 E | COST-DOWN section 3 estimate (~USD 6/h Shenzhen line rate). No EMS quote has been asked |
| | **assembled parts (rows 1-14)** | **386.03** | **324.00** | **291.22** | **274.19** | |
| - | 2S1P 18650 pack, **outside the US only** | 8.50 Q | 8.50 Q | 7.20 Q | 6.90 Q | Ufine (Clara) USD 8.50 for 5 (4 Nov), 7.20 at 1k, 6.90 at 5k. Not in the sums: Leif 26 Oct, no batteries to the US |

## 2. From parts to a price that never loses money

Method (the floor in lead.strategy's HARDWARE-SCALE-AND-MOAT §0: goods are priced at at least 1.6 × landed cost), plus returns and support:

- **goods** = parts × 1.02 (2 % scrap) + box. Kit mailer: Chief Color USD 0.63 at 1k / 0.47 at 5k (Q), plus ~0.30 bags and card (E); 1.70 E below 1k. Assembled retail box + cradle: 2.00 / 2.00 / 1.70 / 1.20 E (only a Packshion sample is on file).
- **one-offs per robot**: FCC Part 15B scan USD 1,500 + broker review 400 + US responsible party 500 = USD 2,400 (top of each range in US-LAW-TOY §table), divided by the volume. At 1k+, add an importer bond of ~USD 1,000 a year.
- **freight**: 10/100 go DHL Express DDP parcel by parcel (kit USD 28, assembled 38, + USD 5 DDP fee; SHIPPING-US §2 planning numbers, not quotes). 1k/10k go bulk air to a US 3PL + USPS (kit USD 18, assembled 26, PRICING.md estimate. This needs a 3PL and an importer of record, which we don't have yet).
- **US duty 12.5 %** (9503 toy class plus 9903.05.31; SHIPPING-US §3). Parcels pay it on the sale price, so it's passed through and not marked up. Bulk entries pay it on cost, inside landed.
- **floor price** = 1.6 × landed + returns reserve (5 % of landed: a US return is usually a write-off) + support (USD 5 / 5 / 3 / 2 a robot, E), grossed up for Stripe 2.9 % + USD 0.30.

| components kit | 10 | 100 | 1,000 | 10,000 |
|---|---:|---:|---:|---:|
| parts | 313.14 | 251.11 | 206.42 | 190.89 |
| goods (scrap + mailer) | 321.11 | 257.84 | 211.48 | 195.48 |
| one-offs per robot | 240.00 | 24.00 | 3.40 | 0.34 |
| landed in the US (incl. freight, DDP, duty) | 739.73 | 392.38 | 259.31 | 238.25 |
| returns + support | 34.71 | 20.74 | 15.97 | 13.91 |
| **floor at 12.5 % duty** | **1,164.98** | **620.31** | **444.04** | **407.23** |
| floor at 40 % duty (if CBP rules "machine") | 1,726.05 | 919.06 | 542.87 | 498.57 |
| **recommended price** | don't sell | **629** | **449** | **409** |

| assembled robot (no battery) | 10 | 100 | 1,000 | 10,000 |
|---|---:|---:|---:|---:|
| parts | 386.03 | 324.00 | 291.22 | 274.19 |
| goods (scrap + retail box) | 395.75 | 332.48 | 298.74 | 280.87 |
| one-offs per robot | 240.00 | 24.00 | 3.40 | 0.34 |
| landed in the US | 845.01 | 497.66 | 365.49 | 342.32 |
| returns + support | 38.94 | 24.97 | 21.27 | 19.12 |
| **floor at 12.5 % duty** | **1,330.07** | **785.40** | **624.46** | **584.07** |
| floor at 40 % duty | 1,970.65 | 1,163.66 | 764.07 | 715.32 |
| recommended price | don't sell | 789 | 629 | 589 |

The landed figures for 10 and 100 include the duty the parcel pays on the floor price. The totals differ from KITS.md (parts USD 276, landed 404) because KITS used a CNY 90 servo assumption and 40 % duty on cost. Here the servos are on written quotes, and the duty class is the one SHIPPING-US researched. Every figure follows from the table in section 1 and the method above (checked with a scratch calculator; a Rust cost cell is the follow-up, as repos take no new Python).

## 3. The top cost lines and cheaper suppliers

Shares are of the 1,000-robot assembled parts (USD 291): servos 56 %, UNO Q 16 %, printed set 9 %, hat 4 %, assembly 4 %, camera + ToF 7 %. Listings come from huey-supply.json and HUEY-QUOTES-COMPARE (read 15-17 Oct). **foreman-ops-1 has no web route today** (web.fetch: DNS fails on every path), so none of these was re-read on 6 Nov. Draft 9 asks a lane with web to refresh them.

### 3.1 Servos: USD 163.50 a robot at 1k (Feetech USD 10.90)

| supplier | price | link / source | what we need to ask |
|---|---|---|---|
| **Feetech's own 1688 shop** (深圳飞特模型) | **CNY 45 (USD 6.34)** listed, 7-day presale, 500+ sold | [detail.1688.com/offer/1090857748997](http://detail.1688.com/offer/1090857748997.html) | Is it the same HD-1910-C001 (label, firmware, encoder, 25T spline, leads) as PI W0021? Why CNY 45 there against USD 10.90 by mail? Price at 1.5k / 15k / 150k pcs. Asked 17 Oct, no answer on file |
| DSServo ASM28 (Yunie) | USD 8.17 / 8.04 / 7.88 at 15k / 75k / 150k ex VAT (PI HY017); sample CNY 62 | REPLIES.md:23780 (bench test), COST-DOWN "PI HY017" | A winding for the HD-1910's **measured** output (7.5 kg·cm at 2.4 A stall, from DSServo's own test), with stall current ≤ 2.4 A on the datasheet. Price at the same tiers. **Leif's go needed**: he put DSServo on hold on 23 Oct |
| Hiwonder (幻尔, 1688), HTS-20L bus servo | CNY 22 listed (different body, 20 kg) | [detail.1688.com/offer/617286724420](http://detail.1688.com/offer/617286724420.html) | Do they make a 34 × 20 × 23 mm, 25T, TTL 1 Mbit, STS-register body? Price at 1.5k / 15k. Their own protocol today means firmware work, so it's third choice |

Also on file and not cheaper: Jushide CNY 75 (20 kg metal, other size), Kpower / Weichuang CNY 108, Fashion Star (no price yet).

### 3.2 Arduino UNO Q 2 GB: USD 48 (assembled only)

| supplier | price | source | ask |
|---|---|---|---|
| RS Components | USD 44.00 at 1 (2 GB) | findchips, 16 Oct (likely before the 6 Jul price rise) | price at 100 / 1k, stock |
| ICKEY (Arduino authorised, China) | asked 18 Oct, no reply | HUEY-QUOTES-COMPARE | CNY price at 100 / 1k / 10k, delivered to Shenzhen. It saves export and import |
| Arduino OEM / DigiKey quote desk | asked 15-18 Oct, no reply | same | OEM price at 1k / 5k / 10k |

The kit doesn't include it: the buyer brings their own (KITS.md).

### 3.3 Printed set: USD 25.50 at 1k (Quixotic), or moulding

| supplier | price | source | ask |
|---|---|---|---|
| our farm (H2D / X1C / A1) | ~USD 9 a set, est | COST-DOWN row 12 method | measure one real v0.7.3 set: grams, hours, failures |
| JLC3DP | not priced | [jlc3dp.com/3d-printing-quote](https://jlc3dp.com/3d-printing-quote) | an instant quote for the 36 STLs in PLA + TPU at 10 / 100 sets |
| HLH (Daisy), injection moulding | files promised for 3 Nov, no quote on file | REPLIES.md:25080, MOULDING-DFM | tool cost and per-set price at 1k / 10k for the 30 rigid parts in ABS, family moulds |

At 10k a year, moulding is the only path that scales. A 10k batch on our farm is 300,000 printer-hours.

### 3.4 Hat rev F PCBA: USD 46.70 at 10, est USD 12 at 1k

| supplier | price | source | ask |
|---|---|---|---|
| JLCPCB (Kris) | only the 5-pc cart (USD 42.90 each) | CARTS.md, uid 2271 | assembled, panelised, both sides, J1/J2 placed, at 100 / 1k / 10k, with the rev F Gerber, BOM and CPL; DNP the RS-485 block and J10/J11 (foot contacts dropped 5 Nov) |
| PCBWay (Gloria) | no price yet | uid 2266 | same files, same tiers |
| Bittele (Deepa) | no price yet | uid 2317 | same, plus their compliance form |

Cheaper in the board itself: everything left unfitted after 5 Nov comes off the BOM.

### 3.5 Camera + ToF: USD 19.44 at 1k

| supplier | price | link | ask |
|---|---|---|---|
| HBV / Huiboshijie (汇博视捷, 1688), IMX219 Pi v2 drop-in | CNY 30.5 (USD 4.30) listed | [detail.1688.com/offer/595063981954](http://detail.1688.com/offer/595063981954.html) | with an M12 lens mount and a 15-pin 1.0 mm FFC socket, price at 100 / 1k / 10k. Joanna's mail quote for the green Pi v2 board was USD 9-10 |
| Dechuangxin (德创信, 1688), IMX219 MIPI | CNY 31.8 (USD 4.48) | [detail.1688.com/offer/647747783610](http://detail.1688.com/offer/647747783610.html) | same |
| Dongxin (栋芯, 1688), IMX219 autofocus | CNY 35.88 (USD 5.05) | [detail.1688.com/offer/1074889456803](http://detail.1688.com/offer/1074889456803.html) | same, and is autofocus needed |
| ST via Future Electronics, VL53L8CX reel | USD 4.80 at 3,600 (search snippet) | HUEY-QUOTES-COMPARE ToF table | reel price and lead time; against LCSC's USD 6.15 at 10k |
| element14 China, VL53L8CX | CNY 43.29 (USD 6.10) at 500 | same | price at 1k / 5k, CNY, delivered to Shenzhen |

### 3.6 Harness and battery (smaller, cheap to fix)

- **Cable set:** Huamao (Linda) quoted USD 0.85 a set at 1k for SH6 + SH4 + 2 × SH2 + PH2 (uid 2360). Hooha's is USD 3.80, which includes the XT30 + rocker lead. Ask Huamao for the same set with the XT30 F-F + KCD1 lead and without the foot leads. 1688 PH2.0 leads list at CNY 0.14-0.15 (Yiniu [offer/1054225584483](http://detail.1688.com/offer/1054225584483.html), Zhongzhanxin [offer/621257549617](http://detail.1688.com/offer/621257549617.html)).
- **Battery (outside the US):** CM Batteries EVE 25P USD 5.61 at 1k / 5.21 at 10k, against Ufine USD 7.20 / 6.90 (COST-DOWN "Battery option 4"). Fit and walk test decide.

### 3.7 What the cheaper sources would do (if written quotes confirm them)

| scenario (12.5 % duty) | kit floor at 1k | at 10k | assembled at 1k | at 10k |
|---|---:|---:|---:|---:|
| today's quotes | 444 | 407 | 624 | 584 |
| DSServo ASM28 servos | 364 | 339 | 545 | 516 |
| Feetech at the 1688 price (CNY 45) | **311** | **294** | 491 | 471 |
| Feetech 1688 + HBV camera + ST ToF reel + Huamao cables | **290** | **277** | 470 | 454 |

The camera, ToF and cable figures use the list prices above, plus est USD 0.60 for the XT30 + rocker lead and the carrier as in row 6. None of this counts until it's in a written quote.

## 4. Drafts for foreman/business (questions only; it sends them)

Rules for every draft: no payment, deposit, order size or date is promised; delivery is to Shenzhen; one owner per supplier (terms-are-agreed-once). Signed "/Leif" (Leif 5 Nov: "/Leif Rydenfalk" only for his own verbatim words).

1. **Feetech (Rose Li, roseli@feetechrc.com.cn).** "Hi Rose, a question on pricing for our planning. Your shop on 1688 lists the HD-1910-C001 at CNY 45 (offer 1090857748997). Is that the same servo as on PI W0021, with the same label, firmware, magnetic encoder, horn spline and leads? If it differs, what is different? And what would the HD-1910-C001 cost at 1,500, 15,000 and 150,000 pieces? Thanks, /Leif"
2. **DSServo (Yunie, dsservo_yunie@126.com). Send only after Leif says yes.** "Hi Yunie, thanks again for the test report. Your bench measured the HD-1910 at 7.5 kg·cm real stall torque with 2.4 A stall current. Could the ASM28 be wound to match that, at the same speed, with stall current at or below 2.4 A at 7.4 V on the datasheet? What would it cost at 1,500, 15,000 and 150,000 pieces? /Leif"
3. **Zoty (Rita Leung).** "Hi Rita, the ankle bearing in our new version measures 10×15×3 mm. Do you have it in ZZ, and at what price at 2,000 and 20,000 pieces? And MR1622-ZZ at 1,100 and 11,000 pieces? /Leif"
4. **Kojo (Gary, WeChat zjl).** "Hi Gary, any news on the bag price for 100 / 500 / 1,000 bags? Could you add 10,000 bags too? /Leif"
5. **JLCPCB, PCBWay, Bittele (same text to each).** "Hi, could you quote our 4-layer hat board assembled on both sides at 100, 1,000 and 10,000 pieces, panelised? The Gerber, BOM and CPL are attached. Parts marked DNP stay unfitted. Please give the unit price and the one-off costs (stencil, setup, test fixture) separately. /Leif" (files: walking-robot-kit `electronics/hat/fab/`, rev F, with the J10/J11 and RS-485 lines set to DNP)
6. **HBV / Huiboshijie (Joanna Liu), plus Dechuangxin and Dongxin on 1688.** "Hi, we need the IMX219 module in the Raspberry Pi v2 board format with an M12 lens mount and a 15-pin 1.0 mm FFC socket. What is the price at 100, 1,000 and 10,000 pieces? /Leif"
7. **Huamao (Linda).** "Hi Linda, could you re-quote the cable set from 16 Oct (SH6, SH4, SH2 and PH2) without the two SH2 foot leads, adding one XT30 female-to-female lead of 245 mm in 18 AWG with a KCD1-101 rocker switch on the + wire? Prices at 100, 1,000 and 10,000 sets, please. /Leif" (Hooha gets the same ask without the foot leads, as Hooha is the current supplier)
8. **Arduino UNO Q: ICKEY, RS China, DigiKey quote desk.** "Hi, could you quote the Arduino UNO Q 2 GB (ABX00162) at 100, 1,000 and 10,000 pieces, delivered to Shenzhen, with lead time? /Leif"
9. **Inside the fleet, not a supplier: a lane with web (mac-desk or Sweden).** Re-read these listings on 6 Nov and write back the price and date: 1688 offers 1090857748997, 595063981954, 647747783610, 1074889456803, 617286724420; LCSC C7386355 breaks; findchips ABX00162; Pololu 3419 at 100.
10. **HLH (Daisy).** "Hi Daisy, did the moulding files arrive? Could you quote tooling and the per-set price for the 30 rigid parts in ABS at 1,000 and 10,000 sets? /Leif"

### 4b. Drafts for the batch of 10 and the first 100 (for microduck.manager's plan; same rules)

The batch of 10 is not for sale (manager, 6 Nov). These ask what 10 and 100 robots' worth costs, so the plan has real numbers.

11. **Feetech (Rose).** "Hi Rose, besides PI W0021: what would 150 and 1,500 HD-1910-C001 cost, programmed with IDs 1-15 per set of 15? /Leif"
12. **Zoty (Rita).** "Hi Rita, for planning: 110 and 1,100 MR1622-ZZ, plus 20 and 200 of the 10×15×3 ZZ, prices please. /Leif" (combine with draft 3)
13. **Kojo (Gary).** "Hi Gary, please add 10 bags to the 100 / 500 / 1,000 bag prices. /Leif" (combine with draft 4)
14. **Hooha (Deco).** "Hi Deco, without the two foot leads, what are 10 sets and 100 sets? And can the servo leads be added: 6 per set, HD-1910 AMP2.0 servo plug on one end and genuine JST PHR-3 on the other, 260/270/260/220/95/65 mm? /Leif"
15. **Jiachuan (Hu).** "Hi Hu, the price for 10 and 100 sets of the 28 mm speaker (PH2.0 2P, 150 mm) and the 9745 mic (SH1.0 2P, 150 mm)? /Leif" (5 sets asked 5 Nov; this adds tiers)
16. **Ufine (Clara).** "Hi Clara, the price for 10 and 100 of the 2S1P 30PG pack? /Leif" (battery packs are for robots that stay outside the US)
17. **HBV (Joanna).** "Hi Joanna, IMX219 with an M12 lens and a 15-pin FFC socket: 10 and 100 pieces, and the matching 22-to-15 pin FFC at 125 mm? /Leif"
18. **JLCPCB (no message: carts).** Price the hat rev F PCBA and the ToF carrier PCBA at 10 and 100 in Leif's account, and stop at the pay button.

## 5. What would change these numbers

- **Servo price:** every USD 1 off a servo takes about USD 29 off the kit floor at 1k (15 servos, plus scrap, duty, the 1.6 markup, returns and fees; from the DSServo row in 3.7).
- **Duty class:** the CBP ruling (docs/CBP-RULING-REQUEST) decides between 12.5 % and 40 %. At 40 % the 1k kit floor goes up by USD 99.
- **Bulk import at 1k+:** this needs a US 3PL and our own importer of record. Without them, 1k ships parcel by parcel: freight USD 28 instead of 18, and duty is charged on the sale price.
- **Estimates to replace first:** the hat PCBA (row 4), the printed set on our farm (row 13), assembly (row 14) and the screw bag (row 3).
