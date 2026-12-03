# Huebot: every missing part and how we get it (7 Nov 2026)

Leif 7 Nov 11:32 CST: "Get us all of the components we need." Source: parts-inventory (16 parts missing for 5 robots), BOM-FINAL-2026-11-01.md, supplier threads. Owner: foreman/business (chasing) with microduck.manager / microduck-assembly (parts choices).

## A. Buy at the Huaqiangbei market (same day, cash/WeChat Pay: Leif's call, the BOM rule says PayPal)
| part | need | have | note |
|---|---:|---:|---|
| IMX219 camera module, M12 lens (RPi compatible) | 5 | 0 | 2 now for robots #1-2; volume via the camera spec sent to Camemake 7 Nov |
| Camera FFC 22p 0.5 → 15p 1.0 (Pi 5 camera cable) | 5 | 0 | standard Pi 5 cable, 200 mm fits |
| Copper foil tape (touch pad) | 5 | 0 | one roll |
| Arduino UNO Q 2 GB | 5 | 1 | count spares at 405 first; else store |

## B. Ordered or quoted, waiting on payment (Leif's call; channel not named)
| part | need | have | supplier | what's needed |
|---|---:|---:|---|---|
| Feetech HD-1910 servo + URT-2 programmer | 75 + 1 | 15 | Feetech (Rose Li), PI W0021 | payment of W0021 (75 pcs, ¥6,300 + programmer) |
| MR1622-ZZ bearing | 55 | 12 | Zoty (Rita) | order confirm + payment (she asked 6 Nov) |
| Ankle bearing 10×15×3 ZZ | 10 | 3 | Zoty | same order |
| Cable set + servo chain leads | 5 + 30 | 0 | Hooha (Deco) | payment of the invoice (not received, 6 Nov) |
| 2S1P 18650 pack | 5 | 1 | DNK (Lisa) | ¥300 sample invoice |
| Hat rev F components (40 LCSC lines) | 5 | 0 | LCSC | checkout |
| ToF VL53L8CX boards | 5 | 0 (2 paid, held at JLC) | JLC | cancel rev G hat (frees them, no cost) + 3 more |

## C. Samples on the way
| part | need | ordered | supplier |
|---|---:|---:|---|
| Speaker 28 mm + electret mic | 5 + 5 | 2 + 2 | Jiachuan (Hu): ask for tracking |
| Hat PCB rev F | 5 | in SF delivery to Room 405 | JLC (2nd delivery since 6 Nov) |

## D. Not chosen yet
| part | need | who |
|---|---:|---|
| Foot contact (switch or FSR) | 10 | microduck-assembly picks the part, then we buy |

## The one thing that moves most of this
Payments. Six suppliers (Feetech, Zoty, Hooha, DNK, LCSC, Kojo screws) wait on payment, and the route is Leif's call (Leif 7 Nov 16:10: nothing to Ming about invoices or paying). Next: Leif's pay list (business) and the market run for section A.

## E. Every BOM line: have / ordered / quoted / no quote (foreman/microduck.manager, 7 Nov)

**Corrections to A-D above:**
- **Foot contact (D):** it was **dropped for the 5 prototypes on 5 Nov** (eb5c401: the walking policy doesn't read it, and hat J10/J11 stay unfitted). Need = 0 unless Leif reverses that. microduck-assembly was asked on 7 Nov to confirm.
- **2S1P pack (B):** the 5-unit sheet picked **Ufine (Clara), Tenpower 30PG, USD 8.20 sample**, and it replaced DNK. DNK's CNY 300 is the older sample PI. Pick one before paying.
- **Missing from A-D:** the LCSC connector order WM2610220847 (held: wrong phone number), the trunk IMU PCB (JLC Y11, held in the same batch as the rev G hat, so dropping rev G frees it as well as the ToF), the LSM6DSV16X × 3, the Kojo screw bags, the red LED and the filament (TPU + PLA).
- **Feetech W0021:** the 27 Oct PI named a personal account, so pay only the company account once Feetech confirms it in writing.

**Status:** HAVE = at 405 · ORDERED = paid or placed, not here · QUOTED = price in hand, unpaid · NO QUOTE.
**By Tue 10?** = can it physically be at 405 by Tue 10 Nov if Leif pays today (Sat 7)?

| # | part (per robot) | need for 5 | have | status | supplier | price | blocking | by Tue 10? |
|---:|---|---:|---:|---|---|---|---|---|
| 1 | HD-1910-C001 servo (15) + URT-2 | 75 | 15 (walking unit) | QUOTED | Feetech (Rose) | PI W0021 CNY 6,375 for 75 + URT-2 | **Leif's pay**. The 27 Oct PI named a personal account, so pay only the company account once Feetech confirms it in writing | **no**: ~1 week after payment. Ask Feetech whether 60 can ship from stock in 1-2 days |
| 2 | Arduino UNO Q 2 GB ABX00162 (1) | 5 | 1 | QUOTED | Huaqiangbei walk-in first, else Arduino Store | ≤ EUR 59.90 each, EUR 239.60 for 4 | **Leif's pay** (walk-in: someone goes Mon 9) | **yes** via walk-in; the store ships from the EU, too slow |
| 3 | hat rev F PCB, 4 layers (1) | 5 | 5 + stencil | HAVE | JLCPCB W2026101916538830 | USD 12.04, paid | whether "gerbers_Y4" is rev F (assembly step A0 photo) | yes |
| 4 | hat rev F parts, incl. 2 × 2x30 board-to-board (1 set) | 5 | **0** (the parcel at 405 is rev G) | QUOTED | LCSC WM2611020023 (lapsed) | USD 64.02 for 5 | **Leif places it again and pays** (B10) | **yes** if paid Sat 7 (1-2 days in Shenzhen) |
| 5 | connectors, housings, crimps, XT30U-F | 1 lot | 0 | ORDERED, held | LCSC WM2610220847 | ~USD 19 | **phone on the order is wrong**: change to +86 134 1009 9217 (Leif's LCSC account); paid or not is unknown | yes, once released |
| 6 | ToF VL53L8CX carrier (1) | 5 | 0 (in transit) | **SHIPPED 6 Nov**: bare ToF carrier PCBs Y9 × 5 + stencil, SF5146961573854 (JLC W2026102422472609); the 2 assembled (SMT026102264245) separately paid | JLCPCB | USD 78.64 for 2 assembled, paid; ~USD 118 for 3 more | arrival at 405 (1-2 days); 3 more assembled = Leif's pay, or hand-build on the Y9 boards | 2 assembled: as shipped. Y9 boards: **yes**, at 405 ~Sun 8-Mon 9 |
| 7 | trunk IMU PCB rev A (1) | 5 | 0 (in transit) | **SHIPPED 6 Nov 09:03**, SF5146961573854: Y11 × 5 + stencil. The rev G hat Y10 + stencil were refunded (JLC, Sophia, 6 Nov 15:39) | JLCPCB W2026102422472609 | USD 4.10, paid | arrival at 405 | **yes**, ~Sun 8-Mon 9 |
| 8 | LSM6DSV16X + 4-pin SH socket (1) | 5 | 2 | QUOTED (LCSC) | LCSC | price not on file | Leif's pay, in the same cart as #4 | yes, with #4 |
| 9 | 2S1P 18650 pack, XT30, BMS (1) | 5 | 1 | QUOTED | Ufine (Clara), Tenpower 30PG | USD 8.20 sample | **Leif's pay**; the payment route is Leif's call | maybe: a stocked sample ships in 1-2 days |
| 10 | bearing MR1622-ZZ (11) | 55 | 12 | NO QUOTE | Zoty (Rita) | USD 0.38 at 7.5k; small batch unknown | quote (draft 3/12). **USD 15 still owed** for the samples | maybe: Zoty samples took ~5 days. Huaqiangbei bearing stalls the same day |
| 11 | bearing 10×15×3 ZZ, ankles (2) | 10 | 3 (caliper-check: 3 mm) | NO QUOTE | Zoty | - | same as #10 | as #10 |
| 12 | screw bag: 116 M2×5, 11 M2×8, 4 M2.5×6, 3 standoffs, 3 washers, PH0/PH1 driver (1) | 5 | 1 (old samples) | NO QUOTE | Kojo (Gary, WeChat zjl) | - | quote (draft 4/13) | maybe; Huaqiangbei screws are the fallback |
| 13 | cable set: ToF SH6, IMU SH4, touch SH2, XT30 + KCD1 rocker (1) | 5 | 2 samples | QUOTED | Hooha (Deco) | USD 25 a set (sample). **USD 50 owed** for the 2 sample sets | the samples pass the fit check at 405 first, then Leif's pay | **no** for 3 new sets (factory make time) |
| 14 | servo leads 3P, 6 lengths: servo AMP2.0 plug to JST PHR-3 (6) | 30 | 0 | NO QUOTE | Hooha (draft 14) or DSServo | - | quote. **Fallback: make at 405** from the #5 crimps | yes via the fallback |
| 15 | IMX219 camera + M12 2.8 mm lens + FFC 22p-15p 125 mm (1 + 1) | 5 + 5 | 0 | NO QUOTE | Huaqiangbei walk-in; HBV (draft 17) for volume | ~USD 6 at 1k; FFC ~USD 1 | someone goes to Huaqiangbei Mon 9 (spec 36c4cba) | **yes** via walk-in |
| 16 | speaker 28 mm 8 Ω PH2.0 + mic 9745 SH1.0 (1 + 1) | 5 + 5 | 0 (samples asked) | NO QUOTE | Jiachuan (Hu) | free samples | quote (asked 5 Nov; draft 15 adds tiers) | maybe; Huaqiangbei speaker/mic as the fallback |
| 17 | red 5 mm flanged LED (1) | 5 | 0 | local | LCSC / Huaqiangbei | cents | - | yes |
| 18 | copper foil tape, touch pad | 1 roll | 0 | local | Huaqiangbei | cents | - | yes |
| 19 | filament: TPU 95A HF + ~1 kg white PLA (36 parts ≈ 370 g a set) | ~2 kg + 1 spool | ~350 g PLA, 0 TPU | on Leif's list | Taobao / local / SUNLU | - | Leif's pay | yes (same day) |
| 20 | foot contact | 0 | - | **dropped 5 Nov** (eb5c401: the walking policy doesn't read it; hat J10/J11 unfitted) | - | - | assembly confirms it stays dropped (asked 7 Nov) | - |

### What only Leif can do today (Sat 7) so Tue 10 holds as far as it can

1. Pay LCSC: place the rev F × 5 again (#4) with the LSM6DSV16X (#8), and fix the phone on WM2610220847 (#5).
2. Pay Feetech W0021 (#1), to the company account only. It still won't land by Tue 10, so robots #2-#5 move with it.
3. Pay ToF × 3 (#6), Ufine packs (#9), the filament (#19), and the USD 65 owed (Hooha 50, Zoty 15).
4. Name who walks Huaqiangbei on Mon 9 for the UNO Q (#2), cameras (#15) and, if Zoty or Kojo are slow, bearings and screws.

### What can't be at 405 by Tue 10 whatever is paid

The 60 servos (#1), 3 more ToF boards (#6) and 3 new cable sets (#13). Robot #1 doesn't need any of them: it runs on
the walking unit's servos, 1 ToF and a sample cable set. Robots #2-#5 follow the servo delivery, about a week after payment.

### Quote asks for business to send (drafts already in COST-AND-PRICE.md §4/§4b, questions only)

- #1 Feetech: draft 1 + 11, plus "can 60 ship from stock within 2 days, and which is your company account?"
- #10-#11 Zoty: drafts 3 + 12, together with the holding line on the USD 15.
- #12 Kojo: drafts 4 + 13.
- #13-#14 Hooha: draft 14 (sets without foot leads + the 6 servo leads).
- #15 HBV: draft 17. #16 Jiachuan: draft 15.
- #7 JLC: "please drop the rev G hat from W2026102422472609 and ship the rest (trunk IMU Y11)". This is a support chat on Leif's account, so Leif or business does it.

## F. Mass production: one row per BOM line (foreman/microduck.manager, 7 Nov, first pass)

Leif 7 Nov 11:36-11:38 CST: Huebot goes to mass production, "you need to understand how mass production, all different
things work at scale". Prices per robot come from microduck.supply's [COST-AND-PRICE.md](COST-AND-PRICE.md) §1/§3
(Q = written quote, L = list price, E = estimate). Moulds come from [docs/MOULDING-DFM-2026-11-02.md](docs/MOULDING-DFM-2026-11-02.md).
"Ask #n" is a draft in COST-AND-PRICE §4. **No MOQ or lead time below is a quote unless it names who said it.**

**Mark:** QUOTED (who) · ASK (business sends: WeChat for China, mail for others) · DECIDE (Leif or the named lane).

| # | line | factory (not market) | USD/robot at 1k / 10k | MOQ | lead time | tooling | mark |
|---:|---|---|---|---|---|---|---|
| 1 | 15 × bus servo HD-1910-C001 | Feetech (Rose); 2nd source DSServo ASM28 (Yunie) | 163.50 Q / 153.30 Q (USD 10.90 at 15k, 10.22 at 150k); the 1688 listing at CNY 45 would make it ~95 | unknown | 1688 listing: 7-day presale; volume unknown. Feetech said no to 100-150k/month | none (stock part) | **QUOTED** (Feetech, 13 Oct) + **ASK** #1/#11 (the 1688 price, capacity a month, company account) + **DECIDE** Leif: is DSServo ASM28 back in play (hold since 23 Oct; pass line ≤ 2.4 A stall, the HD-1910 measured) |
| 2 | 11 × MR1622-ZZ + 2 × 10×15×3 ZZ bearing | Zoty (Rita); ZMS, FreeRun as 2nd | 4.43 Q / 4.09 Q | unknown | ZMS: 30 days (stock) / 70 days (made) | none | **QUOTED** (Zoty, ZMS) + **ASK** #3/#12 (the 10×15×3 is new) |
| 3 | screw bag (116 M2×5, 11 M2×8, 4 M2.5×6, 3 standoffs, 3 washers) | Kojo (Gary) | 0.71 E / 0.71 E | unknown | unknown | none (drawing approved 1 Nov) | **ASK** #4/#13 (open since 1 Nov) |
| 4 | hat rev F, **turnkey PCBA** (4 layers, both sides) | JLCPCB; PCBWay, Bittele as 2nd | 12.00 E / 10.00 E | JLC none | unknown at volume | stencil (have); test fixture: none yet | **ASK** #5 (turnkey at 100/1k/10k, with the J10/J11 + RS-485 block left unfitted) |
| 5 | trunk IMU board, **turnkey PCBA** | JLCPCB (same order as #4) | 1.50 E / 1.50 E | - | - | - | **ASK** (add it to #5) |
| 6 | ToF VL53L8CX carrier, **turnkey PCBA** | JLCPCB; chip from ST via Future (USD 4.80 at 3.6k reel) or LCSC | 8.94 Q / 7.15 Q | reel 3,600 (Future snippet) | unknown | - | **QUOTED** (LCSC chip, expired 27 Oct) + **ASK** (renew; Future reel price; add the carrier to #5) |
| 7 | camera IMX219 + M12 lens + FFC 22p-15p | HBV / Huiboshijie (Joanna); Dechuangxin, Dongxin as 2nd; Huiber | 10.50 Q / 9.30 Q (1688 lists from CNY 30.5 = ~4.30) | unknown | unknown | lens holder is a printed part (row 13) | **QUOTED** (Huiber) + **ASK** #6/#17 with the camera spec (36c4cba) |
| 8 | speaker 28 mm + mic 9745, with leads | Jiachuan (Hu); mic maker MOQ 2k | 0.29 L / 0.29 L | mic: 2k | unknown | none | **ASK** #15 |
| 9 | **one harness supplier** for all cables: ToF SH6, IMU SH4, touch SH2, XT30 F-F + KCD1 rocker, **and** the 6 servo leads | Hooha (Deco) or Huamao (Linda) | 3.80 Q (Hooha, without the servo leads) or 0.85 Q (Huamao, without XT30) + servo leads 0.65 E | unknown | unknown | crimp tooling at the factory | **QUOTED** (Hooha 1k, Huamao 1k) + **ASK** #7/#14 (the full set from one supplier, foot leads out, servo-native plug end) + **DECIDE** manager: Hooha vs Huamao once both quote the same set |
| 10 | LED, copper foil touch pad | LCSC / the harness supplier | 0.10 E | - | - | - | none needed |
| 11 | Arduino UNO Q 2 GB (assembled robot only; the kit buyer brings one) | ICKEY (authorised in China), RS, Arduino OEM desk | 48.00 L / 48.00 L | unknown | unknown | - | **ASK** #8 + **DECIDE** Leif: kit only (buyer brings the UNO Q) or assembled robot too |
| 12 | 2S1P 18650 pack + BMS + XT30 (**outside the US only**) | Ufine (Clara); CM Batteries (EVE 25P) as 2nd | 7.20 Q / 6.90 Q (CM 5.61 / 5.21) | unknown | unknown | none | **QUOTED** (Ufine, CM) + **ASK**: UN38.3 test report + MSDS for the exact pack + **DECIDE** Leif: a battery in any box at all (no batteries to the US, 26 Oct) |
| 13 | **30 rigid printed parts → injection moulds** (ABS; PC-ABS for legs, hips, neck) + 4 TPU parts | HLH (Daisy); a 2nd toolmaker not yet named | printed today 25.50 Q at 1k (Quixotic) / moulded: no quote | tool = one-time | tools typically weeks (no quote) | **mould versions: only the top head shell** (v0.5.0-mould, done 2 Nov). 6 parts are near-mouldable; 23 need a redraw (draft ≥ 1°, walls 1.5-3 mm); hips and yaw-roll need side actions | **ASK** #10 (HLH tooling + per-set at 1k/10k, family moulds) + **DECIDE** microduck-assembly: redraw order and date for the other 29 parts |
| 14 | TPU soles, jaw-soft, soft mouth top | HLH (overmould or 2-shot) or keep printing / cast | no quote | - | - | 2-shot tool or silicone cast | **ASK** (with #10) |
| 15 | **final assembly + test line** (1.5 h build, servo ID + zero, 2-min walk test) | not chosen: a Shenzhen EMS doing box build (Ming's company only if Leif raises it with him) | 11.30 E (~USD 6/h line rate) | unknown | unknown | test fixture (servo ID + zeroing jig + walk mat): not designed | **ASK** (2 EMS box-build quotes + Ming through business) + **DECIDE** Leif: kit (buyer assembles, no line) or assembled robot |
| 16 | **packaging**: mailer FEFCO 0427 203×123×68 + EVA tray with 15 servo pockets, manual card | Packshion (Kevin) / Chief Color quoted the box; Shanghai Custom Packaging (Eric) for EVA; YUTO for scale | ~1.70 E | unknown | unknown | dieline ready (huey-kit/packaging/out); EVA cutting die | **QUOTED** (Packshion, Chief Color box) + **ASK** Eric for the EVA insert (needs the item-size sketch, from microduck-assembly) |
| 17 | **certification**: US FCC Part 15B (unintentional radiator; the UNO Q radio module carries its own grant), EU CE (EMC + RED because of the radio, RoHS, WEEE), UK UKCA, battery UN38.3 + MSDS, and toy rules **if** sold as a toy (EN 71 / ASTM F963 + CPC; the kit is meant for 14+) | a Shenzhen test lab (none chosen) + the US customs ruling (docs/CBP-RULING-REQUEST-2026-10-22.md) | one-off ~USD 2,400 for the US (FCC scan 1,500 + broker 400 + US responsible party 500); CE/UKCA not costed | - | lab weeks (no quote) | - | **ASK** 2 labs (FCC + CE + UKCA for a kit holding a pre-certified radio module; toy or not at 14+) + **DECIDE** Leif: which markets first, and the legal setup (sales on hold since 26 Oct) |
| 18 | freight + duty | DDP forwarder (SHIPPING-US) | in COST-AND-PRICE §2 (12.5 % duty) | - | sea ~5 weeks / air ~1 week (est) | - | **ASK** 2 DDP forwarder quotes when a volume is set |

### Decisions only Leif can make (each one changes several rows)

1. **Kit or assembled robot** (rows 11, 15): the kit needs no line and no UNO Q; assembled needs both.
2. **Servo second source** (row 1): keep DSServo on hold, or let it quote an HD-1910-matched winding.
3. **Markets and the legal setup** (rows 12, 17): US first (no battery), or the EU/UK too (CE/UKCA, battery possible).
4. **Moulds** (rows 13-14): go for tooling once HLH quotes, or keep printing up to a set volume.

### Recommendations sent to Leif via lead (7 Nov)

1. **Kit first.** It needs no line and no UNO Q in the box, and lands at USD 259 against 365 assembled at 1k. Assembled later.
2. **Let DSServo quote** an HD-1910-matched winding (stall at or under 2.4 A), samples only, bench-tested first.
3. **US first**, no battery, after the legal setup. EU/UK once the first 100 sell.
4. **Print up to 100, quote moulds now, tool at ~1k** once the prototypes pass. Redraws of the 5 near-mouldable parts were asked of microduck-assembly on 7 Nov.

### What business sends first (in this order)

Feetech #1/#11 → JLC turnkey #5 (hat + IMU + ToF together) → HLH #10 → harness, the full set from one supplier (#7 Huamao + #14 Hooha) → camera #6/#17 → 2 labs + 2 EMS box-build quotes → Kojo #4/#13 → Zoty #3/#12 → Jiachuan #15 → ICKEY #8 → Ufine UN38.3 report.

### Send status (business, 7 Nov)

- **Sent today on WeChat:** Hooha (Deco), Kojo (Gary).
- **Waiting for the gated leif@ce-net.com sender** (rust-stack builds it 8 Nov; Leif's no-China rule covers the Swedish account): HLH, JLC turnkey, Huamao, HBV, Zoty, Jiachuan, ICKEY, the China labs, EMS.
- **Waiting for Leif to be off the Mac:** Feetech (Rose), Zoty names. DSServo goes by WeChat if that's its thread.
- **Labs:** an EU or US lab on the FCC recognized list can do FCC 15B + CE + UKCA and can be asked from the Swedish account now. EMS box-build stays in Shenzhen, so it waits for 8 Nov.
