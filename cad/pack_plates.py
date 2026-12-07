#!/usr/bin/env python3
"""Pack all 23 fpv-supercar STLs (26 printed instances incl. 4x wheels) onto the
minimum number of Elegoo Neptune 4 (225 x 225 mm) build plates grouped by
strength/layer/support settings, and optionally slice them with OrcaSlicer CLI
into USB-ready G-code files.

    python cad/pack_plates.py            # writes cad/plates/*.stl + preview PNG
    python cad/pack_plates.py --slice    # also slices via OrcaSlicer -> print_ready/usb_gcode/*.gcode
"""
import argparse
import os
import re
import subprocess
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import meshkit as mk  # noqa: E402

STL_DIR = os.path.join(HERE, "stl")
PLATES_DIR = os.path.join(HERE, "plates")
PROF_DIR = os.path.join(HERE, "profiles")
IMG_DIR = os.path.join(REPO, "docs", "images")
USB_DIR = os.path.join(REPO, "print_ready", "usb_gcode")
TMF_DIR = os.path.join(REPO, "print_ready", "3mf")

NEPTUNE4_BED = 225.0
SAFE_ENVELOPE = 209.0  # leaves >= 8 mm per side on 225 mm bed for purge line & brim

# Part groups tuned for optimal strength, precision, weight, and print time
GROUPS = [
    {
        "key": "structural",
        "title": "Chassis + Bulkhead + Knuckles",
        "process": "proc_structural_020.json",
        "settings_label": "0.20mm | 4 walls | 45% gyroid | Tree supports (plate) | 3mm brim",
        "gap": 5.5,
        "items": [
            ("01a_chassis_front.stl", 1),
            ("01b_chassis_rear.stl", 1),
            ("02_rear_motor_axle_mount.stl", 1),
            ("06_front_steering_knuckle_left.stl", 1),
            ("07_front_steering_knuckle_right.stl", 1),
        ],
    },
    {
        "key": "wheels_linkage",
        "title": "Wheels + Tie Rod + Bracket",
        "process": "proc_structural_nosup_020.json",
        "settings_label": "0.20mm | 4 walls | 45% gyroid | 3mm brim | No supports",
        "gap": 6.0,
        "items": [
            ("09_wheel_rim.stl", 4),
            ("08_steering_tie_rod_and_horn.stl", 1),
            ("15_kamm_flap_servo_bracket.stl", 1),
        ],
    },
    {
        "key": "drivetrain",
        "title": "Drivetrain Gears + Axle",
        "process": "proc_drivetrain_gears_012.json",
        "settings_label": "0.12mm | 6 walls | 80% gyroid | 3mm brim | No supports",
        "gap": 7.5,
        "items": [
            ("05b_rear_axle_shaft.stl", 1),
            ("04b_spur_gear_48t.stl", 1),
            ("04_spur_gear_42t.stl", 1),
            ("05a_bushing_608_printable.stl", 1),
            ("03a_pinion_14t_a2212_3mm2.stl", 1),
            ("03b_pinion_14t_rs2205_m5.stl", 1),
        ],
    },
    {
        "key": "aero",
        "title": "Aero Body Shells",
        "process": "proc_aero_tree_020.json",
        "settings_label": "0.20mm | 3 walls | 15% gyroid | Tree supports (plate) | 5mm brim",
        "gap": 8.0,
        "items": [
            ("11_aero_teardrop_canopy_hatch.stl", 1),
            ("10_aero_front_splitter_nose.stl", 1),
            ("11b_aero_kamm_tail_cover.stl", 1),
            ("12_aero_side_skirts_arches.stl", 1),
            ("13_aero_rear_diffuser.stl", 1),
            ("14_active_kamm_tail_flap.stl", 1),
        ],
    },
    {
        "key": "controller",
        "title": "Ergonomic Controller",
        "process": "proc_controller_020.json",
        "settings_label": "0.20mm | 3 walls | 20% gyroid | 3mm brim | No supports",
        "gap": 8.0,
        "items": [
            ("16_controller_bottom.stl", 1),
            ("17_controller_top.stl", 1),
            ("18_controller_display_bezel.stl", 1),
        ],
    },
]


def load_part_instances(group):
    instances = []
    for fname, qty in group["items"]:
        tris = mk.read_stl(os.path.join(STL_DIR, fname))
        mn, mx = mk.bbox(tris)
        # Normalize XY origin to (0, 0) and Z min to 0
        tris0 = mk.translate(tris, -mn[0], -mn[1], -mn[2])
        sx, sy, sz = mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]
        for idx in range(qty):
            label = fname.replace(".stl", "") + (f" #{idx + 1}" if qty > 1 else "")
            instances.append({
                "fname": fname,
                "label": label,
                "tris": tris0,
                "sx": sx,
                "sy": sy,
                "sz": sz,
            })
    # Sort largest max-side / area first for tight shelf packing
    instances.sort(key=lambda p: (max(p["sx"], p["sy"]), p["sx"] * p["sy"]), reverse=True)
    return instances


def pack_group(group):
    """Shelf-pack items (trying 0 and 90 deg Z rotation) onto 212 x 212 mm plates."""
    gap = group["gap"]
    items = load_part_instances(group)
    plates = []

    for part in items:
        placed = False
        # Try placing on existing plates
        for pl in plates:
            # Candidate orientations: (rot_deg, w, h)
            cands = [(0, part["sx"], part["sy"]), (90, part["sy"], part["sx"])]
            # Prefer orientation that fits current shelf cleanly
            best = None
            for si, shelf in enumerate(pl["shelves"]):
                for rot, w, h in cands:
                    if pl["x_cur"][si] + w <= SAFE_ENVELOPE + 1e-6 and shelf["y"] + h <= SAFE_ENVELOPE + 1e-6:
                        new_h = max(shelf["h"], h)
                        # Check total height after shelf growth
                        if si + 1 == len(pl["shelves"]) and shelf["y"] + new_h <= SAFE_ENVELOPE + 1e-6:
                            score = (si, new_h - shelf["h"], pl["x_cur"][si] + w)
                            if best is None or score < best[0]:
                                best = (score, si, rot, w, h)
                        elif h <= shelf["h"] + 1e-6:
                            score = (si, 0.0, pl["x_cur"][si] + w)
                            if best is None or score < best[0]:
                                best = (score, si, rot, w, h)
            if best is not None:
                _, si, rot, w, h = best
                shelf = pl["shelves"][si]
                x = pl["x_cur"][si]
                y = shelf["y"]
                pl["x_cur"][si] = x + w + gap
                shelf["h"] = max(shelf["h"], h)
                pl["placements"].append((part, rot, x, y, w, h))
                placed = True
                break

            # Try starting a new shelf on this plate
            next_y = (pl["shelves"][-1]["y"] + pl["shelves"][-1]["h"] + gap) if pl["shelves"] else 0.0
            cands_fit = [(rot, w, h) for rot, w, h in cands if w <= SAFE_ENVELOPE + 1e-6 and next_y + h <= SAFE_ENVELOPE + 1e-6]
            if cands_fit:
                # Pick smallest height to leave space for next shelf
                rot, w, h = min(cands_fit, key=lambda c: (c[2], c[1]))
                pl["shelves"].append({"y": next_y, "h": h})
                pl["x_cur"].append(w + gap)
                pl["placements"].append((part, rot, 0.0, next_y, w, h))
                placed = True
                break

        if not placed:
            rot, w, h = min([(0, part["sx"], part["sy"]), (90, part["sy"], part["sx"])], key=lambda c: (c[2], c[1]))
            assert w <= SAFE_ENVELOPE + 1e-6 and h <= SAFE_ENVELOPE + 1e-6, f"{part['fname']} exceeds envelope"
            plates.append({
                "shelves": [{"y": 0.0, "h": h}],
                "x_cur": [w + gap],
                "placements": [(part, rot, 0.0, 0.0, w, h)],
            })

    return plates


def build_plate_mesh(placements):
    tris = []
    for part, rot, x, y, _w, _h in placements:
        t = part["tris"]
        if rot == 90:
            t = mk.rotate(t, "z", 90)
            mn, _ = mk.bbox(t)
            t = mk.translate(t, -mn[0], -mn[1], -mn[2])
        t = mk.translate(t, x, y, 0.0)
        tris.extend(t)
    mn, mx = mk.bbox(tris)
    sx, sy = mx[0] - mn[0], mx[1] - mn[1]
    assert sx <= SAFE_ENVELOPE + 1e-3 and sy <= SAFE_ENVELOPE + 1e-3, f"Plate too big: {sx:.1f}x{sy:.1f}"
    # Center inside 225 x 225 bed coordinates for preview/reference
    return mk.translate(tris, -mn[0], -mn[1], -mn[2]), sx, sy, mx[2] - mn[2]


def find_orca():
    cands = [
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\OrcaSlicer\orca-slicer.exe"),
        r"C:\Program Files\OrcaSlicer\orca-slicer.exe",
    ]
    for p in cands:
        if os.path.isfile(p):
            return p
    return None


def parse_gcode_stats(gcode_text):
    grams = None
    time_str = None
    secs = 0
    for ln in gcode_text.splitlines():
        if "; total filament used [g] =" in ln or "; filament used [g] =" in ln:
            m = re.search(r"=\s*([0-9.]+)", ln)
            if m:
                grams = float(m.group(1))
        elif "; estimated printing time (normal mode) =" in ln:
            time_str = ln.split("=", 1)[1].strip()
            d = re.search(r"(\d+)d", time_str)
            h = re.search(r"(\d+)h", time_str)
            m = re.search(r"(\d+)m", time_str)
            s = re.search(r"(\d+)s", time_str)
            secs = (int(d.group(1)) * 86400 if d else 0) + \
                   (int(h.group(1)) * 3600 if h else 0) + \
                   (int(m.group(1)) * 60 if m else 0) + \
                   (int(s.group(1)) if s else 0)
    return grams, time_str, secs


def slice_plate(orca_exe, stl_path, process_json, out_name):
    os.makedirs(USB_DIR, exist_ok=True)
    os.makedirs(TMF_DIR, exist_ok=True)
    tmf_path = os.path.join(TMF_DIR, out_name + ".3mf")
    gcode_path = os.path.join(USB_DIR, out_name + ".gcode")
    cmd = [
        orca_exe,
        "--load-settings", f"{os.path.join(PROF_DIR, 'machine_neptune4_04.json')};{os.path.join(PROF_DIR, process_json)}",
        "--load-filaments", os.path.join(PROF_DIR, "filament_pla_neptune4.json"),
        "--arrange", "1",
        "--slice", "0",
        "--export-3mf", tmf_path,
        stl_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if res.returncode != 0 or not os.path.isfile(tmf_path):
        raise RuntimeError(f"OrcaSlicer failed for {out_name} (code {res.returncode}): {res.stderr}")
    with zipfile.ZipFile(tmf_path) as z:
        g_entries = [n for n in z.namelist() if n.endswith(".gcode")]
        if not g_entries:
            raise RuntimeError(f"No .gcode generated inside {tmf_path}")
        g_bytes = z.read(g_entries[0])
    with open(gcode_path, "wb") as f:
        f.write(g_bytes)
    grams, time_str, secs = parse_gcode_stats(g_bytes.decode("utf-8", errors="ignore"))
    return gcode_path, grams, time_str, secs


def render_plates_preview(plate_records):
    os.makedirs(IMG_DIR, exist_ok=True)
    n = len(plate_records)
    cols = 3 if n > 4 else 2
    rows = (n + cols - 1) // cols
    cell_w, cell_h = 640, 680
    margin = 40
    top_h = 130
    W = margin * 2 + cols * cell_w + (cols - 1) * 30
    H = top_h + rows * cell_h + (rows - 1) * 30 + margin
    im = Image.new("RGB", (W, H), (242, 245, 249))
    draw = ImageDraw.Draw(im)

    try:
        f_title = ImageFont.truetype("arialbd.ttf", 40)
        f_sub = ImageFont.truetype("arial.ttf", 22)
        f_card = ImageFont.truetype("arialbd.ttf", 22)
        f_sm = ImageFont.truetype("arial.ttf", 17)
        f_xs = ImageFont.truetype("arial.ttf", 14)
    except OSError:
        f_title = f_sub = f_card = f_sm = f_xs = ImageFont.load_default()

    draw.text((margin, 32), "ELEGOO NEPTUNE 4 · PACKED PRINT PLATES (225 × 225 mm)", fill=(20, 24, 31), font=f_title)
    total_g = sum(r.get("grams") or 0.0 for r in plate_records)
    total_s = sum(r.get("secs") or 0 for r in plate_records)
    th, tm = total_s // 3600, (total_s % 3600) // 60
    sub_txt = f"{n} plates · 26 printed parts (incl. 4x wheels)"
    if total_s > 0:
        sub_txt += f" · Total OrcaSlicer estimate: {total_g:.1f} g PLA · {th}h {tm:02d}m"
    draw.text((margin, 84), sub_txt, fill=(85, 92, 108), font=f_sub)

    palette = {
        "structural": (46, 104, 178),
        "drivetrain": (222, 134, 24),
        "aero": (200, 34, 48),
        "controller": (22, 148, 152),
    }

    for idx, rec in enumerate(plate_records):
        col = idx % cols
        row = idx // cols
        x0 = margin + col * (cell_w + 30)
        y0 = top_h + row * (cell_h + 30)
        draw.rounded_rectangle([x0, y0, x0 + cell_w, y0 + cell_h], radius=14, fill=(255, 255, 255), outline=(212, 218, 228), width=2)
        draw.text((x0 + 20, y0 + 16), f"{rec['name']}  ({len(rec['placements'])} parts)", fill=(22, 26, 34), font=f_card)
        draw.text((x0 + 20, y0 + 46), rec["settings_label"], fill=(90, 98, 114), font=f_sm)

        # Draw 225x225 bed
        bed_px = 500
        bx0 = x0 + (cell_w - bed_px) // 2
        by0 = y0 + 82
        scale = bed_px / NEPTUNE4_BED
        draw.rectangle([bx0, by0, bx0 + bed_px, by0 + bed_px], fill=(246, 248, 251), outline=(130, 140, 156), width=2)
        # Grid every 25 mm
        for mm in range(25, 225, 25):
            gx = bx0 + int(mm * scale)
            gy = by0 + int(mm * scale)
            draw.line([(gx, by0), (gx, by0 + bed_px)], fill=(230, 234, 242), width=1)
            draw.line([(bx0, gy), (bx0 + bed_px, gy)], fill=(230, 234, 242), width=1)

        ox = (NEPTUNE4_BED - rec["sx"]) / 2.0
        oy = (NEPTUNE4_BED - rec["sy"]) / 2.0
        c_fill = palette.get(rec["key"], (80, 90, 110))
        for part, rot, px, py, pw, ph in rec["placements"]:
            rx0 = bx0 + int((ox + px) * scale)
            ry0 = by0 + int((oy + py) * scale)
            rx1 = bx0 + int((ox + px + pw) * scale)
            ry1 = by0 + int((oy + py + ph) * scale)
            draw.rectangle([rx0, ry0, rx1, ry1], fill=c_fill, outline=(25, 30, 38), width=2)
            num = re.match(r"^(\d+[a-z]?)_", part["label"])
            short = re.sub(r"^\d+[a-z]?_", "", part["label"]).replace("aero_", "")
            full = f"{num.group(1)} {short}" if num else short
            room = (rx1 - rx0) - 10
            # Fit the label inside its box: full name, else truncated with an ellipsis, else the part number only
            def fits(s):
                return draw.textlength(s, font=f_xs) <= room
            label = full
            if not fits(label):
                body = full
                while len(body) > 4 and not fits(body.rstrip("_ ") + "…"):
                    body = body[:-1]
                label = body.rstrip("_ ") + "…" if len(body) > 4 else ""
                if not label or not fits(label):
                    label = num.group(1) if num else ""
            if label and fits(label) and ph * scale > 20:
                draw.text((rx0 + 5, ry0 + 4), label, fill=(255, 255, 255), font=f_xs)

        stat = f"Footprint: {rec['sx']:.0f} × {rec['sy']:.0f} × {rec['sz']:.0f} mm"
        if rec.get("grams") is not None:
            stat += f"   |   {rec['grams']:.1f} g PLA   |   {rec['time_str']}"
        draw.text((x0 + 20, y0 + cell_h - 46), stat, fill=(32, 38, 48), font=f_sm)

    out_png = os.path.join(IMG_DIR, "neptune4_plates_preview.png")
    im.save(out_png)
    return out_png


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice", action="store_true", help="Slice every packed plate with OrcaSlicer CLI")
    args = ap.parse_args()

    os.makedirs(PLATES_DIR, exist_ok=True)
    # Remove old plate STLs (and stale G-code/3MF when re-slicing)
    for f in os.listdir(PLATES_DIR):
        if f.endswith(".stl"):
            os.remove(os.path.join(PLATES_DIR, f))
    if args.slice:
        for d_clean, ext in ((USB_DIR, ".gcode"), (TMF_DIR, ".3mf")):
            if os.path.isdir(d_clean):
                for f in os.listdir(d_clean):
                    if f.endswith(ext):
                        os.remove(os.path.join(d_clean, f))

    orca_exe = find_orca() if args.slice else None
    if args.slice and not orca_exe:
        print("ERROR: OrcaSlicer not found; cannot run --slice", file=sys.stderr)
        return 1

    plate_records = []
    plate_num = 0
    for group in GROUPS:
        packed = pack_group(group)
        for idx, pl in enumerate(packed):
            plate_num += 1
            suffix = f"_{idx + 1}" if len(packed) > 1 else ""
            out_name = f"plate_{plate_num}_{group['key']}{suffix}"
            tris, sx, sy, sz = build_plate_mesh(pl["placements"])
            stl_path = os.path.join(PLATES_DIR, out_name + ".stl")
            mk.write_stl(stl_path, tris, f"fpv-supercar | {out_name}")
            rec = {
                "name": out_name,
                "key": group["key"],
                "title": group["title"],
                "settings_label": group["settings_label"],
                "process": group["process"],
                "stl_path": stl_path,
                "placements": pl["placements"],
                "sx": sx,
                "sy": sy,
                "sz": sz,
                "grams": None,
                "time_str": None,
                "secs": 0,
                "gcode_path": None,
            }
            if args.slice:
                print(f"Slicing {out_name} ({len(pl['placements'])} parts, {sx:.1f}x{sy:.1f}x{sz:.1f} mm)...")
                gpath, grams, tstr, secs = slice_plate(orca_exe, stl_path, group["process"], out_name)
                # Hard bed-bounds verification on actual sliced extrusion moves
                xmin, xmax, ymin, ymax = 1e9, -1e9, 1e9, -1e9
                in_body = False
                with open(gpath, "r", encoding="utf-8", errors="ignore") as gf:
                    for gl in gf:
                        gs = gl.strip()
                        if gs.startswith("; EXECUTABLE_BLOCK_START"):
                            in_body = True
                        elif in_body and gs.startswith(("G0 ", "G1 ")) and " E" in gs:
                            mx = re.search(r"X(-?\d+(?:\.\d+)?)", gs)
                            my = re.search(r"Y(-?\d+(?:\.\d+)?)", gs)
                            if mx and my:
                                xv, yv = float(mx.group(1)), float(my.group(1))
                                if xv > 5.0:
                                    xmin, xmax = min(xmin, xv), max(xmax, xv)
                                    ymin, ymax = min(ymin, yv), max(ymax, yv)
                if xmin < 0.0 or xmax > NEPTUNE4_BED or ymin < 0.0 or ymax > NEPTUNE4_BED:
                    raise RuntimeError(f"{out_name} exceeds 225x225 bed: X=[{xmin:.2f},{xmax:.2f}], Y=[{ymin:.2f},{ymax:.2f}]")
                rec["gcode_path"] = gpath
                rec["grams"] = grams
                rec["time_str"] = tstr
                rec["secs"] = secs
                print(f"  -> {os.path.relpath(gpath, REPO)} : {grams:.2f} g PLA, {tstr}")
            plate_records.append(rec)

    png_path = render_plates_preview(plate_records)
    print(f"\nPacked {plate_num} Neptune 4 plates into {os.path.relpath(PLATES_DIR, REPO)}")
    print(f"Preview rendered: {os.path.relpath(png_path, REPO)}")
    if args.slice:
        tot_g = sum(r["grams"] for r in plate_records)
        tot_s = sum(r["secs"] for r in plate_records)
        print(f"USB-ready G-code folder: {os.path.relpath(USB_DIR, REPO)}")
        print(f"TOTAL: {tot_g:.2f} g PLA | {tot_s // 3600}h {(tot_s % 3600) // 60}m {tot_s % 60}s across {plate_num} plates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
