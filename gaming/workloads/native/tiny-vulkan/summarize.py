#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Analyze actual fence completion CSV, with strict order and completeness guards."""
import argparse
import csv
import json
import math


def nearest(values, p):
    return sorted(values)[math.ceil(len(values)*p)-1] / 1_000_000


def stats(values):
    return {
        "min": min(values)/1_000_000,
        "p50": nearest(values,.5),
        "p95": nearest(values,.95),
        "p99": nearest(values,.99),
        "max": max(values)/1_000_000,
    }


def summarize(path, frames, elapsed_ns):
    if frames<2 or elapsed_ns<=0:
        raise ValueError("insufficient completed frames or invalid duration")
    with open(path,newline="") as f:
        r=csv.DictReader(f)
        if r.fieldnames != ["frame","start_ns","end_ns"]:
            raise ValueError("unexpected CSV header")
        data=[tuple(int(row[k]) for k in r.fieldnames) for row in r]
    if len(data)!=frames:
        raise ValueError("row count differs from native receipt")
    prev=-1
    lat=[]
    gaps=[]
    for idx,(i,a,b) in enumerate(data):
        if i!=idx or not 0<=a<b<=elapsed_ns or a<prev:
            raise ValueError("out-of-order, overlapping, or invalid fence")
        lat.append(b-a)
        if idx:
            gaps.append(b-prev)
        prev=b
    return {
        "frames_completed":frames, "elapsed_ns":elapsed_ns,
        "completed_fps":frames*1e9/elapsed_ns,
        "submit_to_fence_ms":stats(lat),
        "between_completions_ms":stats(gaps),
        "window_and_interpretation":"Offscreen Vulkan draw, one frame in flight, host monotonic timing. Not display present, game simulation, interpolation or exclusive GPU execution time.",
    }


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv")
    p.add_argument("--frames",type=int,required=True)
    p.add_argument("--elapsed-ns",type=int,required=True)
    a=p.parse_args()
    print(json.dumps(summarize(a.csv,a.frames,a.elapsed_ns),indent=2))
