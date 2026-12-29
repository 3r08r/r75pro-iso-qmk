// Copyright 2024 sdk66 (@sdk66)
// SPDX-License-Identifier: GPL-2.0-or-later
// Royal Kludge R75 Pro ISO, from the vendor's R75 Pro sources.

#pragma once

#define USB_POWER_EN_PIN B1    // USB enable
#define LED_POWER_EN_PIN A5    // LED supply
#define HS_BAT_CABLE_PIN A7    // cable detect
#define HS_LED_BOOSTING_PIN D2 // LED boost converter
#define VIA_FIRMWARE_VERSION DEVICE_VER

#define BAT_FULL_PIN A15
#define BAT_FULL_STATE 1

#define MM_BT_DEF_PIN C14  // mode switch
#define MM_2G4_DEF_PIN C15
#define MD_BT1_NAME "R75Pro"
#define MD_BT2_NAME "R75Pro"
#define MD_BT3_NAME "R75Pro"
// must not contain "R75": the host tools tell the cable from the dongle by that
#define MD_DONGLE_PRODUCT "RK2.4G Dongle"

/* connection indicators: LED index and colour */
#define HS_RGB_BLINK_INDEX_BT1 49
#define HS_RGB_BLINK_INDEX_BT2 48
#define HS_RGB_BLINK_INDEX_BT3 47
#define HS_RGB_BLINK_INDEX_2G4 40
#define HS_RGB_BLINK_INDEX_USB 45
#define HS_LBACK_COLOR_BT1 RGB_RED
#define HS_LBACK_COLOR_BT2 RGB_BLUE
#define HS_LBACK_COLOR_BT3 RGB_GREEN
#define HS_LBACK_COLOR_2G4 RGB_WHITE
#define HS_LBACK_COLOR_USB RGB_WHITE
#define HS_PAIR_COLOR_BT1 RGB_RED
#define HS_PAIR_COLOR_BT2 RGB_BLUE
#define HS_PAIR_COLOR_BT3 RGB_GREEN
#define HS_PAIR_COLOR_2G4 RGB_WHITE
#define HS_PAIR_COLOR_USB RGB_WHITE
#define HS_SUCCEED_TIME (2 * 1000)

/* battery */
#define BATTERY_CAPACITY_LOW 15
#define BATTERY_CAPACITY_STOP 0
#define RGB_MATRIX_BAT_INDEX_MAP {24, 25, 26, 27, 28, 29, 30, 31, 32, 33} // keys 1..0
#define RGB_MATRIX_BAT_VAL 150

#define USB_POWER_DOWN_DELAY 7000

#define RGB_MATRIX_BLINK_INDEX_ALL 0xFF
#define RGB_MATRIX_BLINK_INDEX_BAT 250
#define RGB_MATRIX_BLINK_INDEX_IND 251
#define RGB_MATRIX_BLINK_COUNT 5
#define HS_MATRIX_BLINK_INDEX_BAT 1
#define HS_RGB_BLINK_INDEX_SYS_WIN 52
#define HS_RGB_BLINK_INDEX_SYS_MAC 53

/* indicator LEDs beside the matrix */
#define LED_PIN_ON_STATE 0
#define LED_CAPS_PIN C4
#define LED_WIN_PIN B9
#define LED_CHARING_PIN B8

/* knob */
#define HS_ENCODERS_PAD_A B6
#define HS_ENCODERS_PAD_B B7
#define ENCODER_MAP_KEY_DELAY 1
#define LP_PAL_EVENT_MODE PAL_EVENT_MODE_FALLING_EDGE
#define ENCODER_DEFAULT_POS 0x3
#define ENCODER_RESOLUTION 4

/* radio module UART */
#define UART_DRIVER SD3
#define UART_TX_PIN C10
#define UART_TX_PAL_MODE 7
#define UART_RX_PIN C11
#define UART_RX_PAL_MODE 7

/* settings on the external SPI flash */
#define SPI_DRIVER SPIDQ
#define SPI_SCK_PIN B3
#define SPI_MOSI_PIN B5
#define SPI_MISO_PIN B4
#define EXTERNAL_FLASH_SPI_SLAVE_SELECT_PIN C12
#define WEAR_LEVELING_LOGICAL_SIZE (WEAR_LEVELING_BACKING_SIZE / 2)

/* radio module: wait this long for its acknowledgement before sending a packet again. With the
 * stock 10 ms about 3 in 1000 replies arrived twice over the dongle, which throws VIA off. */
#define MD_SNED_PKT_TIMEOUT 30

/* RGB matrix */
#define WS2812_BYTE_ORDER WS2812_BYTE_ORDER_GRB
#define RGB_MATRIX_FRAMEBUFFER_EFFECTS
#define RGB_MATRIX_KEYPRESSES
#define WS2812_SPI_DRIVER SPIDM2
#define WS2812_SPI_DIVISOR 32

/* keyboard settings: confinfo (4 bytes), one colour choice per cycled effect (16 bytes) and
 * the colour profiles (lights_saved_t, 739 bytes) */
#define EECONFIG_KB_DATA_SIZE (4 + 16 + 739)
