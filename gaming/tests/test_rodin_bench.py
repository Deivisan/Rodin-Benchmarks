# SPDX-License-Identifier: MIT
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

import rodin_bench as bench

HERE = pathlib.Path(bench.__file__).parent

def meta(stack="arch-native"):
    value = json.loads((HERE / "examples/psp-meta.template.json").read_text())
    value.update(stack=stack, shell="Umbriel test", engine_binary_sha256="a" * 64,
                 renderer="Mali test", driver="panvk-test", driver_ref="23-test",
                 output_size=[1440, 816], refresh_hz=60,
                 settings_sha256="b" * 64, power="battery", temp_sensor="fixture",
                 temp_method="fixture", temp_start_c=29.5, temp_end_c=31.1)
    return value

class BenchTests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, str(HERE / "rodin_bench.py"), *map(str, args)],
                              check=False, encoding="utf-8", capture_output=True)

    def test_verify_real_assets(self):
        proc = self.cli("verify")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("EBOOT.PBP", proc.stdout)

    def test_fps_constant(self):
        score = bench.frame_metrics([20.0] * 3000, 60)
        for value in ("fps_avg", "fps_1pct_low"):
            self.assertEqual(score[value], 50.0)
        self.assertEqual(score["frametime_p99_ms"], 20.0)

    def test_1pct_low_uses_slowest_ceiling_count(self):
        score = bench.frame_metrics([10.0] * 990 + [30.0] * 10, 10.2)
        self.assertAlmostEqual(score["fps_avg"], 1000000 / 10200)
        self.assertAlmostEqual(score["fps_1pct_low"], 1000 / 30)
        self.assertEqual(score["frametime_p99_ms"], 10.0)

    def test_incomplete_or_tiny_trace_fails(self):
        for values in ([10.0] * 50, [10.0] * 800):
            with self.assertRaises(ValueError):
                bench.frame_metrics(values, 60)

    def test_crop_excludes_warmup(self):
        values = [50.] * 300 + [20.] * 3000 + [100.]
        got = bench.window(values, 15, 60)
        self.assertTrue(all(x == 20. for x in got))
        self.assertGreater(len(got), 2997)

    def test_bad_frames_are_not_silently_dropped(self):
        with tempfile.TemporaryDirectory() as temp:
            p = pathlib.Path(temp) / "view.csv"
            for csv in ("frame_ms\nNaN\n", "present_ns\n900\n800\n",
                        "frame_ms\n20,30\n", "frame_ms\n-20\n", "fps\n60\n"):
                p.write_text(csv)
                with self.assertRaises(ValueError):
                    bench.frame_intervals(p)

    def test_detect_namespace_separately(self):
        with tempfile.TemporaryDirectory() as temp:
            p = pathlib.Path(temp) / "frame.csv"
            p.write_text("present_ns\n1000000\n21000000\n41000000\n")
            self.assertEqual(bench.frame_intervals(p), ([20.0, 20.0], "present_ns"))

    def test_closed_gates(self):
        for change in ({"workload_sha256":"0" * 64}, {"engine_commit":"a" * 40},
                       {"duration_s":58}, {"backend":"llvmpipe"},
                       {"engine_binary_sha256":None}, {"lane":"switch"}):
            with self.assertRaises(ValueError):
                bench.record(meta() | change, "pass", "", "fixture")

    def test_unavailable_has_no_metrics(self):
        item = bench.record(meta(), "blocked", "fixture", "")
        self.assertIsNone(item["metrics"])
        with self.assertRaises(ValueError):
            bench.record(meta(), "blocked", "", "")
        with self.assertRaises(ValueError):
            bench.record(meta(), "blocked", "fixture", "", pathlib.Path("does-not-exist"))

    def candidate(self, stack, **kwargs):
        return {"status":"pass", "metrics":{"fps_avg":50.0, "fps_1pct_low":50.0},
                "meta":meta(stack) | kwargs, "manifest_sha256":"c" * 64,
                "source":"fixture-exporter", "csv_column":"frame_ms"}

    def test_paired_full_stack_vs_same_driver(self):
        a = self.candidate("arch-native")
        b = self.candidate("android-native", output_wsi="android", driver="vendor", driver_ref="ref")
        self.assertEqual(bench.group_key(a, "stack"), bench.group_key(b, "stack"))
        self.assertNotEqual(bench.group_key(a, "stack", True), bench.group_key(b, "stack", True))
        self.assertEqual(bench.compare([a]*3+[b]*3, "stack", False, 1)["groups"][0]["comparison"], "matched")
        self.assertEqual(bench.compare([a,b], "stack", False, 1)["groups"][0]["comparison"], "unmatched")

    def test_reusing_one_series_is_not_three_runs(self):
        a = self.candidate("arch-native") | {"run_id": "original", "frames_sha256": "same-raw-trace"}
        b = self.candidate("android-native") | {"run_id": "copy", "frames_sha256": "same-raw-trace"}
        out = bench.compare([a, a, b], "stack", False, 1.0)
        self.assertEqual(out["excluded_rows"], [2, 3])
        self.assertEqual(out["groups"][0]["comparison"], "unmatched")

    def test_exclusion_and_no_cross_measurement(self):
        a = self.candidate("arch-native")
        b = self.candidate("android-native", temp_start_c=33, sampling="app-frame-interval")
        self.assertNotEqual(bench.group_key(a, "stack"), bench.group_key(b, "stack"))
        b["meta"]["temp_start_c"] = None
        self.assertIsNone(bench.group_key(b, "stack"))
        c = self.candidate("android-native", temp_start_c=33)
        self.assertEqual(bench.compare([a]*3+[c]*3, "stack", False, 1)["groups"][0]["comparison"], "unmatched")

    def test_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            d = pathlib.Path(temp)
            (d/"meta").write_text(json.dumps(meta()))
            (d/"frames").write_text("frame_ms\n" + "20\n"*3000)
            record = self.cli("record","--meta",d/"meta","--source","fixture",
                              "--frames",d/"frames","--out",d/"out")
            self.assertEqual(record.returncode, 0, record.stderr)
            self.assertEqual(json.loads((d/"out").read_text())["metrics"]["fps_avg"], 50.0)
            cmp = self.cli("summarize",d/"out","--out",d/"comp","--csv",d/"csv")
            self.assertEqual(cmp.returncode, 0, cmp.stderr)
            self.assertIn("50.0", (d/"csv").read_text())
            duplicate = self.cli("record","--meta",d/"meta","--source","fixture",
                                 "--frames",d/"frames","--out",d/"out")
            self.assertEqual(duplicate.returncode, 2)

    def test_cpu_reference_deterministic(self):
        self.assertEqual(bench.cpu_reference(5), bench.cpu_reference(5))
        self.assertNotEqual(bench.cpu_reference(5), bench.cpu_reference(6))

if __name__ == "__main__":
    unittest.main()
