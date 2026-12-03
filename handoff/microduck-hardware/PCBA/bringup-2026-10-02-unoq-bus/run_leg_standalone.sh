#!/bin/sh
# Runs ON the UNO Q, detached: the Microduck walking policy + MuJoCo + the real left leg, no Mac in the loop.
#   adb shell "sh /home/arduino/microduck-leg/run_leg_standalone.sh"     (launch; adb can be unplugged after)
# Log: /home/arduino/microduck-leg/out/unoq-leg/<name>_ticks.jsonl + _summary.json + standalone.log
# Stop: touch /home/arduino/microduck-leg/STOP  (or kill -INT the pid; torque goes off, read back)
# Signed: foreman/microduck-assembly.8, 2026-10-03.
cd /home/arduino/microduck-leg || exit 1
NAME=${NAME:-leg_$(date +%Y%m%d_%H%M%S)}
STAGES=${STAGES:-1.0:30}        # Leif 18:24: "set time to only 30 seconds for next runs"
EXTRA=${EXTRA:---touch --obs-left real}   # touchable: feels the real joints, stops only on long voltage collapse
PYTHONPATH=py nohup python3 -u sim/unoq_leg_real.py run --go docs/UNOQ-LEFT-LEG-SAFETY-LEIF-2026-10-03.md \
  --mjb out/unoq-leg/duck_ours.mjb --stages "$STAGES" --name "$NAME" $EXTRA > out/unoq-leg/standalone.log 2>&1 &
echo "started pid $! name $NAME"
