#!/usr/bin/env python3
"""dsnfix.py - what the Specctra export gets wrong about the UNO Q hat.

    python3 tools/dsnfix.py in.dsn out.dsn [--rippable]

The contract of ce-pcb `route --dsn-filter` (same as
ce-designs/halo/electronics/halo_rev_a/dsnfix.py, which this follows).

Why: ce-pcb RoutePlan.run() routed all but 11 nets in 370 s on 2026-10-03, and
finish() then ran 37 CPU-minutes on those 11 without closing one. freerouting
closes the rest, but only if it is told three true things about this board:

  1. In1.Cu (GND) and In2.Cu (GND + V5 + VBAT pours) are planes, not signal
     layers: `(type signal)` -> `(type power)`.
  2. GND, V5 and VBAT are joined by the pours and board.py's bond()/stitch()
     vias. They are dropped from `(network)` so the router does not route
     them pin to pin.
  3. Existing copper is finished work. The CSI0 pairs are Arduino's own
     length-matched tracks copied from the Media Carrier and must never move.
     By default EVERY existing wire and via is `(type protect)`; --rippable
     protects only CSI0 and the plane nets.

Every edit is counted; a rewrite that matched nothing exits 1.

`route --dsn-filter` passes only in/out, so two switches come from the environment:
  DSNFIX_RIPPABLE=1   same as --rippable
  DSNFIX_KEEP=GND     keep these plane nets in (network). With In1.Cu typed power
                      and carrying a GND plane, freerouting then connects a loose
                      GND pin by dropping a via into the plane. Added 2026-10-03
                      (foreman/mac-steward.6): after the fanout fix two GND pads
                      (J3.19, U1.2) were the only GND opens and bond() had no room.
"""
import os
import re
import sys

PLANE_LAYERS = ("In1.Cu", "In2.Cu")
PLANE_NETS = ("GND", "V5", "VBAT")


def _drop_net(s, name):
    i = s.find("(net %s\n" % name)
    if i < 0:
        return s, False
    depth, j = 0, i
    while j < len(s):
        if s[j] == "(":
            depth += 1
        elif s[j] == ")":
            depth -= 1
            if depth == 0:
                j += 1
                break
        j += 1
    return s[:i] + s[j:], True


def fix(s, rippable=False):
    n_layers = 0
    for lay in PLANE_LAYERS:
        s, k = re.subn(r"(\(layer\s+" + re.escape(lay) + r"\s*\n\s*\(type\s+)signal(\))",
                       r"\1power\2", s)
        n_layers += k
    n_prot = 0
    out = []
    for line in s.split("\n"):
        if "(type route)" in line and ("(wire" in line or "(via" in line):
            m = re.search(r"\(net\s+\"?([^\s\"\)]+)\"?\)", line)
            net = m.group(1) if m else ""
            if not rippable or net in PLANE_NETS or net.startswith("CSI0_"):
                line = line.replace("(type route)", "(type protect)")
                n_prot += 1
        out.append(line)
    s = "\n".join(out)
    # only the (network) section, not the wiring section
    a = s.find("(network")
    head, net = s[:a], s[a:]
    dropped = []
    keep = [n for n in os.environ.get("DSNFIX_KEEP", "").split(",") if n]
    for name in PLANE_NETS:
        if name in keep:
            continue
        net, ok = _drop_net(net, name)
        if ok:
            dropped.append(name)
    for name in dropped:            # class references
        net = re.sub(r"(\(class[^\n]*?)\s%s(?=[\s\)])" % re.escape(name), r"\1", net)
    return head + net, {"plane_layers_retyped": n_layers, "protected": n_prot,
                        "dropped_nets": dropped}


def main(argv):
    src, dst = argv[1], argv[2]
    s, st = fix(open(src).read(), rippable="--rippable" in argv or bool(os.environ.get("DSNFIX_RIPPABLE")))
    print(st)
    if st["plane_layers_retyped"] != len(PLANE_LAYERS) or not st["protected"] \
            or not st["dropped_nets"]:
        print("dsnfix: a rewrite matched nothing; refusing", file=sys.stderr)
        return 1
    open(dst, "w").write(s)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
