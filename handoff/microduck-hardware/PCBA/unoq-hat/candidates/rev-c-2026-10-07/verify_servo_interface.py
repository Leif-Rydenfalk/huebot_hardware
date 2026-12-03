#!/usr/bin/env python3
"""Bounded servo-interface audit, not hardware or manufacturing qualification.

TI SN74LVC1G125 SCES223U sections 5.3, 5.5, 7.3.2 and 7.3.3;
TI SN74LVC1G126 SCES224S; Feetech HD-1910-C001 A/0 p7.
Signed: foreman/huey-live-01a111f7.
"""
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "out/netlist.xml"


def inspect(nets, values):
    required = {
        "+3V3": {"U5.5", "U6.5", "Q1.2"},
        "DATA_BUF": {"R15.1", "R21.1", "R20.1", "U5.4", "U6.2"},
        "SERVO_DATA": {"R20.2", "J5.1"},
        "SERVO_TX": {"U5.2", "R18.1"},
        "Q1_B": {"Q1.1", "R18.2"},
        "TXEN_AUTO": {"Q1.3", "JP1.1", "R19.1"},
        "TXEN": {"JP1.2", "U5.1", "U6.1", "R16.1"},
    }
    known = all(pins <= nets.get(net, set()) for net, pins in required.items())
    known &= all(values.get(ref) == value for ref, value in
                 {"R15": "10k", "R21": "1k", "R20": "33R",
                  "U5": "SN74LVC1G126DBVR", "U6": "SN74LVC1G125DBVR"}.items())
    result = {
        "scope": "Known servo pull-up topology, conditional backfeed and RC sensitivity only",
        "verdict": "FAIL" if known else "CANNOT DETERMINE",
        "overall_manufacturing": "HOLD",
        "known_topology_and_values": known,
    }
    if not known:
        result["reason"] = "Circuit changed or missing: repeat independent review."
        return result
    rail = nets.get("+3V3", set())
    isolated = nets.get("SERVO_PULLUP", set())
    direct = bool({"R15.2", "R21.2"} & rail)
    diode_ok = (values.get("D40") == "BAT54H" and "D40.2" in rail
                and {"D40.1", "R15.2", "R21.2"} <= isolated and not direct)
    if not direct:
        reversed_diode = "D40.1" in rail and "D40.2" in isolated
        result.update({
            "verdict": "FAIL" if reversed_diode else "CANNOT DETERMINE",
            "direct_resistor_backfeed_path": False,
            "isolation_diode_polarity_verified": diode_ok,
            "reversed_diode": reversed_diode,
            "reason": "D40 isolates the known resistor path; temperature, residual rail voltage, timing and PCB qualification remain open." if diode_ok else "Unrecognized or reversed isolation topology.",
        })
        if diode_ok:
            result["source_limits_25C_only"] = {
                "BAT54H_max_reverse_uA_at_25V": 2,
                "BAT54H_max_forward_V_at_10mA_pulsed": 0.4,
                "limitation": "Manufacturer values at stated test conditions, not a full-temperature bus or rail test.",
            }
        return result
    pullup = 1 / sum(1 / resistance for pin, resistance in
                     [("R15.2", 10000), ("R21.2", 1000)] if pin in rail)
    path = pullup + 33
    result.update({
        "pullup_parallel_ohm_nominal": pullup,
        "direct_resistor_backfeed_path": True,
        "connector_to_rail_path_ohm_nominal": path,
        "backfeed_cases": [
            {"bus_V": bus, "rail_V": rail,
             "calculated_into_rail_mA": max(0, (bus - rail) / path * 1000)}
            for bus, rail in [(3.3, 0), (5, 0), (5, 3.3)]
        ],
        "backfeed_limit": "Ideal driven bus and fixed rail voltages; actual voltage/current depend on source impedance and rail load. Not a measured servo output.",
        "TI_receiver_input_limits_at_3V_to_3V6": {"VIH_min_V": 2, "VIL_max_V": 0.8,
                                                   "input_transition_max_ns_per_V": 10},
        "RC_sensitivity": [
            {"assumed_lumped_C_pF": cap,
             "rise_to_2V_ns": pullup * cap * 1e-3 * math.log(3.3 / 1.3),
             "average_0V8_to_2V_ns_per_V": pullup * cap * 1e-3 * math.log(2.5 / 1.3) / 1.2}
            for cap in [15, 100, 500, 1000]
        ],
        "RC_limit": "Sensitivity model of pull-up node only; excludes distributed cable, other pull-ups, driver delays and Q1 storage. No installed capacitance measurement or timing PASS.",
        "findings": [
            "R15/R21 provide an external path into +3V3; buffer Ioff does not isolate these resistors.",
            "AUTO releases the driver on high bits, so pull-up rise and PNP storage require qualification at 1 Mbps.",
            "TI standard CMOS receiver requires fast transitions; a same-function supplier substitution is not automatically equivalent.",
        ],
    })
    return result


def main():
    root = ET.parse(SOURCE).getroot()
    nets = {n.get("name"): {x.get("ref") + "." + x.get("pin") for x in n.findall("node")}
            for n in root.findall("./nets/net")}
    values = {c.get("ref"): c.findtext("value") for c in root.findall("./components/comp")}
    result = inspect(nets, values)
    assert inspect({}, values)["verdict"] == "CANNOT DETERMINE"
    changed = {name: set(pins) for name, pins in nets.items()}
    changed.get("+3V3", set()).discard("U6.5")
    assert inspect(changed, values)["verdict"] == "CANNOT DETERMINE"
    if result.get("isolation_diode_polarity_verified"):
        reversed_nets = {name: set(pins) for name, pins in nets.items()}
        reversed_nets["+3V3"].remove("D40.2")
        reversed_nets["+3V3"].add("D40.1")
        reversed_nets["SERVO_PULLUP"].remove("D40.1")
        reversed_nets["SERVO_PULLUP"].add("D40.2")
        assert inspect(reversed_nets, values)["verdict"] == "FAIL"
        bypassed = {name: set(pins) for name, pins in nets.items()}
        bypassed["SERVO_PULLUP"].remove("R21.2")
        bypassed["+3V3"].add("R21.2")
        assert inspect(bypassed, values)["verdict"] == "FAIL"
    if result.get("backfeed_cases"):
        assert 5.30 < result["backfeed_cases"][1]["calculated_into_rail_mA"] < 5.31
    result["netlist_sha256"] = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    result["author"] = "foreman/huey-live-01a111f7"
    (ROOT / "out/servo-interface-checks.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
