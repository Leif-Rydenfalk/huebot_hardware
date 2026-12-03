#!/usr/bin/env python3
"""diagrams.py - the three rev C electronics diagrams, hand-built SVG, stdlib only.

Writes, next to this file:
  block-diagram.svg       battery, two boards, Radxa, sensors, 15 servos on their branches
  power-tree.svg          every power stage with its current and its rating
  neck-cable-pinout.svg   every conductor in the neck cable: gauge, signal, current

Run:  python3 diagrams.py
Then: rsvg-convert -w 1600 x.svg -o x.png   (or qlmanage -t -s 1600 -o . x.svg)

Numbers come from, and are cited in, STATUS.md and DATASHEET.md in this folder.
Nothing here reads or writes any other folder.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))

FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"
MONO = "SF Mono, Menlo, Consolas, monospace"

BG = "#fbfaf7"
INK = "#1b1b1b"
MUTE = "#5c5c5c"
LINE = "#3a3a3a"
OK = "#15713a"
WARN = "#a86100"
BAD = "#b3261e"
UNK = "#6b6b6b"
FILL_BOARD = "#ffffff"
FILL_SUB = "#f2f0ea"
FILL_PWR = "#fdf3e3"
FILL_DATA = "#e9f1fb"
FILL_SERVO = "#eef6ee"


def esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


class Svg:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.p = []

    def add(self, s):
        self.p.append(s)

    def rect(self, x, y, w, h, fill=FILL_BOARD, stroke=LINE, sw=1.4, rx=6, dash=None):
        d = ' stroke-dasharray="%s"' % dash if dash else ""
        self.add('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%s" fill="%s" '
                 'stroke="%s" stroke-width="%s"%s/>' % (x, y, w, h, rx, fill, stroke, sw, d))

    def text(self, x, y, t, size=13, anchor="start", fill=INK, weight="normal", mono=False):
        self.add('<text x="%.1f" y="%.1f" font-family="%s" font-size="%s" fill="%s" '
                 'text-anchor="%s" font-weight="%s">%s</text>'
                 % (x, y, MONO if mono else FONT, size, fill, anchor, weight, esc(t)))

    def line(self, x1, y1, x2, y2, stroke=LINE, sw=1.4, dash=None):
        d = ' stroke-dasharray="%s"' % dash if dash else ""
        self.add('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
                 'stroke-width="%s"%s stroke-linecap="round"/>' % (x1, y1, x2, y2, stroke, sw, d))

    def path(self, d, stroke=LINE, sw=1.4, fill="none", marker=True, dash=None):
        m = ' marker-end="url(#arrow)"' if marker else ""
        da = ' stroke-dasharray="%s"' % dash if dash else ""
        self.add('<path d="%s" fill="%s" stroke="%s" stroke-width="%s"%s%s '
                 'stroke-linejoin="round" stroke-linecap="round"/>' % (d, fill, stroke, sw, da, m))

    def arrow(self, x1, y1, x2, y2, stroke=LINE, sw=1.8):
        self.add('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%s" '
                 'marker-end="url(#arrow)" stroke-linecap="round"/>' % (x1, y1, x2, y2, stroke, sw))

    def save(self, name):
        head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
                'viewBox="0 0 %d %d">\n' % (self.w, self.h, self.w, self.h))
        defs = ('<defs>'
                '<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
                'markerHeight="7" orient="auto-start-reverse">'
                '<path d="M 0 0 L 10 5 L 0 10 z" fill="%s"/></marker>'
                '<marker id="dot" viewBox="0 0 6 6" refX="3" refY="3" markerWidth="5" '
                'markerHeight="5"><circle cx="3" cy="3" r="3" fill="%s"/></marker>'
                '</defs>\n' % (LINE, LINE))
        bg = '<rect width="%d" height="%d" fill="%s"/>\n' % (self.w, self.h, BG)
        out = head + defs + bg + "\n".join(self.p) + "\n</svg>\n"
        p = os.path.join(HERE, name)
        open(p, "w").write(out)
        print("wrote", p)


def titled(s, title, sub):
    s.text(40, 46, title, size=25, weight="bold")
    s.text(40, 72, sub, size=13.5, fill=MUTE)
    s.line(40, 88, s.w - 40, 88, stroke="#cfcabd", sw=1)


def board(s, x, y, w, h, name, subtitle, rows, fill=FILL_BOARD, accent=INK):
    """A board box: bold name, small subtitle, then one line per row."""
    s.rect(x, y, w, h, fill=fill)
    s.text(x + 14, y + 26, name, size=15.5, weight="bold", fill=accent)
    if subtitle:
        s.text(x + 14, y + 44, subtitle, size=11.5, fill=MUTE)
    yy = y + (64 if subtitle else 48)
    for r in rows:
        if isinstance(r, tuple):
            txt, col = r
        else:
            txt, col = r, INK
        s.text(x + 14, yy, txt, size=12, fill=col)
        yy += 18
    return yy


def chain(s, x, y, ids, label, note, note_col=INK):
    """A servo daisy chain: little boxes joined by short leads.

    The label sits to the RIGHT of the last box so the feed arrow can come
    into the first box from the left without crossing any text.
    """
    bw, bh, gap = 62, 40, 22
    s.text(x + len(ids) * (bw + gap) + 4, y + 17, label, size=12.5, weight="bold")
    for i, sid in enumerate(ids):
        bx = x + i * (bw + gap)
        s.rect(bx, y, bw, bh, fill=FILL_SERVO, rx=5)
        s.text(bx + bw / 2, y + 18, sid[0], size=12.5, anchor="middle", weight="bold")
        s.text(bx + bw / 2, y + 32, sid[1], size=9.5, anchor="middle", fill=MUTE)
        if i:
            s.line(bx - gap, y + bh / 2, bx, y + bh / 2, sw=2.2)
    s.text(x, y + bh + 17, note, size=11.5, fill=note_col)
    return x + len(ids) * (bw + gap) - gap


# --------------------------------------------------------------------------- 1
def block_diagram():
    s = Svg(1660, 1080)
    titled(s, "Microduck electronics rev C - block diagram",
           "Two custom boards, one servo bus through the neck, 15 HD-1910 servos + the trunk MCU "
           "as bus ID 200.  2026-09-24")

    # legend
    lx, ly = 1130, 44
    for i, (c, t) in enumerate([(FILL_PWR, "power"), (FILL_DATA, "data / bus"),
                                (FILL_SERVO, "servo")]):
        s.rect(lx + i * 130, ly, 16, 12, fill=c, rx=2, sw=1)
        s.text(lx + i * 130 + 22, ly + 11, t, size=11.5, fill=MUTE)
    s.text(lx, ly + 34, "thick line = power + data on the same cable", size=11, fill=MUTE)

    # battery
    board(s, 40, 150, 180, 120, "NP-F550 2S", "6.6 - 8.4 V, 2600 mAh",
          ["18.7 Wh, 2 x 18650", ("max discharge: unpublished", UNK),
           ("35 min at 31.8 W", WARN)], fill=FILL_PWR)

    # trunk board
    tb_x, tb_y, tb_w, tb_h = 280, 118, 360, 430
    s.rect(tb_x, tb_y, tb_w, tb_h, fill=FILL_BOARD, sw=2)
    s.text(tb_x + 16, tb_y + 28, "TRUNK BOARD", size=16, weight="bold")
    s.text(tb_x + 16, tb_y + 46, "in the body cavity - not drawn yet", size=11.5, fill=MUTE)
    subs = [
        ("BT1/2  NP-F550 spring contacts", FILL_PWR),
        ("Q1+Q2 AON6407 back-to-back  +  SW1", FILL_PWR),
        ("F1 10 A fuse   D1 SMBJ8.5A TVS", FILL_PWR),
        ("470 uF polymer + 2 x 22 uF star", FILL_PWR),
        ("LP2985A-33  ->  +3V3  (40 mA cap)", FILL_PWR),
        ("LSM6DSV16X IMU   (SPI1, INT1)", FILL_DATA),
        ("STM32G031F6P6  =  bus ID 200", FILL_DATA),
        ("PA0 ADC = the only pack measurement", FILL_DATA),
    ]
    yy = tb_y + 60
    for t, f in subs:
        s.rect(tb_x + 14, yy, tb_w - 28, 26, fill=f, rx=4, sw=1)
        s.text(tb_x + 24, yy + 17, t, size=11.5)
        yy += 32
    # ports
    s.text(tb_x + 16, yy + 16, "ports (PTC per port):", size=11.5, weight="bold", fill=MUTE)
    ports = [("J1 [6] neck", 6.28), ("J2 [5] left leg", 4.50),
             ("J3 [5] right leg", 4.50), ("J4 [3] bench", 0.0)]
    py = yy + 26
    port_y = {}
    for nm, amps in ports:
        s.rect(tb_x + 14, py, tb_w - 28, 24, fill=FILL_SUB, rx=4, sw=1)
        s.text(tb_x + 24, py + 16, nm, size=11.5)
        if amps:
            s.text(tb_x + tb_w - 24, py + 16, "%.2f A rated" % amps, size=11, anchor="end",
                   fill=MUTE)
        port_y[nm.split()[0]] = py + 12
        py += 28

    s.arrow(220, 210, tb_x - 4, 210, sw=2.6)
    s.text(228, 200, "raw pack", size=11, fill=MUTE)

    # neck cable
    nc_x, nc_y, nc_w, nc_h = 690, 150, 150, 150
    s.rect(nc_x, nc_y, nc_w, nc_h, fill=FILL_PWR, dash="6 4")
    s.text(nc_x + nc_w / 2, nc_y + 24, "NECK CABLE", size=13, anchor="middle", weight="bold")
    s.text(nc_x + nc_w / 2, nc_y + 42, "200 mm, 340 deg yaw", size=10.5, anchor="middle", fill=MUTE)
    for i, t in enumerate(["2 x VBAT  22 AWG", "2 x GND   22 AWG",
                           "1 x DATA  26 AWG", "1 x spare 26 AWG"]):
        s.text(nc_x + 12, nc_y + 64 + i * 19, t, size=11, mono=True)
    s.text(nc_x + nc_w / 2, nc_y + 142, "3.14 A / contact = 79 %", size=10.5, anchor="middle",
           fill=OK)

    s.path("M %d %d L %d %d" % (tb_x + tb_w, port_y["J1"], nc_x, nc_y + nc_h / 2), sw=3)
    s.path("M %d %d L %d %d" % (nc_x + nc_w, nc_y + nc_h / 2, 890, nc_y + nc_h / 2), sw=3)

    # head board
    hb_x, hb_y, hb_w, hb_h = 895, 118, 350, 400
    s.rect(hb_x, hb_y, hb_w, hb_h, fill=FILL_BOARD, sw=2)
    s.text(hb_x + 16, hb_y + 28, "HEAD BOARD rev C", size=16, weight="bold")
    s.text(hb_x + 16, hb_y + 46, "65 x 30 mm, 4 layers - first in the head chain",
           size=11.5, fill=MUTE)
    hsubs = [
        ("5 V converter  ->  Radxa pins 2 + 4", FILL_PWR),
        ("F_head PTC 3 A on the converter feed", FILL_PWR),
        ("74LVC1G126 driver  +  1G125 receiver", FILL_DATA),
        ("R6 33R series, TXEN 10k pull-down", FILL_DATA),
        ("MAX98357A  I2S class-D amp", FILL_DATA),
        ("ICS-43434  I2S MEMS mic (bottom port)", FILL_DATA),
        ("J5 [6] ToF socket  (I2C + INT + LPn)", FILL_DATA),
        ("J3 [3] head branch A   J4 [3] branch B", FILL_SERVO),
        ("J7 [3] bench tap", FILL_SERVO),
    ]
    yy = hb_y + 60
    for t, f in hsubs:
        s.rect(hb_x + 14, yy, hb_w - 28, 26, fill=f, rx=4, sw=1)
        s.text(hb_x + 24, yy + 17, t, size=11.5)
        yy += 32
    s.text(hb_x + 16, yy + 12, "6.28 A in, 1.78 A stays here, 4.50 A goes on to the head servos",
           size=11, fill=MUTE)

    # Radxa
    rx_x, rx_y = 1300, 118
    board(s, rx_x, rx_y, 320, 172, "Radxa Zero 3W", "RK3568, 40-pin header",
          ["16 of 27 usable signal pins used", "UART2 /dev/ttyS2 = the bus (1 Mbps)",
           "I2S3 = amp + mic (4 wires)", "I2C3 = ToF", "no ADC on the header",
           ("5 V / 2 A vendor spec, unmeasured", WARN)], fill=FILL_DATA)
    s.path("M %d %d L %d %d" % (hb_x + hb_w, rx_y + 86, rx_x, rx_y + 86), sw=2.4)
    s.text(hb_x + hb_w + 10, rx_y + 78, "40-pin", size=10.5, fill=MUTE)

    board(s, rx_x, 310, 320, 78, "IMX219 camera", "22-pin CSI ribbon, M12 lens",
          ["0 header pins - own connector"], fill=FILL_SUB)
    s.arrow(rx_x + 160, 310, rx_x + 160, 292, sw=1.6)

    board(s, rx_x, 404, 320, 78, "USB-C x 2", "host + OTG",
          ["gamepad / bring-up console"], fill=FILL_SUB)
    s.arrow(rx_x + 160, 404, rx_x + 160, 392, sw=1.6)

    # head peripherals, in the Radxa column so the servo rows below stay clear
    board(s, rx_x, 498, 320, 78, "Speaker 8 R", "2 W, JST PH-2 on the head board",
          ["0.65 A peak"], fill=FILL_SUB)
    board(s, rx_x, 592, 320, 78, "VL53L8CX ToF", "8x8 zones, JST SH-6",
          ["< 40 mA, I2C + INT + LPn"], fill=FILL_SUB)
    s.path("M %d %d L %d %d L %d %d" % (hb_x + hb_w, 470, rx_x - 24, 470, rx_x - 24, 537),
           sw=1.6, marker=False)
    s.arrow(rx_x - 24, 537, rx_x - 2, 537, sw=1.6)
    s.path("M %d %d L %d %d" % (rx_x - 24, 537, rx_x - 24, 631), sw=1.6, marker=False)
    s.arrow(rx_x - 24, 631, rx_x - 2, 631, sw=1.6)

    # servo chains
    s.text(150, 606, "15 x Feetech HD-1910-C001 on one half-duplex bus, 1 Mbps, 50 Hz",
           size=15, weight="bold")
    s.text(150, 626, "Every servo and the trunk MCU sit on the same three wires: GND, VBAT, DATA. "
                    "IDs are the robot's joint map. Only the FIRST lead of each branch is special.",
           size=11.5, fill=MUTE)

    # head branches, stacked below the head board and clear of the Radxa column
    chain(s, 940, 720, [("id30", "neck yaw"), ("id31", "neck pitch"), ("id32", "head roll")],
          "branch A <- head board J3",
          "2.70 A rated, 6.60 A stall - 68 % of one 4 A contact", OK)
    s.path("M %d %d L %d %d L %d %d L %d %d"
           % (1000, hb_y + hb_h, 1000, 690, 902, 690, 902, 740), sw=2.2, marker=False)
    s.arrow(902, 740, 936, 740, sw=2.2)

    chain(s, 940, 830, [("id33", "head pitch"), ("id34", "beak")],
          "branch B <- head board J4", "1.80 A rated, 4.40 A stall - 45 %", OK)
    s.path("M %d %d L %d %d L %d %d L %d %d"
           % (960, hb_y + hb_h, 960, 672, 872, 672, 872, 850), sw=2.2, marker=False)
    s.arrow(872, 850, 936, 850, sw=2.2)

    chain(s, 150, 760, [("id20", "hip yaw"), ("id21", "hip roll"), ("id22", "hip pitch"),
                        ("id23", "knee"), ("id24", "ankle")],
          "left leg <- trunk J2 (5-pin, doubled power)",
          "4.50 A rated on segment 1, 0.90 A on segment 5 - 56 % of 2 x 4 A", OK)
    s.path("M %d %d L %d %d L %d %d" % (tb_x, port_y["J2"], 112, port_y["J2"], 112, 780),
           sw=2.2, marker=False)
    s.arrow(112, 780, 146, 780, sw=2.2)

    chain(s, 150, 890, [("id10", "hip yaw"), ("id11", "hip roll"), ("id12", "hip pitch"),
                        ("id13", "knee"), ("id14", "ankle")],
          "right leg <- trunk J3 (5-pin, doubled power)",
          "same as the left leg; the stock 3-pin lead is fine from servo 2 on", OK)
    s.path("M %d %d L %d %d L %d %d" % (tb_x, port_y["J3"], 78, port_y["J3"], 78, 910),
           sw=2.2, marker=False)
    s.arrow(78, 910, 146, 910, sw=2.2)

    s.text(40, 1000, "Bus budget per 20 ms tick: 1 SYNC WRITE (53 B) + 1 SYNC READ of 16 devices "
                     "(248 B) = 301 B = 3.81 ms = 19.1 % duty.  Ceiling 262 Hz, 5.2x margin.",
           size=12.5)
    s.text(40, 1022, "Pins are not the limit and bytes are not the limit. Current through the "
                     "AMP 2.0-3P contacts is, and the fix is the doubled 5- and 6-pin ports above.",
           size=12.5, fill=WARN)
    s.text(40, 1050, "Sources: electronics/SIGNALS-PIN-BUDGET-REV-C.md, TWO-BOARDS-REV-C.md, "
                     "ce-parts/feetech-hd-1910-c001, ce-parts/radxa-zero-3w.  Drawn by diagrams.py.",
           size=10.5, fill=MUTE)
    s.save("block-diagram.svg")


# --------------------------------------------------------------------------- 2
def power_tree():
    s = Svg(1500, 1200)
    titled(s, "Microduck rev C power tree",
           "Every stage from the pack to the last rail, with the current it carries and the rating "
           "it carries it against.  2026-09-24")

    stages = [
        ("0", "NP-F550 2S pack", "6.6 - 8.4 V, 2600 mAh, 18.7 Wh, 2 x 18650 in series",
         "4.3 A walking", "max continuous: unpublished", "CANNOT DETERMINE", UNK),
        ("1", "Spring contacts in the trunk slot", "BT1 / BT2, custom stamped, no LCSC line",
         "4.3 A", "contact pitch unmeasured", "CANNOT DETERMINE", UNK),
        ("2", "Q1 + Q2  AON6407 back to back", "common source: reverse block AND main switch",
         "0.37 W at 4.3 A", "-30 V, -24 A, 10 mR each", "WORKS", OK),
        ("2a", "SW1 slide switch + 100k + 100nF", "gate net: 84 uA through the switch, "
         "10 ms soft start", "0.39 A inrush", "576 A if you leave it out", "WORKS", OK),
        ("3", "F1  main fuse 10 A", "hard shorts only - it never protects a servo",
         "4.3 A walking", "10 A, 125 V", "WORKS", OK),
        ("4", "D1  SMBJ8.5A TVS", "spike clamp, NOT an 8.4 V limiter",
         "spikes only", "Vbr 9.44 V, clamps at 15.3 V", "WORKS as a clamp", WARN),
        ("5", "Bulk: 470 uF polymer + 2 x 22 uF", "sized for hot-plug and ripple, not hold-up "
         "(2200 uF buys 3.92 ms)", "-", "16 / 25 V", "WORKS", OK),
        ("6", "J1  head port  ->  neck  ->  head board", "6 contacts, power doubled: 2 x VBAT, "
         "2 x GND, DATA, spare", "6.28 A rated / 12.78 A stall", "2 x 4 A = 8 A -> 79 %",
         "WORKS doubled / FAILS on 3 pins", WARN),
        ("7", "J2  left leg  ->  id20..id24", "5 contacts on the first lead, 3 from servo 2 on",
         "4.50 A rated / 11.0 A stall", "2 x 4 A = 8 A -> 56 %", "WORKS doubled", OK),
        ("8", "J3  right leg  ->  id10..id14", "same as the left leg",
         "4.50 A rated", "2 x 4 A = 8 A -> 56 %", "WORKS doubled", OK),
        ("9", "Head board 5 V converter", "candidates: TPS63070 buck-boost / TPS62933 / SY8205",
         "1.59 A at 8.4 V, 2.02 A at 6.6 V", "sag floor 3.68 V decides which",
         "DECISION OPEN", WARN),
        ("9a", "F_head  PTC 3 A on the converter feed", "the one place a PTC cannot nuisance-trip",
         "2.02 A legitimate max", "3 A hold, 16 V", "WORKS", OK),
        ("10", "LP2985A-33 LDO on the trunk board", "3.3 V for the IMU, the MCU and the divider",
         "5 mA nominal", "150 mA part, cap the design at 40 mA", "WORKS below 40 mA", OK),
        ("11", "R1 / R2  100k / 47k  ->  STM32G0 ADC", "the robot's only real battery measurement",
         "57 uA", "2.686 V at 8.4 V, 2.52 mV/LSB", "WORKS", OK),
    ]

    x, w = 60, 1380
    y = 118
    for num, name, note, cur, rating, verdict, col in stages:
        h = 66
        s.rect(x, y, w, h, fill=FILL_PWR if num not in ("9", "9a", "10", "11") else FILL_SUB)
        s.rect(x, y, 52, h, fill="#ece7db", rx=6, sw=1.4)
        s.text(x + 26, y + 40, num, size=17, anchor="middle", weight="bold", fill=MUTE)
        s.text(x + 68, y + 25, name, size=14, weight="bold")
        s.text(x + 68, y + 46, note, size=11.5, fill=MUTE)
        s.text(x + 790, y + 25, cur, size=12.5, mono=True)
        s.text(x + 790, y + 46, rating, size=11.5, fill=MUTE)
        s.text(x + w - 16, y + 38, verdict, size=12.5, anchor="end", weight="bold", fill=col)
        if y + h + 16 < 1050:
            s.line(x + 26, y + h, x + 26, y + h + 16, sw=2)
        y += h + 16

    s.line(60, y + 6, 1440, y + 6, stroke="#cfcabd", sw=1)
    s.text(60, y + 34, "What happens in a fall (a stalled servo is 3.70 R, from the rev B SPICE deck)",
           size=15, weight="bold")
    cols = ["servos stalled", "rail V, pack 0.12 R", "pack current", "rail V, pack 0.25 R",
            "plain 5 V buck?", "buck-boost?"]
    rows = [("1", "7.17 V", "1.9 A", "6.93 V", "yes", "yes"),
            ("3", "6.74 V", "5.5 A", "6.15 V", "yes", "yes"),
            ("5", "6.37 V", "8.6 A", "5.53 V", "marginal", "yes"),
            ("10", "5.59 V", "15.1 A", "4.42 V", "NO", "yes"),
            ("15", "4.98 V", "20.2 A", "3.68 V", "NO", "marginal")]
    cw = [170, 230, 180, 230, 220, 200]
    cx = 60
    ty = y + 62
    for i, c in enumerate(cols):
        s.text(cx + 10, ty, c, size=12, weight="bold", fill=MUTE)
        cx += cw[i]
    ty += 8
    for r in rows:
        s.rect(60, ty, sum(cw), 30, fill="#ffffff", rx=3, sw=1)
        cx = 60
        for i, v in enumerate(r):
            col = BAD if v == "NO" else (WARN if v == "marginal" else INK)
            s.text(cx + 10, ty + 20, v, size=12.5, fill=col, mono=(i in (1, 2, 3)))
            cx += cw[i]
        ty += 34

    s.text(60, ty + 26, "At 10-15 servos stalled the pack current is at or above its own "
                        "protection trip, and that trip is unpublished. No capacitor on our board "
                        "saves that:", size=12.5)
    s.text(60, ty + 46, "2200 uF at 12 W buys 3.92 ms and a fall-stall lasts 100 ms+. The fix is a "
                        "firmware torque limit (register 48) and current readback (register 69), "
                        "not more copper.", size=12.5, fill=WARN)
    s.text(60, ty + 74, "Sources: robot-hat-revb/sim/spice-servo-power.py, "
                        "ce-parts/feetech-hd-1910-c001 spec 5-1/5-4, ce-parts/np-f550, "
                        "LCSC via the JLCPCB parts API 2026-09-24.  Drawn by diagrams.py.",
           size=10.5, fill=MUTE)
    s.h = int(ty + 110)
    s.save("power-tree.svg")


# --------------------------------------------------------------------------- 3
def neck_cable():
    s = Svg(1500, 860)
    titled(s, "Neck cable pinout - rev C",
           "The only cable through the neck. 200 mm, survives 340 deg of head yaw, "
           "TE 292133-6 at both ends.  2026-09-24")

    # connector face
    s.text(60, 128, "Connector face, looking into the housing (TE AMP CT 292133-6, 2.00 mm pitch)",
           size=13.5, weight="bold")
    fx, fy = 60, 148
    s.rect(fx, fy, 6 * 46 + 16, 62, fill=FILL_SUB, rx=5)
    conds = [
        ("1", "VBAT", "red", FILL_PWR, "#c34b3a"),
        ("2", "VBAT", "red", FILL_PWR, "#c34b3a"),
        ("3", "GND", "black", FILL_SUB, "#2b2b2b"),
        ("4", "GND", "black", FILL_SUB, "#2b2b2b"),
        ("5", "DATA", "white", FILL_DATA, "#3b6ea5"),
        ("6", "spare", "blue", "#ffffff", "#7a7a7a"),
    ]
    for i, (n, sig, col, fill, stroke) in enumerate(conds):
        px = fx + 8 + i * 46
        s.rect(px, fy + 8, 38, 46, fill=fill, stroke=stroke, sw=2, rx=4)
        s.text(px + 19, fy + 28, n, size=14, anchor="middle", weight="bold")
        s.text(px + 19, fy + 44, sig, size=9.5, anchor="middle", fill=MUTE)
    s.text(fx, fy + 82, "Pin 1 is the keyed corner. Both ends are wired straight through, "
                        "1 to 1.", size=11.5, fill=MUTE)

    # the table
    ty = 290
    s.text(60, ty - 16, "Every conductor", size=15, weight="bold")
    cols = [("#", 60), ("signal", 120), ("gauge", 100), ("carries", 300),
            ("worst case in this cable", 300), ("rating", 230), ("verdict", 220)]
    cx = 60
    for name, w in cols:
        s.text(cx + 10, ty + 4, name, size=12, weight="bold", fill=MUTE)
        cx += w
    rows = [
        ("1", "VBAT", "22 AWG", "half the head feed", "3.14 A rated / 6.39 A stall",
         "7 A chassis, 4 A contact", "WORKS 79 %", OK),
        ("2", "VBAT", "22 AWG", "half the head feed", "3.14 A rated / 6.39 A stall",
         "7 A chassis, 4 A contact", "WORKS 79 %", OK),
        ("3", "GND", "22 AWG", "half the return", "3.14 A rated / 6.39 A stall",
         "7 A chassis, 4 A contact", "WORKS 79 %", OK),
        ("4", "GND", "22 AWG", "half the return", "3.14 A rated / 6.39 A stall",
         "7 A chassis, 4 A contact", "WORKS 79 %", OK),
        ("5", "DATA", "26 AWG", "half duplex, 1 Mbps, 16 devices",
         "< 40 mA, 33 R series at the driver", "2.2 A chassis", "WORKS", OK),
        ("6", "spare", "26 AWG", "unassigned - second data pair or fault line",
         "0 A", "2.2 A chassis", "held back on purpose", MUTE),
    ]
    yy = ty + 14
    for r in rows:
        s.rect(60, yy, sum(w for _, w in cols), 40, fill="#ffffff", rx=4, sw=1)
        cx = 60
        for i, v in enumerate(r[:-1]):
            s.text(cx + 10, yy + 26, v, size=12,
                   fill=(r[-1] if i == 6 else INK),
                   weight=("bold" if i == 6 else "normal"),
                   mono=(i in (2, 4)))
            cx += cols[i][1]
        yy += 46

    # why three pins is not enough
    wy = yy + 30
    s.rect(60, wy, 1380, 176, fill=FILL_PWR)
    s.text(78, wy + 30, "Why the stock 3-pin servo lead is not enough here, and this 6-pin one is",
           size=15, weight="bold")
    lines = [
        ("The head takes 5 head servos at rated torque (4.50 A) plus the Radxa referred to the bus "
         "(1.78 A) = 6.28 A rated, 12.78 A at stall.", INK),
        ("One TE 292133 contact is rated 4 A (TE's own product page). Through a single 3-pin lead "
         "that is 157 % at rated load and 320 % at stall.", BAD),
        ("Doubling the power contacts gives 8 A per rail: 79 % loaded. Putting the head board "
         "FIRST in the head chain keeps the Radxa's 1.78 A out of every servo body.", OK),
        ("Cost of the fix: one extra 3-pin socket on the head board and one custom 6-way lead. "
         "No second cable through the neck, which the mechanical census has no room for.", INK),
    ]
    for i, (t, c) in enumerate(lines):
        s.text(78, wy + 62 + i * 26, ("- " + t), size=12.5, fill=c)

    s.text(60, wy + 216, "Drop and heat: at 6.28 A over a 400 mm loop, 22 AWG drops 0.067 V and "
                         "dissipates 0.42 W. 26 AWG would drop only 0.336 V but dissipate 2.11 W "
                         "inside a 25 mm neck and run at 3x its", size=11.5, fill=MUTE)
    s.text(60, wy + 234, "chassis rating - so what sizes this cable is ampacity and the per-contact "
                         "rating, not voltage drop.  Sources: electronics/SIGNALS-PIN-BUDGET-REV-C.md "
                         "S6-S8, te.com 292133-3, powerstream wire table.", size=11.5, fill=MUTE)
    s.h = int(wy + 270)
    s.save("neck-cable-pinout.svg")


if __name__ == "__main__":
    block_diagram()
    power_tree()
    neck_cable()
