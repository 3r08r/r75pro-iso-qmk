// SPDX-License-Identifier: GPL-2.0-or-later
#include "lights.h"
#include <string.h>

#define PALETTE_SIZE 15
#define FRAME_RELEASE 0x0F // palette nibble: give the key back

_Static_assert(sizeof(lights_rgb_t) == 3, "colours are copied byte for byte");

enum { CMD_SET = 0x07, CMD_GET = 0x08, CMD_SAVE = 0x09, CMD_REJECTED = 0xFF };

enum {
    ID_INFO = 0x40,
    ID_PROFILE,
    ID_SHOW,
    ID_REVERT,
    ID_LIVE_RANGE,
    ID_LIVE_KEYS,
    ID_LIVE_CLEAR,
    ID_PALETTE,
    ID_FRAME,
};

typedef struct {
    uint32_t     end;
    lights_rgb_t color;
    bool         set;
    bool         expires;
} live_t;

static const lights_storage_t *storage;
static lights_saved_t          state;
static lights_rgb_t            palette[PALETTE_SIZE];
static live_t                  live[LIGHTS_LEDS];

void lights_init(const lights_storage_t *new_storage) {
    storage = new_storage;
    storage->load(&state);
    if (state.active >= LIGHTS_PROFILES) state.active = LIGHTS_NONE;
    memset(palette, 0, sizeof(palette));
    memset(live, 0, sizeof(live));
}

bool lights_is_packet(const uint8_t *data) {
    if (data[1] != 0) return false; // only channel 0
    if (data[0] == CMD_SAVE) return true;
    return (data[0] == CMD_SET || data[0] == CMD_GET) && data[2] >= ID_INFO && data[2] <= ID_FRAME;
}

void lights_show(uint8_t profile) {
    if (profile >= LIGHTS_PROFILES && profile != LIGHTS_NONE) return;
    state.active = profile;
    storage->store_active(profile);
}

uint8_t lights_active(void) {
    return state.active;
}

lights_rgb_t lights_profile_color(uint8_t led) {
    if (state.active >= LIGHTS_PROFILES || led >= LIGHTS_LEDS) return (lights_rgb_t){0, 0, 0};
    return state.p[state.active][led];
}

bool lights_live_color(uint8_t led, uint32_t now_ms, lights_rgb_t *out) {
    if (led >= LIGHTS_LEDS || !live[led].set) return false;
    if (live[led].expires && (int32_t)(now_ms - live[led].end) >= 0) {
        live[led].set = false;
        return false;
    }
    *out = live[led].color;
    return true;
}

lights_rgb_t lights_scale(lights_rgb_t c, uint8_t val, uint8_t max) {
    if (!max) return (lights_rgb_t){0, 0, 0};
    return (lights_rgb_t){c.r * val / max, c.g * val / max, c.b * val / max};
}

// duration in steps of 100 ms, 0 = until cleared
static void live_set(uint8_t led, const uint8_t *rgb, uint16_t duration, uint32_t now_ms) {
    live[led] = (live_t){
        .end     = now_ms + duration * 100u,
        .color   = {rgb[0], rgb[1], rgb[2]},
        .set     = true,
        .expires = duration != 0,
    };
}

static bool in_range(uint8_t start, uint8_t count, uint8_t max_count, uint8_t size) {
    return count >= 1 && count <= max_count && start + count <= size;
}

static bool leds_valid(const uint8_t *led, uint8_t count, uint8_t stride) {
    for (uint8_t i = 0; i < count; i++) {
        if (led[i * stride] >= LIGHTS_LEDS) return false;
    }
    return true;
}

// every check comes before the first change: a rejected packet leaves nothing behind
static bool set_value(const uint8_t *data, uint32_t now_ms) {
    const uint8_t *arg = data + 3;

    switch (data[2]) {
        case ID_PROFILE: {
            uint8_t profile = arg[0], start = arg[1], count = arg[2];
            if (profile >= LIGHTS_PROFILES || !in_range(start, count, 8, LIGHTS_LEDS)) return false;
            memcpy(&state.p[profile][start], arg + 3, count * 3);
            return true;
        }
        case ID_SHOW:
            if (arg[0] >= LIGHTS_PROFILES && arg[0] != LIGHTS_NONE) return false;
            lights_show(arg[0]);
            return true;
        case ID_REVERT: {
            uint8_t shown = state.active;
            storage->load(&state);
            state.active = shown;
            return true;
        }
        case ID_LIVE_RANGE: {
            uint16_t duration = arg[0] | arg[1] << 8;
            uint8_t  start = arg[2], count = arg[3];
            if (!in_range(start, count, 8, LIGHTS_LEDS)) return false;
            for (uint8_t i = 0; i < count; i++) {
                live_set(start + i, arg + 4 + i * 3, duration, now_ms);
            }
            return true;
        }
        case ID_LIVE_KEYS: {
            uint16_t duration = arg[0] | arg[1] << 8;
            uint8_t  count    = arg[2];
            if (count < 1 || count > 6 || !leds_valid(arg + 3, count, 4)) return false;
            for (uint8_t i = 0; i < count; i++) {
                live_set(arg[3 + i * 4], arg + 4 + i * 4, duration, now_ms);
            }
            return true;
        }
        case ID_LIVE_CLEAR: {
            uint8_t count = arg[0];
            if (count > 28 || !leds_valid(arg + 1, count, 1)) return false;
            if (!count) memset(live, 0, sizeof(live));
            for (uint8_t i = 0; i < count; i++) {
                live[arg[1 + i]].set = false;
            }
            return true;
        }
        case ID_PALETTE: {
            uint8_t first = arg[0], count = arg[1];
            if (!in_range(first, count, 9, PALETTE_SIZE)) return false;
            memcpy(&palette[first], arg + 2, count * 3);
            return true;
        }
        case ID_FRAME: {
            uint8_t start = arg[0], count = arg[1];
            if (!in_range(start, count, 54, LIGHTS_LEDS)) return false;
            for (uint8_t i = 0; i < count; i++) {
                uint8_t index = (i & 1) ? arg[2 + i / 2] & 0x0F : arg[2 + i / 2] >> 4; // high nibble first
                if (index == FRAME_RELEASE) {
                    live[start + i].set = false;
                } else {
                    live_set(start + i, (const uint8_t *)&palette[index], 0, now_ms);
                }
            }
            return true;
        }
    }
    return false;
}

static bool get_value(uint8_t *data, bool snaptap) {
    switch (data[2]) {
        case ID_INFO:
            data[3] = 1; // protocol version
            data[4] = LIGHTS_LEDS;
            data[5] = LIGHTS_PROFILES;
            data[6] = state.active;
            data[7] = snaptap;
            return true;
        case ID_PROFILE: {
            uint8_t profile = data[3], start = data[4], count = data[5];
            if (profile >= LIGHTS_PROFILES || !in_range(start, count, 8, LIGHTS_LEDS)) return false;
            memcpy(data + 6, &state.p[profile][start], count * 3);
            return true;
        }
    }
    return false;
}

void lights_handle(uint8_t *data, uint32_t now_ms, bool snaptap) {
    bool ok = false;
    switch (data[0]) {
        case CMD_SET:
            ok = set_value(data, now_ms);
            break;
        case CMD_GET:
            ok = get_value(data, snaptap);
            break;
        case CMD_SAVE:
            storage->store_profiles(&state);
            ok = true;
            break;
    }
    if (!ok) data[0] = CMD_REJECTED;
}
