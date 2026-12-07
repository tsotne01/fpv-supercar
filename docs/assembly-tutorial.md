# Step-by-Step Assembly & Print Tutorial — `fpv-supercar`

> [!IMPORTANT]
> **Three things before you start:**
> 1. **Never power on a LoRa `Ra-02` without a 433 MHz antenna connected** — transmitting into an open U.FL port can permanently damage the RF amplifier.
> 2. **LGT8F328P USB-C Nano clones** (boards with `PE1`/`PEC` pins) must be flashed with **Clock Divider = 2 (16 MHz)** for the car sketch (`firmware/car/config.h` enforces this at compile time).
> 3. **Print `09_wheel_rim.stl` × 4** and add rubber tread bands before road testing — bare PLA tires spin cleanly in place on smooth floors.

---

## Phase 1: 3D Printing on Elegoo Neptune 4 (7 Plates, PLA)

All **23 unique STL parts** (26 printed instances) are packed into **7 build plates** tuned for the **Elegoo Neptune 4** (`225 × 225 × 265 mm` bed, `0.4 mm` nozzle, **PLA** filament at `215 °C` first layer / `210 °C` body / `60 °C` bed).

To pack plates and slice USB-ready `.gcode` locally with OrcaSlicer CLI:

```bash
python cad/generate_stl.py       # builds & verifies all 23 STLs (cad/stl/*.stl)
python cad/pack_plates.py --slice  # packs 7 plates & slices to print_ready/usb_gcode/*.gcode
```

### Packed Plate Schedule & Settings

| Plate | Group / Profile | Parts Included | Print Settings | PLA Used | Est. Time |
|---|---|---|---|---:|---:|
| `plate_1_structural_1` | Structural (`proc_structural_020`) | `01a_chassis_front`, `02_rear_motor_axle_mount`, `08_steering_tie_rod_and_horn`, `15_kamm_flap_servo_bracket`, `09_wheel_rim` #1 | `0.20 mm` · 4 walls · 45% gyroid · No supports | `135.42 g` | `6h 02m` |
| `plate_2_structural_2` | Structural (`proc_structural_020`) | `01b_chassis_rear`, `09_wheel_rim` #2–4, `06_front_steering_knuckle_left`, `07_front_steering_knuckle_right` | `0.20 mm` · 4 walls · 45% gyroid · No supports | `154.62 g` | `6h 22m` |
| `plate_3_drivetrain` | Drivetrain (`proc_drivetrain_gears_012`) | `05b_rear_axle_shaft`, `05a_bushing_608_printable`, `04_spur_gear_42t`, `04b_spur_gear_48t`, `03a_pinion_14t_a2212_3mm2`, `03b_pinion_14t_rs2205_m5` | **`0.12 mm`** · 6 walls · 80% gyroid · `3 mm` brim · `60 mm/s` outer wall | `45.25 g` | `4h 10m` |
| `plate_4_aero_1` | Aero Shell (`proc_aero_tree_020`) | `11_aero_teardrop_canopy_hatch`, `12_aero_side_skirts_arches`, `14_active_kamm_tail_flap` | `0.20 mm` · 3 walls · 15% gyroid · **Tree supports (build plate only)** · `5 mm` brim | `174.91 g` | `10h 12m` |
| `plate_5_aero_2` | Aero Shell (`proc_aero_tree_020`) | `10_aero_front_splitter_nose`, `11b_aero_kamm_tail_cover`, `13_aero_rear_diffuser` | `0.20 mm` · 3 walls · 15% gyroid · **Tree supports (build plate only)** · `5 mm` brim | `131.63 g` | `7h 26m` |
| `plate_6_controller_1` | Controller (`proc_controller_020`) | `16_controller_bottom`, `18_controller_display_bezel` | `0.20 mm` · 3 walls · 20% gyroid · `3 mm` brim · No supports | `110.05 g` | `2h 48m` |
| `plate_7_controller_2` | Controller (`proc_controller_020`) | `17_controller_top` | `0.20 mm` · 3 walls · 20% gyroid · `3 mm` brim · No supports | `35.46 g` | `1h 01m` |
| **Total (Car Only: Plates 1–5)** | — | 23 car instances | Mixed strength / precision / weight | **`641.83 g`** | **`34h 12m`** |
| **Total (Full Kit: Plates 1–7)** | — | **26 instances** | Copy `print_ready/usb_gcode/*.gcode` to USB stick | **`787.34 g`** | **`38h 01m`** |

> [!TIP]
> **One `1 kg` spool of PLA prints the entire car + controller with ~212 g to spare** for spare gears, wheels, or prototypes. Do **not** rotate any pre-oriented STLs — cantilever snap-fit clips (`11`, `11b`, `12`) and gear teeth are oriented so layer lines run along bending stress rather than peeling across it.

![Neptune 4 Packed Plates](../docs/images/neptune4_plates_preview.png)

---

## Phase 2: Post-Processing & Tire Grip Prep

1. **Remove Tree Supports Carefully (`plate_4`, `plate_5`):**
   - On `11_aero_teardrop_canopy_hatch` and `11b_aero_kamm_tail_cover`, peel out the build-plate tree supports under the roof arch and release the small **detent clips / locking tabs**. Verify the 4 side detents flex gently without whitening.
   - On `10_aero_front_splitter_nose`, clear brim from the knife-edge splitter and gently flex the **right-flank flex-lip bumper panel** along its U-slit so it springs smoothly (`0.6 mm` travel).
2. **Test-Fit Bores & Snap Clearance:**
   - Dry-fit `03a_pinion_14t_a2212_3mm2` (`3.2 mm` bore), `05a_bushing_608_printable` (`22.0 mm` OD / `8.3 mm` ID), and `05b_rear_axle_shaft` (`6.9 mm` hex ends). Lightly ream with a round file or `3.2 mm` / `8.2 mm` drill bit only if your extrusion runs tight.
   - Check the snap-fit `12_aero_side_skirts_arches` clips against `01a`/`01b` side-rail windows before final assembly.
3. **Add Tire Rubber Grip (`09_wheel_rim` × 4):**
   - Each rim features a `2 mm` deep, `16 mm` wide recessed tread channel with bead lips.
   - Stretch **two wide rubber bands**, a cut `20 mm` **bicycle inner tube ring**, or a **95A TPU sleeve** onto each rim. This both triples traction and adds extra margin to the `5.0 mm` (`42T`) / `2.0 mm` (`48T`) spur ground clearance.

---

## Phase 3: Mechanical Assembly (30 × M3 Fasteners Total)

Follow this order so every bolt remains accessible:

### 3.1 Chassis Splice & Rear Drive Module
1. Mate `01a_chassis_front` and `01b_chassis_rear` at the central lap joint and secure with **6 × `M3 × 12 mm` bolts + M3 nuts**.
2. Drop the two `05a_bushing_608_printable` sleeves (or Stage 2 metal `608zz` bearings) into the twin `22 mm` pockets of `02_rear_motor_axle_mount`.
3. Mount the brushless motor (`A2212/10T` for Stage 1) to the slotted motor plate on `02` using M3 motor screws (`16 × 19 mm` pattern) positioned at the inner **`28.0 mm` mark** for the `42T` spur.
4. Fit `03a_pinion_14t_a2212_3mm2` onto the `3.17 mm` motor shaft and lock with an `M3` grub/set screw onto the flat.
5. Slide `05b_rear_axle_shaft` through both bushings/bearings and key `04_spur_gear_42t` onto the central hex before tightening the motor bolts with a crisp ~`0.15 mm` paper-strip backlash feel.
6. Bolt the complete `02` rear motor/axle bulkhead down onto `01b_chassis_rear` using **6 × `M3 × 16 mm` screws**.
7. Press two `09_wheel_rim` rear wheels onto the `6.9 mm` axle hex ends and lock each with **`M3 × 8 mm` + washer** into the axle's `2.5 mm` pilot holes.

### 3.2 Front Ackermann Steering & Wheels
1. Fit `06_front_steering_knuckle_left` and `07_front_steering_knuckle_right` into the front clevises of `01a_chassis_front` with **2 × `M3 × 25 mm` kingpin bolts** (snug enough for zero wobble, loose enough to pivot freely).
2. Drop the `TowerPro MG90S` into the front servo pocket on `01a` and fasten its ears with **2 × `M2 × 6 mm` screws**.
3. Wait until **Phase 5** to bolt the servo horn centered, then attach `08_steering_tie_rod_and_horn` across both steering arms and the horn drop pin using **3 × `M3 × 12 mm` screws**.
4. Fit the two front `09_wheel_rim` wheels onto the `6.5 mm` stub axles using **2 × `M3 × 8 mm` + washer** (adjust screw tension so front wheels spin freely with minimal play).

### 3.3 Rear Diffuser & Active Kamm-Tail Flap
1. Attach `13_aero_rear_diffuser` to the rear underside of `01b` using **2 × `M3 × 12 mm` screws** in the outer diffuser flanges.
2. Place the `SG90` servo on its side inside `15_kamm_flap_servo_bracket` (secure with **2 × `M2 × 6 mm`**) and bolt bracket `15` onto the tail of `01b` (clamping `13`) using **3 × `M3 × 16 mm` screws**.
3. Hinge `14_active_kamm_tail_flap` between the cheeks of `15` by sliding a straight **1.75 mm PLA filament offcut** (or `1.8 mm` steel pin) through the hinge knuckles and flare/glue the ends lightly. Connect the `SG90` horn to the flap control horn with a bent `1 mm` stiff wire pushrod.

### 3.4 Nose Splitter & Impact Switch
1. Mount the `V-156-1C25` micro-switch flat on the right-front pad of `01a` (`2 × M2 × 6 mm`) inside the locating fence so its roller faces the right nose flank.
2. Push-fit the `HC-SR04` ultrasonic board into the `12 mm` sleeves inside `10_aero_front_splitter_nose` (`20°` up-tilted rings) until the top PCB edge snaps behind the internal hook clip.
3. Bolt `10_aero_front_splitter_nose` onto the nose of `01a` with **4 × `M3 × 10 mm` screws**.

---

## Phase 4: Electronics Harness & Controller Assembly

Follow [wiring.md](wiring.md) for full pin tables and resistor voltage dividers:

1. **Car Harness:**
   - Mount the car `Arduino Nano` and `LoRa Ra-02` onto the `43.18 × 15.24 mm` and `20 × 20 mm` `M2` standoffs on `01a` using `M2 × 6 mm` screws.
   - **Connect the 433 MHz antenna to `Ra-02` BEFORE powering anything.** Route an internal spring/wire/PCB dipole longitudinally along the rear bay away from the LiPo and motor phase leads (`PLA` is RF-transparent at `433 MHz`).
   - Wire the **four 5 V → 3.3 V resistor dividers** on `MOSI (D11)`, `SCK (D13)`, `NSS (D10)`, and `RST (D9)`.
   - Wire the external `5 V UBEC` directly to the battery XT60 feed, powering `Nano 5V`, `MG90S`, and `SG90`. **Remove/tape back the red `+5 V` wire on the ESC 3-pin plug** so you never tie two 5 V BEC rails together.
   - Strap the 2S/3S LiPo into the `X -48..26` bay using two Velcro straps routed through the `01b` floor slots.
2. **Handheld Controller (`plate_6` + `plate_7`):**
   - Snap `18_controller_display_bezel` into the `76 × 52 mm` window of `17_controller_top` (Stage 1) and fasten your `0.96" OLED` (`4 × M2 × 4 mm`) or press-fit the `5461AS` 7-seg / `1.8" ST7735` TFT.
   - Mount the `KY-023` joystick (`4 × M3`), 10 kΩ speed-limit potentiometer, and the optional `MTS-102` toggle (wired as a 5 V power switch — it has no firmware pin; see [wiring.md](wiring.md)) inside `16_controller_bottom` / `17_controller_top`.
   - Secure Nano + `Ra-02` (with antenna!) + `5 V` USB power-bank input inside `16_controller_bottom`, close the lid with **4 × `M3 × 10 mm`** corner screws.

---

## Phase 5: Firmware & Bench Calibration (Wheels Off the Ground!)

1. Follow [firmware/README.md](../firmware/README.md) to flash `firmware/car/car.ino` and `firmware/controller/controller.ino`.
   - Remember: if the car uses an **LGT8F328P USB-C clone**, set **Clock Divider = 2 (16 MHz)** in Arduino IDE.
   - Leave `#define DISPLAY_MODE` matching your controller screen in `firmware/controller/config.h`.
2. **Place the car on a stand so all 4 wheels hang freely in the air.**
3. Turn on the handheld controller first (powered by USB power bank), then connect the car LiPo:
   - **Steering Center & Throw:** Verify steering centers cleanly and adjust `STEER_MIN_US` / `STEER_MAX_US` in `firmware/car/config.h` if needed so front wheels never exceed **`±20°`** (`1.3 mm` clearance inside nose/hatch skirts). Install the centered `MG90S` horn once trimmed.
   - **Kamm Flap:** Verify `14_active_kamm_tail_flap` sits flush (`0°`) at idle and kicks smoothly up to `~18°` under braking / button toggle without binding.
   - **HC-SR04 Ultrasonic & Flex-Lip Switch:** Hold a hand `~30 cm` in front of the nose eyes (`HC-SR04`) to confirm obstacle slow-down/stop triggers, and gently press the right nose flank flex-lip (`1.1 mm` stroke) to confirm the hidden `V-156-1C25` cuts throttle immediately.
   - **Failsafe Test:** Power **OFF** the controller (never unplug the antenna!) and confirm the car immediately drops to neutral throttle within the `450 ms` failsafe timeout (`FAILSAFE_TIMEOUT_MS`).

---

## Phase 6: Tool-Free Shell Installation & Battery Swaps

The three quick-service panels (`11`, `11b`, `12`) use **zero screws** so battery swaps take seconds at the track:

1. **Clip `11b_aero_kamm_tail_cover`** down over the rear drive bay until the two rear locking clips and two front detents click home.
2. **Press `12_aero_side_skirts_arches`** left & right into the three side-rail snap windows on `01a`/`01b` (the lower feet rest on the chassis deck ledge).
3. *(Optional Stage 1 / Stage 2 FPV)* Push-fit the `24-pin FPC` camera head into the inner windshield cradle of `11` (`18.3 mm` shroud mouth) and stick the `ESP32-CAM` board flat onto `01a` (`X 30..57`) with enough ribbon slack to lift the hatch.
4. **Install `11_aero_teardrop_canopy_hatch`:** Set the hatch `~12 mm` back with its rear lip resting on `11b`'s `6 mm` lap sleeve, slide it forward so the two front tongues engage under the `01a` keepers, and press the 4 side detents closed.

**To swap the LiPo battery:** Simply pull the rear edge of hatch `11` upward, slide `12 mm` aft, and lift straight off — the entire battery bay is completely unobstructed.

---

## Phase 7: Stage 2 Upgrades (No Chassis/Bulkhead Reprint Needed)

Once Stage 1 runs reliably and you are ready for **35–55+ km/h** speeds or live FPV video:

1. **Drivetrain:** Swap `05a` PLA bushings for **2 × `608zz` ball bearings**, swap `05b` for an **`8 mm` steel axle shaft**, mount the **`RS2205 2300KV`** motor slid `3.0 mm` outward to `31.0 mm` on `02`, clamp `03b_pinion_14t_rs2205_m5` with its M5 prop nut, and install `04b_spur_gear_48t` (`3.43:1`).
2. **Live FPV Video:** Plug an `ESP32-CAM` (`OV2640` 24-pin FPC lens in hatch `11`) onto `5 V` UBEC power; pop off `18_controller_display_bezel` on the controller lid to drop in a **`3.5" 320×480 SPI TFT`** driven by an `ESP32` directly on the `4 × M3` lid bosses.
