# Shared by flash.sh and backup-firmware.sh. Source it; the script must have die().
usb=${USB_ROOT:-/dev/bus/usb}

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

bootloader_writable() {
    local bus dev
    read -r _ bus _ dev _ <<<"$(bootloader_line)"
    [ -w "$usb/$bus/${dev%:}" ] || die "no write access to $usb/$bus/${dev%:} (install udev/60-r75pro.rules, see README)"
}
