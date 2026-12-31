# Prova funcional PSP GE v1 · PC · 31/12/2026 UTC

- Carga: `EBOOT.PBP`, SHA-256 `bf5c1a5aa29af1887f5f923dbaa02efc3c6df770443812364b67362d533ca6cc`. Rebuild limpo com PSPDEV v20261203 → mesmo arquivo.
- App: PPSSPP `1.20.4-4` Arch Linux ARM, ELF aarch64 em QEMU-user, rootfs de bancada montado somente leitura via bubblewrap, sem rede, /dev/dri ou /dev/input de host; HOME e socket isolados.
- Lançamento na sessão dedicada: `PPSSPPSDL --fullscreen /qa/EBOOT.PBP`. Sway headless/pixman; SDL Wayland; Mesa OpenGL software. A sondagem Vulkan dessa bancada não disponibilizou extensão de superfície; o app prosseguiu em OpenGL.
- Trecho relevante de log: `Booted /qa/EBOOT.PBP...`. [Frame real](psp-ge-pc-wayland.png) capturado com grim no `HEADLESS-1` 960×540; SHA-256 `c4376f68505623e103fd21b13cd3df2c3ff45dc4633d33826079f19814663345`. Verificação visual: cena procedural preenche a janela, não splash ou menu.
- A sandbox deliberadamente não gravava na pasta do EBOOT; ocorreram avisos de tentativa de escrita em /qa e ausência de controls.ini. Sem crash no escopo observado. A prova só demonstra boot e renderização OpenGL da carga, não taxa de quadros, Mali, touchscreen, áudio ou comportamento sustentado no Rodin.
