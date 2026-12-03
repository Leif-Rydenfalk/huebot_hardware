#!/usr/bin/env python3
"""part_table.py - the hat's part-by-part markdown table, from hat_parts.py + out/lcsc.json.

    python3 tools/part_table.py > out/part-table.md
JLC stock is the newest `jlc` row cached for that LCSC code; LCSC retail stock otherwise.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import hat_parts as P  # noqa: E402

d = json.load(open(os.path.join(HERE, "out", "lcsc.json")))
jlc = {}
for rows in d.get("_jlc", {}).values():
    for r in rows:
        if r.get("lcsc") and (r["lcsc"] not in jlc or r["fetched_utc"] > jlc[r["lcsc"]]["fetched_utc"]):
            jlc[r["lcsc"]] = r
print("| ref | part | LCSC | stock (source, date) | side | fitted | why |")
print("|---|---|---|---|---|---|---|")
for ref, sym, fp, val, lcsc, side, at, rot, fit, note in P.PARTS:
    st = ""
    if lcsc in jlc:
        st = "%d (JLC %s %s)" % (jlc[lcsc]["jlc_stock"], jlc[lcsc]["library"], jlc[lcsc]["fetched_utc"][:10])
    elif lcsc in d:
        st = "%s (LCSC %s)" % (d[lcsc].get("stock"), d[lcsc].get("fetched_utc", "")[:10])
    print("| %s | %s | %s | %s | %s | %s | %s |" % (ref, val.replace("|", "/"), lcsc or "-", st or "-",
                                                 side, "yes" if fit else "DNP", note.replace("|", "/")))
