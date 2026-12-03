# Huey UNO Q Rev B manufacturing hold

Do not send Rev B for fabrication or assembly. Leif explicitly stopped manufacturing on 7 October 2026 pending exact fit and electrical compatibility with Huey’s own UNO Q.

The read-only live inventory reports Arduino UnoQ, 3755164 kB usable RAM and 31268536320 bytes eMMC. This matches the ABX00173 4 GB / 32 GB variant. PCB revision is not exposed by the inspected device tree. The later SMBIOS board version 1.0 was proved hardcoded in the exact running bootloader; neither it nor processor revision1.0 establishes PCB revision.

The released circuit has three incompatible voltage interfaces: J2.37 IMU_INT1 uses a 3.3 V IMU I/O supply; J2.39 EXP_INT and J2.41 INA_ALERT have 3.3 V pull-ups. Arduino specifies these SoC pins as 1.8 V. Their reserved interface use also needs correction.

The official UNO schematic connects JMISC54/56 to 5V_USB_VBUS before D2801; the current datasheet calls them 5V_SYS. The HAT drives these pins from its buck. Power compatibility cannot be approved until the actual revision and USB reverse-current path are resolved.

All 120 header contacts and 49 external port contacts are recorded in [audit.json](audit.json), [header table](120-contacts.csv) and [port table](49-port-contacts.csv). All 142 numbered header/camera lands match Arduino’s carrier CAD under one common translation. This does not prove connector mating, insertion force, spacer height or actual cable assembly continuity.

Work continues on a separately versioned corrected candidate. The previous RFQ and review ZIP remain preserved evidence and are not approved manufacturing inputs. Acceptance requires the exact controller interface, selected mating connectors, power-domain and USB checks, complete schematic/PCB parity and ERC/DRC, a firmware binding for PD8/PD9 USART3, and physical mate/continuity evidence. No hardware has been modified or powered by this audit.

Source receipt: current Codex thread 01a11501-a167-78a1-b804-803b8b7ff6b3. Work task w_2dd403a5f80d. Fresh activity map consumed this turn; no duplicate hardware owner or heavy job started.

Signed: foreman/win-8321.

[Full audit and official CAD downloads](REPORT.md).
