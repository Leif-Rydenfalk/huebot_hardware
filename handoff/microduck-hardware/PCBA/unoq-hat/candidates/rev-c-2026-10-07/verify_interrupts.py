#!/usr/bin/env python3
"""Verify candidate exported nets against the reviewed Arduino MCU endpoints.
Scope: three interrupt connections; never overall manufacture acceptance.
Signed: foreman/win-8321.
"""
import copy
import json
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parent
# Arduino JMISC table:3 PC7,7 PC9,9 PE4; ST EXTI index = GPIO pin index.
EXPECTED = {"IMU_INT1": {"U7.4", "J2.3"},
            "EXP_INT": {"U2.1", "R2.1", "TP6.1", "J2.7"},
            "INA_ALERT": {"U8.3", "R29.1", "J2.9"}}
FORBIDDEN = {"J2.37", "J2.39", "J2.41"}

def problems(nets):
    errors = [name + " endpoints differ" for name, pins in EXPECTED.items() if nets.get(name) != pins]
    for name, pins in nets.items():
        if not name.startswith("unconnected-") and pins & FORBIDDEN:
            errors.append(name + " uses reserved SoC endpoint")
    return errors

def main():
    root = ET.parse(ROOT / "out/netlist.xml")
    nets = {n.get("name"): {x.get("ref") + "." + x.get("pin") for x in n.findall("node")} for n in root.findall("./nets/net")}
    errors = problems(nets)
    wrong = copy.deepcopy(nets)
    wrong["EXP_INT"].remove("J2.7")
    wrong["EXP_INT"].add("J2.39")
    negative = problems(wrong)
    assert len(negative) >= 2, "Checker did not detect restored RevB fault"
    result = {"scope": "Candidate schematic interrupt endpoints only", "verdict": "FAIL" if errors else "PASS", "errors": errors, "negative_control": negative, "source": "KiCad exported netlist.xml", "overall_manufacturing": "HOLD", "author": "foreman/win-8321"}
    (ROOT / "out/interrupt-checks.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return bool(errors)
if __name__ == "__main__":
    raise SystemExit(main())
