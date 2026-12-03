#!/usr/bin/env python3
"""Bounded power review of the exported candidate netlist, not release approval.

Limits: Arduino ABX00162-ABX00173 datasheet section 3.1 (3 A source);
Greenconn GPEC208-214 catalog page 24 (family 1 A/contact);
TI TPS62933 SLUSEA4D (3 A converter). Exact connector suffix qualification,
sharing, temperature derating and transient response remain unverified.
Signed: foreman/huey-live-01a111f7.
"""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "out/netlist.xml"


def inspect(nets):
    # Arduino independent pin table, not a count of arbitrary connected pins.
    feed = sorted(nets.get("V5", set()) & {"J2.54", "J2.56"})
    direct_buck = "L1.2" in nets.get("V5", set()) and bool(feed)
    family_limit = 1.0
    recommended_board_source = 3.0
    optimistic_sum = len(feed) * family_limit
    return {
        "scope": "5 V source path only; excludes complete circuit/PCB qualification",
        "verdict": "FAIL" if direct_buck else "CANNOT DETERMINE",
        "feed_contacts": feed,
        "direct_buck_to_header": direct_buck,
        "family_contact_rating_A": family_limit,
        "optimistic_contact_sum_A": optimistic_sum,
        "arduino_recommended_source_A": recommended_board_source,
        "contact_budget_shortfall_A": max(0, recommended_board_source - optimistic_sum),
        "converter_rating_A": 3.0,
        "hat_audio_shares_converter": "U4.6" in nets.get("V5", set()),
        "findings": [
            "Two nominal 1 A family contacts do not substantiate a 3 A board supply; ideal equal sharing is not qualification.",
            "The 3 A converter also powers the HAT amplifier, so a 3 A UNO allowance leaves no amplifier allowance.",
            "Direct connection to JMISC54/56 has no series isolation in this netlist. Official schematic ties these pins to USB VBUS; USB coexistence remains unresolved.",
        ] if direct_buck else ["Power topology changed: repeat independent source review before assigning limits."],
        "overall_manufacturing": "HOLD",
    }


def main():
    root = ET.parse(SOURCE)
    nets = {n.get("name"): {x.get("ref") + "." + x.get("pin") for x in n.findall("node")}
            for n in root.findall("./nets/net")}
    result = inspect(nets)
    # Sensitivity checks: missing path must not pass; one contact is worse.
    assert inspect({})["verdict"] == "CANNOT DETERMINE"
    assert inspect({"V5": {"L1.2", "J2.54"}})["contact_budget_shortfall_A"] == 2.0
    result["netlist_sha256"] = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    result["author"] = "foreman/huey-live-01a111f7"
    (ROOT / "out/power-checks.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
