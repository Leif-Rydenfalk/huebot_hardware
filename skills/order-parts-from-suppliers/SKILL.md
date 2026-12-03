---
name: order-parts-from-suppliers
description: Build a purchasing list for one or more Huebots and prepare the PCB assembly order from the repository's BOM files. Use when someone wants to source, quote or order parts.
---

# Order parts

**Never pay or submit an order.** Prepare the list or the cart and stop; the person buys.

## Sources

- Parts, quantities, public prices with dates: [`BOM.md`](../../BOM.md)
- Cable lengths: [`BOM.md#cable-set`](../../BOM.md#cable-set)
- Companies and public websites: [`BOM.md#suppliers`](../../BOM.md#suppliers)
- Contacts, quoted prices, quote templates: [`SUPPLIERS.md`](../../SUPPLIERS.md), [`docs/SUPPLIERS-CRM.md`](../../docs/SUPPLIERS-CRM.md)
- Specifications to buy against: [`docs/BOM.md`](../../docs/BOM.md)

## Steps

1. Ask how many robots, which country, and whether the person has a printer and a Feetech URT-2 (one per workshop).
2. Multiply the per-robot quantities. Suggest spares as a separate line, not folded into the quantity.
3. Re-read current prices on the seller pages. The BOM prices are dated list prices. A dash means there is no single public listing: quote against the specification.
4. Check the easy mistakes:
   - Ankle bearing is 10 × 15 × **3** mm (not the 4 mm MR6700).
   - Servo is **HD-1910-C001**, 15 per robot.
   - Battery: 2S1P 18650, XT30 male, BMS ≥ 15 A continuous / 30 A peak, at most 20.6 × 38.4 × 71 mm wrapped.
   - The project does not ship batteries to the US; check local shipping rules for lithium packs.
   - Radxa Zero 3W is for the design path only, not needed for the v0.7.x build.
5. Output a table: part, quantity, specification, seller, link, price, date read.

## PCB assembly: hat rev F

Files: [`PCBA/UnoQHatRevF.kicad_pcb`](../../PCBA/UnoQHatRevF.kicad_pcb), [BOM](../../PCBA/BOM/UnoQHatRevF-bom.csv) (LCSC numbers), [placement](../../PCBA/CoordinatePoint/UnoQHatRevF-pos.csv). Gerbers are **not** in the repository; export them with KiCad 10:

```bash
mkdir -p /path/to/out
kicad-cli pcb export gerbers -o /path/to/out/ PCBA/UnoQHatRevF.kicad_pcb
kicad-cli pcb export drill   -o /path/to/out/ PCBA/UnoQHatRevF.kicad_pcb
```

(These two commands were not run when this skill was written: check the output in a Gerber viewer.) The board needs all four copper layers, assembly on both sides, and the two 2 × 30 1.27 mm headers.

Tell the buyer: rev F boards have been fabricated but not yet assembled and validated ([status](../../PCBA/README.md)). Order small.

## PCB assembly: trunk IMU board rev A

Ready-made in [`PCBA/trunk-imu/out/fab/`](../../PCBA/trunk-imu/out/fab/): `trunk_imu-gerbers-jlcpcb.zip`, `trunk_imu-bom-jlcpcb.csv`, `trunk_imu-cpl-jlcpcb.csv`.

## When writing to a supplier

Draft only; the person sends. Start from the template under the part in `SUPPLIERS.md`. Include part number or specification, quantity, drawing or file, delivery country. Promise no payment, quantity or date. This repository is public (supplier details are published on purpose): ask the owner before adding a new contact or quote.
