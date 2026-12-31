# Perfil delimitado: smoke de emulação no Rodin real

Reutiliza o prefixo app-only Rodin/ALARM e a raiz **somente leitura** do Phoc do lote de interfaces já preparado; não tenta instalar pacotes, criar prefixo ou editar boot. O launcher versionado representa as etapas das sessões que geraram os [recibos](../../evidence/native/README.md), mais verificações explícitas de pino, identidade, diretório e pré-condições.

**Pré-requisitos:** aparelho autorizado, identidade MT6899/Arch ARM64 exata, mesmo kernel .166 e lock exclusivo/registro de acesso do time segundo AGENTS.md. No telefone, o operador prepara uma pasta temporária privada, de propriedade de `rodin`, em tmpfs `/run/rodin-emu-native.XXXXXX` (sufixo aleatório real); não reutilizar uma coleta antiga. Colocar juntos nessa pasta os quatro arquivos deste perfil, o EBOOT original da bancada e a release MIT separada de Sky Hopper:

| Entrada | SHA-256 |
|---|---|
| [EBOOT.PBP · Rodin GE v1](../../workloads/psp/EBOOT.PBP) | `bf5c1a5aa29af1887f5f923dbaa02efc3c6df770443812364b67362d533ca6cc` |
| [SkyHopper.EBOOT.PBP · do autor](https://github.com/Danyele360/sky-hopper-psp/releases/tag/v0.2) | `20578c2ad1bb01ac88ffbf5ca6e5e4e6c0a23f9f0d7af675f316b7b387ab42f8` |

O perfil falha em vez de substituir dependências. Requer `phoc`/pixman no runtime de teste, Phoc sem XWayland, bwrap, grim, wtype, consultas térmicas `soc_max` e `battery` válidas, app/prefixo (incluindo o complemento de bibliotecas do PPSSPP) e core/canário do pacote Rodin. O teste não requer tocar em tela física ou serviços pessoais.

Somente dentro da janela coordenada, na máquina **Rodin**, com `D` contendo a pasta verificada, executar um caso de cada vez. Exemplo de **apenas um** caso; trocar `sky` por `mgba` ou `psp` para os canários. Não rodar direto na sessão pessoal nem retirar os limites.

```sh
systemd-run --quiet --wait --pipe --collect --unit="rodin-emu-check-$(date +%s%N)" \
  -p User=rodin -p Group=rodin -p Nice=10 -p CPUQuota=85% -p AllowedCPUs=1-2 \
  -p MemoryMax=800M -p RuntimeMaxSec=38 -p KillMode=control-group \
  --setenv=RODIN_EMU_SUPERVISED=1 --setenv="RODIN_EMU_RUNTIME=$D" \
  /usr/bin/python3 "$D/thermal-run.py" "$D/session.sh" sky
```

Arquivo `results/renderer.log`: sonda SDL no mesmo isolamento. A captura é feita pelo grim unicamente no socket privado da sessão. A sandbox não recebe áudio, rede, /dev/dri, /dev/mali0, /dev/input, HOME real, bus de sessão pessoal ou front-end X11. A supervisão em espaço de usuário aborta se sensores faltarem ou vierem inválidos, por subida rápida sustentada ou ao atingir 90 °C no SoC / 39 °C na bateria; esses números foram limites operacionais do ensaio, **não** limites validados pelo fabricante. A amostragem a cada 2 s não captura todo pico instantâneo.

Antes de chamar de PASS: confirmar o boot no log, inspecionar o conteúdo renderizado (não só screenshot de menu), conferir hashes, renderer e diferenças observadas; liberar o lease no fim. Não publique logs crus, identificadores privados nem papel de parede de terceiros.


Na partida `sky`, o PPSSPP desenha FPS e gráfico de frametime por conta própria. `WAYLAND_DEBUG=client` é ativado **só** no processo do jogo dessa sessão isolada; o log cru é local e não deve ser publicado. Na bancada, extraia somente a série anonimizada:

```sh
python gaming/tools/wayland_commit_series.py "$D/results/sky.log" commits.csv >summary.json
```

O extrator seleciona o único toplevel, descarta commits sem buffer novo ou anteriores à primeira tecla e rejeita timestamps não crescentes. A série não equivale ao FPS emulado nem à apresentação na tela física.
