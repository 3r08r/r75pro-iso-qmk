# R75 Pro ISO on Windows

[Deutsch](windows.de.md) · [Main guide](../README.md)

> **Status:** Nobody has tried this on Windows yet. The steps are put together from the Linux guide and
> the documentation of the tools involved. If something is off, please open an issue.

## Using the keyboard: nothing to install

The firmware is a normal USB keyboard; Windows needs no driver.

- **Colour editor:** download the repository (green *Code* button → *Download ZIP*), unpack it and open
  `editor\index.html` in Chrome or Edge, directly from the folder. Dongle or cable, then **Verbinden**.
- **VIA:** usevia.app over the cable, load `via\r75pro_iso.json` in the *Design* tab.
- **Keys, Snap Tap, dongle pairing:** the same as in the [main guide](../README.md).

The command line tool `r75` does **not** run on Windows.

## Backing up and flashing: with WSL

The scripts are Linux scripts. They run in the Windows Subsystem for Linux (WSL 2), with
[usbipd-win](https://github.com/dorssel/usbipd-win) handing the USB device over to Linux.

> **You need a second keyboard** (or the on-screen keyboard, `Win+Ctrl+O`): while the R75 is attached
> to WSL, it does not type in Windows.

> **Do not make your backup with QMK Toolbox or QMK MSYS.** Their `wb32-dfu-updater_cli` is the
> unpatched tool, which can remove the read protection on its own and thereby erase the chip.

### 1. Install

In a PowerShell **as administrator**, then restart if asked:

    wsl --install
    winget install usbipd

In the Ubuntu window:

    sudo apt update
    sudo apt install git curl python3-venv build-essential cmake ninja-build libusb-1.0-0 usbutils
    cd ~
    git clone https://github.com/3r08r/r75pro-iso-qmk
    cd r75pro-iso-qmk
    tools/setup.sh
    tools/build-wb32.sh

Keep the folder in the Linux home (`~`), not under `/mnt/c`. Leave this window open.

### 2. Hand the keyboard to WSL

Switch on USB (middle), plug in the cable. In a PowerShell **as administrator**:

    usbipd list                      # note the BUSID of 342d:e485, for example 1-2
    usbipd bind --busid 1-2          # once

In a second, normal PowerShell, and leave it running (it re-attaches after every restart of the
keyboard):

    usbipd attach --wsl --busid 1-2 --auto-attach

In Ubuntu, `lsusb` now shows `342d:e485` and `ls /dev/hidraw*` lists devices. If there are none:
`sudo modprobe usbhid hid-generic`.

The programs that talk to the keyboard need `sudo` here.

### 3. Back up (do not skip)

    mkdir -p backup
    sudo python3 tools/via-backup.py backup/via-settings-stock.json
    sudo python3 tools/bootloader.py          # keyboard restarts as 342d:dfa0

The bootloader is a new device for usbipd. Share it once, in the administrator PowerShell:

    usbipd list                      # 342d:dfa0, usually on the same BUSID
    usbipd bind --busid 1-2

Then in Ubuntu:

    sudo tools/wb32-readonly/wb32-readonly -U backup/stock-firmware-e485.bin -Z 262144 -s 0x08000000 </dev/null
    sudo tools/wb32-readonly/wb32-readonly -U backup/second-read.bin -Z 262144 -s 0x08000000 </dev/null
    cmp backup/stock-firmware-e485.bin backup/second-read.bin    # no output: both reads agree
    sudo tools/wb32-readonly/wb32-readonly -R

Copy the `backup` folder somewhere safe outside WSL, too.

### 4. Build and flash

    tools/build.sh
    sudo tools/flash.sh build/out/r75pro_iso.bin

If `flash.sh` cannot find the bootloader, check `usbipd list` and run it again; a keyboard that is
already in the bootloader is picked up at once. If it only reports that the keyboard did not come back,
check with `lsusb`: the firmware is written by then.

Back to the original:

    sudo tools/flash.sh backup/stock-firmware-e485.bin
    sudo python3 tools/via-restore.py backup/via-settings-stock.json

### 5. Give the keyboard back to Windows

Stop the `--auto-attach` command with `Ctrl+C`, then:

    usbipd detach --busid 1-2

If the keyboard does not respond at all, use the hardware button under the space bar (see the
[main guide](../README.md#if-the-keyboard-does-not-respond-at-all)); it works on any computer.
