#!/usr/bin/env python3
"""Package the exact RFQ with its released schematic and UNO Q fit evidence.

Usage: python3 tools/review_pack.py INPUT_RFQ.zip OUTPUT_DIRECTORY
Preserves the input ZIP; refuses mismatched manufacturing files or an existing
output directory. No board changes, hardware operations, or external delivery.
Author: foreman/win-8321.
"""
import hashlib
import html
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
KICAD = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    source, dest = map(Path, sys.argv[1:])
    matches = {
        'huey-hat-bom.csv': 'release/fab/unoq_hat-bom-jlcpcb.csv',
        'huey-hat-cpl.csv': 'release/fab/unoq_hat-cpl-jlcpcb.csv',
        'huey-hat-gerbers.zip': 'release/fab/unoq_hat-gerbers-jlcpcb.zip',
        'huey-hat-top.png': 'release/render/top.png',
        'huey-hat-bottom.png': 'release/render/bottom.png',
    }
    with ZipFile(source) as z:
        if set(z.namelist()) != set(matches):
            raise SystemExit('RFQ entry set differs from the reviewed five-file package')
        data = {n: z.read(n) for n in matches}
    for n, local in matches.items():
        if data[n] != (ROOT / local).read_bytes():
            raise SystemExit('RFQ/release mismatch: ' + n)
    dest.mkdir(parents=True, exist_ok=False)
    for n, content in data.items():
        (dest / n).write_bytes(content)
    shutil.copytree(ROOT / 'release/unoq_hat', dest / 'kicad',
                    ignore=shutil.ignore_patterns('*.kicad_prl'))
    for src, name in {
        'out/render/stack-iso.png': 'uno-q-stack.png',
        'out/render/stack-front.png': 'uno-q-side.png',
        'out/fit/overlay.png': 'uno-q-fit-overlay.png',
        'out/fit/verdict.json': 'recorded-fit-checks.json',
        'out/stack/stack.json': 'recorded-stack-measurements.json',
        'release/CHECKS.json': 'recorded-release-checks.json',
    }.items():
        shutil.copyfile(ROOT / src, dest / name)
    sch = dest / 'kicad/unoq_hat.kicad_sch'
    subprocess.run([KICAD, 'sch', 'export', 'pdf', '-o', str(dest / 'huey-hat-schematic.pdf'), str(sch)], check=True)
    subprocess.run(['pdftoppm', '-scale-to', '2200', '-singlefile', '-png', str(dest / 'huey-hat-schematic.pdf'), str(dest / 'schematic-preview')], check=True)
    subprocess.run([KICAD, 'sch', 'erc', '--format', 'json', '--severity-all', '-o', str(dest / 'erc.json'), str(sch)], check=True)
    subprocess.run([KICAD, 'pcb', 'drc', '--schematic-parity', '--format', 'json', '--severity-all', '-o', str(dest / 'drc.json'), str(dest / 'kicad/unoq_hat.kicad_pcb')], check=True)
    def findings(value):
        if isinstance(value, dict):
            if 'severity' in value:
                yield value
            for child in value.values():
                yield from findings(child)
        elif isinstance(value, list):
            for child in value:
                yield from findings(child)
    for name in ('erc.json', 'drc.json'):
        if any(v['severity'] == 'error' for v in findings(json.loads((dest / name).read_text()))):
            raise SystemExit('Review package has errors: inspect ' + name)
    for local_settings in (dest / 'kicad').glob('*.kicad_prl'):
        local_settings.unlink()
    sys.path.insert(0, str(ROOT))
    import hat_parts as h
    rows = []
    for net, pins in h.NETS.items():
        headers = [p for p in pins if p.startswith(('J1.', 'J2.'))]
        if headers:
            rows.append((net, ', '.join(headers)))
    pin_table = '\n'.join('| ' + n + ' | ' + p + ' |' for n, p in rows)
    report = '''# Huey HAT rev B: schematic and UNO Q fit

Date: 2026-10-07. Author: foreman/win-8321.

The supplied RFQ ZIP omitted the schematic and fit drawings. Its five files are
byte-identical to the existing rev B release: BOM, placement CSV, Gerber ZIP,
top image and bottom image. The schematic already existed in the owning project.
The omission was in the package contents; no circuit redesign was needed.

[Open the illustrated review](index.html) · [Full schematic PDF](huey-hat-schematic.pdf) ·
[Editable KiCad project](kicad/unoq_hat.kicad_pro)

## Schematic

![Rev B circuit schematic, open PDF to zoom](schematic-preview.png)

Figure 1. Fresh KiCad PDF export from the released rev B schematic. It contains
the UNO Q connectors, camera, ToF, servo bus, power, audio, IMU, pack monitor,
touch and foot circuits. This is the circuit represented by the RFQ release.

## How it fits

![CAD illustration: HAT below UNO Q](uno-q-stack.png)

Figure 2. Existing CAD illustration: blue is the UNO Q; green is the HAT below
it. The UNO Q LED matrix stays on the outward face. This is a CAD render, not
a photograph of an assembled board.

![Side view of the modeled stack](uno-q-side.png)

Figure 3. HAT J1 mates to UNO Q JMEDIA; HAT J2 mates to UNO Q JMISC. Both
are 2 x 30 contacts at 1.27 mm pitch. The HAT male headers face upward and
mate to the sockets on the underside of the UNO Q. The HAT components face
downward. The model uses a 7.02 mm PCB surface gap; the selected header's
recorded body-height limit implies up to about 7.2 mm. Actual engagement,
spacer length and screw length require the delivered connectors and board.

![Header and mounting-hole overlay](uno-q-fit-overlay.png)

Figure 4. Recorded October 6 comparison against Arduino's STEP and mechanical
drawing. HAT outline: 68.58 x 53.34 mm. Worst recorded feature deviation:
0.010 mm. Three mounting holes align at (15.24, 50.80), (66.04, 7.62), and
(66.04, 35.56) mm, using the HAT top-view lower-left origin. The fourth hole
at (13.97, 2.54) is intentionally omitted because of the camera connector.
Pin-1 positions are marked in the overlay; match them before mating.

## UNO Q connections in this revision

These are schematic net names and contact numbers, not a new power-on procedure.
J1 means the HAT JMEDIA connector; J2 means the HAT JMISC connector.

| Schematic net | HAT contact(s) |
|---|---|
''' + pin_table + '''

## Verification and limits

All five RFQ entries passed byte-for-byte comparison with release files.
The PDF was regenerated from the packaged schematic. Fresh [ERC](erc.json) and
[DRC with schematic parity](drc.json) found no errors, no unconnected items,
and no schematic-to-PCB mismatches. Retained warnings: two local symbol-library
configuration warnings, one MMBT3906 library-symbol mismatch, and one silkscreen
clearance warning. They are not suppressed. The dated prior release and
fit checks are included separately. CAD agreement does not establish physical
fit, connector engagement, electrical operation, thermal performance or camera
signal integrity. The actual UNO Q and manufactured HAT have not been mated
or powered as part of this task. Prototype review only.

Sources: [manifest](manifest.json), [recorded fit results](recorded-fit-checks.json),
[recorded release checks](recorded-release-checks.json), and
[Arduino UNO Q datasheet](https://docs.arduino.cc/resources/datasheets/ABX00162-ABX00173-datasheet.pdf).
The upstream fit study is `electronics/unoq-hat/FIT-UNOQ-2026-10-06.md`.
Portable owner: `ce-ref://repo/83deadf00a134ab8a49b5ae1eacaf64b45450a8b720dd049cf00e54bb81f59b4/electronics/unoq-hat/`.

Coordination checkpoint: ecosystem-map-20260908-v1 read; live map and wake
consumed October 7, 2026, with remote coverage CANNOT DETERMINE. Usage and
coordination inbox read; no duplicate worker launched. Original RFQ preserved.
No external disclosure or hardware operation performed. Signed: foreman/win-8321.
'''
    (dest / 'README.md').write_text(report)
    table = ''.join('<tr><td>' + html.escape(n) + '</td><td>' + html.escape(p) + '</td></tr>' for n, p in rows)
    (dest / 'index.html').write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Huey HAT schematic and UNO Q fit</title>
<style>body{font:17px/1.6 system-ui;margin:0;background:#eef2f6;color:#152333}main{max-width:1120px;margin:auto;padding:36px 22px}h1{font-size:38px;line-height:1.15}h2{margin-top:40px}img{width:100%;background:white;border-radius:10px}a{color:#0057a3}nav{display:flex;gap:22px;flex-wrap:wrap;padding:18px;background:white;border-radius:10px}table{border-collapse:collapse;width:100%;background:white}td,th{padding:10px;text-align:left;border-bottom:1px solid #ccd4df}td:last-child{font-family:monospace}figcaption{font-size:15px;color:#43546b}figure{margin:22px 0}.note{padding:16px;border-left:4px solid #d5952b;background:#fff7e5}@media print{body{background:white}main{padding:0}h2{break-after:avoid}figure{break-inside:avoid}}</style>
<main><p>HUEY / ELECTRONICS / REV B</p><h1>The schematic, and how the HAT fits the UNO Q</h1>
<p>The RFQ omitted these documents. Its five original files match this release exactly.</p>
<nav><a href="huey-hat-schematic.pdf">Open full schematic PDF</a><a href="kicad/unoq_hat.kicad_pro">Editable KiCad project</a><a href="README.md">Evidence and limitations</a></nav>
<h2>HAT underneath. UNO Q above.</h2><figure><img src="uno-q-stack.png" alt="CAD render of green HAT below blue UNO Q"><figcaption>CAD illustration, not a physical assembly. The UNO Q LED matrix remains outward-facing.</figcaption></figure>
<p>HAT J1 → UNO Q JMEDIA. HAT J2 → UNO Q JMISC. Two 60-contact headers, 1.27 mm pitch, mate to the UNO Q underside sockets. HAT components face down.</p>
<figure><img src="uno-q-side.png" alt="Side CAD view of stack"><figcaption>Modeled PCB gap: 7.02 mm. Selected header body tolerance may increase it to about 7.2 mm. Final spacers require measurement.</figcaption></figure>
<h2>Header alignment and mounting</h2><figure><img src="uno-q-fit-overlay.png" alt="Dimensioned top-view alignment overlay"><figcaption>October 6 geometry check: worst reported deviation 0.010 mm. Three mounting holes; the camera connector occupies the fourth location. Pin 1 is marked.</figcaption></figure>
<p class="note">Physical fit on the delivered UNO Q remains unverified. These drawings do not certify connector engagement, electrical operation, or readiness to manufacture.</p>
<h2>Full circuit schematic</h2><p><a href="huey-hat-schematic.pdf">Open the vector PDF and zoom to read each component and net.</a></p><a href="huey-hat-schematic.pdf"><img src="schematic-preview.png" alt="Complete rev B schematic"></a>
<h2>UNO Q contact map</h2><p>Net names copied from the design table. These describe the released circuit, not a new power-on procedure.</p><table><tr><th>Net</th><th>HAT contacts</th></tr>''' + table + '''</table><p>Prepared October 7, 2026 · foreman/win-8321 · <a href="manifest.json">File provenance</a></p></main></html>''')
    manifest = {'author': 'foreman/win-8321', 'input_zip_sha256': sha(source.read_bytes()),
                'rfq_matches': {n: {'sha256': sha(data[n]), 'release_path': matches[n]} for n in matches},
                'files': {str(p.relative_to(dest)): sha(p.read_bytes()) for p in sorted(dest.rglob('*')) if p.is_file()}}
    (dest / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    archive = dest.with_suffix('.zip')
    with ZipFile(archive, 'x', compression=ZIP_DEFLATED) as z:
        for p in sorted(dest.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(dest))
    print(dest)
    print(archive)


if __name__ == '__main__':
    main()
