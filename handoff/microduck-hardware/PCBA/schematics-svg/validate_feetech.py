"""Check the rev B design with every Feetech endpoint present.

Offline only. IDs are proposed assignments, never claimed hardware readback.
Does not mutate the original netlist, PCB or wiring outputs.
"""
from pathlib import Path
import argparse
import dataclasses
import hashlib
import importlib.util
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
spec = importlib.util.spec_from_file_location('microduck_netlist', HERE/'netlist.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
RECORD = ROOT/'ce-parts/feetech-hd-1910-c001/electrical.part.json'
raw = json.loads(RECORD.read_text())['record']
pdf = ROOT/raw['sources'][0]
assert hashlib.sha256(pdf.read_bytes()).hexdigest() == raw['source_sha256']


def build(duplicate=False, omit=False, miswire=False):
    d = base.electrical_design_revb('microduck-feetech-complete-endpoints')
    servo = base.N.part('feetech-hd-1910-c001')
    base._admit(d, servo)
    assignments = []
    for index, (sid, joint, body, _) in enumerate(base.SERVOS):
        if omit and index == 0:
            continue
        if duplicate and index == 1:
            sid = base.SERVOS[0][0]
        view = dataclasses.replace(base._replace_need(
            servo, 'DATA', address=str(sid),
            address_quote='Proposed Feetech ID '+str(sid)+' for '+joint,
            address_cite='electronics/validate_feetech.py; inherited joint numbering, not hardware readback'),
            title=servo.title+' / '+joint)
        base._admit(d, view)
        d.wire(view, {'GND':'GND', 'VDD':'GND' if miswire and index == 0 else 'SERVO_V', 'DATA':'dxl/DATA'},
               label='ft_'+joint, note='Feetech endpoint; physical ID unverified.')
        assignments.append({'joint':joint,'body':body,'proposed_id':sid})
    d.external_supply('SERVO_V', 'Proposed fused battery star harness; capacity and physical wiring unverified.')
    return d, assignments


def coverage(assignments):
    expected = {s[1] for s in base.SERVOS}
    ids = [a['proposed_id'] for a in assignments]
    return (len(assignments) == 15 and {a['joint'] for a in assignments} == expected
            and len(set(ids)) == 15 and all(0 <= i <= 253 for i in ids))


def voltage_ok(low, high):
    supply = next(n for n in raw['requires'] if n['name']=='VDD')
    return supply['v_min'] <= low <= high <= supply['v_max']


def terminal_coverage(design):
    nets = {n.id: {(t.owner,t.ref) for t in n.terminals} for n in design.netlist().nets}
    expected = [('ft_'+s[1], pin, net) for s in base.SERVOS
                for pin,net in [('GND','GND'),('VDD','SERVO_V'),('DATA','dxl/DATA')]]
    return [{'owner':owner,'pin':pin,'net':net,'verdict':'PASS' if (owner,pin) in nets.get(net,set()) else 'FAIL'}
            for owner,pin,net in expected]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    d, assignments = build()
    rep = d.check(verbose=False)
    if args.self_test:
        duplicate, dupe_rows = build(duplicate=True)
        dupe_rep = duplicate.check(verbose=False)
        _, omitted = build(omit=True)
        miswired, _ = build(miswire=True)
        assert coverage(assignments)
        assert all(r['verdict']=='PASS' for r in terminal_coverage(d))
        assert any(r['verdict']=='FAIL' for r in terminal_coverage(miswired))
        assert not coverage(dupe_rows) and not coverage(omitted)
        assert any(f.rule == 'uart' for f in dupe_rep.failed), [f.rule for f in dupe_rep.failed]
        assert voltage_ok(6.6, 8.4) and not voltage_ok(6.6, 8.5)
        print('PASS: bus checker catches duplicate ID; coverage catches omitted servo; actual netlist catches VDD on GND; voltage rejects 8.5 V')
        return 0
    out = HERE/'feetech-validation'
    out.mkdir(exist_ok=True)
    budget = []
    for row in raw['current_cases']['rows']:
        for count, group in [(5,'one proposed five-servo branch'),(15,'all servos')]:
            budget.append({'group':group,'count':count,'voltage_V':row['voltage_V'],
                           'idle_A':round(row['idle_A']*count,3),
                           'no_load_upper_A':round(row['no_load_max_A']*count,3),
                           'rated_load_A':round(row['rated_A']*count,3),
                           'stall_nominal_A':round(row['stall_nominal_A']*count,3),
                           'stall_plus_tolerance_A':round(row['stall_nominal_A']*1.1*count,3)})
    terminals = terminal_coverage(d)
    endpoint_ok = coverage(assignments) and all(r['verdict']=='PASS' for r in terminals)
    supply_ok = voltage_ok(6.6, 8.4)
    result = {'verdict':'CANNOT DETERMINE' if endpoint_ok and not rep.failed and supply_ok else 'FAIL',
              'endpoint_coverage':'PASS' if endpoint_ok else 'FAIL', 'servo_terminals':terminals,
              'generic_check':{'verdict':rep.verdict,'pass':len(rep.passed),'fail':len(rep.failed),'unknown':len(rep.undetermined)},
              'assignments':assignments,'supply_band_check':{'proposed_V':[6.6,8.4],'verdict':'PASS' if supply_ok else 'FAIL','scope':'Nominal voltage only; no transient or under-load measurements'},
              'current_cases':budget,'unknowns':raw['uncertainties']+['Trunk IMU and camera remain outside the rev B netlist scope.','Harness fusing, battery discharge capacity and branch power injection remain unverified.'],
              'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [RECORD,pdf,HERE/'netlist.py',Path(__file__)]}}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    (out/'generic-check.txt').write_text(base._capture(rep.print,True,d._header(),group_pass=False))
    print(json.dumps({k:result[k] for k in ['verdict','endpoint_coverage','generic_check','supply_band_check']},indent=2))
    return 2 if result['verdict'] == 'FAIL' else 3


if __name__ == '__main__':
    raise SystemExit(main())
