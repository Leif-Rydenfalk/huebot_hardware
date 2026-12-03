"""Dump the UNO Media Carrier's JMEDIA / JMISC / camera FFC pad nets to
out/carrier-pins.json: the pin map this hat is checked against."""
import os, json, pcbnew
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b = pcbnew.LoadBoard(os.path.join(HERE, "ref", "mediacarrier.kicad_pcb"))
out = {}
for fp in b.GetFootprints():
    if fp.GetReference() in ("JMEDIA_MALE", "JMISC_MALE", "J3_2", "U2_2"):
        out[fp.GetReference()] = {p.GetNumber(): p.GetNetname() for p in fp.Pads()}
json.dump(out, open(os.path.join(HERE, "out", "carrier-pins.json"), "w"), indent=1, sort_keys=True)
