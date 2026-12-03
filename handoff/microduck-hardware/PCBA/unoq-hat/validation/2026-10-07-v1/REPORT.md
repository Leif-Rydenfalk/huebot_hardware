# Huey UNO Q electrical and mating audit

Rev B is on manufacturing hold. It has three incompatible 3.3 V to 1.8 V interrupt connections. Candidate C corrects their schematic endpoints, but is not ready to manufacture. Exact connector mating, actual PCB revision, power isolation, wiring and firmware acceptance remain open.

## Board identified through live access

Read-only ce-net access to Huey returned Arduino UnoQ, 3755164 kB RAM and 31268536320 bytes eMMC. These identify the 4 GB / 32 GB configuration sold as [ABX00173](https://store.arduino.cc/products/uno-q-4gb). [Raw identity receipt](device-identity.json).

SMBIOS reports Imola board version 1.0, but [Arduino source at the exact running bootloader commit](https://github.com/arduino/u-boot/blob/572d34ccadb9/arch/arm/dts/qrb2210-arduino-imola-u-boot.dtsi) hardcodes that value. It is not a PCB revision measurement. The inspected device tree has no board-revision field and the exposed nonvolatile device is SoC qfprom. No PCB label has been observed. Root access establishes configuration; it cannot make this firmware constant a physical measurement.

## All connector contacts checked

| Check | Result | Meaning |
|---|---|---|
| Board contacts | 120 accounted for | 55 mapping PASS, 3 voltage FAIL, 3 power unknown, 59 unused |
| External port contacts | 49 recorded | Actual delivered cable continuity remains unmeasured |
| Source table against released PCB | 0 mismatches | Released hardware contains the three identified faults |
| Two headers against Arduino carrier | 120 of 120 lands, 0.000 mm error | One common translation, same numbering, side and rotation |
| Camera against Arduino carrier | 22 of 22 pin nets and lands match | Does not establish camera cable orientation or signal integrity |
| Trunk IMU connector | 4 of 4 pin nets match trunk design | Does not establish physical cable assembly continuity |

The [120-contact table](120-contacts.csv), [49-contact port table](49-port-contacts.csv) and [machine audit](audit.json) contain the complete records. PASS is confined to the named mapping check. Clean ERC/DRC on Rev B did not detect its voltage-domain misuse.

![Official UNO header connections](../../ref/audit-2026-10-07/jmisc-detail.png)

Figure 1. Arduino’s official JMISC schematic, fetched 7 October. Pin identity comes from this drawing and the current official pin table, independently of the HAT circuit.

## Electrical corrections and unresolved power path

| Circuit | Released Rev B | Candidate C |
|---|---|---|
| IMU INT1 | U7.4, Vdd_IO 3.3 V, directly to J2.37 SoC GPIO0 1.8 V | J2.3 PC7, 3.3 V MCU |
| Expander INT | U2.1 open drain; R2 pulls up to 3.3 V; J2.39 SoC GPIO1 1.8 V | J2.7 PC9, 3.3 V MCU |
| INA226 ALERT | U8.3 open drain; R29 pulls up to 3.3 V; J2.41 SoC GPIO2 1.8 V | J2.9 PE4, 3.3 V MCU |
| Servo UART | PD8 TX / PD9 RX, USART3 AF7 | Same hardware target; firmware target still required |

Candidate interrupt lines use EXTI7, EXTI9 and EXTI4; ToF uses PE8/EXTI8. Reserved SoC SE0 pins are disconnected. [Candidate schematic and status](../../candidates/rev-c-2026-10-07/STATUS.md). This changes interrupt ownership to the MCU, so Linux sensor services need an explicit notification/bridge contract. The local servo firmware currently uses Serial1/USART1 on D0/D1 through URT2, not the HAT USART3 pins. The installed core0.90.0 also maps Serial3/USART3 to PB10/PB11, not PD8/PD9. [Candidate loader overlay and exact pin indices](../../candidates/rev-c-2026-10-07/firmware/README.md) record the required correction. No firmware was flashed.

![Official Arduino power path](../../ref/audit-2026-10-07/arduino-power.png)

Figure 2. Official schematic sheet22. D2801 separates 5V_USB_VBUS from 5V_SYS; the official USB connector and JMISC54/56 share 5V_USB_VBUS on sheet20. Feeding that rail cannot be declared isolated from USB merely because a diode exists downstream.

The October6 datasheet calls JMISC54/56 5V_SYS and permits power input/output. The available schematic calls them 5V_USB_VBUS. Candidate C retains the unresolved power circuit and is explicitly held: its buck must not be approved against either interpretation by assumption. An exact revision schematic or a measured topology is needed before selecting the power-isolation circuit.

JMISC57 supplies the carrier’s TCA9406 1.8 V reference in the schematic, but the datasheet marks it IN. The HAT copies the carrier arrangement; direction and available current still need a reconciled source. The HAT 3.3 V load, camera/ToF modules, servo cable assembly current, fuse/BMS and startup transients also need a complete budget and measured acceptance. The 3 A regulator rating is not a rating for the connector, cable assembly or whole system.

## Mechanical fit and mating

![Existing CAD alignment evidence](../../out/fit/overlay.png)

Figure 3. Previously generated CAD overlay, not a photograph or physical fit result. Fresh official STEP is byte-identical to the reference used for it. Maximum previously reported geometric deviation is 0.010 mm; no physical board measurement is present.

The UNO outline is approximately 68.58 by 53.34 mm. The HAT copies both 2x30 headers at 1.27 mm pitch and three mounting holes. The fourth mounting hole is omitted for the camera connector. All 142 header/camera solder lands match Arduino’s carrier under the same translation (-114.211,-78.334) mm. This checks lateral positioning and numbering only.

The HAT BOM substitutes C191721 for Arduino’s GPEC212-3002A011C1AF. The official UNO female part is SM2554V6-2X30-SMT-G5-1-RT. Manufacturer interoperability, insertion force, contact engagement and stack-height tolerances are not established. The [Greenconn family drawing](../../ref/audit-2026-10-07/greenconn-gpec208-214-catalog.pdf) specifies 1 A/contact and 0.40 mm square pins, with height dependent on ordering code. It does not resolve Arduino’s exact custom suffix. C191721’s land overlap alone cannot prove mating compatibility. Prior claims that this substitution and a 7.2 mm spacer were harmless are not accepted by this audit.

The intended assembly is a plug-on underside carrier secured with standoffs. No latch or snap-lock is specified. Exact spacer height must follow the selected connector’s permitted engagement, board/component clearance and tolerances; physical easy insertion has not been tested.

## Official Arduino files pulled locally

| File | Local copy |
|---|---|
| Both-variant datasheet, modified October6 | [PDF](../../ref/audit-2026-10-07/ABX00162-ABX00173-datasheet.pdf) |
| Official schematic | [PDF](../../ref/audit-2026-10-07/ABX00162-schematics.pdf) |
| Official pinout | [PDF](../../ref/audit-2026-10-07/ABX00162-full-pinout.pdf) |
| Official mechanical STEP archive | [ZIP](../../ref/audit-2026-10-07/ABX00162-step.zip) |
| Official editable CAD and manufacturing source | [ZIP](../../ref/audit-2026-10-07/ABX00162-cad-files.zip) |

Arduino publishes these downloads under the ABX00162 filename; that name does not prove a measured ABX00173 PCB revision. CAD archive contains Allegro BRD and OrCAD DSN plus Gerber/drill source. [Fetch URLs, SHA256 and dates](../../ref/audit-2026-10-07/sources.json). Official reference designs retain their source licence.

## Release gates

1. Match the actual PCB label/revision to the exact power topology; reconcile 5 V and 1.8 V specifications.
2. Select a documented mating header pair, verify rated current and engagement tolerances, then set spacers and clearances.
3. Complete power protection, component/cable assembly budgets and exact cable pinouts against the delivered modules.
4. Route the corrected PCB and pass parity, ERC/DRC and independent domain checks; build the correct MCU UART/interrupt target.
5. Record real insertion, retention, continuity and powered interface tests before release approval.

No manufacturing or powered test has been performed. Prior pending link-send cancellation was sent to the screen owner; delivery acknowledgement remains pending. The existing device owner and assembly orchestrator have received the hold.

Reproduce Rev B contact audit with `python3 electronics/unoq-hat/tools/audit_unoq_interface.py`; exit1 intentionally reports FAIL. Scope is frozen Rev B and reviewed aliases, not a general circuit validator.

Task w_2dd403a5f80d; activity map consumed 7 October, ce-net file coverage partial. Signed: foreman/win-8321.
