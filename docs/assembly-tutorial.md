# Step-by-Step Assembly & Print Tutorial — `fpv-supercar`

> [!IMPORTANT]
> **Three things before you start:**
> 1. **Never power on a LoRa `Ra-02` without a 433 MHz antenna connected** — transmitting into an open U.FL port can permanently damage the RF amplifier.
> 2. **LGT8F328P USB-C Nano clones** (boards with `PE1`/`PEC` pins) must be flashed with **Clock Divider = 2 (16 MHz)** for the car sketch (`firmware/car/config.h` enforces this at compile time).
> 3. **Print `09_wheel_rim.stl` × 4** and add rubber tread bands before road testing — bare PLA tires spin cleanly in place on smooth floors.

---

## Phase 1: 3D Printing on Elegoo Neptune 4 (8 Plates, PLA)

All **23 unique STL parts** (26 printed instances + integrated `05a` spacers & retainer caps) are packed into **8 build plates** tuned for the **Elegoo Neptune 4** (`225 × 225 × 265 mm` bed, `0.4 mm` nozzle, **PLA** filament at `215 °C` first layer / `210 °C` body / `60 °C` bed, `+0.1 mm` XY hole compensation on structural/drivetrain/controller plates).

To pack plates and slice USB-ready `.gcode` locally with OrcaSlicer CLI:

```bash
python cad/generate_stl.py       # builds & verifies all 23 STLs (cad/stl/*.stl)
python cad/pack_plates.py --slice  # packs 8 plates & slices to print_ready/usb_gcode/*.gcode
```

### Packed Plate Schedule & Settings

| Plate | Group / Profile | Parts Included | Print Settings | PLA Used | Est. Time |
|---|---|---|---|---:|---:|
| `plate_1_structural_1` | Structural (`proc_structural_020`) | `01a_chassis_front`, `02_rear_motor_axle_mount`, `06_front_steering_knuckle_left`, `07_front_steering_knuckle_right` | `0.20 mm` · 4 walls · 45% gyroid · Tree supports (plate) · `3 mm` brim | `132.96 g` | `6h 30m` |
| `plate_2_structural_2` | Structural (`proc_structural_020`) | `01b_chassis_rear` | `0.20 mm` · 4 walls · 45% gyroid · Tree supports (plate) · `3 mm` brim | `107.06 g` | `4h 53m` |
| `plate_3_wheels_linkage` | Wheels & Linkage (`proc_structural_nosup_020`) | `09_wheel_rim` × 4, `08_steering_tie_rod_and_horn`, `15_kamm_flap_servo_bracket` | `0.20 mm` · 4 walls · 45% gyroid · `3 mm` brim · **No supports (clean rims)** | `77.82 g` | `3h 09m` |
| `plate_4_drivetrain` | Drivetrain (`proc_drivetrain_gears_012`) | `05b_rear_axle_shaft`, `05a_bushing_608_printable` (+spacers & caps), `04_spur_gear_42t`, `04b_spur_gear_48t`, `03a_pinion`, `03b_pinion` | **`0.12 mm`** · 6 walls · 80% gyroid · `3 mm` brim · `60 mm/s` outer wall | `54.18 g` | `5h 24m` |
| `plate_5_aero_1` | Aero Shell (`proc_aero_tree_020`) | `11_aero_teardrop_canopy_hatch`, `12_aero_side_skirts_arches`, `14_active_kamm_tail_flap` | `0.20 mm` · 3 walls · 15% gyroid · **Tree supports (build plate only)** · `5 mm` brim | `175.44 g` | `10h 15m` |
| `plate_6_aero_2` | Aero Shell (`proc_aero_tree_020`) | `10_aero_front_splitter_nose`, `11b_aero_kamm_tail_cover`, `13_aero_rear_diffuser` | `0.20 mm` · 3 walls · 15% gyroid · **Tree supports (build plate only)** · `5 mm` brim | `130.06 g` | `7h 27m` |
| `plate_7_controller_1` | Controller (`proc_controller_020`) | `16_controller_bottom`, `18_controller_display_bezel` | `0.20 mm` · 3 walls · 20% gyroid · `3 mm` brim · No supports | `109.51 g` | `2h 48m` |
| `plate_8_controller_2` | Controller (`proc_controller_020`) | `17_controller_top` | `0.20 mm` · 3 walls · 20% gyroid · `3 mm` brim · No supports | `35.24 g` | `1h 01m` |
| **Total (Car Only: Plates 1–6)** | — | 23 car instances | Mixed strength / precision / supportless rims | **`677.52 g`** | **`37h 39m`** |
| **Total (Full Kit: Plates 1–8)** | — | **26 instances** | Copy `print_ready/usb_gcode/*.gcode` to USB stick | **`822.27 g`** | **`41h 28m`** |

> [!TIP]
> **One `1 kg` spool of PLA prints the entire car + controller with ~177 g to spare** for spare gears or wheels. Do **not** rotate any pre-oriented STLs — knuckles (`06`/`07`) print flat upside-down with horizontal stub axles, cantilever snap-fit clips (`11`, `11b`, `12`) print along bending stress lines, and `09` rims print face-down without support scars.

![Neptune 4 Packed Plates](../docs/images/neptune4_plates_preview.png)

---

## Phase 2: Post-Processing & Tire Grip Prep

1. **Remove Tree Supports Carefully (`plate_1`, `plate_2`, `plate_5`, `plate_6`):**
   - On `plate_1`/`plate_2` (`01a`, `01b`, `02`, `06`, `07`), peel away build-plate tree supports under the chassis Venturi deck, lap tongue, and horizontal front stub axles.
   - On `plate_5`/`plate_6` (`11`, `11b`, `10`), peel out the build-plate tree supports under the canopy arch and release the locking/detent clips. Gently flex the **`0.85 mm` U-slit right-flank flex-lip bumper panel** on `10` to confirm free spring travel (`0.6 mm`).
2. **Test-Fit Bores & Snap Clearance (`plate_4` Drivetrain Parts):**
   - Even with `+0.1 mm` XY hole compensation, dry-fit `03a_pinion_14t_a2212_3mm2` (`3.2 mm` bore), `05a_bushing_608_printable` (`21.75 mm` OD / `8.35 mm` ID + `2 × 20 mm` outer spacers + `1 × 52.8 mm` center spacer + `4 × Ø16 mm` wheel retainer caps), and `05b_rear_axle_shaft` (`6.9 mm` uniform full hex, `171 mm` long) through `04_spur_gear_42t`. Lightly ream with a round file or `3.2 mm` drill only if tight.
   - Check `12_aero_side_skirts_arches` locking clips against `01a`/`01b` side-rail windows before final assembly.
3. **Add Tire Rubber Grip (`09_wheel_rim` × 4):**
   - Each rim features a `2 mm` deep, `16 mm` wide recessed tread channel with bead lips.
   - Stretch **two wide rubber bands**, a cut `20 mm` **bicycle inner tube ring**, or a **95A TPU sleeve** onto each rim. This both triples traction and adds extra margin to the `5.0 mm` (`42T`) / `2.0 mm` (`48T`) spur ground clearance.

---

## Phase 3: Mechanical Assembly (29 × M3 Fasteners Total)

Follow this order so every bolt remains accessible:

### 3.1 Chassis Splice & Rear Drive Module
1. Drop two **M3 hex nuts** into the underside captive nut pockets of `01a_chassis_front` at `(105, ±40)` **before** fitting the front splitter (`10`).
2. Mate `01a_chassis_front` and `01b_chassis_rear` at the central lap joint and secure with **6 × `M3 × 12 mm` bolts + M3 nuts**.
3. Drop the two `05a` PLA bushings (`21.75 mm` OD — or Stage 2 metal `608zz` bearings) into the twin `22 mm` pockets of `02_rear_motor_axle_mount`.
4. Mount the brushless motor (`A2212/10T` for Stage 1) to the slotted motor plate on `02` using M3 motor screws (`16 × 19 mm` pattern) at the inner **`28.0 mm` mark** for the `42T` spur.
5. Fit `03a_pinion_14t_a2212_3mm2` onto the `3.17 mm` motor shaft and lock with an `M3` set screw into the solid radial boss against the shaft flat.
6. Slide `05b_rear_axle_shaft` (`171 mm` full-length `6.9 mm` hex) through the `+Y` bearing, `04_spur_gear_42t` (hub facing `+Y` bearing inner race), the **`52.8 mm` center spacer sleeve** (from `plate_4`), and the `−Y` bearing. Tighten motor bolts with a crisp ~`0.15 mm` paper-strip backlash feel.
7. Bolt the complete `02` rear motor/axle bulkhead down onto `01b_chassis_rear` using **6 × `M3 × 16 mm` screws** (all holes clear the gussets cleanly by `≥ 7.2 mm`).
8. Slide the two **`20.0 mm` outer bearing spacers** (`05a` set) onto both protruding rear hex ends, press on both `09_wheel_rim` rear wheels, and lock each solidly with **`M3 × 10 mm` + printed `Ø 16 mm` retainer cap** (this clamps the entire rear axle stack with zero axial float!).

### 3.2 Front Ackermann Steering & Wheels
1. Seat `06_front_steering_knuckle_left` and `07_front_steering_knuckle_right` atop `01a` at `(105, ±40)` and bolt **from the top down** with **2 × `M3 × 25 mm` kingpin bolts** into the captive M3 hex nuts recessed in `01a` underside (leaves zero protrusion below `Z = 7`!).
2. Drop the `TowerPro MG90S` into the front servo pocket on `01a` and fasten its ears with **2 × `M2 × 6 mm` screws**.
3. Wait until **Phase 5** to install the centered servo horn (`M2` screw into `MG90S` spline), then attach `08_steering_tie_rod_and_horn` across both steering arms with **2 × `M3 × 12 mm` screws** and engage the horn drop pin in the center slot.
4. Fit the two front `09_wheel_rim` wheels onto the `Ø 6.85 mm` stub axles (`47.35 mm` long = `0.35 mm` proud of wheel outer face) and bolt tight with **2 × `M3 × 10 mm` + printed `Ø 16 mm` retainer cap** — the cap locks onto the stub tip so the wheel spins freely without pinching.

### 3.3 Rear Diffuser & Active Kamm-Tail Flap
1. Attach `13_aero_rear_diffuser` to the rear underside of `01b` using **2 × `M3 × 12 mm` screws** in the outer counterbored flanges (`Z = 4.0..5.4` pockets keep screw heads flush above ground).
2. Place the `SG90` servo on its side inside `15_kamm_flap_servo_bracket` (`2 × M2 × 6 mm`) and bolt bracket `15` onto `01b` (clamping `13`) using **3 × `M3 × 16 mm` screws**.
3. Hinge `14_active_kamm_tail_flap` between the cheeks of `15` with a **1.75 mm filament offcut** (or `1.8 mm` steel pin). Mount a `9.5 mm` `SG90` horn pointing **horizontally rearward (`−X`)** at `SPOILER_DOWN_DEG = 85°` and link it to `14` with a Z-bent `1 mm` stiff wire pushrod.

### 3.4 Nose Splitter & Impact Switch
1. Mount the `V-156-1C25` micro-switch flat on `01a`'s right-front pad (`2 × M2 × 6 mm`).
2. **Bend the `HC-SR04` 4-pin header `90°` rearward (`−X`, toward the cabin)** first: left straight up, the pin tips reach `Z 34.55`, above the `Z 34.2` inner nose ceiling. Then push-fit the transducers into `10_aero_front_splitter_nose` behind the `8.5 mm` crystal-clearing sleeves, and snap the top edge behind the internal hook clip.
3. Bolt `10_aero_front_splitter_nose` onto `01a` with **4 × `M3 × 10 mm` screws**.

---

## Phase 4: Electronics Harness & Controller Assembly

Follow [wiring.md](wiring.md) for full pin tables and resistor voltage dividers:

1. **Car Harness:**
   - Mount the car `Arduino Nano` onto the `43.18 × 15.24 mm` `M2` standoffs on `01a` using `M2 × 6 mm` screws. The `Ra-02` breakout (`19 × 25 mm`) has no mounting holes: stick it across the four `20 × 20 mm` standoff tops with double-sided foam tape, `19 mm` side along X. Solder its bottom-header leads or use bent connectors, because straight Dupont housings don't fit in the `~7 mm` under the board.
   - **Connect the 433 MHz antenna to `Ra-02` BEFORE powering anything.** Route an internal spring/wire/PCB dipole longitudinally along the rear bay away from the LiPo and motor phase leads (`PLA` is RF-transparent at `433 MHz`).
   - Wire the **four 5 V → 3.3 V resistor dividers** on `MOSI (D11)`, `SCK (D13)`, `NSS (D10)`, and `RST (D9)`.
   - Wire the external `5 V UBEC` directly to the battery XT60 feed, powering `Nano 5V`, `MG90S`, and `SG90`. **Remove/tape back the red `+5 V` wire on the ESC 3-pin plug** so you never tie two 5 V BEC rails together.
   - Stand the `30A ESC` (`51 × 26 × 9 mm`) on edge in the +Y corridor (`X -34.5..16.5`, `Y 34.5..43.5`), forward of the `X −40` hatch clip, and the `5 V UBEC` (`35 × 16 × 7 mm`) on edge in the −Y corridor (`X -52..-17`, `Y -42..-35`). Fix both with foam tape or a zip-tie.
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
   - **Steering Center & Throw:** Verify steering centers cleanly (`STEER_MIN_DEG 70` .. `STEER_MAX_DEG 110` keeps `1.2 mm` swept tyre/arm clearance). Install the centered `MG90S` horn once trimmed (`M2` screw).
   - **Kamm Flap:** Verify `14_active_kamm_tail_flap` sits flush (`0°`) at `SPOILER_DOWN_DEG = 85°` and lifts cleanly (`10°` at `97°`, `18°` at `106°`) without binding.
   - **HC-SR04 Ultrasonic & Flex-Lip Switch:** Hold a hand `~30 cm` in front of the nose eyes (`HC-SR04`) to confirm obstacle slow-down/stop triggers, and gently press the right nose flank flex-lip (`1.1 mm` stroke) to confirm the hidden `V-156-1C25` cuts throttle immediately.
   - **Failsafe Test:** Power **OFF** the controller (never unplug the antenna!) and confirm the car immediately drops to neutral throttle within the `450 ms` failsafe timeout (`FAILSAFE_TIMEOUT_MS`).

---

## Phase 6: Tool-Free Shell Installation & Battery Swaps

The three quick-service panels (`11`, `11b`, `12`) use **zero screws** so battery swaps take seconds at the track:

1. **Drop `11b_aero_kamm_tail_cover`** straight down over the rear axle (`4.1 mm` arch notch) and drive bay until the two rear locking clips (with accessible rear thumb tabs protruding `6.4 mm` aft of the tyre!) and two front detents click home.
2. **Clip `12_aero_side_skirts_arches`** left & right laterally into the three locking rail windows on `01a`/`01b` (the square locking barbs prevent side knocks from popping them off; release via the lower tabs).
3. *(Optional Stage 1 / Stage 2 FPV)* Push-fit the `24-pin FPC` camera head into the inner windshield cradle of `11` (`18.3 mm` shroud mouth) and stick the `ESP32-CAM` board flat onto `01a` (`X 30..57`) with enough ribbon slack to lift the hatch.
4. **Drop `11_aero_teardrop_canopy_hatch`** straight down (`-Z`) onto `11b`'s recessed `6 mm` lap sleeve and `0.30 mm` nose cowl seam until all 6 side detent clips click cleanly into the `01a` rail windows.

**18650 option:** build the pack from 3 cells of one matched set. Never mix 2200 mAh and 2900 mAh cells in the same 3S pack.

**To swap the battery (`2S/3S LiPo` or `3S 18650 + BMS`):** Simply pull `11` **straight up (`+Z`)** by hand — zero sliding required, `0` colliding parts, and the entire battery bay lifts straight out!

---

## Phase 7: Stage 2 Upgrades (No Chassis/Bulkhead Reprint Needed)

Once Stage 1 runs reliably and you are ready for **35–55+ km/h** speeds or live FPV video:

1. **Drivetrain:** Swap `05a` PLA bushings for **2 × `608zz` ball bearings**, swap `05b` for an **`8 mm` steel axle shaft**, mount the **`RS2205 2300KV`** motor slid `3.0 mm` outward to `31.0 mm` on `02`, clamp `03b_pinion_14t_rs2205_m5` with its M5 prop nut, and install `04b_spur_gear_48t` (`3.43:1`).
2. **Live FPV Video:** Plug an `ESP32-CAM` (`OV2640` 24-pin FPC lens in hatch `11`) onto `5 V` UBEC power; pop off `18_controller_display_bezel` on the controller lid to drop in a **`3.5" 320×480 SPI TFT`** driven by an `ESP32` directly on the `4 × M3` lid bosses.
