# Zurück zum Original

Stand 29.12.2026, an dieser Tastatur ausprobiert.

## In den Bootloader, auch ohne funktionierende Firmware

1. Kabel abziehen, Schalter auf die mittlere Stellung (USB).
2. Knopf gedrückt halten (nichts aus Metall), Kabel einstecken, nach 2 Sekunden loslassen.
3. `lsusb` zeigt `342d:dfa0`.

Der Knopf sitzt unter der Leertaste, etwa 0,5 cm links vom Leertasten-Schalter, unter dem
Foam-Streifen. Leertaste abziehen und den Streifen herausnehmen.

Solange die Firmware läuft, geht es auch ohne Knopf: `tools/bootloader.py`.

## Original zurückspielen

    tools/build-wb32.sh                       # einmalig, baut die gepatchten Tools
    tools/flash.sh backup/stock-firmware-e485.bin

Danach bei Bedarf die Belegung zurückschreiben: `tools/via-restore.py <sicherung.json>`
(kommt mit Task 4).

Geprüft am 29.12.2026: Backup zurückgeschrieben, 256 KB zurückgelesen, byte-gleich.

## Nie

Das ungepatchte `wb32-dfu-updater_cli` ausführen: Es hebt den Leseschutz von selbst auf und
löscht dabei den Chip.
