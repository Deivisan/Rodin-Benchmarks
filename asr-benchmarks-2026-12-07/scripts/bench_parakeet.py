#!/usr/bin/env python3
"""Benchmark Parakeet TDT v3 PT-BR INT8 (onnx-asr + ORT CPU ARM64) no rodin.

Uso: ~/venvs/rodin-asr/bin/python scripts/bench_parakeet.py arquivo.wav [arquivo.wav ...] [--runs N]
Saida: results/parakeet-int8-runs.jsonl (1 JSON por execucao) + stdout.
"""
import argparse
import json
import resource
import time
from pathlib import Path

import onnx_asr

BASE = Path(__file__).resolve().parent.parent
MODEL = "alefiury/parakeet-tdt-v3-ptBR-30s-onnx"
OUT = BASE / "results" / "parakeet-int8-runs.jsonl"


def temp_big() -> float:
    try:
        return int(Path("/sys/class/thermal/thermal_zone20/temp").read_text().strip()) / 1000.0
    except Exception:
        return -1.0


def peak_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def duracao(wav: Path) -> float:
    import subprocess
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)],
        check=True, capture_output=True, text=True)
    return float(out.stdout.strip())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--vad", action="store_true", help="usar VAD silero nos arquivos longos")
    args = ap.parse_args()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    model = onnx_asr.load_model(MODEL, quantization="int8")
    load_s = time.perf_counter() - t0
    rec = {"kind": "load", "model": MODEL, "quantization": "int8", "loadSeconds": round(load_s, 3),
           "tempStartC": temp_big(), "peakRamMb": round(peak_mb(), 1)}
    print(json.dumps(rec), flush=True)
    with OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    if args.vad:
        vad = onnx_asr.load_vad("silero")
        model = model.with_vad(vad)

    # aquecimento (descartado)
    quente = BASE / "audio" / "tts-10s.wav"
    model.recognize(str(quente))
    print("warmup ok", flush=True)

    for nome in args.files:
        wav = BASE / "audio" / nome
        dur = duracao(wav)
        for run in range(1, args.runs + 1):
            # cooldown: aguarda o big core esfriar antes de cada rodada medida
            esperado = 0
            while temp_big() > 62 and esperado < 180:
                time.sleep(5)
                esperado += 5
            temp0, cpu0, wall0 = temp_big(), time.process_time(), time.perf_counter()
            resultado = model.recognize(str(wav))
            wall = time.perf_counter() - wall0
            cpu_pct = (time.process_time() - cpu0) / wall * 100.0 if wall > 0 else 0.0
            if isinstance(resultado, str):
                texto = resultado
            else:  # iteravel de segmentos (modo VAD)
                texto = " ".join(seg.text if hasattr(seg, "text") else str(seg) for seg in resultado)
            rec = {
                "kind": "run", "model": MODEL, "quantization": "int8", "backend": "cpu",
                "file": nome, "run": run, "audioSeconds": round(dur, 2),
                "inferenceSeconds": round(wall, 3),
                "rtf": round(wall / dur, 4) if dur else None,
                "ttftSeconds": None,
                "cpuAvgPercent": round(cpu_pct, 1),
                "peakRamMb": round(peak_mb(), 1),
                "tempStartC": temp0, "tempEndC": temp_big(),
                "thermalThrottling": None,
                "text": texto.strip(),
            }
            print(json.dumps({k: rec[k] for k in ("file", "run", "inferenceSeconds", "rtf", "peakRamMb", "tempEndC")}), flush=True)
            with OUT.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            time.sleep(1.0)


if __name__ == "__main__":
    main()
