#!/usr/bin/env bash
# Baixa os binários pré-compilados ARM64 usados na preparação dos benchmarks.
# NAO executa benchmark nenhum: so download + verificacao de hash + extracao.
# Uso: bash tools/baixar-prebuilt.sh
set -euo pipefail
cd "$(dirname "$0")/prebuilt"
mkdir -p .

curl -L --fail -o sherpa-onnx-v2.0.3-linux-aarch64-shared-cpu.tar.bz2 \
  https://github.com/k2-fsa/sherpa-onnx/releases/download/v2.0.3/sherpa-onnx-v2.0.3-linux-aarch64-shared-cpu.tar.bz2
curl -L --fail -o onnxruntime-linux-aarch64-1.32.0.tgz \
  https://github.com/microsoft/onnxruntime/releases/download/v1.32.0/onnxruntime-linux-aarch64-1.32.0.tgz

echo "c42748225180235bdd4ba10f8c4575b54beb8d5b26a5303bb3051026a0fe4e53  sherpa-onnx-v2.0.3-linux-aarch64-shared-cpu.tar.bz2" | sha256sum -c -
echo "81a46251dd90da4122f4b9ceb4433f836fbc79ee1eddffca7c09033af81a1939  onnxruntime-linux-aarch64-1.32.0.tgz" | sha256sum -c -

tar -xjf sherpa-onnx-v2.0.3-linux-aarch64-shared-cpu.tar.bz2
tar -xzf onnxruntime-linux-aarch64-1.32.0.tgz
sha256sum sherpa-onnx-v2.0.3-linux-aarch64-shared-cpu.tar.bz2 onnxruntime-linux-aarch64-1.32.0.tgz > SHA256SUMS.txt
echo "OK: binarios em $(pwd)"
