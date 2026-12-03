# Huebot Bill of Materials

[Project overview](readme.md) · [Build guide](docs/BUILD_GUIDE.md) · [Component specifications](docs/BOM.md)

Parts and purchasing quantities for one Huebot v0.7.3 (print set v0.7.4), from our production part list of 2026-11-08. Prices are **public list prices** with the date we read them; they move, so check the seller page before you order. A dash means there is no single public listing we can point to; the specification is what you buy against.

## Parts list

| No. | Part | Quantity | Purchase link | Specification / notes | Public list price |
| ---: | --- | ---: | --- | --- | --- |
| 1 | Arduino UNO Q 2 GB (ABX00162) | 1 | [Arduino Store](https://store.arduino.cc/products/uno-q) | The 4 GB variant also fits. See [controller notes](docs/BOM.md#controller). | EUR 59.90 (Arduino Store, Nov 2026) |
| 2 | Huebot hat rev F, assembled | 1 | Any PCBA house: upload [schematic/PCB](PCBA/), [BOM](PCBA/BOM/UnoQHatRevF-bom.csv) and [placement](PCBA/CoordinatePoint/UnoQHatRevF-pos.csv) | 4 layers, parts on both sides, two 2 × 30 1.27 mm board-to-board headers to the UNO Q ([LCSC C191721](https://www.lcsc.com/product-detail/C191721.html)) | — |
| 3 | Trunk IMU board rev A, assembled | 1 | Any PCBA house: [Gerbers, BOM, CPL](PCBA/trunk-imu/out/fab/) | LSM6DSV16X, 4-pin SH connector | — |
| 4 | Feetech HD-1910-C001 serial-bus servo | 15 | [Feetech 1688 store](http://detail.1688.com/offer/1090857748997.html) | 34 × 20 × 23 mm, 21 g, 25T spline, TTL half duplex 1 Mbit/s, 12-bit magnetic encoder. Ships with a 15 cm lead. | CNY 45 (1688, Oct 2026) |
| 5 | Feetech URT-2 servo programmer / USB adapter | 1 per workshop | Feetech | Used to set IDs and for the bench bus | — |
| 6 | Bearing MR1622-ZZ, 16 × 22 × 4 mm | 11 | — | Chrome steel, ZZ shield | — |
| 7 | Bearing 10 × 15 × 3 mm ZZ | 2 | — | Ankle. **3 mm wide**, not the 4 mm MR6700 | — |
| 8 | 2S1P 18650 battery pack | 1 | — | 7.4 V nominal, XT30 male on the 20.6 × 38.4 mm end, BMS ≥ 15 A continuous / 30 A peak, fits **20.6 × 38.4 × 71 mm** with the wrap | — |
| 9 | 8.4 V 2S Li-ion charger | 1 | — | XT30 or balance lead to match your pack | — |
| 10 | KCD1-101 rocker switch + XT30 F-F lead, 18 AWG, 245 mm | 1 | — | Switch in the + lead | — |
| 11 | M2 × 5 pan head PH0, black | 116 | — | Head ≤ Ø3.8 mm. [Screw sheet](media/screws/sheet.png) | — |
| 12 | M2 × 8 pan head PH0 | 11 | — | Includes 1 for the neck-corner lock | — |
| 13 | M2.5 × 6 pan head PH1 | 4 | — | Thigh idler axes | — |
| 14 | M2 × 6 + 5 F-M brass standoff | 3 | — | UNO Q to top shell | — |
| 15 | Nylon washer 2.2 × 5 × 1.0 mm | 3 | — | Under the UNO Q | — |
| 16 | IMX219 camera module, M12 lens | 1 | [Huiber Vision 1688](http://detail.1688.com/offer/595063981954.html) · [Waveshare IMX219-D160](https://www.waveshare.com/) | Raspberry Pi v2 board format, 15-pin 1.0 mm FFC socket | CNY 30.5 (1688) · USD 9.79 (Waveshare, at 10) |
| 17 | Camera FFC 22p 0.5 mm → 15p 1.0 mm | 1 | — | The standard Raspberry Pi 5 camera cable; 125-200 mm | — |
| 18 | VL53L8CX ToF on a carrier | 1 | [Pololu 3419](https://www.pololu.com/product/3419) | Or our carrier rev A on a PCBA order | USD 24.95 (Pololu, at 1) |
| 19 | Speaker 28 mm 8 Ω, PH2.0 2-pin lead 150 mm | 1 | — | — | — |
| 20 | Electret microphone 9745, SH1.0 2-pin lead 80 mm | 1 | — | — | — |
| 21 | Copper foil touch pad | 1 | — | Self-adhesive copper tape, SH1.0 2-pin lead 90 mm | — |
| 22 | Cable set and servo leads | 1 set | — | See [cable set](#cable-set) | — |
| 23 | Filament: PLA (white) + TPU 95A (black) | 336 g + 32.7 g | — | Bambu PLA Basic, Bambu TPU 95A HF were used for the reference slices | — |
| 24 | Radxa Zero 3W *(Radxa path only)* | 1 | [Radxa](https://radxa.com/products/zeros/zero3w/) | Design path, not in the v0.7.x head. See [roadmap](ROADMAP.md#3-radxa--arduino-uno-q-path) | — |

## Cable set

Lengths were raised on 2026-11-08 after the wiring check found that the leads through the neck need a service loop while walking. Confirm them on your first robot with the head held at its corner poses before ordering in volume.

| Lead | Ends | Length |
| --- | --- | ---: |
| Servo chain, left leg | HD-1910 plug → JST PHR-3 | 290 mm |
| Servo chain, right leg | HD-1910 plug → JST PHR-3 | 300 mm |
| Neck pitch chain | HD-1910 plug → JST PHR-3 | 320 mm |
| Head yaw | HD-1910 plug → JST PHR-3 | 250 mm |
| Head roll | HD-1910 plug → JST PHR-3 | 95 mm |
| Jaw | HD-1910 plug → JST PHR-3 | 65 mm |
| 2S pack in | XT30 | 350 mm |
| Trunk IMU | SH 4-pin ↔ SH 4-pin | 220 mm |
| ToF | SH 6-pin | 110 mm |
| Touch pad | SH 2-pin | 90 mm |
| Microphone | SH 2-pin | 80 mm |
| Speaker | PH 2-pin | 150 mm |
| Camera FFC | 22p 0.5 → 15p 1.0 | 125 mm |
| Power lead with switch | XT30 F-F, 18 AWG, KCD1-101 in + | 245 mm |

## Suppliers

The companies below have supplied or quoted parts for our builds. Listed by company and public website only; ask them directly for current pricing.

| Part | Maker / seller | Public channel |
| --- | --- | --- |
| Bus servos HD-1910-C001, URT-2 | Feetech (Shenzhen Feite Model) | [feetechrc.com](https://www.feetechrc.com) · [1688 store](http://detail.1688.com/offer/1090857748997.html) |
| Bearings | Dongguan Zoty Bearing | [zotybearing.com](https://www.zotybearing.com) |
| Screw bag | Beijing Kojo Fastening | [kojofastening.com](https://www.kojofastening.com) |
| Hat rev F and trunk IMU PCBA | JLCPCB | [jlcpcb.com](https://jlcpcb.com) |
| Board components | LCSC | [lcsc.com](https://www.lcsc.com) — part numbers are in the [hat BOM](PCBA/BOM/UnoQHatRevF-bom.csv) |
| Camera | Huiber Vision (HBV) | [1688 store](http://detail.1688.com/offer/595063981954.html) |
| ToF | STMicroelectronics VL53L8CX via LCSC, element14, Pololu | [pololu.com/product/3419](https://www.pololu.com/product/3419) |
| Cable set | Hooha Harness (Dongguan) | [hoohawirecable.com](https://www.hoohawirecable.com) |
| 2S 18650 pack | CM Batteries · Ufine Battery | [cmbatteries.com](https://www.cmbatteries.com) · [ufinebattery.com](https://www.ufinebattery.com) |
| Compute | Arduino · Radxa | [store.arduino.cc](https://store.arduino.cc/products/uno-q) · [radxa.com](https://radxa.com/products/zeros/zero3w/) |

## Fastener identification

<img src="media/screws/sheet.png" alt="Three screw types of the Huebot bag: M2 by 5 pan head, M2 by 8 pan head, M2.5 by 6 pan head" width="700">

Three screw sizes cover the whole robot. The bite rule we checked every position against: servo horn 1.6-2.5 mm (3.0 mm deep horn hole); printed pilot or servo case ≥ 3.0 mm. Measured minimums in CAD: horns 1.95-2.10 mm, cases and pilots ≥ 3.23 mm (M2 × 8 ≥ 4.81 mm).

| Size | Qty | Where |
| --- | ---: | --- |
| M2 × 5 | 116 | Horns, servo cases, shells, head, jaw, face, feet; 2 camera board → lens holder; 2 hat |
| M2 × 8 | 11 | 2 power support, trunk base, 4 ankle case → shin, 4 motor support, 1 neck-corner lock |
| M2.5 × 6 | 4 | Thigh idler axes |

Not screwed: trunk IMU (foam tape), ToF (tape behind the top window).

## Build notes

- Quantities are per robot. The bag is counted on the CAD assembly; it has not yet been test-fitted on a printed robot.
- Battery: check size, connector and polarity against your pack before connecting. **We do not ship batteries to the US.**
- Printed parts are in [structure/](structure/), with a separate [print inventory](docs/PRINTING.md).
- The [hat rev F BOM](PCBA/BOM/UnoQHatRevF-bom.csv) lists the components for making the head board. Those components are already included when you buy an assembled board.
