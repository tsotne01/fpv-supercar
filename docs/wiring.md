# Wiring Guide & Electrical Schematics — `fpv-supercar`

> [!CAUTION]
> **Read these three hardware rules before powering anything on:**
> 1. **Never power a `Ra-02` LoRa module without an antenna connected** to its U.FL / IPEX port — transmitting into an open RF port can permanently damage the SX1278 PA stage.
> 2. **`Ra-02` is a 3.3 V device** (`VCC` max 3.7 V, SPI logic 3.3 V). Power it from `3.3 V` (or a dedicated 3.3 V LDO if brownouts occur) and use **resistor voltage dividers** on the 4 Arduino-to-LoRa output lines (`MOSI`, `SCK`, `NSS`, `RST`).
> 3. **Disconnect the ESC red center wire (`+5 V`)** if using the external `5 V UBEC` (or check whether your ESC is OPTO). Never tie two separate 5 V regulators together!

---

## 1. System Power & Signal Architecture

```mermaid
flowchart LR
    BAT["2S / 3S LiPo (XT60)<br/>7.4 V - 11.1 V"] -->|High Current| ESC["30A Brushless ESC"]
    BAT -->|Input| UBEC["5V UBEC Regulator"]
    ESC -->|3-Phase A/B/C| MOTOR["A2212 or RS2205<br/>Brushless Motor"]

    UBEC -->|Clean 5V + GND| NANO["Arduino Nano (Car)<br/>5V / GND"]
    UBEC -->|5V + GND| MG90S["MG90S Steering Servo"]
    UBEC -->|5V + GND| SG90["SG90 Kamm-Flap Servo"]

    NANO -->|D3 PWM| ESC
    NANO -->|D5 PWM| MG90S
    NANO -->|D6 PWM| SG90
    NANO -->|D7/D8| US["HC-SR04 Ultrasonic<br/>(Flush 20deg Eyes)"]
    NANO -->|D4| BUMP["V-156-1C25 Switch<br/>(Hidden Flex Lip)"]
    NANO -->|SPI + Voltage Dividers| LORA["LoRa Ra-02 (3.3V)<br/>433 MHz + Antenna"]
```

---

## 2. LoRa `Ra-02` 5 V ↔ 3.3 V Level Shifting

Arduino Nano pins output **5 V**, whereas the `Ra-02` SX1278 inputs tolerate **3.3 V** max. Build this simple resistor divider for each of the **4 signals going from Nano → Ra-02** (`MOSI D11`, `SCK D13`, `NSS D10`, `RST D9`):

```text
  Arduino Pin (5 V) ────[ 1 kΩ (or 2.2 kΩ) ]────┬────▶ Ra-02 Input (3.3 V)
                                                │
                                          [ 2 kΩ (or 3.3 kΩ) ]
                                                │
                                               GND
```

- **Nano `MISO` (`D12`) ← `Ra-02 MISO`:** Direct wire (3.3 V HIGH is reliably read as HIGH by 5 V ATmega328P/LGT8F328P).
- **Nano `DIO0` (`D2`) ← `Ra-02 DIO0`:** Direct wire (input on Nano).
- **`Ra-02 VCC`:** Connect to **`3.3 V`** (and add a 10 µF – 100 µF decoupling capacitor between `3.3 V` and `GND` close to the module if you see reset drops during TX).

---

## 3. Car Unit Wiring (`firmware/car/config.h`)

### Pin Map

| Arduino Nano Pin | Direction | Connected Module / Pin | Notes |
|---|---|---|---|
| `D2` | Input | `Ra-02 DIO0` | RxDone flag (polled) |
| `D3` | Output (PWM) | `ESC` Signal (White/Yellow) | Connect ESC `GND` to common `GND`; **leave ESC red `+5V` disconnected** if using UBEC |
| `D4` | Input (`INPUT_PULLUP`) | `V-156-1C25` `NO` terminal | Wire `COM` terminal to `GND` (active LOW on impact) |
| `D5` | Output (PWM) | `TowerPro MG90S` Signal | Servo `+5V` and `GND` go to **5 V UBEC**, not Nano 5V pin |
| `D6` | Output (PWM) | `SG90` Kamm Flap Signal | Actuates flush rear aero flap; servo `+5V` and `GND` go to **5 V UBEC** |
| `D7` | Output | `HC-SR04 TRIG` | Ultrasonic trigger |
| `D8` | Input | `HC-SR04 ECHO` | Ultrasonic echo (`5 V` logic) |
| `D9` | Output (via divider) | `Ra-02 RST` | 5 V → 3.3 V resistor divider |
| `D10` | Output (via divider) | `Ra-02 NSS` | 5 V → 3.3 V resistor divider |
| `D11` | Output (via divider) | `Ra-02 MOSI` | 5 V → 3.3 V resistor divider |
| `D12` | Input | `Ra-02 MISO` | Direct 3.3 V → 5 V input |
| `D13` | Output (via divider) | `Ra-02 SCK` | 5 V → 3.3 V resistor divider |
| `A0` | Output | Front Headlight LEDs (+) | Through 220 Ω resistor to `GND` (use NPN transistor if > 20 mA) |
| `A1` | Output | Rear Brake / Status LED (+) | Through 220 Ω resistor to `GND` |
| `A2` | Input/Output (Optional) | `DHT22 DATA` | Only if `USE_DHT22 1`; requires 10 kΩ pull-up to `5 V` |
| `5V` / `GND` | Power Input | `5V UBEC` Output (`+5V` / `GND`) | Common ground shared with LiPo, ESC, Nano, Servos, and Ra-02 |

> [!WARNING]
> **LGT8F328P USB-C Nano Clones (boards with `PE1`/`PEC` pins):**
> In Arduino IDE, select **Tools → Clock Divider → `2` (16 MHz)** for the car firmware! At the default 32 MHz clock, the AVR `Servo` library timer overflows and drives the ESC/servos at ~280 Hz instead of 50 Hz. `car/config.h` enforces this at compile time.

---

### Antenna & Stage 2 FPV Notes (Car & Controller)
- **433 MHz `Ra-02` Antenna Placement:** PLA plastic is **RF-transparent at 433 MHz**. An internal helical spring antenna or a U.FL → PCB/wire dipole mounted longitudinally under the rear hatch/canopy works reliably at 100–300+ m range with zero aerodynamic drag or crash exposure. Only keep the antenna element away from carbon-fiber tape, large LiPo cells, or motor phase wires. If you use an external SMA whip instead, drill the controller `Ø6.5 mm` SMA bulkhead knock-out cleanly.
- **Stage 2 FPV (`ESP32-CAM` + 3.5" Controller TFT):** Route the `24-pin FPC` ribbon through the shielded windshield port slit, seat the camera lens in the `11_canopy_battery_hatch.stl` shroud, and velcro/bolt the `ESP32-CAM` board flat onto the rear electronics deck (`5 V` from UBEC, independent of the Nano). On the controller side, removing the snap-in `18_controller_display_bezel.stl` reveals the native `3.5" 320×480 SPI TFT` window ready for an `ESP32`.

---

## 4. Handheld Controller Wiring (`firmware/controller/config.h`)

### Shared Connections (All Display Modes)

| Arduino Nano Pin | Connected Module / Pin | Notes |
|---|---|---|
| `D9` | `Ra-02 RST` | Through 5 V → 3.3 V divider |
| `D10` | `Ra-02 NSS` | Through 5 V → 3.3 V divider |
| `D11` | `Ra-02 MOSI` | Through 5 V → 3.3 V divider |
| `D12` | `Ra-02 MISO` | Direct wire |
| `D13` | `Ra-02 SCK` | Through 5 V → 3.3 V divider |
| `A0` | Joystick `VRY` (Throttle) | Powered from `5 V` & `GND` |
| `A1` | Joystick `VRX` (Steering) | Powered from `5 V` & `GND` |
| `A2` | Speed-Limit Potentiometer Wiper | Outer pins to `5 V` and `GND` |
| `USB` | 5 V Power Bank / USB Port | Powers Nano + display + peripherals |

### Display-Specific Pins (Choose `DISPLAY_MODE` in `firmware/controller/config.h`)

#### Option A: `DISPLAY_OLED_SSD1306` (Default — Cleanest 2-Wire Wiring)
- **`D2`** ← `Ra-02 DIO0`
- **`D3`** ← Joystick `SW` button (other side to `GND`, uses internal pull-up)
- **`A4`** ↔ OLED `SDA`
- **`A5`** → OLED `SCL`
- OLED `VCC` → `5 V` (or `3.3 V` depending on module regulator), `GND` → `GND`

#### Option B: `DISPLAY_TFT_ST7735` (1.8" 160×128 SPI Color Dashboard)
- **`D2`** ← `Ra-02 DIO0`
- **`D3`** ← Joystick `SW` button
- **`D6`** → TFT `RST`
- **`D7`** → TFT `CS`
- **`D8`** → TFT `DC` (`A0`/`RS`)
- **`D11` (`MOSI`)** & **`D13` (`SCK`)** shared with `Ra-02` (connect TFT lines directly or via 1 kΩ series resistors if your 1.8" TFT module lacks 5 V level buffers; check `VCC`/backlight jumper on your red PCB!)

#### Option C: `DISPLAY_7SEG_3DIGIT` (Direct-Drive `5461AS` — Zero Extra ICs)
Uses 3 of the 4 digits on a `5461AS` common-cathode display without needing a `74HC595` shift register (Digit 4 left unconnected):
- **`Ra-02 DIO0`**: **Leave unconnected** (firmware polls SPI automatically, freeing `D2`)
- **Joystick `SW` button** → **`A6`** (analog-only pin: **add an external 10 kΩ pull-up resistor from `A6` to `5 V`**, button pulls `A6` to `GND`)
- **Segments (`a..g`)** through **220 Ω–330 Ω current-limiting resistors**:
  `a=D4`, `b=D5`, `c=D6`, `d=D7`, `e=D8`, `f=A3`, `g=A4`
- **Digit Cathodes (1..3)**: `DIG1=D2`, `DIG2=D3`, `DIG3=A5`

#### Option D: `DISPLAY_7SEG_5461AS` (Full 4-Digit via `74HC595` Shift Register)
- **`D2`** ← `Ra-02 DIO0`, **`D3`** ← Joystick `SW` button
- **`74HC595`**: `DS = D4`, `SH_CP = D5`, `ST_CP = D6` (`QA..QG` → segments `a..g` via 220 Ω resistors)
- **Digit Cathodes (1..4)**: `DIG1=D7`, `DIG2=D8`, `DIG3=A3`, `DIG4=A4`
