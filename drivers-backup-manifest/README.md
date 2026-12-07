# Backup de drivers — APU/NPU + Vulkan/Mali + llama.cpp e benchmarks (rodin)

Pacote de drivers e binários compilados do **POCO X7 Pro (`rodin`, MT6899)**, resgatados do chroot Arch Linux em **2026-12-06** antes/junto da reinstalação da ROM.

- **ROM no momento da coleta:** Infinity X 4.3 (Android 17)
- **Kernel:** `6.6.163-EronXCore-OSS-Kernel`
- **Origem:** `/root/apuprobe`, `/vendor/lib64`, `/root/llama.cpp/build/bin`, `~/Projetos/android/bench`
- **Manifesto com sha256 de cada arquivo:** `MANIFEST-sha256.txt`

## Conteúdo

| Pasta | O que é |
|---|---|
| `apu-npu/` | Probes de APU/NPU compilados à mão (`bench3`, `enum`, `fc4`, `fc5_1..3`) com fontes `.c`, headers NDK (`NeuralNetworks.h`, `nn_new.h`) e as libs de driver MediaTek (`libneuron_*`, `libapu*`, `libapusys`, `libnputils`, `APUWare*`, `vendor.mediatek.hardware.apuware*`). Os arquivos de `mt6899/` são os originais do subdiretório do vendor, já copiados também na raiz sem symlink. |
| `vulkan/` | Driver GPU: `vulkan.mali.so` (Vulkan ICD, `/vendor/lib64/hw/mt6899/`) e `libGLES_mali.so` (GLES, `/vendor/lib64/egl/mt6899/`). |
| `llama/` | Binário `llama-bench` + `libllama`/`libggml` (build Release `-O3 -DNDEBUG`, fonte llama.cpp @ `230c2d5d`) e o `CMakeCache.txt` com as flags exatas. |
| `benchmarks/` | `benchncnn`, `benchncnn_llm`, os cross-compilados Android (`bench/bin`), os dois builds do `llm_bench` (MNN) e os **textos/parâmetros** dos benchmarks (`*_param_data.h`, `param/`). |

## Como usar (chroot Arch no aparelho)

```sh
# extrair
unzip rodin-drivers-apu-npu-vulkan-2026-12-06.zip

# libs do vendor: copiar de volta para o vendor (somente leitura no sistema normal)
#   apu-npu/libneuron_*.so   -> /vendor/lib64/
#   apu-npu/mt6899/*         -> /vendor/lib64/mt6899/
#   vulkan/vulkan.mali.so    -> /vendor/lib64/hw/mt6899/
#   vulkan/libGLES_mali.so   -> /vendor/lib64/egl/mt6899/

# probes e benchmarks (chroot)
cp apu-npu/bench3 apu-npu/enum apu-npu/fc* /root/apuprobe/ 2>/dev/null || true
cp benchmarks/build/ncnn-native/benchmark/benchncnn /usr/local/bin/

# llamacpp
cp -a llama/* /root/llama.cpp/build/bin/
sha256sum -c MANIFEST-sha256.txt   # rodar de dentro da pasta extraída
```

## O que **não** está no pacote

- `apuprobe/sdk/` (216 MB): NeuroPilot Express SDK 8.0.8 — re-baixável da MediaTek; os headers usados estão aqui.
- NDK r28c (2,1 GB), pesos `.gguf`, venv do NetHunter — re-baixáveis.

## Complemento: SDK NeuroPilot

O SDK que ficou fora do zip principal (216 MB) está em `sdk/`, dividido em 4 zips independentes com `SHA256SUMS.txt` e README proprio.
