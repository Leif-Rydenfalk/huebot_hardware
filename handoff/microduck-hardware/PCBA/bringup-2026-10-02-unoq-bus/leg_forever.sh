#!/bin/sh
# Runs ON the UNO Q, detached. Leif 18:47: "move it like this until i tell you to stop it. for days even potentially".
# Repeats 5-minute slow-motion runs (policy at 10 % speed, smooth servo caps), each run ends with torque off.
# Between runs: waits until every servo is <= 45 C (the run itself stops at 55 C). Keeps the last 20 runs' tick logs.
# Stop for good: touch /home/arduino/microduck-leg/STOP_FOREVER   (and STOP to end the current run at once)
# Log: /home/arduino/microduck-leg/out/unoq-leg/forever.log. Signed: foreman/microduck-assembly.8, 2026-10-03.
# Starts again by itself after a power cut: user unit microduck-leg.service (Leif 19:36: "the leg should be independent").
cd /home/arduino/microduck-leg || exit 1
# FRESH=1 = a person started a new run: clear an old stop and set a new deadline. On boot both are kept.
if [ "${FRESH:-0}" = 1 ]; then rm -f STOP_FOREVER; echo $(( $(date +%s) + ${HOURS:-72} * 3600 )) > FOREVER_END; fi
[ -f STOP_FOREVER ] && { echo "$(date +%F_%T) STOP_FOREVER present, not walking" >> out/unoq-leg/forever.log; exit 0; }
[ -f FOREVER_END ] || echo $(( $(date +%s) + ${HOURS:-72} * 3600 )) > FOREVER_END
END=$(cat FOREVER_END)   # Leif 18:54: "run this for 3 days or until i say stop"
echo "$(date +%F_%T) loop start (boot $(cut -d. -f1 /proc/uptime) s ago), walking until $(date -d @$END +%F_%T)" >> out/unoq-leg/forever.log
n=0
ARGS=${ARGS:---touch --time-scale 0.1 --speed 1500 --acc 20}
while [ ! -f STOP_FOREVER ] && [ $(date +%s) -lt $END ]; do
  n=$((n+1))
  while :; do   # cool-down gate
    T=$(PYTHONPATH=py python3 - <<'PY'
import sys; sys.path.insert(0,'sim'); sys.argv=['x']
import unoq_leg_real as u
tr=u.RouterTransport(); tr.probe_echo(22); b=u.LegBus(tr,[22,23,24]); t,_=b.tick(fast=False)
v=[x['temp'] for x in t.values() if x]
print(max(v) if len(v)==3 else 'missing')
PY
2>&1 | tail -1)
    [ -f STOP_FOREVER ] && exit 0
    case "$T" in *"not available"*)   # after a boot the MCU sketch can come up unregistered; a restart re-flashes it (seen 2026-10-03 11:40)
      echo "$(date +%F_%T) run $n: MCU bus methods missing, restarting app microduck-bus-servo" >> out/unoq-leg/forever.log
      arduino-app-cli app restart user:microduck-bus-servo >/dev/null 2>&1; sleep 15; continue;; esac
    case "$T" in ''|*[!0-9]*) T=missing;; esac
    if [ "$T" = "missing" ]; then echo "$(date +%F_%T) run $n: servos not answering, retry in 30 s" >> out/unoq-leg/forever.log; sleep 30; continue; fi
    [ "$T" -le 45 ] && break
    echo "$(date +%F_%T) run $n: resting, hottest servo $T C" >> out/unoq-leg/forever.log; sleep 60
  done
  NAME=forever_$(date +%Y%m%d_%H%M%S)
  PYTHONPATH=py python3 -u sim/unoq_leg_real.py run --go docs/UNOQ-LEFT-LEG-SAFETY-LEIF-2026-10-03.md \
    --mjb out/unoq-leg/duck_ours.mjb --stages 1.0:30 --name "$NAME" $ARGS \
    > out/unoq-leg/forever_current.log 2>&1
  why=$(grep -o '"why": "[^"]*"' out/unoq-leg/forever_current.log | tail -1)
  echo "$(date +%F_%T) run $n $NAME done: $why" >> out/unoq-leg/forever.log
  ls -t out/unoq-leg/forever_*_ticks.jsonl 2>/dev/null | tail -n +21 | xargs -r rm -f
done
