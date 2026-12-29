#!/usr/bin/env bash
# Fetch the compiler, QMK and the qmk command into build/. No root, safe to run again.
set -euo pipefail
cd "$(dirname "$0")/.."
build=$PWD/build
gcc_version=14.2.1-1.1
archive=xpack-arm-none-eabi-gcc-$gcc_version-linux-x64.tar.gz
url=https://github.com/xpack-dev-tools/arm-none-eabi-gcc-xpack/releases/download/v$gcc_version
qmk=$build/qmk_firmware
qmk_commit=ec8a1b6549a059cac1d284ec8b6377f63af75d05 # tag 0.34.8

mkdir -p "$build/downloads" "$build/toolchain"
if [ ! -x "$build/toolchain/xpack-arm-none-eabi-gcc-$gcc_version/bin/arm-none-eabi-gcc" ]; then
    curl -fL --retry 3 -sS -o "$build/downloads/$archive" "$url/$archive"
    curl -fL --retry 3 -sS -o "$build/downloads/$archive.sha" "$url/$archive.sha"
    (cd "$build/downloads" && sha256sum -c "$archive.sha")
    tar -xzf "$build/downloads/$archive" -C "$build/toolchain"
fi

[ -d "$qmk" ] || git clone -q --depth 1 --branch 0.34.8 https://github.com/qmk/qmk_firmware "$qmk"
[ "$(git -C "$qmk" rev-parse HEAD)" = "$qmk_commit" ] || { echo "setup.sh: $qmk is not QMK 0.34.8" >&2; exit 1; }
git -C "$qmk" submodule update -q --init --depth 1 lib/chibios lib/chibios-contrib lib/printf

[ -x "$build/venv/bin/python" ] || python3 -m venv "$build/venv"
"$build/venv/bin/pip" install -q qmk -r "$qmk/requirements.txt"
echo "setup.sh: done"
