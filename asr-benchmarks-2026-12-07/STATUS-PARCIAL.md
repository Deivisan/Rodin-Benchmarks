# Rodin ASR Lab — status parcial (2026-12-07)

Sessão **interrompida pelo usuário** após pico térmico (big core a 93 °C no
Parakeet all-core; aparelho reiniciou). Os resultados abaixo já estão salvos
e versionados; o restante será executado quando o aparelho estiver frio.

## Já medido

| Motor | Backend | Resultado |
|---|---|---|
| **Nemotron 3.5 ASR PT-BR INT4** (Ottema, `lang_id=12`) | WebGPU/Mali-G720 via Chrome 158 (harness sobre o runtime `khawjaahmad/nemotron-asr-webgpu`, somente `CONFIG.BASE` alterado) | Adapter ARM gen-5 ✅; `encoderEP=webgpu` ✅; dataset-30s (31,4 s): **28,4–33,0 s** em 3 rodadas (RTF 0,91–1,05), TTFT 1,3–1,4 s; dataset-60s: 61,6 s e 69,6 s válidas (RTF ~0,97–1,10), 1 rodada invalidada por background do Chrome (143,6 s); **WER 0,183/0,184** nos dois arquivos |
| **Parakeet TDT v3 PT-BR INT8** (alefiury, onnx-asr 0.12.0 + ORT 1.32.0) | CPU ARM64 (todos os núcleos) | Arquivos curtos: **RTF 0,068–0,093** (dataset-30s 2,2–2,5 s; 60s 5,0–5,6 s); 5 min: RTF 0,13–0,37 (degrada sob térmico e com o tamanho); tts-noisy **RTF ~0,44–0,52** com WER baixo (0,017) — ruído deixa o decoder muito mais lento neste runtime; pico de RAM do processo 1,6–2,8 GB (curtos) até ~7,2 GB acumulado (longos, mesma sessão) |

WER (normalizado: minúsculas, sem pontuação) por arquivo — Parakeet:
dataset-30s 0,300 · dataset-60s 0,104 · dataset-5min 0,315 · tts-30s 0,017 ·
tts-technical 0,186 · tts-spontaneous 0,000 · tts-noisy 0,017 · tts-long-299s 0,037.
Nemotron: dataset-30s/60s ≈ 0,18. Detalhe por rodada em `results/quality-results.csv`
(atenção: o CSV inclui as repetições refeitas em processo novo — duplicidades
são as mesmas hipóteses determinísticas; o relatório final deduplica).

## Pendente (não executado)

- Nemotron: arquivos TTS, modo streaming (medição de TTFT/latência incremental), 5 min
- Parakeet com VAD em áudio longo; threads fixas (sess_options)
- whisper.cpp CPU (build ainda não compilada; modelos base/small Q8 baixados
  localmente) e build Vulkan
- Groq no mesmo corpus; gráficos; relatório final consolidado

## Artefatos

- `results/parakeet-int8-runs.jsonl` — todas as rodadas do Parakeet (com térmicas)
- `results/quality-results.csv` — WER/CER por rodada
- `raw-logs/nemotron-webgpu-events.jsonl` — eventos do harness WebGPU (probe, init, runs)
- `raw-logs/fase1-*.txt`, `parakeet-matrix*.txt` — logs de ambiente/corpus/matrizes
- `scripts/` — gerar_corpus.py (TTS), baixar_dataset_fleurs.py, bench_parakeet.py,
  bench-nemotron.html + serve_bench.py (WebGPU), wer.py
- `DEVICE-ENVIRONMENT.md`, `AUDIO-CORPUS.md` — condições e corpus

Áudios (WAV/parquet FLEURS) **não** são versionados (`.gitignore`): regeneráveis
pelos scripts em `scripts/`. Condições de medição: load de fundo ~15–20 (apps do
usuário, nada encerrado), zRAM ligada, tela desbloqueada nos blocos WebGPU.
