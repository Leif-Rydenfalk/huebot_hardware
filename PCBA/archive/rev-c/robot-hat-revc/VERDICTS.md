# The fifteen rows, answered on the head board rev C route

2026-09-25, the head-board lane. Every row below is answered for **this
board**; rows that live on the trunk board or in the harness say so and are
carried over unchanged from `../STATUS.md` section 2.

`../STATUS.md` is another session's file and was read, never changed.

| # | subsystem | verdict on this route | evidence |
|---|---|---|---|
| 1 | servo bus data | **WORKS** | one half-duplex wire, `R6 = 33 R` fitted, SN74LVC1G126 driver and 1G125 receiver, `board.py` NETS `dxl/DATA` and `DATA_BUF`. The 301 B / 20 ms arithmetic is unchanged: `../SIGNALS-PIN-BUDGET-REV-C.md` section 5 |
| 2 | Radxa 40-pin header | **WORKS** | 24 of the 40 pins are netted, exactly the rev C allocation in `../SIGNALS-PIN-BUDGET-REV-C.md` section 3.1. Pin 36 (converter power-good) is now free: the TPS62933 in stock is the SS variant and has no PG pin, and PG on a rail that powers the reader is of little use anyway |
| 3 | trunk MCU STM32G031F6P6 | **WORKS**, not on this board | trunk board |
| 4 | IMU LSM6DSV16X | **WORKS**, not on this board | trunk board. The head IMU (BMI088) is deleted here |
| 5 | audio MAX98357A + ICS-43434 | **WORKS as drawn** | `U4` MAX98357AETE+T (LCSC C910544, 27 373 in stock) on I2S3 SDO/BCLK/LRCK; `U5` ICS-43434 (C5656610, 1 620) on SDI. Both share the four I2S3 pins and need no MCLK and no I2C. SD_MODE through 620 k = (left/2 + right/2), datasheet tables 5 and 6. **U5 is on the BOTTOM face**: it is a bottom-port microphone, so its 0.5 mm NPTH opens upward into the head cavity rather than into the 8.5 mm gap over the Radxa |
| 6 | ToF VL53L8CX | **WORKS** | `J5` BM06B-SRSS-TB 6-way (C160392): GND, 3V3, SDA, SCL, INT, LPn |
| 7 | neck cable, 6-wire | **WORKS, and better than 79 %** | the pin order is unchanged; the connector and the gauge changed with row 8. 45 % at rated load, 91 % at stall. `NECK-CONTRACT.md` |
| 8 | head feed connector | **FIXED** | was TE 292133-6, 4 A a contact against 6.39 A at stall = 160 %. Now **JST B6P-VH(LF)(SN), LCSC C160314**, 26 565 in stock at $0.2189, JST's own 7 A with AWG #18. `sim/power-revc.py` measures `i_neck_contact_A` in every scenario: at or under 7 A in 14 of 15 |
| 9 | head 5 V converter | **FIXED for the input range; the output ceiling is the residual** | was a Pololu D30V30F5 whose input range starts at 5.0 V while the bus reaches 4.42 V and 3.68 V. Now **TPS62933DRLR, LCSC C3200405**, 39 359 in stock at $0.5943, **3.8 V to 30 V in, 3 A out**, SOT-583 — a footprint KiCad ships, which the TPS63070's VQFN-15-HR does not. `v_conv_in_V >= 3.8` passes in 12 of 15 scenarios; all three failures are the 0.25 ohm pack, where the rail has already collapsed and nothing on the board is in specification. 3 A also covers the Radxa's unmeasured draw, which a 2 A part does not |
| 10 | per-branch PTC fuses | **WORKS only as harness protection**, unchanged | one PTC (`F1`, SMD1812P300TF/16, C702820) and it is in the CONVERTER feed only, where the legitimate maximum is 2.02 A and it cannot nuisance-trip. The servo branches are NOT fused: a PTC there is not selective, which is `../STATUS.md` 5.5's own finding |
| 11 | reverse polarity + main switch | **FIXED on this board** | `Q2` and `Q3`, two AON6407 (C13899, 8 753 in stock) common-source back to back in the whole head feed. `R20` 100 k holds both gates at GND so they conduct; `C20` 100 nF ramps them in 10 ms; bridging `JP2` pulls the gates to the source and opens the feed. 12 mOhm in series: `p_fets_W` measures 0.81 W at rated load and stays under 2.00 W in 14 of 15 scenarios |
| 12 | NP-F550 battery | **CANNOT DETERMINE**, and it is not promoted | nothing here measured a pack. It is the single largest term in every voltage this deck reports: at 0.02 ohm the servo terminals hold 6.02 V, at 0.12 ohm they fall to 4.37 V. One measurement settles it: log the pack's terminal volts while a 3-servo stall steps the current, R = dV/dI |
| 13 | HD-1910 lead and plug | **CANNOT DETERMINE**, and it is not promoted | no servo is in hand; Noah pre-ordered 15 from a factory that has not started producing. The lead gauge is an assume in `sim/power-revc.py` (22 AWG) and says so |
| 14 | battery spring contacts | **CANNOT DETERMINE**, and it is not promoted | trunk board; no pack has been measured with a caliper |
| 15 | bus direction control | **FIXED** | `JP1` is `SolderJumper-3 ... Bridged12` with pad 1 = TXEN_AUTO, so the board ships in Feetech's own auto-direction mode (HD-1910 spec p.7/7): `Q1` MMBT3906, `R4` 10 k, `R5` 20 k, and **`R7` = 1 k FITTED** — rev B marked that pull-up DNF and the circuit cannot work without it. `R6` is 33 R, not 0 R. `R2` 10 k holds TXEN low through reset, so the U-Boot console on UART2 cannot reach the bus |

## What still blocks an order

1. **The pack's internal resistance** (row 12). Twenty minutes with a DMM.
   Every voltage in `sim/power-revc.py` hangs on it, and 12 of its 21 failing
   assertions are the servo-terminal voltage at pack resistances this board
   cannot influence.
2. **The Radxa's own 5 V draw** (`../STATUS.md` B3). Fifteen minutes with a
   USB power meter. It decides whether the TPS62933's 3 A is comfortable or
   marginal, and it is the only number behind the converter choice that is
   still a vendor recommendation rather than a measurement.
3. **The Radxa header's pitch** (`../STATUS.md` B5). One caliper across pins
   1 and 3, one minute, on the board the operator already has. If it is 2.0 mm the
   whole hat is scrap. Pollen's own HAT mounts a 2.54 mm socket
   (`../../SIMPLE-2026-09-24/POLLEN-HAT-CHECK.md`), which is strong evidence
   but is not the caliper.
4. **The FNR6045 land pattern.** `footprints/robot_hat_revc.pretty` carries a
   DERIVED land for the inductor, not a vendor drawing: Sunlord's series sheet
   is not fetchable from here and LCSC's datasheet link for C168072 returns
   HTML. The pads are cut to the series' stated 6.0 x 6.0 mm body with its
   1.8 mm terminals 2.2 mm apart. One caliper on one part closes it.
5. **The trunk board's connector** (`NECK-CONTRACT.md`). Both ends of the neck
   cable have to be the same family.
