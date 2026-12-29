// Copyright 2024 yangzheng20003 (@yangzheng20003)
// SPDX-License-Identifier: GPL-2.0-or-later
// Effect cycle, colour presets and battery display from the vendor's rgb_record.c.

#include QMK_KEYBOARD_H
#include "stock_rgb.h"
#include "wireless.h"
#include "module.h"

static const uint8_t effects[] = {
    RGB_MATRIX_CYCLE_LEFT_RIGHT,    RGB_MATRIX_RAINBOW_MOVING_CHEVRON, RGB_MATRIX_CYCLE_OUT_IN,
    RGB_MATRIX_JELLYBEAN_RAINDROPS, RGB_MATRIX_HUE_BREATHING,          RGB_MATRIX_HUE_PENDULUM,
    RGB_MATRIX_PIXEL_FLOW,          RGB_MATRIX_SOLID_REACTIVE_CROSS,   RGB_MATRIX_SOLID_REACTIVE_SIMPLE,
    RGB_MATRIX_SOLID_REACTIVE,      RGB_MATRIX_SOLID_REACTIVE_WIDE,    RGB_MATRIX_SOLID_SPLASH,
    RGB_MATRIX_ALPHAS_MODS,         RGB_MATRIX_BREATHING,              RGB_MATRIX_BAND_SAT,
    RGB_MATRIX_BAND_PINWHEEL_VAL,
};
_Static_assert(ARRAY_SIZE(effects) == 16, "one stored colour byte per effect");

// these effects make no sense in white, so the white preset is left out for them
static const uint8_t no_white[] = {
    RGB_MATRIX_BAND_SAT,      RGB_MATRIX_CYCLE_LEFT_RIGHT, RGB_MATRIX_RAINBOW_MOVING_CHEVRON,
    RGB_MATRIX_CYCLE_OUT_IN,  RGB_MATRIX_HUE_BREATHING,    RGB_MATRIX_HUE_PENDULUM,
    RGB_MATRIX_SOLID_REACTIVE,
};

static const uint8_t presets[][2] = {{0, 255}, {85, 255}, {170, 255}, {43, 255}, {191, 255}, {128, 255}, {0, 0}};

#define COLOR_OFFSET 4 // in the keyboard datablock, after confinfo

static uint8_t effect_index(void) {
    for (uint8_t i = 0; i < ARRAY_SIZE(effects); i++) {
        if (rgb_matrix_get_mode() == effects[i]) return i;
    }
    return 0;
}

static uint8_t stored_color(uint8_t effect) {
    uint8_t color = 0;
    eeconfig_read_kb_datablock(&color, COLOR_OFFSET + effect, 1);
    return color < ARRAY_SIZE(presets) ? color : 0;
}

static void apply_color(uint8_t color) {
    rgb_matrix_sethsv(presets[color][0], presets[color][1], rgb_matrix_get_val());
}

void stock_rgb_next_effect(void) {
    uint8_t next = (effect_index() + 1) % ARRAY_SIZE(effects);
    rgb_matrix_mode(effects[next]);
    apply_color(stored_color(next));
}

void stock_rgb_next_color(void) {
    uint8_t effect = effect_index();
    uint8_t count  = ARRAY_SIZE(presets);
    for (uint8_t i = 0; i < ARRAY_SIZE(no_white); i++) {
        if (rgb_matrix_get_mode() == no_white[i]) count--;
    }
    uint8_t color = (stored_color(effect) + 1) % count;
    apply_color(color);
    eeconfig_update_kb_datablock(&color, COLOR_OFFSET + effect, 1);
}

bool rk_bat_req_flag;

void stock_rgb_battery_task(void) {
    static const uint8_t keys[10] = RGB_MATRIX_BAT_INDEX_MAP;
    if (!rk_bat_req_flag) return;

    rgb_matrix_set_color_all(0, 0, 0);
    uint8_t level = *md_getp_bat();
    for (uint8_t i = 0; i < 10; i++) {
        if (i >= level / 10 && i > 0) continue;
        if (level >= 30) {
            rgb_matrix_set_color(keys[i], 0, RGB_MATRIX_BAT_VAL, 0);
        } else {
            rgb_matrix_set_color(keys[i], RGB_MATRIX_BAT_VAL, 0, 0);
        }
    }
}
