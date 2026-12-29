"""backup-firmware.sh run in a copy of tools/ with a fake lsusb, bootloader.py and DFU tool."""
import hashlib
import os
import shutil
import struct
import subprocess
import tempfile
import unittest

TOOLS = os.path.join(os.path.dirname(__file__), "..", "..", "tools")
FLASH = (struct.pack("<II", 0x20000400, 0x080001B9) + bytes(range(256)) * 1024)[:262144]

FAKE_BOOTLOADER = """import os, sys
tmp = os.environ["FAKE"]
open(tmp + "/log", "a").write(" ".join(["bootloader"] + sys.argv[1:]) + "\\n")
if sys.argv[1:] == ["--product"]:
    if os.path.exists(tmp + "/dfu"):
        sys.exit(1)
    print(os.environ.get("PRODUCT", "R75Pro"))
elif not sys.argv[1:] and not os.environ.get("NO_DFU"):
    open(tmp + "/dfu", "w").close()
"""
# READ=fail|short|differ makes the reads go wrong
FAKE_READONLY = """#!/bin/sh
if [ "$1" = -R ]; then echo reset >> "$FAKE/log"; exit 0; fi
echo "read $(basename "$2")" >> "$FAKE/log"
cp "$FAKE/flash" "$2"
case "$READ:$2" in
    fail:*) exit 1 ;;
    short:*) truncate -s 1000 "$2" ;;
    differ:*2) printf x >> "$2"; truncate -s 262143 "$2"; printf y >> "$2" ;;
esac
exit 0
"""
FAKE_LSUSB = """#!/bin/sh
[ -e "$FAKE/dfu" ] && echo "Bus 001 Device 005: ID 342d:dfa0 Westberry Tech. WB Device in DFU Mode"
exit 0
"""


class BackupScriptTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        for folder in ("tools/wb32-readonly", "bin", "usb/001"):
            os.makedirs(f"{self.tmp}/{folder}")
        for name in ("backup-firmware.sh", "dfu.sh", "check_image.py"):
            if os.path.exists(os.path.join(TOOLS, name)):
                shutil.copy(os.path.join(TOOLS, name), f"{self.tmp}/tools/{name}")
        for path, text in (("tools/bootloader.py", FAKE_BOOTLOADER),
                           ("tools/wb32-readonly/wb32-readonly", FAKE_READONLY),
                           ("bin/lsusb", FAKE_LSUSB), ("usb/001/005", "")):
            with open(f"{self.tmp}/{path}", "w") as f:
                f.write(text)
            os.chmod(f"{self.tmp}/{path}", 0o755)
        with open(f"{self.tmp}/flash", "wb") as f:
            f.write(FLASH)
        self.image = f"{self.tmp}/backup/stock-firmware-e485.bin"

    def run_backup(self, **extra):
        env = dict(os.environ, FAKE=self.tmp, USB_ROOT=f"{self.tmp}/usb", BOOTLOADER_WAIT="1",
                   PATH=f"{self.tmp}/bin:{os.environ['PATH']}", **extra)
        result = subprocess.run(["bash", f"{self.tmp}/tools/backup-firmware.sh"],
                                env=env, capture_output=True, text=True, timeout=60)
        log = []
        if os.path.exists(f"{self.tmp}/log"):
            with open(f"{self.tmp}/log") as f:
                log = f.read().splitlines()
        return result.returncode, log

    def saved(self):
        folder = f"{self.tmp}/backup"
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else []

    def test_saves_a_verified_backup_with_checksum(self):
        code, log = self.run_backup()
        self.assertEqual(code, 0)
        self.assertEqual(log, ["bootloader --product", "bootloader", "read stock-firmware-e485.bin.part",
                               "read stock-firmware-e485.bin.part2", "reset"])
        with open(self.image, "rb") as f:
            self.assertEqual(f.read(), FLASH)
        with open(self.image + ".sha256") as f:
            self.assertEqual(f.read(), f"{hashlib.sha256(FLASH).hexdigest()}  stock-firmware-e485.bin\n")
        self.assertEqual(self.saved(), ["stock-firmware-e485.bin", "stock-firmware-e485.bin.sha256"])

    def test_an_existing_backup_is_never_touched(self):
        os.makedirs(f"{self.tmp}/backup")
        with open(self.image, "wb") as f:
            f.write(b"the only copy")
        code, log = self.run_backup()
        self.assertNotEqual(code, 0)
        self.assertEqual(log, [])
        with open(self.image, "rb") as f:
            self.assertEqual(f.read(), b"the only copy")

    def test_only_the_original_firmware_is_backed_up(self):
        code, log = self.run_backup(PRODUCT="R75 Pro ISO")
        self.assertNotEqual(code, 0)
        self.assertEqual(log, ["bootloader --product"])
        self.assertEqual(self.saved(), [])

    def test_a_keyboard_already_in_the_bootloader_is_not_read(self):
        open(f"{self.tmp}/dfu", "w").close()  # unknown which firmware is on it
        code, log = self.run_backup()
        self.assertNotEqual(code, 0)
        self.assertEqual(log, [])

    def test_nothing_is_read_without_a_bootloader(self):
        code, log = self.run_backup(NO_DFU="1")
        self.assertNotEqual(code, 0)
        self.assertEqual(log, ["bootloader --product", "bootloader"])

    def test_bad_reads_leave_nothing_behind(self):
        for mode in ("fail", "short", "differ"):
            with self.subTest(mode):
                if os.path.exists(f"{self.tmp}/dfu"):
                    os.remove(f"{self.tmp}/dfu")
                code, _ = self.run_backup(READ=mode)
                self.assertNotEqual(code, 0)
                self.assertEqual(self.saved(), [])


if __name__ == "__main__":
    unittest.main()
