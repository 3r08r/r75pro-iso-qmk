# Design: eigene Firmware für die Royal Kludge R75 Pro (ISO/QWERTZ)

Stand 29.12.2026 · freigegeben

## Wozu

Die Hersteller-Firmware lässt sich nicht erweitern, und für das ISO-Modell ist kein Quellcode
veröffentlicht. Du willst jede LED selbst steuern (in der Tastatur gespeichert und live vom PC)
und Snap Tap. Du nutzt die Tastatur über den 2,4-GHz-Dongle.

## Ziele

1. Eigene Firmware auf offiziellem QMK, aus dem Quellcode in diesem Ordner baubar.
2. Über Dongle und Kabel funktioniert alles Alltägliche wie heute: Tippen, Drehknopf, Akku,
   Ruhezustand, Anzeigen (Caps Lock, Verbindung), Fn-Ebene, Belegung per VIA.
3. Farbe pro Taste, in der Tastatur gespeichert, beliebige Farben, übersteht Aus- und Einschalten.
4. Live-Steuerung der LEDs vom PC, über Dongle und Kabel.
5. Snap Tap, ein- und ausschaltbar.

## Nicht-Ziele

- Vial und OpenRGB
- eigene Firmware für Funkmodul oder Dongle
- Live-Steuerung über Bluetooth
- fertige Anzeige-Programme (Benachrichtigungen, Bildschirmfarben). Version 1 liefert die
  Steuerung, auf der man so etwas aufbaut.

## Darf nicht passieren

- Die Tastatur lässt sich nicht mehr zurücksetzen.
- Der Dongle-Betrieb wird schlechter (Aussetzer, spürbare Verzögerung, deutlich kürzere
  Akkulaufzeit ohne Live-Betrieb).
- Deine Belegung geht verloren (Fn-Taste, Fn+V = Einfügen).
- Snap Tap ist an, ohne dass du es merkst.

## Randbedingungen

- Chip WB32FQ95, Tastenmatrix 6×15, rund 80 LEDs, Einstellungen auf externem Speicher.
- Funk läuft über ein eigenes Modul. Der offene Treiber dafür (`linker/wireless`, GPL)
  funktioniert beim Schwestermodell R65. Für die R75 Pro ISO habe ich keinen Test gefunden.
- ISO-Tasten und LED-Zuordnung müssen aus dem Backup ausgelesen werden. Vorlage ist der
  veröffentlichte Quellcode der R75 Pro mit US-Layout (`hangshengkeji/qmk_firmware`).
- Geflasht wird nur per Kabel. Das Backup liegt in `backup/`, Zurückspielen ist ungetestet.
- Das Standard-Flash-Tool kann den Leseschutz von selbst aufheben und dabei den Chip löschen.
  Es wird nur eine Variante benutzt, bei der das gesperrt ist.
- Befehle mit `sudo` führst du selbst aus.

## Betrachtete Wege

| Weg | Dafür | Dagegen |
|---|---|---|
| **A: QMK + VIA + eigener Editor (gewählt)** | nutzt den VIA-Kanal, der beim R65 durch den Dongle geht; volle Kontrolle | Editor und Programm schreiben wir selbst |
| B: Vial + OpenRGB | Live-Steuerung fertig | erkennt Tastaturen an der Seriennummer, die wir beim Dongle nicht setzen können |
| C: OpenRGB-Protokoll in QMK | fertige Oberfläche | fremder Patch außerhalb von QMK, Funkbetrieb offen |

## Aufbau

### Tasten
VIA wie heute. Deine aktuelle Belegung wird die neue Werkseinstellung.

### Gespeicherte Farben
Drei Profile, umschaltbar mit Fn+1, Fn+2, Fn+3. Das zuletzt gewählte bleibt nach dem
Ausschalten aktiv. Die eingebauten Lichteffekte bleiben, Helligkeit per Fn wirkt auch auf
die Profile.

### Live-Farben
Der PC setzt einzelne Tasten. Sie liegen über dem, was gerade leuchtet, und verschwinden
beim Löschen, nach einer optional mitgegebenen Dauer oder beim Neustart. Sie werden nicht
in den Speicher geschrieben. Caps-Lock-, Verbindungs- und Akkuanzeigen haben Vorrang.
Ist die Beleuchtung ausgeschaltet, bleibt sie aus. Im Akkubetrieb halten Live-Farben die
Tastatur nicht wach; schläft sie, meldet das Programm, dass sie nicht antwortet.

### Editor (eine lokale Webseite für Chrome)

```
 Profil: [1]  2   3
 ┌──────────────────────────────────────────────────┐
 │ Esc F1 F2 F3 F4 …                     (Knopf)    │
 │ ^  1  2  3  4  5  6  7  8  9  0  ß  ´  ⌫         │
 │ Tab  Q  W  E  R  T  Z  U  I  O  P  Ü  +   ⏎      │
 │ …                                                │
 └──────────────────────────────────────────────────┘
 Farbe [■ #ff8800]   [Auswahl färben]  [Alles färben]
 [In Tastatur speichern]   [Verwerfen]
```

Änderungen sieht man sofort auf der Tastatur. Gespeichert wird erst auf Knopfdruck.

### Live-Programm (Python, ohne Zusatzpakete)

```
r75 set esc red
r75 set f1-f4 '#00ff00' --for 10s
r75 clear
```

Auch als Python-Modul importierbar, damit eigene Skripte es nutzen können.

### Snap Tap
Bei A/D und W/S zählt die zuletzt gedrückte Taste. Lässt du sie los, gilt wieder die noch
gehaltene. Ein- und ausschalten mit Fn+G, eine LED zeigt den Zustand. Nach jedem
Einschalten ist es aus.

## Reihenfolge (Risiko zuerst)

1. Einen Weg in den Bootloader finden, der ohne funktionierende Firmware geht (Reset-Knopf
   an der Platine), und das Backup einmal zurückspielen. Vorher wird nichts anderes geflasht.
2. Eigene Firmware mit dem heutigen Funktionsumfang: erst Kabel, dann Dongle.
3. Snap Tap.
4. Farbprofile und Live-Farben in der Firmware.
5. Editor und Live-Programm.

## Fertig ist es, wenn

- über den Dongle Tippen, Drehknopf, Anzeigen, Akku und Ruhezustand wie gewohnt laufen,
- eine im Editor gespeicherte Farbe Aus- und Einschalten übersteht,
- `r75 set …` über den Dongle eine Taste umfärbt,
- Snap Tap sich in einem Tastentest richtig verhält und abschaltbar ist,
- sich die Original-Firmware zurückspielen lässt.

## Meine Festlegungen (bitte prüfen)

1. Die heutige Farbaufnahme an der Tastatur (Fn+Rücktaste, 7 feste Farben) entfällt, der
   Editor ersetzt sie.
2. Drei Profile auf Fn+1/2/3.
3. Live-Farben halten im Akkubetrieb die Tastatur nicht wach.
4. Snap Tap: nur A/D und W/S, Fn+G, nach dem Einschalten aus.
5. Tippen über Bluetooth bleibt erhalten, wird aber nur kurz getestet.
6. Testfunktionen des Herstellers entfallen.
7. Der Quellcode kommt in ein lokales Git-Repository in diesem Ordner, mit Commits.
   `backup/` bleibt draußen. Veröffentlicht wird nichts.

## Funktempo (gemessen mit der Original-Firmware, `tools/link-speed.py`)

| Weg | Hin und zurück | Verlustfrei |
|---|---|---|
| Kabel | Median 3 ms | mindestens 300 Pakete/s |
| Dongle | Median 32 ms, 95 % unter 120 ms | 50 Pakete/s; ab 100 Pakete/s gehen Antworten verloren |

Gemessen ist der Hin- und Rückweg. Ob nur in eine Richtung mehr geht, ist offen.

Folgen für die Live-Steuerung:

- Einzelne Tasten und Anzeigen ändern sich praktisch sofort.
- Ein volles Bild in beliebigen Farben braucht etwa 10 Pakete, also rund 5 Bilder pro Sekunde.
- Für Animationen gibt es zusätzlich ein Palettenformat (16 Farben, 2 Pakete je Bild,
  rechnerisch rund 25 Bilder pro Sekunde).
- Pakete können verloren gehen. Befehle setzen deshalb immer absolute Werte, und das
  Programm wiederholt, was nicht bestätigt wurde.

## Dem Umsetzer überlassen

Protokoll im VIA-Kanal, Dateiaufbau, QMK-Version, Werkzeuge ohne Root, Auslesen der
LED-Zuordnung aus dem Backup, Tests.
