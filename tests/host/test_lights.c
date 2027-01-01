#include <stdio.h>
#include <string.h>
#include "lights.h"

// The profile effect as QMK builds it, with stand-ins for the parts of QMK it uses.
typedef struct { uint8_t h, s, v; } hsv_t;
typedef struct { uint8_t r, g, b; } rgb_t;
typedef struct { int iter; } effect_params_t;
#define RGB_MATRIX_EFFECT(name)
#define RGB_MATRIX_CUSTOM_EFFECT_IMPLS
#define RGB_MATRIX_MAXIMUM_BRIGHTNESS 100
#define RGB_MATRIX_USE_LIMITS(min, max) \
    (void)params;                       \
    uint8_t min = 0, max = LIGHTS_LEDS
static uint8_t brightness;
static uint8_t driven[LIGHTS_LEDS][3];
static uint8_t rgb_matrix_get_val(void) {
    return brightness;
}
// points of the CIE1931 curve QMK puts a grey through
__attribute__((unused)) static rgb_t hsv_to_rgb(hsv_t hsv) {
    uint8_t v = hsv.v == 100 ? 28 : hsv.v == 50 ? 8 : 0;
    return (rgb_t){v, v, v};
}
static void rgb_matrix_set_color(int i, uint8_t r, uint8_t g, uint8_t b) {
    driven[i][0] = r, driven[i][1] = g, driven[i][2] = b;
}
static bool rgb_matrix_check_finished_leds(uint8_t led_max) {
    return led_max < LIGHTS_LEDS;
}
#include "rgb_matrix_kb.inc"

static lights_saved_t disk;
static int            stored_active_calls, stored_profiles_calls;
static uint8_t        stored_active;

static void load(lights_saved_t *out) {
    *out = disk;
}
static void store_active(uint8_t active) {
    stored_active_calls++;
    stored_active = disk.active = active;
}
static void store_profiles(const lights_saved_t *s) {
    stored_profiles_calls++;
    disk = *s;
}
static const lights_storage_t storage = {load, store_active, store_profiles};

static const char *current;
static int         failures;
#define CHECK(x) \
    do { \
        if (!(x)) { \
            printf("FAIL %s:%d %s\n", current, __LINE__, #x); \
            failures++; \
        } \
    } while (0)

static uint8_t reply[32];
static uint8_t *send_at(uint32_t now, const uint8_t *bytes, size_t length) {
    memset(reply, 0, sizeof(reply));
    memcpy(reply, bytes, length);
    lights_handle(reply, now, false);
    return reply;
}
#define SEND_AT(now, ...) send_at(now, (const uint8_t[]){__VA_ARGS__}, sizeof((const uint8_t[]){__VA_ARGS__}))
#define SEND(...) SEND_AT(0, __VA_ARGS__)
#define ACCEPTED(...) CHECK(SEND(__VA_ARGS__)[0] != 0xFF)
#define REJECTED(...) CHECK(SEND(__VA_ARGS__)[0] == 0xFF)

static bool is(lights_rgb_t c, int r, int g, int b) {
    return c.r == r && c.g == g && c.b == b;
}
static bool live_is(uint8_t led, uint32_t now, int r, int g, int b) {
    lights_rgb_t c;
    return lights_live_color(led, now, &c) && is(c, r, g, b);
}
static bool live_off(uint8_t led, uint32_t now) {
    lights_rgb_t c;
    return !lights_live_color(led, now, &c);
}
static bool nothing_live(void) {
    for (int led = 0; led < LIGHTS_LEDS; led++) {
        if (!live_off(led, 0)) return false;
    }
    return true;
}

static void start(const char *name) {
    current = name;
    memset(&disk, 0, sizeof(disk));
    disk.active = LIGHTS_NONE;
    lights_init(&storage);
    stored_active_calls = stored_profiles_calls = 0;
}

int main(void) {
    CHECK(sizeof(lights_saved_t) == 739);

    start("info");
    static const uint8_t info[] = {0x08, 0, 0x40, 1, 82, 3, 0xFF, 0};
    CHECK(!memcmp(SEND(0x08, 0, 0x40), info, sizeof(info)));
    uint8_t packet[32] = {0x08, 0, 0x40};
    lights_handle(packet, 0, true);
    CHECK(packet[7] == 1);

    start("profile_roundtrip");
    ACCEPTED(0x07, 0, 0x41, 1, 0, 1, 0xFF, 0x80, 0x00);
    lights_show(1);
    CHECK(is(lights_profile_color(0), 255, 128, 0));
    CHECK(is(lights_profile_color(1), 0, 0, 0));
    static const uint8_t color[] = {0x08, 0, 0x41, 1, 0, 1, 0xFF, 0x80, 0x00};
    CHECK(!memcmp(SEND(0x08, 0, 0x41, 1, 0, 1), color, sizeof(color)));
    CHECK(stored_profiles_calls == 0);

    start("eight_at_the_end");
    ACCEPTED(0x07, 0, 0x41, 2, 74, 8, 1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 5, 6, 6, 6, 7, 7, 7, 8, 8, 8);
    lights_show(2);
    CHECK(is(lights_profile_color(81), 8, 8, 8));
    CHECK(is(lights_profile_color(82), 0, 0, 0));

    start("save_and_revert");
    ACCEPTED(0x07, 0, 0x41, 0, 0, 1, 1, 2, 3);
    ACCEPTED(0x09, 0);
    CHECK(stored_profiles_calls == 1);
    lights_show(0);
    ACCEPTED(0x07, 0, 0x41, 0, 0, 1, 9, 9, 9);
    CHECK(is(lights_profile_color(0), 9, 9, 9));
    ACCEPTED(0x07, 0, 0x43);
    CHECK(is(lights_profile_color(0), 1, 2, 3));
    CHECK(lights_active() == 0);

    start("show_persists");
    ACCEPTED(0x07, 0, 0x42, 2);
    CHECK(stored_active_calls == 1 && stored_active == 2 && lights_active() == 2);
    ACCEPTED(0x07, 0, 0x42, 0xFF);
    CHECK(stored_active_calls == 2 && stored_active == LIGHTS_NONE && lights_active() == LIGHTS_NONE);

    start("rejects");
    REJECTED(0x07, 0, 0x41, 3, 0, 1, 9, 9, 9);
    REJECTED(0x07, 0, 0x41, 0, 80, 8, 9, 9, 9);
    REJECTED(0x07, 0, 0x41, 0, 0, 0);
    REJECTED(0x07, 0, 0x41, 0, 0, 9, 9, 9, 9);
    REJECTED(0x08, 0, 0x41, 3, 0, 1);
    REJECTED(0x07, 0, 0x45, 0, 0, 1, 82, 9, 9, 9);
    REJECTED(0x07, 0, 0x45, 0, 0, 2, 0, 9, 9, 9, 82, 9, 9, 9); // nothing of it may be applied
    REJECTED(0x07, 0, 0x45, 0, 0, 7);
    REJECTED(0x07, 0, 0x44, 0, 0, 80, 3, 9, 9, 9);
    REJECTED(0x07, 0, 0x46, 1, 200);
    REJECTED(0x07, 0, 0x46, 29);
    REJECTED(0x07, 0, 0x48, 60, 30);
    REJECTED(0x07, 0, 0x47, 14, 2, 9, 9, 9, 9, 9, 9);
    REJECTED(0x07, 0, 0x42, 3);
    REJECTED(0x07, 0, 0x40);
    REJECTED(0x08, 0, 0x42);
    CHECK(nothing_live());
    CHECK(stored_active_calls == 0 && stored_profiles_calls == 0);
    lights_show(0);
    CHECK(is(lights_profile_color(0), 0, 0, 0) && is(lights_profile_color(80), 0, 0, 0));

    start("live_duration");
    SEND_AT(1000, 0x07, 0, 0x45, 0x64, 0x00, 1, 0, 0x0A, 0x14, 0x1E);
    CHECK(live_is(0, 10999, 10, 20, 30));
    CHECK(live_off(0, 11000));
    CHECK(live_off(0, 5000)); // gone for good, also when the clock runs round

    start("live_wrap");
    SEND_AT(0xFFFFFF00u, 0x07, 0, 0x45, 0x64, 0x00, 1, 0, 0x0A, 0x14, 0x1E);
    CHECK(live_is(0, 0x00000100u, 10, 20, 30));
    CHECK(live_off(0, 0xFFFFFF00u + 10000u));

    start("live_clear");
    SEND_AT(5, 0x07, 0, 0x45, 0, 0, 2, 3, 1, 1, 1, 4, 2, 2, 2);
    CHECK(live_is(3, 1000000005u, 1, 1, 1));
    ACCEPTED(0x07, 0, 0x46, 1, 3);
    CHECK(live_off(3, 10) && live_is(4, 10, 2, 2, 2));
    ACCEPTED(0x07, 0, 0x46, 0);
    CHECK(nothing_live());

    start("live_range");
    ACCEPTED(0x07, 0, 0x44, 0, 0, 80, 2, 1, 2, 3, 4, 5, 6);
    CHECK(live_is(80, 0, 1, 2, 3) && live_is(81, 0, 4, 5, 6) && live_off(79, 0));

    start("frame_palette");
    ACCEPTED(0x07, 0, 0x47, 0, 1, 0xFF, 0x00, 0x00);
    ACCEPTED(0x07, 0, 0x48, 0, 2, 0x0F);
    CHECK(live_is(0, 0, 255, 0, 0));
    CHECK(live_off(1, 0));
    ACCEPTED(0x07, 0, 0x48, 0, 1, 0xF0); // 0xF releases the key again
    CHECK(live_off(0, 0));
    ACCEPTED(0x07, 0, 0x48, 10, 3, 0x00, 0x00);
    CHECK(live_is(10, 0, 255, 0, 0) && live_is(12, 0, 255, 0, 0) && live_off(13, 0));

    start("scale");
    CHECK(is(lights_scale((lights_rgb_t){200, 100, 0}, 100, 200), 100, 50, 0));
    CHECK(is(lights_scale((lights_rgb_t){200, 100, 7}, 0, 200), 0, 0, 0));
    CHECK(is(lights_scale((lights_rgb_t){200, 100, 7}, 200, 200), 200, 100, 7));
    CHECK(is(lights_scale((lights_rgb_t){200, 100, 7}, 1, 0), 0, 0, 0));

    // a profile may not drive an LED harder than a built-in effect at the same brightness
    start("profile_brightness");
    memset(&disk, 0xFF, sizeof(disk)); // all white
    disk.active = 0;
    lights_init(&storage);
    for (uint8_t i = 0; i < 3; i++) {
        brightness = (const uint8_t[]){100, 50, 0}[i];
        uint8_t ceiling = (const uint8_t[]){28, 8, 0}[i];
        PROFILE(&(effect_params_t){0});
        CHECK(driven[0][0] == ceiling && driven[0][1] == ceiling && driven[81][2] == ceiling);
    }

    start("not_ours");
    CHECK(!lights_is_packet((const uint8_t[32]){0x01}));
    CHECK(!lights_is_packet((const uint8_t[32]){0x07, 3, 1}));  // RGB matrix channel
    CHECK(!lights_is_packet((const uint8_t[32]){0x07, 0, 0x05})); // stock values on channel 0
    CHECK(!lights_is_packet((const uint8_t[32]){0x09, 3}));
    CHECK(lights_is_packet((const uint8_t[32]){0x09, 0}));
    CHECK(lights_is_packet((const uint8_t[32]){0x07, 0, 0x48}));
    CHECK(lights_is_packet((const uint8_t[32]){0x08, 0, 0x40}));

    start("defaults");
    memset(&disk, 0xFF, sizeof(disk)); // all white, active 0xFF
    lights_init(&storage);
    for (uint8_t profile = 0; profile < LIGHTS_PROFILES; profile++) {
        lights_show(profile);
        CHECK(is(lights_profile_color(0), 255, 255, 255) && is(lights_profile_color(81), 255, 255, 255));
    }

    start("broken_active");
    disk.active = 7;
    lights_init(&storage);
    CHECK(lights_active() == LIGHTS_NONE);
    lights_show(5);
    CHECK(lights_active() == LIGHTS_NONE);

    printf("lights: %s\n", failures ? "FAILED" : "ok");
    return failures != 0;
}
