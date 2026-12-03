Microduck rev C trunk board
===========================

76.0 x 32.0 mm, 2291.08 mm2, 4 copper layers
stackup   JLCPCB JLC04161H-7628 — 4-layer 1.6 mm, 7628 prepreg outer, 1.065 mm core
finish    
rules     JLCPCB 4/6-layer FR-4, standard process — the MULTILAYER rules, from the same page
parts     51   nets 28   tracks 485   vias 72   drills 96

READ THIS BEFORE ORDERING
-------------------------

1. THE DESIGN RULES WERE CONFIRMED AGAINST THE FAB'S OWN CAPABILITY PAGE.

   Profile: jlcpcb_multilayer_standard   confirmed 2026-08-30

   READ 2026-08-30 off the archived snapshot of https://jlcpcb.com/capabilities/pcb-capabilities at ce-pcb/data/pages/jlcpcb-capabilities.txt, sha256 5fcc8ed6bd561016aeaf360d70ebc2467dc80ba7d66ded3dd2e9f2fd231b7907, fetched 2026-08-24 — re-fetch and re-diff before trusting it. Every `quote` below was matched VERBATIM against that file (whitespace collapsed) before this profile was written; nothing here was typed from memory.
   WHY THIS PROFILE EXISTS. `jlcpcb_2l_standard` is confirmed and its own `source` says, in capitals, that it is the 2-LAYER process and that a board going out as 4-layer must be re-read against the multilayer figures. Until now there was nowhere to put that reading, so a multilayer board had two choices: `conservative` (honest, unconfirmed, and 2x looser than the fab on track width) or a confirmed profile whose own note says it does not apply. Every multilayer rule below is LOOSER than the 2-layer one it replaces except min_edge_clearance_mm, so this profile does not pass a board that `jlcpcb_2l_standard` would have failed on annular ring.
   WHAT IT DOES NOT COVER. Blind, buried and micro vias: 'Blind/Buried Vias Not supported'. Controlled impedance: the page offers it and this system has no field solver, so a board wanting it orders by the fab's own stackup name and calculator, never off a number computed here. HDI, backdrilling and heavy copper: named on the page as advanced options requiring DFM review, and none of them is a rule this profile holds.

   A capability page changes. Re-read it if this date is old.

2. 12 FOOTPRINTS ARE NOT CONFIRMED AGAINST A DATASHEET.

   Each land pattern below was COMPUTED from a JEDEC family outline. The
   outline is real; whether the orderable part conforms to it is unknown.

   BT1    np-f-contact-2p4 NP-F550 contact
          HAND-DRAWN, not computed: electronics/banana-contact/board.py decision B4, measured pocket B1, DERIVED pitch B3. ENIG required.
   BT2    np-f-contact-2p4 NP-F550 contact
          HAND-DRAWN, not computed: electronics/banana-contact/board.py decision B4, measured pocket B1, DERIVED pitch B3. ENIG required.
   BT3    np-f-contact-2p4 NP-F550 contact
          HAND-DRAWN, not computed: electronics/banana-contact/board.py decision B4, measured pocket B1, DERIVED pitch B3. ENIG required.
   F1     fuse-holder-9p7x5 10 A fuse + holder
          HAND-DRAWN, not computed: Littelfuse 0154010.DR as LCSC C206921 serves it, checked live 2026-09-25: 'SMD,9.7x5mm ... 10A 125V ... 3.81mm 5.03mm 50A 9.73mm Surface Mount Fuse (with Holder)'. Land built from those body numbers, NOT from a Littelfuse recommended-pattern drawing.
   Q1     aos-dfn5x6-8l  AON6407
          HAND-DRAWN, not computed: AOS AON6407 datasheet Rev 0 (Oct. 2011), fetched 2026-09-25, page 1: package named 'DFN5X6', top view with pins 1-4 on the left and 5-8 on the right, VDS -30 V, ID -85 A at VGS -10 V, RDS(ON) < 4.5 mOhm at VGS -10 V and < 6.0 mOhm at VGS -6 V. THE SHEET CARRIES NO PACKAGE OUTLINE - AOS publishes it separately and it was not fetched - and LCSC's own descriptor for C13899 reads 'PDFN-8(5.8x4.9)', which disagrees with 5.0 x 6.0. This land is DFN5X6 nominal at 1.27 mm pitch and it is DECISION T11, NOT A CONFIRMED LAND.
   Q2     aos-dfn5x6-8l  AON6407
          HAND-DRAWN, not computed: AOS AON6407 datasheet Rev 0 (Oct. 2011), fetched 2026-09-25, page 1: package named 'DFN5X6', top view with pins 1-4 on the left and 5-8 on the right, VDS -30 V, ID -85 A at VGS -10 V, RDS(ON) < 4.5 mOhm at VGS -10 V and < 6.0 mOhm at VGS -6 V. THE SHEET CARRIES NO PACKAGE OUTLINE - AOS publishes it separately and it was not fetched - and LCSC's own descriptor for C13899 reads 'PDFN-8(5.8x4.9)', which disagrees with 5.0 x 6.0. This land is DFN5X6 nominal at 1.27 mm pitch and it is DECISION T11, NOT A CONFIRMED LAND.
   C1     polymer-d6p3-smd 220u 16V polymer
          HAND-DRAWN, not computed: LCSC C46550461 MA16V220M6X8, checked live 2026-09-25: 'SMD,D6.3xL7.7mm', 220 uF 16 V polymer aluminium, 35 720 in stock. Land is the D6.3 SMD family's, not a vendor drawing - decision T6 and order blocker.
   C2     polymer-d6p3-smd 220u 16V polymer
          HAND-DRAWN, not computed: LCSC C46550461 MA16V220M6X8, checked live 2026-09-25: 'SMD,D6.3xL7.7mm', 220 uF 16 V polymer aluminium, 35 720 in stock. Land is the D6.3 SMD family's, not a vendor drawing - decision T6 and order blocker.
   D1     do-214aa-smb   SMBJ8.5A TVS
          HAND-DRAWN, not computed: JEDEC DO-214AA (SMB) registered outline as LCSC serves the package for C294862 SMBJ8.5A ('DO-214AA(SMB)', 600 W at 10/1000 us, 8.5 V standoff, 14.4 V clamp, checked live 2026-09-25). The LAND below is the common DO-214AA reflow pattern (pads 2.5 x 2.3 on 4.9 mm centres) and, like Q1/Q2, it is NOT read off a dimensioned vendor drawing.
   F2     chip-1812      3 A PTC
          HAND-DRAWN, not computed: EIA RS-228 / IEC 60115-8 case size 1812, with the body read off LCSC's own served description for C702820 and C7542976 on 2026-09-25: '3.41mm ... 4.73mm', i.e. 4.73 x 3.41 mm body, 1.5 mm high.
   SW1    slide-spdt-8p8x3p9 SS-12D00-G3
          HAND-DRAWN, not computed: LCSC C22355741 SS-12D00-G3, served description 2026-09-25: 'Through Hole-3P,8.8x3.9mm ... SPDT'. Body 8.8 x 3.9, 7.2 mm tall. THE 2.5 mm PIN PITCH IS THE FAMILY'S AND IS NOT IN THAT DESCRIPTION - confirm it before the gerbers go.
   Q3     sot-23-3       MMBT3906 (DNP)
          package sot-23-3: JEDEC TO-236AB registered outline — JEDEC outline TO-236AB. CONFIRM against the datasheet of the exact orderable part before ordering.
          land pattern computed, not drawn: IPC-7351B gullwing (density B) equations, F=0.05 P=0.05 mm → Z=3.345 G=0.298 X=0.572 mm (IPC-7351B gullwing leads, pitch > 0.625 mm)
          pitch 0.95 mm, 2+1 pins, numbered counterclockwise from pin 1 at the top of the left row
          courtyard = land extent + 0.25 mm excess on every side
          Two leads on one side (1, 2) and one on the other (3). The lone lead is pin 3 and it faces AWAY from pins 1 and 2 — which side that lands on in your layout depends on the rotation, so read the placement, not the memory.

3. PACKAGE DIMENSIONS ARE TRANSCRIBED, NOT MEASURED.

   NOT ONE DIMENSION IN THIS FILE WAS MEASURED FROM A PART IN SOMEBODY'S HAND. They are transcriptions of published outlines. That is a much stronger position than cecad/data/atech_footprint.json (which is authored from nothing), and a much weaker one than a micrometer. Before a board is ORDERED, the footprint of every part whose confidence is not `standard` must be checked against the datasheet of the exact orderable part number — `pcbcheck.check_footprints()` prints that list and refuses to go quiet about it.

4. WHAT THE DESIGN RULE CHECK DID NOT CHECK.

   Signal integrity, impedance, return paths, EMC, thermal design beyond a
   bare-trace current figure, and whether the circuit works at all. A board
   that passes DRC is a board that can be MANUFACTURED.

DRC RESULT
----------

   verdict: FAIL
   49 pass, 77 fail, 14 cannot determine

   [FAIL] clearance pad Q2.5 / track SRC on F.Cu
   [FAIL] clearance pad J3.3 / track VBAT on F.Cu
   [FAIL] clearance pad J4.3 / track VBAT on F.Cu
   [FAIL] clearance track VBAT on F.Cu / pad TP2.1
   [FAIL] clearance track V3V3 on F.Cu / pad U2.8
   [FAIL] clearance track V3V3 on F.Cu / pad U2.13
   [FAIL] annular-ring via VBAT
   [FAIL] annular-ring via VBAT
   [FAIL] annular-ring via VBAT
   [FAIL] annular-ring via VBAT
   [FAIL] annular-ring via VBAT
   [FAIL] annular-ring via VBAT_BENCH
   [FAIL] annular-ring via DXL_OE
   [FAIL] annular-ring via DXL_OE
   [FAIL] annular-ring via BYPASS
   [FAIL] annular-ring via BYPASS
   [FAIL] annular-ring via AD_OE
   [FAIL] annular-ring via AD_OE
   [FAIL] annular-ring via AD_OE
   [FAIL] annular-ring via DXL_DRV
   [FAIL] annular-ring via DXL_DRV
   [FAIL] annular-ring via NRST
   [FAIL] annular-ring via NRST
   [FAIL] annular-ring via SPI_SCK
   [FAIL] annular-ring via SPI_SCK
   [FAIL] annular-ring via SPI_NSS
   [FAIL] annular-ring via SPI_NSS
   [FAIL] annular-ring via DXL_DATA
   [FAIL] annular-ring via MCU_TX
   [FAIL] annular-ring via MCU_TX
   [FAIL] annular-ring via DXL_DATA
   [FAIL] annular-ring via MCU_TX
   [FAIL] annular-ring via MCU_RX
   [FAIL] annular-ring via MCU_RX
   [FAIL] annular-ring via VBAT_RAW
   [FAIL] annular-ring via VBAT_RAW
   [FAIL] annular-ring via VBAT_SENSE
   [FAIL] annular-ring via VBAT_SENSE
   [FAIL] annular-ring via SWDIO
   [FAIL] annular-ring via SWDIO
   [FAIL] annular-ring via NRST
   [FAIL] annular-ring via NRST
   [FAIL] annular-ring via NRST
   [FAIL] annular-ring via NRST
   [FAIL] annular-ring via SWCLK
   [FAIL] annular-ring via SWCLK
   [FAIL] annular-ring via SWCLK
   [FAIL] annular-ring via SWCLK
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] annular-ring via GND
   [FAIL] hole-to-hole via GND / via GND
   [FAIL] unrouted DXL_DE
   [FAIL] unrouted GND
   [FAIL] unrouted SPI_MISO
   [FAIL] unrouted V3V3
   [FAIL] current VBAT
   [FAIL] via VBAT
   [CANNOT DETERMINE] netlist microduck_trunk_revc
   [CANNOT DETERMINE] footprint BT1
   [CANNOT DETERMINE] footprint BT2
   [CANNOT DETERMINE] footprint BT3
   [CANNOT DETERMINE] footprint F1
   [CANNOT DETERMINE] footprint Q1
   [CANNOT DETERMINE] footprint Q2
   [CANNOT DETERMINE] footprint C1
   [CANNOT DETERMINE] footprint C2
   [CANNOT DETERMINE] footprint D1
   [CANNOT DETERMINE] footprint F2
   [CANNOT DETERMINE] footprint SW1
   [CANNOT DETERMINE] footprint Q3
   [CANNOT DETERMINE] connectivity BAT_T

FILES
-----
   microduck_trunk_revc-F.Cu.GTL
   microduck_trunk_revc-In1.Cu.G1
   microduck_trunk_revc-In2.Cu.G2
   microduck_trunk_revc-B.Cu.GBL
   microduck_trunk_revc-F.Mask.GTS
   microduck_trunk_revc-B.Mask.GBS
   microduck_trunk_revc-F.Silk.GTO
   microduck_trunk_revc-B.Silk.GBO
   microduck_trunk_revc-F.Paste.GTP
   microduck_trunk_revc-B.Paste.GBP
   microduck_trunk_revc-Edge.Cuts.GKO
   microduck_trunk_revc-PTH.drl
   microduck_trunk_revc-NPTH.drl
   microduck_trunk_revc-positions.csv
   microduck_trunk_revc-bom.csv
   microduck_trunk_revc.kicad_pcb
