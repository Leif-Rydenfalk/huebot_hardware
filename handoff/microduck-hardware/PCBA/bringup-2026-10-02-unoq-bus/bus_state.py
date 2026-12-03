"""Reads only. Every ~1 s: ping scan 0..253 + 20 reads on id 1; prints the state when it changes."""
import sys, time; sys.path.insert(0,'sim'); sys.argv=['x']
import unoq_leg_real as u
tr=u.RouterTransport(); last=None; t0=time.time()
ping=lambda i: bool(u.replies(bytes(tr.batch([(20,u.packet(i,1))],1500)[0]),u.packet(i,1)))
while time.time()-t0<3000:
    on=[i for i in range(254) if ping(i)]; good=0; pos=None
    for _ in range(20):
        f=u.LegBus.rd(1,56,15); r=u.replies(bytes(tr.batch([f],3000)[0]),bytes(f[1]))
        if r and len(r[0]['data'])==15: good+=1; pos=r[0]['data'][0]|r[0]['data'][1]<<8
    st='bus %s id1 clean %s/20'%(on, good if good in (0,20) else 'some')
    if st!=last: print(time.strftime('%H:%M:%S'),st,'id1 pos',pos,flush=True); last=st
    time.sleep(0.5)
