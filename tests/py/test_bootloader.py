"""The dongle has the same USB id as the keyboard. Only the cable device may be addressed."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))

import bootloader  # noqa: E402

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

    def test_other_vendor_is_ignored(self):
        add_device(self.sysfs, "1-2", "R75Pro", [RAW_HID], 0, vid="1234")
        self.assertFalse(bootloader.cable_present(self.sysfs))


if __name__ == "__main__":
    unittest.main()
