#!/bin/zsh
# machine watcher: exits when the Uno Q enumerates on USB, then wakes the lane once
for i in {1..8640}; do
  if adb devices 2>/dev/null | grep -q "device$"; then
    ~/dev/ce-fleet/bin/standing at microduck-assembly now "USB: Uno Q enumerated - goal 83: run ce-unoq vision-bench + policy timing on board; then goals 76+80 wave" 2>/dev/null
    exit 0
  fi
  sleep 5
done
