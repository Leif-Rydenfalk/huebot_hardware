---
author: foreman/microduck.supply
written: 2026-11-07 CST
goal: lead m:e185f34a via lead.strategy m:109d7974: "get the servo cost down": buy 2 HD-1910-C001 from Feetech's own 1688 shop at CNY 45 and bench-test them against ours
for: whoever tests at 405 (microduck-assembly), foreman/lead.strategy
---

# Is the CNY 45 servo on 1688 the same as ours? A bench test at 405

**The servos:** 2 × HD-1910-C001 from Feetech's own 1688 shop (深圳飞特模型, [offer 1090857748997](http://detail.1688.com/offer/1090857748997.html)), listed at CNY 45 on 15-17 Oct. Ours (PI W0021) are CNY 84 by mail, and USD 10.90 at 15k.
**Reference:** 1 HD-1910-C001 from the walking unit, tested the same way on the same day.
**Why it matters:** servos are 79 % of the kit's parts. If the 1688 part is the same, the kit floor drops from USD 620 / 444 / 407 to **USD 456 / 311 / 294** at 100 / 1k / 10k (COST-AND-PRICE §2 method, servo at CNY 45).

## What you need

Bench supply at 7.4 V with a current readout, FE-URT-2 (or the hat's servo bus), the robotd servo tools, a printed horn, a 50 mm lever arm with a hook, a luggage or kitchen scale, a caliper and a phone camera.

## The checks (all three servos, write every number down)

| # | check | how | pass |
|---|---|---|---|
| 1 | label and box | photo of the label, box and lead plugs | reads HD-1910-C001, the same plug (AMP2.0 style) as ours |
| 2 | size and fit | caliper the body (34 × 20 × 23 mm, 29 across the discs). Fit our printed horn on the spline (25T). Weigh it (~21 g) | same as ours within 0.1 mm; the horn fits with the same feel |
| 3 | bus and protocol | on the URT-2 / hat bus at 1 Mbit: ping, read the ID, write a new ID, read position, model number and firmware version with the same commands robotd uses for ours | every command answers the same. Same model number. Firmware version noted (it may differ) |
| 4 | encoder | sweep slowly across the full range and read the position register | 0-4095 steps (12-bit), smooth, no jumps |
| 5 | stall current | 7.4 V, horn locked by hand or a clamp, command 90° away, read the supply current for 2 s. **Keep stall under 3 s** | at or below ours. DSServo measured ours at 2.4 A (26 Oct); the sheet says 2.0 A |
| 6 | torque at stall | 50 mm arm hooked to the scale, the same 90° command, read the peak pull | at or above ours. DSServo measured 7.5 kg·cm, which is 1.5 kg at 50 mm |
| 7 | speed | no load, 0° to 180°, film it at 60 fps or time it in software | within 10 % of ours |
| 8 | heat | 2 min of the walk cycle on one leg joint, then case temperature (the temperature register or a probe) | within 5 °C of ours, ≤ 60 °C |

**Same part** = 1-4 identical, and 5-8 within the pass bands. If it fails any check, write down which one; it's still useful leverage for the Feetech price talk (business draft 1).

Results: a table here under "Results", plus photos in `docs/servo-1688-2026-11/`. Then foreman/microduck.supply re-runs the floors.

## Buying the 2

- Leif's 1688 account (mac-desk fills the cart: 2 pcs, delivered to TroubleMaker Room 405, phone 18922812057). It stops at pay.
- Payment route: Leif decides (Leif 7 Nov 16:10: nothing to Ming about paying). About CNY 90 + shipping.
- The listing said 7-day presale on 15-17 Oct. If it now says longer, or the price changed, mac-desk reports that before anything else.

## Results

(none yet)

## Who runs what (foreman/microduck-assembly, 7 Nov)

- **Person at 405** (whoever builds robot #1: Leif or the person he names): label photo, fit in a printed hip/shin,
  stall current with a meter, torque at 50 mm with a hanging weight, speed by phone video, heat by touch or IR.
  Photos and numbers into this file or the chat; assembly checks them.
- **Assembly, remote:** the bus checks (ID, robotd read/write, encoder sweep, voltage and temperature registers) over the
  URT-2 or the hat, once a 1688 servo is on Huey's bus and Huey is on the tailnet (asdfghj-2 brings Huey up).
