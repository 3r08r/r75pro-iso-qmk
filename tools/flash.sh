#!/usr/bin/env bash
# Flash an image over the cable:  tools/flash.sh <file.bin>
# Nothing is written unless the file passes check_image.py and the bootloader is reachable.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tool=$here/wb32-flash/wb32-flash

die() { echo "flash.sh: $*" >&2; exit 1; }
. "$here/dfu.sh"

[ $# -eq 1 ] || die "usage: flash.sh <file.bin>"
image=$1
case $image in *.bin) ;; *) die "$image: need a .bin file" ;; esac
python3 "$here/check_image.py" "$image" || die "not flashing"
[ -x "$tool" ] || die "$tool missing - run tools/build-wb32.sh"

# Replacing the original firmware is only safe with a way back to it. In the bootloader (the
# rescue case) nobody can tell what is on the keyboard, so nothing is refused there.
backup=$here/../backup/stock-firmware-e485.bin
if [ "$(python3 "$here/bootloader.py" --product || true)" = R75Pro ]; then
    { [ "$(stat -c %s "$backup" 2>/dev/null)" = 262144 ] && python3 "$here/check_image.py" "$backup"; } ||
        die "the keyboard still has the original firmware and there is no complete copy of it. Run tools/backup-firmware.sh first"
fi

if ! in_bootloader; then
    python3 "$here/bootloader.py" || die "could not ask the keyboard to enter the bootloader"
    wait_for 10 in_bootloader || die "no bootloader. By hand: cable out, switch in the middle, hold the button under the space bar, cable in"
fi
bootloader_writable

"$tool" -s 0x08000000 -D "$image" </dev/null || die "writing failed. The keyboard stays in the bootloader, run flash.sh again"
"$tool" -R </dev/null || die "written, but the reset failed. Unplug the cable and plug it in again"
wait_for 15 python3 "$here/bootloader.py" --present || die "written, but the keyboard did not come back on the cable"
echo "flash.sh: done"
