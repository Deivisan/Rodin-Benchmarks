#!/bin/bash
set -euo pipefail
d=$1
[[ "$d" =~ ^/run/rodin-tiny-fps\.[a-zA-Z0-9]+$ && $(stat -f -c %T "$d") == tmpfs ]]
test "$(uname -m)" = aarch64
test "$(uname -r)" = 6.6.166-android15-8-maybe-dirty-rodin-arch1
tr '\0' '\n' </proc/device-tree/compatible | grep -Fxq mediatek,MT6899
cd "$d"
sha256sum -c SHA256SUMS
icd=/opt/mesa-kbase/share/vulkan/icd.d/panfrost_icd.aarch64.json
dso=/opt/mesa-kbase/lib/libvulkan_panfrost.so
sha256sum "$icd" "$dso"
cat "$icd"
declare sf="" bf=""
for z in /sys/class/thermal/thermal_zone*; do
 t=$(cat "$z/type"); case "$t" in soc_max) sf=$z/temp;; battery) bf=$z/temp;; esac
done
read_t() {
 [[ -n "$sf" && -n "$bf" ]] && read -r soc <"$sf" && read -r bat <"$bf" &&
 [[ "$soc" =~ ^[0-9]+$ && "$bat" =~ ^[0-9]+$ ]] && ((soc>0 && bat>0 && soc<90000 && bat<39000))
}
read_t || exit 40; ((soc<50000)) || exit 41
mkdir -m700 "$d/out"; chown 65534:65534 "$d/out"
box=(setpriv --reuid=65534 --regid=65534 --clear-groups
 bwrap --unshare-all --die-with-parent --new-session --clearenv
 --ro-bind /usr /usr --symlink usr/lib /lib --symlink usr/lib /lib64
 --dir /etc --ro-bind /etc/ld.so.cache /etc/ld.so.cache --proc /proc --remount-ro /proc
 --ro-bind /sys /sys --dev /dev --dev-bind /dev/mali0 /dev/mali0 --tmpfs /tmp
 --ro-bind /opt/mesa-kbase /opt/mesa-kbase --ro-bind "$d/tiny-vulkan" /probe
 --bind "$d/out" /out
 --setenv HOME /tmp --setenv XDG_CACHE_HOME /tmp --setenv XDG_RUNTIME_DIR /tmp
 --setenv MESA_SHADER_CACHE_DISABLE true --setenv VK_LOADER_LAYERS_DISABLE '~implicit~'
 --setenv VK_DRIVER_FILES "$icd" --setenv VK_LAYER_PATH /empty
 --setenv PAN_KMOD_RESTRICT_TO_BACKENDS kbase --setenv PANVK_KBASE_DEVICE /dev/mali0)
faults_since() {
 journalctl -k --since "@$1" -o cat --no-pager | grep -ciE 'GPU fault|CS[_ ]FAULT|GPU.*reset|GPU.*hang|kernel panic|Oops:|TILE_RANGE|CSF.*(warn|timeout)|gpu.*(timeout|fault)' || :
}
for mode in uncapped pace60; do
 read_t || exit 40; ((soc<50000)) || exit 41
 printf 'begin mode=%s soc_mC=%s battery_mC=%s\n' "$mode" "$soc" "$bat"
 t0=$(date +%s)
 setsid taskset -c 0 nice -n 15 timeout -k 1 9 "${box[@]}" /probe mali "$mode" "/out/$mode.csv" >"$d/out/$mode.log" 2>&1 &
 pid=$!
 cleanup(){ kill -TERM -- "-$pid" 2>/dev/null || true; }
 trap cleanup EXIT TERM INT HUP
 last=$soc; rises=0
 while kill -0 "$pid" 2>/dev/null; do
   read_t || { echo thermal_abort; exit 42; }
   if ((soc-last>=5000)); then rises=$((rises+1)); else rises=0; fi
   ((rises<3)) || { echo rapid_rise_abort; exit 42; }
   printf 'thermal mode=%s monotonicish=%s soc_mC=%s battery_mC=%s\n' "$mode" "$(date +%s.%N)" "$soc" "$bat"
   last=$soc; sleep .2
 done
 rc=0; wait "$pid" || rc=$?
 trap - EXIT TERM INT HUP
 read_t || exit 43
 printf 'end mode=%s soc_mC=%s battery_mC=%s rc=%s\n' "$mode" "$soc" "$bat" "$rc"
 cat "$d/out/$mode.log"
 f=$(faults_since "$t0"); echo "kernel_fault_markers=$f"
 [[ "$rc" = 0 && "$f" = 0 ]] || exit 44
 # Keep exactly two short windows and ensure a return to cool baseline.
 if [[ "$mode" = uncapped ]]; then sleep 2; fi
done
