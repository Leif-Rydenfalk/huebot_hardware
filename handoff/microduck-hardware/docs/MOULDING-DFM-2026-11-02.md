# Huebot: injection moulding readiness, all 30 rigid parts (2 Nov 2026)

What this is: every rigid Huebot part, measured for injection moulding in ABS. The 4 soft parts (2 soles, jaw-soft,
soft mouth top) are TPU and not in this table.

## Rules used

| rule | value | source |
|---|---|---|
| material | ABS (toy grade); PC-ABS for the load-bearing leg, hip and neck parts | our choice |
| draft | ≥ 1° on every wall | HLH public design guide, as quoted to us; not re-checked against the page today |
| wall thickness | 1.5–3 mm, as uniform as possible | same |
| ribs | 50–60 % of the wall they stand on | same |

## How it was measured

Each part's printable mesh, best straight two-plate pull chosen by least undercut area. "Walls < 1° draft" is the
share of wall area (faces within 45° of the pull) with under 1° of draft. Wall thickness is sampled by ray casting
(5th percentile and median); thick spots inside bosses are not measured, so sink risk is a tooling question.

## Result

The undercuts are small: 0–17 % of the surface, and most parts need no side action. **Draft is the work:** the parts
were drawn for 3D printing, so on 22 of 30 parts most walls are exactly vertical. Six parts are close already: the
bottom head shell, both trunk shells, the jaw, the motor support, and partly the top head shell. Eight parts also
have walls under 1.5 mm (upper legs, shins, trunk base and neck pitch at about 1 mm).

| part | size mm | vol cm³ | pull | undercut % surface | walls < 1° draft | wall p05 / median mm | to do |
|---|---|---:|---|---:|---:|---|---|
| top-head-shell | 92x123x58 | 50.4 | z | 9 | 64 % | 1.04 / 1.99 | redraw with draft; thicken thin walls |
| bottom-head-shell | 117x92x20 | 23.8 | z | 2 | 24 % | 0.85 / 1.70 | near-mouldable: add draft to the remaining walls; thicken thin walls |
| power-support | 18x56x83 | 12.5 | x | 2 | 90 % | 1.47 / 2.00 | redraw with draft; thicken thin walls |
| foot-right | 54x40x17 | 11.7 | z | 0 | 91 % | 1.18 / 1.90 | redraw with draft; thicken thin walls |
| foot-left | 54x40x17 | 11.7 | z | 1 | 91 % | 1.18 / 2.04 | redraw with draft; thicken thin walls |
| trunk-shell-left | 81x34x42 | 11.0 | y | 5 | 18 % | 1.19 / 2.20 | near-mouldable: add draft to the remaining walls; thicken thin walls |
| trunk-shell-right | 81x32x42 | 11.0 | y | 4 | 16 % | 1.38 / 2.20 | near-mouldable: add draft to the remaining walls; thicken thin walls |
| jaw | 69x91x29 | 9.3 | z | 6 | 12 % | 1.69 / 1.70 | near-mouldable: add draft to the remaining walls |
| motor-support | 54x74x19 | 7.5 | z | 0 | 20 % | 1.69 / 1.76 | near-mouldable: add draft to the remaining walls |
| ankle-left | 37x40x26 | 6.4 | z | 8 | 72 % | 1.72 / 2.56 | redraw with draft |
| ankle-right | 37x40x26 | 6.1 | z | 9 | 71 % | 1.69 / 2.50 | redraw with draft |
| face-part | 12x88x45 | 5.8 | x | 0 | 88 % | 1.30 / 1.30 | redraw with draft; thicken thin walls |
| hip-left | 34x32x19 | 4.5 | x | 13 | 77 % | 1.39 / 4.95 | redraw: draft + side action or re-split for undercuts; thicken thin walls |
| hip-right | 34x32x19 | 4.5 | x | 13 | 77 % | 1.39 / 4.95 | redraw: draft + side action or re-split for undercuts; thicken thin walls |
| eye-ring | 10x30x30 | 4.3 | x | 0 | 85 % | 7.80 / 8.00 | redraw with draft |
| upper-leg-left | 61x28x48 | 4.2 | y | 0 | 100 % | 0.97 / 1.00 | redraw with draft; thicken thin walls |
| upper-leg-right | 61x28x48 | 4.2 | y | 0 | 100 % | 0.95 / 1.00 | redraw with draft; thicken thin walls |
| neck-pitch | 18x35x28 | 4.1 | z | 8 | 85 % | 0.89 / 3.10 | redraw with draft; thicken thin walls |
| yaw-roll-motion | 36x34x22 | 3.9 | z | 17 | 78 % | 1.42 / 3.00 | redraw: draft + side action or re-split for undercuts; thicken thin walls |
| shin-left | 20x8x58 | 3.3 | y | 1 | 100 % | 1.00 / 3.77 | redraw with draft; thicken thin walls |
| shin-right | 20x8x58 | 3.3 | y | 1 | 100 % | 1.00 / 3.77 | redraw with draft; thicken thin walls |
| yaw2roll | 26x23x20 | 2.8 | z | 8 | 90 % | 1.34 / 3.00 | redraw with draft; thicken thin walls |
| upper-leg-rigidity-plate-left | 58x2x45 | 1.7 | y | 0 | 100 % | 1.52 / 2.00 | redraw with draft |
| upper-leg-rigidity-plate-right | 58x2x45 | 1.7 | y | 0 | 100 % | 1.52 / 2.00 | redraw with draft |
| trunk-base | 37x58x3 | 1.5 | z | 0 | 90 % | 1.00 / 1.00 | redraw with draft; thicken thin walls |
| m12-lens-holder | 15x24x16 | 1.1 | x | 1 | 94 % | 0.90 / 1.80 | redraw with draft; thicken thin walls |
| bearing-roll-left | 4x23x40 | 0.9 | x | 0 | 100 % | 1.50 / 1.50 | redraw with draft |
| bearing-roll-right | 4x23x40 | 0.9 | x | 0 | 100 % | 1.50 / 1.50 | redraw with draft |
| banana-pcb-locker | 4x54x7 | 0.5 | x | 0 | 100 % | 1.50 / 1.50 | redraw with draft |
| neck-plate | 20x2x11 | 0.4 | y | 0 | 100 % | 1.47 / 2.00 | redraw with draft; thicken thin walls |

## Done

- **Top head shell** redrawn for moulding (`print-set/v0.7.1/top-head-shell-v0.5.0-mould/`): straight-pull
  undercut 9 % -> 0.4 % plus one front slider for the sensor window, walls under 1° draft 64 % -> 10 %, walls
  1.75-2.0 mm, same outside and same fit. Picture: `huebot-head-top-mould-vs-print.png`.

## What comes next

1. Redraw each part in CAD with ≥ 1° draft and 1.5–3 mm walls, keeping every interface (servo seats, bearing bores,
   screw bosses) at its current size. Shells first (top and bottom head, trunk L/R, jaw, motor support), then the
   leg and hip parts in PC-ABS.
2. Per part: STEP for the toolmaker, a draft map picture, and the same measurements re-run to show it passes.
3. HLH quotes from those STEPs: tool count, family moulds for the small parts, gate positions.
