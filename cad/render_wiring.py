#!/usr/bin/env python3
"""Render the fpv-supercar electrical wiring schematic (Pillow only).

    python cad/render_wiring.py      -> docs/images/wiring_diagram.png

Deterministic: the layout is hand-routed on a fixed grid (orthogonal traces,
no crossings) and drawn at 2x, then downsampled for clean anti-aliasing.
Every pin number below mirrors firmware/car/config.h and
firmware/controller/config.h; update both together.
"""
import os

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "docs", "images", "wiring_diagram.png")

W, H = 2400, 1760
S = 2  # supersampling factor

# Palette (matches the slate look of render_previews.py)
SLATE_TOP, SLATE_FLOOR = (40, 47, 59), (11, 13, 17)
PANEL, PANEL_EDGE = (24, 29, 38), (74, 85, 104)
BLOCK, BLOCK_EDGE = (36, 43, 55), (98, 110, 130)
NANO_FILL, NANO_EDGE = (20, 58, 96), (96, 168, 236)
INK, INK_SOFT, INK_DIM = (240, 243, 248), (168, 178, 194), (118, 128, 146)
RED = (238, 64, 52)
BLACK = (14, 14, 18)
BLACK_EDGE = (128, 134, 148)
ORANGE = (255, 150, 0)
CYAN = (0, 214, 255)
BLUE = (72, 140, 255)
GREEN = (70, 214, 98)
YELLOW = (255, 212, 0)
PURPLE = (196, 124, 255)
PHASE = (206, 210, 220)
GND_C = (150, 158, 174)
WARN_BG, WARN_EDGE = (120, 16, 22), (255, 86, 70)

_FONTS = {
    "regular": ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"],
    "bold": ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
    "semibold": ["seguisb.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "black": ["seguibl.ttf", "ariblk.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "mono": ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "LiberationMono-Bold.ttf", "courbd.ttf"],
}
_CACHE = {}


def font(size, style="regular"):
    key = (size, style)
    if key not in _CACHE:
        f = None
        for name in _FONTS[style]:
            try:
                f = ImageFont.truetype(name, size * S)
                break
            except OSError:
                continue
        if f is None:
            try:
                f = ImageFont.load_default(size=size * S)
            except TypeError:
                f = ImageFont.load_default()
        _CACHE[key] = f
    return _CACHE[key]


img = None
d = None


def P(v):
    return int(round(v * S))


def text(x, y, s, size=16, color=INK, style="regular", anchor="la"):
    d.text((P(x), P(y)), s, font=font(size, style), fill=color, anchor=anchor)


def text_w(s, size=16, style="regular"):
    return d.textlength(s, font=font(size, style)) / S


def rect(x0, y0, x1, y1, fill=None, outline=None, width=2, r=8):
    d.rounded_rectangle((P(x0), P(y0), P(x1), P(y1)), radius=P(r), fill=fill, outline=outline, width=P(width))


def dashed_rect(x0, y0, x1, y1, color, width=2, dash=10, gap=7):
    for (ax, ay, bx, by) in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        length = abs(bx - ax) + abs(by - ay)
        sx = (bx - ax) / length if length else 0
        sy = (by - ay) / length if length else 0
        t = 0.0
        while t < length:
            e = min(t + dash, length)
            d.line((P(ax + sx * t), P(ay + sy * t), P(ax + sx * e), P(ay + sy * e)), fill=color, width=P(width))
            t += dash + gap


def wire(pts, color, width=3.5, halo=True):
    pts = [(P(x), P(y)) for x, y in pts]
    if halo:
        d.line(pts, fill=PANEL, width=P(width + 3), joint="curve")
    d.line(pts, fill=color, width=P(width), joint="curve")


def harness(pts, color, width=7):
    """Thick battery-current wire; black wires get a light edge to stay visible."""
    if color == BLACK:
        d.line([(P(x), P(y)) for x, y in pts], fill=BLACK_EDGE, width=P(width + 3), joint="curve")
    d.line([(P(x), P(y)) for x, y in pts], fill=color, width=P(width), joint="curve")


def dot(x, y, color, r=5):
    d.ellipse((P(x - r), P(y - r), P(x + r), P(y + r)), fill=color)


def gnd(x, y, stub=10):
    """Ground symbol hanging from (x, y)."""
    d.line((P(x), P(y), P(x), P(y + stub)), fill=GND_C, width=P(3))
    for i, half in enumerate((12, 8, 4)):
        yy = y + stub + i * 5
        d.line((P(x - half), P(yy), P(x + half), P(yy)), fill=GND_C, width=P(3))


def res_h(x0, x1, y, color, label, lw=60):
    """Horizontal resistor between x0 and x1 on a wire at y (IEC box)."""
    cx = (x0 + x1) / 2
    wire([(x0, y), (cx - lw / 2, y)], color)
    wire([(cx + lw / 2, y), (x1, y)], color)
    rect(cx - lw / 2, y - 9, cx + lw / 2, y + 9, fill=PANEL, outline=color, width=2.5, r=2)
    text(cx, y - 13, label, 14, INK_SOFT, "mono", "ms")


def res_v(x, y0, y1, color, label, lh=40, side="r"):
    cy = (y0 + y1) / 2
    wire([(x, y0), (x, cy - lh / 2)], color)
    wire([(x, cy + lh / 2), (x, y1)], color)
    rect(x - 9, cy - lh / 2, x + 9, cy + lh / 2, fill=PANEL, outline=color, width=2.5, r=2)
    if side == "r":
        text(x + 15, cy, label, 14, INK_SOFT, "mono", "lm")
    else:
        text(x - 15, cy, label, 14, INK_SOFT, "mono", "rm")


def cap_v(x, y, color):
    """Capacitor on a vertical wire starting at y; returns the bottom y."""
    wire([(x, y), (x, y + 8)], color)
    d.line((P(x - 13), P(y + 8), P(x + 13), P(y + 8)), fill=color, width=P(3.5))
    d.line((P(x - 13), P(y + 16), P(x + 13), P(y + 16)), fill=color, width=P(3.5))
    return y + 16


def led_v(x, y, color, fill):
    """LED pointing down, anode at y; returns the cathode y."""
    tri = [(P(x - 11), P(y)), (P(x + 11), P(y)), (P(x), P(y + 18))]
    d.polygon(tri, fill=fill, outline=color)
    d.line((P(x - 11), P(y + 18), P(x + 11), P(y + 18)), fill=color, width=P(3))
    for k in (0, 7):
        ax, ay = x + 13, y + 3 + k
        d.line((P(ax), P(ay), P(ax + 9), P(ay - 6)), fill=fill, width=P(2))
        d.polygon([(P(ax + 9), P(ay - 6)), (P(ax + 4), P(ay - 5)), (P(ax + 8), P(ay - 1))], fill=fill)
    return y + 18


def cut_mark(x, y):
    d.ellipse((P(x - 13), P(y - 13), P(x + 13), P(y + 13)), fill=WARN_BG, outline=WARN_EDGE, width=P(2.5))
    d.line((P(x - 7), P(y - 7), P(x + 7), P(y + 7)), fill=INK, width=P(3.5))
    d.line((P(x - 7), P(y + 7), P(x + 7), P(y - 7)), fill=INK, width=P(3.5))


def warn_icon(x, y, r=14):
    """Drawn warning triangle (no font glyph needed)."""
    tri = [(P(x), P(y - r)), (P(x + r * 1.1), P(y + r * 0.85)), (P(x - r * 1.1), P(y + r * 0.85))]
    d.polygon(tri, fill=YELLOW)
    d.line((P(x), P(y - r * 0.35), P(x), P(y + r * 0.3)), fill=BLACK, width=P(3))
    d.ellipse((P(x - 2), P(y + r * 0.47), P(x + 2), P(y + r * 0.47 + 4)), fill=BLACK)


def nc_mark(x, y, color=INK_DIM):
    d.line((P(x - 6), P(y - 6), P(x + 6), P(y + 6)), fill=color, width=P(3))
    d.line((P(x - 6), P(y + 6), P(x + 6), P(y - 6)), fill=color, width=P(3))


def antenna(x, y_base, y_top, color=INK):
    d.line((P(x), P(y_base), P(x), P(y_top)), fill=color, width=P(3.5))
    for dx in (-15, 15):
        d.line((P(x), P(y_top + 20), P(x + dx), P(y_top)), fill=color, width=P(3.5))
    d.line((P(x - 15), P(y_top), P(x + 15), P(y_top)), fill=color, width=P(3.5))


def tag(x, y, s, color, size=14, anchor="mm"):
    """Pill label with a dark background, used on top of wires."""
    w = text_w(s, size, "mono") + 12
    h = size + 8
    if anchor[0] == "m":
        x0 = x - w / 2
    elif anchor[0] == "l":
        x0 = x
    else:
        x0 = x - w
    rect(x0, y - h / 2, x0 + w, y + h / 2, fill=PANEL, outline=color, width=1.5, r=h / 2)
    text(x0 + w / 2, y, s, size, color, "mono", "mm")


def block(x0, y0, x1, y1, title, subs=(), edge=BLOCK_EDGE, dashed=False, tsize=19, ssize=14):
    rect(x0, y0, x1, y1, fill=BLOCK, outline=None if dashed else edge, width=2.5, r=10)
    if dashed:
        dashed_rect(x0, y0, x1, y1, edge, 2.5)
    text(x0 + 12, y0 + 10, title, tsize, INK, "semibold")
    yy = y0 + 14 + tsize
    for s in subs:
        text(x0 + 12, yy, s, ssize, INK_SOFT)
        yy += ssize + 5


def pin(x, y, label, side, color=INK, size=15):
    """Pin square on a block edge with its label just inside the edge."""
    d.rectangle((P(x - 4), P(y - 4), P(x + 4), P(y + 4)), fill=color)
    if side == "l":
        text(x + 10, y, label, size, color, "mono", "lm")
    elif side == "r":
        text(x - 10, y, label, size, color, "mono", "rm")
    elif side == "t":
        text(x, y + 9, label, size, color, "mono", "mt")
    else:
        text(x, y - 9, label, size, color, "mono", "mb")


def nano(x0, y0, x1, y1, role, chip_lines):
    rect(x0, y0, x1, y1, fill=NANO_FILL, outline=NANO_EDGE, width=3, r=10)
    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2
    text(cx, cy - 58, "ARDUINO", 20, INK, "black", "mm")
    text(cx, cy - 34, "NANO", 20, INK, "black", "mm")
    text(cx, cy - 6, role, 17, NANO_EDGE, "bold", "mm")
    for i, s in enumerate(chip_lines):
        text(cx, cy + 20 + i * 20, s, 13, INK_SOFT, "regular", "mm")


def panel(x0, y0, x1, y1, title, sub):
    rect(x0, y0, x1, y1, fill=PANEL, outline=PANEL_EDGE, width=2, r=14)
    text(x0 + 20, y0 + 14, title, 24, INK, "black")
    text(x0 + 22 + text_w(title, 24, "black") + 14, y0 + 30, sub, 15, INK_SOFT, "regular", "lm")


# ---------------------------------------------------------------------------
# Shared Ra-02 group: 4 dividers + 2 direct lines + Ra-02 + antenna + LDO
# ---------------------------------------------------------------------------
RADIO_ROWS = [  # (Nano pin, Ra-02 pin, divided?)
    ("D13", "SCK", True, 540),
    ("D11", "MOSI", True, 635),
    ("D10", "NSS", True, 730),
    ("D9", "RST", True, 825),
    ("D12", "MISO", False, 915),
    ("D2", "DIO0", False, 975),
]


def radio_group(nx1, rx0, rx1, ldo_y0, ldo_y1, rail_y, cap_y, dio0=True, dio0_note=None):
    """nx1 = Nano right edge, rx0/rx1 = Ra-02 block x range."""
    ry0, ry1 = 445, 1020
    block(rx0, ry0, rx1, ry1, "Ra-02 LoRa", ("SX1278 · 433 MHz", "3.3 V ONLY"), edge=BLUE)
    node_x = rx0 - 65
    for npin, rpin, divided, y in RADIO_ROWS:
        if rpin == "DIO0" and not dio0:
            continue
        if divided:
            res_h(nx1, node_x, y, BLUE, "1 kΩ")
            wire([(node_x, y), (rx0, y)], BLUE)
            dot(node_x, y, BLUE)
            res_v(node_x, y, y + 60, BLUE, "2 kΩ", lh=34)
            gnd(node_x, y + 60, stub=2)
        else:
            wire([(nx1, y), (rx0, y)], BLUE)
            tag((nx1 + node_x) / 2 + 12, y, "direct", BLUE, 13)
        pin(nx1, y, npin, "r", BLUE)
        pin(rx0, y, rpin, "l", BLUE)
    if not dio0:
        y = RADIO_ROWS[-1][3]
        pin(rx0, y, "DIO0", "l", INK_DIM)
        nc_mark(rx0 - 14, y, INK_DIM)
        if dio0_note:
            text(rx0 - 26, y, dio0_note, 13, INK_DIM, "regular", "rm")
    # antenna
    ax = rx1 - 32
    antenna(ax, ry0, ry0 - 62)
    text(ax - 26, ry0 - 46, "433 MHz antenna", 15, INK, "bold", "rm")
    text(ax - 26, ry0 - 26, "fit BEFORE power-up", 13, WARN_EDGE, "semibold", "rm")
    # 3.3 V supply: dedicated LDO -> Ra-02 VCC, bulk + 100 nF cap at the module
    vx = rx0 + 40
    gx = rx1 - 40
    pin(vx, ry1, "3V3", "b", CYAN)
    pin(gx, ry1, "GND", "b", GND_C)
    gnd(gx, ry1, stub=6)
    wire([(vx, ry1), (vx, ldo_y0)], CYAN)
    dot(vx, cap_y, CYAN)
    cx = vx - 65
    wire([(vx, cap_y), (cx, cap_y)], CYAN)
    yb = cap_v(cx, cap_y, CYAN)
    gnd(cx, yb, stub=4)
    text(cx - 22, cap_y + 2, "10–100 µF", 14, CYAN, "mono", "rm")
    text(cx - 22, cap_y + 20, "+ 100 nF", 14, CYAN, "mono", "rm")
    compact = (ldo_y1 - ldo_y0) < 100
    subs = ("AMS1117-3.3 / HT7333",) if compact else ("AMS1117-3.3 / HT7333", "≥ 250 mA, fed from +5 V")
    block(rx0, ldo_y0, rx1, ldo_y1, "3.3 V LDO", subs, edge=CYAN, tsize=17, ssize=13)
    pin(vx, ldo_y0, "", "t", CYAN)
    lx = rx0 + 145
    pin(lx, ldo_y1, "", "b", ORANGE)
    text(lx - 10, ldo_y1 - 14, "VIN", 13, ORANGE, "mono", "rm")
    wire([(lx, ldo_y1), (lx, rail_y)], ORANGE)
    dot(lx, rail_y, ORANGE)
    gnd(rx1 - 14, ldo_y1, stub=4)
    return lx


# ---------------------------------------------------------------------------
# CAR
# ---------------------------------------------------------------------------
def draw_car():
    panel(24, 96, 1192, 1482, "CAR UNIT", "firmware/car/config.h · ATmega328P or LGT8F328P @ 16 MHz")

    # --- power train ----------------------------------------------------
    block(80, 160, 290, 262, "2S / 3S LiPo", ("7.4–12.6 V · XT60",), edge=RED)
    block(380, 160, 660, 262, "30 A Brushless ESC", ("forward-only · 1000–2000 µs",), edge=RED)
    block(780, 160, 1010, 262, "Brushless Motor", ("A2212 1400KV / RS2205",), edge=PHASE)
    harness([(290, 196), (380, 196)], RED)
    harness([(290, 236), (380, 236)], BLACK)
    text(300, 188, "+", 16, RED, "bold", "lb")
    text(300, 228, "−", 16, INK_SOFT, "bold", "lb")
    for i, ph in enumerate("ABC"):
        y = 186 + i * 25
        harness([(660, y), (780, y)], PHASE, width=5)
    text(720, 262, "3-phase A/B/C", 13, INK_SOFT, "regular", "mt")

    # LiPo -> UBEC parallel branch
    harness([(140, 262), (140, 330)], RED)
    harness([(210, 262), (210, 330)], BLACK)
    text(228, 296, "parallel tap at the XT60 lead", 14, INK_SOFT, "regular", "lm")
    block(80, 330, 290, 440, "5 V UBEC (≥ 3 A)", ("LiPo in · 5.0–5.2 V out",), edge=ORANGE)
    pin(80, 418, "+5V OUT", "l", ORANGE)
    gnd(250, 440, stub=6)

    # --- ESC servo lead: GND -> Nano GND, +5V cut, SIG -> D3 ----------------
    nx0, nx1, ny0, ny1 = 520, 760, 470, 1150
    gx, vx, sx = 560, 595, 630
    pin(gx, 262, "GND", "b", GND_C, 13)
    pin(vx, 262, "+5V", "b", RED, 13)
    pin(sx, 262, "SIG", "b", YELLOW, 13)
    wire([(gx, 262), (gx, ny0)], GND_C)
    wire([(vx, 262), (vx, 300)], RED)
    cut_mark(vx, 312)
    wire([(sx, 262), (sx, ny0)], YELLOW)
    tag(sx + 2, 405, "D3 PWM", YELLOW, 13, "lm")
    tag(gx - 2, 405, "signal GND", GND_C, 13, "rm")

    # warning badge
    bx0, by0, bx1, by1 = 680, 286, 1176, 372
    rect(bx0, by0, bx1, by1, fill=WARN_BG, outline=WARN_EDGE, width=3, r=10)
    warn_icon(bx0 + 30, by0 + 24)
    text(bx0 + 52, by0 + 12, "CUT / REMOVE THE ESC RED +5 V WIRE", 19, INK, "black")
    text(bx0 + 16, by0 + 44, "UBEC is the only 5 V source. Never parallel two", 14, (255, 214, 206))
    text(bx0 + 16, by0 + 62, "regulators (OPTO ESCs have no red-wire BEC).", 14, (255, 214, 206))
    wire([(bx0, 318), (vx + 16, 314)], WARN_EDGE, 2.5, halo=False)

    # --- Nano ------------------------------------------------------------
    nano(nx0, ny0, nx1, ny1, "CAR", ["ATmega328P or", "LGT8F328P", "Clock Div = 2", "(16 MHz)"])
    pin(gx, ny0, "GND", "t", GND_C, 14)
    pin(sx, ny0, "D3", "t", YELLOW, 14)

    # +5 V trunk from the UBEC down the left edge
    tx = 50
    wire([(80, 418), (tx, 418), (tx, 1392)], ORANGE, 4.5)

    def tap5(y, x_end, label=None):
        wire([(tx, y), (x_end, y)], ORANGE, 4.5)
        dot(tx, y, ORANGE)

    tap5(505, nx0)
    pin(nx0, 505, "5V", "l", ORANGE)
    tag(330, 505, "UBEC +5 V → Nano 5V pin (NOT VIN)", ORANGE, 13)

    # servos
    def servo(y0, title, sub, npin):
        block(110, y0, 330, y0 + 110, title, (sub,), edge=YELLOW)
        py = y0 + 82
        tap5(py, 110)
        pin(110, py, "+5V", "l", ORANGE)
        pin(330, py, "SIG", "r", YELLOW)
        wire([(330, py), (nx0, py)], YELLOW)
        pin(nx0, py, npin, "l", YELLOW)
        gnd(300, y0 + 110, stub=6)
        return py

    servo(560, "MG90S Steering", "+5V/GND from UBEC", "D5")
    servo(705, "SG90 Kamm Flap", "+5V/GND from UBEC", "D6")

    # HC-SR04
    block(110, 850, 330, 1000, "HC-SR04", ("ultrasonic · 5 V logic",), edge=GREEN)
    tap5(935, 110)
    pin(110, 935, "VCC", "l", ORANGE)
    for name, npin, y in (("TRIG", "D7", 935), ("ECHO", "D8", 970)):
        pin(330, y, name, "r", GREEN)
        wire([(330, y), (nx0, y)], GREEN)
        pin(nx0, y, npin, "l", GREEN)
    gnd(300, 1000, stub=6)

    # V-156-1C25 bumper switch
    block(110, 1040, 330, 1150, "V-156-1C25", ("flex-lip bumper switch",), edge=GREEN)
    pin(330, 1110, "NO", "r", GREEN)
    wire([(330, 1110), (nx0, 1110)], GREEN)
    pin(nx0, 1110, "D4", "l", GREEN)
    tag(425, 1110, "INPUT_PULLUP", GREEN, 12)
    pin(150, 1150, "COM", "b", GND_C, 13)
    gnd(150, 1150, stub=6)
    pin(240, 1150, "NC", "b", INK_DIM, 13)
    wire([(240, 1150), (240, 1166)], INK_DIM, 2.5)
    nc_mark(240, 1172)
    text(254, 1172, "unused", 13, INK_DIM, "regular", "lm")

    # LEDs on A0 / A1, optional DHT22 on A2
    a0x, a1x, a2x = 560, 640, 720
    pin(a0x, ny1, "A0", "b", PURPLE)
    pin(a1x, ny1, "A1", "b", PURPLE)
    pin(a2x, ny1, "A2", "b", GREEN)

    def led_chain(x, y0, fill, label=True):
        res_v(x, y0, y0 + 56, PURPLE, "220 Ω" if label else "", lh=34, side="r")
        yc = led_v(x, y0 + 56, PURPLE, fill)
        gnd(x, yc, stub=4)

    wire([(a0x, ny1), (a0x, 1178), (420, 1178), (420, 1194)], PURPLE)
    wire([(385, 1194), (455, 1194)], PURPLE)
    dot(420, 1194, PURPLE)
    wire([(385, 1194), (385, 1204)], PURPLE)
    wire([(455, 1194), (455, 1204)], PURPLE)
    led_chain(385, 1204, (250, 250, 240), label=False)
    led_chain(455, 1204, (250, 250, 240))
    text(420, 1302, "HEADLIGHTS ×2 · white", 14, INK, "semibold", "mt")
    text(420, 1322, "one 220 Ω per LED", 13, INK_SOFT, "regular", "mt")

    wire([(a1x, ny1), (a1x, 1204)], PURPLE)
    led_chain(a1x, 1204, RED)
    text(a1x + 10, 1302, "BRAKE · red", 14, INK, "semibold", "mt")
    text(a1x + 10, 1322, "≈ 9–14 mA each", 13, INK_SOFT, "regular", "mt")

    block(770, 1200, 940, 1320, "DHT22 (opt.)", ("USE_DHT22 1", "10 kΩ DATA→5V"), edge=GREEN, dashed=True,
          tsize=16, ssize=13)
    wire([(a2x, ny1), (a2x, 1178), (800, 1178), (800, 1200)], GREEN)
    pin(800, 1200, "", "t", GREEN)
    pin(820, 1320, "VCC", "b", ORANGE, 13)
    wire([(820, 1320), (820, 1392)], ORANGE, 4.5)
    dot(820, 1392, ORANGE)
    gnd(910, 1320, stub=4)

    # Ra-02 group (Nano 3V3 pin deliberately unused)
    pin(nx1, 1060, "3V3", "r", INK_DIM)
    wire([(nx1, 1060), (nx1 + 22, 1060)], INK_DIM, 2.5)
    nc_mark(nx1 + 30, 1060)
    text(nx1 + 42, 1060, "NC (weak)", 13, INK_DIM, "regular", "lm")
    lx = radio_group(nx1, 960, 1150, 1200, 1320, 1392, 1098)

    # bottom +5 V rail
    wire([(tx, 1392), (lx, 1392)], ORANGE, 4.5)
    text(70, 1380, "+5 V RAIL (from UBEC)", 14, ORANGE, "bold", "lb")

    # footer rules
    gnd(48, 1418, stub=0)
    text(68, 1424, "Every ground symbol is ONE common ground: LiPo− · ESC · UBEC · Nano · Ra-02 · servos · HC-SR04 · switch · LEDs.",
         14, INK_SOFT, "regular", "lm")
    text(40, 1452, "Servos take +5 V from the UBEC rail, never from a Nano pin. Optional: 470–1000 µF across the servo 5 V/GND; "
         "10 kΩ D3→GND.", 14, INK_SOFT, "regular", "lm")


# ---------------------------------------------------------------------------
# CONTROLLER
# ---------------------------------------------------------------------------
def draw_controller():
    panel(1208, 96, 2376, 1246, "HANDHELD CONTROLLER", "firmware/controller/config.h · default DISPLAY_OLED_SSD1306")
    nx0, nx1, ny0, ny1 = 1720, 1960, 470, 1020

    # power bank -> (optional switch) -> Nano USB
    block(1240, 160, 1460, 262, "5 V USB Power Bank", ("≥ 1 A · no low-load auto-off",), edge=ORANGE)
    ux = 1840
    wire([(1460, 211), (1560, 211)], ORANGE, 4.5)
    wire([(1620, 211), (ux, 211), (ux, ny0)], ORANGE, 4.5)
    # SPST toggle symbol (optional)
    dot(1560, 211, ORANGE, 4)
    dot(1620, 211, ORANGE, 4)
    d.line((P(1560), P(211), P(1615), P(190)), fill=ORANGE, width=P(3.5))
    dashed_rect(1548, 176, 1632, 228, INK_DIM, 1.5, 6, 5)
    text(1590, 236, "optional power switch", 13, INK_SOFT, "semibold", "mt")
    text(1590, 254, "= CAD mode-toggle hole", 13, INK_SOFT, "regular", "mt")
    text(1590, 272, "(MTS-102) · NO firmware pin", 13, INK_SOFT, "regular", "mt")
    tag(ux, 330, "USB 5 V", ORANGE, 13)

    nano(nx0, ny0, nx1, ny1, "CONTROLLER", ["ATmega328P or", "LGT8F328P", "16 or 32 MHz"])
    pin(ux, ny0, "USB", "t", ORANGE, 14)

    # +5 V distribution: Nano 5V pin -> bottom rail -> left bus
    rail_y = 1212
    bus_x = 1250
    v5x, g5x = 1915, 1950
    pin(v5x, ny1, "5V", "b", ORANGE, 14)
    wire([(v5x, ny1), (v5x, rail_y)], ORANGE, 4.5)
    dot(v5x, rail_y, ORANGE)
    pin(g5x, ny1 - 0, "", "b", GND_C)
    gnd(g5x, ny1, stub=6)

    # KY-023 joystick
    block(1290, 450, 1520, 700, "KY-023 Joystick", ("header: GND +5V VRx VRy SW", "Y = throttle · X = steering",
                                                     "click / double / long press"), edge=GREEN, ssize=13)
    rows = (("VRy", "A0", 575, "throttle"), ("VRx", "A1", 620, "steering"), ("SW", "D3", 665, "INPUT_PULLUP"))
    for name, npin, y, note in rows:
        pin(1520, y, name, "r", GREEN)
        wire([(1520, y), (nx0, y)], GREEN)
        pin(nx0, y, npin, "l", GREEN)
        tag(1620, y, note, GREEN, 12)
    pin(1290, 620, "+5V", "l", ORANGE)
    wire([(bus_x, 620), (1290, 620)], ORANGE, 4.5)
    dot(bus_x, 620, ORANGE)
    pin(1330, 700, "GND", "b", GND_C, 13)
    gnd(1330, 700, stub=6)

    # speed pot
    block(1290, 760, 1520, 900, "10 kΩ Speed Pot", ("linear B10K · 30–100 %", "ECO / SPORT / RACE"), edge=GREEN, ssize=13)
    pin(1520, 862, "WIPER", "r", GREEN)
    wire([(1520, 862), (nx0, 862)], GREEN)
    pin(nx0, 862, "A2", "l", GREEN)
    tag(1620, 862, "speed limit", GREEN, 12)
    pin(1290, 862, "+5V", "l", ORANGE)
    wire([(bus_x, 862), (1290, 862)], ORANGE, 4.5)
    dot(bus_x, 862, ORANGE)
    pin(1330, 900, "GND", "b", GND_C, 13)
    gnd(1330, 900, stub=6)
    wire([(bus_x, 620), (bus_x, rail_y)], ORANGE, 4.5)

    # OLED (default display)
    ox0, oy0, ox1, oy1 = 1590, 1062, 1860, 1176
    rect(ox0, oy0, ox1, oy1, fill=BLOCK, outline=PURPLE, width=2.5, r=10)
    text(ox0 + 12, oy0 + 46, "0.96\" SSD1306 OLED", 17, INK, "semibold")
    text(ox0 + 12, oy0 + 70, "DEFAULT · I²C 0x3C", 13, INK_SOFT)
    for name, npin, x in (("SDA", "A4", 1760), ("SCL", "A5", 1820)):
        pin(nx0 + (x - nx0), ny1, npin, "b", PURPLE, 14)
        wire([(x, ny1), (x, oy0)], PURPLE)
        pin(x, oy0, name, "t", PURPLE, 13)
    pin(1630, oy1, "VCC", "b", ORANGE, 13)
    wire([(1630, oy1), (1630, rail_y)], ORANGE, 4.5)
    dot(1630, rail_y, ORANGE)
    pin(1700, oy1, "GND", "b", GND_C, 13)
    gnd(1700, oy1, stub=4)

    # Ra-02 group + LDO
    lx = radio_group(nx1, 2160, 2350, 1090, 1176, rail_y, 1046)
    wire([(bus_x, rail_y), (lx, rail_y)], ORANGE, 4.5)
    text(1268, rail_y - 10, "+5 V (USB)", 13, ORANGE, "bold", "lb")


# ---------------------------------------------------------------------------
# Reference boxes + legend
# ---------------------------------------------------------------------------
def draw_reference():
    # Alternate displays
    x0, y0, x1, y1 = 1208, 1262, 1830, 1736
    rect(x0, y0, x1, y1, fill=PANEL, outline=PANEL_EDGE, width=2, r=14)
    text(x0 + 18, y0 + 14, "ALTERNATE DISPLAYS", 20, INK, "black")
    text(x0 + 18 + text_w("ALTERNATE DISPLAYS", 20, "black") + 12, y0 + 27, "set DISPLAY_MODE in controller/config.h",
         13, INK_SOFT, "regular", "lm")
    entries = [
        ("B · 1.8\" ST7735 TFT", "DISPLAY_TFT_ST7735", PURPLE, [
            "CS→D7  DC(A0/RS)→D8  RST→D6   (each via 1k/2k divider)",
            "SDA→D11 node  SCK→D13 node  (share the Ra-02 3.3 V divider",
            "outputs) · VCC 5V · LED/BL per module · D2 DIO0, D3 SW unchanged",
        ]),
        ("C · 5461AS 3-digit direct", "DISPLAY_7SEG_3DIGIT", YELLOW, [
            "a b c d e f g → D4 D5 D6 D7 D8 A3 A4   (1 kΩ on EVERY segment)",
            "DIG1→D2  DIG2→D3  DIG3→A5  (digit 4 unused, no resistor on digits)",
            "Ra-02 DIO0 NOT wired (polled) · SW→A6 + 10 kΩ A6→5V",
        ]),
        ("D · 5461AS 4-digit + 74HC595", "DISPLAY_7SEG_5461AS", GREEN, [
            "DS→D4  SH_CP→D5  ST_CP→D6 · QA..QG→a..g via 1 kΩ · OE→GND MR→5V",
            "DIG1→D7  DIG2→D8  DIG3→A3  DIG4→A4 · D2 DIO0, D3 SW unchanged",
            "5461AS pins: DIG1-4 = 12 9 8 6 · a-g,dp = 11 7 4 2 1 10 5 3",
        ]),
    ]
    yy = y0 + 54
    for title, mode, color, lines in entries:
        rect(x0 + 16, yy, x0 + 22, yy + 106, fill=color, r=2)
        text(x0 + 34, yy, title, 17, INK, "semibold")
        text(x1 - 18, yy + 3, mode, 13, color, "mono", "ra")
        for i, s in enumerate(lines):
            text(x0 + 34, yy + 30 + i * 28, s, 14, INK_SOFT, "mono")
        yy += 132
    text(x0 + 18, y1 - 24, "Only ONE display at a time. Re-wire D2/D3 before flashing mode C.", 14, WARN_EDGE, "semibold", "lm")

    # Stage 2
    x0, x1 = 1846, 2376
    rect(x0, y0, x1, y1, fill=PANEL, outline=PANEL_EDGE, width=2, r=14)
    text(x0 + 18, y0 + 14, "STAGE 2 DROP-IN", 20, INK, "black")
    text(x0 + 18 + text_w("STAGE 2 DROP-IN", 20, "black") + 12, y0 + 27, "FPV video · separate system", 13, INK_SOFT,
         "regular", "lm")
    items = [
        ("Car: ESP32-CAM (OV2640)", CYAN, [
            "flat on the rear electronics deck (M3 grid",
            "standoffs) · 5V + GND from the UBEC rail",
            "no wires to the Nano · FPC lens in hatch 11",
        ]),
        ("Controller: ESP32 + 3.5\" TFT", CYAN, [
            "remove bezel 18 → 320×480 SPI TFT on the",
            "4×M3 lid bosses (92×51) · ESP32 on the",
            "Nano M2 pattern · 3.3 V logic: NO dividers",
        ]),
        ("Not in this firmware yet", WARN_EDGE, [
            "Stage 1 Nano + LoRa link stays unchanged;",
            "ESP32 video code is a separate project.",
        ]),
    ]
    yy = y0 + 54
    for title, color, lines in items:
        rect(x0 + 16, yy, x0 + 22, yy + 28 + 24 * len(lines), fill=color, r=2)
        text(x0 + 34, yy, title, 17, INK, "semibold")
        for i, s in enumerate(lines):
            text(x0 + 34, yy + 30 + i * 24, s, 14, INK_SOFT)
        yy += 46 + 24 * len(lines)


def draw_legend():
    x0, y0, x1, y1 = 24, 1498, 1192, 1736
    rect(x0, y0, x1, y1, fill=PANEL, outline=PANEL_EDGE, width=2, r=14)
    text(x0 + 18, y0 + 14, "LEGEND", 20, INK, "black")
    col = [
        [("harness", RED, "LiPo + · 7.4–12.6 V"), ("harness", BLACK, "LiPo − (battery ground)"),
         ("wire", ORANGE, "+5 V · UBEC (car) / USB (ctrl)"), ("wire", CYAN, "+3.3 V · LDO → Ra-02 only"),
         ("harness", PHASE, "Motor phases A / B / C")],
        [("wire", YELLOW, "PWM · ESC + servos"), ("wire", BLUE, "SPI + DIO0 · Ra-02"),
         ("wire", GREEN, "Sensors & control inputs"), ("wire", PURPLE, "LEDs · I²C / display"),
         ("gnd", GND_C, "Common ground (GND)")],
    ]
    for ci, items in enumerate(col):
        bx = x0 + 22 + ci * 300
        for i, (kind, color, label) in enumerate(items):
            y = y0 + 62 + i * 33
            if kind == "harness":
                harness([(bx, y), (bx + 44, y)], color, 6)
            elif kind == "wire":
                wire([(bx, y), (bx + 44, y)], color, 4)
            else:
                gnd(bx + 22, y - 12, stub=2)
            text(bx + 58, y, label, 14, INK, "regular", "lm")
    # symbols
    sx = x0 + 622
    dot(sx + 10, y0 + 62, ORANGE)
    text(sx + 28, y0 + 62, "junction", 14, INK, "regular", "lm")
    nc_mark(sx + 10, y0 + 95)
    text(sx + 28, y0 + 95, "not connected", 14, INK, "regular", "lm")
    dashed_rect(sx, y0 + 116, sx + 20, y0 + 140, INK_SOFT, 2, 5, 4)
    text(sx + 28, y0 + 128, "optional part", 14, INK, "regular", "lm")
    cut_mark(sx + 10, y0 + 161)
    text(sx + 28, y0 + 161, "cut / remove", 14, INK, "regular", "lm")
    text(sx, y0 + 194, "Pin order grouped by", 13, INK_SOFT, "regular", "lm")
    text(sx, y0 + 212, "function, not header order.", 13, INK_SOFT, "regular", "lm")

    # divider close-up
    cx0, cy0, cx1, cy1 = x0 + 806, y0 + 14, x1 - 14, y1 - 14
    rect(cx0, cy0, cx1, cy1, fill=BLOCK, outline=BLUE, width=2, r=10)
    text(cx0 + 12, cy0 + 10, "5 V → 3.3 V DIVIDER", 16, INK, "semibold")
    text(cx0 + 12, cy0 + 32, "×4 per Ra-02: SCK MOSI NSS RST", 13, INK_SOFT)
    yl = cy0 + 80
    text(cx0 + 12, yl, "Nano", 14, INK, "mono", "lm")
    text(cx0 + 12, yl + 18, "5 V", 13, INK_SOFT, "mono", "lm")
    res_h(cx0 + 56, cx0 + 196, yl, BLUE, "1 kΩ")
    nodex = cx0 + 196
    wire([(nodex, yl), (cx1 - 70, yl)], BLUE)
    dot(nodex, yl, BLUE)
    text(cx1 - 64, yl, "Ra-02", 14, INK, "mono", "lm")
    text(cx1 - 64, yl + 18, "3.33 V", 13, CYAN, "mono", "lm")
    res_v(nodex, yl, yl + 64, BLUE, "2 kΩ", lh=34)
    gnd(nodex, yl + 64, stub=2)
    text(cx0 + 12, cy1 - 30, "5 V × 2k / (1k + 2k) = 3.33 V", 13, INK_SOFT, "mono", "lm")
    text(cx0 + 12, cy1 - 12, "alt 2.2k / 3.3k → 3.0 V", 13, INK_SOFT, "mono", "lm")


def draw_header():
    text(40, 46, "FPV SUPERCAR · ELECTRICAL WIRING SCHEMATIC", 34, INK, "black", "lm")
    text(2360, 34, "Stage 1 · 2 × Arduino Nano @ 5 V · Ra-02 SX1278 433.92 MHz · SF7 / 250 kHz · 10 dBm", 16, INK_SOFT,
         "regular", "rm")
    text(2360, 60, "pin map = firmware/car/config.h + firmware/controller/config.h · generated by cad/render_wiring.py", 14,
         INK_DIM, "regular", "rm")


def main():
    global img, d
    grad = Image.linear_gradient("L").resize((W * S, H * S))
    img = ImageOps.colorize(grad, SLATE_TOP, SLATE_FLOOR).convert("RGB")
    d = ImageDraw.Draw(img)
    draw_header()
    draw_car()
    draw_controller()
    draw_reference()
    draw_legend()
    out = img.resize((W, H), Image.LANCZOS)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.save(OUT, optimize=True)
    print(f"wrote {os.path.relpath(OUT, os.path.dirname(HERE))} ({W}x{H})")


if __name__ == "__main__":
    main()
