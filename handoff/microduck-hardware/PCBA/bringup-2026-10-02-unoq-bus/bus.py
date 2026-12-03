#!/usr/bin/env python3
"""Microduck HD-1910 bus servo, Mac side, through the UNO Q MCU (app/, D0/D1 -> URT-2).
Feetech-style packets: FF FF id len inst params chk.

    python3 bus.py scan                    find baud + id (PING broadcast)
    python3 bus.py read  <id> <addr> <n>   raw register read
    python3 bus.py pos   <id>              present position (addr 56, 2 bytes, little endian)
    python3 bus.py move  <id> <delta>      small relative move from present position, then report
    python3 bus.py setid <old> <new>       renumber ONE servo (only it on the bus): unlock 55, ID 5, lock 55
Signed: foreman/microduck-assembly, 2026-10-02."""
import json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
BOARD_DIR = "/home/arduino/microduck-bus"
BAUDS = [1000000, 500000, 115200, 250000, 128000, 76800, 57600, 38400]

class Bus:
    def __init__(self):
        subprocess.run(["adb", "shell", "mkdir -p " + BOARD_DIR], check=True)
        for f in ("agent.py", "bridge.py", "minipack.py"):
            subprocess.run(["adb", "push", os.path.join(HERE, "board", f), BOARD_DIR + "/"], capture_output=True, check=True)
        self.p = subprocess.Popen(["adb", "shell", "cd %s && exec python3 -u agent.py" % BOARD_DIR],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        assert json.loads(self.p.stdout.readline()).get("ready")
    def call(self, m, *a):
        self.p.stdin.write(json.dumps({"m": m, "a": list(a)}) + "\n"); self.p.stdin.flush()
        r = json.loads(self.p.stdout.readline())
        if not r["ok"]: raise RuntimeError("%s: %s" % (m, r["err"]))
        return r["r"]
    def xfer(self, pkt, wait=30):
        n = self.call("bus_send", list(pkt), wait)
        return bytes(self.call("bus_rx", i) for i in range(max(n, 0)))

def packet(i, inst, params=()):
    body = [i, len(params) + 2, inst] + list(params)
    return bytes([0xFF, 0xFF] + body + [(~sum(body)) & 0xFF])

def replies(raw, sent):
    """Valid status packets in raw, skipping our own echo."""
    out, k = [], 0
    if raw.startswith(sent): k = len(sent)
    while k + 6 <= len(raw):
        if raw[k] == 0xFF and raw[k+1] == 0xFF and raw[k+2] != 0xFF:
            i, ln = raw[k+2], raw[k+3]
            end = k + 4 + ln
            if end <= len(raw) and ((~sum(raw[k+2:end-1])) & 0xFF) == raw[end-1]:
                out.append({"id": i, "err": raw[k+4], "data": list(raw[k+5:end-1])}); k = end; continue
        k += 1
    return out

def read(bus, i, addr, n):
    s = packet(i, 2, [addr, n]); r = replies(bus.xfer(s), s)
    return r[0] if r else None

def main():
    bus = Bus(); cmd = sys.argv[1]
    if cmd == "scan":
        for b in BAUDS:
            bus.call("bus_begin", b)
            s = packet(0xFE, 1); raw = bus.xfer(s, 30)
            print(b, raw.hex(" "), replies(raw, s), flush=True)
        return
    baud = int(os.environ.get("BUS_BAUD", 1000000)); bus.call("bus_begin", baud)
    i = int(sys.argv[2])
    if cmd == "read":
        print(read(bus, i, int(sys.argv[3]), int(sys.argv[4])))
    elif cmd == "pos":
        r = read(bus, i, 56, 2); print(r, r and r["data"][0] | r["data"][1] << 8)
    elif cmd == "setid":
        new = int(sys.argv[3]); assert 1 <= new <= 253
        raws = [bus.xfer(packet(i, 2, [56, 2])) for _ in range(20)]
        assert all(len(r) == 8 and len(replies(r, packet(i, 2, [56, 2]))) == 1 for r in raws), \
            "more than one servo answers ID %d: unplug the others first" % i
        for addr, val in ((55, 0), (5, new)):
            s = packet(i, 3, [addr, val]); print("write", addr, val, replies(bus.xfer(s), s))
        s = packet(new, 3, [55, 1]); print("lock", replies(bus.xfer(s), s))
        print("ping new", replies(bus.xfer(packet(new, 1)), packet(new, 1)), "old", replies(bus.xfer(packet(i, 1)), packet(i, 1)))
    elif cmd == "move":
        delta = int(sys.argv[3]); assert abs(delta) <= 400, "first moves stay small"
        r = read(bus, i, 56, 2); p0 = r["data"][0] | r["data"][1] << 8
        tgt = max(0, min(4095, p0 + delta))
        s = packet(i, 3, [42, tgt & 0xFF, tgt >> 8]); print("write", s.hex(" "), replies(bus.xfer(s), s))
        for _ in range(10):
            time.sleep(0.1); r = read(bus, i, 56, 2)
            print("pos", r and (r["data"][0] | r["data"][1] << 8), flush=True)
        print("from", p0, "target", tgt)
main()
