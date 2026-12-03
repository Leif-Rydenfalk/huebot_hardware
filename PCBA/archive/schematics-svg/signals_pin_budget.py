# Every number in SIGNALS-PIN-BUDGET-REV-C.md. Sources in the doc.
# HD-1910-C001 at 7.4 V, ce-parts/feetech-hd-1910-c001/electrical.part.json current_cases
IDLE, NOLOAD, RATED, STALL = 0.02, 0.21, 0.90, 2.00
TOL = 0.10                     # stall_tolerance_fraction, same file
STALL_T = STALL * (1 + TOL)    # 2.20 A
VBUS = 7.4
# Radxa Zero 3W: 5 V / 2 A max (brief 5.1 p.5), through a 90 % buck, referred to the bus
RADXA_5V_A = 2.0
RADXA_BUS_A = 5.0 * RADXA_5V_A / 0.90 / VBUS
# MAX98357A: 3.2 W into 4 ohm at 5 V; 8 ohm speaker -> ~1.7 W, 92 % eff -> 1.85 W in
AMP_5V_A = 1.85 / 5.0
print("Radxa at bus  %.2f A ; amp at 5 V %.2f A" % (RADXA_BUS_A, AMP_5V_A))

def branch(n, radxa=False, amp=False):
    e = (RADXA_BUS_A if radxa else 0) + (AMP_5V_A*5/0.9/VBUS if amp else 0)
    return dict(idle=n*IDLE+e, noload=n*NOLOAD+e, rated=n*RATED+e, stall=n*STALL_T+e)

rows = [
 ("neck, whole head (5 servos + Radxa + amp)", branch(5, True, True)),
 ("head sub-branch A: id30,31,32 (3 servos)", branch(3)),
 ("head sub-branch B: id33,34 (2 servos)",    branch(2)),
 ("head electronics only (Radxa + amp)",      branch(0, True, True)),
 ("leg as drawn: 5 servos",                   branch(5)),
 ("leg hip group: 3 servos",                  branch(3)),
 ("leg shank group: 2 servos",                branch(2)),
 ("trunk total: 15 servos + head electronics",branch(15, True, True)),
]
print("\n%-44s %6s %6s %6s %6s" % ("branch","idle","noload","rated","stall"))
for n,r in rows:
    print("%-44s %6.2f %6.2f %6.2f %6.2f" % (n,r['idle'],r['noload'],r['rated'],r['stall']))

# contact ratings, A per circuit (vendor pages, fetched 2026-09-24)
CONTACT = {"TE 292133 AMP CT 2.0mm":4.0,"JST PH 2.0mm":2.0,"JST XH 2.5mm":3.0,
           "JST VH 3.96mm":10.0,"JST SH 1.0mm":1.0,"JST ZH 1.5mm":1.0}
print("\nneck cable: contacts needed per rail (V, and the same again for GND)")
neck = rows[0][1]
for k,a in sorted(CONTACT.items(), key=lambda x:x[1]):
    import math
    print("  %-24s %4.1f A  rated-case %d contacts, stall-case %d" %
          (k, a, math.ceil(neck['rated']/a), math.ceil(neck['stall']/a)))

# wire: ohm/m at 20 C, copper, IEC 60228 / standard AWG table
R = {26:0.1339, 24:0.08422, 22:0.05300, 20:0.03331, 18:0.02095}
L_ONE = 0.200   # m, trunk board -> head board through the neck (head_yaw lead needs 169 mm)
print("\nneck drop, loop = 2 x %.0f mm, at the rated case %.2f A" % (L_ONE*1000, neck['rated']))
print("  %-6s %-10s %-10s %-10s %-10s" % ("AWG","1 cond V","1 cond W","2 par V","2 par W"))
for g in sorted(R):
    Rl = R[g]*2*L_ONE
    I = neck['rated']
    print("  %-6d %-10.3f %-10.2f %-10.3f %-10.2f" % (g, I*Rl, I*I*Rl, I*Rl/2, I*I*Rl/2))
print("\nsame at the stall case %.2f A" % neck['stall'])
for g in sorted(R):
    Rl = R[g]*2*L_ONE; I = neck['stall']
    print("  AWG%-4d 1 cond %.3f V / %.2f W   2 par %.3f V / %.2f W" % (g, I*Rl, I*I*Rl, I*Rl/2, I*I*Rl/2))

# headroom: drop is NOT binding — ampacity is. Print both.
print("\nheadroom: pack empty 6.6 V, head node must stay >= 5.5 V (buck 4.5 V min + 1.0 V margin)"
      " -> neck drop budget 1.10 V; at rated %.2f A that is >= AWG %s per rail (single conductor)"
      % (neck['rated'], [g for g in sorted(R) if neck['rated']*R[g]*2*L_ONE <= 1.10][0]))

# bus timing, reused from inv[key=bus-50hz]
print("\nbus: 301 B x 10 us = 3.81 ms of a 20 ms tick = %.1f%% duty, ceiling %.0f Hz"
      % (3.81/20*100, 1/(3.81e-3)))
