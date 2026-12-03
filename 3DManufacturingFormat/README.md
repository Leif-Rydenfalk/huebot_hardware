# Huebot — 3MF Print Project

**English** · [简体中文](README_CN.md)

## Download the matching version

| Robot version | Complete print project |
| --- | --- |
| **v0.7.4 — Production set (36 pieces)** | [huebot_v0.7.4.3mf](huebot_v0.7.4.3mf) |

The project holds all 36 pieces as separate named objects, built from the [v0.7.4 STL set](../structure/HUEBOT_V074_/) by [tools/make_3mf.py](../tools/make_3mf.py). It is a model project, not pre-sliced G-code.

## Open, check, slice and print

1. Open `huebot_v0.7.4.3mf` in **Bambu Studio**, OrcaSlicer or PrusaSlicer.
2. Press **Arrange** so the slicer spreads the parts over as many plates as your printer needs.
3. Assign **TPU 95A** to the four objects whose names end in `_TPU` (soles, jaw-soft, soft mouth top) and **PLA** to the rest.
4. 0.4 mm nozzle, 0.20 mm Standard, PLA with a brim, TPU without, tree supports where the part needs them.
5. Check each part's orientation against its [inspection sheet](../structure/HUEBOT_V074_/inspect/) before slicing.

## Other print files

| Folder | Contents |
| --- | --- |
| [archive/v0.7.1-A1-sliced/](archive/v0.7.1-A1-sliced/) | 34 single-part plates sliced for a Bambu A1 (`.gcode.3mf`), print set v0.7.1. **Superseded for** trunk shells, trunk base, top head shell and feet: print those from v0.7.4 |
| [experimental/top-head-shell-v0.4.4-own/](experimental/top-head-shell-v0.4.4-own/README.md) | Head top made to print on its back, thicker walls; awaiting test print |
| [experimental/top-head-shell-v0.5.0-mould/](experimental/top-head-shell-v0.5.0-mould/README.md) | Head top redrawn for injection moulding (ABS) |
| [accessories/](accessories/) | Charge dock, antler clip, phone stand, counterbore test coupons |

`.step.gz` files are gzipped STEP; unpack with `gunzip`.
