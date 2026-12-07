# 06 — Benchmarks

## Metodologia

- Modelo: `FULLY_CONNECTED` (NNAPI op 9), pesos constantes, bias zero.
- Quantização: int8 per-tensor (`TENSOR_QUANT8_ASYMM`, scale 1/128, zp 128; bias int32
  scale 1/16384; saída scale 3/128, zp 128).
- Execução: `ANeuralNetworksExecution_create` + `setInput` + `setOutput` + `compute` +
  `Execution_free` **por iteração** (NNAPI não permite reutilizar a execução).
- Aquecimento: 5 iterações descartadas; medição: 50 iterações (controle) ou 20 (varredura).
- Tempo: `clock_gettime(CLOCK_MONOTONIC)` em volta do loop, dividido pelo número de iterações.
- IRQ: leitura de `/proc/interrupts`, linha `apu_ipi` (GICv3 323), antes/depois.
- CPU do HAL: campos 14/15 de `/proc/<pid>/stat` (utime+stime, ticks de 10 ms).
- Correção: para M=128, comparação do primeiro elemento com o valor calculado em C
  (soma int32 dos produtos quantizados, reescalada e requantizada).
- Todos os números são **fim a fim** (incluem binder/HAL/DMA), não o tempo puro do MAC array.

Ambiente: Android 17, HAL `android.hardware.neuralnetworks-shim-service-mtk` 8.2.6,
`libneuralnetworks` feature level 8, kernel 6.6.144, 8 threads disponíveis, carga de fundo do
sistema (UI/launcher) presente. Variância térmica observada de ~2×.

## Resultado principal — GEMM int8, M=128, K=N=2048

1,074 GFLOP por op (2·M·K·N). Controle com 50 iterações:

| Device | ms/op | GOPS | Δ `apu_ipi`/50 ops | ticks CPU do HAL |
|---|---:|---:|---:|---:|
| `mtk-mdla_shim` | 2,42 | 443 | **+55** | 5 |
| `mtk-neuron_shim` | 3,94 | 272 | **+55** | 7 |
| `nnapi-reference` (CPU) | 18,28 | 58 | **0** | 0 |

Correção: `out8[0]=255`, esperado `255` nos três.

Em repetições (mesmo modelo, carga variável): mdla 2,4–3,7 ms (293–443 GOPS);
neuron 2,9–5,1 ms (212–367 GOPS); referência 18–50 ms (21–58 GOPS).
Ganho mdla vs CPU: **7,5×–13,6×**.

## Varredura de tamanho (int8, M=1 — GEMV de decode)

| K=N | mdla ms/op | neuron ms/op | CPU ms/op |
|---|---:|---:|---:|
| 1024 | 3,6–19,4 | 5,7–28,0 | 3,9–7,9 |
| 2048 | 3,7–8,1 | 1,7–7,4 | 4,5–7,8 |
| 4096 | 4,7–8,4 | 4,0–24,9 | 7,1–10,2 |

Observações:

- M=1 é **memory-bound** e dominado por overhead/cópia; não há ganho consistente sobre a CPU.
  Em várias execuções a NPU foi **mais lenta**.
- O caso K=1024 teve picos anômalos (até 19–28 ms) na primeira medição após compilar;
  provável custo de inicialização/upload de pesos e variação de DVFS. Não é estável.
- Para LLM decode, este é o caso relevante (uma linha por token), e ele **não acelera**.

## FP32 e FP16

| Teste | mdla | neuron | CPU ref |
|---|---|---|---|
| FC fp32 2048² | **compile_err=4** | 13,2–26,9 ms (fallback GPU/CPU) | 2,0–3,6 ms |
| FC fp16 2048² | compile OK, `run_err=4` (bug do probe) | idem | idem |

O log do `mtk-neuron` para fp32 mostra OpenCL/Mali e `ged_boost_gpu_freq`: é GPU, não APU.
FP16 precisa de reteste com o tipo correto no `setInput`.

## Dimensões dinâmicas

FC int8 com entrada `[0,1024]`:

| Device | Resultado |
|---|---|
| `mtk-mdla_shim` | `compile_err=4` |
| `mtk-neuron_shim` | `compile_err=4` |
| `nnapi-reference` | OK (`ok=20/20`) |

## Cadeia FC+ADD+SOFTMAX

| Device | Resultado |
|---|---|
| `mtk-mdla_shim` | `compile_err=4` (fp32) |
| `mtk-neuron_shim` | `run_rc=0` |
| `nnapi-reference` | `run_rc=0` |

## Custos de compilação (on-device)

| Modelo | mdla | neuron | referência |
|---|---:|---:|---:|
| FC int8 1024² | 0,2–0,6 s | 0,3–0,4 s | 1–3 ms |
| FC int8 2048² | 1,0–1,6 s | 0,7–2,6 s | 4–9 ms |
| FC int8 4096² | 2,9–4,0 s | 2,5–5,4 s | 20–37 ms |

Compilar por token é inviável; qualquer solução LLM precisa de shapes fixas/cache de compilação.
O HAL tem `NeuronCompilation_setCaching`/`storeCompiledNetwork`, mas isso não foi exercitado.

## CPU baseline (para comparação)

`llama-bench` (build 230c2d5) no próprio aparelho, Qwen3.5-0.8B Q4_K_M, 8 threads:

| Teste | t/s |
|---|---:|
| pp64 (prefill) | 104,3 ± 2,0 |
| tg32 (decode) | 24,4 ± 0,7 |

## O que NÃO foi medido

- Potência (não há medidor exposto; `thermal_zone` não dá watts).
- Temperatura sob carga controlada.
- Desempenho sustentado (>30 s).
- Tokens/s de um LLM na NPU (não existe backend).
- DMA-BUF zero-copy (o HAL falhou na alocação; ver `07`).
- Precisão fp16/per-channel.

## Reprodução

```
# enumeração
/data/local/tmp/nnenum

# controle int8 (50 iterações)
/data/local/tmp/fc5_1   # mtk-mdla
/data/local/tmp/fc5_2   # mtk-neuron
/data/local/tmp/fc5_3   # nnapi-reference
```

Fontes em `evidence/probes/`. O binário precisa de `LD_LIBRARY_PATH`? Não: ele pré-carrega as
dependências por caminho absoluto e usa `/system/bin/linker64`.
