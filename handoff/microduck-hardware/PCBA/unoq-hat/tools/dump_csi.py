"""Dump the carrier's CSI0 tracks and vias (local hat frame, KiCad y-down,
origin = carrier outline top-left 114.211, 78.334) to out/carrier-csi0.json."""
import os, json, pcbnew
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b = pcbnew.LoadBoard(os.path.join(HERE, "ref", "mediacarrier.kicad_pcb"))
X0, Y0 = 114.211, 78.334
segs, vias, lens = [], [], {}
for t in b.GetTracks():
    n = t.GetNetname()
    if not n.startswith("CSI0_"):
        continue
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition(); vias.append({"net": n, "at": [p.x/1e6-X0, p.y/1e6-Y0], "d": t.GetDrillValue()/1e6, "w": t.GetWidth(pcbnew.F_Cu)/1e6})
    else:
        a, c = t.GetStart(), t.GetEnd()
        segs.append({"net": n, "a": [a.x/1e6-X0, a.y/1e6-Y0], "b": [c.x/1e6-X0, c.y/1e6-Y0], "w": t.GetWidth()/1e6, "layer": t.GetLayerName(), "arc": t.GetClass() == "PCB_ARC",
                     "mid": ([t.GetMid().x/1e6-X0, t.GetMid().y/1e6-Y0] if t.GetClass() == "PCB_ARC" else None)})
        lens[n] = lens.get(n, 0) + t.GetLength()/1e6
xs = [p for s in segs for p in (s["a"][0], s["b"][0])]; ys = [p for s in segs for p in (s["a"][1], s["b"][1])]
print("segs", len(segs), "vias", len(vias), "bbox x", min(xs), max(xs), "y", min(ys), max(ys))
print({k: round(v, 2) for k, v in sorted(lens.items())})
print(sorted(set(s["layer"] for s in segs)), sorted(set(round(s["w"],3) for s in segs)))
json.dump({"segs": segs, "vias": vias, "lens": lens}, open(os.path.join(HERE, "out", "carrier-csi0.json"), "w"), indent=1)
