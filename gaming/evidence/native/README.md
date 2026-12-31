# Emulação no Rodin: primeiro jogo PSP em execução
**31/12/2026 UTC · POCO X7 Pro (MT6899) · Arch Linux ARM nativo · kernel 6.6.166.** Não há QEMU neste ensaio. O telefone executou o emulador e gerou os pixels; o PC apenas preparou materiais, coordenou a sessão e recolheu os PNGs.

### FPS e frametime dentro da partida
![Robô pulando com o contador FPS: 58.0 e o gráfico nativo de tempos do PPSSPP](rodin-sky-hopper-hud.png)

**58,0 FPS** é a leitura instantânea que o **PPSSPP** desenhou enquanto o personagem estava no ar (27 pontos). O gráfico também é do emulador, sem edição do PNG: *General → DebugOverlay=2* e *Graphics → iShowStatusFlags=2*; as linhas de referência no gráfico são 16,7 e 33,3 ms ([código dessa versão](https://github.com/hrydgard/ppsspp/blob/v1.20.4/UI/DebugOverlay.cpp)). Mesma carga Sky Hopper v0.2, saída virtual e resolução interna 1× (480×272), frameskip/auto-frameskip desligados, OpenGL por **llvmpipe**, quota de 85% de uma CPU, áudio desligado. Não foi uma prova da Mali, de FPS mínimo ou de velocidade sustentada.

Em separado, o trace da aplicação registrou **46 commits de buffers novos**, 45 intervalos em **830,514 ms** desde o primeiro ao último commit observado depois da primeira tecla que inicia a corrida. Mediana **16,117 ms**, p95 **31,975 ms**, p99 **49,659 ms** (nearest rank; p99 aqui é o máximo de apenas 45 intervalos). É cadência de **submissão do cliente Wayland**, não tempo de GPU, nem confirmação de apresentação no painel. A instrumentação e a captura também podem afetar a cadência. Não dá para caracterizar jogos pesados com esta amostra. [CSV dos intervalos](sky-hopper-commit-series.csv) · [Resumo JSON](sky-hopper-commit-stats.json) · [extrator e critérios](../../tools/wayland_commit_series.py).

| Sky Hopper: salto durante a partida | Fim de outra tentativa |
|:---:|:---:|
| ![Robô no ar entre plataformas flutuantes](rodin-sky-hopper-gameplay.png) | ![Menu de nova tentativa com 94 pontos](rodin-sky-hopper-result.png) |

**O que isto prova:** o PPSSPP 1.20.4-4 carregou o homebrew [Sky Hopper v0.2](https://github.com/Danyele360/sky-hopper-psp/releases/tag/v0.2), recebeu entrada de teclado virtual na sessão Wayland, saiu do menu, apresentou o jogo e chegou a um resultado. Os três quadros após começar a corrida mostram 2, 15 e 28 pontos. Em outra rodada o jogo registrou 86 e 94 pontos. Esses números são **pontuação do jogo**, nunca FPS.

| Teste físico | Resultado | Evidência / limite |
|---|---|---|
| PPSSPP · Sky Hopper | **PASS funcional** | Cenas acima. Entrada simulada exclusivamente na sessão de testes; não prova toque ou gamepad físico. Sem áudio, firmware proprietário ou conta. O EBOOT não é redistribuído aqui. |
| PPSSPP · [Rodin GE v1](../../workloads/psp/) | **PASS funcional** | EBOOT original. [Quadro](rodin-psp-ge.png); [1º](psp-1.png) e [3º](psp-3.png) para reproduzir a análise. Os três quadros decodificados são diferentes e o log registrou boot da carga. É uma textura procedural, não jogo comercial, artefato do driver ou benchmark de FPS. |
| RetroArch 1.22.2-6 + mGBA | **PASS funcional** | [Canário técnico RGB](rodin-gba-rgb.png), 240×160 na emulação e 480×272 na saída. O quadro já sem notificação tem 36.992 pixels de cada faixa; a margem preta preserva a proporção. As faixas são intencionais. |
| Mali / PanVK / FPS sustentado / áudio / toque | **NÃO MEDIDOS** | Sem nós DRI/Mali/input/som na sandbox. Sem comparar com Android, Termux ou chroot nesta rodada. O 59,73 anunciado pelo core é a cadência **nominal do GBA**, não uma medição. |
| Snes9x | **NÃO EXECUTADO** | Só compatibilidade do carregador na etapa anterior. |

## Caminho gráfico e correções

- Phoc ARM64 nativo, saída virtual própria HEADLESS-1 a 480×272, wlroots/pixman; aplicativos via Wayland e OpenGL por software. O processo do RetroArch identificou **llvmpipe (LLVM 23.1.7, 128 bits)**. Uma sonda SDL/OpenGL no mesmo isolamento confirmou Mesa 26.3.3-arch1.1 / OpenGL 4.6 compatibility profile. O PPSSPP selecionou OpenGL; Vulkan ficou indisponível nessa sandbox. Não é falha constatada do Vulkan do sistema nem execução na GPU.
- O ELF do PPSSPP antes parava em libGLEW.so.2.3. Complemento app-only conferido por SHA no aparelho, de pacotes ALARM com validação PGP; somente os SONAMEs ausentes ficaram em prefixo privado. Nada em /usr, Mesa global, kernel ou drivers foi substituído.
- O primeiro arranque do RetroArch abortou na decoração GTK por falta de loaders de imagens no isolamento. Expor os dados de MIME/ícones/loaders somente leitura e usar o plugin Cairo privado permitiu abrir o canário. A ausência de driver de áudio é intencional; áudio físico não foi aberto.
- O teclado virtual ficou conectado **antes** da abertura do jogo e teclas foram mantidas por algumas centenas de milissegundos. Cliques momentâneos posteriores ao arranque não tinham demonstrado entrada.
- Ensaios curtos, Nice=10, quota de 85% de **uma** CPU, afinidade restrita e memória limitada a 800 MiB. As amostras de SoC nas rodadas funcionais ficaram abaixo de 49 °C e as de bateria em 35,1 °C. Supervisão foi encerrada com os grupos de processos. Isso não mede carga térmica sustentada nem valida os mecanismos térmicos do kernel.
- Binário/ativos Sky Hopper: **Daniele (Danyele360)**, [licença MIT](Sky-Hopper-LICENSE.txt), ver [release e hashes oficiais](https://github.com/Danyele360/sky-hopper-psp/releases/tag/v0.2). Os screenshots são do jogo executado no Rodin.

## Reproduzir a verificação de imagens, sem executar o jogo de novo

Com Python 3 e Pillow, a partir de `gaming/`:

```sh
python tools/verify_functional_frames.py \
  --psp evidence/native/psp-1.png evidence/native/rodin-psp-ge.png evidence/native/psp-3.png \
  --mgba evidence/native/rodin-gba-rgb.png
(cd evidence/native && sha256sum -c SHA256SUMS)
```

O [JSON medido](functional-metrics.json) contém identidade **dos pixels RGB**, variação entre amostras e testes das regiões do canário. Não presume frames emitidos, perdidos nem velocidade de jogo entre capturas espaçadas, e não converte três imagens em FPS.

Para repetir uma prova **nativa supervisionada**, use a [receita exclusiva do Rodin](../../tools/rodin-native/README.md). Ela só atende a este perfil e não faz instalação ou flash. O próximo passo independente é apresentar frames via Mali/PanVK com identificação do renderer/vínculo no processo; só depois comparar o mesmo replay e as mesmas medições no Android, chroot, Termux e Arch sob condição térmica validada.
