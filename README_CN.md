<div align="center">

# Huebot

[English](readme.md) · **简体中文**

头部电路板文件和状态：[English](PCBA/README.md) · [简体中文](PCBA/README_CN.md)。

**造一只会走路的机器鸭。探索它如何运动。把它变成你自己的。**

一款可 3D 打印的双足机器人，基于 Arduino UNO Q（Radxa Zero 3W 方案设计中）和 15 个飞特（Feetech）串行总线舵机。

[组装指南](docs/BUILD_GUIDE.md) · [物料清单](BOM.md) · [固件](firmware/) · [仿真](rl/) · [路线图](ROADMAP.md)

<img src="media/v071-product-final/front34.png" alt="Huebot 灰色 CAD 渲染图" width="540">

*Huebot v0.7.x，量产几何的 CAD 渲染图。*

</div>

## 认识 Huebot

Huebot（也叫 "Huey"）是 **ce-net** 基于 Pollen Robotics 的 **Microduck** 打造的鸭形双足机器人。它保留了 Microduck 的打印机身和下半头部，加上我们自己设计的 **Arduino UNO Q 头顶外壳**、**头部扩展板（hat rev F）**、**躯干 IMU 板**、摄像头、ToF 传感器、扬声器和麦克风，由 15 个飞特 HD-1910 总线舵机驱动。

本仓库是硬件起点：**打印零件、准备电子部件、组装机器人**。它还包含我们在 UNO Q 上运行的舵机总线固件，以及每次修改零件前用于验证的 MuJoCo 仿真。

| 制作 | 运行 | 实验 |
| --- | --- | --- |
| 打印 36 件套（PLA + TPU），按组装指南和渲染图组装。 | 将舵机总线接到 UNO Q，用台架脚本逐个驱动舵机。 | 用我们的零件网格和质量运行 MuJoCo 行走、站立和坐下检查。 |
| [硬件文件](#硬件文件) | [舵机总线固件](firmware/) | [仿真](rl/) |

## 硬件概览

| 子系统 | 使用部件 | 作用 |
| --- | --- | --- |
| 控制器 | Arduino UNO Q 2 GB（量产）· Radxa Zero 3W（设计方案，见[路线图](ROADMAP.md#3-radxa--arduino-uno-q-path)） | Linux 主机运行策略推理；UNO Q 的 STM32 MCU 驱动舵机总线 |
| 执行器 | 15 个飞特 HD-1910-C001 串行总线舵机 | 10 个腿部关节、4 个颈部/头部关节、1 个嘴部关节 |
| 头部扩展板 | Huebot UNO Q hat rev F（4 层，KiCad） | 电源、电流检测（INA226）、IMU、I2S 功放（MAX98357A）、IO 扩展、触摸、舵机总线 |
| 运动感知 | 躯干 IMU 板 rev A 上的 LSM6DSV16X | 机身加速度和角速度 |
| 感知 | IMX219 摄像头（M12 镜头）· VL53L8CX 8 × 8 ToF | 视觉和测距 |
| 结构件 | 32 件 PLA | 机身、腿、颈部和头部 |
| 软件 | 4 件 TPU 95A | 脚底和喙 |
| 电源 | 2S1P 18650 电池包，XT30，BMS ≥ 15 A | 7.4 V 供舵机和电路板 |

## 开始制作

> **当前设计：Huebot v0.7.3，打印套件 v0.7.4（2026-11-06）。当前头部扩展板：hat rev F。** 旧版电路板见 [PCBA/archive/](PCBA/archive/)。

### 1. 准备零件和电子部件

采购清单、供应商链接和公开价格见[物料清单](BOM.md)，扩展板文件见 [PCBA/](PCBA/)。通电前请按[元件说明](docs/BOM.md)确认电池尺寸、接口和极性。

### 2. 打印结构件

| 机器人版本 | 完整打印工程 |
| --- | --- |
| **v0.7.4 — 量产版（36 件）** | [下载 v0.7.4 3MF](https://raw.githubusercontent.com/Leif-Rydenfalk/huebot_hardware/main/3DManufacturingFormat/huebot_v0.7.4.3mf) |

单独 STL 文件见 [structure/HUEBOT_V074_/](structure/HUEBOT_V074_/)。一套约 **370 g** 耗材，在 Bambu A1 上约 **30 小时**。[打印说明](3DManufacturingFormat/README_CN.md) · [打印清单](docs/PRINTING.md)

### 3. 配置舵机并组装

上总线前**逐个**设置舵机 ID（出厂均为 ID 1）。按 [firmware/unoq-bus-bringup/](firmware/unoq-bus-bringup/README.md) 接线：UNO Q 的 D0/D1 与飞特 URT-2 的 TX/RX 交叉连接。然后按[组装指南](docs/BUILD_GUIDE.md)组装。

### 4. 校准并让它动起来

在静止状态下检查每个舵机的回复、电压和温度，在机器人被支撑的情况下校准零位，然后分阶段进行站立和行走测试。行走策略为 Pollen Robotics 发布的 Microduck 策略，以 50 Hz 运行。

## 硬件文件

| 路径 | 内容 |
| --- | --- |
| [BOM.md](BOM.md) | 整机采购清单、供应商、公开价格 |
| [structure/HUEBOT_V074_/](structure/HUEBOT_V074_/) | v0.7.4 STL 套件（36 件）及检查图 |
| [3DManufacturingFormat/](3DManufacturingFormat/) | 3MF 打印工程、v0.7.1 A1 切片、配件、实验性头壳 |
| [PCBA/](PCBA/) | hat rev F（KiCad 10）、躯干 IMU 板、旧版电路板 |
| [firmware/](firmware/) | UNO Q 舵机总线桥接、躯干 IMU 固件 |
| [rl/](rl/) | MuJoCo 仿真与视频 |
| [docs/](docs/) | 组装、打印、物料、验证、常见问题和故障排除 |

## 来源与贡献

Huebot 基于 **Pollen Robotics** 的 [Microduck](https://github.com/pollen-robotics/microduck) 和 [microduck_rl](https://github.com/pollen-robotics/microduck_rl)。详见[来源与改编](UPSTREAM.md)。欢迎提交制作报告、打印参数、组装照片和可复现的修复，请阅读 [CONTRIBUTING.md](CONTRIBUTING.md) 或[提交 issue](https://github.com/Leif-Rydenfalk/huebot_hardware/issues)。

使用 AI 编程助手？请让它先读 [AGENTS.md](AGENTS.md)；按任务分类的指南在 [skills/](skills/)，简要索引见 [llms.txt](llms.txt)。

## 硬件许可

我们的原创硬件设计文件以 **CC BY-NC-SA 4.0** 发布，与上游 Microduck 3D 模型条款相同。详见 [LICENSING.md](LICENSING.md)。商业授权请提交 issue 或致函 ce-net, Kungsgatan 103, 903 31 Umeå, Sweden。
