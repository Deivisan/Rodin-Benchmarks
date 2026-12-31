#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Host-only build. Arguments: output directory; ARM64 linker directory for verified loader.
set -euo pipefail
[[ $# == 2 ]]; src=$(cd -- "$(dirname -- "$0")" && pwd)
out=$(realpath -m -- "$1"); lib=$(realpath -e -- "$2"); mkdir -p -- "$out"
for sh in vert frag; do
  glslangValidator --quiet -V --target-env vulkan1.0 -S "$sh" "$src/tri.$sh" -o "$out/$sh.spv"
  spirv-val --target-env vulkan1.0 "$out/$sh.spv"
done
python - "$out" <<'PY'
import pathlib,struct,sys
p=pathlib.Path(sys.argv[1])
with (p/"shader.h").open("w") as f:
 for n in ("vert","frag"):
  b=(p/(n+".spv")).read_bytes()
  words=struct.unpack("<"+"I"*(len(b)//4),b)
  f.write("static const uint32_t "+n+"[]={"+",".join(map(hex,words))+"};\n")
PY
# Supply only Vulkan headers; never add x86_64 libc headers to the cross compiler.
mkdir -p "$out/includes"
ln -sfn /usr/include/vulkan "$out/includes/vulkan"
ln -sfn /usr/include/vk_video "$out/includes/vk_video"
mkdir -p "$out/vk-link"
ln -sfn "$lib/libvulkan.so.1" "$out/vk-link/libvulkan.so.1"
aarch64-linux-gnu-gcc -std=c11 -O2 -Wall -Wextra -Werror -I"$out" -I"$out/includes" "$src/bench.c" -L"$out/vk-link" -Wl,-rpath-link,"$lib" -l:libvulkan.so.1 -o "$out/tiny-vulkan"
