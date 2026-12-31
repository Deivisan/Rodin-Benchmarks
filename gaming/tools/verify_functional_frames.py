#!/usr/bin/env python3
"""Verify original, bounded PSP and mGBA visual canaries without inventing FPS."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image

def frame(path):
    with Image.open(path) as image:
        if image.format != "PNG" or image.size != (480, 272):
            raise ValueError("expected a native 480x272 PNG")
        rgb = image.convert("RGB").tobytes()
    return rgb

def check_psp(paths):
    if len(paths) != 3:
        raise ValueError("provide exactly three native PSP GE frames")
    frames = [frame(p) for p in paths]
    counts = [len(set(zip(f[0::3], f[1::3], f[2::3]))) for f in frames]
    def changed(a, b):
        return sum(a[i:i+3] != b[i:i+3] for i in range(0, len(a), 3))
    changes = [changed(a, b) for a, b in zip(frames, frames[1:])]
    if min(counts) < 1000 or min(changes) < 480*272//10:
        raise ValueError("static, low-variation or near-duplicate PSP capture")
    return {"unique_colors": counts, "pixels_changed_between_samples": changes,
            "decoded_rgb_sha256": [hashlib.sha256(f).hexdigest() for f in frames]}

def check_gba(path):
    f = frame(path)
    rows = {}
    for y, name, target in [(45, "red", (255,0,0)), (136, "green", (0,255,0)), (226, "blue", (0,0,255))]:
        band = [tuple(f[3*(y*480+x):3*(y*480+x)+3]) for x in range(100,380)]
        rows[name] = sum(all(abs(x-y) <= 6 for x,y in zip(pixel,target)) for pixel in band)
        if rows[name] != len(band):
            raise ValueError("mGBA canary is not red, green, blue in logical regions")
    return {"center_span_matching_pixels": rows,
            "decoded_rgb_sha256": hashlib.sha256(f).hexdigest()}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--psp", nargs=3, type=Path, required=True)
    p.add_argument("--mgba", type=Path, required=True)
    ns = p.parse_args()
    print(json.dumps({"psp_ge":check_psp(ns.psp),"mgba":check_gba(ns.mgba),
                      "fps": None, "p95_frametime_ms": None}, indent=2))
