"""Talking over a link that loses, delays and repeats packets."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from r75 import protocol  # noqa: E402
from r75.device import Keyboard, NotResponding, Rejected  # noqa: E402


class FakeLink:
    """Echoes every packet unless told otherwise. replies: per send, a list of replies."""

    def __init__(self, *replies):
        self.sent, self.waiting, self.replies = [], [], list(replies)
        self.receives = 0

    def drain(self):
        self.waiting.clear()

    def send(self, packet):
        self.sent.append(packet)
        self.waiting += self.replies.pop(0) if self.replies else [packet]

    def receive(self, timeout):
        self.receives += 1
        return self.waiting.pop(0) if self.waiting else None


def keyboard(link):
    return Keyboard(link, timeout=0.05)


class DeviceTest(unittest.TestCase):
    def test_lost_packet_is_sent_again(self):
        link = FakeLink([])
        keyboard(link).save()
        self.assertEqual(link.sent, [protocol.save()] * 2)

    def test_reply_to_another_command_is_ignored(self):
        old = protocol.show(1)
        link = FakeLink([old, protocol.show(2)])
        keyboard(link).show(2)
        self.assertEqual(len(link.sent), 1)

    def test_old_reply_to_another_read_is_ignored(self):
        # the reply of an earlier read of another profile arrives first, then ours
        link = FakeLink()
        link.send = lambda packet: (link.sent.append(packet),
                                    link.waiting.extend([protocol.profile_get(1, 0, 8), packet]))
        self.assertEqual(keyboard(link).profile_read(0), [(0, 0, 0)] * 82)
        self.assertEqual(len(link.sent), 11)

    def test_silent_keyboard(self):
        link = FakeLink([], [], [], [])
        with self.assertRaises(NotResponding):
            keyboard(link).save()
        self.assertEqual(len(link.sent), 4)

    def test_refused_command(self):
        refused = bytes([0xFF]) + protocol.show(1)[1:]
        with self.assertRaises(Rejected):
            keyboard(FakeLink([refused])).show(1)

    def test_stream_frame_does_not_wait(self):
        link = FakeLink()
        keyboard(link).stream_frame([(255, 0, 0), None] + [(0, 255, 0)] * 80)
        self.assertEqual(link.receives, 0)
        self.assertEqual(link.sent[0], protocol.palette([(255, 0, 0), (0, 255, 0)])[0])
        self.assertEqual(link.sent[1:], protocol.frame([0, 15] + [1] * 80))

    def test_palette_is_only_sent_when_it_changes(self):
        link = FakeLink()
        k = keyboard(link)
        k.stream_frame([(255, 0, 0)] * 82)
        k.stream_frame([(255, 0, 0)] * 82)
        self.assertEqual(len(link.sent), 1 + 2 + 2)

    def test_a_moving_pattern_keeps_the_palette(self):
        link = FakeLink()
        k = keyboard(link)
        red, green = (255, 0, 0), (0, 255, 0)
        k.stream_frame([red] * 82)
        k.stream_frame([green, red] * 41)  # a new colour: the palette again, red stays where it was
        self.assertEqual(link.sent[3], protocol.palette([red, green])[0])
        self.assertEqual(link.sent[4:], protocol.frame([1, 0] * 41))
        k.stream_frame([red, green] * 41)  # the same colours elsewhere: the frame alone
        self.assertEqual(link.sent[6:], protocol.frame([0, 1] * 41))

    def test_more_than_15_colours_in_a_frame(self):
        with self.assertRaises(ValueError):
            keyboard(FakeLink()).stream_frame([(i, 0, 0) for i in range(16)] + [None] * 66)

    def test_set_and_clear_by_key_name(self):
        link = FakeLink()
        k = keyboard(link)
        k.set("esc,f1", "#ff8800", 1)
        k.clear("esc")
        k.clear()
        self.assertEqual(link.sent, protocol.live_keys({22: (255, 136, 0), 21: (255, 136, 0)}, 1)
                         + protocol.live_clear([22]) + protocol.live_clear())


if __name__ == "__main__":
    unittest.main()
