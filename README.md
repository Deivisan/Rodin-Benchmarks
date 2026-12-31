# Rodin Benchmarks

Benchmarks e investigações de hardware relatadas e reproduzíveis do **POCO X7 Pro (rodin)** —
MediaTek Dimensity 8400-Ultra (MT6899), Mali-G720 MC7, NPU/APU MediaTek de 8ª geração —
mais um legado claramente separado do POCO X5 5G.

Mantido por Deivison Santana ([**@Deivisan**](https://github.com/Deivisan)). Textos em PT-BR.

## Índice

| Pasta | Conteúdo | Data / condições |
|---|---|---|
| [`gaming/`](gaming/) | Bancada versionada PSP, gráficos e jogos: homebrew original, manifestos e comparação entre pilhas | 2026-12-31 · prova funcional de bancada, sem FPS físico |
| [`apu-npu-investigation-2026-12-05/`](apu-npu-investigation-2026-12-05/) | Investigação completa da NPU/APU via NNAPI: hardware/drivers, runtime/SDK NeuroPilot, matriz de ops, compatibilidade de modelos, GGUF/llama.cpp, benchmarks NNAPI/MNN/ncnn + logs e fontes dos probes C | 2026-12-05 · kernel 6.6.144, Android 17 + chroot Arch |
| [`hardware-audit-2026-12-07/`](hardware-audit-2026-12-07/) | Auditoria completa de hardware e IA: inventário medido (CPU/GPU/RAM/sistema), reverificação NNAPI e Vulkan, investigação Nemotron 3.5 ASR PT-BR e motores ASR alternativos, com evidências brutas | 2026-12-07 · kernel 6.6.163; carga de fundo alta (~15) declarada no relatório |
| [`model-npu-study-2026-12-10/`](model-npu-study-2026-12-10/) | Estudo **sem inferência** (aparelho quente): seleção de modelos LiteRT/Whisper com estimativas ancoradas no baseline, blobs crDroid 13.2 (HyperOS OS3.0.304 → OS4.0.2), LiteRT Analytical aceitando MT6899 no compilador, formato correto p/ ASR na NPU, mapa open-source × fechado e inventário local de versões Neuron | 2026-12-10 · nenhuma medição nova; números marcados como MEDIDO/CARD/HIPÓTESE |
| [`drivers-backup-manifest/`](drivers-backup-manifest/) | README + `MANIFEST-sha256.txt` do pacote local de drivers/binários (probes APU, ICD Vulkan Mali, llama-bench, builds ncnn/MNN) coletado antes da troca de ROM | 2026-12-06 · os binários (226 MB, incl. libs vendor proprietárias) **não** são redistribuídos aqui |
| [`legacy-poco-x5-2026-03-13/`](legacy-poco-x5-2026-03-13/) | ⚠️ **Outro aparelho:** POCO X5 5G (Snapdragon 695, Adreno 619) — sysbench/memória/runtimes e baseline pré-kernel. Não mistura com os resultados do rodin | 2026-03-13 · moonstone |

## Resultados principais (rodin)

| Teste | Resultado medido | Fonte |
|---|---|---|
| NNAPI `FULLY_CONNECTED` int8 128×2048×2048 — `mtk-mdla_shim` | **443 GOPS** (2,42 ms/op), ~7,5–13,6× a CPU de referência; `apu_ipi` sobe só nos shims MediaTek | 2026-12-05 |
| NNAPI FC int8 (reverificação) | mediana **647 GOPS** vs 126 GOPS CPU-ref, sob carga de fundo | 2026-12-07 |
| llama.cpp CPU — Qwen3.5-0.8B Q4_K_M, 8 threads | prefill **104,3 tok/s** · decode **24,4 tok/s** | 2026-12-05 |
| MNN CPU — Qwen3-0.6B | 53,7/12,0 tok/s; com `-pg` 141,1/17,8 tok/s | 2026-12-05 |
| ncnn Vulkan CNN — Mali-G720 | squeezenet 19,1 ms · mobilenet 30,2 ms · googlenet 41,9 ms | 2026-12-05 |
| ncnn Vulkan LLM / CPU LLM | ❌ trava no Mali (`futex_wait`) / decode 0,18 tok/s (sintético) | 2026-12-05 |
| FP32 na MDLA · dims dinâmicas · INT4 via NNAPI | ❌ não suportado | 2026-12-05 |
| ASR local (whisper/Nemotron/sherpa) | ❓ não executado no aparelho — sem binário/modelo/áudio de teste; viabilidade investigada no relatório de 2026-12-07 | 2026-12-07 |

## Como reproduzir

Os comandos exatos, versões (HAL NNAPI 8.2.6, kernel, feature level), fontes dos probes
(`evidence/probes/*.c`) e logs brutos estão em cada pasta. Comece por:

- [`hardware-audit-2026-12-07/RELATORIO-2026-12-07.md`](hardware-audit-2026-12-07/RELATORIO-2026-12-07.md) — relatório consolidado A–K
- [`apu-npu-investigation-2026-12-05/README.md`](apu-npu-investigation-2026-12-05/README.md) — resumo executivo da NPU

## Notas de método

- Números são **fim a fim** (incluem binder/HAL/cópias), não apenas o array de MACs.
- Resultados sem controle de temperatura/carga são ordens de grandeza — cada documento declara suas condições.
- Alegações de terceiros (cards de modelo, provedores de nuvem) são marcadas como tal e não são resultados deste repositório.
- Binários vendor proprietários (MediaTek) não são redistribuídos; apenas hashes e documentação.
