# 05 — LLM, GGUF e llama.cpp

## Respostas diretas

1. **GGUF é aceito diretamente pela NPU?** Não. NNAPI não tem operação de “carregar grafo”;
   o modelo é construído op a op pela API. O runtime Neuron aceita rede compilada (`.dla`) ou
   modelo NNAPI/NeuronAdapter; não existe leitor GGUF.
2. **Existe conversor GGUF → formato MediaTek?** Não foi encontrado. O conversor público
   (`mtk_converter`) trabalha com Caffe/PyTorch/ONNX → TFLite; o compilador (`ncc-tflite`/
   `nir-compilation-service`) consome TFLite/MLIR/NUR. GGUF não está na cadeia.
3. **Existe backend público para MT6899?** Para **inferência de LLM**, não. O SDK Express 8.0.8
   tem presets de compilação para `mt6899` (`edpa1.2`, `mdla5.3`, `mvpu2.5`), mas nenhum
   runtime LLM público (llama.cpp/LiteRT-LM/ExecuTorch) lista o MT6899.
4. **NPU só para MatMul?** Sim, na prática: `FULLY_CONNECTED` int8 é o que funciona e acelera.
   Isso não é suficiente para um LLM.
5. **Attention e KV cache?** `BATCH_MATMUL` não foi confirmado (o modelo de teste foi rejeitado);
   `CONCATENATION`/`SLICE`/`RESHAPE` existem, mas **dimensões dinâmicas falham**, então o KV
   cache crescente não é suportado sem recompilação.
6. **Híbrido CPU + NPU?** Tecnicamente possível (NNAPI distribui ops entre devices), mas não há
   backend que faça isso para GGUF. O `mtk-neuron_shim` faz fallback interno para CPU/GPU, o que
   é o oposto de “NPU para MatMul e CPU para o resto” com controle.
7. **Custo de transferência?** Alto no caminho testado: o HAL não consegue alocar DMA-BUF
   (`avc: denied ... dmabuf_system_heap_device`) e cai em “ordinary buffer” com cópia.
   Em GEMV (M=1, 4 MB de pesos) o tempo ficou em ~3–10 ms, dominado por overhead/cópia,
   não por compute.
8. **Ops dinâmicas/sequência variável?** Não nos shims MediaTek: `compile_err=4` com dimensão 0.

## Evidência sobre llama.cpp

O fonte atual do llama.cpp (build 230c2d5) foi clonado e inspecionado:

- backends presentes em `ggml/src`: CPU, BLAS, CANN, CUDA, HIP, Metal, Vulkan, OpenCL,
  Hexagon, ET (ExecuTorch), etc.
- **nenhuma referência a MediaTek, NeuroPilot, Neuron ou APU** em `ggml/src` ou `src`.
- não existe `ggml-mediatek`, `ggml-neuron` nem loader de `.dla`.

Portanto, usar a NPU como backend do llama.cpp exigiria escrever um backend novo, com:
- dequantização GGUF → tensores que o runtime aceite (int8/fp16);
- construção de um grafo NNAPI/NeuronAdapter com shapes fixos;
- gestão de KV cache fora da NPU ou recompilação por token;
- integração com o scheduler do ggml.

Não é “ligar uma flag”; é um projeto de backend inteiro.

## O que os stacks oficiais dizem

| Stack | Suporte NPU MediaTek | MT6899? |
|---|---|---|
| LiteRT-LM (Google AI Edge) | tabela MediaTek NeuroPilot: Gemma3-1B q4 para **MT6989** e **MT6991** | **não** |
| ExecuTorch backend MediaTek | testado/suportado em **D9300 (MT6989)** e **D9400 (MT6991)** | **não** |
| NeuroPilot Express SDK 8.0.8 | compilador com preset **mt6899** | **sim** (compilação) |
| NeuroPilot docs | online compile (TFLite/NNAPI/NeuronAdapter) e offline `.dla`; Neuron Runtime só partição vendor | — |

Interpretação: o compilador conhece o MT6899, mas o **modelo LLM pronto** e o **runtime de app**
não existem para ele. Um `.litertlm` de MT6989 não é compatível com MT6899 (o próprio nome do
arquivo é por SoC; o formato carrega o target).

## Baseline CPU (medido)

`llama-bench` compilado no aparelho, Qwen3.5-0.8B Q4_K_M, 8 threads:

| Teste | Resultado |
|---|---:|
| prefill (pp64) | **104,3 tok/s** |
| decode (tg32) | **24,4 tok/s** |

Extrapolação grosseira (não medida): para a NPU valer a pena em decode, precisaria superar
~24 tok/s com um modelo de ~0,5 GB. O único dado de GEMV na NPU é ~3–10 ms por FC de 4 MB,
o que não permite afirmar tokens/s de um LLM completo — e não há runtime para medir.

## Veredito

**Não é possível, hoje, executar um LLM quantizado na APU do MT6899 por um programa independente.**
O bloqueio não é o driver nem o hardware: é a ausência de um runtime/formato de LLM para este SoC
(INT4, dims dinâmicas, BMM, KV cache) e a ausência de backend no llama.cpp. O que existe é:
int8 GEMM acelerado via NNAPI, útil para CNN/embeddings, não para decodificação autoregressiva.
