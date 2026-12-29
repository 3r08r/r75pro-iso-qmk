"""The packets of the lighting protocol. vectors.json is shared with the web editor's tests."""
import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
sys.path.insert(0, ROOT)

from r75 import protocol  # noqa: E402


def padded(text):
    data = bytes.fromhex(text)
    return data + bytes(32 - len(data))


class ProtocolTest(unittest.TestCase):
    def test_vectors(self):
        with open(os.path.join(ROOT, "tests", "vectors.json"), encoding="utf-8") as f:
            vectors = json.load(f)
        for v in vectors:
            with self.subTest(v["name"]):
                args = list(v["args"])
                if v["call"] == "live_keys":
                    args[0] = {led: tuple(rgb) for led, rgb in args[0]}
                result = getattr(protocol, v["call"])(*args)
                packets = result if isinstance(result, list) else [result]
                self.assertEqual(packets, [padded(p) for p in v["packets"]])

    def test_a_whole_profile_takes_11_packets(self):
        packets = protocol.profile_set(0, [(1, 2, 3)] * 82)
        self.assertEqual(len(packets), 11)
        self.assertEqual(list(packets[-1][3:6]), [0, 80, 2])

    def test_a_whole_frame_takes_2_packets(self):
        self.assertEqual(len(protocol.frame([0] * 82)), 2)

    def test_six_keys_per_live_packet(self):
        self.assertEqual(len(protocol.live_keys({led: (1, 1, 1) for led in range(13)})), 3)

    def test_an_empty_clear_list_clears_nothing(self):
        self.assertEqual(protocol.live_clear([]), [])

    def test_durations(self):
        self.assertEqual(protocol.live_keys({0: (1, 1, 1)}, 0.01)[0][3:5], b"\x01\x00")  # not "forever"
        self.assertEqual(protocol.live_keys({0: (1, 1, 1)}, 6553.5)[0][3:5], b"\xff\xff")
        for seconds in (6553.6, -1):
            with self.assertRaises(ValueError):
                protocol.live_keys({0: (1, 1, 1)}, seconds)

    def test_parse_info(self):
        info = protocol.parse_info(padded("08 00 40 01 52 03 ff 01"))
        self.assertEqual(info, protocol.Info(1, 82, 3, None, True))
        self.assertEqual(protocol.parse_info(padded("08 00 40 01 52 03 02 00")).active_profile, 2)


if __name__ == "__main__":
    unittest.main()
