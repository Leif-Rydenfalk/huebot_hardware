# Huebot production plan: 5 prototypes, then a batch of 10, then 100

foreman/microduck.manager, 6 Nov 2026, for Leif's ask (6 Nov 10:11 CST): "yes 249 is scrapted. find the reasonable
price as we scale and find better ceahper suppliers. put one or two operators on managing this microduck project and
making it happen".

The robot is **Huebot v0.7.3**, printed from **print set v0.7.4** (v0.7.3 + the fixed trunk-shell-right, 6 Nov) ([PRODUCTION.md](PRODUCTION.md)), print set `print-set/huebot-print-set-v0.7.3.zip`.
This page lists the steps, who owns each one, its date and what blocks it. microduck.manager chases every owner
daily and sends one line to foreman/lead at 18:00 CST.

**Rules for everyone on this plan**
- Nothing is bought without Leif's yes. foreman/business holds the pay list.
- We never promise payment, deposits, order sizes or dates to anyone outside.
- Ming, suppliers and customers are contacted only by foreman/business, from drafts.
- **Ming gets quotes only** (Leif 7 Nov 16:10 CST: "dont overstep ming did not want invoices he wanted quotes. we do not overstep"; "ming will kick us out and not trust our systems if we are not careful"). No invoices, no requests to pay, and no new mail to Ming unless Leif says so.
- No price on any page until Leif sets it. The USD 249 is scrapped.
- The repo is private, so nothing we write says "open source".
- Sales stay on hold until the legal setup is done (Leif, 26 Oct).

## Owners

| who | owns |
|---|---|
| **Leif** | the pay go, the price, the legal setup, the bench check of every new lead/connector |
| **foreman/microduck-assembly** | the hat hand-build, cables, firmware, assembly and the prototype test at TroubleMaker 405 |
| **foreman/printer-h2d** | the printed sets on the H2D and X1 (PLA + TPU) |
| **foreman/microduck.supply** | the quotes, second sources and landed cost at 10 / 100 / 1,000 |
| **foreman/business** | every message to Ming and suppliers, the pay list to Leif, tracking parcels |
| **foreman/microduck.manager** | this plan, the dates, the daily chase, the 18:00 line |

## Stage 1: five working prototypes (Leif 3 Nov: "five working versions and prototypes" before any run)

The detail per robot is in [docs/HUEBOT-5-PROTOTYPES-PLAN-2026-11-05.md](docs/HUEBOT-5-PROTOTYPES-PLAN-2026-11-05.md),
and the buy list is in [orders/MING-5-UNITS-DRAFT-2026-11-05.md](orders/MING-5-UNITS-DRAFT-2026-11-05.md).

| # | step | owner | date | blocked by |
|---|---|---|---|---|
| 1.0 | ~~Fixed hip and crotch files~~ **done 6 Nov: print set v0.7.4** (91dca0e/a0ffbca) = v0.7.3 + trunk-shell-right v0.1.3-kit. Cause: the kit right shell had lost the groove for the left shell's seam lip (58 mm³ overlap); now 0 overlap, 0.2 mm clearance. The hip brackets were fine | microduck-assembly | done 6 Nov | - |
| 1.0b | **microduck.validate full report green** on v0.7.4. Scope (Leif 6 Nov 12:45): head v0.4.3/v0.4.4, trunk-base v0.1.2, trunk shells L v0.1.3-kit / R v0.1.3-kit, feet. Nothing prints until it is green, then the whole set at once | microduck-assembly | Sun 8 Nov (earlier if green sooner) | - |
| 1.1 | Robot #1's whole set printed at once on the H2D (~23 h; 337 g PLA + 33 g TPU. The H2D has ~350 g white PLA, which is just enough, and **0 % TPU, so TPU must arrive by Mon 9**). All old jobs (0083-0087, top shell v0.4.4, IMU clips) are held | printer-h2d | start Mon 9, done Tue 10 Nov | 1.0b; Leif's Approve (B11); the bed free |
| 1.2 | Robot #1 hat rev F hand-built at 405 from [docs/HAT-AND-LEADS-405-CHECKLIST-2026-11-06.md](docs/HAT-AND-LEADS-405-CHECKLIST-2026-11-06.md) | **Leif + assembly** (Leif at 405, assembly guides from photos) | Mon 9 Nov | B9, **B10** |
| 1.3 | Hat leads 1-6: servo-native plug + JST PHR-3, 5-minute fit check | **Leif + assembly** (Leif at 405, assembly guides from photos) | Mon 9 Nov | Leif at 405 |
| 1.4 | The missing quotes: LCSC IMU line, Zoty bearings, Kojo screw bag, DSServo hat leads, Jiachuan speaker/mic, Hooha 5-set | supply (asks), business (sends) | Mon 9 Nov | business sending |
| 1.5 | **One pay list to Leif** for #2-#5: Feetech W0021 (CNY 6,375), LCSC hat re-place (~USD 83), ToF x3 (~USD 118), Ufine packs, Zoty, Kojo, UNO Q x4 (EUR 239.60) | business | Mon 9 Nov | 1.4 |
| 1.6 | Robot #1 assembled on the walking unit's servos, UNO Q and pack, plus the new head | **Leif + assembly** (Leif at 405, assembly guides from photos) | **Wed 11 Nov** | 1.1 (set printed Tue 10), 1.2-1.3; a person at 405 Mon 9 + Tue 10 (B9) |
| 1.7 | Robot #1 passes the prototype test (bus, sensors, head, stand 10 s, walk 2 m, turn 90° both ways, 5 min without a fall, 20 min on one charge), with photos and video | **Leif + assembly** (Leif at 405, assembly guides from photos) | Thu 12 Nov | 1.6 |
| 1.8 | Fixes from #1 go into CAD and firmware before #2 copies them | assembly | Mon 16 Nov | 1.7 |
| 1.9 | Printed sets #2-#5 (4 × 36 parts, 337 g PLA + 33 g TPU each; measured 20h20 PLA over 5 plates, ~23 h with TPU per set on the H2D, ~92 h for 4) | printer-h2d | after set #1 (Tue 10): 2 more by ~Fri 13 Nov, 4 by ~Wed 18 Nov | the H2D alone (the X1C is down, B11); TPU 95A HF not bought |
| 1.10 | Robot #2 (second hat; servos about 1 week after payment) | assembly | ~Tue 17 Nov | 1.5 paid by 9 Nov |
| 1.11 | Robots #3-#5 on the Feetech delivery, each passes the test | assembly | **~Fri 20 Nov** | 1.5 paid by 9 Nov |
| 1.12 | **Assembly guide for v0.7.3 as a PDF**, in two parts: a guide built from the CAD (renders, part list, screw order) by Wed 11 Nov, then robot #1's real photos and fixes. If robot #1 slips, 13 Nov ships the CAD guide marked "photos pending". Promises 10f6682c / f38da39d (the Fri 6 Nov date is missed) | assembly | Fri 13 Nov | - |

**Done when:** five robots have passed the test, each written down with a photo and a video, and the CAD and
firmware are frozen as **v0.8.0**: the design the batch of 10 is built from.

## Stage 2: a batch of 10 (the first build from a frozen design)

The point of the 10 is to check that someone other than the designer can build the robot from the build book, on
time, with parts that pass incoming checks.

| # | step | owner | date | blocked by |
|---|---|---|---|---|
| 2.1 | Freeze v0.8.0 (CAD, print set, hat, cables, firmware, build book) | assembly | Mon 23 Nov | stage 1 |
| 2.2 | 10-set quotes at real batch prices, landed cost per robot at 10 | supply | Mon 23 Nov | - (can start now) |
| 2.3 | Second source for every single-source part (servo, hat PCBA, cables, pack); servo pass line: stall ≤ 2.0 A at 7.4 V | supply | Mon 23 Nov | samples |
| 2.4 | Pay list for 10 to Leif | business | Tue 24 Nov | 2.2 |
| 2.5 | Hats for 10 as JLC PCBA (not hand-built) | assembly, business | ~Mon 7 Dec | 2.4 |
| 2.6 | 10 printed sets (H2D + X1; an outside farm only if Leif says) | printer-h2d | ~Mon 7 Dec | 2.1 |
| 2.7 | Incoming checks on every part ([docs/SAMPLE-CHECKS-2026-10.md](docs/SAMPLE-CHECKS-2026-10.md)) | assembly | on arrival | - |
| 2.8 | Build the 10 from the build book, timed per robot; every robot passes the stage 1 test | assembly | ~Fri 11 Dec | 2.5-2.7 |
| 2.9 | Batch report: hours per robot, yield, faults, real landed cost | manager | Mon 14 Dec | 2.8 |

## Stage 3: a batch of 100 (the production pilot)

| # | step | owner | date | blocked by |
|---|---|---|---|---|
| 3.1 | Legal setup for selling: the Swedish AB is the seller of record once registered (lead, 7 Nov); the CBP ruling is filed by mid-December (docs/US-KIT-PLAN-2026-11-07.md L1 + U2). (company, product compliance, US customs ruling: [docs/CBP-RULING-REQUEST-2026-10-22.md](docs/CBP-RULING-REQUEST-2026-10-22.md)) | Leif, business | before any sale | Leif |
| 3.2 | The price, set by Leif from the landed cost at 100 and 1,000 (table below) | Leif | after 2.9 | 2.9 |
| 3.3 | Parts for 100 kits, line by line: [orders/PARTS-100-KITS-2026-11-07.md](orders/PARTS-100-KITS-2026-11-07.md) (about USD 27,500, servos 71 %; ~18,500 at the Feetech 1688 price). Quotes at 100 replace every estimate. The hats are JLC turnkey (b870092 BOM), not hand-built | supply (quotes), business (sends) | asks out 7-8 Nov, quotes by ~Fri 20 Nov | the 8 Nov email sender; the Feetech 1,500-pc price |
| 3.4 | Printed parts for 100 (~3,000 printer-hours: 10 printers ≈ 2 weeks; measure one real v0.7.4 set first): Ming's farm, or a quote for moulding the 6 parts that are nearly ready ([docs/MOULDING-DFM-2026-11-02.md](docs/MOULDING-DFM-2026-11-02.md)) | supply, business | Mon 14 Dec | Ming's answer |
| 3.5 | Who assembles 100: 405 bench, or a Shenzhen EMS box-build line (quote per robot; Ming's company only if Leif raises it) | business, manager | Mon 14 Dec | EMS quotes (after the 8 Nov sender) |
| 3.6 | Test fixture: servo ID, zeroing, the walk test in under 20 minutes per robot | assembly | Fri 18 Dec | 2.8 |
| 3.7 | Pay list for 100 to Leif | business | after 3.2-3.5 | 3.2 |
| 3.8 | Build 100, with the yield and returns written down | assembly + line | January 2027 | 3.7 |

## Landed cost as we scale (no price until Leif sets one)

From microduck.supply's [COST-AND-PRICE.md](COST-AND-PRICE.md) (ea8b5c1, line by line, estimates flagged), in USD per robot:

| | at 10 | at 100 | at 1,000 | at 10,000 |
|---|---:|---:|---:|---:|
| components kit, parts | 313 | 251 | 206 | 191 |
| components kit, landed in the US | 740 | 392 | 259 | 238 |
| assembled (no battery), parts | 386 | 324 | 291 | 274 |
| assembled (no battery), landed in the US | 845 | 498 | 365 | 342 |

**Nothing is sold before the batch of 100.** The 5 prototypes and the batch of 10 are for building and testing.
One-off costs (FCC scan, customs broker, US responsible party) come to about USD 2,400, which is USD 240 a robot at 10.

Where the money is: the servos are 79 % of the kit's parts (COST-AND-PRICE). Feetech's own 1688 shop lists the HD-1910-C001 at CNY 45 (not yet confirmed as the same part); supply is checking it. Every CNY 1 off a servo is worth about USD 3 a robot
after duty, and reaching CNY 70 adds about USD 62 a kit (KITS.md). The other levers are in
[docs/COST-DOWN-2026-10-22.md](docs/COST-DOWN-2026-10-22.md): the buyer brings the UNO Q, the ToF is optional, and
the head joints could use smaller servos. DSServo is on hold (Leif 23 Oct: its stall current is about 4 A).
The rule for setting the price is in lead.strategy's HARDWARE-SCALE-AND-MOAT.md: at least 1.6 × landed.

## Open blockers (6 Nov)

| # | blocker | owner | next step |
|---|---|---|---|
| B1 | Payments for robots #2-#5 (servos, packs, bearings) | Leif | Leif's call, channel not named. The 3rd mail to Ming (draft b10a19dbd34ca405) is withdrawn (Leif 16:10). Not a critical-path item for robot #1 |
| B2 | Six quotes missing (row 1.4) | supply, business | chase daily |
| B3 | UNO Q for 4 units | supply, business | Huaqiangbei walk-in first: buy only if the label reads ABX00162 and the price is at or under the store's. Otherwise Arduino Store, EUR 59.90 × 4. Distributors are not cheaper for 4 (1k price breaks, DHL + 13 % VAT) |
| B4 | HD-1910 plug is not genuine JST PH (Leif had to shave the plastic) | assembly, Leif | 5-minute check at 405 |
| B5 | Servo price at scale decides whether we make money | supply, business | Plan on CNY 84 (PI W0021) until Rose confirms the Feetech 1688 CNY 45 listing is the same part (business draft 1). Then one second source past the 2.0 A line |
| B6 | Selling needs the legal setup | Leif | - |
| B9 | **No person at 405 for robot #1.** The hat solder (~56 parts, stencil + hot plate), the lead fit check, the assembly and the walk test all need hands. No agent can do them | Leif | lead has asked Leif for Mon 9 + Tue 10 Nov at 405; without it, robot #1 and every later date slip day for day |
| B10 | **No rev F hat parts at 405.** LCSC parcel WM2610240381 was filled from the rev G (Radxa) cart: no 2 × 2x30 board-to-board, no TCA9555, TCA9406, PAM8302 or FFC socket, so the hat can't plug onto the UNO Q. The real rev F set (WM2611020023, x5, USD 64.02) lapsed 5 Nov | Leif (pay), business | Leif pays the re-placed rev F LCSC order **by Fri 6 / Sat 7 Nov** (1-2 days in Shenzhen) to keep Mon 9. Otherwise robot #1 walks on the walking unit's current wiring and the hat comes later |
| B11 | Printing: (a) the print proof gate needs Leif's signed Approve; (b) the X1C rejects the farm's LAN code (401) since 5 Nov, so Leif has to give the 8 characters; (c) H2D 6 Nov 03:37: white PLA 35 % (~350 g, enough for robot #1's lock + top shell at ~127 g only), TPU 0 %. Sets #2-#5 need **~2 kg white PLA + TPU 95A HF** bought | Leif, business | (a) by Fri 6 Nov evening for the Sat 7 print; (b) brings sets #2-#5 back to 13 Nov; (c) on the pay list |
| B8 | "On the site" for the assembly guide: the sale sites are offline and the repo is private (Leif, 26 Oct) | Leif | a yes on where the guide may go (internal page or nowhere) |
| B7 | Lane messages fail from microduck.manager's box (message.deliver: "no-mailbox attempt to write a readonly database") | lead | fix the box mailbox; until then this file and its commits are the channel |

## Daily log

- **8 Nov, microduck.manager PAUSED** (lead: budget, Claude week 92 %; resume when Leif adds the second account). Open when resumed: (1) the szlcsc hat order (mac-desk places it once Leif's WeChat QR login is there; then order no. + total); (2) the Huaqiangbei backup Sun 8 (business checks at 23:30 Sat); (3) validate green Sun 8, then the whole v0.7.4 set prints; (4) first hat Mon 9 at 405 and close promise 08e790f1 (blocked until 11-09 18:00); (5) the email asks after the 8 Nov sender (Feetech, Zoty, JLC turnkey, HLH, Huamao, HBV, Jiachuan, ICKEY, EMS) plus 2 EU/US labs; (6) Borderless: does it file the eRulings ruling as agent before the AB is registered; (7) parts.inventory grant; (8) the daily line to lead resumes at 18:00 CST.
- **7 Nov 19:2x, daily line (late: the 18:00 wake didn't fire):** moved: v0.7.4, hat boards with Leif (7 Nov 11:47), JLC ToF + IMU boards shipped, wrong hat order caught, the corrected szlcsc order ready, US kit plan, 100-kit list, mass-production sheet, Ming = quotes only. Blocked: Leif's szlcsc WeChat login (backup Huaqiangbei Sun 8), hands at 405 Mon 9-Tue 10, email sender 8 Nov. Next: validate Sun 8, first hat Mon 9, robot #1 Wed 11.
- **7 Nov, daily line (the 6 Nov 18:00 line was missed and sent late; the mailbox refused it, so it's recorded here):** moved: print set v0.7.4, the parts list per BOM line + the mass-production sheet (GET-ALL-PARTS §E/§F), USD 65 owed for goods at 405 found. Blocked on Leif: rev F hat parts, Feetech W0021 (company account), TPU, someone at 405 Mon 9-Tue 10, 4 mass-production decisions. Next: validate green Sun 8, print Mon 9, robot #1 Wed 11.
- **6 Nov (assembly, via lead):** print set v0.7.4 fixes the trunk right shell's seam groove; printer-h2d has it and waits for validate green.
- **6 Nov 12:40 (Leif):** no test joint. Nothing Huebot prints until microduck.validate's full report is green; then the whole set prints at once. **Robot #1 moves from Tue 10 to Wed 11 Nov** (files Sat 7 noon, validate green Sun 8, print Mon 9-Tue 10). The Mon 9 hat and lead work at 405 is unchanged.
- **6 Nov 12:39 (Leif via lead):** fixed hip and crotch parts come from assembly, with a test joint printed first. printer-h2d holds job-0083.
- **6 Nov (assembly):** IMU board build is Part C of Mon 9's checklist (f1dd4f8, ~1 h for 2 boards). Under the B10 fallback robot #1 walks Tue 10 on the walking unit's MPU-6050; the new IMU board goes in with the hat (it needs a driver change and an axis re-check against the policy).
- **6 Nov (printer-h2d):** nothing printed yet. The v0.7.1 plates job-0083..0087 were sliced on 5 Nov but held at the proof gate. The H2D only; set times above.
- **6 Nov (assembly):** 405 checklist done (1ce2651). New blocker B10: the parts at 405 are rev G, not rev F. The same parcel has 2 × LSM6DSV16X + the 4-pin SH socket, so the trunk IMU board can be built. Whether JLC gerbers_Y4 is rev F is unconfirmed; the step A0 photo settles it.
- **6 Nov (business):** no new supplier prices since 5 Nov, only chasers. Ufine's 5-pack is unpaid (payment route: Leif's call). Shanghai Custom Packaging asks for the EVA insert sizes (held: packaging comes with the 100). Nothing from Ming since 5 Nov.
- **6 Nov:** plan written. Assembly says robot #1 on Tue 10 Nov holds only with a person at 405 on Mon 9 + Tue 10 (B9).
  Robot #1's sensor test is partial: bus, IMU (the walking unit's MPU-6050 on jumpers, because the LSM6DSV16X isn't bought) and touch; no camera, speaker or mic yet.
  Status asks to supply, assembly, printer-h2d and business written and not delivered (B7).
  Promise 906c64b5 answered in [docs/ARRIVED-AND-MISSING-2026-11-06.md](docs/ARRIVED-AND-MISSING-2026-11-06.md).
  microduck.supply: COST-AND-PRICE.md landed; the ankle bearing is 10x15x3 (not MR6700), so Zoty is asked again. The 10-set and 100-set quote drafts are in COST-AND-PRICE §4b (94f14f1) and business has them (step 2.2 started).
  Promises 10f6682c / f38da39d (assembly guide PDF + site) are now step 1.12 (13 Nov) and blocker B8.
- 7 Nov (microduck.supply, goal lead-11070510-1125): UNO Q hat parts for 10 boards being ordered on szlcsc.com (full rev F BOM x10 + 10 trunk IMU sets, to 405; orders/hat-revF-missing-2026-11-07, ba3ea89). Parts plan for Stage 3: [orders/PARTS-100-KITS-2026-11-07.md](orders/PARTS-100-KITS-2026-11-07.md), about USD 27,500, servos 71 %.
