# R75 Pro ISO unter Windows

[English](windows.md) · [Hauptanleitung](../README.de.md)

> **Stand:** Unter Windows hat das noch niemand ausprobiert. Die Schritte sind aus der
> Linux-Anleitung und der Dokumentation der beteiligten Programme zusammengesetzt. Stimmt etwas
> nicht, bitte ein Issue anlegen.

## Tastatur benutzen: nichts zu installieren

Die Firmware ist eine normale USB-Tastatur, Windows braucht keinen Treiber.

- **Farbeditor:** Repository herunterladen (grüner Knopf *Code* → *Download ZIP*), entpacken und
  `editor\index.html` direkt aus dem Ordner in Chrome oder Edge öffnen. Dongle oder Kabel, dann
  **Verbinden**.
- **VIA:** usevia.app per Kabel, `via\r75pro_iso.json` unter *Design* laden.
- **Tasten, Snap Tap, Dongle koppeln:** wie in der [Hauptanleitung](../README.de.md).

Das Kommandozeilenprogramm `r75` läuft unter Windows **nicht**.

## Sichern und Flashen: mit WSL

Die Skripte sind Linux-Skripte. Sie laufen im Windows-Subsystem für Linux (WSL 2);
[usbipd-win](https://github.com/dorssel/usbipd-win) reicht das USB-Gerät an Linux durch.

> **Du brauchst eine zweite Tastatur** (oder die Bildschirmtastatur, `Win+Strg+O`): Solange die R75
> an WSL hängt, tippt sie nicht in Windows.

> **Sichere nicht mit QMK Toolbox oder QMK MSYS.** Deren `wb32-dfu-updater_cli` ist das ungepatchte
> Programm, das den Leseschutz von selbst aufheben und dabei den Chip löschen kann.

### 1. Installieren

In einer PowerShell **als Administrator**, danach neu starten, falls verlangt:

    wsl --install
    winget install usbipd

Im Ubuntu-Fenster:

    sudo apt update
    sudo apt install git curl python3-venv build-essential cmake ninja-build libusb-1.0-0 usbutils
    cd ~
    git clone https://github.com/3r08r/r75pro-iso-qmk
    cd r75pro-iso-qmk
    tools/setup.sh
    tools/build-wb32.sh

Der Ordner gehört ins Linux-Home (`~`), nicht unter `/mnt/c`. Das Fenster offen lassen.

### 2. Tastatur an WSL geben

Schalter auf USB (Mitte), Kabel einstecken. In einer PowerShell **als Administrator**:

    usbipd list                      # BUSID von 342d:e485 merken, zum Beispiel 1-2
    usbipd bind --busid 1-2          # einmalig

In einer zweiten, normalen PowerShell, und laufen lassen (verbindet nach jedem Neustart der Tastatur
neu):

    usbipd attach --wsl --busid 1-2 --auto-attach

In Ubuntu zeigt `lsusb` jetzt `342d:e485`, und `ls /dev/hidraw*` listet Geräte. Falls keine da sind:
`sudo modprobe usbhid hid-generic`.

Die Programme, die mit der Tastatur sprechen, brauchen hier `sudo`.

### 3. Sichern (nicht überspringen)

    mkdir -p backup
    sudo python3 tools/via-backup.py backup/via-settings-stock.json
    sudo python3 tools/bootloader.py          # Tastatur startet als 342d:dfa0 neu

Der Bootloader ist für usbipd ein neues Gerät. Einmal freigeben, in der Administrator-PowerShell:

    usbipd list                      # 342d:dfa0, meist auf derselben BUSID
    usbipd bind --busid 1-2

Dann in Ubuntu:

    sudo tools/wb32-readonly/wb32-readonly -U backup/stock-firmware-e485.bin -Z 262144 -s 0x08000000 </dev/null
    sudo tools/wb32-readonly/wb32-readonly -U backup/second-read.bin -Z 262144 -s 0x08000000 </dev/null
    cmp backup/stock-firmware-e485.bin backup/second-read.bin    # keine Ausgabe: beide gleich
    sudo tools/wb32-readonly/wb32-readonly -R

Den Ordner `backup` zusätzlich außerhalb von WSL sicher aufbewahren.

### 4. Bauen und flashen

    tools/build.sh
    sudo tools/flash.sh build/out/r75pro_iso.bin

Findet `flash.sh` den Bootloader nicht: `usbipd list` prüfen und noch einmal starten; eine Tastatur,
die schon im Bootloader ist, wird sofort erkannt. Meldet es nur, dass die Tastatur nicht
zurückgekommen ist, mit `lsusb` nachsehen: Geschrieben ist die Firmware dann schon.

Zurück zum Original:

    sudo tools/flash.sh backup/stock-firmware-e485.bin
    sudo python3 tools/via-restore.py backup/via-settings-stock.json

### 5. Tastatur an Windows zurückgeben

Den `--auto-attach`-Befehl mit `Strg+C` beenden, dann:

    usbipd detach --busid 1-2

Reagiert die Tastatur gar nicht mehr, hilft der Knopf unter der Leertaste (siehe
[Hauptanleitung](../README.de.md#wenn-gar-nichts-mehr-reagiert)); er funktioniert an jedem Rechner.
