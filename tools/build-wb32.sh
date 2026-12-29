#!/usr/bin/env bash
# Build the two patched variants of WestberryTech's DFU tool. The unpatched tool
# removes the chip's read protection on its own (which erases the chip) and is
# never built or run.
#   tools/wb32-readonly/wb32-readonly  cannot erase, write or unprotect
#   tools/wb32-flash/wb32-flash        writes, but never unprotects
# Needs git, cmake, ninja, gcc, apt-get and the libusb-1.0-0 package. No root.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
work=$root/build/wb32
rev=656f6a5
libusb=$root/build/libusb
usbinc=$libusb/root/usr/include

mkdir -p "$work" "$libusb"
if [ ! -f "$usbinc/libusb-1.0/libusb.h" ]; then
    (cd "$libusb" && apt-get download libusb-1.0-0-dev && dpkg-deb -x libusb-1.0-0-dev_*.deb root)
fi
[ -d "$work/upstream" ] || git clone -q https://github.com/WestberryTech/wb32-dfu-updater "$work/upstream"
git -C "$work/upstream" checkout -q "$rev"

build() { # variant patch
    local src=$work/$1 binary
    rm -rf "$src"
    cp -r "$work/upstream" "$src"
    git -C "$src" apply "$2"
    cmake -S "$src" -B "$src/out" -G Ninja -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_C_FLAGS="-I$usbinc -I$usbinc/libusb-1.0" \
        -DLIBUSB_INCLUDE_DIRS="$usbinc/libusb-1.0" \
        -DLIBUSB_LIBRARIES="/usr/lib/$(gcc -dumpmachine)/libusb-1.0.so.0" >"$work/$1.log"
    cmake --build "$src/out" >>"$work/$1.log"
    binary=$(find "$src" -type f -name wb32-dfu-updater_cli)
    mkdir -p "$root/tools/wb32-$1"
    cp "$binary" "$root/tools/wb32-$1/wb32-$1"
}

build readonly "$root/tools/wb32-readonly/readonly.patch"
build flash "$root/tools/wb32-flash/flash.patch"
echo "built tools/wb32-readonly/wb32-readonly and tools/wb32-flash/wb32-flash"
