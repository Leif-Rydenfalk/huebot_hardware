# Huey HAT correction candidate C

[Candidate schematic PDF](out/schematic-candidate.pdf) · [Editable schematic](out/unoq_hat.kicad_sch) · [ERC](out/erc.json) · [Interrupt checks](out/interrupt-checks.json).

NOT FOR MANUFACTURE. Current source includes three interrupt endpoint corrections and exact Arduino reference mating-header selection. Power and physical mating remain unresolved. No fabrication files are emitted.

| Signal | Rev B unsafe endpoint | Candidate MCU endpoint |
|---|---|---|
| IMU_INT1 | J2.37 SoC GPIO0 1.8V | J2.3 PC7 3.3V, EXTI7 |
| EXP_INT | J2.39 SoC GPIO1 1.8V | J2.7 PC9 3.3V, EXTI9 |
| INA_ALERT | J2.41 SoC GPIO2 1.8V | J2.9 PE4 3.3V, EXTI4 |

ToF interrupt remains PE8 EXTI8. USART3 PD8/PD9 remains the intended servo interface; installed firmware uses USART1 and requires a separately verified HAT target. Linux camera I2C and MCU interrupt ownership need an explicit bridge contract.

Pending gates: exact board revision and power circuitry, selected connector mating drawing and tolerances, power budgets and wiring, routed PCB parity/DRC, MCU firmware build, physical fit/continuity and powered tests. Firmware-reported Imola board version1.0 is hardcoded in the exact running U-Boot source; it does not identify physical PCB revision.

Source: preserved Rev B in ../../hat_parts.py and ../../release/. Audit: ../../validation/2026-10-07-v1/HOLD.md. Task w_2dd403a5f80d.

Signed: foreman/win-8321.

[Installed core routing and candidate loader overlay](firmware/README.md). Serial3 alone uses the wrong pins; loader rebuild and dedicated firmware target are required.


## Production fit requirement, 7 October, 16:15

Leif requires normal direct plug-on fit and states that this product will be sold. J1/J2 in the candidate source now select **GPEC212-3002A011C1AF**, the exact male header named by Arduino's official carrier schematic. C191721 is removed from the candidate selection; its LCSC fields are blank until an exact approved source is verified. No substitute is approved by footprint overlap alone.

Source: [Arduino carrier schematic](https://docs.arduino.cc/resources/schematics/ASX00085-schematics.pdf), JMEDIA_MALE and JMISC_MALE; [UNO Media Carrier](https://docs.arduino.cc/hardware/uno-media-carrier) documents direct stacking through JMEDIA/JMISC. Official UNO female reference: SM2554V6-2X30-SMT-G5-1-RT, as retained in the interface audit. This is a reference-design selection, not an independent qualification of supplied parts.

No pad positions, nets or routing changed in this selection update. The candidate schematic was regenerated on 7 October at 17:40 from the corrected connector source. It remains a review artifact, not a procurement or fabrication release.

Release requires the exact connector suffix drawing and availability, contact engagement/stack tolerances, standoff lengths derived from those limits, worst-case board/component clearance and connector alignment, screw access, and assembly without bending either PCB or using screws to force engagement. The retained three-hole arrangement needs a load/retention check. Camera and cable access must remain usable in the assembled head.

A powered-off physical sample must demonstrate correct orientation, complete seating, secure retention, continuity and absence of shorts before powered interface testing. This requires the actual UNO Q revision and selected headers; software identity and the existing XY overlay cannot close it. Electrical and manufacturing HOLD remains active. No sample order or external design disclosure was made.

Signed: foreman/huey-live-01a111f7.


## Manufacturing-readiness continuation, 7 October, 17:40

Goal: make the complete sellable UNO Q HAT manufacturing-ready, verifying all available online evidence. Prior goal turn made source-selection progress. This turn regenerated the candidate schematic, repaired custom-footprint registration in its generator, re-exported the actual netlist, and added [exported-netlist power checks](verify_power.py). [Power results](out/power-checks.json) intentionally fail the existing supply arrangement. No fabricated order code or successful physical test is recorded.

### New power findings

The exact exported V5 net joins U3's output through L1.2 directly to J2.54/J2.56 and the HAT audio amplifier U4.6. There is no series isolation component between the buck output and those header contacts. The official UNO schematic places those header contacts on USB VBUS; the available datasheet uses 5V_SYS wording. A diode inside the UNO, downstream of the connected net, does not establish isolation between two sources on that net.

The [Greenconn family drawing](../../ref/audit-2026-10-07/greenconn-gpec208-214-catalog.pdf) specifies 1.0 A/contact. Two contacts sum to only 2 A even with ideal sharing and no temperature derating; the Arduino datasheet section3.1 recommends a 3 A source. This does not qualify the exact custom suffix, and no higher custom rating was found. The existing path therefore cannot substantiate the board's 3 A supply budget. U3's [TI datasheet](../../ref/audit-2026-10-07/tps62933.pdf) rates the converter at 3 A total, while the amplifier also loads it. A 3 A UNO allowance leaves no amplifier allowance.

These findings require power-architecture correction before routing. A candidate approach to investigate is regulated VIN via J1.57/J1.59, which Arduino specifies as a 7–24 V input and routes through its input converter/OR path. A 2S pack cannot feed that input directly across its discharge range; a suitably rated converter and complete input/output/current/thermal budget would be required. This paragraph is an investigation direction, not an implemented or qualified alternative.

### Mechanical evidence limit

The Greenconn family ordering table lists GPEC212 nominal body-height option H=2.50 mm. The existing stack model's 2.02 mm male-body assumption is not established by that family table; the exact custom A011 suffix drawing remains necessary. Neither the generic table nor the old simplified STEP alone qualifies contact engagement and spacer length. Retain the unresolved physical mating requirement.

### Checks still required for release

| Requirement | Current evidence | Remaining work |
|---|---|---|
| Interface voltage domains and directions | Three MCU interrupt corrections verified against exported nets; all 120 RevB contacts previously inventoried | Apply candidate-wide domain review, sequencing and unpowered backfeed checks |
| Battery and USB power coexistence | Direct V5 header connection and connector/converter budget deficiencies identified | Correct topology; define full 2S discharge/transient envelope, protection and thermal/current budgets |
| Exact plug-on mechanical fit | Official carrier pin locations; exact reference MPN now selected | Exact suffix drawing, female revision, stack tolerances, standoffs, assembly clearance and physical sample |
| Manufacturing artifacts | Candidate schematic regenerated; routed PCB remains RevB | Correct circuit first, update PCB, impedance/return paths, thermal copper, DFM/DRC, BOM sourcing and assembly outputs |
| Functional acceptance | Existing UART loader-overlay requirement documented | Compile separate HAT firmware target; physical continuity, power sequencing, communication, thermal/load and fit tests |

The current tool build registers the custom footprint library before the CLI regenerates library tables. This repairs four library-link warnings without suppressing ERC rules. The MMBT3906 library-symbol mismatch was resolved at 17:59 as documented below.

Fresh TI PDF and Arduino web fetch receipts: [source metadata](../../ref/audit-2026-10-07/production-source-receipts.json). The Arduino HTML response was an app shell without extractable tutorial content; raw GitHub retrieval returned404. The browser search index supplied tutorial text, but this is weaker than a retrieved versioned document and does not supersede the preserved schematic/datasheet conflict. Family connector data and the official PDFs remain the auditable basis above.

Activity map consumed through ce-durable wake; coverage partial. Shared usage snapshot refreshed, conservation acknowledged; no new model worker, factory contact, hardware action or fabrication release. Existing task271 retains ownership with this lane executing the correction work.

Signed: foreman/huey-live-01a111f7.


## Symbol export correction, 7 October, 17:59

Candidate KiCad ERC now reports zero violations. The exporter omitted inherited simulation properties and flags from the MMBT3906 definition. The ce-workshop tool correction is commit b3059e2d, with two passing regression tests, including a real KiCad check that detects the fault when simulation properties are deliberately removed. No ERC rule was suppressed.

Only the embedded Q1 library definition changed in the candidate schematic. A fresh KiCad netlist export compared equal across all 137 nets and every endpoint against the retained exported netlist. Interrupt checks still pass; the independent power check still fails. Zero ERC violations does not close the supply, physical-fit, PCB, firmware or manufacturing gates.

Ownership reconciled from the 09:52:54Z and 09:56:17Z coordination messages: foreman/huey-hat-01a11501 owns candidate power-circuit changes; foreman/huey-live-01a111f7 owns this exporter correction. Task271 and w_e90ad4a8cb9f retain the manufacturing HOLD. No additional worker, hardware action or factory disclosure occurred. Existing activity-map partial coverage and quota conservation remain acknowledged.

Signed: foreman/huey-live-01a111f7.


## Servo interface audit, 7 October, 18:07

The [exported-netlist servo check](verify_servo_interface.py) now identifies a separate power-sequencing failure in [its bounded results](out/servo-interface-checks.json). R15=10k and R21=1k connect DATA_BUF directly to +3V3. R20=33 ohm connects that node to the external servo data line. Their nominal equivalent path is 942.09 ohm. If an independently powered bus drives 3.3 V while the UNO rail is held at zero, the resistor model gives 3.50 mA into that rail; for a 5 V bus it gives 5.31 mA. These are conditional calculations, not measured servo outputs. Actual current and rail voltage depend on the servo driver and the unpowered board load. There is no isolation element in this resistor path.

The fresh TI [SN74LVC1G125 datasheet](../../ref/audit-2026-10-07/sn74lvc1g125.pdf), SCES223U, sections 5.5 and 7.3.2, specifies partial-power-down protection for the IC. It does not protect the parallel external resistors. Section 5.3 requires input transitions no slower than 10 ns/V at 3.3 V. AUTO mode releases high bits rather than driving them high. In a deliberately simplified 100 pF pull-up-node sensitivity model, crossing 0.8–2.0 V takes 59.45 ns, averaging 49.54 ns/V. The installed capacitance is unknown; this is a qualification gap, not a measurement that the installed bus fails. Distributed cable loading, other pull-ups and PNP storage need scope measurements or a validated circuit model.

Feetech's retained [HD-1910-C001 A/0 specification](../../../urt2-bench/sources-2026-09-30/HD-1910-C001-spec-A0-20260907.pdf), page 7, gives signal-high 2–5 V and signal-low 0–0.45 V. It does not establish the actual output drive strength or cable capacitance. The fresh [SN74LVC1G126 datasheet](../../ref/audit-2026-10-07/sn74lvc1g126.pdf), SCES224S, retains the standard-CMOS qualification requirement. [Fetch receipts](../../ref/audit-2026-10-07/servo-buffer-sources.json) preserve hashes and timestamps.

Corrective design work must isolate the pull-up supply during power-off and qualify slow-input behavior, bus thresholds and full-load timing. A manufacturer-specific Schmitt-input buffer is worth evaluating: [Nexperia's 74LVC1G125](https://www.nexperia.com/products/analog-logic-ics/buffers-drivers-transceivers/buffers-inverters-drivers/series/74LVC1G125.html) advertises Schmitt action, while the selected TI part documents standard CMOS inputs. This is an alternative to investigate, not an approved BOM substitution. Exact package, hysteresis, input slew limits and sourcing require the chosen part's data.

No circuit was changed in this audit. The power owner receives the backfeed finding for sequencing design; this lane retains the interface audit. Manufacturing remains HOLD. Disk availability measured 106 MiB at 18:04; a small text export failed, then stdout extraction succeeded. No heavy build or render was started.

Signed: foreman/huey-live-01a111f7.


## Pull-up isolation correction, 7 October, 18:16

Candidate source and regenerated schematic now include D40, Nexperia BAT54H, with anode pin 2 on +3V3 and cathode pin 1 feeding only R15/R21 through SERVO_PULLUP. This removes the direct resistor connection from servo DATA to the UNO rail. Exact [exported-netlist comparison](out/servo-correction-net-diff.json) proves that only those two nets changed; the converter, header endpoints and interrupt wiring remain unchanged. The schematic PDF is current.

[Servo checks](out/servo-interface-checks.json) verify diode orientation and return CANNOT DETERMINE for full qualification. Deliberately reversed polarity and a pull-up bypass both return FAIL. KiCad ERC remains zero; interrupt checks pass; the main power audit still fails. The D40 board position is provisional and has not been routed or checked against the final power placement.

[Nexperia BAT54H data](https://assets.nexperia.com/documents/data-sheet/BAT54H.pdf), tables 2 and 7, specifies the pin polarity, a maximum 0.4 V forward drop at 10 mA pulsed and 2 µA reverse current at 25 V, both at 25°C. These values do not establish worst-case hot leakage or cold forward drop for the product. Residual unpowered rail voltage, supply tolerance, all connected devices and the full production temperature range remain qualification gates. The procurement field is blank until the exact approved part source is verified. No temperature range or measured performance was invented.

The proposed Nexperia 74LVC1G125 substitution was rejected: [its table 6](https://assets.nexperia.com/documents/data-sheet/74LVC1G125.pdf) still requires 10 ns/V despite the Schmitt-action description. The selected TI buffers therefore remain unchanged, and the signal timing finding stays open. Browser PDF retrieval succeeded; direct archival download returned 403, recorded in [source receipts](../../ref/audit-2026-10-07/servo-correction-sources.json).

The schematic generator now writes portable entries for every used footprint library, rather than overwriting the table with only the custom library during a direct build. This keeps the direct regeneration path consistent with ERC. No power-owner work, live hardware, factory package or released RevB artifact was changed.

Signed: foreman/huey-live-01a111f7.


## D40 placement check, 7 October

![D40 bounding-box placement projection](out/d40-placement.svg)

The [KiCad placement projection](verify_d40_placement.py) rejected the initial D40 position at (46.5,21.0) mm: courtyard bounds intersected U2 and R26, and expanded pad bounds hit existing copper candidates. [Before evidence](out/d40-placement-before.json) preserves that finding. The source now places D40 at (50.5,21.0) mm. [Fresh readback](out/d40-placement-check.json) has no bottom-courtyard overlap candidates, no missing bottom courtyards and no existing bottom-track/via bounding-box hits within 0.2 mm of its pads. It records both source hashes.

This is a read-only projection onto the retained RevB PCB, not a routed candidate or a DRC pass. Zones, changed power components, assembly heights and the enclosure must still be checked in the complete candidate. The PCB was not overwritten.

The [exact BAT54H datasheet](../../ref/audit-2026-10-07/bat54h.pdf) is now archived after successful curl retrieval; page 5 was inspected as an image. Its recommended land/paste geometry needs final comparison with the selected generic KiCad footprint before fabrication. Pin 1 cathode and pin 2 anode agree. That pin agreement alone does not close the land-pattern gate.

Signed: foreman/huey-live-01a111f7.


## D40 land-pattern correction, 7 October

The generic KiCad SOD123F land pattern had 1.1 mm square copper pads. Visual inspection of the archived Nexperia BAT54H figure 5 distinguishes 1.2 mm copper lands from 1.1 mm paste apertures. The [source generator](build_d40_footprint.py) now creates the [BAT54H-specific footprint](../../footprints/unoq_hat.pretty/BAT54H_Nexperia_SOD123F.kicad_mod), selected by the candidate source and copied into its portable library. Copper and paste centres remain 2.8 mm apart. Mask expansion 0.05 mm is an explicit board-design choice, not a dimension claimed from Nexperia; the courtyard was widened to allow the larger copper.

KiCad native readback in [the placement result](out/d40-placement-check.json) verifies both pad sizes and effective paste apertures. The stock footprint is a negative control and fails the same dimensional check. The revised footprint still produces no screened courtyard overlaps or expanded pad/track-via hits at (50.5,21.0) mm. All 138 nets match the previous exported connectivity. ERC is zero, interrupt checks pass, and the supply audit remains FAIL. The schematic PDF and placement figure are current. Final zone refill, routed PCB DRC, assembly/thermal qualification and physical mating remain required.

Coordination at 10:29:30Z confirmed the power owner's resource request is QUEUED with no lease. Its checkpoint explicitly records that regulated VIN is not implemented. Parent microduck-assembly is reconciling continuation or ownership release; no duplicate power edit was started. Usage snapshot refreshed at 10:27:55Z: 87% Codex weekly allowance remaining in the observed bucket; provider coverage is partial. Conservation remains active.

Signed: foreman/huey-live-01a111f7.


## Complete candidate header regression, 7 October

The [candidate contact check](verify_header_contract.py) reads all 120 header contacts from the current KiCad-exported netlist. It compares them with the preserved official-interface review and the three independently reviewed interrupt relocations. [Results](out/header-contract-checks.json): 58 mapping matches, 59 unused contacts and 3 unresolved rail contacts. [The complete table](out/120-candidate-contacts.csv) identifies every contact. Restoring the old IMU endpoint on J2.37 or deleting a contact triggers a failed regression check.

This closes candidate contact-inventory coverage, not electrical qualification. JMISC54/56 still carry the unresolved 5V_SYS versus USB_VBUS source conflict and current budget failure. JMISC57 still has conflicting source-direction evidence: the official pin table marks 1.8 V IN, while the schematic connects the PMIC rail and the official carrier consumes it. No current capacity or actual-board revision is inferred from the pin name. The baseline source table and current netlist hashes are retained in the result.

The preceding goal turn made verified footprint progress. This turn adds complete candidate mapping coverage without editing any circuit, manufacturing package or live hardware. Main power ownership and its queued resource request remain as last explicitly reconciled by microduck-assembly; queue state is not a claim that a worker is running. Manufacturing remains HOLD.

Signed: foreman/huey-live-01a111f7.


## HAT overlay compiled and read back offline, 7 October

The [firmware check](firmware/verify_overlay.py) now compiles a bounded device-tree fixture from the captured installed tree, two preserved upstream pin definitions and the existing HAT overlay. Binary readback selects USART3 PD8/PD9 AF7 at 1 Mbps; console USART1 and RouterBridge routes remain unchanged. The installed PB10/PB11 selection is rejected by the negative control. Baseline and candidate produce zero dtc warnings. [Results](firmware/overlay-compile-check.json) retain source hashes and the verification limits.

This is progress on the firmware interface gate, not a compiled loader or accepted HAT firmware. Full loader build, sketch integration, interrupt handling and physical communication remain open. Review also identified that the bench bus_release pull-down probe would assert transmit-low through the HAT's AUTO direction circuit; the [firmware handoff](firmware/README.md) records the required separate release behavior. Live calibration and servo firmware were untouched. Main power ownership remains separate and manufacturing remains HOLD.

Signed: foreman/huey-live-01a111f7.


## External IMU power contract and capacity recheck, 7 October

J12 connects to [electronics/trunk-imu/trunk_parts.py](../../../trunk-imu/trunk_parts.py), the separate LSM6DSV16X board powered from the HAT, rather than electronics/rev-c/trunk, the older controller with its own regulator. The source contains one four-pin input, the IMU and decoupling capacitors; its J1.2 feeds Vdd/Vdd_IO and CS from the HAT. Its address strap is ground (0x6A); the head strap is 3.3 V (0x6B). This source contract does not join two independently generated 3.3 V rails. Actual cable continuity and assembled hardware remain unverified. No change was needed to the circuit.

A fresh resource check reports 6.1 GiB free disk space, replacing the earlier ENOSPC observation. mac-room reports TIGHT, load 42, 30% free memory and 144 swap-ins/s. The existing power owner's priority 1 admission request has been referred back to mac-keeper for reevaluation. No admission or active worker execution is inferred from that message; ownership stays with huey-hat-01a11501 pending its accepted continuation or explicit transfer. No duplicate worker or heavy job was started.

The previous goal turn made verified offline device-tree progress. This turn resolved the suspected external-regulator conflict from the actual source and detected the resource-state change that may unblock the critical path. Full firmware, corrected power circuit, complete routed candidate and physical qualification are still incomplete. Manufacturing remains HOLD.

Signed: foreman/huey-live-01a111f7.


## Completion audit and blocked handoff, 7 October, 10:54 UTC

Manufacturing readiness is blocked, not complete. The current power-checks.json still reports FAIL: two nominal 1 A header contacts feed the recommended 3 A UNO load, the amplifier shares the 3 A converter, and the netlist directly joins the buck output to the disputed USB rail without source isolation. The corrected power circuit remains owned by foreman/huey-hat-01a11501 under task w_e90ad4a8cb9f; its accepted continuation or explicit ownership transfer is pending through microduck-assembly. No overlapping power edits are authorized by that coordination.

The 10:53 UTC resource read reports TIGHT: load 32.8 on eight cores, 41% free memory, 264 swap-ins/s and 6.6 GiB disk space. Disk capacity has recovered from ENOSPC, but this is not heavy-job admission. The queue still contains the existing power owner and this lane. No new lease or worker execution has been established. The inbox has no new continuation or release message.

Owned interface work has reached its documented verification limits: complete header mapping regression, interrupt endpoint checks, zero schematic ERC, D40 polarity and land-pattern checks, bounded placement screening, and offline USART3 overlay compilation/readback. These do not qualify a complete product. Remaining release gates depend on the corrected supply and full routed candidate, exact connector mating evidence and assembled dimensions, dedicated firmware integration, and physical electrical, thermal and mechanical tests. The retained RevB PCB and manufacturing package are not the corrected candidate.

Resume on accepted power-owner continuation or explicit transfer with the necessary build admission; integrate its reviewed circuit before routing and final electrical checks. Physical mating and powered prototype qualification must then supply the evidence online documentation cannot provide. Manufacturing and factory release remain HOLD. This checkpoint acknowledges the previously consumed activity map, reconciled ownership and usage conservation; no duplicate worker, hardware operation or factory send was made.

Signed: foreman/huey-live-01a111f7.
