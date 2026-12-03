"""zerolen.py - drop zero-length tracks, then DRC the board with the hat's own rules.

    ~/dev/ce-workshop/ce-pcb/bin/pcb electronics/unoq-hat/tools/zerolen.py <board.kicad_pcb>

The Arduino CSI0 copy (board.py copy_csi0) leaves 0.0000 mm segments where an arc
was split. KiCad reports each as track_dangling, and three of them as
tracks_crossing errors (measured 2026-10-03, out/drc.json). A 0 mm track carries
no copper, so removing it changes nothing on the board but the DRC report.

Writes <board>.drc.json next to the board and prints the error/unconnected counts.
"""
import collections
import json
import os
import sys

import pcbnew

sys.path.insert(0, os.path.expanduser("~/dev/ce-workshop/ce-pcb"))
from cepcb import meter                                        # noqa: E402

path = os.path.abspath(sys.argv[1])
b = pcbnew.LoadBoard(path)
gone = []
for t in list(b.GetTracks()):
    if t.Type() == pcbnew.PCB_TRACE_T and t.GetLength() == 0:
        gone.append((t.GetNetname(), b.GetLayerName(t.GetLayer())))
        b.Remove(t)
b.Save(path)
print("removed %d zero-length tracks: %s" % (len(gone), sorted(collections.Counter(gone).items())))

drc, err = meter.run_drc(path, refill=True, save=True)
if err:
    raise SystemExit("DRC failed: " + err)
c = collections.Counter((v["type"], v["severity"]) for v in drc["violations"])
errors = sum(n for (_t, s), n in c.items() if s == "error")
print(json.dumps({"errors": errors, "unconnected": len(drc["unconnected_items"]),
                  "by_type": {"%s/%s" % k: n for k, n in c.most_common()}}, indent=1))
