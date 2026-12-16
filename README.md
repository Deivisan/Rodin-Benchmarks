# Rodin Benchmarks

O que dá para rodar **no POCO X7 Pro** com qualidade suficiente para usar de verdade?
São três perguntas diferentes: quanto o motor processa, se o modelo acerta a tarefa e se o aparelho sustenta a carga. Nenhuma se responde só com tokens por segundo.

**Revisão de 16/12/2026** · [Auditoria dos resultados e binários](docs/auditoria-2026-12-16.md) · [Protocolo e casos de teste](docs/protocolo-rodin.md) · [Pendências](https://github.com/Deivisan/Rodin-Benchmarks/issues) · [O que mudou](CHANGELOG.md)

> **Antes de repetir:** a sessão ASR de 07/12 foi interrompida após aquecimento e reinício. O registro chegou a 94,211 °C no sensor de CPU. O script histórico não interrompe a inferência se o sensor falhar. Não repetir carga longa nem ensaio em todos os núcleos sem validar a proteção térmica. Esta revisão analisou arquivos e fontes públicas, sem executar novos testes no telefone.

## O que já se mediu

| Caminho | Resultado histórico | O que isso não prova |
|---|---|---|
| CPU · [llama-bench, 05/12](apu-npu-investigation-2026-12-05/evidence/benchmarks.txt) | Qwen3.5-0.8B Q4_K_M, 8 threads: **104,29 tok/s** no prefill de 64 tokens e **24,39 tok/s** na geração de 32 | Tempo até a primeira palavra no chat, ferramenta correta, 2B ou outra versão |
| NPU · [FC quantizada, 05/12](apu-npu-investigation-2026-12-05/06-benchmarks.md) e [07/12](hardware-audit-2026-12-07/evidence-nnapi-rerun-2026-12-07.txt) | MDLA 443 GOPS no controle e mediana de 647 na segunda sessão. Matriz fixa, 128 linhas. | LLM via NeuroPilot, equivalência numérica completa ou ganho por token. Com uma linha o ganho não foi consistente. |
| CPU · [MNN](apu-npu-investigation-2026-12-05/08-backend-benchmarks.md) | Qwen3-0.6B: pp64 53,73 e tg32 11,98 tok/s. No ensaio combinado: 141,12 e 17,80. | Comparação direta com outro modelo ou com testes separados |
| GPU · [ncnn/Vulkan](apu-npu-investigation-2026-12-05/08-backend-benchmarks.md) | CNN executou no Mali-G720 MC7; o LLM sintético travou. O teste sintético de CPU entregou 0,18 tok/s de decode. | Que todo LLM Vulkan falha ou que a GPU vence a CPU |
| Voz PT-BR · [ASR parcial](asr-benchmarks-2026-12-07/STATUS-PARCIAL.md) | Nemotron 3.5 ASR INT4 no WebGPU e Parakeet TDT v3 INT8 na CPU. Em uma amostra de ~60 s, WER 18,40% e 10,40%, respectivamente. | Ranking geral de ASR, consumo sustentado ou resultado do Whisper |

## Mapa dos registros

| Pasta | Escopo |
|---|---|
| [Investigação da NPU/APU, 05/12](apu-npu-investigation-2026-12-05/README.md) | Android 17 e Arch Linux ARM em chroot, kernel 6.6.144. Probes C, NNAPI, SDK, MNN, ncnn e llama.cpp. |
| [Manifesto de drivers, 06/12](drivers-backup-manifest/README.md) | [Hashes](drivers-backup-manifest/MANIFEST-sha256.txt) do inventário anterior à troca de ROM. Não redistribui drivers proprietários. |
| [Auditoria de hardware, 07/12](hardware-audit-2026-12-07/RELATORIO-2026-12-07.md) | Kernel 6.6.163, carga de fundo alta. O trecho sobre voz antecede o laboratório ASR. |
| [Preparação, 07/12](tools/PREPARACAO.md) | Versões e hashes dos pacotes preparados. Disponibilidade não equivale a execução. |
| [Laboratório ASR, 07/12](asr-benchmarks-2026-12-07/STATUS-PARCIAL.md) | [Ambiente](asr-benchmarks-2026-12-07/DEVICE-ENVIRONMENT.md), [corpus](asr-benchmarks-2026-12-07/AUDIO-CORPUS.md) e medições parciais. |
| [Legado POCO X5 5G](legacy-poco-x5-2026-03-13/) | Snapdragon 695 / Adreno 619. Não entra nas tabelas do Rodin. |

## Próxima decisão

Começar com CPU, 0,8B como referência e 2B como candidato. Primeiro verificar a resposta e quando **não** chamar uma ferramenta. Só então comparar tempo e memória com Vulkan. Para a NPU, o próximo passo é validar um grafo pequeno e saídas não saturadas, não converter todo o modelo às cegas.

[Protocolo para a próxima rodada](docs/protocolo-rodin.md) · [Deivison Santana](https://github.com/Deivisan)
