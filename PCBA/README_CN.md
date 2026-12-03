# Huebot UNO Q 扩展板 — Rev F

[English](README.md) · **简体中文**

Huebot 的头部电路板。它插在 Arduino UNO Q 的两个 2 × 30 1.27 mm 板对板连接器上，包含电源输入、电源轨、电流检测、IMU、舵机总线、音频、触摸以及摄像头/ToF 接口。元件概览：[docs/BOM.md](../docs/BOM.md#head-board-hat-rev-f)。

**状态（2026-12-03）：** 裸板和钢网已生产，首次手工焊接待完成。在本目录记录电源轨测量和舵机总线测试之前，请将 rev F 视为**未验证**。

## Rev F 文件

| 路径 | 内容 |
| --- | --- |
| [UnoQHatRevF.kicad_sch](UnoQHatRevF.kicad_sch) | KiCad 10 原理图 |
| [UnoQHatRevF.kicad_pcb](UnoQHatRevF.kicad_pcb) | KiCad 10 PCB（4 层） |
| [BOM/UnoQHatRevF-bom.csv](BOM/UnoQHatRevF-bom.csv) | 位号、数值、封装、立创编号、数量 |
| [CoordinatePoint/UnoQHatRevF-pos.csv](CoordinatePoint/UnoQHatRevF-pos.csv) | 贴片坐标 |
| [SilkscreenLayout/](SilkscreenLayout/) | 正反面 SVG 和渲染图 |

**Gerber 文件：** 下单前请用 KiCad 10 导出（*文件 → 制造输出 → Gerber* 和 *钻孔文件*，包含全部四层铜）。

## 躯干 IMU 板 — Rev A

[trunk-imu/](trunk-imu/)：KiCad 源文件、DRC/ERC 报告、可直接下单的 [Gerber、BOM 和坐标文件](trunk-imu/out/fab/)、STEP 模型。

## 旧版电路板

见 [archive/](archive/)：UNO Q 扩展板 rev B 及候选 C、Radxa Zero 3W 电子方案（rev C）、早期机器人扩展板、IMU 和舵机控制实验。

## PCB 供应商

我们在 [嘉立创 JLCPCB](https://jlcpcb.com) 下单 PCB/PCBA，在 [立创商城 LCSC](https://www.lcsc.com) 采购元件。任何接受 Gerber、BOM 和坐标文件的 PCBA 厂均可。
