// SPDX-License-Identifier: GPL-2.0-or-later
// Include after the QMK headers.
#pragma once

#include "lights.h"

// Our own colours must stay under the ceiling of the built-in effects. QMK gives those the
// brightness (at most max_brightness, 100 of 255) through its CIE curve, so they end at 28 of 255.
// Channel values written straight to the LEDs would be up to nine times that, and the battery pays.
static inline lights_rgb_t lights_at_brightness(lights_rgb_t c) {
    uint8_t level = hsv_to_rgb((hsv_t){0, 0, rgb_matrix_get_val()}).r;
    return lights_scale(c, level, UINT8_MAX);
}
