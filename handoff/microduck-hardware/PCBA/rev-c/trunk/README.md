# rev-c/trunk — the Microduck rev C trunk board

The battery end of the robot, drawn. Board 2 of rev C; the head board is
[`../robot-hat-revc/`](../robot-hat-revc/) and belongs to another session. The
contract between them is the six-conductor neck pinout in
[`../DATASHEET.md`](../DATASHEET.md) §3.5, and it lands here as J1.

Drawn 2026-09-25 by `foreman/win-eb47`'s child. Every part on it was checked
live at LCSC the same day; nothing is typed from memory.

| file | what it is |
|---|---|
| [board.py](board.py) | the board. Schematic, placement, routing, DRC, gerbers, BOM, CPL. Decisions T1–T11 are at the top of the file with the alternative each one beat. |
| [tools/lcsc.py](tools/lcsc.py) | `detail` / `search` against LCSC's own product service; writes `out/lcsc.json` with stock, the price ladder and the fetch time |
| `out/lcsc.json` | what LCSC served on 2026-09-25 |
| `out/top.svg`, `out/bottom.svg` | the board, both sides |
| `out/fab/` | gerbers, drill, BOM, pick-and-place, and `ORDER-NOTES.txt` |

```
python3 board.py            # build, check, plot, fab
python3 board.py --bom      # the BOM and the 1/10/100-board cost
python3 board.py --self-test
python3 tools/lcsc.py detail C13899 C529333 ...
```

## What it is

76.0 × 26.0 mm, four layers, T-shaped. The 45.8 × 4.6 mm tongue at the bottom
is the pocket the `banana-contact/` board was measured into; the body above it
holds the rest.

- **Pack in.** Three gold pads on the back take the NP-F550's own springs,
  then a 10 A fuse in a holder.
- **Reverse polarity and the main switch, from one pair of FETs.** Two AON6407
  P-channel common-source back to back. An SPDT slide switch ties the gates to
  the source (off) or to ground through 100 kΩ (on), which gives the 10 ms
  soft-start ramp and costs 84 µA. That is row 11.
- **Surge.** An SMBJ8.5A at the star, after the FETs on purpose.
- **Bulk.** 2 × 220 µF SMD polymer + 2 × 22 µF X5R.
- **The IMU and the bus.** An LSM6DSV16X on SPI1 and an STM32G031F6P6
  answering as bus device ID 200. The driver enable is on a hardware pin (PA1),
  not a software GPIO, and a 10 kΩ pull-down holds the driver off through
  reset. R6 = 33 Ω. That is row 15.
- **Four ports.** Neck (6-way, power doubled), left leg and right leg (5-way,
  power doubled), bench (3-way, the one port with a PTC).
- **Battery sense.** 100 k / 47 k into ADC_IN0, 2.686 V at a full pack.

## What this board changed from the rev C paper design, and why

Each of these was found by checking the paper against a live source, and each
one is argued in full in `board.py`.

| # | the paper said | measured | what this board does |
|---|---|---|---|
| T5 | three 4 A PTCs, one per port | the neck's rated branch is 6.28 A and each leg's is 4.50 A (§5.2) — all three nuisance-trip while it walks | no PTC on any power branch. `../STATUS.md` §5.5 had already reached this. One 10 A fuse, one 3 A PTC on the bench port. |
| T6 | 470 µF polymer, C19270649 | LCSC serves it as `Plugin,D6.3xL12mm` — a through-hole can, 12 mm tall, in a cavity whose largest free cube is 12 mm, and not machine-placeable | 2 × C46550461, 220 µF SMD, 7.7 mm tall, 35 720 in stock |
| T7 | PA0 = driver enable, PA1 = IMU INT1 | `board-contract.json` records that as a FAIL: "source firmware uses PA1=DIR and PA0=IMU_INT" | PA1 = enable, PA0 = pack sense, IMU INT1 moves to PA11. Two firmware lines. |
| T10 | TE 292133-6 and -5 | both are **stock 0** at LCSC today; only the 3-pin and 2-pin of that family have stock | the land is drawn at the contract pitch and the stock problem is recorded as an order blocker |

## What still blocks an order

1. **Q1/Q2's land pattern.** The AON6407 datasheet has no package outline and
   LCSC's own descriptor disagrees with the package name on page 1. Pull the
   AOS DFN5X6 drawing or JLCPCB's land for C13899 and re-run. This is the one
   where a wrong land is a dead board.
2. **The 5- and 6-position neck and leg housings are out of stock.** JST PH
   drops into the same holes and is 2 A a contact against TE's 4 A, so it is a
   bench stand-in, not a substitute.
3. **The pack contacts.** Pitch and handedness are both unmeasured. One caliper
   and one DMM on a real NP-F550 close row 14; until then the board says so on
   its own back.
4. **The body outline is not checked against the trunk shells.** The tongue is
   measured; the 76 × 21.4 mm body above it is decision T1.
5. Six more lands (D1, C1/C2, F1, SW1) are family patterns rather than vendor
   drawings, and none of them is passed to `confirm()`, so the DRC reports them
   as unconfirmed rather than passing quietly.

## Read next

[`../STATUS.md`](../STATUS.md) §5 (the power tree, decision by decision),
[`../DATASHEET.md`](../DATASHEET.md) §3.2, §3.4, §3.5, §5 and §7.2,
[`../../SIMPLE-2026-09-24/README.md`](../../SIMPLE-2026-09-24/README.md)
(the community board's driver-enable lesson), and
[`../../banana-contact/board.py`](../../banana-contact/board.py) (where the
pocket and the 4.000 mm pitch come from).
