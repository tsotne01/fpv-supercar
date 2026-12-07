#!/usr/bin/env python3
"""Physical wire-routing blueprint of the fpv-supercar car + controller harnesses (Pillow only).

    python cad/render_wire_routing.py   -> docs/images/wire_routing_diagram.png

Every outline, cradle, keep-out and built-in wire clip is read live from ``parts.py``
(01a / 01b chassis meshes, ``wire_clip_specs``, cradles, saddle, ESC / UBEC boxes,
spur well, motor bells, steering sweep, controller shell + lid features) and the clip
clearances from ``generate_stl.wire_clip_checks``.  Pin numbers come from the
``#define``s in ``firmware/car/config.h`` and ``firmware/controller/config.h`` (a small
pre-processor resolves the DISPLAY_MODE branches), so the pin matrix follows the firmware.

Each harness run is a polyline in CAD millimetres that must pass THROUGH the printed
clips it claims (checked), keep >= 5 mm from the 48T spur well, stay out of the battery
lift-out footprints and the 433 MHz antenna zone, clear the steering sweep and stay
inside the controller wall.  Drawn at 2x and downsampled; every text box and leader is
registered and the script fails on any text overlap or leader crossing.
"""
import math
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import meshkit as mk          # noqa: E402
import parts as P             # noqa: E402
import generate_stl as G      # noqa: E402

OUT = os.path.join(REPO, "docs", "images", "wire_routing_diagram.png")
CAR_CFG = os.path.join(REPO, "firmware", "car", "config.h")
CTRL_CFG = os.path.join(REPO, "firmware", "controller", "config.h")

W, H = 2400, 1760
S = 2

# ----------------------------------------------------------------------------
# palette (dark-slate blueprint, same family as render_internal_layout.py)
# ----------------------------------------------------------------------------
BG_TOP, BG_BOT = (30, 37, 49), (13, 16, 22)
PANEL, PANEL_EDGE = (20, 26, 35), (66, 80, 102)
GRID_MIN, GRID_MAJ = (31, 40, 53), (42, 55, 74)
INK, INK_SOFT, INK_DIM = (238, 242, 248), (176, 188, 206), (120, 132, 152)
TITLE = (128, 208, 255)
CHASSIS, CHASSIS_EDGE = (78, 92, 114), (150, 166, 192)
RAIL = (112, 128, 154)
PRINT, PRINT_EDGE = (176, 104, 36), (226, 150, 80)
CLIP, CLIP_EDGE = (255, 150, 40), (255, 236, 200)
GEAR, GEAR_EDGE = (214, 176, 52), (255, 220, 110)
PCB, PCB_EDGE = (22, 110, 62), (86, 214, 132)
ESC_C, ESC_EDGE = (40, 98, 190), (112, 170, 255)
PWRB, PWRB_EDGE = (150, 90, 30), (255, 170, 80)
TEAL, LIPO, ANT = (56, 220, 200), (176, 126, 255), (255, 236, 120)
CAM_EDGE = (255, 130, 220)
KEEP = (255, 84, 72)
RED = (255, 84, 72)
GREEN_OK = (96, 226, 130)
HOLE = (12, 15, 20)

# harness colour code (one colour per category; bundles draw one strand per colour)
C_HV = (255, 64, 64)          # 1  14-16 AWG battery bus
C_HV_NEG = (40, 40, 44)       #    its black return (drawn as a dark strand with a light rim)
C_PH = (255, 206, 40)         # 2  3 x 16 AWG motor phases
C_5V = (255, 140, 50)         # 3  5 V regulated rail
C_3V3 = (90, 220, 255)        # 4  3.3 V LDO rail
C_SPI = (176, 120, 255)       # 5  LoRa SPI + level shifters
C_SIG = (110, 232, 120)       # 6  PWM / sensor / LED looms
C_USB = (255, 140, 50)        # controller: USB-C 5 V
C_AN = (110, 232, 120)        # controller: KY-023 / pot analog
C_RF = (250, 250, 210)        # IPEX coax
C_D1 = (64, 230, 200)         # Stage 1 display (OLED / 5461AS)
C_D2 = (120, 170, 255)        # Stage 2 3.5" TFT

_FONTS = {
    "regular": ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"],
    "bold": ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "semibold": ["seguisb.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "mono": ["consola.ttf", "DejaVuSansMono.ttf", "cour.ttf"],
    "monob": ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "courbd.ttf"],
}
_FC = {}
img = None
d = None
TEXT_BOXES = []        # (x0, y0, x1, y1, text) in final px
LEADERS = []           # ((x0, y0), (x1, y1), owner text)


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


def fill_rect(x0, y0, x1, y1, color, r=0, outline=None, width=1):
    d.rounded_rectangle((Pp(x0), Pp(y0), Pp(x1), Pp(y1)), radius=Pp(r), fill=color, outline=outline,
                        width=max(1, Pp(width)))


def alpha_poly(pts, color, alpha, outline=None, width=1.5):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, y0 = int(math.floor(Pp(min(xs)))) - 2, int(math.floor(Pp(min(ys)))) - 2
    x1, y1 = int(math.ceil(Pp(max(xs)))) + 2, int(math.ceil(Pp(max(ys)))) + 2
    layer = Image.new("RGBA", (max(1, x1 - x0), max(1, y1 - y0)), (0, 0, 0, 0))
    ImageDraw.Draw(layer).polygon([(Pp(x) - x0, Pp(y) - y0) for x, y in pts], fill=color + (alpha,))
    img.alpha_composite(layer, (x0, y0))
    if outline is not None:
        d.line([(Pp(x), Pp(y)) for x, y in pts + pts[:1]], fill=outline, width=max(1, Pp(width)), joint="curve")


def line(pts, color, width=1.0):
    d.line([(Pp(x), Pp(y)) for x, y in pts], fill=color, width=max(1, Pp(width)), joint="curve")


def dashed_path(pts, color, width=1.0, dash=(7, 5)):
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


def dashed_poly(pts, color, width=1.0, dash=(6, 4)):
    dashed_path(pts + pts[:1], color, width, dash)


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


def hatch_poly_rect(x0, y0, x1, y1, color, step=6.0, width=1.0, alpha=255):
    layer = Image.new("RGBA", (max(1, Pp(x1 - x0)) + 1, max(1, Pp(y1 - y0)) + 1), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    hgt = y1 - y0
    k = -hgt
    while k < (x1 - x0):
        ld.line((Pp(k), Pp(hgt), Pp(k + hgt), 0), fill=color + (alpha,), width=max(1, Pp(width)))
        k += step
    img.alpha_composite(layer, (Pp(x0), Pp(y0)))


def mesh_mask(tris, mapper):
    mask = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(mask)
    for t in tris:
        md.polygon([(Pp(x), Pp(y)) for x, y in (mapper(p) for p in t)], fill=255)
    return mask


def paint_mask(mask, color, alpha, edge=None, edge_w=3):
    if alpha > 0:
        layer = Image.new("RGBA", img.size, color + (0,))
        layer.putalpha(mask.point(lambda v: v * alpha // 255))
        img.alpha_composite(layer)
    if edge is not None:
        e = mask.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 60 else 0)
        if edge_w > 1:
            e = e.filter(ImageFilter.MaxFilter(edge_w | 1))
        layer = Image.new("RGBA", img.size, edge + (0,))
        layer.putalpha(e)
        img.alpha_composite(layer)


def fmt(v, nd=1):
    s = ("%." + str(nd) + "f") % v
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace("-", "−")


# ----------------------------------------------------------------------------
# firmware pin maps (tiny C pre-processor: #define / #if / #elif / #else / #endif)
# ----------------------------------------------------------------------------
def _c_eval(expr, defs):
    expr = re.sub(r"defined\s*\(\s*(\w+)\s*\)", lambda m: "1" if m.group(1) in defs else "0", expr)
    expr = re.sub(r"//.*", "", expr)

    def sub(m):
        v = defs.get(m.group(0))
        for _ in range(8):
            if v is None or not re.fullmatch(r"[A-Za-z_]\w*", v):
                break
            v = defs.get(v)
        return v if v is not None and re.fullmatch(r"-?\d+L?", v) else "0"
    expr = re.sub(r"[A-Za-z_]\w*", sub, expr).replace("&&", " and ").replace("||", " or ")
    expr = re.sub(r"!(?!=)", " not ", expr).replace("L", "")
    return bool(eval(expr, {"__builtins__": {}}))  # noqa: S307  (digits and operators only)


def read_config(path):
    defs, stack = {}, []
    for raw in open(path, encoding="utf-8"):
        s = raw.strip()
        m = re.match(r"#\s*(\w+)\s*(.*)", s)
        if not m:
            continue
        kw, rest = m.group(1), m.group(2)
        active = all(a for a, _done in stack)
        if kw in ("if", "ifdef", "ifndef"):
            name = rest.split()[0] if rest else ""
            cond = (_c_eval(rest, defs) if kw == "if" else (name in defs) if kw == "ifdef" else (name not in defs))
            stack.append([active and cond, active and cond])
        elif kw == "elif":
            parent = all(a for a, _d in stack[:-1])
            done = stack[-1][1]
            cond = parent and not done and _c_eval(rest, defs)
            stack[-1] = [cond, done or cond]
        elif kw == "else":
            parent = all(a for a, _d in stack[:-1])
            stack[-1] = [parent and not stack[-1][1], True]
        elif kw == "endif":
            stack.pop()
        elif kw == "define" and active:
            mm = re.match(r"(\w+)\s+([^\s/]+)", rest)
            if mm:
                defs[mm.group(1)] = mm.group(2)
    return defs


def pin(defs, name):
    v = defs[name]
    for _ in range(8):
        if v in defs:
            v = defs[v]
    if re.fullmatch(r"-?\d+", v):
        return "—" if int(v) < 0 else "D%d" % int(v)
    return v


# Nano headers (component side up). Left header with USB up: D13 3V3 REF A0..A7 5V RST GND VIN;
# right header: D12..D2 GND RST RX0 TX1.  Pin k (1 = USB end) sits 2.54 mm further from the USB end.
NANO_LEFT = ["D13", "3V3", "REF", "A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "5V", "RST", "GND", "VIN"]
NANO_RIGHT = ["D12", "D11", "D10", "D9", "D8", "D7", "D6", "D5", "D4", "D3", "D2", "GND", "RST", "RX0", "TX1"]


def nano_pins(c, usb):
    """{name: (x, y)} of the two header rows for a Nano along X centred on c, USB end at +X (usb=1) / -X.
    Seen from above with USB pointing +X the left header is on +Y; pointing -X it is on -Y."""
    rows = {}
    half = (NANO_PIN_N - 1) / 2.0 * 2.54
    for k in range(NANO_PIN_N):
        x = c[0] + usb * (half - k * 2.54)
        for names, side in ((NANO_LEFT, usb), (NANO_RIGHT, -usb)):
            nm = names[k]
            y = c[1] + side * P.NANO_PITCH[1] / 2.0
            key = nm if nm not in rows else nm + "_" + ("L" if names is NANO_LEFT else "R")
            rows[key] = (x, y)
    return rows


NANO_PIN_N = 15


# ----------------------------------------------------------------------------
# polyline helpers (millimetres)
# ----------------------------------------------------------------------------
def seg_hits_rect(p, q, r, pad=0.0):
    x0, y0, x1, y1 = r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad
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
    return t0 <= t1


def through(path, r):
    return any(seg_hits_rect(p, q, r) for p, q in zip(path, path[1:]))


def samples(path, step=0.5):
    out = []
    for p, q in zip(path, path[1:]):
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        n = max(1, int(math.ceil(L / step)))
        out += [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(n)]
    return out + [path[-1]]


def rect_dist(p, r):
    return G._rect_circle_gap(r, p, 0.0)


def path_rect_gap(path, r):
    return min(rect_dist(p, r) for p in samples(path))


def path_gap(a, b):
    sb = samples(b, 1.0)
    return min(math.hypot(p[0] - q[0], p[1] - q[1]) for p in samples(a, 1.0) for q in sb)


def inside(p, r, m=0.05):
    return r[0] + m < p[0] < r[2] - m and r[1] + m < p[1] < r[3] - m


def offset_path(pts, off):
    """Parallel polyline at signed distance ``off`` (px, left of travel) with mitred joins."""
    if abs(off) < 1e-9 or len(pts) < 2:
        return list(pts)
    segs = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0) or 1e-9
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L
        segs.append(((x0 + nx * off, y0 + ny * off), (x1 + nx * off, y1 + ny * off)))
    out = [segs[0][0]]
    for (a, b), (c, e) in zip(segs, segs[1:]):
        d1 = (b[0] - a[0], b[1] - a[1])
        d2 = (e[0] - c[0], e[1] - c[1])
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:
            out.append(b)
            continue
        t = ((c[0] - a[0]) * d2[1] - (c[1] - a[1]) * d2[0]) / den
        mx, my = a[0] + d1[0] * t, a[1] + d1[1] * t
        if math.hypot(mx - b[0], my - b[1]) > 4 * abs(off):          # cap very sharp mitres
            out += [b, c]
        else:
            out.append((mx, my))
    out.append(segs[-1][1])
    return out


# ----------------------------------------------------------------------------
# view mapping
# ----------------------------------------------------------------------------
class View(object):
    def __init__(self, px0, xmin, py0, sc):
        self.px0, self.xmin, self.py0, self.sc = px0, xmin, py0, sc

    def x(self, X):
        return self.px0 + (X - self.xmin) * self.sc

    def y(self, Y):
        return self.py0 - Y * self.sc

    def pt(self, p):
        return self.x(p[0]), self.y(p[1])

    def m3(self, p):
        return self.x(p[0]), self.y(p[1])

    def rect(self, x0, y0, x1, y1):
        return self.x(x0), self.y(y1), self.x(x1), self.y(y0)


def rect_px(V, r, color, alpha, outline=None, width=1.2, dash=None):
    a = V.rect(*r)
    pts = [(a[0], a[1]), (a[2], a[1]), (a[2], a[3]), (a[0], a[3])]
    alpha_poly(pts, color, alpha)
    if outline is not None:
        if dash:
            dashed_poly(pts, outline, width, dash)
        else:
            line(pts + pts[:1], outline, width)
    return a


def grid(V, x0mm, x1mm, y0mm, y1mm):
    for k in range(int(math.floor(x0mm / 10.0)), int(math.ceil(x1mm / 10.0)) + 1):
        if x0mm <= k * 10 <= x1mm:
            line([(V.x(k * 10), V.y(y1mm)), (V.x(k * 10), V.y(y0mm))], GRID_MAJ if k % 5 == 0 else GRID_MIN, 0.7)
    for k in range(int(math.floor(y0mm / 10.0)), int(math.ceil(y1mm / 10.0)) + 1):
        if y0mm <= k * 10 <= y1mm:
            line([(V.x(x0mm), V.y(k * 10)), (V.x(x1mm), V.y(k * 10))], GRID_MAJ if k % 5 == 0 else GRID_MIN, 0.7)


def label_in_box(rect, lines, color=INK, size=11.0):
    x0, y0, x1, y1 = rect
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hs = [size + 3.5 if i == 0 else size + 2 for i in range(len(lines))]
    total = sum(hs)
    ws = [tsize(t, size if i == 0 else size - 1, "bold" if i == 0 else "mono")[0] for i, t in enumerate(lines)]
    bw = max(ws) + 8
    assert bw < (x1 - x0) - 1 and total + 2 < (y1 - y0), "label '%s' does not fit its box" % lines[0]
    fill_rect(cx - bw / 2, cy - total / 2 - 1, cx + bw / 2, cy + total / 2 + 1, (12, 16, 23), r=3)
    y = cy - total / 2
    for i, t in enumerate(lines):
        text(cx, y + hs[i] / 2, t, size if i == 0 else size - 1, color if i == 0 else INK_SOFT,
             "bold" if i == 0 else "mono", anchor="mm", register=False)
        y += hs[i]
    TEXT_BOXES.append((cx - bw / 2, cy - total / 2 - 1, cx + bw / 2, cy + total / 2 + 1, lines[0]))


def tag(x, y, s, color, anchor="mm", size=11.0):
    """Small rounded badge (clip id / bundle number), registered for the overlap check."""
    tw, th = tsize(s, size, "monob")
    w, h = tw + 9, 15.0
    if anchor == "mm":
        x0, y0 = x - w / 2, y - h / 2
    elif anchor == "lm":
        x0, y0 = x, y - h / 2
    else:                                                   # "rm"
        x0, y0 = x - w, y - h / 2
    fill_rect(x0, y0, x0 + w, y0 + h, (10, 12, 16), r=7, outline=color, width=1.3)
    text(x0 + w / 2, y0 + h / 2 + 0.5, s, size, color, "monob", anchor="mm", register=False)
    TEXT_BOXES.append((x0, y0, x0 + w, y0 + h, s))
    return (x0, y0, x0 + w, y0 + h)


# ----------------------------------------------------------------------------
# callouts (same row-packing scheme as render_internal_layout.py)
# ----------------------------------------------------------------------------
class Callout(object):
    def __init__(self, anchor, title, detail, detail2, row, color=INK, warn=False):
        self.anchor, self.title, self.detail, self.row, self.color, self.warn = anchor, title, detail, row, color, warn
        self.detail2 = detail2
        tw, _ = tsize(title, 12.0, "bold")
        dw = max(tsize(s, 10.5, "mono")[0] for s in [detail] + ([detail2] if detail2 else []))
        self.w = max(tw, dw) + 14
        self.h = 48.0 if detail2 else 34.0


def place_callouts(items, band_y, direction, xlim):
    """Place callout boxes row by row (outer row first so its leaders become obstacles for the inner row).  Each box searches x positions
    (closest to its anchor first) and leader exit points so that neither the box nor its leader touches an
    already placed callout, an earlier leader or any in-drawing label registered in TEXT_BOXES."""
    labels = [b for b in TEXT_BOXES]
    boxes, leaders = [], []

    def hits_box(bx):
        for o in boxes:
            if bx[0] < o[2] + 6 and o[0] < bx[2] + 6 and bx[1] < o[3] + 4 and o[1] < bx[3] + 4:
                return True
        for o in labels:
            if bx[0] < o[2] + 2 and o[0] < bx[2] + 2 and bx[1] < o[3] + 2 and o[1] < bx[3] + 2:
                return True
        for p, q in leaders:
            if _seg_box(p, q, (bx[0] - 3, bx[1] - 3, bx[2] + 3, bx[3] + 3)):
                return True
        return False

    def leader_ok(p, q):
        for a, b in leaders:
            if _seg_seg(p, q, a, b):
                return False
        for o in boxes + labels:
            if _seg_box(p, q, (o[0] - 2, o[1] - 2, o[2] + 2, o[3] + 2)):
                return False
        return True

    for r in sorted(set(c.row for c in items), reverse=True):
        group = sorted([c for c in items if c.row == r], key=lambda c: c.anchor[0])
        y0 = band_y[r]
        for c in group:
            ax, ay = c.anchor
            x_best = ax - c.w / 2.0
            lo, hi = xlim[0], xlim[1] - c.w
            cands = sorted(set(min(max(x_best + k * 6.0, lo), hi) for k in range(-260, 261)),
                           key=lambda x: abs(x - x_best))
            done = False
            for x in cands:
                bx = (x, y0, x + c.w, y0 + c.h)
                if hits_box(bx):
                    continue
                ly = bx[3] if direction > 0 else bx[1]
                l0 = min(max(ax, x + 10), x + c.w - 10)
                lxs = sorted(set([l0] + [x + 10 + k * 5.0 for k in range(int((c.w - 20) / 5.0) + 1)]),
                             key=lambda v: abs(v - l0))
                for lx in lxs:
                    seg = ((lx, ly), (ax, ay))
                    if leader_ok(*seg):
                        c.box, c.leader = bx, seg
                        done = True
                        break
                if done:
                    break
            if not done:                                         # fall back: nearest free spot, leader as is
                print("callout fallback:", c.title)
                x = cands[0]
                c.box = (x, y0, x + c.w, y0 + c.h)
                ly = c.box[3] if direction > 0 else c.box[1]
                c.leader = ((min(max(ax, x + 10), x + c.w - 10), ly), (ax, ay))
            boxes.append(c.box)
            leaders.append(c.leader)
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
        fill_rect(x0, y0, x1, y1, (18, 23, 31) if not c.warn else (70, 14, 18), r=4,
                  outline=c.color if not c.warn else RED, width=1.3 if not c.warn else 2.0)
        text(x0 + 7, y0 + 4, c.title, 12.0, c.color if not c.warn else (255, 170, 160), "bold", register=False)
        text(x0 + 7, y0 + 19, c.detail, 10.5, INK_SOFT if not c.warn else (255, 214, 210), "mono", register=False)
        if c.detail2:
            text(x0 + 7, y0 + 33, c.detail2, 10.5, INK_SOFT if not c.warn else (255, 214, 210), "mono", register=False)
        TEXT_BOXES.append((x0, y0, x1, y1, c.title))


# ----------------------------------------------------------------------------
# harness runs
# ----------------------------------------------------------------------------
class Run(object):
    def __init__(self, key, cat, pts, strands, clips=(), dashed=False, floor=True, width=2.6, num=None):
        self.key, self.cat, self.pts, self.strands, self.clips = key, cat, pts, strands, tuple(clips)
        self.dashed, self.floor, self.width, self.num = dashed, floor, width, num


def clip_rects():
    return {sp["name"]: G._plan(P.wire_clip_box(sp)) for sp in P.wire_clip_specs()}


def car_runs(pins_car):
    """Car harness polylines (CAD mm) built around the live clip / module coordinates."""
    cr = clip_rects()

    def ctr(n):
        r = cr[n]
        return ((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)
    nano = nano_pins(P.NANO_C, 1)
    pk = P.PACK_18650
    esc, ub = P.ESC_BOX, P.UBEC_BOX
    xa, xb = ctr("XT60 bus arch A"), ctr("XT60 bus arch B")
    lane = P.retention_boxes("01b")[0][2][0] - 2.3                    # 2.3 mm aft of the 18650 rear fence
    comb = ctr("Motor phase comb")
    c1, c2 = ctr("Servo / brake C-clip fwd"), ctr("Servo / brake C-clip aft")
    sa, sc = ctr("SPI crossover arch"), ctr("SPI crossover comb")
    na, nc = ctr("Nose loom arch"), ctr("Nose loom C-clip")
    sg = P.SG90_BODY
    mx, _mz = P.motor_center(P.CENTER_DIST_HT)
    lead_y = P.rs2205_lead_exit_y()
    ldo = ldo_car()
    ra = mk.bbox(P.ra02_breakout(P.RA02_C, P.CH_TOP + 6.0, along_x=True))
    hc = mk.bbox(P.hcsr04_board())
    sw = mk.bbox(P.switch_v156())
    runs = []
    fence = P.retention_boxes("01b")[0][2]
    lane_pk, lane_ub = fence[0] - 1.3, fence[0] - 3.4                # pack lead / UBEC feed lanes aft of the fence
    ra_x = cr["XT60 bus arch A"]
    in_pk, in_ub = ra_x[2] - 1.3, ra_x[0] + 2.1                       # where each pair crosses the arches
    # 1 high-current bus: pack lead out of the rear -Y fence gap -> arch a1 -> XT60 -> arch a2 -> Y-split
    split = (in_pk - 0.8, cr["XT60 bus arch B"][3] + 1.6)
    runs.append(Run("pack lead", "hv", [(pk[0], -30.4), (lane_pk, -30.4), (lane_pk, xa[1] - 7.0), (in_pk, xa[1] - 4.0),
                                         (in_pk, xb[1]), split], [C_HV, C_HV_NEG],
                    clips=("XT60 bus arch A", "XT60 bus arch B"), width=3.2, num="1"))
    runs.append(Run("esc branch floor", "hv", [split, (-44.0, 35.2), (esc[0] + 2.5, esc[1] + 3.4)], [C_HV, C_HV_NEG], width=3.2))
    runs.append(Run("esc branch top", "hv", [(esc[0] + 2.5, esc[1] + 3.4), (esc[3] - 0.8, esc[1] + 3.4)], [C_HV, C_HV_NEG],
                    dashed=True, floor=False, width=3.2))
    runs.append(Run("ubec branch", "hv", [split, (in_ub, split[1] - 1.6), (in_ub, xa[1] - 4.0), (lane_ub, xa[1] - 8.0),
                                          (lane_ub, ub[1] + 6.0), (ub[0] + 1.0, ub[1] + 3.5)],
                    [C_HV], clips=("XT60 bus arch A", "XT60 bus arch B"), width=1.8))
    # 2 motor phases: ESC aft end -> along the +Y corridor -> 3-slot comb -> under the RS2205 to its lead exit
    csp = P.wire_clip_specs("01b")[2]
    slot_x = [comb[0] + k * (csp["ws"] + csp["tooth"]) for k in (-1, 0, 1)]
    phase = [(esc[0], esc[1] + 6.0), (comb[0] + 7.0, esc[1] + 6.0), (comb[0], cr["Motor phase comb"][3] + 2.2),
             (comb[0], cr["Motor phase comb"][1] - 1.6), (comb[0] - 2.4, 28.0), (comb[0] - 2.4, 4.0),
             (mx + 1.0, lead_y + 2.5), (mx, lead_y)]
    runs.append(Run("phases", "phase", phase, [C_PH, C_PH, C_PH], clips=("Motor phase comb",), width=2.2, num="2"))
    runs[-1].slot_x = slot_x
    # 3 5 V rail: UBEC fwd output -> through the LDO tap -> Nano 5V pin (NOT VIN)
    v5 = nano["5V"]
    yv = ub[1] + 4.0
    runs.append(Run("5V trunk", "5v", [(ub[3], yv), (ldo[0] - 0.5, yv), (ldo[2] + 1.5, yv), (13.0, yv + 1.0),
                                       (v5[0] - 3.0, v5[1] - 3.1), v5], [C_5V], width=2.4, num="3"))
    # 4 3.3 V: LDO -> over the Nano tail -> SPI arch / comb slot 1 -> Ra-02 VCC (+ caps), clear of the HV runs
    s_comb = P.wire_clip_specs("01a")[1]
    comb_slots = [sc[0] - s_comb["across"] / 2.0 + s_comb["tooth"] + s_comb["ws"] / 2.0 + k * (s_comb["ws"] + s_comb["tooth"])
                  for k in range(s_comb["n"])]
    x33, xspi = comb_slots[0], comb_slots[2]
    v33 = [((ldo[0] + ldo[2]) / 2.0 + 5.0, ldo[3]), (10.6, -34.2), (14.0, -20.0), (33.5, -14.0), (x33, -11.0), (x33, ra[0][1] - 0.2)]
    runs.append(Run("3V3", "3v3", v33, [C_3V3], clips=("SPI crossover arch", "SPI crossover comb"), width=2.4, num="4"))
    # 5 LoRa SPI (+ dividers) across the centre bridge
    d11 = nano["D11"]
    spi = [(d11[0], d11[1] + 2.0), (d11[0] - 3.0, -26.0), (xspi, -14.5), (xspi, sa[1]), (xspi, sc[1]), (xspi, ra[0][1] - 0.2)]
    runs.append(Run("SPI", "spi", spi, [C_SPI, C_SPI, C_SPI], clips=("SPI crossover arch", "SPI crossover comb"), width=1.8,
                    num="5"))
    # 6 looms: ESC signal (D3), MG90S (D5), nose loom (D4, D7/D8, A0 + 5 V), rear loom (D6 SG90 + A1 brake LED + 5 V)
    d3 = nano["D3"]
    ax0 = cr["SPI crossover arch"][0] + 0.7
    runs.append(Run("ESC signal", "sig", [d3, (d3[0] + 1.1, -16.0), (ax0, -8.0), (ax0, -3.0), (30.6, 2.5), (25.4, 16.4),
                                          (19.5, 30.0), (esc[3] - 0.8, esc[1] + 4.2)],
                    [C_SIG], clips=("SPI crossover arch",), width=1.8, num="6"))
    d5 = nano["D5"]
    sx, sy = P.SERVO_SHAFT[0], P.SERVO_SHAFT[1] - P.SERVO_SHAFT_OFFSET
    runs.append(Run("MG90S", "sig", [d5, (d5[0] - 0.8, -44.2), (61.4, -44.2), (62.4, -21.0), (sx - 6.2, sy - 8.0)],
                    [C_SIG, C_5V], width=1.8))
    ylane = cr["Nose loom arch"][3] - 2.0
    nose = [(53.5, -34.0), (59.6, -19.5), (61.9, -14.0), (61.9, ylane), (84.0, ylane), (na[0] - 3.0, na[1]), (na[0], na[1]),
            (nc[0], nc[1]), (110.0, nc[1]), (118.0, 4.0), (hc[0][0] - 0.2, 0.0)]
    runs.append(Run("nose loom", "sig", nose, [C_SIG, C_SIG, C_5V], clips=("Nose loom arch", "Nose loom C-clip"),
                    width=1.8))
    runs.append(Run("V-156", "sig", [(114.0, 7.2), (117.0, -6.0), (118.0, sw[1][1] + 0.5)], [C_SIG], width=1.6))
    runs.append(Run("headlights", "sig", [(124.0, 3.0), (136.0, 18.0), (146.0, 26.0)], [C_SIG], width=1.6, dashed=True))
    runs[-1].arrow = True
    d6 = nano["D6"]
    yr = ub[1] + 1.2
    rear = [d6, (d6[0] - 0.7, -42.4), (4.0, -42.4), (ub[3] + 0.5, yr)]
    runs.append(Run("rear loom floor", "sig", rear, [C_SIG, C_5V], width=1.8))
    runs.append(Run("rear loom top", "sig", [(ub[3] + 0.5, yr), (ub[0] - 0.5, yr)], [C_SIG, C_5V],
                    dashed=True, floor=False, width=1.8))
    rear2 = [(ub[0] - 0.5, yr), (c1[0] + 3.0, c1[1] - 2.0), (c1[0], c1[1]), (c2[0], c2[1]), (-72.0, -30.0),
             (-110.5, -30.0), (sg[3] + 1.0, sg[1] + 6.0)]
    runs.append(Run("rear loom", "sig", rear2, [C_SIG, C_5V], clips=("Servo / brake C-clip fwd", "Servo / brake C-clip aft"),
                    width=1.8))
    runs.append(Run("brake LED", "sig", [(-110.5, -30.0), (-131.0, -30.0), (-137.5, -40.0)], [C_SIG], width=1.6, dashed=True))
    runs[-1].arrow = True
    return runs


def ldo_car():
    u = P.UBEC_BOX
    return (u[3] + 4.0, u[1] + 2.0, u[3] + 20.0, u[4])               # same allocation as render_internal_layout.ldo_box


def ldo_ctrl():
    return (-7.0, 1.0, 1.0, 7.0)                                       # controller 3.3 V LDO allocation (floor, free)


def ctrl_runs():
    cr = clip_rects()

    def ctr(n):
        r = cr[n]
        return ((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)
    nano = nano_pins(P.CTRL_NANO, -1)
    ra = P.cradle_pocket(P.pcb_cradle_spec("ctrl_ra02"))[0]
    f1, f2, f3 = ctr("Ctrl SPI arch"), ctr("Ctrl front C-clip"), ctr("Ctrl front arch")
    f4, f5 = ctr("Ctrl USB-C strain relief"), ctr("Ctrl IPEX hook")
    ux = P.CTRL_USB[0]
    yt = P._top_edge_y(ux)
    nano_x0 = P.CTRL_NANO[0] - P.NANO_PCB[0] / 2.0 - P.NANO_USB_SHROUD
    sx, sy = P.CTRL_STICK
    kx = sx + P.CTRL_STICK_PCB[0] / 2.0 + 1.5
    px, py = P.CTRL_POT
    ldo = ldo_ctrl()
    runs = []
    usb = [(ux, yt + 2.0), (ux, f4[1]), (ux, f4[1] - 6.5), (ux - 9.0, 41.0), (-56.0, 33.0), (-58.5, 25.5),
           (nano_x0 - 12.0, P.CTRL_NANO[1]), (nano_x0, P.CTRL_NANO[1])]
    runs.append(Run("USB-C", "usb", usb, [C_USB], clips=("Ctrl USB-C strain relief",), width=3.2, num="U"))
    runs[-1].exit_pts = 1
    d12 = nano["D12"]
    spi = [(d12[0], d12[1] + 1.0), (d12[0], 35.0), (3.5, 35.0), (f1[0] - 1.6, f1[1] + 3.0), (ra[0] - 1.2, f1[1] + 3.0)]
    runs.append(Run("SPI", "spi", spi, [C_SPI, C_SPI, C_SPI], clips=("Ctrl SPI arch",), width=1.8, num="5"))
    v5 = nano["5V"]
    runs.append(Run("5V->LDO", "usb", [v5, (v5[0] + 1.0, ldo[3] + 1.0), (ldo[0], (ldo[1] + ldo[3]) / 2.0)], [C_USB], width=2.0))
    v33 = [(ldo[2], (ldo[1] + ldo[3]) / 2.0), (f1[0] - 1.5, 10.0), (f1[0] + 1.5, f1[1] - 1.5), (ra[0] - 1.2, f1[1] - 1.5)]
    runs.append(Run("3V3", "3v3", v33, [C_3V3], clips=("Ctrl SPI arch",), width=2.2, num="4"))
    a0 = nano["A0"]
    ky = [(kx, sy + 2.0), (kx + 6.0, f2[1] - 1.0), (f2[0], f2[1]), (f2[0] + 7.0, f2[1]), (a0[0] + 4.0, a0[1] - 6.0), (a0[0], a0[1])]
    runs.append(Run("KY-023", "an", ky, [C_AN, C_AN, C_USB], clips=("Ctrl front C-clip",), width=1.8, num="6"))
    a2 = nano["A2"]
    pot = [(px - 9.0, py + 1.0), (f3[0] + 8.0, f3[1]), (f3[0], f3[1]), (-14.0, f3[1]), (a2[0] + 2.5, a2[1] - 6.0), (a2[0], a2[1])]
    runs.append(Run("B1K pot", "an", pot, [C_AN, C_USB], clips=("Ctrl front arch",), width=1.8))
    sma_y = P._top_edge_y(P.CTRL_SMA[0]) - 5.0
    ipex = [((ra[0] + ra[2]) / 2.0, ra[3] - 0.5), (f5[0] - 1.0, ra[3] + 2.0), (f5[0], f5[1]), (P.CTRL_SMA[0], sma_y)]
    runs.append(Run("IPEX", "rf", ipex, [C_RF], clips=("Ctrl IPEX hook",), width=1.5, dashed=True, num="R"))
    a4 = nano["A4"]
    cx, cy = P.TFT_C
    runs.append(Run("Stage 1", "d1", [a4, (a4[0] + 6.0, a4[1] + 3.6), (cx - 6.0, cy - 1.0)], [C_D1, C_D1], width=1.8,
                    floor=False))
    runs[-1].arrow = True
    hx = P.TFT_HEADER_X
    d7 = nano["D7"]
    st2 = [(hx, cy - 16.0), (hx - 2.0, 2.0), (16.0, 2.0), (6.0, 12.5), (5.0, 37.6), (d7[0], 37.6), (d7[0], d7[1] + 1.0)]
    runs.append(Run("Stage 2", "d2", st2, [C_D2, C_D2], width=1.8, dashed=True, floor=False))
    return runs


# ----------------------------------------------------------------------------
# routing verification (mm)
# ----------------------------------------------------------------------------
def verify_routes(car, ctrl):
    cr = clip_rects()
    res = []
    for runs in (car, ctrl):
        for r in runs:
            for c in r.clips:
                ok = through(r.pts, cr[c])
                res.append(("%s through %s" % (r.key, c), ok))
    ph = [r for r in car if r.cat == "phase"][0]
    gs = P.GEAR_SLOT
    spur48 = (P.REAR_AXLE_X - 25.0, P.SPUR_Y0, P.REAR_AXLE_X + 25.0, P.SPUR_Y0 + P.GEAR_WIDTH)
    off = 1.4                                                              # outer strands sit 1.4 mm off the centre line
    g_well = path_rect_gap(ph.pts, (gs[0], gs[1], gs[2], gs[3])) - off
    g_spur = path_rect_gap(ph.pts, spur48) - off
    hv = [r for r in car if r.cat in ("hv", "phase")]
    low = [r for r in car if r.cat in ("spi", "3v3")]
    g_lv = min(path_gap(a.pts, b.pts) for a in hv for b in low if a.floor)
    pk = P.PACK_18650
    lipo = mk.bbox(P.hardware_dark())
    fps = [(pk[0], pk[1], pk[3], pk[4]), (lipo[0][0], lipo[0][1], lipo[1][0], lipo[1][1])]
    bad_fp = sum(1 for r in car if r.floor for p in samples(r.pts)[1:] for f in fps if inside(p, f, 0.3))
    ra = mk.bbox(P.ra02_breakout(P.RA02_C, P.CH_TOP + 6.0, along_x=True))
    ant = (ra[0][0], ra[0][1], P.RAIL_FRONT_X[1], P.RAIL_Y0)
    bad_ant = sum(1 for r in car if r.cat in ("spi", "3v3", "sig", "5v") for p in samples(r.pts) if inside(p, ant, 0.3))
    nose = [r for r in car if r.key in ("nose loom", "V-156", "headlights")]
    steer = min(G._steer_plan_gap((p[0] - 0.9, p[1] - 0.9, p[0] + 0.9, p[1] + 0.9)) for r in nose for p in samples(r.pts, 1.0))
    wall = 99.0
    for r in ctrl:
        k0 = getattr(r, "exit_pts", 0)
        pts = samples(r.pts[k0:], 0.5)
        wall = min(wall, min(-P.ctrl_sdf(x, y) - P.CTRL_WALL for x, y in pts))
    rows = [
        ("Every bundle passes through its printed clips", "%d / %d" % (sum(ok for _n, ok in res), len(res)),
         all(ok for _n, ok in res)),
        ("Motor phases (outer strand) to 48T spur well / teeth", "%s / %s mm" % (fmt(g_well), fmt(g_spur)),
         g_well >= 5.0 and g_spur >= 5.0),
        ("3.3 V + SPI to HV bus / motor phases (plan)", "%s mm" % fmt(g_lv), g_lv >= 10.0),
        ("Floor runs inside 18650 / LiPo lift-out footprint", "%d points" % bad_fp, bad_fp == 0),
        ("Looms inside the 433 MHz antenna zone", "%d points" % bad_ant, bad_ant == 0),
        ("Nose loom to ±21° steering sweep (plan)", "%s mm" % fmt(steer), steer >= 1.5),
        ("Controller runs to inner case wall", "%s mm" % fmt(wall), wall >= 2.0),
    ]
    return rows, res


# ----------------------------------------------------------------------------
# drawing: panel frame + runs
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
    text(x0 + 14, y0 + 9, title, 16, TITLE, "bold")
    tw, _ = tsize(title, 16, "bold")
    text(x0 + 26 + tw, y0 + 13, sub, 11.5, INK_DIM, "regular")


def draw_run(V, r):
    pts = [V.pt(p) for p in r.pts]
    if getattr(r, "slot_x", None):                                       # phase strands fan into the comb slots
        draw_phase(V, r)
        return
    n = len(r.strands)
    gap = r.width + 0.9
    for i, col in enumerate(r.strands):
        off = (i - (n - 1) / 2.0) * gap
        q = offset_path(pts, off)
        if r.dashed:
            dashed_path(q, (8, 10, 14), r.width + 1.6, (9, 5))
            dashed_path(q, col, r.width, (9, 5))
        else:
            line(q, (8, 10, 14), r.width + 1.6)
            line(q, col if col != C_HV_NEG else (60, 62, 70), r.width)
            if col == C_HV_NEG:
                line(q, (24, 24, 28), max(1.0, r.width - 1.4))
    if getattr(r, "arrow", False):
        arrowhead(pts[-1], pts[-2], r.strands[0], 9.0)


def draw_phase(V, r):
    base = r.pts
    k_comb = (2, 3)                                                      # indices of the two comb points
    for i, sx in enumerate(r.slot_x):
        dd = (i - 1) * 1.4                                               # mm offset of strand i elsewhere
        pts = []
        for j, (x, y) in enumerate(base):
            if j in k_comb:
                pts.append((sx, y))
            elif j < 2:
                pts.append((x, y + dd))
            elif j < len(base) - 2:
                pts.append((x + dd, y))
            else:
                pts.append((x + dd * 0.6, y))
        q = [V.pt(p) for p in pts]
        line(q, (8, 10, 14), r.width + 1.6)
        line(q, (C_PH, (255, 160, 40), (255, 236, 120))[i], r.width)


# ----------------------------------------------------------------------------
# panel 1: car
# ----------------------------------------------------------------------------
CAR_X = (-148.0, 166.0)
CAR_Y = (-60.0, 60.0)


def car_panel(cfg, winfo):
    x0p, y0p, x1p, y1p = 16, 92, 1556, 1012
    panel(x0p, y0p, x1p, y1p, "1  CAR INTERNAL WIRE HARNESS ROUTING  (top-down X–Y)",
          "live 01a / 01b meshes, cradles, keep-outs + built-in clips (orange, a–e) · dashed runs ride on top of the ESC / UBEC")
    sc = 4.6
    px0 = x0p + 34
    top = y0p + 186
    V = View(px0, CAR_X[0], top + CAR_Y[1] * sc, sc)
    grid(V, CAR_X[0], CAR_X[1], CAR_Y[0], CAR_Y[1])
    m = V.m3
    # chassis halves + nose shell (exact mesh silhouettes)
    paint_mask(mesh_mask(P.chassis_rear() + P.chassis_front(), m), CHASSIS, 80, edge=CHASSIS_EDGE, edge_w=2)
    nose = P.nose_body()
    paint_mask(mesh_mask(nose, m), (70, 160, 230), 22, edge=(128, 200, 255), edge_w=2)
    for xr0, xr1 in (P.RAIL_REAR_X, P.RAIL_FRONT_X):
        for s in (-1, 1):
            rect_px(V, (xr0, P.RAIL_Y0 if s > 0 else -P.RAIL_Y1, xr1, P.RAIL_Y1 if s > 0 else -P.RAIL_Y0), RAIL, 200)
    lj = V.rect(-P.LAP, -P.CH_HALF_W, P.LAP, P.CH_HALF_W)
    hatch_poly_rect(lj[0], lj[1], lj[2], lj[3], (120, 138, 168), step=8, width=0.7, alpha=110)
    # holes and deck slots (dark)
    for (x, y) in P.M3_GRID + P.PAD_HOLES + P.BRACKET_HOLES + P.DIFFUSER_OUTER_HOLES + P.SPLITTER_HOLES + P.LAP_HOLES:
        circle(V.x(x), V.y(y), P.M3 / 2 * sc, outline=(150, 160, 180), fill=HOLE, width=0.8)
    vw, vh = P.VELCRO_SLOT
    for xc, yc in P.VELCRO_SLOTS:
        rect_px(V, (xc - vw / 2, yc - vh / 2, xc + vw / 2, yc + vh / 2), HOLE, 255, outline=(150, 160, 180), width=0.8)
    for xv0, xv1, yc, r in P.esc_vent_slots():
        rect_px(V, (xv0 - r, yc - r, xv1 + r, yc + r), HOLE, 255, outline=(120, 130, 150), width=0.6)
    for yc in (-8.0, -3.0, 2.0, 7.0):
        rect_px(V, (-72.25, yc - 1.25, -51.75, yc + 1.25), HOLE, 255, outline=(120, 130, 150), width=0.6)
    # 02 mount + 15 bracket footprints, SG90, spur well keep-out, spur + pinion, motor bell
    paint_mask(mesh_mask(P.rear_motor_axle_mount(), m), PRINT, 90, edge=PRINT_EDGE, edge_w=2)
    paint_mask(mesh_mask(P.flap_bracket(), m), PRINT, 70, edge=PRINT_EDGE, edge_w=2)
    sg = P.SG90_BODY
    rect_px(V, (sg[0], sg[1], sg[3], sg[4]), ESC_C, 120, outline=ESC_EDGE, width=1.2)
    gs = P.GEAR_SLOT
    keep = V.rect(gs[0] - 5.0, gs[1] - 5.0, gs[2] + 5.0, gs[3] + 5.0)
    dashed_poly([(keep[0], keep[1]), (keep[2], keep[1]), (keep[2], keep[3]), (keep[0], keep[3])], KEEP, 1.4, (6, 4))
    wr = V.rect(gs[0], gs[1], gs[2], gs[3])
    hatch_poly_rect(wr[0], wr[1], wr[2], wr[3], KEEP, step=6, width=1.0, alpha=150)
    rect_px(V, (P.REAR_AXLE_X - 25.0, P.SPUR_Y0, P.REAR_AXLE_X + 25.0, P.SPUR_Y0 + P.GEAR_WIDTH), GEAR, 120, outline=GEAR_EDGE, width=1.2)
    mxh, _mz = P.motor_center(P.CENTER_DIST_HT)
    rb = P.RS2205_OD / 2.0
    rect_px(V, (mxh - rb, P.MOTOR_PLATE_Y[1], mxh + rb, P.MOTOR_PLATE_Y[1] + P.RS2205_BODY_H), (120, 128, 140), 60,
            outline=(214, 222, 234), width=1.1, dash=(5, 3))
    # steering: knuckle + arm swept over +/-21 deg (translucent), tie rod
    arm_end = (-P.STEER_ARM, -P.STEER_ARM * math.tan(math.radians(P.ACKERMANN_DEG)))
    for s in (-1, 1):
        for deg in (-21.0, -10.5, 0.0, 10.5, 21.0):
            a = math.radians(deg)
            ca, sa = math.cos(a), math.sin(a)

            def wpt(lx, ly):
                return (P.FRONT_AXLE_X + ca * lx - sa * ly, s * (P.KINGPIN_Y + sa * lx + ca * ly))
            body = [wpt(-6, -6), wpt(6, -6), wpt(6, 6), wpt(-6, 6)]
            alpha_poly([V.pt(p) for p in body], (255, 120, 200), 26)
            e0, e1 = wpt(-8.0, 0.0), wpt(*arm_end)
            line([V.pt(e0), V.pt(e1)], (255, 140, 210), 0.9 + 9.2 * sc / 4.6 * 0.0 + 1.0)
        circle(V.x(P.FRONT_AXLE_X), V.y(s * P.KINGPIN_Y), 2.0 * sc, outline=(255, 150, 220), width=1.0)
    tr = mk.bbox(P.tie_rod())
    line([V.pt((P.FRONT_AXLE_X - 16.0, -tr[1][1] + 2)), V.pt((P.FRONT_AXLE_X - 16.0, tr[1][1] - 2))], (255, 150, 220), 1.0)
    # modules
    pk = P.PACK_18650
    lip = mk.bbox(P.hardware_dark())
    rect_px(V, (lip[0][0], lip[0][1], lip[1][0], lip[1][1]), LIPO, 0, outline=LIPO, width=1.2, dash=(6, 4))
    rect_px(V, (pk[0], pk[1], pk[3], pk[4]), TEAL, 34, outline=TEAL, width=1.4, dash=(8, 4))
    for name, _part, b in P.retention_boxes():
        rect_px(V, (b[0], b[1], b[3], b[4]), PRINT, 150, outline=PRINT_EDGE, width=0.8)
    for w in ("car_nano", "car_ra02"):
        for _k, b in P.pcb_cradle_boxes(P.pcb_cradle_spec(w)):
            rect_px(V, (b[0], b[1], b[3], b[4]), PRINT, 150)
    esc, ub = P.ESC_BOX, P.UBEC_BOX
    rect_px(V, (esc[0], esc[1], esc[3], esc[4]), ESC_C, 150, outline=ESC_EDGE, width=1.3)
    rect_px(V, (ub[0], ub[1], ub[3], ub[4]), PWRB, 150, outline=PWRB_EDGE, width=1.3)
    ldo = ldo_car()
    rect_px(V, ldo, PWRB, 60, outline=PWRB_EDGE, width=1.2, dash=(5, 3))
    nano_b = mk.bbox(P.nano_board(P.NANO_C, P.CH_TOP + P.NANO_SEAT_DZ, usb=1))
    rect_px(V, (P.NANO_C[0] - P.NANO_PCB[0] / 2, P.NANO_C[1] - P.NANO_PCB[1] / 2, P.NANO_C[0] + P.NANO_PCB[0] / 2,
                P.NANO_C[1] + P.NANO_PCB[1] / 2), PCB, 170, outline=PCB_EDGE, width=1.2)
    ra = mk.bbox(P.ra02_breakout(P.RA02_C, P.CH_TOP + 6.0, along_x=True))
    rect_px(V, (ra[0][0], ra[0][1], ra[1][0], ra[1][1]), PCB, 170, outline=PCB_EDGE, width=1.2)
    ant = (ra[0][0], ra[0][1], P.RAIL_FRONT_X[1], P.RAIL_Y0)
    rect_px(V, ant, ANT, 18, outline=ANT, width=1.2, dash=(5, 4))
    cb = P.CAM_BOARD
    rect_px(V, (cb[0], cb[1], cb[3], cb[4]), CAM_EDGE, 0, outline=CAM_EDGE, width=1.1, dash=(3, 4))
    bx, by = P.SERVO_SHAFT[0], P.SERVO_SHAFT[1] - P.SERVO_SHAFT_OFFSET
    rect_px(V, (bx - P.SERVO_BODY[0] / 2, by - P.SERVO_BODY[1] / 2, bx + P.SERVO_BODY[0] / 2, by + P.SERVO_BODY[1] / 2),
            ESC_C, 150, outline=ESC_EDGE, width=1.2)
    hc = mk.bbox(P.hcsr04_board())
    rect_px(V, (hc[0][0], hc[0][1], hc[1][0], hc[1][1]), PCB, 170, outline=PCB_EDGE, width=1.1)
    sw = mk.bbox(P.switch_v156())
    rect_px(V, (sw[0][0], sw[0][1], sw[1][0], sw[1][1]), (60, 64, 74), 200, outline=(150, 160, 175), width=1.0)
    # wire clips (exact meshes) + ids
    ids = {}
    for sp in P.wire_clip_specs():
        if sp["part"] == "16":
            continue
        paint_mask(mesh_mask(P.wire_clip(sp), m), CLIP, 235, edge=CLIP_EDGE, edge_w=2)
    # Nano header pins
    nano = nano_pins(P.NANO_C, 1)
    for nm, (x, y) in nano.items():
        dot(V.x(x), V.y(y), 1.6, (210, 230, 210))
    # harness runs
    runs = car_runs(cfg)
    for r in runs:
        draw_run(V, r)
    # divider + LDO cap markers
    spi = [r for r in runs if r.key == "SPI"][0]
    dv = V.pt(spi.pts[2])
    fill_rect(dv[0] - 15, dv[1] - 6, dv[0] + 15, dv[1] + 6, (40, 26, 70), r=3, outline=C_SPI, width=1.0)
    v33 = [r for r in runs if r.key == "3V3"][0]
    cp = V.pt(v33.pts[-2])
    for k in (-1, 1):
        line([(cp[0] + k * 9 - 4, cp[1] + 1), (cp[0] + k * 9 + 4, cp[1] + 1)], C_3V3, 2.0)
        line([(cp[0] + k * 9 - 4, cp[1] + 5), (cp[0] + k * 9 + 4, cp[1] + 5)], C_3V3, 2.0)
    # XT60 junction
    xa = G._plan(P.wire_clip_box(P.wire_clip_specs("01b")[0]))
    xb = G._plan(P.wire_clip_box(P.wire_clip_specs("01b")[1]))
    xj = V.rect(xa[0] + 0.6, xa[3] + 0.7, xa[2] - 0.6, xb[1] - 0.7)
    fill_rect(xj[0], xj[1], xj[2], xj[3], (220, 190, 40), r=2, outline=(255, 240, 150), width=1.0)
    # labels inside the big modules
    label_in_box(V.rect(pk[0] + 4, -24.0, pk[3] - 4, 14.0), ["3S 18650 + HW-288", "lifts out +Z", "%s×%s" % (fmt(pk[3] - pk[0]), fmt(pk[4] - pk[1]))],
                 TEAL, 11.5)
    label_in_box(V.rect(esc[0] + 6, esc[4] - 3.6, esc[3] - 6, esc[4] + 0.1), ["30A ESC · motor end aft"], ESC_EDGE, 9.5)
    label_in_box(V.rect(ub[0] + 4, ub[4] - 3.4, ub[3] - 4, ub[4] + 0.1), ["5 V UBEC"], PWRB_EDGE, 9.5)
    label_in_box(V.rect(P.NANO_C[0] - 14, P.NANO_C[1] - 5.6, P.NANO_C[0] + 14, P.NANO_C[1] + 5.6), ["Nano (car)", "USB-C → +X"], PCB_EDGE, 10.5)
    label_in_box(V.rect(ra[0][0] + 1.5, ra[0][1] + 4, ra[1][0] - 1.5, ra[1][1] - 4), ["Ra-02", "433 MHz"], PCB_EDGE, 10.5)
    label_in_box(V.rect(P.REAR_AXLE_X - 21, P.SPUR_Y0 - 0.5, P.REAR_AXLE_X + 21, P.SPUR_Y0 + P.GEAR_WIDTH + 0.5), ["48T spur (Y 15..23)"],
                 GEAR_EDGE, 9.5)
    label_in_box(V.rect(mxh - 13.5, P.MOTOR_PLATE_Y[1] + 3.6, mxh + 13.5, P.MOTOR_PLATE_Y[1] + 14.0), ["RS2205"], INK, 10.0)
    label_in_box(V.rect(sg[0] + 1.5, sg[1] + 5, sg[3] - 1.5, sg[4] - 5), ["SG90"], ESC_EDGE, 10.0)
    label_in_box(V.rect(bx - 5.9, by - 8, bx + 5.9, by + 8), ["MG90S"], ESC_EDGE, 9.0)
    # clip ids
    cr = clip_rects()
    tagpos = {"XT60 bus arch A": ("a1", (cr["XT60 bus arch A"][0] - 1.8, (cr["XT60 bus arch A"][1] + cr["XT60 bus arch A"][3]) / 2), "rm"),
              "XT60 bus arch B": ("a2", (cr["XT60 bus arch B"][0] - 1.8, (cr["XT60 bus arch B"][1] + cr["XT60 bus arch B"][3]) / 2), "rm"),
              "Motor phase comb": ("b", (cr["Motor phase comb"][0] - 1.2, (cr["Motor phase comb"][1] + cr["Motor phase comb"][3]) / 2 + 4.6), "rm"),
              "Servo / brake C-clip fwd": ("c1", ((cr["Servo / brake C-clip fwd"][0] + cr["Servo / brake C-clip fwd"][2]) / 2, cr["Servo / brake C-clip fwd"][1] - 3.4), "mm"),
              "Servo / brake C-clip aft": ("c2", ((cr["Servo / brake C-clip aft"][0] + cr["Servo / brake C-clip aft"][2]) / 2, cr["Servo / brake C-clip aft"][1] - 3.4), "mm"),
              "SPI crossover arch": ("d1", (cr["SPI crossover arch"][2] + 1.2, (cr["SPI crossover arch"][1] + cr["SPI crossover arch"][3]) / 2), "lm"),
              "SPI crossover comb": ("d2", (cr["SPI crossover comb"][2] + 1.2, (cr["SPI crossover comb"][1] + cr["SPI crossover comb"][3]) / 2), "lm"),
              "Nose loom arch": ("e1", ((cr["Nose loom arch"][0] + cr["Nose loom arch"][2]) / 2, cr["Nose loom arch"][3] + 3.4), "mm"),
              "Nose loom C-clip": ("e2", ((cr["Nose loom C-clip"][0] + cr["Nose loom C-clip"][2]) / 2, cr["Nose loom C-clip"][3] + 3.4), "mm")}
    for name, (s, p, anc) in tagpos.items():
        ids[name] = s
        tag(V.x(p[0]), V.y(p[1]), s, CLIP, anc)
    # bundle numbers
    numpos = {"1": (-50.4 - 2.3, -19.0), "2": (-62.4 - 1.0, 18.0), "3": (-5.0, -45.6), "4": (40.0, -46.6),
              "5": (P.NANO_C[0] - 6.0, -17.6), "6": (75.0, 15.4)}
    numcol = {"1": C_HV, "2": C_PH, "3": C_5V, "4": C_3V3, "5": C_SPI, "6": C_SIG}
    for k, p in numpos.items():
        tag(V.x(p[0]), V.y(p[1]), k, numcol[k], "mm", 10.5)
    # callouts
    info = winfo
    box = info["boxes"]

    def rng(n, a):
        b = box[n]
        return "%s..%s" % (fmt(b[a]), fmt(b[a + 3]))
    A = lambda X, Y: (V.x(X), V.y(Y))                                   # noqa: E731
    up = [
        Callout(A(-52.2, 30.2), "a · XT60 bus arches a1 / a2 (01b)",
                "X %s · Y %s / %s · Z 12..%s" % (rng("XT60 bus arch A", 0), rng("XT60 bus arch A", 1), rng("XT60 bus arch B", 1),
                                                fmt(box["XT60 bus arch A"][5])),
                "3.6×1.8 strap tunnels · fence %s · vents %s · 02 foot %s mm" % (fmt(info["fence"]), fmt(info["xvent"]), fmt(info["xmount"])),
                1, CLIP),
        Callout(A(-60.0, 38.0), "b · 3-slot motor phase comb (01b)",
                "X %s · Y %s · Z 12..%s · slots 3.4 → 2.8 pinch" % (rng("Motor phase comb", 0), rng("Motor phase comb", 1),
                                                                       fmt(box["Motor phase comb"][5])),
                "48T spur %s · spur well %s · motor bell %s mm (3D)" % tuple(fmt(v) for v in info["comb"]), 0, CLIP),
        Callout(A(12.0, 39.0), "16 AWG ESC pair rides the ESC top edge",
                "ESC capacitor end forward · Z %s, %s mm under the hatch" % (fmt(esc[5]), fmt(9.45)), None, 1, C_HV),
        Callout(A(34.6, 7.5), "d · SPI crossover arch d1 + comb d2 (01a)",
                "X %s · Y %s / %s · Z ≤ %s (deck %s)" % (rng("SPI crossover arch", 0), rng("SPI crossover arch", 1),
                                                              rng("SPI crossover comb", 1), fmt(box["SPI crossover comb"][5]),
                                                              fmt(P.CAM_BOARD[2])),
                "M3 %s · Ø5.5 standoff %s · 433 MHz zone %s mm" % (fmt(info["m3"][0], 2), fmt(info["m3"][1], 2), fmt(info["ant"])),
                0, CLIP),
        Callout(A(96.0, 14.6), "e · nose loom arch e1 + C-clip e2 (01a)",
                "X %s / %s · Y %s · top Z %s" % (rng("Nose loom arch", 0), rng("Nose loom C-clip", 0), rng("Nose loom C-clip", 1),
                                                fmt(box["Nose loom C-clip"][5])),
                "±21° steer sweep %s · tie rod/horn %s · nose wall %s mm" % (fmt(info["steer"]), fmt(info["link"]), fmt(info["nose"])),
                1, CLIP),
        Callout(A(151.0, 12.0), "HC-SR04 D%s/D%s · V-156 D%s · A0 LEDs" % (pin(cfg, "PIN_US_TRIG")[1:], pin(cfg, "PIN_US_ECHO")[1:],
                                                                        pin(cfg, "PIN_BUMPER")[1:]),
                "nose loom → 10 nose bay", None, 0, C_SIG),
    ]
    dn = [
        Callout(A(-63.8, -34.5), "c · SG90 + brake LED C-clips c1 / c2 (01b)",
                "X %s & %s · Y %s · top Z %s" % (rng("Servo / brake C-clip aft", 0), rng("Servo / brake C-clip fwd", 0),
                                                 rng("Servo / brake C-clip fwd", 1), fmt(box["Servo / brake C-clip fwd"][5])),
                "5.0 mm snap channel · %s D6 + %s A1 → 15 bracket" % (pin(cfg, "PIN_SPOILER_SERVO"), pin(cfg, "PIN_BRAKE_LED")),
                1, CLIP),
        Callout(A(-100.0, -30.0), "SG90 / A1 loom → 15 bracket (−Y lane)",
                "rides UBEC top: Z %s, 21 mm under roof" % fmt(ub[5]), None, 0, C_SIG),
        Callout(A(1.5, -37.5), "3.3 V LDO + 10–100 µF / 100 nF",
                "5 V in → 3.3 V → Ra-02 VCC (caps at the module)", None, 1, C_3V3),
        Callout(A(ub[3] + 2.0, ub[1] + 4.0), "UBEC 5 V → Nano 5V pin (NOT VIN)",
                "also MG90S, SG90, HC-SR04 · common GND", None, 0, C_5V),
        Callout(A(nano["D3"][0], nano["D3"][1]), "RED BEC WIRE FROM ESC MUST BE CUT!",
                "ESC lead: signal → %s, black → GND, red = CUT (UBEC is the only 5 V)" % pin(cfg, "PIN_ESC"), None, 1, RED, warn=True),
        Callout(A(P.NANO_C[0] + 15.0, -24.0), "1k / 2k dividers on SCK MOSI NSS RST",
                "D13 D11 D10 D9 → 3.3 V · MISO D12 / DIO0 D2 direct", None, 0, C_SPI),
    ]
    xlim = (x0p + 12, x1p - 12)
    band_up = {0: top - 62, 1: top - 120}
    band_dn = {0: V.y(CAR_Y[0]) + 14, 1: V.y(CAR_Y[0]) + 64}
    place_callouts(up, band_up, 1, xlim)
    place_callouts(dn, band_dn, -1, xlim)
    draw_callouts(up + dn)
    # scale bar
    yb = y1p - 22
    xb0 = x0p + 22
    line([(xb0, yb), (xb0 + 50 * sc, yb)], INK, 1.4)
    for k in range(6):
        line([(xb0 + 10 * k * sc, yb - 4), (xb0 + 10 * k * sc, yb + 4)], INK, 1.0)
    text(xb0 + 50 * sc + 10, yb, "50 mm · 1 mm = %s px · +X fwd, +Y left  ·  Ra-02: 433 MHz antenna on BEFORE power, SPI enters from −Y" % fmt(sc, 2), 11, INK_SOFT, "mono", anchor="lm")
    text(x1p - 14, yb, "orange = printed clips · hatched red = 48T spur well + 5 mm keep-out · pink = ±21° knuckle / arm sweep",
         11, INK_DIM, "regular", anchor="rm")
    return runs, V


# ----------------------------------------------------------------------------
# panel 2: controller
# ----------------------------------------------------------------------------
def ctrl_panel(cfg, winfo):
    x0p, y0p, x1p, y1p = 1568, 92, 2384, 1012
    panel(x0p, y0p, x1p, y1p, "2  CONTROLLER HARNESS  (16, top-down)", "floor cleats f1–f5 · lid parts dashed")
    sc = 3.62
    xr = (-94.0, 94.0)
    yr = (-63.0, 64.0)
    px0 = x0p + (x1p - x0p - (xr[1] - xr[0]) * sc) / 2.0
    top = y0p + 186
    V = View(px0, xr[0], top + yr[1] * sc, sc)
    grid(V, xr[0], xr[1], yr[0], yr[1])
    shell = P.controller_bottom()
    floor = [t for t in shell if max(p[2] for p in t) <= P.CTRL_FLOOR + 1e-6]
    outer = [V.pt(p) for p in P._ctrl_ring(0.0)]
    inner = [V.pt(p) for p in P._ctrl_ring(-P.CTRL_WALL)]
    alpha_poly(outer, CHASSIS, 70, outline=CHASSIS_EDGE, width=1.6)
    alpha_poly(inner, PANEL, 160, outline=(120, 136, 160), width=1.0)
    for x, y in P.CTRL_BOSS:
        circle(V.x(x), V.y(y), 4.0 * sc, outline=PRINT_EDGE, fill=(110, 70, 30), width=1.0)
        circle(V.x(x), V.y(y), 1.3 * sc, fill=HOLE)
    for w in ("ctrl_nano", "ctrl_ra02"):
        for _k, b in P.pcb_cradle_boxes(P.pcb_cradle_spec(w)):
            rect_px(V, (b[0], b[1], b[3], b[4]), PRINT, 160)
    # notches
    for (x, w, _z), lab in ((P.CTRL_USB, "USB-C"), (P.CTRL_SMA, "SMA")):
        yt = P._top_edge_y(x)
        rect_px(V, (x - w / 2, yt - P.CTRL_WALL - 0.4, x + w / 2, yt + 0.6), HOLE, 255, outline=(220, 220, 220), width=1.0)
    # lid-mounted parts (dashed)
    cx, cy = P.TFT_C
    tw, th = P.TFT_WINDOW
    rect_px(V, (cx - 49.0, cy - 27.5, cx + 49.0, cy + 27.5), C_D2, 0, outline=C_D2, width=1.1, dash=(6, 4))
    rect_px(V, (cx - tw / 2, cy - th / 2, cx + tw / 2, cy + th / 2), C_D2, 10, outline=(90, 120, 170), width=0.8, dash=(3, 4))
    hx = P.TFT_HEADER_X
    rect_px(V, (hx - 1.27, cy - 17.8, hx + 1.27, cy + 17.8), C_D2, 90, outline=C_D2, width=1.0)
    bw, bh = P.BEZEL_WINDOW
    rect_px(V, (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2), C_D1, 20, outline=C_D1, width=1.1, dash=(4, 3))
    sx, sy = P.CTRL_STICK
    kw, kh = P.CTRL_STICK_PCB
    rect_px(V, (sx - kw / 2, sy - kh / 2, sx + kw / 2, sy + kh / 2), PCB, 60, outline=PCB_EDGE, width=1.1, dash=(5, 3))
    circle(V.x(sx), V.y(sy), 10.0 * sc, outline=(150, 160, 175), width=1.0)
    kx = sx + kw / 2 + 1.5
    for k in range(5):
        dot(V.x(kx), V.y(sy - 5.08 + k * 2.54), 1.9, (230, 240, 230))
    px, py = P.CTRL_POT
    circle(V.x(px), V.y(py), 8.0 * sc, outline=(150, 160, 175), width=1.0)
    for k in (-1, 0, 1):
        dot(V.x(px - 9.0), V.y(py + 1.0 + k * 5.0), 1.9, (230, 240, 230))
    tx, ty = P.CTRL_TOGGLE
    circle(V.x(tx), V.y(ty), 4.2 * sc, outline=(150, 160, 175), width=1.0)
    ldo = ldo_ctrl()
    rect_px(V, ldo, PWRB, 60, outline=PWRB_EDGE, width=1.1, dash=(4, 3))
    # boards
    nb = (P.CTRL_NANO[0] - P.NANO_PCB[0] / 2, P.CTRL_NANO[1] - P.NANO_PCB[1] / 2, P.CTRL_NANO[0] + P.NANO_PCB[0] / 2,
          P.CTRL_NANO[1] + P.NANO_PCB[1] / 2)
    rect_px(V, nb, PCB, 170, outline=PCB_EDGE, width=1.1)
    rp = P.cradle_pocket(P.pcb_cradle_spec("ctrl_ra02"))[0]
    rect_px(V, (rp[0] + 0.25, rp[1] + 0.25, rp[2] - 0.25, rp[3] - 0.25), PCB, 170, outline=PCB_EDGE, width=1.1)
    nano = nano_pins(P.CTRL_NANO, -1)
    for _n, (x, y) in nano.items():
        dot(V.x(x), V.y(y), 1.4, (210, 230, 210))
    # clips
    m = V.m3
    for sp in P.wire_clip_specs("16"):
        paint_mask(mesh_mask(P.wire_clip(sp), m), CLIP, 235, edge=CLIP_EDGE, edge_w=2)
    runs = ctrl_runs()
    for r in runs:
        draw_run(V, r)
    label_in_box(V.rect(nb[0] + 9.0, nb[1] + 4.6, nb[2] - 9.0, nb[3] - 4.6), ["Nano (ctrl)", "USB-C → −X"], PCB_EDGE, 10.0)
    label_in_box(V.rect(rp[0] + 1.0, rp[1] + 6.0, rp[2] - 1.0, rp[3] - 6.0), ["Ra-02"], PCB_EDGE, 10.0)
    cr = clip_rects()
    tagpos = {"Ctrl SPI arch": ("f1", (cr["Ctrl SPI arch"][0] - 1.0, cr["Ctrl SPI arch"][1] - 2.4), "rm"),
              "Ctrl front C-clip": ("f2", (cr["Ctrl front C-clip"][0] - 1.4, (cr["Ctrl front C-clip"][1] + cr["Ctrl front C-clip"][3]) / 2), "rm"),
              "Ctrl front arch": ("f3", (cr["Ctrl front arch"][2] + 1.4, (cr["Ctrl front arch"][1] + cr["Ctrl front arch"][3]) / 2), "lm"),
              "Ctrl USB-C strain relief": ("f4", (cr["Ctrl USB-C strain relief"][2] + 1.4, (cr["Ctrl USB-C strain relief"][1] + cr["Ctrl USB-C strain relief"][3]) / 2), "lm"),
              "Ctrl IPEX hook": ("f5", (cr["Ctrl IPEX hook"][2] + 1.4, (cr["Ctrl IPEX hook"][1] + cr["Ctrl IPEX hook"][3]) / 2), "lm")}
    for name, (s, p, anc) in tagpos.items():
        tag(V.x(p[0]), V.y(p[1]), s, CLIP, anc)
    numpos = {"U": (-47.0, 41.5), "5": (-20.0, 37.4), "4": (6.4, 6.6), "6": (-12.0, -11.6), "R": (37.5, 52.0)}
    numcol = {"U": C_USB, "5": C_SPI, "4": C_3V3, "6": C_AN, "R": C_RF}
    for k, p in numpos.items():
        tag(V.x(p[0]), V.y(p[1]), k, numcol[k], "mm", 10.5)
    box = winfo["boxes"]
    A = lambda X, Y: (V.x(X), V.y(Y))                                    # noqa: E731

    def rng(n, a):
        b = box[n]
        return "%s..%s" % (fmt(b[a]), fmt(b[a + 3]))
    up = [
        Callout(A(-34.0, 55.2), "f4 · USB-C strain relief",
                "X %s · Y %s · top Z %s" % (rng("Ctrl USB-C strain relief", 0), rng("Ctrl USB-C strain relief", 1),
                                           fmt(box["Ctrl USB-C strain relief"][5])), "power-bank lead on top + strap", 1, CLIP),
        Callout(A(10.5, 28.0), "f1 · SPI + 3.3 V arch",
                "X %s · Y %s · Z %s" % (rng("Ctrl SPI arch", 0), rng("Ctrl SPI arch", 1), rng("Ctrl SPI arch", 2)),
                "D9–D13 + D%s via 1k/2k" % pin(cfg, "PIN_LORA_DIO0")[1:], 0, CLIP),
        Callout(A(34.0, 48.5), "f5 · IPEX pigtail hook → SMA",
                "X %s · Y %s · Z %s" % (rng("Ctrl IPEX hook", 0), rng("Ctrl IPEX hook", 1), rng("Ctrl IPEX hook", 2)),
                "antenna on BEFORE power", 1, CLIP),
        Callout(A(P.TFT_HEADER_X, 37.8), "Stage 2 · 3.5\" TFT 14-pin SPI",
                "CS %s · DC %s · RST %s" % (pin(cfg, "TFT_CS"), pin(cfg, "TFT_DC"), pin(cfg, "TFT_RST")),
                "SCK %s · MOSI %s (shared bus)" % (pin(cfg, "PIN_LORA_SCK"), pin(cfg, "PIN_LORA_MOSI")), 0, C_D2),
    ]
    dn = [
        Callout(A(kx, sy - 5.08), "KY-023 · 5 pins point +X",
                "VRy→%s  VRx→%s  SW→%s" % (pin(cfg, "PIN_JOY_Y"), pin(cfg, "PIN_JOY_X"), pin(cfg, "PIN_JOY_BTN")), "+5V, GND", 0, C_AN),
        Callout(A(-30.0, -11.9), "f2 · KY-023 C-clip",
                "X %s · Y %s" % (rng("Ctrl front C-clip", 0), rng("Ctrl front C-clip", 1)),
                "Z %s" % rng("Ctrl front C-clip", 2), 1, CLIP),
        Callout(A(24.0, -12.5), "f3 · front arch (pot + 5 V)",
                "X %s · Y %s" % (rng("Ctrl front arch", 0), rng("Ctrl front arch", 1)),
                "Z %s" % rng("Ctrl front arch", 2), 1, CLIP),
        Callout(A(px - 9.0, py - 4.0), "B1K pot wiper → %s" % pin(cfg, "PIN_POT"), "ends: 5V / GND", None, 0, C_AN),
        Callout(A(-3.0, 4.0), "3.3 V LDO + caps (alloc.)", "Nano 5V → LDO → Ra-02", None, 0, C_3V3),
    ]
    xlim = (x0p + 12, x1p - 12)
    band_up = {0: top - 62, 1: top - 122}
    band_dn = {0: V.y(yr[0]) + 14, 1: V.y(yr[0]) + 66}
    place_callouts(up, band_up, 1, xlim)
    place_callouts(dn, band_dn, -1, xlim)
    draw_callouts(up + dn)
    mode = cfg["DISPLAY_MODE"]
    stage1 = "OLED SSD1306: SDA %s · SCL %s (default DISPLAY_MODE)" % (pin(cfg, "OLED_I2C_SDA"), pin(cfg, "OLED_I2C_SCL"))
    yb = y1p - 70
    text(x0p + 16, yb, "Stage 1 (bezel 18, teal): " + stage1, 11, C_D1, "regular")
    text(x0p + 16, yb + 18, "or 5461AS via 74HC595 / 3-digit direct (see firmware/controller/config.h, DISPLAY_MODE = %s)" % mode,
         11, INK_DIM, "regular")
    text(x0p + 16, yb + 36, "Stage 2 TFT harness (dashed blue) runs at lid level, Z 20–27, above the floor cleats", 11, INK_DIM, "regular")
    return runs, V


# ----------------------------------------------------------------------------
# panel 3: pinout + wire spec matrix, legend, clip schedule, checks
# ----------------------------------------------------------------------------
def matrix_rows(car, ctl):
    p = lambda n: pin(car, n)                                            # noqa: E731
    q = lambda n: pin(ctl, n)                                            # noqa: E731
    R = []
    R.append(("CAR  (firmware/car/config.h)",))
    R += [
        (C_HV, "Battery + / − (P+ P−)", "—", "HW-288 → XT60 → ESC + UBEC", "14 AWG pack / 16 AWG ESC / 20 AWG UBEC", "a1 a2 arches; ESC pair on ESC top edge"),
        (C_PH, "Motor phases A / B / C", "—", "30A ESC (aft end) → RS2205", "3 × 16 AWG silicone, heat-shrunk", "b comb, ≥ 5 mm off 48T spur well"),
        (C_5V, "5 V regulated rail", "5V", "UBEC → Nano 5V (not VIN), servos, HC-SR04", "20–22 AWG; ESC red BEC wire CUT", "UBEC top edge, c1 c2, e1 e2"),
        (C_3V3, "3.3 V LoRa supply", "—", "LDO (5 V in) → Ra-02 VCC", "22–24 AWG + 10–100 µF / 100 nF", "−Y strip → d1 d2 (away from HV)"),
        (C_SPI, "LoRa SCK / MOSI", "%s / %s" % (p("PIN_LORA_SCK"), p("PIN_LORA_MOSI")), "Nano → Ra-02", "26 AWG Dupont, 1k / 2k divider", "d1 arch + d2 comb"),
        (C_SPI, "LoRa NSS / RST", "%s / %s" % (p("PIN_LORA_NSS"), p("PIN_LORA_RST")), "Nano → Ra-02", "26 AWG Dupont, 1k / 2k divider", "d1 arch + d2 comb"),
        (C_SPI, "LoRa MISO / DIO0", "%s / %s" % (p("PIN_LORA_MISO"), p("PIN_LORA_DIO0")), "Ra-02 → Nano", "26 AWG Dupont, direct", "d1 arch + d2 comb"),
        (C_SIG, "ESC throttle", p("PIN_ESC"), "Nano → ESC signal", "ESC lead: sig + GND, red cut", "d1 arch → ESC capacitor end"),
        (C_SIG, "Bumper V-156-1C25", p("PIN_BUMPER"), "NO → Nano, COM → GND", "26 AWG pair, INPUT_PULLUP", "e1 e2 nose loom"),
        (C_SIG, "Steering MG90S", p("PIN_STEER_SERVO"), "Nano → MG90S", "servo lead, 5 V from UBEC", "−Y strip beside the servo"),
        (C_SIG, "Kamm flap SG90", p("PIN_SPOILER_SERVO"), "Nano → SG90 on 15", "servo extension, 5 V from UBEC", "UBEC top → c1 c2 → −Y lane"),
        (C_SIG, "HC-SR04 TRIG / ECHO", "%s / %s" % (p("PIN_US_TRIG"), p("PIN_US_ECHO")), "Nano ↔ HC-SR04 (+5 V, GND)", "4-wire 26 AWG", "e1 e2 nose loom"),
        (C_SIG, "Headlights / brake LED", "%s / %s" % (p("PIN_HEADLIGHTS"), p("PIN_BRAKE_LED")), "Nano → LEDs", "220 Ω per LED (≈ 8.6 / 14 mA)",
         "A0: e1 e2 · A1: c1 c2"),
        ("CONTROLLER  (firmware/controller/config.h)",),
        (C_USB, "Power-bank 5 V", "USB-C", "power bank → Nano USB-C", "USB-C cable ≥ 1 A", "f4 strain relief at notch X −34"),
        (C_SPI, "LoRa SCK MOSI NSS RST", "%s %s %s %s" % (q("PIN_LORA_SCK"), q("PIN_LORA_MOSI"), q("PIN_LORA_NSS"), q("PIN_LORA_RST")),
         "Nano → Ra-02", "26 AWG, 1k / 2k dividers", "f1 arch"),
        (C_SPI, "LoRa MISO / DIO0", "%s / %s" % (q("PIN_LORA_MISO"), q("PIN_LORA_DIO0")), "Ra-02 → Nano", "26 AWG, direct", "f1 arch"),
        (C_3V3, "3.3 V LoRa supply", "—", "Nano 5V → LDO → Ra-02", "+ 10–100 µF / 100 nF", "f1 arch"),
        (C_AN, "KY-023 VRy / VRx / SW", "%s / %s / %s" % (q("PIN_JOY_Y"), q("PIN_JOY_X"), q("PIN_JOY_BTN")), "joystick (+X pins) → Nano",
         "5-wire 26 AWG (+5 V, GND)", "f2 C-clip"),
        (C_AN, "Speed-limit pot B1K", q("PIN_POT"), "pot wiper → Nano", "3-wire 26 AWG", "f3 arch"),
        (C_RF, "433 MHz antenna", "IPEX", "Ra-02 → SMA bulkhead X 34", "1.13 mm IPEX pigtail", "f5 hook (no tight bends)"),
        (C_D1, "Stage 1 OLED SDA / SCL", "%s / %s" % (q("OLED_I2C_SDA"), q("OLED_I2C_SCL")), "Nano → bezel 18", "4-wire 26 AWG", "up to the lid"),
        (C_D2, "Stage 2 TFT CS / DC / RST", "%s / %s / %s" % (q("TFT_CS"), q("TFT_DC"), q("TFT_RST")), "Nano → 14-pin header X 46",
         "Dupont F-F, shares SCK / MOSI", "lid level, above the cleats"),
    ]
    return R


def wrap(s, size, style, avail):
    if tsize(s, size, style)[0] <= avail:
        return [s]
    words, lines, ln = s.split(" "), [], ""
    for w_ in words:
        t = (ln + " " + w_).strip()
        if ln and tsize(t, size, style)[0] > avail:
            lines.append(ln)
            ln = w_
        else:
            ln = t
    lines.append(ln)
    for l_ in lines:
        assert tsize(l_, size, style)[0] <= avail, "cell too wide: %s" % l_
    return lines


def matrix(car, ctl, x0, y0, x1):
    rows = matrix_rows(car, ctl)
    cols = [("", 0.0), ("SIGNAL", 0.018), ("ARDUINO PIN", 0.185), ("FROM → TO", 0.285), ("WIRE GAUGE / PROTECTION", 0.52),
            ("ROUTING CLIP / CORRIDOR", 0.76)]
    wdt = x1 - x0
    cx = [x0 + 6 + f * (wdt - 12) for _n, f in cols] + [x1 - 4]
    y = y0
    fill_rect(x0, y, x1, y + 22, (34, 48, 68), r=4)
    for (name, _f), xx in zip(cols, cx):
        if name:
            text(xx + 2, y + 11, name, 10.5, (150, 210, 255), "bold", anchor="lm")
    y += 25
    alt = False
    for r in rows:
        if len(r) == 1:
            fill_rect(x0, y, x1, y + 19, (26, 36, 50), r=3)
            text(x0 + 10, y + 9.5, r[0], 10.5, (255, 206, 120), "bold", anchor="lm")
            y += 21
            continue
        alt = not alt
        col = r[0]
        cells = r[1:]
        laid = []
        for i, s in enumerate(cells):
            sz, st = (11, "semibold") if i == 0 else (10.5, "mono") if i in (1, 4) else (10.5, "regular")
            laid.append((wrap(s, sz, st, cx[i + 2] - cx[i + 1] - 8), sz, st, cx[i + 1], i))
        n = max(len(l_[0]) for l_ in laid)
        h = 5 + 13.5 * n
        if alt:
            fill_rect(x0, y, x1, y + h, (24, 31, 42))
        fill_rect(cx[0] + 2, y + h / 2 - 3, cx[0] + 18, y + h / 2 + 3, col, r=2)
        for lines, sz, st, xx, i in laid:
            c = INK if i == 0 else ((255, 236, 160) if i == 1 else (INK_SOFT if i < 4 else (255, 196, 140)))
            for k, s in enumerate(lines):
                text(xx + 2, y + 2.5 + 6.75 + 13.5 * k, s, sz, c, st, anchor="lm")
        y += h + 1
    for xx in cx[2:-1]:
        line([(xx - 3, y0 + 2), (xx - 3, y)], (52, 64, 84), 0.7)
    return y


def legend(x0, y0, x1):
    items = [(C_HV, "1  14–16 AWG battery bus (+ red / − black)"), (C_PH, "2  3 × 16 AWG motor phases"),
             (C_5V, "3  5 V rail (UBEC / USB-C)"), (C_3V3, "4  3.3 V LDO rail"),
             (C_SPI, "5  LoRa SPI + 1k / 2k dividers"), (C_SIG, "6  PWM / sensor / LED / analog looms"),
             (C_RF, "R  IPEX 433 MHz coax (dashed)"), (C_D2, "Stage 2 TFT · teal = Stage 1 display")]
    text(x0, y0, "COLOUR CODE", 12, TITLE, "bold")
    y = y0 + 22
    colw = (x1 - x0) / 2.0
    for i, (col, lab) in enumerate(items):
        cx = x0 + (i % 2) * colw
        cy = y + (i // 2) * 19
        line([(cx, cy + 8), (cx + 26, cy + 8)], (8, 10, 14), 5.0)
        line([(cx, cy + 8), (cx + 26, cy + 8)], col, 3.4)
        text(cx + 34, cy + 8, lab, 10.5, INK_SOFT, "regular", anchor="lm")
    return y + 4 * 19


def clip_schedule(x0, y0, x1, winfo):
    text(x0, y0, "PRINTED CLIP SCHEDULE  (parts.wire_clip_specs, Z = top)", 12, TITLE, "bold")
    y = y0 + 22
    ids = {"XT60 bus arch A": "a1", "XT60 bus arch B": "a2", "Motor phase comb": "b", "Servo / brake C-clip fwd": "c1",
           "Servo / brake C-clip aft": "c2", "SPI crossover arch": "d1", "SPI crossover comb": "d2", "Nose loom arch": "e1",
           "Nose loom C-clip": "e2", "Ctrl SPI arch": "f1", "Ctrl front C-clip": "f2", "Ctrl front arch": "f3",
           "Ctrl USB-C strain relief": "f4", "Ctrl IPEX hook": "f5"}
    kinds = {"arch": "zip-tie arch", "comb": "comb", "cclip": "snap C-clip"}
    for sp in P.wire_clip_specs():
        b = P.wire_clip_box(sp)
        s = "%-3s %-3s %-12s X %6s..%-6s Y %6s..%-6s Z %s" % (ids[sp["name"]], sp["part"], kinds[sp["kind"]] if sp["name"] != "Ctrl IPEX hook" else "coax hook",
                                                           fmt(b[0]), fmt(b[3]), fmt(b[1]), fmt(b[4]), fmt(b[5]))
        text(x0, y, s, 10.2, INK_SOFT, "mono")
        y += 15.5
    return y


def checks_block(x0, y0, x1, rows):
    text(x0, y0, "ROUTING + CLIP CHECKS  (this script · generate_stl.wire_clip_checks)", 12, TITLE, "bold")
    y = y0 + 21
    for name, val, ok in rows:
        fill_rect(x0, y, x0 + 36, y + 15, (20, 60, 36) if ok else (80, 20, 24), r=3)
        text(x0 + 18, y + 7.5, "PASS" if ok else "FAIL", 9.5, GREEN_OK if ok else RED, "monob", anchor="mm")
        text(x0 + 44, y + 7.5, name, 10.2, INK, "regular", anchor="lm")
        text(x1 - 2, y + 7.5, val, 10.2, GREEN_OK if ok else RED, "mono", anchor="rm")
        y += 17.5
    return y


# ----------------------------------------------------------------------------
def _seg_box(p, q, b):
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
                if a[0] >= b[0] and a[2] <= b[2] and a[1] >= b[1] and a[3] <= b[3] and a[4] == b[4]:
                    continue
                issues.append("text overlap: '%s' / '%s'" % (a[4], b[4]))
    for p, q, owner in LEADERS:
        for b in TEXT_BOXES:
            if b[4] == owner:
                continue
            if _seg_box(p, q, b):
                issues.append("leader of '%s' crosses '%s'" % (owner, b[4]))
    for i in range(len(LEADERS)):
        for j in range(i + 1, len(LEADERS)):
            if _seg_seg(LEADERS[i][0], LEADERS[i][1], LEADERS[j][0], LEADERS[j][1]):
                issues.append("leader of '%s' crosses leader of '%s'" % (LEADERS[i][2], LEADERS[j][2]))
    return issues


def _seg_seg(p1, p2, p3, p4):
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2 = orient(p3, p4, p1), orient(p3, p4, p2)
    d3, d4 = orient(p1, p2, p3), orient(p1, p2, p4)
    return d1 * d2 < 0 and d3 * d4 < 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    car = read_config(CAR_CFG)
    ctl = read_config(CTRL_CFG)
    _rrows, winfo = G.wire_clip_checks()
    clip_rows = [(r[0], r[1], r[3]) for r in _rrows if r[3] is not None]
    background()
    text(28, 20, "FPV-SUPERCAR  ·  PHYSICAL WIRE-ROUTING BLUEPRINT  (car + controller harness through the printed clips)", 25, INK, "bold")
    text(28, 58, "CAD mm, read live from cad/parts.py (meshes, cradles, wire_clip_specs) + generate_stl.wire_clip_checks · pins from "
         "firmware/car/config.h + firmware/controller/config.h · every run is verified to pass THROUGH its clips", 12.5, INK_SOFT)
    runs_car, _Vc = car_panel(car, winfo)
    runs_ctl, _Vk = ctrl_panel(ctl, winfo)
    rrows, res = verify_routes(runs_car, runs_ctl)
    panel(16, 1024, 2384, 1748, "3  PINOUT & WIRE SPEC MATRIX", "pins parsed from the firmware #defines · colour = harness category")
    yend = matrix(car, ctl, 28, 1058, 1648)
    y = legend(1668, 1058, 2372)
    y = clip_schedule(1668, y + 10, 2372, winfo)
    sel = [r for r in clip_rows if r[0].startswith(("XT60", "Phase", "01b clips vs 48T", "01a clips: steer", "Clip walls",
                                                     "16 cleats: case", "Car clips"))]
    y = checks_block(1668, y + 8, 2372, rrows + sel)
    text(W - 28, H - 6, "generated by cad/render_wire_routing.py", 11, INK_DIM, "mono", anchor="rs")
    issues = verify_layout()
    out = img.convert("RGB").resize((W, H), Image.LANCZOS)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.save(OUT, optimize=True)
    print("wrote %s (%d x %d)" % (os.path.relpath(OUT, REPO), W, H))
    print("text boxes: %d, leaders: %d, matrix ends at y %.0f, right column at y %.0f of %d" % (len(TEXT_BOXES), len(LEADERS), yend, y, H))
    fails = 0
    for name, val, ok in rrows:
        print("  %-56s %-22s %s" % (name, val, "PASS" if ok else "FAIL"))
        fails += 0 if ok else 1
    for name, ok in res:
        if not ok:
            print("  ROUTE  %s: NOT THROUGH" % name)
    if fails or issues or yend > 1744 or y > 1744:
        for s in issues:
            print("LAYOUT  " + s)
        if yend > 1744 or y > 1744:
            print("LAYOUT  panel 3 overflows")
        sys.exit(1)
    print("layout: 0 text overlaps, 0 leader crossings")


if __name__ == "__main__":
    main()
