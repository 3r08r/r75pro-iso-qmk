#!/usr/bin/env bash
# Save the original firmware, once:  tools/backup-firmware.sh
# Reads it twice into backup/stock-firmware-e485.bin and never overwrites that file: it is the
# only way back. Needs tools/build-wb32.sh and the keyboard on the cable with its original firmware.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tool=$here/wb32-readonly/wb32-readonly
folder=$here/../backup
image=$folder/stock-firmware-e485.bin
size=262144

die() { echo "backup-firmware.sh: $*" >&2; exit 1; }
. "$here/dfu.sh"

[ $# -eq 0 ] || die "usage: backup-firmware.sh"
[ ! -e "$image" ] || die "$image exists already and stays as it is"
[ -x "$tool" ] || die "$tool missing - run tools/build-wb32.sh"
! in_bootloader || die "the keyboard is in the bootloader, so nobody can tell which firmware is on it. Unplug the cable, plug it in again and run this again"
product=$(python3 "$here/bootloader.py" --product) || die "no keyboard on the cable. Put the switch on USB and plug the cable in (again)"
[ "$product" = R75Pro ] || die "the keyboard runs '$product', not the original firmware (R75Pro). A copy taken now could not bring the original back"

python3 "$here/bootloader.py" || die "could not ask the keyboard to enter the bootloader"
echo "waiting for the bootloader (on Windows: share 342d:dfa0 now, see docs/windows.md)"
wait_for "${BOOTLOADER_WAIT:-90}" in_bootloader || die "no bootloader. Unplug the cable, plug it in again and run this again"
bootloader_writable

mkdir -p "$folder"
trap 'rm -f "$image.part" "$image.part2"' EXIT
for part in "$image.part" "$image.part2"; do
    rm -f "$part"
    "$tool" -U "$part" -Z $size -s 0x08000000 </dev/null || die "reading failed, nothing was saved. Do not try another DFU tool; unplug the cable and plug it in again"
    [ "$(stat -c %s "$part")" = $size ] || die "the read is incomplete, nothing was saved"
done
cmp -s "$image.part" "$image.part2" || die "the two reads differ, nothing was saved. Run this again"
python3 "$here/check_image.py" "$image.part" || die "what was read is not a firmware image, nothing was saved"
mv "$image.part" "$image"
(cd "$folder" && sha256sum stock-firmware-e485.bin >stock-firmware-e485.bin.sha256)
"$tool" -R </dev/null || echo "backup-firmware.sh: reset failed, unplug the cable and plug it in again" >&2
echo "backup-firmware.sh: saved $image - copy it somewhere safe, too"
