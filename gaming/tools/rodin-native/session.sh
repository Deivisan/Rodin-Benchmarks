#!/bin/bash
set -euo pipefail
umask 077
ulimit -c 0
test "$(uname -m)" = aarch64
# The outer runner is mandatory for thermal supervision, cgroup cleanup and quota.
test "${RODIN_EMU_SUPERVISED:-}" = 1 || { echo 'use the supervised command in README' >&2; exit 2; }
test "$(uname -r)" = 6.6.166-android15-8-maybe-dirty-rodin-arch1
test "$(id -u)" -ne 0
D=$(realpath "${RODIN_EMU_RUNTIME:?private tmpfs staging directory required}")
[[ "$D" =~ ^/run/rodin-emu-native\.[a-zA-Z0-9]+$ ]] && [[ -O "$D" ]] || exit 2
tr '\000' '\n' </proc/device-tree/compatible | grep -Fxq mediatek,MT6899 || exit 2
[[ "$(stat -f -c %T "$D")" == tmpfs ]] || exit 2
(cd "$D"; printf '%s  %s\n' bf5c1a5aa29af1887f5f923dbaa02efc3c6df770443812364b67362d533ca6cc EBOOT.PBP 20578c2ad1bb01ac88ffbf5ca6e5e4e6c0a23f9f0d7af675f316b7b387ab42f8 SkyHopper.EBOOT.PBP | sha256sum -c -)
P=/opt/rodin-stage/rodin-emulation-20261231; A=$P/rodin-emulation-v1
PH=/home/rodin/.local/share/rodin-phosh-native-20261231/runtime-root
mkdir -p "$D"/{rt,home,results}
rt=$(mktemp -d "$D/rt.XXXXXX")
S=rodin-emu-dedicated
closed(){ kill "${app:-}" "${ph:-}" 2>/dev/null || :; wait 2>/dev/null || :; }
trap closed EXIT
bwrap --die-with-parent --new-session --unshare-all --clearenv --uid 1000 --gid 1000 \
  --ro-bind "$PH" / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --bind "$rt" /phosh-runtime --ro-bind "$D/phoc.ini" /tmp/emu.ini \
  --setenv XDG_RUNTIME_DIR /phosh-runtime --setenv XDG_SESSION_TYPE wayland --setenv LANG C --setenv PATH /usr/bin:/bin \
  --setenv WLR_BACKENDS headless --setenv WLR_HEADLESS_OUTPUTS 1 --setenv WLR_RENDERER pixman --setenv LIBGL_ALWAYS_SOFTWARE 1 \
  -- /bin/bash -c 'export DBUS_SESSION_BUS_ADDRESS=unix:path=/phosh-runtime/dbus; dbus-daemon --session --address="$DBUS_SESSION_BUS_ADDRESS" --fork; exec /usr/bin/phoc --no-xwayland --socket "$1" -C /tmp/emu.ini' sh "$S" >"$D/results/phoc.log" 2>&1 & ph=$!
for i in {1..35}; do test ! -S "$rt/$S" || break; kill -0 "$ph"; sleep .15; done
test -S "$rt/$S"
export XDG_RUNTIME_DIR="$rt" WAYLAND_DISPLAY=$S
env -u DISPLAY wayland-info >"$D/results/protocols.log" 2>&1
BASE=(bwrap --die-with-parent --new-session --unshare-all --clearenv --uid 1000 --gid 1000 --ro-bind /usr/bin /usr/bin --ro-bind /usr/lib /usr/lib --dir /usr/share --ro-bind-try /usr/share/fonts /usr/share/fonts --ro-bind-try /usr/share/locale /usr/share/locale --ro-bind-try /usr/share/drirc.d /usr/share/drirc.d --ro-bind-try /usr/share/libdrm /usr/share/libdrm --ro-bind-try /usr/share/glvnd /usr/share/glvnd --ro-bind-try /usr/share/X11/xkb /usr/share/X11/xkb --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib /lib64 --proc /proc --dev /dev --tmpfs /tmp --dir /etc --ro-bind-try /etc/ld.so.cache /etc/ld.so.cache --ro-bind-try /etc/fonts /etc/fonts --bind "$rt" /rt --bind "$D/home" /home/lab --ro-bind "$P" "$P" --ro-bind "$D/EBOOT.PBP" /qa/EBOOT.PBP --ro-bind "$A/usr/share/ppsspp" /usr/share/ppsspp --setenv PATH /usr/bin:/bin --setenv HOME /home/lab --setenv XDG_RUNTIME_DIR /rt --setenv WAYLAND_DISPLAY "$S" --setenv XDG_SESSION_TYPE wayland --setenv LANG C --setenv SDL_VIDEODRIVER wayland --setenv SDL_AUDIODRIVER dummy --setenv SDL_VIDEO_DRIVER wayland --setenv SDL_AUDIO_DRIVER dummy --setenv LIBGL_ALWAYS_SOFTWARE 1 --setenv GALLIUM_DRIVER llvmpipe --setenv LP_NUM_THREADS 1 --ro-bind "$D/probe.py" /qa/probe.py --ro-bind "$D/SkyHopper.EBOOT.PBP" /qa/SkyHopper.PBP --ro-bind-try /usr/share/mime /usr/share/mime --ro-bind-try /usr/share/icons /usr/share/icons --ro-bind-try /usr/share/glycin-loaders /usr/share/glycin-loaders --ro-bind-try /usr/share/gtk-3.0 /usr/share/gtk-3.0 --ro-bind-try /usr/share/glib-2.0 /usr/share/glib-2.0 --ro-bind /usr/lib/libdecor/plugins-1/libdecor-cairo.so /decor/libdecor-cairo.so --setenv LIBDECOR_PLUGIN_DIR /decor --setenv MESA_SHADER_CACHE_DISABLE true --setenv LD_LIBRARY_PATH "$P/ppsspp-libs" --setenv XDG_DATA_DIRS "$A/usr/share:/usr/share")
printf '[General]\nDebugOverlay = 2\n[Graphics]\niShowStatusFlags = 2\nFrameSkip = 0\nAutoFrameSkip = False\nGPUBackend = 0 (OPENGL)\nInternalResolution = 1\n[Sound]\nEnable = False\n' >"$D/ppsspp.ini"
mkdir -p "$D/home/.config/ppsspp/PSP/SYSTEM"; cp "$D/ppsspp.ini" "$D/home/.config/ppsspp/PSP/SYSTEM/ppsspp.ini"
"${BASE[@]}" -- /usr/bin/python3 /qa/probe.py >"$D/results/renderer.log" 2>&1
[[ "$#" -ge 1 && "$#" -le 3 ]] || exit 2
for what in "$@"; do
 case "$what" in
  psp) CMD=("$A/usr/bin/PPSSPPSDL" --fullscreen /qa/EBOOT.PBP);;
  sky) CMD=("$A/usr/bin/PPSSPPSDL" --fullscreen /qa/SkyHopper.PBP);;
  mgba) CMD=("$A/usr/bin/retroarch" --verbose -f --config "$A/profile/retroarch.cfg" -L "$A/usr/lib/libretro/mgba_libretro.so" "$A/profile/rodin-gba-bars.gba");;
  *) exit 2;;
 esac
 if [[ "$what" == sky ]]; then
   # Announce one continuous virtual keyboard *before* the Wayland app binds seat.
   wtype -s 5500 -P z -s 170 -p z -s 280 -P z -s 110 -p z -s 280 -P z -s 110 -p z -s 320 -P Right -s 650 -p Right -s 300 -P z -s 80 -p z >"$D/results/sky-input.log" 2>&1 & inputpid=$!
 fi
 if [[ "$what" == sky ]]; then _trace=(--setenv WAYLAND_DEBUG client); else _trace=(); fi
 "${BASE[@]}" "${_trace[@]}" -- "${CMD[@]}" >"$D/results/$what.log" 2>&1 & app=$!
 for j in 1 2 3; do
  if [[ "$what" == sky ]]; then if [[ "$j" == 1 ]]; then sleep 5.7; else sleep .23; fi; else sleep 2; fi; kill -0 "$app" 2>/dev/null || { echo "$what exited early" >&2; exit 1; }
  timeout 4 grim -o HEADLESS-1 "$D/results/$what-$j.png"
 done
 kill "$app" 2>/dev/null || :; wait "$app" || :; app=; if [[ -v inputpid ]]; then wait "$inputpid" || :; unset inputpid; fi
done
