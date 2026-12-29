#!/usr/bin/env python3
"""Refuse to flash a file that cannot be a WB32FQ95 firmware image."""
import struct
import sys

FLASH_SIZE = 256 * 1024
RAM = range(0x20000000, 0x20009000 + 1)
FLASH = range(0x08000000, 0x08000000 + FLASH_SIZE)


def check(data: bytes) -> None:
    if not 8 <= len(data) <= FLASH_SIZE:
        raise ValueError(f"size {len(data)} is outside 8..{FLASH_SIZE} bytes")
    stack, reset = struct.unpack_from("<II", data)
    if stack not in RAM:
        raise ValueError(f"initial stack 0x{stack:08X} is not in RAM")
    if reset not in FLASH or not reset & 1:
        raise ValueError(f"reset vector 0x{reset:08X} is not Thumb code in flash")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: check_image.py <file.bin>")
    try:
        with open(sys.argv[1], "rb") as f:
            check(f.read(FLASH_SIZE + 1))
    except (OSError, ValueError) as e:
        sys.exit(f"{sys.argv[1]}: {e}")


if __name__ == "__main__":
    main()
