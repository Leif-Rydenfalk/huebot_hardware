"""One servo at a time: torque on at its present position, +57 counts (5 deg) at 300 steps/s, back, torque off (read back).
Proves each servo follows a goal before the policy runs. Signed: foreman/microduck-assembly.8."""
import sys, time, json; sys.path.insert(0,'sim'); sys.argv=['x']
import unoq_leg_real as u
tr=u.RouterTransport(); res={}
for sid in (24, 23, 22):
    b=u.LegBus(tr,[sid])
    t,_=b.tick(); p0=t[sid]['pos']
    b.write_reg(sid,42,[p0&0xFF,p0>>8]); b.write_reg(sid,40,[1])
    tr_=[]
    for tgt in (p0+57, p0):
        t0=time.time()
        while time.time()-t0<1.2:
            tel,_=b.tick({sid:tgt}, speed=300); v=tel[sid]
            tr_.append((round(time.time()-t0,2), tgt, v and v['pos'], v and v['current'], v and v['volt']))
            time.sleep(0.04)
    off=b.torque_off_verified()
    peak=max(x[2] for x in tr_ if x[2] is not None)
    res[sid]={'start':p0,'peak':peak,'end':tr_[-1][2],'followed':abs(peak-(p0+57))<=10,'torque_off':off,
              'max_current_raw':max(x[3] for x in tr_ if x[3] is not None),'min_volt':min(x[4] for x in tr_ if x[4] is not None)}
    print(sid, json.dumps(res[sid]), flush=True)
    if not res[sid]['followed'] or not off: print('STOP: servo did not follow or torque not off'); break
json.dump(res, open('out/unoq-leg/nudge.json','w'), indent=1)
