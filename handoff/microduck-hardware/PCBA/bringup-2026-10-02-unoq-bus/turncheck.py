"""Torque-off label check: logs ids given on argv at ~25 Hz to out/unoq-leg/turncheck.jsonl; prints a line when an id moves > 30 counts from its rest."""
import sys, time, json; ids=[int(x) for x in sys.argv[1].split(',')]; sys.path.insert(0,'sim'); sys.argv=['x']
import unoq_leg_real as u
tr=u.RouterTransport(); b=u.LegBus(tr,ids)
print('torque off verified', b.torque_off_verified(), flush=True)
log=open('out/unoq-leg/turncheck.jsonl','a'); base={}; t0=time.time(); moving={}
while time.time()-t0<1700:
    tel,_=b.tick(); now=time.strftime('%H:%M:%S')
    row={'ts':now,'t':round(time.time()-t0,2),'pos':{i:(v['pos'] if v else None) for i,v in tel.items()}}; log.write(json.dumps(row)+'\n'); log.flush()
    for i,p in row['pos'].items():
        if p is None: continue
        base.setdefault(i,p); d=p-base[i]
        if abs(d)>30 and not moving.get(i): print(now,'MOVING id',i,'from',base[i],flush=True); moving[i]=True
        if moving.get(i) and abs(d)>30: moving[i+1000]=max(moving.get(i+1000,0),abs(d))
    time.sleep(0.03)
