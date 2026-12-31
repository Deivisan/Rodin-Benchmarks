#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
[ "$#" = 1 ] && [ ! -e "$1" ] || { echo 'usage: rebuild.sh NEW-OUTPUT.elf' >&2; exit 2; }
d=$(dirname "$(realpath "$0")"); t=$(mktemp -d); trap 'rm -rf -- "$t"' EXIT
llvm-mc -triple=mipsel-unknown-elf -mcpu=mips3 -filetype=obj "$d/main.S" -o "$t/main.o"
ld.lld -m elf32ltsmip --build-id=none -z max-page-size=4096 -T "$d/link.ld" "$t/main.o" -o "$t/scene.elf"
(cd "$t" && echo 'be5959ae2812fde745334646a497d1dfb6d3639ea97102384c9a84b0350b7ec6  scene.elf' | sha256sum -c -)
cp --no-clobber "$t/scene.elf" "$1"
