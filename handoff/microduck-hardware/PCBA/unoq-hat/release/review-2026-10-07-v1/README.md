# Huey HAT rev B: schematic and UNO Q fit

Date: 2026-10-07. Author: foreman/win-8321.

The supplied RFQ ZIP omitted the schematic and fit drawings. Its five files are
byte-identical to the existing rev B release: BOM, placement CSV, Gerber ZIP,
top image and bottom image. The schematic already existed in the owning project.
The omission was in the package contents; no circuit redesign was needed.

[Open the illustrated review](index.html) · [Full schematic PDF](huey-hat-schematic.pdf) ·
[Editable KiCad project](kicad/unoq_hat.kicad_pro)

## Schematic

![Rev B circuit schematic, open PDF to zoom](schematic-preview.png)

Figure 1. Fresh KiCad PDF export from the released rev B schematic. It contains
the UNO Q connectors, camera, ToF, servo bus, power, audio, IMU, pack monitor,
touch and foot circuits. This is the circuit represented by the RFQ release.

## How it fits

![CAD illustration: HAT below UNO Q](uno-q-stack.png)

Figure 2. Existing CAD illustration: blue is the UNO Q; green is the HAT below
it. The UNO Q LED matrix stays on the outward face. This is a CAD render, not
a photograph of an assembled board.

![Side view of the modeled stack](uno-q-side.png)

Figure 3. HAT J1 mates to UNO Q JMEDIA; HAT J2 mates to UNO Q JMISC. Both
are 2 x 30 contacts at 1.27 mm pitch. The HAT male headers face upward and
mate to the sockets on the underside of the UNO Q. The HAT components face
downward. The model uses a 7.02 mm PCB surface gap; the selected header's
recorded body-height limit implies up to about 7.2 mm. Actual engagement,
spacer length and screw length require the delivered connectors and board.

![Header and mounting-hole overlay](uno-q-fit-overlay.png)

Figure 4. Recorded October 6 comparison against Arduino's STEP and mechanical
drawing. HAT outline: 68.58 x 53.34 mm. Worst recorded feature deviation:
0.010 mm. Three mounting holes align at (15.24, 50.80), (66.04, 7.62), and
(66.04, 35.56) mm, using the HAT top-view lower-left origin. The fourth hole
at (13.97, 2.54) is intentionally omitted because of the camera connector.
Pin-1 positions are marked in the overlay; match them before mating.

## UNO Q connections in this revision

These are schematic net names and contact numbers, not a new power-on procedure.
J1 means the HAT JMEDIA connector; J2 means the HAT JMISC connector.

| Schematic net | HAT contact(s) |
|---|---|
| GND | J1.1, J1.2, J1.7, J1.8, J1.13, J1.14, J1.19, J1.20, J1.25, J1.26, J1.31, J1.32, J1.37, J1.38, J1.43, J1.44, J1.49, J1.50, J1.55, J1.56, J2.26, J2.27, J2.35, J2.44, J2.58, J2.31, J2.40 |
| +3V3 | J1.58, J1.60, J2.53, J2.55 |
| +1V8 | J2.57 |
| V5 | J2.54, J2.56 |
| CSI0_D0_N | J1.21 |
| CSI0_D0_P | J1.23 |
| CSI0_D1_N | J1.27 |
| CSI0_D1_P | J1.29 |
| CSI0_CK_N | J1.33 |
| CSI0_CK_P | J1.35 |
| CSI0_D2_N | J1.39 |
| CSI0_D2_P | J1.41 |
| CSI0_D3_N | J1.45 |
| CSI0_D3_P | J1.47 |
| CCI_SCL_1V8 | J1.51 |
| CCI_SDA_1V8 | J1.53 |
| CAM_MCLK0 | J1.16 |
| EXP_INT | J2.39 |
| MCU_SDA | J2.18 |
| MCU_SCL | J2.16 |
| TOF_INT | J2.14 |
| MIC_INP | J2.29 |
| MIC_BIAS | J2.33 |
| SERVO_TX | J2.21 |
| SERVO_RX | J2.17 |
| TXEN_GPIO | J2.12 |
| IMU_INT1 | J2.37 |
| INA_ALERT | J2.41 |
| AMP_SD | J2.1 |
| LINE_P | J2.32 |
| LINE_M | J2.34 |

## Verification and limits

All five RFQ entries passed byte-for-byte comparison with release files.
The PDF was regenerated from the packaged schematic. Fresh [ERC](erc.json) and
[DRC with schematic parity](drc.json) found no errors, no unconnected items,
and no schematic-to-PCB mismatches. Retained warnings: two local symbol-library
configuration warnings, one MMBT3906 library-symbol mismatch, and one silkscreen
clearance warning. They are not suppressed. The dated prior release and
fit checks are included separately. CAD agreement does not establish physical
fit, connector engagement, electrical operation, thermal performance or camera
signal integrity. The actual UNO Q and manufactured HAT have not been mated
or powered as part of this task. Prototype review only.

Sources: [manifest](manifest.json), [recorded fit results](recorded-fit-checks.json),
[recorded release checks](recorded-release-checks.json), and
[Arduino UNO Q datasheet](https://docs.arduino.cc/resources/datasheets/ABX00162-ABX00173-datasheet.pdf).
The upstream fit study is `electronics/unoq-hat/FIT-UNOQ-2026-10-06.md`.
Portable owner: `ce-ref://repo/83deadf00a134ab8a49b5ae1eacaf64b45450a8b720dd049cf00e54bb81f59b4/electronics/unoq-hat/`.

Coordination checkpoint: ecosystem-map-20260908-v1 read; live map and wake
consumed October 7, 2026, with remote coverage CANNOT DETERMINE. Usage and
coordination inbox read; no duplicate worker launched. Original RFQ preserved.
No external disclosure or hardware operation performed. Signed: foreman/win-8321.
