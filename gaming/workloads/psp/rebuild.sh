#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
if [[ $# != 2 ]]; then
  printf '%s\n' "Uso: $0 /caminho/pspdev-ubuntu-latest-x86_64.tar.gz /caminho/novo-EBOOT.PBP" >&2
  exit 2
fi
case "$(uname -s)/$(uname -m)" in
  Linux/x86_64) ;;
  *) echo "Este pino de toolchain é Linux x86_64, não o alvo do benchmark." >&2; exit 2 ;;
esac
archive="$(realpath "$1")"
dest="$(realpath -m "$2")"
test ! -e "$dest"
actual="$(sha256sum "$archive" | cut -d ' ' -f1)"
test "$actual" = 31a0ce300f9d8551fb0687a6272459216015dbdfabc2ecbfddb1ac4ce1e7d6b0
here="$(cd "$(dirname "$0")" && pwd)"
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT
tar -xf "$archive" -C "$temp"
export PSPDEV="$temp/pspdev" PATH="$temp/pspdev/bin:$PATH" SOURCE_DATE_EPOCH=1798675200 TZ=UTC LC_ALL=C
cp "$here/main.c" "$here/Makefile" "$temp"
make -C "$temp"
actual="$(sha256sum "$temp/EBOOT.PBP" | cut -d ' ' -f1)"
test "$actual" = bf5c1a5aa29af1887f5f923dbaa02efc3c6df770443812364b67362d533ca6cc
(set -C; cat "$temp/EBOOT.PBP" >"$dest")
printf '%s  %s\n' "$actual" "$dest"
