# Huebot — 3MF 打印工程

[English](README.md) · **简体中文**

## 下载对应版本

| 机器人版本 | 完整打印工程 |
| --- | --- |
| **v0.7.4 — 量产版（36 件）** | [huebot_v0.7.4.3mf](huebot_v0.7.4.3mf) |

该工程包含全部 36 个零件，每个零件为独立命名的对象，由 [v0.7.4 STL 套件](../structure/HUEBOT_V074_/) 通过 [tools/make_3mf.py](../tools/make_3mf.py) 生成。这是模型工程，不是已切片的 G-code。

## 打开、检查、切片和打印

1. 用 **Bambu Studio**、OrcaSlicer 或 PrusaSlicer 打开 `huebot_v0.7.4.3mf`。
2. 点击 **自动排列（Arrange）**，让切片软件把零件分配到所需的多个打印板上。
3. 名称以 `_TPU` 结尾的四个对象（脚底、软下颚、软上喙）使用 **TPU 95A**，其余使用 **PLA**。
4. 0.4 mm 喷嘴，0.20 mm Standard；PLA 加 brim，TPU 不加；需要支撑的零件使用树状支撑。
5. 切片前请对照每个零件的[检查图](../structure/HUEBOT_V074_/inspect/)确认摆放方向。

## 其他打印文件

| 文件夹 | 内容 |
| --- | --- |
| [archive/v0.7.1-A1-sliced/](archive/v0.7.1-A1-sliced/) | v0.7.1 的 34 个单件打印板（Bambu A1，`.gcode.3mf`）。躯干外壳、躯干底座、头顶外壳和脚**已被 v0.7.4 取代** |
| [experimental/top-head-shell-v0.4.4-own/](experimental/top-head-shell-v0.4.4-own/README.md) | 背面朝下打印的头顶外壳，壁更厚；待试打印 |
| [experimental/top-head-shell-v0.5.0-mould/](experimental/top-head-shell-v0.5.0-mould/README.md) | 为注塑（ABS）重新设计的头顶外壳 |
| [accessories/](accessories/) | 充电座、鹿角夹、手机支架、沉孔测试块 |

`.step.gz` 为 gzip 压缩的 STEP 文件，可用 `gunzip` 解压。
