"""The commands the guides tell a reader to type must work as typed."""
import glob
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
# a script run by its path, not handed to python3 or bash
COMMAND = re.compile(r"(?<!python3 )(?<![\w/.-])(tools/[\w-]+\.(?:py|sh))")


class GuideCommandsTest(unittest.TestCase):
    def test_every_script_run_by_its_path_is_executable(self):
        guides = glob.glob(f"{ROOT}/README*.md") + glob.glob(f"{ROOT}/docs/*.md")
        scripts = set()
        for guide in guides:
            with open(guide, encoding="utf-8") as f:
                scripts.update(COMMAND.findall(f.read()))
        self.assertIn("tools/via-backup.py", scripts)
        self.assertEqual(sorted(s for s in scripts if not os.access(f"{ROOT}/{s}", os.X_OK)), [])


if __name__ == "__main__":
    unittest.main()
