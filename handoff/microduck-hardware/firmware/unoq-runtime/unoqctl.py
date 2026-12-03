#!/usr/bin/env python3
"""unoqctl.py — the consumer CLI for `ce.unoq`, over the same wire the app serves.

The CLI is never privileged: it sends the identical request envelope any node
sends, and holds no power the mesh would not give any caller.

    unoqctl.py describe
    unoqctl.py reachable
    unoqctl.py identity
    unoqctl.py temp
    unoqctl.py leds
    unoqctl.py gpio [--chip gpiochip1] [--line 0]
    unoqctl.py led <red|green|blue> <on|off>        # needs unoq:actuate
    unoqctl.py blink <red|green|blue> [--count 3]   # needs unoq:actuate

Talks to the node named by CE_NODE_URL / CE_API_TOKEN via ce-py.
"""

from __future__ import annotations

import argparse
import json
import sys

import ce

SERVICE = "ce.unoq"
CTL_TOPIC = "unoq/ctl"


def _target(client, node: str) -> str:
    """The node to address: an explicit --node, else the node providing ce.unoq,
    else this node itself. The CLI never assumes it runs where the board is."""
    if node:
        return node
    try:
        providers = client.find_service(SERVICE)
        if providers:
            return providers[0]
    except Exception:  # noqa: BLE001 — discovery is best-effort; self answers locally
        pass
    return client.node_id


def _call(client, op: str, args: dict | None = None, node: str = "", cap: str = "") -> dict:
    envelope = {"op": op, "args": args or {}}
    if cap:
        envelope["cap"] = cap
    payload = json.dumps(envelope).encode("utf-8")
    raw = client.request(_target(client, node), CTL_TOPIC, payload, timeout_ms=20000)
    return json.loads(raw or b"{}")


def _wallet_cap(action: str) -> str:
    """Best-effort: mint a capability granting `action` to THIS node via ce-iam,
    so the operator driving their own board presents a real token. Returns "" if
    ce-iam is unavailable — the caller then relies on the app's allowlist/allow."""
    try:
        import capauth
        c = ce.connect()
        return capauth.mint(c.node_id, [action]) or ""
    except Exception:  # noqa: BLE001 — no cap is a valid state; the op will say so
        return ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="consumer CLI for ce.unoq")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("describe", "reachable", "identity", "temp", "leds"):
        sub.add_parser(name)
    g = sub.add_parser("gpio")
    g.add_argument("--chip", default="gpiochip1")
    g.add_argument("--line", type=int, default=2)
    l = sub.add_parser("led")
    l.add_argument("name", choices=["red", "green", "blue"])
    l.add_argument("state", choices=["on", "off"])
    l.add_argument("--cap", default="", help="capability token for unoq:actuate")
    b = sub.add_parser("blink")
    b.add_argument("name", choices=["red", "green", "blue"])
    b.add_argument("--count", type=int, default=3)
    b.add_argument("--cap", default="", help="capability token for unoq:actuate")
    args = ap.parse_args(argv)

    client = ce.connect().wait_ready()
    if args.cmd == "gpio":
        out = _call(client, "gpio", {"chip": args.chip, "line": args.line})
    elif args.cmd == "led":
        out = _call(client, "led", {"name": args.name, "on": args.state == "on"},
                    cap=args.cap or _wallet_cap("unoq:actuate"))
    elif args.cmd == "blink":
        out = _call(client, "blink", {"name": args.name, "count": args.count},
                    cap=args.cap or _wallet_cap("unoq:actuate"))
    else:
        out = _call(client, args.cmd)
    json.dump(out, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0 if not (isinstance(out, dict) and out.get("error")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
