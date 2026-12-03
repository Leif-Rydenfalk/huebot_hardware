# The neck cable, as the head board rev C draws it

Written 2026-09-25 by the head-board lane. The trunk board in `../trunk/` is
drawn in parallel and this page is the interface between them. **The pin order
is unchanged from `../DATASHEET.md` section 3.5. The connector family and the
wire gauge are not, and the trunk board has to match both.**

## What is unchanged

| # | signal | why it is where it is |
|---|---|---|
| 1 | VBAT | half the head feed |
| 2 | VBAT | the other half |
| 3 | GND | half the return |
| 4 | GND | the other half |
| 5 | DATA | the half-duplex servo bus, 1 Mbps, 16 devices |
| 6 | spare | held back on purpose |

Straight through, 1 to 1, 200 mm, and it has to survive 340 degrees of neck
yaw. Head board J2 pin 1 mates trunk board J1 pin 1.

## What changed, and why

**The connector.** Rev C drew TE 292133-6, whose contact is rated **4 A**
(te.com product page, fetched 2026-09-24). Doubling the power conductors puts
3.14 A on each at rated load, which is 79 %, and **6.39 A on each at stall,
which is 160 %**. That is verdict row 8, WILL NOT WORK, and doubling does not
fix it because the stall current is the number the contact has to survive.

The head board now carries **JST B6P-VH(LF)(SN), LCSC C160314** — 6 positions,
3.96 mm pitch, 23.7 x 8.5 mm body, 9.4 mm above the board. JST's own series
page rates the VH contact **10 A with AWG #16 and 7 A shrouded with #18**
(quoted in `../SIGNALS-PIN-BUDGET-REV-C.md` section 6). 26,565 in stock at
LCSC at $0.2189 each in fives, read 2026-09-24.

**The wire.** Rev C's neck power conductors were 22 AWG. VH takes #22 to #16,
and the rating that makes row 8 pass is the **#18** one, so conductors 1 to 4
go to **18 AWG**. Conductors 5 and 6 stay 26 AWG; they carry under 40 mA.

| | rev C as drawn | head board rev C as built |
|---|---|---|
| connector | TE 292133-6, 4 A a contact | JST B6P-VH, 7 A a contact with #18 |
| power conductors | 22 AWG | **18 AWG** |
| rated load, per contact | 3.14 A = **79 %** | 3.14 A = **45 %** |
| stall, per contact | 6.39 A = **160 %** | 6.39 A = **91 %** |

Measured, not asserted: `sim/power-revc.py` reports `i_neck_contact_A` in
every scenario. It is at or under 7 A in 14 of 15, and the one that exceeds it
(7.48 A) is the 0.25 ohm pack, where the rail has already collapsed to 0.07 V
and nothing on this board is in specification anyway.

## What the trunk board has to do

1. Fit **the same JST B6P-VH** (or its mating S6B/VHR housing family) at its
   own J1, not TE 292133-6.
2. Size its own neck-side copper for 18 AWG crimps.
3. Keep the pin order above. A cable with VH at one end and TE at the other is
   buildable and is exactly the kind of thing nobody notices until the first
   robot is wired.

If the trunk lane has a reason to keep TE, say so here and the head board
changes instead — one connector, one BOM line, one placement. What must not
happen is the two boards shipping with different families.
