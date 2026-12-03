# Round 1 of rev B, reviewed

Written 2026-09-18, after build 8 of round 1. The review below is the reviewer's,
and every number in it was measured on
`out/microduck_head_board_revb.kicad_pcb` as round 1 saved it. It is kept
because round 2 is answering it item by item, and because six of its findings
are the reason parts of the board moved.

Verdict on round 1: **FAIL**. KiCad DRC showed 0 errors, 5 warnings and 1
unconnected item; the layout meter showed FAIL.

## What the review found

1. **U4 pin 4 had no ground.** The BMI088's pin 4 sat on a 0.25 mm2 island of
   F.Cu ground with no via on it. KiCad listed it as the one unconnected item.
   `bond()` had reported "0 pads bonded, 3 refused" for U4 and nothing acted on
   that line.
2. **8 surface ground pads were more than 1.0 mm from a ground via**, against
   DESIGN.md R17: U4.2 2.64 mm, U4.4 2.30, U4.6 1.81, C1.2 3.34, J5.MP 1.86,
   U5.6 1.55, U5.21 1.47, U5.33 1.27 (the exposed pad's own centre).
3. **Rails narrower than their class.** HAT_3V3 necked to 0.15 mm for 3.9 mm
   and to 0.20 mm for 4.4 mm; SPK_P_C and SPK_N_C ran 0.15 mm for 2.6 and
   3.0 mm, against a 0.3 mm class. KiCad's DRC does not grade net-class width,
   so "0 errors" did not cover it. All 134 vias were 0.3/0.6 mm where
   DESIGN.md section 4 says 0.30/0.80 for the power classes, and the board had
   no via current check at all.
4. **Decoupling too far from three pins.** C8 6.24 mm from codec pin 25, C16
   3.71 mm from U6 pin 5, C7 3.66 mm from U4 pin 11, against 3.0 mm. U6 sat at
   the board edge 38.5 mm of copper from the 1.8 V pin it feeds.
5. **82.8 mm of signal copper on the ground plane**, against the 30 mm R17
   allows: the I2C bus alone was 69.0 mm with 14 vias (SDA) and 65.9 mm with 12
   (SCL), and MICBIAS used 10 vias for 3 pads. The bottom render showed about
   25 slots cut through the plane.
6. **Three dangling stubs**, two silkscreen violations, 17 hidden references,
   and 10 visible references sitting on the wrong part or up to 15.1 mm from
   their own.
7. **The BOM could not be ordered.** 3 of 28 lines had an LCSC number; two
   lines had no part number at all; JP1, J2 and TP1 are copper and were listed
   as fitted.

## Six things the review settled that DESIGN.md had called CANNOT DETERMINE

Recorded here because round 2 relies on them:

- GPIO3_C4 has a default pull-down (the Radxa schematic names it GPIO3_C4_d).
- The 1G125 pin order, the MMBT3906 pin order and the BMI088 pad numbers match
  Pollen's KiCad board.
- The D30V30F5 drops about 320 mV at 2.5 A and switches at about 700 kHz.
- Every header pin function rev B uses matches the Radxa pin record.

## What round 2 did about each item

| item | round 2 |
|---|---|
| 1 | U4's ground pins stub north into the F.Cu fill with two flanking vias; the meter's `gnd_via` row PASSES with two written exemptions |
| 2 | the exposed pad's vias moved in line with the ground pins; `bond()` fixed for pads wider than 2 mm; `gnd_via` row added to the meter |
| 3 | `class_width` and `via_current` rows added to the meter; both PASS |
| 4 | 19 parts fixed by hand against the pin they serve; the `decoupling` row and the placer's `couple` row both PASS |
| 5 | the header corridor, the 3.3 V trunk and the I2C lanes are laid by hand; the plane is down to 99 mm, still over the limit |
| 6 | `prune_dangling()` written; silkscreen at JLCPCB's 1.0 mm minimum; an assembly drawing carries the 34 references that have no legible spot |
| 7 | 13 LCSC numbers read out of Pollen's own BOM for the official HAT; BOM-NOTES.txt names the 13 fitted lines that still have none |
