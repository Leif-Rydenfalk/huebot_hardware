| row | verdict | value | detail |
|---|---|---|---|
| unrouted | PASS | 0 | 0 connections the netlist states and the copper does not make |
| drc | PASS | 0 | KiCad DRC: no violations of any severity |
| placement/outline | PASS | 0 | every courtyard inside Edge.Cuts |
| placement/courtyards | PASS | 0 | no two courtyards on a shared face overlap |
| decoupling | CANNOT DETERMINE |  | no decoupling declared in the spec, so nothing was measured |
| power_width | CANNOT DETERMINE |  | no currents declared |
| pour_islands | CANNOT DETERMINE |  | no plane declared |
| detour | CANNOT DETERMINE |  | no detour limit declared in the spec |
| track_length | report | 882.9 | B.Cu 111.8 mm, F.Cu 771.1 mm |
| vias | report | 189 | GND 74, HAT_3V3 12, V5 10, TOF_LPN 10, TXEN_AUTO 9, TXEN 8, i2s3/LRCK 7, i2s3/SDI 7, VBAT_SW 6, uart2/RX 6, uart2/TX 6, Q1_B 6, TOF_INT 5, i2s3/BCLK 5, DATA_BUF 4, TXEN_GPIO 4, VGATE 4, AMP_SD 2, i2c3/SDA 2, i2c3/SCL 2 |
| longest_nets | report | 108.5 | HAT_3V3 108.5, i2s3/SDI 92.8, uart2/TX 76.8, i2s3/LRCK 75.3, dxl/DATA 55.0, i2s3/BCLK 32.8, TXEN 32.5, i2s3/SDO 31.6, TOF_LPN 29.4, VBAT_MID 29.2 |
| stitching | report | 0 | vias on plane net(s) [] |

summary: CANNOT DETERMINE
