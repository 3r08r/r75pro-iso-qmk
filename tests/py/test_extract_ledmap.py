import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))

from extract_ledmap import find_led_table  # noqa: E402

DUMP = os.path.join(ROOT, "backup", "stock-firmware-e485.bin")


class NoTableTest(unittest.TestCase):
    def test_refuses_data_without_a_table(self):
        self.assertRaises(ValueError, find_led_table, bytes(4096))


@unittest.skipUnless(os.path.exists(DUMP), "needs the firmware backup")
class StockDumpTest(unittest.TestCase):
    def test_table_of_the_iso_board(self):
        with open(DUMP, "rb") as f:
            leds = find_led_table(f.read())
        self.assertEqual(len(leds), 82)
        self.assertEqual(leds[0], {"matrix": [5, 9], "x": 144, "y": 64, "flags": 4})
        self.assertEqual(leds[22], {"matrix": [0, 0], "x": 0, "y": 0, "flags": 4})
        self.assertEqual(leds[37], {"matrix": [3, 13], "x": 208, "y": 26, "flags": 4})
        self.assertEqual(leds[81], {"matrix": [5, 5], "x": 80, "y": 64, "flags": 4})
        self.assertNotIn([2, 13], [led["matrix"] for led in leds])


if __name__ == "__main__":
    unittest.main()
