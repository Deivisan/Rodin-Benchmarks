# 08 — Benchmarks de backends alternativos (em andamento)

Data: 2026-12-05. Device: POCO X7 Pro (`rodin`), MT6899, 12 GB, Android 17 + chroot Arch ARM,
modo desempenho. Todos os números abaixo são **medições locais** feitas nesta sessão, exceto os
marcados como “anterior”.

> Status: **parcial**. Os benchmarks de MNN (CPU) e ncnn (Vulkan/CNN) rodaram; o LLM Vulkan do
> ncnn travou e o probe de convolução da NPU ainda não está correto. A meta de concluir está no
> fim deste documento.

## 1. Baseline anterior (já documentado)

| Teste | Resultado | Fonte |
|---|---:|---|
| llama.cpp Qwen3.5-0.8B Q4_K_M, CPU 8 threads, pp64 | **104,3 tok/s** | `06-benchmarks.md` |
| llama.cpp Qwen3.5-0.8B Q4_K_M, CPU 8 threads, tg32 | **24,4 tok/s** | `06-benchmarks.md` |
| NNAPI `FULLY_CONNECTED` int8 128×2048×2048, `mtk-mdla_shim` | 2,42 ms/op; ~443 GOPS | `06-benchmarks.md` |
| NNAPI `FULLY_CONNECTED` int8, `mtk-neuron_shim` | 3,94 ms/op; ~272 GOPS | `06-benchmarks.md` |
| NNAPI `FULLY_CONNECTED` int8, `nnapi-reference` (CPU) | 18,28 ms/op; ~58 GOPS | `06-benchmarks.md` |
| IRQ `apu_ipi` nos shims MediaTek (50 ops) | +55 | `06-benchmarks.md` |

## 2. MNN — CPU, Qwen3-0.6B-MNN

Build nativo aarch64 (clang 23 + libstdc++; patch necessário no `CMakeLists.txt` do MNN por causa
de `-D__STRICT_ANSI__` com GCC 16/libstdc++). Modelo `taobao-mnn/Qwen3-0.6B-MNN` (394,35 MiB).
8 threads, precisão `Low`, flash attention ligada.

| Teste | Resultado |
|---|---:|
| pp64 (prefill, `-p 64 -n 32`) | **53,73 ± 15,84 tok/s** |
| tg32 (decode, `-p 64 -n 32`) | **11,98 ± 5,19 tok/s** |
| pp64+tg32 (KV compartilhado, `-pg 64,32`, rep 5) | **141,12 ± 37,09 / 17,80 ± 3,27 tok/s** |
| pp512 (medido no mesmo run) | **157,59 ± 29,97 tok/s** |
| tg128 (medido no mesmo run) | **11,23 ± 1,32 tok/s** |
| decode wall (inclui sampling) | **17,79 ± 3,27 tok/s** |

Leitura: o MNN não superou o baseline do llama.cpp neste build/modelo. O decode ficou em
~12–18 tok/s contra 24,4 tok/s do llama.cpp (modelo de 0,8B). Ainda falta rebuildar com
`MNN_CPU_WEIGHT_DEQUANT_GEMM=ON` (flags recomendadas pelo próprio MNN Chat), testar `-dyo`
variações e repetir com o aparelho frio. Não tratar como veredito final.

Logs: `evidence/backend-bench-20261205/mnn-qwen3-cpu.txt` e `...-pg.txt`.

## 3. ncnn — CPU e Vulkan

Fonte ncnn master (release de referência 20261020). O benchmark `benchncnn_llm` é **sintético**:
os pesos vêm de um `DataReader` vazio (zeros), então mede o caminho de execução, não a qualidade
de um modelo real.

### 3.1 ncnn CPU — LLM sintético

| Modelo | Prefill | Decode | Config |
|---|---:|---:|---|
| `qwen3_0.6b` | **17,80 tok/s** | **0,18 tok/s** | 8 threads, powersave 0, 1 loop |
| `hunyuan_0.5b` | **27,67 tok/s** | **0,16 tok/s** | 8 threads, powersave 2 (big cores) |

Decode de 0,16–0,18 tok/s é anomalamente baixo (5–6 s/token). O caminho CPU do
`benchncnn_llm` não está utilizável como benchmark de LLM nesta versão/build. O prefill também
é muito abaixo do MNN/llama.cpp. Não usar esses números como desempenho do ncnn em modelos reais.

### 3.2 ncnn Vulkan — CNN no Mali-G720 MC7

`benchncnn` (modelos CNN embutidos), 1 loop, GPU 0, Mali-G720 MC7 detectado com Vulkan e
cooperative matrix. Tempos em **ms** (menor é melhor):

| Modelo | ms |
|---|---:|
| squeezenet | 19,11 |
| squeezenet_int8 | 34,60 |
| mobilenet | 30,19 |
| mobilenet_int8 | 35,45 |
| mobilenet_v2 | 25,86 |
| mobilenet_v3 | 25,68 |
| shufflenet | 13,81 |
| shufflenet_v2 | 18,46 |
| mnasnet | 27,43 |
| proxylessnasnet | 17,77 |
| efficientnet_b0 | 21,16 |
| efficientnetv2_b0 | 38,95 |
| regnety_400m | 28,08 |
| blazeface | 9,04 |
| googlenet | 41,94 |
| googlenet_int8 | 67,82 |

Isso prova que o caminho **Vulkan do ncnn funciona no Mali-G720** para CNN. O mesmo não ocorreu
para LLM:

### 3.3 ncnn Vulkan — LLM (bloqueado)

`benchncnn_llm` com `qwen3_0.6b` no Vulkan:

- GPU inicializa: `[0 Mali-G720 MC7]`, fp16/int8, cooperative matrix disponível.
- O processo fica em `futex_wait`, ~1,4 GB RSS, sem imprimir prefill/decode; foi interrompido
  após mais de 5 minutos.
- Tentativas: desligar `use_cooperative_matrix`, trocar BF16 por FP16, desligar BF16 storage;
  **continuou travando**.

Conclusão provisória: o backend LLM Vulkan do ncnn nesta versão **trava no Mali-G720**; CNN
Vulkan funciona. Precisa de reteste com modelo menor, um único layer, ou uma versão anterior do
ncnn para isolar se é SDPA/KV cache ou shader.

## 4. NPU — convolução int8 (probe novo)

Probe NNAPI próprio `CONV_2D` int8: entrada 1×32×32×8, filtro 16×3×3×8, VALID, saída 1×30×30×16.
Arquivos: `evidence/probes/conv.c` e `conv_same.c` (variante SAME, usada para diagnóstico).

| Device | Compilação | Execução | IRQ `apu_ipi` | Resultado |
|---|---|---|---|---|
| `mtk-dsp_shim` | `rc=4` | — | — | não compila |
| `mtk-mdla_shim` | OK | `ok=50`, ~2,96–5,31 ms/op | **0** | saída zerada; não provou APU |
| `mtk-neuron_shim` | OK | `ok=50`, ~3,55–4,15 ms/op | **0** | saída zerada; não provou APU |
| `nnapi-reference` | OK | `cmp rc=5` (BAD_DATA) | — | modelo inválido |

O log do CPU executor mostra a causa provável: a saída foi validada como `[1,32,32,16]`
(padding SAME) contra a saída declarada `[1,30,30,16]` (VALID), ou o inverso na variante SAME.
Ou seja, o probe ainda não está montando o `padding`/shape corretamente. **Não há conclusão
sobre CONV_2D na APU**; o IRQ zero impede afirmar que a convolução foi para o hardware.

O que continua valendo da investigação anterior: `FULLY_CONNECTED` int8 executa na MDLA e sobe
`apu_ipi`; a NPU é acessível por NNAPI para GEMM. Para voz/áudio, o próximo passo é testar um
modelo TFLite real (CONV/DS-CONV/LSTM) via Neuron delegate ou NNAPI, não um probe manual.

## 5. O que os backends oferecem para o nosso hardware (estado atual)

| Backend | CPU | GPU Mali | NPU MT6899 | Veredito |
|---|---|---|---|---|
| MNN | sim; números abaixo do llama.cpp neste build | OpenCL/Vulkan, não testado a fundo | backend NeuroPilot **fechado** (exige autorização MediaTek) | testar rebuild com flags recomendadas |
| ncnn | sim; LLM CPU fraco | **Vulkan CNN OK**; LLM Vulkan trava | não tem | útil para CNN/visão; LLM precisa correção |
| MLC-LLM | não é o foco | OpenCL em Mali, mas estudo mede ~10× prefill pior que Adreno no Mali-G720 | não | baixa prioridade |
| LiteRT/LiteRT-LM | sim | OpenCL/GL; bom para Gemma | lista oficial **não inclui MT6899** para NPU | GPU para modelos pequenos; sem NPU |
| ExecuTorch | XNNPACK+KleidiAI | Vulkan em Mali (Arm) | backend MediaTek só D9300/D9400 | próximo teste de GPU/CPU |
| Cactus | CPU | — | MediaTek “planejado”, sem código aberto | não contar ainda |
| NeuroPilot (vendor) | — | — | compilador tem preset `mt6899` | único caminho real para APU, mas sem pipeline LLM pronto |

## 6. Meta para concluir (outro momento)

Prioridade:

1. **Corrigir o probe `CONV_2D`**: usar um TFLite real ou ajustar padding/shape; confirmar
   `apu_ipi` e saída correta nos shims.
2. **ncnn LLM Vulkan**: isolar o travamento (modelo menor, um layer, versão anterior, sem
   cooperative matrix); se resolver, medir prefill/decode no Mali.
3. **MNN**: rebuild com `MNN_CPU_WEIGHT_DEQUANT_GEMM=ON`, `MNN_LOW_MEMORY=ON`,
   `MNN_SUPPORT_TRANSFORMER_FUSE=ON`; repetir Qwen3-0.6B e comparar com llama.cpp.
4. **MNN OpenCL** no Android (build com `MNN_OPENCL=ON` e `libOpenCL.so` do vendor).
5. **ExecuTorch**: Vulkan + XNNPACK com modelo pré-exportado; medir Llama 3.2 1B/Qwen3 0.6B.
6. **LiteRT/MediaPipe**: Gemma 3 1B int4 no GPU, para comparar com MNN/ncnn.
7. **Voz/áudio**: testar um modelo TFLite pequeno (VAD/ASR/TTS) no Neuron delegate; medir
   latência, IRQ e fallback.
8. Repetir tudo com o aparelho frio, 3 execuções, e registrar temperatura/frequência.

## 7. Arquivos e reprodução

- Workspace: `/home/deivi/Projetos/android/bench`
- MNN nativo: `build/mnn-clang/llm_bench` (patch aplicado em `src/mnn/CMakeLists.txt`)
- ncnn nativo: `build/ncnn-native/benchmark/benchncnn_llm`
- ncnn Android: `bin/benchncnn_llm_android`, `bin/benchncnn_android` + `libncnn.so` em
  `/data/local/tmp/bench/`
- Probe NPU: `src/conv.c`, bins `bin/conv0..3` e `conv_same`
- NDK: `android-ndk-r28c` (baixado; o toolchain x86_64 não roda nativo, por isso o build usou
  clang nativo com `--target=aarch64-linux-android29` + sysroot do NDK)
- Logs: `evidence/backend-bench-20261205/`
