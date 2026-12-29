"""Runs against the plugged-in keyboard (cable or dongle), skips without one."""
import importlib.util
import os
import unittest

TOOLS = os.path.join(os.path.dirname(__file__), "..", "..", "tools")
spec = importlib.util.spec_from_file_location("via_backup", os.path.join(TOOLS, "via-backup.py"))
via = importlib.util.module_from_spec(spec)
spec.loader.exec_module(via)


class ViaTest(unittest.TestCase):
    def setUp(self):
        try:
            path = via.find_raw_hid()
        except SystemExit as e:
            self.skipTest(str(e))
        self.fd = os.open(path, os.O_RDWR)
        self.addCleanup(os.close, self.fd)

    def send(self, *data):
        return via.command(self.fd, *data)

    def keycode(self, layer, row, col):
        return int.from_bytes(self.send(0x04, layer, row, col)[4:6], "big")

    def test_protocol_and_layers(self):
        self.assertEqual(int.from_bytes(self.send(0x01)[1:3], "big"), 0x000D)  # QMK 0.34.8; stock reports 12
        self.assertEqual(self.send(0x11)[1], 5)

    def test_the_users_keys(self):
        self.assertEqual(self.keycode(0, 5, 10), 0x5221)  # Fn
        self.assertEqual(self.keycode(1, 4, 5), 0x0249)   # Fn+V = Shift+Insert


if __name__ == "__main__":
    unittest.main()
