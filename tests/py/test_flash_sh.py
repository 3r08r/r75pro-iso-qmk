"""flash.sh run in a copy of tools/ with a fake lsusb, bootloader.py and DFU tool."""
import hashlib
import os
import shutil
import struct
import subprocess
import tempfile
import unittest

TOOLS = os.path.join(os.path.dirname(__file__), "..", "..", "tools")
GOOD = struct.pack("<II", 0x20000400, 0x080001B9) + bytes(512)

FAKE_BOOTLOADER = """import os, sys
tmp = os.environ["FAKE"]
open(tmp + "/log", "a").write(" ".join(["bootloader"] + sys.argv[1:]) + "\\n")
if sys.argv[1:] == ["--product"]:
    if os.path.exists(tmp + "/dfu"):
        sys.exit(1)
    print(os.environ.get("PRODUCT", "R75 Pro ISO"))
elif not sys.argv[1:] and not os.environ.get("NO_DFU"):
    open(tmp + "/dfu", "w").close()
"""
FAKE_FLASH = """#!/bin/sh
echo "flash $*" >> "$FAKE/log"
[ "$1" = -s ] && [ -n "$FAIL_WRITE" ] && exit 1
exit 0
"""
FAKE_LSUSB = """#!/bin/sh
[ -e "$FAKE/dfu" ] && echo "Bus 001 Device 005: ID 342d:dfa0 Westberry Tech. WB Device in DFU Mode"
exit 0
"""


class FlashScriptTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        os.makedirs(f"{self.tmp}/tools/wb32-flash")
        os.makedirs(f"{self.tmp}/bin")
        os.makedirs(f"{self.tmp}/usb/001")
        for name in ("flash.sh", "dfu.sh", "check_image.py"):
            if os.path.exists(os.path.join(TOOLS, name)):
                shutil.copy(os.path.join(TOOLS, name), f"{self.tmp}/tools/{name}")
        for path, text in (("tools/bootloader.py", FAKE_BOOTLOADER),
                           ("tools/wb32-flash/wb32-flash", FAKE_FLASH),
                           ("bin/lsusb", FAKE_LSUSB), ("usb/001/005", "")):
            with open(f"{self.tmp}/{path}", "w") as f:
                f.write(text)
            os.chmod(f"{self.tmp}/{path}", 0o755)
        self.image = f"{self.tmp}/image.bin"
        with open(self.image, "wb") as f:
            f.write(GOOD)
        with open(self.image + ".sha256", "w") as f:
            f.write(f"{hashlib.sha256(GOOD).hexdigest()}  image.bin\n")

    def run_flash(self, **extra):
        env = dict(os.environ, FAKE=self.tmp, USB_ROOT=f"{self.tmp}/usb",
                   PATH=f"{self.tmp}/bin:{os.environ['PATH']}", **extra)
        result = subprocess.run(["bash", f"{self.tmp}/tools/flash.sh", self.image],
                                env=env, capture_output=True, text=True, timeout=60)
        log = []
        if os.path.exists(f"{self.tmp}/log"):
            with open(f"{self.tmp}/log") as f:
                log = f.read().splitlines()
        return result.returncode, log

    def test_order_on_success(self):
        code, log = self.run_flash()
        self.assertEqual(code, 0)
        self.assertEqual(log, ["bootloader --product", "bootloader", f"flash -s 0x08000000 -D {self.image}",
                               "flash -R", "bootloader --present"])

    def test_truncated_file_never_reaches_the_bootloader(self):
        with open(self.image, "wb") as f:
            f.write(bytes(4))
        code, log = self.run_flash()
        self.assertNotEqual(code, 0)
        self.assertEqual(log, [])

    def test_failed_write_leaves_the_keyboard_in_the_bootloader(self):
        code, log = self.run_flash(FAIL_WRITE="1")
        self.assertNotEqual(code, 0)
        self.assertNotIn("flash -R", log)

    def test_no_write_without_access_to_the_device(self):
        os.remove(f"{self.tmp}/usb/001/005")
        code, log = self.run_flash()
        self.assertNotEqual(code, 0)
        self.assertEqual(log, ["bootloader --product", "bootloader"])

    def test_no_write_when_the_bootloader_does_not_appear(self):
        code, log = self.run_flash(NO_DFU="1")
        self.assertNotEqual(code, 0)
        self.assertEqual(log, ["bootloader --product", "bootloader"])

    def backup(self, size):
        os.makedirs(f"{self.tmp}/backup", exist_ok=True)
        with open(f"{self.tmp}/backup/stock-firmware-e485.bin", "wb") as f:
            f.write((GOOD + bytes(262144))[:size])

    def test_original_firmware_is_not_replaced_without_a_complete_backup(self):
        code, log = self.run_flash(PRODUCT="R75Pro")
        self.assertNotEqual(code, 0)
        self.assertEqual(log, ["bootloader --product"])
        self.backup(1000)
        self.assertNotEqual(self.run_flash(PRODUCT="R75Pro")[0], 0)

    def test_original_firmware_is_replaced_once_it_is_backed_up(self):
        self.backup(262144)
        code, log = self.run_flash(PRODUCT="R75Pro")
        self.assertEqual(code, 0)
        self.assertIn("flash -R", log)

    def test_recovery_from_the_bootloader_needs_no_backup(self):
        open(f"{self.tmp}/dfu", "w").close()
        self.assertEqual(self.run_flash(PRODUCT="R75Pro")[0], 0)


if __name__ == "__main__":
    unittest.main()
