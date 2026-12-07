# Corpus de áudio — Rodin ASR Lab

Mesmos arquivos para todos os motores. Tudo **mono, PCM WAV, 16 kHz, 16-bit**
(verificado com `ffprobe`).

## Corpus A — voz gerada (TTS neural)

Gerado com **edge-tts** (vozes pt-BR-FranciscaNeural e pt-BR-AntonioNeural),
script `scripts/gerar_corpus.py`. **Sintético**: não é fala humana espontânea —
serve para RTF/TTFT e comparação relativa entre motores; o WER tende a ser
otimista vs. voz humana real. Arquivos do TTS em `audio/_tmp/` (clipes-base).

| Arquivo | Duração real | Conteúdo |
|---|---|---|
| `tts-10s.wav` | 12,91 s | frase técnica curta |
| `tts-30s.wav` | 21,60 s | ditado no teclado (Antônio) |
| `tts-60s.wav` | 43,97 s | narrativa do projeto (Francisca) |
| `tts-technical.wav` | 50,71 s | termos: Android, Arch Linux, Rust, Bun, OpenCode, Vulkan, WebGPU, NNAPI, MediaTek, Dimensity, Mali-G720, ONNX Runtime, FastConformer, RNNT, INT4, INT8, KernelSU, Tailscale |
| `tts-spontaneous.wav` | 44,02 s | fala espontânea com hesitações/autocorreções (roteirizada) |
| `tts-noisy.wav` | 21,60 s | base `tts-30s` + ruído rosa moderado (ffmpeg `anoisesrc`+`amix`) |
| `tts-long-162s.wav` | 162,02 s | technical + spontaneous + long_a concatenados |
| `tts-long-299s.wav` | 298,63 s | technical + spontaneous + long_a + long_b + long_c |

Referências exatas em `references/tts-*.txt` (texto-fonte do TTS; concatenados =
concatenação dos textos na mesma ordem).

## Corpus B — dataset real (pessoas falando)

**FLEURS** (Google, CC-BY-4.0), config `pt_br`, split `test` — 919 clipes de
falantes reais no parquet público. Script `scripts/baixar_dataset_fleurs.py`
(baixa o parquet via datasets-server da HF, seleciona os primeiros clipes e
concatena). Parquet e clipes individuais em `audio/_dataset/` (não versionado).

| Arquivo | Duração real | Clipes concatenados |
|---|---|---|
| `dataset-30s.wav` | 31,38 s | 2 |
| `dataset-60s.wav` | 63,18 s | 5 |
| `dataset-5min.wav` | 300,30 s | 22 |

Referências: campo `transcription` do FLEURS (minúsculas, sem pontuação) em
`references/dataset-*.txt`; manifesto por clipe em `audio/_dataset/manifest-clips.txt`.
Nota: cada clipe é um **falante diferente** lendo uma frase — o arquivo
concatenado mistura vozes, o que é válido para batch/RTF, mas não simula um
único falante contínuo.

## Limitações do corpus

- Não há áudio de **fala espontânea humana real** com referência manual própria
  (o `tts-spontaneous` é roteirizado e sintetizado).
- Para WER absoluto em condições de uso (teclado), gravar voz real do usuário
  com transcrição manual e adicionar como Corpus C.
