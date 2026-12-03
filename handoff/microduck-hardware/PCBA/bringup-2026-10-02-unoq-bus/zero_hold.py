"""Move the mapped leg joints slowly (300 steps/s) to their calib zero_count and hold with torque until the STOP file,
600 s, or any servo >= 55 C; then torque off (read back). Leif 18:27: 'put it to zero and let me correct your assumptions'.
Signed: foreman/microduck-assembly.8."""
import json, os, sys, time; sys.path.insert(0, 'sim'); sys.argv = ['x']
import unoq_leg_real as u
cal = u.load_calib(); J = {c['id']: c['zero_count'] for c in cal['joints'].values() if c.get('id') and c.get('zero_count') is not None}
tr = u.RouterTransport(); tr.probe_echo(min(J)); b = u.LegBus(tr, sorted(J))
stop = os.path.join(u.ROOT, 'STOP')
if os.path.exists(stop): os.remove(stop)
tel, _ = b.tick()
for i in J: b.write_reg(i, 42, [tel[i]['pos'] & 0xFF, tel[i]['pos'] >> 8])
b.torque(True); t0 = time.time(); why = 'timeout 600 s'; last = 0
b.tick(J, speed=300)
while time.time() - t0 < 600:
    tel, _ = b.tick(J if time.time() - t0 < 6 else None)
    if os.path.exists(stop): why = 'STOP file'; break
    temps = [v['temp'] for v in tel.values() if v and v.get('temp') is not None]
    if temps and max(temps) >= 55: why = 'servo at %d C' % max(temps); break
    if time.time() - last > 5:
        print(time.strftime('%H:%M:%S'), {i: (v['pos'] - J[i] if v else None) for i, v in tel.items()}, 'counts from zero', flush=True); last = time.time()
    time.sleep(0.1)
print('released:', why, 'torque off', b.torque_off_verified(), flush=True)
