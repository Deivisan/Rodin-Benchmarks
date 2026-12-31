# Rodin real: o que já funciona na emulação mais pesada e no Wine

**31/12/2026 · Arch ARM nativo · Rodin/MT6899 · kernel .166.** **Dois executáveis Windows x86-64 passaram no telefone**: um de console e um que abriu uma janela Win32 em Wayland, sem XWayland. Box64 traduziu o Wine 11.23. Também passou um ELF Linux x86-64 com biblioteca guest dinâmica. Isso ainda **não** roda um jogo Windows. Nenhum quadro de jogo moderno foi produzido nesta rodada. A [prova PSP existente com o HUD verdadeiro](../native/README.md) continua separada.

| O que foi testado no telefone | Resultado | O que isso permite dizer |
|---|---|---|
| Box64 + ELF x86-64 dinâmico | **Passou** | O executável abriu por `dlopen` a biblioteca guest, fez a conta e imprimiu `checksum=1961128199`. Código de saída **44**, como previsto pela fixture. Não foi execução direta nem QEMU. |
| Wine 11.23 x86-64, via Box64 | **Loader passou** | Após acrescentar somente a libgcc x86‑64 ao prefixo de teste, o loader e a `ntdll.so` guest rodaram: `wine-11.23`, saída **0**. Sem mudar o ARM do sistema. |
| PE64 console do projeto | **Passou** | A montagem parcial travava no `wineboot`. A árvore completa do pacote oficial, com prefixo novo privado, executou o **mesmo** PE: imprimiu `RODIN_W2_PE64_OK` e saiu com **46**, ambos previstos. Não é prova de janela ou de Direct3D. |
| Janela Win32 x86-64 em Wayland | **Passou** | O segundo PE carregou `winewayland.drv`, publicou seu título e buffers de memória compartilhada no Wayland e ficou aberto até seu timer de 8 s. Fechou com **48**, como previsto. Imagem nativa abaixo. Não usa Direct3D. |
| Dolphin para GameCube/Wii | **Core carregou** | Depois de resolver `enet`, `sfml`, `libspng` e `pugixml` sem instalar nada globalmente, o próprio ELF ARM64 respondeu `dolphin-emu 2609.0.506+255dd775a7` e ABI libretro 1. Aceita extensões DOL/ELF; não executamos um DOL. Não é o Dolphin standalone 2612 do plano. |
| Play! para PS2 | **Core reconhecido; sem imagem** | O RetroArch abriu o core, que pediu **OpenGL desktop**, enquanto o frontend ALARM oferece **OpenGL ES**. Uma sonda dedicada negociou no Rodin **OpenGL 4.6 core, llvmpipe, Wayland**; ainda assim não saiu um frame de jogo. Um diagnóstico separado de testemunho da CPU terminou 139 sem marcador. A causa interna não está comprovada. |
| FEX, DXVK (D3D11) e VKD3D-Proton (D3D12) | **Não testados** | Nem um ELF via Box64 nem `wine --version` provam tradução de Direct3D. Separar a carga PE de cada API e confirmar o renderer no processo. |
| Switch | **Não testado** | Há referência de [homebrew livre com libnx](https://github.com/switchbrew/switch-examples); isso **não é um emulador**. Nenhum runtime Linux ARM64 foi validado neste lote. Sem chaves, firmware de terceiros ou jogos comerciais. |

### A primeira janela Windows desta bancada

![Janela clássica intitulada Rodin W2 PE64 - Wayland canary, no monitor virtual do telefone](win32-canary.png)

O branco é a área cliente vazia definida pela [fixture Win32](https://github.com/Deivisan/UmbrielConfig/blob/23d4f3934261f579f7eeb091079173d2b19f1ac6/rodin/wave2-compat/fixtures/pe.c): ela testa abertura, pintura básica e fechamento, não um jogo. A captura original de 480×272 coincide com o título registrado no trace do próprio `pe64-gui.exe`; o mesmo processo criou buffers `wl_shm`. Nada foi desenhado no PC. A saída era Phoc/pixman privada, sem GPU, sem áudio e sem acesso à tela do usuário. Não há HUD de FPS porque se trata de uma janela estática.

### Qual FPS?

**Não há FPS nem frametime comparável nestas linhas.** A taxa nominal anunciada por um core não mede a cena. O monitor era Wayland virtual no próprio aparelho; o ensaio privado não recebeu dispositivo Mali, DRI, áudio ou input físico. Quando houver um frame útil, medir em série e informar o plano de medição (guest, callback, commit ou apresentação). Não preencher com 60 FPS por causa dos 60 Hz do monitor.

**E os 60 FPS no PSP?** O [recibo separado do HUD](../native/README.md) registrou **58,0 FPS instantâneos** por software. Nesta leitura sem mudar o modo de vídeo, o Umbriel indicava DSI-1 1220×2712 a **60 Hz**; o DRM listava **60 (preferido), 90 e 120 Hz**. O painel estava apagado, sem CRTC ativo. São modos anunciados, não teste de 90/120 Hz. A saída privada do PSP relatou 0 Hz (não especificado), **não** 60 Hz. [Recibo dos modos e configurações](refresh.json).

O [Sky Hopper](https://github.com/Danyele360/sky-hopper-psp/blob/4366d2f196c4cf45f415bf47a097f5bc96c7ab25/crates/psp/src/main.rs#L37-L92) usa simulação fixa de [1/60 s](https://github.com/Danyele360/sky-hopper-psp/blob/4366d2f196c4cf45f415bf47a097f5bc96c7ab25/crates/game/src/lib.rs) e solicita espera do [vblank em cada troca](https://github.com/AndrewAltimit/rust-psp/blob/ad92131218406308170a3344786865415aef2995/psp/src/framebuffer.rs#L132-L141). Na [versão testada do PPSSPP](https://github.com/hrydgard/ppsspp/blob/v1.20.4/Core/HLE/sceDisplay.cpp#L1157-L1164), o padrão de 60 nominal equivale a cerca de 59,94 vblanks/s. Não há override de VSync na configuração salva, nem frameskip/fast-forward na rodada. Acelerar a simulação **não** seria medir FPS jogáveis à velocidade original. Não há teto geral de FPS medido no Rodin.

### Reproduzir o que realmente passou

1. [Fixar as fixtures do projeto](https://github.com/Deivisan/UmbrielConfig/tree/23d4f3934261f579f7eeb091079173d2b19f1ac6/rodin/wave2-compat). O ELF, sua biblioteca guest e os dois PE64 recompilaram byte a byte no PC com o script do projeto. Os hashes e as versões estão no [recibo legível por máquina](receipt.json).
2. Preparar o Wine oficial x86-64 `11.23-1` em árvore privada: conferir SHA e assinatura do pacote Arch; extrair a árvore `usr/` sem instalar. Para **o teste de versão**, colocar a libgcc x86‑64 exata em `usr/lib/libgcc_s.so.1`. O binário Box64 usado foi o da prova anterior do próprio aparelho, com hash conferido de novo (não o relink Box32 candidato).
3. Na janela física autorizada e com o mesmo perfil [supervisionado](../../tools/rodin-native/README.md), passar ao [teste dos loaders](../../tools/rodin-native/modern-loaders.sh) o caminho do Box64 pinado, o diretório das fixtures e a raiz `usr` privada do Wine. Não é um instalador nem exige editar `binfmt_misc`. O script exige a saída exata de cada etapa e não dispara a inicialização do prefixo.
4. Para o PE, preparar em diretório privado o mesmo Wine com **todos** os arquivos em `usr/bin/wine`, `usr/bin/wineserver`, `usr/lib/wine`, `usr/share/wine` (cerca de 531 MiB), além da mesma libgcc guest. Em sessão virtual Wayland/pixman exclusiva, sob supervisão, com prefixo win64 recém-criado e as fixtures disponíveis em `/fixtures`, usar `box64 /opt/wine/bin/wine 'Z:\fixtures\pe64-console.exe'`. Aprovar **somente** se a saída contiver a linha exata `RODIN_W2_PE64_OK` e o retorno for **46**. No teste a CPU teve quota de 95% de uma CPU e o pico amostrado do SoC foi 61,78 °C. Não inferir aceleração de GPU a partir disso.
5. Para o teste visual, manter o prefixo privado inicializado acima e a mesma sessão isolada, iniciar `box64 /opt/wine/bin/wine 'Z:\fixtures\pe64-gui.exe'` com `WAYLAND_DEBUG=client`. Na **saída virtual exclusiva** capturar com `grim -o HEADLESS-1 win32-canary.png` **depois** de aparecer o evento `set_title("Rodin W2 PE64 - Wayland canary")`. Verificar os pixels, a criação dos buffers e saída **48**. O timer vem do aplicativo, não do script.
6. Separadamente, [reconstruir a carga PS2 original](../../workloads/ps2-gs/rebuild.sh) com `rebuild.sh /tmp/rodin-gs.elf`: produz o ELF MIPS pinado, sem SDK/BIOS/jogo. Ele **pretende** desenhar três faixas; essa imagem não foi validada, portanto não há screenshot substituto.

### Próximo teste útil

O gate Win32 de janela foi cumprido. O próximo alvo gráfico é um PE com cena 3D identificável, diferenciando o caminho software de DXVK/VKD3D e da Mali. Uma janela de teste estática não substitui esse resultado. Para PS2, alinhar os backends do par frontend/core antes de qualquer benchmark; para Dolphin, acrescentar o Sys correspondente ao **mesmo core**, uma carga DOL livre e checagem de quadro. Para comparar FPS, usar mesma carga, input, resolução e renderer identificado. Nenhum driver, partição, configuração de boot ou Mesa global mudou.

[Play! (Libretro)](https://docs.libretro.com/library/play/) · [Dolphin (Libretro)](https://docs.libretro.com/library/dolphin/) · [Box64](https://github.com/ptitSeb/box64) · [FEX](https://github.com/FEX-Emu/FEX). A lista de possibilidades nos projetos não substitui os resultados no Rodin.

## FPS sem o limitador do jogo, medido no Rodin

A nova [carga Tiny Triangle](../../workloads/native/tiny-vulkan/README.md) rodou **no hardware Mali-G720 MC7**, usando o PanVK já instalado e **não** o candidato. Um alvo Vulkan de 128×128, um draw triangular, uma fence por quadro. A verificação final de cada modo leu **4.608 pixels verdes e 11.776 azuis**, incluindo centro verde e canto azul. Não é envio de comandos sem aguardar: cada quadro precisou completar sua fence antes de contar.

| Ensaio de 3 s | Quadros concluídos | FPS | Submit → fence p50 / p95 / p99 |
|---|---:|---:|---:|
| Sem limitador do host | 22.684 | **7.561,19** | 0,129 / 0,150 / 0,154 ms |
| Alvo artificial 60 Hz | 180 | **59,998** | 0,985 / 2,316 / 2,342 ms |

O p95 entre conclusões no primeiro teste foi 0,151 ms; no modo cadenciado, 18,280 ms (p50 16,675 ms). O pico amostrado do SoC foi 48,55 °C, bateria 35,2 °C e nenhum marcador de falha de kernel no intervalo. O loader avisou que o PanVK não é uma implementação conformante neste ambiente. As temporizações incluem CPU e driver, não são timestamps exclusivos da GPU. Quota de 95% de uma CPU e afinidade a CPU0 (perfil de baixo impacto), nenhuma renderização concorrente solicitada durante os testes.

- [Recibo com identificação do driver e amostras térmicas](tiny-vulkan/receipt.json).
- [CSV cru sem limitador](tiny-vulkan/uncapped.csv) e [CSV cru de 60 Hz artificial](tiny-vulkan/pace60.csv).
- A primeira tentativa foi descartada pelo critério de janela/contagem; os dados desta tabela vêm de uma única tentativa corrigida que cumpriu os dois modos e validou os pixels.

**O resultado prova que não existe um limite universal de 60 quadros/s para a renderização offscreen dessa Mali. Não implica milhares de FPS em jogos reais.** A cena é deliberadamente pequena e tem um único quadro em voo; não há simulação, WSI, composição física, VSync real nem interpolação. Comparar VSync real on/off exige outro ensaio com swapchain; a taxa de 120 Hz anunciada pelo painel não foi selecionada ou testada.
