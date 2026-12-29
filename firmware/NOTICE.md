# Where the parts come from

Everything in this repository is under GPL-2.0-or-later (see [LICENSE](../LICENSE)); the headers of
files taken over from elsewhere are kept. Exception: the two patches in `tools/wb32-*/` change
WestberryTech's DFU tool and follow its licence, Apache-2.0
([LICENSES/Apache-2.0.txt](../LICENSES/Apache-2.0.txt)).

| Part | Source |
|---|---|
| `keyboards/rk/r75pro_iso` | the vendor's R75 Pro (US) firmware, `hangshengkeji/qmk_firmware` (commit 3164abd), authors sdk66 and yangzheng20003; changed for this project (`wls/` too: Snap Tap, per-key colours) |
| adaptations to QMK 0.34.8 | following `nnoally/rk-r65-trimode-qmk` |
| `keyboards/linker/wireless` | from `nnoally/rk-r65-trimode-qmk` (radio driver by Su, isuua); changed: `module.c` can always send the dongle name as UTF-16 |
| `keyboards/linker/wireless/rgb_matrix_blink.*` | by JoyLee (itarze), taken over with the radio driver |
| ISO data (matrix, LEDs, key assignment) | from a dump and the VIA settings of the author's keyboard |
| `tools/wb32-*/*.patch` | patches for `WestberryTech/wb32-dfu-updater` (commit 656f6a5) |
