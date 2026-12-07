/**
 * fpv-supercar — car configuration (Arduino Nano: ATmega328P or LGT8F328P).
 *
 * Every tunable lives here so car.ino never needs editing for a new build.
 * Pin numbers are Arduino pin numbers (D3 = 3, A0 = A0).
 */
#ifndef FPV_CAR_CONFIG_H
#define FPV_CAR_CONFIG_H

#include <Arduino.h>

// ===========================================================================
// Pin map (see firmware/README.md for wiring and level shifting)
// ===========================================================================
// D0/D1: USB serial (debug/upload), never reused.
// LoRa Ra-02 (SX1278) on hardware SPI. SCK/MISO/MOSI are fixed by the MCU.
#define PIN_LORA_SCK 13
#define PIN_LORA_MISO 12
#define PIN_LORA_MOSI 11
#define PIN_LORA_NSS 10
#define PIN_LORA_RST 9
#define PIN_LORA_DIO0 2  // RxDone flag, polled (no interrupt handler needed)

#define PIN_ESC 3            // brushless ESC signal (servo PWM)
#define PIN_BUMPER 4         // V-156-1C25 micro-switch, COM->GND, NO->D4
#define PIN_STEER_SERVO 5    // TowerPro MG90S, front Ackermann linkage
#define PIN_SPOILER_SERVO 6  // SG90, rear active wing
#define PIN_US_TRIG 7        // HC-SR04 trigger
#define PIN_US_ECHO 8        // HC-SR04 echo
#define PIN_HEADLIGHTS A0    // front LEDs (use a transistor above ~20 mA)
#define PIN_BRAKE_LED A1     // rear brake / status LED

// Optional DHT22 temperature sensor (telemetry temp_c_x10). 0 = not fitted.
#define USE_DHT22 0
#define PIN_DHT22 A2  // needs a 10k pull-up to 5V if the module lacks one
// Free for future use: A3, A4/A5 (I2C), A6/A7 (analog-only, e.g. battery).

// ===========================================================================
// Radio
// ===========================================================================
// 1 MHz SPI is plenty for 7-11 byte packets and stays clean through the
// resistor-divider level shifters recommended in the README.
#define LORA_SPI_HZ 1000000L
#define RADIO_RETRY_MS 1000  // retry LoRa.begin() if the module is missing

// No valid control packet for this long -> throttle cut, steering centred.
#define FAILSAFE_TIMEOUT_MS 450

// ===========================================================================
// ESC (forward-only, e.g. Nuvoton MS51 based)
// ===========================================================================
#define ESC_PULSE_OFF_US 1000      // stopped / arming pulse
#define ESC_PULSE_MIN_RUN_US 1060  // first pulse that actually spins the motor
#define ESC_PULSE_MAX_US 2000      // full throttle
#define ESC_ARM_TIME_MS 3000       // hold OFF pulse after boot so the ESC arms

// Throttle slew limits protect 3D-printed PLA gears from shock loads.
// Units: percent of full throttle per second.
#define THROTTLE_RAMP_UP_PCT_PER_S 120    // 0 -> 100 % in ~0.8 s
#define THROTTLE_RAMP_DOWN_PCT_PER_S 300  // normal lift-off, still smooth
// After failsafe / bumper / e-stop the stick must return below this before
// the car accepts throttle again, so it never lurches off on reconnect.
#define THROTTLE_REARM_MAX_PCT 5

// ===========================================================================
// Steering servo (MG90S)
// ===========================================================================
#define STEER_CENTER_DEG 90  // mechanical centre of the linkage
#define STEER_TRIM_DEG 0     // fine trim, +/- a few degrees
#define STEER_MIN_DEG 70     // full left limit (matches +/-20 deg physical wheel/skirt clearance)
#define STEER_MAX_DEG 110    // full right limit
#define STEER_REVERSE 0      // 1 if the servo turns the wrong way

// Pulse width at 0 and 180 degrees (Arduino Servo library defaults).
#define SERVO_US_AT_0_DEG 544
#define SERVO_US_AT_180_DEG 2400

// ===========================================================================
// Active rear spoiler (SG90)
// ===========================================================================
#define SPOILER_DOWN_DEG 85       // low drag (cruise: horizontal -X arm -> 0 deg flush Kamm flap)
#define SPOILER_UP_DEG 97         // downforce (~10 deg flap, well inside 4-bar stroke)
#define SPOILER_AIRBRAKE_DEG 106  // air-brake (~18 deg flap, avoids over-centre lockup)
#define SPOILER_UP_ABOVE_PCT 60   // raise when applied throttle >= this
#define SPOILER_DOWN_BELOW_PCT 45 // lower when <= this (hysteresis)
#define SPOILER_BRAKE_DROP_PCT 25 // decel this far below current = braking
#define SPOILER_AIRBRAKE_MIN_PCT 25  // ignore cuts from low speed
#define SPOILER_AIRBRAKE_HOLD_MS 700

// ===========================================================================
// HC-SR04 obstacle assist
// ===========================================================================
#define US_PING_INTERVAL_MS 60  // HC-SR04 needs >= 60 ms between pings
// pulseIn() cap: 15 ms ~ 2.5 m range and bounds how long loop() can stall.
#define US_ECHO_TIMEOUT_US 15000UL
#define US_US_PER_CM 58          // round-trip time per cm at ~20 C
#define OBSTACLE_STOP_CM 35      // closer than this: throttle cut
#define OBSTACLE_SLOW_CM 80      // between STOP and SLOW: linear throttle cap

// ===========================================================================
// Bumper, LEDs, telemetry, debug
// ===========================================================================
#define BUMPER_HOLD_MS 1000         // keep throttle cut this long after release
#define LED_ACTIVE_LEVEL HIGH       // LOW if LEDs are wired to 5V (sinking)
#define DHT_READ_INTERVAL_MS 2500   // DHT22 needs >= 2 s between reads
#define DHT_MAX_FAILS 3             // report FPV_TEMP_UNKNOWN after this many
#define DEBUG_SERIAL 0              // 1: print a status line every second
#define SERIAL_BAUD 115200

// ===========================================================================
// Compile-time sanity checks
// ===========================================================================
#if defined(__LGT8F__) && F_CPU > 16000000L
// The Servo library converts its 20 ms frame to timer ticks in 16 bits; at
// 32 MHz that overflows and servos/ESC get refreshed at ~280 Hz instead.
#error "LGT8F328P: set Tools > Clock Divider = 2 (16 MHz) for the car firmware"
#endif
static_assert(STEER_MIN_DEG < STEER_CENTER_DEG + STEER_TRIM_DEG &&
                  STEER_CENTER_DEG + STEER_TRIM_DEG < STEER_MAX_DEG,
              "steering centre (+trim) must lie between min and max");
static_assert(OBSTACLE_STOP_CM < OBSTACLE_SLOW_CM, "OBSTACLE_STOP_CM < OBSTACLE_SLOW_CM");
static_assert(SPOILER_DOWN_BELOW_PCT < SPOILER_UP_ABOVE_PCT, "spoiler hysteresis inverted");
static_assert(ESC_PULSE_OFF_US < ESC_PULSE_MIN_RUN_US &&
                  ESC_PULSE_MIN_RUN_US < ESC_PULSE_MAX_US,
              "ESC pulse range inverted");

/** True when no two used pins (>= 0) are equal; -1 marks "not used". */
constexpr bool fpvPinsUnique(const int8_t* p, uint8_t n, uint8_t i, uint8_t j) {
  return (i + 1 >= n)                   ? true
         : (j >= n)                     ? fpvPinsUnique(p, n, i + 1, i + 2)
         : (p[i] >= 0 && p[i] == p[j]) ? false
                                        : fpvPinsUnique(p, n, i, j + 1);
}

constexpr int8_t kCarUsedPins[] = {
    0, 1,  // USB serial
    PIN_LORA_SCK, PIN_LORA_MISO, PIN_LORA_MOSI, PIN_LORA_NSS, PIN_LORA_RST, PIN_LORA_DIO0,
    PIN_ESC, PIN_BUMPER, PIN_STEER_SERVO, PIN_SPOILER_SERVO, PIN_US_TRIG, PIN_US_ECHO,
    (int8_t)PIN_HEADLIGHTS, (int8_t)PIN_BRAKE_LED,
#if USE_DHT22
    (int8_t)PIN_DHT22,
#endif
};
static_assert(fpvPinsUnique(kCarUsedPins, sizeof(kCarUsedPins), 0, 1),
              "car/config.h: two functions share the same pin");

#endif  // FPV_CAR_CONFIG_H
