#!/usr/bin/env python3
"""Ask the running firmware to jump to its bootloader (VIA command 0x0B), over the cable.

  bootloader.py            send the jump
  bootloader.py --present  exit 0 if the keyboard is connected by cable
  bootloader.py --product  print the name of the keyboard on the cable ("R75Pro": original firmware)

The 2.4G dongle has the same USB id as the keyboard and, once paired with the own firmware,
the same product name ("R75Pro" is the stock name, "R75 Pro ISO" the own one). The two differ in
their number of USB interfaces: the keyboard has 3, the dongle 5.
"""
import glob
import os
import sys

VID, PID, NAME = "342d", "e485", "R75"
CABLE_INTERFACES = "3"


def _read(path, mode="r"):
    try:
        with open(path, mode, **({} if "b" in mode else {"errors": "replace", "encoding": "utf-8"})) as f:
            return f.read()
    except OSError:
        return b"" if "b" in mode else ""


def _is_cable(usb_dir):
    return (_read(f"{usb_dir}/idVendor").strip() == VID
            and _read(f"{usb_dir}/idProduct").strip() == PID
            and NAME in _read(f"{usb_dir}/product")
            and _read(f"{usb_dir}/bNumInterfaces").strip() == CABLE_INTERFACES)


def cable_product(sysfs="/sys"):
    """Product name of the keyboard on the cable, or None."""
    for d in glob.glob(f"{sysfs}/bus/usb/devices/*"):
        if _is_cable(d):
            return _read(f"{d}/product").strip()
    return None


def cable_present(sysfs="/sys"):
    return cable_product(sysfs) is not None


def raw_hid_node(sysfs="/sys"):
    """/dev path of the cable keyboard's VIA interface, or None."""
    for node in sorted(glob.glob(f"{sysfs}/class/hidraw/hidraw*")):
        hid = os.path.realpath(f"{node}/device")
        if (_is_cable(os.path.dirname(os.path.dirname(hid)))
                and _read(f"{hid}/report_descriptor", "rb").startswith(b"\x06\x60\xff")):
            return "/dev/" + os.path.basename(node)
    return None


def main():
    if sys.argv[1:] == ["--present"]:
        sys.exit(0 if cable_present() else 1)
    if sys.argv[1:] == ["--product"]:
        product = cable_product()
        if product is None:
            sys.exit(1)
        print(product)
        return
    if sys.argv[1:]:
        sys.exit("usage: bootloader.py [--present | --product]")
    path = raw_hid_node()
    if path is None:
        sys.exit("No keyboard on the cable. Put the switch on USB and plug the cable in (again).")
    fd = os.open(path, os.O_RDWR)
    try:
        os.write(fd, b"\x00\x0b" + bytes(31))
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
