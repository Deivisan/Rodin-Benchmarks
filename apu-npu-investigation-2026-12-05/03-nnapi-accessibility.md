# 03 — Acessibilidade via NNAPI: teste real

## Método

Foi escrito um probe ELF aarch64 que **não depende de APK/Java** e usa a API pública NNAPI:

- compilado com `clang --target=aarch64-linux-android -nostdlib -fPIE -pie`
- linker dinâmico `/system/bin/linker64`
- `dlopen` de `/apex/com.android.neuralnetworks/lib64/libneuralnetworks.so`
- dependências pré-carregadas por caminho absoluto (`libstatssocket.so` do APEX do statsd etc.)
- entrada `_start` própria; sem libc startup (o linker bionic inicializa o necessário)

Comando de compilação (reproduzível):

```
clang --target=aarch64-linux-android -nostdlib -fPIE -pie \
  -Wl,--dynamic-linker=/system/bin/linker64 -Wl,-e,_start -O2 \
  -o probe probe.c -L/system/lib64 -lc -ldl
```

Fontes em `evidence/probes/` (`enum.c`, `fc5.c`). O binário foi copiado para
`/data/local/tmp/` e executado como root (`u:r:ksu:s0`). Nenhuma
biblioteca proprietária foi substituída ou alterada.

## Enumeração

Saída crua (`evidence/nnapi-devices.txt`):

```
getDeviceCount=4
dev 0 name=mtk-dsp_shim    type=4 version=8.2.6 featureLevel=1000008
dev 1 name=mtk-mdla_shim   type=4 version=8.2.6 featureLevel=1000008
dev 2 name=mtk-neuron_shim type=4 version=8.2.6 featureLevel=1000008
dev 3 name=nnapi-reference type=2 version=B.R4T3... featureLevel=1000008
```

- `type=4` = `ANEURALNETWORKS_DEVICE_ACCELERATOR`; `type=2` = CPU.
- `featureLevel=1000008` = feature level 8 (Android 16).
  Observação: a propriedade `persist.device_config.nnapi_native.current_feature_level`
  está em **7**; a API retornou **8**. A diferença não foi investigada; os testes usaram a API.
- O HAL expõe **três** aceleradores MediaTek, não um. `mtk-neuron_shim` é o agregador
  (aceita o grafo inteiro, com fallback); `mtk-mdla_shim` e `mtk-dsp_shim` são alvos específicos.

`ANeuralNetworksCompilation_createForDevices` com um único device **força** o alvo e impede o
fallback automático. Foi assim que os testes distinguiram os shims.

## Operações suportadas

`ANeuralNetworksModel_getSupportedOperationsForDevices`, um modelo por operação
(ordem: `mtk-dsp`, `mtk-mdla`, `mtk-neuron`, `nnapi-reference`):

| Operação | dsp | mdla | neuron | ref |
|---|---:|---:|---:|---:|
| FULLY_CONNECTED | 0 | 0 | 1 | 1 |
| ADD | 1 | 0 | 1 | 1 |
| MUL | 1 | 0 | 1 | 1 |
| SUB | 0 | 0 | 1 | 1 |
| DIV | 0 | 0 | 1 | 1 |
| MAXIMUM | 0 | 0 | 1 | 1 |
| POW | 0 | 0 | 0 | 1 |
| SOFTMAX | 1 | 0 | 1 | 1 |
| RESHAPE | 1 | 0 | 1 | 1 |
| TRANSPOSE | 1 | 0 | 1 | 1 |
| SLICE | 1 | 0 | 1 | 1 |
| PAD | 0 | 0 | 1 | 1 |
| CONV_2D | 0 | 0 | 1 | 1 |
| DEPTHWISE_CONV_2D | 0 | 0 | 1 | 1 |
| MAX_POOL_2D | 0 | 0 | 1 | 1 |
| LOGISTIC | 0 | 0 | 1 | 1 |
| TANH | 1 | 0 | 1 | 1 |
| RELU | 0 | 0 | 1 | 1 |
| EXP | 1 | 0 | 1 | 1 |
| SQRT | 0 | 0 | 1 | 1 |
| LOG | 0 | 0 | 0 | 1 |
| NEG | 0 | 0 | 1 | 1 |
| ABS | 0 | 0 | 1 | 1 |
| CONCATENATION | 1 | 0 | 1 | 1 |
| MEAN | 0 | 0 | 1 | 1 |
| GATHER | 1 | 0 | 1 | 1 |
| STRIDED_SLICE | 1 | 0 | 1 | 1 |
| BATCH_MATMUL | ? | ? | ? | ? |
| SELECT | ? | ? | ? | ? |

Ressalvas importantes:

1. A coluna `mdla` retorna **0 para tudo**, inclusive `FULLY_CONNECTED` int8, que **executa de
   fato** (ver abaixo). Portanto a consulta `getSupportedOperationsForDevices` **não é confiável
   para o `mtk-mdla_shim`** nesta versão.
2. `BATCH_MATMUL` e `SELECT` não passaram no `Model_finish` do probe (modelo de teste rejeitado).
   Isso é **inconclusivo** — pode ser assinatura errada do probe, não necessariamente ausência de
   suporte. Requer reteste com o header NNAPI atual.
3. `mtk-dsp` claramente não é um alvo de GEMM: só elementwise, softmax, reshape/transpose, slice,
   tanh, exp, concat, gather, strided slice.
4. `mtk-neuron` aceita tudo porque é o agregador com fallback para CPU/GPU — aceitar não significa
   executar na APU (ver `07`).

## Execução real (int8)

Modelo `FULLY_CONNECTED` quantizado per-tensor:

- entrada `[M, 2048]` `TENSOR_QUANT8_ASYMM` (scale 1/128, zp 128)
- pesos `[2048, 2048]` idem
- bias `TENSOR_INT32` (scale 1/16384)
- saída `[M, 2048]` `TENSOR_QUANT8_ASYMM` (scale 3/128, zp 128)

Resultado de correção (M=128): `out8[0]=255`, esperado `255` — **correto**.

Tempos (criação de execução + compute, 50 iterações, M=128, K=N=2048):

| Device | ms/op | GOPS efetivos | Δ `apu_ipi` / 50 ops | CPU do shim (ticks) |
|---|---:|---:|---:|---:|
| `mtk-mdla_shim` | 2,42 | 443 | **+55** | 5 |
| `mtk-neuron_shim` | 3,94 | 272 | **+55** | 7 |
| `nnapi-reference` | 18,28 | 58 | **0** | 0 |

Em execuções repetidas houve variação térmica/carga: mdla 2,4–3,7 ms (293–443 GOPS),
neuron 2,9–5,1 ms (212–367 GOPS), referência 18–50 ms (21–58 GOPS).
O ganho é de **7,5× a 13,6×** sobre a CPU de referência.

O contador `apu_ipi` (GICv3 323, mailbox AP→APU) subiu ~55–58 nos shims MediaTek e **não subiu**
no `nnapi-reference`. Isso é a prova direta de que a inferência passou pelo firmware da APU.
O tempo de CPU do processo do HAL ficou em ~5–7 ticks (50–70 ms) para 50 ops, compatível com
despacho para hardware, não com execução do GEMM na CPU.

## FP32 e FP16

- `FULLY_CONNECTED` **fp32** em `mtk-mdla_shim`: `Compilation_finish` retorna **4 (BAD_DATA)**.
  O log de target report explica: `EDPA: unsupported operation`, `MVPU: Can't find mvpu op ... opcode(9)`,
  e `Unsupported input/output operand data type for mtk-mdla`.
- `mtk-neuron_shim` aceita fp32, mas o log mostra `OPENCL_ICD_LOADER`, `CmdL ... Mali-G720 MC7`
  e `ged_boost_gpu_freq`: é **fallback de GPU/CPU (NVM)**, não MDLA. O tempo é pior que a CPU
  (13–27 ms vs 2–3,6 ms para 2048²).
- **FP16**: a tentativa de probe passou o tipo errado no `setInput` (bug do teste), resultando em
  `BAD_DATA`. Não há conclusão. O compilador NIR tem suporte a fp16 (`--relax-fp32`), mas isso
  precisa ser medido com um probe corrigido.

## Dimensões dinâmicas

Modelo `FULLY_CONNECTED` int8 com entrada `[0, 1024]` (dimensão desconhecida) e execução com
`[1, 1024]`:

| Device | Resultado |
|---|---|
| `mtk-mdla_shim` | `compile_err=4` |
| `mtk-neuron_shim` | `compile_err=4` |
| `nnapi-reference` | OK (`ok=20/20`) |

Ou seja: **os shims MediaTek rejeitam dimensões dinâmicas** nesse caso. Isso é um bloqueio forte
para decodificação autoregressiva com comprimento de sequência variável (KV cache crescendo).

## Cadeia multi-op (FC → ADD → SOFTMAX)

Modelo com `FULLY_CONNECTED` (64×64), `ADD` com bias broadcasting e `SOFTMAX`:

| Device | Resultado |
|---|---|
| `mtk-mdla_shim` | `compile_err=4` (fp32 não suportado) |
| `mtk-neuron_shim` | `run_rc=0` |
| `nnapi-reference` | `run_rc=0` |

A cadeia só compila no agregador `mtk-neuron`, que tem fallback. Não foi provado que ela
executaria inteira na MDLA (o fp32 já falha isoladamente).

## Conclusões da etapa

1. **A NPU é acessível por programa próprio via NNAPI**, sem SDK proprietário.
2. **Int8 GEMM é acelerado de verdade** (~7,5–13,6× a CPU) e passa pela APU (IRQ).
3. **FP32 não roda na MDLA**; o agregador cai em GPU/CPU.
4. **Dims dinâmicas não são suportadas** nos shims MediaTek.
5. A consulta de ops do `mtk-mdla` é inconsistente; validar por execução, não pela query.
