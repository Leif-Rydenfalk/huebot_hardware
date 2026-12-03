#!/bin/zsh
# machine watcher: exits when the Uno Q enumerates on USB, then wakes the lane once
for i in {1..8640}; do
  if adb devices 2>/dev/null | grep -q "device$"; then
    echo "UNO Q enumerated"
    exit 0
  fi
  sleep 5
done
