# 01 — Hardware, firmware e drivers

## Plataforma

| Item | Valor | Como foi obtido |
|---|---|---|
| Dispositivo | POCO X7 Pro (`rodin`) | `getprop ro.product.device` |
| SoC | MediaTek Dimensity 8400-Ultra, MT6899 | `ro.soc.model`, `/proc/device-tree` |
| CPU | 8× Cortex-A725 (1×3,25 + 3×3,1 + 4×2,1 GHz) | `ro.soc.model`/spec pública |
| GPU | Mali-G720 MC7 | log do HAL `CmdL` e `/sys/class/devfreq/13000000.mali` |
| RAM | 12 GB | `free -h` (10 GiB visíveis no chroot) |
| Kernel | 6.6.144-EVONIX-COS-O+-V4.6.1 aarch64 | `uname -a` |
| Android | 17 (SDK 37), vendor MediaTek/Oplus | `getprop` |
| Root | KernelSU (`u:r:ksu:s0`) | `/proc/self/attr/current` |

O chroot Arch compartilha o kernel e o namespace de mounts do Android: `/vendor`, `/system`,
`/apex`, `/odm`, `/product` e `/dev` estão visíveis. Isso permitiu ler a pilha vendor sem `adb`.

## Módulos de kernel

```
sapu                   28672  0
apusys               1347584  0
apu_top               270336  1 apusys
mtk_sec_heap           45056  8 ...,sapu
mtk_slbc               32768 19 ...,apusys,...
mtk_iommu_util         20480  3 apusys,...
mtk_qos                40960  5 ...,apusys,...
mtk_peak_power_budget  86016  5 ...,apusys,...
```

Drivers registrados dentro do módulo `apusys` (`/sys/module/apusys/drivers`):

```
platform:mtk-apu          platform:mtk_mvpu        platform:apusys
platform:vpu              platform:apumem_driver  platform:apusys_drv_apummu
platform:secure_apu_smmu  platform:apusys_aov_smmu platform:apu_hw_logger
platform:apu_sw_logger    platform:apusys_dump     platform:apusys_mnoc
rpmsg:apu-ipi             rpmsg:apu-mdw-rpmsg      rpmsg:mdla-rx-rpmsg
rpmsg:mvpu-tx-rpmsg       rpmsg:mvpu-rx-rpmsg      rpmsg:apu-apummu-rpmsg
platform:edma             platform:mtk,edma-sub     platform:apusys-devapc
```

Interpretação: a APU é um subsistema com núcleo RISC-V (TinySys/APUSYS RV), mailbox/IPI,
EDMA, MDLA (NPU matricial), MVPU (vetorial) e APUMMU (IOMMU da APU). O `sapu` é o lado seguro.

## Nós de usuário

| Nó | Modo/owner | SELinux | Função provável |
|---|---|---|---|
| `/dev/apusys` | `crw-rw-rw-` alarm:1006 | `u:object_r:apusys_device:s0` | ioctl principal do middleware APUSYS |
| `/dev/apuext` | `crw-r--r--` root | `u:object_r:apuext_device:s0` | extensão/controle (somente leitura) |
| `/dev/apusys_apummu` | `crw-------` root | `u:object_r:device:s0` | IOMMU/mapeamento da APU |
| `/dev/apusys_sapu` | `crw-------` root | `u:object_r:device:s0` | APU segura (SAPU) |

Há ainda `/proc/apusys_rv/` (regdump, coredump, xfile) e `/proc/apusys_logger/` (log do firmware).
O HAL roda em `u:r:mtk_hal_neuralnetworks:s0`; o probe rodou em `u:r:ksu:s0`.

Não foi feito nenhum `ioctl`, escrita ou `mmap` nesses nós. O acesso de app é via NNAPI/HAL.

## Partições e firmware

`/dev/block/by-name`:

```
apusys_a   -> /dev/block/sdc34   (4 MiB / 4.194.304 bytes)
apusys_b   -> /dev/block/sdc67   (4 MiB / 4.194.304 bytes)
mvpu_algo_a-> /dev/block/sdc35   (64 MiB / 67.108.864 bytes)
mvpu_algo_b-> /dev/block/sdc68   (64 MiB / 67.108.864 bytes)
```

Cabeçalho lido (somente leitura):

```
apusys_a:    8816 8858 2027 1900 "tinysys-apusys-RV33_A"
mvpu_algo_a: 8816 8858 b0d7 0000 "mvpu_algo"
```

- `apusys` = imagem de firmware do núcleo RISC-V (RV33) do subsistema APU (formato TinySys).
- `mvpu_algo` = algoritmos/kernels do MVPU (não é um sistema de arquivos; imagem binária).
- O log de boot (`/proc/apusys_logger/raw_log`) mostra a inicialização do firmware:
  `TSyn1/2 ... vapu 950mv ...` e `edpa9/4 apuavs_*`, confirmando que o RV sobe no boot.

## Como a pilha se organiza

```
App / framework
   │  (NNAPI NDK ou NeuronAdapter)
   ▼
libneuralnetworks.so (APEX com.android.neuralnetworks)
   │  binder AIDL
   ▼
android.hardware.neuralnetworks-shim-service-mtk  (PID ~1948, user system)
   ├── APUWareApusysAidlServer.so / APUWareUtilsAidlServer.so  (AIDL V5/V1)
   ├── libneuron_adapter_mgvi.so  (NeuronAdapter 8.2.6)
   │      └── libnir_neon_driver_ndk.mtk.vndk.so  (compilador NIR on-device)
   ├── libneuron_runtime.so       (runtime de rede compilada)
   ├── libapu_mdw.so              (middleware APUSYS: sessão, memória, cmd)
   └── /dev/apusys  →  kernel apusys → firmware RV33 → MDLA5.3 / MVPU2.5 / EDPA1.2
```

Evidência dos mapas do processo do HAL:

```
/vendor/bin/hw/android.hardware.neuralnetworks-shim-service-mtk
/vendor/lib64/APUWareApusysAidlServer.so
/vendor/lib64/APUWareUtilsAidlServer.so
/vendor/lib64/libapu_mdw.so
/vendor/lib64/mt6899/libneuralnetworks_sl_driver_mtk_prebuilt.so
/vendor/lib64/mt6899/libneuron_adapter_mgvi.so
/vendor/lib64/vendor.mediatek.hardware.apuware.apusys-V5-ndk.so
/vendor/lib64/vendor.mediatek.hardware.apuware.utils-V1-ndk.so
```

## O que isso prova — e o que não prova

Prova: o hardware existe, o firmware sobe, os drivers estão ativos, há uma API de usuário
(NNAPI/AIDL) e a pilha proprietária está carregada.

Não prova: que qualquer modelo rode na NPU, que LLMs sejam suportados, nem que o acesso
seja estável/energeticamente eficiente. Isso é tratado em `03`, `04`, `05` e `06`.
