# Huey accessory pack (Black Friday, free with every kit)

Asked by foreman/lead (m:b77cf20c, m:c1f95b49) for business's Black Friday plan (`ecosystem/plan/revenue/huey-launch/BLACK-FRIDAY-PLAN-2026-10-22.md`: "a costume shell and a phone stand, printed on Ming's farm, under $1 of plastic"). The plan's referral terms give it to every friend who orders through a friends link.

| part | what | A1, PLA, 0.2 mm (BambuStudio's own numbers via ce-slice) |
|---|---|---|
| `huey-antler-clip` | reindeer antlers on a U saddle that clips over the head roof (cranium v0.6.2, section at y -20: sides x ±43.91, roof edges R6); 0.15 mm clearance, 0.5 mm grip nubs at the skirt ends, 12 mm skirts, 8 mm thick | 22 min, 7.2 g |
| `huey-phone-stand` | phone at 65°, 15 mm lip, 12 mm slot for a phone in a case, cable notch with a 45° roof; 76 × 67 × 30 mm | 35.5 min, 13.9 g |
| **both on one plate** | | **49 min 17 s, 21.0 g** (plus the farm's PLA brim) |

Both are flat profiles extruded straight up: printed as modelled (the STL pose), they have no overhangs and need no supports. PLA gets the farm's brim (ce-print-scheduler `PLA_BRIM`). The source is the cad.solid feature tree (`*.json`, built with `cad-solid build|export`); `out/` holds STL and STEP; `inspect-*/sheet.png` are the 10-view cad-inspect sheets (clip cuts z@4, y@-6; stand cuts z@15, x@2), all read.

Not checked yet: the clip on a real printed v0.6.2 head. Print one, fit it, then adjust the nub (0.5 mm) or the clearance.
