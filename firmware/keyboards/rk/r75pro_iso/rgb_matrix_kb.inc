// SPDX-License-Identifier: GPL-2.0-or-later
// Draws the colour profile chosen with Fn+1/2/3 or from the PC.
RGB_MATRIX_EFFECT(PROFILE)

#ifdef RGB_MATRIX_CUSTOM_EFFECT_IMPLS
#    include "lights.h"

static bool PROFILE(effect_params_t *params) {
    RGB_MATRIX_USE_LIMITS(led_min, led_max);
    for (uint8_t i = led_min; i < led_max; i++) {
        lights_rgb_t c = lights_scale(lights_profile_color(i), rgb_matrix_get_val(), RGB_MATRIX_MAXIMUM_BRIGHTNESS);
        rgb_matrix_set_color(i, c.r, c.g, c.b);
    }
    return rgb_matrix_check_finished_leds(led_max);
}
#endif
