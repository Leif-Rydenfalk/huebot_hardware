"""Read the preserved KiCad board, not board.py's intended connection list."""
from pathlib import Path
import json,re,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
pcb=ROOT/'electronics/imu-to-dxl/out/fab/microduck_imu_to_dxl.kicad_pcb'
tokens=iter(re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+',pcb.read_text()))
def parse(first):
    if first!='(':return json.loads(first) if first.startswith('"') else first
    out=[]
    for token in tokens:
        if token==')':return out
        out.append(parse(token))
    raise ValueError('unclosed KiCad list')
tree=parse(next(tokens))
found=[]
for node in tree:
    if not isinstance(node,list) or node[0] not in ('footprint','module'):continue
    fields={x[1]:x[2] for x in node if isinstance(x,list) and x[0] in ('property','fp_text') and len(x)>2}
    ref=fields.get('Reference',fields.get('reference'))
    if ref not in ('U1','U2','U3'):continue
    pads=[]
    for item in node:
        if not isinstance(item,list) or item[0]!='pad':continue
        net=next((x[2] for x in item if isinstance(x,list) and x[0]=='net'),None)
        pads.append({'pin':item[1],'net':net})
    found.append({'reference':ref,'value':fields.get('Value',fields.get('value')),'pads':pads})
assert len(found)==3
mcu=next(x for x in found if x['reference']=='U2')
pads={x['pin']:x['net'] for x in mcu['pads']}
assert pads['7']=='DIR' and pads['8']=='IMU_INT1'
result={'source':str(pcb.relative_to(ROOT)),'sha256':hashlib.sha256(pcb.read_bytes()).hexdigest(),
        'components':found,'scope':'Local reconstructed candidate, not original Pollen board or fabricated-unit proof',
        'compatibility':'FAIL: local PA0/pin7=DIR, PA1/pin8=IMU_INT1; source firmware uses PA1=DIR and PA0=IMU_INT',
        'firmware_target':'STM32G031F8P6,64KiB flash linker; local candidate value STM32G031F6P6'}
(HERE/'board-contract.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
