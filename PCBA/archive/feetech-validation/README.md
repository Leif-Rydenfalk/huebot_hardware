# Feetech full-servo electrical validation

Adds the 15 Feetech endpoints to the existing rev B head-board netlist; verifies all 45 servo terminals against the derived nets. Original board and XL330 netlists remain available.

Result: endpoint coverage PASS; generic checks 62 PASS, 0 FAIL, 19 CANNOT DETERMINE. Overall CANNOT DETERMINE, not a build release.

## Reproduce

```sh
python3 electronics/validate_feetech.py --self-test
python3 electronics/validate_feetech.py
```

Expected exits: self-test 0; current validation 3 (unresolved). Fault injections test duplicate ID through the bus checker, missing servo, actual VDD-to-GND miswiring, and 8.5 V outside the vendor band.

[Servo electrical record](../../ce-parts/feetech-hd-1910-c001/electrical.part.json) is sourced to the user-supplied A/0 2026-09-07 PDF with its SHA256 checked at runtime. The pin order is DATA, VDD, GND. Physical mating remains unverified.

IDs use the existing joint numbering as a proposed assignment only. Factory ID is 1; no claim is made that these units have been configured.

## Current cases from the vendor table

| Voltage V | Servos | Idle A | No-load upper A | Rated load A | Stall A | Stall +10% A |
|---:|---:|---:|---:|---:|---:|---:|
| 4.8 | 5 | 0.1 | 0.8 | 2.5 | 6.0 | 6.6 |
| 4.8 | 15 | 0.3 | 2.4 | 7.5 | 18.0 | 19.8 |
| 6.0 | 5 | 0.1 | 0.9 | 3.45 | 8.0 | 8.8 |
| 6.0 | 15 | 0.3 | 2.7 | 10.35 | 24.0 | 26.4 |
| 7.4 | 5 | 0.1 | 1.05 | 4.5 | 10.0 | 11.0 |
| 7.4 | 15 | 0.3 | 3.15 | 13.5 | 30.0 | 33.0 |

These are simultaneous load cases, not predicted gait consumption. The five-servo grouping is a proposed branch, not proof that one daisy-chain connector can carry its aggregate current. No 8.4 V current is extrapolated. The 6.6–8.4 V nominal supply proposal is inside the servo input band; transient, sag, battery discharge, cable/contact capacity and fusing remain unverified.

## Remaining evidence

- Source battery continuous/peak discharge rating and actual harness topology, contact/gauge ratings, fuse coordination and power injection.
- Verify numeric DATA thresholds, firmware packet/register compatibility, startup behaviour and actual servo IDs.
- Include trunk IMU and camera in the complete robot model; they remain outside the current rev B starting model.
- Complete PCB routing/decoupling and mechanical integration checks; DRC alone does not establish operation.

[All results, assignments and terminal checks](results.json) · [Every generic finding](generic-check.txt).

## Voltage verdict propagation, 19 September 2026

A failed nominal voltage check now forces overall FAIL and exit 2. [Fault-injection evidence and reproduction](../../research/production-electronics-2026-09-19/README.md) preserve the previous incorrect CANNOT DETERMINE result and the corrected result. Actual hardware qualification remains unresolved.
