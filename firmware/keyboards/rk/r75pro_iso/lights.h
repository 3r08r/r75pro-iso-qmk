// SPDX-License-Identifier: GPL-2.0-or-later
// Per-key lighting: three stored colour profiles, a live layer controlled from the PC and the
// protocol for both (VIA custom channel 0). Plain C without QMK, so it can be tested on the PC.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#define LIGHTS_LEDS 82
#define LIGHTS_PROFILES 3
#define LIGHTS_NONE 0xFF

typedef struct {
    uint8_t r, g, b;
} lights_rgb_t;

typedef struct {
    uint8_t      active;
    lights_rgb_t p[LIGHTS_PROFILES][LIGHTS_LEDS];
} lights_saved_t; // 739 bytes

typedef struct {
    void (*load)(lights_saved_t *out);
    void (*store_active)(uint8_t active);
    void (*store_profiles)(const lights_saved_t *s);
} lights_storage_t;

void         lights_init(const lights_storage_t *storage);
bool         lights_is_packet(const uint8_t *data);
void         lights_handle(uint8_t *data, uint32_t now_ms, bool snaptap); // turns data into the reply
void         lights_show(uint8_t profile);                                // 0..2 or LIGHTS_NONE, stored at once
uint8_t      lights_active(void);
lights_rgb_t lights_profile_color(uint8_t led); // of the active profile, otherwise black
bool         lights_live_color(uint8_t led, uint32_t now_ms, lights_rgb_t *out);
lights_rgb_t lights_scale(lights_rgb_t c, uint8_t val, uint8_t max);
