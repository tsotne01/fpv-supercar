# Bill of Materials (BOM) — `fpv-supercar`

This build is designed as a **modular two-stage constructor**:
- **Stage 1:** Uses common Arduino Nano boards, 433 MHz LoRa radios, a brushless motor/ESC, micro servos, and **100% 3D-printed PLA** structural & drivetrain parts (including printable axle bushings and shaft).
- **Stage 2 (Drop-In Upgrades):** Swap in metal `608zz` bearings, an 8 mm steel rear axle, a high-KV `RS2205 2300KV` motor, or a live `ESP32-CAM` / 5.8 GHz FPV camera **without reprinting the chassis or bulkhead**.

---

## 1. Car Unit (On-Board Electronics)

| Component | Specification / Model | Qty | Notes |
|---|---|---|---|
| Microcontroller | Arduino Nano (ATmega328P or LGT8F328P USB-C) | 1 | LGT8F328P clones must be set to **16 MHz** (`Clock Divider = 2`) for Servo timing |
| Radio Module | Ai-Thinker LoRa `Ra-02` (SX1278, 433 MHz) breakout (19 × 25 mm, IPEX pigtail) + Antenna | 1 | **Never power/transmit without antenna attached**; 3.3 V logic only. The breakout has no mounting holes: it clicks into the printed snap cradles in `01a` (car) and `16` (controller) |
| Drive Motor (Balanced) | `A2212/10T` (1400 KV, 3.17 mm shaft) | 1 | Recommended for Stage 1 & indoor/outdoor mixed use (~22–38 km/h) |
| Drive Motor (High Speed, Optional) | `RS2205` (2300 KV, CW, M5 prop shaft; Ø28 × 18 mm body + 13 mm shaft) | 1 | Drop-in Stage 2 speed option (~35–55+ km/h; use 48T spur & `608zz` bearings). The shaft tip reaches 2 mm into the `03b` M5 nut trap |
| Motor Controller (ESC) | 30 A Brushless ESC (e.g., Nuvoton MS51 / SimonK); measured 51 × 26 × 9 mm incl. capacitor | 1 | Forward + brake; configured with soft-start ramp in firmware. Stands on edge in the +Y deck corridor (`X -34.5..16.5`) |
| 5 V Power Regulator | External `5V UBEC` (e.g., FPV BlueSky 3 A switching UBEC, 35 × 16 × 7 mm) | 1 | Powers Nano, servos, and sensors cleanly from 2S/3S LiPo. Stands on edge in the -Y deck corridor (`X -52..-17`) |
| Steering Servo | `TowerPro MG90S` (metal gear micro servo) | 1 | Front Ackermann steering linkage |
| Active Aero Servo | `SG90` (9 g micro servo) | 1 | Actuates the flush active Kamm-tail aero flap (downforce & air-brake) |
| Ultrasonic Sensor | `HC-SR04` (45.5 × 20.5 mm PCB, Ø16 cans) | 1 | Flush nose-mounted front obstacle slow-down and stop assist (20° upward cant). Bend the 4 header pins rearward before fitting: straight pins hit the nose ceiling by 0.35 mm |
| Bumper Limit Switch | `V-156-1C25` micro-switch | 1 | Hidden behind the front flex-lip bumper (`COM` → `GND`, `NO` → `D4`) for emergency throttle cut |
| Lighting LEDs | 5 mm White LEDs (×2) + Red LED (×1) + 220 Ω resistors | 3 | Headlights (`A0`) and brake/status light (`A1`) |
| Level Shifting Resistors | 1 kΩ + 2 kΩ (or 2.2 kΩ + 3.3 kΩ) × 4 channels | 8 | Protects 3.3 V `Ra-02` SPI inputs (`MOSI`, `SCK`, `NSS`, `RST`) from 5 V Nano |
| 3.3 V Regulator (Ra-02) | `AMS1117-3.3` module, `HT7333` or `MCP1700-3302` (≥ 250 mA) + 10–100 µF and 100 nF caps | 1 | Feeds the `Ra-02` from the 5 V rail; the Nano `3V3` pin is too weak for TX peaks (see [wiring.md](wiring.md)) |
| Small Passives (recommended) | 10 kΩ (ESC signal pull-down), 100 nF (bumper `D4` filter), 470–1000 µF / 10 V (servo rail) | 1 set | Optional noise / boot-glitch hardening |
| Battery (Car) | 2S (7.4 V) or 3S (11.1 V) 1500–2200 mAh LiPo (`XT60`) | 1 | Use 2S for safer PLA gear life; 3S for maximum speed |
| Optional Temp Sensor | `DHT22` (AM2302) | 1 | Disabled by default (`USE_DHT22 0` in `firmware/car/config.h`) |
| Optional FPV Camera | 24-pin FPC Camera Head (`OV2640` / FPC `OV7670`) + `ESP32-CAM` | 1 | Camera lens seats in the shielded windshield port; Stage 2 `ESP32-CAM` board mounts flat on the electronics deck. A rigid 35 × 35 mm 18-pin parallel `OV7670` board does **not** fit the 8.5 mm port and is not ESP32-CAM compatible (decision pending) |

> **18650 Pack Note:** Build the optional 3S 18650 + HW-288 pack (transverse, `X -46..+9.8`, `Y ±32.5`) from 3 cells of **one** matched set. Never mix 2200 mAh and 2900 mAh cells in the same 3S pack.

> **Power Bank Note:** A standard USB power bank (even 100–200 W USB-C PD) is ideal for **bench testing** and **powering the handheld controller**, but is **not suitable for driving the brushless car** on the road due to weight/size and 3 A USB over-current cutoff during motor startup spikes.

---

## 2. Handheld Telemetry Controller

| Component | Specification / Model | Qty | Notes |
|---|---|---|---|
| Microcontroller | Arduino Nano (ATmega328P or LGT8F328P) | 1 | Runs at either 16 MHz or 32 MHz |
| Radio Module | Ai-Thinker LoRa `Ra-02` (SX1278, 433 MHz) + Antenna | 1 | Must match car frequency (433.92 MHz) & have antenna connected |
| Joystick Module | Dual-axis analog joystick (`KY-023`, 34 × 26 mm PCB) with push button | 1 | Y = throttle, X = steering, Push = headlights / spoiler / assist gestures. Mount with the 34 mm side along X and the 5 pins pointing +X (inboard) |
| Speed-Limit Dial | 10 kΩ linear rotary potentiometer (a `B1K` 1 kΩ linear M7 panel pot also works, ~5 mA divider current) | 1 | Smoothly caps power from 30 % (`ECO`) to 100 % (`RACE`) |
| Display (Stage 1 / Pick One) | `0.96" SSD1306 I2C OLED` (default), `1.8" ST7735 SPI TFT`, or `5461AS` 7-seg | 1 | Uses snap-fit `18_controller_display_bezel.stl`; see [wiring.md](wiring.md) for pin maps (`5461AS` supports 4-digit w/ `74HC595` or 3-digit direct) |
| Level Shifting Resistors | 1 kΩ + 2 kΩ (or 2.2 kΩ + 3.3 kΩ) × 4 channels | 8 | For 3.3 V `Ra-02` protection (+3 pairs for `ST7735` `CS`/`DC`/`RST`) |
| 3.3 V Regulator (Ra-02) | `HT7333` / `MCP1700-3302` (low dropout, best on USB) or `AMS1117-3.3` + 10–100 µF and 100 nF caps | 1 | Nano `3V3` pin is not used |
| Display Passives | 7-seg: 1 kΩ × 7–8 (one per **segment**); 3-digit mode: + 10 kΩ pull-up on `A6` | 1 set | Never 220 Ω on a directly driven 5461AS: one digit pin would sink ~95 mA |
| Power Switch (Optional) | `MTS-102` SPDT mini toggle (Ø6 mm bushing) | 1 | Fits the CAD mode-toggle hole; wired as a 5 V power switch, **no firmware pin** |
| Controller Power | 5 V USB Power Bank or USB cable | 1 | ≥ 1 A, without low-load auto-off; powers Nano + display + LoRa LDO |

---

## 3. Mechanical Hardware & Consumables

| Item | Specification | Qty | Purpose |
|---|---|---|---|
| Filament | **PLA** (23 parts packed into 8 Elegoo Neptune 4 plates, all ≤ `184 × 124 × 52.8 mm`) | ~823 g | **Car:** `677.52 g` PLA (6 plates); **Controller:** `144.75 g` PLA (2 plates). Tuned profiles in [cad/profiles/](../cad/profiles/) |
| Tire Grip Material | Wide rubber bands, bicycle inner tube strip, or large heat-shrink tubing | 4 strips | Essential on smooth floors so PLA wheel rims do not spin out |
| Fasteners | M3 × 10 mm, M3 × 12 mm, M3 × 16 mm, M3 × 25 mm screws + M3 nuts (`16 mm` printed wheel caps included in `05a`) | 29 | High-stress joints use M3 bolts; service covers (`11` / `11b` / `12`) use tool-free snap-fits |
| Pinion Lock | M3 grub/set screw (`A2212`) or M5 nut (`RS2205`) | 1 | Locks pinion gear to motor shaft |
| Wiring | Dupont jumper wires (M-F / F-F), silicone battery wire, `XT60` plug | 1 set | Signal and power harness |

---

## 4. Stage 2 Drop-In Upgrade Kit (Optional Later)

| Upgrade | Replaces | Benefit |
|---|---|---|
| `608zz` ball bearings (8 × 22 × 7 mm) × 2 | `05a_bushing_608_printable.stl` | Dramatically reduces axle friction, eliminates PLA heat buildup at 35+ km/h |
| 8 mm steel axle rod (cut to ~125 mm) | `05b_rear_axle_shaft.stl` | Supports high-torque `RS2205 2300KV` + 3S LiPo without torsion flex |
| `ESP32-CAM` (OV2640) + `ESP32` & `3.5" 320×480 SPI TFT` | Stage 1 OLED/TFT + `18_controller_display_bezel` | Live low-latency Wi-Fi FPV video on controller's native 3.5" TFT bay (unibody window fits `3.5"` panel directly) |
| `74HC595` shift register (if using 4-digit `5461AS`) | Direct 3-digit wiring | Unlocks all 4 digits on `5461AS` while keeping `D2` DIO0 and `D3` button |
