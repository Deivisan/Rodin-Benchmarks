#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run only through the same externally leased, resource-bounded thermal-run.py
# profile as session.sh. No input is fetched, and no emulator is installed.
set -euo pipefail
umask 077
[[ "$#" == 3 && "$EUID" != 0 && "${RODIN_EMU_SUPERVISED:-}" == 1 ]] || { echo 'expected: supervised ordinary user; BOX64 FIXTURES WINE_USR'; exit 2; }
[[ "$(uname -m)" == aarch64 && "$(uname -r)" == 6.6.166-android15-8-maybe-dirty-rodin-arch1 ]]
tr '\0' '\n' </proc/device-tree/compatible | grep -Fxq mediatek,MT6899
bx=$(realpath -e -- "$1"); fx=$(realpath -e -- "$2"); wu=$(realpath -e -- "$3")
check(){ local h=$1 f=$2; [[ -f "$f" && "$(sha256sum -- "$f" | cut -d' ' -f1)" == "$h" ]]; }
check 58e26dabbff224b34abcdd55418386fe54584c11d5e85d8a65d3827c0176e059 "$bx"
check 7ce3414a58f781275e9096e4ac243a1cc2921d10a1c09932576c87e3408b09f5 "$fx/elf64"
check f1dd2fc3fdb9194e4fd19747af55014783a53126ac7b7e7b1ec9475c8ae81697 "$fx/lib64/librodin-fixture.so"
check f1c7f911ead92312c1abd7c4932bfb6fcc28f37f29f27f1dfb110638737da038 "$wu/bin/wine"
check ed1bd57e061ed8fe524dcf40d0ac2c3818a58626622f968fe890a2abab7e0a87 "$wu/lib/wine/x86_64-unix/ntdll.so"
check 9b9ab52d09988d978e19870a1f333fc187debedf4eb119aa09ebb7fb882ceadf "$wu/lib/libgcc_s.so.1"
# Only the private namespace sees these paths. /home/lab isn't a real user's home.
sb=(bwrap --die-with-parent --new-session --unshare-all --clearenv --uid 1000 --gid 1000
 --ro-bind /usr/bin /usr/bin --ro-bind /usr/lib /usr/lib --symlink usr/bin /bin
 --symlink usr/lib /lib --symlink usr/lib /lib64 --proc /proc --dev /dev
 --tmpfs /tmp --tmpfs /run --dir /etc --dir /home --tmpfs /home/lab
 --ro-bind "$wu" /opt/wine --ro-bind "$bx" /opt/box64 --ro-bind "$fx" /fixtures
 --setenv PATH /usr/bin:/bin --setenv LANG C --setenv HOME /home/lab --setenv BOX64_NORCFILES 1
 --setenv BOX64_NOBANNER 1 --setenv BOX64_LOG 1 --setenv BOX64_LD_LIBRARY_PATH /opt/wine/lib)
set +e
out=$("${sb[@]}" -- /opt/box64 /fixtures/elf64 2>&1); rc=$?
set -e
[[ "$rc" == 44 ]]; grep -Fx 'RODIN_W2_ELF64_DLOPEN_OK checksum=1961128199' <<<"$out"
out=$("${sb[@]}" -- /opt/box64 /opt/wine/bin/wine --version 2>&1)
grep -Fx 'wine-11.23' <<<"$out"
