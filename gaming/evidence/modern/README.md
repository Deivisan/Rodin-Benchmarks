# Rodin real: o que já funciona na emulação mais pesada e no Wine

**31/12/2026 · Arch ARM nativo · Rodin/MT6899 · kernel .166.** O primeiro avanço útil em direção a jogos Windows foi executar no telefone um programa Linux x86-64 que carrega outra biblioteca x86-64, e depois iniciar o loader do Wine x86-64. Isso ainda **não** roda um jogo Windows. Nenhum quadro de jogo moderno foi produzido nesta rodada. A [prova PSP existente com o HUD verdadeiro](../native/README.md) continua separada.

| O que foi testado no telefone | Resultado | O que isso permite dizer |
|---|---|---|
| Box64 + ELF x86-64 dinâmico | **Passou** | O executável abriu por `dlopen` a biblioteca guest, fez a conta e imprimiu `checksum=1961128199`. Código de saída **44**, como previsto pela fixture. Não foi execução direta nem QEMU. |
| Wine 11.23 x86-64, via Box64 | **Loader passou** | Após acrescentar somente a libgcc x86‑64 ao prefixo de teste, o loader e a `ntdll.so` guest rodaram: `wine-11.23`, saída **0**. Sem mudar o ARM do sistema. |
| PE64 console do projeto | **Bloqueado** | A primeira montagem incompleta não tinha todos os componentes de inicialização (saída 53); no último ensaio, o Wine avançou para `wineboot`, mas o prefixo parcial ainda tinha erros de setup e a janela de 28 s expirou. O marcador esperado e RC46 não apareceram. Não confundir esse ensaio com impossibilidade de Wine no SoC. |
| Dolphin para GameCube/Wii | **Core carregou** | Depois de resolver `enet`, `sfml`, `libspng` e `pugixml` sem instalar nada globalmente, o próprio ELF ARM64 respondeu `dolphin-emu 2609.0.506+255dd775a7` e ABI libretro 1. Aceita extensões DOL/ELF; não executamos um DOL. Não é o Dolphin standalone 2612 do plano. |
| Play! para PS2 | **Core reconhecido; sem imagem** | O RetroArch abriu o core, que pediu **OpenGL desktop**, enquanto o frontend ALARM oferece **OpenGL ES**. Uma sonda dedicada negociou no Rodin **OpenGL 4.6 core, llvmpipe, Wayland**; ainda assim não saiu um frame de jogo. Um diagnóstico separado de testemunho da CPU terminou 139 sem marcador. A causa interna não está comprovada. |
| FEX, DXVK (D3D11) e VKD3D-Proton (D3D12) | **Não testados** | Nem um ELF via Box64 nem `wine --version` provam tradução de Direct3D. Separar a carga PE de cada API e confirmar o renderer no processo. |
| Switch | **Não testado** | Há referência de [homebrew livre com libnx](https://github.com/switchbrew/switch-examples); isso **não é um emulador**. Nenhum runtime Linux ARM64 foi validado neste lote. Sem chaves, firmware de terceiros ou jogos comerciais. |

### Qual FPS?

**Não há FPS nem frametime comparável nestas linhas.** A taxa nominal anunciada por um core não mede a cena. O monitor era Wayland virtual no próprio aparelho; o ensaio privado não recebeu dispositivo Mali, DRI, áudio ou input físico. Quando houver um frame útil, medir em série e informar o plano de medição (guest, callback, commit ou apresentação). Não preencher com 60 FPS por causa dos 60 Hz do monitor.

### Reproduzir o que realmente passou

1. [Fixar as fixtures do projeto](https://github.com/Deivisan/UmbrielConfig/tree/23d4f3934261f579f7eeb091079173d2b19f1ac6/rodin/wave2-compat). O ELF, sua biblioteca guest e os dois PE64 recompilaram byte a byte no PC com o script do projeto. Os hashes e as versões estão no [recibo legível por máquina](receipt.json).
2. Preparar o Wine oficial x86-64 `11.23-1` em árvore privada: conferir SHA e assinatura do pacote Arch; extrair a árvore `usr/` sem instalar. Para **o teste de versão**, colocar a libgcc x86‑64 exata em `usr/lib/libgcc_s.so.1`. O binário Box64 usado foi o da prova anterior do próprio aparelho, com hash conferido de novo (não o relink Box32 candidato).
3. Na janela física autorizada e com o mesmo perfil [supervisionado](../../tools/rodin-native/README.md), passar ao [teste dos loaders](../../tools/rodin-native/modern-loaders.sh) o caminho do Box64 pinado, o diretório das fixtures e a raiz `usr` privada do Wine. Não é um instalador nem exige editar `binfmt_misc`. O script exige a saída exata de cada etapa e não dispara a inicialização do prefixo.
4. Separadamente, [reconstruir a carga PS2 original](../../workloads/ps2-gs/rebuild.sh) com `rebuild.sh /tmp/rodin-gs.elf`: produz o ELF MIPS pinado, sem SDK/BIOS/jogo. Ele **pretende** desenhar três faixas; essa imagem não foi validada, portanto não há screenshot substituto.

### Próximo teste útil

Usar um rootfs Wine completo e privado, preparar o prefixo uma vez e só então repetir o PE console até obter seu marcador **e** RC46. Depois vem um PE com janela Wayland; DXVK/VKD3D só após esse passo. Para PS2, alinhar os backends do par frontend/core antes de qualquer benchmark; para Dolphin, acrescentar o Sys correspondente ao **mesmo core**, uma carga DOL livre e checagem de quadro. Para comparar FPS, usar mesma carga, input, resolução e renderer identificado. Nenhum driver, partição, configuração de boot ou Mesa global mudou.

[Play! (Libretro)](https://docs.libretro.com/library/play/) · [Dolphin (Libretro)](https://docs.libretro.com/library/dolphin/) · [Box64](https://github.com/ptitSeb/box64) · [FEX](https://github.com/FEX-Emu/FEX). A lista de possibilidades nos projetos não substitui os resultados no Rodin.
