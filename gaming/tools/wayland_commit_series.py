#!/usr/bin/env python3
"""Extract client commit intervals, not GPU timestamps or screen presentation times."""
import argparse
import csv
import json
import math
import re
from pathlib import Path
STAMP = re.compile(r"^\[(\d{2}):(\d{2}):(\d{2})\.(\d{1,6})\]")
SURF = re.compile(r"-> xdg_wm_base[#@]\d+\.get_xdg_surface\(new id xdg_surface[#@](\d+), wl_surface[#@](\d+)\)")
TOP = re.compile(r"-> xdg_surface[#@](\d+)\.get_toplevel\(")
KEY = re.compile(r"wl_keyboard[#@]\d+\.key\(\d+, \d+, \d+, 1\)")
OP = re.compile(r"-> wl_surface[#@](\d+)\.(attach|commit)\(([^)]*)\)")
def us(line):
    m = STAMP.match(line)
    if not m: raise ValueError("missing client trace timestamp")
    h, n, s, f = m.groups()
    return (int(h)*3600+int(n)*60+int(s))*10**6+int(f.ljust(6,"0"))
def extract(lines):
    xdg, tops, attached, records = {},set(),{},[]
    start = None
    for line in lines:
        m = SURF.search(line)
        if m: xdg[m[1]] = m[2]
        m = TOP.search(line)
        if m and m[1] in xdg: tops.add(xdg[m[1]])
        if start is None and KEY.search(line): start = us(line)
        m = OP.search(line)
        if not m or m[1] not in tops: continue
        surf,op,argument = m.groups()
        if op == "attach":
            attached[surf] = bool(re.match(r"wl_buffer[#@]\d+,",argument))
        elif op == "commit" and attached.pop(surf,False) and start is not None:
            records.append(us(line)-start)
    if len(tops) != 1 or start is None or len(records)<3:
        raise ValueError("need one xdg_toplevel, input edge, and three new-buffer commits")
    if records[0]<0 or any(b<=a for a,b in zip(records,records[1:])):
        raise ValueError("timestamp regression, crossing midnight or duplicate ordering")
    return records
def summarize(times):
    intervals=[b-a for a,b in zip(times,times[1:])]
    sorted_us=sorted(intervals)
    pct=lambda q:round(sorted_us[math.ceil(q*len(sorted_us))-1]/1000,3)
    return dict(domain="Wayland client: non-null buffer attach followed by commit on one xdg_toplevel",
                window="first virtual key press until end of traced app; starts after setup/menu",
                samples=len(times),intervals=len(intervals),span_ms=(times[-1]-times[0])/1000,
                p50_ms=pct(.5),p95_ms=pct(.95),p99_ms=pct(.99),
                physical_present_fps=None, gpu_time_ms=None, sustained_game_fps=None)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("trace",type=Path);p.add_argument("csv",type=Path)
    a=p.parse_args()
    with a.trace.open(errors="replace") as f: samples=extract(f)
    with a.csv.open("w",newline="") as f:
        out=csv.writer(f,lineterminator="\n");out.writerow(["seq","us_from_first_game_key","delta_us"])
        for i,t in enumerate(samples):out.writerow([i,t,t-samples[i-1] if i else ""])
    print(json.dumps(summarize(samples),indent=2))
