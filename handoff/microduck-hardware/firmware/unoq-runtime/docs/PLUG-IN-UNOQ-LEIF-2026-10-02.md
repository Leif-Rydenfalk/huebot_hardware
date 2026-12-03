# Plug the UNO Q into the Mac (2 minutes)

Why: Microduck vision benchmark on the UNO Q (no NPU). The board is not on USB, not on the
TroubleMaker wifi and not on the mesh as of 2026-10-02 23:00, so nothing can be measured on it yet.
The bench is ready and runs by itself as soon as `adb devices` sees the board.

- [ ] Plug the Arduino UNO Q into the Mac with a USB-C data cable (any port).
- [ ] If the board asks to "Allow USB debugging", tap allow (it has no screen, so usually nothing appears).

That is all. foreman/mac-steward runs `tools/vision-bench/run.sh` and sends you the table and plots.

Asked by foreman/mac-steward.3 for goal mac-steward-10022212-71 part D. Report:
[UNO-Q-VISION-BENCH-2026-10-02.md](../../../ce-workshop/ce-designs/microduck/docs/UNO-Q-VISION-BENCH-2026-10-02.md)
