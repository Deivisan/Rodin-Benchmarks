import sys
import tempfile
from pathlib import Path
import unittest
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from verify_functional_frames import check_gba, check_psp, frame

class TestFrames(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"cap.png"
    def test_rgb(self):
        im=Image.new("RGB",(480,272),"red"); draw=ImageDraw.Draw(im)
        draw.rectangle((0,91,479,181),fill=(0,251,0))
        draw.rectangle((0,182,479,271),fill="blue")
        im.save(self.path); self.assertEqual(check_gba(self.path)["center_span_matching_pixels"]["green"],280)
    def test_swapped_bands(self):
        Image.new("RGB",(480,272),"blue").save(self.path)
        with self.assertRaises(ValueError): check_gba(self.path)
    def test_size_and_frame_count(self):
        Image.new("RGB",(480,271)).save(self.path)
        with self.assertRaises(ValueError):frame(self.path)
        with self.assertRaises(ValueError):check_psp([self.path])
    def test_duplicate_psp(self):
        im=Image.linear_gradient("L").resize((480,272)).convert("RGB"); im.save(self.path)
        with self.assertRaises(ValueError):check_psp([self.path]*3)
