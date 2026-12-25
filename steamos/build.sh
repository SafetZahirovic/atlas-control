#!/usr/bin/env bash
# Builds the fan driver (py_modules/atlas_fan.c) for SteamOS, which has nothing to build it with.
# Needs x86_64 Linux with gcc, make, zstd and binutils. Nothing is loaded or installed.
#   steamos/build.sh py_modules/steamos
# Afterwards write down what was built from what. The release stops if the driver was changed without building again:
#   sha256sum py_modules/atlas_fan.c py_modules/steamos/*.ko > steamos/drivers.sha256
# The kernels' build files come from Valve. Add a line here for a new kernel: CHANNEL PACKAGE
set -euo pipefail
source="$(cd "$(dirname "$0")/.." && pwd)/py_modules/atlas_fan.c"
out=$(mkdir -p "$1" && cd "$1" && pwd)
mirror=https://steamdeck-packages.steamos.cloud/archlinux-mirror
kernels="
jupiter-3.9  linux-neptune-72-headers-7.2.15.valve.stable3.9.3-1
jupiter-3.10 linux-neptune-73-headers-7.3.5.valve1-1
jupiter-main linux-neptune-73-headers-7.3.8.valve1-1
jupiter-3.10 linux-neptune-73-headers-7.3.9.valve1-1
jupiter-main linux-neptune-73-headers-7.3.9.valve2-1
"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

one() {
  local folder="$work/$2" build release
  mkdir -p "$folder/m"
  curl -sfL --retry 2 "$mirror/$1/os/x86_64/$2-x86_64.pkg.tar.zst" -o "$folder/p.zst"
  tar -C "$folder" -I zstd -xf "$folder/p.zst"
  build=$(echo "$folder"/usr/lib/modules/*/build)
  release=$(cat "$build/include/config/kernel.release")
  cp "$source" "$folder/m/atlas_fan.c"
  echo "obj-m := atlas_fan.o" > "$folder/m/Makefile"
  # Without the type information for debugging: that needs pahole and the kernel itself
  if ! make -C "$build" M="$folder/m" CONFIG_DEBUG_INFO_BTF_MODULES= modules > "$folder/log" 2>&1; then
    echo "FAILED $release: $(grep -m1 -i 'error' "$folder/log")"
    return 1
  fi
  strip --strip-debug "$folder/m/atlas_fan.ko"
  [[ "$(modinfo -F vermagic "$folder/m/atlas_fan.ko")" == "$release "* ]]
  cp "$folder/m/atlas_fan.ko" "$out/$release.ko"
  echo "ok $release"
}

jobs=() failed=0
while read -r channel package; do
  [[ -z "$package" ]] && continue
  one "$channel" "$package" & jobs+=($!)
done <<< "$kernels"
for job in "${jobs[@]}"; do wait "$job" || failed=1; done
exit $failed
