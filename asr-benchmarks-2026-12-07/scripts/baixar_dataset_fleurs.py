#!/usr/bin/env python3
"""Baixa o corpus REAL de fala humana PT-BR do dataset FLEURS (Google, CC-BY-4.0).

Fonte: https://huggingface.co/datasets/google/fleurs (config pt_br, split test,
parquet via datasets-server). Clipes individuais de falantes reais + arquivos
concatenados (30s/60s/5min) com transcricao de referencia exata por construcao.
Uso: ~/venvs/rodin-asr/bin/python scripts/baixar_dataset_fleurs.py
"""
import subprocess
import urllib.request
from pathlib import Path

import pyarrow.parquet as pq

BASE = Path(__file__).resolve().parent.parent
DS = BASE / "audio" / "_dataset"
CLIPS = DS / "clips"
AUDIO = BASE / "audio"
REFS = BASE / "references"
PARQUET_URL = "https://huggingface.co/api/datasets/google/fleurs/parquet/pt_br/test/0.parquet"
PARQUET = DS / "fleurs_ptbr_test.parquet"


def baixar() -> None:
    DS.mkdir(parents=True, exist_ok=True)
    CLIPS.mkdir(parents=True, exist_ok=True)
    if not PARQUET.exists():
        print(f"baixando {PARQUET_URL} ...")
        urllib.request.urlretrieve(PARQUET_URL, PARQUET)
    print(f"parquet: {PARQUET.stat().st_size/1e6:.1f} MB")


def duracao_wav(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True)
    return float(out.stdout.strip())


def montar(nome: str, clips: list[tuple[Path, str]]) -> None:
    lista = DS / f"lista-{nome}.txt"
    lista.write_text("".join(f"file '{p.resolve()}'\n" for p, _ in clips), encoding="utf-8")
    destino = AUDIO / f"dataset-{nome}.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
         "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(destino)], check=True)
    texto = " ".join(t.strip() for _, t in clips)
    (REFS / f"dataset-{nome}.txt").write_text(texto + "\n", encoding="utf-8")
    print(f"dataset-{nome}.wav: {duracao_wav(destino):.2f}s ({len(clips)} clipes)")


def main() -> None:
    baixar()
    tabela = pq.read_table(PARQUET)
    print("colunas:", tabela.column_names, "linhas:", tabela.num_rows)
    rows = tabela.to_pylist()

    selecionados: list[tuple[Path, str]] = []
    total = 0.0
    for i, row in enumerate(rows):
        if total >= 320:
            break
        audio = row["audio"]
        dados = audio["bytes"] if isinstance(audio, dict) else None
        if not dados:
            continue
        clip = CLIPS / f"clip_{i:04d}.wav"
        clip.write_bytes(dados)
        texto = (row.get("transcription") or "").strip()
        selecionados.append((clip, texto))
        total += duracao_wav(clip)
    print(f"selecionados: {len(selecionados)} clipes, {total:.1f}s")

    manifesto = DS / "manifest-clips.txt"
    manifesto.write_text("\n".join(f"{p.name}\t{duracao_wav(p):.2f}s\t{t}" for p, t in selecionados),
                         encoding="utf-8")

    def ate(alvo: float) -> list[tuple[Path, str]]:
        out, acc = [], 0.0
        for item in selecionados:
            out.append(item)
            acc += duracao_wav(item[0])
            if acc >= alvo:
                break
        return out

    montar("30s", ate(30))
    montar("60s", ate(60))
    montar("5min", ate(300))


if __name__ == "__main__":
    main()
