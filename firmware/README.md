# fpv-supercar firmware

Arduino firmware for the car and the handheld controller, linked over 433 MHz
LoRa (Ra-02 / SX1278). Both ends run on an **Arduino Nano** (ATmega328P) or an
**LGT8F328P USB-C Nano clone**.

```
firmware/
├── common/protocol.h        canonical packet definitions + radio settings
├── car/
│   ├── car.ino              ESC, steering, spoiler, sensors, failsafe, telemetry
│   ├── config.h             car pins + tuning
│   └── protocol.h           copy of common/protocol.h (see below)
├── controller/
│   ├── controller.ino       joystick, pot, button, link scheduler
│   ├── config.h             controller pins, display selection, calibration
│   ├── display.h / .cpp     OLED / TFT / 7-segment / serial dashboards
│   └── protocol.h           copy of common/protocol.h
└── tools/
    ├── sync_protocol.py     copy common/protocol.h into both sketches (--check for CI)
    └── build_all.sh         compile every board / display combination with arduino-cli
```

> **Why the protocol.h copies?** The Arduino IDE builds each sketch folder in
> isolation, so `#include "../common/protocol.h"` does not work. Edit
> `common/protocol.h` only, then run `python firmware/tools/sync_protocol.py`.
> Both ends must run firmware built from the same protocol version: the CRC is
> seeded with `FPV_LINK_ID` and `FPV_PROTOCOL_VERSION`, so mismatched builds
> simply ignore each other (the car stays in failsafe).

---

## 1. Arduino IDE setup

1. Install Arduino IDE 2.x.
2. **Boards**: *Arduino AVR Boards* (bundled). For LGT8F328P clones see §2.
3. **Libraries** (*Tools → Manage Libraries…*):

   | Library | Needed by | Notes |
   |---|---|---|
   | **LoRa** by Sandeep Mistry (`arduino-LoRa`) | car, controller | tested with 0.8.0 |
   | **Servo** (Arduino) | car | bundled with the IDE; `arduino-cli lib install Servo` otherwise |
   | **U8g2** by olikraus | controller, `DISPLAY_OLED_SSD1306` | uses the frame-buffer-free U8x8 API (~1 KB less RAM than Adafruit_SSD1306) |
   | **Adafruit ST7735 and ST7789 Library** + **Adafruit GFX Library** | controller, `DISPLAY_TFT_ST7735` | the IDE offers to install Adafruit BusIO too, accept |

   The 7-segment and serial display modes need no extra library. The DHT22
   reader on the car is built in, so you don't need a DHT library.
4. Open `firmware/car/car.ino`, select *Arduino Nano* → *Processor: ATmega328P*
   (try *ATmega328P (Old Bootloader)* if upload times out), upload.
5. Open `firmware/controller/controller.ino`, pick the display in
   `controller/config.h` (`#define DISPLAY_MODE ...`), upload.

Command-line build of everything (needs `arduino-cli` with the cores and
libraries above): `bash firmware/tools/build_all.sh` (set `PYTHON=python` on
Windows if `python3` is not on the PATH).

## 2. LGT8F328P USB-C Nano clones

These boards look like a Nano but carry a LogicGreen LGT8F328P. They need
their own core:

1. *File → Preferences → Additional boards manager URLs*, add
   `https://raw.githubusercontent.com/dbuezas/lgt8fx/master/package_lgt8fx_index.json`
2. *Boards Manager* → install **LGT8fx Boards**.
3. Select *Tools → Board → LGT8fx Boards → LGT8F328*, then:
   - *Variant*: **328P-LQFP32 (e.g. MiniEVB nano-style or WAVGAT)**
   - *Clock Source*: Internal 32MHz
   - ***Clock Divider*: 2** (gives 16 MHz). **Required for the car**: the
     stock Servo library's 20 ms frame overflows its 16-bit timer math at
     32 MHz and the ESC/servos would be refreshed at ~280 Hz. `car/config.h`
     refuses to compile at 32 MHz. The controller works at either clock.
4. Most USB-C clones use a CH340 USB-serial chip. Install the CH340 driver
   if no COM port shows up.

The LGT8F328P core defaults to a 10-bit ADC, which the controller relies on.
`controller.ino` also sets it explicitly. Some LGT boards have a 3.3 V / 5 V
jumper. At 3.3 V you can skip the level shifting in §3, but the HC-SR04
needs its own 5 V supply.

## 3. Ra-02 (SX1278) wiring: 3.3 V only

> ⚠️ **The Ra-02 is a 3.3 V part. Never feed 5 V logic into its SPI pins and
> never power it from 5 V.** A 5 V Nano drives 5 V on SCK/MOSI/NSS/RST, so
> put a resistor divider on every line going *into* the module.
>
> ⚠️ **Never power the Ra-02 without an antenna.** Transmitting into an open
> IPEX/U.FL connector reflects the RF power back into the PA and can destroy
> it. Fit a 433 MHz antenna before the first power-up. To test failsafe,
> switch the controller off. Don't do it by pulling the antenna.

```
 Nano pin ──[ R1 ]──┬──► Ra-02 input          R1 = 1 kΩ, R2 = 2 kΩ    -> 3.33 V
                    │                         R1 = 2.2 kΩ, R2 = 3.3 kΩ -> 3.00 V
                  [ R2 ]
                    │
                   GND
```

| Ra-02 pin | Nano pin | Through divider? |
|---|---|---|
| SCK | D13 | **yes** |
| MOSI | D11 | **yes** |
| NSS (CS) | D10 | **yes** |
| RESET | D9 | **yes** |
| MISO | D12 | no (3.3 V out reads as HIGH on a 5 V AVR) |
| DIO0 | D2 | no (output from the module) |
| 3.3V | separate 3.3 V LDO | — |
| GND | GND | — |

- **Power**: use a dedicated 3.3 V regulator (e.g. AMS1117-3.3, ≥ 250 mA)
  with 10 µF + 100 nF next to the module. The Nano's own 3.3 V pin (from the
  USB chip) cannot supply the ~100 mA TX peaks.
- The firmware clocks SPI at 1 MHz (`LORA_SPI_HZ`) so edges stay clean
  through the dividers. A 74LVC125/74AHCT125-type level-shifter module also works.
- On the TFT controller variant, the ST7735 shares SCK/MOSI with the Ra-02.
  One divider per line can feed both modules.

### Radio settings and regulations

`common/protocol.h`: 433.92 MHz, SF7, 250 kHz bandwidth, CR 4/5, sync word
0x2B, 10 dBm, PHY CRC on. Airtime is ~18 ms per control packet and ~21 ms per
telemetry packet. **Check your local rules.** In many regions the 433 MHz SRD
band is limited to 10 mW ERP *and* a duty cycle (e.g. 10 % in the EU). The
default ~20 Hz control link transmits far more often than that. Lower the rate
(`CONTROL_TX_GAP_MS`), or operate under a licence that permits it (e.g. an
amateur-radio licence in the 70 cm band). Change `FPV_LINK_ID` per
car/controller pair when several cars share a field.

## 4. Car pin map (`car/config.h`)

| Pin | Function | Notes |
|---|---|---|
| D0/D1 | USB serial | reserved |
| D2 | Ra-02 DIO0 | RxDone, polled |
| D3 | ESC signal | forward-only brushless ESC (Nuvoton MS51 style), 1000–2000 µs |
| D4 | Front bumper V-156-1C25 | COM→GND, NO→D4, `INPUT_PULLUP`, active LOW |
| D5 | MG90S steering servo | Ackermann linkage, limits in config |
| D6 | SG90 spoiler servo | active rear wing |
| D7 | HC-SR04 TRIG | |
| D8 | HC-SR04 ECHO | |
| D9 | Ra-02 RESET | via divider |
| D10 | Ra-02 NSS | via divider |
| D11 / D12 / D13 | MOSI / MISO / SCK | MOSI, SCK via divider |
| A0 | Headlight LEDs | transistor if > 20 mA |
| A1 | Brake / status LED | |
| A2 | DHT22 (optional) | `USE_DHT22 1`, 10 kΩ pull-up |
| A3, A4, A5, A6, A7 | free | A6/A7 are analog-only (e.g. battery divider) |

**Power**: feed the servos from a 5–6 V BEC/UBEC (≥ 3 A), not from the
Nano's 5 V pin. MG90S stall current alone is ~700 mA. Tie all grounds
together. A 10 kΩ pull-down on the ESC signal keeps it quiet while the Nano
boots.

### Car behaviour

| Condition | Response | Telemetry flag / display |
|---|---|---|
| First 3 s after boot | ESC held at 1000 µs so it arms. Brake LED blinks slowly | `ESC_ARMING` → **SAFE** |
| No valid packet for 450 ms | throttle cut instantly, steering centred, headlights off, brake LED fast-blinks | `FAILSAFE_ACTIVE` → **FAIL** |
| Bumper switch closes | instant throttle cut, held ≥ 1 s after release | `BUMPER_TRIGGERED` → **STOP** |
| Stick pulled fully back | instant cut (E-STOP) | `EMERGENCY_STOP` → **STOP** |
| Obstacle < 35 cm (assist on) | instant cut | `OBSTACLE_BRAKING` → **STOP** |
| Obstacle 35–80 cm (assist on) | throttle capped linearly | — |
| After any of the first four | throttle stays locked until the stick is back at ≤ 5 % | `THROTTLE_LOCKOUT` → **SAFE** |
| Normal driving | slew-limited: 0→100 % in ~0.8 s, 100→0 % in ~0.33 s (protects PLA gears) | throttle % |

Spoiler: down (low drag) when cruising, up above 60 % throttle (hysteresis
down at 45 %), steep air-brake for 0.7 s on any hard throttle cut from above
25 %. A double-click on the controller forces it up.

`loop()` never blocks for long. The worst single waits are one telemetry TX
(~21 ms), one HC-SR04 echo (`pulseIn` capped at 15 ms) and an optional DHT22
read (~6 ms, every 2.5 s). The DHT22 reader keeps interrupts enabled, unlike
common DHT libraries that disable them for ~5 ms. Disabling them stretches
the Servo pulses, and the ESC could read the stretched pulse as throttle.

## 5. Controller pin map (`controller/config.h`)

Fixed for every display mode:

| Pin | Function |
|---|---|
| D0/D1 | USB serial (reserved) |
| D9, D10, D11, D12, D13 | Ra-02 RST, NSS, MOSI, MISO, SCK (dividers as in §3) |
| A0 | Joystick Y: throttle (forward only, pull fully back = E-STOP) |
| A1 | Joystick X: steering |
| A2 | 10 kΩ linear pot: speed limit 30–100 % (ECO ≤ 54, SPORT ≤ 84, RACE) |

### Pin budget and display options

With LoRa (6 pins incl. DIO0), the joystick button and A0–A2 taken, a Nano has
**D4–D8 and A3–A5 (8 digital pins)** plus **A6/A7 (analog input only, no
digital I/O, no pull-up)** left. Direct-driving a 4-digit 7-segment 5461AS
needs 7 segments + 4 digits = **11 pins**, which doesn't fit. The supported
options:

| `DISPLAY_MODE` | Pins used | Extra parts |
|---|---|---|
| `DISPLAY_OLED_SSD1306` (**default**) | A4 = SDA, A5 = SCL (I2C, address 0x3C) | 0.96" 128x64 I2C OLED |
| `DISPLAY_TFT_ST7735` | D7 = CS, D8 = DC, D6 = RST, shares D13 SCK / D11 MOSI | 1.8" 160x128 ST7735 (dividers on its inputs, BL via resistor) |
| `DISPLAY_7SEG_5461AS` | 74HC595: D4 = DS, D5 = SH_CP, D6 = ST_CP. Digits 1–4: D7, D8, A3, A4 | 74HC595, 8 × 1 kΩ |
| `DISPLAY_7SEG_3DIGIT` | segments a–g: D4, D5, D6, D7, D8, A3, A4. Digits 1–3: D2, D3, A5 | 7 × 1 kΩ. **DIO0 not wired** (RX by register polling) and **button moves to A6** with an external 10 kΩ pull-up to 5 V |
| `DISPLAY_SERIAL` | none (USB serial, 115200 baud) | — |
| `DISPLAY_NONE` | none | — |

In every mode except `DISPLAY_7SEG_3DIGIT`, the joystick button is on **D3**
(`INPUT_PULLUP`, to GND) and Ra-02 DIO0 is on **D2**. A `static_assert` in
each `config.h` fails the build if two functions share a pin.

**5461AS notes** (common cathode; pins 12, 9, 8, 6 = digits 1–4; 11, 7, 4,
2, 1, 10, 5, 3 = a, b, c, d, e, f, g, dp). Put a resistor on every *segment*
line, never on the digit commons. A digit pin sinks all lit segments: with
1 kΩ that is ~3 mA × 7 ≈ 22 mA, within the AVR's 40 mA absolute rating. For
a brighter display, drive the digit commons through NPN transistors and set
`SEG_DIGIT_ACTIVE_LOW 0`. 74HC595: QA–QG = a–g, QH = dp, OE → GND,
MR → 5 V. Multiplexing runs from a 1 kHz Timer2 interrupt, so it stays
flicker-free while `loop()` sits in a LoRa transmit.

7-segment messages: `E 45` / `S 45` / `r 45` (mode + throttle %), `d 42`
(obstacle cm), `FAIL` (blinking: link lost or car failsafe), `StOP`, `SAFE`
(arming / release throttle), ` Err` (LoRa module not found), and `L On`,
`AOFF`, `S On` after button gestures (3-digit variants: `FAL`, `StP`, `SAF`,
`Err`, `d42`, `L 1`).

### Controls

| Input | Action |
|---|---|
| Stick forward | throttle (deadzone `JOY_DEADZONE`) |
| Stick fully back | E-STOP while held |
| Stick left/right | steering −100…+100 |
| Click | headlights on/off |
| Double-click | spoiler override (force up) on/off |
| Long press (0.8 s) | obstacle assist on/off (default on) |
| Pot | speed limit 30–100 %: ECO / SPORT / RACE |

**Calibration**: the stick centre is sampled at power-up, so keep your hands
off the stick while switching on. If the reading is more than 80 counts from
mid-scale, the `JOY_*_CENTER` defaults are used. Set `JOY_Y_MAX`,
`JOY_X_MIN/MAX`, the `*_INVERT` flags and `POT_RAW_MIN/MAX` from the raw values
an `AnalogReadSerial` sketch prints at the stick's end stops.

### Link timing

The controller sends a 7-byte control packet, waits `CONTROL_TX_GAP_MS`, and
sends again. Every 3rd packet sets `CTRL_FLAG_TELEMETRY_REQUEST`. The car
answers immediately with an 11-byte telemetry packet, and the controller
keeps a 70 ms receive window open before transmitting again. One half-duplex
radio never talks over the other, telemetry arrives about every 150–160 ms,
and the worst gap between control packets (~65 ms) stays far inside the car's
450 ms failsafe. The controller shows **FAIL / LINK LOST** after 600 ms
without telemetry.

## 6. Protocol (`common/protocol.h`)

Packed, little-endian. Byte 0 is the magic/type and the last byte is a CRC-8
(poly 0x07) seeded with `FPV_LINK_ID ^ (FPV_PROTOCOL_VERSION << 4)`.

| ControlPacket (7 B) | | TelemetryPacket (11 B) | |
|---|---|---|---|
| `magic` | 0xC7 | `magic` | 0x7E |
| `seq` | u8 | `seq` | u8, echoes the request |
| `throttle` | u8 0..255 | `applied_throttle_pct` | u8 0..100 |
| `steering` | i8 −100..100 | `obstacle_cm` | u16, 0xFFFF = none |
| `speed_limit_pct` | u8 30..100 | `speed_mode` | 0 ECO, 1 SPORT, 2 RACE |
| `flags` | headlights, spoiler override, e-stop, obstacle assist, (bit 7) telemetry request | `flags` | bumper, failsafe, obstacle braking, e-stop, ESC arming, throttle lockout |
| `crc` | u8 | `rssi_dbm` | i8, RSSI of control packets at the car |
| | | `temp_c_x10` | i16, −32768 = no DHT22 |
| | | `crc` | u8 |

## 7. Bring-up and safety verification

Do all of this **with the wheels off the ground or the pinion removed**.

**ESC arming**
1. Switch on the controller first, hands off the stick. It shows **FAIL /
   LINK LOST** until the car answers.
2. Power the car. The brake LED blinks slowly for 3 s while the ESC receives
   1000 µs, and the ESC should play its arming tones. The display shows **SAFE
   / ESC ARMING**, then **THR 0%**.
3. If it stays on **SAFE / THROTTLE TO 0**, the car sees throttle above 5 %:
   check the stick centre / `JOY_Y_INVERT`.
4. If your ESC doesn't arm, raise `ESC_ARM_TIME_MS` or adjust
   `ESC_PULSE_OFF_US`. If it needs throttle-range calibration, do that once
   with a servo tester. This firmware never sends full throttle at power-up.
5. Push the stick slowly. The motor should start around `ESC_PULSE_MIN_RUN_US`
   and ramp smoothly. If it doesn't spin until well into the stroke, raise
   `ESC_PULSE_MIN_RUN_US`.

**Failsafe**
1. Run the motor at ~30 %.
2. Switch the controller off. Within 0.45 s the motor must stop, steering
   centres, headlights go off and the brake LED fast-blinks.
3. Hold the stick at ~30 % and switch the controller on again. The motor
   must **not** start: the display shows **FAIL / CAR FAILSAFE** until you
   release the stick to zero.

**Other cuts**
- Pull the stick fully back while driving → **STOP / E-STOP**, motor stops instantly.
- Press the bumper switch → **STOP / BUMPER HIT**. Throttle resumes only ≥ 1 s
  after release *and* after the stick returns to zero.
- Hand in front of the HC-SR04 (assist on): below 80 cm the speed drops,
  below 35 cm → **STOP / OBSTACLE BRAKE**. A long press disables assist.

**Steering**: set `STEER_CENTER_DEG` / `STEER_TRIM_DEG` so the wheels point
straight, then narrow `STEER_MIN_DEG` / `STEER_MAX_DEG` until the servo no
longer buzzes against the linkage stops at full lock.

## 8. Troubleshooting

| Symptom | Likely cause |
|---|---|
| Display **NO RF** / `Err`, car brake LED fast-blinks from boot | Ra-02 not answering on SPI: wiring, 3.3 V supply, dividers, NSS/RST pins |
| Link works only at short range | missing/wrong antenna, `FPV_LORA_*` mismatch, Ra-02 brown-out during TX (add capacitance) |
| Car never leaves **FAIL** | the two boards were built from different `protocol.h` (`FPV_LINK_ID` / version) |
| Servos twitch every few seconds | DHT22 wiring or a weak servo supply. Try `USE_DHT22 0` to isolate it |
| Servos buzz / ESC misbehaves on an LGT8F328P | clock divider not set to 2 (16 MHz) |
| OLED blank | I2C address is not 0x3C, or the module needs `U8X8_SH1106_128X64_NONAME_HW_I2C` (1.3" SH1106) |
| TFT colours/offsets wrong | change `TFT_INIT_TAB` to `INITR_GREENTAB` / `INITR_REDTAB` |
