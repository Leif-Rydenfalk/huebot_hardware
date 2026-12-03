#!/usr/bin/env python3
"""Read the released HAT against independently fetched Arduino pin tables.

Requires KiCad pad readbacks in ref/audit-2026-10-07. Reports every numbered
connector contact, including no-connects. PASS here is limited to the named
mapping check, never manufacturing, physical mating, or power-on acceptance.
Author: foreman/win-8321.
"""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / 'ref/audit-2026-10-07'
OUT = ROOT / 'validation/2026-10-07-v1'


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def official_tables(text):
    tables = {}
    for ref, section, end in [('J1', '9.2 JMEDIA', '9.3 Qwiic'), ('J2', '9.1 JMISC', '9.2 JMEDIA')]:
        start = text.rfind(section)
        stop = text.find(end, start)
        assert start >= 0 and stop > start, section
        rows = {}
        for line in text[start:stop].splitlines():
            m = re.match(r'^\s+(\d{1,2})\s+([^ ].*)', line)
            if not m or m.group(2).startswith('/'):
                continue
            number = int(m.group(1))
            assert number not in rows, (ref, number)
            rows[number] = re.sub(r'\s+', ' ', m.group(2)).strip()
        assert set(rows) == set(range(1, 61)), (ref, sorted(rows))
        tables[ref] = rows
    return tables


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, provenance in json.loads((REF / 'readback-provenance.json').read_text()).items():
        assert hashlib.sha256((ROOT / provenance['source']).read_bytes()).hexdigest() == provenance['source_sha256'], 'PCB changed; refresh readback'
        assert hashlib.sha256((REF / name).read_bytes()).hexdigest() == provenance['readback_sha256'], 'Readback changed; repeat extraction'
    h = load(ROOT / 'hat_parts.py', 'audit_hat')
    trunk = load(ROOT.parent / 'trunk-imu/trunk_parts.py', 'audit_trunk')
    official = official_tables((REF / 'datasheet.txt').read_text())
    pcb = json.loads((REF / 'hat-pcb-readback.json').read_text())
    carrier = json.loads((REF / 'carrier-pcb-readback.json').read_text())
    intended = h.all_pins()
    mismatches = []
    for ref, obj in pcb.items():
        for pin, pad in obj['pads'].items():
            wanted = intended.get(ref + '.' + pin)
            actual = pad['net']
            if wanted is not None and wanted != actual:
                mismatches.append({'pin': ref + '.' + pin, 'design': wanted, 'pcb': actual})
            if wanted is None and actual and not actual.startswith('unconnected-'):
                mismatches.append({'pin': ref + '.' + pin, 'design': 'NC', 'pcb': actual})
    for pin, net in intended.items():
        ref, number = pin.split('.')
        if ref not in pcb or number not in pcb[ref]['pads']:
            mismatches.append({'pin': pin, 'design': net, 'pcb': 'MISSING'})

    # Independent Arduino datasheet aliases, with the HAT's intended use named.
    expected = {'GND': 'GND', '+3V3': '+3V3', '+1V8': '+1V8', 'V5': '+5V_SYS',
                'CCI_SCL_1V8': 'CCI_I2C_SCL0', 'CCI_SDA_1V8': 'CCI_I2C_SDA0',
                'CAM_MCLK0': 'SOC_CAM_MCLK0', 'EXP_INT': 'SOC_GPIO_1_SE0',
                'IMU_INT1': 'SOC_GPIO_0_SE0', 'INA_ALERT': 'SOC_GPIO_2_SE0',
                'MCU_SDA': 'MCU_I2C4_SDA', 'MCU_SCL': 'MCU_I2C4_SCL',
                'TOF_INT': 'MCU_PE8', 'MIC_INP': 'MIC2_INP', 'MIC_BIAS': 'MIC2_BIAS',
                'SERVO_TX': 'MCU_PSSI_DE', 'SERVO_RX': 'MCU_PSSI_PDCK',
                'TXEN_GPIO': 'MCU_PE7', 'AMP_SD': 'MCU_PSSI_D0',
                'LINE_P': 'LINEOUT_P', 'LINE_M': 'LINEOUT_M',
                'CSI0_D0_N': 'CSI0_C0_LN0_M', 'CSI0_D0_P': 'CSI0_B0_LN0_P',
                'CSI0_D1_N': 'CSI0_B1_LN1_M', 'CSI0_D1_P': 'CSI0_A1_LN1_P',
                'CSI0_CK_N': 'CSI0_A0_CLK_M', 'CSI0_CK_P': 'CSI0_NC_CLK_P',
                'CSI0_D2_N': 'CSI0_A2_LN2_M', 'CSI0_D2_P': 'CSI0_C1_LN2_P',
                'CSI0_D3_N': 'CSI0_C2_LN3_M', 'CSI0_D3_P': 'CSI0_B2_LN3_P'}
    faults = {
        37: 'U7 INT1 output uses Vdd_IO=3.3 V. Direct connection to 1.8 V MPU GPIO0; no level translator. Push-pull operation is incompatible. Also SE0 is interface-dedicated.',
        39: 'U2 INT open-drain has R2=10k pull-up to 3.3 V. Direct connection to 1.8 V MPU GPIO1; no level translator. Also SE0 is interface-dedicated.',
        41: 'U8 ALERT open-drain has R29=10k pull-up to 3.3 V. Direct connection to 1.8 V MPU GPIO2; no level translator. Also SE0 is interface-dedicated.',
    }
    # Refuse to reuse these reviewed faults if the circuit changes.
    reviewed = {'U7.4':'IMU_INT1','U7.5':'+3V3','U2.1':'EXP_INT','R2.1':'EXP_INT','R2.2':'+3V3','U8.3':'INA_ALERT','R29.1':'INA_ALERT','R29.2':'+3V3'}
    for pin, net in reviewed.items():
        assert intended.get(pin) == net, ('Reviewed circuit changed; repeat domain audit', pin, intended.get(pin), net)
    rows = []
    for ref in ('J1', 'J2'):
        assert set(pcb[ref]['pads']) == {str(i) for i in range(1, 61)}
        for n in range(1, 61):
            pad = pcb[ref]['pads'][str(n)]
            net = pad['net']
            used = bool(net and not net.startswith('unconnected-'))
            note = 'Intentionally unused; no HAT circuit attached.'
            verdict = 'UNUSED'
            if used:
                if ref == 'J2' and n in (31, 40):
                    match = net == 'GND'
                    note = 'Analog reference tied to GND, also present in Arduino Media Carrier; not a GPIO.'
                else:
                    match = official[ref][n].startswith(expected.get(net, '<UNREVIEWED>'))
                    note = 'Signal identity agrees with official pin table; this is a mapping-only check.'
                verdict = 'PASS' if match else 'FAIL'
                if not match:
                    note = 'Signal identity mismatch or no reviewed alias: ' + net
                if ref == 'J2' and n in faults:
                    verdict, note = 'FAIL', faults[n]
                if ref == 'J2' and n in (54, 56):
                    verdict = 'CANNOT DETERMINE'
                    note = 'HAT buck drives this pin. Oct6 datasheet says 5V_SYS with ORing; Oct2025 schematic says 5V_USB_VBUS. Board revision and reverse-current path unresolved.'
                if ref == 'J2' and n == 57:
                    verdict = 'CANNOT DETERMINE'
                    note = 'HAT consumes 1.8 V; datasheet marks IN, while schematic connects PMIC VREG_L15A_1P8V and Media Carrier consumes it. Source direction/current budget unresolved.'
                if ref == 'J2' and n in (17, 21):
                    note = 'PD9 RX / PD8 TX match USART3 AF7 (ST DS13086 table28); current servo firmware uses Serial1 USART1 on D0/D1 instead. Firmware migration required.'
                if ref == 'J2' and n in (16, 18):
                    note = 'PF14/PF15 I2C4 routing exists through R6/R5, both DNP. Default ToF bus is translated CCI0, not MCU I2C4.'
            rows.append({'hat_pin': f'{ref}.{n}', 'uno_connector': 'JMEDIA1' if ref == 'J1' else 'JMISC1',
                         'official_signal': official[ref][n], 'hat_net': net or 'NC',
                         'verdict': verdict, 'note': note})
    counts = {v: sum(r['verdict'] == v for r in rows) for v in ('PASS', 'FAIL', 'CANNOT DETERMINE', 'UNUSED')}

    # Compare numbered lands with independent Arduino carrier PCB, using one
    # common translation derived from J1.1. Never align the two headers separately.
    p = pcb['J1']['pads']['1']['position_mm']
    q = carrier['JMEDIA_MALE']['pads']['1']['position_mm']
    offset = [p[i] - q[i] for i in (0, 1)]
    geometry = []
    for ref, other in [('J1', 'JMEDIA_MALE'), ('J2', 'JMISC_MALE'), ('J3', 'J3_2')]:
        errors = []
        for n in sorted(pcb[ref]['pads'], key=lambda s: int(s) if s.isdigit() else 999):
            if not n.isdigit():
                continue
            a = pcb[ref]['pads'][n]['position_mm']; b = carrier[other]['pads'][n]['position_mm']
            errors.append(max(abs(a[i] - b[i] - offset[i]) for i in (0, 1)))
        geometry.append({'hat': ref, 'arduino_carrier': other, 'numbered_lands': len(errors),
                         'max_xy_error_mm': round(max(errors), 9),
                         'same_side': pcb[ref]['side'] == carrier[other]['side'],
                         'same_rotation': pcb[ref]['angle_deg'] == carrier[other]['angle_deg']})
    ports = []
    for j in range(3, 13):
        ref = f'J{j}'
        part = next(p for p in h.PARTS if p[0] == ref)
        for n in sorted((n for n in pcb[ref]['pads'] if n.isdigit()), key=int):
            ports.append({'port': ref, 'part': part[3], 'pin': n, 'net': pcb[ref]['pads'][n]['net'], 'side': pcb[ref]['side']})
    camera = []
    camera_alias = {'PWR_3P3V': '+3V3', 'NetJ3_2_17': 'CAM_EN', 'NetJ3_2_18': 'CAM_IO1',
                    'NetJ3_2_20': 'CCI_SCL', 'NetJ3_2_21': 'CCI_SDA'}
    for n in range(1, 23):
        net = carrier['J3_2']['pads'][str(n)]['net']
        camera.append(pcb['J3']['pads'][str(n)]['net'] == camera_alias.get(net, net))
    trunk_map = trunk.all_pins()
    trunk_checks = [pcb['J12']['pads'][str(n)]['net'] == {'SDA':'CCI_SDA','SCL':'CCI_SCL'}.get(trunk_map[f'J1.{n}'], trunk_map[f'J1.{n}']) for n in range(1, 5)]
    result = {'verdict': 'FAIL' if counts['FAIL'] or mismatches else 'CANNOT DETERMINE', 'scope': 'Released Rev B interface audit; not physical verification',
              'author': 'foreman/win-8321', 'board_contact_count': len(rows), 'counts': counts,
              'design_to_pcb_mismatches': mismatches, 'board_contacts': rows,
              'external_port_contacts': ports, 'carrier_land_checks': geometry,
              'common_translation_mm': offset, 'camera_pin_matches': sum(camera),
              'trunk_pin_matches': sum(trunk_checks),
              'sources_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in [
                  ROOT/'hat_parts.py',ROOT/'release/unoq_hat/unoq_hat.kicad_pcb',
                  ROOT/'release/unoq_hat/unoq_hat.kicad_sch',REF/'datasheet.txt',
                  REF/'hat-pcb-readback.json',REF/'carrier-pcb-readback.json']}}
    (OUT/'audit.json').write_text(json.dumps(result,indent=2)+'\n')
    for name, data in [('120-contacts.csv',rows),('49-port-contacts.csv',ports)]:
        with (OUT/name).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator="\n");w.writeheader();w.writerows(data)
    print(json.dumps({k:v for k,v in result.items() if k not in ('board_contacts','external_port_contacts','sources_sha256')},indent=2))
    return 1 if counts['FAIL'] or mismatches else 2


if __name__ == '__main__':
    raise SystemExit(main())
