import copy
import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))

from gen_keymap import generate, translate  # noqa: E402

BACKUP = os.path.join(ROOT, "backup", "via-settings-before-dump.json")


def with_code(via_json, layer, row, col, code):
    changed = copy.deepcopy(via_json)
    changed["keymap"][layer][row][col] = code
    return changed


@unittest.skipUnless(os.path.exists(BACKUP), "needs the saved VIA settings")
class KeymapTest(unittest.TestCase):
    def setUp(self):
        with open(BACKUP) as f:
            self.via = json.load(f)

    def test_translates_the_users_layout(self):
        m = translate(self.via)
        self.assertEqual(m[0][5][10], "MO(1)")
        self.assertEqual(m[1][4][5], "LSFT(KC_INS)")
        self.assertEqual(m[1][3][5], "SNAP_TOG")
        self.assertEqual(m[3][3][5], "SNAP_TOG")
        self.assertEqual(m[1][1][1], "PROF_1")
        self.assertEqual(m[1][1][13], "KC_TRNS")
        self.assertEqual(m[1][2][10], "KC_2G4")
        self.assertEqual(m[4][0][0], "QK_BOOT")
        self.assertEqual(m[0][0][0], "0x0029")

    def test_refuses_an_unknown_code(self):
        self.assertRaises(ValueError, translate, with_code(self.via, 0, 0, 0, 0x7EAB))

    def test_renders_every_layer_and_the_knob(self):
        source = generate(self.via)
        self.assertIn("#include QMK_KEYBOARD_H", source)
        self.assertEqual(source.count("ENCODER_CCW_CW(0x00A9, 0x00AA)"), 5)
        rows = [line for line in source.splitlines() if line.startswith("        {")]
        self.assertEqual(len(rows), 5 * 6)
        for row in rows:
            self.assertEqual(len(row.strip().rstrip(",").strip("{}").split(", ")), 15)


if __name__ == "__main__":
    unittest.main()
