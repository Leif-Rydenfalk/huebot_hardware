---
name: modify-a-part-and-validate
description: Change or add a Huebot printed part and check it before printing and before committing. Use for any STL, fit, mount or shell modification.
---

# Modify a part and validate

The repository holds **STL only** for the production set (STEP on request through an issue). Edit the mesh in your CAD tool, or model a new part around it. Experimental head shells include `.step.gz` files (`gunzip` to open).

## Steps

1. State the problem and what the part touches: servos, bearings, screws, leads.
2. Keep the original. Save the new part as a new revision; do not silently overwrite a released file. Units millimetres, 100 % scale.
3. Respect the interfaces:
   - Screw bite: servo horn 1.6 to 2.5 mm (horn hole 3.0 mm deep); printed pilot or servo case ≥ 3.0 mm.
   - Servo envelope 34 × 20 × 23 mm, 25T spline. Bearings 16 × 22 × 4 and 10 × 15 × 3 mm.
4. Mesh check (`pip install trimesh numpy`):

   ```bash
   python3 -c 'import sys,trimesh; [print(f, "watertight" if (m:=trimesh.load_mesh(f)).is_watertight else "OPEN", m.extents.round(2), "mm", round(abs(m.volume)/1000,2), "cm3") for f in sys.argv[1:]]' structure/HUEBOT_V074_/*.stl
   ```

   All 36 released STLs report watertight. Compare size and volume before and after.
5. Inspection sheet: six sides, two iso views, two section cuts, like `structure/HUEBOT_V074_/inspect/`. Look at every view.
6. Assembly checks in CAD: no new interference in the standing pose; each joint clear over its range; no lead pinched. The released results are in [`docs/VALIDATION.md`](../../docs/VALIDATION.md); the scripts that produced them are not published, so redo these in your CAD tool and say how.
7. Slice with the real profile (PLA with brim, TPU without) and check supports and thin walls.
8. Mass changed noticeably: edit the body's `<inertial>` in a **copy** of the MJCF and run [the walk check](../run-the-mujoco-sim/SKILL.md) on it with `--robot <path>`. Swapping the mesh alone changes nothing in the physics.
9. Print one, test fit with real hardware.
10. Update [`docs/PRINTING.md`](../../docs/PRINTING.md), `structure/HUEBOT_V074_/parts.csv`, `BOM.md` if screws or leads changed, then rebuild the 3MF:

    ```bash
    python3 tools/make_3mf.py structure/HUEBOT_V074_ 3DManufacturingFormat/huebot_v0.7.4.3mf
    ```

## Report

Say what was checked (mesh, CAD, slicer, simulation, printed fit) and what was not. Credit and licence: CC BY-NC-SA 4.0, based on Microduck by Pollen Robotics.
