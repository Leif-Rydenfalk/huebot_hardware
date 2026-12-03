"""Every servo on the Huey bus sweeps 5 degrees out and back at 1 degree per second, all night, with the LED matrix on.

Leif 2026-10-04 04:58: "move them continously like this and animate them the whole night", "always have the led blink
animation", "not only the head servos all of hte servos". "Like this" = goal 167 at 04:34: 5 deg at 1 deg/s, out and back.
Runs ON the UNO Q (user unit microduck-sweep.service). Each servo swings around the position it had at start (no jump).
Guards: a servo at >= 55 C is released (torque off) until <= 45 C; supply < 5.5 V releases all for 60 s; a servo that
cannot reach its goal (> 4 deg behind for 20 s) is released 5 min. Re-scans the bus every 60 s, so a servo plugged in
later joins. Stop: touch ~/microduck-leg/STOP_SWEEP (torque off, read back). Ends by itself at SWEEP_END (epoch s).
Writes out/unoq-leg/live.json for sim/unoq_matrix_stats.py and sends its frame (mx_send), so the matrix and LED3
animate. Log: out/unoq-leg/sweep.log. Signed: foreman/microduck-assembly.
"""
import json, os, sys, time
sys.path.insert(0, 'sim'); sys.argv = ['x']
import unoq_leg_real as u

ROOT = u.ROOT
STOP = os.path.join(ROOT, 'STOP_SWEEP')
END_F = os.path.join(ROOT, 'SWEEP_END')
LOG = os.path.join(ROOT, 'out', 'unoq-leg', 'sweep.log')
CANDIDATES = [22, 23, 24, 30, 31, 32, 33, 34, 100]
AMP = 57            # counts = 5 deg (4096 / 360 * 5)
PERIOD = 10.0       # 5 s out + 5 s back = 1 deg/s
DT = 0.1


def log(*a):
    line = time.strftime('%F %T ') + ' '.join(str(x) for x in a)
    print(line, flush=True)
    open(LOG, 'a').write(line + '\n')


def tri(t):
    p = (t % PERIOD) / PERIOD
    return 2 * p if p < 0.5 else 2 * (1 - p)


def scan(tr):
    b = u.LegBus(tr, CANDIDATES)
    tel, _ = b.tick(fast=False)
    return {i: v for i, v in tel.items() if v}


def main():
    end = float(open(END_F).read()) if os.path.exists(END_F) else time.time() + 12 * 3600
    for k in range(4):
        try:
            tr = u.RouterTransport(); tr.probe_echo(30); break
        except Exception as e:           # noqa: BLE001  MCU hung (bus_begin timed out, 2026-10-04 05:07): restart its app
            log('MCU not answering:', repr(e), '- restarting app microduck-bus-servo')
            os.system('arduino-app-cli app restart user:microduck-bus-servo >/dev/null 2>&1'); time.sleep(15)
    else:
        raise SystemExit('MCU still not answering after 4 app restarts')
    center, off_until, behind, released, misses = {}, {}, {}, set(), {}
    t0 = time.time(); last_scan = 0; last_log = 0; why = 'deadline'
    b = None
    while True:
        now = time.time()
        if os.path.exists(STOP): why = 'STOP_SWEEP'; break
        if now > end: break
        if now - last_scan > 60 or b is None:
            last_scan = now
            found = scan(tr)
            new = [i for i in found if i not in center]
            for i in center: misses[i] = 0 if i in found else misses.get(i, 0) + 1
            gone = [i for i in center if misses.get(i, 0) >= 3]   # one empty scan (bus hiccup, 2026-10-04 05:04) is not gone
            for i in new:
                center[i] = found[i]['pos']
                ph = tri(now - t0)          # start where the wave is now, from the present position
                center[i] = found[i]['pos'] - int(AMP * ph)
            for i in gone:
                center.pop(i)
            if new or gone or b is None or not found:
                log('servos', sorted(center), 'new', new, 'gone', gone)
            if new or gone or b is None:
                b = u.LegBus(tr, sorted(center)) if center else None
            if b:
                for i in new:
                    p = found[i]['pos']; b.write_reg(i, 42, [p & 0xFF, p >> 8]); b.write_reg(i, 40, [1])
        if not b:
            time.sleep(5); continue
        for i in [i for i in released if off_until.get(i, 0) <= now and i in b.last]:
            p = b.last[i]; b.write_reg(i, 42, [p & 0xFF, p >> 8]); b.write_reg(i, 40, [1]); released.discard(i)
            log('servo', i, 'back in')
        ph = tri(now - t0)
        active = {i: center[i] + int(round(AMP * ph)) for i in center if off_until.get(i, 0) <= now}
        tel, ms = b.tick(active or None, speed=60, fast=False)
        volts = [v['volt'] for v in tel.values() if v and v.get('volt')]
        if volts and min(volts) < 5.5:
            log('supply', min(volts), 'V < 5.5: all released 60 s')
            b.torque(False)
            for i in center: off_until[i] = now + 60; released.add(i)
        for i, v in tel.items():
            if not v: continue
            if v['temp'] >= 55 and off_until.get(i, 0) <= now:
                log('servo', i, v['temp'], 'C: released until <= 45 C'); b.write_reg(i, 40, [0]); off_until[i] = now + 1e9; released.add(i)
            if off_until.get(i, 0) > now + 1e8 and v['temp'] <= 45:
                log('servo', i, 'cooled', v['temp'], 'C'); off_until[i] = 0
            if i in active:
                if abs(active[i] - v['pos']) > 46: behind[i] = behind.get(i, now)
                else: behind.pop(i, None)
                if i in behind and now - behind[i] > 20:
                    log('servo', i, 'cannot reach goal 20 s (pos', v['pos'], 'goal', active[i], '): released 5 min')
                    b.write_reg(i, 40, [0]); off_until[i] = now + 300; behind.pop(i); released.add(i)
        servos = {str(i): dict(v, goal=active.get(i)) for i, v in tel.items() if v}
        shown = sorted(servos, key=lambda k: -(servos[k].get('temp') or 0))[:3]
        u.live_write(dict(time_s=time.time(), tick=int((now - t0) / DT), servos=servos, ids_shown=shown,
                          bus_ms=ms, loop_ms=ms, robot_loop_ms=ms, time_scale=0.1, amp=ph, mode='sweep'))
        u.mx_send(b)
        if now - last_log > 300:
            last_log = now
            log('ok', {i: (v['temp'], v['volt']) if v else None for i, v in tel.items()}, 'off', [i for i in center if off_until.get(i, 0) > now])
        u._sleep_to(time.perf_counter() + max(0, DT - (time.time() - now)))
    ok = b.torque_off_verified() if b else True
    log('stopped:', why, 'torque off', ok)


if __name__ == '__main__':
    main()
