"""The keyboard over its raw HID interface, by cable or through the 2.4G dongle.

Over the radio, packets get lost, and replies can arrive late or twice. Every command is
therefore repeated until a reply to exactly that command arrives."""
import glob
import os
import select
import time

from . import keys, protocol

VID, PID = "342d", "e485"
RAW_HID_PAGE = b"\x06\x60\xff"


class NotResponding(Exception):
    """No keyboard, or it sleeps."""


class Rejected(Exception):
    """The keyboard refused the command."""


def _read(path, mode="r"):
    try:
        with open(path, mode) as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return b"" if "b" in mode else ""


def raw_hid_nodes(sysfs="/sys"):
    """/dev paths of all VIA interfaces of the keyboard, the cable first."""
    found = []
    for node in sorted(glob.glob(f"{sysfs}/class/hidraw/hidraw*")):
        hid = os.path.realpath(f"{node}/device")
        usb = os.path.dirname(os.path.dirname(hid))
        if (_read(f"{usb}/idVendor").strip() == VID and _read(f"{usb}/idProduct").strip() == PID
                and _read(f"{hid}/report_descriptor", "rb").startswith(RAW_HID_PAGE)):
            dongle = _read(f"{usb}/bNumInterfaces").strip() != "3"
            found.append((dongle, "/dev/" + os.path.basename(node)))
    return [path for _, path in sorted(found, key=lambda entry: entry[0])]


class Hidraw:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDWR)

    def send(self, packet):
        os.write(self.fd, b"\x00" + packet)  # no report id

    def receive(self, timeout):
        if not select.select([self.fd], [], [], timeout)[0]:
            return None
        return os.read(self.fd, 64)

    def drain(self):
        while self.receive(0) is not None:
            pass

    def close(self):
        os.close(self.fd)


def _find():
    """The first interface that answers: with the cable in but the switch on 2.4G, only the
    dongle does."""
    nodes = raw_hid_nodes()
    for path in nodes:
        link = Hidraw(path)
        try:
            Keyboard(link, retries=1).info()
            return link
        except NotResponding:
            link.close()
    raise NotResponding


class Keyboard:
    def __init__(self, transport=None, timeout=0.3, retries=3):
        self.link = transport if transport is not None else _find()
        self.timeout, self.retries = timeout, retries
        self._palette, self._palette_sent = [], 0.0

    def _request(self, packet, echoed=protocol.SIZE):
        """Send until the reply to this very command arrives; its first `echoed` bytes are ours."""
        for _ in range(1 + self.retries):
            self.link.drain()
            self.link.send(packet)
            deadline = time.monotonic() + self.timeout
            while (left := deadline - time.monotonic()) > 0:
                reply = self.link.receive(left)
                if reply is None:
                    break
                if reply[0] in (packet[0], protocol.REJECTED) and reply[1:echoed] == packet[1:echoed]:
                    if reply[0] == protocol.REJECTED:
                        raise Rejected
                    return reply
        raise NotResponding

    def _send_all(self, packets):
        for packet in packets:
            self._request(packet)

    def info(self):
        return protocol.parse_info(self._request(protocol.info_request(), 3))

    def set(self, key_names, color, duration=0):
        rgb = keys.parse_color(color)
        self._send_all(protocol.live_keys({led: rgb for led in keys.parse_keys(key_names)}, duration))

    def clear(self, key_names=None):
        self._send_all(protocol.live_clear(None if key_names is None else keys.parse_keys(key_names)))

    def stream_frame(self, colors):
        """Show 82 colours (None: leave the key to the effect) without waiting for replies.

        For animations: a lost packet is simply overtaken by the next frame."""
        used = list(dict.fromkeys(tuple(c) for c in colors if c is not None))
        added = [color for color in used if color not in self._palette]
        # colours keep their place, so a moving pattern does not resend the palette every frame
        palette = self._palette + added if len(self._palette) + len(added) <= protocol.PALETTE_SIZE else used
        packets = []
        # the palette again after a second, in case the radio lost it
        if added or time.monotonic() - self._palette_sent > 1:
            packets += protocol.palette(palette)
            self._palette, self._palette_sent = palette, time.monotonic()
        index = {color: i for i, color in enumerate(palette)}
        packets += protocol.frame([protocol.RELEASE if c is None else index[tuple(c)] for c in colors])
        self.link.drain()
        for packet in packets:
            self.link.send(packet)

    def profile_read(self, profile):
        colors = []
        for start in range(0, len(keys.LED_NAMES), 8):
            count = min(8, len(keys.LED_NAMES) - start)
            reply = self._request(protocol.profile_get(profile, start, count), 6)
            colors += [tuple(reply[6 + 3 * i:9 + 3 * i]) for i in range(count)]
        return colors

    def profile_write(self, profile, colors):
        self._send_all(protocol.profile_set(profile, colors))

    def show(self, profile):
        self._request(protocol.show(profile))

    def save(self):
        self._request(protocol.save())

    def revert(self):
        self._request(protocol.revert())
