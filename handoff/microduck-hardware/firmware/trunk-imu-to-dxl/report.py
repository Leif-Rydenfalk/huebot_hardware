"""Summarize compiled-firmware probes; all stimuli are synthetic."""
from pathlib import Path
import csv,json,hashlib,subprocess
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE=Path(__file__).resolve().parent
rows=list(csv.DictReader((HERE/'counter-probe.csv').open()))
for row in rows:
    for key in row:
        if key!='scenario':row[key]=int(row[key])
initial=rows[0]
empty=[r for r in rows if r['scenario']=='empty_fifo']
assert len(empty)==30 and all(r['counter']==r['index']+1 for r in empty)
assert all((r['quat_x'],r['quat_y'],r['quat_z'])==(initial['quat_x'],initial['quat_y'],initial['quat_z']) for r in empty)
assert all(r['status']==3 and r['poll_success']==1 for r in empty)
rollover=[r['counter'] for r in rows if r['scenario']=='rollover']
assert rollover==[65535,0,1]
failed=next(r for r in rows if r['scenario']=='gyro_read_failure')
assert failed['poll_success']==1 and failed['status']==3 and failed['counter']==32

registers=[
 {'address':0,'bytes':2,'encoding':'u16LE','meaning':'model number10200'},
 {'address':2,'bytes':1,'encoding':'u8','meaning':'firmware version1'},
 {'address':7,'bytes':1,'encoding':'u8','meaning':'ID200'},
 {'address':8,'bytes':1,'encoding':'u8','meaning':'baud encoding3'},
 {'address':9,'bytes':1,'encoding':'u8','meaning':'return delay initialized0'},
 {'address':124,'bytes':6,'encoding':'i16LE x3','meaning':'gyro rawXYZ'},
 {'address':130,'bytes':6,'encoding':'binary16LE x3','meaning':'SFLP quaternionXYZ'},
 {'address':136,'bytes':2,'encoding':'u16LE','meaning':'successful-poll heartbeat modulo65536; not new-sample counter'},
 {'address':138,'bytes':1,'encoding':'u8','meaning':'bit0present/probe; bit1latched SFLP-live; bit2written on configuration failure but ordinary poll overwrites status'},
 {'address':139,'bytes':1,'encoding':'u8','meaning':'reserved zero'},
 {'address':140,'bytes':2,'encoding':'i16LE','meaning':'accel rawX'},
 {'address':142,'bytes':2,'encoding':'i16LE','meaning':'accel rawY; Z not packed'},
]
build={'text_bytes':4348,'data_bytes':0,'bss_bytes':1512,'bss_detail':{'variables':488,'reserved_heap':1024},
       'toolchain':subprocess.check_output(['arm-none-eabi-gcc','--version'],text=True).splitlines()[0],
       'artifacts':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (HERE/'build').iterdir()}}
result={'firmware_repository':'ScrapMeta/microduck-diy','commit':'14ebc239f8f4fae2e287a554e4b6f60afa1359e2',
        'original_pollen_firmware':'CANNOT DETERMINE; community replacement explicitly labels diagnostic layout its own extension',
        'counter_as_sensor_freshness':'FAIL:30 empty-FIFO polls advance counter while quaternion and live status remain unchanged',
        'gyro_read_failure':'FAIL as acquisition health: poll returns success, counter advances, status remains3',
        'counter_rollover':rollover,'registers':registers,'build':build,'probe_rows':rows,
        'board':json.loads((HERE/'board-contract.json').read_text())}
(HERE/'report.json').write_text(json.dumps(result,indent=2)+'\n')
fig,axes=plt.subplots(1,3,figsize=(13,4))
axes[0].plot([r['index'] for r in rows[:32]],[r['counter'] for r in rows[:32]],marker='.',label='Diagnostic counter')
axes[0].set(title='Counter advances with no new SFLP',xlabel='Synthetic poll index',ylabel='Counter')
axes[0].axvspan(1,30,color='#ee9b84',alpha=.3)
axes[1].step([r['index'] for r in rows[:32]],[r['quat_y'] for r in rows[:32]],where='post',label='Quaternion Y binary16 bits')
axes[1].set(title='Quaternion remains unchanged',xlabel='Synthetic poll index',ylabel='Packed Y bits (decimal)')
axes[2].plot(range(3),rollover,marker='o');axes[2].set(title='u16 heartbeat rollover',xlabel='Probe step',ylabel='Counter')
for ax in axes:ax.grid(alpha=.2)
fig.suptitle('Unmodified community firmware compiled on host; synthetic SPI inputs')
fig.tight_layout();fig.savefig(HERE/'counter-evidence.png',dpi=140)
table=''.join('<tr><td>'+str(r['address'])+'</td><td>'+str(r['bytes'])+'</td><td>'+r['meaning']+'</td></tr>' for r in registers)
(HERE/'index.html').write_text('''<!doctype html><meta charset="utf-8"><title>Huey trunk bridge firmware provenance</title><style>body{font:18px system-ui;max-width:1150px;margin:40px auto;padding:0 20px}img{width:100%}td,th{padding:9px;text-align:left;border-bottom:1px solid #ddd}.fail{background:#ffe1d5;padding:20px}</style><h1>Trunk bridge firmware: concrete source, incompatible pin map</h1><p class="fail"><b>Not a deployable image for our board.</b> The community source compiles, but its diagnostic counter is a polling heartbeat and its direction/interrupt pins are reversed relative to our preserved PCB. Pollen's original firmware remains unidentified.</p><img src="counter-evidence.png"><p>Thirty empty-FIFO polls advance the counter with unchanged quaternion/status. An injected gyro-read failure also returns success and advances it. The counter cannot supply a sensor-freshness gate.</p><h2>Read back from our KiCad board</h2><table><tr><th>Function</th><th>Local PCB</th><th>Community firmware</th></tr><tr><td>TX buffer OE# / direction</td><td>PA0, MCU pin7</td><td>PA1, MCU pin8</td></tr><tr><td>IMU interrupt</td><td>PA1, MCU pin8</td><td>PA0, MCU pin7</td></tr><tr><td>MCU</td><td>STM32G031F6P6</td><td>STM32G031F8P6 target</td></tr></table><h2>Community extension only</h2><table><tr><th>Address</th><th>Bytes</th><th>Meaning verified in source</th></tr>'''+table+'''</table><p>Unmodified host tests pass. ARM build:4,348 bytes text,0 data,1,512 bytes BSS including1,024 reserved heap. This is a compile result, not a hardware qualification.</p><p><a href="README.md">Scope and reproduction</a> · <a href="report.json">Numbers and hashes</a> · <a href="board-contract.json">PCB readback</a> · <a href="counter-probe.csv">Probe trace</a></p>''')
print(json.dumps({'counter_as_sensor_freshness':result['counter_as_sensor_freshness'],'build':build},indent=2))
