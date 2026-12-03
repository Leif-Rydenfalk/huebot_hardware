#!/usr/bin/env python3
"""ce-unoq ceapp — the Arduino UNO Q on the mesh as `ce.unoq`.

The board is a Qualcomm Dragonwing box (Debian aarch64 + an STM32 MCU) attached
to this node's host over USB. This app is its **mesh door**: it reaches the board
over adb (see `unoq.py` — the only place that knows adb exists) and turns the
board's own facts and its LEDs into ops any node on the mesh can call.

Read ops (`identity`, `temp`, `leds`, `gpio`, `reachable`) are pure observation
and open. The two actuate ops (`led`, `blink`) drive a user LED and require the
capability `unoq:actuate` — an authorizer that throws denies (silence is never
clearance), exactly as twin-gateway gates its `ingest`.

This app does NOT flash the board, change its boot config, or claim its serial
port. It observes and it blinks an LED. That is the honest scope of "use it"
until the board can run a `ce` node of its own (see README, "Why not a node yet").

Config (env): CE_NODE_URL / CE_API_TOKEN (the node, via ce-py),
CE_UNOQ_SERIAL (which board), CE_UNOQ_ADB (the adb binary),
CE_UNOQ_AUTH (authorizer posture for actuate ops: capiam | allowlist | allow |
deny; default capiam).
"""

from __future__ import annotations

import os
import sys

import unoq

# NOTE: `ce` and `capauth` (the ce-py SDK) are imported lazily inside main(), not
# at module load, so the pure ops logic (build_ops / _require) can be imported and
# tested with nothing installed — the ceapp standard's "tests run with nothing
# installed" rule. Only the daemon entry point needs the node SDK.

SERVICE = "ce.unoq"
CTL_TOPIC = "unoq/ctl"
CAP_ACTUATE = "unoq:actuate"


def build_ops(board: "unoq.Board", authorizer, node_id: str) -> dict:
    def reachable(_args):
        """is a board answering adb right now, and which serial"""
        return board.reachable()

    def identity(_args):
        """SoC / OS / kernel / arch / RAM / uptime, read live off the board"""
        return board.identity()

    def temp(_args):
        """named thermal zones (cpu0, cpu1, gpu) in degrees C"""
        return board.temperature()

    def leds(_args):
        """every user LED and whether it is lit"""
        return board.leds()

    def gpio(args):
        """read one GPIO line (args: chip=gpiochip1, line=0)"""
        return board.gpio(args.get("chip", "gpiochip1"), args.get("line", 0))

    def led(args, req):
        """turn a user LED on/off (args: name, on) — cap unoq:actuate"""
        _require(authorizer, req, node_id)
        name = args.get("name") or args.get("led")
        if not name:
            return {"error": "led needs args.name (red|green|blue)"}
        return board.set_led(name, args.get("on", True))

    def blink(args, req):
        """blink a user LED N times (args: name, count, on_ms, off_ms) — cap unoq:actuate"""
        _require(authorizer, req, node_id)
        name = args.get("name") or args.get("led")
        if not name:
            return {"error": "blink needs args.name (red|green|blue)"}
        return board.blink(name, args.get("count", 3),
                           args.get("on_ms", 200), args.get("off_ms", 200))

    return {"reachable": reachable, "identity": identity, "temp": temp,
            "leds": leds, "gpio": gpio, "led": led, "blink": blink}


def _require(authorizer, req, node_id: str):
    """Refuse an actuate op unless the caller is cleared for unoq:actuate.

    The caller presents a capability token at the envelope's top-level ``cap``
    field (the ce convention: ``{"op","cap","args"}``); under the ``capiam``
    posture ce-iam verifies that token grants the action on this node. Under
    ``allowlist``/``allow`` the token is ignored and the authenticated sender is
    what is checked. An authorizer that throws denies — silence is never
    clearance.
    """
    sender = getattr(req, "sender", "") or ""
    cap = req.envelope.get("cap") or CAP_ACTUATE  # a token if presented; else the ability name
    ok = False
    if authorizer is not None:
        try:
            ok = bool(authorizer.authorize(cap, CAP_ACTUATE, sender, node_id))
        except Exception:  # noqa: BLE001 — an authorizer that throws denies
            ok = False
    if not ok:
        raise SystemExit(f"not authorized for {CAP_ACTUATE} — present a capability "
                         "granting it in the request's `cap` field, or ask this node's "
                         "operator to allow your NodeId")


DESCRIBE = {
    "summary": "The Arduino UNO Q on the mesh: what the board is, how warm it is, "
               "and its user LEDs — read freely, actuate with a capability.",
    "doctrine": "The board is reached over adb (its serial port is silent and held "
                "by twin-gateway). This app never flashes, never changes boot config, "
                "never claims the serial port. Read ops observe; led/blink drive a "
                "user LED and require unoq:actuate.",
    "transport": "usb/adb",
    "capabilities": {"actuate": CAP_ACTUATE},
    "leds": sorted(unoq.LEDS),
}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] != "serve":
        sys.stderr.write("ce-unoq: the only command is `serve`\n")
        return 2
    import ce
    import capauth
    client = ce.connect().wait_ready()
    node_id = client.node_id
    board = unoq.Board()
    authorizer = capauth.authorizer_from_env("CE_UNOQ_AUTH", default="capiam")
    ops = build_ops(board, authorizer, node_id)
    return ce.serve_app(SERVICE, CTL_TOPIC, ops, client=client,
                        summary=DESCRIBE["summary"], cli="unoqctl.py",
                        describe=DESCRIBE, workers=2)


if __name__ == "__main__":
    raise SystemExit(main())
