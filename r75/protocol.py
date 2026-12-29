"""Packets of the lighting protocol on VIA custom channel 0 (firmware: lights.c).

Every function returns one 32-byte packet or a list of them. Colours are (r, g, b)."""
from typing import NamedTuple, Optional

SET, GET, SAVE, REJECTED = 0x07, 0x08, 0x09, 0xFF
INFO, PROFILE, SHOW, REVERT, LIVE_RANGE, LIVE_KEYS, LIVE_CLEAR, PALETTE, FRAME = range(0x40, 0x49)
SIZE = 32
NO_PROFILE = 0xFF
PALETTE_SIZE = 15
RELEASE = 15  # frame index that gives a key back to the effect


class Info(NamedTuple):
    version: int
    led_count: int
    profile_count: int
    active_profile: Optional[int]
    snaptap: bool


def _packet(command, *payload):
    data = bytes([command, 0, *payload])
    assert len(data) <= SIZE
    return data + bytes(SIZE - len(data))


def _chunks(items, size):
    for start in range(0, len(items), size):
        yield start, items[start:start + size]


def _flat(colors):
    return [value for color in colors for value in color]


def info_request():
    return _packet(GET, INFO)


def parse_info(reply):
    version, leds, profiles, active, snaptap = reply[3:8]
    return Info(version, leds, profiles, None if active == NO_PROFILE else active, bool(snaptap))


def profile_get(profile, start, count):
    return _packet(GET, PROFILE, profile, start, count)


def profile_set(profile, colors, start=0):
    return [_packet(SET, PROFILE, profile, start + at, len(part), *_flat(part))
            for at, part in _chunks(colors, 8)]


def show(profile):
    return _packet(SET, SHOW, NO_PROFILE if profile is None else profile)


def revert():
    return _packet(SET, REVERT)


def save():
    return _packet(SAVE)


def _ticks(seconds):
    """Duration in the firmware's steps of 100 ms; 0 means until cleared."""
    if not 0 <= seconds <= 6553.5:
        raise ValueError("duration must be between 0 and 6553.5 s")
    return max(1, round(seconds * 10)) if seconds else 0


def live_keys(colors, duration_s=0):
    ticks = _ticks(duration_s)
    return [_packet(SET, LIVE_KEYS, ticks & 0xFF, ticks >> 8, len(part),
                    *[value for led, color in part for value in (led, *color)])
            for _, part in _chunks(list(colors.items()), 6)]


def live_clear(leds=None):
    if leds is None:
        return [_packet(SET, LIVE_CLEAR, 0)]
    return [_packet(SET, LIVE_CLEAR, len(part), *part) for _, part in _chunks(list(leds), 28)]


def palette(colors):
    if len(colors) > PALETTE_SIZE:
        raise ValueError(f"at most {PALETTE_SIZE} colours")
    return [_packet(SET, PALETTE, at, len(part), *_flat(part)) for at, part in _chunks(colors, 9)]


def frame(indices, start=0):
    packets = []
    for at, part in _chunks(list(indices), 54):
        padded = part + [0] * (len(part) % 2)
        nibbles = [high << 4 | low for high, low in zip(padded[::2], padded[1::2])]
        packets.append(_packet(SET, FRAME, start + at, len(part), *nibbles))
    return packets
