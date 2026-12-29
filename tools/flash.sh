#!/usr/bin/env bash
# Flash an image over the cable:  tools/flash.sh <file.bin>
# Nothing is written unless the file passes check_image.py and the bootloader is reachable.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tool=$here/wb32-flash/wb32-flash
usb=${USB_ROOT:-/dev/bus/usb}

die() { echo "flash.sh: $*" >&2; exit 1; }

[ $# -eq 1 ] || die "usage: flash.sh <file.bin>"
image=$1
case $image in *.bin) ;; *) die "$image: need a .bin file" ;; esac
python3 "$here/check_image.py" "$image" || die "not flashing"
[ -x "$tool" ] || die "$tool missing - run tools/build-wb32.sh"

bootloader_line() { lsusb -d 342d:dfa0 2>/dev/null | head -n1; }
in_bootloader() { [ -n "$(bootloader_line)" ]; }
wait_for() { # seconds command...
    local end=$((SECONDS + $1))
    shift
    until "$@" >/dev/null 2>&1; do
        [ "$SECONDS" -lt "$end" ] || return 1
        sleep 0.5
    done
}

if ! in_bootloader; then
    python3 "$here/bootloader.py" || die "could not ask the keyboard to enter the bootloader"
    wait_for 10 in_bootloader || die "no bootloader. By hand: cable out, switch in the middle, hold the button under the space bar, cable in"
fi
read -r _ bus _ dev _ <<<"$(bootloader_line)"
[ -w "$usb/$bus/${dev%:}" ] || die "no write access to $usb/$bus/${dev%:} (udev rule /etc/udev/rules.d/60-wb32-dfu.rules)"

"$tool" -s 0x08000000 -D "$image" </dev/null || die "writing failed. The keyboard stays in the bootloader, run flash.sh again"
"$tool" -R </dev/null || die "written, but the reset failed. Unplug the cable and plug it in again"
wait_for 15 python3 "$here/bootloader.py" --present || die "written, but the keyboard did not come back on the cable"
echo "flash.sh: done"
