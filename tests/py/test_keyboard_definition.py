"""keyboard.json, config.h and the VIA definition must describe the same ISO board."""
import json
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))

from extract_ledmap import find_led_table  # noqa: E402

KEYBOARD = os.path.join(ROOT, "firmware", "keyboards", "rk", "r75pro_iso")
VIA = os.path.join(ROOT, "via", "r75pro_iso.json")
DUMP = os.path.join(ROOT, "backup", "stock-firmware-e485.bin")
KNOB = [2, 13]

LAYOUT_ORDER = ([[0, c] for c in range(15)] + [KNOB] + [[1, c] for c in range(15)]
                + [[2, c] for c in range(13)] + [[2, 14]] + [[3, c] for c in range(15)]
                + [[4, c] for c in range(14)] + [[5, c] for c in (0, 1, 2, 5, 9, 10, 12, 13, 14)])
KEYCODES = ["KC_BT1", "KC_BT2", "KC_BT3", "KC_2G4", "KC_USB", "HS_BATQ",
            "PROF_1", "PROF_2", "PROF_3", "SNAP_TOG"]


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class DefinitionTest(unittest.TestCase):
    def setUp(self):
        self.board = load(os.path.join(KEYBOARD, "keyboard.json"))
        self.layout = self.board["layouts"]["LAYOUT"]["layout"]

    def test_layout_lists_the_83_keys_in_order(self):
        self.assertEqual([k["matrix"] for k in self.layout], LAYOUT_ORDER)

    def test_keys_do_not_overlap(self):
        cells = set()
        for key in self.layout:
            for dx in range(int(key.get("w", 1) * 4)):
                for dy in range(int(key.get("h", 1) * 4)):
                    cell = (int(key["x"] * 4) + dx, int(key["y"] * 4) + dy)
                    self.assertNotIn(cell, cells, key["matrix"])
                    cells.add(cell)

    def test_every_key_but_the_knob_has_one_led(self):
        leds = [led["matrix"] for led in self.board["rgb_matrix"]["layout"]]
        self.assertEqual(len(leds), 82)
        self.assertEqual(sorted(leds), sorted(m for m in LAYOUT_ORDER if m != KNOB))

    @unittest.skipUnless(os.path.exists(DUMP), "needs the firmware backup")
    def test_leds_are_those_of_the_stock_firmware(self):
        with open(DUMP, "rb") as f:
            self.assertEqual(self.board["rgb_matrix"]["layout"], find_led_table(f.read()))

    def test_custom_keycodes(self):
        self.assertEqual([k["key"] for k in self.board["keycodes"]], KEYCODES)

    def test_usb_identity_tells_cable_from_dongle(self):
        self.assertEqual((self.board["usb"]["vid"], self.board["usb"]["pid"]), ("0x342D", "0xE485"))
        self.assertIn("R75", self.board["keyboard_name"])
        with open(os.path.join(KEYBOARD, "config.h"), encoding="utf-8") as f:
            dongle = re.search(r'#define MD_DONGLE_PRODUCT\s+"(.*)"', f.read()).group(1)
        self.assertNotIn("R75", dongle)

    def test_via_definition_matches(self):
        via = load(VIA)
        self.assertEqual((via["vendorId"], via["productId"]), ("0x342D", "0xE485"))
        self.assertEqual(via["matrix"], {"rows": 6, "cols": 15})
        keys = [item.split("\n")[0] for row in via["layouts"]["keymap"] for item in row
                if isinstance(item, str)]
        self.assertEqual(sorted(keys), sorted(f"{r},{c}" for r, c in LAYOUT_ORDER))
        self.assertEqual(len(via["customKeycodes"]), len(KEYCODES))


if __name__ == "__main__":
    unittest.main()
