# `fpv-supercar`

An open-source, **1:12 PLA-printable brushless RC supercar** and ergonomic handheld telemetry controller — engineered around low-drag **Variant A teardrop + Venturi ground-effect aerodynamics**, **433 MHz LoRa (`Ra-02`) long-range telemetry**, active Kamm-tail aero, ultrasonic & hidden bumper failsafes, and a zero-reprint **Stage 1 → Stage 2** upgrade path.

![fpv-supercar 16:9 Showcase](docs/images/supercar_social_16x9.png)

---

## Key Highlights

- **Variant A Unmanned Aero + Venturi Underbody:**
  - `62.0 mm` overall roof height (`-32.8%` frontal area: `8,810 mm²` vs `13,108 mm²`), sealed Speedtail/XL1-inspired nose (`Cd_proxy` body `0.240`, nose + splitter `0.293`), underbody Venturi tunnels (`1.62` inlet:throat → `13.3°` Venturi diffuser `2.98` exit:throat), and flush **active Kamm-tail aero flap** (`0°` cruise / `+18°` air-brake & downforce trim).
- **Hidden Safety & Clean Exterior:**
  - Twin flush `HC-SR04` ultrasonic transducers canted `+20°` in dish bezels (`1.5 mm` internal margin).
  - `V-156-1C25` impact switch hidden behind a flexible right-flank bumper lip (`0.6 mm` travel, `0.84%` peak PLA strain).
  - Boxed Ackermann front steering (`±20°` full-lock sweep keeping `1.2 mm` clearance on `±21°` sweep) and a matte-shrouded windshield `24-pin FPC` FPV camera port (`444 mm` forward road sightline).
- **Tool-Free Trackside Service:**
  - Canopy hatch (`11`), Kamm-tail cover (`11b`), and Venturi side skirts (`12`) use **zero screws** (`29 × M3` fasteners total across the entire structural chassis, down from `47`).
  - **14 printed wire clips** (zip-tie arches, combs and snap C-clips) on `01a`, `01b` and `16` route the harness: motor phases ≥ `13.7 mm` from the 48T spur, nose loom `11.9 mm` clear of the steering sweep, `0` battery lift-out blockers. See the [wire-routing blueprint](docs/images/wire_routing_diagram.png).
- **433 MHz LoRa (`Ra-02` / SX1278) Telemetry Link & Multi-Display Controller:**
  - Bidirectional `433.92 MHz` control + live telemetry (speed limit %, obstacle distance, active flap state, battery/failsafe status, RSSI/SNR) with CRC-verified protocol packets and automatic `450 ms` neutral-throttle failsafe.
  - Supports **Arduino Nano (`ATmega328P`)** and **USB-C `LGT8F328P` clones** (16 MHz guarded car build), plus 6 selectable controller display modes (`0.96" OLED`, `1.8" ST7735 TFT`, `5461AS` 7-seg 3-digit direct or 4-digit via `74HC595`, Serial, or Headless).
- **Elegoo Neptune 4 Ready Out of the Box:**
  - All 23 STLs (26 printed instances) pack cleanly onto **8 pre-tuned Elegoo Neptune 4 (`225 × 225 mm`) plates**: **`831.94 g PLA`** total (**Car:** `683.96 g` / `38h 02m`, **Controller:** `147.98 g` / `3h 59m`).

---

## Real-CAD Renders & Aerodynamic Verification

> Every render in [`docs/images/`](docs/images/) is generated directly from the real printable CAD meshes via [`cad/render_previews.py`](cad/render_previews.py) — zero AI-generated imagery or retouching.

![Assembled Isometric CAD Render](docs/images/supercar_assembled_iso.png)

<details>
<summary><b>Click to view Aero DoD Scorecard, Ergonomic Controller CAD & 7-Plate Elegoo Neptune 4 Layout</b></summary>

![Aero DoD Scorecard](docs/images/aero_dod_report.png)
![Ergonomic Controller CAD](docs/images/controller_preview.png)
![Neptune 4 Packed Plates](docs/images/neptune4_plates_preview.png)
![Full Wiring Schematic](docs/images/wiring_diagram.png)
![3S 18650 + HW-288 BMS & Charging Schematic](docs/images/battery_bms_wiring_diagram.png)
![Internal Packaging & Clearance Blueprint](docs/images/internal_layout_dimensions.png)
![Physical Wire-Routing Blueprint & Printed Clips](docs/images/wire_routing_diagram.png)

</details>

---

## Modular Stage 1 → Stage 2 Architecture

Start 100% 3D-printed with common budget electronics (**Stage 1**), then drop in higher-power hardware (**Stage 2**) **without reprinting the chassis or rear motor bulkhead**:

| Subsystem | Stage 1 (Budget / 100% Printed Drivetrain) | Stage 2 (Drop-In Speed & Live FPV) |
|---|---|---|
| **Brushless Motor & Gears** | `A2212/10T` (`1400 KV`), `M1.0 14T/42T` (`3:1`) at `28.0 mm` center (~22–38 km/h) | `RS2205` (`2300 KV`), `M1.0 14T/48T` (`3.43:1`) at `31.0 mm` center (~35–55+ km/h) |
| **Rear Axle & Bearings** | Printed `05a` PLA bushings + `05b` PLA hex axle | `2 × 608zz` metal ball bearings + `8 mm` steel rod |
| **FPV Camera** | `24-pin FPC` OV7670 head in windshield cradle (`444 mm` road visibility) | `ESP32-CAM` (`OV2640` FPC head in same cradle, PCB flat on deck) |
| **Controller Display** | Snap-fit `18` bezel with `0.96" OLED`, `1.8" TFT`, or `5461AS` 7-seg | Remove snap bezel → drop in **`3.5" 320×480 SPI TFT`** + `ESP32` on native lid bosses |

---

## Quick Start

1. **Check the Parts List:** Read [`docs/bom.md`](docs/bom.md) for the exact electronics, M3 hardware, and rubber tire tread material.
2. **Generate STLs & Slice for Neptune 4 (OrcaSlicer):**
   ```bash
   pip install pillow
   python cad/generate_stl.py          # Generates & verifies all 23 watertight STLs
   python cad/pack_plates.py --slice   # Packs 8 Neptune 4 plates + slices print_ready/usb_gcode/*.gcode
   ```
   *(Pre-tuned OrcaSlicer profiles live in [`cad/profiles/`](cad/profiles/). Full CAD metrics & tolerances are documented in [`cad/README.md`](cad/README.md).)*
3. **Wire Car & Controller:** Follow [`docs/wiring.md`](docs/wiring.md) (be sure to fit the `433 MHz` antennas before power-up and disconnect the ESC `+5 V` red wire when using the external UBEC).
4. **Compile & Flash Firmware:** Follow [`firmware/README.md`](firmware/README.md):
   ```bash
   python firmware/tools/sync_protocol.py --check
   bash firmware/tools/build_all.sh
   ```
5. **Build & Calibrate:** Follow the complete step-by-step guide in [`docs/assembly-tutorial.md`](docs/assembly-tutorial.md).

---

## Repository Structure

```text
fpv-supercar/
├── README.md
├── LICENSE
├── cad/
│   ├── README.md                 # CAD specs, Variant A DoD metrics, bolt list
│   ├── meshkit.py                # Standalone pure-Python watertight mesh kernel
│   ├── parts.py                  # Parametric dimensions & Variant A lofted builders
│   ├── generate_stl.py           # STL generator + aero/packaging/snap/steering verifier
│   ├── render_previews.py        # Smooth Gouraud CAD renderer (incl. 16:9 & 9:16 social)
│   ├── render_wire_routing.py    # Harness routing blueprint through the printed wire clips
│   ├── pack_plates.py            # Elegoo Neptune 4 shelf packer + OrcaSlicer CLI wrapper
│   ├── profiles/                 # Resolved Neptune 4 PLA + 4 per-group OrcaSlicer profiles
│   ├── stl/                      # 23 watertight binary STL parts
│   └── plates/                   # 8 packed Neptune 4 STL build plates
├── firmware/
│   ├── README.md                 # Arduino IDE & LGT8F328P setup, Ra-02 guide, calibration
│   ├── common/protocol.h         # Canonical LoRa packet & RF definitions
│   ├── car/                      # Car controller, ESC/servo/failsafe/obstacle logic
│   ├── controller/               # Handheld LoRa TX + multi-display dashboard drivers
│   └── tools/                    # protocol.h sync check & full arduino-cli matrix build
└── docs/
    ├── assembly-tutorial.md      # Complete print, build, wiring, calibration & upgrade guide
    ├── bom.md                    # Bill of Materials (Stage 1 + Stage 2)
    ├── wiring.md                 # Schematics, 5V->3.3V dividers, pinouts & RF antenna notes
    └── images/                   # Real-CAD renders, DoD scorecard & plate previews
```

---

## Documentation Index

- [**Assembly & Print Tutorial (`docs/assembly-tutorial.md`)**](docs/assembly-tutorial.md) — Step-by-step build, 8-plate Neptune 4 schedule, tire mod, calibration, and Stage 2 upgrade.
- [**Bill of Materials (`docs/bom.md`)**](docs/bom.md) — Electronics, batteries, M3 fasteners, and optional upgrades.
- [**Illustrated step-by-step wiring guide, Georgian (`docs/wiring-guide.md`)**](docs/wiring-guide.md) — one picture per component, car (19 sheets) and controller (11 sheets), generated by `cad/render_wiring_guide.py`.
- [**Wiring Guide (`docs/wiring.md`)**](docs/wiring.md) — Power isolation, `Ra-02` voltage dividers, pin maps, internal RF antenna tips, and the [physical wire-routing blueprint](docs/images/wire_routing_diagram.png) through the 14 printed clips.
- [**CAD & Engineering Notes (`cad/README.md`)**](cad/README.md) — Variant A aerodynamics, DoD scorecard, snap-fit strain analysis, and gear geometry.
- [**Firmware Guide (`firmware/README.md`)**](firmware/README.md) — Arduino Nano / LGT8F328P setup, `LoRa` packet sync, and bench checks.

---

## License

Released under the [MIT License](LICENSE).
