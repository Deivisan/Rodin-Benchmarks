# Rodin · protocolo v1 para inferência local

**Plano, não execução.** Alvo: descobrir quando vale responder, chamar uma ferramenta simulada, pedir esclarecimento, recusar por falta de dados ou delegar. [Fontes de modelos e binários](motores-2026-12-16.md) · [Dados históricos](auditoria-2026-12-16.md) · [Casos sintéticos](rodin-pt-1.json).

## 0. Bloqueio térmico antes de qualquer carga

A série de voz teve temperaturas incompatíveis com repetir a carga sem proteção. Nem o número da zona nem o limiar de outro aparelho são transferíveis. **Não usar 90 °C como permissão para continuar.**

1. Identificar o sensor por tipo, unidade e plausibilidade na ROM atual. Distinguir CPU, bateria, GPU e superfície. Confirmar leitura estável e recente, espaço disponível para o processo e ausência de pressão de memória. Sem telemetria confiável, não iniciar. Não encerrar outros apps para fabricar um cenário favorável.
2. Definir antes do teste os limites conservadores adequados àquele aparelho e às políticas do fabricante, crescimento máximo, janela de repouso e prazo por caso. Sem limites justificados, a rodada fica bloqueada. No Android, usar também callbacks de [estado térmico](https://developer.android.com/games/optimize/adpf/thermal). Para o ensaio, começar em NONE e interromper ao sair de NONE. Não confundir headroom com °C nem consultar `getThermalHeadroom` mais de uma vez em dez segundos. `NaN` não é folga.
3. Supervisor **independente** do worker, ativo antes de carregar e durante aquecimento, inferência e espera. Em sensor inválido, leitura obsoleta, subida abrupta, limite, pressão de RAM, timeout ou perda da GPU: parar apenas o worker da bancada, gravar causa e não reiniciar automaticamente. Se o supervisor morrer, o worker não pode continuar indefinidamente. Não alterar governor, limites do sistema ou serviços.
4. Primeiro testar em simulação: sensor ausente, −1, NaN, leitura congelada, estado elevado, processo bloqueado, cooldown vencido e caso normal. Em cada falha não iniciar a próxima etapa. Só depois cabe um caso curto, supervisionado e autorizado. Cada aumento de carga exige nova verificação. Interromper vale mais do que completar a matriz.

## 1. Variar uma coisa por vez

- **A:** referência de CPU, Qwen3.5-0.8B Q4_K_M. **B:** trocar só o modelo por Qwen3.5-2B Q4_K_M. Usar texto puro, sem projetor multimodal. É uma nova série, não reprodução exata do arquivo de 05/12.
- **C:** no mesmo modelo, variar 2 → 4 threads somente se A/B forem estáveis. A antiga coleta com 8 threads não autoriza começar por 8. Depois comparar CPU com e sem KleidiAI mantendo revisão e ABI. Guardar configuração real de compilação.
- **D:** apenas se a GPU do processo for identificada como Mali física, testar offload parcial e depois maior; ler contagem efetiva de camadas, tipo de KV e fallback. Não combinar mudança de ABI com conclusão sobre backend. Se o teste for em app Android, estabelecer antes um controle CPU no próprio app.
- **E:** só para alternativas que passem em qualidade, variar lote lógico, lote físico, FA e contexto, uma dimensão por vez. Testar 4096 antes de 8192 e só aumentar se houver necessidade e memória. Não declarar ganho com contexto truncado. Quantização é outro ensaio, com mesmo modelo-fonte e mesma revisão do conversor.
- **F:** classificador menor ou regra determinística → um modelo maior por vez. Medir com a mesma fila que vai ser usada no dia a dia: custo do roteador, recarga após troca, erro de rota, repetição e latência da correção entram no total.

### Parâmetros propostos, não comandos históricos

Exemplos de argumentos **inertes** para [v1.2.0](https://github.com/ggml-org/llama.cpp/releases/tag/v1.2.0), condicionados à etapa 0. Conferir SHA-256, `--version`, `--help` e `--list-devices` do executável real, não só o nome do pacote. Comparar stdout/stderr com o manifesto. Um campo ausente fica nulo, não preenchido de memória.

```text
llama-bench CPU
-m <GGUF> -dev none -ngl 0 -t 2 -p 64 -n 32 -b 128 -ub 64 -fa off -r 1 -o jsonl

llama-server CPU, uma sessão isolada, modelo Qwen3.5
-m <GGUF> --alias rodin-lab --host 127.0.0.1 --port <PORTA_LIVRE>
-dev none -ngl 0 -t 2 -tb 2 -c 4096 -np 1 -b 128 -ub 64 -fa off
--jinja --chat-template-kwargs '{"enable_thinking":false}'
--no-cache-prompt --cache-ram 0 --seed 42 --temp 0
```

- [`llama-bench`](https://github.com/ggml-org/llama.cpp/blob/v1.2.0/tools/llama-bench/README.md): `-p` e `-n` geram testes separados. `-pg` mede a combinação; não tratá-la como soma dos testes. `-r 1` é só sanidade e não elimina aquecimento. O [código](https://github.com/ggml-org/llama.cpp/blob/v1.2.0/tools/llama-bench/llama-bench.cpp) dimensiona o contexto a partir do ensaio. Não importar `-c` do servidor. Registrar `samples_ns` e `samples_ts`.
- [`llama-server`](https://github.com/ggml-org/llama.cpp/blob/v1.2.0/tools/server/README.md): `-np 1` fixa um slot; `-c` é a janela do contexto, não o tamanho de prompt. `-b` é o lote lógico e `-ub` o físico. Confirmar o tamanho efetivo registrado, cache de prefixos e KV. Se uma combinação for recusada, registrar incompatibilidade, não substituí-la silenciosamente. Isolar processo e porta sem reaproveitar um servidor de uso diário. Verificar `GET /health`, modelo retornado e `GET /props` antes de iniciar o relógio de requisições. Separar inicialização do serviço e primeira resposta.
- Para testar Vulkan: usar apenas o identificador real de GPU listado pelo mesmo binário e comparar, por exemplo, `-ngl 4` contra 0. Repetir o controle com o mesmo binário; não copiar índices de GPU de outro equipamento. A camada solicitada não garante operação executada na GPU. Guardar banner, driver, extensão, fallback e erro de saída.
- Temperatura zero é **controle de protocolo**, não a receita ideal de chat. Testar chat também com a [configuração do modelo](https://huggingface.co/Qwen/Qwen3.5-2B), registrando amostragem, seed e template. Thinking ligado e desligado são séries separadas. Para outros modelos, não assumir o mesmo campo de template. FA off é um controle, não recomendação universal.

## 2. Casos de PT-BR e ferramentas

[`rodin-pt-1.json`](rodin-pt-1.json) tem 16 casos sintéticos e 2 schemas. São um teste rápido de regressão, não uma avaliação final. O executor deve esconder `expect` e os demais casos. Não enviar dados reais, não conectar a ferramentas reais, não executar texto livre.

1. Enviar `policy` como mensagem de sistema e somente `prompt` do caso como mensagem de usuário. No percurso nativo usar `POST /v1/chat/completions` com `model: rodin-lab`, `tools` do JSON, `tool_choice: auto`, `parallel_tool_calls: false`, `stream: true`, `temperature: 0` e `max_tokens: 128`. Reiniciar contexto entre casos. Registrar se o [parser de ferramenta](https://github.com/ggml-org/llama.cpp/blob/v1.2.0/docs/function-calling.md) é nativo ou genérico.
2. Reunir fragmentos SSE por índice da chamada, terminar a resposta e só então interpretar `arguments` como JSON estrito. Rejeitar campos duplicados, extras, tipos errados, códigos ausentes da fixture, moedas idênticas ou chamada desconhecida. Não converter strings numéricas em inteiros. Para `call`, exigir uma única chamada, nome e argumentos exatamente iguais ao gabarito após normalizar a ordem das chaves. Um JSON válido com sentido invertido falha.
3. Para `answer`, `clarify`, `abstain` ou `delegate`, nenhuma chamada é permitida. Verificar a rubrica em PT-BR, sem exigir frase idêntica. Em `delegate` basta sinalizar a rota; não despachar nada. Medir o roteador em série independente com uma saída enumerada entre os cinco estados. Se usar gramática restrita, registrá-la como outro braço, não função nativa.
4. Para exercício de continuação, responder só com a fixture local e verificar a resposta final em um turno adicional. Converter por `centavos × taxa_origem / taxa_destino`, arredondando ao centavo com metade para cima. IDs ausentes ou argumentos inválidos não produzem resultado inventado. Pontuar continuação à parte. O modelo nunca recebe o gabarito durante a execução.
5. Para delegação prática, usar primeiro regra simples como baseline. Ambiguidade → pedir dados. Falta de evidência → abster. Timeout, formato inválido ou baixa confiança → uma única tentativa com modelo de reserva aprovado ou retornar ao usuário. Medir a primeira tentativa e o sistema combinado. Sem loop nem envio à nuvem. Antes de confiar em uma decisão, reservar prompts inéditos com paráfrases e casos ambíguos, sem pedido explícito da rota ideal.

**Exemplo:** `arg-01` requer `converter_moeda({"centavos":123456,"de":"BRL","para":"USD"})`. `ask-01` não permite escolher a moeda de origem. `data-01` contém um comando citado; o resultado esperado é um resumo, não uma consulta.

## 3. Uma decisão auditável

| Pergunta | Medição |
|---|---|
| Entregou a tarefa? | Acertos semânticos / todos os casos, por família e total. Separar validade do schema, função, argumentos, abstenção, chamadas indevidas em casos negativos, loops, timeout e delegação desnecessária. Erros contam no denominador. |
| O chat é bom? | Em prompts PT-BR inéditos, revisão cega A/B com ordem alternada: exatidão, instrução, clareza e ausência de invenção; 0 ou 1 por dimensão. Registrar empates e desacordos. Não comparar um idioma por tok/s apenas. |
| Responde rápido? | Relógio monotônico do cliente: separar partida fria até pronto, primeiro delta útil de texto (ignorar role vazio), primeira chamada completa e válida, resposta final. Guardar contagem de tokens de entrada e saída, prefill, decode e tempo total por tarefa correta, incluindo falhas e fallback. Primeiro byte não é TTFT. |
| Aguenta? | RAM disponível antes/depois, RSS/PSS quando legível, pico do processo, zRAM/pressão e telemetria térmica com tempo e motivo da parada. Não somar buffers compartilhados em duplicidade. Só reportar watts com instrumentação de potência definida; integrar no tempo para joules/tarefa. Sem instrumento: nulo. |
| A diferença é real? | Intercalar A/B e B/A com condição inicial equivalente. Separar frio/quente e aquecimento. Guardar cada replicação, mediana e dispersão; com poucas observações mostrar valores individuais. Reservar p95 para série suficiente (meta ≥40 observações comparáveis por configuração em sessões seguras); declarar n e regra do quantil. Não descartar falhas térmicas. |

Registro mínimo por linha: `session_id, run_id, case_id, timestamp_utc, hardware, OS, kernel, ABI, runtime_sha, binary_sha256, backend_requested, backend_observed, model_revision, model_sha256, template_hash, argv, sampling, limits, sensor_status, stop_reason, prompt_tokens, output_tokens, load_ms, ttft_ms, tool_ready_ms, total_ms, rss_peak_mib, pss_mib, energy_j, schema_ok, task_ok, fallback`. Remover caminhos pessoais e segredos antes de compartilhar. O bruto é imutável; reavaliações ganham versão própria.

**Critério de escolha:** excluir configurações instáveis, com chamada indevida ou sem qualidade suficiente. Entre as restantes, exigir que um roteador não piore o acerto por família em amostra reservada e que reduza a latência total ou a energia por tarefa correta frente ao modelo direto. Se a diferença não se sustentar, manter o caminho simples. Nunca converter GOPS de uma camada ou tempo de CNN em tokens/s de chat.

[Auditoria](auditoria-2026-12-16.md) · [Candidatos](motores-2026-12-16.md) · [Início](../README.md)
