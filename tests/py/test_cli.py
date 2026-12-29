"""The r75 command."""
import contextlib
import io
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
sys.path.insert(0, ROOT)

from r75 import cli, keys, protocol  # noqa: E402
from r75.device import Keyboard, NotResponding, Rejected  # noqa: E402
from tests.py.test_device import FakeLink  # noqa: E402


def run(*argv, link=None, error=None):
    def make():
        if error:
            raise error
        return Keyboard(link or FakeLink(), timeout=0.05)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv), make)
    return code, out.getvalue(), err.getvalue()


class KeysTest(unittest.TestCase):
    def test_ranges_lists_and_aliases(self):
        self.assertEqual(keys.parse_keys("f1-f4"), [21, 20, 19, 18])
        self.assertEqual(len(keys.parse_keys("w,a,s,d")), 4)
        self.assertEqual(keys.parse_keys("ß,ü,ö,ä"), keys.parse_keys("ss,ue,oe,ae"))
        self.assertEqual(len(keys.parse_keys("all")), 82)
        self.assertEqual(len(keys.parse_keys("end-caret")), 2)  # the knob in between has no LED
        self.assertEqual(keys.parse_keys("Esc,esc"), [22])

    def test_bad_keys(self):
        for text in ("escape", "knob", "f1-", "", "a,,b"):
            with self.subTest(text), self.assertRaises(ValueError):
                keys.parse_keys(text)

    def test_colors(self):
        self.assertEqual(keys.parse_color("#ff8800"), (255, 136, 0))
        self.assertEqual(keys.parse_color("off"), (0, 0, 0))
        self.assertEqual(keys.parse_color("Red"), (255, 0, 0))
        for text in ("ff8800", "#ff88", "#gggggg", "pink"):
            with self.subTest(text), self.assertRaises(ValueError):
                keys.parse_color(text)

    def test_durations(self):
        self.assertEqual(keys.parse_duration("500ms"), 0.5)
        self.assertEqual(keys.parse_duration("10s"), 10)
        self.assertEqual(keys.parse_duration("2m"), 120)
        self.assertEqual(keys.parse_duration("3"), 3)
        for text in ("2h", "-1s", "s", ""):
            with self.subTest(text), self.assertRaises(ValueError):
                keys.parse_duration(text)

    def test_layout_files_match_the_keyboard_definition(self):
        for path, option in ((("r75", "layout.json"), "-"), (("editor", "layout.js"), "--js")):
            with self.subTest(path[1]):
                with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
                    written = f.read()
                generated = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "gen_layout.py"), option],
                                           capture_output=True, text=True, check=True).stdout
                self.assertEqual(written, generated)
        self.assertEqual(len(keys.LAYOUT), 83)


class CliTest(unittest.TestCase):
    def test_set_sends_live_keys(self):
        link = FakeLink()
        self.assertEqual(run("set", "esc", "red", link=link)[0], 0)
        self.assertEqual(link.sent, protocol.live_keys({22: (255, 0, 0)}))

    def test_duration(self):
        link = FakeLink()
        run("set", "esc", "red", "--for", "10s", link=link)
        self.assertEqual(link.sent, protocol.live_keys({22: (255, 0, 0)}, 10))

    def test_clear_and_show(self):
        link = FakeLink()
        run("clear", link=link)
        run("show", "2", link=link)
        run("show", "off", link=link)
        self.assertEqual(link.sent, protocol.live_clear() + [protocol.show(1), protocol.show(None)])

    def test_info(self):
        reply = bytearray(protocol.info_request())
        reply[3:8] = 1, 82, 3, 1, 0
        code, out, _ = run("info", link=FakeLink([bytes(reply)]))
        self.assertEqual(code, 0)
        self.assertIn("Profil: 2", out)

    def test_exit_codes(self):
        code, _, err = run("set", "escape", "red")
        self.assertEqual(code, 1)
        self.assertIn("escape", err)
        self.assertEqual(run("set", "esc", "pink")[0], 1)
        code, _, err = run("clear", error=NotResponding())
        self.assertEqual(code, 2)
        self.assertIn("Tastatur antwortet nicht (schläft sie?)", err)
        self.assertEqual(run("clear", error=Rejected())[0], 3)


if __name__ == "__main__":
    unittest.main()
