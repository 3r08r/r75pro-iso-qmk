"""via-restore.py against a fake keyboard that speaks the VIA keymap commands."""
import importlib.util
import os
import unittest

TOOLS = os.path.join(os.path.dirname(__file__), "..", "..", "tools")
spec = importlib.util.spec_from_file_location("via_restore", os.path.join(TOOLS, "via-restore.py"))
via_restore = importlib.util.module_from_spec(spec)
spec.loader.exec_module(via_restore)


class FakeKeyboard:
    """Answers get/set keycode (0x04/0x05), encoder (0x14/0x15) and the macro buffer (0x0D-0x0F)."""

    def __init__(self, ignore_writes=False, macro_size=100):
        self.keys, self.knob, self.writes = {}, {}, 0
        self.macros = bytearray(macro_size)
        self.ignore_writes = ignore_writes

    def __call__(self, *data):
        reply = bytearray(32)
        reply[:len(data)] = bytes(data)
        cmd = data[0]
        if cmd == 0x0D:
            reply[1:3] = len(self.macros).to_bytes(2, "big")
            return bytes(reply)
        if cmd in (0x0E, 0x0F):
            offset, size = data[1] << 8 | data[2], data[3]
            assert size <= 28 and offset + size <= len(self.macros)
            if cmd == 0x0E:
                reply[4:4 + size] = self.macros[offset:offset + size]
            else:
                self.writes += 1
                if not self.ignore_writes:
                    self.macros[offset:offset + size] = bytes(data[4:4 + size])
            return bytes(reply)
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

    def test_writes_the_macros_back(self):
        # a build from another day erases them together with the keymap
        macros = b"hello\0" + b"x" * 40 + b"\0" + bytes(53)
        kb = FakeKeyboard()
        via_restore.restore(kb, dict(BACKUP, macro_buffer_hex=macros.hex()))
        self.assertEqual(bytes(kb.macros), macros)
        kb.writes = 0
        self.assertEqual(via_restore.restore(kb, dict(BACKUP, macro_buffer_hex=macros.hex())), 0)
        self.assertEqual(kb.writes, 0)

    def test_macros_fit_a_smaller_keyboard_as_long_as_only_zeros_are_cut(self):
        kb = FakeKeyboard(macro_size=30)
        via_restore.restore(kb, dict(BACKUP, macro_buffer_hex=(b"abc\0" + bytes(60)).hex()))
        self.assertEqual(bytes(kb.macros), b"abc\0" + bytes(26))
        too_much = dict(BACKUP, macro_buffer_hex=(b"a" * 40 + b"\0").hex())
        kb = FakeKeyboard(macro_size=30)
        self.assertRaisesRegex(RuntimeError, "do not fit", via_restore.restore, kb, too_much)
        self.assertEqual(bytes(kb.macros), bytes(30))

    def test_reports_a_macro_that_did_not_stick(self):
        kb = FakeKeyboard(ignore_writes=True)
        only_macros = {"keymap": [], "encoder": [], "macro_buffer_hex": b"a\0".hex()}
        self.assertRaisesRegex(RuntimeError, "macro", via_restore.restore, kb, only_macros)

    def test_refuses_a_backup_from_another_firmware(self):
        # custom keycodes are numbered differently in the stock and the own firmware
        via_restore.check_product(BACKUP, "R75Pro")  # old backups without a name are stock
        via_restore.check_product(dict(BACKUP, product="R75 Pro ISO"), "R75 Pro ISO")
        self.assertRaises(RuntimeError, via_restore.check_product, BACKUP, "R75 Pro ISO")
        self.assertRaises(RuntimeError, via_restore.check_product, dict(BACKUP, product="R75 Pro ISO"), "R75Pro")


if __name__ == "__main__":
    unittest.main()
