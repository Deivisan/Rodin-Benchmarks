# Estudo de modelos + NPU (blobs OS4 / LiteRT MT6899) — 2026-12-10

> **Condições:** estudo **sem inferência** — aparelho quente, nenhum teste
> executado nesta data. Fontes: docs [`apu-npu-investigation-2026-12-05`](../apu-npu-investigation-2026-12-05/)
> e [`hardware-audit-2026-12-07`](../hardware-audit-2026-12-07/) (medições anteriores),
> cards/metadados do Hugging Face, device-tree oficial do crDroid e código/docs
> do LiteRT/NeuroPilot verificados em 2026-12-10.
>
> Convenção: **[MEDIDO]** = medido no rodin com log (sessões de dezembro) ·
> **[CARD]** = alegação de card/repo oficial do modelo · **[HIPÓTESE]** =
> extrapolação deste estudo · **[VERIFICADO]** = fonte primária conferida
> (código, CSV, header de blobs).

## Resumo executivo

1. Dos 13 modelos selecionados pelo usuário em 10/12, nenhum foi executado no rodin hoje. As estimativas de tok/s abaixo são **[HIPÓTESE]** ancoradas no baseline medido (llama.cpp Qwen3.5-0.8B Q4_K_M: **104,3 pp / 24,4 tg tok/s** [MEDIDO]) e em medições **[CARD]** em aparelhos comparáveis.
2. **O núcleo da NPU não mudou entre blobs HyperOS 3.0.x e 4.0.x** (mesmas libs principais, mesmo firmware `apusys`); a geração OS4 adiciona engines MVPU 3.x, serviço `neuronservice-V1` e adapters 9/10. Sem evidência de aumento de pico MDLA.
3. O **LiteRT Analytical (CompiledModel)** aceita **MT6899** no seu `supported_soc.csv` e no `compiler_plugin.cc` [VERIFICADO] — distinto da lista pública de marketing e da lista do **LiteRT-LM (LLM)**, que segue sem MT6899. Runtime no rodin: **[NÃO MEDIDO]**.
4. Para voz→texto na NPU, o formato correto continua: **`.tflite` full-integer int8, shapes fixas**. Nenhum modelo ASR público verificado (DocWolle, Arm) está nesse formato — todos são dynamic-range (ativações float) para CPU/XNNPACK.
5. Inventário local (strings, sem tocar no aparelho) das libs do backup de 06/12: `libneuron_runtime` **8.2.10**, `libneuron_adapter_mgvi` **8.2.6** [VERIFICADO localmente].

---

## 1. Modelos selecionados — vereditos e estimativas

Método da estimativa de decode: tok/s ≈ banda efetiva ÷ GB lidos por token.
Âncora no rodin: 24,4 tok/s × ~0,5 GB/token (Q4_K_M) ≈ 12 GB/s efetivos no
llama.cpp; LiteRT/XNNPACK em aparelhos comparáveis entrega ~20 GB/s.
Faixa adotada para CPU no rodin: **18–25 GB/s efetivos** (teto LPDDR5X-8533
64-bit ≈ 68 GB/s). Prefill usa âncoras dos cards (Pixel 8a/9, Galaxy S26, iPhone).

| Modelo / arquivo | Tam. | Backend viável no rodin | Decode est. | Veredito |
|---|---:|---|---:|---|
| KLM-1.6-Chat int8 (99M) | 111 MB | CPU | 70–100 tok/s | en-only, ctx 4096; referência Pixel 8a 66,6 tok/s [CARD]. GPU falha em Mali [CARD]. Curiosidade, não assistente PT-BR. |
| **Qwen3.5-0.8B `mixed48_h1024`** | 487 MB | CPU (GPU Mali incerta) | **35–50 tok/s** | Melhor custo/velocidade. Âncora Pixel 8a CPU 43–46 tok/s [CARD]; Pixel 9 GPU/Mali-G715 32,8 tok/s [CARD] — no G720 é hipótese. |
| Qwen3.5-0.8B `int8` / `-VL_int8` | 965 MB / 1,30 GB | CPU | 18–28 / 15–25 tok/s | Inferior ao mixed48; VL só se quiser visão. |
| **Gemma 4 E2B oficial** | 2,59 GB | CPU (GPU incerta) | **15–25 tok/s** | 2,3B efetivos (PLE), misto 2/4/8-bit, multimodal sob demanda. iPhone 17 Pro CPU 25,0 [CARD]. |
| **Qwen3.5-2B int8** (`-VL` 3,15 GB) | 2,12 GB | CPU | **9–15 tok/s** | Melhor qualidade/código no segmento. S26 CPU 22,9 [CARD]. GPU Mali: Pixel 8a OOM [CARD] — desconsiderar. |
| **Gemma 4 E4B oficial** | 3,66 GB | CPU | 7–12 tok/s | Qualidade máxima offline da lista. iPhone CPU 9,7 [CARD]. |
| Gemma3-1B-IT int4 genérico | 585 MB | CPU/GPU | 18–30 tok/s | Arquivos `mt6989/mt6991/mt6993` são de **outro SoC** — ignorar. |
| LFM3-1.7B mixed int4 (via Space) | 1,44 GB | CPU | 9–15 tok/s | PT incluído; Liquid não recomenda p/ coding/agente [CARD]. Space PAUSED é só probe x86. |
| soniqo Gemma4-E2B-LiteRT | 2,56 GB | CPU | 12–22 tok/s | Conversão de terceiro int4/fp32 do mesmo E2B — redundante vs oficial. |
| abdullahjamil42 Gemma4-E2B QAT q4_0 | 2,64 GB | CPU | 10–18 tok/s | Nicho TTFT curto; no Pi foi mais lento que o arquivo Google [CARD]. |
| DuoNeural Gemma4-Abliterated E2B/E4B | 2,56/4,12 GB | CPU | 12–20 / 6–11 tok/s | ctx 1024, downloads 0; proposta é abliteração, não perf. Tabela de perf do card é genérica [CARD]. |
| MediaTek-Research `Breeze2-3B-*-mobile-npu` | `.dla` 1,6–3,2 GB | — | — | Único LLM MTK real da lista, mas sem README/downloads, SoC-alvo não declarado e **sem runtime** junto. Não é plug-and-play. |

### ASR e OCR (métrica RTF / tempo por página)

- **Whisper large-v3-turbo int4** (`warlockzero/…`, `rudrakshrakeshzodage/…`): safetensors bitsandbytes NF4 (529 MB), exemplo CUDA — **incompatível com Android/Mali direto**. Alegações dos cards ("100% accuracy", WER 44–63%) não são confiáveis. Caminho real: whisper.cpp GGUF `large-v3-turbo-q5_0` (574 MB) ou CT2 int8. RTF no rodin: **[HIPÓTESE]** 0,2–0,5 na CPU. Referência **[MEDIDO]** deste repo: Parakeet PT-BR TDT int8 RTF 0,07–0,37 na CPU (`asr-benchmarks-2026-12-07`).
- **OvisOCR3 int8** (CPU only; arquivo `-gpu_snapdragon_s26` é Adreno-only): S26 10–13 s/página, Pixel 11 Pro 19–24 s [CARD] → **[HIPÓTESE]** rodin 14–22 s (parágrafo) / 18–30 s (página). Idiomas do card: en/zh — PT-BR precisa de teste.

---

## 2. NPU: o que continua valendo, o que mudou nos blobs, formato ASR

### 2.1 Medido anteriormente (não repetido hoje)

- GEMM int8 128×2048×2048 via NNAPI `mtk-mdla_shim`: **443 GOPS** (05/12) e mediana **647 GOPS** (07/12) vs CPU-ref 58→126 GOPS; IRQ `apu_ipi` +55/50 ops só nos shims MTK [MEDIDO]. Ver `06-benchmarks.md` e doc `08` da investigação.
- GEMV M=1 (decode): sem ganho sobre CPU — buffer comum/cópia (HAL sem DMA-BUF), overhead domina [MEDIDO].
- FP32 na MDLA: `compile_err=4`. INT4: sem tipo NNAPI. Dims dinâmicas: `compile_err=4`. FP16 NNAPI e `BATCH_MATMUL` NNAPI: **inconclusivos** (probe com bug/modelo rejeitado) [MEDIDO].

### 2.2 Blobs crDroid 13.2: OS3.0.304 → OS4.0.2

Verificado no device-tree oficial `android_device_xiaomi_rodin` [VERIFICADO]:

| | Geração OS3 (branch 16.0 / 13.0–13.1) | crDroid 13.2 (branch 17.0) |
|---|---|---|
| Fonte declarada | `OS3.0.304.0.WOJMIXM` (changelog 13.1; header da 16.0: `OS3.0.10.0.WOJMIXM`) | `rodin-user 17 CP2A.260605.016 OS4.0.2.0.XOJMIXM` |
| Entradas em `proprietary-files.txt` | 1.897 | 2.236 (+339) |
| Núcleo NPU | shim-service MTK, `libneuron_adapter_mgvi`, `libneuron_runtime(.8)`, APUWare AIDL V5/V1, manifests VINTF | **os mesmos nomes** |
| Adições OS4 | — | MVPU 3.0/3.1 (`engine_30/31`, `runtime_30`, `pattern_30/31`, `op30/31`, `cic/clc_30`) além dos `_25`; `libneuronusdk_adapter.9/.10`; `neuropilot.neuronservice-V1` + `libneuronservice_adapter`; `aiste-V1`; `libapu_mdw_ext`; `libneuron_sys_util`; `neuron_detection/tracking.mdla5_3` + cache `mdla5_5` |
| Remoções OS4 | — | HIDL `@1.0` (`apusys/utils/xrp`) — AIDL-only |
| Firmware | `apusys.img`, `mvpu_algo.img` (AB) | os mesmos |

HyperOS 4 stock pro rodin [CARD/VERIFICADO via trackers de firmware]: OS4.0.2.0.XOJMIXM Global (pilot), OS4.0.1.0.XOJEUXM EEA (stable), OS4.0.5.0.XOJCNXM China (stable) — Android 17. O aparelho deste estudo permanece em OS3.0.302 (Android 16).

> Nota: o display id da auditoria de 07/12 (`CP2A.260605.016`) coincide com o build id da OS4.0.2 — **[HIPÓTESE]** a sessão de 07/12 já rodava a geração 13.2/OS4-blobs (kernel EronXCore), mantendo a partição vendor anterior (fingerprint `OS3.0.300.0.WOJEUXM`).

### 2.3 NeuroPilot recente e o MT6899

- **LiteRT NeuroPilot Accelerator** (anúncio Google+MediaTek, dez/2025) [VERIFICADO]: `CompiledModel` AOT + on-device, zero-copy `AHardwareBuffer`, sucessor do delegate TFLite antigo. Plugin seleciona **SDK v7/v8/v9**, modos `LowPower/FastSingleAnswer/SustainedSpeed/TurboBoost`.
- `supported_soc.csv` do LiteRT [VERIFICADO]: **`MT6899` listado (v8 recomendado; v8/v9 compatíveis)**; `compiler_plugin.cc` também lista `{"mt6899","mt6899"}`. A lista pública (devsite) omite o Dimensity 8400 — o CSV do código prevalece para o compilador.
- **Distinção importante**: isso vale pro caminho **analytical/CompiledModel**. O **LiteRT-LM (LLM)** continua listando só MT6989 (9300) e MT6991 (9400) para NPU — sem MT6899.
- Ops do plugin (lista estática aberta): `FullyConnected`, `BatchMatmul`, `Conv2d`, `DepthwiseConv2d`, `TransposeConv`, `Softmax`, `Mean`, `Gelu`, pools/resize/elementares. **Sem LSTM/RNN** na lista.
- **NeuroPilot Express SDK público**: versão mais recente publicada é **8.0.8 build20250925** (`mtk_neuron 8.2.23`, `mtk_converter 8.13.0`) — a mesma já investigada em dez/05. Bundles NP8 (8.0.11) são direct-customer/NDA.

### 2.4 Formato correto para voz→texto na MDLA + candidatos verificados

Requisito (deriva do medido em §2.1): **`.tflite` full-integer int8** (pesos per-channel int8, ativações int8 em todos os tensores, biases int32), **shapes 100% fixas** (mel `[1,80,3000]` fixo é ok; cache de decoder com máximo fixo é ok), sem `SELECT_TF_OPS`, loop de decode no app (assinaturas `encode`/`decode` separadas).

| Candidato | Formato | Resultado da verificação |
|---|---|---|
| DocWolle `whisper_tflite_models` (incl. `whisper-base.pt.tflite` 78 MB) | `.tflite` | Script usa só `Optimize.DEFAULT` (dynamic-range, ativações float) + `SELECT_TF_OPS` + `generate()` único → CPU/XNNPACK. Não delega MDLA. |
| Arm `whisper-base-int8-litert` (77 MB) | `.tflite` "INT8 PTQ-dynamic" | Assinaturas encode/decode e shapes fixas boas, mas ativações **float32 entre kernels**; backend medido: XNNPACK/KleidiAI CPU (SME2). Prompt do exemplo fixa `<\|en\|>`. Base pra **re-exportar** full-int8, não pronto p/ NPU. |
| Vosk / sherpa-onnx (Parakeet/Nemotron) | Kaldi/ONNX | Runtime próprio/ORT; INT4 `MatMulNBits` sem tipo NNAPI. Não é grafo delegável à MDLA. |

**Conclusão:** nenhum modelo ASR público verificado roda 100% na MDLA do MT6899 hoje. Arquitetura viável: **encoder full-int8 estático no delegate + decoder/tokenizer na CPU** (encoder = regime M grande favorável; decode M=1 medido sem ganho).

### 2.5 Caminhos de acesso (resumo)

1. **NNAPI pública (NDK)**, forçando `mtk-mdla_shim` — provado no rodin (probes `enum`/`fc5`).
2. **LiteRT `CompiledModel` (plugin MediaTek)** — alvo `mt6899` aceito pelo compilador aberto; runtime no rodin **[NÃO MEDIDO]**.
3. **NeuroPilot offline** (`.tflite` → `.dla` p/ `mt6899`: `edpa1.2/mdla5.3/mvpu2.5`) — preset existe no compilador; Neuron Runtime é restrito à partição vendor para apps de terceiros; compilador x86-64 não executado na investigação de dez/05.

Armadilha permanente: `mtk-neuron_shim` (agregador) aceita tudo com fallback GPU/CPU — prova de NPU exige `mtk-mdla_shim` + Δ`apu_ipi`.

---

## 3. Mapa open-source × fechado

| Camada | Status |
|---|---|
| LiteRT runtime + plugin MediaTek (`compiler/`, `dispatch/`, `supported_soc.csv`) | ✅ Aberto (google-ai-edge/LiteRT) |
| `litert-torch` (conversor) | ✅ Aberto |
| ExecuTorch backend MediaTek (`pytorch/executorch/backends/mediatek`) | ✅ Aberto — suporte oficial só D9300/D9400 |
| NNAPI (NDK), probes próprios | ✅ Público |
| Device trees crDroid/Lineage, kernel (GPL) | ✅ Aberto |
| NeuroPilot Express SDK 8.0.8 | ⚠️ Download gratuito, **binários fechados**, licença restritiva (sem redistribuição standalone, sem RE) |
| NP8 All-In-One / `ncc-tflite` completo | 🔒 NDA / direct-customer |
| Blobs vendor + firmware `apusys`/`mvpu_algo` | 🔒 Fechados — este repo guarda só hashes/notas |

## 4. Engenharia reversa local (escopo pessoal, sem inferência)

Escopo adotado em 10/12 pelo usuário: análise **local, neste dispositivo/backup, sem publicar binários**. Inventário feito por `strings` sobre as cópias locais do backup de 06/12 (cache do host, aparelho não tocado):

| Lib (backup 06/12) | Achado |
|---|---|
| `libneuron_runtime.so` | `Version: 8.2.10` |
| `libneuron_adapter_mgvi.so` | `Version: 8.2.6`; config interna `--arch=mdla5.3 --l1-size-kb=3072 --num-mdla=2 --opt-bw --fc-to-conv` |
| `libneuron_graph_delegate.mtk.so` | depende de `libneuronusdk_adapter.mtk.so` |

Regras mantidas (segurança): nada de ioctl/fuzz em `/dev/apusys*`; nada de bypass de assinatura/verified boot p/ firmware custom; nada sai do repo além de hash/nota (política já existente em `drivers-backup-manifest/`). Alvos úteis seguintes: mapa de versões OS3→OS4 por símbolos/versões nas cópias locais; inspeção de um `.dla` **gerado por nós** a partir de um `.tflite` nosso.

## 5. Projetos onde a NPU é utilizável

Desenho exigido pelo perfil medido: **int8 full, shapes fixas, lote/sequência grande (M≫1)**.

1. **ASR em lote**: encoder Whisper/Conformer isolado em `.tflite` full-int8 (30 s fixo) no delegate; decoder na CPU.
2. **VAD / wake-word / eventos de áudio**: DS-CNN int8, janela fixa 1–2 s.
3. **Embeddings em lote offline**: modelo embedding int8, sequência fixa (ex.: 128 tokens), busca semântica local.
4. **Tags/classificação de imagens em lote**: int8 clássico NNAPI, pastas inteiras processadas em batch.
5. **Blocos de visão int8** (encoder de OCR/VL) híbridos com restante em CPU/GPU.

Evitar por desenho: LLM token-a-token, decoder RNN/LSTM, grafo dinâmico, float/INT4 via NNAPI.

## 6. O que este estudo altera nos docs anteriores

- Doc `05` (LiteRT-LM/ExecuTorch sem MT6899): **continua válido para LLM**. Novo: o caminho **analytical do LiteRT aceita MT6899 no compilador** (§2.3) — runtime ainda não provado.
- Doc `04` ("sem modelo público p/ MT6899"): refinado — existe **alvo de compilação** `mt6899`, não modelo pronto.
- `BATCH_MATMUL`: probe NNAPI de dez/05 inconclusivo; a lista estática do **plugin LiteRT inclui** `BatchMatmul` — são afirmações de camadas diferentes; nenhuma é medição no device.
- Nenhum número novo entra na tabela de "resultados principais" do README: **nenhuma medição nova foi feita em 10/12**.

## 7. Próximos experimentos (quando o aparelho estiver frio)

Ordem leve→pesada, sem estresse:

1. **[Host]** Compilar um `.tflite` int8 mínimo visando `mt6899` (plugin LiteRT AOT ou `--check-target-only` do Express) e inspecionar o plano de execução/partição.
2. **[Host]** Inspecionar o `.dla` gerado por nós (seções/strings) — RE de artefato próprio.
3. **[Device, leve]** Rodar o probe `enum` no estado atual (estoque vs crDroid) p/ registrar devices/versões do HAL na ROM vigente.
4. **[Device, leve]** Uma execução única do bloco que o passo 1 aprovou, forçando `mtk-mdla_shim`, conferindo Δ`apu_ipi` e corretude vs CPU.
5. **[Device]** Encaixar o encoder fatiado (ASR) ou bloco de embeddings e medir RTF/latência com ele frio, 3 repetições.
6. Itens antigos que seguem abertos (doc `08` §6): probe NNAPI FP16 corrigido, `BATCH_MATMUL` via `.tflite` real, APK sandboxed, rebuild MNN, destravar LLM Vulkan.

## Fontes

- Medições locais: `apu-npu-investigation-2026-12-05/` (docs 01–08), `hardware-audit-2026-12-07/RELATORIO-2026-12-07.md`, `asr-benchmarks-2026-12-07/STATUS-PARCIAL.md`
- HF (metadados/cards, 10/12): modelos listados em §1; `DocWolle/whisper_tflite_models`, `Arm/whisper-base-int8-litert`, `MediaTek-Research/*mobile-npu*`
- crDroid: `crDroidAndroid-17.0-20261206-rodin-v13.2.zip` (OTA); `android_device_xiaomi_rodin` branches `16.0`/`17.0` (`proprietary-files.txt`, `proprietary-firmware.txt`)
- LiteRT: `litert/vendors/mediatek/supported_soc.csv`, `compiler/compiler_plugin.cc` (`kSupportedOps`, lista de SoCs), `compiler/MediaTek_Neuro_Compiler.md`; anúncio LiteRT NeuroPilot Accelerator (Google Developers Blog, 08/12/2025) e blog MediaTek (15/12/2025)
- NeuroPilot Express SDK 8.0.8 (build20250925) — página pública de downloads; ExecuTorch `backends/mediatek/README.md`
- HyperOS 4 p/ rodin: trackers de firmware (OS4.0.1.0.XOJEUXM EEA, OS4.0.2.0.XOJMIXM Global pilot, OS4.0.5.0.XOJCNXM China)
- Inventário local de versões: `strings` sobre cópias do backup `drivers-backup-manifest/` (host, 10/12)
