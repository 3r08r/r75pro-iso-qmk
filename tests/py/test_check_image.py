import hashlib
import os
import struct
import subprocess
import sys
import tempfile
import unittest

TOOLS = os.path.join(os.path.dirname(__file__), "..", "..", "tools")
sys.path.insert(0, TOOLS)

from check_image import check  # noqa: E402


def vec(sp=0x20000400, reset=0x080001B9, size=262144):
    return (struct.pack("<II", sp, reset) + bytes(size))[:size]


class CheckImageTest(unittest.TestCase):
    def test_accepts_valid(self):
        check(vec())

    def run_check(self, data, sidecar=None):
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "image.bin")
            with open(image, "wb") as f:
                f.write(data)
            if sidecar is not None:
                with open(image + ".sha256", "w") as f:
                    f.write(sidecar)
            return subprocess.run([sys.executable, os.path.join(TOOLS, "check_image.py"), image],
                                  capture_output=True).returncode

    def test_a_cut_off_image_is_refused(self):
        # the header survives a truncation, so it says nothing about completeness
        for size in (8, 100, 1024, 262143):
            self.assertNotEqual(self.run_check(vec(size=size)), 0, size)

    def test_a_short_image_needs_the_checksum_written_at_build_time(self):
        data = vec(size=1024)
        sidecar = f"{hashlib.sha256(data).hexdigest()}  image.bin\n"
        self.assertEqual(self.run_check(data, sidecar), 0)
        self.assertNotEqual(self.run_check(data[:512], sidecar), 0)
        self.assertNotEqual(self.run_check(data, ""), 0)

    def test_a_full_dump_must_match_its_checksum_too(self):
        self.assertEqual(self.run_check(vec()), 0)
        self.assertNotEqual(self.run_check(vec(), "0" * 64 + "  image.bin\n"), 0)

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
