"""Copy Arduino's own land patterns out of the imported UNO Media Carrier
(ref/mediacarrier.kicad_pcb, Altium import) into footprints/unoq_hat.pretty,
so the hat mates the UNO Q with the footprint Arduino built and shipped.
Run: ce-pcb/bin/pcb tools/extract_fp.py"""
import os, pcbnew
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b = pcbnew.LoadBoard(os.path.join(HERE, "ref", "mediacarrier.kicad_pcb"))
lib = os.path.join(HERE, "footprints", "unoq_hat.pretty")
want = {"JMEDIA_MALE": "UNOQ_JMEDIA_2x30_P1.27_Male", "J3_2": "FFC_22P_P0.5_TF31-22S"}
for fp in b.GetFootprints():
    ref = fp.GetReference()
    if ref in ("JMEDIA_MALE", "JMISC_MALE", "J3_2", "U2_2"):
        p = fp.GetPosition(); print(ref, fp.GetFPIDAsString(), p.x/1e6, p.y/1e6, fp.GetOrientationDegrees(), fp.GetLayerName(), len(fp.Pads()))
        for pad in list(fp.Pads())[:4]:
            q = pad.GetPosition(); s = pad.GetSize()
            print("   pad", pad.GetNumber(), q.x/1e6, q.y/1e6, s.x/1e6, s.y/1e6, pad.GetNetname())
    if ref in want:
        f = pcbnew.FOOTPRINT(fp)
        if f.GetLayer() == pcbnew.B_Cu:
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        f.SetOrientationDegrees(0); f.SetPosition(pcbnew.VECTOR2I(0, 0))
        for pad in f.Pads(): pad.SetNetCode(0)
        f.SetFPID(pcbnew.LIB_ID("unoq_hat", want[ref]))
        f.SetReference("REF**")
        pcbnew.PCB_IO_KICAD_SEXPR().FootprintSave(lib, f)
        print("saved", want[ref])
