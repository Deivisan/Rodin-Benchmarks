# Auditoria de Hardware e Benchmarks de IA — POCO X7 Pro (rodin)

**Data:** 2026-12-07 · **Modo:** somente leitura + execução de probes/binários já existentes
(nenhuma partição, driver, kernel ou SELinux alterado; nenhum modelo baixado)
**Evidências brutas:** `docs/auditoria-hardware-2026-12-07/evidence-*.txt` (8 arquivos)
**Baseline anterior:** `apu-investigation/01..08` (2026-12-05) + `drivers/backup-apu-npu-vulkan-2026-12-06/`

> Convenção: **[MEDIDO]** = medido nesta auditoria ou na investigação anterior com log ·
> **[CARD]** = alegação do card/repo do modelo (não medido aqui) · **[HIPÓTESE]** = não comprovado ·
> **NÃO MEDIDO** = explicitamente não executado, com o impedimento.

## Decisões tomadas nesta sessão (rulings)

1. **Não baixar o Nemotron ONNX INT4 (779 MB) nem instalar ORT/whisper.cpp agora** —
   porque não há áudio PT-BR de teste local, nenhum binário ASR local, a carga de fundo era
   ~15 e a térmica chegou a 80 °C durante o ncnn. Um RTF medido assim não serviria de referência.
   Custo se a decisão estiver errada: perdemos o RTF real de ASR nesta sessão (fica como próximo
   experimento, seção J). O download em si seria viável (416 GB livres).
2. **Reexecutar apenas probes já compilados** (`enum`, `fc5_*`, `benchncnn` nativo) em vez de
   compilar/buildar novos — reversível, rápido e comparável com 05/12.
3. **Não promover os tempos do ncnn de hoje a “prova Vulkan”** — o log de hoje não capturou o
   banner do device; a prova Vulkan continua sendo o registro de 05/12 (doc `08`, §3.2),
   e a reexecução de hoje é corroboração parcial (rc=0, suíte completa).

---

## A. Resumo executivo

O que o dispositivo **realmente** consegue executar hoje, com evidência:

| Capacidade | Estado | Evidência |
|---|---|---|
| CPU 8× Cortex-A725 (SVE2, i8mm, bf16) | ✅ operante | `lscpu`/cpufreq medidos (§B) |
| LLM GGUF na CPU (llama.cpp) | ✅ **24,4 tok/s decode** (0,8B Q4_K_M, medido 05/12) | `apu-investigation/06` |
| GPU Mali-G720 via Vulkan (CNN ncnn) | ✅ funciona | 05/12: device + coop-matrix logados; 07/12: suíte rc=0 |
| GPU via Vulkan p/ LLM (ncnn) | ❌ trava (`futex_wait`) | 05/12, doc `08` §3.3 |
| OpenCL | ⚠️ loader presente; uso real só visto dentro do HAL Neuron (fallback) | §B/§G |
| WebGPU (Chrome/WebView) | ❓ **não provado** no Mali-G720 deste aparelho | Chrome 158/WebView 160 presentes; adapter não testado |
| NPU/APU via NNAPI (GEMM int8) | ✅ **real, correta e acelerada** (mediana 647 GOPS vs 126 GOPS CPU-ref em 07/12, sob carga) | §D, IRQ `apu_ipi` externo |
| NPU p/ FP32 / dims dinâmicas / INT4 | ❌ não suportado via NNAPI | 05/12, docs `03`/`06` |
| LLM na NPU | ❌ sem runtime/backend p/ MT6899 | doc `05` |
| ASR local (qualquer motor) | ❓ **não executado** — sem binário, sem modelo, sem áudio de teste no aparelho | §D |
| RAM p/ modelo ~779 MB (Nemotron INT4) | ⚠️ espaço há (416 GB), RAM disponível no momento da auditoria era ~3,1 GiB com apps em fundo | §B |

**Conclusão curta:** CPU e GPU-Vulkan têm caminho utilizável hoje; a NPU é acessível e acelera
GEMM int8 de verdade, mas não há caminho comprovado de ASR/LLM nela. Para ASR PT-BR rápido, o
candidato de maior potencial é o **Nemotron INT4 via WebGPU no Chrome** (se o WebGPU do
Mali-G720 funcionar — não provado aqui), seguido de **whisper.cpp CPU** como baseline nativo
prático. Nenhum dos dois tem RTF medido neste aparelho ainda.

---

## B. Inventário técnico (medido em 2026-12-07)

Evidência: `evidence-inventory-2026-12-07.txt`, `evidence-gpu-npu-2026-12-07.txt`.

### Sistema

| Item | Valor medido | Fonte |
|---|---|---|
| Modelo | `2412DPC0AI` / `rodin` (`ro.product.name=rodin_in`) | getprop |
| SoC | MT6899 (MediaTek) | `ro.soc.model` |
| Android | 17 (SDK 37), `arm64-v8a` apenas | getprop |
| Build display | `CP2A.260605.016 release-keys` | getprop |
| Fingerprint | `POCO/rodin_global/rodin:15/AP3A.240905.015.A2/OS3.0.304.0.WOJMIXM:user/release-keys` | getprop |
| Kernel | `6.6.163-EronXCore-OSS-Kernel` aarch64 (**≠** 6.6.144 da investigação de 05/12) | uname |
| Página | 4 KB | `getconf PAGE_SIZE` |
| SELinux | **Permissive** (`enforce=0`) ⚠️ diverge dos docs antigos (Enforcing) | `/sys/fs/selinux/enforce` |
| Root | KernelSU, shell `uid=0`, contexto `u:r:ksu:s0` | id/attr |
| Boot | `verifiedbootstate=green`, `flash.locked=1`, vbmeta locked | getprop |
| Ambiente | chroot Arch Linux ARM real (não proot/Termux), `/mnt/data-android` rw | access-check |

> ⚠️ As props são de ROM customizada (fingerprint HyperOS, display de AOSP) — trate
> `ro.build.*` como reportado pela ROM, não como prova de ROM stock.

### CPU

| Cluster | Cores | Freq. min–máx medida | Governador |
|---|---|---|---|
| little (cpu0–3) | 4× Cortex-A725 | 300 MHz – 2,1 GHz | `schedutil` (driver `mtk-cpufreq-hw`) |
| medium (cpu4–6) | 3× Cortex-A725 | 400 MHz – 3,0 GHz | idem |
| big (cpu7) | 1× Cortex-A725 | 1,0 GHz – 3,25 GHz | idem |

- 8/8 cores online. `lscpu`: max 3250 MHz.
- **Flags relevantes:** `fp asimd fphp asimddp` (dotprod) `sve sve2 svebf16 svei8mm bf16 i8mm sha512 sm3 sm4` …
  Ou seja: NEON pleno + SVE2 + BF16 + dotprod — hardware apto p/ kernels GGUF/ONNX CPU modernos.
- Térmica (idle, início da auditoria): big core ~56 °C, GPU ~50 °C, SoC ~49–54 °C.
  **Sob os benchmarks curtos desta sessão:** big core 56 → 65 → 73 → **80 °C** (após ncnn),
  voltando a 44,6 °C minutos depois. Cooling device de GPU em `cur_state=0` (sem throttle ativo no snapshot).
- ⚠️ Carga de fundo durante toda a auditoria: **load average ~15** (ChatGPT, surfaceflinger,
  launcher, Termux etc. consumindo CPU). Todo número novo desta sessão está contaminado por isso.

### GPU

| Item | Medido |
|---|---|
| Device | Mali-G720 MC7 (log do HAL em 05/12; devfreq `13000000.mali`) |
| Driver kernel | `mali_kbase_mt6899_r49` (2,4 MB, 95 refs), `mali_mgm/prot_alloc`, `ged`, `mtk_gpufreq_mt6899` |
| Nó | `/dev/mali0` (`crw-rw-rw-`, alarm:1003) |
| Devfreq | 26 MHz – 1,3 GHz (41 degraus), governador `simple_ondemand`; governadores disponíveis incluem `performance`, `powersave`, `userspace` |
| Vulkan | `ro.hardware.vulkan=mali`; ICD `/vendor/lib64/hw/mt6899/vulkan.mali.so` (131 KB, shim p/ driver no `libGLES_mali.so` 50 MB) — **sem `vulkaninfo` instalado p/ enumerar API/extensions** |
| OpenGL ES | `ro.opengles.version=196610` (= GLES 3.2) |
| OpenCL | `/vendor/lib64/libOpenCL.so` (147 KB) presente; uso comprovado só dentro do HAL Neuron (`OPENCL_ICD_LOADER`, `CmdL … Mali-G720`) em 05/12. **Nenhum `clinfo` no aparelho.** |
| WebGPU | Não enumerado (nenhuma ferramenta de adapter instalada/executada) |

Nível de API Vulkan e lista de extensões: **NÃO MEDIDO aqui** (faltou `vulkaninfo`/probe VK;
o ncnn logou “cooperative matrix disponível” em 05/12).

### Memória

| Item | Medido |
|---|---|
| RAM total visível | `MemTotal 11137144 kB` ≈ **10,6 GiB** (12 GB comerciais; resto é reservado/IME) |
| Disponível no momento | `MemAvailable ≈ 3,1–3,3 GiB`, usada 7,5 GiB (apps em fundo) |
| Swap/zRAM | 12 GiB (`SwapTotal 12582908 kB`), algoritmo ativo `lz4`, ~3,2 GiB em uso |
| Limite Java por app | `heapgrowthlimit=256m`, `heapsize=512m` (não vale p/ processo nativo do chroot) |
| GPU/shared | Mali usa a mesma RAM (sem partição dedicada reportada) |

### Armazenamento

480 GB, **416 GB livres** (64 GB usados). Espaço não é obstáculo p/ modelo de 779 MB.

---

## C. Benchmarks anteriores recuperados (preservados, com proveniência)

Fonte principal: `apu-investigation/` (2026-12-05, kernel 6.6.144) + backup `drivers/…-2026-12-06/`.
**Legado ≠ rodin:** `memory/2026-03-14.md` (Vulkan falho, Adreno 619) e `drivers/mesa/`
(Mesa/Turnip) são do **POCO X5 5G (moonstone)** — não valem p/ o Mali-G720. faster-whisper
histórico (`memory/2026-03-16.md`, `skills/_archive/audio-transcriber/`) também é da era X5.

| # | Teste (anterior) | Resultado MEDIDO | Onde |
|---|---|---|---|
| 1 | NNAPI enum | 4 devices: `mtk-dsp/mdla/neuron_shim` (ACCELERATOR) + `nnapi-reference`; HAL 8.2.6, featureLevel 8 | `03`, `evidence/nnapi-devices.txt` |
| 2 | NNAPI FC int8 128×2048×2048 | mdla **2,42 ms (~443 GOPS)**, neuron 3,94 ms, ref CPU 18,28 ms; `apu_ipi` +55/50 ops só nos shims MTK; saída correta | `03`/`06` |
| 3 | NNAPI FC int8 M=1 (GEMV) | sem ganho consistente (memory-bound + cópia; HAL sem DMA-BUF por negação SELinux) | `06`/`07` |
| 4 | NNAPI FP32 na MDLA | ❌ `compile_err=4` (BAD_DATA); no agregador cai p/ GPU/CPU OpenCL | `03` |
| 5 | NNAPI FP16 | ❓ probe com bug de tipo — **inconclusivo** | `03` |
| 6 | NNAPI dims dinâmicas | ❌ `compile_err=4` nos shims MTK | `03` |
| 7 | NNAPI BATCH_MATMUL / SELECT | ❓ modelo de probe rejeitado — inconclusivo | `03` |
| 8 | NNAPI cadeia FC+ADD+SOFTMAX fp32 | só agregador/ref; MDLA falha | `03` |
| 9 | llama.cpp CPU Qwen3.5-0.8B Q4_K_M, 8 th | **pp64 104,3 tok/s · tg32 24,4 tok/s** | `05`/`06` |
| 10 | MNN CPU Qwen3-0.6B | pp64 53,7 · tg32 12,0 tok/s; com `-pg`: 141,1 / 17,8 tok/s (abaixo do llama.cpp neste build) | `08` §2 |
| 11 | ncnn Vulkan **CNN** (Mali) | ✅ squeezenet 19,1 ms, mobilenet 30,2 ms, googlenet 41,9 ms (1 loop) | `08` §3.2 |
| 12 | ncnn Vulkan **LLM** qwen3_0.6b | ❌ trava em `futex_wait` (>5 min), mesmo sem coop-matrix/FP16 | `08` §3.3 |
| 13 | ncnn CPU LLM sintético | prefill 17,8 / decode **0,18 tok/s** — caminho inutilizável nesta versão (pesos zeros) | `08` §3.1 |
| 14 | NNAPI CONV_2D int8 (probe novo) | ❓ compila, mas saída zerada e `apu_ipi` Δ0 — probe com padding/shape errado, **sem conclusão** | `08` §4 |

Nenhum benchmark anterior de **ASR** (whisper/sherpa/Nemotron) neste aparelho foi encontrado:
só scripts Python arquivados da era X5 (`DeiviHome/archive/testes/whisper-benchmark*.py`,
sem resultados do rodin) e licenças de sherpa-onnx/whisper dentro de `openbot-0850/build/`
(sem binário/modelo executável). Um pacote `app.whisperian.client` (v0.30.2) está instalado,
mas sua natureza/capacidade de ASR **não foi verificada** nesta auditoria.

---

## D. Novos benchmarks (2026-12-07)

**Condições (ruins, declaradas):** load ~15 constante, apps Android em fundo, térmica subindo
56→80 °C ao longo dos testes, kernel 6.6.163 (≠ 6.6.144 de 05/12), SELinux Permissive.
Trate os números abaixo como **reverificação de funcionamento**, não como benchmark de laboratório.

### D.1 NNAPI/NPU — reexecução dos probes de 05/12 ✅

Binários existentes: `/home/deivi/ai/sdk/apuprobe/{enum,fc5_1,fc5_2,fc5_3}` (ELF Android,
interpreter `/system/bin/linker64`). Modelo: FC int8 per-tensor, M=128, K=N=2048, 50 iterações,
correção conferida (`out8[0]=255` = esperado nos 3 devices, nas 3 rodadas).

| Rodada | mdla_shim µs/op (GOPS) | nnapi-reference µs/op (GOPS) |
|---:|---:|---:|
| 1 | 1549 (693) | 8753 (122) |
| 2 | 1659 (647) | 8466 (126) |
| 3 | 2163 (496) | 5772 (186) |
| **Mediana** | **1659 µs/op ≈ 647 GOPS** | **8466 µs/op ≈ 126 GOPS** |

- Razão mediana mdla/ref ≈ **5,1×** nesta sessão (sob carga). Em 05/12 foi 7,5–13,6×.
- `mtk-neuron_shim` (rodada única): 1615 µs/op ≈ 664 GOPS.
- **Prova de hardware (contador externo):** `apu_ipi` (GICv3 323) foi de 36 → 147 após
  mdla+neuron (100 ops) e 149 → 205 após mais 50 ops da MDLA (**+56**). O probe reporta
  `apu_ipi=0` internamente (parser dele lê errado neste kernel) — vale o contador externo.
- Enumeração reconfirmada: mesmos 4 devices, HAL 8.2.6, featureLevel 1000008.
- Log: `evidence-nnapi-rerun-2026-12-07.txt`.

### D.2 Vulkan/ncnn — reexecução da suíte CNN ⚠️ parcial

Binário: `~/Projetos/android/bench/build/ncnn-native/benchmark/benchncnn 1 4 0 0 0`
(1 loop, 4 threads, GPU 0), rc=0, suíte inteira concluiu. Exemplos:
squeezenet 3,92 ms · mobilenet 5,46 ms · googlenet 12,92 ms · resnet50 26,48 ms ·
vision_transformer 184,90 ms. Log completo: `evidence-vulkan-ncnn-2026-12-07.txt`.

⚠️ **Ressalvas:** (1) tempos ~3–5× menores que os de 05/12 **sem explicação comprovada**
(hipóteses: DVFS/governador, kernel novo, SELinux permissive, cache de shaders — nenhuma
provada); (2) o log de hoje não traz o banner `[0 Mali-G720 MC7]` que o de 05/12 traz.
Logo: **a prova de Vulkan funcional continua sendo 05/12 (§C.11)**; hoje só corroboramos
que a suíte roda de ponta a ponta neste kernel. A térmica bateu 80 °C no big core — testes encerrados.

### D.3 Benchmarks de ASR — NÃO EXECUTADOS

| Métrica pedida | Estado |
|---|---|
| RTF / TTFT / latência final / throughput (qualquer motor) | **NÃO MEDIDO** |
| RAM/CPU/GPU/temperatura/consumo durante ASR | **NÃO MEDIDO** |
| WER local PT-BR | **NÃO MEDIDO** |

**Impedimentos exatos (todos verificados):**
1. Nenhum binário ASR no aparelho: `whisper-cli`, `sherpa-onnx` ausentes; `python3 -c "import onnxruntime"` → `ModuleNotFoundError`; idem `whisper`.
2. Nenhum modelo ASR local (busca por `*.onnx`, `*.gguf` de ASR, `*nemotron*`, `*sherpa*` — só LLMs GGUF e probes).
3. Nenhum arquivo de áudio (`*.wav/*.mp3/*.flac/*.ogg`) nos projetos auditados.
4. Condições ambientais ruins p/ benchmark válido: load ~15, térmica chegou a 80 °C.
5. Download do modelo Nemotron (779 MB) foi **avaliado** (§E) mas não feito, pela ausência de
   áudio/binário p/ usá-lo em seguida e pelo item 4 (regra da missão: não baixar integral sem viabilidade).

---

## E. Nemotron 3.5 ASR PT-BR — compatibilidade e viabilidade

Verificado via API HF em 2026-12-07 (só metadados + README/configs; **nada baixado**).
Log: `evidence-nemotron-hf-2026-12-07.txt`.

### E.1 Artefatos reais

| Repo | Conteúdo | Tamanho |
|---|---|---|
| `ottema/nemotron-3.5-asr-ptbr` | checkpoint NeMo (`.nemo`) | **2.553.098.240 B (~2,55 GB)** |
| `ottema/nemotron-3.5-asr-ptbr-onnx-int4` | `encoder.onnx(.data)` INT4 | 681.652.224 B |
| 〃 | `decoder.onnx(.data)` FP (LSTM 2×640) | 59.760.640 B |
| 〃 | `joint.onnx(.data)` FP | 37.822.592 B |
| `ottema/nemotron-3.5-asr-ptbr-webgpu` | **Space** (não modelo): runtime `RUNNING`, SDK static | — |

Total ONNX INT4 ≈ **779 MB**. Arquitetura **[CARD]**: FastConformer cache-aware (24 layers,
hidden 1024) + RNNT, ~600 M parâmetros, vocabulário 13.088 tokens (blank=13087),
`lang_id` pt-BR = **12**, streaming em chunks de **560 ms** (8960 amostras @16 kHz),
features 128 mel (n_fft 512, hop 160, win 400). Encoder: 219× `MatMulNBits` INT4 block-32
simétrico; decoder/joint em FP rodando na **CPU/WASM** também na implementação web
(o greedy loop RNNT na GPU pagaria round-trip por token) **[CARD, repo `khawjaahmad/nemotron-asr-webgpu`]**.

### E.2 Qualidade alegada pelo autor [CARD — não medida aqui]

- FLEURS pt-BR (100 amostras): NeMo FP32 WER **11,18%** → ONNX INT4 streaming **11,85%** (+0,67 pp).
- Base checkpoint: CORAA WER 20,96% / CER 10,89%; FLEURS pt-BR WER 10,37% (card do modelo base).
- Fine-tuning em ~366 mil amostras PT-BR (CORAA + MLS + Common Voice 9.0).

### E.3 Compatibilidade com este aparelho (por rota)

| Rota | Situação | Classe |
|---|---|---|
| **Chrome Android + WebGPU** (Space/repo web) | Chrome 158.0.8127.107 e WebView 160 presentes **[MEDIDO]**; o card afirma validação em Redmi Note 14 Pro com Chrome/WebGPU e streaming em tempo real **[CARD, aparelho diferente]**; adapter WebGPU no Mali-G720 **não testado aqui** | ❓ NÃO COMPROVADO |
| ONNX Runtime nativo (chroot) + provider Vulkan | ORT **não instalado** no aparelho; `MatMulNBits` INT4 tipicamente só tem kernel CPU/WebGPU — provider Vulkan do ORT p/ esse op **não comprovado** | ❓ NÃO COMPROVADO |
| ONNX Runtime nativo CPU (NEON/SVE) | plausível (CPU tem SVE2/i8mm **[MEDIDO]**), mas RTF desconhecido; encoder 681 MB int4 + caches de streaming | ❓ HIPÓTESE |
| NPU via NNAPI | ❌ INT4 não existe como tipo NNAPI; dims dinâmicas rejeitadas; RNNT autoregressivo fora do modelo | ❌ INCOMPATÍVEL (via NNAPI) |
| WebView embutida | mesma questão do WebGPU; WebView 160 presente, capacidade WebGPU não testada | ❓ NÃO COMPROVADO |
| NeMo `.nemo` 2,55 GB | runtime Python/PyTorch pesado, sem caminho ARM64 Android prático conhecido | ❌ inviável na prática |

**Memória:** pesos 779 MB + runtime browser/ORT + caches (`cache_last_channel [1,24,56,1024]`
etc., poucos MB). Cabe nos 416 GB livres e provavelmente na RAM, mas com apenas ~3,1 GiB
disponíveis sob carga de fundo o teste deve ser feito com apps fechados.

**Offline:** após o primeiro download (Cache API no browser), a rota web é 100% local **[CARD]**.

---

## F. Comparação de motores de ASR p/ PT-BR neste device

Tamanhos verificados via API HF em 2026-12-07 (`evidence-asr-alternatives-hf-2026-12-07.txt`).
“PT-BR” = suporte ao idioma; **nenhum RTF/WER abaixo foi medido neste aparelho**.

| Motor | PT-BR | Pesos (verificado) | Runtime Android | GPU Mali | NPU | Streaming | Veredito p/ este device |
|---|---|---|---|---|---|---|---|
| **Nemotron 3.5 INT4 (Ottema)** | ✅ especializado | ONNX 779 MB (enc 682 MB int4) | browser WebGPU / ORT | via WebGPU ❓ | ❌ | ✅ nativo 560 ms | **Maior potencial** — depende de WebGPU/Mali funcionar |
| **whisper.cpp** | ✅ multilíngue | ggml: base-q8_0 e small-q8_0 ≈ 264 MB; small FP16 488 MB; large-v3-turbo-q5_0 574 MB | nativo ARM64 (build no chroot) | backend Vulkan existe upstream; Mali **não testado** aqui | ❌ | ⚠️ por segmentos (VAD), não token-streaming nativo | **Baseline prático imediato** (CPU NEON/SVE) |
| **sherpa-onnx + Parakeet TDT** | v3 é multilíngue — **lista de idiomas/pt não confirmada via API nesta sessão** | encoder int8 652 MB + decoder/joiner (~18 MB v3) | sherpa-onnx Android maduro | ❓ via ORT | ❌ | variantes streaming zipformer existem (pt não verificado) | Alternativa forte **se** pt confirmado; peso similar ao Nemotron sem vantagem INT4 |
| **SenseVoiceSmall** | ❌ zh/en/ja/ko/yue (test_wavs do repo confirmam) | `model.int8.onnx` 239 MB | sherpa-onnx | ❓ | ❌ | não (batch não-autoregressivo) | ❌ descartar p/ PT-BR |
| **Moonshine** (tiny/base) | ⚠️ foco EN; variantes multilíngues não verificadas aqui | tiny int8 ≈ 42 MB (decoder) — total c/ encoder maior | ORT/Web | ❓ | ❌ | não nativo | Leve, mas PT-BR não comprovado → improvável |
| **LiteRT/TFLite** | depende do modelo `.tflite` | — | delegate NNAPI/Neuron | OpenCL/GL | ⚠️ int8 FC/conv provado (§D.1) | depende | GPU/NPU só serviria p/ bloco int8 isolado; RNNT completo esbarra nas mesmas limitações do NNAPI |

---

## G. Aceleração — o que está provado, por backend

| Backend | CPU | GPU Mali (Vulkan) | GPU (OpenCL) | WebGPU | NPU/APU |
|---|---|---|---|---|---|
| Prova neste aparelho | llama.cpp **104/24 tok/s** (05/12) | ncnn CNN ok (05/12); LLM trava | só dentro do HAL Neuron | **nenhuma** | FC int8 NNAPI ok + IRQ (05/12 e 07/12) |
| FP16 | flags SVE/asm presentes | coop-matrix + fp16 logados (05/12) | — | — | ❓ probe inconclusivo |
| INT8 | i8mm/SVEi8mm presentes | ncnn int8 CNN rodou | — | — | ✅ GEMM int8 443–693 GOPS medido |
| INT4 | dequant em runtime (GGUF) | ❓ | — | MatMulNBits é o coração do Nemotron web **[CARD]** | ❌ sem tipo NNAPI |

### NPU MediaTek — classificação A–E (pedida na missão)

| Classe | Veredito | Evidência |
|---|---|---|
| **A.** Hardware detectado | ✅ SIM | `/dev/apusys`, `/dev/apuext`, `/dev/apusys_{apummu,sapu}`; módulos `apusys/apu_top/sapu`; partições `apusys_a/b`, `mvpu_algo_a/b`; drivers `mtk_mdla`, `mtk_mvpu`, rpmsg `apu-mdw/mdla-*/mvpu-*` (medido 07/12) |
| **B.** Driver presente | ✅ SIM | `lsmod`: `apusys` 1,3 MB + `apu_top`; `/sys/module/apusys/drivers/` lista 30+ drivers incl. `mtk_mdla`/`mtk_mvpu` |
| **C.** Biblioteca userspace | ✅ SIM | `/vendor/lib64/mt6899/libneuron_adapter_mgvi.so` (9,8 MB), `libneuron_runtime.so`, `libapu_mdw.so`, `libmvpu_runtime/engine*`, APUWare AIDL V5 (`INeuronApusys/default` ativo no service list) |
| **D.** Runtime acessível a terceiros | ✅ PARCIAL | **Provado** p/ processo nativo via NNAPI pública (`enum`/`fc5`, sem APK/SDK proprietário). **Não provado** p/ APK sandboxed (requer teste c/ app mínimo) |
| **E.** Inferência real executada | ✅ SIM (escopo estrito) | FC int8 correto + `apu_ipi` externo +56/50 ops (07/12). **NÃO** p/ FP32-MDLA, LLM, ASR completo ou CONV_2D (probe inconclusivo) |

Limitações que bloqueiam LLM/ASR-na-NPU (medidas, docs `03`–`07`): FP32 rejeitado pela MDLA;
dimensões dinâmicas rejeitadas (`compile_err=4`); BATCH_MATMUL não confirmado; INT4 inexistente
na NNAPI; HAL sem DMA-BUF (negação SELinux → cópia de buffers, penaliza M=1); agregador
`mtk-neuron_shim` mascara fallback GPU/CPU (aceitar ≠ executar na APU).

---

## H. Limitações e impedimentos

**Funciona:** CPU (LLM GGUF, e por extensão kernels NEON/SVE em geral) · Vulkan CNN no Mali ·
NNAPI int8 na APU · enumeração completa de HAL/serviços.

**Não funciona / não suportado:** FP32 na MDLA · dims dinâmicas NNAPI · INT4 via NNAPI ·
llama.cpp→NPU (sem backend) · ncnn LLM Vulkan (trava) · ncnn CPU LLM (inutilizável) ·
MNN NeuroPilot (fechado, exige autorização MTK — doc `08`).

**Não comprovado (precisa de experimento):** WebGPU no Chrome p/ Mali-G720 · ORT nativo com
provider Vulkan p/ `MatMulNBits` · whisper.cpp Vulkan no Mali · FP16 NNAPI · BATCH_MATMUL ·
CONV_2D na APU · APK sandboxed via NNAPI · qualquer RTF/WER de ASR local · potência (Watts).

**Ambientais (desta sessão):** load ~15 permanente, térmica até 80 °C nos testes curtos,
`vulkaninfo`/`clinfo` ausentes, ORT/whisper/sherpa ausentes, zero áudio de teste local.

---

## I. Recomendação técnica

**Objetivo:** transcrição PT-BR rápida e offline, idealmente RTF < 0,5 com texto durante a fala.

1. **Primeiro teste (maior potencial): Nemotron INT4 via Chrome/WebGPU.**
   É o único motor PT-BR com streaming nativo (560 ms), WER alegado de 11,85% e validação
   **[CARD]** em Android/Chrome. O teste decisivo é barato: abrir o Space no Chrome do aparelho
   e ver se o adapter WebGPU sobe no Mali-G720 e se o encoder roda em tempo real.
   Se WebGPU falhar, cai p/ o plano 2/3 — não insista em ORT-Vulkan p/ `MatMulNBits` sem prova.
2. **Baseline nativo garantido: whisper.cpp CPU** (`ggml-small-q8_0` 264 MB ou base-q8)
   compilado no chroot. CPU tem SVE2/i8mm; deve dar RTF < 1 p/ base/small em condições limpas
   **[HIPÓTESE — medir]**. Depois testar o backend Vulkan do whisper.cpp no Mali.
3. **Plano B ONNX: sherpa-onnx + Parakeet v3 int8** — só depois de confirmar PT na lista de
   idiomas do v3 via API/card (não confirmado nesta auditoria). Encoder de 652 MB pesa igual
   ao Nemotron, sem o ganho de streaming INT4 já validado pelo autor.
4. **Descartar p/ PT-BR:** SenseVoice (sem pt), Moonshine (pt não comprovado).
5. **NPU: não é caminho p/ ASR hoje.** Reserve-a p/ blocos int8 isolados (VAD, embeddings,
   CNN de áudio) se um dia houver modelo adequado — e mesmo a CONV_2D ainda precisa de probe válido.

**Vs. nuvem (Groq Whisper Large-v3-Turbo, docs consultadas em 07/12):** o provedor alega
*fator de tempo-real 216×* e WER 12% (tabela deles) **[CARD do provedor]** — isso **não** é o
tempo percebido: some upload do áudio + fila + inferência + retorno. P/ áudios curtos o upload
domina; p/ streaming ao vivo não há equivalente (endpoint é arquivo-inteiro, máx. 25 MB free tier,
mín. cobrado 10 s). A meta local (RTF<0,5 + primeiro texto durante a fala) é algo que a nuvem
por arquivo **não entrega por construção** — daí o valor do caminho local, se o WebGPU/CPU confirmar.

---

## J. Dados reproduzíveis

**Evidências desta sessão** (`docs/auditoria-hardware-2026-12-07/`):
`evidence-inventory-2026-12-07.txt` · `evidence-gpu-npu-2026-12-07.txt` ·
`evidence-npu-2026-12-07.txt` · `evidence-nnapi-rerun-2026-12-07.txt` ·
`evidence-vulkan-ncnn-2026-12-07.txt` · `evidence-nemotron-hf-2026-12-07.txt` ·
`evidence-asr-alternatives-hf-2026-12-07.txt` · `evidence-browser-ort-2026-12-07.txt`

**Comandos-chave (reproduzem as medições novas):**
```sh
bash core/scripts/access-check.sh                       # estado geral do chroot/host
lscpu; cat /sys/devices/system/cpu/cpu*/cpufreq/*       # CPU/governador/freqs
free -h; cat /proc/swaps                                # RAM/zRAM
lsmod | grep -iE 'apu|mali'; ls -l /dev/apusys* /dev/mali0
cat /sys/class/devfreq/13000000.mali/{cur_freq,max_freq,governor}
grep apu_ipi /proc/interrupts                           # contador externo da APU
/home/deivi/ai/sdk/apuprobe/enum                        # enumera devices NNAPI
/home/deivi/ai/sdk/apuprobe/fc5_1   # mtk-mdla_shim FC int8 128×2048×2048, 50 iters
/home/deivi/ai/sdk/apuprobe/fc5_2   # mtk-neuron_shim
/home/deivi/ai/sdk/apuprobe/fc5_3   # nnapi-reference (CPU)
~/Projetos/android/bench/build/ncnn-native/benchmark/benchncnn 1 4 0 0 0   # Vulkan CNN
/system/bin/service list | grep -iE 'neural|apu'        # HALs ativos
curl -s https://huggingface.co/api/models/<repo>/tree/main?recursive=true | jq  # metadados HF
```

**Versões:** kernel `6.6.163-EronXCore-OSS-Kernel` · Android 17/SDK 37 · HAL NNAPI MTK **8.2.6**,
featureLevel **1000008** · driver Mali `mali_kbase_mt6899_r49` (scm `g90d0aeb855e6`) ·
probes em `/home/deivi/ai/sdk/apuprobe/` (fontes `enum.c`, `fc5.c`) ·
ncnn build em `~/Projetos/android/bench/build/ncnn-native/` · investigação anterior em
`apu-investigation/` + backup `drivers/backup-apu-npu-vulkan-2026-12-06/` (MANIFEST-sha256 incluso).

**Próximos experimentos (ordem sugerida):**
1. Ambiente limpo: fechar apps de fundo (load < 2), aparelho frio; corpus PT-BR fixo
   (16 kHz mono: frase técnica, fala espontânea, versão com ruído; 10 s / 60 s / 5 min) versionado no repo.
2. Chrome: abrir o Space `ottema/nemotron-3.5-asr-ptbr-webgpu` (download 779 MB c/ rede) →
   registrar se WebGPU inicializa no Mali-G720, RTF/TTFT/RAM/térmica em 3 execuções (mediana+dispersão).
3. whisper.cpp no chroot: build CPU (NEON) → `ggml-base-q8_0` e `ggml-small-q8_0`, 3 execuções;
   depois build Vulkan → mesmo corpus. Calcular RTF e WER contra referência manual.
4. ORT nativo CPU só se (2) falhar: pip/venv isolado fora do sistema, medir encoder isolado.
5. NNAPI: corrigir probes FP16 e BATCH_MATMUL (header atual), CONV_2D via `.tflite` real
   (Neuron delegate), e APK mínimo p/ provar sandbox.
6. Instalar/probar `vulkaninfo` (pacote do Arch em `/tmp` ou probe VK mínimo) p/ fechar API/extensões.
7. ncnn LLM Vulkan: isolar o travamento (modelo 1-layer / versão anterior); MNN rebuild
   `MNN_CPU_WEIGHT_DEQUANT_GEMM=ON` (pendências do doc `08`).

**Classificação de otimizações investigadas (§7 da missão):**
INT4 MatMulNBits = **já implementada** no Nemotron web [CARD] · FP16 Vulkan ncnn = **provado
p/ CNN**, LLM travado · INT8 NNAPI = **provado** · NEON/SVE CPU = **provado** (llama.cpp) ·
WebGPU = **não comprovado** neste aparelho · graph-opt/fusão ORT = **não testado** (ORT ausente) ·
híbrido CPU/GPU no Nemotron web = **implementado por design** [CARD] · chunks menores/estados
do encoder = **já implementados** (560 ms + caches) [CARD] · threads = **testado** (ncnn/llama) ·
quantizar/converter GGUF→NPU = **incompatível** (sem conversor) · reuso de estado p/ NPU = **bloqueado** (dims fixas).

---

## K. CONTEXTO PARA PRÓXIMA ANÁLISE

- **Device:** POCO X7 Pro `2412DPC0AI` (rodin), MT6899 Dimensity 8400-Ultra,
  8× Cortex-A725 (2,1/3,0/3,25 GHz, governor `schedutil`, SVE2+BF16+i8mm+dotprod medidos),
  Mali-G720 MC7 (`mali_kbase_mt6899_r49`, devfreq 26 MHz–1,3 GHz), 10,6 GiB RAM visível +
  zRAM 12 GiB lz4, 416 GB livres, página 4 KB, Android 17/SDK37 `arm64-v8a`,
  kernel atual `6.6.163-EronXCore-OSS-Kernel`, SELinux **Permissive** (medido; docs antigos
  diziam Enforcing), KernelSU uid0 no chroot Arch real, Chrome 158 / WebView 160 instalados.
- **NPU (classes A–E):** hardware+driver+libs+runtime NNAPI **provados**; inferência real
  provada só p/ FC **int8** (correto + `apu_ipi` externo). FP32-MDLA ❌, dims dinâmicas ❌,
  INT4 NNAPI ❌, LLM/ASR completos na NPU ❌ hoje.
- **Benchmarks anteriores relevantes (05/12, `apu-investigation/`, kernel 6.6.144):**
  MDLA FC int8 128×2048×2048 = 2,42 ms (~443 GOPS) vs CPU-ref 18,28 ms; llama.cpp CPU
  Qwen3.5-0.8B Q4_K_M **104,3 pp / 24,4 tg tok/s**; MNN 53,7/12,0 (141,1/17,8 c/ `-pg`);
  ncnn Vulkan CNN ok (squeezenet 19,1 ms), **LLM Vulkan trava**; CONV_2D probe inconclusivo.
- **Novos resultados (07/12, sob load ~15, kernel 6.6.163):** enum NNAPI idêntico (HAL 8.2.6);
  FC int8 mediana MDLA **1659 µs/op (~647 GOPS)** vs CPU-ref 8466 µs/op (~126 GOPS), 3 rodadas,
  `apu_ipi` externo +56/50 ops; ncnn Vulkan suíte rc=0 (tempos ~3–5× menores que 05/12,
  **sem explicação provada** — não usar como comparação direta); térmica 56→80 °C nos testes.
- **Interfaces disponíveis:** NNAPI pública (3 shims MTK + ref) · Vulkan Mali (ICD vendor) ·
  OpenCL (loader vendor; uso só via HAL) · NeuronAdapter vendor (não exercitado por app) ·
  `/dev/apusys*` (não tocar direto) · devfreq Mali c/ governador `performance` acessível.
- **Modelos que funcionaram:** Qwen3.5-0.8B/BotPsy-0.8B GGUF na CPU (llama.cpp, 05/12);
  CNNs ncnn na GPU Vulkan; FC int8 sintético na NPU. **Nenhum modelo ASR foi executado.**
- **Modelos que falharam/não rodaram:** LLM ncnn Vulkan (trava) · FP32 NNAPI na MDLA ·
  dims dinâmicas NNAPI. **ASR: whisper.cpp/sherpa/Nemotron = não testados** (sem binário/modelo/áudio).
- **Nemotron PT-BR (via metadados HF 07/12):** ONNX INT4 = 779 MB (encoder MatMulNBits 682 MB,
  decoder+joint FP ~98 MB), streaming 560 ms, `lang_id=12`, vocabulário 13.088;
  WER alegado pelo autor 11,85% (FLEURS pt-BR) **[CARD]**; rota promissora = Chrome/WebGPU
  (validado pelo autor num Redmi Note 14 Pro, **não** neste Mali-G720).
- **Limitações críticas:** sem `vulkaninfo/clinfo`, sem ORT/whisper/sherpa instalados, sem
  áudio de teste, carga de fundo ~15 e térmica alta durante a auditoria; WebGPU/Mali não provado.
- **Próximos experimentos:** (1) corpus PT-BR versionado + ambiente limpo/frio;
  (2) teste WebGPU do Nemotron no Chrome deste aparelho (RTF/TTFT/RAM/térmica, 3×);
  (3) whisper.cpp CPU base/small-q8 e depois Vulkan, mesmo corpus (RTF+WER);
  (4) probes NNAPI FP16/BATCH_MATMUL/CONV_2D-via-tflite e APK sandboxed;
  (5) enumerar Vulkan de verdade; (6) destravar ncnn-LLM-Vulkan e rebuild MNN c/ flags do doc `08`.

---
*Fim do relatório. Evidências brutas preservadas em `docs/auditoria-hardware-2026-12-07/evidence-*.txt`;
investigação anterior integral em `apu-investigation/`.*
