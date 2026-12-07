# 02 — Runtime, serviços e SDK

## Serviços ativos

`/system/bin/service list` (trecho):

```
58  android.hardware.neuralnetworks.IDevice/mtk-dsp_shim
59  android.hardware.neuralnetworks.IDevice/mtk-mdla_shim
60  android.hardware.neuralnetworks.IDevice/mtk-neuron_shim
458 vendor.mediatek.hardware.apuware.apusys.INeuronApusys/default
459 vendor.mediatek.hardware.apuware.utils.IApuwareUtils/default
```

Manifests VINTF:

- `manifest_apuware_apusys_aidl.xml`: `vendor.mediatek.hardware.apuware.apusys`, versão **5**,
  interface `INeuronApusys`, instância `default`.
- `manifest_apuware_utils_aidl.xml`: `vendor.mediatek.hardware.apuware.utils`, versão **1**,
  `IApuwareUtils`, instância `default`.
- `android.hardware.neuralnetworks-shim-service-mtk.xml`: `android.hardware.neuralnetworks`
  versão **4**, com três FQNames: `mtk-dsp_shim`, `mtk-mdla_shim`, `mtk-neuron_shim`.

O executável é `/vendor/bin/hw/android.hardware.neuralnetworks-shim-service-mtk`
(881 KiB, também existe a variante `-lazy`). O `.rc` declara:

```
service neuralnetworks_hal_service_shim_mtk /vendor/bin/hw/android.hardware.neuralnetworks-shim-service-mtk
    class hal
    user system
    group system readproc
    task_profiles NNApiHALPerformance
on property:ro.vendor.mtk_nn_baseline_support=1
    start neuralnetworks_hal_service_shim_mtk
```

O mesmo processo hospeda **APUWare + NNAPI HAL**: seus mapas incluem `APUWareApusysAidlServer.so`,
`APUWareUtilsAidlServer.so`, `libapu_mdw.so`, `libneuron_adapter_mgvi.so` e
`libneuralnetworks_sl_driver_mtk_prebuilt.so`.

## API APUWare (AIDL V5)

Símbolos exportados por `vendor.mediatek.hardware.apuware.apusys-V5-ndk.so` (nomes C++):

```
INeuronApusysDefault::setCallback / unSetCallback
session_createCmd / session_deleteCmd
session_memAlloc / session_memImport / session_memFree / session_memFlush
session_queryInfo
cmd_createSubcmd / cmd_setParam / cmd_setParams
cmd_runAsync / cmd_runFence / cmd_runFence_v2 / cmd_runWithType / cmd_cachedAndRun
cmd_getRunInfo / cmd_getRunInfos
subCmd_addCmdBuf / subCmd_setParam / subCmd_setParams / subCmd_getRunInfo
```

É uma interface de **baixo nível**: sessão, alocação/importação de memória (dmabuf), construção de
comandos e subcomandos, execução síncrona/assíncrona com fence. Não há documentação pública do
formato dos comandos; usar isso direto significa falar com o firmware por engenharia reversa, o
que está fora do escopo seguro. O uso pretendido é via `libapu_mdw.so` (mesma API em C) ou,
acima, via NeuronAdapter/NNAPI.

`libapu_mdw.so` exporta a versão C equivalente:

```
apusysSession_createInstance / deleteInstance
apusysSession_memAlloc / memAllocV1 / memImport / memFree / memFlush
apusysSession_createCmd / deleteCmd / cmdBufAlloc / cmdBufFree
apusysCmd_build / setParam / run / runAsync / runFence / runWithType / wait / getRunInfo
apusysSubCmd_addCmdBuf / setParam / getRunInfo
apusysSession_queryDeviceNum / queryDeviceMetaData / queryInfo / setDevicePower
```

## NeuronAdapter (API proprietária de alto nível)

`/vendor/lib64/mt6899/libneuron_adapter_mgvi.so` (10 MB) exporta uma API quase idêntica à NNAPI:

```
Neuron_getDeviceCount / getDevice / getVersion / getFeatureSupportedStatus
NeuronModel_create / addOperand / addOperation / addOperationExtension
NeuronModel_setOperandValue / setOperandPerChannelQuantParams / setOperandShapeHint
NeuronModel_getSupportedOperations / getSupportedOperationsForDevices
NeuronCompilation_create / createForDevices / createForMultiExecutions / createWithOptions
NeuronCompilation_finish / storeCompiledNetwork / setCaching / setL1MemorySizeKb
NeuronExecution_create / setInput(FromMemory) / setOutput(FromMemory) / compute / startComputeWithDependencies
NeuronMemory_createFromFd / createFromAHardwareBuffer
```

Extensões MediaTek visíveis nas strings:

```
com.mediatek.compiled_network
com.mediatek.general_operation
libnir_neon_driver_ndk.mtk.vndk.so
libarmnn_ndk.mtk.vndk.so / libarmnn.so
libcmdl_ndk.mtk.vndk.so / libcmdl.so
```

`com.mediatek.compiled_network` é o gancho para carregar uma rede já compilada (DLA) via
NeuronAdapter; `com.mediatek.general_operation` permite operações customizadas.

## Compilação on-device

O log do HAL mostra o fluxo de compilação em tempo real:

```
I/NeuronCanonicalDelegate: Delegate of device: mtk-neuron
I/NeuronImplementation: NeuronAdapter version: 8.2.6
I/ExecutionPlan: ExecutionPlan::SimpleBody::finish: compilation finished successfully on mtk-neuron
I/ExecutionPlan: ... on mtk-neuron_shim
```

Ou seja: o modelo NNAPI é traduzido para NIR e compilado **no aparelho** para o target
(MDLA/MVPU/EDPA) antes de executar. Para `mtk-mdla` e `mtk-dsp`, a compilação pode falhar com
`BAD_DATA` quando o tipo/op não é suportado (ver `03`).

## SDK público: NeuroPilot Express 8.0.8 (build 20250925)

Baixado de `https://s3.ap-southeast-1.amazonaws.com/mediatek.neuropilot.com/...`
(82.522.114 bytes). Conteúdo:

```
api/NeuronAdapter.h                         (header da API)
libneuronusdk_adapter.mtk.so                (ARM64, runtime/adapter)
libneuron_buffer_allocator.so               (ARM64, alocador DMA)
mtk_neuron-8.2.23-py3-none-linux_x86_64.whl (compilador NIR + serviço HTTP)
mtk_converter-8.13.0+public-...whl          (conversor de modelos)
```

O wheel `mtk_neuron` contém:

```
mtk_neuron/bin/nir-compilation-service      (ELF x86-64, 12,9 MB)
mtk_neuron/lib/libextract_shared.so.8.2.23
mtk_neuron/lib/libc++.so.1
```

O serviço expõe `/hello`, `/compile`, `/status`, `/result` e recebe o modelo + string de opções
(`--arch`, `--check-target-only`, `--show-exec-plan`, etc.). O wrapper Python aceita
`kind=1` (MLIR), `2` (NUR) e `4` (TFLite).

**Presets de alvo embutidos no binário** (extraídos com `strings`):

```json
"mt6991": ["edpa1.2", "mdla5.5", "mvpu2.5"],
"mt6989": ["edpa1.0", "mdla5.1", "mvpu2.5"],
"mt6899": ["edpa1.2", "mdla5.3", "mvpu2.5"],
"mt6897": ["edpa1.0", "mdla5.0", "mvpu2.5"],
"mt8678": ["edpa1.2", "mdla5.5", "mvpu2.5"]
```

Isso confirma: **o compilador offline conhece o MT6899 e o target MDLA5.3/MVPU2.5/EDPA1.2.**
O binário é x86-64; neste aparelho há `qemu-x86_64`, mas não há sysroot x86-64 com glibc, então
ele **não foi executado** nesta investigação. Também não foi possível validar um `.dla` ponta a ponta.

Strings relevantes do compilador (suporte a 4-bit em MDLA5):

```
--mdla5-wt-pruned
--split-16a4w-conv-oc
The weight of given model has been pruned for MDLA5.x
```

## Bibliotecas no vendor (resumo)

| Biblioteca | Tamanho | Papel |
|---|---:|---|
| `libneuron_adapter_mgvi.so` | 10,2 MB | adaptador Neuron/NNAPI + compilador NIR |
| `libneuron_runtime.so` | 2,1 MB | runtime de rede compilada (`.dla`) |
| `libneuron_wrapper.so` | 199 KB | wrapper C++ `NeuronSDK::NeuronRuntime_*` |
| `libneuron_graph_delegate.mtk.so` | 300 KB | delegate TFLite → Neuron |
| `libneuralnetworks_sl_driver_mtk_prebuilt.so` | 2,1 MB | driver NNAPI SL (support library) |
| `libmvpu_runtime*.so` / `libmvpu_engine*.so` | 1,6–5,8 MB | runtime/engine do MVPU |
| `libmvpu_clc_cl_compiler.so` | 58 MB | compilador MVPU (CL) |
| `libmvpuop_mtk_nn.so` | 18,9 MB | operadores NN do MVPU |
| `libapu_mdw.so` | 167 KB | middleware APUSYS |
| `libnir_neon_driver_ndk.mtk.vndk.so` | 8,9 MB | driver NIR |
| `libarmnn_ndk.mtk.vndk.so` | 19 MB | backend ArmNN |
| `libcmdl_ndk.mtk.vndk.so` | 1,4 MB | backend GPU/OpenCL (CmdL) |

`nativeloader` expõe várias dessas libs a apps via `system_exposed_libraries`
(`libneuronusdk_adapter.mtk.so`, `libtflite_mtk.mtk.so`, `libmvpu_runtime*.mtk.so`, …),
o que sustenta o caminho de app via TFLite Shim/NeuronAdapter além do NNAPI.

## Suporte oficial a LLM (checagem externa)

| Stack | SoCs listados | MT6899? |
|---|---|---|
| LiteRT-LM (NPU, MediaTek NeuroPilot) | MT6989, MT6991 | **não** |
| ExecuTorch backend MediaTek | D9300 (MT6989), D9400 (MT6991) | **não** |
| NeuroPilot Express SDK (compilador) | presets incluem MT6899 | **sim** (compilador) |

Conclusão: há compilador para o SoC, mas os pipelines públicos de **LLM** não listam o MT6899.
