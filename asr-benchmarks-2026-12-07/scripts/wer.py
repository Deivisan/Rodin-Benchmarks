#!/usr/bin/env python3
"""Calcula WER/CER das hipoteses contra as referencias do corpus.

Normalizacao (a mesma p/ referencia e hipotese): minusculas, sem pontuacao,
espacos colapsados. Uso:
  python3 scripts/wer.py parakeet>N results/parakeet-int8-runs.jsonl
  python3 scripts/wer.py nemotron>results/nemotron-bruto.jsonl raw-logs/nemotron-webgpu-events.jsonl
Saida: results/quality-results.csv (append) + stdout resumido.
"""
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
REFS = BASE / "references"
OUT = BASE / "results" / "quality-results.csv"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()


def edit_distance(a: list[str], b: list[str]) -> int:
    m, n = len(a), len(b)
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        cur = [i] + [0] * n
        for j in range(1, n + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] != b[j - 1]))
        prev = cur
    return prev[n]


def wer_cer(ref: str, hyp: str):
    r, h = norm(ref), norm(hyp)
    rw, hw = r.split(), h.split()
    wer = edit_distance(rw, hw) / max(1, len(rw))
    cer = edit_distance(list(r.replace(" ", "")), list(h.replace(" ", ""))) / max(1, len(r.replace(" ", "")))
    return wer, cer


def main() -> None:
    rotulo, caminho = sys.argv[1], Path(sys.argv[2])
    modelo = rotulo.split(">")[0]
    linhas = [json.loads(l) for l in caminho.read_text(encoding="utf-8").splitlines() if l.strip()]
    existe = OUT.exists()
    with OUT.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if not existe:
            w.writerow(["model", "backend", "audio_file", "run", "wer", "cer", "ref_words", "hyp_words", "notes"])
        for r in linhas:
            if r.get("kind") != "run" or not r.get("text"):
                continue
            nome = Path(r["file"]).stem + ".txt"
            ref_path = REFS / nome
            if not ref_path.exists():
                print(f"sem referencia: {nome}")
                continue
            ref = ref_path.read_text(encoding="utf-8")
            wer, cer = wer_cer(ref, r["text"])
            w.writerow([modelo, r.get("backend") or r.get("mode") or "", r["file"], r.get("run"),
                        f"{wer:.4f}", f"{cer:.4f}", len(norm(ref).split()), len(norm(r["text"]).split()), ""])
            print(f"{modelo} {r['file']} run{r.get('run')}: WER={wer:.3f} CER={cer:.3f}")
    print(f"ok -> {OUT}")


if __name__ == "__main__":
    main()
