/**
 * fpv-supercar — shared LoRa link protocol (car <-> controller).
 *
 * CANONICAL COPY. The Arduino IDE compiles every sketch folder in isolation
 * and cannot include "../common/...", so identical copies live in
 * firmware/car/protocol.h and firmware/controller/protocol.h.
 * Edit this file, then run:  python firmware/tools/sync_protocol.py
 *
 * Wire format: packed, little-endian (native AVR/ESP32 order), the first byte
 * is a magic value identifying the packet type and the last byte is a CRC-8.
 * The CRC is seeded with FPV_LINK_ID and FPV_PROTOCOL_VERSION, so packets
 * from another car/controller pair or from mismatched firmware are rejected
 * even when they share the radio channel.
 */
#ifndef FPV_SUPERCAR_PROTOCOL_H
#define FPV_SUPERCAR_PROTOCOL_H

#include <stddef.h>
#include <stdint.h>

// ---------------------------------------------------------------------------
// Link identity and radio settings. MUST be identical on car and controller.
// ---------------------------------------------------------------------------
#define FPV_PROTOCOL_VERSION 1
#define FPV_LINK_ID 0x5A  // change per car/controller pair (0x00..0xFF)

// Ra-02 (SX1278) on 433 MHz. 433.92 MHz keeps a 250 kHz channel inside the
// 433.05-434.79 MHz ISM/SRD band. Check local power and duty-cycle rules.
#define FPV_LORA_FREQUENCY_HZ 433920000L
#define FPV_LORA_BANDWIDTH_HZ 250000L  // 250 kHz halves airtime vs 125 kHz
#define FPV_LORA_SPREADING_FACTOR 7    // SF7: shortest airtime explicit-header
#define FPV_LORA_CODING_RATE_DENOM 5   // 4/5
#define FPV_LORA_PREAMBLE_LENGTH 8
#define FPV_LORA_SYNC_WORD 0x2B        // private network, not LoRaWAN (0x34)
#define FPV_LORA_TX_POWER_DBM 10       // 10 dBm = 10 mW, common SRD limit

// ---------------------------------------------------------------------------
// Packet types
// ---------------------------------------------------------------------------
#define FPV_MAGIC_CONTROL 0xC7    // controller -> car
#define FPV_MAGIC_TELEMETRY 0x7E  // car -> controller

// ControlPacket.flags
#define CTRL_FLAG_HEADLIGHTS (1u << 0)
#define CTRL_FLAG_SPOILER_OVERRIDE (1u << 1)  // force rear wing to "up"
#define CTRL_FLAG_EMERGENCY_STOP (1u << 2)    // cut throttle + lock out
#define CTRL_FLAG_OBSTACLE_ASSIST (1u << 3)   // enable ultrasonic braking
#define CTRL_FLAG_TELEMETRY_REQUEST (1u << 7) // car must reply right away

// TelemetryPacket.flags
#define TLM_FLAG_BUMPER_TRIGGERED (1u << 0)
#define TLM_FLAG_FAILSAFE_ACTIVE (1u << 1)  // link lost, not yet re-armed
#define TLM_FLAG_OBSTACLE_BRAKING (1u << 2)
#define TLM_FLAG_EMERGENCY_STOP (1u << 3)
#define TLM_FLAG_ESC_ARMING (1u << 4)       // ESC arming window after boot
#define TLM_FLAG_THROTTLE_LOCKOUT (1u << 5) // waiting for throttle stick = 0

// Value ranges and sentinels
#define FPV_STEERING_MIN (-100)
#define FPV_STEERING_MAX 100
#define FPV_SPEED_LIMIT_MIN_PCT 30
#define FPV_SPEED_LIMIT_MAX_PCT 100
#define FPV_OBSTACLE_NONE 0xFFFFu      // no echo / sensor out of range
#define FPV_TEMP_UNKNOWN (-32768)      // no DHT22 fitted or read failed

// Speed modes derived from the speed-limit potentiometer.
#define FPV_SPEED_MODE_ECO 0
#define FPV_SPEED_MODE_SPORT 1
#define FPV_SPEED_MODE_RACE 2
#define FPV_SPEED_MODE_ECO_MAX_PCT 54    // 30..54  -> ECO
#define FPV_SPEED_MODE_SPORT_MAX_PCT 84  // 55..84  -> SPORT, 85..100 -> RACE

// ---------------------------------------------------------------------------
// Packets
// ---------------------------------------------------------------------------
struct __attribute__((packed)) ControlPacket {
  uint8_t magic;            // FPV_MAGIC_CONTROL
  uint8_t seq;              // increments per packet, wraps at 255
  uint8_t throttle;         // 0..255 (forward-only ESC)
  int8_t steering;          // -100 (full left) .. +100 (full right)
  uint8_t speed_limit_pct;  // 30..100, caps applied throttle on the car
  uint8_t flags;            // CTRL_FLAG_*
  uint8_t crc;              // fpvCrc8 over all previous bytes
};

struct __attribute__((packed)) TelemetryPacket {
  uint8_t magic;                 // FPV_MAGIC_TELEMETRY
  uint8_t seq;                   // seq of the control packet being answered
  uint8_t applied_throttle_pct;  // 0..100, what the ESC actually gets
  uint16_t obstacle_cm;          // FPV_OBSTACLE_NONE when nothing in range
  uint8_t speed_mode;            // FPV_SPEED_MODE_*
  uint8_t flags;                 // TLM_FLAG_*
  int8_t rssi_dbm;               // RSSI of the last control packet at the car
  int16_t temp_c_x10;            // DHT22 temperature * 10, or FPV_TEMP_UNKNOWN
  uint8_t crc;                   // fpvCrc8 over all previous bytes
};

static_assert(sizeof(ControlPacket) == 7, "ControlPacket must stay 7 bytes");
static_assert(sizeof(TelemetryPacket) == 11, "TelemetryPacket must stay 11 bytes");
static_assert(offsetof(ControlPacket, crc) == sizeof(ControlPacket) - 1,
              "crc must be the last byte");
static_assert(offsetof(TelemetryPacket, crc) == sizeof(TelemetryPacket) - 1,
              "crc must be the last byte");

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** CRC-8 (poly 0x07), seeded per link so foreign packets fail validation. */
inline uint8_t fpvCrc8(const uint8_t* data, uint8_t len) {
  uint8_t crc = (uint8_t)(FPV_LINK_ID ^ (FPV_PROTOCOL_VERSION << 4));
  while (len--) {
    crc ^= *data++;
    for (uint8_t bit = 0; bit < 8; bit++) {
      crc = (crc & 0x80) ? (uint8_t)((crc << 1) ^ 0x07) : (uint8_t)(crc << 1);
    }
  }
  return crc;
}

/** Fill in the trailing CRC byte before transmitting. */
template <typename Packet>
inline void fpvSeal(Packet& pkt) {
  pkt.crc = fpvCrc8(reinterpret_cast<const uint8_t*>(&pkt), sizeof(Packet) - 1);
}

/** True when magic and CRC match; never act on a packet that fails this. */
template <typename Packet>
inline bool fpvVerify(const Packet& pkt, uint8_t expectedMagic) {
  return pkt.magic == expectedMagic &&
         pkt.crc == fpvCrc8(reinterpret_cast<const uint8_t*>(&pkt), sizeof(Packet) - 1);
}

/** Range check on top of the CRC: a valid CRC with bad values is a bug. */
inline bool fpvControlInRange(const ControlPacket& pkt) {
  return pkt.steering >= FPV_STEERING_MIN && pkt.steering <= FPV_STEERING_MAX &&
         pkt.speed_limit_pct >= FPV_SPEED_LIMIT_MIN_PCT &&
         pkt.speed_limit_pct <= FPV_SPEED_LIMIT_MAX_PCT;
}

inline uint8_t fpvSpeedModeFromLimit(uint8_t limitPct) {
  if (limitPct <= FPV_SPEED_MODE_ECO_MAX_PCT) return FPV_SPEED_MODE_ECO;
  if (limitPct <= FPV_SPEED_MODE_SPORT_MAX_PCT) return FPV_SPEED_MODE_SPORT;
  return FPV_SPEED_MODE_RACE;
}

#endif  // FPV_SUPERCAR_PROTOCOL_H
