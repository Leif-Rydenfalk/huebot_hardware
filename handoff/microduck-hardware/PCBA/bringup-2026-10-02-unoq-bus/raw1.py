import sys; sys.path.insert(0,'sim'); sys.argv=['x']
import unoq_leg_real as u
tr=u.RouterTransport()
for addr,n in ((56,2),(3,2),(5,1)):
    for _ in range(6):
        f=u.LegBus.rd(1,addr,n); raw=bytes(tr.batch([f],3000)[0]); print(addr,n,raw.hex(' '), u.replies(raw,bytes(f[1])))
p=u.packet(1,1)
for _ in range(6):
    raw=bytes(tr.batch([(30,p)],3000)[0]); print('ping',raw.hex(' '))
