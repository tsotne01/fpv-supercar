/**
 * fpv-supercar — handheld controller configuration
 * (Arduino Nano: ATmega328P or LGT8F328P).
 *
 * Pick a display with DISPLAY_MODE below; the pin map adapts and a
 * compile-time check refuses any build where two functions share a pin.
 */
#ifndef FPV_CONTROLLER_CONFIG_H
#define FPV_CONTROLLER_CONFIG_H

#include <Arduino.h>

// ===========================================================================
// Display selection
// ===========================================================================
#define DISPLAY_NONE 0
#define DISPLAY_SERIAL 1        // text dashboard on USB serial (115200 baud)
#define DISPLAY_OLED_SSD1306 2  // 0.96" 128x64 I2C OLED on A4/A5 (U8g2 / U8x8)
#define DISPLAY_TFT_ST7735 3    // 1.8" 160x128 SPI TFT sharing SPI with LoRa
#define DISPLAY_7SEG_5461AS 4   // 4-digit 5461AS, segments via one 74HC595
#define DISPLAY_7SEG_3DIGIT 5   // 3 digits of a 5461AS, direct drive, no IC

#ifndef DISPLAY_MODE
#define DISPLAY_MODE DISPLAY_OLED_SSD1306
#endif

// ===========================================================================
// Pin budget (Nano): D0/D1 serial; D2,D9-D13 LoRa; A0-A2 joystick + pot.
// Left over: D3-D8, A3-A5 (digital) and A6/A7 (analog input ONLY).
// A 4-digit 7-segment needs 7 segments + 4 digits = 11 pins direct, more
// than remain, hence the 74HC595 option or the 3-digit option below, which
// frees D2 (LoRa DIO0 -> register polling) and D3 (button -> A6).
// ===========================================================================
// D0/D1: USB serial, never reused.
#define PIN_LORA_SCK 13
#define PIN_LORA_MISO 12
#define PIN_LORA_MOSI 11
#define PIN_LORA_NSS 10
#define PIN_LORA_RST 9

#define PIN_JOY_Y A0  // throttle axis
#define PIN_JOY_X A1  // steering axis
#define PIN_POT A2    // speed-limit potentiometer (30-100 %)

#if DISPLAY_MODE == DISPLAY_7SEG_3DIGIT
#define PIN_LORA_DIO0 -1  // not wired: RX by polling, frees D2
#define PIN_JOY_BTN A6    // analog-only pin: add external 10k pull-up to 5V
#define JOY_BTN_ANALOG 1
#else
#define PIN_LORA_DIO0 2   // RxDone, polled (no interrupt)
#define PIN_JOY_BTN 3     // joystick push button to GND, INPUT_PULLUP
#define JOY_BTN_ANALOG 0
#endif

// --- OLED SSD1306 (I2C, fixed hardware pins A4 = SDA, A5 = SCL) -----------
#define OLED_I2C_SDA A4
#define OLED_I2C_SCL A5
#define OLED_I2C_HZ 400000L

// --- TFT ST7735 (shares SCK D13 / MOSI D11 with LoRa; MISO unused) --------
#define TFT_CS 7
#define TFT_DC 8
#define TFT_RST 6        // or -1 if tied to the Nano RESET pin
#define TFT_ROTATION 1   // landscape 160x128
#define TFT_INIT_TAB INITR_BLACKTAB  // try INITR_GREENTAB if colours/offsets are off

// --- 4-digit 5461AS via 74HC595 (QA..QG = segments a..g, QH = dp) ----------
#define SR_DATA 4
#define SR_CLOCK 5
#define SR_LATCH 6
#define SEG4_DIGIT_1 7  // leftmost
#define SEG4_DIGIT_2 8
#define SEG4_DIGIT_3 A3
#define SEG4_DIGIT_4 A4

// --- 3-digit direct drive (5461AS digit 4 left unconnected) ---------------
#define SEG3_A 4
#define SEG3_B 5
#define SEG3_C 6
#define SEG3_D 7
#define SEG3_E 8
#define SEG3_F A3
#define SEG3_G A4
#define SEG3_DIGIT_1 2  // freed from LoRa DIO0
#define SEG3_DIGIT_2 3  // freed from the joystick button
#define SEG3_DIGIT_3 A5

// 5461AS is common-cathode: digit pin LOW = digit on, segment HIGH = lit.
// Set SEG_DIGIT_ACTIVE_LOW to 0 if digits are driven through NPN transistors.
#define SEG_DIGIT_ACTIVE_LOW 1
#define SEG_SEGMENT_ACTIVE_HIGH 1
#define SEG_DIGIT_REFRESH_HZ 1000  // Timer2 ISR rate; frame = this / digits
#define SEG_SHOW_OBSTACLE_CM 100   // show "d 42" when closer than this

// ===========================================================================
// Joystick / pot calibration (10-bit ADC counts, 0..1023)
// ===========================================================================
#define ADC_MAX 1023
#define JOY_Y_INVERT 0       // 1 if pushing forward lowers the reading
#define JOY_X_INVERT 0       // 1 if pushing right lowers the reading
#define JOY_Y_CENTER 512     // fallback centre if auto-centre is rejected
#define JOY_X_CENTER 512
#define JOY_Y_MAX 1023       // reading at full forward
#define JOY_X_MIN 0          // reading at full left
#define JOY_X_MAX 1023       // reading at full right
#define JOY_AUTO_CENTER 1    // sample centre at boot (hands off the stick!)
#define JOY_AUTO_CENTER_TOLERANCE 80  // reject boot sample this far off 512
#define JOY_DEADZONE 30      // counts around centre treated as zero
#define JOY_ESTOP_PULL 400   // pull back this far below centre = E-STOP
#define POT_INVERT 0
#define POT_RAW_MIN 0
#define POT_RAW_MAX 1023
#define INPUT_SAMPLE_MS 10

// Button gestures: click = headlights, double-click = spoiler override,
// long press = obstacle assist on/off.
#define BTN_DEBOUNCE_MS 25
#define BTN_DOUBLE_CLICK_MS 300
#define BTN_LONG_PRESS_MS 800
#define BTN_ANALOG_THRESHOLD 300  // A6 reading below this = pressed
#define DEFAULT_HEADLIGHTS 0
#define DEFAULT_OBSTACLE_ASSIST 1
#define TOAST_MS 1200             // how long a gesture confirmation shows

// ===========================================================================
// Link timing
// ===========================================================================
// Airtime at SF7 / 250 kHz / CR4/5: control (7 B) ~18 ms, telemetry
// (11 B) ~21 ms. Every Nth packet asks for telemetry and the controller then
// listens before sending again, so the half-duplex link never collides:
//   cycle ~ 18+30 + 18+30 + 18+~45  ~= 160 ms per telemetry frame,
//   worst control gap ~65 ms, well inside the car's 450 ms failsafe.
#define LORA_SPI_HZ 1000000L
#define CONTROL_TX_GAP_MS 30         // idle gap after each control packet
#define TELEMETRY_EVERY_N_PACKETS 3  // -> telemetry roughly every 150 ms
#define TELEMETRY_WINDOW_MS 70       // max wait for the car's reply
#define LINK_LOST_MS 600             // no telemetry this long -> "FAIL"
#define RADIO_RETRY_MS 1000

#define DISPLAY_REFRESH_MS 100
#define SERIAL_BAUD 115200

// ===========================================================================
// Compile-time sanity checks
// ===========================================================================
#if DISPLAY_MODE < DISPLAY_NONE || DISPLAY_MODE > DISPLAY_7SEG_3DIGIT
#error "DISPLAY_MODE must be one of the DISPLAY_* values above"
#endif
static_assert(JOY_ESTOP_PULL > JOY_DEADZONE, "E-stop pull must exceed the deadzone");
static_assert(TELEMETRY_EVERY_N_PACKETS >= 1, "TELEMETRY_EVERY_N_PACKETS >= 1");
static_assert(TELEMETRY_WINDOW_MS + CONTROL_TX_GAP_MS < 400,
              "link cycle must stay well inside the car's 450 ms failsafe");

/** True when no two used pins (>= 0) are equal; -1 marks "not used". */
constexpr bool fpvPinsUnique(const int8_t* p, uint8_t n, uint8_t i, uint8_t j) {
  return (i + 1 >= n)                   ? true
         : (j >= n)                     ? fpvPinsUnique(p, n, i + 1, i + 2)
         : (p[i] >= 0 && p[i] == p[j]) ? false
                                        : fpvPinsUnique(p, n, i, j + 1);
}

constexpr int8_t kControllerUsedPins[] = {
    0, 1,  // USB serial
    PIN_LORA_SCK, PIN_LORA_MISO, PIN_LORA_MOSI, PIN_LORA_NSS, PIN_LORA_RST, PIN_LORA_DIO0,
    (int8_t)PIN_JOY_Y, (int8_t)PIN_JOY_X, (int8_t)PIN_POT, (int8_t)PIN_JOY_BTN,
#if DISPLAY_MODE == DISPLAY_OLED_SSD1306
    (int8_t)OLED_I2C_SDA, (int8_t)OLED_I2C_SCL,
#elif DISPLAY_MODE == DISPLAY_TFT_ST7735
    TFT_CS, TFT_DC, TFT_RST,
#elif DISPLAY_MODE == DISPLAY_7SEG_5461AS
    SR_DATA, SR_CLOCK, SR_LATCH,
    (int8_t)SEG4_DIGIT_1, (int8_t)SEG4_DIGIT_2, (int8_t)SEG4_DIGIT_3, (int8_t)SEG4_DIGIT_4,
#elif DISPLAY_MODE == DISPLAY_7SEG_3DIGIT
    SEG3_A, SEG3_B, SEG3_C, SEG3_D, SEG3_E, (int8_t)SEG3_F, (int8_t)SEG3_G,
    SEG3_DIGIT_1, SEG3_DIGIT_2, (int8_t)SEG3_DIGIT_3,
#endif
};
static_assert(fpvPinsUnique(kControllerUsedPins, sizeof(kControllerUsedPins), 0, 1),
              "controller/config.h: two functions share the same pin");

#endif  // FPV_CONTROLLER_CONFIG_H
