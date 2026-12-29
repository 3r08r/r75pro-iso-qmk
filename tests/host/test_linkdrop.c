#include <stdint.h>
#include <stdio.h>
#include "linkdrop.h"

#define A 0x04
#define LSHIFT 0xE1

static bool held[256]; // what QMK would put into the next report
static int  failures;

static void event(uint8_t kc, bool pressed, bool link_down) {
    if (!link_drops(true, pressed, link_down)) held[kc] = pressed;
}

#define CHECK(x) \
    do { \
        if (!(x)) { \
            printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #x); \
            failures++; \
        } \
    } while (0)

int main(void) {
    // held when the radio drops out, let go before it is back: nothing may stay held
    event(LSHIFT, true, false);
    event(LSHIFT, false, true);
    CHECK(!held[LSHIFT]);

    // typed while the link is down: thrown away, not sent later
    event(A, true, true);
    CHECK(!held[A]);
    event(A, false, false);
    CHECK(!held[A]);

    // with the link up everything counts, and so do layer and other keys while it is down
    CHECK(!link_drops(true, true, false));
    CHECK(!link_drops(false, true, true));

    if (!failures) printf("linkdrop: OK\n");
    return failures ? 1 : 0;
}
