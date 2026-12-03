"""safe_setid must refuse when two servos share the id (the 2026-10-03 17:43 mistake), and work on a lone servo.
    /Applications/FreeCAD.app/Contents/Resources/bin/python sim/test_safe_setid.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.argv = ['x']
import unoq_leg_real as u

tr = u.FakeTransport([24, 100], [1200, 2980], rtt_ms=0)
tr.dups[1] = [u.FakeServo(1, 250), u.FakeServo(1, 700)]          # hip and knee, both factory id 1
r = u.safe_setid(tr, 1, 23, allowed=(24, 100))
assert r["written"] is False and "two servos" in r["why"], r
assert all(sv.id == 1 for sv in tr.dups[1]), "nothing may be written"
print("PASS refuses two servos on one id:", r["why"])

tr = u.FakeTransport([1, 24, 100], [700, 1200, 2980], rtt_ms=0)
r = u.safe_setid(tr, 1, 23, allowed=(24, 100))
assert r["written"] and r["after_clean"] == "30/30" and r["old_gone"] and r["reg5"] == [23], r
print("PASS lone servo re-IDed:", r)

tr = u.FakeTransport([1, 23, 100], [700, 1200, 2980], rtt_ms=0)
r = u.safe_setid(tr, 1, 23, allowed=(23, 100))
assert r["written"] is False and "already answers" in r["why"], r
print("PASS refuses a taken target id:", r["why"])
