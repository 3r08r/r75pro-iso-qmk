// SPDX-License-Identifier: GPL-2.0-or-later
#include "snaptap.h"

// HID usage ids
#define SNAP_A 0x04
#define SNAP_D 0x07
#define SNAP_S 0x16
#define SNAP_W 0x1A

typedef struct {
    uint8_t kc[2];
    bool    held[2]; // physically held, tracked even while switched off
    uint8_t last;    // which of the two was pressed last
} pair_t;

static pair_t              pairs[] = {{.kc = {SNAP_A, SNAP_D}}, {.kc = {SNAP_W, SNAP_S}}};
static const snaptap_io_t *io;
static bool                enabled;

#define PAIR_COUNT (sizeof(pairs) / sizeof(pairs[0]))

// the key of the pair that counts, or -1
static int active(const pair_t *pair) {
    if (pair->held[pair->last]) return pair->last;
    if (pair->held[!pair->last]) return !pair->last;
    return -1;
}

void snaptap_reset(void) {
    enabled = false;
    for (unsigned p = 0; p < PAIR_COUNT; p++) {
        pairs[p].held[0] = pairs[p].held[1] = false;
        pairs[p].last                       = 0;
    }
}

void snaptap_init(const snaptap_io_t *new_io) {
    io = new_io;
    snaptap_reset();
}

bool snaptap_enabled(void) {
    return enabled;
}

bool snaptap_marker_led(bool backlight_on, bool awake) {
    return enabled && !backlight_on && awake;
}

void snaptap_set(bool on) {
    if (on == enabled) return;
    enabled = on;
    for (unsigned p = 0; p < PAIR_COUNT; p++) {
        pair_t *pair = &pairs[p];
        if (!pair->held[0] || !pair->held[1]) continue;
        // with both held the host sees both while off, only the last one while on
        if (on) {
            io->release(pair->kc[!pair->last]);
        } else {
            io->press(pair->kc[!pair->last]);
        }
    }
}

bool snaptap_process(uint16_t keycode, bool pressed) {
    for (unsigned p = 0; p < PAIR_COUNT; p++) {
        pair_t *pair = &pairs[p];
        for (int i = 0; i < 2; i++) {
            if (keycode != pair->kc[i]) continue; // modified keycodes are above 0xFF

            int  before   = active(pair);
            bool was_held = pair->held[i];
            pair->held[i] = pressed;
            if (pressed) pair->last = i;

            if (!enabled || (!pressed && !was_held)) return true;

            int after = active(pair);
            if (after != before) {
                if (before >= 0) io->release(pair->kc[before]);
                if (after >= 0) io->press(pair->kc[after]);
            }
            return false;
        }
    }
    return true;
}
