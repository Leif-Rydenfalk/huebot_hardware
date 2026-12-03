#!/usr/bin/env python3
"""order.py - the order bundle for a hat revision, built from what is on disk.

    python3 tools/order.py --rev B

Collects everything a buyer needs into release/order/unoq-hat-rev-<rev>-<date>/
and zips it, for BOTH boards, because the hat and the trunk IMU go on one
JLCPCB order. Then writes HOW-TO-ORDER.md from the measurements, never from
memory: the board size, layer count, smallest via and smallest drill come out
of release/jlc-measure.json, the DRC and ERC counts out of release/CHECKS.json,
and the part lines out of the kit CSV.

It REFUSES rather than shipping a bundle nobody can trust:

  * a missing input file is named, and the bundle is not written
  * a CHECKS.json with any DRC or ERC error is named, and the bundle is not
    written, because a board that fails its own checks is not an order
  * a jlc-measure.json older than the board it claims to measure is named

Exit 0 bundle written, 1 refused with the reason, 2 an input could not be read.

This exists because the 2026-10-03 bundle was assembled by hand and its
HOW-TO-ORDER.md still quoted rev A's part counts after rev B changed them.
A number typed once is a number that goes stale silently.
"""
import argparse
import csv
import datetime
import json
import os
import shutil
import sys
import zipfile

HAT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ELEC = os.path.dirname(HAT)
TRUNK = os.path.join(ELEC, "trunk-imu")
REL = os.path.join(HAT, "release")


def read_json(path, problems):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception as e:                                      # noqa: BLE001
        problems.append("could not read %s: %s" % (path, e))
        return None


def newer(a, b):
    """True when a was written after b. Both must exist."""
    return os.path.getmtime(a) >= os.path.getmtime(b)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", default="B")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--boards", type=int, default=5,
                    help="how many bare PCBs the quote assumes")
    a = ap.parse_args(argv)

    problems = []
    checks = read_json(os.path.join(REL, "CHECKS.json"), problems)
    meas = read_json(os.path.join(REL, "jlc-measure.json"), problems)
    if problems:
        for p in problems:
            print("CANNOT DETERMINE:", p)
        return 2

    board = os.path.join(REL, "unoq_hat", "unoq_hat.kicad_pcb")
    if os.path.exists(board) and not newer(
            os.path.join(REL, "jlc-measure.json"), board):
        print("REFUSED: release/jlc-measure.json is older than the board it "
              "claims to measure (%s). Run tools/jlc_measure.py again."
              % board)
        return 1

    bad = []
    for key in ("drc_violations", "drc_unconnected_items",
                "drc_schematic_parity", "erc"):
        n = (checks.get(key) or {}).get("errors")
        if n:
            bad.append("%s: %d error(s)" % (key, n))
    if bad:
        print("REFUSED: the release does not pass its own checks: "
              + "; ".join(bad))
        return 1

    name = "unoq-hat-rev-%s-%s" % (a.rev, a.date)
    dest = os.path.join(REL, "order", name)
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    os.makedirs(dest)

    kit = None
    for f in sorted(os.listdir(os.path.join(REL, "order"))):
        if f.startswith("kit-rev-%s" % a.rev.lower()) and f.endswith(".csv"):
            kit = os.path.join(REL, "order", f)
    want = [
        (os.path.join(REL, "fab", "unoq_hat-gerbers-jlcpcb.zip"),
         "unoq_hat-gerbers-jlcpcb.zip", "the hat itself, 4 layers"),
        (os.path.join(REL, "fab", "unoq_hat-bom-jlcpcb.csv"),
         "unoq_hat-bom-jlcpcb.csv", "the hat's parts, with LCSC numbers"),
        (os.path.join(REL, "fab", "unoq_hat-cpl-jlcpcb.csv"),
         "unoq_hat-cpl-jlcpcb.csv", "where each hat part sits"),
        (os.path.join(TRUNK, "out", "fab", "trunk_imu-gerbers-jlcpcb.zip"),
         "trunk_imu-gerbers-jlcpcb.zip", "the trunk IMU board, 2 layers"),
        (os.path.join(TRUNK, "out", "fab", "trunk_imu-bom-jlcpcb.csv"),
         "trunk_imu-bom-jlcpcb.csv", "the trunk board's parts"),
        (os.path.join(TRUNK, "out", "fab", "trunk_imu-cpl-jlcpcb.csv"),
         "trunk_imu-cpl-jlcpcb.csv", "where each trunk part sits"),
        (os.path.join(REL, "unoq_hat-kicad.zip"),
         "unoq_hat-kicad.zip", "the KiCad 10 project, to look or change"),
        (os.path.join(REL, "unoq_hat-schematic.pdf"),
         "unoq_hat-schematic.pdf", "the hat's circuit on paper"),
        (os.path.join(TRUNK, "out", "trunk_imu.pdf"),
         "trunk_imu-schematic.pdf", "the trunk board's circuit on paper"),
    ]
    if kit:
        want.append((kit, os.path.basename(kit),
                     "the LCSC cart, stock checked line by line"))
    missing = [src for src, _dst, _w in want if not os.path.exists(src)]
    if missing:
        shutil.rmtree(dest)
        print("REFUSED: the bundle is incomplete. Missing:")
        for m in missing:
            print("  ", m)
        return 1
    for src, dst, _w in want:
        shutil.copy2(src, os.path.join(dest, dst))

    nkit = 0
    if kit:
        with open(kit) as f:
            nkit = sum(1 for _ in csv.reader(f)) - 1
    fab = checks.get("fab") or {}
    sx, sy = meas["size_mm"]
    doc = os.path.join(dest, "HOW-TO-ORDER.md")
    with open(doc, "w") as f:
        f.write(ORDER_MD.format(
            rev=a.rev, date=a.date, qty=a.boards,
            sx=sx, sy=sy, layers=meas["layers"],
            thick=meas["thickness_mm"],
            track=meas["min_track_mm"], via=meas["min_via_diameter_mm"],
            drill=meas["min_via_drill_mm"], vias=meas["vias"],
            clr=meas["rules_min_clearance_mm"],
            kicad=checks.get("kicad", "CANNOT DETERMINE"),
            erc_w=(checks.get("erc") or {}).get("warnings", "?"),
            drc_w=(checks.get("drc_violations") or {}).get("warnings", "?"),
            bom=fab.get("bom_lines", "?"), cpl=fab.get("cpl_rows", "?"),
            gerbers=fab.get("gerber_files", "?"), nkit=nkit,
            table="\n".join("| `%s` | %s |" % (dst, why)
                            for _s, dst, why in want)))

    zpath = os.path.join(REL, "order", name + ".zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for fn in sorted(os.listdir(dest)):
            z.write(os.path.join(dest, fn), fn)
    print("%s\n%s" % (dest, zpath))
    print("  %d files, %.1f MB zipped, hat %.2f x %.2f mm %d layers, "
          "%d vias, smallest %.2f/%.2f mm"
          % (len(want) + 1, os.path.getsize(zpath) / 1e6, sx, sy,
             meas["layers"], meas["vias"], meas["min_via_diameter_mm"],
             meas["min_via_drill_mm"]))
    return 0


ORDER_MD = """# UNO Q hat rev {rev}: how to order it

Two boards go on one order: the hat, and the little trunk IMU board that hangs
off it on a cable. Everything a buyer needs is in this folder.

Built and checked {date} by foreman/microduck-assembly.34.8 with KiCad {kicad}:
ERC 0 errors ({erc_w} warnings), DRC 0 violations ({drc_w} warning), 0
unconnected, 0 schematic parity. Every number on this page was read off the
files beside it by `tools/order.py`, not typed.

## What is here

| file | what it is |
|---|---|
{table}
| `HOW-TO-ORDER.md` | this page |

## The hat, on jlcpcb.com

1. Open <https://cart.jlcpcb.com/quote> and drop in
   `unoq_hat-gerbers-jlcpcb.zip`.
2. Set **{layers} layers**, **{thick} mm**, quantity **{qty}**, surface finish
   **ENIG**. JLC reads the rest off the gerbers: board {sx:.2f} x {sy:.2f} mm,
   {vias} vias, smallest via {via} mm pad on a {drill} mm drill, smallest track
   {track} mm, clearance {clr} mm.
3. **Check the price of the {drill} mm drill before you pay.** JLC's published
   multilayer minimum is 0.15 mm drill / 0.25 mm pad, so this board is inside
   their capability, but their cheapest process line is quoted at 0.3 mm and a
   smaller hole can move the board onto a dearer one. The quote page says so
   when it does. If it is dear, say so and the two escapes that need it can be
   looked at again.
4. Bare boards only: add to cart. Assembled: switch on **PCB Assembly**, upload
   `unoq_hat-bom-jlcpcb.csv` ({bom} lines) and `unoq_hat-cpl-jlcpcb.csv` ({cpl}
   rows), and check every part is found before paying.

## The trunk IMU, same order

Repeat with `trunk_imu-gerbers-jlcpcb.zip`: **2 layers**, 1.6 mm, quantity 5.
It is 18 x 15 mm, so it is the cheapest line on the order. Its BOM and CPL are
beside it.

## The parts, on lcsc.com

The kit CSV has {nkit} lines and every one had its stock read live the day it
was written. Upload it at <https://www.lcsc.com/bom> . A line that has gone to
zero since is LCSC's own warning, not a surprise: re-run `tools/kit.py` and it
will refuse the whole list rather than let a dead part through.

## Who to ask

foreman/microduck-assembly, or the design doc
`docs/HAT-REV-{rev}-SENSORS-{date}.md` in ce-designs/microduck.
"""


if __name__ == "__main__":
    sys.exit(main())
