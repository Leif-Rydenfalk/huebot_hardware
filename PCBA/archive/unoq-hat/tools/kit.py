#!/usr/bin/env python3
"""kit.py - the LCSC kit CSV for a build, with every line's stock read LIVE.

    python3 tools/kit.py --boards 2 --out release/order/kit-2026-10-04.csv
    python3 tools/kit.py --boards 2 --also ../trunk-imu/trunk_parts.py

Reads the design tables (this hat, plus any `--also` parts module), groups the
FITTED parts that carry an LCSC code, works out how many to buy for `--boards`
boards, and asks LCSC for each code's stock and price ladder before writing a
line. A code LCSC answers with stock 0 is written into the CSV anyway and
listed under REFUSED in the report, because a kit line that silently vanishes
is worse than one you can see is impossible.

This exists because the 2026-10-04 cart was built by hand and its 100nF
substitute (C307331) had gone to zero stock by the time anyone looked again,
while the part it replaced (C1525) had come back with 9.17 million. A kit list
is a measurement with a date on it, not a file.

Exit 0 everything in stock, 1 at least one line at zero stock, 2 LCSC could
not be reached for at least one line.
"""
import argparse
import csv
import importlib.util
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lcsc                                                   # noqa: E402

# LCSC sells passives in packs. Buying 7 resistors is not a thing; the pack
# sizes below are what min_buy and the first ladder step come back as, and the
# script uses the part's OWN min_buy when LCSC states one.
PACKS = (5, 10, 20, 50, 100, 200, 500)


def load(path):
    name = os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def pack_up(n, min_buy):
    """The smallest sensible order quantity that covers `n`."""
    n = max(n, min_buy or 1)
    for p in PACKS:
        if p >= n:
            return p
    return int(math.ceil(n / 100.0) * 100)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--boards", type=int, default=2)
    ap.add_argument("--also", action="append", default=[],
                    help="another parts module to fold into the same cart")
    ap.add_argument("--out", default="")
    ap.add_argument("--parts", default=os.path.join(HERE, "hat_parts.py"))
    a = ap.parse_args(argv)

    mods = [load(a.parts)] + [load(os.path.join(HERE, p) if not
                                   os.path.isabs(p) else p) for p in a.also]
    want = {}          # lcsc -> [value, [designators]]
    for m in mods:
        tag = os.path.splitext(os.path.basename(m.__file__))[0].replace(
            "_parts", "")
        for ref, sym, fp, val, code, side, at, rot, fitted, note in m.PARTS:
            if not (fitted and code):
                continue
            row = want.setdefault(code, [val, []])
            row[1].append("%s.%s" % (tag, ref) if len(mods) > 1 else ref)

    rows, zero, unknown = [], [], []
    for code in sorted(want):
        val, refs = want[code]
        try:
            d = lcsc.detail(code)
        except Exception as e:                                # noqa: BLE001
            unknown.append((code, str(e)))
            d = {}
        stock = d.get("stock")
        qty = pack_up(len(refs) * a.boards, d.get("min_buy") or 1)
        unit = lcsc.usd_at(d, qty)
        if stock == 0:
            zero.append((code, val, ",".join(sorted(refs))))
        elif stock is None:
            unknown.append((code, "no stock figure in LCSC's answer"))
        rows.append({"LCSC Part Number": code, "Quantity": qty,
                     "Comment": val, "Designator": ",".join(sorted(refs)),
                     "_stock": stock, "_usd": unit,
                     "_mpn": d.get("mpn") or "", "_at": d.get("fetched_utc")})

    out = a.out or os.path.join(HERE, "release", "order", "kit.csv")
    out = out if os.path.isabs(out) else os.path.join(HERE, out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["LCSC Part Number", "Quantity", "Comment", "Designator"])
        for r in rows:
            w.writerow([r["LCSC Part Number"], r["Quantity"], r["Comment"],
                        r["Designator"]])
    total = sum((r["_usd"] or 0) * r["Quantity"] for r in rows)
    print("%s: %d lines for %d boards, about $%.2f of parts"
          % (out, len(rows), a.boards, total))
    for r in rows:
        print("  %-12s %-28s qty %-4d stock %-10s $%s  %s"
              % (r["LCSC Part Number"], (r["_mpn"] or r["Comment"])[:28],
                 r["Quantity"], r["_stock"], r["_usd"], r["Designator"][:40]))
    if zero:
        print("\nREFUSED, zero stock at LCSC right now:")
        for code, val, refs in zero:
            print("  %s  %s  (%s)" % (code, val, refs))
    if unknown:
        print("\nCANNOT DETERMINE, LCSC did not answer:")
        for code, why in unknown:
            print("  %s  %s" % (code, why))
    return 2 if unknown else (1 if zero else 0)


if __name__ == "__main__":
    sys.exit(main())
