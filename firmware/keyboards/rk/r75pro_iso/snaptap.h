// SPDX-License-Identifier: GPL-2.0-or-later
// Snap Tap: of A/D and of W/S only the key pressed last counts; letting it go brings back the
// one still held. Plain C without QMK, so it can be tested on the PC.
#pragma once

#include <stdbool.h>
#include <stdint.h>

typedef struct {
    void (*press)(uint8_t kc);
    void (*release)(uint8_t kc);
} snaptap_io_t;

void snaptap_init(const snaptap_io_t *io);
bool snaptap_process(uint16_t keycode, bool pressed); // false: the module has handled the key
void snaptap_set(bool on);
bool snaptap_enabled(void);
// without backlight the Win LED stands in for the red WASD keys, but never while asleep
bool snaptap_marker_led(bool backlight_on, bool awake);
void snaptap_reset(void); // off, nothing held
