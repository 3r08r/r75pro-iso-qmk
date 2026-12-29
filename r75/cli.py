"""r75: set key colours on the keyboard from the shell."""
import argparse
import sys

from . import keys
from .device import Keyboard, NotResponding, Rejected


def _parser():
    parser = argparse.ArgumentParser(prog="r75", description="Farben der R75-Tasten vom PC aus setzen.")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("set", help="Tasten färben")
    one.add_argument("keys", help="esc | w,a,s,d | f1-f4 | all")
    one.add_argument("color", help="red, green, blue, ..., off oder '#rrggbb'")
    one.add_argument("--for", dest="duration", metavar="DAUER", help="z. B. 500ms, 10s, 2m")
    clear = commands.add_parser("clear", help="Live-Farben entfernen")
    clear.add_argument("keys", nargs="?")
    show = commands.add_parser("show", help="Farbprofil zeigen")
    show.add_argument("profile", choices=("1", "2", "3", "off"))
    commands.add_parser("info", help="Zustand der Tastatur")
    return parser


def _action(args):
    """What to do with the keyboard; bad input is found before the keyboard is opened."""
    if args.command == "set":
        keys.parse_color(args.color)
        keys.parse_keys(args.keys)
        duration = keys.parse_duration(args.duration) if args.duration else 0
        return lambda keyboard: keyboard.set(args.keys, args.color, duration)
    if args.command == "clear":
        if args.keys is not None:
            keys.parse_keys(args.keys)
        return lambda keyboard: keyboard.clear(args.keys)
    if args.command == "show":
        return lambda keyboard: keyboard.show(None if args.profile == "off" else int(args.profile) - 1)

    def info(keyboard):
        state = keyboard.info()
        active = "keins" if state.active_profile is None else state.active_profile + 1
        print(f"Profil: {active}\nSnap Tap: {'an' if state.snaptap else 'aus'}")
    return info


def main(argv=None, open_keyboard=Keyboard):
    args = _parser().parse_args(argv)
    try:
        action = _action(args)
        action(open_keyboard())
    except ValueError as error:
        print(f"r75: {error}", file=sys.stderr)
        return 1
    except NotResponding:
        print("r75: Tastatur antwortet nicht (schläft sie?)", file=sys.stderr)
        return 2
    except PermissionError as error:
        print(f"r75: kein Zugriff auf {error.filename}", file=sys.stderr)
        return 2
    except Rejected:
        print("r75: die Tastatur lehnt den Befehl ab (passt die Firmware?)", file=sys.stderr)
        return 3
    return 0
