# NPU/APU do POCO X7 Pro (Dimensity 8400-Ultra, MT6899) — investigação

Data: 2026-12-05. Ambiente: Android 17 host + Arch Linux ARM em chroot (mesmo kernel).
Todo o trabalho foi somente leitura, exceto: (a) execução de binários de teste próprios via NNAPI;
(b) três propriedades de debug `debug.neuron.runtime.*` ligadas durante um teste e revertidas para `false`;
(c) limpeza de logcat não foi feita.

## Resumo executivo

**Sim, a NPU é acessível por um programa independente — pela API pública NNAPI do Android.**
Um binário próprio (ELF aarch64, sem APK) enumerou 4 dispositivos NNAPI: `mtk-dsp_shim`,
`mtk-mdla_shim`, `mtk-neuron_shim` (tipo 4 = ACCELERATOR) e `nnapi-reference` (CPU).
Modelos int8 (`FULLY_CONNECTED`) compilaram e executaram nos três shims MediaTek, com resultado
correto. Em GEMM int8 128×2048×2048 o `mtk-mdla_shim` fez ~2,4–3,7 ms/op (~290–440 GOPS),
contra ~18–50 ms do `nnapi-reference` (~21–58 GOPS): **7,5× a 13,6× mais rápido**.
O contador de interrupção `apu_ipi` subiu ~55 por 50 inferências nos shims MediaTek e **ficou
constante no `nnapi-reference`**, provando que o trabalho saiu da CPU e passou pelo firmware da APU.

**Mas isso não responde “LLM na NPU” com sim.** Os limites são concretos:

- `FULLY_CONNECTED` **fp32 é rejeitado pela MDLA** (`ANEURALNETWORKS_BAD_DATA` no `Compilation_finish`).
  O device `mtk-neuron_shim` aceita fp32, mas cai em fallback de GPU/CPU (OpenCL/Mali no log).
- **Dimensões dinâmicas não compilam** nos shims MediaTek (erro 4); só no `nnapi-reference`.
- **INT4 não existe na API NNAPI** (o `OperandCode` termina em 15/MODEL). O compilador MediaTek
  tem caminhos de pesos 4-bit (`--mdla5-wt-pruned`, `16a4w`), mas isso não é exposto ao app via NNAPI.
- **Não existe backend MediaTek/APU no llama.cpp** (o fonte não tem nenhuma referência a
  MediaTek/NeuroPilot/Neuron; backends disponíveis: CPU, Vulkan, OpenCL, Hexagon, ET etc.).
  GGUF não é aceito direto e não há conversor GGUF→formato MediaTek.
- Os caminhos oficiais de LLM em NPU **não listam MT6899**: LiteRT-LM (NPU) lista MT6989 e MT6991;
  ExecuTorch/MediaTek backend lista D9300 e D9400. O SDK público NeuroPilot Express 8.0.8, porém,
  **tem presets para mt6899** (`edpa1.2`, `mdla5.3`, `mvpu2.5`) — ou seja, o compilador suporta o SoC,
  mas falta o pipeline/modelo LLM pronto e o runtime acessível a apps.

Baseline de comparação: o mesmo aparelho roda **Qwen3.5-0.8B Q4_K_M a 24,4 tok/s de decode
(104 tok/s de prefill) na CPU com 8 threads** (llama.cpp). Qualquer solução NPU para LLM teria de
superar isso — e hoje não há runtime que execute o modelo na APU.

## O que foi confirmado

| Fato | Evidência |
|---|---|
| APU presente, firmware RV33 carregado, partições `apusys`/`mvpu_algo` | `01-hardware-and-drivers.md`, `evidence/device-inventory.txt` |
| Serviços APUWare AIDL V5 e NNAPI HAL ativos | `service list`, manifests VINTF, `evidence/services.txt` |
| Pilha Neuron completa no vendor (adapter, runtime, NIR, MDLA/MVPU/EDPA) | `evidence/libraries.txt` |
| NNAPI enumera 3 aceleradores MediaTek, feature level 8 | `evidence/nnapi-devices.txt` |
| Inferência int8 real na APU, correta e acelerada | `06-benchmarks.md`, `evidence/benchmarks.txt` |
| IRQ `apu_ipi` só sobe nos shims MediaTek | `evidence/benchmarks.txt` |
| Compilador offline público com preset MT6899 | `02-runtime-and-sdk.md`, `evidence/sdk.txt` |
| Ausência de backend APU no llama.cpp | `05-llm-and-gguf.md` |

## O que NÃO foi confirmado

- Execução de **FP16** nos shims (a tentativa de probe tinha erro de tipo; repetir).
- **BATCH_MATMUL** e **SELECT** na NPU (o modelo de teste não passou no `Model_finish`; assinatura
  ou opcode precisam de reteste com o header atual).
- Uso por **APK sandboxed** (o teste foi um processo nativo próprio; a API é a pública NNAPI, mas
  faltou validar o namespace do linker de um app comum).
- **Consumo/temperatura** sob carga (não há medidor de energia exposto; só `thermal_zone`).
- Execução do compilador offline neste aparelho (binário é x86_64; há `qemu-x86_64`, mas falta
  um sysroot x86_64 com glibc para rodá-lo).
- Execução ponta a ponta de um `.dla` offline no MT6899.
- Desempenho sustentado (>30 s) e potência.

## Matriz final

| Capacidade | Resultado | Evidência |
|---|---|---|
| Driver APU carregado | **CONFIRMADO** | `lsmod`: `apusys`, `apu_top`, `sapu` |
| Dispositivo de usuário | **CONFIRMADO** | `/dev/apusys`, `/dev/apuext`, `/dev/apusys_apummu`, `/dev/apusys_sapu` |
| Firmware APU | **CONFIRMADO** | header `tinysys-apusys-RV33_A` na partição `apusys_a` |
| APUWare AIDL | **CONFIRMADO** | `INeuronApusys/default` V5, `IApuwareUtils/default` V1 |
| NNAPI shim | **CONFIRMADO** | 3 serviços `android.hardware.neuralnetworks.IDevice/*` |
| Acesso por aplicação própria | **CONFIRMADO** | probe nativo via `libneuralnetworks.so` (APEX) |
| Compilador on-device | **CONFIRMADO** | logs `ExecutionPlan ... compilation finished successfully on mtk-neuron` |
| Compilador offline p/ MT6899 | **CONFIRMADO (preset)** | NeuroPilot Express 8.0.8: `"mt6899": ["edpa1.2","mdla5.3","mvpu2.5"]` |
| Execução int8 | **CONFIRMADO** | FC int8 correto; ~290–440 GOPS em batch 128 |
| Execução fp32 na MDLA | **NÃO SUPORTADO** | `compile_err=4` em `FULLY_CONNECTED` fp32 |
| Execução fp16 | **NÃO CONFIRMADO** | probe com erro de tipo; repetir |
| Dimensões dinâmicas | **NÃO SUPORTADO** | `compile_err=4` nos shims MediaTek |
| INT4 via NNAPI | **NÃO SUPORTADO** | não há `OperandCode` INT4 |
| 4-bit no compilador | **PARCIALMENTE CONFIRMADO** | strings `--mdla5-wt-pruned`, `16a4w` |
| ONNX na APU | **PARCIALMENTE CONFIRMADO** | via conversor NeuroPilot (não testado ponta a ponta) |
| GGUF na APU | **NÃO SUPORTADO** | sem conversor/backend; llama.cpp sem backend MTK |
| LLM autoregressivo | **NÃO SUPORTADO hoje** | ops parciais, sem runtime, dims dinâmicas falham |
| Tokens/s na NPU | **NÃO MEDIDO** | não há backend LLM para a APU |
| Tokens/s na CPU (baseline) | **MEDIDO** | 24,4 tok/s decode, 104 tok/s prefill (0,8B Q4_K_M, 8 threads) |

## Benchmarks de backends alternativos (2026-12-05, parcial)

Sessão nova com MNN, ncnn, Vulkan e probe de convolução na NPU. Resultados em
`08-backend-benchmarks.md`; logs em `evidence/backend-bench-20261205/`.

- **MNN CPU** (Qwen3-0.6B-MNN, 8 threads): pp64 **53,7 tok/s**, tg32 **12,0 tok/s**;
  com `-pg 64,32`: **141,1 / 17,8 tok/s**. Abaixo do baseline llama.cpp (104,3 / 24,4) neste
  build; falta rebuildar com as flags recomendadas do MNN Chat.
- **ncnn Vulkan** no Mali-G720: CNN **funciona** (squeezenet 19,1 ms; mobilenet 30,2 ms;
  googlenet 41,9 ms). O **LLM Vulkan trava** no `qwen3_0.6b` (futex, sem prefill/decode),
  mesmo sem cooperative matrix e com FP16; precisa de reteste.
- **ncnn CPU LLM sintético**: prefill 17,8 tok/s e decode 0,18 tok/s — caminho CPU não
  utilizável nesta versão.
- **NPU `CONV_2D` int8**: probe novo compila na MDLA/neuron mas retorna saída zerada e
  `apu_ipi` delta 0; o `nnapi-reference` dá BAD_DATA. O probe ainda está errado (padding/shape);
  **não há conclusão** sobre convolução na APU.
- Meta: corrigir o probe, destravar o LLM Vulkan do ncnn, rebuildar MNN com
  `MNN_CPU_WEIGHT_DEQUANT_GEMM`, testar ExecuTorch/LiteRT e voz/áudio em outro momento.

## Próximas etapas (ordem de custo/benefício)

1. Repetir o probe com header NNAPI atual e assinatura correta de `BATCH_MATMUL`/`SELECT`; testar
   FP16 e quantização per-channel.
2. Empacotar o probe em um APK mínimo (NNAPI NDK) para provar o caminho de app sandboxed.
3. Rodar `ncc-tflite`/`nir-compilation-service` do SDK sob `qemu-x86_64` com um rootfs x86_64 e
   compilar um `.tflite` pequeno para `mdla5.3`; executar o `.dla` no device via
   `libneuronusdk_adapter.mtk.so`.
4. Testar um bloco transformer quantizado (FC+ADD+MEAN+SOFTMAX+BMM) no `mtk-mdla_shim`, com
   shapes fixos, e medir latência por token hipotético.
5. Medir potência/temperatura com o medidor do dispositivo, se disponível, e repetir por 60 s.
