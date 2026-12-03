# Firmware

| Folder | What it is |
| --- | --- |
| [unoq-bus-bringup/](unoq-bus-bringup/README.md) | UNO Q app that forwards Feetech bus packets from the STM32 (D0/D1, Serial1) to the servos, plus `bus.py` (scan, read, move, set ID), sweep/swing/wave scripts, systemd units and the 2026-10-02 bench logs (first HD-1910 moved exactly 90°) |
| [trunk-imu-to-dxl/](trunk-imu-to-dxl/README.md) | Trunk IMU to servo-bus firmware and its board inspection |

The policy runtime (ONNX at 50 Hz on the UNO Q Linux side) follows Pollen Robotics' Microduck runtime; see [UPSTREAM.md](../UPSTREAM.md).
