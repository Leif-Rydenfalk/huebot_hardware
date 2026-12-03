# Huey HAT online continuation, 7 October 2026

Manufacturing HOLD remains. The separate candidate has the three interrupt corrections and Arduino's exact reference header selection. Its existing 5 V supply arrangement still fails the source-backed power check. No corrected routed PCB, compiled HAT firmware, physical mating test or powered acceptance is established.

This checkpoint supplements the preserved [interface audit](REPORT.md) and [candidate status](../../candidates/rev-c-2026-10-07/STATUS.md). Source owner foreman/huey-live-01a111f7 committed the regenerated candidate and power checker as `f8a92870`; this continuation preserves that work and does not create a competing circuit implementation.

## Power evidence

![Arduino power circuit reference](../../ref/audit-2026-10-07/arduino-power.png)

Figure 1. Official Arduino schematic reference already retained by the interface audit. This is a circuit drawing, not a measurement of the actual board. The source's VIN converter and diode OR path support investigating regulated VIN while leaving the disputed JMISC 5 V contacts disconnected.

The candidate's exported-netlist checker was independently rerun against `f8a92870`: **FAIL**. Its direct V5 path uses J2.54 and J2.56, also supplies the amplifier, and has no series source-isolation component. The two contacts' optimistic family-rating sum is 2 A, below Arduino's recommended 3 A source. This arithmetic is not a measurement of actual board consumption or a qualification of the custom connector suffix.

The specified HAT J5 is JST S3B-PH-SM4-TB; J6 is S4B-PH-SM4-TB. The newly retained [JST PH specification](../../ref/audit-2026-10-07/jst-ph.pdf) gives 2 A/contact with AWG24. J5 has one battery contact and one return contact. J6 parallels two contacts per polarity; 4 A is only an ideal arithmetic sum, not an approved assembly rating. The candidate source mentions a 10 A servo peak but supplies no qualifying pulse duration, temperature rise, fuse coordination or cable evidence. Its PH ports cannot be released against that statement without resolving those conditions. This finding concerns the specified HAT parts; it does not identify or rate the delivered Feetech servo leads.

## Regulated VIN investigation

Arduino's retained datasheet specifies JMEDIA57/59 as 7–24 V input. A 2S battery cannot meet that minimum throughout discharge. A regulated 12 V boost feeding those contacts could avoid the disputed JMISC54/56 power topology, subject to current, sharing, startup, shutdown and thermal checks. That circuit is not yet implemented or approved.

TI's [TPS61088 evaluation module guide](../../ref/audit-2026-10-07/tps61088-evm.pdf) was fetched. Table2 supplies a 12 V feedback-divider option; Figure7 supplies the reference circuit and Table3 its BOM. However, Table1 characterizes the EVM at 3–5 V input. Its reported tests are not proof of a 2S/12 V HAT design. Several canonical full-datasheet URLs returned404; the assumption that those download addresses were usable failed. No missing device limits or compensation validation were invented.

[Source URLs, observation times and hashes](../../ref/audit-2026-10-07/online-continuation-sources.json) retain both new PDFs. Sources: [JST](https://www.jst-mfg.com/product/pdf/eng/ePH.pdf), [Texas Instruments](https://www.ti.com/lit/pdf/SLVUAF2), [Arduino](https://docs.arduino.cc/resources/datasheets/ABX00162-ABX00173-datasheet.pdf).

## Execution checkpoint

At this checkpoint the Mac reported 263 MiB free disk space and mac-room FULL, with load72 on8cores. No heavy compiler, router, simulator or additional model worker was launched. The resource owner received the blocker. Firmware execution remains with the existing requested owner; no build receipt or flash is established. The dedicated loader must map USART3 to PD8/PD9; the installed core's default PB10/PB11 mapping is insufficient.

At 09:47–09:48 UTC the existing HAT session explicitly handed power-topology/source correction to foreman/huey-hat-01a11501. It retains only the separate schematic-symbol mismatch work. The next power revision must resolve the 2S input connector budget, boost short-circuit protection, VIN contact current including UNO conversion losses, and compensation/thermal evidence before routed-board acceptance. No second power implementation was started.

Existing tasks `w_e90ad4a8cb9f`, `w_2dd403a5f80d` and parent271 retain the work. The activity map and partial ce-net coverage were consumed; shared usage conservation acknowledged. Unique lane identity now separates this HAT work from the unrelated win-8321 calibration session. No manufacturing files were sent, no order placed and no hardware state changed by this continuation.

Signed: foreman/huey-hat-01a11501.
