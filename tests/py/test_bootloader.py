"""The dongle has the same USB id as the keyboard. Only the cable device may be addressed."""
import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))

import bootloader  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "via_backup", os.path.join(os.path.dirname(__file__), "..", "..", "tools", "via-backup.py"))
via_backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(via_backup)

DONGLE = "\u6148\u686e\u6e65 RK2.4G"  # the name the stock firmware paired it with
# as read from the real devices: the dongle has 5 USB interfaces and the serial "23", the
# keyboard has 3; stock reports no serial, the own firmware one of 32 zeros
IS_DONGLE = {"serial": "23", "usb_interfaces": 5}
OWN_SERIAL = "0" * 32
RAW_HID = b"\x06\x60\xff\x09\x61"
KEYBOARD_HID = b"\x05\x01\x09\x06\xa1"


def add_device(sysfs, usb_name, product, interfaces, first_hidraw, vid="342d", pid="e485", serial=None, usb_interfaces=3):
    usb = os.path.join(sysfs, "devices", usb_name)
    os.makedirs(usb)
    fields = [("idVendor", vid), ("idProduct", pid), ("product", product),
              ("bNumInterfaces", f" {usb_interfaces}")]  # sysfs pads it like this
    if serial is not None:
        fields.append(("serial", serial))
    for name, text in fields:
        with open(os.path.join(usb, name), "w", encoding="utf-8") as f:
            f.write(text + "\n")
    os.makedirs(os.path.join(sysfs, "bus", "usb", "devices"), exist_ok=True)
    os.symlink(usb, os.path.join(sysfs, "bus", "usb", "devices", usb_name))
    for i, descriptor in enumerate(interfaces):
        hid = os.path.join(usb, f"{usb_name}:1.{i}", f"0003:342D:E485.000{i}")
        os.makedirs(hid)
        with open(os.path.join(hid, "report_descriptor"), "wb") as f:
            f.write(descriptor)
        with open(os.path.join(hid, "uevent"), "w") as f:
            f.write(f"HID_ID=0003:0000{vid.upper()}:0000{pid.upper()}\n")
        node = os.path.join(sysfs, "class", "hidraw", f"hidraw{first_hidraw + i}")
        os.makedirs(node)
        os.symlink(hid, os.path.join(node, "device"))


class BootloaderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sysfs = tmp.name

    def test_dongle_alone_is_not_the_keyboard(self):
        add_device(self.sysfs, "5-1", DONGLE, [KEYBOARD_HID, RAW_HID], 0, **IS_DONGLE)
        self.assertFalse(bootloader.cable_present(self.sysfs))
        self.assertIsNone(bootloader.raw_hid_node(self.sysfs))

    def test_picks_the_raw_hid_interface_of_the_cable_device(self):
        add_device(self.sysfs, "5-1", DONGLE, [KEYBOARD_HID, RAW_HID], 0, **IS_DONGLE)
        add_device(self.sysfs, "1-2", "R75Pro", [KEYBOARD_HID, RAW_HID], 2)
        self.assertTrue(bootloader.cable_present(self.sysfs))
        self.assertEqual(bootloader.raw_hid_node(self.sysfs), "/dev/hidraw3")

    def test_own_firmware_name_counts_as_cable(self):
        add_device(self.sysfs, "1-2", "R75 Pro ISO", [RAW_HID], 0)
        self.assertEqual(bootloader.raw_hid_node(self.sysfs), "/dev/hidraw0")

    def test_names_the_cable_firmware(self):
        self.assertIsNone(bootloader.cable_product(self.sysfs))
        add_device(self.sysfs, "5-1", DONGLE, [RAW_HID], 0, **IS_DONGLE)
        add_device(self.sysfs, "1-2", "R75 Pro ISO", [RAW_HID], 1)
        self.assertEqual(bootloader.cable_product(self.sysfs), "R75 Pro ISO")

    def test_dongle_with_the_same_name_is_not_the_keyboard(self):
        # a dongle paired with the own firmware carries the keyboard's name
        add_device(self.sysfs, "5-1", "R75 Pro ISO", [RAW_HID], 0, **IS_DONGLE)
        self.assertFalse(bootloader.cable_present(self.sysfs))
        self.assertIsNone(bootloader.raw_hid_node(self.sysfs))
        add_device(self.sysfs, "1-2", "R75 Pro ISO", [RAW_HID], 1, serial=OWN_SERIAL)
        self.assertEqual(bootloader.raw_hid_node(self.sysfs), "/dev/hidraw1")

    def test_product_option_prints_the_cable_firmware_or_fails(self):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["bootloader.py", "--product"]), contextlib.redirect_stdout(out):
            with mock.patch.object(bootloader, "cable_product", return_value="R75Pro"):
                bootloader.main()
            with mock.patch.object(bootloader, "cable_product", return_value=None):
                with self.assertRaises(SystemExit) as stop:
                    bootloader.main()
        self.assertEqual((out.getvalue(), stop.exception.code), ("R75Pro\n", 1))

    def test_via_tools_take_the_cable_even_when_the_dongle_comes_first(self):
        add_device(self.sysfs, "5-1", DONGLE, [KEYBOARD_HID, RAW_HID], 0, **IS_DONGLE)
        add_device(self.sysfs, "1-2", "R75Pro", [KEYBOARD_HID, RAW_HID], 2)
        self.assertEqual(via_backup.find_raw_hid(self.sysfs), "/dev/hidraw3")

    def test_via_tools_still_reach_the_keyboard_over_the_dongle_alone(self):
        add_device(self.sysfs, "5-1", DONGLE, [KEYBOARD_HID, RAW_HID], 0, **IS_DONGLE)
        self.assertEqual(via_backup.find_raw_hid(self.sysfs), "/dev/hidraw1")

    def test_a_backup_is_only_taken_over_the_cable(self):
        # one taken over the dongle names no firmware, via-restore.py would refuse it later
        out = os.path.join(self.sysfs, "settings.json")
        with mock.patch.object(bootloader, "raw_hid_node", return_value=None), \
                mock.patch.object(via_backup, "find_raw_hid", return_value=f"{self.sysfs}/no-such-node"), \
                mock.patch.object(sys, "argv", ["via-backup.py", out]):
            with self.assertRaises(SystemExit) as stop:
                via_backup.main()
        self.assertIn("cable", str(stop.exception.code))
        self.assertFalse(os.path.exists(out))

    def test_other_vendor_is_ignored(self):
        add_device(self.sysfs, "1-2", "R75Pro", [RAW_HID], 0, vid="1234")
        self.assertFalse(bootloader.cable_present(self.sysfs))


if __name__ == "__main__":
    unittest.main()
