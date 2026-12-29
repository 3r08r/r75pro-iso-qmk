"""Lighting protocol of the plugged-in keyboard (cable or dongle), skips without one.
Nothing is saved: unsaved changes are reverted."""
import importlib.util
import os
import select
import time
import unittest

TOOLS = os.path.join(os.path.dirname(__file__), "..", "..", "tools")
spec = importlib.util.spec_from_file_location("via_backup", os.path.join(TOOLS, "via-backup.py"))
via = importlib.util.module_from_spec(spec)
spec.loader.exec_module(via)

SET, GET = 0x07, 0x08
REJECTED = 0xFF
INFO, PROFILE, REVERT, LIVE_KEYS = 0x40, 0x41, 0x43, 0x45


class LightsTest(unittest.TestCase):
    def setUp(self):
        try:
            path = via.find_raw_hid()
        except SystemExit as e:
            self.skipTest(str(e))
        self.fd = os.open(path, os.O_RDWR)
        self.addCleanup(os.close, self.fd)

    def request(self, *data):
        packet = bytes(data) + bytes(32 - len(data))
        for _ in range(3):  # the radio link may drop a packet
            while select.select([self.fd], [], [], 0)[0]:
                os.read(self.fd, 64)  # a late reply to an earlier try
            os.write(self.fd, b"\x00" + packet)
            end = time.monotonic() + 0.3
            while (left := end - time.monotonic()) > 0 and select.select([self.fd], [], [], left)[0]:
                reply = os.read(self.fd, 64)
                # over the radio old replies turn up late: ours echoes what we sent
                echoes = data[0] == 0x01 or reply[1:len(data)] == bytes(data[1:])
                if reply[0] in (data[0], REJECTED) and echoes:
                    return reply
        self.fail("no reply")

    def colors(self, profile):
        reply = self.request(GET, 0, PROFILE, profile, 0, 8)
        self.assertNotEqual(reply[0], REJECTED)
        return list(reply[6:30])

    def test_info(self):
        reply = self.request(GET, 0, INFO)
        self.assertNotEqual(reply[0], REJECTED)
        self.assertEqual(list(reply[3:6]), [1, 82, 3])

    def test_profile_write_read_and_revert(self):
        before = self.colors(1)
        new = list(range(1, 25))
        self.addCleanup(self.request, SET, 0, REVERT)
        self.assertNotEqual(self.request(SET, 0, PROFILE, 1, 0, 8, *new)[0], REJECTED)
        self.assertEqual(self.colors(1), new)
        self.request(SET, 0, REVERT)
        self.assertEqual(self.colors(1), before)

    def test_live_key_is_accepted(self):
        reply = self.request(SET, 0, LIVE_KEYS, 10, 0, 1, 22, 255, 0, 0)  # Esc (LED 22) red for 1 s
        self.assertNotEqual(reply[0], REJECTED)

    def test_fourth_profile_is_rejected(self):
        self.assertEqual(self.request(SET, 0, PROFILE, 3, 0, 1, 1, 2, 3)[0], REJECTED)

    def test_via_still_answers(self):
        self.assertEqual(int.from_bytes(self.request(0x01)[1:3], "big"), 0x000D)


if __name__ == "__main__":
    unittest.main()
