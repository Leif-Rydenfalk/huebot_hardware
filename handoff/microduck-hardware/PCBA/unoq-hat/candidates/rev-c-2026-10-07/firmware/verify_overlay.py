#!/usr/bin/env python3
"""Offline dtc compile/readback; does not build or flash an Arduino loader.

Restore two omitted upstream pin nodes into the captured expanded DTS before
applying the candidate overlay. Signed: foreman/huey-live-01a111f7.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parents[2] / "ref/audit-2026-10-07/installed-core-0.90.0.dts"


def run(args):
    return subprocess.run(args, text=True, capture_output=True, timeout=30, check=True)


def main():
    base = BASE.read_text()
    pins = (ROOT / "sources/stm32u585aiixq-pinctrl.dtsi").read_text()
    overlay = (ROOT / "unoq-hat.overlay").read_text()
    nodes = []
    for label in ("usart3_tx_pd8", "usart3_rx_pd9"):
        match = re.search(r"/omit-if-no-ref/\s+" + label + r":\s+" + label + r"\s*\{[^}]+\};", pins)
        if not match:
            raise ValueError("Missing upstream pin node: " + label)
        nodes.append(match.group())
    bridge = re.search(r"lpuart1:\s+(serial@\w+)\s*\{", base).group(1)
    pin_root = "/soc/pin-controller@42020000/"
    with tempfile.TemporaryDirectory(prefix="huey-overlay-") as tmp:
        tmp = Path(tmp)
        def build(name, extra):
            source, pp, dtb = [tmp / (name + suffix) for suffix in (".dts", ".pp.dts", ".dtb")]
            source.write_text('#include <zephyr/dt-bindings/pinctrl/stm32-pinctrl.h>\n' + base + extra)
            pp.write_text(run(["clang", "-E", "-P", "-x", "assembler-with-cpp", "-undef",
                               "-nostdinc", "-I", str(ROOT / "sources/include"), str(source)]).stdout)
            process = run(["dtc", "-I", "dts", "-O", "dtb", "-o", str(dtb), str(pp)])
            return dtb, process.stderr

        def get(dtb, node, prop):
            return run(["fdtget", "-t", "x", str(dtb), node, prop]).stdout.strip()

        original, baseline_warnings = build("baseline", "")
        candidate, candidate_warnings = build("candidate", "\n&pinctrl {\n" + "\n".join(nodes) + "\n};\n" + overlay)
        expected_handles = [get(candidate, pin_root + label, "phandle")
                            for label in ("usart3_tx_pd8", "usart3_rx_pd9")]
        actual = get(candidate, "/soc/serial@40004800", "pinctrl-0").split()
        assert actual == expected_handles, "USART3 does not select PD8/PD9"
        assert get(candidate, pin_root + "usart3_tx_pd8", "pinmux") == "707"
        assert get(candidate, pin_root + "usart3_rx_pd9", "pinmux") == "727"
        assert get(candidate, "/soc/serial@40004800", "current-speed") == "f4240"
        for node in ("/soc/serial@40013800", "/soc/" + bridge):
            assert get(original, node, "pinctrl-0") == get(candidate, node, "pinctrl-0")
        old_route = get(original, "/soc/serial@40004800", "pinctrl-0").split()
        assert old_route != expected_handles, "Original incorrect route escaped negative control"
        report = {
            "scope": "Offline expanded device-tree compile/readback with two restored upstream pin nodes",
            "verdict": "PASS", "USART3_pinmux": {"PD8_AF7": "0x707", "PD9_AF7": "0x727"},
            "baud": 1000000, "USART1_and_RouterBridge_pinctrl_unchanged": True,
            "negative_control": "Installed PB10/PB11 route rejected",
            "baseline_warning_lines": len(baseline_warnings.splitlines()),
            "candidate_warning_lines": len(candidate_warnings.splitlines()),
            "limits": "Not a Zephyr schema check, loader build, sketch link or hardware test. Upstream pin sources are not pinned to the installed loader revision.",
            "baseline_sha256": hashlib.sha256(BASE.read_bytes()).hexdigest(),
            "overlay_sha256": hashlib.sha256((ROOT / "unoq-hat.overlay").read_bytes()).hexdigest(),
            "author": "foreman/huey-live-01a111f7",
        }
        (ROOT / "overlay-compile-check.json").write_text(json.dumps(report, indent=2) + "\n")
        (ROOT / "overlay-compile-warnings.txt").write_text(candidate_warnings.replace(str(tmp), "<temporary>"))
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
