---
author: foreman/business
written: 2026-11-01 12:0x CST (05:0x CET)
goal: orchestrator-11010452-1103 (Leif 11:51 CST: "make the microduck happen!!! we need to order all parts for the final version")
for: Leif (taps), foreman/lead, foreman/microduck-assembly
---

> **Leif 1 Nov 12:12 CST: UNO Q only. "We're not making the Radxa." Hat = rev F. Rev G (Radxa) cancelled.**


# Huebot / Microduck v0.7.1: final BOM and order list (1 Nov 2026)

The robot is **Huey v0.7.1**: the as-printed body and lower head, with top head shell **v0.4.2-own** built for the **Arduino UNO Q** (PRODUCTION.md, print set v0.7.1). Quantities are per robot. The "x5" column is for 5 robots, the size of the Feetech PI (75 servos). Nothing in this doc has been paid, ordered or sent by an agent.

**Payment rule (Leif, 1 Nov):** every supplier is paid through TroubleMaker by PayPal, and Leif hears about each payment before it goes out. JLC and LCSC are paid at their own checkout. "unknown" means there is no figure on file, so none is guessed here.

## 0. Read this first: the hat

**Hat rev G does not fit the production head.** Rev G was designed for a **Radxa Zero 3W**: a 2x20 2.54 mm socket J1 (C22436166) and an STM32G030 servo MCU (`docs/HAT-REVG-DESIGN-2026-10-22.md`, `orders/pcb-x1-2026-10-24/lcsc-upload-x1-instock.csv`). v0.7.1 uses the **UNO Q**: the top shell has UNO Q standoff pilots, and the print set notes say "new top head shell for the Arduino UNO Q". The hat that plugs into a UNO Q is **rev F**, with two 2x30 1.27 mm board-to-board connectors (C191721). ELECTRICAL-SAMPLES-2026-10-27 §5 says "Hat = rev F as ordered".

- **Option A (recommended for next week): UNO Q + hat rev F.** It matches the CAD, the print set and the cable lengths. Bare rev F boards and a stencil are in JLC W2026101916538830 (in the SF parcel). Missing are the rev F parts from LCSC, which get hand-built at 405.
- **Option B: Radxa Zero 3W + hat rev G.** This needs a Radxa Zero 3W per robot (not on any list) and a top shell refit (not in CAD). It can't make next week.

Leif decides. Sections 1-4 assume **A**, and every rev G line is marked.

## 1. Every part, with status

| # | part | qty / robot | x5 | supplier + contact | unit price | lead time | status | how to pay |
|---|---|---:|---:|---|---|---|---|---|
| 1 | Feetech HD-1910-C001 servo | 15 | 75 | Feetech, Rose, roseli@feetechrc.com.cn | ¥84 (PI W0021) | ~1 week after payment (HUEBOT-PLAN) | **missing**: PI W0021 ¥6,375 for 75 + URT-2, unpaid. The walking unit's 15 servos at 405 can go into robot #1 | PayPal invoice for W0021 (asked) |
| 2 | URT-2 servo programmer | 1 per batch | 1 | Feetech (in PI W0021) | in the PI (¥6,375 − 75×84 = ¥75) | with the servos | missing (same PI) | same invoice |
| 3 | MR1622-ZZ bearing 16×22×4 | 11 | 55 | Zoty, Rita Leung, sales02@zotybearing.com, PayPal zotyindustrial@gmail.com | samples USD 15 (PI ZTR202610231); USD 0.38 at 7,500; small batch unknown | samples took ~5 days | **in hand: 12** (arrived 28 Oct, checked OK) = robot #1. Missing for x5: 43 | ask for a PayPal invoice |
| 4 | MR6700-ZZ bearing 10×15×4 | 2 (PRODUCTION; older docs say 3) | 10 | Zoty (same) | unknown | ~5 days | **in hand: 3** = robot #1. Missing for x5: 7 | same invoice as #3 |
| 5 | M2×5 pan PH0 black, head ≤ Ø3.8 | 116 | 580 | Kojo Fastening, Gary Zhu, WeChat zjl, jiali.zhu@kojofastening.com | unknown (price per bag asked 1 Nov) | unknown | drawing OK'd 1 Nov. Older samples in hand. A sample of the exact bag was asked for 28 Oct, arrival unknown. **Not ordered** | PayPal invoice (asked) |
| 6 | M2×8 pan PH0 black | 10 | 50 | Kojo | in the bag price | unknown | same as #5 | same |
| 7 | M2.5×6 pan PH1 black | 4 | 20 | Kojo | in the bag price | unknown | same as #5 | same |
| 8 | M2×6+5 F-M brass standoff | 3 | 15 | Kojo | in the bag price | unknown | same as #5 | same |
| 9 | nylon washer 2.2×5×1.0 | 3 | 15 | Kojo | in the bag price | unknown | same as #5 | same |
| 10 | PH0 + PH1 screwdriver | 1 | 5 | Kojo (in the bag ask) | in the bag price | unknown | same as #5 (the office has drivers for robot #1) | same |
| 11 | Arduino UNO Q 2 GB (ABX00162) | 1 | 5 | Arduino Store / DigiKey (RFQ 15-17 Oct, no answer on file) / a Huaqiangbei reseller | unknown | unknown | **unknown**: the walking unit has one. How many are spare at 405 is not on file. Missing for x5 | unknown (store checkout) |
| 12 | Head hat PCB **rev F** (UNO Q), 4 layers | 1 | 5 | JLCPCB, support@jlcpcb.com / live chat | USD 12.04 for the order | shipped 24 Oct | **paid + shipped**: W2026101916538830 ("gerbers_Y4", 5 PCB + 1 stencil). SF5145434497148, inside Guangdong, **reported stuck at SF**. The board name on the JLC mail is only "gerbers_Y4", so check it's rev F when the box is opened | paid (card) |
| 12b | Head hat PCB rev G (Radxa) + stencil | (option B) | 5 | JLCPCB | USD 8.00 + 7.22 (paid) | 3-4 days after the file swap | paid in W2026102422472609, **on hold**: JLC wants USD 40.72 for a 4-wire Kelvin test. A fixed Gerber (0.25/0.45 vias) went to support 31 Oct 23:57 CET with no reply on file. The whole batch waits on it | no pay (Leif 1 Nov). Swap the file |
| 13 | Hat rev F components (40 LCSC lines incl. 2× C191721 2x30 B2B, IMU, TPS62933, INA226, PAM8302, TCA9555) | 1 set | 5 | LCSC, Leif's account | cart USD 66.09 for x5 on 22 Oct (`orders/hat-revF-2026-10-22/hat-revF-lcsc-bom-x5.csv`); old order WM2610240035 USD 37.51 unpaid, has backordered lines | 2-5 days SF | **missing**: no paid order. Reprice the cart and swap out-of-stock lines (as done for rev G on 24 Oct) | LCSC checkout (PayPal offered) |
| 13b | Hat rev G components (45 lines, x1 + spare) | (option B) | - | LCSC | USD 43.97 at pay on 24 Oct | 2-5 days | **unknown**: put at Submit Order 24 Oct. No payment is on file | LCSC checkout |
| 14 | Connectors, housings, crimps (B3B-PH-K, SM02B, SH/PH housings, XT30U-F, PH crimps) | 1 set | 5 | LCSC | about USD 19 incl. shipping (cart shot 22 Oct; 9 lines USD 14.32) | 1-2 days once released | **placed, held**: WM2610220847 is held because the phone on it reads 8610099217. Change it to +86 134 1009 9217. Whether it's paid is not on file | already at LCSC |
| 15 | Trunk IMU board rev A (PCB + LSM6DSV16X + 4P SH + 100 nF) | 1 | 5 | JLC (PCB Y11, paid in W2026102422472609) + LCSC parts | PCB USD 4.10 for 5 | waits for the batch | PCB **paid, held** (same batch as 12b). The LSM6DSV16X is in the 13b cart (unknown) and in 13 (rev F set has one per hat, not for the trunk) | - |
| 16 | ToF VL53L8CX carrier rev A | 1 | 5 | JLC PCBA (Y9 + SMT026102264245, 2 assembled), or Pololu 3419 | USD 78.64 for 2 assembled (paid) | waits for the batch | **paid, held**: 2 boards = robots #1-2. Missing for x5: 3 (more JLC PCBA, or Pololu 3419 at unknown price) | paid (card) |
| 17 | IMX219 camera module, M12 lens | 1 | 5 | Ailipu (ELP), Camemake (Stefaan, visit Thu 5 Nov), HBV samples (waiting), or Waveshare IMX219 at Huaqiangbei | unknown | same day at Huaqiangbei / unknown from factories | **missing** | factory: PayPal invoice. Market stall: WeChat Pay, which doesn't fit the PayPal rule. Leif decides |
| 18 | Camera FFC 22p 0.5 mm → 15p 1.0 mm, 150 mm | 1 | 5 | Hooha said no (28 Oct). This is the standard Raspberry Pi 5 camera cable (22-15 pin; 200 mm stock length, which fits if there's room) | unknown | same day at Huaqiangbei | **missing** | as #17 |
| 19 | Speaker 28 mm 8 Ω, PH2.0 2P, 150 mm | 1 | 5 | Jiachuan, Hu (free samples, courier paid on arrival) | free samples; volume unknown | unknown | samples **requested** 23 Oct (2 versions). Arrival not on file | courier paid on arrival |
| 20 | Electret mic 9745, SH1.0 2P, 150 mm | 1 | 5 | Jiachuan (same) | free samples | unknown | samples **requested** (×2) | same |
| 21 | Touch pad, copper foil | 1 | 5 | local (copper tape) | unknown | same day | **missing** (no part number) | local |
| 22 | Foot contact (switch or FSR per foot) | 2 | 10 | none chosen | unknown | unknown | **missing**: no part number (ELECTRICAL-SAMPLES flags it) | - |
| 23 | Cable set: ToF SH6 120 mm, IMU SH4-SH4 180 mm, touch SH2 105 mm, 2 × foot SH2 435 mm, XT30 F-F 245 mm 18 AWG with KCD1-101 rocker in + | 1 set | 5 | Hooha, Deco Yiu, WeChat, sales@hoohawirecable.com (backup: Jiatel) | 2 sample sets USD 50; USD 5.62/set at 100 | 3-4 weeks for volume. Sample time unknown | **missing**: quoted. Samples not ordered. Factory visit Tue 3 Nov 10:00 | PayPal invoice USD 50 (asked) |
| 24 | Servo chain leads PH2.0 3P (260, 270, 260, 220, 95, 65 mm) | 6 | 30 | servos ship with 15 cm leads. Make the longer ones at 405 from #14 housings + crimps (24 AWG) | in #14 | after #14 | missing (needs #14 released) | - |
| 25 | 2S1P 18650 pack, XT30 male, BMS 15 A / 30 A 3 s, ≤ 38.4×20.6×71 mm | 1 | 5 | DNK Power, Lisa (sample PI ¥300 agreed 23 Oct); Ufine, Clara (USD 19); Keeppower, Lyla (PI 27 Oct) | DNK sample ¥300; Ufine USD 19 | unknown | **missing**: no sample paid ("not this iteration" on the pay list). Robot #1 can run on the walking unit's packs | PayPal invoice |
| 26 | Printed parts, print set v0.7.1: 36 pcs / 34 files (PLA, TPU soles + jaw-soft + soft-mouth-top) | 36 | 180 | in-house H2D / X1C (`print-set/huebot-print-set-v0.7.1.zip`) | 365 g of filament | ~30 h per set on A1 | **not printed**: slicing fix in progress. Prints after Leif OKs the clean preview | - |
| 27 | Filament PLA + TPU | ~0.4 kg | ~2 kg | office stock | unknown | - | **unknown**: stock not on file | - |

**Count (option A, rev G lines 12b/13b left out): 27 lines. 8 are ordered or in hand (3, 4, 12, 14, 15, 16, 19, 20). 19 are missing or unknown.** For robot #1 alone, the walking unit at 405 covers servos, battery and UNO Q, and the Zoty samples cover the bearings.

## 2. Missing parts: fastest supplier and what to send

The messages are in English, for foreman/business or Leif to send. Nothing has been sent.

1. **Servos (Feetech, Rose, mail).** "Hi Rose, we'd like to go ahead with PI W0021 (75 × HD-1910-C001 + URT-2, RMB 6,375). Could you send it as a PayPal invoice, billed to TroubleMaker? Can you ship by SF the same day payment lands, to Room 405, Block D 4F, Zhongdian Building, Huaqiangbei, Futian, Shenzhen? If the 75 aren't all in stock, please send 15 first. Leif"
2. **Hat rev F parts (LCSC cart, no message).** foreman/mac-desk reprices `hat-revF-lcsc-bom-x5.csv` in Leif's LCSC account, swaps out-of-stock lines for same-spec parts, and stops at Submit Order. Cancel the old WM2610240035 in the same session.
3. **LCSC WM2610220847 (LCSC chat in Leif's account).** "Hi, order WM2610220847 is held because the phone number is wrong. The right one is +86 134 1009 9217. Please release it to SF. Thanks, Leif"
4. **JLC batch W2026102422472609 (support@jlcpcb.com / live chat).** For option A: "Hi, for batch W2026102422472609, please cancel item Y10-13464593A (head_hat_g) and the stencil SO12610230101, and ship Y9, SMT026102264245 and Y11 now. If that's easier, we'll keep Y10 with the replacement Gerber sent 31 Oct (0.25/0.45 vias, no Kelvin test). Either way, please don't hold the other items for it. Thanks, Leif" For option B, ask only for the file swap.
5. **SF parcel SF5145434497148 (SF 95338 or the SF app).** Ask where it is and have it brought to Room 405, or picked up from the reception.
6. **Cables (Hooha, Deco, WeChat).** "Hi Deco, we'd like the 2 sample sets now (USD 50): the ToF, IMU, touch, two foot leads and the XT30 F-F lead with the KCD1 rocker. Could you send a PayPal invoice to TroubleMaker? If they're ready, I'll pick them up at Tuesday's visit. Leif"
7. **Screws (Kojo, Gary, WeChat zjl).** "Hi Gary, thanks for the drawings, all five are right. Please quote 5 complete bags (116 M2×5, 10 M2×8, 4 M2.5×6, 3 standoffs, 3 washers, 1 PH0+PH1 driver each) and send a PayPal invoice to TroubleMaker. Can they go out by SF this week? Leif"
8. **Bearings for x5 (Zoty, Rita, mail).** "Hi Rita, the samples were all good. Please send a PayPal invoice for 45 MR1622-ZZ and 8 MR6700-ZZ, shipped to Room 405 as before. Leif" (Robot #1 is already covered by the samples.)
9. **Battery (DNK, Lisa, mail).** "Hi Lisa, please send the RMB 300 sample PI as a PayPal invoice to TroubleMaker, and ship the 2 samples by SF once it's paid. Leif" Faster for robot #1: the walking unit's packs.
10. **Camera + FFC.** Fastest is the Huaqiangbei market today or tomorrow: 1 Waveshare/RPi-compatible IMX219 module with an M12 lens, plus 1 Raspberry Pi 5 camera cable (22-15 pin, 200 mm). Factory route: "Hi, could you quote 5 IMX219 modules with an M12 lens and a 15-pin FFC socket, shipped to Shenzhen this week, paid by PayPal invoice?" to Ailipu or Camemake (visit Thu 5 Nov).
11. **UNO Q.** Count the spare UNO Qs at 405 first. If more are needed, the store price and lead time are unknown, so check the Arduino Store / DigiKey CN before tapping.
12. **Foot contacts + touch foil.** microduck-assembly picks a part (the feet need a switch or FSR, 2 per robot). There's no supplier until then.
13. **Speaker + mic (Jiachuan, Hu).** "Hi Hu, have the speaker and mic samples gone out? Could you share the tracking number? Leif"

## 3. One-tap list for Leif (each one: Leif hears it, TroubleMaker pays)

| # | pay | amount | where to tap | unlocks |
|---|---|---|---|---|
| 1 | Feetech PI W0021 | **¥6,375** (~USD 890) | PayPal invoice from Feetech, once Rose sends it (asked). No invoice yet means no tap yet | 75 servos = robots #2-5 (#1 reuses the walking unit's) |
| 2 | Hooha 2 cable sample sets | **USD 50** | PayPal invoice from Hooha (asked) | cables for robots #1-2 |
| 3 | Kojo screw bags | **unknown** (price asked) | PayPal invoice from Kojo (asked) | screws for x5 |
| 4 | LCSC hat rev F parts | **about USD 66** (22 Oct cart, needs a reprice) | lcsc.com, Leif's account, cart, Submit Order | hat for robot #1 (option A) |
| 5 | Zoty bearings top-up | **unknown** | PayPal invoice from Zoty (to ask) | bearings for robots #2-5 |
| 6 | DNK battery samples | **¥300** (~USD 42) | PayPal invoice from DNK (to ask) | 2 packs |
| 7 | Camera + FFC, UNO Q (if short) | **unknown** | market stall or store (not PayPal: Leif's call) | camera for robot #1 |
| - | JLC Y10 extra charge | USD 40.72: **don't pay** | - | file swap or cancel instead |

**Known total: about USD 1,050** (¥6,375 + USD 50 + ~USD 66 + ¥300). Kojo, Zoty, the camera and any UNO Q come on top. Paid so far: JLC USD 12.04 + 115.81, and Zoty samples USD 15 if they were paid by PayPal (the samples arrived).

## 4. Arrival dates. Target: Fri 6 Nov

| part | earliest arrival | by Fri 6 Nov? |
|---|---|---|
| Hat rev F PCBs (SF5145434497148) | today/tomorrow once SF releases it | **yes**, if SF is chased |
| LCSC connectors WM2610220847 | Tue 3 - Wed 4 Nov after the phone fix | yes |
| LCSC hat rev F parts (if tapped Mon 2 Nov) | Wed 4 - Fri 6 Nov (SF 2-5 days) | **at risk** |
| JLC batch 2 (ToF PCBA ×2, IMU PCB ×5, rev G PCB) | ships once Y10 is swapped or cancelled. PCBA takes 3-4 days, so about Thu 5 - Sat 7 Nov if JLC acts Mon 2 Nov | **at risk**: robot #1 needs the ToF and IMU boards from this batch |
| Feetech 75 servos (if paid Mon 2 Nov) | ~Mon 9 Nov (~1 week) | **no**: robot #1 uses the walking unit's 15 |
| Hooha cable samples | unknown, maybe in hand at the Tue 3 Nov visit | unknown |
| Kojo screw bags | unknown | unknown (robot #1 can use the samples in hand if they cover 116/10/4) |
| Zoty bearings for x5 | ~5 days after payment, so about Sat 7 Nov | **no** for x5, **yes** for robot #1 (in hand) |
| DNK battery samples | unknown | unknown (robot #1 uses the walking unit's packs) |
| Camera + FFC | same day at Huaqiangbei | yes, if bought locally |
| Jiachuan speaker + mic | unknown (requested 23 Oct) | unknown |
| Foot contacts | no part chosen | **no** until a part is picked |
| Printed set v0.7.1 | ~30 h after Leif OKs the preview | yes, if the OK comes by Wed 4 Nov |

**Next week, honestly:** robot #1 can come together by Fri 6 Nov **only on option A**. That needs four things: SF delivering the rev F boards, the LCSC rev F parts tapped Monday, JLC releasing the ToF/IMU batch, and the walking unit's servos, packs and UNO Q moved into the new print. The 75 new servos, the x5 bearings and the Kojo bags arrive the week after at the earliest.

Sources: PRODUCTION.md; orders/jlcpcb-2026-11-01 (JLC pages + mails read 31 Oct/1 Nov); orders/hat-revF-2026-10-22/CARTS*.md; docs/HAT-REVG-DESIGN-2026-10-22.md; docs/ELECTRICAL-SAMPLES-2026-10-27.md; docs/suppliers/kojo-2026-10-30/REVIEW.md; ~/dev/everything/PAY-LIST-2026-11-01.md; ecosystem/plan/revenue/lead/HUEBOT-PLAN + HUEBOT-SCHEDULE-2026-10-30.md; analysis/SELF-FUND-TEST-2026-10-27.md; outreach/notes (Feetech, Zoty ZOTY-PAY-LEIF, Hooha, DNK, Jiachuan, Kojo). The assembly-guide JOURNAL (Mac) and microduck-map HANDOFFs end mid-October and add no newer part facts.
