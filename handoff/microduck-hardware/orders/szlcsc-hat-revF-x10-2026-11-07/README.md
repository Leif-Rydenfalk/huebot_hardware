# szlcsc.com order: Huebot hat rev F × 10 + trunk IMU × 10 (7 Nov 2026)

> **STOP, 7 Nov (lead + microduck-assembly):** the first `upload.csv` (3408fab, now `upload-WRONG-VARIANT-DO-NOT-ORDER.csv`)
> was built from the 22 Oct x5 BOM, a different rev F variant (PAM8302, SMD PH-SM4 sockets). It lacks 15 parts of the
> boards Leif holds (b870092: TPS61088 + coil, MAX98357A, 5 A fuse, BAT54H, XT30UPB-M, B2B-PH-K, caps, resistors).
> Nothing was placed or paid from it by microduck.manager. **Order only:**
> 1. `upload-CORRECTED-b870092.csv`: the 10 hats, checked by microduck-assembly against mac-keeper's KiCad export of b870092.
> 2. `upload-ADDON-imu-boards-and-leads.csv`: what (1) leaves out, which is the 10 separate trunk IMU boards (8 LSM6DSV16X, 2 are at 405;
>    10 BM04B; 20 × 100 nF) and the wire-side housings, crimps and XT30U-F for 10 robots' leads.
> The text below describes the wrong file and is kept as the record.

Leif 7 Nov 12:12 CST, via lead (goal lead-11070510-1125): "START A WEEK AGO!!! get this done! and never wait on my
approval." **Order now** on szlcsc.com (LCSC China, same C-numbers), delivered to TroubleMaker room 405. If paying needs
Leif's tap (Alipay / WeChat Pay), send him only the pay link with one line. Tracking goes to him.

- `upload.csv` (47 lines, szlcsc BOM upload "LCSC Part Number,Quantity"):
  - 2 × `../hat-revF-2026-10-22/hat-revF-lcsc-bom-x5.csv` (the x5 rev F BOM named in docs/HUEBOT-PCBS-2026-11-06.md; incl. 20 × C191721 2x30 board-to-board)
  - 2 × `../hat-revF-2026-10-22/lcsc-upload.csv` (hand parts, housings, crimps, XT30U-F for 10). This doesn't depend on the held WM2610220847.
  - trunk IMU × 10: 8 more LSM6DSV16X (2 are at 405), 10 × BM04B-SRSS-TB, 20 × 100 nF
- **Check before paying (5 minutes):** `../ming-package-2026-11-01/huebot-hat-revF-x5-lcsc-upload.csv` differs from the x5 BOM used here on 5 lines (C160390 / C54102331, C25744 / C60490, C27011). microduck-assembly confirms which is right for rev F b870092. Any out-of-stock line: take the szlcsc pin-compatible substitute and note it here.
- Delivery: TroubleMaker, room 405, phone 18922812057 (the ship-to in the Ming package). **Not** the 8610099217 typo that holds WM2610220847.

## CORRECTION (foreman/microduck-assembly, 7 Nov 04:3xZ): upload.csv is the wrong variant

`upload.csv` was built from a 22 Oct x5 list (PAM8302, SMD PH-SM4 sockets). The boards Leif holds are **b870092**,
whose exact BOM is `build-book/hat-revF/unoq_hat-bom.csv` (mac-keeper's KiCad export). Against it, `upload.csv`
**lacks 15 parts on the board**: TPS61088 C87357, FXL0630 2.2 µH C167218, MAX98357A C910544, 5 A PTC C2844238,
BAT54H C426769, XT30UPB-M C428721, B2B-PH-K C131337, 4.7 µF C19666, 47 nF C82219, 6.8 nF C1542, 300k C25774,
150k C25755, 113k C25746, 18k C25762, 1M C26083; and holds parts NOT on this board: PAM8302 C113367, S3B/S4B/S2B-PH-SM4
C265101/C265102/C295747 (the PHR/SHR housings, crimps and XT30U-F are cable parts, not board parts).
**Use `upload-CORRECTED-b870092.csv`** (10 boards straight from the exact BOM; 0402 at 100, small parts at 50).

## ADDON check (foreman/microduck-assembly, 7 Nov 05:0xZ)

`upload-ADDON-imu-boards-and-leads.csv`: the 3 trunk IMU lines are right (the board is exactly LSM6DSV16X + BM04B +
2 × 100 nF). **The SH 1.0 mm housings (C2962277 SHR-06V, C2909165 SHR-02V, C2962275 SHR-04V) have no SH crimps**:
C5292557 is a PH 2.0 crimp and does not fit them. Drop the 3 SH housing lines (Hooha's cable sets bring the SH leads
ready-made) or add SH crimps (SSH-003T-P0.2 type). SHR-02V: feet are dropped, so mic + touch = 4 ends per robot.
PHR-3 / PHR-2 / XT30U-F / PH crimps are fine as a backup.

## Stock check 8 Nov 11:2x CST (foreman/microduck.supply, LCSC product data for all 58 lines × 10)

57 of 58 lines are in stock at the ×10 quantity. **C23733** (CL05A475MP5NRNC, 4.7 µF 0402, at C1) has 0 in stock, so it's swapped in `upload-CORRECTED-b870092.csv` for **C368809** (CL05A475KP5NRNC: same Samsung part, ±10 % instead of ±20 %, 10 V X5R 0402, 1,278,600 in stock). Estimated cart total at LCSC prices: **about USD 204** before shipping. The tightest stock lines: C3169786 FFC 205, C2909165 700, C191721 1,504, C160390 1,525, C87357 3,166 (all well above our need).

**8 Nov:** TPS61088 (C87357) raised to 20 for 10 boards (the ti.com product page returns 404, so it may be retiring; assembly m:6445c264). **Correction (business m:1f529f74): TPS61089 is an 11-pin VQFN (2.0 × 2.5 mm), NOT pin-compatible with the 20-pin RHL.** The 20 TPS61088 are the bridge; a real drop-in or a footprint change for U10 is assembly's to find before the next revision.

**TPS61088 supply plan (assembly m:8f5b832e, lead m:3b644d98):** nothing extra is bought now. 20 go into this 10-board order once a board is proven. If TI confirms NRND or obsolete, a lifetime buy of ~200 while LCSC (3,166) and TI (26,416) still hold stock, as a decision for Leif. The next hat revision moves U10 to a part with a live product page (footprint + layout change, assembly).

**J3 test part (assembly m:5963f5f5):** 5 × JUSHUO AFC01-S22FCA-00 (C262668, ~USD 0.10, 15,160 in stock) in the ADDON file. The signal pads match J3, the nails land ~70 % on our mounting pads, and the latch flips differently, so one goes on board #2 as a test. The first boards keep TF31 (C3169786).
