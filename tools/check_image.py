#!/usr/bin/env python3
"""Refuse to flash a file that cannot be a WB32FQ95 firmware image."""
import hashlib
import os
import struct
import sys

FLASH_SIZE = 256 * 1024
RAM = range(0x20000000, 0x20009000 + 1)
FLASH = range(0x08000000, 0x08000000 + FLASH_SIZE)


def check(data: bytes, digest=None) -> None:
    """digest is the SHA-256 noted when the file was written (build.sh, backup-firmware.sh).

    A cut-off image still has a good header, so without a digest only a full dump of the flash
    is known to be complete.
    """
    if not 8 <= len(data) <= FLASH_SIZE:
        raise ValueError(f"size {len(data)} is outside 8..{FLASH_SIZE} bytes")
    stack, reset = struct.unpack_from("<II", data)
    if stack not in RAM:
        raise ValueError(f"initial stack 0x{stack:08X} is not in RAM")
    if reset not in FLASH or not reset & 1:
        raise ValueError(f"reset vector 0x{reset:08X} is not Thumb code in flash")
    if digest is None:
        if len(data) != FLASH_SIZE:
            raise ValueError(f"{len(data)} bytes and no .sha256 file beside it: it cannot be told whether "
                             f"it is complete (only a full dump has {FLASH_SIZE} bytes)")
    elif hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("does not match its .sha256 file: cut off or changed")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: check_image.py <file.bin>")
    try:
        digest = None
        if os.path.exists(sys.argv[1] + ".sha256"):
            with open(sys.argv[1] + ".sha256") as f:
                digest = (f.read().split() or [""])[0].lower()
        with open(sys.argv[1], "rb") as f:
            check(f.read(FLASH_SIZE + 1), digest)
    except (OSError, ValueError) as e:
        sys.exit(f"{sys.argv[1]}: {e}")


if __name__ == "__main__":
    main()
