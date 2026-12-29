# Eigene Firmware für die Royal Kludge R75 Pro (ISO, Tri-Mode)

Offenes QMK mit VIA für die R75 Pro mit deutschem ISO-Layout (`342d:e485`, Chip WB32FQ95), dazu:

- jede LED einzeln färbbar, gespeichert in der Tastatur (drei Profile) oder live vom PC,
- Snap Tap (A/D und W/S),
- Fn-Taste und Einfg wie gewohnt.

Die Herkunft der übernommenen Teile steht in [firmware/NOTICE.md](firmware/NOTICE.md) (GPL-2.0-or-later).

## Farbeditor

`editor/index.html` direkt in Chrome oder einem anderen Chromium-Browser öffnen (nicht in einer
Dateivorschau, und Firefox kann kein WebHID), Schalter auf 2.4G
mit eingestecktem Dongle oder auf USB mit Kabel, dann „Verbinden“.

- Profil 1, 2 oder 3 anklicken: Die Tastatur zeigt es und der Editor lädt seine Farben.
- Klick wählt eine Taste, Umschalt+Klick mehrere. „Auswahl färben“ und „Alles färben“ wirken sofort.
- „In Tastatur speichern“ behält den Stand auch nach dem Ausschalten.
- „Verwerfen“ holt den gespeicherten Stand zurück.
- Speichern und Verwerfen gelten für alle drei Profile zusammen.

## `r75`: Farben live vom PC

    bin/r75 set esc red                        # Esc rot, bis `clear` oder Neustart
    bin/r75 set f1-f4 '#00ff00' --for 10s      # nach 10 Sekunden wieder weg
    bin/r75 set w,a,s,d orange
    bin/r75 set all off
    bin/r75 clear                              # alle Live-Farben weg
    bin/r75 clear esc
    bin/r75 show 2                             # Profil 2 zeigen (1, 2, 3 oder off)
    bin/r75 info

Tasten heißen wie auf der deutschen Kappe in Kleinschreibung (`esc`, `f1`, `ue`, `hash`, `lshift`,
`altgr`, `pageup`, …), die ganze Liste steht in `r75/layout.json`. Farben: `red green blue yellow
cyan magenta orange purple white off` oder `'#rrggbb'`.

Live-Farben liegen über dem Profil oder Effekt, werden nicht gespeichert und halten die Tastatur im
Akkubetrieb nicht wach. Schläft sie, meldet `r75` das; eine Taste drücken und wiederholen.

## Tasten

Neu:

| Kombination | Wirkung |
|---|---|
| Fn+1 / 2 / 3 | Farbprofil 1 / 2 / 3 |
| Fn+`#` | nächster Lichteffekt (führt auch aus einem Profil zurück) |
| Fn+G | Snap Tap an/aus |

Wie gewohnt:

| Kombination | Wirkung |
|---|---|
| Fn+`+` / Fn+Pos1 / Fn+Bild↓ / Fn+Bild↑ / Fn+Entf | Einfg / Druck / Ende / Pause / Rollen |
| Fn+V | Umschalt+Einfg (Einfügen im Terminal) |
| Fn+F1 … F12 | Medientasten |
| Fn+↑ / ↓ | Helligkeit |
| Fn+← / → | Effekt-Tempo |
| Fn+`,` | nächste Farbe (nicht in einem Profil) |
| Fn+Q / W / E | Bluetooth 1 / 2 / 3 (halten: koppeln) |
| Fn+P | 2.4G (halten: Dongle koppeln) |
| Fn+Enter | Akkustand |
| Fn+S / Fn+A | Mac-Belegung / zurück zu Windows |
| Fn+Win | Windows-Taste sperren |
| Fn+B | N-Key-Rollover umschalten |
| Fn+Leertaste halten | auf Werkseinstellung zurücksetzen |

Die Farbaufnahme des Herstellers (Fn+Rücktaste) gibt es nicht mehr, dafür ist der Editor da.

## Snap Tap

Von A und D (ebenso W und S) zählt immer die zuletzt gedrückte Taste; wird sie losgelassen, gilt die
andere wieder, falls sie noch gehalten ist. Nach dem Einschalten ist Snap Tap aus, eingeschaltet
leuchtet WASD rot. **Manche Spiele und Anti-Cheat-Systeme werten das als Betrug und sperren dafür.**

## Einmalig einrichten

    tools/setup.sh          # Compiler und QMK 0.34.8 nach build/
    tools/build-wb32.sh     # gepatchte Flash-Tools

Ohne Root greifen die Programme nur mit diesen udev-Regeln auf die Tastatur zu
(`/etc/udev/rules.d/`, als Administrator anlegen):

    # 99-via.rules
    SUBSYSTEM=="hidraw", ATTRS{idVendor}=="342d", ATTRS{idProduct}=="e485", MODE="0666"
    # 60-wb32-dfu.rules
    SUBSYSTEM=="usb", ATTR{idVendor}=="342d", ATTR{idProduct}=="dfa0", TAG+="uaccess"

## Bauen und flashen

Geflasht wird nur per Kabel (Schalter auf USB).

    tools/build.sh                                       # → build/out/r75pro_iso.bin
    tools/via-backup.py backup/via-settings-neu.json     # Belegung sichern
    tools/flash.sh build/out/r75pro_iso.bin
    tools/via-restore.py backup/via-settings-neu.json    # nur nötig, wenn die Belegung weg ist

Ein Build von einem anderen Tag kann die in VIA geänderte Belegung zurücksetzen. Die Farbprofile
liegen im externen Speicher und bleiben. `via-backup.py` überschreibt keine vorhandene Datei.

## Zurück zum Original

    tools/flash.sh backup/stock-firmware-e485.bin
    tools/via-restore.py backup/via-settings-preflash.json    # Belegung von vor dem Umbau

Das Original stellt sich dabei selbst auf Werkseinstellung (Beleuchtung bleibt so, die Belegung
kommt mit der zweiten Zeile zurück). Der Dongle behält den Namen „R75 Pro ISO“, bis er neu
gekoppelt wird. Zurück zur eigenen Firmware: `tools/flash.sh build/out/r75pro_iso.bin`.

Reagiert die Tastatur gar nicht mehr, führt der Knopf unter der Leertaste in den Bootloader:
[docs/recovery.md](docs/recovery.md).

`backup/` enthält die Original-Firmware und gehört nicht ins Repository. Das ungepatchte
`wb32-dfu-updater_cli` nie ausführen: Es löscht den Chip.

## VIA

usevia.app funktioniert per Kabel mit `via/r75pro_iso.json` (unter „Design“ laden). Über den Dongle
geht VIA nicht, wie schon mit der Original-Firmware: Antworten kommen über Funk verspätet oder
doppelt, und usevia.app kommt damit nicht zurecht. Editor und `r75` wiederholen und prüfen deshalb
jeden Befehl.

## Dongle koppeln

Nur nötig, wenn die Tastatur den Dongle nicht mehr findet oder er einen neuen Namen bekommen soll.

1. Kabel ab, Schalter auf 2.4G.
2. Fn+P etwa 3 Sekunden halten, bis P schnell blinkt.
3. Erst jetzt den Dongle einstecken (steckt er schon: kurz raus und wieder rein) und die Tastatur
   nah daneben halten.

Klappt es nicht, schläft die Tastatur nach etwa 10 Sekunden ein. Die alte Kopplung ist dann schon
gelöscht, also noch einmal versuchen. Meldet sich der Dongle am PC gar nicht an: Staub aus dem
Stecker pusten oder einen anderen Anschluss nehmen.

## Funktempo

Hin und zurück, gemessen mit der Original-Firmware (`tools/link-speed.py`):

| Weg | Dauer | Verlustfrei |
|---|---|---|
| Kabel | Median 3 ms | mindestens 300 Pakete/s |
| Dongle | Median 32 ms, 95 % unter 120 ms | 50 Pakete/s; ab 100 Pakete/s gehen Antworten verloren |

Live-Bilder mit der eigenen Firmware über den Dongle (16-Farben-Format, alle 82 Tasten): bis
30 Bilder pro Sekunde fehlte keine Antwort; höhere Raten sind nicht ausprobiert.

## Tests

    tests/run.sh                              # ohne Tastatur
    python3 -m unittest discover -s tests/hw  # mit Tastatur; verwirft ungespeicherte Profiländerungen
