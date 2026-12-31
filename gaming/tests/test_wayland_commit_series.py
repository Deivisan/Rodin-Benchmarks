import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wayland_commit_series import extract,summarize
def line(t,x):
    return f"[00:00:00.{t:06d}] {{queue}} {x}"
def attach(n=3):return f" -> wl_surface#{n}.attach(wl_buffer#44, 0, 0)"
def commit(n=3):return f" -> wl_surface#{n}.commit()"
prefix=[line(1," -> xdg_wm_base#1.get_xdg_surface(new id xdg_surface#2, wl_surface#3)"),
        line(2," -> xdg_surface#2.get_toplevel(new id xdg_toplevel#5)")]
key=line(8,"wl_keyboard#50.key(3, 0, 1, 1)")
post=[line(10,attach()),line(12,commit()),line(13,attach()),line(14,commit()),line(17,attach()),line(19,commit())]
class TestSeries(unittest.TestCase):
    def test_new_buffers_only(self):
        x=prefix+[line(3,attach()),line(4,commit()),key,line(9,commit()),line(10,attach(8)),line(11,commit(8))]+post
        self.assertEqual(extract(x),[4,6,11]);self.assertEqual(summarize(extract(x))['p95_ms'],.005)
    def test_needs_input(self):
        with self.assertRaises(ValueError):extract(prefix+post)
    def test_refuses_multiple_toplevels(self):
        extra=[line(3,' -> xdg_wm_base#1.get_xdg_surface(new id xdg_surface#4, wl_surface#5)'),line(4,' -> xdg_surface#4.get_toplevel(new id xdg_toplevel#6)')]
        with self.assertRaises(ValueError):extract(prefix+extra+[key]+post)
    def test_refuses_regression_and_null_only(self):
        with self.assertRaises(ValueError):extract(prefix+[key]+post+[line(20,attach()),line(13,commit())])
        with self.assertRaises(ValueError):extract(prefix+[key,line(11,' -> wl_surface#3.attach(nil, 0, 0)'),line(12,commit())])
