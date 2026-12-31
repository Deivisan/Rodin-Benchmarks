# Rodin · bancada de jogos e gráficos v1

Compare o **mesmo POCO X7 Pro** em Android nativo, Termux, chroot Arch sobre Android e Arch ARM nativo. Waydroid é uma quinta pilha, não “Android nativo”. Cada resultado guarda a carga, backend, build, pixels, fonte dos frames, condições de partida e pilha gráfica. Esta branch **não contém resultados de FPS do aparelho**.

## Começar com PSP (sem baixar jogos)

`workloads/psp/EBOOT.PBP` é homebrew original: 256 sprites texturizados com transparência e posições determinísticas, em loop. Não precisa de jogo, BIOS, asset, conta ou rede. O arquivo foi recompilado duas vezes com o mesmo SHA-256 e [renderizou em PPSSPP ARM64/Wayland de bancada](evidence/psp-ge-pc-wayland.png). Essa captura é OpenGL/Mesa software em QEMU-user; **não** prova Vulkan nem desempenho no Rodin. [Recibo](evidence/psp-ge-pc-wayland.md).

```sh
git clone -b feat/rodin-crossplatform-bench-20261231 https://github.com/Deivisan/Rodin-Benchmarks.git
cd Rodin-Benchmarks/gaming
python3 rodin_bench.py verify
```

1. Use PPSSPP **v1.20.4** (commit `fa50bb1976065c4f8b1b47af227d367fe9771555`). Confira a origem que forneceu seu build/APK, a versão no app e o SHA do arquivo lançado. Sem origem confirmada, marque a rodada como não comparável.
2. Abra o mesmo `EBOOT.PBP` no app Android, ou via `PPSSPPSDL /caminho/EBOOT.PBP` em Linux. Termux precisa de build ARM64 **Bionic** e de uma saída gráfica: ele não executa o ELF glibc do Arch diretamente. Se não existir build/pilha equivalente, registre `blocked`, não transpile a conclusão.
3. Use [perfil comum 3×](examples/psp-settings.json), 1440×816 internos, JIT ARM64, velocidade 100%, nenhum frameskip, mesmo refresh/cap de saída e reinicie o app após troca de backend. Confirme os pixels e renderer reais. Para *headroom* sem limitador, crie perfil/recibo separado; não compare FPS limitado com ilimitado.
4. Compare **Vulkan com Vulkan** entre pilhas. Para medir Vulkan versus OpenGL, mude só o backend, numa pilha fixa. Registre WSI (Wayland, Android Surface etc.): mudar WSI/driver como parte da troca de pilha mede **o conjunto**, não uma vantagem inerente ao kernel.
5. Só após liberar validação térmica no aparelho: mesma orientação, brilho fixo, transporte/alimentação, cena, carga de fundo e política de energia. Deixe shader cache aquecido para todo o lote; se quiser teste cold, rode em outro perfil. Faça 15 s de aquecimento + 60 s úteis, 3 repetições por variante, ordem alternada e partida em temperaturas equivalentes. Não force clocks ou desabilite proteção. Queda, throttling ou indisponibilidade devem aparecer no recibo; não descarte silenciosamente.

O perfil em JSON é uma lista verificável de ajustes, não um arquivo de configuração a copiar cegamente para quatro instalações.

## Cargas e escopo do primeiro lote

| Lane | Carga | Veredito atual |
|---|---|---|
| `psp-ge` | PPSSPP + homebrew original oferecido | EBOOT/boot visual comprovados em bancada; nenhum FPS físico |
| `vkmark-cube` | vkmark 2025.01, cena `cube` | comando pinado, teste físico pendente; Linux Wayland, sem APK equivalente entregue |
| `glmark2-phong` | glmark2 2023.01, cena `shading:shading=phong` GLES | comando pinado, teste físico pendente; comparação entre motores não usa a pontuação do vkmark |
| `mgba-canary` | mGBA/RetroArch + barras RGB originais | smoke visual independente, não prova performance |
| `gamecube-wii`, `ps2`, `switch` | Dolphin, Play!, estudo homebrew libnx | pendentes: runtime, carga, compatibilidade e execução; nada de ROM/keys/firmware de terceiros |
| `wine-d3d11`, `wine-d3d12` | sokol texcube/DXVK, vkd3d-proton demo; PE x86-64, Wine + Box64 ou FEX | candidatos com fontes pinadas; PE de console e janela Win32 passaram; faltam execução 3D e prova de backend; não equivalem ao Vulkan nativo |
| `android-apk` | [SuperTuxKart 1.5](https://github.com/supertuxkart/stk-code/releases/tag/1.5) ARM64, replay Black Forest | [protocolo e adaptador Waydroid](https://github.com/Deivisan/rodin-mobile-shell/blob/e547b2b97cb07d1b90a04066577e40c2f969b0b0/research/waydroid-stk-benchmark.md), ainda sem execução física. Mesmo APK/replay por SHA |

Os hashes, referências e estados estão em [suite-v1.json](suite-v1.json). Nenhum APK, firmware ou executável de terceiro está redistribuído no Git. Para reconstruir o EBOOT, use [PSPDEV v20261203](https://github.com/pspdev/pspdev/releases/tag/v20261203) (asset x86_64 do manifesto) e `workloads/psp/rebuild.sh arquivo.tar.gz /tmp/meu-EBOOT.PBP`. O script valida a entrada e exige saída idêntica.

**Comandos candidatos**, em uma sessão dedicada e só após liberar a carga no aparelho:

```sh
vkmark --winsys=wayland --size=1280x720 --present-mode=fifo --benchmark=cube:duration=75.2
glmark2-es2-wayland --size=1280x720 --benchmark=shading:shading=phong:duration=75.2
python3 rodin_bench.py cpu-control --iterations 1000000 --repeats 3 --out /tmp/rodin-cpu.json
```

O controle CPU verifica CPU+interpretador em processo único, não representa GPU/jogo. `glmark2-es2-wayland` depende do flavor com Wayland/GLES2. Guarde o log do programa para revelar fallback e score bruto; um só contador de FPS não dá série de frametimes.

## Registrar e comparar

O coletor recebe **do exportador real** CSV com uma única coluna: `frame_ms` (intervalo entre quadros) ou `present_ns` (timestamps monotônicos de apresentações, não duração da GPU). No Android, Perfetto [FrameTimeline](https://perfetto.dev/docs/data-sources/frametimeline) só serve se o layer/app realmente emitir timestamps de apresentação válidos; o [adaptador SuperTuxKart](https://github.com/Deivisan/rodin-mobile-shell/blob/e547b2b97cb07d1b90a04066577e40c2f969b0b0/research/waydroid-stk-benchmark.md) explicita o limite entre perfil do motor e present do compositor. No Linux, instrumente a aplicação ou use um coletor apropriado à WSI (e confirme o plano de coleta antes). **Não** chame callback, tempo de render ou conta de VBlank de apresentação física. O kit não instala, não liga instrumentação e não inventa uma série se ela não existir.

```sh
mkdir -p out
cp examples/psp-meta.template.json out/meta.json
# Editar out/meta.json: preencher valores observados, SHA do binário e SHA do perfil aplicado.
sha256sum examples/psp-settings.json
# Se a captura começou no primeiro frame da cena, recorte warmup e janela:
python3 rodin_bench.py window --lane psp-ge --input out/cena-bruta.csv --out out/frames.csv
python3 rodin_bench.py record --meta out/meta.json --frames out/frames.csv \
  --source 'exportador-versão-e-plano-confirmados' --out out/arch-01.json
# Exemplo quando não houve prova:
python3 rodin_bench.py record --meta out/meta.json --status blocked \
  --reason 'exportador não mede apresentação nessa WSI' --out out/bloqueio.json
# Informar tolerância de *matching* observada para seu lote (exemplo ilustrativo):
python3 rodin_bench.py summarize out/arch-*.json out/android-*.json \
  --axis stack --start-temp-match-c 1.0 --csv out/scores.csv --out out/comparacao.json
```

- **FPS médio:** nº de intervalos / soma do tempo. **1% low:** inverso da média dos 1% intervalos mais lentos (ceil). **p95/p99:** percentil de frametime por nearest rank. Não compare com definições diferentes.
- O pareamento rejeita diferenças de perfil, pino, carga, dimensões, cap, refresh, referência de temperatura, fonte e plano dos frames. A simples ingestão não autentica o fabricante, versão declarada ou sensor; anexe origem e recibo sanitizado. A saída exclui recibos ou séries idênticas repetidos e só marca `matched` com 3+ repetições por variante, pelo menos 2 variantes e tolerância térmica de partida informada e satisfeita. Tolerância de matching **não** é limite seguro de temperatura.
- `--axis stack` deixa driver/WSI/shell variar como parte da experiência fim a fim. Use `--same-driver` se a intenção for fixar a implementação e o driver, ou `--axis shell` para comparar só shells numa pilha. `--axis backend` mede APIs/driver em uma pilha com mesma carga, não compara scores vkmark × glmark2.
- Se só há número na tela ou exportador incompatível, mantenha `not-tested` no placar. Replays, checksums e dumps brutos podem ficar em `out/`; publique apenas recibos sanitizados e microbenchmarks que possam ser redistribuídos.
- Teste de bancada: `python3 -m unittest discover -s tests -v`. Para os próximos consoles, primeiro fixar fonte, binário, cenário, replay/entrada e contrato de medição; só depois incluir números.

**Prova no hardware:** [PPSSPP com Sky Hopper e canário mGBA no Rodin .166](evidence/native/README.md) (Wayland, llvmpipe; sem estimativa de FPS).

**Rodin real, emulação moderna e Wine:** [resultados e como reproduzir](evidence/modern/README.md). Box64 dinâmico, **PE Windows x86-64 de console e janela Win32 em Wayland** passaram. [Captura original](evidence/modern/win32-canary.png). Dolphin carregou como core. Não houve quadro de jogo PS2, GameCube ou Windows validado, portanto não há FPS dessas linhas.
