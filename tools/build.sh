#!/usr/bin/env bash
# Build the firmware into build/out/r75pro_iso.bin (run tools/setup.sh once before).
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
qmk=$root/build/qmk_firmware
[ -d "$qmk" ] || { echo "build.sh: run tools/setup.sh first" >&2; exit 1; }
toolchain=$(echo "$root"/build/toolchain/xpack-arm-none-eabi-gcc-*/bin)
export PATH="$toolchain:$root/build/venv/bin:$PATH"
export QMK_HOME=$qmk

# the keyboard and the radio driver stay in firmware/, QMK only sees links
for part in rk/r75pro_iso linker/wireless; do
    mkdir -p "$qmk/keyboards/$(dirname "$part")"
    ln -sfn "$root/firmware/keyboards/$part" "$qmk/keyboards/$part"
done

make -C "$qmk" rk/r75pro_iso:default -j"$(nproc)"
mkdir -p build/out
cp "$qmk/rk_r75pro_iso_default.bin" build/out/r75pro_iso.bin
# flash.sh refuses a short image that does not match this, such as a half-copied one
(cd build/out && sha256sum r75pro_iso.bin >r75pro_iso.bin.sha256)
