"""Key names, colours and durations as typed by a person."""
import json
import re
from pathlib import Path

LAYOUT = json.loads(Path(__file__).with_name("layout.json").read_text(encoding="utf-8"))
NAMES = [key["name"] for key in LAYOUT]
LEDS = {key["name"]: key["led"] for key in LAYOUT}
LED_NAMES = [name for _, name in sorted((led, name) for name, led in LEDS.items() if led is not None)]
ALIASES = {"ß": "ss", "ü": "ue", "ö": "oe", "ä": "ae"}
COLORS = {
    "red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0),
    "cyan": (0, 255, 255), "magenta": (255, 0, 255), "orange": (255, 128, 0),
    "purple": (128, 0, 255), "white": (255, 255, 255), "off": (0, 0, 0),
}
UNITS = {"ms": 0.001, "s": 1, "": 1, "m": 60}


def _position(name):
    name = name.strip().lower()
    name = ALIASES.get(name, name)
    if name not in LEDS:
        raise ValueError(f"unbekannte Taste: {name!r}")
    return NAMES.index(name)


def parse_keys(text):
    """LED numbers for "esc", "w,a,s,d", "f1-f4" (in the order on the keyboard) or "all"."""
    leds = []
    for part in text.split(","):
        if part.strip().lower() == "all":
            names = LED_NAMES
        else:
            ends = [_position(name) for name in part.split("-")]
            if len(ends) > 2:
                raise ValueError(f"kein Bereich: {part!r}")
            names = NAMES[min(ends):max(ends) + 1]
        leds += [LEDS[name] for name in names if LEDS[name] is not None]
    if not leds:
        raise ValueError(f"keine Taste mit LED: {text!r}")
    return list(dict.fromkeys(leds))


def parse_color(text):
    name = text.strip().lower()
    if name in COLORS:
        return COLORS[name]
    if re.fullmatch(r"#[0-9a-f]{6}", name):
        return tuple(int(name[i:i + 2], 16) for i in (1, 3, 5))
    raise ValueError(f"unbekannte Farbe: {text!r} (Name oder #rrggbb)")


def parse_duration(text):
    """Seconds from "500ms", "10s", "2m" or a bare number of seconds."""
    match = re.fullmatch(r"(\d+(?:\.\d+)?)(ms|s|m|)", text.strip())
    if not match:
        raise ValueError(f"unbekannte Dauer: {text!r} (z. B. 500ms, 10s, 2m)")
    return float(match[1]) * UNITS[match[2]]
