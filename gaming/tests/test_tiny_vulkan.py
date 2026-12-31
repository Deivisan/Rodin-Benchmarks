import importlib.util
import pathlib
import tempfile
import unittest

SRC=pathlib.Path(__file__).resolve().parents[1]/"workloads"/"native"/"tiny-vulkan"/"summarize.py"
spec=importlib.util.spec_from_file_location("tiny_summarize",SRC)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TinyVulkanTest(unittest.TestCase):
    def sample(self,rows,frames=2,elapsed=20):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"x.csv"
            p.write_text("frame,start_ns,end_ns\n"+rows)
            return mod.summarize(p,frames,elapsed)

    def test_fences_and_window(self):
        s=self.sample("0,0,5\n1,10,15\n")
        self.assertEqual(s["completed_fps"],100000000)
        self.assertEqual(s["submit_to_fence_ms"]["p95"],0.000005)
        self.assertEqual(s["between_completions_ms"]["p50"],0.00001)

    def test_reject_overlap(self):
        with self.assertRaises(ValueError):
            self.sample("0,0,5\n1,4,15\n")

    def test_reject_missing(self):
        with self.assertRaises(ValueError):
            self.sample("0,0,5\n")

    def test_reject_uncompleted(self):
        with self.assertRaises(ValueError):
            self.sample("0,0,5\n1,10,21\n")
