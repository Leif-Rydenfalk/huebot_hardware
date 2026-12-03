# robot-hat-revc — the Microduck head board, rev C

65 x 30 mm, **four layers**, on the Radxa Zero 3W 40-pin header, for 15 Feetech
HD-1910-C001 bus servos. Drawn 2026-09-25 from the rev C specification in
`../STATUS.md` and `../DATASHEET.md`, which belong to other sessions and were
read, never changed.

```
ce-pcb/bin/pcb electronics/rev-c/robot-hat-revc/board.py           build + fab
ce-pcb/bin/pcb electronics/rev-c/robot-hat-revc/board.py --no-fab  skip gerbers
python3 tools/place_check.py                                       placement
python3 tools/bom.py                                               BOM + cost
python3 tools/lcsc.py detail C3200405 ...                          live prices
ce-spice/bin/spice run sim/power-revc.py                           power check
```

| file | what it is |
|---|---|
| `board.py` | the board. Outline, parts, the net table, the net classes, the hand-laid power copper, the four planes, the router, DRC, the layout meter and the fab files |
| `NECK-CONTRACT.md` | **read this first if you are drawing the trunk board.** The neck pinout is unchanged; the connector family and the wire gauge are not |
| `VERDICTS.md` | the fifteen rows the operator asked for, answered on this route, each with the file that measures it |
| `sim/power-revc.py` | the power path from pack to servo terminal, and the row 8 / 9 / 11 limits, as a cespice deck |
| `tools/lcsc.py` | live LCSC part check; `out/lcsc.json` holds stock, the price ladder and the fetch time of every line |
| `tools/place_check.py` | courtyard overlaps, hole rooms and edge clearance in pure Python, before KiCad starts |
| `tools/bom.py` | BOM, pick-and-place and the cost at 10 and 100 units |
| `footprints/robot_hat_revc.pretty` | the two land patterns KiCad does not ship: the TE AMP CT 292133-3 (carried over from rev B unchanged) and the Sunlord FNR6045 inductor |

## What rev C changes, and which verdict row it closes

| row | rev C as drawn | this board |
|---|---|---|
| 8 head feed connector | TE 292133-6, 4 A a contact against 6.39 A at stall | **JST B6P-VH**, 7 A a contact with 18 AWG. 91 % at stall, 45 % at rated load |
| 9 head 5 V converter | Pololu D30V30F5, input range starts at 5.0 V | **TPS62933DRLR**, 3.8 V to 30 V in, 3 A out, SOT-583 |
| 11 reverse polarity + switch | nothing | **two AON6407 common-source back to back** in the whole head feed, gates at GND through 100 k, 10 ms soft start, JP2 opens the feed |
| 15 bus direction | ships Hi-Z, R7 marked DNF, R6 = 0 R | **JP1 bridged 1-2 = TXEN_AUTO**, Feetech's own circuit from the HD-1910 spec p.7/7, **R7 = 1 k fitted**, R6 = 33 R |

Deleted with the codec: the TLV320AIC3104, the 12 MHz oscillator, the 1.8 V
LDO, FB1 and the electret bias network. Deleted with the head IMU: the BMI088
and its address straps — the policy's IMU is on the trunk board. The
MAX98357A and the ICS-43434 replace them on the same four I2S3 pins.

## Why four layers made the layout tractable

Rev B spent five layout rounds and 77 signal vias finding its way across its
own 5 V run on two layers. On four there is no such run:

```
F.Cu    parts, short signal runs, the hand-laid power copper
In1.Cu  one solid GND plane - the return path under every F.Cu signal
In2.Cu  VBAT_SW south (y 1.0 to 16.6) and V5 north and east
B.Cu    the rest of the signals, GND fill in what is left
```

There is deliberately **no GND pour on F.Cu**. The ground is In1.Cu, and a top
fill would only fight the power copper for room; every top-side ground pad
gets its own via instead (`plan.bond`).

## Measured on this board, 2026-09-25

| check | tool | result |
|---|---|---|
| DRC | KiCad 10.0.6 `pcb drc` | **0 violations, 0 unconnected, 0 schematic parity** (`out/drc.json`) |
| layout meter | `cepcb.meter` | unrouted **0**; placement outline and courtyards PASS; 189 vias, 882.9 mm of track (`out/meter.md`) |
| placement | `tools/place_check.py` | 53 parts, 0 courtyard, hole-room or edge problems |
| power | `sim/power-revc.py` on ce-spice | **84 of 105 assertions PASS** over 15 scenarios and 7 limits (`out/power-summary.txt`) |
| parts | `tools/bom.py` over live LCSC rows | 45 fitted lines, 0 without an order code, **$9.59 a board at 10, $7.75 at 100** |
| fab | `kicad-cli` | 4 copper gerbers, drill (251 hits, 7 tools, smallest 0.300 mm), BOM csv, 46-row pick-and-place |

Three things the numbers do not say by themselves:

1. **`build-summary.json` still lists `open_joins` for `i2s3/BCLK`.** That is
   the router's own bookkeeping going stale after `prune_dangling` removed a
   stub; KiCad's connectivity says the net is whole and the meter's `unrouted`
   row agrees. Where they disagree, KiCad is the authority.
2. **18 designators are on the fab layer instead of the silkscreen**
   (`silk_refs_hidden`). Rev B's reviewers called that out, and it is a real
   cost at rework time. It is the price of a 65 x 30 mm board with 53 parts
   on it; the fab layer carries all of them and so does `out/fab/*-pos.csv`.
3. **The ICS-43434 is 41 % of the parts bill** at $3.17 in hundreds. If the
   microphone matters less than the price, that is the line to look at first.
