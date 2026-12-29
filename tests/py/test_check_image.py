import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))

from check_image import check  # noqa: E402


def vec(sp=0x20000400, reset=0x080001B9, size=1024):
    return (struct.pack("<II", sp, reset) + bytes(size))[:size]


class CheckImageTest(unittest.TestCase):
    def test_accepts_valid(self):
        check(vec())
        check(vec(size=262144))

    def test_rejects_too_big(self):
        self.assertRaises(ValueError, check, vec(size=262145))

    def test_rejects_truncated(self):
        self.assertRaises(ValueError, check, b"\x00" * 4)

    def test_rejects_bad_stack(self):
        self.assertRaises(ValueError, check, vec(sp=0x12345678))

    def test_rejects_bad_reset(self):
        self.assertRaises(ValueError, check, vec(reset=0x20000001))

    def test_rejects_arm_bit_clear(self):
        self.assertRaises(ValueError, check, vec(reset=0x080001B8))


if __name__ == "__main__":
    unittest.main()
