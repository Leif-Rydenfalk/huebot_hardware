#!/usr/bin/env python3
"""All-contact regression against preserved official-interface review.

Checks exported net endpoints, not routing, voltage safety or physical fit.
The original source review remains evidence with its unresolved rail conflicts.
Signed: foreman/huey-live-01a111f7.
"""
import collections
import csv
import hashlib
import io
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
BASELINE = ROOT.parents[1] / "validation/2026-10-07-v1/120-contacts.csv"
SOURCE = ROOT / "out/netlist.xml"
CHANGES = {"J2.3": "IMU_INT1", "J2.7": "EXP_INT", "J2.9": "INA_ALERT",
           "J2.37": None, "J2.39": None, "J2.41": None}
PENDING = {"J2.54", "J2.56", "J2.57"}


def normalize(name):
    return None if name is not None and name.startswith("unconnected-(") else name


def inspect(actual, original):
    expected_pins = {f"{connector}.{pin}" for connector in ("J1", "J2") for pin in range(1, 61)}
    errors = []
    if set(actual) != expected_pins:
        errors.append("Exported contact coverage differs from 120 required contacts")
    if len(original) != 120 or {r["hat_pin"] for r in original} != expected_pins:
        errors.append("Reference table coverage differs from 120 required contacts")
    rows = []
    for old in original:
        pin = old["hat_pin"]
        expected = CHANGES.get(pin, normalize(old["hat_net"]))
        observed = normalize(actual.get(pin))
        if pin not in actual or expected != observed:
            verdict = "FAIL"
            errors.append(f"{pin}: expected {expected!r}, exported {actual.get(pin)!r}")
        elif expected is None:
            verdict = "UNUSED"
        elif pin in PENDING:
            verdict = "CANNOT DETERMINE"
        else:
            verdict = "MAPPING MATCH"
        rows.append({"hat_pin": pin, "official_signal": old["official_signal"],
                     "expected_net": expected or "UNUSED", "exported_net": actual.get(pin, "MISSING"),
                     "verdict": verdict})
    return rows, errors


def main():
    original = list(csv.DictReader(io.StringIO(BASELINE.read_text())))
    actual = {}
    for net in ET.parse(SOURCE).findall("./nets/net"):
        for node in net.findall("node"):
            if node.get("ref") in ("J1", "J2"):
                pin = node.get("ref") + "." + node.get("pin")
                if pin in actual:
                    raise ValueError("Duplicate exported endpoint: " + pin)
                actual[pin] = net.get("name")
    rows, errors = inspect(actual, original)
    wrong = dict(actual)
    wrong["J2.37"] = "IMU_INT1"
    assert inspect(wrong, original)[1], "Old 1.8V endpoint regression was missed"
    missing = dict(actual)
    missing.pop("J1.60", None)
    assert inspect(missing, original)[1], "Missing contact was missed"
    report = {
        "scope": "All 120 candidate header contacts; mapping regression only",
        "mapping_regression": "FAIL" if errors else "PASS",
        "counts": dict(collections.Counter(row["verdict"] for row in rows)),
        "errors": errors, "unresolved_rail_contacts": sorted(PENDING),
        "overall_manufacturing": "HOLD",
        "limits": "No new direction/current/sequence qualification. Exact reference connector, PCB parity, firmware and physical mating remain open.",
        "reference_sha256": hashlib.sha256(BASELINE.read_bytes()).hexdigest(),
        "netlist_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "negative_controls": ["Old IMU endpoint detected", "Missing contact detected"],
        "author": "foreman/huey-live-01a111f7",
    }
    with (ROOT / "out/120-candidate-contacts.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (ROOT / "out/header-contract-checks.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
