# electronics/rev-c

The rev C custom PCB and electronics package for Microduck: what the electronics are, whether
each part of them works, how they work, and what still blocks an order.

Written 2026-09-24 by `foreman/win-3f6c`, merging four passes made the same day. The source
documents in `../` belong to other sessions and were read, never changed.

| file | what it is |
|---|---|
| [STATUS.md](STATUS.md) · [STATUS.html](STATUS.html) · [STATUS.pdf](STATUS.pdf) | **start here.** Verdict per subsystem, what blocks ordering, how the signal and power paths work, Leif's pin question answered with the numbers, readiness to order, open items |
| [DATASHEET.md](DATASHEET.md) · [DATASHEET.html](DATASHEET.html) · [DATASHEET.pdf](DATASHEET.pdf) | ratings, every pinout, bus protocol and timing, power budget, BOM with LCSC codes and prices, mechanical notes |
| [block-diagram.svg](block-diagram.svg) · [.png](block-diagram.png) | the whole system: battery, both boards, Radxa, camera, IMU, audio, ToF, 15 servos on their branches, the neck cable |
| [power-tree.svg](power-tree.svg) · [.png](power-tree.png) | every power stage with the current it carries and the rating it carries it against, plus the fall table |
| [neck-cable-pinout.svg](neck-cable-pinout.svg) · [.png](neck-cable-pinout.png) | every conductor: gauge, signal, current, verdict, and why 3 pins is not enough |
| [diagrams.py](diagrams.py) | regenerates all three SVGs. stdlib only, hand-built SVG. `python3 diagrams.py` |

Rebuild the pages:

```
python3 diagrams.py
rsvg-convert -w 1700 block-diagram.svg -o block-diagram.png    # and the other two
python3 ../../tools/md2html.py STATUS.md DATASHEET.md
```

## The one-line answer

Pins are not the problem — 301 bytes per 20 ms tick is 19.1 % of one wire and the Radxa header has
11 spare pins. Current is: the head feed is 6.28 A through a 4 A contact, and the fix is a 6-pin
neck cable with doubled power plus the head board first in the head chain.

## Read next

`../TWO-BOARDS-REV-C.md` (the design decision), `../SIGNALS-PIN-BUDGET-REV-C.md` (the signal
work in full), `../CONTROLLER-PARTS-REV-C.md` (the part list as first compiled), and
`../order-2026-09-24/` (the NOT READY verdict, Joey's inspection list, the hand-assembly
sequence and the order settings).
