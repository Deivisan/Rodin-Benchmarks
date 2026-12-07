# 04 — Que modelos e operações são viáveis

## Critério

A pergunta não é “existe um operador”, e sim “a cadeia inteira compila e executa em um alvo
acelerado, sem cair em CPU/GPU”. A matriz de ops (`03`) mostra que:

- `mtk-mdla_shim` só aceitou **int8** no teste; fp32 falha na compilação.
- `mtk-dsp_shim` não tem GEMM (`FULLY_CONNECTED`) e cobre um subconjunto elementwise.
- `mtk-neuron_shim` aceita tudo porque agrega MDLA+MVPU+GPU+CPU (fallback).

Logo, “roda no mtk-neuron” **não** significa “roda na NPU”.

## 4.1 LLMs (decoder-only)

Operações necessárias e situação medida:

| Bloco | Operações NNAPI | Situação |
|---|---|---|
| Embedding | `GATHER` | suportado em dsp/neuron; mdla reporta 0 (query suspeita) |
| Q/K/V, O, MLP | `FULLY_CONNECTED` / `BATCH_MATMUL` | FC int8 OK na MDLA; **BMM não confirmado** (modelo de teste rejeitado) |
| Multi-head / GQA | `RESHAPE`, `TRANSPOSE`, `SLICE`, `CONCATENATION` | suportados em dsp/neuron; **dims fixas** |
| RoPE | `SLICE`, `CONCATENATION`, `MUL`, `ADD` | suportados em dsp/neuron (compor) |
| RMSNorm/LayerNorm | `MEAN`, `SUB`, `MUL`, `ADD`, `RSQRT` | `MEAN` só em neuron; `RSQRT` não testado; composição possível, mas muitos ops |
| Attention | `SOFTMAX`, `BATCH_MATMUL` | `SOFTMAX` OK; **BMM não confirmado** |
| SwiGLU | `FULLY_CONNECTED`, `LOGISTIC`, `MUL` | `LOGISTIC`/`MUL` só em neuron; MDLA não reporta |
| KV cache | `CONCATENATION`, `SLICE`, `RESHAPE` | ops existem, mas **dims dinâmicas falham** |
| Amostragem | `SOFTMAX`, `TOPK`, `GATHER` | parcial; não é o gargalo |

Bloqueios concretos:

1. **Sem dimensões dinâmicas** nos shims MediaTek: o comprimento da sequência e o KV cache
   crescente não podem variar sem recompilar. Recompilar a cada token é inviável
   (compilação medida: 0,2–5,4 s).
2. **BATCH_MATMUL não confirmado**: sem ele, atenção multi-head precisa ser decomposta em
   dezenas de `FULLY_CONNECTED`/`RESHAPE`, com shapes fixos e overhead por op.
3. **INT4 indisponível na NNAPI**: pesos 4-bit do GGUF não podem ser expressos. É preciso
   dequantizar para int8/fp32, multiplicando memória e banda.
4. **FP32 não roda na MDLA**: se o modelo não for quantizado, o `mtk-neuron` cai em GPU/CPU.
5. **Sem runtime autoregressivo**: NNAPI não tem loop de decodificação, sampling, tokenizer,
   máscara causal incremental. Tudo isso teria de ser feito pelo app, orquestrando execuções.

**Veredito:** não é viável hoje executar um LLM decoder-only na APU via NNAPI de forma prática.
É experimentalmente possível montar um bloco fixo (FC+ADD+SOFTMAX) no `mtk-neuron`, mas ele
não é a APU pura e não cobre o loop autoregressivo.

## 4.2 Quantização

| Formato | NNAPI | Medido | Observação |
|---|---|---|---|
| FP32 | `TENSOR_FLOAT32` | OK no neuron (fallback), **falha na MDLA** | MDLA exige quantizado no teste |
| FP16 | `TENSOR_FLOAT16` (tipo 8) | **não confirmado** (bug no probe) | compilador tem `--relax-fp32` |
| BF16 | não existe tipo NNAPI | — | só via formato proprietário |
| INT8 | `TENSOR_QUANT8_ASYMM(_SIGNED)` | **OK, correto, acelerado** | per-tensor testado |
| UINT8 | idem (zero point 128) | OK | é o mesmo caminho int8 |
| INT16 | `TENSOR_QUANT16_SYMM/ASYMM` | não testado | existe na API |
| INT4 | **não existe** | — | compilador MDLA5 tem `16a4w`/`wt-pruned` |
| Per-tensor | OK | testado | scale/zero point |
| Per-channel | API `setOperandPerChannelQuantParams` | não testado | suportado pelo adapter/SDK |
| Formato proprietário | DLA (`.dla`) | não testado | compilador offline; runtime vendor |

Evidência de 4-bit no compilador (strings): `--mdla5-wt-pruned`, `--split-16a4w-conv-oc`,
`The weight of given model has been pruned for MDLA5.x`. Isso indica que o **hardware/compilador**
sabe lidar com pesos 4-bit, mas **não há caminho público via NNAPI** para um app entregar INT4.

## 4.3 Outros modelos

| Categoria | Modelos | Situação | Motivo |
|---|---|---|---|
| Classificação | MobileNet, EfficientNet, ResNet | **viável** | CONV/DWCONV/POOL/FC; melhor no `mtk-neuron`; quantizar int8 |
| Detecção | YOLO, SSD | **viável com ressalvas** | ops de pós-processamento (NMS/TOPK) podem cair em CPU |
| Segmentação | DeepLab, MobileSAM | **parcial** | conv OK; atenção do SAM depende de BMM |
| Visão geral | ViT | **parcial** | atenção/BMM e dims dinâmicas |
| Áudio/ASR | Whisper | **parcial** | encoder conv OK; decoder transformer tem os mesmos limites de LLM |
| VAD/eventos | modelos CNN pequenos | **viável** | conv/elementwise |
| Embeddings | sentence-transformers compactos | **viável** | FC/MEAN/softmax; int8 |
| Difusão | Stable Diffusion / variantes | **inviável na prática** | UNet com atenção+BMM, muitos ops, memória; sem pipeline |
| LLM | Llama/Qwen/Gemma/Phi/SmolLM | **inviável hoje** | ver 4.1 e `05` |

## 4.4 O que foi realmente executado

- `FULLY_CONNECTED` int8: executado em `mtk-mdla` e `mtk-neuron`, resultado correto.
- `FULLY_CONNECTED` fp32: executado só em `mtk-neuron` (fallback), lento.
- Cadeia `FC → ADD → SOFTMAX`: executada em `mtk-neuron` e `nnapi-reference`; falhou na MDLA.
- Enumeração/consulta de ops: todos os alvos.
- **Nenhum modelo de visão/áudio real** foi executado (não havia `.tflite` no device e o foco
  era LLM/APU). A classificação “viável” acima é inferência a partir da matriz de ops, não medição.

## 4.5 Recomendação de arquitetura (se o objetivo for NPU)

Para visão/embeddings em int8, o caminho é:

```
TFLite (ou NNAPI model) → Neuron delegate / NNAPI → mtk-mdla (int8) → APU
```

Para LLM, o único caminho oficial seria LiteRT-LM/NeuroPilot com um `.litertlm` compilado para
o SoC — e **não existe modelo público para MT6899**. O caminho caseiro (NNAPI op a op) esbarra
em INT4, dims dinâmicas e BMM.
