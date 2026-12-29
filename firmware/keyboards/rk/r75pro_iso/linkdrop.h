// SPDX-License-Identifier: GPL-2.0-or-later
// What happens to a key while the radio link is down. Plain C without QMK, so it can be
// tested on the PC.
#pragma once

#include <stdbool.h>

// plain_key: an ordinary key or modifier. true: ignore the event.
bool link_drops(bool plain_key, bool pressed, bool link_down);
