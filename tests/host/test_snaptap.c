#include <stdio.h>
#include <string.h>
#include "snaptap.h"

#define A 0x04
#define D 0x07
#define E 0x08
#define S 0x16
#define W 0x1A

static char        log_buf[128];
static const char *current;
static int         failures;

static void note(char sign, uint8_t kc) {
    char   key = kc == A ? 'A' : kc == D ? 'D' : kc == W ? 'W' : kc == S ? 'S' : '?';
    size_t n   = strlen(log_buf);
    snprintf(log_buf + n, sizeof(log_buf) - n, "%s%c%c", n ? " " : "", sign, key);
}
static void press(uint8_t kc) {
    note('+', kc);
}
static void release(uint8_t kc) {
    note('-', kc);
}
static const snaptap_io_t io = {press, release};

#define CHECK(x) \
    do { \
        if (!(x)) { \
            printf("FAIL %s:%d %s\n", current, __LINE__, #x); \
            failures++; \
        } \
    } while (0)
#define CHECK_LOG(expected) \
    do { \
        if (strcmp(log_buf, expected)) { \
            printf("FAIL %s:%d log \"%s\", expected \"%s\"\n", current, __LINE__, log_buf, expected); \
            failures++; \
        } \
    } while (0)

static void start(const char *name, bool on) {
    current = name;
    snaptap_init(&io);
    snaptap_set(on);
    log_buf[0] = 0;
}

int main(void) {
    // the Win LED shows Snap Tap only while the backlight is off and the keyboard is awake:
    // lit in sleep it would drain the battery for days
    start("marker_off", false);
    CHECK(!snaptap_marker_led(false, true));
    start("marker_on", true);
    CHECK(snaptap_marker_led(false, true));
    CHECK(!snaptap_marker_led(true, true));
    CHECK(!snaptap_marker_led(false, false));

    start("off_passes", false);
    CHECK(snaptap_process(A, true));
    CHECK(snaptap_process(D, true));
    CHECK_LOG("");

    start("last_wins", true);
    CHECK(snaptap_enabled());
    CHECK(!snaptap_process(A, true));
    CHECK(!snaptap_process(D, true));
    CHECK(!snaptap_process(D, false));
    CHECK(!snaptap_process(A, false));
    CHECK_LOG("+A -A +D -D +A -A");

    start("old_release_silent", true);
    snaptap_process(A, true);
    snaptap_process(D, true);
    CHECK(!snaptap_process(A, false));
    snaptap_process(D, false);
    CHECK_LOG("+A -A +D -D");

    start("pairs_independent", true);
    snaptap_process(A, true);
    snaptap_process(W, true);
    CHECK_LOG("+A +W");

    start("w_and_s", true);
    snaptap_process(W, true);
    snaptap_process(S, true);
    CHECK_LOG("+W -W +S");

    start("other_keys", true);
    CHECK(snaptap_process(E, true));
    CHECK_LOG("");

    start("enable_while_both_held", false);
    snaptap_process(A, true);
    snaptap_process(D, true);
    snaptap_set(true);
    CHECK_LOG("-A");

    start("disable_restores", true);
    snaptap_process(A, true);
    snaptap_process(D, true);
    snaptap_set(false);
    CHECK_LOG("+A -A +D +A");
    CHECK(snaptap_process(A, false));

    start("reset_clears", true);
    snaptap_process(A, true);
    snaptap_reset();
    CHECK(!snaptap_enabled());
    CHECK(snaptap_process(D, true));

    start("modded_ignored", true);
    CHECK(snaptap_process(0x0200 | A, true)); // Shift+A
    CHECK_LOG("");

    // the key left over after switching on must still be released, or it sticks
    start("release_after_enable", false);
    snaptap_process(A, true);
    snaptap_process(D, true);
    snaptap_process(D, false);
    snaptap_set(true);
    CHECK(!snaptap_process(A, false));
    CHECK_LOG("-A");

    // pressed while the radio link was down: the module never saw the press
    start("unseen_release_passes", true);
    CHECK(snaptap_process(A, false));
    CHECK_LOG("");

    printf("snaptap: %s\n", failures ? "FAILED" : "ok");
    return failures != 0;
}
