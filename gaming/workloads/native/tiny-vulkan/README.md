# Rodin Tiny Triangle v1

Carga **mínima** e aberta: rasterização Vulkan, alvo RGBA8 de 128×128, uma chamada `vkCmdDraw` de três vértices por quadro, sem cena animada. Cada quadro é submetido separadamente e precisa completar uma fence antes do seguinte. Dois quadros de aquecimento fora da janela de medição. Ao final, cópia do framebuffer para RAM e validação dos pixels de triângulo verde e fundo azul.

| Modo | O que se mede |
|---|---|
| `uncapped` | Quadros concluídos sem espera deliberada durante 3 s (não há WSI nem VSync). |
| `pace60` | Mesma cena e mesmos comandos, mas com alvo de uma submissão a cada 1/60 s, por relógio monotônico. **Não é VSync de um painel.** |
| VSync real on/off | Não representado por um framebuffer offscreen. Requer saída e swapchain capazes de exibir ambos os modos; deve ser medido em outra bancada. Não trocar Hz do painel para repetir esta carga. |

O CSV contém uma linha por fence concluída, com instante de submissão e retorno, em nanossegundos desde o início da janela. O delta dessas marcas mede latência de **submissão a fence**, incluindo overhead do driver e do host. Intervalos entre conclusões medem cadência da bancada. Não medem tempo exclusivo da GPU nem apresentação; o FPS é contagem/tempo total da janela, nunca 1000/p50.

O compilador local somente gera o ELF ARM64 e os SPIR-V sem depender de jogos/firmwares; não roda a cena. A execução na Mali depende de autorização e janela **exclusiva** do aparelho, ICD estável identificado, sensores válidos, supervisor, driver térmico e isolamento. Nunca use candidato experimental neste teste. Não repita como stress: cada modo está limitado a 3 s, uma fence de 300 ms, 50 mil frames no máximo; cgroup e watchdog externo também devem ter seus próprios limites. Se a proteção ou a qualidade do sensor estiver pelo menos incerta, o teste fica pendente. Nenhum ganho geral de FPS pode ser inferido a partir desta cena trivial.

O perfil físico versionado em `run-native.sh` é o usado no ensaio. O operador autorizado deve criar um novo diretório root em tmpfs `/run/rodin-tiny-fps.XXXXXX` (modo 0711) com `tiny-vulkan`, `run-native.sh`, ambos verificados por `SHA256SUMS`, executar com a janela física reservada e limites externos, sem concorrência e sem alteração de driver. Exemplos de parâmetros externos efetivamente usados: `CPUQuota=95%`, `AllowedCPUs=0-2`, `Nice=14`, `MemoryMax=512M`, `TasksMax=24`, `RuntimeMaxSec=25`, `KillMode=control-group`. O script prende o processo gráfico à CPU0 e mantém um processo de medição por vez. O script aceita apenas o kernel nativo pinado, mt6899, biblioteca instalada e /dev/mali0 na namespace privada (sem DRI, rede, áudio ou sockets gráficos), exige SoC abaixo de 50°C no início de cada janela e supervisiona a temperatura. Confira o estado e as condições térmicas antes de repetir, não desabilite mecanismos de proteção.

Recibos: [resultados no Rodin](../../../evidence/modern/README.md#fps-sem-o-limitador-do-jogo-medido-no-rodin). O resumo de CSV usa `python3 summarize.py <csv> --frames <contagem da saída nativa> --elapsed-ns <duração nativa>` e recusa CSV incompleto ou fence sobreposta.
