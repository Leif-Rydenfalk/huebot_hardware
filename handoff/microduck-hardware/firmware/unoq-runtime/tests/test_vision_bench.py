"""vision-bench: report renders from a fixture, board_bench measures with /proc faked."""
import json, os, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = os.path.join(os.path.dirname(__file__), "..", "tools", "vision-bench")
sys.path.insert(0, HERE)


def fixture():
    tr = [{"t": 0.5 * i, "temp_max_c": 50 + i, "freq_mhz": [2016] * 4} for i in range(6)]
    ok = {"runtime": "ort_fp32", "ok": True, "fps": 6.1, "frames": 18, "seconds": 3.0,
          "lat_ms_median": 160.0, "lat_ms_p90": 170.0, "lat_ms_first10_median": 158.0,
          "lat_ms_last10_median": 166.0, "cpu_pct_system": 97.0, "temp_c_start": 50, "temp_c_max": 55,
          "trace": tr, "lat_ms_series": [160.0] * 18, "detail": "fixture"}
    return {"host": {"model": "FIXTURE"}, "results": [ok, {"runtime": "ncnn_vulkan", "ok": False, "why": "no gpu"}]}


class Report(unittest.TestCase):
    def test_renders_four_figures_and_table(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "r.json"); json.dump(fixture(), open(src, "w"))
            out = os.path.join(d, "out")
            p = subprocess.run([sys.executable, os.path.join(HERE, "report.py"), src, "--out", out],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            for f in ("fps.png", "latency.png", "temperature.png", "cpu.png", "table.md"):
                self.assertTrue(os.path.getsize(os.path.join(out, f)) > 0, f)
            self.assertIn("did not run: no gpu", open(os.path.join(out, "table.md")).read())


class Measure(unittest.TestCase):
    def test_measure_counts_frames_and_cpu(self):
        import board_bench as bb
        ticks = iter(range(0, 10**6, 100))
        with mock.patch.object(bb, "cpu_times", lambda: (next(ticks), next(ticks) * 2)), \
             mock.patch.object(bb, "temps_c", lambda: {"cpu": 42.0}), \
             mock.patch.object(bb, "freqs_mhz", lambda: [2016]):
            r = bb.measure("x", lambda: sum(range(1000)), seconds=0.3, warmup=1)
        self.assertTrue(r["ok"]); self.assertGreater(r["frames"], 10)
        self.assertEqual(r["temp_c_max"], 42.0)

    def test_failed_runtime_is_recorded(self):
        import board_bench as bb
        self.assertEqual(bb.failed("ncnn_vulkan", "no gpu"), {"runtime": "ncnn_vulkan", "ok": False, "why": "no gpu"})


if __name__ == "__main__":
    unittest.main()
