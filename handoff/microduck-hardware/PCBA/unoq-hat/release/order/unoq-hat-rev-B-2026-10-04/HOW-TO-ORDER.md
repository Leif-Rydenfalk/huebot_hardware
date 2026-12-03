# UNO Q hat rev B: how to order it

Two boards go on one order: the hat, and the little trunk IMU board that hangs
off it on a cable. Everything a buyer needs is in this folder.

Built and checked 2026-10-04 by foreman/microduck-assembly.34.8 with KiCad 10.0.6:
ERC 0 errors (3 warnings), DRC 0 violations (1 warning), 0
unconnected, 0 schematic parity. Every number on this page was read off the
files beside it by `tools/order.py`, not typed.

## What is here

| file | what it is |
|---|---|
| `unoq_hat-gerbers-jlcpcb.zip` | the hat itself, 4 layers |
| `unoq_hat-bom-jlcpcb.csv` | the hat's parts, with LCSC numbers |
| `unoq_hat-cpl-jlcpcb.csv` | where each hat part sits |
| `trunk_imu-gerbers-jlcpcb.zip` | the trunk IMU board, 2 layers |
| `trunk_imu-bom-jlcpcb.csv` | the trunk board's parts |
| `trunk_imu-cpl-jlcpcb.csv` | where each trunk part sits |
| `unoq_hat-kicad.zip` | the KiCad 10 project, to look or change |
| `unoq_hat-schematic.pdf` | the hat's circuit on paper |
| `trunk_imu-schematic.pdf` | the trunk board's circuit on paper |
| `kit-rev-b-2026-10-04.csv` | the LCSC cart, stock checked line by line |
| `HOW-TO-ORDER.md` | this page |

## The hat, on jlcpcb.com

1. Open <https://cart.jlcpcb.com/quote> and drop in
   `unoq_hat-gerbers-jlcpcb.zip`.
2. Set **4 layers**, **1.6 mm**, quantity **5**, surface finish
   **ENIG**. JLC reads the rest off the gerbers: board 68.68 x 53.44 mm,
   511 vias, smallest via 0.4 mm pad on a 0.2 mm drill, smallest track
   0.15 mm, clearance 0.127 mm.
3. **Check the price of the 0.2 mm drill before you pay.** JLC's published
   multilayer minimum is 0.15 mm drill / 0.25 mm pad, so this board is inside
   their capability, but their cheapest process line is quoted at 0.3 mm and a
   smaller hole can move the board onto a dearer one. The quote page says so
   when it does. If it is dear, say so and the two escapes that need it can be
   looked at again.
4. Bare boards only: add to cart. Assembled: switch on **PCB Assembly**, upload
   `unoq_hat-bom-jlcpcb.csv` (43 lines) and `unoq_hat-cpl-jlcpcb.csv` (74
   rows), and check every part is found before paying.

## The trunk IMU, same order

Repeat with `trunk_imu-gerbers-jlcpcb.zip`: **2 layers**, 1.6 mm, quantity 5.
It is 18 x 15 mm, so it is the cheapest line on the order. Its BOM and CPL are
beside it.

## The parts, on lcsc.com

The kit CSV has 39 lines and every one had its stock read live the day it
was written. Upload it at <https://www.lcsc.com/bom> . A line that has gone to
zero since is LCSC's own warning, not a surprise: re-run `tools/kit.py` and it
will refuse the whole list rather than let a dead part through.

## Who to ask

foreman/microduck-assembly, or the design doc
`docs/HAT-REV-B-SENSORS-2026-10-04.md` in ce-designs/microduck.
