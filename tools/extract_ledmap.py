#!/usr/bin/env python3
"""Find QMK's g_led_config in a firmware dump and print it as keyboard.json LED entries."""
import json
import sys

ROWS, COLS = 6, 15
NO_LED = 0xFF
CELLS = ROWS * COLS


def _table_at(data, at):
    used = {v: i for i, v in enumerate(data[at:at + CELLS]) if v != NO_LED}
    count = len(used)
    if not 70 <= count <= CELLS or any(i not in used for i in range(count)):
        return None
    if sum(v != NO_LED for v in data[at:at + CELLS]) != count:  # an index used twice
        return None
    points, flags = at + CELLS, at + CELLS + 2 * count
    if flags + count > len(data):
        return None
    leds = [{"matrix": list(divmod(used[i], COLS)), "x": data[points + 2 * i], "y": data[points + 2 * i + 1],
             "flags": data[flags + i]} for i in range(count)]
    if any(led["x"] > 224 or led["y"] > 64 for led in leds):
        return None
    return leds


def find_led_table(data: bytes) -> list:
    """LEDs in LED order. Raises ValueError unless exactly one table is found."""
    tables = [t for t in (_table_at(data, at) for at in range(len(data) - CELLS)) if t]
    if len(tables) != 1:
        raise ValueError(f"expected one LED table, found {len(tables)}")
    return tables[0]


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: extract_ledmap.py <dump.bin>")
    with open(sys.argv[1], "rb") as f:
        print(json.dumps(find_led_table(f.read())))


if __name__ == "__main__":
    main()
