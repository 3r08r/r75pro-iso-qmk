# R75 Pro Firmware Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eigene QMK-Firmware für die R75 Pro ISO mit gespeicherten und live steuerbaren Farben pro Taste, Snap Tap, Web-Editor und `r75`-Programm, über Dongle und Kabel.

**Architecture:** Basis ist der Hersteller-Quellcode der R75 Pro (US), auf QMK 0.34.8 portiert und mit ISO-Daten aus dem Backup versehen. Eigene Logik liegt in zwei reinen C-Modulen (`lights`, `snaptap`), die ohne QMK am PC testbar sind. PC-Programm und Editor sprechen ein kleines Protokoll im VIA-Kanal 0.

**Tech Stack:** QMK 0.34.8 (C, ChibiOS, WB32FQ95), xPack arm-none-eabi-gcc 14.2.1-1.1, Python 3 (nur Standardbibliothek), HTML/JS mit WebHID, Tests mit gcc, `unittest`, `node --test`.

**Spec:** `docs/superpowers/specs/2026-12-29-r75pro-firmware-design.md`

## Global Constraints

- Dongle und Kabel: Tippen, Drehknopf, Akku, Ruhezustand, Anzeigen (Caps Lock, Verbindung), Fn-Ebene und VIA wie mit der Original-Firmware.
- Drei Farbprofile auf Fn+1/2/3, das zuletzt gewählte bleibt nach dem Ausschalten aktiv, Helligkeit per Fn wirkt auf Profile und Live-Farben.
- Live-Farben: nie gespeichert; Caps-Lock-, Verbindungs- und Akkuanzeigen haben Vorrang; Beleuchtung aus bleibt aus; halten im Akkubetrieb nicht wach.
- Snap Tap: A/D und W/S, Fn+G, Zustand per LED sichtbar, nach jedem Einschalten aus (auch nach Tiefschlaf und Moduswechsel).
- Protokollbefehle setzen absolute Werte; das Programm wiederholt, was nicht bestätigt wurde.
- Geflasht wird nur per Kabel und nur mit den gepatchten Tools. Das ungepatchte `wb32-dfu-updater_cli` wird nie ausgeführt.
- `backup/` wird nie committet, nichts wird veröffentlicht. GPL-Kopfzeilen übernommener Dateien bleiben.
- `sudo` gibt es in der Agenten-Umgebung nicht; solche Befehle führt der Nutzer aus.

## Review Focus

1. Dongle verliert oder verspätet Antworten: Das Programm wiederholt und hält eine alte Antwort nicht für die neue (Task 8).
2. Snap Tap wird umgeschaltet oder der Modus gewechselt, während A/D gehalten werden: keine hängende Taste (Task 5).
3. Ungültige Pakete (LED ≥ 82, zu großer Zähler, Profil 3): Ablehnung, kein Speicherzugriff daneben (Task 6).
4. Falsche oder abgeschnittene Datei beim Flashen: Abbruch vor dem Bootloader (Task 1).
5. Live-Dauer über den Überlauf des 32-Bit-Zählers: läuft trotzdem richtig ab (Task 6).

## Gesicherte Fakten (aus Backup und Gerät)

| Was | Wert |
|---|---|
| USB | `342d:e485`, Bootloader `342d:dfa0`, Raw-HID Usage Page `0xFF60` |
| Matrix 6×15, ROW2COL | Spalten `C0 C1 C2 C3 A6 B10 B11 B12 B13 B14 A10 C6 C7 C8 C9`, Zeilen `A0 A1 A2 A3 A4 C13` |
| LED-Tabelle im Backup | Offset `0x10C60`: `matrix_co[6][15]`, 82 Punkte (x,y), 82 Flags (alle 4) |
| Drehknopf | Drücken = Matrix (2,13), ohne LED; Pins B6/B7 |
| Modusschalter | BT `C14`, 2.4G `C15` |
| Anzeige-LEDs | Caps `C4`, Win `B9`, Laden `B8` |
| Bootloader-Sprung | Original-Firmware: VIA-Befehl `0x0B` (getestet) |
| Funktempo Dongle | Median 32 ms, 95 % < 120 ms, 50 Pakete/s verlustfrei |

Quellen zum Kopieren (flach klonen nach `build/refs/`):
- `https://github.com/hangshengkeji/qmk_firmware` (master, Commit 3164abd): `keyboards/rk/r75_pro`
- `https://github.com/nnoally/rk-r65-trimode-qmk`: `keyboards/linker/wireless` und als Vorlage für die QMK-0.34-Anpassungen `keyboards/rk/r65_trimode`

## Dateistruktur

```
firmware/keyboards/rk/r75pro_iso/   Tastatur: keyboard.json, config.h, mcuconf.h, halconf.h,
                                    post_rules.mk, r75pro_iso.c, rgb_matrix_kb.inc, wls/,
                                    lights.[ch], snaptap.[ch], keymaps/default/keymap.c
firmware/keyboards/linker/wireless/ Funktreiber (unverändert aus nnoally)
r75/                                protocol.py, device.py, keys.py, cli.py, layout.json
bin/r75                             Startskript
editor/                             index.html, editor.js, protocol.js, layout.js
via/r75pro_iso.json                 VIA-Definition für die eigene Firmware
tools/                              setup.sh, build.sh, build-wb32.sh, flash.sh, bootloader.py,
                                    check_image.py, extract_ledmap.py, gen_keymap.py, gen_layout.py
tests/                              run.sh, host/*.c, py/*.py, js/*.js, hw/*.py, vectors.json
```

---

### Task 1: Flash- und Rückweg beweisen

**Files:**
- Create: `.gitignore`, `tools/build-wb32.sh`, `tools/check_image.py`, `tools/bootloader.py`, `tools/flash.sh`, `tests/py/test_check_image.py`

**Interfaces:**
- Produces: `check_image.check(data: bytes) -> None` (wirft `ValueError`); `tools/flash.sh <datei.bin>`; `tools/bootloader.py` (schickt `0x0B`); `tools/wb32-flash/wb32-flash`, `tools/wb32-readonly/wb32-readonly`.

- [ ] **Step 1: Git anlegen.** `git init`; `.gitignore`: `backup/`, `build/`, `tools/wvkbd/`, `tools/wb32-readonly/wb32-readonly`, `tools/wb32-flash/wb32-flash`, `.remember/`, `__pycache__/`. Spec, Plan und vorhandene `tools/*.py` committen.
- [ ] **Step 2: Test schreiben** `tests/py/test_check_image.py`:

```python
def vec(sp=0x20000400, reset=0x080001B9, size=1024):
    return (struct.pack('<II', sp, reset) + bytes(size))[:size]
def test_accepts_valid(self):        check(vec()); check(vec(size=262144))
def test_rejects_too_big(self):      self.assertRaises(ValueError, check, vec(size=262145))
def test_rejects_truncated(self):    self.assertRaises(ValueError, check, b'\x00' * 4)
def test_rejects_bad_stack(self):    self.assertRaises(ValueError, check, vec(sp=0x12345678))
def test_rejects_bad_reset(self):    self.assertRaises(ValueError, check, vec(reset=0x20000001))
def test_rejects_arm_bit_clear(self):self.assertRaises(ValueError, check, vec(reset=0x080001B8))
```

- [ ] **Step 3: Test laufen lassen.** `python3 -m unittest discover -s tests/py` → FAIL (Modul fehlt).
- [ ] **Step 4: `check_image.py` implementieren.** Regeln: 8 ≤ Länge ≤ 262144; Stack in `0x20000000..0x20009000`; Reset-Vektor in `0x08000000..0x0803FFFF` und ungerade. Als Skript: Pfad prüfen, Exit 1 mit Meldung. Test → PASS.
- [ ] **Step 5: `build-wb32.sh`.** Klont `WestberryTech/wb32-dfu-updater` auf `656f6a5`, holt `libusb-1.0-0-dev` per `apt-get download` nach `build/libusb/`, baut zwei Varianten: `wb32-readonly` (Patch `tools/wb32-readonly/readonly.patch`) und `wb32-flash` (nur `fn_unread_protection` bricht sofort mit `errx(..., "UNPROTECT BLOCKED")` ab). Prüfung mit `strings … | grep -c`: flash hat `1`× `UNPROTECT BLOCKED`, readonly `3`× `READ-ONLY BUILD`.
- [ ] **Step 6: `bootloader.py` und `flash.sh`.** Ablauf `flash.sh`: `check_image.py` → falls kein `342d:dfa0`, `bootloader.py` → bis 10 s auf `dfa0` warten → Schreibrecht prüfen → `wb32-flash -s 0x08000000 -D <datei> </dev/null` → `wb32-flash -R` → bis 15 s auf `e485` warten. Jeder Fehler: Meldung und Exit ≠ 0; nach einem Fehler beim Schreiben **kein** Reset.
- [ ] **Step 7: Hardware-Knopf finden (Nutzer).** Nutzer sucht den Reset-Knopf (zuerst Kappe der Leertaste abziehen, sonst Gehäuse öffnen) und steckt das Kabel bei gedrücktem Knopf ein. Erwartet: `lsusb` zeigt `342d:dfa0`; danach `wb32-readonly -R`. **Wird kein Weg gefunden: stoppen und den Nutzer fragen, ob trotzdem weitergemacht wird.** Ergebnis in `docs/recovery.md` notieren.
- [ ] **Step 8: Original zurückspielen.** `tools/flash.sh backup/stock-firmware-e485.bin`. Danach `bootloader.py`, `wb32-readonly -U build/readback.bin -Z 262144 -s 0x08000000 </dev/null`, `cmp build/readback.bin backup/stock-firmware-e485.bin` → keine Ausgabe. `wb32-readonly -R`; Tippen funktioniert.
- [ ] **Step 9: Commit** `tools: verified flash and restore path`

---

### Task 2: ISO-Daten aus Backup und VIA-Sicherung

**Files:**
- Create: `tools/extract_ledmap.py`, `tools/gen_keymap.py`, `tests/py/test_extract_ledmap.py`, `tests/py/test_gen_keymap.py`

**Interfaces:**
- Produces: `find_led_table(data: bytes) -> list[dict]` mit `{"matrix":[r,c],"x":int,"y":int,"flags":int}` in LED-Reihenfolge; `generate(via_json: dict) -> str` (Inhalt von `keymap.c`); Custom-Keycodes in dieser Reihenfolge: `KC_BT1, KC_BT2, KC_BT3, KC_2G4, KC_USB, HS_BATQ, PROF_1, PROF_2, PROF_3, SNAP_TOG`.

- [ ] **Step 1: Tests schreiben.** LED-Tabelle (überspringen, wenn `backup/` fehlt):

```python
leds = find_led_table(open('backup/stock-firmware-e485.bin','rb').read())
self.assertEqual(len(leds), 82)
self.assertEqual(leds[0],  {"matrix":[5,9],  "x":144, "y":64, "flags":4})
self.assertEqual(leds[22], {"matrix":[0,0],  "x":0,   "y":0,  "flags":4})
self.assertEqual(leds[37], {"matrix":[3,13], "x":208, "y":26, "flags":4})
self.assertEqual(leds[81], {"matrix":[5,5],  "x":80,  "y":64, "flags":4})
self.assertNotIn([2,13], [l["matrix"] for l in leds])
self.assertRaises(ValueError, find_led_table, bytes(4096))
```

Keymap (mit `backup/via-settings-before-dump.json`):

```python
m = translate(via_json)            # list[5][6][15] of str
self.assertEqual(m[0][5][10], "MO(1)")
self.assertEqual(m[1][4][5],  "LSFT(KC_INS)")
self.assertEqual(m[1][3][5],  "SNAP_TOG"); self.assertEqual(m[3][3][5], "SNAP_TOG")
self.assertEqual(m[1][1][1],  "PROF_1");   self.assertEqual(m[1][1][13], "KC_TRNS")
self.assertEqual(m[1][2][10], "KC_2G4");   self.assertEqual(m[4][0][0],  "QK_BOOT")
# unbekannter Code > 0xFF
self.assertRaises(ValueError, translate, with_code(via_json, 0, 0, 0, 0x7EAB))
```

- [ ] **Step 2: Tests laufen lassen** → FAIL.
- [ ] **Step 3: Implementieren.** `find_led_table` sucht den 90-Byte-Block, dessen Werte ≠ `0xFF` genau `0..n-1` sind (70 ≤ n ≤ 90) mit folgenden Punkten x ≤ 224, y ≤ 64; nicht genau ein Treffer → `ValueError`. Übersetzungstabelle: `≤0xFF` als Hex-Literal (`0x0001` → `KC_TRNS`, `0` → `KC_NO`); `0249` `LSFT(KC_INS)`; `5200` `TO(0)`; `5202` `TO(2)`; `5221/5223/5224` `MO(1/3/4)`; `700B` `GU_TOGG`; `7013` `NK_TOGG`; `7821` `RM_NEXT`; `7823` `RM_HUEU`; `7827` `RM_VALU`; `7828` `RM_VALD`; `7829` `RM_SPDU`; `782A` `RM_SPDD`; `7C00` `QK_BOOT`; `7C03` `EE_CLR`; `7E00/01/02` `KC_BT1/2/3`; `7E05` `KC_2G4`; `7E07` `HS_BATQ`; `7E4A/4B/4C` `PROF_1/2/3`; `7E53/54/55` `KC_TRNS`. Zusätzlich `SNAP_TOG` auf Ebene 1 und 3 bei (3,5). Drehregler aller Ebenen: `{ENCODER_CCW_CW(0x00AA, 0x00A9)}` mit den Werten aus der Sicherung in deren Reihenfolge.
- [ ] **Step 4: Tests** → PASS.
- [ ] **Step 5: Commit** `tools: extract ISO LED map and default keymap`

---

### Task 3: Werkzeuge und portierte Firmware, die baut

**Files:**
- Create: `tools/setup.sh`, `tools/build.sh`, alle Dateien unter `firmware/keyboards/`, `firmware/NOTICE.md`, `via/r75pro_iso.json`

**Interfaces:**
- Consumes: Task 2.
- Produces: `tools/build.sh` → `build/out/r75pro_iso.bin`; Tastatur `rk/r75pro_iso`; `LAYOUT` mit 83 Tasten in der Reihenfolge Zeile 0 (15), Knopf (2,13), Zeile 1 (15), Zeile 2 ((2,0..12),(2,14)), Zeile 3 (15), Zeile 4 ((4,0..13)), Zeile 5 ((5,0,1,2,5,9,10,12,13,14)).

- [ ] **Step 1: `setup.sh`.** Lädt xPack `v14.2.1-1.1` (`xpack-arm-none-eabi-gcc-14.2.1-1.1-linux-x64.tar.gz`, Prüfsumme aus der `.sha`-Datei des Releases) nach `build/toolchain/`; klont QMK Tag `0.34.8` flach nach `build/qmk_firmware` mit Submodulen `lib/chibios lib/chibios-contrib lib/printf`; legt `build/venv` mit `qmk` und `requirements.txt` an. Prüfung: `build/toolchain/*/bin/arm-none-eabi-gcc --version` → `14.2.1`.
- [ ] **Step 2: Quellen übernehmen.** `r75_pro` nach `rk/r75pro_iso` ohne `rgb_record/`, `releases/`, US-Keymap, VIA-JSON; `linker/wireless` von nnoally.
- [ ] **Step 3: ISO-Daten einsetzen.** `keyboard.json`: Name `R75 Pro ISO`, `vid 0x342D`, `pid 0xE485`, `bootmagic.matrix [0,0]`, Matrix-Pins wie oben, `rgb_matrix.layout` aus `find_led_table`, `LAYOUT` mit ISO-Geometrie (Zeile 1: 13×1u, Rücktaste 2u, 1u; Zeile 2: Tab 1.5u, 12×1u, 1u; Zeile 3: Caps 1.75u, 12×1u, ISO-Enter 1.25u×2 ab Zeile 2, 1u; Zeile 4: 1.25u, 11×1u, RShift 1.75u, Hoch; Zeile 5 wie im Hersteller-Layout; Knopf rechts oben). `keymap.c` mit `gen_keymap.py` erzeugen.
- [ ] **Step 4: Auf QMK 0.34.8 anpassen**, je Punkt nach dem Vorbild in `r65_trimode`: `gpio_*`, `RM_*`, neue eeconfig-API, `usb_device_state_set_protocol()`, Raw-HID über Funk (`md_raw.c`), Dongle-Namen für Modul < v48, USB-Neustart beim Zurückschalten, VIA-Befehl `0x0B` in `via_command_kb` (Antwort senden, dann `bootloader_jump()`). Farbaufnahme (`rgbrec_*`, `RP_*`) und Testtasten entfernen; `confinfo` bleibt.
- [ ] **Step 5: `build.sh`** verlinkt `firmware/keyboards/{rk/r75pro_iso,linker/wireless}` in den QMK-Baum, baut `rk/r75pro_iso:default`, kopiert die `.bin`.
- [ ] **Step 6: Bauen.** `tools/build.sh` → Exit 0, keine Warnungen aus `firmware/`, `python3 tools/check_image.py build/out/r75pro_iso.bin` → Exit 0.
- [ ] **Step 7: VIA-Definition** `via/r75pro_iso.json`: `vendorId 0x342D`, `productId 0xE485`, Matrix 6×15, Layout wie `keyboard.json`, `customKeycodes` in der Reihenfolge aus Task 2, Beleuchtungsmenü `qmk_rgb_matrix` und Ruhezeit (Kanal 0, ID 1) wie in `rk852us_3m.json`.
- [ ] **Step 8: Commit** `firmware: R75 Pro ISO port on QMK 0.34.8`

---

### Task 4: Eigene Firmware auf die Tastatur, Funktionsvergleich

**Files:**
- Create: `docs/parity-checklist.md`, `tests/hw/test_via.py`, `tools/via-restore.py`
- Modify: `firmware/keyboards/rk/r75pro_iso/*` (nur Fehlerkorrekturen)

**Interfaces:**
- Consumes: `tools/flash.sh`, `build/out/r75pro_iso.bin`.
- Produces: alltagstaugliche Firmware als Basis für Task 5–9.

- [ ] **Step 1: Checkliste schreiben** (je Zeile Kabel und Dongle): alle 82 Tasten im Tastentest; Knopf: rechts lauter, links leiser, Drücken = Druck; Caps-LED; Schalter USB/2.4G/BT; Fn+P halten koppelt den Dongle; Fn+Q/W/E Bluetooth; Fn+Enter Akkustand; Lade-LED; Fn+Pfeile Helligkeit/Tempo; Fn+Leertaste halten setzt zurück; Fn+S/Fn+A Mac/Win; Fn+V fügt ein; Ruhezustand nach den gleichen Zeiten wie vorher und Aufwachen per Taste und Knopf; VIA liest und ändert eine Taste.
- [ ] **Step 2: `test_via.py`** (überspringt ohne Gerät): VIA-Protokollversion = `0x000C`, Ebenenzahl 5, Ebene 0 (5,10) = `0x5221`, Ebene 1 (4,5) = `0x0249`.
- [ ] **Step 3: Flashen** (Kabel, Nutzer am Platz). Vorher `python3 tools/via-backup.py backup/via-settings-preflash.json`; weicht die Belegung von der in Task 2 benutzten ab, `keymap.c` daraus neu erzeugen und bauen. `tools/via-restore.py <json>` (schreibt jede Taste per VIA `05` und liest sie zurück) ist der Rückweg für die Belegung nach einem Zurückspielen des Originals. Dann `tools/flash.sh build/out/r75pro_iso.bin` → `e485` erscheint. In usevia.app `via/r75pro_iso.json` laden.
- [ ] **Step 4: Rückweg prüfen:** `python3 tools/bootloader.py` → `dfa0`; `wb32-readonly -R` → `e485`. Schlägt das fehl: mit dem Knopf aus Task 1 das Backup zurückspielen.
- [ ] **Step 5: `test_via.py` und Checkliste per Kabel**, dann mit dem Nutzer per Dongle. Drehrichtung falsch → Encoder-Pins tauschen. Jede Abweichung beheben, neu flashen, Zeile wiederholen. Akku-Verbrauch: Nutzer beobachtet ihn über mehrere Tage, offene Zeile in der Checkliste.
- [ ] **Step 6: Commit** `firmware: parity verified on cable and dongle`

---

### Task 5: Snap Tap

**Files:**
- Create: `firmware/keyboards/rk/r75pro_iso/snaptap.h`, `snaptap.c`, `tests/host/test_snaptap.c`, `tests/run.sh`
- Modify: `r75pro_iso.c`, `post_rules.mk` (`SRC += snaptap.c`)

**Interfaces:**
- Produces:

```c
typedef struct { void (*press)(uint8_t kc); void (*release)(uint8_t kc); } snaptap_io_t;
void snaptap_init(const snaptap_io_t *io);
bool snaptap_process(uint16_t keycode, bool pressed); // false = Modul hat die Taste erledigt
void snaptap_set(bool on);
bool snaptap_enabled(void);
void snaptap_reset(void);                              // aus, nichts gehalten
```

- [ ] **Step 1: Tests schreiben** (Fake-`io` protokolliert `+A`, `-A`; `KC_A=0x04, KC_D=0x07, KC_W=0x1A, KC_S=0x16`):

| Test | Ablauf | Erwartet |
|---|---|---|
| `off_passes` | A runter, D runter | beide `true`, Log leer |
| `last_wins` | an; A↓ D↓ D↑ A↑ | `+A -A +D -D +A -A` |
| `old_release_silent` | an; A↓ D↓ A↑ D↑ | `+A -A +D -D` |
| `pairs_independent` | an; A↓ W↓ | `+A +W` |
| `other_keys` | an; E↓ | `true` |
| `enable_while_both_held` | aus; A↓ D↓; `set(true)` | `-A` |
| `disable_restores` | an; A↓ D↓; `set(false)` | endet mit `+A`, danach A↑ → `true` |
| `reset_clears` | an; A↓; `reset()` | `enabled()==false`; D↓ → `true` |
| `modded_ignored` | an; `0x0204` (Shift+A)↓ | `true`, Log leer |

- [ ] **Step 2: `tests/run.sh`** baut jede `tests/host/test_*.c` mit `gcc -Wall -Wextra -Werror` samt zugehörigem Modul, dann `unittest` und `node --test tests/js/` (fehlende Ordner überspringen). Laufen lassen → FAIL.
- [ ] **Step 3: `snaptap.c` implementieren**; gehaltene Tasten auch im ausgeschalteten Zustand mitführen, inklusive Reihenfolge je Paar. → PASS.
- [ ] **Step 4: Einbauen.** `io` = `register_code`/`unregister_code`; `SNAP_TOG` in `process_record_kb`; `snaptap_reset()` in `keyboard_post_init_kb`, `lpwr_wakeup_hook`, `wireless_devs_change_kb`. Anzeige in `rgb_matrix_indicators_advanced_kb`: an → W, A, S, D rot; ist die RGB-Matrix aus, stattdessen Win-LED `B9` an (in `housekeeping_task_kb`, ohne die Win-Sperren-Anzeige zu überschreiben, wenn Snap Tap aus ist).
- [ ] **Step 5: Bauen, flashen, mit Nutzer prüfen:** Tastentest zeigt „zuletzt gedrückt gewinnt"; Fn+G schaltet; Anzeige mit Licht an und aus sichtbar (B9 unsichtbar → Nutzer fragen, welche Anzeige stattdessen); Moduswechsel schaltet aus.
- [ ] **Step 6: Commit** `firmware: snap tap on Fn+G`

---

### Task 6: Farblogik `lights` (ohne QMK)

**Files:**
- Create: `firmware/keyboards/rk/r75pro_iso/lights.h`, `lights.c`, `tests/host/test_lights.c`

**Interfaces:**
- Produces:

```c
#define LIGHTS_LEDS 82
#define LIGHTS_PROFILES 3
#define LIGHTS_NONE 0xFF
typedef struct { uint8_t r, g, b; } lights_rgb_t;
typedef struct { uint8_t active; lights_rgb_t p[LIGHTS_PROFILES][LIGHTS_LEDS]; } lights_saved_t; // 739 B
typedef struct {
    void (*load)(lights_saved_t *out);
    void (*store_active)(uint8_t active);
    void (*store_profiles)(const lights_saved_t *s);
} lights_storage_t;
void         lights_init(const lights_storage_t *storage);
bool         lights_is_packet(const uint8_t *data);                      // cmd 07/08/09, Kanal 0, bei 07/08 ID 0x40..0x48
void         lights_handle(uint8_t *data, uint32_t now_ms, bool snaptap); // macht data zur Antwort
void         lights_show(uint8_t profile);                               // 0..2 oder LIGHTS_NONE, speichert sofort
uint8_t      lights_active(void);
lights_rgb_t lights_profile_color(uint8_t led);                          // aktives Profil, sonst schwarz
bool         lights_live_color(uint8_t led, uint32_t now_ms, lights_rgb_t *out);
lights_rgb_t lights_scale(lights_rgb_t c, uint8_t val, uint8_t max);
```

**Protokoll** (32 Byte; `[cmd, 0x00, id, Nutzdaten…]`; cmd `07` setzen, `08` lesen, `09` speichern; Antwort = Echo, bei Ablehnung `data[0]=0xFF` und keine Änderung):

| ID | Name | Nutzdaten ab Byte 3 | Grenzen |
|---|---|---|---|
| `40` | INFO (08) | Antwort: Version 1, 82, 3, aktiv, snaptap | |
| `41` | PROFILE (07/08) | Profil, Start, Anzahl, Anzahl×RGB | Anzahl 1..8, Start+Anzahl ≤ 82 |
| `42` | SHOW (07) | Profil oder `FF` | |
| `43` | REVERT (07) | – | |
| – | SAVE (09) | – | speichert die Profile |
| `44` | LIVE_RANGE (07) | Dauer lo, hi, Start, Anzahl, Anzahl×RGB | Anzahl 1..8 |
| `45` | LIVE_KEYS (07) | Dauer lo, hi, Anzahl, Anzahl×(LED,R,G,B) | Anzahl 1..6 |
| `46` | LIVE_CLEAR (07) | Anzahl, LEDs; 0 = alle | Anzahl ≤ 28 |
| `47` | PALETTE (07) | erster Index, Anzahl, Anzahl×RGB | Index+Anzahl ≤ 15, Anzahl 1..9 |
| `48` | FRAME (07) | Start, Anzahl, Nibbles (hohes zuerst) | Anzahl 1..54, Start+Anzahl ≤ 82; `0xF` = Taste freigeben |

Dauer in 100 ms, 0 = bis zum Löschen.

- [ ] **Step 1: Tests schreiben** (Fake-Speicher zählt Aufrufe):
  - `info`: `08 00 40` → `08 00 40 01 52 03 FF 00`.
  - `profile_roundtrip`: `07 00 41 01 00 01 FF 80 00`, `lights_show(1)` → `lights_profile_color(0)` = (255,128,0); `08 00 41 01 00 01` liefert dieselben drei Bytes; `store_profiles` 0-mal.
  - `save_and_revert`: nach Änderung `09 00` → 1× `store_profiles`; erneut ändern, `07 00 43` → gespeicherter Stand zurück.
  - `show_persists`: `07 00 42 02` → `store_active(2)`; `07 00 42 FF` → `store_active(0xFF)`.
  - `rejects`: Profil 3; Start 80 Anzahl 8; Anzahl 0; Anzahl 9; LIVE_KEYS LED 82; LIVE_CLEAR LED 200; FRAME Start 60 Anzahl 30; PALETTE Index 14 Anzahl 2; SHOW 3 → jeweils `data[0]==0xFF`, Zustand unverändert.
  - `live_duration`: `07 00 45 64 00 01 00 0A 14 1E` bei `now=1000` → sichtbar bei 10999, weg bei 11000.
  - `live_wrap`: derselbe Befehl bei `now=0xFFFFFF00` → sichtbar bei `0x00000100`, weg bei `0xFFFFFF00+10000` (mod 2³²).
  - `live_clear`: Dauer 0 bleibt bei `now+10^9`; `07 00 46 00` entfernt alle.
  - `frame_palette`: `07 00 47 00 01 FF 00 00`, `07 00 48 00 02 0F` → LED 0 rot, LED 1 nicht gesetzt.
  - `scale`: `lights_scale((200,100,0), 100, 200)` = (100,50,0); `val=0` → schwarz.
  - `not_ours`: `lights_is_packet` ist `false` für `01 …`, `07 03 01`, `07 00 05`; `true` für `09 00`.
  - `defaults`: liefert `load` alles weiß, zeigt jedes Profil weiß.
- [ ] **Step 2: `tests/run.sh`** → FAIL.
- [ ] **Step 3: Implementieren.** Live-Zustand je LED: Farbe, gesetzt-Flag, Ablaufzeit; Ablaufvergleich mit `(int32_t)(now - ende) >= 0`. → PASS.
- [ ] **Step 4: Commit** `firmware: per-key lighting core and protocol`

---

### Task 7: Farben in die Firmware einbauen

**Files:**
- Create: `firmware/keyboards/rk/r75pro_iso/rgb_matrix_kb.inc`, `tests/hw/test_lights_hw.py`
- Modify: `r75pro_iso.c`, `wls/wls.c`, `config.h`, `post_rules.mk`

**Interfaces:**
- Consumes: Task 6.
- Produces: Effekt `RGB_MATRIX_CUSTOM_PROFILE`; Tasten `PROF_1..3`; Protokoll am Gerät.

- [ ] **Step 1: Hardware-Test schreiben** (überspringt ohne Gerät, rohe Pakete, Antwort-Timeout 0,3 s, 3 Versuche): INFO meldet 82/3; Profil 2 LED 0..7 schreiben und lesen; REVERT stellt den alten Stand her; Profil-Index 3 → `0xFF`; VIA-Version weiterhin `0x000C`.
- [ ] **Step 2: Ausführen** → FAIL (`0xFF`).
- [ ] **Step 3: Speicher.** `EECONFIG_KB_DATA_SIZE` = 4 (`confinfo`) + 739; alle bisherigen `eeconfig_*_kb`-Zugriffe auf den Datablock umstellen. Ungültiger Block: alle Profile weiß, `active = LIGHTS_NONE`.
- [ ] **Step 4: VIA.** `via_custom_value_command_kb`: bei `lights_is_packet` → `lights_handle`; `id_sleep_timeout` des Herstellers bleibt. In `via_command_kb` für unsere Pakete `hs_rgb_blink_set_timer` **nicht** aufrufen.
- [ ] **Step 5: Anzeige.** Effekt `PROFILE` malt `lights_scale(lights_profile_color(i), val, RGB_MATRIX_MAXIMUM_BRIGHTNESS)`. `PROF_n`: `lights_show(n-1)` und Effekt wählen. SHOW per Protokoll wählt/verlässt den Effekt ebenso (bei `FF` zurück zum vorigen Effekt). Wechselt der Effekt per `RM_NEXT` → `lights_show(LIGHTS_NONE)`. Reihenfolge in `rgb_matrix_indicators_advanced_kb`: Live → Snap Tap → Hersteller-Anzeigen (Caps, Verbindung, Akku).
- [ ] **Step 6: Bauen, flashen**, `test_lights_hw.py` per Kabel und Dongle → PASS. VIA-Makrospeicher ≥ 1500 Byte (`python3 tools/via-backup.py build/check.json`).
- [ ] **Step 7: Mit Nutzer prüfen:** Profil speichern, Modus aus/an bzw. Reset → bleibt; Helligkeit wirkt; Caps-Anzeige über Live-Farbe; Licht aus bleibt aus; im Akkubetrieb schläft die Tastatur trotz laufender Live-Befehle zur gewohnten Zeit ein.
- [ ] **Step 8: Commit** `firmware: profiles and live colours`

---

### Task 8: Programm `r75`

**Files:**
- Create: `r75/__init__.py`, `protocol.py`, `device.py`, `keys.py`, `cli.py`, `layout.json`, `bin/r75`, `tools/gen_layout.py`, `tests/vectors.json`, `tests/py/test_protocol.py`, `test_device.py`, `test_cli.py`

**Interfaces:**
- Consumes: Protokoll aus Task 6, `keyboard.json`.
- Produces:

```python
# protocol.py — jede Funktion liefert 32-Byte-Pakete
info_request() -> bytes; parse_info(reply) -> Info(version, led_count, profile_count, active_profile: int|None, snaptap: bool)
profile_get(p, start, count) -> bytes; profile_set(p, colors: list[RGB], start=0) -> list[bytes]
show(p: int|None) -> bytes; revert() -> bytes; save() -> bytes
live_keys(colors: dict[int, RGB], duration_s: float = 0) -> list[bytes]
live_clear(leds: list[int]|None = None) -> list[bytes]
palette(colors: list[RGB]) -> list[bytes]; frame(indices: list[int], start=0) -> list[bytes]
# device.py
class Keyboard:  # Keyboard(transport=None, timeout=0.3, retries=3)
    info(); set(keys: str, color: str, duration: float = 0); clear(keys: str|None = None)
    stream_frame(colors: list[RGB|None]); profile_read(p) -> list[RGB]; profile_write(p, colors); show(p); save(); revert()
class NotResponding(Exception); class Rejected(Exception)
```

`layout.json`: je Taste `{name, led, x, y, w, h}` aus `keyboard.json`. Namen: `esc f1..f12 del end knob caret 1..9 0 ss acute backspace home tab q w e r t z u i o p ue plus pageup caps a s d f g h j k l oe ae hash enter pagedown lshift less y x c v b n m comma period minus rshift up lctrl lwin lalt space altgr fn left down right`; Aliasse `ß ü ö ä`. `knob` hat `led: null`.

- [ ] **Step 1: `vectors.json`** mit Name/Argumente/erwartetem Hex für: INFO, SHOW 2, SHOW null, SAVE, `profile_set(0,[(255,0,0)])`, `live_keys({22:(255,0,0)}, 10)` → `07 00 45 64 00 01 16 ff 00 00` + Nullen.
- [ ] **Step 2: Tests schreiben.**
  - `test_protocol`: alle Vektoren; 82 Profilfarben → 11 Pakete; 82 Frame-Indizes → 2 Pakete; Dauer > 6553.5 s → `ValueError`.
  - `test_device` (Fake-Transport): `drop_once` → Befehl gelingt, 2 Sendungen; `stale_reply` (zuerst Antwort eines anderen Befehls) → wird verworfen; `silent` → `NotResponding` nach 4 Sendungen; Antwort `0xFF` → `Rejected`; `stream_frame` wartet nicht auf Antworten.
  - `test_cli`: `parse_keys('f1-f4')` = LEDs von f1,f2,f3,f4; `parse_keys('w,a,s,d')` 4 Einträge; `parse_color('#ff8800')` = (255,136,0), `'off'` = (0,0,0); `parse_duration('500ms')` = 0.5, `'2m'` = 120; `main(['set','esc','red'])` sendet `live_keys({22:(255,0,0)})`; unbekannte Taste → 1; `NotResponding` → 2 mit „Tastatur antwortet nicht (schläft sie?)"; `Rejected` → 3.
- [ ] **Step 3: `tests/run.sh`** → FAIL.
- [ ] **Step 4: Implementieren.** `device.py` findet das Gerät über `/sys/class/hidraw` (VID/PID, Report-Deskriptor beginnt `06 60 ff`), leert vor jedem Senden den Eingang und vergleicht Antwort-Kopf. CLI: `set <tasten> <farbe> [--for DAUER]`, `clear [tasten]`, `show <1|2|3|off>`, `info`; `stream_frame` mit mehr als 15 verschiedenen Farben → `ValueError`; Tasten: Liste mit `,`, Bereich mit `-` in Layout-Reihenfolge, `all`; Farben `red green blue yellow cyan magenta orange purple white off #rrggbb`. → PASS.
- [ ] **Step 5: Am Gerät über den Dongle:** `bin/r75 set esc red`, `bin/r75 set f1-f4 '#00ff00' --for 10s`, `bin/r75 clear` → sichtbar wie beschrieben. 10 s lang `stream_frame` im Wechsel zweier Farben: Bildrate und Aussetzer messen und in `README.md` notieren.
- [ ] **Step 6: Commit** `feat: r75 command line tool`

---

### Task 9: Web-Editor und Abnahme

**Files:**
- Create: `editor/index.html`, `editor.js`, `protocol.js`, `layout.js` (aus `gen_layout.py`), `tests/js/protocol.test.js`, `README.md`

**Interfaces:**
- Consumes: `vectors.json`, `layout.json`, Protokoll aus Task 6.
- Produces: `protocol.js` mit `infoRequest, profileGet, profileSet, show, revert, save` (gleiche Bedeutung wie in Python), ladbar per `<script>` und in Node.

- [ ] **Step 1: `protocol.test.js`** prüft dieselben Vektoren (ohne `live_keys`) → FAIL.
- [ ] **Step 2: `protocol.js`** → PASS.
- [ ] **Step 3: Oberfläche** wie in der Spec, aus Datei geöffnet (klassische Skripte, keine Module): Knopf „Verbinden" (Filter `vendorId 0x342D, productId 0xE485, usagePage 0xFF60, usage 0x61`), Profile 1/2/3, Klick wählt, Umschalt-Klick ergänzt, Farbwähler, „Auswahl färben", „Alles färben", „In Tastatur speichern", „Verwerfen". Profilwechsel lädt und zeigt es; Färben schreibt sofort; Antworten wie in `device.py` mit Timeout und Wiederholung; Fehler als Text in der Seite, keine `alert`-Fenster.
- [ ] **Step 4: Mit Nutzer prüfen** (Chrome, Dongle): Verbinden, färben, speichern, Seite neu laden → Farben da; „Verwerfen" stellt den gespeicherten Stand her.
- [ ] **Step 5: `README.md`:** bauen, flashen, zurück zum Original, Knopf-Weg, Tasten, `r75`-Beispiele.
- [ ] **Step 6: Abnahme** jeder Zeile aus „Fertig ist es, wenn" der Spec, inklusive Original zurückspielen und wieder eigene Firmware flashen. `tests/run.sh` → alles PASS.
- [ ] **Step 7: Commit** `feat: web editor and docs`
