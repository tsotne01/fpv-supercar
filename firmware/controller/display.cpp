/**
 * fpv-supercar — controller display backends (selected by DISPLAY_MODE).
 */
#include "display.h"

#include <stdio.h>
#include <string.h>

#include "config.h"
#include "protocol.h"

#if DISPLAY_MODE == DISPLAY_OLED_SSD1306
#include <U8x8lib.h>
#elif DISPLAY_MODE == DISPLAY_TFT_ST7735
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>
#endif

namespace {

// ===========================================================================
// Shared text for the line-based backends (Serial / OLED / TFT)
// ===========================================================================
#if DISPLAY_MODE == DISPLAY_SERIAL || DISPLAY_MODE == DISPLAY_OLED_SSD1306 || \
    DISPLAY_MODE == DISPLAY_TFT_ST7735

const uint8_t kLines = 7;
const uint8_t kLineWidth = 16;  // OLED: 16 columns of 8x8 characters
const uint8_t kBigLine = 1;     // rendered 2x (OLED) / 3x (TFT)
const uint8_t kBigWidth = 8;

char g_want[kLines][kLineWidth + 1];
uint32_t g_lastRenderMs = 0;
#if DISPLAY_MODE != DISPLAY_SERIAL
char g_shown[kLines][kLineWidth + 1];  // what the panel shows right now
uint8_t g_nextLine = 0;
#endif

const char* modeName(uint8_t mode) {
  switch (mode) {
    case FPV_SPEED_MODE_ECO: return "ECO";
    case FPV_SPEED_MODE_SPORT: return "SPORT";
    default: return "RACE";
  }
}

const char* reasonText(DashStatus s) {
  switch (s) {
    case DASH_NO_RADIO: return "LORA NOT FOUND";
    case DASH_LINK_LOST: return "LINK LOST";
    case DASH_CAR_FAILSAFE: return "CAR FAILSAFE";
    case DASH_ESTOP: return "E-STOP";
    case DASH_BUMPER: return "BUMPER HIT";
    case DASH_OBSTACLE: return "OBSTACLE BRAKE";
    case DASH_ARMING: return "ESC ARMING";
    case DASH_LOCKOUT: return "THROTTLE TO 0";
    default: return "";
  }
}

const char* toastText(const DashState& d) {
  switch (d.toast) {
    case TOAST_HEADLIGHTS: return d.toastOn ? "LIGHTS ON" : "LIGHTS OFF";
    case TOAST_ASSIST: return d.toastOn ? "ASSIST ON" : "ASSIST OFF";
    case TOAST_SPOILER: return d.toastOn ? "SPOILER UP" : "SPOILER AUTO";
    default: return nullptr;
  }
}

void formatTemp(int16_t x10, char* out, size_t n) {
  if (x10 == FPV_TEMP_UNKNOWN) {
    snprintf(out, n, "--");
    return;
  }
  const int16_t a = x10 < 0 ? -x10 : x10;
  snprintf(out, n, "%s%d.%dC", x10 < 0 ? "-" : "", a / 10, a % 10);
}

/** Pad with spaces so a redraw fully overwrites the previous text. */
void padLine(char* s, uint8_t width) {
  uint8_t len = (uint8_t)strlen(s);
  while (len < width) s[len++] = ' ';
  s[width] = '\0';
}

void buildLines(const DashState& d) {
  snprintf(g_want[0], sizeof(g_want[0]), "LIM%3u%% %s", d.limitPct, modeName(d.speedMode));

  switch (d.status) {
    case DASH_OK: snprintf(g_want[1], sizeof(g_want[1]), "THR%3u%%", d.throttlePct); break;
    case DASH_NO_RADIO: snprintf(g_want[1], sizeof(g_want[1]), "NO RF"); break;
    case DASH_LINK_LOST:
    case DASH_CAR_FAILSAFE: snprintf(g_want[1], sizeof(g_want[1]), "FAIL"); break;
    case DASH_ARMING:
    case DASH_LOCKOUT: snprintf(g_want[1], sizeof(g_want[1]), "SAFE"); break;
    default: snprintf(g_want[1], sizeof(g_want[1]), "STOP"); break;
  }

  const char* toast = toastText(d);
  snprintf(g_want[2], sizeof(g_want[2]), "%s", toast ? toast : reasonText(d.status));

  if (d.linkOk && d.obstacleCm != FPV_OBSTACLE_NONE) {
    snprintf(g_want[3], sizeof(g_want[3]), "OBST %4ucm", d.obstacleCm);
  } else {
    snprintf(g_want[3], sizeof(g_want[3]), "OBST  ---");
  }

  if (d.linkOk) {
    snprintf(g_want[4], sizeof(g_want[4]), "RSSI %4d/%4d", (int)d.carRssi, (int)d.localRssi);
  } else {
    snprintf(g_want[4], sizeof(g_want[4]), "RSSI  --/--");
  }

  snprintf(g_want[5], sizeof(g_want[5]), "LGT %-3s AST %s", d.headlights ? "ON" : "OFF",
           d.obstacleAssist ? "ON" : "OFF");

  char temp[8];
  formatTemp(d.linkOk ? d.tempX10 : (int16_t)FPV_TEMP_UNKNOWN, temp, sizeof(temp));
  snprintf(g_want[6], sizeof(g_want[6]), "SP:%s T:%s", d.spoilerOverride ? "UP" : "AUTO", temp);

  for (uint8_t i = 0; i < kLines; i++) padLine(g_want[i], i == kBigLine ? kBigWidth : kLineWidth);
}

#if DISPLAY_MODE != DISPLAY_SERIAL
/** Index of the next line that differs from what is on screen, or -1. */
int8_t nextDirtyLine() {
  for (uint8_t k = 0; k < kLines; k++) {
    const uint8_t i = (uint8_t)((g_nextLine + k) % kLines);
    if (strcmp(g_want[i], g_shown[i]) != 0) {
      g_nextLine = (uint8_t)((i + 1) % kLines);
      return (int8_t)i;
    }
  }
  return -1;
}

bool refreshDue(uint32_t now) {
  if (now - g_lastRenderMs < DISPLAY_REFRESH_MS) return false;
  g_lastRenderMs = now;
  return true;
}
#endif  // DISPLAY_MODE != DISPLAY_SERIAL

#endif  // line-based backends

// ===========================================================================
// Shared logic for the 7-segment backends
// ===========================================================================
#if DISPLAY_MODE == DISPLAY_7SEG_5461AS || DISPLAY_MODE == DISPLAY_7SEG_3DIGIT

#if DISPLAY_MODE == DISPLAY_7SEG_5461AS
const uint8_t kDigits = 4;
const uint8_t kDigitPins[kDigits] = {SEG4_DIGIT_1, SEG4_DIGIT_2, SEG4_DIGIT_3, SEG4_DIGIT_4};
#else
const uint8_t kDigits = 3;
const uint8_t kDigitPins[kDigits] = {SEG3_DIGIT_1, SEG3_DIGIT_2, SEG3_DIGIT_3};
const uint8_t kSegmentPins[7] = {SEG3_A, SEG3_B, SEG3_C, SEG3_D, SEG3_E, SEG3_F, SEG3_G};
#endif

static_assert(F_CPU / 128 / SEG_DIGIT_REFRESH_HZ - 1 <= 255,
              "SEG_DIGIT_REFRESH_HZ too low for Timer2 at /128");

volatile uint8_t g_segments[kDigits];  // bit0 = a ... bit6 = g, bit7 = dp
uint32_t g_lastRenderMs = 0;

/** 7-segment glyphs; unknown characters render blank. */
uint8_t glyph(char c) {
  if (c >= '0' && c <= '9') {
    static const uint8_t kDigitsFont[10] = {0x3F, 0x06, 0x5B, 0x4F, 0x66,
                                            0x6D, 0x7D, 0x07, 0x7F, 0x6F};
    return kDigitsFont[c - '0'];
  }
  switch (c) {
    case 'A': return 0x77;
    case 'b': return 0x7C;
    case 'C': return 0x39;
    case 'd': return 0x5E;
    case 'E': return 0x79;
    case 'F': return 0x71;
    case 'I': return 0x30;
    case 'L': return 0x38;
    case 'n': return 0x54;
    case 'O': return 0x3F;
    case 'o': return 0x5C;
    case 'P': return 0x73;
    case 'r': return 0x50;
    case 'S': return 0x6D;
    case 't': return 0x78;
    case '-': return 0x40;
    default: return 0x00;
  }
}

/** Short text for the selected digit count; out must hold kDigits + 1. */
void buildSegText(const DashState& d, uint32_t now, char* out) {
  const bool four = (kDigits == 4);
  const size_t n = kDigits + 1;

  if (d.toast != TOAST_NONE) {
    const char code = d.toast == TOAST_HEADLIGHTS ? 'L' : d.toast == TOAST_ASSIST ? 'A' : 'S';
    if (four) snprintf(out, n, "%c%s", code, d.toastOn ? " On" : "OFF");
    else snprintf(out, n, "%c %c", code, d.toastOn ? '1' : '0');
    return;
  }

  switch (d.status) {
    case DASH_NO_RADIO: snprintf(out, n, four ? " Err" : "Err"); return;
    case DASH_LINK_LOST:
    case DASH_CAR_FAILSAFE:
      // Blink so a lost link is noticed even in peripheral vision.
      if ((now / 300) & 1) snprintf(out, n, "    ");
      else snprintf(out, n, four ? "FAIL" : "FAL");
      return;
    case DASH_ESTOP:
    case DASH_BUMPER:
    case DASH_OBSTACLE: snprintf(out, n, four ? "StOP" : "StP"); return;
    case DASH_ARMING:
    case DASH_LOCKOUT: snprintf(out, n, four ? "SAFE" : "SAF"); return;
    default: break;
  }

  if (d.obstacleAssist && d.obstacleCm < SEG_SHOW_OBSTACLE_CM) {
    if (four) snprintf(out, n, "d%3u", d.obstacleCm);
    else snprintf(out, n, "d%2u", d.obstacleCm > 99 ? 99 : d.obstacleCm);
    return;
  }
  if (four) {
    const char mode = d.speedMode == FPV_SPEED_MODE_ECO     ? 'E'
                      : d.speedMode == FPV_SPEED_MODE_SPORT ? 'S'
                                                            : 'r';
    snprintf(out, n, "%c%3u", mode, d.throttlePct);
  } else {
    snprintf(out, n, "%3u", d.throttlePct);
  }
}

inline void setDigit(uint8_t index, bool on) {
  digitalWrite(kDigitPins[index], (on == (SEG_DIGIT_ACTIVE_LOW == 0)) ? HIGH : LOW);
}

inline void writeSegments(uint8_t bits) {
  if (!SEG_SEGMENT_ACTIVE_HIGH) bits = (uint8_t)~bits;
#if DISPLAY_MODE == DISPLAY_7SEG_5461AS
  shiftOut(SR_DATA, SR_CLOCK, MSBFIRST, bits);  // QH(dp) first ... QA(a) last
  digitalWrite(SR_LATCH, HIGH);
  digitalWrite(SR_LATCH, LOW);
#else
  for (uint8_t s = 0; s < 7; s++) digitalWrite(kSegmentPins[s], (bits >> s) & 1 ? HIGH : LOW);
#endif
}

/** CTC mode, clk/128: one interrupt per digit at SEG_DIGIT_REFRESH_HZ. */
void timer2Begin() {
  noInterrupts();
  TCCR2A = _BV(WGM21);
  TCCR2B = _BV(CS22) | _BV(CS20);
  OCR2A = (uint8_t)(F_CPU / 128 / SEG_DIGIT_REFRESH_HZ - 1);
  TCNT2 = 0;
  TIMSK2 = _BV(OCIE2A);
  interrupts();
}

#endif  // 7-segment backends

// ===========================================================================
// Backend instances
// ===========================================================================
#if DISPLAY_MODE == DISPLAY_OLED_SSD1306
// U8x8 is text-only and keeps no frame buffer: ~1 KB less RAM than
// Adafruit_SSD1306, which matters on a 2 KB ATmega328P.
U8X8_SSD1306_128X64_NONAME_HW_I2C g_oled(U8X8_PIN_NONE);
#elif DISPLAY_MODE == DISPLAY_TFT_ST7735
Adafruit_ST7735 g_tft(TFT_CS, TFT_DC, TFT_RST);

struct TftLine {
  uint8_t y;
  uint8_t size;
};
const TftLine kTftLines[kLines] = {{4, 2}, {26, 3}, {58, 1}, {72, 1}, {86, 1}, {100, 1}, {114, 1}};
#endif

}  // namespace

// ===========================================================================
// Public API
// ===========================================================================
#if DISPLAY_MODE == DISPLAY_7SEG_5461AS || DISPLAY_MODE == DISPLAY_7SEG_3DIGIT
/** Multiplex one digit per tick; runs even while loop() is in a LoRa TX. */
ISR(TIMER2_COMPA_vect) {
  static uint8_t digit = 0;
  setDigit(digit, false);
  digit = (uint8_t)((digit + 1) % kDigits);
  writeSegments(g_segments[digit]);
  setDigit(digit, true);
}
#endif

void displayBegin() {
#if DISPLAY_MODE == DISPLAY_SERIAL
  Serial.begin(SERIAL_BAUD);
#elif DISPLAY_MODE == DISPLAY_OLED_SSD1306
  g_oled.setBusClock(OLED_I2C_HZ);
  g_oled.begin();
  g_oled.setPowerSave(0);
  g_oled.setFont(u8x8_font_chroma48medium8_r);
  g_oled.clearDisplay();
#elif DISPLAY_MODE == DISPLAY_TFT_ST7735
  g_tft.initR(TFT_INIT_TAB);
  g_tft.setRotation(TFT_ROTATION);
  g_tft.setTextWrap(false);
  g_tft.fillScreen(ST77XX_BLACK);
#elif DISPLAY_MODE == DISPLAY_7SEG_5461AS || DISPLAY_MODE == DISPLAY_7SEG_3DIGIT
  for (uint8_t i = 0; i < kDigits; i++) {
    pinMode(kDigitPins[i], OUTPUT);
    setDigit(i, false);
    g_segments[i] = 0;
  }
#if DISPLAY_MODE == DISPLAY_7SEG_5461AS
  pinMode(SR_DATA, OUTPUT);
  pinMode(SR_CLOCK, OUTPUT);
  pinMode(SR_LATCH, OUTPUT);
  digitalWrite(SR_LATCH, LOW);
#else
  for (uint8_t s = 0; s < 7; s++) pinMode(kSegmentPins[s], OUTPUT);
#endif
  timer2Begin();
#endif
}

void displayUpdate(const DashState& dash, uint32_t now) {
#if DISPLAY_MODE == DISPLAY_SERIAL
  // Serial is slow to read by eye: one dashboard line every 5 refreshes.
  if (now - g_lastRenderMs < DISPLAY_REFRESH_MS * 5) return;
  g_lastRenderMs = now;
  buildLines(dash);
  for (uint8_t i = 0; i < kLines; i++) {
    Serial.print(g_want[i]);
    Serial.print(i + 1 < kLines ? F(" | ") : F("\r\n"));
  }
#elif DISPLAY_MODE == DISPLAY_OLED_SSD1306 || DISPLAY_MODE == DISPLAY_TFT_ST7735
  if (refreshDue(now)) buildLines(dash);
  const int8_t i = nextDirtyLine();  // at most one line per call: ~3 ms on I2C
  if (i < 0) return;
#if DISPLAY_MODE == DISPLAY_OLED_SSD1306
  static const uint8_t kRow[kLines] = {0, 1, 3, 4, 5, 6, 7};  // big line uses rows 1-2
  if (i == kBigLine) {
    g_oled.setInverseFont(dash.status != DASH_OK);
    g_oled.draw2x2String(0, kRow[i], g_want[i]);
    g_oled.setInverseFont(0);
  } else {
    g_oled.drawString(0, kRow[i], g_want[i]);
  }
#else
  uint16_t color = ST77XX_WHITE;
  if (i == kBigLine) {
    switch (dash.status) {
      case DASH_OK: color = ST77XX_GREEN; break;
      case DASH_ARMING:
      case DASH_LOCKOUT: color = ST77XX_YELLOW; break;
      default: color = ST77XX_RED; break;
    }
  } else if (i == 2) {
    color = ST77XX_CYAN;
  }
  g_tft.setTextSize(kTftLines[i].size);
  g_tft.setTextColor(color, ST77XX_BLACK);  // opaque: overwrites old glyphs
  g_tft.setCursor(4, kTftLines[i].y);
  g_tft.print(g_want[i]);
#endif
  memcpy(g_shown[i], g_want[i], sizeof(g_shown[i]));
#elif DISPLAY_MODE == DISPLAY_7SEG_5461AS || DISPLAY_MODE == DISPLAY_7SEG_3DIGIT
  if (now - g_lastRenderMs < 50) return;
  g_lastRenderMs = now;
  char text[kDigits + 1];
  buildSegText(dash, now, text);
  bool ended = false;
  for (uint8_t i = 0; i < kDigits; i++) {
    ended = ended || text[i] == '\0';
    g_segments[i] = ended ? 0 : glyph(text[i]);  // single byte: ISR-safe
  }
#else
  (void)dash;
  (void)now;
#endif
}
