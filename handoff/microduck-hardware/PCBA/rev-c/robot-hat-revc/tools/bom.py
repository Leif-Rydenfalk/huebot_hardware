#!/usr/bin/env python3
"""bom.py - the rev C head board's bill of materials and pick-and-place.

    python3 tools/bom.py

Reads the ORDER table below, the live LCSC rows in out/lcsc.json (fetched by
tools/lcsc.py, each row carrying its own fetched_utc) and the pick-and-place
kicad-cli wrote, and writes:

    out/fab/<board>-bom.csv     ref, value, footprint, LCSC, fitted
    out/BOM.md                  the same, readable, with cost at 10 and 100
    out/bom.json                machine readable, with every price's fetch date

THE RULE THIS ENFORCES: an order code is present or ABSENT, never a sentence.
JLCPCB's importer reads the LCSC column literally, so a cell saying "open" or
"CANNOT DETERMINE" matches nothing and the line is dropped from the assembly
with no error anywhere. A part with no code is written with an EMPTY cell and
listed separately.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
sys.path.insert(0, HERE)

# ref -> LCSC code. Every code was fetched live from LCSC's own product
# service on 2026-09-24/25 (out/lcsc.json holds stock, the price ladder and
# the fetch time for each). Nothing here is typed from memory.
ORDER = {
    "J1": "C5124634", "J2": "C160314",
    "J3": "C590678", "J4": "C590678", "J7": "C590678",
    "J5": "C160392", "J6": "C5251182",
    "Q1": "C727128", "Q2": "C13899", "Q3": "C13899",
    "U1": "C3200405", "U2": "C7834", "U3": "C23654",
    "U4": "C910544", "U5": "C5656610",
    "L1": "C168072", "F1": "C702820", "D1": "C151348",
    "R1": "C25744", "R2": "C25744", "R3": "C25744", "R4": "C25744",
    "R5": "C25765", "R6": "C25105", "R7": "C11702",
    "R20": "C25741", "R21": "C17168", "R22": "C270590",
    "R23": "C25741", "R24": "C17168", "R26": "C17168",
    "R27": "C27011", "R28": "C25741",
    "C1": "C77090", "C2": "C77090", "C5": "C77090",
    "C3": "C307331", "C6": "C307331", "C11": "C307331", "C12": "C307331",
    "C13": "C307331", "C14": "C307331", "C16": "C307331", "C20": "C307331",
    "C4": "C52306", "C7": "C60133",
    "C10": "C15850", "C15": "C15850",
}
# refs with no purchasable line, and why
NO_LINE = {
    "H1": "M2.5 mounting hole, no part",
    "H2": "M2.5 mounting hole, no part",
    "H3": "M2.5 mounting hole, no part",
    "H4": "M2.5 mounting hole, no part",
    "JP1": "solder jumper, copper only",
    "JP2": "solder jumper, copper only",
    "TP1": "test pad, copper only",
    "TP2": "test pad, copper only",
    "TP3": "test pad, copper only",
}


def usd_at(row, qty):
    best = None
    for step in row.get("ladder") or []:
        if step.get("qty") is not None and step["qty"] <= qty:
            best = step["usd"]
    if best is None and row.get("ladder"):
        best = row["ladder"][0]["usd"]
    return best


def parts_of_board_py():
    """Read PARTS out of board.py with ast, not by importing it.

    board.py imports cepcb, which needs KiCad's pcbnew, so importing it here
    would tie the BOM to an interpreter the BOM does not need. ast reads the
    literal list and refuses anything it cannot evaluate.
    """
    import ast
    src = open(os.path.join(HERE, "board.py")).read()
    tree = ast.parse(src)
    consts = {}
    parts = None
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        name = getattr(node.targets[0], "id", None)
        if name in ("R0402", "C0402", "C0805", "C1206", "C1210", "AMP3"):
            consts[name] = ast.literal_eval(node.value)
        elif name == "PARTS":
            parts = node.value
    if parts is None:
        raise SystemExit("board.py has no PARTS list")
    out = []
    for row in parts.elts:
        vals = []
        for el in row.elts:
            if isinstance(el, ast.Name):
                vals.append(consts[el.id])
            else:
                vals.append(ast.literal_eval(el))
        out.append(tuple(vals))
    return out


def main():
    lcsc = {}
    p = os.path.join(OUT, "lcsc.json")
    if os.path.exists(p):
        lcsc = json.load(open(p))

    lines, unpriced, missing = [], [], []
    for ref, fpid, value, at, rot, side, fitted, note in parts_of_board_py() + [
            ("J1", "Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical",
             "2x20 socket 2.54 mm (Radxa Zero 3W)", None, 0, "bottom", True,
             "")]:
        code = ORDER.get(ref, "")
        if not code and ref not in NO_LINE:
            missing.append(ref)
        row = lcsc.get(code, {})
        lines.append({
            "ref": ref, "value": value, "footprint": fpid, "lcsc": code,
            "mpn": row.get("mpn"), "package": row.get("package"),
            "stock": row.get("stock"), "fitted": bool(fitted), "side": side,
            "fetched_utc": row.get("fetched_utc"),
            "usd_10": usd_at(row, 10) if row else None,
            "usd_100": usd_at(row, 100) if row else None,
            "note": NO_LINE.get(ref, note),
        })
        if code and not row:
            unpriced.append(ref)

    # cost: fitted lines only, unit price at the ladder step a build of N reaches
    def cost(n):
        tot = 0.0
        holes = []
        for ln in lines:
            if not ln["fitted"] or not ln["lcsc"]:
                continue
            u = ln["usd_10"] if n == 10 else ln["usd_100"]
            if u is None:
                holes.append(ln["ref"])
                continue
            tot += float(u)
        return round(tot, 4), holes

    c10, h10 = cost(10)
    c100, h100 = cost(100)

    os.makedirs(os.path.join(OUT, "fab"), exist_ok=True)
    csv_path = os.path.join(OUT, "fab",
                            "microduck_head_board_revc-bom.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Value", "Footprint", "LCSC Part #",
                    "Fitted", "Side"])
        for ln in lines:
            w.writerow([ln["ref"], ln["value"], ln["footprint"], ln["lcsc"],
                        "yes" if ln["fitted"] else "DNF", ln["side"]])

    rep = {"lines": lines, "unit_cost_usd": {"at_10": c10, "at_100": c100},
           "lines_with_no_price": {"at_10": h10, "at_100": h100},
           "refs_with_no_order_code": missing,
           "codes_with_no_fetched_row": unpriced,
           "fitted_lines": sum(1 for l in lines if l["fitted"] and l["lcsc"]),
           "dnf_lines": sum(1 for l in lines if not l["fitted"])}
    json.dump(rep, open(os.path.join(OUT, "bom.json"), "w"), indent=1,
              sort_keys=True)

    md = ["# Head board rev C - BOM", "",
          "Every LCSC code below was fetched live from LCSC's own product "
          "service; `out/lcsc.json` carries the stock, the price ladder and "
          "the fetch time of each row.", "",
          "| ref | value | LCSC | package | stock | fitted | $ @10 | $ @100 |",
          "|---|---|---|---|---|---|---|---|"]
    for ln in sorted(lines, key=lambda r: (r["ref"][0], len(r["ref"]),
                                           r["ref"])):
        md.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            ln["ref"], ln["value"], ln["lcsc"] or "-", ln["package"] or "-",
            ln["stock"] if ln["stock"] is not None else "-",
            "yes" if ln["fitted"] else "**DNF**",
            ln["usd_10"] if ln["usd_10"] is not None else "-",
            ln["usd_100"] if ln["usd_100"] is not None else "-"))
    md += ["", "| build | parts cost per board |", "|---|---|",
           "| 10 boards | **$%.2f** |" % c10,
           "| 100 boards | **$%.2f** |" % c100, "",
           "Bare board and assembly are not in this number; it is the parts "
           "bill only, fitted lines, at the LCSC ladder step a build of that "
           "size reaches."]
    if missing:
        md += ["", "Refs with no order code: " + ", ".join(missing)]
    open(os.path.join(OUT, "BOM.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md[-8:]))
    print("bom csv:", csv_path)
    print("refs with no order code:", missing or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
