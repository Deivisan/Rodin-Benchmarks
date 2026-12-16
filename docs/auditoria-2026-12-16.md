# Rodin: o que é resultado e o que ainda é hipótese

**16/12/2026 · [base auditada f79308b](https://github.com/Deivisan/Rodin-Benchmarks/tree/f79308b00b05c05e0f5bb57d51e05d689a92ab0c) · [protocolo de teste](protocolo-rodin.md)**

A melhor referência disponível para texto aqui é o `llama-bench` em CPU, não um chat completo. A NPU executou uma operação quantizada com dimensões fixas. Ainda não há um LLM rodando nela comprovado neste acervo. O primeiro teste útil é comparar um modelo pequeno com um de 2B sob o mesmo contrato de resposta; o primeiro conserto é a proteção térmica.

Esta revisão confronta fontes, logs e metadados. Não tomou novas medidas de hardware, não trocou modelo, kernel ou driver e não reclassifica uma compilação como execução.

## 1. O que realmente foi usado

O [POCO X7 Pro](https://www.mi.com/br/product/poco-x7-pro/specs/) usa o 8400-Ultra. A [ficha da família Dimensity 8400](https://www.mediatek.com/products/smartphones/mediatek-dimensity-8400) descreve 8 Cortex-A725, GPU Mali-G720 MC7 e NPU 880. O identificador **MT6899** vem do [inventário local de 05/12](../apu-npu-investigation-2026-12-05/01-hardware-and-drivers.md). A ficha não informa qual firmware está instalado hoje.

| Coleta | Pilha e binário | Configuração registrada | Limite de reprodução |
|---|---|---|---|
| 05/12 · Linux ARM64, kernel 6.6.144 | [llama.cpp C/C++](https://github.com/ggml-org/llama.cpp/commit/230c2d5d65d04fcd95dcc2f8b389a2cdd60b137d), `llama-bench` compilado localmente | [Log](../apu-npu-investigation-2026-12-05/evidence/benchmarks.txt): build `230c2d5 (1)`, qwen35 0,8B, 752,39 M parâmetros, Q4_K_M, 497,39 MiB, CPU 8 threads. pp64 104,29 ± 1,98; tg32 24,39 ± 0,71 tok/s | Equivalência parcial: `-t 8 -p 64 -n 32`. Não há linha integral, hash do GGUF associado à execução, contexto de chat, `-b`, `-ub`, KV, FA, afinidade ou repetições comprovados. **pp64 não é batch 64.** |
| 05/12 · MNN C++ | `llm_bench` nativo, clang 23 + libstdc++, ajuste de compilação relatado | [Qwen3-0.6B-MNN](../apu-npu-investigation-2026-12-05/08-backend-benchmarks.md), 394,35 MiB, CPU 8 threads, Low, FA declarada. [`-p 64 -n 32`](../apu-npu-investigation-2026-12-05/evidence/backend-bench-20261205/mnn-qwen3-cpu.txt): 53,73 ± 15,84 e 11,98 ± 5,19. [`-pg 64,32`](../apu-npu-investigation-2026-12-05/evidence/backend-bench-20261205/mnn-qwen3-cpu-pg.txt), 5 repetições relatadas: 141,12 ± 37,09 e 17,80 ± 3,27 | Commits de MNN e conversor ausentes. O segundo log também contém pp512/tg128 separados. Modo combinado compartilha estado; não concluir aceleração de 2,6× nem vitória de um runtime com pesos distintos. |
| 05/12 · ncnn C++ | `benchncnn_llm` em CPU e variantes Android `benchncnn_android`, `benchncnn_llm_android` | [Teste sintético](../apu-npu-investigation-2026-12-05/evidence/backend-bench-20261205/ncnn-llm-cpu-qwen3.txt): Qwen3-0.6B, 1 loop, 8 threads, powersave 0, GPU -1, 17,80/0,18 tok/s. [CNN em GPU e espera em futex no LLM](../apu-npu-investigation-2026-12-05/08-backend-benchmarks.md) | Fonte master com referência [20261020](https://github.com/Tencent/ncnn/releases/tag/20261020), sem SHA de compilação. Um loop e dados sintéticos não avaliam texto nem identificam a causa do bloqueio. O [reteste de 07/12](../hardware-audit-2026-12-07/RELATORIO-2026-12-07.md) não capturou o dispositivo Vulkan. |
| 05 e 07/12 · Android 17 | [Probes em C](../apu-npu-investigation-2026-12-05/evidence/probes/), API C NNAPI, shims MediaTek 8.2.6; em 07/12 kernel 6.6.163 | FC quantizada, M=128, K=N=2048, 5 aquecimentos, 50 iterações por controle. `TENSOR_QUANT8_ASYMM` usa bytes **sem sinal**, zero-point 128. | Índices dos devices e permissões variam. O suporte consultado [diverge da execução](../apu-npu-investigation-2026-12-05/evidence/ops-matrix.txt). Reenumerar por nome; não copiar os índices 1/2/3. |
| 07/12 · preparação, não ensaio | [Shell, pacotes Linux aarch64](../tools/PREPARACAO.md): llama.cpp `b12977`, sherpa-onnx v2.0.3 e ORT 1.32.0 | [Hashes dos pacotes](../tools/prebuilt/SHA256SUMS.txt). O [manifesto de 06/12](../drivers-backup-manifest/MANIFEST-sha256.txt) também guarda um `llama-bench` SHA-256 `ff3c2440…`. | [b12977](https://github.com/ggml-org/llama.cpp/commit/1579b02545274244eb159d204218d8dfab37baf0) e `230c2d5` são commits diferentes. Não associar o hash do backup a uma sessão sem prova. |
| 07/12 · laboratório de voz | [Nemotron 3.5 ASR PT-BR INT4 via JS/WebGPU em Chrome 158 e Parakeet TDT v3 INT8 em Python, onnx-asr 0.12.0 + ORT 1.32.0](../asr-benchmarks-2026-12-07/STATUS-PARCIAL.md) | Rodadas reais posteriores ao inventário. Nemotron: encoder em GPU, não prova de pipeline inteiro na GPU. Parakeet: CPU ARM64. | Não houve ensaio do Whisper nessa série. A sessão foi interrompida. Os binários sherpa preparados não são o motor do Parakeet. |

Não há neste snapshot uma rodada de `llama-server` identificada por comando, modelo e log de resposta. Isso não exclui testes em outro local. Um servidor exige template, slot, contexto, tokenização e amostragem; não se deduz nenhum deles da tabela de `llama-bench`. As séries do [POCO X5](../legacy-poco-x5-2026-03-13/) e de GPUs de desktop não são grupos de controle do Rodin.

## 2. O teste da NPU mede vazão, não qualidade

Para conferir o [teste de 05/12](../apu-npu-investigation-2026-12-05/evidence/benchmarks.txt), conte multiplicação e soma como duas operações inteiras:

`GOPS = (2 × 128 × 2048 × 2048) / (tempo_em_µs × 1000)`.

Os 2.422 µs da MDLA dão 443,33 GOPS. Neuron: 3.941 µs, 272,45; CPU de referência da NNAPI: 18.278 µs, 58,75. O [probe](../apu-npu-investigation-2026-12-05/evidence/probes/fc5.c) trunca para inteiro. Inclui criar, configurar, executar e liberar a execução; exclui preparação do grafo, compilação e aquecimento. Não é FLOPS, TOPS de pico nem tokens/s. Em [07/12](../hardware-audit-2026-12-07/evidence-nnapi-rerun-2026-12-07.txt), os trios foram 693/647/496 na MDLA e 122/126/186 na referência. As medianas batem, mas as condições mudaram. Não atribuir a diferença ao kernel.

**Falha de validação reproduzida por cálculo, sem hardware.** O `fc5.c` preenche a entrada com período 128 e os pesos com período 256. Como o passo de linha é 2048, todas as linhas de cada matriz se repetem. O bias é zero. Portanto todos os elementos têm o mesmo produto escalar e saturam:

```python
k = 2048
acc = sum(((i & 127) - 128) * (((7 * i) & 255) - 128) for i in range(k))
assert acc == 447488
quant = acc / 384 + 128     # escalas (1/128)^2 e 3/128
assert quant > 255          # 1293,333... antes de limitar a 255
```

Conferir só `OUT8[0] == 255` após aquecimento também aprovaria uma saída inteira preenchida com 255. A taxa do log continua sendo uma medição de tempo, não uma certificação numérica. Uma nova rodada precisa de vetores de sinais e magnitudes variados, saídas diferentes e não saturadas, referência independente, erro máximo declarado e teste negativo com saída constante. Recusar `ok < iters`: o cálculo antigo usa o total solicitado, mesmo que uma iteração falhe.

**IRQ e seleção de backend.** Em 05/12, os deltas externos são +55 / 0 / +55 para MDLA / referência / Neuron, apesar de `apu_ipi=0` dentro do probe. O leitor ignora colunas adicionais de CPU e pode interpretar o número da IRQ como valor se houver espaços à esquerda. Usar todos os contadores por CPU da mesma linha antes e depois, controle ocioso e controle CPU; leitura indisponível não é zero. A segunda coleta mostra +111 no bloco, não um delta por dispositivo. [`createForDevices`](https://developer.android.com/ndk/guides/neuralnetworks) permite limitar os drivers da NNAPI; isso não descreve a partição interna do driver. Cruzar logs, atividade e validação do cálculo. O [teste M=1](../apu-npu-investigation-2026-12-05/06-benchmarks.md) não deu ganho consistente; é uma pista de custo de transferência, não uma prova contra qualquer decoder.

## 3. NeuroPilot: o que falta para dizer “roda”

1. **Chip e operador:** o alvo existe e o acervo indica atividade de aceleração no FC estático. Os testes com FP32 na MDLA e entrada dinâmica falharam nesses grafos; FP16 ficou inconclusivo por erro no probe. Isso não é uma lista universal de limitações do silício.
2. **Compilador:** o [inventário do Express SDK 8.0.8](../apu-npu-investigation-2026-12-05/evidence/sdk.txt) registra o preset `mt6899` com EDPA 1.2, MDLA 5.3 e MVPU 2.5. O pacote Python `mtk_neuron` 8.2.23 é de host Linux x86-64; o adaptador aarch64 e o HAL 8.2.6 têm outros papéis. Preset não garante licença de distribuição, artefato compatível, bibliotecas acessíveis ao aplicativo nem execução no firmware atual. Não foi possível certificar que esse SDK seja o mais recente disponibilizado a parceiros.
3. **Distribuição:** [LiteRT para MediaTek](https://developers.google.com/edge/litert/next/mediatek) documenta compilação AOT ou no dispositivo, mas não lista MT6899. A [tabela de modelos NPU](https://developers.google.com/edge/litert/next/litert_lm_npu) de LiteRT-LM traz Gemma3-1B para **MT6989 e MT6991**, não para MT6899. O [backend MediaTek do ExecuTorch 1.6](https://docs.pytorch.org/executorch/1.6/backends-mediatek.html) declara D9300 e D9400. Não trocar o nome do alvo para contornar essa diferença.
4. **Aplicação:** [NNAPI está depreciada desde o Android 15](https://developer.android.com/ndk/guides/neuralnetworks/migration-guide), não necessariamente ausente. Um provider [ONNX Runtime NNAPI](https://onnxruntime.ai/docs/execution-providers/NNAPI-ExecutionProvider.html) não garante delegação total nem que o grafo esteja na MDLA. Não há backend NeuroPilot dedicado na [árvore de ggml v1.2.0](https://github.com/ggml-org/llama.cpp/tree/v1.2.0/ggml/src). Não há flag de servidor que transforme os blocos Q4_K_M em operações suportadas pelo Neuron.
5. **Próxima prova:** classificador de intenções ou VAD pequeno com shape estático e quantização validada. Medir exportação, compilação, primeira chamada, chamadas quentes, cópias, fallback e acerto contra CPU. Para um LLM exigir ainda prefill, decode autoregressivo com estado/KV, mais de um turno, tempo completo e qualidade. Se não houver pacote legalmente acessível para o alvo, registrar **bloqueado**, sem importar drivers de outro aparelho.

## 4. Voz: por que a reprodução está suspensa

O [JSONL de Parakeet](../asr-benchmarks-2026-12-07/results/parakeet-int8-runs.jsonl) contém **33 execuções** além dos eventos de carga. Oito acabaram com leitura ≥90 °C e o maior `tempEndC` foi **94,211 °C** (linha 21). A última linha marca 93,161 °C. Não é um pico contínuo nem uma temperatura de bateria. A sessão relata reinício; o arquivo não estabelece a causa. O campo `thermalThrottling` nulo não significa ausência de throttling.

O [script histórico](../asr-benchmarks-2026-12-07/scripts/bench_parakeet.py) aquece sem guarda, devolve −1 se o sensor falhar, espera no máximo 180 s e segue mesmo que a condição continue inválida. Lê antes e depois, sem interromper a chamada bloqueante. `ru_maxrss` é o máximo acumulado do processo, não o incremento de um áudio. Validar a [proteção](protocolo-rodin.md) antes de rodar qualquer matriz.

O [CSV de qualidade](../asr-benchmarks-2026-12-07/results/quality-results.csv) tem 40 linhas, 30 tuplas de campos distintas e 10 pares motor/arquivo. Não são 40 áudios independentes. Os [eventos WebGPU](../asr-benchmarks-2026-12-07/raw-logs/nemotron-webgpu-events.jsonl) têm sete execuções, incluindo duas com `dataset-30s.wav` e `run=1` e uma de 143,6 s invalidada no relatório. Guardar `session_id + run_id + hash_do_audio` e motivo da exclusão. Para WER agregado usar soma das edições sobre soma de palavras de referência em um corpus comum, não média de repetições duplicadas. Separar os tempos de fala (RTF) da latência de texto.

[Versões, backends e candidatos](motores-2026-12-16.md) · [Como comparar](protocolo-rodin.md) · [Início](../README.md)
