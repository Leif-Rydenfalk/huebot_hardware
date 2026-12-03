# tiny-microduck

The Microduckling r1 draft: a smaller Microduck sized around 9 g (MG90S-class) servos, as Kindly designed it from one
prompt on 2026-11-21. DRAFT: nothing printed, bought or sent.

- `docs/KINDLY-DESIGN.md`: requirements, sources, gaps, board spec, build plan, decisions for Leif
- `cad/`: six parametric parts (cad.design designs, STEP, STL); `print/`: parts to print + printset zip
- `pcb/`: partial netlist, ERC report, KiCad 9 files (pcb.netlist)
- `bom/bom.csv`: BOM with live LCSC prices where matched (bom.match); `orders/`: order drafts (not placed)
- `sim/`: constraint.solve problem and answer (weight, torque, power, cost), sim.physics checks
- `docs/PRODUCT-PAGE.md`: product page copy (no price until Leif sets one)

Test report: repo:ce/docs/KINDLY-MICRODUCK-TEST-2026-11-21.md
