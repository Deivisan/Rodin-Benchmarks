# Preparação para benchmarks — binários pré-compilados (2026-12-07)

> **Status: PREPARADO. Nenhum benchmark foi executado nesta etapa.**
> Só download oficial + conferência de integridade (`sha256sum`, `file`) e um
> `--help` do `sherpa-onnx-offline` como teste de sanidade. Nenhuma inferência, nenhum modelo rodado.

## 1. Binários baixados (prontos em `tools/prebuilt/`, locais — fora do git)

| Artefato | Versão | Tamanho | SHA-256 |
|---|---|---|---|
| `sherpa-onnx-v2.0.3-linux-aarch64-shared-cpu.tar.bz2` | sherpa-onnx **v2.0.3** (2026-11-22) | 29.516.176 B | `c42748225180235bdd4ba10f8c4575b54beb8d5b26a5303bb3051026a0fe4e53` |
| `onnxruntime-linux-aarch64-1.32.0.tgz` | ONNX Runtime **1.32.0** | 11.167.120 B | `81a46251dd90da4122f4b9ceb4433f836fbc79ee1eddffca7c09033af81a1939` |

Extraídos para `tools/prebuilt/sherpa-onnx-v2.0.3-linux-aarch64-shared-cpu/` (binários
`sherpa-onnx-offline`, `sherpa-onnx-microphone`, `sherpa-onnx-offline-tts` etc. + libs)
e `tools/prebuilt/onnxruntime-linux-aarch64-1.32.0/lib/libonnxruntime.so.1.32.0`.
Ambos ELF ARM aarch64 conferidos com `file`; `sherpa-onnx-offline --help` → rc=0.

Reproduzir o download: [`baixar-prebuilt.sh`](baixar-prebuilt.sh) (verifica os hashes acima).
Os binários são ignorados pelo git (`.gitignore`) — ~145 MB extraídos não pertencem ao repo público;
este documento + o script são a forma versionada de obtê-los.

## 2. Binários que JÁ existiam no aparelho (pré-compilados locais)

| Binário | Caminho | Uso previsto |
|---|---|---|
| ORT + sherpa-onnx C API | `/opt/OpenBot/app/resources/voice/runtime/{libonnxruntime.so, libsherpa-onnx-c-api.so, sherpa-onnx.node}` (42 MB, aarch64) | runtime de voz do OpenBot; alternativa imediata de sherpa/ORT |
| VAD | `/opt/OpenBot/app/resources/voice/runtime/silero_vad_v5.onnx` (2,3 MB) | VAD p/ testes de streaming (incl. pipeline Nemotron) |
| llama.cpp b12977 | `~/.local/share/llama.cpp/b12977/llama-bench` (+ `libggml-vulkan.so`) | baseline LLM CPU/Vulkan |
| llama.cpp (build local) | `/root/llama.cpp/build/bin/llama-bench` | idem, build 230c2d5 |
| ncnn | `~/Projetos/android/bench/build/ncnn-native/benchmark/benchncnn{,_llm}` e `bench/bin/benchncnn_android` | Vulkan CNN/LLM |
| MNN | `~/Projetos/android/bench/build/mnn-clang/llm_bench` | LLM CPU |
| Probes NPU | `/home/deivi/ai/sdk/apuprobe/{enum,fc5_1,fc5_2,fc5_3,bench3}` (fontes em `apu-npu-investigation-2026-12-05/evidence/probes/`) | NNAPI/NPU |
| Modelos GGUF locais | `~/Projetos/localllm/models/qvac/BotPsy-0.8B-GGUFs/*.gguf` | LLM CPU (não-ASR) |

## 3. whisper.cpp — SEM binário pré-compilado oficial

Verificado em 2026-12-07: o release mais recente do `ggml-org/whisper.cpp` (v1.9.6)
publica **0 assets binários** (só código-fonte). Não há, portanto, binário oficial
pré-compilado p/ baixar. Opções futuras (não executadas): compilar do fonte no chroot
(CPU NEON e/ou Vulkan) ou usar binário de terceiros não-oficial (não recomendado sem auditoria).

## 4. O que NÃO foi baixado (modelos — só quando os benchmarks forem autorizados)

| Modelo | Tamanho | Destino/rua prevista |
|---|---|---|
| Nemotron 3.5 ASR PT-BR ONNX INT4 (`ottema/nemotron-3.5-asr-ptbr-onnx-int4`) | ~779 MB | rota WebGPU/Chrome ou ORT nativo |
| whisper.cpp `ggml-small-q8_0.bin` / `ggml-base-q8_0.bin` | ~264 MB / ~75 MB | requer build do whisper.cpp (§3) |
| Parakeet TDT v3 int8 p/ sherpa-onnx (`csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8`) | ~671 MB | `sherpa-onnx-offline` já disponível em §1 |
| Áudio de teste PT-BR (16 kHz mono) | a gerar/versionar | corpus único p/ RTF/WER comparável |

## 5. Próximos passos (quando autorizar os benchmarks)

1. Corpus PT-BR fixo + aparelho frio/sem apps em fundo (load < 2).
2. sherpa-onnx-offline (§1) + Parakeet int8 (§4): RTF/TTFT/RAM/térmica, 3 execuções, mediana.
3. Chrome/WebGPU: Nemotron INT4 (§4) no Space oficial; registrar se o adapter sobe no Mali-G720.
4. whisper.cpp: decidir build (§3) → CPU primeiro, Vulkan depois, mesmo corpus.
5. ORT nativo (§1): encoder do Nemotron isolado em CPU como fallback da rota WebGPU.

Detalhes e condições das medições anteriores: [`../hardware-audit-2026-12-07/RELATORIO-2026-12-07.md`](../hardware-audit-2026-12-07/RELATORIO-2026-12-07.md).
