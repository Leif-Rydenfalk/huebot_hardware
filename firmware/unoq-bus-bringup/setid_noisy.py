"""RETIRED 2026-10-03. It re-IDed a servo whose replies were 'noisy'; the noise was two servos colliding on one
ID, and its write renumbered both (the hip and the knee went to 23). Use setid.py, which refuses that case."""
raise SystemExit("setid_noisy.py is retired: garbled replies mean two servos on one ID. Unplug one, then use setid.py.")
