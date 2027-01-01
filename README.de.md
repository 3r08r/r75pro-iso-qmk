# Eigene Firmware für die Royal Kludge R75 Pro ISO (Tri-Mode)

[English guide](README.md) · [Windows](docs/windows.de.md)

Die R75 Pro wird mit einer geschlossenen Fassung von QMK/VIA ausgeliefert. Diese Firmware auf Basis
des offenen QMK ersetzt sie und bringt:

- **jede Taste einzeln färbbar**, gespeichert in der Tastatur (drei Profile) oder live vom PC,
- **Snap Tap** (A/D und W/S),
- einen **Farbeditor** im Browser und das Programm `r75`, beides per Kabel **und über den 2.4G-Dongle**.

![Farbeditor](docs/editor.png)

Inoffiziell, ohne Verbindung zu Royal Kludge. Benutzung auf eigene Gefahr.

## Passt das zu deiner Tastatur?

Getestet an genau **einer** Tastatur. Vor dem Flashen muss alles davon stimmen:

- R75 Pro mit **ISO**-Layout (deutsches QWERTZ) und drei Verbindungsarten (USB, 2.4G, Bluetooth),
- `lsusb` zeigt per Kabel `342d:e485`, mit Original-Firmware unter dem Namen `R75Pro`,
- der Chip ist ein WestberryTech **WB32FQ95**.

**Nicht** für die ANSI-Version oder andere Royal-Kludge-Modelle.

## Voraussetzungen

Linux auf x86_64 (unter Windows: [docs/windows.de.md](docs/windows.de.md)). `git`, `curl`, `python3` mit `venv`, `gcc`, `make`, `cmake`, `ninja` und die
Bibliothek libusb 1.0 und `lsusb` (usbutils). `tools/build-wb32.sh` holt die libusb-Header mit `apt-get download`, erwartet
also ein Debian-basiertes System. Der Editor braucht einen Chromium-Browser (WebHID). Root braucht
man nur einmal für die udev-Regeln.

## 1. Einrichten

    git clone https://github.com/3r08r/r75pro-iso-qmk
    cd r75pro-iso-qmk
    sudo cp udev/60-r75pro.rules /etc/udev/rules.d/
    sudo udevadm control --reload && sudo udevadm trigger    # danach Tastatur neu einstecken
    tools/setup.sh          # Compiler und QMK 0.34.8 nach build/
    tools/build-wb32.sh     # die gepatchten DFU-Tools

## 2. Original-Firmware sichern (nicht überspringen)

Die Original-Firmware liegt nicht in diesem Repository. Deine eigene Kopie ist der einzige Rückweg.

Schalter auf USB (Mitte), Dongle abziehen, Kabel einstecken, dann:

    mkdir -p backup
    tools/via-backup.py backup/via-settings-stock.json    # deine Tastenbelegung und Makros
    tools/backup-firmware.sh                              # die Firmware selbst

Der zweite Befehl liest die Firmware zweimal, vergleicht und speichert
`backup/stock-firmware-e485.bin` mit Prüfsumme. Er läuft nur, solange die Tastatur noch die
Original-Firmware hat, und überschreibt nie eine Sicherung. Kopiere den Ordner an einen sicheren Ort.

> **Das ungepatchte `wb32-dfu-updater_cli` nie ausführen.** Es hebt den Leseschutz von selbst auf und
> löscht dabei den Chip. Scheitert das Lesen am Leseschutz: hier aufhören.

`backup/` wird von git ignoriert. Die Firmware des Herstellers darfst du nicht weitergeben.

## 3. Bauen und flashen

    tools/build.sh                          # → build/out/r75pro_iso.bin
    tools/flash.sh build/out/r75pro_iso.bin

Geflasht wird nur per Kabel. `flash.sh` lehnt Dateien ab, die kein vollständiges Firmware-Abbild
für diesen Chip sein können (ein kurzes braucht die `.sha256`-Datei, die `build.sh` daneben
schreibt), ersetzt die Original-Firmware nicht ohne Sicherung und fasst den Leseschutz nie an.

Die eingebaute Belegung entspricht der des Autors, inklusive **Fn+V = Umschalt+Einfg**. Willst du
deine eigene, erzeuge sie vor dem Bauen aus deiner Sicherung:

    tools/gen_keymap.py backup/via-settings-stock.json firmware/keyboards/rk/r75pro_iso/keymaps/default/keymap.c

Enthält sie einen unbekannten Tastencode, bricht es mit einer Meldung ab.

Ein Build von einem anderen Tag kann in VIA geänderte Tasten und Makros zurücksetzen. Vorher sichern mit
`tools/via-backup.py <neue Datei>.json`, danach `tools/via-restore.py <Datei>.json`. Die Farbprofile
liegen im externen Speicher und bleiben.

## Farbeditor

`editor/index.html` direkt in Chrome oder einem anderen Chromium-Browser öffnen (nicht in einer
Dateivorschau; Firefox kann kein WebHID), mit eingestecktem Dongle (Schalter auf 2.4G) oder Kabel
(Schalter auf USB), dann **Verbinden**.

- Profil 1, 2 oder 3 anklicken: Die Tastatur zeigt es und der Editor lädt seine Farben.
- Klick wählt eine Taste, Umschalt+Klick mehrere. „Auswahl färben“ und „Alles färben“ wirken sofort.
- „In Tastatur speichern“ behält den Stand auch nach dem Ausschalten.
- „Verwerfen“ holt den gespeicherten Stand zurück.
- Speichern und Verwerfen gelten für alle drei Profile zusammen.

## `r75`: Farben live vom PC

    bin/r75 set esc red                        # bis `clear` oder Neustart
    bin/r75 set f1-f4 '#00ff00' --for 10s      # nach 10 Sekunden wieder weg
    bin/r75 set w,a,s,d orange
    bin/r75 set all off
    bin/r75 clear                              # alle Live-Farben, oder: clear esc
    bin/r75 show 2                             # Profil 1, 2, 3 oder off
    bin/r75 info

Tasten heißen wie auf der deutschen Kappe in Kleinschreibung (`esc`, `f1`, `ue`, `hash`, `lshift`,
`altgr`, `pageup`, …), die ganze Liste steht in [r75/layout.json](r75/layout.json). Farben: `red green
blue yellow cyan magenta orange purple white off` oder `'#rrggbb'`.

Live-Farben liegen über dem Profil oder Effekt, werden nicht gespeichert und halten die Tastatur im
Akkubetrieb nicht wach. Schläft sie, meldet `r75` das; eine Taste drücken und wiederholen. Für
Animationen gibt es in `r75/device.py` `Keyboard.stream_frame()`.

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
| Fn+`+` / Pos1 / Bild↓ / Bild↑ / Entf | Einfg / Druck / Ende / Pause / Rollen |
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

## Dongle koppeln

Nur nötig, wenn die Tastatur den Dongle nicht mehr findet oder er den neuen Namen `R75 Pro ISO`
bekommen soll (der Name der Original-Firmware erscheint unter Linux als Zeichensalat).

1. Kabel ab, Schalter auf 2.4G.
2. Fn+P etwa 3 Sekunden halten, bis P schnell blinkt.
3. Erst jetzt den Dongle einstecken (steckt er schon: raus und wieder rein), Tastatur nah daneben.

Klappt es nicht, schläft die Tastatur nach etwa 10 Sekunden ein. Die alte Kopplung ist dann schon
gelöscht, also noch einmal versuchen. Meldet sich der Dongle am PC gar nicht an: Staub aus dem
Stecker pusten oder einen anderen Anschluss nehmen.

## VIA

usevia.app funktioniert per Kabel: [via/r75pro_iso.json](via/r75pro_iso.json) unter *Design* laden.
Über den Dongle geht VIA nicht, wie schon mit der Original-Firmware: Antworten kommen über Funk
verspätet oder doppelt, und usevia.app kommt damit nicht zurecht. Editor und `r75` prüfen und
wiederholen deshalb jeden Befehl.

## Zurück zum Original

    tools/flash.sh backup/stock-firmware-e485.bin
    tools/via-restore.py backup/via-settings-stock.json

Das Original stellt sich beim ersten Start selbst auf Werkseinstellung; die zweite Zeile holt deine
Belegung und Makros zurück. Der Dongle behält den Namen `R75 Pro ISO`, bis er neu gekoppelt wird.

## Wenn gar nichts mehr reagiert

Der Bootloader des Chips ist immer über einen Knopf erreichbar:

1. Kabel abziehen, Schalter auf USB (Mitte).
2. Knopf gedrückt halten (nichts aus Metall), Kabel einstecken, nach 2 Sekunden loslassen.
3. `lsusb` zeigt `342d:dfa0`. Jetzt `tools/flash.sh` mit deiner Sicherung oder einem neuen Build.

Der Knopf sitzt **unter der Leertaste, etwa 0,5 cm links vom Leertasten-Schalter**, unter dem
Foam-Streifen. Leertaste abziehen und den Streifen herausnehmen.

## Bekannte Grenzen

- Bluetooth stammt aus dem Treiber des Herstellers und ist mit dieser Firmware nicht getestet.
- **Akku:** Ein Farbprofil lässt seine LEDs dauerhaft leuchten. Das kostet viel mehr als die
  Reaktiv-Effekte, die bis zum Tippen dunkel sind (zum Beispiel Solid Multisplash). Im Akkubetrieb
  mit Fn+`#` zu so einem Effekt zurückgehen, mit Fn+↓ dunkler stellen oder nicht benötigte Tasten
  schwarz färben. Beim Verbinden schaltet der Editor auf ein Profil. Profile und Live-Farben sind
  höchstens so hell wie die eingebauten Effekte. Die Akkulaufzeit ist nicht gemessen.
- Speichert VIA eine Einstellung, werden auch ungespeicherte Farbprofile mit gespeichert.

## Funktempo

Hin und zurück mit der Original-Firmware (`tools/link-speed.py`):

| Weg | Dauer | Verlustfrei |
|---|---|---|
| Kabel | Median 3 ms | mindestens 300 Pakete/s |
| Dongle | Median 32 ms, 95 % unter 120 ms | 50 Pakete/s; ab 100 Pakete/s gehen Antworten verloren |

Live-Bilder mit dieser Firmware über den Dongle (16-Farben-Format, alle 82 Tasten): bis 30 Bilder
pro Sekunde fehlte keine Antwort; höhere Raten sind nicht ausprobiert.

## Weiterentwickeln

| Ordner | Inhalt |
|---|---|
| `firmware/` | Tastaturdefinition und Funktreiber; `tools/build.sh` verlinkt sie in QMK |
| `editor/` | der Web-Editor (einfache Skripte, kein Build) |
| `r75/`, `bin/` | das Kommandozeilenprogramm |
| `tools/` | Bauen, Sichern, Flashen |
| `tests/` | `tests/run.sh` läuft ohne Tastatur (Editor-Tests brauchen Node) |
| `docs/` | Rückweg, Vergleichsliste, Entwurf und Plan |

`python3 -m unittest discover -s tests/hw` testet gegen eine angeschlossene Tastatur und verwirft
ungespeicherte Profiländerungen.

## Lizenz und Herkunft

GPL-2.0-or-later, siehe [LICENSE](LICENSE). Woher die Teile stammen:
[firmware/NOTICE.md](firmware/NOTICE.md). Danke an die Autoren des QMK-Forks des Herstellers und der
Schwester-Portierung für die RK R65.
