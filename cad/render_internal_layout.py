#!/usr/bin/env python3
"""Internal packaging & clearance blueprint of the Variant A fpv-supercar (Pillow only).

    python cad/render_internal_layout.py   -> docs/images/internal_layout_dimensions.png

Every outline, footprint, coordinate and clearance is read live from ``parts.py``
(constants, part meshes and the render stand-ins) and from the measuring
functions of ``generate_stl.py`` (packaging / flap / diffuser checks), so the
drawing follows the CAD when it changes.  Shell silhouettes are exact
projections of the real meshes.  The ESC, UBEC, Ra-02 breakout and RS2205
use the dimensions measured on the owner's parts (parts.ESC_BOX, UBEC_BOX,
NANO_PCB, RA02_PCB, PACK_18650, RS2205_*); the printed snap cradles, 18650
saddle and ESC / UBEC U-cradle ribs are drawn in orange from the same builders
the STLs use.  Items parts.py does not model (3.3 V LDO, 433 MHz antenna) are
drawn as labelled allocations.

Drawn at 2x and downsampled.  Every text box and leader is registered and the
script fails if any two labels overlap or a leader crosses a label.
"""
import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import meshkit as mk          # noqa: E402
import parts as P             # noqa: E402
import generate_stl as G      # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "docs", "images", "internal_layout_dimensions.png")

W, H = 2400, 1760
S = 2                                   # supersampling

# ----------------------------------------------------------------------------
# palette (dark-slate blueprint)
# ----------------------------------------------------------------------------
BG_TOP, BG_BOT = (30, 37, 49), (13, 16, 22)
PANEL, PANEL_EDGE = (20, 26, 35), (66, 80, 102)
GRID_MIN, GRID_MAJ = (34, 44, 58), (46, 60, 80)
INK, INK_SOFT, INK_DIM = (238, 242, 248), (176, 188, 206), (120, 132, 152)
DIM = (206, 216, 232)
SHELL, SHELL_EDGE = (70, 160, 230), (128, 200, 255)
CHASSIS, CHASSIS_EDGE = (96, 112, 136), (168, 184, 208)
RAIL = (132, 150, 178)
PRINT, PRINT_EDGE = (226, 132, 40), (255, 178, 92)
GEAR, GEAR_EDGE = (214, 176, 52), (255, 220, 110)
STEEL, STEEL_EDGE = (150, 160, 175), (214, 222, 234)
PCB, PCB_EDGE = (22, 110, 62), (86, 214, 132)
TEAL = (56, 220, 200)
LIPO = (176, 126, 255)
ESC_C, ESC_EDGE = (40, 98, 190), (112, 170, 255)
PWR, PWR_EDGE = (150, 90, 30), (255, 170, 80)
CAM, CAM_EDGE = (200, 64, 160), (255, 130, 220)
CONE = (255, 222, 90)
TYRE, TYRE_EDGE = (30, 32, 38), (120, 126, 140)
RIM = (92, 100, 116)
RED, RED_SOFT = (255, 84, 72), (120, 24, 26)
GREEN = (96, 226, 130)
ANT = (255, 236, 120)

_FONTS = {
    "regular": ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"],
    "bold": ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "semibold": ["seguisb.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "mono": ["consola.ttf", "DejaVuSansMono.ttf", "cour.ttf"],
    "monob": ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "courbd.ttf"],
}
_FC = {}


def font(size, style="regular"):
    key = (size, style)
    if key not in _FC:
        f = None
        for name in _FONTS[style]:
            try:
                f = ImageFont.truetype(name, int(round(size * S)))
                break
            except OSError:
                continue
        _FC[key] = f or ImageFont.load_default()
    return _FC[key]


img = None
d = None
TEXT_BOXES = []        # (x0, y0, x1, y1, text) in final px
LEADERS = []           # ((x0, y0), (x1, y1), owner text)


def Pp(v):
    return int(round(v * S))


def tsize(s, size, style):
    b = font(size, style).getbbox(s)
    return (b[2] - b[0]) / S, (b[3] - b[1]) / S


def text(x, y, s, size=13, color=INK, style="regular", anchor="la", register=True, bg=None, pad=3):
    f = font(size, style)
    bb = d.textbbox((Pp(x), Pp(y)), s, font=f, anchor=anchor)
    box = (bb[0] / S, bb[1] / S, bb[2] / S, bb[3] / S)
    if bg is not None:
        fill_rect(box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad, bg, r=3)
    d.text((Pp(x), Pp(y)), s, font=f, fill=color, anchor=anchor)
    if register:
        TEXT_BOXES.append((box[0] - 1, box[1] - 1, box[2] + 1, box[3] + 1, s))
    return box


def text_rot(cx, cy, s, size=12, color=INK, style="regular", bg=None):
    """Text rotated 90 deg CCW, centred on (cx, cy)."""
    f = font(size, style)
    b = f.getbbox(s)
    tw, th = b[2] - b[0] + Pp(8), b[3] - b[1] + Pp(6)
    layer = Image.new("RGBA", (tw, th), (0, 0, 0, 0) if bg is None else bg + (255,))
    ImageDraw.Draw(layer).text((tw // 2, th // 2), s, font=f, fill=color + (255,), anchor="mm")
    layer = layer.rotate(90, expand=True)
    x0, y0 = Pp(cx) - layer.width // 2, Pp(cy) - layer.height // 2
    img.alpha_composite(layer, (x0, y0))
    box = (x0 / S, y0 / S, (x0 + layer.width) / S, (y0 + layer.height) / S)
    TEXT_BOXES.append(box + (s,))
    return box


def fill_rect(x0, y0, x1, y1, color, r=0, outline=None, width=1):
    d.rounded_rectangle((Pp(x0), Pp(y0), Pp(x1), Pp(y1)), radius=Pp(r), fill=color, outline=outline,
                        width=max(1, Pp(width)))


def alpha_poly(pts, color, alpha, outline=None, width=1.5):
    """Translucent polygon (final-px points) composited through a bbox layer."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, y0 = int(math.floor(Pp(min(xs)))) - 2, int(math.floor(Pp(min(ys)))) - 2
    x1, y1 = int(math.ceil(Pp(max(xs)))) + 2, int(math.ceil(Pp(max(ys)))) + 2
    layer = Image.new("RGBA", (max(1, x1 - x0), max(1, y1 - y0)), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    q = [(Pp(x) - x0, Pp(y) - y0) for x, y in pts]
    ld.polygon(q, fill=color + (alpha,))
    img.alpha_composite(layer, (x0, y0))
    if outline is not None:
        d.line([(Pp(x), Pp(y)) for x, y in pts + pts[:1]], fill=outline, width=max(1, Pp(width)), joint="curve")


def alpha_rect(x0, y0, x1, y1, color, alpha, outline=None, width=1.5, dash=None):
    alpha_poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], color, alpha)
    if outline is not None:
        if dash:
            dashed_poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], outline, width, dash)
        else:
            d.rectangle((Pp(x0), Pp(y0), Pp(x1), Pp(y1)), outline=outline, width=max(1, Pp(width)))


def line(pts, color, width=1.0):
    d.line([(Pp(x), Pp(y)) for x, y in pts], fill=color, width=max(1, Pp(width)), joint="curve")


def dashed(p0, p1, color, width=1.0, dash=(7, 5)):
    (x0, y0), (x1, y1) = p0, p1
    L = math.hypot(x1 - x0, y1 - y0)
    if L < 1e-6:
        return
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    s, on, off = 0.0, dash[0], dash[1]
    while s < L:
        e = min(L, s + on)
        d.line((Pp(x0 + ux * s), Pp(y0 + uy * s), Pp(x0 + ux * e), Pp(y0 + uy * e)), fill=color, width=max(1, Pp(width)))
        s = e + off


def dashed_poly(pts, color, width=1.0, dash=(7, 5), closed=True):
    seq = pts + pts[:1] if closed else pts
    for a, b in zip(seq, seq[1:]):
        dashed(a, b, color, width, dash)


def dashed_path(pts, color, width=1.0, dash=(7, 5)):
    """Dash pattern continuous along a polyline."""
    on, off = dash
    phase, drawing = 0.0, True
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-9:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        s = 0.0
        while s < L:
            seg = (on if drawing else off) - phase
            e = min(L, s + seg)
            if drawing:
                d.line((Pp(x0 + ux * s), Pp(y0 + uy * s), Pp(x0 + ux * e), Pp(y0 + uy * e)), fill=color,
                       width=max(1, Pp(width)))
            if e - s >= seg - 1e-9:
                drawing, phase = not drawing, 0.0
            else:
                phase += e - s
            s = e


def circle(cx, cy, r, outline=None, fill=None, width=1.0):
    d.ellipse((Pp(cx - r), Pp(cy - r), Pp(cx + r), Pp(cy + r)), outline=outline, fill=fill, width=max(1, Pp(width)))


def dot(x, y, r=2.6, color=INK):
    d.ellipse((Pp(x - r), Pp(y - r), Pp(x + r), Pp(y + r)), fill=color)


def arrowhead(tip, frm, color, size=7.0):
    ang = math.atan2(tip[1] - frm[1], tip[0] - frm[0])
    a1, a2 = ang + math.radians(152), ang - math.radians(152)
    pts = [tip, (tip[0] + size * math.cos(a1), tip[1] + size * math.sin(a1)),
           (tip[0] + size * math.cos(a2), tip[1] + size * math.sin(a2))]
    d.polygon([(Pp(x), Pp(y)) for x, y in pts], fill=color)


def hatch_rect(x0, y0, x1, y1, color, step=6.0, width=1.2):
    layer = Image.new("RGBA", (Pp(x1 - x0) + 1, Pp(y1 - y0) + 1), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    hgt = y1 - y0
    k = -hgt
    while k < (x1 - x0):
        ld.line((Pp(k), Pp(hgt), Pp(k + hgt), 0), fill=color + (255,), width=Pp(width))
        k += step
    img.alpha_composite(layer, (Pp(x0), Pp(y0)))


# ----------------------------------------------------------------------------
# mesh projection (exact silhouettes)
# ----------------------------------------------------------------------------
def mesh_mask(tris, mapper):
    mask = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(mask)
    for t in tris:
        q = [mapper(p) for p in t]
        md.polygon([(Pp(x), Pp(y)) for x, y in q], fill=255)
    return mask


def paint_mask(mask, color, alpha, edge=None, edge_w=3, dashed_edge=False):
    if alpha > 0:
        a = mask.point(lambda v: v * alpha // 255)
        layer = Image.new("RGBA", img.size, color + (0,))
        layer.putalpha(a)
        img.alpha_composite(layer)
    if edge is not None:
        e = mask.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 60 else 0)
        if edge_w > 1:
            e = e.filter(ImageFilter.MaxFilter(edge_w | 1))
        if dashed_edge:
            e = ImageChops.multiply(e, _dash_pattern())
        layer = Image.new("RGBA", img.size, edge + (0,))
        layer.putalpha(e)
        img.alpha_composite(layer)


_DASH = []


def _dash_pattern():
    if not _DASH:
        pat = Image.new("L", img.size, 0)
        pd = ImageDraw.Draw(pat)
        step = Pp(11)
        for x in range(0, img.size[0], step):
            for y in range(0, img.size[1], Pp(13)):
                if ((x // step) + (y // Pp(13))) % 2 == 0:
                    pd.rectangle((x, y, x + step - 1, y + Pp(13) - 1), fill=255)
        _DASH.append(pat)
    return _DASH[0]


# ----------------------------------------------------------------------------
# live CAD data
# ----------------------------------------------------------------------------
def bbox(tris):
    return mk.bbox(tris)


def gather():
    D = {}
    asm = G._assembly_dict()
    D["asm"] = asm
    allb = [bbox(t) for t, _m in asm.values()]
    D["xmin"] = min(b[0][0] for b in allb)
    D["xmax"] = max(b[1][0] for b in allb)
    D["zmax"] = max(b[1][2] for b in allb)
    D["ymax_wheel"] = P.TRACK_HALF + P.WHEEL_W / 2.0
    D["pod_half"] = bbox(asm["side pods"][0])[1][1]
    D["nose_b"] = bbox(asm["nose"][0])
    D["kamm_b"] = bbox(asm["kamm tail cover"][0])
    D["hatch_b"] = bbox(asm["canopy hatch"][0])
    D["diff_b"] = bbox(asm["diffuser"][0])
    D["mount_b"] = bbox(asm["rear motor/axle mount"][0])
    D["axle_b"] = bbox(asm["axle"][0])
    D["bracket_b"] = bbox(asm["flap bracket"][0])
    D["knuckle_b"] = bbox(asm["knuckles"][0])
    D["tierod_b"] = bbox(P.tie_rod())
    D["horn_b"] = bbox(P.servo_horn())
    D["tyre_b"] = bbox(asm["tyres"][0])
    D["hc_b"] = bbox(P.hcsr04_board())
    D["eye"] = P.eye_frame()
    rows, fails, info = G.packaging_checks(asm)
    D["pack_rows"], D["pack_fails"], D["pack"] = rows, fails, info
    frows, ffails = G.flap_checks()
    D["flap_rows"], D["flap_fails"] = frows, ffails
    D["flap_gap"] = frows[0][1]
    D["flap_lift"] = frows[1][1]
    D["diff_angle"] = G.diffuser_angle(asm["diffuser"][0])
    D["flap18"] = P.flap_posed(P.FLAP_MAX_DEG)
    # roof peak
    xs = [P.CANOPY_X0 + 0.25 * k for k in range(int((P.CANOPY_X1 - P.CANOPY_X0) / 0.25) + 1)]
    zp = max((P.CANOPY_TOP(x), x) for x in xs)
    D["roof_peak"] = zp
    # spur ground clearance (analytic tip radius, same as design_checks)
    D["spur_tip"] = {n: P.MODULE * (n + 2) / 2.0 for n in (P.SPUR_TEETH, P.SPUR_TEETH_HT)}
    D["spur_clr"] = {n: P.AXLE_Z - r for n, r in D["spur_tip"].items()}
    D["pinion_tip"] = P.MODULE * (P.PINION_TEETH + 2) / 2.0
    # camera sight line over the cowl (same scan as packaging_checks, keeps the graze point)
    lx, lz = P.CAM_LENS_FRONT_X, P.CAM_LENS_Z
    best = (-1.0, None)
    for m in (asm["canopy hatch"][0], asm["nose"][0]):
        for t in m:
            for x, y, z in t:
                if x > lx + 0.5 and abs(y) <= 3.0 and z < lz:
                    s = (z - lz) / (x - lx)
                    if s > best[0]:
                        best = (s, (x, z))
    D["graze"] = best[1]
    D["road_x"] = lx + lz / -best[0]
    # roof margins over footprints (canopy inner surface)
    D["cells"] = cells = pack_18650()

    def roof_over(x0, x1, y0, y1, top):
        return min(P.canopy_inner_z(x, y) for x in P.stations(x0, x1, 1.0) for y in P.stations(y0, y1, 1.0)) - top
    D["roof_18650"] = roof_over(cells["x0"], cells["x1"], -cells["hw"], cells["hw"], cells["z1"])
    cb = P.CAM_BOARD
    D["roof_cam"] = roof_over(cb[0], cb[3], cb[1], cb[4], cb[5])
    esc = esc_box()
    D["roof_esc"] = roof_over(esc[0], esc[3], esc[1], esc[4], esc[5])
    ub = ubec_box()
    D["roof_ubec"] = roof_over(ub[0], ub[3], ub[1], ub[4], ub[5])
    # 02 bulkhead front face inside each power-module corridor (pad / tower mesh)
    mount = asm["rear motor/axle mount"][0]
    for key, b in (("esc_02", esc), ("ubec_02", ub)):
        lo, hi = min(b[1], b[4]), max(b[1], b[4])
        D[key] = b[0] - max(p[0] for t in mount for p in t if lo - 1.0 <= p[1] <= hi + 1.0)
    D["hc_pin"] = P.hcsr04_pin_tip()
    mx, mz = P.motor_center()
    D["roof_motor"] = min(P.canopy_inner_z(x, y) - (mz + math.sqrt(max(0.0, 14.0 ** 2 - (x - mx) ** 2)))
                          for x in P.stations(mx - 14.0, mx + 14.0, 0.5) for y in P.stations(-13.0, 12.0, 1.0))
    # closest 02 vertex under the roof (the packaging check's minimum, with its location)
    bst = (1e9, None)
    for t in asm["rear motor/axle mount"][0]:
        for x, y, z in t:
            if P.CANOPY_X0 <= x <= P.CANOPY_X1 and abs(y) < P.CANOPY_W(x) - P.CANOPY_TH and z > P.CANOPY_Z0(x):
                c = P.canopy_inner_z(x, y) - z
                if c < bst[0]:
                    bst = (c, (x, y, z))
    D["roof_02"] = bst
    sg = P.SG90_BODY
    D["roof_sg90"] = roof_over(sg[0], sg[3], sg[1], sg[4], sg[5])
    # HC-SR04 PCB lower edge above the splitter top (Z = CH_Z0)
    D["hc_floor"] = D["hc_b"][0][2] - P.CH_Z0
    # V-156 roller to the inner nose skin (same horizontal line through the roller)
    rx, ry, rz, rr = P._switch_roller()
    t = P._bisect(lambda tt: P.nose_pt(rx, tt, P.NOSE_TH)[1] - rz, 0.0, math.pi / 2)
    D["roller_clr"] = P.nose_pt(rx, t, P.NOSE_TH)[0] - (abs(ry) + rr)
    D["roller"] = (rx, ry, rz, rr)
    # front tyre (straight ahead) to the hatch skirt flank
    D["ftyre_skirt"] = P.TRACK_HALF - P.WHEEL_W / 2.0 - P.CANOPY_W(P.FRONT_AXLE_X)
    # motor bell clearances (design_checks formulas)
    D["bell_axle"] = P.CENTER_DIST - 14.0 - P.AXLE_D / 2.0
    D["bell_spur"] = P.SPUR_Y0 - 12.0
    D["mesh_gap"] = {n: G.gear_mesh_clearance(n, c)[1] for n, c in ((P.SPUR_TEETH, P.CENTER_DIST),
                                                                    (P.SPUR_TEETH_HT, P.CENTER_DIST_HT))}
    return D


# -- stand-in boxes (from parts.hardware_blue / hardware_dark / CAM_BOARD) --------------
def servo_box():
    bx, by = P.SERVO_SHAFT[0], P.SERVO_SHAFT[1] - P.SERVO_SHAFT_OFFSET
    return (bx - P.SERVO_BODY[0] / 2, by - P.SERVO_BODY[1] / 2, P.CH_Z0,
            bx + P.SERVO_BODY[0] / 2, by + P.SERVO_BODY[1] / 2, P.CH_Z0 + 22.5)


def esc_box():
    return P.ESC_BOX                                  # measured 51 x 26 x 9, on edge in the +Y corridor


def nano_box():
    l, w, t = P.NANO_PCB                              # hole-less USB-C clone in its 01a snap cradle
    z0 = P.CH_TOP + P.NANO_SEAT_DZ
    return (P.NANO_C[0] - l / 2, P.NANO_C[1] - w / 2, z0, P.NANO_C[0] + l / 2, P.NANO_C[1] + w / 2, z0 + t)


def ra02_box():
    (mn, mx) = mk.bbox(P.ra02_breakout(P.RA02_C, P.CH_TOP + 6.0, along_x=True))   # 25 x 19 breakout in its snap cradle
    return mn + mx


def cradle_rects():
    """Plan footprints of the printed retention: PCB snap cradles + saddle / edge-cradle boxes."""
    out = []
    for w in ("car_nano", "car_ra02"):
        (mn, mx) = mk.bbox(P.pcb_cradle(P.pcb_cradle_spec(w)))
        out.append((w, (mn[0], mn[1], mx[0], mx[1])))
    for name, _part, b in P.retention_boxes():
        out.append((name, (b[0], b[1], b[3], b[4])))
    return out


def lipo_box():
    x0, x1, hw, zt = P.BATTERY_BAY
    return (x0, -hw, P.CH_TOP, x1, hw, zt)


# 18650 cell (IEC 18650: 18 x 65 mm nominal; 18.6 mm over the wrap) -- 3 flat, transverse across Y
CELL_D, CELL_L, CELLS = P.CELL_D, P.CELL_L, P.CELLS


def pack_18650():
    b = P.PACK_18650                                  # transverse: 55.8 mm along X (-46..+9.8) x 65 mm across Y (±32.5)
    return {"x0": b[0], "x1": b[3], "hw": b[4], "z0": b[2], "z1": b[5]}


def ubec_box():
    return P.UBEC_BOX                                 # measured 35 x 16 x 7, on edge in the -Y corridor


# Allocated envelopes for parts parts.py does not model (deck space outboard of the bay)


def ldo_box():
    u = ubec_box()
    return (u[3] + 4.0, u[1] + 2.0, P.CH_TOP, u[3] + 20.0, u[4], P.CH_TOP + 6.0)


def antenna_zone():
    r = ra02_box()
    return (r[0], r[1], r[5], P.RAIL_FRONT_X[1], P.RAIL_Y0, P.ELECTRONICS_TOP)


def overlap(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def gap1d(a0, a1, b0, b1):
    return max(b0 - a1, a0 - b1)


# ----------------------------------------------------------------------------
# view mappings
# ----------------------------------------------------------------------------
SC = 3.6
PX0 = 132.0


class View(object):
    def __init__(self, xmin, y0, axis):
        self.xmin, self.y0, self.axis = xmin, y0, axis

    def x(self, X):
        return PX0 + (X - self.xmin) * SC

    def y(self, V):
        return self.y0 - V * SC

    def pt(self, X, V):
        return self.x(X), self.y(V)

    def m3(self, p):
        return self.x(p[0]), self.y(p[1] if self.axis == "xy" else p[2])

    def rect(self, x0, v0, x1, v1):
        return self.x(x0), self.y(v1), self.x(x1), self.y(v0)


# ----------------------------------------------------------------------------
# callouts
# ----------------------------------------------------------------------------
class Callout(object):
    def __init__(self, anchor, title, detail, row, color=INK, warn=False):
        self.anchor, self.title, self.detail, self.row, self.color, self.warn = anchor, title, detail, row, color, warn
        tw, _ = tsize(title, 12.5, "bold")
        dw, _ = tsize(detail, 11.5, "mono")
        self.w = max(tw, dw) + 14
        self.h = 36.0


def place_callouts(items, band_y, direction, xlim):
    """band_y[row] = top y of that row; direction +1: rows above the car (leader goes down)."""
    rows = sorted(set(c.row for c in items), reverse=True)        # far rows first
    obstacles = {r: [] for r in rows}
    for r in rows:
        group = sorted([c for c in items if c.row == r], key=lambda c: c.anchor[0])
        y0 = band_y[r]
        # forward pass
        pos = []
        cursor = xlim[0]
        for c in group:
            x = max(c.anchor[0] - c.w / 2.0, cursor)
            moved = True
            while moved:
                moved = False
                for a, b in obstacles[r]:
                    if x < b + 4 and x + c.w > a - 4:
                        x = b + 4
                        moved = True
            pos.append(x)
            cursor = x + c.w + 8
        # backward pass if the row overflows
        limit = xlim[1]
        for i in range(len(group) - 1, -1, -1):
            if pos[i] + group[i].w > limit:
                pos[i] = limit - group[i].w
            limit = pos[i] - 8
        for c, x in zip(group, pos):
            c.box = (x, y0, x + c.w, y0 + c.h)
            ax, ay = c.anchor
            lx = min(max(ax, x + 10), x + c.w - 10)
            ly = c.box[3] if direction > 0 else c.box[1]
            c.leader = ((lx, ly), (ax, ay))
            # this leader is an obstacle for every nearer row it crosses
            for rr in rows:
                if rr < r:
                    ry0, ry1 = band_y[rr], band_y[rr] + 36.0
                    xa = _x_at_y(c.leader, ry0)
                    xb = _x_at_y(c.leader, ry1)
                    obstacles[rr].append((min(xa, xb), max(xa, xb)))
    return items


def _x_at_y(seg, yy):
    (x0, y0), (x1, y1) = seg
    if abs(y1 - y0) < 1e-9:
        return x0
    t = (yy - y0) / (y1 - y0)
    return x0 + (x1 - x0) * t


def draw_callouts(items):
    for c in items:
        (lx, ly), (ax, ay) = c.leader
        col = RED if c.warn else (150, 166, 190)
        line([(lx, ly), (ax, ay)], col, 1.1)
        dot(ax, ay, 2.6, RED if c.warn else INK)
        LEADERS.append(((lx, ly), (ax, ay), c.title))
    for c in items:
        x0, y0, x1, y1 = c.box
        fill_rect(x0, y0, x1, y1, (18, 23, 31) if not c.warn else (58, 16, 20), r=4,
                  outline=c.color if not c.warn else RED, width=1.2)
        text(x0 + 7, y0 + 4, c.title, 12.5, c.color if not c.warn else (255, 150, 140), "bold", register=False)
        text(x0 + 7, y0 + 20, c.detail, 11.5, INK_SOFT, "mono", register=False)
        TEXT_BOXES.append((x0, y0, x1, y1, c.title))


# ----------------------------------------------------------------------------
# dimension lines
# ----------------------------------------------------------------------------
def hdim(xa, xb, y, label, ext=None, color=DIM, size=12.5):
    line([(xa, y), (xb, y)], color, 1.1)
    arrowhead((xa, y), (xb, y), color)
    arrowhead((xb, y), (xa, y), color)
    for x in (xa, xb):
        y_from = ext.get(x, y) if isinstance(ext, dict) else (ext if ext is not None else y)
        line([(x, y_from), (x, y + (5 if y_from < y else -5))], color, 0.8)
    text((xa + xb) / 2, y - 3, label, size, INK, "semibold", anchor="ms", bg=PANEL, pad=2)


def vdim(x, ya, yb, label, color=DIM, ext_from=None, side=-1, size=12):
    line([(x, ya), (x, yb)], color, 1.1)
    arrowhead((x, ya), (x, yb), color)
    arrowhead((x, yb), (x, ya), color)
    if ext_from is not None:
        for yy, xf in zip((ya, yb), ext_from):
            line([(xf, yy), (x + 5 * (1 if xf > x else -1) * -1, yy)], color, 0.7)
    text_rot(x + side * 9, (ya + yb) / 2, label, size, INK, "semibold", bg=PANEL)


# ----------------------------------------------------------------------------
# drawing
# ----------------------------------------------------------------------------
def background():
    global img, d
    img = Image.new("RGBA", (W * S, H * S), BG_BOT + (255,))
    d = ImageDraw.Draw(img)
    for yy in range(0, H * S, 4):
        t = yy / float(H * S)
        c = tuple(int(BG_TOP[k] + (BG_BOT[k] - BG_TOP[k]) * t) for k in range(3))
        d.rectangle((0, yy, W * S, yy + 4), fill=c)


def panel(x0, y0, x1, y1, title, sub):
    fill_rect(x0, y0, x1, y1, PANEL, r=10, outline=PANEL_EDGE, width=1.4)
    text(x0 + 14, y0 + 9, title, 16, (128, 208, 255), "bold")
    tw, _ = tsize(title, 16, "bold")
    text(x0 + 26 + tw, y0 + 12, sub, 12, INK_DIM, "regular")


def grid(view, x0mm, x1mm, v0mm, v1mm, clip):
    cx0, cy0, cx1, cy1 = clip
    for k in range(int(math.floor(x0mm / 10.0)), int(math.ceil(x1mm / 10.0)) + 1):
        X = k * 10.0
        px = view.x(X)
        if cx0 <= px <= cx1:
            line([(px, cy0), (px, cy1)], GRID_MAJ if k % 5 == 0 else GRID_MIN, 0.6 if k % 5 else 0.9)
    for k in range(int(math.floor(v0mm / 10.0)), int(math.ceil(v1mm / 10.0)) + 1):
        py = view.y(k * 10.0)
        if cy0 <= py <= cy1:
            line([(cx0, py), (cx1, py)], GRID_MAJ if k % 5 == 0 else GRID_MIN, 0.6 if k % 5 else 0.9)


def fmt(v, nd=1):
    s = ("%." + str(nd) + "f") % v
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace("-", "−")


def mm(v, nd=1):
    return fmt(v, nd)


def label_in_box(rect_px, lines, color=INK):
    """Centred multi-line label inside a component rectangle (final px)."""
    x0, y0, x1, y1 = rect_px
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hs = [15 if i == 0 else 13 for i in range(len(lines))]
    total = sum(hs)
    y = cy - total / 2
    ws = [tsize(t, 11.5 if i == 0 else 10.5, "bold" if i == 0 else "mono")[0] for i, t in enumerate(lines)]
    bw = max(ws) + 10
    assert bw < (x1 - x0) - 2 and total + 4 < (y1 - y0), "label '%s' does not fit its box" % lines[0]
    fill_rect(cx - bw / 2, y - 2, cx + bw / 2, y + total + 1, (14, 18, 26), r=3)
    for i, t in enumerate(lines):
        st = "bold" if i == 0 else "mono"
        sz = 11.5 if i == 0 else 10.5
        text(cx, y + hs[i] / 2, t, sz, color if i == 0 else INK_SOFT, st, anchor="mm", register=False)
        y += hs[i]
    TEXT_BOXES.append((cx - bw / 2, cy - total / 2 - 2, cx + bw / 2, cy + total / 2 + 1, lines[0]))


# ============================================================================
# 1. plan view
# ============================================================================
def plan_view(D):
    xmin, xmax = D["xmin"], D["xmax"]
    y_top_car = 300.0
    V = View(xmin, y_top_car + D["ymax_wheel"] * SC, "xy")
    clip = (V.x(xmin) - 8, V.y(D["ymax_wheel"]) - 6, V.x(xmax) + 8, V.y(-D["ymax_wheel"]) + 6)
    grid(V, xmin, xmax, -D["ymax_wheel"], D["ymax_wheel"], clip)
    asm = D["asm"]
    m = V.m3

    # zone chain (sections of the car)
    zones = [(xmin, P.BATTERY_BAY[0], "REAR DRIVETRAIN & TAIL"), (P.BATTERY_BAY[0], P.BATTERY_BAY[1], "CENTER POWER BAY"),
             (P.BATTERY_BAY[1], P.FRONT_AXLE_X, "ELECTRONICS & STEERING BAY"), (P.FRONT_AXLE_X, xmax, "FRONT / NOSE")]
    zy = 152.0
    for x0, x1, name in zones:
        a, b = V.x(x0), V.x(x1)
        line([(a, zy), (b, zy)], (110, 190, 255), 1.2)
        for xx in (a, b):
            line([(xx, zy - 6), (xx, zy + 6)], (110, 190, 255), 1.2)
        text((a + b) / 2, zy - 5, "%s  X %s..%s" % (name, mm(x0), mm(x1)), 12, (150, 210, 255), "bold", anchor="ms")

    # --- tyres + wheels (exact rim and tyre widths) ---
    for X in (P.FRONT_AXLE_X, P.REAR_AXLE_X):
        for s in (-1, 1):
            r_t = P.WHEEL_OD / 2 + 1.6
            y0, y1 = P.TRACK_HALF - P.WHEEL_W / 2, P.TRACK_HALF + P.WHEEL_W / 2
            ya, yb = (y0, y1) if s > 0 else (-y1, -y0)
            a = V.rect(X - r_t, ya, X + r_t, yb)
            fill_rect(*a, TYRE, r=6, outline=TYRE_EDGE, width=1.2)
            b = V.rect(X - P.WHEEL_OD / 2, ya + 3.3, X + P.WHEEL_OD / 2, yb - 3.3)
            line([(b[0], b[1]), (b[2], b[1])], RIM, 0.8)
            line([(b[0], b[3]), (b[2], b[3])], RIM, 0.8)
            line([(V.x(X), a[1]), (V.x(X), a[3])], (160, 168, 186), 0.8)

    # --- chassis 01a / 01b (meshes) ---
    for lab in ("chassis rear", "chassis front"):
        paint_mask(mesh_mask(asm[lab][0], m), CHASSIS, 70, edge=CHASSIS_EDGE, edge_w=2)
    # rails, lap joint
    for x0, x1 in (P.RAIL_REAR_X, P.RAIL_FRONT_X):
        for s in (-1, 1):
            r = V.rect(x0, P.RAIL_Y0 if s > 0 else -P.RAIL_Y1, x1, P.RAIL_Y1 if s > 0 else -P.RAIL_Y0)
            fill_rect(*r, RAIL, outline=(200, 212, 230), width=0.8)
    lj = V.rect(-P.LAP, -P.CH_HALF_W, P.LAP, P.CH_HALF_W)
    hatch_rect(lj[0], lj[1], lj[2], lj[3], (150, 170, 200), step=7, width=0.8)
    for x, y in P.LAP_HOLES:
        circle(V.x(x), V.y(y), P.M3 / 2 * SC, outline=INK, width=0.9)

    # --- shells: translucent mesh silhouettes, dashed edges ---
    for lab in ("diffuser", "side pods", "kamm tail cover", "canopy hatch", "nose"):
        paint_mask(mesh_mask(asm[lab][0], m), SHELL, 26, edge=SHELL_EDGE, edge_w=3, dashed_edge=True)

    # --- printed mechanics (02, 06/07, 08, 15, 14) ---
    for lab in ("rear motor/axle mount", "knuckles", "tie rod + horn", "flap bracket"):
        paint_mask(mesh_mask(asm[lab][0], m), PRINT, 120, edge=PRINT_EDGE, edge_w=2)
    paint_mask(mesh_mask(asm["kamm flap"][0], m), SHELL, 60, edge=SHELL_EDGE, edge_w=2)
    # bushings, axle
    paint_mask(mesh_mask(asm["axle"][0], m), STEEL, 170, edge=STEEL_EDGE, edge_w=2)
    paint_mask(mesh_mask(asm["bushings"][0], m), STEEL, 200, edge=STEEL_EDGE, edge_w=2)

    # --- gears (plan: Y 15..23 bands at their tip diameters) ---
    yg0, yg1 = P.SPUR_Y0, P.SPUR_Y0 + P.GEAR_WIDTH
    for n, a in ((P.SPUR_TEETH_HT, 80), (P.SPUR_TEETH, 170)):
        r = D["spur_tip"][n]
        alpha_rect(*V.rect(P.REAR_AXLE_X - r, yg0, P.REAR_AXLE_X + r, yg1), GEAR, a,
                   outline=GEAR_EDGE, width=1.0, dash=(5, 4) if n == P.SPUR_TEETH_HT else None)
    for cd in (P.CENTER_DIST, P.CENTER_DIST_HT):
        mx, _mz = P.motor_center(cd)
        alpha_rect(*V.rect(mx - D["pinion_tip"], yg0, mx + D["pinion_tip"], yg1), GEAR, 150 if cd == P.CENTER_DIST else 40,
                   outline=GEAR_EDGE, width=1.0, dash=None if cd == P.CENTER_DIST else (4, 3))
    # --- motor: A2212 (hardware_motor: Y -13..12, r 14) at 28 mm; RS2205 ghost (hardware_motor_rs2205:
    #     Y -9..+9 body, M5 shaft to Y +22 in the 03b nut trap) at 31 mm ---
    mx, _mz = P.motor_center(P.CENTER_DIST)
    rr = V.rect(mx - 14.0, -13.0, mx + 14.0, 12.0)
    alpha_rect(*rr, (190, 196, 210), 150, outline=(235, 240, 250), width=1.1)
    line([(V.x(mx), V.y(12.0)), (V.x(mx), V.y(P.SPUR_Y0))], (235, 240, 250), 1.6)
    (rmn, rmx) = mk.bbox(P.hardware_motor_rs2205())
    r = P.RS2205_OD / 2.0
    mx31, _mz = P.motor_center(P.CENTER_DIST_HT)
    rr = V.rect(mx31 - r, P.MOTOR_PLATE_Y[1], mx31 + r, P.MOTOR_PLATE_Y[1] + P.RS2205_BODY_H)
    dashed_poly([(rr[0], rr[1]), (rr[2], rr[1]), (rr[2], rr[3]), (rr[0], rr[3])], (235, 240, 250), 1.0, (4, 3))
    dashed((V.x(mx31), V.y(P.MOTOR_PLATE_Y[1] + P.RS2205_BODY_H)), (V.x(mx31), V.y(rmx[1])), (235, 240, 250), 1.2, (3, 2))

    # --- SG90 flap servo ---
    sg = P.SG90_BODY
    alpha_rect(*V.rect(sg[0], sg[1], sg[3], sg[4]), ESC_C, 150, outline=ESC_EDGE, width=1.2)

    # --- power bay: LiPo bay + 18650 pack + ESC + allocated UBEC / LDO ---
    lb = lipo_box()
    alpha_rect(*V.rect(lb[0], lb[1], lb[3], lb[4]), LIPO, 40, outline=LIPO, width=1.6, dash=(9, 5))
    c = D["cells"]
    pr = V.rect(c["x0"], -c["hw"], c["x1"], c["hw"])
    for k in range(1, CELLS):
        xx = V.x(c["x0"] + k * CELL_D)
        dashed((xx, pr[1]), (xx, pr[3]), TEAL, 0.8, (3, 4))
    dashed_poly([(pr[0], pr[1]), (pr[2], pr[1]), (pr[2], pr[3]), (pr[0], pr[3])], TEAL, 1.8, (10, 5))
    e = esc_box()
    er = V.rect(e[0], e[1], e[3], e[4])
    alpha_rect(*er, ESC_C, 170, outline=ESC_EDGE, width=1.3)
    u = ubec_box()
    ur = V.rect(u[0], u[1], u[3], u[4])
    alpha_rect(*ur, PWR, 170, outline=PWR_EDGE, width=1.3)
    lo = ldo_box()
    lr = V.rect(lo[0], lo[1], lo[3], lo[4])
    alpha_rect(*lr, PWR, 150, outline=PWR_EDGE, width=1.3, dash=(5, 3))

    # --- front electronics ---
    az = antenna_zone()
    zr = V.rect(az[0], az[1], az[3], az[4])
    alpha_rect(*zr, ANT, 26, outline=ANT, width=1.0, dash=(3, 3))
    cb = P.CAM_BOARD
    cr = V.rect(cb[0], cb[1], cb[3], cb[4])
    alpha_rect(*cr, CAM, 70, outline=CAM_EDGE, width=1.4, dash=(8, 4))
    nb = nano_box()
    nr = V.rect(nb[0], nb[1], nb[3], nb[4])
    alpha_rect(*nr, PCB, 200, outline=PCB_EDGE, width=1.3)
    rb = ra02_box()
    rr = V.rect(rb[0], rb[1], rb[3], rb[4])
    alpha_rect(*rr, PCB, 200, outline=PCB_EDGE, width=1.3)
    for x, y in [(P.NANO_C[0] + sx * P.NANO_PITCH[0] / 2, P.NANO_C[1] + sy * P.NANO_PITCH[1] / 2)
                 for sx in (-1, 1) for sy in (-1, 1)]:                       # optional M2 through the corner rest pads
        circle(V.x(x), V.y(y), 1.1 * SC, outline=(200, 240, 210), width=0.8)
    # printed retention: snap-cradle walls round Nano / Ra-02, 18650 saddle, ESC / UBEC U-cradle ribs
    for name, b in cradle_rects():
        q = V.rect(*b)
        if name.startswith("car_"):
            d.rectangle((Pp(q[0]), Pp(min(q[1], q[3])), Pp(q[2]), Pp(max(q[1], q[3]))), outline=PRINT_EDGE, width=Pp(1.6))
        else:
            alpha_rect(*q, PRINT, 230, outline=PRINT_EDGE, width=0.8)
    sb = servo_box()
    sr = V.rect(sb[0], sb[1], sb[3], sb[4])
    alpha_rect(*sr, ESC_C, 200, outline=ESC_EDGE, width=1.3)
    circle(V.x(P.SERVO_SHAFT[0]), V.y(P.SERVO_SHAFT[1]), 2.4 * SC, outline=INK, width=1.0)
    # FPC ribbon (board front edge -> camera head back face) + head + lens
    fy = P.CAM_HEAD / 2.0
    alpha_rect(*V.rect(cb[3], -fy * 0.8, P.CAM_MOUNT_X, fy * 0.8), (230, 190, 90), 150, outline=(255, 214, 120), width=0.8)
    alpha_rect(*V.rect(P.CAM_MOUNT_X, -fy, P.CAM_HEAD_FRONT_X, fy), CAM, 230, outline=CAM_EDGE, width=1.0)
    alpha_rect(*V.rect(P.CAM_HEAD_FRONT_X, -P.CAM_LENS_R, P.CAM_LENS_FRONT_X, P.CAM_LENS_R), (40, 40, 48), 255,
               outline=CAM_EDGE, width=1.0)
    # HC-SR04 PCB + cans (meshes), V-156 switch (mesh)
    paint_mask(mesh_mask(P.hcsr04_board(), m), PCB, 210, edge=PCB_EDGE, edge_w=2)
    paint_mask(mesh_mask(P.hcsr04_cans(), m), STEEL, 220, edge=STEEL_EDGE, edge_w=2)
    paint_mask(mesh_mask(P.switch_v156(), m), (60, 64, 76), 235, edge=(190, 196, 210), edge_w=2)

    # --- interference flags (18650 option vs CAD stand-ins) ---
    pack = (c["x0"], -c["hw"], c["x1"], c["hw"])
    flags = []
    for name, b in (("Nano", nb), ("ESC", e), ("UBEC", u)):
        ov = overlap(pack, (b[0], b[1], b[3], b[4]))
        if ov:
            q = V.rect(*ov)
            alpha_rect(*q, RED, 90)
            hatch_rect(q[0], q[1], q[2], q[3], RED, step=4.5, width=1.0)
            d.rectangle((Pp(q[0]), Pp(q[1]), Pp(q[2]), Pp(q[3])), outline=RED, width=Pp(1.4))
            flags.append((name, ov))
    D["flags"] = flags

    # --- axle / kingpin centre lines ---
    for X in (P.FRONT_AXLE_X, P.REAR_AXLE_X):
        dashed((V.x(X), V.y(D["ymax_wheel"]) - 4), (V.x(X), V.y(-D["ymax_wheel"]) + 4), (200, 120, 120), 0.8, (10, 3))
    dashed((V.x(xmin) - 6, V.y(0)), (V.x(xmax) + 6, V.y(0)), (200, 120, 120), 0.8, (10, 3))

    # --- inside labels (only where they fit) ---
    label_in_box(nr, ["USB-C NANO (no holes)", "%s × %s snap cradle" % (mm(P.NANO_PCB[0] + 2 * P.CRADLE_FIT), mm(P.NANO_PCB[1] + 2 * P.CRADLE_FIT)),
                      "(%s, %s)" % (mm(P.NANO_C[0]), mm(P.NANO_C[1]))])
    label_in_box(rr, ["Ra-02", "%s × %s" % (mm(rb[3] - rb[0]), mm(rb[4] - rb[1])), "(%s, %s)" % (mm(P.RA02_C[0]), mm(P.RA02_C[1]))])
    label_in_box((cr[0], V.y(-6.5), cr[2], V.y(-P.CAM_BOARD[4])),
                 ["ESP32-CAM", "%s × %s" % (mm(cb[3] - cb[0]), mm(cb[4] - cb[1])), "X %s..%s" % (mm(cb[0]), mm(cb[3]))],
                 CAM_EDGE)
    label_in_box(er, ["30A ESC on edge", "%s×%s×%s" % (mm(e[3] - e[0]), mm(e[5] - e[2]), mm(e[4] - e[1]))], ESC_EDGE)
    label_in_box(ur, ["5V UBEC %s×%s×%s" % (mm(u[3] - u[0]), mm(u[5] - u[2]), mm(u[4] - u[1]))], PWR_EDGE)
    # LiPo label in the upper half of the bay, 18650 label in the lower half
    label_in_box(V.rect(lb[0], 3.0, lb[3], lb[4] - 1.0),
                 ["3S LiPo BAY (option A)", "%s × %s × %s" % (mm(lb[3] - lb[0]), mm(lb[4] - lb[1]), mm(lb[5] - lb[2])),
                  "X %s..%s · Y ±%s" % (mm(lb[0]), mm(lb[3]), mm(lb[4]))], LIPO)
    label_in_box(V.rect(c["x0"], -c["hw"] + 2.0, c["x1"], -19.0),
                 ["3S 18650 + HW-288 (transverse)", "3 × Ø%s × %s · Z %s..%s" % (mm(CELL_D), mm(CELL_L), mm(c["z0"]), mm(c["z1"]))], TEAL)
    text(V.x(0), V.y(P.CH_HALF_W) + 10, "LAP X ±%s" % mm(P.LAP), 10.5, INK, "bold", anchor="mm", bg=PANEL, pad=2)

    # --- callouts ---
    eye = D["eye"][0]
    mx28, _ = P.motor_center(P.CENTER_DIST)
    mx31, _ = P.motor_center(P.CENTER_DIST_HT)
    rx, ry, rz, rrr = D["roller"]
    top = [
        Callout((-160.0, 40.0), "13 VENTURI DIFFUSER", "X %s..%s · Y ±%s" % (mm(P.DIFFUSER_X[1]), mm(P.DIFFUSER_X[0]), mm(D["diff_b"][1][1])), 1, SHELL_EDGE),
        Callout((-132.0, 34.0), "14 ACTIVE KAMM FLAP", "X %s..%s · ±%s" % (mm(P.FLAP_TE_X), mm(P.FLAP_LE_X), mm(P.FLAP_HALF_W)), 0, SHELL_EDGE),
        Callout((P.REAR_AXLE_X, P.TRACK_HALF + 6), "09 REAR WHEELS",
                "Ø%s×%s · (%s, ±%s)" % (mm(P.WHEEL_OD), mm(P.WHEEL_W), mm(P.REAR_AXLE_X), mm(P.TRACK_HALF)), 1, INK),
        Callout((P.REAR_AXLE_X - 8, P.UPRIGHT_Y + 3 + P.BEARING_W / 2), "05a 608 BUSHINGS",
                "Ø%s×%s · Y ±%s..%s" % (mm(P.BEARING_OD), mm(P.BEARING_W), mm(P.UPRIGHT_Y + 3), mm(P.UPRIGHT_Y + 3 + P.BEARING_W)), 0, STEEL_EDGE),
        Callout((P.REAR_AXLE_X + 12, P.SPUR_Y0 + 4), "04 42T Ø%s / 04b 48T Ø%s" % (mm(2 * D["spur_tip"][P.SPUR_TEETH]), mm(2 * D["spur_tip"][P.SPUR_TEETH_HT])),
                "Y %s..%s on X %s" % (mm(yg0), mm(yg1), mm(P.REAR_AXLE_X)), 2, GEAR_EDGE),
        Callout((mx28, P.SPUR_Y0 + 4), "03a/03b 14T PINION Ø%s" % mm(2 * D["pinion_tip"]),
                "X %s / %s (CD %s / %s)" % (mm(mx28), mm(mx31), mm(P.CENTER_DIST), mm(P.CENTER_DIST_HT)), 1, GEAR_EDGE),
        Callout((mx28, 8.0), "A2212 @28 / RS2205 @31",
                "RS2205 Ø%s×%s + %s M5 → Y %s" % (mm(P.RS2205_OD), mm(P.RS2205_BODY_H), mm(P.RS2205_SHAFT_L), mm(P.rs2205_shaft_tip_y())), 0, STEEL_EDGE),
        Callout((-40.0, D["kamm_b"][1][1] - 1.0), "11 HATCH + 11b KAMM COVER",
                "X %s..%s · split X %s" % (mm(D["kamm_b"][0][0]), mm(D["hatch_b"][1][0]), mm(P.CANOPY_SPLIT_X)), 2, SHELL_EDGE),
        Callout(((az[0] + az[3]) / 2 + 6, az[4] - 1.0), "433 MHz ANTENNA ZONE",
                "X %s..%s · Y %s..%s" % (mm(az[0]), mm(az[3]), mm(az[1]), mm(az[4])), 1, ANT),
        Callout((P.FRONT_AXLE_X, P.KINGPIN_Y), "06/07 KNUCKLES",
                "kingpin (%s, ±%s)" % (mm(P.FRONT_AXLE_X), mm(P.KINGPIN_Y)), 2, PRINT_EDGE),
        Callout((P.FRONT_AXLE_X + 14, P.TRACK_HALF + 6), "09 FRONT WHEELS",
                "Y ±%s..%s · track %s" % (mm(P.TRACK_HALF - P.WHEEL_W / 2), mm(P.TRACK_HALF + P.WHEEL_W / 2), mm(2 * P.TRACK_HALF)), 1, INK),
        Callout((eye[0] - 4, eye[1]), "HC-SR04 + 2×Ø16 CANS",
                "%s×%s PCB · eyes ±%s" % (mm(P.HCSR04_PCB[0]), mm(P.HCSR04_PCB[1]), mm(P.EYE_Y)), 0, PCB_EDGE),
        Callout((158.0, 50.0), "10 NOSE + SPLITTER",
                "X %s..%s · ±%s" % (mm(D["nose_b"][0][0]), mm(D["nose_b"][1][0]), mm(D["nose_b"][1][1])), 2, SHELL_EDGE),
        Callout(((P.CAM_MOUNT_X + P.CAM_LENS_FRONT_X) / 2, P.CAM_HEAD / 2), "FPV HEAD + FPC RIBBON",
                "X %s→%s..%s" % (mm(cb[3]), mm(P.CAM_MOUNT_X), mm(P.CAM_LENS_FRONT_X)), 1, CAM_EDGE),
    ]
    bot = [
        Callout((-150.0, -P.CH_HALF_W + 2), "01b CHASSIS REAR",
                "X %s..%s · Y ±%s" % (mm(P.CH_REAR), mm(P.LAP), mm(P.CH_HALF_W)), 2, CHASSIS_EDGE),
        Callout((P.FLAP_LE_X - 18, -32.5), "15 FLAP BRACKET",
                "X %s..%s" % (mm(D["bracket_b"][0][0]), mm(D["bracket_b"][1][0])), 1, PRINT_EDGE),
        Callout(((sg[0] + sg[3]) / 2, (sg[1] + sg[4]) / 2), "SG90 FLAP SERVO",
                "%s×%s · X %s..%s" % (mm(sg[3] - sg[0]), mm(sg[4] - sg[1]), mm(sg[0]), mm(sg[3])), 0, ESC_EDGE),
        Callout((P.REAR_AXLE_X - 6, -D["axle_b"][1][1] + 6), "05b HEX AXLE",
                "%s long · Y ±%s" % (mm(D["axle_b"][1][1] - D["axle_b"][0][1]), mm(D["axle_b"][1][1])), 2, STEEL_EDGE),
        Callout((P.REAR_AXLE_X + 20, -P.RAIL_Y0 + 4), "02 MOTOR/AXLE BULKHEAD",
                "X %s..%s · Y ±%s" % (mm(D["mount_b"][0][0]), mm(D["mount_b"][1][0]), mm(D["mount_b"][1][1])), 1, PRINT_EDGE),
        Callout((-60.0, -64.0), "12 SIDE PODS",
                "X %s..%s · width %s" % (mm(P.POD_X0), mm(P.POD_X1), mm(2 * D["pod_half"])), 2, SHELL_EDGE),
        Callout((6.0, -D["cells"]["hw"]), "3S 18650 + HW-288 BMS",
                "%s×%s×%s · X %s..%s" % (mm(CELL_L), mm(2 * D["cells"]["hw"]), mm(D["cells"]["z1"] - D["cells"]["z0"]), mm(D["cells"]["x0"]), mm(D["cells"]["x1"])), 0, TEAL),
        Callout(((lo[0] + lo[3]) / 2, (lo[1] + lo[4]) / 2), "3.3V LDO (ALLOC.)",
                "%s×%s · X %s..%s" % (mm(lo[3] - lo[0]), mm(lo[4] - lo[1]), mm(lo[0]), mm(lo[3])), 1, PWR_EDGE),
        Callout((P.LAP, -P.CH_HALF_W + 2), "01a CHASSIS FRONT",
                "X %s..%s · Z %s..%s" % (mm(-P.LAP), mm(P.CH_FRONT), mm(P.CH_Z0), mm(P.CH_TOP)), 2, CHASSIS_EDGE),
        Callout(((sb[0] + sb[3]) / 2, sb[1] + 3), "MG90S STEERING SERVO",
                "%s×%s · shaft (%s, %s)" % (mm(P.SERVO_BODY[1]), mm(P.SERVO_BODY[0]), mm(P.SERVO_SHAFT[0]), mm(P.SERVO_SHAFT[1])), 1, ESC_EDGE),
        Callout((P.SWITCH_X0 + P.SWITCH_L / 2, (P.SWITCH_Y[0] + P.SWITCH_Y[1]) / 2), "V-156-1C25 BUMPER",
                "%s×%s×%s · X %s..%s" % (mm(P.SWITCH_L), mm(P.SWITCH_W), mm(P.SWITCH_H), mm(P.SWITCH_X0), mm(P.SWITCH_X0 + P.SWITCH_L)), 0, INK),
        Callout((P.FRONT_AXLE_X - P.STEER_ARM, -P.tie_rod_end_y()), "08 TIE ROD + HORN",
                "X %s · %s × %s" % (mm(P.FRONT_AXLE_X - P.STEER_ARM), mm(D["tierod_b"][1][0] - D["tierod_b"][0][0]), mm(D["tierod_b"][1][1] - D["tierod_b"][0][1])), 2, PRINT_EDGE),
        Callout((rx, ry), "FLEX-LIP + ROLLER",
                "roller → skin %s mm" % mm(D["roller_clr"]), 1, INK),
    ]
    for name, ov in flags:
        anchor = ((ov[0] + ov[2]) / 2 if ov[2] - ov[0] < 12 else ov[0] + 1.5, (ov[1] + ov[3]) / 2)
        detail = "%s × %s mm overlap" % (mm(ov[2] - ov[0]), mm(ov[3] - ov[1]))
        if anchor[1] > 0:
            top.append(Callout(anchor, "CONFLICT 18650 ↔ %s" % name.upper(), detail, 2, RED, warn=True))
        else:
            bot.append(Callout(anchor, "CONFLICT 18650 ↔ %s" % name.upper(), detail, 2, RED, warn=True))
    for c in top + bot:
        c.anchor = V.pt(*c.anchor)
    # rows: 0 = nearest the car
    car_top, car_bot = V.y(D["ymax_wheel"]), V.y(-D["ymax_wheel"])
    band_top = {0: car_top - 8 - 36, 1: car_top - 8 - 36 - 42, 2: car_top - 8 - 36 - 84}
    band_bot = {0: car_bot + 8, 1: car_bot + 8 + 42, 2: car_bot + 8 + 84}
    xl = (24.0, 1632.0)
    place_callouts(top, band_top, +1, xl)
    place_callouts(bot, band_bot, -1, xl)
    draw_callouts(top + bot)

    # --- dimension chains ---
    yb = band_bot[2] + 36 + 26
    hdim(V.x(P.REAR_AXLE_X), V.x(P.FRONT_AXLE_X), yb, "WHEELBASE %s mm  (X %s .. %s)" % (
        mm(P.FRONT_AXLE_X - P.REAR_AXLE_X), mm(P.REAR_AXLE_X), mm(P.FRONT_AXLE_X)), ext=car_bot + 2)
    hdim(V.x(xmin), V.x(xmax), yb + 30, "OVERALL LENGTH %s mm  (X %s .. %s)" % (mm(xmax - xmin), mm(xmin), mm(xmax)),
         ext={V.x(xmin): V.y(-D["diff_b"][1][1]), V.x(xmax): V.y(0)})
    # left: track + wheel width
    xa = V.x(xmin) - 24
    vdim(xa - 34, V.y(D["ymax_wheel"]), V.y(-D["ymax_wheel"]), "BODY + WHEELS %s" % mm(2 * D["ymax_wheel"]))
    vdim(xa, V.y(P.TRACK_HALF), V.y(-P.TRACK_HALF), "TRACK %s" % mm(2 * P.TRACK_HALF))
    for yy in (P.TRACK_HALF, -P.TRACK_HALF):
        line([(xa - 4, V.y(yy)), (V.x(P.REAR_AXLE_X), V.y(yy))], (90, 104, 128), 0.6)
    for yy in (D["ymax_wheel"], -D["ymax_wheel"]):
        line([(xa - 38, V.y(yy)), (V.x(P.REAR_AXLE_X - P.WHEEL_OD / 2), V.y(yy))], (90, 104, 128), 0.6)
    # right: deck, chassis, splitter, pods
    xr = V.x(xmax) + 22
    chains = [(P.RAIL_Y0, "CLEAR DECK %s" % mm(2 * P.RAIL_Y0)), (P.CH_HALF_W, "CHASSIS %s" % mm(2 * P.CH_HALF_W)),
              (D["nose_b"][1][1], "SPLITTER %s" % mm(2 * D["nose_b"][1][1])), (D["pod_half"], "SIDE PODS %s" % mm(2 * D["pod_half"]))]
    for i, (hy, lab) in enumerate(chains):
        x = xr + 16 + i * 40
        vdim(x, V.y(hy), V.y(-hy), lab, side=+1)
        for yy in (hy, -hy):
            line([(V.x(xmax) - 30 if i == 2 else V.x(xmax) + 2, V.y(yy)), (x + 4, V.y(yy))], (90, 104, 128), 0.6)
    D["plan_view"] = V
    return V


# ============================================================================
# 2. side elevation
# ============================================================================
def side_view(D, top_y):
    xmin, xmax = D["xmin"], D["xmax"]
    zt = 66.0
    V = View(xmin, top_y + zt * SC, "xz")
    clip = (V.x(xmin) - 8, V.y(zt), V.x(xmax) + 60, V.y(-2.0))
    grid(V, xmin, xmax + 16, -2.0, zt, clip)
    asm = D["asm"]
    m = V.m3

    # ground datum + tyre contact line
    gy = V.y(0.0)
    line([(V.x(xmin) - 10, gy), (clip[2], gy)], (200, 210, 226), 1.6)
    dashed((V.x(xmin) - 10, V.y(D["tyre_b"][0][2])), (clip[2], V.y(D["tyre_b"][0][2])), (120, 130, 150), 0.8, (5, 4))

    # tyres + wheels
    for X in (P.FRONT_AXLE_X, P.REAR_AXLE_X):
        cx, cy = V.pt(X, P.AXLE_Z)
        circle(cx, cy, (P.WHEEL_OD / 2 + 1.6) * SC, fill=TYRE, outline=TYRE_EDGE, width=1.2)
        circle(cx, cy, P.WHEEL_OD / 2 * SC, outline=RIM, width=1.0)
        circle(cx, cy, 2.0 * SC, outline=INK, width=1.0)

    # chassis + keels (meshes)
    for lab in ("chassis rear", "chassis front"):
        paint_mask(mesh_mask(asm[lab][0], m), CHASSIS, 90, edge=CHASSIS_EDGE, edge_w=2)
    # shells
    for lab in ("diffuser", "side pods", "kamm tail cover", "canopy hatch", "nose"):
        paint_mask(mesh_mask(asm[lab][0], m), SHELL, 22, edge=SHELL_EDGE, edge_w=3, dashed_edge=True)
    paint_mask(mesh_mask(asm["kamm flap"][0], m), SHELL, 70, edge=SHELL_EDGE, edge_w=2)
    paint_mask(mesh_mask(D["flap18"], m), CONE, 40, edge=CONE, edge_w=2, dashed_edge=True)
    # printed mechanics
    for lab in ("rear motor/axle mount", "knuckles", "tie rod + horn", "flap bracket"):
        paint_mask(mesh_mask(asm[lab][0], m), PRINT, 95, edge=PRINT_EDGE, edge_w=2)
    paint_mask(mesh_mask(asm["bushings"][0], m), STEEL, 120, edge=STEEL_EDGE, edge_w=2)

    # centre-line curves from parts.py: outer roof, inner roof, cowl line, nose top, keel, deck
    xs = P.stations(P.CANOPY_X0, P.CANOPY_X1, 1.0)
    line([V.pt(x, P.CANOPY_TOP(x)) for x in xs], (150, 214, 255), 1.6)
    line([V.pt(x, P.canopy_inner_z(x, 0.0)) for x in xs], (110, 170, 220), 0.9)
    dashed_path([V.pt(x, P.CANOPY_Z0(x)) for x in xs], (110, 170, 220), 0.9, (6, 4))
    xn = P.stations(P.NOSE_X0, P.NOSE_X1, 0.5)
    line([V.pt(x, P.NOSE_TOP(x)) for x in xn], (150, 214, 255), 1.6)
    k = math.tan(math.radians(P.DIFFUSER_ANGLE))
    line([V.pt(P.DIFFUSER_X[0], P.CH_Z0), V.pt(P.DIFFUSER_X[1], P.CH_Z0 + (P.DIFFUSER_X[0] - P.DIFFUSER_X[1]) * k)],
         (255, 200, 120), 1.6)

    # gears (tip circles) + motor at 28 / 31
    for n, dash in ((P.SPUR_TEETH, False), (P.SPUR_TEETH_HT, True)):
        cx, cy = V.pt(P.REAR_AXLE_X, P.AXLE_Z)
        r = D["spur_tip"][n] * SC
        if dash:
            pts = [(cx + r * math.cos(a / 90.0 * math.pi), cy + r * math.sin(a / 90.0 * math.pi)) for a in range(181)]
            dashed_path(pts, GEAR_EDGE, 1.1, (5, 4))
        else:
            circle(cx, cy, r, outline=GEAR_EDGE, width=1.4)
    for cd, a in ((P.CENTER_DIST, True), (P.CENTER_DIST_HT, False)):
        mx, mz = P.motor_center(cd)
        cx, cy = V.pt(mx, mz)
        if a:
            circle(cx, cy, 14.0 * SC, outline=(235, 240, 250), width=1.4)
            circle(cx, cy, D["pinion_tip"] * SC, outline=GEAR_EDGE, width=1.0)
        else:                                          # RS2205 Ø28 bell (upper half, dashed)
            rr2 = P.RS2205_OD / 2.0 * SC
            pts = [(cx + rr2 * math.cos(t / 90.0 * math.pi), cy + rr2 * math.sin(t / 90.0 * math.pi)) for t in range(181)]
            dashed_path(pts, (200, 206, 220), 0.9, (4, 3))
    circle(*V.pt(P.REAR_AXLE_X, P.AXLE_Z), P.AXLE_D / 2 * SC, outline=STEEL_EDGE, width=1.0)

    # power bay boxes
    lb = lipo_box()
    alpha_rect(*V.rect(lb[0], lb[2], lb[3], lb[5]), LIPO, 30, outline=LIPO, width=1.5, dash=(9, 5))
    c = D["cells"]
    pr = V.rect(c["x0"], c["z0"], c["x1"], c["z1"])
    dashed_poly([(pr[0], pr[1]), (pr[2], pr[1]), (pr[2], pr[3]), (pr[0], pr[3])], TEAL, 1.6, (10, 5))
    yy = V.y(c["z0"] + CELL_D)
    dashed((pr[0], yy), (pr[2], yy), TEAL, 0.8, (3, 4))
    e = esc_box()
    alpha_rect(*V.rect(e[0], e[2], e[3], e[5]), ESC_C, 150, outline=ESC_EDGE, width=1.2)
    u = ubec_box()
    alpha_rect(*V.rect(u[0], u[2], u[3], u[5]), PWR, 110, outline=PWR_EDGE, width=1.0)
    lo = ldo_box()
    alpha_rect(*V.rect(lo[0], lo[2], lo[3], lo[5]), PWR, 120, outline=PWR_EDGE, width=1.0, dash=(5, 3))
    # electronics envelope (Nano + Ra-02 25 mm above the deck)
    nb, rb = nano_box(), ra02_box()
    ex0, ex1 = min(nb[0], rb[0]), max(nb[3], rb[3])
    dashed_poly([V.pt(ex0, P.CH_TOP), V.pt(ex1, P.CH_TOP), V.pt(ex1, P.ELECTRONICS_TOP), V.pt(ex0, P.ELECTRONICS_TOP)],
                PCB_EDGE, 1.0, (4, 4))
    for b in (nb, rb):
        alpha_rect(*V.rect(b[0], b[2], b[3], b[5]), PCB, 230, outline=PCB_EDGE, width=1.0)
        for xx in (b[0] + 2.0, b[3] - 2.0):
            line([V.pt(xx, P.CH_TOP), V.pt(xx, b[2])], (170, 220, 190), 1.0)
    az = antenna_zone()
    alpha_rect(*V.rect(az[0], az[2], az[3], az[5]), ANT, 20, outline=ANT, width=0.8, dash=(3, 3))
    cb = P.CAM_BOARD
    alpha_rect(*V.rect(cb[0], cb[2], cb[3], cb[5]), CAM, 150, outline=CAM_EDGE, width=1.2)
    sb = servo_box()
    alpha_rect(*V.rect(sb[0], sb[2], sb[3], sb[5]), ESC_C, 170, outline=ESC_EDGE, width=1.2)
    sg = P.SG90_BODY
    alpha_rect(*V.rect(sg[0], sg[2], sg[3], sg[5]), ESC_C, 170, outline=ESC_EDGE, width=1.2)
    # FPC ribbon: board front-top edge -> head back face (lower edge)
    fpc = [V.pt(cb[3], cb[5]), V.pt(cb[3] + 6.0, cb[5] + 2.0), V.pt(P.CAM_MOUNT_X - 3.0, P.CAM_LENS_Z - P.CAM_HEAD / 2 - 1.5),
           V.pt(P.CAM_MOUNT_X, P.CAM_LENS_Z - P.CAM_HEAD / 2 + 1.0)]
    line(fpc, (255, 214, 120), 2.0)
    # camera head + lens
    hh = P.CAM_HEAD / 2
    alpha_rect(*V.rect(P.CAM_MOUNT_X, P.CAM_LENS_Z - hh, P.CAM_HEAD_FRONT_X, P.CAM_LENS_Z + hh), CAM, 240, outline=CAM_EDGE, width=1.0)
    alpha_rect(*V.rect(P.CAM_HEAD_FRONT_X, P.CAM_LENS_Z - P.CAM_LENS_R, P.CAM_LENS_FRONT_X, P.CAM_LENS_Z + P.CAM_LENS_R),
               (40, 40, 48), 255, outline=CAM_EDGE, width=1.0)
    # view cone: upper flare 11 deg from r0, lower window -6 deg, axis, measured sight line over the cowl
    lx, lz = P.CAM_LENS_FRONT_X, P.CAM_LENS_Z
    xe = xmax + 52.0
    up = math.tan(math.radians(P.CAM_VIEW_HALF_ANGLE))
    cone = [V.pt(lx, lz), V.pt(lx, lz + P.CAM_VIEW_R0), V.pt(xe, lz + P.CAM_VIEW_R0 + (xe - lx) * up), V.pt(xe, lz)]
    alpha_poly(cone, CONE, 40)
    line([V.pt(lx, lz + P.CAM_VIEW_R0), V.pt(xe, lz + P.CAM_VIEW_R0 + (xe - lx) * up)], CONE, 1.1)
    dashed(V.pt(lx, lz), V.pt(xe, lz), CONE, 0.9, (10, 3))
    dn = math.tan(math.radians(P.CAM_DOWN_DEG))
    dashed(V.pt(lx, lz), V.pt(xe, lz - (xe - lx) * dn), (255, 160, 80), 0.9, (4, 3))
    gx, gz = D["graze"]
    s = (gz - lz) / (gx - lx)
    line([V.pt(lx, lz), V.pt(xe, lz + (xe - lx) * s)], GREEN, 1.4)
    arrowhead(V.pt(xe, lz + (xe - lx) * s), V.pt(lx, lz), GREEN, 8)
    dot(*V.pt(gx, gz), 3.0, GREEN)
    # HC-SR04: PCB + cans (meshes) + tilted sensor axis
    paint_mask(mesh_mask(P.hcsr04_board(), m), PCB, 220, edge=PCB_EDGE, edge_w=2)
    paint_mask(mesh_mask(P.hcsr04_cans(), m), STEEL, 200, edge=STEEL_EDGE, edge_w=2)
    pc, dv, _e1, _e2 = D["eye"]
    a0 = V.pt(pc[0] - 12 * dv[0], pc[2] - 12 * dv[2])
    a1 = V.pt(pc[0] + 30 * dv[0], pc[2] + 30 * dv[2])
    line([a0, a1], PCB_EDGE, 1.2)
    arrowhead(a1, a0, PCB_EDGE, 7)
    paint_mask(mesh_mask(P.switch_v156(), m), (60, 64, 76), 235, edge=(190, 196, 210), edge_w=2)

    # --- callouts ---
    rpz, rpx = D["roof_peak"]
    pk = D["pack"]
    r02, p02 = D["roof_02"]
    mx28, mz28 = P.motor_center(P.CENTER_DIST)
    mx31, mz31 = P.motor_center(P.CENTER_DIST_HT)
    top = [
        Callout((-150.0, P.CANOPY_TOP(-150.0) - 2.0), "14 KAMM FLAP 0° / +%s°" % mm(P.FLAP_MAX_DEG),
                "TE %s · gap %s" % (D["flap_lift"], D["flap_gap"]), 1, CONE),
        Callout((p02[0], p02[2]), "11b ROOF ↔ 02 TOWER",
                "%s mm (closest part)" % mm(r02), 0, PRINT_EDGE),
        Callout((mx28 + 6, mz28 + 12), "A2212 @ CD 28 / RS2205 @ 31",
                "ctr Z %s / %s" % (mm(mz28), mm(mz31)), 2, STEEL_EDGE),
        Callout((-20.0, c["z1"]), "18650+BMS / LiPo Z %s..%s" % (mm(c["z0"]), mm(c["z1"])),
                "roof +%s (18650) / +%s (LiPo)" % (mm(D["roof_18650"]), mm(pk["battery_roof"])), 1, TEAL),
        Callout((rpx, rpz), "ROOF PEAK Z %.1f" % rpz,
                "teardrop 11 at X %s" % mm(rpx), 2, (150, 214, 255)),
        Callout((ex0 + 6, P.ELECTRONICS_TOP), "NANO + Ra-02 Z %s..%s" % (mm(P.CH_TOP), mm(nb[5])),
                "25 mm env. → roof +%s" % mm(pk["elec_roof"]), 0, PCB_EDGE),
        Callout(((cb[0] + cb[3]) / 2, cb[5]), "ESP32-CAM Z %s..%s" % (mm(cb[2]), mm(cb[5])),
                "roof +%s" % mm(D["roof_cam"]), 1, CAM_EDGE),
        Callout((P.CAM_MOUNT_X + 2, lz + hh), "OV2640 / OV7670 LENS Z %s" % mm(lz),
                "cradle +%s over horn" % mm(pk["cradle_z"][0] - D["horn_b"][1][2]), 2, CAM_EDGE),
        Callout((P.CANOPY_X1 + 12, lz + P.CAM_VIEW_R0 + (P.CANOPY_X1 + 12 - lx) * up), "11° UPPER VIEW CONE",
                "−6° window · 0 obstruction", 0, CONE),
        Callout((pc[0], pc[2] + 9), "HC-SR04 Z %s · +%s°" % (mm(P.EYE_Z), mm(P.EYE_TILT)),
                "PCB low edge +%s" % mm(D["hc_floor"]), 1, PCB_EDGE),
        Callout((min(xe - 4, D["xmax"] + 30), lz + (min(xe - 4, D["xmax"] + 30) - lx) * s), "LOOK-DOWN %s° OVER COWL" % mm(pk["cam_dep"]),
                "road %s mm ahead (X %s)" % (mm(pk["cam_road"], 0), mm(D["road_x"], 0)), 2, GREEN),
    ]
    bot = [
        Callout((P.DIFFUSER_X[1] + 8, P.CH_Z0 + 8 * k + 1), "13 DIFFUSER %s°" % mm(D["diff_angle"]),
                "exit roof Z %s" % mm(P.CH_Z0 + (P.DIFFUSER_X[0] - P.DIFFUSER_X[1]) * k), 1, (255, 200, 120)),
        Callout(((sg[0] + sg[3]) / 2, sg[2]), "SG90 Z %s..%s" % (mm(sg[2]), mm(sg[5])),
                "roof +%s" % mm(D["roof_sg90"]), 0, ESC_EDGE),
        Callout((P.REAR_AXLE_X - 4, P.AXLE_Z - D["spur_tip"][P.SPUR_TEETH_HT]), "SPUR GROUND CLR",
                "42T %s · 48T %s mm" % (mm(D["spur_clr"][P.SPUR_TEETH]), mm(D["spur_clr"][P.SPUR_TEETH_HT])), 2, GEAR_EDGE),
        Callout((P.REAR_AXLE_X + 22, D["tyre_b"][0][2]), "TYRE BAND +1.6",
                "Ø%s tyre · contact Z %s" % (mm(P.WHEEL_OD + 3.2), mm(D["tyre_b"][0][2])), 0, INK),
        Callout((-60.0, P.KEEL_Z), "VENTURI KEELS Z %s" % mm(P.KEEL_Z),
                "tunnel roof Z %s" % mm(P.CH_Z0), 1, CHASSIS_EDGE),
        Callout((-32.0, (e[2] + e[5]) / 2), "ESC Z %s..%s" % (mm(e[2]), mm(e[5])),
                "roof +%s" % mm(D["roof_esc"]), 2, ESC_EDGE),
        Callout((20.0, P.CH_Z0), "DECK Z %s..%s" % (mm(P.CH_Z0), mm(P.CH_TOP)),
                "01a/01b, %s thick" % mm(P.CH_T), 0, CHASSIS_EDGE),
        Callout(((sb[0] + sb[3]) / 2, sb[2] + 6), "MG90S Z %s..%s" % (mm(sb[2]), mm(sb[5])),
                "tie rod Z %s..%s" % (mm(P.TIE_ROD_Z), mm(P.TIE_ROD_Z + 3)), 1, ESC_EDGE),
        Callout((P.SWITCH_X0 + 6, P.SWITCH_Z0), "V-156 Z %s..%s" % (mm(P.SWITCH_Z0), mm(P.SWITCH_Z0 + P.SWITCH_W)),
                "flex-lip at splitter", 2, INK),
        Callout((P.FRONT_AXLE_X + 22, P.AXLE_Z - 4), "FRONT Ø%s TYRE" % mm(P.WHEEL_OD),
                "skirt flank +%s" % mm(D["ftyre_skirt"]), 0, INK),
    ]
    for cc in top + bot:
        cc.anchor = V.pt(*cc.anchor)
    band_top = {0: V.y(zt) - 8 - 36, 1: V.y(zt) - 8 - 36 - 42, 2: V.y(zt) - 8 - 36 - 84}
    band_bot = {0: V.y(D["tyre_b"][0][2]) + 8, 1: V.y(D["tyre_b"][0][2]) + 8 + 42, 2: V.y(D["tyre_b"][0][2]) + 8 + 84}
    xl = (24.0, 1632.0)
    place_callouts(top, band_top, +1, xl)
    place_callouts(bot, band_bot, -1, xl)
    draw_callouts(top + bot)

    # Z ruler (left)
    rx = V.x(xmin) - 30
    line([(rx, V.y(0)), (rx, V.y(rpz))], DIM, 1.0)
    ticks = [(0.0, "0 datum"), (P.KEEL_Z, "%s keel" % mm(P.KEEL_Z)), (P.CH_Z0, "%s deck" % mm(P.CH_Z0)),
             (P.CH_TOP, "%s top" % mm(P.CH_TOP)), (P.ELECTRONICS_TOP, "%s bay" % mm(P.ELECTRONICS_TOP)),
             (P.CAM_LENS_Z, "%s lens" % mm(P.CAM_LENS_Z)), (rpz, "%s roof" % mm(rpz))]
    ys = []
    for z, _lab in ticks:
        yv = V.y(z)
        ys.append(yv)
    # spread labels (min 13 px), keep order
    lab_y = list(ys)
    for i in range(1, len(lab_y)):
        if lab_y[i - 1] - lab_y[i] < 13:
            lab_y[i] = lab_y[i - 1] - 13
    for (z, lab), yv, ly in zip(ticks, ys, lab_y):
        line([(rx - 4, yv), (rx + 4, yv)], DIM, 1.0)
        if abs(ly - yv) > 0.5:
            line([(rx - 4, yv), (rx - 10, ly)], (120, 134, 156), 0.7)
        text(rx - 12, ly, lab, 10.5, INK_SOFT, "mono", anchor="rm")
        line([(rx + 4, yv), (V.x(xmin), yv)], (70, 84, 106), 0.5)
    text(rx, V.y(rpz) - 10, "Z (mm)", 10.5, INK_DIM, "bold", anchor="ms")
    D["side_view"] = V
    return V


# ============================================================================
# 3. table
# ============================================================================
def table_rows(D):
    pk = D["pack"]
    c = D["cells"]
    e, u, lo, nb, rb, sb, cb = esc_box(), ubec_box(), ldo_box(), nano_box(), ra02_box(), servo_box(), P.CAM_BOARD
    lb = lipo_box()
    sg = P.SG90_BODY
    eye = D["eye"][0]
    mx28, mz28 = P.motor_center(P.CENTER_DIST)
    mx31, mz31 = P.motor_center(P.CENTER_DIST_HT)
    az = antenna_zone()
    mb, kb, tb, bb, ab, nbb, db = D["mount_b"], D["knuckle_b"], D["tierod_b"], D["bracket_b"], D["axle_b"], D["nose_b"], D["diff_b"]
    flags = dict(D["flags"])

    def sz(*v):
        return " × ".join(mm(x) for x in v)

    def bsz(b):
        return sz(b[1][0] - b[0][0], b[1][1] - b[0][1], b[1][2] - b[0][2])

    def ov_txt(name):
        ov = flags.get(name)
        return ("18650 OVERLAP %s×%s" % (mm(ov[2] - ov[0]), mm(ov[3] - ov[1]))) if ov else None

    R = []
    R.append(("FRONT / NOSE  X %s..%s" % (mm(P.FRONT_AXLE_X), mm(D["xmax"])),))
    R.append(("10 Nose + splitter", bsz(nbb), "X %s..%s, Y ±%s, Z %s..%s" % (mm(nbb[0][0]), mm(nbb[1][0]), mm(nbb[1][1]), mm(nbb[0][2]), mm(nbb[1][2])),
              "shut line %s to 11; tip Z %s" % (mm(P.NOSE_SHUT, 2), mm(P.NOSE_TOP(P.NOSE_X1)))))
    R.append(("HC-SR04 + 2×Ø16 cans", sz(*P.HCSR04_PCB), "eyes (%s, ±%s, %s), +%s°" % (mm(eye[0]), mm(P.EYE_Y), mm(P.EYE_Z), mm(P.EYE_TILT)),
              "PCB low edge +%s · straight pins Z %s vs roof %s: BEND −X" % (
                  mm(D["hc_floor"]), mm(D["hc_pin"][0][2], 2), mm(D["hc_pin"][1]))))
    R.append(("V-156-1C25 bumper", sz(P.SWITCH_L, P.SWITCH_H, P.SWITCH_W), "X %s..%s, Y %s..%s, Z %s" % (
        mm(P.SWITCH_X0), mm(P.SWITCH_X0 + P.SWITCH_L), mm(P.SWITCH_Y[0]), mm(P.SWITCH_Y[1]), mm(P.SWITCH_Z0)),
              "roller → inner skin %s" % mm(D["roller_clr"])))
    R.append(("06/07 knuckles", bsz(kb), "kingpins (%s, ±%s, %s)" % (mm(P.FRONT_AXLE_X), mm(P.KINGPIN_Y), mm(P.CH_TOP)),
              "Ackermann arm %s°" % mm(P.ACKERMANN_DEG)))
    R.append(("09 front wheels + tyres", "Ø%s × %s (+1.6)" % (mm(P.WHEEL_OD), mm(P.WHEEL_W)), "(%s, ±%s, %s)" % (mm(P.FRONT_AXLE_X), mm(P.TRACK_HALF), mm(P.AXLE_Z)),
              "tyre → skirt flank %s" % mm(D["ftyre_skirt"])))
    R.append(("ELECTRONICS & STEERING  X %s..%s" % (mm(P.BATTERY_BAY[1]), mm(P.FRONT_AXLE_X)),))
    R.append(("MG90S steering servo", sz(P.SERVO_BODY[1], P.SERVO_BODY[0], sb[5] - sb[2]), "shaft (%s, %s), Z %s..%s" % (
        mm(P.SERVO_SHAFT[0]), mm(P.SERVO_SHAFT[1]), mm(sb[2]), mm(sb[5])), "Nano %s · cradle +%s" % (
        mm(gap1d(nb[0], nb[3], sb[0], sb[3])), mm(pk["cradle_z"][0] - D["horn_b"][1][2]))))
    R.append(("08 tie rod + horn", bsz(tb), "X %s, Z %s..%s" % (mm(P.FRONT_AXLE_X - P.STEER_ARM), mm(P.TIE_ROD_Z), mm(P.TIE_ROD_Z + 3)),
              "under skirt arch Z %s: %s" % (mm(P.SKIRT_ARCH[2]), mm(P.SKIRT_ARCH[2] - P.TIE_ROD_Z - 3))))
    nano_clr = "snap cradle · LiPo bay %s · roof +%s" % (mm(gap1d(nb[1], nb[4], lb[1], lb[4])), mm(pk["elec_roof"]))
    if ov_txt("Nano"):
        nano_clr = ov_txt("Nano") + " · roof +%s" % mm(pk["elec_roof"])
    R.append(("Arduino Nano", sz(nb[3] - nb[0], nb[4] - nb[1], nb[5] - nb[2]), "(%s, %s), Z %s..%s" % (mm(P.NANO_C[0]), mm(P.NANO_C[1]), mm(nb[2]), mm(nb[5])),
              nano_clr))
    R.append(("LoRa Ra-02 breakout (433 MHz)", sz(rb[3] - rb[0], rb[4] - rb[1], rb[5] - rb[2]), "(%s, %s), Z %s..%s" % (mm(P.RA02_C[0]), mm(P.RA02_C[1]), mm(rb[2]), mm(rb[5])),
              "snap cradle + IPEX notch · LiPo bay %s · CAM +%s" % (mm(gap1d(rb[0], rb[3], lb[0], lb[3])), mm(cb[2] - rb[5]))))
    R.append(("433 MHz antenna zone", "alloc. %s" % sz(az[3] - az[0], az[4] - az[1], az[5] - az[2]), "X %s..%s, Y %s..%s" % (mm(az[0]), mm(az[3]), mm(az[1]), mm(az[4])),
              "no metal / power leads inside"))
    R.append(("ESP32-CAM (Stage 2)", sz(cb[3] - cb[0], cb[4] - cb[1], cb[5] - cb[2]), "X %s..%s, Y ±%s, Z %s..%s" % (mm(cb[0]), mm(cb[3]), mm(cb[4]), mm(cb[2]), mm(cb[5])),
              "roof +%s · LiPo bay %s" % (mm(D["roof_cam"]), mm(gap1d(cb[0], cb[3], lb[0], lb[3])))))
    R.append(("FPV head + lens (FPC)", "%s × %s sq., lens Ø%s" % (mm(P.CAM_HEAD_FRONT_X - P.CAM_MOUNT_X), mm(P.CAM_HEAD), mm(2 * P.CAM_LENS_R)),
              "X %s..%s, Y 0, Z %s" % (mm(P.CAM_MOUNT_X), mm(P.CAM_LENS_FRONT_X), mm(P.CAM_LENS_Z)),
              "%s° over cowl → road %s" % (mm(pk["cam_dep"]), mm(pk["cam_road"], 0))))
    R.append(("CENTER POWER BAY  X %s..%s" % (mm(P.BATTERY_BAY[0]), mm(P.BATTERY_BAY[1])),))
    R.append(("3S LiPo bay", sz(lb[3] - lb[0], lb[4] - lb[1], lb[5] - lb[2]), "X %s..%s, Y ±%s, Z %s..%s" % (mm(lb[0]), mm(lb[3]), mm(lb[4]), mm(lb[2]), mm(lb[5])),
              "roof +%s · ESC %s · Ra-02 %s" % (mm(pk["battery_roof"]), mm(gap1d(lb[1], lb[4], e[1], e[4])), mm(gap1d(rb[0], rb[3], lb[0], lb[3])))))
    R.append(("3S 18650 + HW-288 BMS", sz(c["x1"] - c["x0"], 2 * c["hw"], c["z1"] - c["z0"]), "X %s..%s, Y ±%s, Z %s..%s" % (mm(c["x0"]), mm(c["x1"]), mm(c["hw"]), mm(c["z0"]), mm(c["z1"])),
              "roof +%s · CONFLICT: Nano, ESC" % mm(D["roof_18650"]) if D["flags"] else
              "saddle %s fit, H %s · roof +%s" % (mm(P.PACK_FIT), mm(P.SADDLE_H), mm(D["roof_18650"]))))
    R.append(("30A ESC (on edge)", sz(e[3] - e[0], e[5] - e[2], e[4] - e[1]), "X %s..%s, Y %s..%s, Z %s..%s" % (mm(e[0]), mm(e[3]), mm(e[1]), mm(e[4]), mm(e[2]), mm(e[5])),
              "U-ribs · rail %s · 18650 %s · roof +%s · 02 +%s%s" % (mm(P.RAIL_Y0 - e[4]), mm(gap1d(e[1], e[4], -c["hw"], c["hw"])), mm(D["roof_esc"]),
                                          mm(D["esc_02"]),
                                          (" · 18650 −%s" % mm(flags["ESC"][3] - flags["ESC"][1])) if "ESC" in flags else "")))
    R.append(("5V UBEC (on edge)", sz(u[3] - u[0], u[5] - u[2], u[4] - u[1]), "X %s..%s, Y %s..%s, Z %s..%s" % (mm(u[0]), mm(u[3]), mm(u[1]), mm(u[4]), mm(u[2]), mm(u[5])),
              "U-ribs · rail %s · 18650 %s · roof +%s · 02 +%s" % (mm(P.RAIL_Y0 + u[1]), mm(gap1d(u[1], u[4], -c["hw"], c["hw"])), mm(D["roof_ubec"]), mm(D["ubec_02"]))))
    R.append(("3.3V LDO (allocated)", "≤ %s" % sz(lo[3] - lo[0], lo[4] - lo[1], lo[5] - lo[2]), "X %s..%s, Y %s..%s" % (mm(lo[0]), mm(lo[3]), mm(lo[1]), mm(lo[4])),
              "UBEC %s · 18650 %s · Nano %s" % (mm(lo[0] - u[3]), mm(gap1d(lo[1], lo[4], -c["hw"], c["hw"])), mm(gap1d(lo[0], lo[3], nb[0], nb[3])))))
    R.append(("REAR DRIVETRAIN & TAIL  X %s..%s" % (mm(D["xmin"]), mm(P.BATTERY_BAY[0])),))
    R.append(("02 motor / axle bulkhead", bsz(mb), "X %s..%s, Y ±%s" % (mm(mb[0][0]), mm(mb[1][0]), mm(mb[1][1])),
              "roof +%s (closest of all)" % mm(D["roof_02"][0])))
    R.append(("A2212 motor @ CD 28", "Ø28 × 25 (+shaft)", "(%s, −13..12, %s)" % (mm(mx28), mm(mz28)),
              "axle %s · spur plane %s · roof +%s" % (mm(D["bell_axle"]), mm(D["bell_spur"]), mm(D["roof_motor"]))))
    tip, (t0, t1) = P.rs2205_shaft_tip_y(), P.rs2205_nut_trap_y()
    R.append(("RS2205 2300KV @ CD 31", "Ø%s × %s + %s M5" % (mm(P.RS2205_OD), mm(P.RS2205_BODY_H), mm(P.RS2205_SHAFT_L)),
              "(%s, %s..%s, %s)" % (mm(mx31), mm(P.MOTOR_PLATE_Y[1]), mm(P.MOTOR_PLATE_Y[1] + P.RS2205_BODY_H), mm(mz31)),
              "shaft tip Y %s in 03b nut trap %s..%s · spur plane %s · leads Y %s" % (
                  mm(tip), mm(t0), mm(t1), mm(P.SPUR_Y0 - P.MOTOR_PLATE_Y[1] - P.RS2205_BODY_H), mm(P.rs2205_lead_exit_y()))))
    R.append(("03a/03b 14T pinion", "Ø%s × %s" % (mm(2 * D["pinion_tip"]), mm(P.GEAR_WIDTH)), "Y %s..%s on motor axis" % (mm(P.SPUR_Y0), mm(P.SPUR_Y0 + P.GEAR_WIDTH)),
              "tip–root %s / %s (42T/48T)" % (mm(D["mesh_gap"][P.SPUR_TEETH], 2), mm(D["mesh_gap"][P.SPUR_TEETH_HT], 2))))
    R.append(("04 42T / 04b 48T spur", "Ø%s / Ø%s × %s" % (mm(2 * D["spur_tip"][P.SPUR_TEETH]), mm(2 * D["spur_tip"][P.SPUR_TEETH_HT]), mm(P.GEAR_WIDTH)),
              "(%s, %s..%s, %s)" % (mm(P.REAR_AXLE_X), mm(P.SPUR_Y0), mm(P.SPUR_Y0 + P.GEAR_WIDTH), mm(P.AXLE_Z)),
              "ground %s / %s" % (mm(D["spur_clr"][P.SPUR_TEETH]), mm(D["spur_clr"][P.SPUR_TEETH_HT]))))
    R.append(("05a 608 bushings ×2", sz(P.BUSHING_OD, P.BEARING_W) + " (ID %s)" % mm(P.BUSHING_ID), "Y ±%s..%s, Z %s" % (mm(P.UPRIGHT_Y + 3), mm(P.UPRIGHT_Y + 3 + P.BEARING_W), mm(P.AXLE_Z)),
              "%s diam. in %s pocket" % (mm(P.BEARING_OD - P.BUSHING_OD, 2), mm(P.BEARING_OD))))
    R.append(("05b hex axle", "Ø%s × %s" % (mm(P.AXLE_D), mm(ab[1][1] - ab[0][1])), "X %s, Y ±%s, Z %s" % (mm(P.REAR_AXLE_X), mm(ab[1][1]), mm(P.AXLE_Z)),
              "hex %s AF in %s socket" % (mm(P.AXLE_HEX_AF), mm(P.HEX_BORE_AF, 2))))
    R.append(("09 rear wheels + tyres", "Ø%s × %s (+1.6)" % (mm(P.WHEEL_OD), mm(P.WHEEL_W)), "(%s, ±%s, %s)" % (mm(P.REAR_AXLE_X), mm(P.TRACK_HALF), mm(P.AXLE_Z)),
              "Y %s..%s" % (mm(P.TRACK_HALF - P.WHEEL_W / 2), mm(P.TRACK_HALF + P.WHEEL_W / 2))))
    R.append(("SG90 flap servo", sz(sg[3] - sg[0], sg[4] - sg[1], sg[5] - sg[2]), "X %s..%s, Y %s..%s, Z %s..%s" % (mm(sg[0]), mm(sg[3]), mm(sg[1]), mm(sg[4]), mm(sg[2]), mm(sg[5])),
              "roof (11b/14) +%s" % mm(D["roof_sg90"])))
    R.append(("15 flap bracket", bsz(bb), "X %s..%s" % (mm(bb[0][0]), mm(bb[1][0])), "%d × M3, 2 clamp 13" % len(P.BRACKET_HOLES)))
    R.append(("14 active Kamm flap", sz(P.FLAP_LE_X - P.FLAP_TE_X, 2 * P.FLAP_HALF_W, P.FLAP_T), "X %s..%s, hinge (%s, %s)" % (mm(P.FLAP_TE_X), mm(P.FLAP_LE_X), mm(P.FLAP_PIVOT[0]), mm(P.FLAP_PIVOT[1])),
              "gap %s · TE %s" % (D["flap_gap"].replace(" mm", ""), D["flap_lift"])))
    R.append(("13 Venturi diffuser", bsz(db), "X %s..%s, Y ±%s" % (mm(db[0][0]), mm(db[1][0]), mm(db[1][1])),
              "%s° ramp · keels Z %s" % (mm(D["diff_angle"]), mm(P.KEEL_Z))))
    R.append(("STRUCTURE & SHELLS",))
    R.append(("01a + 01b chassis", sz(P.CH_FRONT - P.CH_REAR, 2 * P.CH_HALF_W, P.CH_T), "X %s..%s, lap X ±%s, Z %s..%s" % (mm(P.CH_REAR), mm(P.CH_FRONT), mm(P.LAP), mm(P.CH_Z0), mm(P.CH_TOP)),
              "rails Y ±%s..%s → deck %s" % (mm(P.RAIL_Y0), mm(P.RAIL_Y1), mm(2 * P.RAIL_Y0))))
    R.append(("11 hatch + 11b cover", "%s long, peak Z %s" % (mm(D["hatch_b"][1][0] - D["kamm_b"][0][0]), mm(D["roof_peak"][0])), "X %s..%s, split X %s" % (
        mm(D["kamm_b"][0][0]), mm(D["hatch_b"][1][0]), mm(P.CANOPY_SPLIT_X)), "min roof gap %s (02)" % mm(pk["roof_clear"])))
    R.append(("12 side pods", "%s wide" % mm(2 * D["pod_half"]), "X %s..%s" % (mm(P.POD_X0), mm(P.POD_X1)), "skirt Z %s seals tunnels" % mm(bbox(D["asm"]["side pods"][0])[0][2])))
    return R


def wrap(s, size, style, avail):
    """Greedy wrap at ', ' / ' · ' / ' ' boundaries so every line fits ``avail`` px."""
    if tsize(s, size, style)[0] <= avail:
        return [s]
    toks, cur = [], ""
    for ch in s:
        cur += ch
        if cur.endswith(", ") or cur.endswith(" · ") or (cur.endswith(" ") and len(cur) > 1):
            toks.append(cur)
            cur = ""
    if cur:
        toks.append(cur)
    lines, ln = [], ""
    for t in toks:
        if ln and tsize((ln + t).rstrip(), size, style)[0] > avail:
            lines.append(ln.rstrip())
            ln = t
        else:
            ln += t
    lines.append(ln.rstrip())
    for l in lines:
        assert tsize(l, size, style)[0] <= avail, "table cell too wide: %s" % l
    return lines


def draw_table(D, x0, y0, x1):
    rows = table_rows(D)
    cols = [("PART / MODULE", 0.0), ("SIZE L×W×H (mm)", 0.255), ("CAR COORDS X, Y, Z (mm)", 0.475), ("CLEARANCE / MARGIN (mm)", 0.735)]
    wdt = x1 - x0
    cx = [x0 + 8 + f * (wdt - 16) for _n, f in cols] + [x1 - 6]
    y = y0
    fill_rect(x0, y, x1, y + 24, (34, 48, 68), r=4)
    for (name, _f), xx in zip(cols, cx):
        text(xx + 2, y + 12, name, 11, (150, 210, 255), "bold", anchor="lm")
    y += 28
    alt = False
    for r in rows:
        if len(r) == 1:
            fill_rect(x0, y, x1, y + 20, (26, 36, 50), r=3)
            text(x0 + 10, y + 10, r[0], 11, (255, 206, 120), "bold", anchor="lm")
            y += 22
            continue
        alt = not alt
        cells = list(r[:4])
        warn = "OVERLAP" in cells[3] or "CONFLICT" in cells[3] or "18650 −" in cells[3]
        laid = []
        for i, (s, xx) in enumerate(zip(cells, cx)):
            sz = 12 if i == 0 else 11.5
            st = "semibold" if i == 0 else "mono"
            avail = cx[i + 1] - xx - 8
            laid.append((wrap(s, sz, st, avail), sz, st, xx, i))
        n = max(len(l[0]) for l in laid)
        h = 7 + 14 * n
        if alt:
            fill_rect(x0, y, x1, y + h, (24, 31, 42))
        for lines, sz, st, xx, i in laid:
            col = INK if i == 0 else (INK_SOFT if i < 3 else ((255, 140, 130) if warn else GREEN))
            for k, s in enumerate(lines):
                text(xx + 2, y + 3.5 + 7 + 14 * k, s, sz, col, st, anchor="lm")
        y += h + 1
    for xx in cx[1:-1]:
        line([(xx - 3, y0 + 2), (xx - 3, y)], (52, 64, 84), 0.7)
    return y


def draw_checks(D, x0, y0, x1):
    pk = D["pack"]
    rows = [(r[0], r[1], r[3]) for r in D["pack_rows"]] + [(r[0], r[1], r[3]) for r in D["flap_rows"]]
    rows.append(("Diffuser ramp angle (mesh)", "%s deg" % mm(D["diff_angle"]), 10.0 <= D["diff_angle"] <= 16.5))
    rows.append(("Spur ground clearance 42T / 48T", "%s / %s mm" % (mm(D["spur_clr"][P.SPUR_TEETH]), mm(D["spur_clr"][P.SPUR_TEETH_HT])),
                 min(D["spur_clr"].values()) >= P.MIN_GROUND_CLEARANCE))
    for name, ov in D["flags"]:
        rows.append(("18650 option vs %s stand-in" % name, "%s x %s mm overlap" % (mm(ov[2] - ov[0]), mm(ov[3] - ov[1])), False))
    y = y0
    text(x0, y, "LIVE CAD CHECKS  (generate_stl.packaging_checks / flap_checks + this script)", 12, (150, 210, 255), "bold")
    y += 22
    for name, val, ok in rows:
        tag = "PASS" if ok is True else ("INFO" if ok is None else "FLAG")
        col = GREEN if ok is True else (INK_SOFT if ok is None else RED)
        fill_rect(x0, y, x0 + 38, y + 16, (20, 60, 36) if ok is True else ((40, 46, 58) if ok is None else (80, 20, 24)), r=3)
        text(x0 + 19, y + 8, tag, 9.5, col, "monob", anchor="mm")
        name = name.replace(" deg", "°")
        text(x0 + 46, y + 8, name, 10.5, INK, "regular", anchor="lm")
        text(x1 - 4, y + 8, val.replace(" deg", "°"), 10.5, col if ok is not None else INK_SOFT, "mono", anchor="rm")
        y += 19
    return y


def legend(x0, y0, x1):
    items = [(SHELL_EDGE, "shell silhouette (mesh)", "dash"), (CHASSIS_EDGE, "01a/01b chassis + rails", "fill"),
             (PRINT_EDGE, "printed mech. + cradles", "fill"), (GEAR_EDGE, "gears (48T dashed)", "fill"),
             (PCB_EDGE, "PCB modules", "fill"), (CAM_EDGE, "ESP32-CAM + FPV head", "fill"),
             (ESC_EDGE, "ESC + servos", "fill"), (PWR_EDGE, "UBEC (fill) / LDO alloc.", "dash"),
             (LIPO, "3S LiPo bay envelope", "dash"), (TEAL, "18650 + HW-288 pack", "dash"),
             (ANT, "433 MHz antenna zone", "dash"), (RED, "interference (hatched)", "fill")]
    colw = (x1 - x0) / 4.0
    for i, (col, lab, kind) in enumerate(items):
        cx = x0 + (i % 4) * colw
        cy = y0 + (i // 4) * 20
        if kind == "dash":
            dashed_poly([(cx, cy + 2), (cx + 22, cy + 2), (cx + 22, cy + 14), (cx, cy + 14)], col, 1.4, (4, 3))
        else:
            fill_rect(cx, cy + 2, cx + 22, cy + 14, col, r=2)
        text(cx + 30, cy + 8, lab, 11, INK_SOFT, "regular", anchor="lm")
    return y0 + 3 * 20


# ----------------------------------------------------------------------------
# verification of the text layout
# ----------------------------------------------------------------------------
def _seg_box(p, q, b):
    """True if segment p-q passes through the interior of box b (Liang-Barsky)."""
    x0, y0, x1, y1 = b[0] + 1, b[1] + 1, b[2] - 1, b[3] - 1
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(pp) < 1e-12:
            if qq < 0:
                return False
        else:
            t = qq / pp
            if pp < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    return t0 < t1 - 1e-6


def verify_layout():
    issues = []
    n = len(TEXT_BOXES)
    for i in range(n):
        a = TEXT_BOXES[i]
        if a[0] < 0 or a[1] < 0 or a[2] > W or a[3] > H:
            issues.append("off-canvas: %s" % a[4])
        for j in range(i + 1, n):
            b = TEXT_BOXES[j]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                # nested boxes of the same callout (title inside its own frame) are skipped
                if (a[0] >= b[0] and a[2] <= b[2] and a[1] >= b[1] and a[3] <= b[3] and a[4] == b[4]):
                    continue
                issues.append("text overlap: '%s' / '%s'" % (a[4], b[4]))
    for p, q, owner in LEADERS:
        for b in TEXT_BOXES:
            if b[4] == owner:
                continue
            if _seg_box(p, q, b):
                issues.append("leader of '%s' crosses '%s'" % (owner, b[4]))
    return issues


# ----------------------------------------------------------------------------
def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    D = gather()
    background()
    # header
    text(28, 22, "FPV-SUPERCAR  ·  VARIANT A  ·  INTERNAL PACKAGING & CLEARANCE BLUEPRINT", 26, INK, "bold")
    text(28, 60, "1:12 car frame  ·  +X forward, +Y left, +Z up, Z 0 = CAD ground (rim bottom)  ·  all values in mm, read live "
         "from cad/parts.py meshes + constants and generate_stl checks", 13, INK_SOFT)
    text(W - 28, 26, "scale 1 mm = %s px  (both views share the X axis)" % fmt(SC, 2), 12.5, (150, 210, 255), "mono", anchor="ra")
    text(W - 28, 46, "overall %s × %s × %s mm" % (mm(D["xmax"] - D["xmin"]), mm(2 * D["ymax_wheel"]), mm(D["zmax"])),
         12.5, INK_SOFT, "mono", anchor="ra")
    # panels
    panel(16, 96, 1644, 1118, "1  TOP-DOWN X-RAY PLAN  (X–Y)",
          "true-scale footprints · dashed = mesh silhouettes of 10 / 11 / 11b / 12 / 13 · hatched = 01a/01b lap joint")
    plan_view(D)
    panel(16, 1128, 1644, 1748, "2  SIDE ELEVATION X-RAY CUTAWAY  (X–Z)",
          "roof / cowl / nose lines from CANOPY_TOP, canopy_inner_z, CANOPY_Z0, NOSE_TOP · flap at 0° and +18° (amber)")
    side_view(D, 1128 + 52 + 3 * 42 + 4)
    panel(1656, 96, 2384, 1748, "3  INTERNAL COMPONENT TABLE", "live from parts.py")
    y = draw_table(D, 1668, 128, 2372)
    y = draw_checks(D, 1668, y + 14, 2372)
    y = legend(1668, y + 12, 2372)
    tip, ceil = D["hc_pin"]
    notes = [
        "Measured parts: ESC %s×%s×%s and UBEC %s×%s×%s stand on edge; ESC sits ahead of the X −40 hatch clip." % (
            mm(P.ESC_SIZE[0]), mm(P.ESC_SIZE[1]), mm(P.ESC_SIZE[2]), mm(P.UBEC_SIZE[0]), mm(P.UBEC_SIZE[1]), mm(P.UBEC_SIZE[2])),
        "Hole-less USB-C Nano %s × %s and Ra-02 %s × %s click into printed snap cradles (+%s/side, %s bumps); no screws, no tape." % (
            mm(P.NANO_PCB[0]), mm(P.NANO_PCB[1]), mm(P.RA02_CAR_PCB[0]), mm(P.RA02_CAR_PCB[1]), mm(P.CRADLE_FIT, 2), mm(P.CRADLE_TAB)),
        "Battery saddle (%s fence, %s fit) + ESC / UBEC U-ribs (orange) stay outside the lap joint and the flexed X −40 / 22 clips." % (
            mm(P.SADDLE_H), mm(P.PACK_FIT)),
        "HC-SR04: straight header tips reach Z %s vs nose ceiling %s; bend the pins −X (rearward) first." % (
            mm(tip[2], 2), mm(ceil)),
        "18650: never mix 2200 mAh and 2900 mAh cells in one 3S pack (use one matched set).",
        "Camera port in 11 stays the 8.5 mm FPC port; a 35 × 35 18-pin OV7670 board does not fit (decision pending).",
        "Allocated (not in parts.py): 3.3 V LDO (size not measured yet, no mount), 433 MHz antenna zone.",
        "Tyre band adds 1.6 mm radius: every ground clearance above grows by +1.6 on the road.",
    ]
    if D["flags"]:
        notes.insert(0, "18650 option at X %s..%s collides with the CAD Nano + ESC stand-ins (red): relocate them before fitting it." % (
            mm(D["cells"]["x0"]), mm(D["cells"]["x1"])))
    y += 6
    for s in notes:
        text(1668, y, "• " + s, 10.5, (255, 160, 150) if s.startswith("18650") else INK_DIM, "regular")
        y += 17
    text(W - 28, H - 8, "generated by cad/render_internal_layout.py", 11, INK_DIM, "mono", anchor="rs")
    D["table_end"] = y
    issues = verify_layout()
    out = img.convert("RGB").resize((W, H), Image.LANCZOS)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.save(OUT, optimize=True)
    print("wrote %s (%d x %d)" % (os.path.relpath(OUT, os.path.dirname(HERE)), W, H))
    print("text boxes: %d, leaders: %d, right column ends at y %.0f of %d" % (len(TEXT_BOXES), len(LEADERS), y, H))
    for name, ov in D["flags"]:
        print("FLAG  18650 pack overlaps %s stand-in by %.1f x %.1f mm" % (name, ov[2] - ov[0], ov[3] - ov[1]))
    if issues:
        for s in issues:
            print("LAYOUT  " + s)
        sys.exit(1)
    print("layout: 0 text overlaps, 0 leader crossings")


if __name__ == "__main__":
    main()
