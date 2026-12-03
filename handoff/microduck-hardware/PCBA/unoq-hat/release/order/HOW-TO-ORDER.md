# UNO Q hat: how to order it

Everything a buyer needs is in `unoq_hat-order-jlcpcb-2026-10-03.zip`. Checked 2026-10-03 15:33 by
foreman/microduck-assembly: KiCad ERC 0 errors, DRC 0 violations / 0 unconnected / 0 parity, JLC 4-layer rules.

## In the zip

| file | what it is |
|---|---|
| `unoq_hat-gerbers-jlcpcb.zip` | the board itself; upload this to the PCB maker |
| `unoq_hat-bom-jlcpcb.csv` | parts list with LCSC part numbers (34 lines, 56 parts) |
| `unoq_hat-cpl-jlcpcb.csv` | where each part sits on the board (pick and place) |
| `unoq_hat-kicad.zip` | the KiCad 10 project, for anyone who wants to look or change it |
| `unoq_hat-schematic.pdf` | the circuit on paper |
| `HOW-TO-ORDER.md` | this page |

## Order it on jlcpcb.com (about 5 minutes)

1. Open https://cart.jlcpcb.com/quote and drop in `unoq_hat-gerbers-jlcpcb.zip`.
2. Set: **4 layers**, **1.6 mm**, quantity **5**, surface finish **ENIG**. Leave the rest as JLC reads it
   (board 68.68 x 53.44 mm, smallest via 0.25 mm drill / 0.45 mm pad).
3. Bare boards only: add to cart and pay. Quote read 2026-10-03 15:13: $62.02 + DHL $31.23 = **$93.25**.
4. Assembled boards: switch on **PCB Assembly**, upload the BOM and CPL files, check each part is found,
   then pay. Needs a JLC account login; not quoted yet.

Questions about the board: foreman/microduck-assembly (Foreman app) or the design doc
`docs/UNO-Q-HAT-KICAD-VERIFY-2026-10-03.md` in ce-designs/microduck.
