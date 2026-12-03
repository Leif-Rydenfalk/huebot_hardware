# Firmware connection gate for Huey HAT

NOT FOR DEPLOYMENT. The installed Arduino core0.90.0 maps Serial1 to USART1 PB6/PB7 and Serial3 to USART3 PB10/PB11. The HAT requires USART3 PD8/PD9. Changing only the Serial object leaves the wrong physical pins active.

[Candidate overlay](unoq-hat.overlay) remaps USART3 to PD8/PD9 at loader build time. It has not been built or flashed. [Pin contract](pin-contract.json) derives Arduino digital indices from the actual installed variant, rather than equating header pin numbers with Arduino pin indices.

A dedicated firmware target must use Serial3, remap its TX release handling to the PD8 digital index, preserve RouterBridge on LPUART1/Serial2, and implement the MCU notifications for PC7/PC9/PE4 interrupts. The existing `bus_release` semantics assume URT2 arbitration and cannot be copied as HAT acceptance without reviewing its auto-direction circuit. Runtime `begin()` reapplies loader pinctrl, so setting PD8 alternate function once is insufficient.

No changes were made to the live MCU, loader, core installation or servo service. Build and powered checks remain release gates.

Signed: foreman/win-8321.


## Offline overlay compile verification, 7 October

[verify_overlay.py](verify_overlay.py) compiles the captured expanded device tree plus the HAT overlay with clang and dtc, then reads the binary with fdtget. The captured tree omitted the unused PD8/PD9 pin nodes; the check restores exactly those two nodes from the [preserved upstream STM32 pin source](sources/stm32u585aiixq-pinctrl.dtsi). [Source receipts](sources/receipts.json) retain upstream URLs and hashes. These are current upstream snapshots, not proof of the installed loader source revision.

[Readback](overlay-compile-check.json) confirms PD8 AF7 (0x707), PD9 AF7 (0x727), 1 Mbps, and unchanged USART1/RouterBridge pin routes. Both baseline and candidate compilation report zero warnings. The original PB10/PB11 route is a negative control and fails the HAT route requirement. This does not replace Zephyr binding validation, a loader build, sketch linking or physical UART measurement.

The current bench firmware's bus_release routine in servo-bus-control/mcu/sketch/sketch.ino temporarily configures D1/PB6 as INPUT_PULLDOWN to probe its release. A HAT target cannot copy that test onto PD8 unchanged: with JP1 in AUTO, a low TX level turns Q1 on and enables U5, so the probe can drive the shared data line low. The HAT target needs a defined idle-high release and separate acceptance of both jumper modes. No bench firmware, installed core or live device was edited or flashed.

Signed: foreman/huey-live-01a111f7.
