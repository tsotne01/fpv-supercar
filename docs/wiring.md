# Wiring Guide & Electrical Schematics — `fpv-supercar`

![Full Wiring Schematic](images/wiring_diagram.png)

*Regenerate with `python cad/render_wiring.py`. Every pin in this guide is taken from
[`firmware/car/config.h`](../firmware/car/config.h) and
[`firmware/controller/config.h`](../firmware/controller/config.h). If you change a pin
there, update this page and the renderer as well.*

> [!CAUTION]
> **Five rules to check before anything gets power:**
> 1. **Fit the 433 MHz antenna to every `Ra-02` before it gets power.** If the module
>    transmits into an open U.FL/IPEX port, it can destroy the SX1278 power amplifier.
>    To test failsafe, switch the controller off. Don't pull the antenna.
> 2. **The `Ra-02` is a 3.3 V part.** Power it from a **dedicated 3.3 V LDO**, not from
>    5 V. The 4 signals that go from the Nano into the module (`SCK`, `MOSI`, `NSS`,
>    `RST`) each need a **1 kΩ / 2 kΩ divider**.
> 3. **Cut or remove the red `+5 V` wire on the ESC servo lead.** On the car, the UBEC
>    is the only 5 V source. Never connect two regulators in parallel.
> 4. **The car's UBEC 5 V goes to the Nano `5V` pin, not `VIN`.** `VIN` feeds the
>    Nano's own 5 V regulator, which needs about 6.5 V or more. Fed with 5 V, the rail
>    sags to about 4 V and the board browns out.
> 5. **Use one common ground.** LiPo −, ESC, UBEC, Nano, Ra-02, LDO, servos, HC-SR04,
>    bumper switch and LEDs all share GND. In the schematic, every ground symbol is
>    the same net.

> [!TIP]
> **Where each wire physically goes:** [§8 Physical Wire Routing & Printed Clips](#8-physical-wire-routing--printed-clips)
> shows every bundle routed through the zip-tie arches, combs and snap C-clips printed into
> `01a`, `01b` and `16` ([`images/wire_routing_diagram.png`](images/wire_routing_diagram.png)).

---

## 0. Audit Summary: Things That Commonly Trip Builders Up

These notes come from reading the firmware and CAD sources directly. Read them once
before you start.

| Topic | What the source says | What you do |
|---|---|---|
| **LoRa TX power** | `FPV_LORA_TX_POWER_DBM 10` (10 dBm on the Ra-02 `PA_BOOST` pin), 433.92 MHz, SF7 / 250 kHz | TX bursts draw tens of mA. At 17–20 dBm they draw roughly 90–120 mA. The Nano `3V3` pin comes from the USB chip and is **not** sized for this, so use an **AMS1117-3.3 / HT7333 / MCP1700-3302 LDO (≥ 250 mA)** from 5 V, with **10–100 µF + 100 nF** right at the Ra-02 `VCC` pin. On USB power (≈ 4.7 V after the Nano's diode), a low-dropout part (HT7333, MCP1700) has more margin than the AMS1117. |
| **Nano `3V3` pin** | Not used by the firmware | Leave it **unconnected**. You can use it only for a quick bench check with a 100 µF cap. In that setup, brownouts show up as `LORA NOT FOUND` / `NO RF` or resets during TX. |
| **MISO / DIO0 into the Nano** | Direct wires | A 3.3 V HIGH reads as HIGH on a 5 V AVR (threshold ≈ 3.0 V), but the margin is thin. If SPI is flaky, check the LDO output (it should be 3.3 V, not 3.0 V) or swap the dividers for a 74AHCT125 / 74LVC125 buffer module. |
| **LGT8F328P clones** | `car/config.h` refuses to compile above 16 MHz | Board: *LGT8F328*, variant *328P-LQFP32*. Set **Clock Divider = 2 (16 MHz) on the car**. The controller works at 16 or 32 MHz. Install the **CH340** USB driver if no COM port appears. |
| **LGT8F328P 3.3 V / 5 V jumper or switch** (some boards) | All dividers assume **5 V logic** | **Keep the board at 5 V.** At 3.3 V the dividers would drop the Ra-02 signals to ≈ 2.2 V, which is too low, and the 5 V `HC-SR04 ECHO` would overdrive a 3.3 V MCU. |
| **LGT8F328P extra pads** (vendor-labelled `PE…`, `SWC`/`SWD`, `DAC`) | Not used | Leave them unconnected. `A6` is read with `analogRead()` only, so it works on both chips. |
| **`CTRL_TOGGLE` (CAD)** | `cad/parts.py` cuts a Ø6.2 mm hole for an **MTS-102** toggle next to the speed pot. **`controller/config.h` assigns no pin to it.** | The toggle is an **optional power switch** in the power-bank 5 V lead (see Step 5). The firmware never reads it. If you don't want a switch, leave the hole empty or fit a blanking plug. It is **not** a "mode" input. ECO / SPORT / RACE come from the **speed pot**. |
| **5461AS segment resistors** | `firmware/README.md`: 1 kΩ | **Use 1 kΩ on every segment line**, never on the digit commons. With 220 Ω, one digit pin would sink about 7 × 13 mA ≈ 95 mA, which is over the AVR's 40 mA absolute limit. The previous version of this page said 220–330 Ω, and that was wrong. If you want it brighter, drive the digits through NPN transistors and set `SEG_DIGIT_ACTIVE_LOW 0`. |
| **3-digit mode re-uses `D2` / `D3`** | `DISPLAY_7SEG_3DIGIT`: `PIN_LORA_DIO0 -1`, button on `A6` | **Disconnect Ra-02 `DIO0` from `D2` and the joystick `SW` from `D3`** before you flash this mode. Those pins become digit drivers. If the old wires stay, the outputs fight the Ra-02 and the button. |
| **ESC servo lead** | Forward-only, 1000–2000 µs, armed with 1000 µs for 3 s | Signal goes to `D3` and black goes to Nano GND. **Cut or remove the red wire.** Optional: put 10 kΩ from `D3` to GND so the ESC sees LOW while the Nano boots. |
| **Kamm flap = "spoiler" in the firmware** | `PIN_SPOILER_SERVO 6`, `SPOILER_*_DEG` are **servo** degrees | The CAD flap travels 0–18°. Tune `SPOILER_DOWN/UP/AIRBRAKE_DEG` on the bench so the linkage never binds (see Step 3). |
| **Failsafe** | `FAILSAFE_TIMEOUT_MS 450` | When the controller turns off, the car cuts throttle within **450 ms**. |

---

## 1. System Power & Signal Architecture

```mermaid
flowchart LR
    BAT["2S / 3S LiPo (XT60)<br/>7.4 V - 12.6 V"] -->|High current| ESC["30A Brushless ESC<br/>(red +5V lead CUT)"]
    BAT -->|Parallel tap| UBEC["5V UBEC (>= 3 A)"]
    ESC -->|3-phase A/B/C| MOTOR["A2212 or RS2205<br/>Brushless Motor"]

    UBEC -->|5V to Nano 5V pin, not VIN| NANO["Arduino Nano (Car)"]
    UBEC -->|5V + GND| MG90S["MG90S Steering Servo"]
    UBEC -->|5V + GND| SG90["SG90 Kamm-Flap Servo"]
    UBEC -->|5V| LDO["3.3V LDO + 10-100uF"]
    LDO -->|3.3V| LORA["Ra-02 433 MHz + Antenna"]

    NANO -->|D3 PWM| ESC
    NANO -->|D5 PWM| MG90S
    NANO -->|D6 PWM| SG90
    NANO -->|D7 / D8| US["HC-SR04"]
    BUMP["V-156-1C25 (NO/COM)"] -->|D4 active LOW| NANO
    NANO -->|SPI via 1k/2k dividers| LORA
    NANO -->|A0 / A1 via 220 ohm| LEDS["Headlights x2 / Brake LED"]
```

---

## 2. Ra-02 5 V → 3.3 V Level Shifting (Car **and** Controller)

```text
  Nano pin (5 V) ──[ 1 kΩ ]──┬──▶ Ra-02 input (3.33 V)      alt: 2.2 kΩ / 3.3 kΩ → 3.0 V
                             │
                          [ 2 kΩ ]
                             │
                            GND
```

| Ra-02 pin | Nano pin | Through divider? |
|---|---|---|
| `SCK` | `D13` | **yes** |
| `MOSI` | `D11` | **yes** |
| `NSS` | `D10` | **yes** |
| `RST` | `D9` | **yes** |
| `MISO` | `D12` | no, direct |
| `DIO0` | `D2` | no, direct (**not wired** in controller mode `DISPLAY_7SEG_3DIGIT`) |
| `3.3V` | **3.3 V LDO output** | add 10–100 µF + 100 nF at the module |
| `GND` | common GND | — |

The firmware runs SPI at 1 MHz (`LORA_SPI_HZ`), so edges stay clean through the
dividers. While the Nano boots, its pins float and the 2 kΩ resistors hold `RST`
low. That keeps the radio in reset until the firmware starts.

---

## 3. Car Pin Map (`firmware/car/config.h`)

| Nano pin | Dir | Connects to | Notes |
|---|---|---|---|
| `D0` / `D1` | — | USB serial | Reserved. Don't use. |
| `D2` | in | `Ra-02 DIO0` | Direct. RxDone flag, polled. |
| `D3` | out | ESC signal (white/yellow) | ESC black goes to GND. **ESC red is cut.** Optional 10 kΩ from `D3` to GND. |
| `D4` | in | `V-156-1C25` **`NO`** | `INPUT_PULLUP`. **`COM` → GND**, **`NC` left unconnected**. Active LOW. |
| `D5` | out | `MG90S` signal (orange) | Servo red/brown go to the **UBEC** 5 V / GND. |
| `D6` | out | `SG90` signal (orange) | Kamm flap (`PIN_SPOILER_SERVO`). Power from the **UBEC**. |
| `D7` | out | `HC-SR04 TRIG` | |
| `D8` | in | `HC-SR04 ECHO` | 5 V logic is fine on a 5 V Nano. |
| `D9` | out | `Ra-02 RST` | 1k/2k divider |
| `D10` | out | `Ra-02 NSS` | 1k/2k divider |
| `D11` | out | `Ra-02 MOSI` | 1k/2k divider |
| `D12` | in | `Ra-02 MISO` | Direct |
| `D13` | out | `Ra-02 SCK` | 1k/2k divider. The on-board LED flickers, which is normal. |
| `A0` | out | 2 × white headlight LEDs | **One 220 Ω per LED**: `A0 → 220 Ω → LED anode`, cathode → GND. About 8.6 mA each, ≈ 17 mA total. Use an NPN/MOSFET for anything brighter than 20 mA. |
| `A1` | out | Red brake/status LED | `A1 → 220 Ω → LED → GND` (≈ 14 mA) |
| `A2` | i/o | `DHT22 DATA` (optional) | Only with `USE_DHT22 1`. Add a 10 kΩ pull-up from DATA to 5 V. |
| `A3`–`A7` | — | free | `A6` / `A7` are analog-only (e.g. a battery divider later). |
| `5V` | power in | UBEC +5 V | **Not `VIN`.** |
| `GND` | — | common GND | |
| `3V3` | — | **leave unconnected** | Too weak for Ra-02 TX peaks |

**LED polarity:** `LED_ACTIVE_LEVEL HIGH` means the pin *sources* current (pin → resistor →
LED → GND). If you wire the LEDs from 5 V into the pin instead, set it to `LOW`.

---

## 4. Controller Pin Map (`firmware/controller/config.h`)

**Shared by every display mode:**

| Nano pin | Connects to | Notes |
|---|---|---|
| `D9` / `D10` / `D11` / `D13` | `Ra-02 RST` / `NSS` / `MOSI` / `SCK` | 1k/2k dividers |
| `D12` | `Ra-02 MISO` | direct |
| `A0` | `KY-023 VRy` | throttle (forward only; pull fully back for E-STOP) |
| `A1` | `KY-023 VRx` | steering |
| `A2` | 10 kΩ pot wiper | speed limit 30–100 % (ECO ≤ 54, SPORT ≤ 84, RACE) |
| `5V` | KY-023 `+5V`, pot end, OLED `VCC`, LDO `VIN` | the 5 V rail comes from the power bank through the Nano's USB jack |
| `GND` | KY-023 `GND`, pot end, OLED `GND`, LDO, Ra-02 | common ground |
| `USB` | 5 V power bank | ≥ 1 A. Pick one without low-load auto-off, because the controller only draws ≈ 60–120 mA. |

**`KY-023` header** (left to right): `GND`, `+5V`, `VRx`, `VRy`, `SW`. Which way is X
and which is Y depends on how you mount the module. If an axis works backwards, flip
`JOY_X_INVERT` / `JOY_Y_INVERT` instead of re-wiring. Keep your hands off the stick at
power-up, because the centre is auto-calibrated.

**Pot:** if turning it clockwise lowers the speed limit, swap its two outer legs or set
`POT_INVERT 1`.

### Display-specific pins (choose `DISPLAY_MODE`; wire **one** display only)

#### A · `DISPLAY_OLED_SSD1306` (default)
- `D2` ← `Ra-02 DIO0`, `D3` ← joystick `SW` (other side is already GND on the KY-023; `INPUT_PULLUP`)
- `A4` ↔ OLED `SDA`, `A5` → OLED `SCL` (I²C address `0x3C`)
- OLED `VCC` → **5 V** (most 4-pin modules have their own regulator), `GND` → GND.
  Free pins in this mode: `D4`–`D8`, `A3`, `A6`, `A7`.

#### B · `DISPLAY_TFT_ST7735` (1.8" 160×128 SPI)
- `D2` ← `DIO0`, `D3` ← `SW` (unchanged)
- `D7` → TFT `CS`, `D8` → TFT `DC` (`A0`/`RS`), `D6` → TFT `RST`. **Put each one through its own 1k/2k divider** (3 extra pairs).
- TFT `SDA` / `SCK` connect to the **3.3 V output node** of the existing `MOSI` / `SCK` dividers, so one divider feeds both modules.
- TFT `VCC` → 5 V on red-PCB modules with the on-board regulator (check the `J1` jumper). `LED`/`BL` → 3.3 V, or 5 V through the module's series resistor (check your board).

#### C · `DISPLAY_7SEG_3DIGIT` (5461AS direct, no IC)
- **Ra-02 `DIO0`: not connected** (the firmware polls the radio). `D2` becomes digit 1.
- **Joystick `SW` → `A6`**, plus an **external 10 kΩ pull-up from `A6` to 5 V**. `A6` has no internal pull-up.
- Segments through **1 kΩ each**: `a=D4`, `b=D5`, `c=D6`, `d=D7`, `e=D8`, `f=A3`, `g=A4`
- Digit commons (no resistor): `DIG1=D2`, `DIG2=D3`, `DIG3=A5`. Digit 4 is not connected.

#### D · `DISPLAY_7SEG_5461AS` (4 digits via `74HC595`)
- `D2` ← `DIO0`, `D3` ← `SW` (unchanged)
- `74HC595`: `DS (14) = D4`, `SH_CP (11) = D5`, `ST_CP (12) = D6`, `OE (13) → GND`, `MR (10) → 5V`, `VCC (16) → 5V`, `GND (8) → GND`, 100 nF across VCC/GND
- `QA..QG` → segments `a..g` through **1 kΩ each**. `QH` → `dp` is optional; the firmware never lights it.
- Digit commons: `DIG1=D7`, `DIG2=D8`, `DIG3=A3`, `DIG4=A4`

**5461AS pinout** (common cathode): digits 1–4 = pins `12, 9, 8, 6`;
segments `a, b, c, d, e, f, g, dp` = pins `11, 7, 4, 2, 1, 10, 5, 3`.

---

## 5. Wire-by-Wire Assembly Checklists

Work through the steps in order. **Do not plug in the LiPo until Step 6.** Use a
multimeter set to continuity (beep) and DC volts.

### Step 1 — Power rail (car)
1. Make an XT60 pigtail that splits into **two parallel branches**: thick leads to the **ESC** `+`/`−`, and thin leads to the **UBEC input** `+`/`−`. Get the polarity right: red to red, black to black.
2. Solder the **3 motor phase wires** from the ESC to the motor in any order. You fix the spin direction later by swapping any two of them.
3. On the ESC's 3-pin servo lead: **cut the red wire back and insulate it with heat-shrink**, or pull its pin out of the housing.
4. UBEC output **+5 V → Nano `5V`** and **UBEC GND → Nano `GND`**. Make this the 5 V / GND distribution point (a small perfboard strip or a Wago-style splice).
5. From that same 5 V / GND point, run leads for: MG90S, SG90, HC-SR04 `VCC`/`GND`, the 3.3 V LDO `VIN`/`GND`, and the DHT22 if you fit one.
   *Optional:* solder 470–1000 µF / 10 V across 5 V and GND near the servos.

**Bench check (no LiPo, no USB):**
- [ ] No continuity between LiPo `+` and `−` at the XT60.
- [ ] No continuity between the 5 V point and GND.
- [ ] Continuity between LiPo `−`, the ESC black signal wire, Nano `GND` and the UBEC output GND.
- [ ] The ESC red lead is not connected to anything.
- [ ] Nothing is connected to the Nano `VIN` pin.

### Step 2 — Voltage dividers & Ra-02 (car, then repeat for the controller)
1. Screw the **antenna** onto the Ra-02 first.
2. Wire the 3.3 V LDO: `VIN` ← 5 V, `GND` ← GND, `VOUT` → Ra-02 `3.3V`. Solder **10–100 µF + 100 nF** across Ra-02 `3.3V`/`GND`, as close to the module as you can.
3. Build four dividers. Each one is: Nano pin → **1 kΩ** → junction → Ra-02 pin, and junction → **2 kΩ** → GND.
   - `D13 → 1k → [SCK] → 2k → GND`
   - `D11 → 1k → [MOSI] → 2k → GND`
   - `D10 → 1k → [NSS] → 2k → GND`
   - `D9 → 1k → [RST] → 2k → GND`
4. Direct wires: Ra-02 `MISO → D12` and Ra-02 `DIO0 → D2`. Skip `DIO0` on a controller built for mode C.
5. Ra-02 `GND` → common GND. Leave the Nano `3V3` pin unused.

**Bench check (USB only, Nano running, Ra-02 still unplugged or before you solder the module):**
- [ ] LDO output reads **3.25–3.35 V**.
- [ ] Each divider junction reads ≈ 3.3 V when its Nano pin is HIGH and ≈ 0 V when LOW. (Upload a blink sketch on the pin, or measure after the LoRa firmware starts: `NSS` idles HIGH ≈ 3.3 V and `RST` sits HIGH ≈ 3.3 V.)
- [ ] No Ra-02 input pin ever measures more than **3.6 V**.

### Step 3 — Drivetrain & servos (car)
1. ESC signal (white/yellow) → `D3`. ESC black → GND.
2. MG90S: orange → `D5`, red → **UBEC 5 V**, brown → GND.
3. SG90 (Kamm flap): orange → `D6`, red → **UBEC 5 V**, brown → GND.
4. Leave the servo horns **off** until the first power-up has centred the servos.

**Bench check:**
- [ ] No servo red wire goes to a Nano pin. All of them go to the UBEC 5 V point.
- [ ] After flashing, the MG90S sits at `STEER_CENTER_DEG` (90°) and the SG90 at `SPOILER_DOWN_DEG` (20°). Now fit the horns so that the wheels point straight and the flap sits flush.
- [ ] Sweep the flap through `SPOILER_UP_DEG` (70°) and `SPOILER_AIRBRAKE_DEG` (110°) by hand or in a test sketch. The CAD flap only travels 0–18°, so shorten the horn arm or lower those values until nothing binds.

### Step 4 — Nose sensors & LEDs (car)
1. **HC-SR04:** `VCC → 5V`, `TRIG → D7`, `ECHO → D8`, `GND → GND`.
2. **V-156-1C25 bumper switch:** the terminals are moulded `C` (COM), `NO` and `NC`. **`COM → GND`**, **`NO → D4`**, and **`NC` stays unconnected**. If the markings are unreadable, use the meter: `NO` is the terminal that only beeps to `COM` while the lever is pressed. Use a twisted pair and keep it away from the motor phase wires. The firmware cuts throttle on the very first LOW sample, so electrical noise shows up as false (safe) stops. A 100 nF cap from `D4` to GND fixes that.
3. **Headlights:** two white LEDs, **each with its own 220 Ω**: `A0 → 220 Ω → LED anode (long leg)`, cathode (short leg / flat side) → GND.
4. **Brake LED:** `A1 → 220 Ω → red LED anode`, cathode → GND.
5. *(Optional)* **DHT22:** `VCC → 5V`, `DATA → A2` with a 10 kΩ pull-up to 5 V, `GND → GND`. Then set `USE_DHT22 1`.

**Bench check (USB only, car firmware running):**
- [ ] The brake LED fast-blinks (no link yet) or slow-blinks for the first 3 s (ESC arming).
- [ ] `D4` measures ≈ 5 V released and 0 V with the lever pressed.
- [ ] With `DEBUG_SERIAL 1`, the serial monitor at 115200 shows `obst=` changing when you hold a hand in front of the nose. 65535 means no echo.

### Step 5 — Controller inputs & display
1. **Power:** connect the power bank's USB cable to the Nano USB jack. *If you want the CAD toggle as a power switch:* use a USB pigtail or breakout, run its 5 V through the **MTS-102** (middle pin + one outer pin) into the Nano `5V` pin, and take GND straight to `GND`. In that case, **set the switch to OFF before you plug in a PC USB cable**, so the two 5 V sources are never connected together.
2. Ra-02 + LDO + 4 dividers exactly as in Step 2. Antenna first.
3. **KY-023:** `GND → GND`, `+5V → 5V`, `VRx → A1`, `VRy → A0`, `SW → D3` (mode C: `SW → A6` + 10 kΩ to 5 V).
4. **Speed pot (10 kΩ linear):** one outer leg → 5 V, the other outer leg → GND, wiper (middle) → `A2`.
5. **Default display, SSD1306 OLED:** `VCC → 5V`, `GND → GND`, `SDA → A4`, `SCL → A5`. For another display, use the matching section in §4. The STL bezel `18_controller_display_bezel` takes either the OLED (4 × M2) or a 5461AS.

**Bench check (USB only):**
- [ ] The OLED shows `LIM` / mode within 1 s. `LORA NOT FOUND` / `NO RF` points to the LDO, the dividers, or `NSS`/`RST`.
- [ ] Turning the pot moves `LIM` from 30 to 100 % (ECO → SPORT → RACE).
- [ ] Click → `LIGHTS ON`. Double-click → `SPOILER UP`. Hold 0.8 s → `ASSIST OFF`/`ON`.
- [ ] Pulling the stick fully back shows `STOP` / `E-STOP`.

### Step 6 — First power-up with the LiPo
1. Lift the car so the wheels hang free, and fit the antennas on both Ra-02s.
2. Turn on the **controller first**, then plug in the LiPo.
3. The ESC beeps, and the brake LED slow-blinks for 3 s (arming), then goes steady. The display shows `SAFE` until the stick is at 0.
4. Push a little throttle: the wheels spin. Wrong direction? Swap any two motor phases.
5. Failsafe test: **turn the controller off.** The motor must stop within 450 ms and the brake LED fast-blinks.
6. Press the nose flex-lip: the throttle cuts immediately and the display shows `STOP`.

**Uploading firmware while the LiPo is connected:** most Nano boards have a diode
between the USB 5 V and the `5V` pin, but some LGT8F328P USB-C clones don't. Unplug
the LiPo (or lift the wheels) when you flash firmware.

---

## 6. Antenna & Stage 2 Notes

- **433 MHz antenna placement:** PLA is RF-transparent at 433 MHz. A helical spring or a U.FL wire / PCB dipole running lengthways under the rear hatch works well. Keep it away from carbon tape, the LiPo and the motor phase wires. For an SMA whip on the controller, use the top-edge notch in `16_controller_bottom`.
- **Regulations:** 10 dBm at 433.92 MHz. Many regions also limit the duty cycle (e.g. 10 % in the EU). See `firmware/README.md` §3.
- **Stage 2 FPV (separate system, no firmware in this repo yet):** the `ESP32-CAM` lies flat on the rear electronics deck on M3 standoffs. It takes **5 V + GND from the UBEC rail** and has no data wires to the Nano. The OV2640 FPC lens seats in the windshield cradle of `11_aero_teardrop_canopy_hatch.stl`. On the controller, remove `18_controller_display_bezel.stl` to expose the 3.5" 320×480 SPI TFT bay (4 × M3 bosses, 92 × 51 mm) for an `ESP32`. Because the ESP32 has 3.3 V logic, a Ra-02 wired to it needs **no dividers**.

---

## 7. Building & Charging a DIY 3S `18650` + `HW-288` BMS Pack (Optional Alternative to Pre-Built 3S LiPo)

![3S 18650 + HW-288 BMS & Charging Schematic](images/battery_bms_wiring_diagram.png)

*Regenerate with `python cad/render_battery_bms.py`.*

If you build your own `3S` pack using three `18650 3.7 V (2900 mAh)` cells and an **`HW-288 3S 40A` balanced BMS** charged from an adjustable **12 V CV/CC bench power supply**:

1. **Match all three cells first:** Measure every cell with a multimeter before wiring. All three must be within **`≤ 0.05 V`** of each other (otherwise charge/top them up individually first).
2. **Use heavy power wire (not thin strands):** Wire `0V`, `12.6V`, `P+ (⊕)`, `P− (⊖)`, and cell-to-cell series bridges with **`14–16 AWG` silicone wire** (or spot-welded nickel strips + `14–16 AWG` leads to the BMS/XT60). Use `18–20 AWG` for the `4.2V` and `8.4V` balance taps.
3. **HW-288 Pad Map:**
   - **`0V`** → Cell 1 Negative (`B−`)
   - **`4.2V`** → Bridge between Cell 1 `+` and Cell 2 `−`
   - **`8.4V`** → Bridge between Cell 2 `+` and Cell 3 `−`
   - **`12.6V`** → Cell 3 Positive (`B+`)
   - **`⊕ (P+)` & `⊖ (P−)`** → **Common charge & discharge `XT60` port** (`⊕` = Red `+`, `⊖` = Black `−`). Many `HW-288` boards start sleeping at `0 V` on `P+/P−` until momentarily touched with `12.6 V` on `P+/P−`.
4. **Insulate & Mount Inside Variant A Bay:** Orient all 3 cells flat **transversely** across the car (`~55.8 mm` along `X = −46.0..+9.8 mm` × `65 mm` across `Y = ±32.5 mm`) on `01b_chassis_rear` so the front end clears `Arduino Nano` (`X = 12.5`) by `+2.7 mm` and the `91 mm` deck leaves `Y = ±34..44 mm` clear on the rails for edge-mounting the `30A ESC` (`+Y`) and `5V UBEC` (`−Y`). Insulate the `HW-288` PCB with Kapton/heat-shrink flat on top of the cells (`~37 mm` total vs `57 mm` inner roof).
5. **Charging Safely on an Adjustable 12 V CV/CC Supply:**
   - **Unplug the `XT60` from the car completely.**
   - Turn the power supply ON **before** connecting the battery and dial it to **`12.60 V`** (`NOT` `12.0 V`, never `> 12.6 V`) and **`1.0 A – 1.5 A`** current limit (`~0.35C–0.5C`).
   - Verify `+` / `−` polarity with a multimeter, then connect `+` to `XT60 +` (`P+`) and `−` to `XT60 −` (`P−`).
   - Unplug the **`XT60` FIRST** once charging current tapers below **`~0.10 A`**, **before** switching off AC power to the bench PSU (prevents back-drain into unpowered supply capacitors). Never charge unattended.
6. **Launch Current Tip:** Generic `2900 mAh` 18650 cells sag on sudden startup spikes compared to high-C RC LiPo packs; start with the controller Speed Dial at **`60–80%`** so sudden launches do not trip the `HW-288` over-current shutoff.

---

## 8. Physical Wire Routing & Printed Clips

![Physical wire-routing blueprint](images/wire_routing_diagram.png)

*Regenerate with `python cad/render_wire_routing.py`. Clip geometry is read live from
`cad/parts.py` (`wire_clip_specs()`), the clearances come from `generate_stl.py`
(`wire_clip_checks()`), and the pins come from both `config.h` files. The script
checks that every run passes **through** its clips, and that the drawing has
0 text overlaps and 0 leader crossings.*

The chassis and the controller floor now carry **14 printed wire clips**. Each one is a
single solid that grows up from the deck or floor, with walls ≥ `1.2 mm`, so they print
flat with the part and have no supports or floating islands. There are three types:

* **Zip-tie arch:** an inverted U. The deck is the tunnel floor, and the strap
  tunnel is `3.6 × 1.8 mm` (`3.2 × 1.8` on the SPI arch), sized for a 2.5–3 mm tie.
  Lay the bundle on top, pass the tie through the tunnel and pull it tight.
* **Comb:** n slots with 45° lead-ins and a small pinch. Press each wire down into
  its own slot, and it stays separated.
* **Snap C-clip:** a U-channel with `0.5 mm` lips. Press the loom in from above. To
  release it, flex one lip with a fingernail.

Coordinates are in the car frame (+X forward, +Y left, deck at `Z 12`) or the
controller frame (floor at `Z 2.5`). The box is `X0..X1 · Y0..Y1 · top Z`.

| Id | Part | Type | Box (mm) | What runs through it |
| --- | --- | --- | --- | --- |
| a1 | 01b | zip-tie arch | X −55.5..−48.9 · Y 9.8..16.2 · Z 15.4 | 14 AWG pack lead (XT60) from the 18650 rear corner |
| a2 | 01b | zip-tie arch | X −55.5..−48.9 · Y 23.8..30.2 · Z 15.4 | same bus. It splits after a2 into the 16 AWG ESC pair and the 20 AWG UBEC pair |
| b | 01b | 3-slot comb | X −68.3..−51.7 · Y 34..38 · Z 17.4 | 3 × 16 AWG motor phases, ESC rear (X −34.5) → RS2205. Slots 3.4 mm, pinch 2.8 mm |
| c1 / c2 | 01b | snap C-clip | X −59.5..−54.5 and −71..−66 · Y −38.4..−30.6 · Z 17.6 | SG90 lead (D6) + brake LED (A1) → 15 bracket. 5 mm channel |
| d1 | 01a | zip-tie arch | X 33.9..48.1 · Y −8.8..−3.2 · Z 15.4 | SPI (D13/D11/D10/D9 via 1k/2k, D12, D2) + 3.3 V + ESC signal crossover |
| d2 | 01a | 4-slot comb | X 33.9..48.1 · Y 4.5..7.5 · Z 17.2 | the same SPI / 3.3 V wires, one per slot, into the Ra-02 −Y edge |
| e1 | 01a | zip-tie arch | X 87.8..94.2 · Y 5.5..14.5 · Z 15.4 | nose loom: HC-SR04 D7/D8, V-156 bumper D4, A0 headlights |
| e2 | 01a | snap C-clip | X 98.5..103.5 · Y 5.35..14.65 · Z 18.6 | nose loom, last hold before the 10 nose bay |
| f1 | 16 | zip-tie arch | X 7.3..13.7 · Y 16..28 · Z 5.9 | controller Nano → Ra-02 SPI (D9–D13, D2) + 3.3 V |
| f2 | 16 | snap C-clip | X −32.5..−27.5 · Y −11.9..−4.1 · Z 8.1 | KY-023 harness (A0/A1/D3, +5 V, GND) |
| f3 | 16 | zip-tie arch | X 20.8..27.2 · Y −12.5..−3.5 · Z 5.9 | 10 kΩ speed pot (B1K also OK; A2 wiper, 5 V, GND) |
| f4 | 16 | zip-tie arch | X −38..−30 · Y 48.8..55.2 · Z 10 | USB-C power-bank lead strain relief, on the CTRL_USB notch axis (X −34) |
| f5 | 16 | coax hook | X 31.8..36.2 · Y 45.5..48.5 · Z 10 | Ra-02 IPEX pigtail → SMA bulkhead (X 34). Gentle bend, no kinks |

**Routing rules the clips enforce** (checked by `generate_stl.py` and `render_wire_routing.py`):

1. **Motor phases stay ≥ 5 mm from the 48T spur.** Comb b is 13.7 mm from the 48T
   spur, 9.2 mm from the spur well and 23.5 mm from the motor bell (3D). The outer
   strand runs 6.2 mm from the spur well and 11.2 mm from the teeth. Every 01b clip
   is ≥ 13.7 mm from any spinning part.
2. **Keep the logic away from the high-voltage wiring and the antenna.** The 3.3 V
   and SPI runs stay ≥ 46 mm from the HV bus and the phases (plan). No loom enters
   the 433 MHz antenna zone (d1/d2 are 13.0 mm from it). The SPI enters the Ra-02
   from −Y only, so the IPEX ends stay clean.
3. **Cut the red BEC wire on the ESC lead.** The ESC lead runs signal → D3 and
   black → GND through d1. The UBEC is the only 5 V source.
4. **Nothing blocks the battery.** The XT60 arches are 1.2 mm from the 18650 rear
   fence, and the battery lift-out check finds 0 obstructions. Floor runs have
   0 points inside the 18650 / LiPo lift-out footprint. The ESC pair rides the ESC
   top edge (Z 38, 9.45 mm under the hatch). The SG90 / A1 loom rides the UBEC top
   edge (Z 28, 21 mm under the roof).
5. **Keep clear of moving parts and fixings.** The nose clips are 11.9 mm from the
   ±21° steering sweep, 12.9 mm from the tie rod and horn, 11.7 mm from the MG90S
   and 11.8 mm from the nose wall. Other measured clearances:
   * hatch clip beams 4.4 mm
   * M3 holes 1.55 mm
   * Ø5.5 standoffs 0.45 mm
   * SPLITTER holes 14.8 mm
   * PAD / bracket 5.4 mm
   * Velcro slots 5.1 mm
   * floor vents 1.6 mm
   * cradles / ribs / saddle ≥ 1.2 mm
6. **Controller floor cleats (Z 2.5..10)** keep 4.3 mm to the case wall, 8.0 mm to
   the M3 bosses, 11.5 mm to the TFT header, 11.7 mm to the KY-023 and 27 mm to the
   pot / toggle. Every controller run keeps ≥ 2.3 mm to the inner case wall.
   Stage 2 TFT wiring (14-pin SPI header at X 46) runs at lid level, Z 20–27, above
   the cleats.
