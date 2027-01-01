# Open firmware for the Royal Kludge R75 Pro ISO (tri-mode)

[Deutsche Anleitung](README.de.md) · [Windows](docs/windows.md)

The R75 Pro ships with a closed build of QMK/VIA. This replaces it with firmware based on upstream
QMK and adds:

- **per-key colours**, stored in the keyboard (three profiles) or set live from the PC,
- **Snap Tap** (A/D and W/S),
- a browser **colour editor** and the `r75` command line tool, both over cable **and 2.4G dongle**.

![Colour editor](docs/editor.png)

Unofficial, not affiliated with Royal Kludge. Use at your own risk.

## Will it work on your keyboard?

Tested on exactly **one** keyboard. All of these should match before you flash anything:

- R75 Pro with **ISO** layout (German QWERTZ) and three connection modes (USB, 2.4G, Bluetooth),
- `lsusb` shows `342d:e485` over the cable, named `R75Pro` with the original firmware,
- the chip is a WestberryTech **WB32FQ95**.

It is **not** for the ANSI version or other Royal Kludge models.

## Requirements

Linux on x86_64 (on Windows: [docs/windows.md](docs/windows.md)). `git`, `curl`, `python3` with `venv`, `gcc`, `make`, `cmake`, `ninja`, and the
libusb 1.0 library and `lsusb` (usbutils). `tools/build-wb32.sh` fetches the libusb headers with `apt-get download`, so it
expects a Debian-based system. The editor needs a Chromium-based browser (WebHID). No root is needed
apart from installing the udev rules once.

## 1. Set up

    git clone https://github.com/3r08r/r75pro-iso-qmk
    cd r75pro-iso-qmk
    sudo cp udev/60-r75pro.rules /etc/udev/rules.d/
    sudo udevadm control --reload && sudo udevadm trigger    # then plug the keyboard in again
    tools/setup.sh          # compiler and QMK 0.34.8 into build/
    tools/build-wb32.sh     # the patched DFU tools

## 2. Back up your original firmware (do not skip)

The original firmware is not in this repository. Your own copy is the only way back.

Switch to USB (middle position), unplug the dongle, plug in the cable, then:

    mkdir -p backup
    tools/via-backup.py backup/via-settings-stock.json    # your key assignment and macros
    tools/backup-firmware.sh                              # the firmware itself

The second command reads the firmware twice, compares the two and saves
`backup/stock-firmware-e485.bin` with its checksum. It only runs while the keyboard still has the
original firmware, and it never overwrites a backup. Copy the folder somewhere safe.

> **Never run the unpatched `wb32-dfu-updater_cli`.** It removes the read protection on its own,
> which erases the chip. If reading fails because the chip is protected, stop here.

`backup/` is ignored by git. The vendor firmware is not yours to redistribute.

## 3. Build and flash

    tools/build.sh                          # → build/out/r75pro_iso.bin
    tools/flash.sh build/out/r75pro_iso.bin

Flashing works over the cable only. `flash.sh` refuses files that cannot be a complete firmware
image for this chip (a short one needs the `.sha256` file `build.sh` writes beside it), refuses to
replace the original firmware while there is no backup of it, and never touches the read protection.

The built-in key assignment reproduces the author's settings, including **Fn+V = Shift+Insert**. To
use your own instead, generate it from your backup before building:

    tools/gen_keymap.py backup/via-settings-stock.json firmware/keyboards/rk/r75pro_iso/keymaps/default/keymap.c

It stops with an error if your settings contain a keycode it does not know.

A build made on a different day can reset key changes and macros you made in VIA. Save them first
with `tools/via-backup.py <new file>.json` and write them back with `tools/via-restore.py <file>.json`.
Colour profiles live in the external flash and stay.

## Colour editor

Open `editor/index.html` directly in Chrome or another Chromium browser (not inside a file preview;
Firefox has no WebHID), with the dongle plugged in (switch on 2.4G) or the cable (switch on USB),
and click **Verbinden** (connect). The interface is in German:

| Button | Meaning |
|---|---|
| Verbinden | connect |
| Profil 1 / 2 / 3 | show this profile on the keyboard and load it |
| Auswahl färben | paint the selected keys (click selects, Shift+click selects more) |
| Alles färben | paint all keys |
| In Tastatur speichern | store in the keyboard, survives power off |
| Verwerfen | go back to the stored state |

Painting shows on the keyboard at once. Saving and discarding apply to all three profiles.

## `r75`: live colours from the PC

    bin/r75 set esc red                        # until `clear` or a restart
    bin/r75 set f1-f4 '#00ff00' --for 10s      # gone after 10 seconds
    bin/r75 set w,a,s,d orange
    bin/r75 set all off
    bin/r75 clear                              # all live colours, or: clear esc
    bin/r75 show 2                             # profile 1, 2, 3 or off
    bin/r75 info

Key names are the German key caps in lower case (`esc`, `f1`, `ue`, `hash`, `lshift`, `altgr`,
`pageup`, …); the full list is in [r75/layout.json](r75/layout.json). Colours: `red green blue
yellow cyan magenta orange purple white off` or `'#rrggbb'`. Messages are in German.

Live colours lie over the profile or effect, are not stored and do not keep the keyboard awake on
battery. If it sleeps, `r75` says so; press a key and try again. For animations, `r75/device.py`
has `Keyboard.stream_frame()`.

## Keys

New:

| Combination | Effect |
|---|---|
| Fn+1 / 2 / 3 | colour profile 1 / 2 / 3 |
| Fn+`#` | next light effect (also leaves a profile) |
| Fn+G | Snap Tap on/off |

As before:

| Combination | Effect |
|---|---|
| Fn+`+` / Home / PgDn / PgUp / Del | Insert / Print Screen / End / Pause / Scroll Lock |
| Fn+V | Shift+Insert (paste in a terminal) |
| Fn+F1 … F12 | media keys |
| Fn+↑ / ↓ | brightness |
| Fn+← / → | effect speed |
| Fn+`,` | next colour (not in a profile) |
| Fn+Q / W / E | Bluetooth 1 / 2 / 3 (hold to pair) |
| Fn+P | 2.4G (hold to pair the dongle) |
| Fn+Enter | battery level |
| Fn+S / Fn+A | Mac layout / back to Windows |
| Fn+Win | lock the Windows key |
| Fn+B | toggle N-key rollover |
| hold Fn+Space | reset to defaults |

The vendor's colour recording on Fn+Backspace is gone; the editor replaces it.

## Snap Tap

Of A and D (and of W and S) the key pressed last counts; when you release it, the other one counts
again if it is still held. It is off after power on; while it is on, WASD lights red.
**Some games and anti-cheat systems treat this as cheating and ban for it.**

## Pairing the dongle

Only needed if the keyboard no longer finds the dongle, or to give the dongle its new name
`R75 Pro ISO` (the original firmware's name shows up garbled on Linux).

1. Cable out, switch on 2.4G.
2. Hold Fn+P for about 3 seconds until P blinks fast.
3. Only now plug in the dongle (if it is plugged in: out and in again), keyboard close to it.

If it fails, the keyboard goes to sleep after about 10 seconds. The old pairing is already erased,
so try again. If the dongle does not show up on the PC at all, blow the dust out of the plug or use
another port.

## VIA

usevia.app works over the cable: load [via/r75pro_iso.json](via/r75pro_iso.json) in the *Design*
tab. Over the dongle VIA does not work, just like with the original firmware: replies arrive late or
twice over the radio and usevia.app does not cope with that. The editor and `r75` check and repeat
every command.

## Back to the original firmware

    tools/flash.sh backup/stock-firmware-e485.bin
    tools/via-restore.py backup/via-settings-stock.json

The original firmware resets itself to factory settings on first start; the second line brings your
key assignment and macros back. The dongle keeps the name `R75 Pro ISO` until it is paired again.

## If the keyboard does not respond at all

The chip's bootloader is always reachable with a hardware button:

1. Unplug the cable, switch to USB (middle position).
2. Hold the button (not with anything metal), plug in the cable, release after 2 seconds.
3. `lsusb` shows `342d:dfa0`. Now run `tools/flash.sh` with your backup or a new build.

The button sits **under the space bar, about 0.5 cm left of the space switch**, below the foam strip.
Pull off the space bar cap and take the strip out.

## Known limits

- Bluetooth comes from the vendor's driver and has not been tested with this firmware.
- **Battery:** a colour profile keeps its LEDs lit all the time, which costs far more than the
  reactive effects that are dark until you type (Solid Multisplash, for example). On battery, go back
  to such an effect with Fn+`#`, lower the brightness with Fn+↓, or paint the keys you do not need
  black. Connecting the editor switches to a profile. Profiles and live colours stop at the same
  brightness as the built-in effects. Battery life has not been measured.
- Saving a setting in VIA also stores unsaved colour profile edits.
- Editor and `r75` messages are German only.

## Radio speed

Round trip with the original firmware (`tools/link-speed.py`):

| Link | Time | No loss up to |
|---|---|---|
| cable | median 3 ms | at least 300 packets/s |
| dongle | median 32 ms, 95 % below 120 ms | 50 packets/s; replies get lost from 100 packets/s |

Live frames with this firmware over the dongle (16-colour format, all 82 keys): no reply was missing
up to 30 frames per second; higher rates have not been tried.

## Development

| Folder | Content |
|---|---|
| `firmware/` | the keyboard definition and radio driver; `tools/build.sh` links them into QMK |
| `editor/` | the web editor (plain scripts, no build step) |
| `r75/`, `bin/` | the command line tool |
| `tools/` | build, backup, flash |
| `tests/` | `tests/run.sh` runs without a keyboard (needs Node for the editor tests) |
| `docs/` | recovery notes, parity checklist, design and plan (German) |

`python3 -m unittest discover -s tests/hw` tests against a connected keyboard; it discards unsaved
profile edits.

## Licence and credits

GPL-2.0-or-later, see [LICENSE](LICENSE). Where the parts come from: [firmware/NOTICE.md](firmware/NOTICE.md).
Thanks to the authors of the vendor's QMK fork and of the sibling port for the RK R65.
