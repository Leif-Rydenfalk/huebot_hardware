#!/usr/bin/env python3
"""Bundle every STL in a structure/<kit>/ folder into one 3MF project.

Usage: python3 tools/make_3mf.py structure/HUEBOT_V074_ 3DManufacturingFormat/huebot_v0.7.4.3mf

Each STL becomes one named object, dropped onto z = 0 and laid out in a grid.
Open the 3MF in Bambu Studio / OrcaSlicer / PrusaSlicer and press Arrange to
spread the parts over plates. TPU parts keep `_TPU` in their name.
"""
import pathlib
import struct
import sys
import zipfile

import numpy as np


def read_stl(path):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    if len(data) == 84 + 50 * n:
        rec = np.frombuffer(data, dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), count=n, offset=84)
        tris = rec["v"].reshape(-1, 3, 3).astype(np.float64)
    else:  # ASCII
        vs = [list(map(float, l.split()[1:4])) for l in data.decode(errors="ignore").splitlines() if l.strip().startswith("vertex")]
        tris = np.array(vs, dtype=np.float64).reshape(-1, 3, 3)
    verts, idx = np.unique(np.round(tris.reshape(-1, 3), 5), axis=0, return_inverse=True)
    return verts, idx.reshape(-1, 3)


def main(src, out):
    stls = sorted(pathlib.Path(src).glob("*.stl"))
    objs, items = [], []
    x = y = row_h = 0.0
    width = 600.0
    for i, p in enumerate(stls, start=1):
        v, f = read_stl(p)
        mn, mx = v.min(0), v.max(0)
        v = v - [mn[0], mn[1], mn[2]]
        size = mx - mn
        if x + size[0] > width:
            x, y, row_h = 0.0, y + row_h + 10, 0.0
        tx, ty = x, y
        x += size[0] + 10
        row_h = max(row_h, size[1])
        vx = "".join(f'<vertex x="{a:.5f}" y="{b:.5f}" z="{c:.5f}"/>' for a, b, c in v)
        tr = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
        objs.append(f'<object id="{i}" name="{p.stem}" type="model"><mesh><vertices>{vx}</vertices><triangles>{tr}</triangles></mesh></object>')
        items.append(f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} 0"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             '<metadata name="Title">Huebot print set v0.7.4</metadata>'
             '<metadata name="Designer">Huebot (based on Microduck by Pollen Robotics)</metadata>'
             '<metadata name="License">CC BY-NC-SA 4.0</metadata>'
             f'<resources>{"".join(objs)}</resources><build>{"".join(items)}</build></model>')
    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
    print(f"{out}: {len(stls)} objects")


if __name__ == "__main__":
    main(*sys.argv[1:3])
