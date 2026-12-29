#!/usr/bin/env python3
"""Read the VIA settings of the keyboard and save them as JSON. Sends only "get" commands."""
import glob
import json
import os
import select
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bootloader  # noqa: E402

VID_PID = "0000342D:0000E485"
ROWS, COLS = 6, 15


def find_raw_hid(sysfs="/sys"):
    """The keyboard's VIA interface: on the cable if it is there, otherwise through the dongle."""
    cable = bootloader.raw_hid_node(sysfs)
    if cable:
        return cable
    for node in sorted(glob.glob(f"{sysfs}/class/hidraw/hidraw*")):
        with open(node + "/device/uevent") as f:
            if VID_PID not in f.read():
                continue
        with open(node + "/device/report_descriptor", "rb") as f:
            if f.read(3) == b"\x06\x60\xff":  # usage page 0xFF60 (VIA)
                return "/dev/" + os.path.basename(node)
    sys.exit("Keyboard raw HID interface not found. Cable plugged in, switch on USB?")


def command(fd, *data):
    packet = bytes(data) + bytes(32 - len(data))
    os.write(fd, b"\x00" + packet)
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        if not select.select([fd], [], [], 0.2)[0]:
            continue
        reply = os.read(fd, 64)
        if reply[0] in (data[0], 0xFF):
            return reply
    sys.exit(f"No answer to VIA command 0x{data[0]:02X}")


def read_buffer(fd, cmd, size):
    out = bytearray()
    for offset in range(0, size, 28):
        n = min(28, size - offset)
        out += command(fd, cmd, offset >> 8, offset & 0xFF, n)[4:4 + n]
    return bytes(out)


def main():
    path = bootloader.raw_hid_node()
    if path is None:
        sys.exit("No keyboard on the cable. Put the switch on USB and plug the cable in (again).")
    fd = os.open(path, os.O_RDWR)
    version = command(fd, 0x01)
    layers = command(fd, 0x11)[1]
    keys = read_buffer(fd, 0x12, layers * ROWS * COLS * 2)
    codes = [int.from_bytes(keys[i:i + 2], "big") for i in range(0, len(keys), 2)]
    keymap = [[codes[(l * ROWS + r) * COLS:(l * ROWS + r + 1) * COLS] for r in range(ROWS)]
              for l in range(layers)]
    encoder = [{"ccw_cw": [int.from_bytes(command(fd, 0x14, l, 0, d)[4:6], "big") for d in (0, 1)]}
               for l in range(layers)]
    macro_count = command(fd, 0x0C)[1]
    size_reply = command(fd, 0x0D)
    macro_size = int.from_bytes(size_reply[1:3], "big")
    macros = read_buffer(fd, 0x0E, macro_size)
    lighting = {}
    for name, value_id in (("brightness", 1), ("effect", 2), ("speed", 3), ("color", 4)):
        reply = command(fd, 0x08, 3, value_id)
        lighting[name] = None if reply[0] == 0xFF else list(reply[3:5])
    os.close(fd)

    result = {
        "taken_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        # custom keycodes differ between stock and own firmware, via-restore.py checks this
        "product": bootloader.cable_product(),
        "via_protocol": int.from_bytes(version[1:3], "big"),
        "layers": layers,
        "keymap": keymap,
        "encoder": encoder,
        "macro_count": macro_count,
        "macro_buffer_hex": macros.hex(),
        "lighting": lighting,
    }
    with open(sys.argv[1], "x") as f:
        json.dump(result, f, indent=1)
    print(f"protocol {result['via_protocol']}, layers {layers}, macros {macro_count} "
          f"({macro_size} bytes, {sum(1 for b in macros if b)} used), lighting {lighting}")
    for l, layer in enumerate(keymap):
        boot = [(r, c) for r, row in enumerate(layer) for c, k in enumerate(row) if k == 0x7C00]
        used = sum(1 for row in layer for k in row if k > 1)
        print(f"layer {l}: {used} assigned keys, QK_BOOT at {boot or 'none'}, "
              f"matrix (0,0)=0x{layer[0][0]:04X}, encoder {encoder[l]['ccw_cw']}")


if __name__ == "__main__":
    main()
