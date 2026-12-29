#!/usr/bin/env python3
"""Write keymap, knob and macros of a via-backup.py file back to the keyboard (over the cable).

  via-restore.py <backup.json>
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bootloader  # noqa: E402


def check_product(backup, product):
    taken_from = backup.get("product", "R75Pro")  # backups without the field are from the stock firmware
    if taken_from != product:
        raise RuntimeError(f"this backup is from the '{taken_from}' firmware, the keyboard runs '{product}'. "
                           "Their custom keycodes differ, nothing was written.")


def restore_macros(command, backup) -> int:
    """Write the blocks of the macro buffer that differ. Returns how many were written."""
    saved = bytes.fromhex(backup.get("macro_buffer_hex", ""))
    if not saved:
        return 0
    size = int.from_bytes(command(0x0D)[1:3], "big")
    if any(saved[size:]):
        raise RuntimeError(f"keys are restored, but the macros in this backup do not fit into the keyboard's "
                           f"{size} bytes of macro memory: they were not written")
    wanted = saved[:size].ljust(size, b"\0")
    changed = 0
    for offset in range(0, size, 28):
        block = wanted[offset:offset + 28]
        where = (offset >> 8, offset & 0xFF, len(block))
        if command(0x0E, *where)[4:4 + len(block)] == block:
            continue
        command(0x0F, *where, *block)
        if command(0x0E, *where)[4:4 + len(block)] != block:
            raise RuntimeError(f"the macro block at byte {offset} did not stick")
        changed += 1
    return changed


def restore(command, backup) -> int:
    """Write every entry that differs and read it back. command(*bytes) sends one VIA packet."""
    entries = []
    for layer, rows in enumerate(backup["keymap"]):
        for row, cols in enumerate(rows):
            entries += [(0x04, 0x05, (layer, row, col), code) for col, code in enumerate(cols)]
    for layer, knob in enumerate(backup["encoder"]):
        entries += [(0x14, 0x15, (layer, 0, clockwise), code) for clockwise, code in enumerate(knob["ccw_cw"])]

    changed = 0
    for get, put, where, code in entries:
        if int.from_bytes(command(get, *where)[4:6], "big") == code:
            continue
        command(put, *where, code >> 8, code & 0xFF)
        if int.from_bytes(command(get, *where)[4:6], "big") != code:
            raise RuntimeError(f"command 0x{put:02X} at {where}: 0x{code:04X} did not stick")
        changed += 1
    return changed + restore_macros(command, backup)


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: via-restore.py <backup.json>")
    with open(sys.argv[1]) as f:
        backup = json.load(f)
    spec = importlib.util.spec_from_file_location("via_backup", os.path.join(HERE, "via-backup.py"))
    via_backup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(via_backup)

    path = bootloader.raw_hid_node()
    if path is None:
        sys.exit("No keyboard on the cable. Plug it in and put the switch on USB.")
    try:
        check_product(backup, bootloader.cable_product())
        fd = os.open(path, os.O_RDWR)
        try:
            print(f"{restore(lambda *data: via_backup.command(fd, *data), backup)} entries written")
        finally:
            os.close(fd)
    except RuntimeError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
