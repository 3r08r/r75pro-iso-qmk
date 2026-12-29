// SPDX-License-Identifier: GPL-2.0-or-later
#include "linkdrop.h"

// A press is thrown away, a release never: a thrown-away release leaves the key (Shift, say)
// held from then on. It also lets Snap Tap see every release.
bool link_drops(bool plain_key, bool pressed, bool link_down) {
    return plain_key && pressed && link_down;
}
