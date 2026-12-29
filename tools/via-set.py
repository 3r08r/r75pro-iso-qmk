#!/usr/bin/env python3
"""Change one key over VIA.  usage: via-set.py LAYER ROW COL EXPECTED_HEX NEW_HEX

Writes only if the key currently holds EXPECTED_HEX, then reads it back.
"""
import os
import runpy
import sys

via = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "via-backup.py"))
command = via["command"]


def get(fd, layer, row, col):
    reply = command(fd, 0x04, layer, row, col)
    return int.from_bytes(reply[4:6], "big")


def main():
    layer, row, col = (int(a) for a in sys.argv[1:4])
    expected, new = (int(a, 16) for a in sys.argv[4:6])
    fd = os.open(via["find_raw_hid"](), os.O_RDWR)
    current = get(fd, layer, row, col)
    if current != expected:
        sys.exit(f"layer {layer} ({row},{col}) holds 0x{current:04X}, expected 0x{expected:04X}: nothing changed")
    command(fd, 0x05, layer, row, col, new >> 8, new & 0xFF)
    stored = get(fd, layer, row, col)
    os.close(fd)
    if stored != new:
        sys.exit(f"write failed, key now holds 0x{stored:04X}")
    print(f"layer {layer} ({row},{col}): 0x{current:04X} -> 0x{stored:04X}")


if __name__ == "__main__":
    main()
