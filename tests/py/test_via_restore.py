"""via-restore.py against a fake keyboard that speaks the VIA keymap commands."""
import importlib.util
import os
import unittest

TOOLS = os.path.join(os.path.dirname(__file__), "..", "..", "tools")
spec = importlib.util.spec_from_file_location("via_restore", os.path.join(TOOLS, "via-restore.py"))
via_restore = importlib.util.module_from_spec(spec)
spec.loader.exec_module(via_restore)


class FakeKeyboard:
    """Answers get/set keycode (0x04/0x05) and get/set encoder (0x14/0x15)."""

    def __init__(self, ignore_writes=False):
        self.keys, self.knob, self.writes = {}, {}, 0
        self.ignore_writes = ignore_writes

    def __call__(self, *data):
        reply = bytearray(32)
        reply[:len(data)] = bytes(data)
        cmd = data[0]
        if cmd in (0x04, 0x05):
            table, key, at = self.keys, tuple(data[1:4]), 4
        else:
            table, key, at = self.knob, tuple(data[1:4]), 4
        if cmd in (0x05, 0x15):
            self.writes += 1
            if not self.ignore_writes:
                table[key] = data[at] << 8 | data[at + 1]
        else:
            reply[at:at + 2] = table.get(key, 0).to_bytes(2, "big")
        return bytes(reply)


BACKUP = {"keymap": [[[0x29, 0x5221], [0, 0x0249]]], "encoder": [{"ccw_cw": [0xA9, 0xAA]}]}


class RestoreTest(unittest.TestCase):
    def test_writes_keys_and_knob(self):
        kb = FakeKeyboard()
        changed = via_restore.restore(kb, BACKUP)
        self.assertEqual(kb.keys[(0, 0, 1)], 0x5221)
        self.assertEqual(kb.keys[(0, 1, 1)], 0x0249)
        self.assertEqual((kb.knob[(0, 0, 0)], kb.knob[(0, 0, 1)]), (0xA9, 0xAA))
        self.assertEqual(changed, 5)

    def test_leaves_matching_keys_alone(self):
        kb = FakeKeyboard()
        via_restore.restore(kb, BACKUP)
        kb.writes = 0
        self.assertEqual(via_restore.restore(kb, BACKUP), 0)
        self.assertEqual(kb.writes, 0)

    def test_reports_a_write_that_did_not_stick(self):
        self.assertRaises(RuntimeError, via_restore.restore, FakeKeyboard(ignore_writes=True), BACKUP)

    def test_refuses_a_backup_from_another_firmware(self):
        # custom keycodes are numbered differently in the stock and the own firmware
        via_restore.check_product(BACKUP, "R75Pro")  # old backups without a name are stock
        via_restore.check_product(dict(BACKUP, product="R75 Pro ISO"), "R75 Pro ISO")
        self.assertRaises(RuntimeError, via_restore.check_product, BACKUP, "R75 Pro ISO")
        self.assertRaises(RuntimeError, via_restore.check_product, dict(BACKUP, product="R75 Pro ISO"), "R75Pro")


if __name__ == "__main__":
    unittest.main()
