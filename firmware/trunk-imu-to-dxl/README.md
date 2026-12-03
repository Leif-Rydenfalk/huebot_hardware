# Trunk IMU firmware provenance and offline evidence

Programme `w_50edb2f8fea4` / run `r_6744239d9a`, 2026-09-19. This bounded firmware investigation consumed the programme's activity-map context and preserves the released acquisition/decoder at commit `0358f755` unchanged. No hardware was opened or operated and nothing was flashed.

**A community replacement compiles, but neither sensor freshness nor compatibility with the preserved local PCB is established.** The original Pollen firmware remains unidentified. The diagnostic offsets below belong only to this replacement and must not be added to the Pollen decoder as if they were an official contract.

## Source identity and coverage

The source is `ScrapMeta/microduck-diy`, pinned at `14ebc239f8f4fae2e287a554e4b6f60afa1359e2`. Its [protocol documentation](scrapmeta/imu_to_dxl/docs/protocol.md) explicitly identifies the diagnostic layout as its own extension. Downloaded sources are unchanged, with [license](scrapmeta/imu_to_dxl/LICENSE), [URL/hash manifest](sources/scrapmeta-manifest.json), [verified integrity](sources/integrity.json), [receipt](sources/receipt.json), and [untruncated repository tree](sources/scrapmeta-tree.json).

Global ce-ref discovery ran first: [search](sources/global-search.json), [repositories](sources/global-repositories.json), [resolution](sources/global-resolve.json). These retain source timestamps and partial / CANNOT DETERMINE coverage; an unreachable source is not proof of absence. Source node: `0e95015b2d034b3c973e1fe22e2e811067c409daa24e01ac8d9eadb1543ed493`. Subsequent [GitHub code search](sources/code-search.json) was capped at 60 hits and is not exhaustive.

Portable owning identity: `ce-ref://repo/83deadf00a134ab8a49b5ae1eacaf64b45450a8b720dd049cf00e54bb81f59b4/research/trunk-imu-firmware-2026-09-19/README.md`. The replica discovery included `ce-ref://repo/30903bd654f97f125c6e99bef11afed96c6a12a2e4113231af4d2d0ee9f20190/README.en.md`. Neither that replica nor the local reconstructed board establishes the fabricated Pollen unit's identity. See the earlier [identity audit](../imu-contact-identity-2026-09-08/AUDIT.md).

## Measured results

- Unmodified upstream host tests passed: [log](host-build.log).
- Unmodified STM32G031F8 ARM target compiled: [log](arm-build.log). Text 4,348 bytes, data 0, BSS 1,512 bytes (488 variables plus 1,024 reserved heap). [Report](report.json) records toolchain and artifact hashes. Compilation is not hardware qualification.
- The [custom host probe](counter_probe.c) uses upstream fake SPI and original firmware sources. [Trace](counter-probe.csv) shows 30 empty-FIFO polls advancing the counter while quaternion and status remain unchanged. A gyro-read failure also reports poll success and advances the counter. Rollover is `65535 → 0 → 1`.
- The inspected [plot](counter-evidence.png) and [browser report](index.html) show this counter is a successful-poll heartbeat, not proof of a new sensor sample.
- [PCB parser](inspect_board.py) reads the actual preserved [KiCad PCB](../../electronics/imu-to-dxl/out/fab/microduck_imu_to_dxl.kicad_pcb), yielding [board contract](board-contract.json). Local U2 is STM32G031F6P6 with PA0/pin 7 as DIR and PA1/pin 8 as IMU_INT1. Community firmware assigns these functions oppositely. This pin mismatch blocks using the built image on that PCB. Its F8 linker target also differs; memory size alone is not the demonstrated blocker.

## Community control table

| Address | Encoding | Meaning |
| --- | --- | --- |
| 0 | u16 LE | Model 10200 |
| 2 | u8 | Firmware version 1 |
| 7 / 8 / 9 | u8 each | ID 200 / baud encoding 3 / return delay 0 |
| 124–129 | 3 × i16 LE | Raw gyro XYZ |
| 130–135 | 3 × binary16 LE | Quaternion XYZ |
| 136–137 | u16 LE | Poll heartbeat modulo 65536 |
| 138 | u8 | Bit 0 present/probed; bit 1 latched SFLP-live |
| 139 | u8 | Reserved zero |
| 140–143 | 2 × i16 LE | Raw acceleration X and Y; no Z |

Initialization may write configuration-failure bit 2 (`0x05`), but ordinary polling overwrites status. Empty FIFO retains the last quaternion and live bit. A failed gyro read is ignored by the outer poll. The allocated table is 152 bytes; this does not establish meaningful fields beyond those above. Evidence: [control_table.c](scrapmeta/imu_to_dxl/firmware/src/control_table.c), [imu_pack.c](scrapmeta/imu_to_dxl/firmware/src/imu_pack.c), [lsm6dsv16x.c](scrapmeta/imu_to_dxl/firmware/src/lsm6dsv16x.c).

## Reproduction and limits

Run `sh reproduce.sh` from this directory with a C compiler, GNU make, Python 3 and `arm-none-eabi-gcc` installed. It builds host tests and ARM output in a temporary directory, executes the synthetic probe, and reads the PCB without opening hardware. The individual commands have passed; the wrapper has not separately been rerun. Then run `python report.py` with Matplotlib installed to assert the trace and regenerate the report. The archived size values describe the observed build; byte-for-byte reproducibility across toolchains or build paths is not claimed.

The next evidence needed is the original firmware/control-table contract or an independently qualified replacement with a true acquisition counter and the correct hardware pin map. No successor decoder, freshness gate, or flash-ready release is justified by these results.
