// Copyright 2024 sdk66 (@sdk66)
// SPDX-License-Identifier: GPL-2.0-or-later
//
// Royal Kludge R75 Pro ISO. Behaviour of the vendor's R75 Pro firmware, ported to QMK 0.34.8.
// Left out: on-keyboard colour recording, vendor test keys, the debounce toggle.

#include QMK_KEYBOARD_H
#include "lights.h"
#include "linkdrop.h"
#include "snaptap.h"
#include "stock_rgb.h"
#include "wls/wls.h"
#include "wireless.h"
#include "usb_main.h"
#include "lowpower.h"
#include "rgb_matrix_blink.h"

enum layers {
    _BL = 0,
    _FL,
    _MBL,
    _MFL,
    _DEFA,
};

typedef union {
    uint32_t raw;
    struct {
        uint8_t devs : 3;
        uint8_t last_btdevs : 3;
        uint8_t light_level : 1; // backlight switched off with RM_TOGG
        uint8_t sleep_timeout : 3;
        uint8_t now_brightness;
    };
} confinfo_t;
confinfo_t confinfo;

#define CONFINFO_OFFSET 0 // in the keyboard datablock
#define LIGHTS_OFFSET 20  // after confinfo (4 bytes) and the stock colour choices (16 bytes)
_Static_assert(LIGHTS_OFFSET + sizeof(lights_saved_t) == EECONFIG_KB_DATA_SIZE, "keyboard datablock layout");
_Static_assert(RGB_MATRIX_CUSTOM_PROFILE == 45, "effect number listed in via/r75pro_iso.json");
#define keymap_is_mac_system() (get_highest_layer(default_layer_state) == _MBL)

void hs_reset_settings(void);
void all_led_off(void);
static void hs_usb_charing_switch(void);
static void hs_rgb_blink_hook_user(void);
static void bat_indicators_hook(uint8_t index);
static void ind_indicators_hook(uint8_t index);
static void nkr_indicators_hook(uint8_t index);

static uint32_t post_init_timer   = 0;
bool            charging_state    = false; // read by the radio driver
static bool     bat_full_flag     = false;
static uint32_t ee_clr_timer      = 0;
static bool     linker_ok         = false;
bool            hs_rgb_blink_flag = false;
bool            lower_sleep       = false; // read by wls.c: battery empty
bool            state             = false; // read by wls.c: pairing was requested
static HSV      start_hsv;
static HSV      once_hsv;

#define WIITE_B 0x10

blink_rgb_t blink_rgbs[RGB_MATRIX_BLINK_COUNT] = {
    {.index = HS_RGB_BLINK_INDEX_SYS_WIN, .interval = 250, .times = 1, .color = {.r = 0xFF, .g = 0xFF, .b = 0xFF}, .blink_cb = NULL},
    {.index = HS_RGB_BLINK_INDEX_SYS_MAC, .interval = 250, .times = 1, .color = {.r = 0xFF, .g = 0xFF, .b = 0xFF}, .blink_cb = NULL},
    {.index = RGB_MATRIX_BLINK_INDEX_BAT, .interval = 250, .times = 3, .color = {.r = 0x00, .g = 0x00, .b = 0x00}, .blink_cb = bat_indicators_hook},
    {.index = RGB_MATRIX_BLINK_INDEX_IND, .interval = 250, .times = 3, .color = {.r = 0x00, .g = 0x00, .b = 0x00}, .blink_cb = ind_indicators_hook},
    {.index = RGB_MATRIX_BLINK_INDEX_ALL, .interval = 250, .times = 3, .color = {.r = WIITE_B, .g = 0x00, .b = 0x00}, .blink_cb = nkr_indicators_hook},
};

static void nkr_indicators_hook(uint8_t index) {
    if (index != RGB_MATRIX_BLINK_INDEX_ALL) return;
    RGB color = blink_rgbs[RGB_MATRIX_BLINK_COUNT - 1].color;
    if (color.r == WIITE_B && color.g == 0 && color.b == 0) {
        rgb_matrix_blink_set_color(index, 0x00, 0x00, WIITE_B);
        rgb_matrix_blink_set_times(index, 1);
        rgb_matrix_blink_set(index);
    } else if (color.r == 0 && color.g == 0 && color.b == WIITE_B) {
        rgb_matrix_blink_set_color(index, 0x00, WIITE_B, 0x00);
        rgb_matrix_blink_set_times(index, 1);
        rgb_matrix_blink_set(index);
    }
}

static uint32_t battery_process_time = 0;

static void bat_indicators_hook(uint8_t index) {
    if (charging_state && bat_full_flag) { // full
        hs_rgb_blink_flag    = false;
        battery_process_time = 0;
        rgb_matrix_blink_set_color(index, 0x00, 0x00, 0x00);
        rgb_matrix_blink_set_interval_times(index, 10, 0xFF);
    } else if (charging_state) {
        hs_rgb_blink_flag    = false;
        battery_process_time = 0;
        rgb_matrix_blink_set_color(index, 0xFF, 0x00, 0x00);
        rgb_matrix_blink_set_interval_times(index, 10, 0xFF);
    } else if (*md_getp_bat() <= BATTERY_CAPACITY_LOW) {
        hs_rgb_blink_flag = false;
        rgb_matrix_blink_set_color(index, 0xFF, 0x00, 0x00);
        rgb_matrix_blink_set_interval_times(index, 500, 1);

        if (*md_getp_bat() <= BATTERY_CAPACITY_STOP) {
            if (!battery_process_time) {
                battery_process_time = timer_read32();
            }
            if (battery_process_time && timer_elapsed32(battery_process_time) > 19000) {
                clear_keyboard();
                if (timer_elapsed32(battery_process_time) > 20000) {
                    battery_process_time = 0;
                    lower_sleep          = true;
                    md_send_devctrl(MD_SND_CMD_DEVCTRL_USB);
                    lpwr_set_timeout_manual(true);
                }
            }
        }
    } else {
        hs_rgb_blink_flag    = true;
        battery_process_time = 0;
        rgb_matrix_blink_set_color(index, 0x00, 0x00, 0x00);
        rgb_matrix_blink_set_interval_times(index, 300, 0xFF);
    }

    rgb_matrix_blink_set(index);
}

typedef enum {
    ind_state_none = 0,
    ind_state_exec,
    ind_state_blink3,
    ind_state_blinkon,
    ind_state_blinkoff,
} ind_status_t;

static ind_status_t ind_status = ind_state_none;

static void ind_indicators_hook(uint8_t index) {
    switch (ind_status) {
        case ind_state_none: {
            rgb_matrix_blink_set_color(index, host_keyboard_led_state().caps_lock, !keymap_is_mac_system() ? keymap_config.no_gui : 0, (charging_state && (*md_getp_bat() < 100)));
            rgb_matrix_blink_set_interval_times(index, 50, 0xFF);
        } break;
        case ind_state_blink3: {
            rgb_matrix_blink_set_color(index, 0xFF, 0xFF, 0xFF);
            rgb_matrix_blink_set_interval_times(index, 200, 3);
            ind_status = ind_state_exec;
        } break;
        case ind_state_blinkon: {
            rgb_matrix_blink_set_color(index, 0xFF, 0xFF, 0xFF);
            rgb_matrix_blink_set_interval_times(index, 200, 1);
        } break;
        case ind_state_blinkoff:
        case ind_state_exec: {
            ind_status = ind_state_none;
            ind_indicators_hook(index);
        } break;
        default:
            break;
    }

    rgb_matrix_blink_set(index);
}

static void ind_set_blink(ind_status_t status) {
    ind_status = status;
    rgb_matrix_blink_set_remain_time(RGB_MATRIX_BLINK_INDEX_IND, 0x00);
    ind_indicators_hook(RGB_MATRIX_BLINK_INDEX_IND);
}

static const snaptap_io_t snaptap_io  = {register_code, unregister_code};
static const uint8_t      snaptap_leds[] = {48, 52, 53, 54}; // W A S D

static uint8_t previous_effect = RGB_MATRIX_DEFAULT_MODE; // shown before a profile was chosen

static void lights_load(lights_saved_t *out) {
    eeconfig_read_kb_datablock(out, LIGHTS_OFFSET, sizeof(*out));
}

// choosing a profile selects the effect that draws it, leaving it goes back
static void lights_store_active(uint8_t active) {
    eeconfig_update_kb_datablock(&active, LIGHTS_OFFSET, sizeof(active));
    if (active != LIGHTS_NONE) {
        if (rgb_matrix_get_mode() != RGB_MATRIX_CUSTOM_PROFILE) {
            previous_effect = rgb_matrix_get_mode();
            rgb_matrix_mode(RGB_MATRIX_CUSTOM_PROFILE);
        }
    } else if (rgb_matrix_get_mode() == RGB_MATRIX_CUSTOM_PROFILE) {
        rgb_matrix_mode(previous_effect);
    }
}

static void lights_store_profiles(const lights_saved_t *s) {
    eeconfig_update_kb_datablock(s, LIGHTS_OFFSET, sizeof(*s));
}

static const lights_storage_t lights_storage = {lights_load, lights_store_active, lights_store_profiles};

// a new datablock: every profile white, none shown
static void lights_write_defaults(void) {
    uint8_t white[LIGHTS_LEDS * sizeof(lights_rgb_t)];
    uint8_t none = LIGHTS_NONE;
    memset(white, 0xFF, sizeof(white));
    eeconfig_update_kb_datablock(&none, LIGHTS_OFFSET, sizeof(none));
    for (uint8_t i = 0; i < LIGHTS_PROFILES; i++) {
        eeconfig_update_kb_datablock(white, LIGHTS_OFFSET + 1 + i * sizeof(white), sizeof(white));
    }
}

static void set_pin_status(uint32_t pin, uint8_t status) {
    gpio_write_pin(pin, status);
}

bool rgb_matrix_blink_user(blink_rgb_t *blink_rgb) {
    switch (blink_rgb->index) {
        case RGB_MATRIX_BLINK_INDEX_BAT: {
            if (ind_status != ind_state_none) {
                return false;
            }
            if (blink_rgb->flip) {
                if (!charging_state && *md_getp_bat() <= BATTERY_CAPACITY_LOW) {
                    if (blink_rgb->color.r) {
                        rgb_matrix_set_color(HS_MATRIX_BLINK_INDEX_BAT, 0xff, 0x00, 0x00);
                    }
                } else {
                    set_pin_status(LED_CHARING_PIN, blink_rgb->color.r ? LED_PIN_ON_STATE : !LED_PIN_ON_STATE);
                }
            } else {
                set_pin_status(LED_CHARING_PIN, !LED_PIN_ON_STATE);
                rgb_matrix_set_color(HS_MATRIX_BLINK_INDEX_BAT, 0x00, 0x00, 0x00);
            }
            return false;
        }
        case RGB_MATRIX_BLINK_INDEX_IND: {
            if (blink_rgb->flip) {
                set_pin_status(LED_CAPS_PIN, blink_rgb->color.r ? LED_PIN_ON_STATE : !LED_PIN_ON_STATE);
                set_pin_status(LED_WIN_PIN, blink_rgb->color.g ? LED_PIN_ON_STATE : !LED_PIN_ON_STATE);
                if (ind_status != ind_state_none) {
                    set_pin_status(LED_CHARING_PIN, blink_rgb->color.b ? LED_PIN_ON_STATE : !LED_PIN_ON_STATE);
                }
            } else {
                set_pin_status(LED_CAPS_PIN, !LED_PIN_ON_STATE);
                set_pin_status(LED_WIN_PIN, !LED_PIN_ON_STATE);
                if (ind_status != ind_state_none) {
                    set_pin_status(LED_CHARING_PIN, !LED_PIN_ON_STATE);
                }
            }
            return false;
        }
        default:
            break;
    }
    return true;
}

void eeconfig_confinfo_update(void) {
    eeconfig_update_kb_datablock(&confinfo.raw, CONFINFO_OFFSET, sizeof(confinfo.raw));
}

uint8_t hs_get_sleep_timeout(void) {
    return confinfo.sleep_timeout;
}

void hs_set_sleep_timeout(uint8_t sleep_timeout) {
    confinfo.sleep_timeout = sleep_timeout;
}

static void eeconfig_confinfo_default(void) {
    confinfo.raw           = 0;
    confinfo.last_btdevs   = 1;
    confinfo.sleep_timeout = 7;
    confinfo.devs          = wireless_get_current_devs();
    eeconfig_init_kb_datablock();
    lights_write_defaults();
    eeconfig_confinfo_update();

#if defined(NKRO_ENABLE) && defined(FORCE_NKRO)
    keymap_config.nkro = 1;
    eeconfig_update_keymap(&keymap_config);
#endif
}

static void eeconfig_confinfo_init(void) {
    confinfo.raw = 0;
    if (eeconfig_is_kb_datablock_valid()) {
        eeconfig_read_kb_datablock(&confinfo.raw, CONFINFO_OFFSET, sizeof(confinfo.raw));
    }
    if (!confinfo.raw) {
        eeconfig_confinfo_default();
    }
}

// off all indicator leds (wls.c calls this before sleeping)
void all_led_off(void) {
    set_pin_status(LED_CHARING_PIN, !LED_PIN_ON_STATE);
    set_pin_status(LED_WIN_PIN, !LED_PIN_ON_STATE);
    set_pin_status(LED_CAPS_PIN, !LED_PIN_ON_STATE);
}

void keyboard_post_init_kb(void) {
    eeconfig_confinfo_init();
    lights_init(&lights_storage);

    // an effect saved by another build may not exist here: nothing would be drawn
    if (rgb_matrix_get_mode() >= RGB_MATRIX_EFFECT_MAX) {
        rgb_matrix_mode(RGB_MATRIX_DEFAULT_MODE);
    }

    gpio_set_pin_output(LED_POWER_EN_PIN);
    gpio_write_pin_high(LED_POWER_EN_PIN);

    gpio_set_pin_input_high(MM_BT_DEF_PIN);
    gpio_set_pin_input_high(MM_2G4_DEF_PIN);

    gpio_write_pin_low(USB_POWER_EN_PIN);
    gpio_set_pin_output(USB_POWER_EN_PIN);

    gpio_set_pin_input(HS_BAT_CABLE_PIN);
    gpio_set_pin_input_high(BAT_FULL_PIN);

    gpio_set_pin_input_high(HS_ENCODERS_PAD_A);
    gpio_set_pin_input_high(HS_ENCODERS_PAD_B);

    gpio_set_pin_output(HS_LED_BOOSTING_PIN);
    gpio_write_pin_high(HS_LED_BOOSTING_PIN);

    // indicator LEDs are active low: high is off
    gpio_set_pin_output(LED_CAPS_PIN);
    gpio_write_pin_high(LED_CAPS_PIN);
    gpio_set_pin_output(LED_WIN_PIN);
    gpio_write_pin_high(LED_WIN_PIN);
    gpio_set_pin_output(LED_CHARING_PIN);
    gpio_write_pin_high(LED_CHARING_PIN);

    snaptap_init(&snaptap_io);
    wireless_init();
    post_init_timer = timer_read32();

    rgb_matrix_blink_set_interval_times(RGB_MATRIX_BLINK_INDEX_BAT, 200, 0xFF);
    rgb_matrix_blink_set(RGB_MATRIX_BLINK_INDEX_BAT);
    rgb_matrix_blink_set_interval_times(RGB_MATRIX_BLINK_INDEX_IND, 200, 0xFF);
    rgb_matrix_blink_set(RGB_MATRIX_BLINK_INDEX_IND);

    if (wireless_get_current_devs() == DEVS_2G4) {
        md_send_devctrl(0xFF);
    } else {
        md_send_devctrl(0x80 + HS_WIRESS_SLEEP_TIME);
    }

    keyboard_post_init_user();
}

void usb_power_connect(void) {
    gpio_write_pin_low(USB_POWER_EN_PIN);
}

void usb_power_disconnect(void) {
    gpio_write_pin_high(USB_POWER_EN_PIN);
}

void suspend_power_down_kb(void) {
    gpio_write_pin_low(LED_POWER_EN_PIN);
    all_led_off();
    suspend_power_down_user();
}

void suspend_wakeup_init_kb(void) {
    gpio_write_pin_high(LED_POWER_EN_PIN);
    wireless_devs_change(wireless_get_current_devs(), wireless_get_current_devs(), false);
    suspend_wakeup_init_user();
    hs_rgb_blink_set_timer(timer_read32());
}

bool lpwr_is_allow_timeout_hook(void) {
    return true;
}

void wireless_post_task(void) {
    // switch to the stored device once the module has had time to start
    if (post_init_timer && timer_elapsed32(post_init_timer) >= 100) {
        md_send_devctrl(MD_SND_CMD_DEVCTRL_FW_VERSION);
        md_send_devctrl(MD_SND_CMD_DEVCTRL_SLEEP_BT_EN);
        md_send_devctrl(MD_SND_CMD_DEVCTRL_SLEEP_2G4_EN);
        wireless_devs_change(!confinfo.devs, confinfo.devs, false);
        post_init_timer = 0;
    }

    hs_mode_scan(false, confinfo.devs, confinfo.last_btdevs);
}

// holding a device key for 3 s starts pairing
static uint32_t wls_process_long_press(uint32_t trigger_time, void *cb_arg) {
    uint16_t keycode = *((uint16_t *)cb_arg);
    uint8_t  mode    = confinfo.devs;
    uint8_t  device;
    uint8_t  required;

    switch (keycode) {
        case KC_BT1: device = DEVS_BT1; required = hs_bt; break;
        case KC_BT2: device = DEVS_BT2; required = hs_bt; break;
        case KC_BT3: device = DEVS_BT3; required = hs_bt; break;
        case KC_2G4: device = DEVS_2G4; required = hs_2g4; break;
        default: return 0;
    }
    hs_modeio_detection(true, &mode, confinfo.last_btdevs);
    if (mode == required || mode == hs_wireless || mode == hs_none) {
        wireless_devs_change(wireless_get_current_devs(), device, true);
        state = true;
        hs_rgb_blink_set_timer(timer_read32());
    }
    return 0;
}

static bool process_record_wls(uint16_t keycode, keyrecord_t *record) {
    static uint16_t       keycode_shadow   = 0;
    static deferred_token long_press_token = INVALID_DEFERRED_TOKEN;
    uint8_t               device;
    uint8_t               required;

    keycode_shadow = keycode;

    switch (keycode) {
        case KC_BT1: device = DEVS_BT1; required = hs_bt; break;
        case KC_BT2: device = DEVS_BT2; required = hs_bt; break;
        case KC_BT3: device = DEVS_BT3; required = hs_bt; break;
        case KC_2G4: device = DEVS_2G4; required = hs_2g4; break;
        case KC_USB: device = DEVS_USB; required = hs_2g4; break;
        default: return true;
    }

    uint8_t mode = confinfo.devs;
    hs_modeio_detection(true, &mode, confinfo.last_btdevs);
    if (mode == required || mode == hs_wireless || mode == hs_none) {
        if (record->event.pressed) {
            if (wireless_get_current_devs() != device) {
                wireless_devs_change(wireless_get_current_devs(), device, false);
            }
            if (long_press_token == INVALID_DEFERRED_TOKEN) {
                long_press_token = defer_exec(3000, wls_process_long_press, &keycode_shadow);
            }
        } else {
            cancel_deferred_exec(long_press_token);
            long_press_token = INVALID_DEFERRED_TOKEN;
        }
        if (keycode == KC_USB) {
            state = false;
            hs_rgb_blink_set_timer(timer_read32());
        } else if (record->event.pressed) {
            suspend_wakeup_init();
            state = false;
            hs_rgb_blink_set_timer(timer_read32());
        }
    }
    if (keycode == KC_2G4) {
        md_send_devctrl(0xFF);
    } else if (keycode != KC_USB) {
        md_send_devctrl(0x80 + HS_WIRESS_SLEEP_TIME);
    }
    return false;
}

// hold Ctrl+key for the dedicated cut/copy/paste/find keys, as the stock firmware does
static bool ctrl_combo(uint16_t key, bool pressed) {
    if (pressed) {
        register_code16(KC_LCTL);
        register_code16(key);
    } else {
        unregister_code16(KC_LCTL);
        unregister_code16(key);
    }
    return false;
}

bool process_record_kb(uint16_t keycode, keyrecord_t *record) {
    if (*md_getp_state() == MD_STATE_CONNECTED) {
        hs_rgb_blink_set_timer(timer_read32()); // typing keeps a wireless connection awake
    }
    if (!process_record_user(keycode, record)) {
        return false;
    }
    if (!process_record_wls(keycode, record)) {
        return false;
    }
    if (link_drops(IS_BASIC_KEYCODE(keycode) || IS_MODIFIER_KEYCODE(keycode), record->event.pressed,
                   confinfo.devs != DEVS_USB && *md_getp_state() == MD_STATE_DISCONNECTED)) {
        return false;
    }
    if (!snaptap_process(keycode, record->event.pressed)) {
        return false;
    }

    switch (keycode) {
        case PROF_1 ... PROF_3:
            if (record->event.pressed) {
                lights_show(keycode - PROF_1);
            }
            return false;
        case SNAP_TOG:
            if (record->event.pressed) {
                snaptap_set(!snaptap_enabled());
            }
            return false;
        case NK_TOGG:
            if (record->event.pressed) {
                rgb_matrix_blink_set_color(RGB_MATRIX_BLINK_INDEX_ALL, WIITE_B, 0x00, 0x00);
                rgb_matrix_blink_set_times(RGB_MATRIX_BLINK_INDEX_ALL, 1);
                rgb_matrix_blink_set(RGB_MATRIX_BLINK_INDEX_ALL);
            }
            break;
        case KC_CUT:
            return ctrl_combo(KC_X, record->event.pressed);
        case KC_COPY:
            return ctrl_combo(KC_C, record->event.pressed);
        case KC_PASTE:
            return ctrl_combo(KC_V, record->event.pressed);
        case KC_FIND:
            return ctrl_combo(KC_F, record->event.pressed);
        case RM_TOGG:
            if (record->event.pressed) {
                confinfo.light_level = !confinfo.light_level;
                if (confinfo.light_level) {
                    once_hsv = rgb_matrix_get_hsv();
                    if (start_hsv.v == 0) {
                        once_hsv.v = 0;
                    }
                    confinfo.now_brightness = once_hsv.v;
                    rgb_matrix_sethsv(once_hsv.h, once_hsv.s, 0);
                } else {
                    once_hsv.v = confinfo.now_brightness;
                    rgb_matrix_sethsv(once_hsv.h, once_hsv.s, once_hsv.v);
                }
                eeconfig_confinfo_update();
            }
            return false;
        case RM_SPDU:
            if (record->event.pressed && rgb_matrix_get_speed() >= (RGB_MATRIX_SPD_STEP * 4)) {
                ind_set_blink(ind_state_blink3);
            }
            break;
        case RM_SPDD:
            if (record->event.pressed && rgb_matrix_get_speed() <= RGB_MATRIX_SPD_STEP) {
                rgb_matrix_set_speed(RGB_MATRIX_SPD_STEP);
                ind_set_blink(ind_state_blink3);
                return false;
            }
            break;
        case RM_VALU:
            if (record->event.pressed) {
                if (confinfo.light_level) {
                    confinfo.light_level = false;
                    once_hsv.v           = confinfo.now_brightness;
                    start_hsv.v          = once_hsv.v;
                    rgb_matrix_sethsv(once_hsv.h, once_hsv.s, once_hsv.v);
                    eeconfig_confinfo_update();
                    return false;
                }
                if (rgb_matrix_get_val() >= (RGB_MATRIX_MAXIMUM_BRIGHTNESS - RGB_MATRIX_VAL_STEP)) {
                    start_hsv.v = RGB_MATRIX_MAXIMUM_BRIGHTNESS;
                    ind_set_blink(ind_state_blink3);
                } else {
                    start_hsv.v = rgb_matrix_get_val() + RGB_MATRIX_VAL_STEP;
                }
            }
            break;
        case RM_VALD:
            if (record->event.pressed) {
                if (confinfo.light_level) {
                    confinfo.light_level = false;
                    once_hsv.v           = confinfo.now_brightness;
                    if (once_hsv.v < RGB_MATRIX_VAL_STEP) once_hsv.v = 0;
                    start_hsv.v = once_hsv.v;
                    rgb_matrix_sethsv(once_hsv.h, once_hsv.s, once_hsv.v);
                    eeconfig_confinfo_update();
                    return false;
                }
                if (rgb_matrix_get_val() <= RGB_MATRIX_VAL_STEP) {
                    rgb_matrix_set_color_all(0, 0, 0);
                    start_hsv.v = 0;
                    ind_set_blink(ind_state_blink3);
                } else {
                    start_hsv.v = rgb_matrix_get_val() - RGB_MATRIX_VAL_STEP;
                }
            }
            break;
        case HS_BATQ:
            rk_bat_req_flag = (confinfo.devs != DEVS_USB) && record->event.pressed;
            return false;
        case EE_CLR:
            ee_clr_timer = record->event.pressed ? timer_read32() : 0;
            return false;
        case TO(_BL):
            if (record->event.pressed && keymap_is_mac_system()) {
                set_single_persistent_default_layer(_BL);
                layer_move(0);
            }
            return false;
        case TO(_MBL):
            if (record->event.pressed && !keymap_is_mac_system()) {
                set_single_persistent_default_layer(_MBL);
                layer_move(0);
            }
            return false;
        case RM_NEXT:
            if (record->event.pressed) {
                if (rgb_matrix_get_mode() == RGB_MATRIX_CUSTOM_PROFILE) {
                    lights_show(LIGHTS_NONE); // back to the effect before the profile
                } else {
                    stock_rgb_next_effect();
                }
                start_hsv = rgb_matrix_get_hsv();
            }
            return false;
        case RM_HUEU:
            // a profile has its own colours; cycling would overwrite another effect's choice
            if (record->event.pressed && rgb_matrix_get_mode() != RGB_MATRIX_CUSTOM_PROFILE) {
                stock_rgb_next_color();
                start_hsv = rgb_matrix_get_hsv();
            }
            return false;
        case KC_LCMD:
        case KC_RCMD:
            // on the Mac layout the Cmd keys keep working while the Win lock is on
            if (keymap_is_mac_system() && keymap_config.no_gui) {
                if (record->event.pressed) {
                    register_code16(keycode);
                } else {
                    unregister_code16(keycode);
                }
            }
            return true;
        default:
            break;
    }

    return true;
}

// blinking of the key that belongs to the selected connection
static uint32_t wls_indicator_timer    = 0;
static uint32_t wls_indicator_interval = 0;
static uint32_t wls_indicator_times    = 0;
static uint8_t  wls_indicator_index    = 0;
static RGB      wls_indicator_rgb      = {0};
static bool     wls_indicator_reset    = false;

static void rgb_matrix_wls_indicator_set(uint8_t index, RGB rgb, uint32_t interval, uint8_t times) {
    wls_indicator_timer    = timer_read32();
    wls_indicator_index    = index;
    wls_indicator_interval = interval;
    wls_indicator_times    = times * 2;
    wls_indicator_rgb      = rgb;
}

void wireless_devs_change_kb(uint8_t old_devs, uint8_t new_devs, bool reset) {
    wls_indicator_reset = reset;
    // switching to another connection turns Snap Tap off; blinking re-runs this with old == new
    if (old_devs != new_devs) snaptap_reset();

    if (confinfo.devs != wireless_get_current_devs()) {
        confinfo.devs = wireless_get_current_devs();
        if (confinfo.devs > 0 && confinfo.devs < 4) confinfo.last_btdevs = confinfo.devs;
        eeconfig_confinfo_update();
    }

    uint32_t interval = reset ? 200 : 500;
    switch (new_devs) {
        case DEVS_BT1:
            rgb_matrix_wls_indicator_set(HS_RGB_BLINK_INDEX_BT1, reset ? (RGB){HS_LBACK_COLOR_BT1} : (RGB){HS_PAIR_COLOR_BT1}, interval, 1);
            break;
        case DEVS_BT2:
            rgb_matrix_wls_indicator_set(HS_RGB_BLINK_INDEX_BT2, reset ? (RGB){HS_LBACK_COLOR_BT2} : (RGB){HS_PAIR_COLOR_BT2}, interval, 1);
            break;
        case DEVS_BT3:
            rgb_matrix_wls_indicator_set(HS_RGB_BLINK_INDEX_BT3, reset ? (RGB){HS_LBACK_COLOR_BT3} : (RGB){HS_PAIR_COLOR_BT3}, interval, 1);
            break;
        case DEVS_2G4:
            rgb_matrix_wls_indicator_set(HS_RGB_BLINK_INDEX_2G4, reset ? (RGB){HS_LBACK_COLOR_2G4} : (RGB){HS_PAIR_COLOR_2G4}, interval, 1);
            break;
        case DEVS_USB:
            rgb_matrix_wls_indicator_set(HS_RGB_BLINK_INDEX_USB, reset ? (RGB){HS_LBACK_COLOR_USB} : (RGB){HS_PAIR_COLOR_USB}, interval, 1);
            break;
        default:
            break;
    }
}

static bool rgb_matrix_wls_indicator_cb(void) {
    bool usb_active = wireless_get_current_devs() == DEVS_USB && USB_DRIVER.state == USB_ACTIVE;
    if (*md_getp_state() != MD_STATE_CONNECTED || (wireless_get_current_devs() == DEVS_USB && !usb_active)) {
        if (!usb_active) {
            wireless_devs_change_kb(wireless_get_current_devs(), wireless_get_current_devs(), wls_indicator_reset);
        }
        return true;
    }
    led_wakeup();
    return false;
}

static void rgb_matrix_wls_indicator(void) {
    if (!wls_indicator_timer) return;

    if (timer_elapsed32(wls_indicator_timer) >= wls_indicator_interval) {
        wls_indicator_timer = timer_read32();
        if (wls_indicator_times) {
            wls_indicator_times--;
        }
        if (wls_indicator_times == 0) {
            wls_indicator_timer = 0;
            if (!rgb_matrix_wls_indicator_cb()) {
                return;
            }
        }
    }

    if (wls_indicator_times % 2) {
        // red and green are swapped here in the vendor firmware; kept so the colours match
        rgb_matrix_set_color(wls_indicator_index, wls_indicator_rgb.g, wls_indicator_rgb.r, wls_indicator_rgb.b);
    } else {
        rgb_matrix_set_color(wls_indicator_index, 0x00, 0x00, 0x00);
    }
}

static bool hs_reset_settings_user(void) {
    RGB color = hsv_to_rgb((HSV){.h = 4, .s = 80, .v = RGB_MATRIX_VAL_STEP * 5});
    rgb_matrix_blink_set_color(RGB_MATRIX_BLINK_INDEX_ALL, color.r, color.g, color.b);
    rgb_matrix_blink_set_interval_times(RGB_MATRIX_BLINK_INDEX_ALL, 250, 3);
    rgb_matrix_blink_set(RGB_MATRIX_BLINK_INDEX_ALL);
    return true;
}

// _user, not _kb: the radio driver owns housekeeping_task_kb
void housekeeping_task_user(void) {
    uint8_t         charge_cmd;
    static uint32_t sent_at = 0;

    charging_state = gpio_read_pin(HS_BAT_CABLE_PIN);
    bat_full_flag  = gpio_read_pin(BAT_FULL_PIN);

    if (charging_state && bat_full_flag) {
        charge_cmd = MD_SND_CMD_DEVCTRL_CHARGING_DONE;
    } else if (charging_state) {
        charge_cmd = MD_SND_CMD_DEVCTRL_CHARGING;
    } else {
        charge_cmd = MD_SND_CMD_DEVCTRL_CHARGING_STOP;
    }

    if (!sent_at || timer_elapsed32(sent_at) > 1000) {
        sent_at = timer_read32();
        md_send_devctrl(charge_cmd);
        md_send_devctrl(MD_SND_CMD_DEVCTRL_INQVOL);
    }

    static bool system_sent = false;
    if (!system_sent) {
        md_send_devctrl_bat(keymap_is_mac_system() ? 0x80 : 0x81);
        system_sent = true;
    }

    // the dongle never sleeps on its own timer, Bluetooth does
    static uint8_t last_devs = 0xFF;
    if (wireless_get_current_devs() != last_devs) {
        last_devs = wireless_get_current_devs();
        md_send_devctrl(last_devs == DEVS_2G4 ? 0xFF : 0x80 + HS_WIRESS_SLEEP_TIME);
    }

    hs_rgb_blink_hook_user();

    // effects are also changed in VIA: keep "which profile is shown" in step
    static uint8_t shown_mode = 0;
    if (rgb_matrix_get_mode() != shown_mode) {
        shown_mode = rgb_matrix_get_mode();
        if (shown_mode == RGB_MATRIX_CUSTOM_PROFILE) {
            if (lights_active() == LIGHTS_NONE) lights_show(0);
        } else if (lights_active() != LIGHTS_NONE) {
            lights_show(LIGHTS_NONE);
        }
    }

    // without backlight Snap Tap shows on the Win LED, otherwise it could be on unnoticed
    // Asleep, the backlight counts as off too: leave the LEDs as the power-down set them
    static bool win_led_taken = false;
    bool        awake         = lpwr_get_state() == LPWR_NORMAL;
    if (snaptap_marker_led(rgb_matrix_is_enabled(), awake)) {
        set_pin_status(LED_WIN_PIN, LED_PIN_ON_STATE);
        win_led_taken = true;
    } else if (win_led_taken && awake) {
        bool win_locked = !keymap_is_mac_system() && keymap_config.no_gui;
        set_pin_status(LED_WIN_PIN, win_locked ? LED_PIN_ON_STATE : !LED_PIN_ON_STATE);
        win_led_taken = false;
    }
}

bool rgb_matrix_indicators_advanced_kb(uint8_t led_min, uint8_t led_max) {
    if (!rgb_matrix_indicators_advanced_user(led_min, led_max)) {
        return false;
    }

    if (ee_clr_timer && timer_elapsed32(ee_clr_timer) > 3000) {
        hs_reset_settings();
        ee_clr_timer = 0;
    }

    hs_usb_charing_switch();

    // live colours from the PC lie over whatever is shown, dimmed like the rest
    uint32_t now = timer_read32();
    for (uint8_t i = led_min; i < led_max; i++) {
        lights_rgb_t c;
        if (lights_live_color(i, now, &c)) {
            c = lights_scale(c, rgb_matrix_get_val(), RGB_MATRIX_MAXIMUM_BRIGHTNESS);
            rgb_matrix_set_color(i, c.r, c.g, c.b);
        }
    }

    // before the stock indicators, so connection and battery keep priority
    if (snaptap_enabled()) {
        for (uint8_t i = 0; i < ARRAY_SIZE(snaptap_leds); i++) {
            RGB_MATRIX_INDICATOR_SET_COLOR(snaptap_leds[i], RGB_MATRIX_MAXIMUM_BRIGHTNESS, 0, 0);
        }
    }

    if (!linker_ok) {
        rgb_matrix_wls_indicator();
    }
    rgb_matrix_blink_task(led_min, led_max);
    stock_rgb_battery_task();
    return true;
}

void hs_reset_settings(void) {
    eeconfig_init();
    eeconfig_update_rgb_matrix_default();
    eeconfig_read_keymap(&keymap_config);

    if (hs_reset_settings_user()) {
        keyboard_post_init_kb();
    }
}

void lpwr_wakeup_hook(void) {
    if (wireless_get_current_devs() == DEVS_USB && USB_DRIVER.state == USB_STOP) {
        usb_power_connect();
        restart_usb_driver(&USBD1);
        wireless_devs_change(!DEVS_USB, DEVS_USB, false);
    }

    battery_process_time = 0;
    snaptap_reset();

    hs_mode_scan(false, confinfo.devs, confinfo.last_btdevs);
    gpio_write_pin_high(LED_POWER_EN_PIN);
    gpio_write_pin_high(HS_LED_BOOSTING_PIN);
    gpio_set_pin_input_high(HS_ENCODERS_PAD_A);
    gpio_set_pin_input_high(HS_ENCODERS_PAD_B);
}

// on cable power the stock firmware runs the backlight at full brightness
static void hs_usb_charing_switch(void) {
    static bool boosted = false;
    if (charging_state) {
        if (!boosted) {
            start_hsv = rgb_matrix_get_hsv();
            rgb_matrix_sethsv_noeeprom(start_hsv.h, start_hsv.s, RGB_MATRIX_MAXIMUM_BRIGHTNESS);
        }
        boosted = true;
    } else {
        if (boosted) {
            rgb_matrix_sethsv(start_hsv.h, start_hsv.s, start_hsv.v);
        }
        boosted = false;
    }
}

// shows the connection key in its colour for a moment after connecting
static void hs_rgb_blink_hook_user(void) {
    static uint32_t connect_ok_time = 0;

    if (wireless_get_current_devs() == DEVS_USB) {
        if (USB_DRIVER.state == USB_ACTIVE) {
            if (!linker_ok) {
                if (timer_elapsed32(connect_ok_time) < HS_SUCCEED_TIME) {
                    rgb_matrix_set_color(HS_RGB_BLINK_INDEX_USB, HS_LBACK_COLOR_USB);
                } else {
                    linker_ok       = true;
                    connect_ok_time = timer_read32();
                }
            }
        } else {
            linker_ok       = false;
            connect_ok_time = timer_read32();
        }
        return;
    }

    switch (*md_getp_state()) {
        case MD_STATE_DISCONNECTED:
        case MD_STATE_PAIRING:
            linker_ok       = false;
            connect_ok_time = timer_read32();
            break;
        case MD_STATE_CONNECTED:
            if (!linker_ok) {
                if (timer_elapsed32(connect_ok_time) < HS_SUCCEED_TIME) {
                    switch (wireless_get_current_devs()) {
                        case DEVS_2G4: rgb_matrix_set_color(HS_RGB_BLINK_INDEX_2G4, HS_LBACK_COLOR_2G4); break;
                        case DEVS_BT1: rgb_matrix_set_color(HS_RGB_BLINK_INDEX_BT1, HS_LBACK_COLOR_BT1); break;
                        case DEVS_BT2: rgb_matrix_set_color(HS_RGB_BLINK_INDEX_BT2, HS_LBACK_COLOR_BT2); break;
                        case DEVS_BT3: rgb_matrix_set_color(HS_RGB_BLINK_INDEX_BT3, HS_LBACK_COLOR_BT3); break;
                    }
                } else {
                    linker_ok       = true;
                    connect_ok_time = timer_read32();
                }
            }
            break;
        default:
            break;
    }
}
