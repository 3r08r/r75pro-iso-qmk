#!/usr/bin/env python3
"""Write r75/layout.json (key name, LED, position) from the keyboard definition.

  gen_layout.py [output]     "-" prints to stdout
"""
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")

# in the order of the LAYOUT macro, row by row, German labels
NAMES = """esc f1 f2 f3 f4 f5 f6 f7 f8 f9 f10 f11 f12 del end knob
caret 1 2 3 4 5 6 7 8 9 0 ss acute backspace home
tab q w e r t z u i o p ue plus pageup
caps a s d f g h j k l oe ae hash enter pagedown
lshift less y x c v b n m comma period minus rshift up
lctrl lwin lalt space altgr fn left down right""".split()


def layout():
    with open(os.path.join(ROOT, "firmware", "keyboards", "rk", "r75pro_iso", "keyboard.json"),
              encoding="utf-8") as f:
        board = json.load(f)
    (definition,) = board["layouts"].values()
    keys = definition["layout"]
    if len(keys) != len(NAMES):
        raise SystemExit(f"{len(keys)} keys in the layout, {len(NAMES)} names")
    leds = {tuple(led["matrix"]): number for number, led in enumerate(board["rgb_matrix"]["layout"])}
    return [{"name": name, "led": leds.get(tuple(key["matrix"])), "x": key["x"], "y": key["y"],
             "w": key.get("w", 1), "h": key.get("h", 1)} for name, key in zip(NAMES, keys)]


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "r75", "layout.json")
    text = "[\n" + ",\n".join("  " + json.dumps(key) for key in layout()) + "\n]\n"
    if target == "-":
        sys.stdout.write(text)
    else:
        with open(target, "w", encoding="utf-8") as f:
            f.write(text)


if __name__ == "__main__":
    main()
