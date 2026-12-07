# 07 — Limitações, riscos e o que mudaria a conclusão

## Limitações técnicas observadas

### 1. DMA-BUF bloqueado por SELinux

O HAL tenta alocar buffers do heap `system` e recebe negação:

```
avc: denied { read } for name="system" dev="tmpfs" ... scontext=u:r:mtk_hal_neuralnetworks:s0
    tcontext=u:object_r:dmabuf_system_heap_device:s0 tclass=chr_file
E/DMABUFHEAPS: No ion heap of name system exists
E/neuron: Unable to allocate from DMA-BUF heap: system
W/neuron: Android DMM failed to allocate dma buffer! Fallback to allocate ordinary buffer
```

Consequência: o caminho testado usa buffers comuns e cópia, não zero-copy. Isso infla latência
e explica parte do custo em M=1. Não é um bug do probe: a negação ocorre no processo do HAL.
Corrigir isso exige política SELinux/vendor, o que está fora do escopo read-only.

### 2. Fallback silencioso no `mtk-neuron_shim`

O device agregador aceita qualquer grafo e pode executar em:
- MDLA (NPU),
- MVPU (vetorial),
- EDPA (pós-processamento),
- GPU via OpenCL/CmdL,
- CPU (NVM).

O log mostra `OPENCL_ICD_LOADER`, `CmdL ... Mali-G720 MC7` e `ged_boost_gpu_freq` ao compilar
fp32. Portanto, “funcionou no mtk-neuron” **não** prova uso da APU. Só a combinação
`mtk-mdla_shim` + int8 + IRQ `apu_ipi` prova.

### 3. Dimensões dinâmicas

Os shims MediaTek rejeitam `dimension=0` (`compile_err=4`). Isso impede:
- sequência variável,
- KV cache crescente,
- batch dinâmico.

Recompilar por token custa 0,2–5,4 s — inviável.

### 4. INT4 e formatos proprietários

NNAPI não tem `OperandCode` INT4. O compilador MDLA5 tem caminhos 4-bit
(`--mdla5-wt-pruned`, `16a4w`), mas isso é acessível apenas pelo pipeline offline/proprietário
(`ncc-tflite` → `.dla` → Neuron Runtime), não por um app via NNAPI.

### 5. Dependência de versão

- HAL/NNAPI: 8.2.6, feature level 8 (Android 17).
- SDK público: NeuroPilot Express 8.0.8 (compilador `mtk_neuron` 8.2.23).
- `mtk_converter` 8.13.0.
- Qualquer mudança de OTA pode alterar ABI/comportamento. O `.dla` é dependente de versão de
  hardware e software (a própria doc da MediaTek diz isso).

### 6. Ruído e potência

As medições variaram até ~2× entre execuções (carga de UI, DVFS, thermal). Não houve controle de
temperatura nem medição de watts. Números de GOPS devem ser lidos como ordem de grandeza, não
como benchmark de laboratório.

## Riscos de segurança operacional

| Ação | Risco | Decisão |
|---|---|---|
| `ioctl` em `/dev/apusys` | formato proprietário; pode travar o firmware/APU | **não feito** |
| Escrever em `/dev/apusys*` | corromper comandos/firmware | **não feito** |
| `rmmod apusys`/`sapu` | derrubar NNAPI/câmera/áudio | **não feito** |
| Alterar frequência/tensão | instabilidade térmica | **não feito** |
| `setenforce 0` | reduz segurança do sistema | **não feito** |
| Substituir libs vendor | quebrar HAL/OTA | **não feito** |
| Props de debug | alteração de configuração temporária | feito e revertido para `false` |

As três propriedades usadas (`debug.neuron.runtime.ShowExecPlan`, `ShowTargetReport`,
`EnableProfiler`) são de debug, não persistentes, e foram revertidas. Nenhum nó `/dev` foi aberto
diretamente pelo probe.

## O que não foi possível confirmar (e por quê)

| Item | Falta |
|---|---|
| FP16 na MDLA | probe com tipo de operando errado; refazer |
| BATCH_MATMUL/SELECT | modelo de teste rejeitado no `Model_finish`; assinatura/opcode a validar |
| `.dla` ponta a ponta | compilador é x86-64; falta rootfs x86-64 para `qemu`; modelo TFLite de teste |
| APK sandboxed | não foi empacotado um APK; o probe é processo nativo |
| Potência/temperatura | sem medidor; só sensores térmicos |
| Sustained | não houve teste >30 s |
| 4-bit | sem acesso ao pipeline offline compilado para MT6899 |

## O que mudaria a conclusão

1. **Um `.litertlm`/`.dla` oficial para MT6899** (ou um conversor funcional GGUF→DLA):
   viabilizaria testar LLM na NPU e medir tokens/s real.
2. **Correção da política DMA-BUF** no vendor: reduziria overhead e poderia tornar M=1 viável.
3. **Suporte a dimensões dinâmicas** no shim: requisito para KV cache.
4. **Exposição de INT4 via NeuronAdapter/NNAPI**: requisito para pesos 4-bit.
5. **BATCH_MATMUL confirmado**: requisito para atenção eficiente.
6. **Um backend llama.cpp/ggml para Neuron/NNAPI**: o trabalho de integração que hoje não existe.

Enquanto isso, a resposta curta é: **a NPU é acessível e acelera int8 GEMM, mas não é um
acelerador utilizável para LLMs neste aparelho hoje.**
