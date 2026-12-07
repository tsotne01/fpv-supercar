/**
 * fpv-supercar — car firmware.
 *
 * Board: Arduino Nano (ATmega328P) or LGT8F328P USB-C Nano clone @ 16 MHz.
 * Libraries: arduino-LoRa (sandeepmistry), Servo (bundled).
 *
 * Safety model, in priority order (any one forces throttle to 0 instantly):
 *   1. ESC arming window after boot          -> TLM_FLAG_ESC_ARMING
 *   2. Link failsafe (no valid packet 450 ms) -> TLM_FLAG_FAILSAFE_ACTIVE
 *   3. Front bumper switch pressed            -> TLM_FLAG_BUMPER_TRIGGERED
 *   4. Emergency stop flag from controller    -> TLM_FLAG_EMERGENCY_STOP
 *   5. Obstacle closer than OBSTACLE_STOP_CM  -> TLM_FLAG_OBSTACLE_BRAKING
 * After 1-4 the throttle stays locked out until the stick returns to ~0.
 * Normal throttle changes are slew-limited to protect PLA gears.
 *
 * loop() never waits on anything except: one LoRa telemetry TX (~21 ms),
 * one HC-SR04 echo (<= 15 ms) and, if enabled, one DHT22 read (~6 ms).
 */
#include <SPI.h>
#include <LoRa.h>
#include <Servo.h>

#include "config.h"
#include "protocol.h"

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------
static Servo g_esc;
static Servo g_steer;
static Servo g_spoiler;

static bool g_radioOk = false;
static uint32_t g_radioRetryMs = 0;

static ControlPacket g_cmd;        // last valid command (zeroed = safe)
static bool g_haveLink = false;    // at least one valid packet since boot
static uint32_t g_lastRxMs = 0;
static int8_t g_lastRssi = -127;

static uint32_t g_bootMs = 0;
static uint32_t g_lastDriveMs = 0;
static uint16_t g_appliedCenti = 0;  // applied throttle, 0..10000 (0.01 %)
static uint16_t g_targetCenti = 0;
static bool g_throttleLocked = true; // cleared once the stick is at ~0
static bool g_failsafe = true;
static bool g_failsafeLatched = false;
static bool g_bumperLatched = false;
static bool g_obstacleBraking = false;
static uint32_t g_brakeEventMs = 0;
static bool g_brakeEventSeen = false;

static bool g_bumperSeen = false;
static uint32_t g_bumperLastPressMs = 0;

static uint32_t g_lastPingMs = 0;
static uint16_t g_obstacleCm = FPV_OBSTACLE_NONE;

static int16_t g_tempX10 = FPV_TEMP_UNKNOWN;
#if USE_DHT22
static uint32_t g_lastDhtMs = 0;
static uint8_t g_dhtFails = 0;
#endif

static bool g_spoilerUp = false;
static uint8_t g_spoilerDeg = 0;

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------

/** Servo angle in tenths of a degree -> pulse width, finer than Servo::write. */
static uint16_t deciDegToUs(int16_t deciDeg) {
  return (uint16_t)(SERVO_US_AT_0_DEG +
                    (int32_t)deciDeg * (SERVO_US_AT_180_DEG - SERVO_US_AT_0_DEG) / 1800);
}

static void writeLed(uint8_t pin, bool on) {
  digitalWrite(pin, on ? LED_ACTIVE_LEVEL : !LED_ACTIVE_LEVEL);
}

static bool bumperActive(uint32_t now) {
  return g_bumperSeen && (now - g_bumperLastPressMs) < BUMPER_HOLD_MS;
}

static bool escArming(uint32_t now) { return (now - g_bootMs) < ESC_ARM_TIME_MS; }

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
  LoRa.enableCrc();                         // PHY CRC drops corrupted frames
  LoRa.receive();                           // continuous RX, DIO0 = RxDone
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

static uint8_t telemetryFlags(uint32_t now) {
  uint8_t f = 0;
  if (bumperActive(now) || g_bumperLatched) f |= TLM_FLAG_BUMPER_TRIGGERED;
  if (g_failsafe || g_failsafeLatched) f |= TLM_FLAG_FAILSAFE_ACTIVE;
  if (g_obstacleBraking) f |= TLM_FLAG_OBSTACLE_BRAKING;
  if (g_cmd.flags & CTRL_FLAG_EMERGENCY_STOP) f |= TLM_FLAG_EMERGENCY_STOP;
  if (escArming(now)) f |= TLM_FLAG_ESC_ARMING;
  if (g_throttleLocked) f |= TLM_FLAG_THROTTLE_LOCKOUT;
  return f;
}

/** Reply immediately: the controller keeps a short RX window open for us. */
static void sendTelemetry(uint8_t seq, uint32_t now) {
  TelemetryPacket t;
  t.magic = FPV_MAGIC_TELEMETRY;
  t.seq = seq;
  t.applied_throttle_pct = (uint8_t)((g_appliedCenti + 50) / 100);
  t.obstacle_cm = g_obstacleCm;
  t.speed_mode = fpvSpeedModeFromLimit(g_cmd.speed_limit_pct);
  t.flags = telemetryFlags(now);
  t.rssi_dbm = g_lastRssi;
  t.temp_c_x10 = g_tempX10;
  fpvSeal(t);

  LoRa.beginPacket();
  LoRa.write(reinterpret_cast<const uint8_t*>(&t), sizeof(t));
  LoRa.endPacket();  // blocking, ~21 ms at SF7/250 kHz
  LoRa.receive();
}

/**
 * DIO0 goes HIGH on RxDone in continuous RX mode. Polling it (instead of
 * parsePacket(), which would drop the radio into single-RX mode) means no
 * packet is missed while loop() is busy with the ultrasonic sensor.
 */
static void pollRadio(uint32_t now) {
  if (!g_radioOk) {
    if (now - g_radioRetryMs >= RADIO_RETRY_MS) {
      g_radioRetryMs = now;
      g_radioOk = radioInit();
    }
    return;
  }
  if (digitalRead(PIN_LORA_DIO0) == LOW) return;

  const int size = LoRa.parsePacket();
  ControlPacket pkt;
  const bool valid = radioReadExact(size, reinterpret_cast<uint8_t*>(&pkt), sizeof(pkt)) &&
                     fpvVerify(pkt, FPV_MAGIC_CONTROL) && fpvControlInRange(pkt);
  if (valid) {
    const int rssi = LoRa.packetRssi();
    g_lastRssi = (int8_t)constrain(rssi, -127, 0);
    g_cmd = pkt;
    g_lastRxMs = now;
    g_haveLink = true;
    if (pkt.flags & CTRL_FLAG_TELEMETRY_REQUEST) {
      sendTelemetry(pkt.seq, now);
      return;  // sendTelemetry() already re-armed RX
    }
  }
  LoRa.receive();  // parsePacket() left the radio idle / single-RX
}

// ---------------------------------------------------------------------------
// Sensors
// ---------------------------------------------------------------------------

/** Bumper trips on the first LOW sample: no debounce delay on a safety cut. */
static void updateBumper(uint32_t now) {
  if (digitalRead(PIN_BUMPER) == LOW) {
    g_bumperSeen = true;
    g_bumperLastPressMs = now;
  }
}

static void updateUltrasonic(uint32_t now) {
  if (now - g_lastPingMs < US_PING_INTERVAL_MS) return;
  g_lastPingMs = now;

  digitalWrite(PIN_US_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_US_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_US_TRIG, LOW);

  // Bounded wait: returns 0 after US_ECHO_TIMEOUT_US (nothing in range).
  const unsigned long echoUs = pulseIn(PIN_US_ECHO, HIGH, US_ECHO_TIMEOUT_US);
  g_obstacleCm = (echoUs == 0) ? FPV_OBSTACLE_NONE : (uint16_t)(echoUs / US_US_PER_CM);
}

#if USE_DHT22
/** Time the pin stays at `level`, or 0xFFFF on timeout. */
static uint16_t dhtLevelTime(uint8_t level, uint16_t timeoutUs) {
  const uint32_t start = micros();
  while (digitalRead(PIN_DHT22) == level) {
    if (micros() - start > timeoutUs) return 0xFFFF;
  }
  return (uint16_t)(micros() - start);
}

/**
 * Minimal DHT22 reader that keeps interrupts ON. Common DHT libraries disable
 * interrupts for ~5 ms, which stretches the Servo-library pulses and can make
 * the ESC see a bogus throttle pulse. An ISR landing mid-bit here only
 * corrupts the frame, which the checksum rejects; the next read retries.
 */
static bool dhtRead(int16_t& tempX10) {
  uint8_t data[5] = {0, 0, 0, 0, 0};
  pinMode(PIN_DHT22, OUTPUT);
  digitalWrite(PIN_DHT22, LOW);
  delayMicroseconds(1100);  // start signal: >= 1 ms low
  pinMode(PIN_DHT22, INPUT_PULLUP);

  // Response: release (~30 us high), 80 us low, 80 us high.
  if (dhtLevelTime(HIGH, 100) == 0xFFFF) return false;
  if (dhtLevelTime(LOW, 120) == 0xFFFF) return false;
  if (dhtLevelTime(HIGH, 120) == 0xFFFF) return false;

  // 40 bits: 50 us low, then 26-28 us high (0) or 70 us high (1).
  for (uint8_t i = 0; i < 40; i++) {
    if (dhtLevelTime(LOW, 100) == 0xFFFF) return false;
    const uint16_t high = dhtLevelTime(HIGH, 120);
    if (high == 0xFFFF) return false;
    data[i / 8] = (uint8_t)((data[i / 8] << 1) | (high > 48 ? 1 : 0));
  }
  if ((uint8_t)(data[0] + data[1] + data[2] + data[3]) != data[4]) return false;

  int16_t t = (int16_t)(((data[2] & 0x7F) << 8) | data[3]);
  if (data[2] & 0x80) t = -t;
  tempX10 = t;
  return true;
}

static void updateDht(uint32_t now) {
  if (now - g_lastDhtMs < DHT_READ_INTERVAL_MS) return;
  g_lastDhtMs = now;
  int16_t t;
  if (dhtRead(t)) {
    g_tempX10 = t;
    g_dhtFails = 0;
  } else if (++g_dhtFails >= DHT_MAX_FAILS) {
    g_tempX10 = FPV_TEMP_UNKNOWN;
    g_dhtFails = DHT_MAX_FAILS;
  }
}
#else
static void updateDht(uint32_t) {}
#endif

// ---------------------------------------------------------------------------
// Actuators
// ---------------------------------------------------------------------------

static void writeEsc() {
  uint16_t us = ESC_PULSE_OFF_US;
  if (g_appliedCenti > 0) {
    us = (uint16_t)(ESC_PULSE_MIN_RUN_US +
                    (uint32_t)(ESC_PULSE_MAX_US - ESC_PULSE_MIN_RUN_US) * g_appliedCenti / 10000);
  }
  g_esc.writeMicroseconds(us);
}

/** -100..100 -> asymmetric mapping so each side reaches its own limit. */
static void writeSteering(int8_t command) {
  int16_t s = constrain(command, FPV_STEERING_MIN, FPV_STEERING_MAX);
  if (STEER_REVERSE) s = -s;
  const int16_t center = (STEER_CENTER_DEG + STEER_TRIM_DEG) * 10;
  int16_t deci = (s >= 0) ? center + (int16_t)((int32_t)s * (STEER_MAX_DEG * 10 - center) / 100)
                          : center + (int16_t)((int32_t)s * (center - STEER_MIN_DEG * 10) / 100);
  deci = constrain(deci, STEER_MIN_DEG * 10, STEER_MAX_DEG * 10);
  g_steer.writeMicroseconds(deciDegToUs(deci));
}

/** Throttle the driver asked for, in 0.01 % units, already speed-limited. */
static uint16_t commandedCenti() {
  return (uint16_t)((uint32_t)g_cmd.throttle * g_cmd.speed_limit_pct * 100 / 255);
}

static void markBrakeEvent(uint32_t now, uint16_t previousCenti) {
  if (previousCenti >= SPOILER_AIRBRAKE_MIN_PCT * 100) {
    g_brakeEventMs = now;
    g_brakeEventSeen = true;
  }
}

static void updateDrive(uint32_t now) {
  uint32_t dt = now - g_lastDriveMs;
  g_lastDriveMs = now;
  if (dt > 100) dt = 100;  // after a long stall, don't jump the ramp

  g_failsafe = !g_haveLink || (now - g_lastRxMs) > FAILSAFE_TIMEOUT_MS;
  const bool bumper = bumperActive(now);
  const bool estop = (g_cmd.flags & CTRL_FLAG_EMERGENCY_STOP) != 0;
  const uint16_t previous = g_appliedCenti;

  // --- Hard cuts: instant, and the throttle must return to ~0 afterwards.
  if (escArming(now) || g_failsafe || bumper || estop) {
    if (g_failsafe && g_haveLink) g_failsafeLatched = true;
    if (bumper) g_bumperLatched = true;
    g_throttleLocked = true;
    g_obstacleBraking = false;
    g_targetCenti = 0;
    g_appliedCenti = 0;
    if (previous > 0) markBrakeEvent(now, previous);
    writeEsc();
    writeSteering(g_failsafe ? 0 : g_cmd.steering);
    return;
  }

  writeSteering(g_cmd.steering);
  uint16_t target = commandedCenti();

  // --- Re-arm interlock: wait for the stick to come back to ~0.
  if (g_throttleLocked) {
    if (target <= THROTTLE_REARM_MAX_PCT * 100) {
      g_throttleLocked = false;
      g_failsafeLatched = false;
      g_bumperLatched = false;
    }
    target = 0;
  }

  // --- Obstacle assist: linear cap between SLOW and STOP, cut below STOP.
  g_obstacleBraking = false;
  if ((g_cmd.flags & CTRL_FLAG_OBSTACLE_ASSIST) && g_obstacleCm != FPV_OBSTACLE_NONE) {
    if (g_obstacleCm < OBSTACLE_STOP_CM) {
      g_obstacleBraking = (target > 0) || (previous > 0);
      g_targetCenti = 0;
      g_appliedCenti = 0;  // instant: hitting a wall is worse than a jolt
      if (previous > 0) markBrakeEvent(now, previous);
      writeEsc();
      return;
    }
    if (g_obstacleCm < OBSTACLE_SLOW_CM) {
      const uint16_t cap = (uint16_t)((uint32_t)(g_obstacleCm - OBSTACLE_STOP_CM) * 10000 /
                                      (OBSTACLE_SLOW_CM - OBSTACLE_STOP_CM));
      if (target > cap) target = cap;
    }
  }
  g_targetCenti = target;

  // --- Slew limit (centi-% per ms = pct_per_s / 10).
  if (target > g_appliedCenti) {
    const uint32_t step = (uint32_t)THROTTLE_RAMP_UP_PCT_PER_S * dt / 10;
    g_appliedCenti = (uint16_t)min((uint32_t)target, (uint32_t)g_appliedCenti + step);
  } else if (target < g_appliedCenti) {
    const uint32_t step = (uint32_t)THROTTLE_RAMP_DOWN_PCT_PER_S * dt / 10;
    g_appliedCenti = (g_appliedCenti - target > step) ? (uint16_t)(g_appliedCenti - step) : target;
    if (g_appliedCenti >= target + SPOILER_BRAKE_DROP_PCT * 100) markBrakeEvent(now, previous);
  }
  writeEsc();
}

/** Air-brake on hard decel, downforce under power, low drag otherwise. */
static void updateSpoiler(uint32_t now) {
  const uint8_t appliedPct = (uint8_t)(g_appliedCenti / 100);
  if (appliedPct >= SPOILER_UP_ABOVE_PCT) g_spoilerUp = true;
  else if (appliedPct <= SPOILER_DOWN_BELOW_PCT) g_spoilerUp = false;

  uint8_t deg = g_spoilerUp ? SPOILER_UP_DEG : SPOILER_DOWN_DEG;
  if (g_brakeEventSeen && (now - g_brakeEventMs) < SPOILER_AIRBRAKE_HOLD_MS) {
    deg = SPOILER_AIRBRAKE_DEG;
  } else if (!g_failsafe && (g_cmd.flags & CTRL_FLAG_SPOILER_OVERRIDE)) {
    deg = SPOILER_UP_DEG;
  }
  if (deg != g_spoilerDeg) {  // avoid needless writes (SG90 jitter)
    g_spoilerDeg = deg;
    g_spoiler.writeMicroseconds(deciDegToUs((int16_t)deg * 10));
  }
}

/**
 * Brake LED: fast blink = failsafe / no radio, slow blink = ESC arming,
 * solid = braking, stopped by a safety cut, or waiting for throttle 0.
 */
static void updateLeds(uint32_t now) {
  writeLed(PIN_HEADLIGHTS, !g_failsafe && (g_cmd.flags & CTRL_FLAG_HEADLIGHTS));

  bool brake;
  if (!g_radioOk || g_failsafe) {
    brake = (now / 100) & 1;
  } else if (escArming(now)) {
    brake = (now / 400) & 1;
  } else {
    brake = g_throttleLocked || g_obstacleBraking || g_targetCenti < g_appliedCenti ||
            (g_cmd.flags & CTRL_FLAG_EMERGENCY_STOP) || bumperActive(now);
  }
  writeLed(PIN_BRAKE_LED, brake);
}

#if DEBUG_SERIAL
static void debugPrint(uint32_t now) {
  static uint32_t last = 0;
  if (now - last < 1000) return;
  last = now;
  Serial.print(F("radio="));
  Serial.print(g_radioOk);
  Serial.print(F(" fs="));
  Serial.print(g_failsafe);
  Serial.print(F(" lock="));
  Serial.print(g_throttleLocked);
  Serial.print(F(" thr%="));
  Serial.print(g_appliedCenti / 100);
  Serial.print(F(" steer="));
  Serial.print(g_cmd.steering);
  Serial.print(F(" obst="));
  Serial.print(g_obstacleCm);
  Serial.print(F(" rssi="));
  Serial.println(g_lastRssi);
}
#endif

// ---------------------------------------------------------------------------
// Arduino entry points
// ---------------------------------------------------------------------------

void setup() {
  // Servo outputs first: preload safe pulses BEFORE attach(), otherwise the
  // library's 1500 us default would be half throttle on a forward-only ESC.
  g_esc.writeMicroseconds(ESC_PULSE_OFF_US);
  g_esc.attach(PIN_ESC, ESC_PULSE_OFF_US, ESC_PULSE_MAX_US);  // also clamps
  g_cmd.magic = 0;
  g_cmd.seq = 0;
  g_cmd.throttle = 0;
  g_cmd.steering = 0;
  g_cmd.speed_limit_pct = FPV_SPEED_LIMIT_MIN_PCT;
  g_cmd.flags = 0;
  g_cmd.crc = 0;
  g_steer.writeMicroseconds(deciDegToUs((STEER_CENTER_DEG + STEER_TRIM_DEG) * 10));
  g_steer.attach(PIN_STEER_SERVO, SERVO_US_AT_0_DEG, SERVO_US_AT_180_DEG);
  g_spoilerDeg = SPOILER_DOWN_DEG;
  g_spoiler.writeMicroseconds(deciDegToUs(SPOILER_DOWN_DEG * 10));
  g_spoiler.attach(PIN_SPOILER_SERVO, SERVO_US_AT_0_DEG, SERVO_US_AT_180_DEG);

  pinMode(PIN_BUMPER, INPUT_PULLUP);
  pinMode(PIN_US_TRIG, OUTPUT);
  digitalWrite(PIN_US_TRIG, LOW);
  pinMode(PIN_US_ECHO, INPUT);
  pinMode(PIN_LORA_DIO0, INPUT);
  pinMode(PIN_HEADLIGHTS, OUTPUT);
  pinMode(PIN_BRAKE_LED, OUTPUT);
  writeLed(PIN_HEADLIGHTS, false);
  writeLed(PIN_BRAKE_LED, true);
#if USE_DHT22
  pinMode(PIN_DHT22, INPUT_PULLUP);
#endif
#if DEBUG_SERIAL
  Serial.begin(SERIAL_BAUD);
#endif

  g_radioOk = radioInit();
  g_bootMs = millis();  // arming window starts once outputs are live
  g_radioRetryMs = g_bootMs;
  g_lastDriveMs = g_bootMs;
}

void loop() {
  const uint32_t now = millis();
  pollRadio(now);  // first: keeps the telemetry reply inside the RX window
  updateBumper(now);
  updateDrive(now);
  updateUltrasonic(now);
  updateDht(now);
  updateSpoiler(now);
  updateLeds(now);
#if DEBUG_SERIAL
  debugPrint(now);
#endif
}
