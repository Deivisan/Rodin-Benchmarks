# Ambiente do dispositivo — Rodin ASR Lab (2026-12-07)

Medido no início da sessão (log bruto: `raw-logs/fase1-environment.txt`).

| Item | Valor |
|---|---|
| Aparelho | POCO X7 Pro (`2412DPC0AI` / rodin) |
| SoC | MediaTek MT6899 Dimensity 8400-Ultra |
| CPU | 8× Cortex-A725 (2,1 / 3,0 / 3,25 GHz), governador `schedutil`, SVE2/i8mm/BF16 |
| GPU | Mali-G720 MC7, driver `mali_kbase_mt6899_r49` |
| RAM | 10,6 GiB visíveis + zRAM 12 GiB (lz4); `MemAvailable` 3,9 GiB no início (apps em fundo) |
| Sistema | Android 17 (SDK 37), kernel `6.6.163-EronXCore-OSS-Kernel`, SELinux Permissive |
| Ambiente | Arch Linux ARM em chroot real, shell uid 0 (KernelSU) |
| Chrome | 158.0.8127.107 · WebView 160.0.8195.6 |
| Python | 3.14.10 (sistema) · venv `~/venvs/rodin-asr` (pip 26.2.2) |
| ffmpeg | n9.1 · git/curl/espeak-ng presentes |

## Condições durante as medições (declarado em todos os resultados)

- **Load average ~15–20** durante toda a sessão (apps Android em fundo: ChatGPT,
  surfaceflinger, Termux, Facebook etc.). Nenhum app do usuário foi encerrado.
  Os números são comparáveis entre motores sob as mesmas condições, mas são
  **pessimistas** em relação a um aparelho ocioso.
- Temperatura do big core (thermal_zone20): 43–56 °C em idle; picos de 80–94 °C
  durante inferências pesadas em CPU (Parakeet todos os núcleos). Rodadas com
  3 execuções e cooldown entre elas quando a térmica subia.
- Tela: blocos WebGPU exigem Chrome em foreground com a tela acesa (o Chrome
  pausa timers/worker com a tela apagada ou o app em fundo). `screen_off_timeout`
  foi elevado temporariamente para 600000 ms durante os blocos WebGPU
  (valor original 60000 ms, a restaurar ao final). Uma rodada do Nemotron
  (dataset-60s run2, 143 s) foi invalidada por esse motivo e refeita.
- zRAM permaneceu **ligada** em todos os testes: ela não altera qualidade
  (compressão lossless), e as rodadas curtas não pressionaram a memória a
  ponto de paginar o modelo (picos de RAM do Parakeet ≤ 2,8 GB nos arquivos
  curtos; o processo do Parakeet em arquivos de 5 min chegou a 6,4 GB de
  RSS de pico acumulado — ver relatório).
