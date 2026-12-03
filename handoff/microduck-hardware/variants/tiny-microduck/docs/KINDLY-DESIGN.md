# Microduckling r1: Kindly's design (draft)

Made by Kindly on 2026-11-21 from Leif's prompt alone (repo:ce/docs/KINDLY-MICRODUCK-TEST-2026-11-21.md). Every number marked Assumption is one.

## Requirements

| id | requirement | value | source |
|---|---|---|---|
| R1 | Use Thomas Lengyel's converted smart servos at every joint | 1 bool | Leif's ask, verbatim |
| R2 | Overall height of a scaled-down Microduck (about 0.6 x 26 cm) | 16 cm | Assumption. Torque scales with roughly s^4; 0.6^4 is about 0.13, close to the MG90S/HD-1910 torque ratio |
| R3 | Joint count: 5 per leg (hip yaw, hip roll, hip pitch, knee, ankle) plus neck pitch and head yaw, so the Microduck policy structure carries over | 12 servos | Assumption, proposed. The existing concept B uses 6 SG90; Leif must choose (see human_needed) |
| R4 | Total mass at most | 400 g | Assumption, product target |
| R5 | Worst-joint torque case: whole mass x g x 2 cm lever x 1.5 dynamic x 1.5 safety must be at or below servo stall torque | 4.5 cm effective lever | Assumption; replace with MuJoCo joint torques once the model is scaled |
| R6 | The servo rail regulator carries 2/3 of all servos stalling at once | 0.667 fraction | Assumption |
| R7 | Walking runtime per charge at least | 20 min | Assumption, product target |
| R8 | Wireless (Wi-Fi) control from the phone app, the same as Huey | 1 bool | Assumption, from microduck-console / huey-app, which have phone faces |
| R9 | Servo bus: one half-duplex TTL chain, STS-style IDs 10-14 / 20-24 / 30-31 | 1000000 bit/s | walking-robot-kit/docs/servos.md; Thomas's protocol not confirmed |
| R10 | Servo rail voltage (the SG90/MG90S class is rated to about 6 V) | 6.0 V | sg90-clone-market.md (4.8-6 V on most pages) |
| R11 | The thigh link deflects no more than this under 2 g body load | 0.3 mm | Assumption |
| R12 | No published price and no 'open source' wording until Leif decides | 0 bool | microduck-ce/PRODUCTION-PLAN.md rules |

## What Kindly found (sources)

- A Microduckling design already exists: 'The duckling, concept B: six SG90 servos, one printed joint block repeated', with 5 KiCad boards, 139 STEP and 34 STL files (foreman-ops-1 git-mirrors Leif-Rydenfalk/c.designs.microduckling/README.md (source mac-ts:~/dev/ce-workshop/ce-designs/microduckling))
- Earlier Microduckling iterations: leg r03-r22 (incl. r13dyn), neck r01-r05, shell r01-r09, head r05; neck has a README-MG90S variant (debian ~/cells/iterations/microduckling/*/README.md; ~/drive/docs/macbook/ce-workshop/ce-designs/microduckling/mechanical/neck/README-MG90S.md)
- Leif's earlier order: 'Design the microduckling. a scaled down microduck. Thomas designed servos like the exact small ones we have BU...' (text cut off in the index), status working (goal.rows orchestrator-10280824-991)
- Open order: 'Show me renders of the Microduckling robot using the Microduckling servos' (goal.rows orchestrator-11010832-1184 (open))
- The person is Thomas Lengyel (not 'Lyngyel'), engineer at TroubleMaker Shenzhen, 'is building his own bus servos'. No servo specs are recorded anywhere (crm.people thomas-lengyel; ecosystem/plan/people/thomas-lengyel.md; people/person-thomas-lengyel/README.md)
- Bench part for the duckling: SG90 or MG90S 9 g servo (foreman-ops-1 git-mirrors c.parts.microduckling.bench.a3-sg90-or-mg90s-9-g-servo (file gone on read))
- SG90 data: 23 x 12.2 x 29 mm, 9 g, stall 1.2-1.8 kg·cm at 4.8 V across six vendors; one measured stall current of 360 mA (ProtoSupplies), while TowerPro says 0.5-2 A; LCSC C207248 titled SG90 is a surge arrester (ce-workshop/out/deliver/assembly-pan-sense-turret-v0.0.1/members/part-SG90/docs/sg90-clone-market.md)
- MG90S part folder (TowerPro case datum drawing) (debian ~/dev/ce-workshop/ce-parts/MG90S/)
- Reference full-size servo HD-1910-C001: 34x20x23 mm, 21 g, 12 kg·cm at 6 V, 1.6 A stall at 6 V, 1:320, 12-bit magnetic encoder, STS bus at 1 Mbit/s (microduck-servo-spec/REFERENCE-SPEC.md; walking-robot-kit/docs/servos.md)
- Leif's rule: a different servo means different parts, special handling and retraining the walking network (microduck-servo-spec/README.md (Leif 2026-10-16 16:38))
- Production Microduck is Huebot v0.7.3: 15 x HD-1910, UNO Q plus hat (a 23.94 mm two-board stack) (microduck-ce/PRODUCTION.md; microduck/docs/ARDUINO-STATUS-LEIF-2026-10-03.md)
- An ESP32 that drives a Feetech bus over Wi-Fi already exists (repo servo-bus-over-wifi)
- Microduck is 26 cm tall; servo bus IDs 10-14 / 20-24 / 30-34 (Ming decisions page (search.hybrid); walking-robot-kit/docs/servos.md)
- Production rules: nothing bought without Leif's yes, no price until Leif sets it, never say 'open source', suppliers are contacted only by foreman/business (microduck-ce/PRODUCTION-PLAN.md)
- Feetech micro bus servo pages fetched in September (SCS0009 page saved as a 404, STS3009 and others present) (foreman-ops-1 ~/dev/microduck/research/servos-2026-09-17/fetched/)

## What it could not find

- Thomas Lengyel's smart servo itself: base servo (SG90, MG90S or other), controller MCU, encoder type and resolution, bus protocol (STS-compatible or not), baud rate, voltage range, measured stall torque and current, dimensions, horn spline, weight, unit cost. Nothing on ce-net records any of this.
- The full text of goal orchestrator-10280824-991 (cut off after 'small ones we have BU...').
- The contents of the existing microduckling leg r22, shell r09, head r05 and neck r05 READMEs and the 5 KiCad boards. Not read, so this design does not yet reuse their numbers.
- Microduck / Huey total mass and per-link masses (the MuJoCo model was not read), needed to scale the torque case properly.
- MG90S datasheet values from our ce-parts folder (the README was read, component.json was not). The MG90S torque, mass and stall current below are assumptions.
- Feetech SCS0009 specs: the fetched page is a 404. Its values below are assumptions.
- Real prices for any of these parts. There is no quote on file.
- The WeChat history with Thomas: message-send history returned Not Found.

## CAD parts no family could make

- trunk shells left/right: organic duck shell. No family fits; start from microduckling shell r09
- head shell and beak: organic. Start from microduckling head r05
- neck link: start from microduckling neck r05 / README-MG90S
- thigh, shin and foot links with a horn pocket and idler hub: need a servo-horn-coupled link family. Start from microduckling leg r22
- horn adapter: needs Thomas's output spline (SG90/MG90S stock horns are 20-21T, not confirmed)
- servo pocket matching Thomas's converted case: his outline drawing or STEP is needed first
- TPU foot pads: soft overmould, no family

## Servo bus / main board spec (pcb.netlist input)

Microduckling main board, 40 x 50 mm, 4-layer, four M2 holes inset 3.5 mm. Input: 2S Li-ion/LiPo (6.0-8.4 V) on an XT30 with a P-FET reverse-polarity guard, a 10 A blade or SMD fuse, and a high-side load switch on a slide switch. Servo rail: synchronous buck (TPS56C215 class, 12 A) set to 6.0 V, with 4 x 22 uF output ceramics plus 470 uF polymer bulk, and power traces at least 3.5 mm wide on 1 oz outer copper. Logic: 3.3 V buck (TLV62569 class, 2 A) for an ESP32-S3-WROOM-1-N8R2 module (USB-C native USB for flash and logs, BOOT and RESET buttons, antenna keep-out at the board edge). Servo bus: one half-duplex TTL line at 1 Mbit/s built from 74LVC1G125 + 74LVC1G126 driven by UART TX/RX plus a direction GPIO, 1 k series resistor and 10 k pull-up to 3.3 V on the bus side, a TVS on the bus line, and three JST PH 2.0 3-pin sockets (B3B-PH-K, pin 1 Signal, 2 Vcc 6 V, 3 GND, the same order as the HD-1910) for right leg, left leg and head. IMU: ICM-42688-P on SPI with INT1 to a GPIO, placed near the board centre. Battery sense: 100k/22k divider plus 100 nF into an ADC1 pin. User I/O: one WS2812B-2020 status LED and one user button. Test points on 6V, 3V3, VBAT, GND, BUS. ERC must flag no unpowered inputs, no 6 V rail on any 3.3 V pin, and a pull-up on the EN and strapping pins. The board does not charge the battery; an external balance charger is used.

Result: `pcb/` holds a PARTIAL netlist (USB-C, 3.3 V stand-in rail, LED): the 12-part demo library has none of the spec's parts. ERC passes on what is there.

## Build plan

1. Confirm with Leif which servo he means and whether this continues the existing Microduckling (goal orchestrator-10280824-991, concept B with 6 SG90) or the 12-servo layout proposed here.
2. Through foreman/business, get Thomas's servo facts: base servo, protocol, encoder, torque, current, outline, STEP, register table, and 2 samples. Fill a copy of microduck-servo-spec/MATCH-CHECKLIST.md, the 'duckling' edition.
3. Bench one sample: stall torque with a lever and scale at 6.0 V, stall and idle current, backlash, encoder readback, 30/30 clean bus reads at 1 Mbit/s. Replace every assumed number in constraint_problem and re-solve.
4. Read the leg r22, shell r09, head r05 and neck r05 iterations; rescale them to Thomas's case and the 16 cm envelope; build the cad.design parts above; run the beam cases on the real link sections.
5. Scale the Microduck MJCF to 0.6 with the measured servo model; read peak joint torques from robot.future rollouts; re-check the worst-joint margin against those numbers instead of the 4.5 cm assumption.
6. pcb.netlist Propose from pcb_spec, pass the 10-rule ERC, route, DRC 0, quote 5 boards at JLC (draft only).
7. Train a duckling walking policy (new kinematics means retraining, per Leif 2026-10-16), and add a manifest per huey-robotd/docs/policy-manifest.md.
8. Print 1 set on the H2D (approval card), hand-build prototype 1 at TroubleMaker, run the stand and walk tests, and record the mass on a scale.
9. Make the renders Leif asked for in goal orchestrator-11010832-1184 from the real CAD only (cad.canonical), not stand-ins.
10. After the 5-prototype stage passes, write the product page with Leif's price and get a landed-cost quote at 10 / 100 units via microduck.supply.

## Where a person is needed

- Leif: you wrote 'Thomas Lyngyel'. The CRM has Thomas Lengyel (TroubleMaker, 'building his own bus servos'). Please confirm, and say which base servo he converted (SG90, MG90S or another) and whether he has working samples.
- Leif: continue the existing Microduckling concept B (6 SG90, goal orchestrator-10280824-991) or move to the 12-joint layout proposed here? Six joints is lighter and cheaper but cannot run a Microduck-style walking policy.
- Leif: choose the battery chemistry for a consumer product (2S LiPo is lightest; 2S 18650 Li-ion is safer and runs longer but adds about 57 g).
- foreman/business: send Thomas one short WeChat question as Leif (spec sheet, register table, STEP, 2 samples), with no promise of order size, price or date.
- A person at the bench: measure stall torque and current on one of Thomas's servos at 6.0 V. Every margin in this plan depends on it.
- Leif: yes or no on any order draft (servos, LCSC, JLC); nothing is bought without it.
- Leif: set the price before any product page shows one.
