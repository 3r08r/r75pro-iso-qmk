// SPDX-License-Identifier: GPL-2.0-or-later
// Lighting keys of the stock firmware that lived in the vendor's colour recording module.
#pragma once

#include <stdbool.h>

extern bool rk_bat_req_flag; // Fn+Enter is held: show the battery level

void stock_rgb_next_effect(void); // next effect of the stock cycle, with its colour
void stock_rgb_next_color(void);  // next preset colour for the current effect
void stock_rgb_battery_task(void); // call from the indicator hook
