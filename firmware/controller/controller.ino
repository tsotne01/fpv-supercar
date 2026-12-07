/**
 * fpv-supercar — handheld controller firmware.
 *
 * Board: Arduino Nano (ATmega328P) or LGT8F328P USB-C Nano clone @ 16 MHz.
 * Libraries: arduino-LoRa (sandeepmistry) + the display library chosen in
 * config.h (U8g2 for the OLED, Adafruit ST7735 + GFX for the TFT).
 *
 * Inputs: joystick Y = throttle (forward only; pull fully back = E-STOP),
 * joystick X = steering, pot = speed limit 30-100 % (ECO / SPORT / RACE).
 * Button: click = headlights, double-click = spoiler override,
 * long press = obstacle assist on/off.
 *
 * Link: a control packet every ~50 ms; every Nth one requests telemetry and
 * the controller listens for the car's reply before transmitting again.
 */
#include <SPI.h>
#include <LoRa.h>

#include "config.h"
#include "display.h"
#include "protocol.h"

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------
static bool g_radioOk = false;
static uint32_t g_radioRetryMs = 0;
static uint32_t g_lastTxMs = 0;
static uint8_t g_txSeq = 0;
static uint8_t g_txSinceRequest = 0;
static bool g_awaitingTlm = false;

static TelemetryPacket g_tlm;
static bool g_haveTlm = false;
static uint32_t g_lastTlmMs = 0;
static int16_t g_localRssi = 0;

static uint16_t g_yCenter = JOY_Y_CENTER;
static uint16_t g_xCenter = JOY_X_CENTER;
static uint16_t g_potFilt16 = 0;  // pot EMA, scaled by 16
static uint32_t g_lastInputMs = 0;

static uint8_t g_throttle = 0;     // 0..255
static int8_t g_steering = 0;      // -100..100
static uint8_t g_limitPct = FPV_SPEED_LIMIT_MIN_PCT;
static bool g_estop = false;

static bool g_headlights = DEFAULT_HEADLIGHTS;
static bool g_obstacleAssist = DEFAULT_OBSTACLE_ASSIST;
static bool g_spoilerOverride = false;
static DashToast g_toast = TOAST_NONE;
static bool g_toastOn = false;
static uint32_t g_toastMs = 0;

static bool g_btnRaw = false;
static bool g_btnStable = false;
static uint32_t g_btnChangeMs = 0;
static uint32_t g_btnPressMs = 0;
static uint32_t g_btnReleaseMs = 0;
static bool g_btnLongFired = false;
static uint8_t g_btnClicks = 0;

// ---------------------------------------------------------------------------
// Inputs
// ---------------------------------------------------------------------------

static uint16_t readAxis(uint8_t pin, bool invert) {
  const uint16_t raw = (uint16_t)analogRead(pin);
  return invert ? (uint16_t)(ADC_MAX - raw) : raw;
}

/** Sample the resting stick; fall back to config if it looks deflected. */
static uint16_t calibrateCenter(uint8_t pin, bool invert, uint16_t fallback) {
#if JOY_AUTO_CENTER
  uint32_t sum = 0;
  for (uint8_t i = 0; i < 16; i++) sum += readAxis(pin, invert);
  const uint16_t avg = (uint16_t)(sum / 16);
  const int16_t offset = (int16_t)avg - (int16_t)((ADC_MAX + 1) / 2);
  if (abs(offset) <= JOY_AUTO_CENTER_TOLERANCE) return avg;
#else
  (void)pin;
  (void)invert;
#endif
  return fallback;
}

/** Forward-only throttle; pulling hard back raises the E-STOP flag. */
static void readThrottle() {
  const int16_t dy = (int16_t)readAxis(PIN_JOY_Y, JOY_Y_INVERT) - (int16_t)g_yCenter;
  g_estop = dy < -JOY_ESTOP_PULL;
  if (dy <= JOY_DEADZONE) {
    g_throttle = 0;
    return;
  }
  int32_t span = (int32_t)JOY_Y_MAX - g_yCenter - JOY_DEADZONE;
  if (span < 1) span = 1;
  const int32_t t = (int32_t)(dy - JOY_DEADZONE) * 255 / span;
  g_throttle = (uint8_t)constrain(t, 0, 255);
}

static void readSteering() {
  const int16_t dx = (int16_t)readAxis(PIN_JOY_X, JOY_X_INVERT) - (int16_t)g_xCenter;
  int32_t s = 0;
  if (dx > JOY_DEADZONE) {
    int32_t span = (int32_t)JOY_X_MAX - g_xCenter - JOY_DEADZONE;
    if (span < 1) span = 1;
    s = (int32_t)(dx - JOY_DEADZONE) * 100 / span;
  } else if (dx < -JOY_DEADZONE) {
    int32_t span = (int32_t)g_xCenter - JOY_X_MIN - JOY_DEADZONE;
    if (span < 1) span = 1;
    s = (int32_t)(dx + JOY_DEADZONE) * 100 / span;
  }
  g_steering = (int8_t)constrain(s, FPV_STEERING_MIN, FPV_STEERING_MAX);
}

static uint16_t readPotRaw() {
  const uint16_t raw = readAxis(PIN_POT, POT_INVERT);
  // min/max instead of constrain(): no "unsigned < 0" warning when MIN is 0.
  return min(max(raw, (uint16_t)POT_RAW_MIN), (uint16_t)POT_RAW_MAX);
}

/** Pot reading (POT_RAW_MIN..MAX) -> speed limit 30..100 %. */
static uint8_t potToPct(uint16_t raw) {
  return (uint8_t)(FPV_SPEED_LIMIT_MIN_PCT +
                   (uint32_t)(raw - POT_RAW_MIN) *
                       (FPV_SPEED_LIMIT_MAX_PCT - FPV_SPEED_LIMIT_MIN_PCT) /
                       (POT_RAW_MAX - POT_RAW_MIN));
}

/** EMA + 2 % hysteresis so the speed cap doesn't flicker between values. */
static void readSpeedLimit() {
  const int32_t target = (int32_t)readPotRaw() << 4;
  g_potFilt16 = (uint16_t)(g_potFilt16 + (target - (int32_t)g_potFilt16) / 8);
  const uint8_t pct = potToPct(g_potFilt16 >> 4);
  const int16_t delta = (int16_t)pct - (int16_t)g_limitPct;
  if (abs(delta) >= 2 || pct == FPV_SPEED_LIMIT_MIN_PCT || pct == FPV_SPEED_LIMIT_MAX_PCT) {
    g_limitPct = pct;
  }
}

static void readInputs(uint32_t now) {
  if (now - g_lastInputMs < INPUT_SAMPLE_MS) return;
  g_lastInputMs = now;
  readThrottle();
  readSteering();
  readSpeedLimit();
}

// ---------------------------------------------------------------------------
// Button gestures
// ---------------------------------------------------------------------------

static bool buttonRawPressed() {
#if JOY_BTN_ANALOG
  return analogRead(PIN_JOY_BTN) < BTN_ANALOG_THRESHOLD;  // A6/A7: no digital
#else
  return digitalRead(PIN_JOY_BTN) == LOW;
#endif
}

static void showToast(DashToast toast, bool on, uint32_t now) {
  g_toast = toast;
  g_toastOn = on;
  g_toastMs = now;
}

static void updateButton(uint32_t now) {
  const bool raw = buttonRawPressed();
  if (raw != g_btnRaw) {
    g_btnRaw = raw;
    g_btnChangeMs = now;
  }
  if (raw != g_btnStable && now - g_btnChangeMs >= BTN_DEBOUNCE_MS) {
    g_btnStable = raw;
    if (raw) {
      g_btnPressMs = now;
      g_btnLongFired = false;
    } else if (!g_btnLongFired) {
      g_btnClicks++;
      g_btnReleaseMs = now;
    }
  }

  if (g_btnStable && !g_btnLongFired && now - g_btnPressMs >= BTN_LONG_PRESS_MS) {
    g_btnLongFired = true;
    g_btnClicks = 0;
    g_obstacleAssist = !g_obstacleAssist;
    showToast(TOAST_ASSIST, g_obstacleAssist, now);
  }

  // Wait out the double-click window before deciding single vs double.
  if (!g_btnStable && g_btnClicks > 0 && now - g_btnReleaseMs >= BTN_DOUBLE_CLICK_MS) {
    if (g_btnClicks >= 2) {
      g_spoilerOverride = !g_spoilerOverride;
      showToast(TOAST_SPOILER, g_spoilerOverride, now);
    } else {
      g_headlights = !g_headlights;
      showToast(TOAST_HEADLIGHTS, g_headlights, now);
    }
    g_btnClicks = 0;
  }
}

// ---------------------------------------------------------------------------
// Radio
// ---------------------------------------------------------------------------

static bool radioInit() {
  LoRa.setPins(PIN_LORA_NSS, PIN_LORA_RST, PIN_LORA_DIO0);
  LoRa.setSPIFrequency(LORA_SPI_HZ);
  if (!LoRa.begin(FPV_LORA_FREQUENCY_HZ)) return false;
  LoRa.setSignalBandwidth(FPV_LORA_BANDWIDTH_HZ);
  LoRa.setSpreadingFactor(FPV_LORA_SPREADING_FACTOR);
  LoRa.setCodingRate4(FPV_LORA_CODING_RATE_DENOM);
  LoRa.setPreambleLength(FPV_LORA_PREAMBLE_LENGTH);
  LoRa.setSyncWord(FPV_LORA_SYNC_WORD);
  LoRa.setTxPower(FPV_LORA_TX_POWER_DBM);  // Ra-02 uses the PA_BOOST pin
  LoRa.enableCrc();
#if PIN_LORA_DIO0 >= 0
  LoRa.receive();  // continuous RX, DIO0 = RxDone
#endif
  return true;
}

/** Copy exactly `len` bytes of the current packet into buf; drain the rest. */
static bool radioReadExact(int size, uint8_t* buf, uint8_t len) {
  const bool ok = (size == (int)len);
  uint8_t i = 0;
  while (LoRa.available()) {
    const int b = LoRa.read();
    if (ok && i < len) buf[i] = (uint8_t)b;
    i++;
  }
  return ok;
}

static void pollTelemetry(uint32_t now) {
  if (!g_radioOk) return;
#if PIN_LORA_DIO0 >= 0
  if (digitalRead(PIN_LORA_DIO0) == LOW) return;
  const int size = LoRa.parsePacket();
#else
  // No DIO0: parsePacket() checks the IRQ register and re-arms single RX.
  const int size = LoRa.parsePacket();
  if (size == 0) return;
#endif

  TelemetryPacket t;
  if (radioReadExact(size, reinterpret_cast<uint8_t*>(&t), sizeof(t)) &&
      fpvVerify(t, FPV_MAGIC_TELEMETRY)) {
    g_tlm = t;
    g_haveTlm = true;
    g_lastTlmMs = now;
    g_localRssi = (int16_t)LoRa.packetRssi();
    g_awaitingTlm = false;  // reply in: next control packet may go now
  }
#if PIN_LORA_DIO0 >= 0
  LoRa.receive();
#endif
}

static uint8_t controlFlags(bool requestTelemetry) {
  uint8_t f = 0;
  if (g_headlights) f |= CTRL_FLAG_HEADLIGHTS;
  if (g_spoilerOverride) f |= CTRL_FLAG_SPOILER_OVERRIDE;
  if (g_estop) f |= CTRL_FLAG_EMERGENCY_STOP;
  if (g_obstacleAssist) f |= CTRL_FLAG_OBSTACLE_ASSIST;
  if (requestTelemetry) f |= CTRL_FLAG_TELEMETRY_REQUEST;
  return f;
}

/** Half-duplex scheduler: never transmit while the car's reply may be due. */
static void transmitIfDue(uint32_t now) {
  if (!g_radioOk) {
    if (now - g_radioRetryMs >= RADIO_RETRY_MS) {
      g_radioRetryMs = now;
      g_radioOk = radioInit();
    }
    return;
  }
  if (g_awaitingTlm && now - g_lastTxMs < TELEMETRY_WINDOW_MS) return;
  g_awaitingTlm = false;
  if (now - g_lastTxMs < CONTROL_TX_GAP_MS) return;

  const bool request = ++g_txSinceRequest >= TELEMETRY_EVERY_N_PACKETS;
  if (request) g_txSinceRequest = 0;

  ControlPacket p;
  p.magic = FPV_MAGIC_CONTROL;
  p.seq = ++g_txSeq;
  p.throttle = g_estop ? 0 : g_throttle;
  p.steering = g_steering;
  p.speed_limit_pct = g_limitPct;
  p.flags = controlFlags(request);
  fpvSeal(p);

  LoRa.beginPacket();
  LoRa.write(reinterpret_cast<const uint8_t*>(&p), sizeof(p));
  LoRa.endPacket();  // blocking, ~18 ms; 7-seg refresh runs from Timer2
#if PIN_LORA_DIO0 >= 0
  LoRa.receive();
#endif
  g_lastTxMs = millis();  // gaps and RX window count from the end of TX
  g_awaitingTlm = request;
}

// ---------------------------------------------------------------------------
// Dashboard
// ---------------------------------------------------------------------------

static DashStatus dashStatus(bool linkOk) {
  if (!g_radioOk) return DASH_NO_RADIO;
  if (g_estop) return DASH_ESTOP;  // local: show immediately
  if (!linkOk) return DASH_LINK_LOST;
  const uint8_t f = g_tlm.flags;
  if (f & TLM_FLAG_FAILSAFE_ACTIVE) return DASH_CAR_FAILSAFE;
  if (f & TLM_FLAG_EMERGENCY_STOP) return DASH_ESTOP;
  if (f & TLM_FLAG_BUMPER_TRIGGERED) return DASH_BUMPER;
  if (f & TLM_FLAG_OBSTACLE_BRAKING) return DASH_OBSTACLE;
  if (f & TLM_FLAG_ESC_ARMING) return DASH_ARMING;
  if (f & TLM_FLAG_THROTTLE_LOCKOUT) return DASH_LOCKOUT;
  return DASH_OK;
}

static DashState buildDash(uint32_t now) {
  DashState d;
  d.linkOk = g_haveTlm && (now - g_lastTlmMs) < LINK_LOST_MS;
  d.status = dashStatus(d.linkOk);
  d.throttlePct = d.linkOk ? g_tlm.applied_throttle_pct
                           : (uint8_t)((uint16_t)g_throttle * g_limitPct / 255);
  d.limitPct = g_limitPct;
  d.speedMode = fpvSpeedModeFromLimit(g_limitPct);
  d.obstacleCm = d.linkOk ? g_tlm.obstacle_cm : (uint16_t)FPV_OBSTACLE_NONE;
  d.carRssi = g_tlm.rssi_dbm;
  d.localRssi = g_localRssi;
  d.tempX10 = d.linkOk ? g_tlm.temp_c_x10 : (int16_t)FPV_TEMP_UNKNOWN;
  d.headlights = g_headlights;
  d.obstacleAssist = g_obstacleAssist;
  d.spoilerOverride = g_spoilerOverride;
  const bool toastLive = g_toast != TOAST_NONE && (now - g_toastMs) < TOAST_MS;
  d.toast = toastLive ? g_toast : TOAST_NONE;
  d.toastOn = g_toastOn;
  return d;
}

// ---------------------------------------------------------------------------
// Arduino entry points
// ---------------------------------------------------------------------------

void setup() {
  // Deselect every SPI device before anything talks on the shared bus.
  pinMode(PIN_LORA_NSS, OUTPUT);
  digitalWrite(PIN_LORA_NSS, HIGH);
#if DISPLAY_MODE == DISPLAY_TFT_ST7735
  pinMode(TFT_CS, OUTPUT);
  digitalWrite(TFT_CS, HIGH);
#endif
#if !JOY_BTN_ANALOG
  pinMode(PIN_JOY_BTN, INPUT_PULLUP);
#endif
#if PIN_LORA_DIO0 >= 0
  pinMode(PIN_LORA_DIO0, INPUT);
#endif
#if defined(__LGT8F__)
  analogReadResolution(10);  // the code assumes 10-bit ADC counts
#endif

  g_yCenter = calibrateCenter(PIN_JOY_Y, JOY_Y_INVERT, JOY_Y_CENTER);
  g_xCenter = calibrateCenter(PIN_JOY_X, JOY_X_INVERT, JOY_X_CENTER);
  const uint16_t pot = readPotRaw();
  g_potFilt16 = (uint16_t)(pot << 4);  // start the EMA settled
  g_limitPct = potToPct(pot);
  g_tlm.flags = 0;
  g_tlm.rssi_dbm = 0;

  displayBegin();
  g_radioOk = radioInit();
  g_radioRetryMs = millis();
}

void loop() {
  const uint32_t now = millis();
  pollTelemetry(now);
  readInputs(now);
  updateButton(now);
  transmitIfDue(now);
  displayUpdate(buildDash(now), now);
}
