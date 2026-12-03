---
name: print-the-robot
description: Print the Huebot v0.7.4 production set (36 pieces, PLA + TPU 95A) from the 3MF project or STL files. Use when someone wants to print, reprint or slice Huebot parts.
---

# Print the robot

## Files

- Whole set: [`3DManufacturingFormat/huebot_v0.7.4.3mf`](../../3DManufacturingFormat/huebot_v0.7.4.3mf) (model project, not G-code)
- Single parts: [`structure/HUEBOT_V074_/`](../../structure/HUEBOT_V074_/) (`HUEBOT_V074_*.stl`)
- Quantities, grams, minutes: [`docs/PRINTING.md`](../../docs/PRINTING.md)
- Orientation and shape check: `structure/HUEBOT_V074_/inspect/*.png`

One robot is 36 pieces from 34 designs, about 370 g (336 g PLA, 32.7 g TPU), about 31 h of reference Bambu A1 print time.

## Settings

| | PLA (32 pieces) | TPU 95A (4 pieces) |
| --- | --- | --- |
| Parts | everything else | `SOLE_LEFT_TPU`, `SOLE_RIGHT_TPU`, `JAW_SOFT_TPU`, `SOFT_MOUTH_TOP_TPU` |
| Nozzle, layers | 0.4 mm, 0.20 mm Standard | 0.4 mm, 0.20 mm Standard |
| Brim | **always on** | off |
| Supports | tree, where the part needs them | tree, where the part needs them |

Reference materials: Bambu PLA Basic (white), Bambu TPU 95A HF (black; preset `Bambu TPU 95A @BBL A1`).

## Steps

1. Print a test first: one servo mount (for example `HUEBOT_V074_HIP_LEFT.stl`) and one bearing seat for the MR1622-ZZ press fit (`HUEBOT_V074_BEARING_ROLL_LEFT.stl`). Check both with the real servo and bearing.
2. Open the 3MF in Bambu Studio, OrcaSlicer or PrusaSlicer and press **Arrange**.
3. Assign TPU to the four `_TPU` objects, PLA to the rest. Turn the brim on for PLA.
4. Choose each part's orientation (parts are exported as modelled) and compare with its inspection sheet.
5. Slice, check the preview for unsupported areas, print.
6. Print each STL once. `_01` / `_02` are already the two copies; do not multiply by the `2x` in the name.

## Do not

- Do not use `3DManufacturingFormat/archive/v0.7.1-A1-sliced/` for trunk shells, trunk base, top head shell or feet: they are superseded.
- Do not print `3DManufacturingFormat/experimental/` as a replacement without telling the person it is untested.
- Do not start a print on someone's printer without their go-ahead.

## After changing STL files

```bash
python3 tools/make_3mf.py structure/HUEBOT_V074_ 3DManufacturingFormat/huebot_v0.7.4.3mf   # needs numpy
```
