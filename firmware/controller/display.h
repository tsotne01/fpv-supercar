/**
 * fpv-supercar — controller display abstraction.
 *
 * controller.ino fills a DashState; display.cpp renders it on whichever
 * backend DISPLAY_MODE selects. Every backend is non-blocking per call:
 * text displays push at most one changed line per call, 7-segment displays
 * are multiplexed from a Timer2 interrupt so radio TX can't cause flicker.
 */
#ifndef FPV_CONTROLLER_DISPLAY_H
#define FPV_CONTROLLER_DISPLAY_H

#include <Arduino.h>

/** What the dashboard shows, most important first. */
enum DashStatus : uint8_t {
  DASH_OK = 0,
  DASH_NO_RADIO,     // LoRa module not answering on SPI
  DASH_LINK_LOST,    // no telemetry for LINK_LOST_MS
  DASH_CAR_FAILSAFE, // car reports failsafe latched
  DASH_ESTOP,        // stick pulled to e-stop (local or confirmed by car)
  DASH_BUMPER,       // car's front bumper switch fired
  DASH_OBSTACLE,     // car is braking for an obstacle
  DASH_ARMING,       // car's ESC arming window
  DASH_LOCKOUT,      // car waits for throttle stick = 0
};

/** Gesture confirmation shown briefly after a button action. */
enum DashToast : uint8_t {
  TOAST_NONE = 0,
  TOAST_HEADLIGHTS,
  TOAST_ASSIST,
  TOAST_SPOILER,
};

struct DashState {
  DashStatus status;
  bool linkOk;
  uint8_t throttlePct;  // car-applied when linked, else local command
  uint8_t limitPct;     // local speed-limit pot, 30..100
  uint8_t speedMode;    // FPV_SPEED_MODE_*
  uint16_t obstacleCm;  // FPV_OBSTACLE_NONE when unknown / clear
  int8_t carRssi;       // RSSI the car measured on our packets
  int16_t localRssi;    // RSSI we measured on the car's telemetry
  int16_t tempX10;      // FPV_TEMP_UNKNOWN when unavailable
  bool headlights;
  bool obstacleAssist;
  bool spoilerOverride;
  DashToast toast;      // TOAST_NONE when nothing to confirm
  bool toastOn;         // new state of the toggled feature
};

void displayBegin();
void displayUpdate(const DashState& dash, uint32_t now);

#endif  // FPV_CONTROLLER_DISPLAY_H
