# Huebot v0.7.4 · 量产版

[English](README.md) · 简体中文

这些可 3D 打印的零件构成量产版 Huebot：Microduck 的机身和下半头部（修正了螺丝座），加上我们为 Arduino UNO Q 设计的头顶外壳。

## STL 文件

本文件夹包含一台机器人所需的 **36 个 STL 文件**（34 种零件，颈板和 yaw2roll 各需两件）。所有文件以 `HUEBOT_V074_` 开头，后缀 `_01`、`_02` 表示不同的实例。[`parts.csv`](parts.csv) 列出每件的版本、材料、克重和打印时间；[`inspect/`](inspect/) 中有每个零件的检查图。

## 打印和组装

每个文件打印一次，不要再按 `2x` 标记重复打印。

1. 以毫米为单位、100% 比例导入切片软件，对照检查图确认方向并放置到打印板上。
2. 标有 `TPU` 的零件使用 TPU 95A。参见 [3MF 打印工程](../../3DManufacturingFormat/README_CN.md) 和 [打印清单](../../docs/PRINTING.md)。
3. 采购和组装：[物料清单](../../BOM.md) · [组装指南](../../docs/BUILD_GUIDE.md)

STEP 文件可按需提供。

## 致谢

Huebot 基于 Pollen Robotics 的 Microduck。[Huebot 硬件项目](https://github.com/Leif-Rydenfalk/huebot_hardware)
