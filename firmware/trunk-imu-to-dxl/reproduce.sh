#!/bin/sh
set -eu
cd "$(dirname "$0")"
build_dir="$(mktemp -d /tmp/trunk-imu-firmware.XXXXXX)"
trap 'rm -rf "$build_dir"' EXIT
make -C scrapmeta/imu_to_dxl/firmware host-test BUILD="$build_dir"
make -C scrapmeta/imu_to_dxl/firmware g031 BUILD="$build_dir"
mkdir -p build
cp "$build_dir/imu_to_dxl.elf" "$build_dir/imu_to_dxl.bin" build/
fw=scrapmeta/imu_to_dxl/firmware
cc -std=c11 -include stdlib.h -Wall -Wextra -O2 -I"$fw/include" -I"$fw/platform/host" \
 "$fw/src/dxl_crc.c" "$fw/src/half_float.c" "$fw/src/imu_pack.c" \
 "$fw/src/control_table.c" "$fw/src/dxl_slave.c" "$fw/src/lsm6dsv16x.c" \
 "$fw/platform/host/board_host.c" counter_probe.c -lm -o "$build_dir/counter_probe"
"$build_dir/counter_probe" > counter-probe.csv
python3 inspect_board.py
