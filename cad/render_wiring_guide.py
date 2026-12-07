#!/usr/bin/env python3
"""Step-by-step illustrated wiring guide for the fpv-supercar car + handheld controller (Pillow only).

    python cad/render_wiring_guide.py            -> docs/images/guide/car_step_NN.png, ctrl_step_NN.png
    python cad/render_wiring_guide.py --md       -> also print the per-step connection tables
                                                    (Georgian headers) that docs/wiring-guide.md embeds
    python cad/render_wiring_guide.py --verbose  -> print every self-check line

Strictly sequential and cumulative: every sheet adds ONE component (or one lead) to what is
already built.  Everything connected earlier is drawn muted in light grey; only the new
component and its wires are in colour, each new wire carrying a numbered balloon that matches
the connection table.  Engineering-drawing style: white paper, thin line work, drawing border
and a title block, print-safe colours (line weight + dashes + balloons keep it readable in
greyscale).

Single sources of truth:
* Nano pins come from the ``#define``s in ``firmware/car/config.h`` and
  ``firmware/controller/config.h`` (``render_wire_routing.read_config`` resolves the
  DISPLAY_MODE ``#if`` branches);
* printed clips (ids a1 .. f5), their boxes and the CAD harness runs in the "where it goes"
  insets come from ``cad/parts.py`` (``wire_clip_specs`` / ``wire_clip_box`` /
  ``wire_clip_profile``) and ``render_wire_routing.car_runs`` / ``ctrl_runs``.  Runs that have
  no printed clip get a "fasten by hand" note; the self-check fails if one is missed.

Read-only with respect to the CAD: nothing here writes STLs, plates or G-code.  Deterministic.
Self-check (PASS / FAIL): no text overlaps, text inside the sheet, no wire through a label, every
Nano pin drawn matches config.h and every active config pin is drawn, clip ids map to
parts.py, every clip-less CAD run has a hand-fastening note, and docs/wiring-guide.md carries
the generated tables and links every sheet.
"""
import math
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import meshkit as mk               # noqa: E402
import parts as P                  # noqa: E402
import render_wire_routing as R    # noqa: E402  (drawing helpers, config parser, CAD harness runs)

OUT_DIR = os.path.join(REPO, "docs", "images", "guide")
GUIDE_MD = os.path.join(REPO, "docs", "wiring-guide.md")
CAR_CFG = os.path.join(REPO, "firmware", "car", "config.h")
CTRL_CFG = os.path.join(REPO, "firmware", "controller", "config.h")
REV, DATE = "A", "2026-12-07"     # title-block revision (fixed so the output is deterministic)

W, H = 1600, 1000
S = R.S

# ----------------------------------------------------------------------------
# palette: white paper, dark line work, print-safe wire colours
# ----------------------------------------------------------------------------
PAPER = (255, 255, 255)
INK = (28, 30, 36)
INK_SOFT = (78, 84, 96)
INK_DIM = (160, 164, 172)
LINE = (40, 44, 52)
OLD_LINE = (192, 195, 202)
OLD_FILL = (247, 247, 248)
OLD_WIRE = (196, 199, 206)
FRAME = (60, 64, 72)
HOT = (214, 120, 0)
CLIP_C, CLIP_EDGE = (236, 140, 30), (120, 60, 0)

WC = {
    "red": (206, 34, 34), "black": (30, 30, 32), "white": (250, 250, 250), "yellow": (240, 196, 0),
    "orange": (236, 118, 0), "brown": (128, 78, 40), "blue": (30, 92, 214), "purple": (128, 58, 196),
    "green": (22, 150, 64), "cyan": (0, 142, 196), "pink": (214, 56, 140), "grey": (112, 116, 126),
    "teal": (0, 146, 134),
}
WC_KA = {   # Georgian colour names for the markdown tables
    "red": "წითელი", "black": "შავი", "white": "თეთრი", "yellow": "ყვითელი", "orange": "ნარინჯისფერი",
    "brown": "ყავისფერი", "blue": "ლურჯი", "purple": "იისფერი", "green": "მწვანე", "cyan": "ცისფერი",
    "pink": "ვარდისფერი", "grey": "ნაცრისფერი", "teal": "ზღვისფერი",
}
DASH = {"cyan": (12, 5)}          # 3.3 V is long-dashed so it survives greyscale printing

# clip ids used across the docs (wiring.md §8, render_wire_routing.py) -> parts.py clip names
CLIP_IDS = {
    "a1": "XT60 bus arch A", "a2": "XT60 bus arch B", "b": "Motor phase comb",
    "c1": "Servo / brake C-clip fwd", "c2": "Servo / brake C-clip aft",
    "d1": "SPI crossover arch", "d2": "SPI crossover comb",
    "e1": "Nose loom arch", "e2": "Nose loom C-clip",
    "f1": "Ctrl SPI arch", "f2": "Ctrl front C-clip", "f3": "Ctrl front arch",
    "f4": "Ctrl USB-C strain relief", "f5": "Ctrl IPEX hook",
}
KIND_NAME = {"arch": "zip-tie arch", "comb": "comb", "cclip": "snap C-clip"}

img = None
d = None
TEXT_BOXES = []      # (x0, y0, x1, y1, text[, owner wire id])
WIRE_SEGS = []       # ((x0, y0), (x1, y1), wire id)
CHECK = []           # (ok, message)


def bind():
    """Point the borrowed render_wire_routing helpers at this script's canvas."""
    R.img, R.d, R.TEXT_BOXES = img, d, TEXT_BOXES


def Pp(v):
    return int(round(v * S))


def text(x, y, s, size=12, color=INK, style="regular", anchor="la", bg=None, register=True):
    return R.text(x, y, s, size, color, style, anchor, register=register, bg=bg)


def tw(s, size, style="regular"):
    return R.tsize(s, size, style)[0]


def rrect(x0, y0, x1, y1, fill=None, outline=None, width=1.2, r=4):
    d.rounded_rectangle((Pp(x0), Pp(y0), Pp(x1), Pp(y1)), radius=Pp(r), fill=fill, outline=outline,
                        width=max(1, Pp(width)))


def mix(c, k, base=PAPER):
    return tuple(int(round(a * (1 - k) + b * k)) for a, b in zip(c, base))


def fillc(c, state):
    return c if state == "new" else OLD_FILL


def edgec(state):
    return LINE if state == "new" else OLD_LINE


def inkc(state, soft=False):
    if state != "new":
        return INK_DIM
    return INK_SOFT if soft else INK


def warn_icon(x, y, r=8):
    tri = [(Pp(x), Pp(y - r)), (Pp(x + r * 1.12), Pp(y + r * 0.85)), (Pp(x - r * 1.12), Pp(y + r * 0.85))]
    d.polygon(tri, fill=(255, 214, 0), outline=INK)
    d.line((Pp(x), Pp(y - r * 0.35), Pp(x), Pp(y + r * 0.25)), fill=INK, width=Pp(1.8))
    d.ellipse((Pp(x - 1.2), Pp(y + r * 0.45), Pp(x + 1.2), Pp(y + r * 0.45 + 2.4)), fill=INK)


def tie_icon(x, y, r=8):
    """Hand-fastening icon: a cable bundle with a strap."""
    d.ellipse((Pp(x - r), Pp(y - r), Pp(x + r), Pp(y + r)), outline=INK, width=Pp(1.4), fill=(255, 255, 255))
    for k in (-3, 0, 3):
        d.ellipse((Pp(x + k - 1.6), Pp(y - 1.6), Pp(x + k + 1.6), Pp(y + 1.6)), fill=INK)
    d.line((Pp(x - r - 3), Pp(y + r - 2), Pp(x + r + 3), Pp(y - r + 2)), fill=HOT, width=Pp(2))


def cut_mark(x, y, r=8):
    d.ellipse((Pp(x - r), Pp(y - r), Pp(x + r), Pp(y + r)), fill=(255, 255, 255), outline=WC["red"], width=Pp(1.8))
    k = r * 0.5
    d.line((Pp(x - k), Pp(y - k), Pp(x + k), Pp(y + k)), fill=WC["red"], width=Pp(2))
    d.line((Pp(x - k), Pp(y + k), Pp(x + k), Pp(y - k)), fill=WC["red"], width=Pp(2))


def gnd_sym(x, y, color):
    d.line((Pp(x), Pp(y), Pp(x), Pp(y + 6)), fill=color, width=Pp(1.6))
    for i, half in enumerate((8, 5, 2)):
        yy = y + 6 + i * 3.5
        d.line((Pp(x - half), Pp(yy), Pp(x + half), Pp(yy)), fill=color, width=Pp(1.6))


def wrap(s, size, style, avail):
    out, cur = [], ""
    for word in s.split(" "):
        t = (cur + " " + word).strip()
        if tw(t, size, style) <= avail or not cur:
            cur = t
        else:
            out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    return out


# ----------------------------------------------------------------------------
# firmware pins (single source of truth)
# ----------------------------------------------------------------------------
CAR = R.read_config(CAR_CFG)
CTL = R.read_config(CTRL_CFG)


def cfg_pin(defs, macro):
    p = R.pin(defs, macro)
    if p == "—":
        raise ValueError("%s is not wired in this build" % macro)
    return p


def active_car_macros():
    out = ["PIN_LORA_SCK", "PIN_LORA_MISO", "PIN_LORA_MOSI", "PIN_LORA_NSS", "PIN_LORA_RST", "PIN_LORA_DIO0",
           "PIN_ESC", "PIN_BUMPER", "PIN_STEER_SERVO", "PIN_SPOILER_SERVO", "PIN_US_TRIG", "PIN_US_ECHO",
           "PIN_HEADLIGHTS", "PIN_BRAKE_LED"]
    if CAR.get("USE_DHT22", "0") != "0":
        out.append("PIN_DHT22")
    return out


def active_ctl_macros():
    out = ["PIN_LORA_SCK", "PIN_LORA_MISO", "PIN_LORA_MOSI", "PIN_LORA_NSS", "PIN_LORA_RST",
           "PIN_JOY_Y", "PIN_JOY_X", "PIN_POT", "PIN_JOY_BTN"]
    if R.pin(CTL, "PIN_LORA_DIO0") != "—":
        out.append("PIN_LORA_DIO0")
    mode = CTL.get("DISPLAY_MODE")
    if mode == "DISPLAY_OLED_SSD1306":
        out += ["OLED_I2C_SDA", "OLED_I2C_SCL"]
    return out, mode


# ----------------------------------------------------------------------------
# geometry
# ----------------------------------------------------------------------------
MAIN = (16, 92, 1124, 986)
RCOL = 1138, 1584
NANO_BOX = (400, 470, 815, 568)
NANO_PITCH = 26


def nano_pins(box=NANO_BOX):
    """Header pins of a USB-C Nano drawn component-side up, USB end on the LEFT.  Physical order
    from render_wire_routing.NANO_LEFT / NANO_RIGHT: D12..TX1 on top, D13..VIN on the bottom."""
    x0 = box[0] + 25
    pins = {}
    for k in range(15):
        x = x0 + k * NANO_PITCH
        top, bot = R.NANO_RIGHT[k], R.NANO_LEFT[k]
        pins[top if top not in ("GND", "RST") else top + "_T"] = (x, box[1] + 8, top)
        pins[bot] = (x, box[3] - 8, bot)
    return pins


class Mod(object):
    def __init__(self, key, step, box, title, draw, pins):
        self.key, self.step, self.box, self.title, self.draw_fn, self.pins = key, step, box, title, draw, pins


class Wire(object):
    def __init__(self, wid, step, pts, color, frm, to, gauge, width=2.4, bal=None, table=True, nano=None):
        self.wid, self.step, self.pts, self.color, self.frm, self.to = wid, step, pts, color, frm, to
        self.gauge, self.width, self.bal, self.table, self.nano = gauge, width, bal, table, nano
        self.num = None


def orth(a, b, via_y=None):
    return [a, (a[0], via_y), (b[0], via_y), b]


def board(m, state, fill, r=4):
    x0, y0, x1, y1 = m.box
    if state == "ghost":
        R.dashed_poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], INK_DIM, 1.2, (7, 5))
        return False
    rrect(x0, y0, x1, y1, fill=fillc(fill, state), outline=edgec(state), width=1.5 if state == "new" else 1.0, r=r)
    return True


def pin_pad(x, y, label, state, hot=False, side="b", size=9.5):
    d.rectangle((Pp(x - 3), Pp(y - 3), Pp(x + 3), Pp(y + 3)), fill=(255, 255, 255), outline=edgec(state), width=Pp(1))
    if hot:
        d.ellipse((Pp(x - 6.5), Pp(y - 6.5), Pp(x + 6.5), Pp(y + 6.5)), outline=HOT, width=Pp(1.6))
    if label:
        dy = -13 if side == "b" else 13
        text(x, y + dy, label, size, HOT if hot else inkc(state), "monob" if hot else "mono", "mm")


def ghost_title(m):
    x0, y0, x1, y1 = m.box
    text((x0 + x1) / 2, (y0 + y1) / 2 - 7, m.title, 11, INK_DIM, "bold", "mm")
    text((x0 + x1) / 2, (y0 + y1) / 2 + 9, "added in step %d" % m.step, 9.5, INK_DIM, "regular", "mm")


# ----------------------------------------------------------------------------
# module painters (state: "new" | "old" | "ghost"); hot = pin names used by this step
# ----------------------------------------------------------------------------
def draw_nano(m, state, hot, title="ARDUINO NANO", sub="USB-C · ATmega328P / LGT8F328P · 5 V"):
    if not board(m, state, (226, 236, 248)):
        ghost_title(m)
        return
    x0, y0, x1, y1 = m.box
    rrect(x0 - 18, (y0 + y1) / 2 - 16, x0, (y0 + y1) / 2 + 16, fill=fillc((214, 216, 222), state), outline=edgec(state), width=1.0, r=3)
    text(x0 - 3, (y0 + y1) / 2 - 27, "USB-C", 8.5, inkc(state, True), "mono", "rm")
    for name, (x, y, lab) in m.pins.items():
        pin_pad(x, y, lab, state, hot=name in hot, side="t" if y < (y0 + y1) / 2 else "b")
    text((x0 + x1) / 2, (y0 + y1) / 2 - 7, title, 13, inkc(state), "bold", "mm")
    text((x0 + x1) / 2, (y0 + y1) / 2 + 9, sub, 9.5, inkc(state, True), "regular", "mm")


def draw_ra02(m, state, hot):
    if not board(m, state, (226, 236, 248)):
        ghost_title(m)
        return
    x0, y0, x1, y1 = m.box
    rrect(x0 + 12, y0 + 10, x0 + 130, y0 + 76, fill=fillc((236, 238, 242), state), outline=edgec(state), r=2)
    text(x0 + 71, y0 + 36, "Ai-Thinker", 9.5, inkc(state, True), "semibold", "mm")
    text(x0 + 71, y0 + 52, "SX1278", 10, inkc(state), "monob", "mm")
    text(x0 + 146, y0 + 10, "Ra-02 LoRa 433 MHz", 13, inkc(state), "bold")
    text(x0 + 146, y0 + 29, "3.3 V ONLY · never 5 V", 10, WC["red"] if state == "new" else INK_DIM, "semibold")
    ax, ay = x0 + 150, y0 + 60
    pts = [(ax + k * 4.5, ay + (5 if k % 2 else -5)) for k in range(17)]
    d.line([(Pp(px), Pp(py)) for px, py in pts], fill=edgec(state), width=Pp(1.4))
    text(ax + 82, ay, "antenna on FIRST", 9.5, inkc(state), "semibold", "lm")
    for name, (x, y) in m.pins.items():
        pin_pad(x, y, name, state, hot=name in hot)


def draw_ldo(m, state, hot):
    if not board(m, state, (226, 236, 248)):
        ghost_title(m)
        return
    x0, y0, _x1, _y1 = m.box
    text(x0 + 10, y0 + 8, "3.3 V LDO", 12, inkc(state), "bold")
    text(x0 + 10, y0 + 27, "AMS1117 / HT7333", 9.5, inkc(state, True))
    text(x0 + 10, y0 + 42, "≥ 250 mA", 9.5, inkc(state, True))
    for name, (x, y) in m.pins.items():
        pin_pad(x, y, {"VOUT": "OUT"}.get(name, name), state, hot=name in hot)


def draw_divider(m, state, hot, chans):
    """Perfboard with one 1k/2k divider per 5 V line (and pass-through lines), drawn explicitly."""
    if not board(m, state, (236, 244, 232)):
        ghost_title(m)
        return
    x0, y0, x1, y1 = m.box
    lc = LINE if state == "new" else OLD_LINE
    for (name, x, divided) in chans:
        if divided:
            jy = y0 + 24
            d.line((Pp(x), Pp(y0), Pp(x), Pp(y1)), fill=lc, width=Pp(1.4))
            d.ellipse((Pp(x - 2.6), Pp(jy - 2.6), Pp(x + 2.6), Pp(jy + 2.6)), fill=lc)
            rrect(x - 8, jy + 30, x + 8, jy + 62, fill=(255, 255, 255), outline=lc, width=1.3, r=1)
            text(x, jy + 46, "1k", 9, inkc(state), "monob", "mm")
            d.line((Pp(x), Pp(jy), Pp(x + 25), Pp(jy), Pp(x + 25), Pp(jy + 14)), fill=lc, width=Pp(1.4))
            rrect(x + 17, jy + 14, x + 33, jy + 46, fill=(255, 255, 255), outline=lc, width=1.3, r=1)
            text(x + 25, jy + 30, "2k", 9, inkc(state), "monob", "mm")
            d.line((Pp(x + 25), Pp(jy + 46), Pp(x + 25), Pp(jy + 54)), fill=lc, width=Pp(1.4))
            gnd_sym(x + 25, jy + 54, lc)
        else:
            d.line((Pp(x), Pp(y0), Pp(x), Pp(y1)), fill=lc, width=Pp(1.4))
            text(x, y0 + 60, "direct", 8.5, inkc(state), "mono", "mm", bg=fillc((236, 244, 232), state))
        text(x, y0 + 10, name, 9, HOT if name in hot else inkc(state), "monob", "mm", bg=fillc((236, 244, 232), state))
    text((x0 + x1) / 2, y1 - 9, "5 V → 3.3 V dividers  (1 kΩ series, 2 kΩ to GND)", 9.5, inkc(state), "semibold", "mm",
         bg=fillc((236, 244, 232), state))
    gx, gy = m.pins["GND"]
    pin_pad(gx, gy, "", state, hot="GND" in hot)
    text(gx + 10, gy, "GND", 9, inkc(state), "mono", "lm")


def draw_strip(m, state, hot, rails, label):
    if not board(m, state, (250, 244, 230)):
        ghost_title(m)
        return
    x0, y0, x1, y1 = m.box
    y5, y_g = rails
    d.line((Pp(x0 + 8), Pp(y5), Pp(x1 - 8), Pp(y5)), fill=WC["red"] if state == "new" else OLD_LINE, width=Pp(3))
    d.line((Pp(x0 + 8), Pp(y_g), Pp(x1 - 8), Pp(y_g)), fill=WC["black"] if state == "new" else OLD_LINE, width=Pp(3))
    bgc = fillc((250, 244, 230), state)
    text(m.label_x, y5, "+5 V rail", 9.5, inkc(state), "monob", "mm", bg=bgc)
    text(m.label_x, y_g, "GND rail", 9.5, inkc(state), "monob", "mm", bg=bgc)
    if label:
        text(m.label_x + 50, (y5 + y_g) / 2, label, 9.5, inkc(state, True), "regular", "lm")


def draw_bus(m, state, hot):
    if state == "ghost":
        return
    x0, y0, x1, y1 = m.box
    rrect(x0, y0, x1, y1, fill=fillc((250, 244, 230), state), outline=edgec(state), width=1.0, r=3)
    d.line((Pp(x0 + 6), Pp(BUS_RAILS[0]), Pp(x1 - 6), Pp(BUS_RAILS[0])), fill=WC["red"] if state == "new" else OLD_LINE, width=Pp(2.4))
    d.line((Pp(x0 + 6), Pp(BUS_RAILS[1]), Pp(x1 - 6), Pp(BUS_RAILS[1])), fill=WC["black"] if state == "new" else OLD_LINE, width=Pp(2.4))
    text(x0 - 6, BUS_RAILS[0], "+5V", 9, inkc(state, True), "monob", "rm")
    text(x0 - 6, BUS_RAILS[1], "GND", 9, inkc(state, True), "monob", "rm")


def draw_servo(m, state, hot, name, sub):
    if not board(m, state, (240, 242, 246)):
        ghost_title(m)
        return
    x0, y0, x1, y1 = m.box
    rrect(x0 + 14, y0 + 10, x1 - 14, y0 + 62, fill=fillc((214, 222, 236), state), outline=edgec(state), r=3)
    cx = x0 + 28
    d.ellipse((Pp(cx - 8), Pp(y0 + 28), Pp(cx + 8), Pp(y0 + 44)), fill=(255, 255, 255), outline=edgec(state), width=Pp(1.2))
    text((x0 + x1) / 2 + 13, y0 + 36, name, 11, inkc(state), "bold", "mm")
    text((x0 + x1) / 2, y0 + 75, sub, 9.5, inkc(state, True), "regular", "mm")
    for nm, (x, y) in m.pins.items():
        pin_pad(x, y, {"SIG": "sig", "5V": "+", "GND": "−"}[nm], state, hot=nm in hot)


def draw_hcsr04(m, state, hot):
    if not board(m, state, (226, 236, 248)):
        ghost_title(m)
        return
    x0, y0, x1, y1 = m.box
    for cx in (x0 + 40, x1 - 40):
        d.ellipse((Pp(cx - 25), Pp(y0 + 12), Pp(cx + 25), Pp(y0 + 62)), fill=fillc((236, 238, 242), state), outline=edgec(state), width=Pp(1.2))
        d.ellipse((Pp(cx - 14), Pp(y0 + 23), Pp(cx + 14), Pp(y0 + 51)), outline=edgec(state), width=Pp(1.0))
    text((x0 + x1) / 2, y0 + 77, "HC-SR04  (nose)", 11, inkc(state), "bold", "mm")
    for nm, (x, y) in m.pins.items():
        pin_pad(x, y, nm, state, hot=nm in hot)


def draw_v156(m, state, hot):
    if not board(m, state, (240, 242, 246)):
        ghost_title(m)
        return
    x0, y0, x1, _y1 = m.box
    rrect(x0 + 10, y0 + 20, x1 - 10, y0 + 60, fill=fillc((220, 222, 228), state), outline=edgec(state), r=2)
    d.line((Pp(x0 + 16), Pp(y0 + 18), Pp(x1 - 8), Pp(y0 + 8)), fill=edgec(state), width=Pp(2))
    text((x0 + x1) / 2, y0 + 40, "V-156", 11, inkc(state), "bold", "mm")
    text((x0 + x1) / 2, y0 + 76, "bumper switch", 9.5, inkc(state, True), "regular", "mm")
    for nm, (x, y) in m.pins.items():
        pin_pad(x, y, nm, state, hot=nm in hot)


def draw_power_box(m, state, hot, fill, lines, pin_side=None):
    if not board(m, state, fill):
        ghost_title(m)
        return
    for i, (x, y, s, size, style, anchor) in enumerate(lines):
        text(x, y, s, size, inkc(state, i > 0), style, anchor)
    for nm, (x, y) in m.pins.items():
        side = (pin_side or {}).get(nm, "b")
        pin_pad(x, y, "", state, hot=nm in hot)
        off = {"l": (10, 0, "lm"), "r": (-10, 0, "rm"), "t": (0, 13, "mm"), "b": (0, -13, "mm")}[side]
        text(x + off[0], y + off[1], nm, 9.5, HOT if nm in hot else inkc(state), "mono", off[2])


def draw_pack(m, state, hot):
    if not board(m, state, (244, 246, 248)):
        ghost_title(m)
        return
    x0, y0, x1, y1 = m.box
    for k in range(3):
        cy = y0 + 46 + k * 34
        rrect(x0 + 12, cy - 14, x1 - 46, cy + 14, fill=fillc((214, 238, 232), state), outline=edgec(state), r=12)
        text((x0 + x1 - 34) / 2, cy, "18650 · 3.7 V", 9.5, inkc(state), "mono", "mm")
    rrect(x1 - 40, y0 + 30, x1 - 12, y0 + 150, fill=fillc((214, 236, 214), state), outline=edgec(state), r=2)
    text(x1 - 26, y0 + 60, "BMS", 9, inkc(state), "monob", "mm")
    text(x0 + 10, y0 + 8, "3S 18650 + HW-288", 12, inkc(state), "bold")
    text(x0 + 12, y1 - 32, "11.1 V nom · 12.6 V full", 9.5, inkc(state, True))
    text(x0 + 12, y1 - 17, "or a 2S/3S LiPo with XT60", 9.5, inkc(state, True))
    for nm, (x, y) in m.pins.items():
        pin_pad(x, y, "", state, hot=nm in hot)
        text(x - 9, y, nm, 9.5, HOT if nm in hot else inkc(state), "monob", "rm")


def draw_motor(m, state, hot):
    x0, y0, x1, y1 = m.box
    cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2
    if state == "ghost":
        R.dashed_poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], INK_DIM, 1.2, (7, 5))
        ghost_title(m)
        return
    d.ellipse((Pp(cx - r), Pp(cy - r), Pp(cx + r), Pp(cy + r)), fill=fillc((236, 238, 242), state), outline=edgec(state), width=Pp(1.5))
    d.ellipse((Pp(cx - 7), Pp(cy - 7), Pp(cx + 7), Pp(cy + 7)), outline=edgec(state), width=Pp(1.2))
    text(cx, cy - 22, "MOTOR", 11, inkc(state), "bold", "mm")
    text(cx, cy + 22, "A2212 / RS2205", 9, inkc(state, True), "regular", "mm")
    for nm, (x, y) in m.pins.items():
        pin_pad(x, y, "", state, hot=nm in hot)


def draw_leds(m, state, hot, chains, lab=None):
    if state == "ghost":
        return
    for (x, ytop, kind) in chains:
        lc = LINE if state == "new" else OLD_LINE
        rrect(x - 6, ytop, x + 6, ytop + 22, fill=(255, 255, 255), outline=lc, width=1.2, r=1)
        ly = ytop + 28
        tri = [(Pp(x - 8), Pp(ly)), (Pp(x + 8), Pp(ly)), (Pp(x), Pp(ly + 13))]
        d.polygon(tri, fill=(WC["red"] if kind == "red" else (255, 255, 255)) if state == "new" else OLD_FILL, outline=lc)
        d.line((Pp(x - 8), Pp(ly + 13), Pp(x + 8), Pp(ly + 13)), fill=lc, width=Pp(1.8))
        for kk in (0, 6):
            d.line((Pp(x + 10), Pp(ly + 2 + kk), Pp(x + 16), Pp(ly - 3 + kk)), fill=lc, width=Pp(1.2))
    if lab:
        x, y, lines = lab
        for i, s in enumerate(lines):
            text(x, y + i * 15, s, 9.5, inkc(state, i > 0), "semibold" if i == 0 else "regular", "rm")


def draw_ky023(m, state, hot):
    if not board(m, state, (240, 242, 246)):
        ghost_title(m)
        return
    x0, y0, x1, y1 = m.box
    cx, cy = (x0 + x1) / 2 + 20, y0 + 92
    d.ellipse((Pp(cx - 40), Pp(cy - 40), Pp(cx + 40), Pp(cy + 40)), fill=fillc((226, 228, 234), state), outline=edgec(state), width=Pp(1.4))
    d.ellipse((Pp(cx - 22), Pp(cy - 22), Pp(cx + 22), Pp(cy + 22)), fill=fillc((196, 200, 208), state), outline=edgec(state), width=Pp(1.0))
    text(x0 + 10, y1 - 34, "KY-023", 12, inkc(state), "bold")
    text(x0 + 10, y1 - 16, "joystick (rotated 180°)", 9, inkc(state, True))
    for nm, (x, y) in m.pins.items():
        pin_pad(x, y, nm, state, hot=nm in hot, side="t")


def draw_pot(m, state, hot):
    if not board(m, state, (240, 242, 246)):
        ghost_title(m)
        return
    x0, y0, x1, y1 = m.box
    cx, cy = (x0 + x1) / 2, y0 + 82
    d.ellipse((Pp(cx - 34), Pp(cy - 34), Pp(cx + 34), Pp(cy + 34)), fill=fillc((226, 228, 234), state), outline=edgec(state), width=Pp(1.4))
    d.line((Pp(cx), Pp(cy), Pp(cx + 18), Pp(cy - 24)), fill=edgec(state), width=Pp(2.4))
    text(cx, y1 - 30, "10 kΩ pot", 11, inkc(state), "bold", "mm")
    text(cx, y1 - 14, "speed limit", 9.5, inkc(state, True), "regular", "mm")
    for nm, (x, y) in m.pins.items():
        pin_pad(x, y, {"END5V": "5V", "WIPER": "wiper", "ENDG": "GND"}[nm], state, hot=nm in hot, side="t")


def draw_oled(m, state, hot):
    if not board(m, state, (226, 236, 248)):
        ghost_title(m)
        return
    x0, y0, x1, y1 = m.box
    rrect(x0 + 18, y0 + 30, x1 - 18, y1 - 40, fill=fillc((44, 48, 56), state), outline=edgec(state), r=2)
    text((x0 + x1) / 2, (y0 + y1) / 2 - 5, "LIM 80%  SPORT", 10, (140, 210, 255) if state == "new" else INK_DIM, "monob", "mm")
    text((x0 + x1) / 2, y1 - 26, "0.96\" SSD1306 OLED · I²C 0x3C", 10.5, inkc(state), "bold", "mm")
    text((x0 + x1) / 2, y1 - 11, "default DISPLAY_OLED_SSD1306", 9, inkc(state, True), "mono", "mm")
    for nm, (x, y) in m.pins.items():
        pin_pad(x, y, nm, state, hot=nm in hot, side="t")


def draw_toggle_alt(m, state, hot):
    """Optional MTS-102 power switch as its own mini schematic (no firmware pin)."""
    if state == "ghost":
        return
    x0, y0, x1, _y1 = m.box
    R.dashed_poly([(x0, y0), (x1, y0), (x1, m.box[3]), (x0, m.box[3])], edgec(state), 1.1, (6, 4))
    text(x0 + 10, y0 + 8, "OPTIONAL: MTS-102 power switch", 10, inkc(state), "bold")
    y = y0 + 50
    col = WC["red"] if state == "new" else OLD_WIRE
    d.line((Pp(x0 + 16), Pp(y), Pp(x0 + 74), Pp(y)), fill=col, width=Pp(2.2))
    d.line((Pp(x0 + 74), Pp(y), Pp(x0 + 100), Pp(y - 12)), fill=col, width=Pp(2.2))
    for cx in (x0 + 74, x0 + 104):
        d.ellipse((Pp(cx - 3), Pp(y - 3), Pp(cx + 3), Pp(y + 3)), fill=(255, 255, 255), outline=col, width=Pp(1.4))
    d.line((Pp(x0 + 107), Pp(y), Pp(x1 - 16), Pp(y)), fill=col, width=Pp(2.2))
    text(x0 + 16, y - 10, "USB 5V", 9, inkc(state, True), "mono", "lm")
    text(x1 - 16, y - 10, "Nano 5V", 9, inkc(state, True), "mono", "rm")
    text(x0 + 10, y0 + 70, "middle + one outer pin; GND straight through.", 9, inkc(state, True))
    text(x0 + 10, y0 + 85, "No firmware pin. Switch OFF before plugging", 9, inkc(state, True))
    text(x0 + 10, y0 + 100, "a PC USB cable (never two 5 V sources).", 9, inkc(state, True))


def draw_bank(m, state, hot):
    draw_power_box(m, state, hot, (250, 240, 226), [
        (m.box[0] + 12, m.box[1] + 12, "5 V USB power bank", 12, "bold", "la"),
        (m.box[0] + 12, m.box[1] + 32, "≥ 1 A, no low-load auto-off", 9.5, "regular", "la"),
        (m.box[0] + 12, m.box[1] + 48, "(or a PC USB cable on the bench)", 9.5, "regular", "la")],
        pin_side={"USB": "r"})


def draw_esp32cam(m, state, hot):
    draw_power_box(m, state, hot, (248, 234, 244), [
        (m.box[0] + 10, m.box[1] + 26, "ESP32-CAM (Stage 2)", 12, "bold", "la"),
        (m.box[0] + 10, m.box[1] + 46, "power only · no wires to the Nano", 9.5, "regular", "la"),
        (m.box[0] + 10, m.box[1] + 62, "5 V pin (not 3V3) from the UBEC rail", 9.5, "regular", "la")],
        pin_side={"5V": "t", "GND": "t"})


# ----------------------------------------------------------------------------
# shared 3.3 V / divider / Ra-02 block (identical on car and controller)
# ----------------------------------------------------------------------------
RA_BOX = (150, 100, 530, 222)
RA_PINS = {"3.3V": 170, "GND": 210, "SCK": 250, "MISO": 290, "MOSI": 330, "NSS": 370, "RST": 410, "DIO0": 490}
DIV_BOX = (150, 300, 505, 428)
DIV_CH = [("SCK", 220, True), ("MISO", 280, False), ("MOSI", 340, True), ("NSS", 400, True), ("RST", 460, True)]
LDO_BOX = (30, 108, 132, 196)
LDO_PINS = {"VIN": 52, "GND": 81, "VOUT": 110}


def radio_block(mods, wires, steps, defs, rails, device, dio0=True):
    """LDO (steps[0]), divider board (steps[1]) and Ra-02 (steps[2]) with all their wires."""
    s_ldo, s_div, s_ra = steps
    nano = mods["NANO"].pins
    ra = Mod("RA02", s_ra, RA_BOX, "Ra-02 LoRa", draw_ra02, {k: (x, RA_BOX[3]) for k, x in RA_PINS.items()})
    ldo = Mod("LDO", s_ldo, LDO_BOX, "3.3 V LDO", draw_ldo, {k: (x, LDO_BOX[3]) for k, x in LDO_PINS.items()})
    div_pins = {"GND": (DIV_BOX[0], DIV_BOX[1] + 60)}
    for name, x, _dv in DIV_CH:
        div_pins[name + ":in"] = (x, DIV_BOX[3])
        div_pins[name + ":out"] = (x, DIV_BOX[1])
    div = Mod("DIV", s_div, DIV_BOX, "Level-shift board", lambda m, s, h: draw_divider(m, s, h, DIV_CH), div_pins)
    mods.update({"RA02": ra, "LDO": ldo, "DIV": div})
    y5, yg = rails
    g = device + "-"
    wires.append(Wire(g + "ldo5", s_ldo, [ldo.pins["VIN"], (LDO_PINS["VIN"], y5)], "red", "strip +5V rail", "LDO VIN", "24 AWG",
                      bal=(LDO_PINS["VIN"], 330)))
    wires.append(Wire(g + "ldog", s_ldo, [ldo.pins["GND"], (LDO_PINS["GND"], yg)], "black", "strip GND rail", "LDO GND", "24 AWG",
                      bal=(LDO_PINS["GND"], 330)))
    jogs = {"MISO": 455, "MOSI": 445, "NSS": 435, "RST": 425}
    for name, macro in (("SCK", "PIN_LORA_SCK"), ("MISO", "PIN_LORA_MISO"), ("MOSI", "PIN_LORA_MOSI"),
                        ("NSS", "PIN_LORA_NSS"), ("RST", "PIN_LORA_RST")):
        npin = cfg_pin(defs, macro)
        a = nano[npin][:2]
        b = div.pins[name + ":in"]
        pts = [a, (a[0], 586), (362, 586), (362, 464), (b[0], 464), b] if name == "SCK" else orth(a, b, jogs[name])
        bal = {"SCK": (300, 464), "MISO": (330, 455), "MOSI": (395, 445), "NSS": (437, 435), "RST": (483, 425)}[name]
        wires.append(Wire(g + name, s_div, pts, "blue", "Nano %s" % npin,
                          "divider %s in%s" % (name, "" if name != "MISO" else " (pass-through)"), "26 AWG",
                          nano=(npin, macro), bal=bal, width=2.0))
    wires.append(Wire(g + "divg", s_div, [div.pins["GND"], (LDO_PINS["GND"], div.pins["GND"][1])], "black",
                      "divider GND pad", "common GND (LDO GND wire)", "24 AWG", bal=(150, div.pins["GND"][1])))
    wires.append(Wire(g + "v33", s_ra, [ldo.pins["VOUT"], (LDO_PINS["VOUT"], 236), (RA_PINS["3.3V"], 236), ra.pins["3.3V"]], "cyan",
                      "LDO OUT (3.3 V)", "Ra-02 3.3V (+10–100 µF & 100 nF)", "24 AWG", bal=(LDO_PINS["VOUT"], 216)))
    wires.append(Wire(g + "rag", s_ra, [ra.pins["GND"], (RA_PINS["GND"], 258), (LDO_PINS["GND"], 258)], "black", "Ra-02 GND",
                      "common GND (LDO GND wire)", "24 AWG", bal=(178, 258)))
    for name, _x, divided in DIV_CH:
        o = div.pins[name + ":out"]
        yj = 270 if name == "MOSI" else 262
        bal = (o[0], 282) if name != "SCK" else (o[0], 282)
        wires.append(Wire(g + name + "o", s_ra, [o, (o[0], yj), (RA_PINS[name], yj), ra.pins[name]], "blue",
                          "divider %s out%s" % (name, " (3.3 V)" if divided else ""), "Ra-02 %s" % name, "26 AWG", width=2.0, bal=bal))
    if dio0:
        npin = cfg_pin(defs, "PIN_LORA_DIO0")
        a = nano[npin][:2]
        wires.append(Wire(g + "dio0", s_ra, [a, (a[0], 288), (RA_PINS["DIO0"], 288), ra.pins["DIO0"]], "purple",
                          "Nano %s" % npin, "Ra-02 DIO0 (direct)", "26 AWG", nano=(npin, "PIN_LORA_DIO0"), width=2.0,
                          bal=(a[0], 360)))


def caps(step_now, step):
    """10-100 µF + 100 nF across the Ra-02 supply, next to the 3.3 V run."""
    if step_now < step:
        return
    new = step_now == step
    x = 140
    col = WC["cyan"] if new else OLD_LINE
    d.line((Pp(x), Pp(236), Pp(x), Pp(243)), fill=col, width=Pp(1.6))
    d.line((Pp(x - 8), Pp(243), Pp(x + 8), Pp(243)), fill=col, width=Pp(2.2))
    d.line((Pp(x - 8), Pp(249), Pp(x + 8), Pp(249)), fill=col, width=Pp(2.2))
    d.line((Pp(x), Pp(249), Pp(x), Pp(258)), fill=col, width=Pp(1.6))
    if new:
        text(146, 284, "10–100 µF", 9, INK_SOFT, "mono", "rm")
        text(146, 298, "+ 100 nF", 9, INK_SOFT, "mono", "rm")


# ----------------------------------------------------------------------------
# CAR model (one component per step)
# ----------------------------------------------------------------------------
CAR_RAILS = (674, 702)
BUS_RAILS = (246, 262)
CS = dict(PACK=1, ESC=2, MOTOR=3, UBEC=4, STRIP=5, NANO=6, LDO=7, DIV=8, RA02=9, ESCSIG=10, MG90S=11, SG90=12,
          HC=13, V156=14, LEDH=15, LEDB=16, CAM=17)


def car_model():
    mods, wires = {}, []
    pk = Mod("PACK", CS["PACK"], (28, 744, 238, 966), "Battery", draw_pack, {"P+": (238, 830), "P−": (238, 900)})
    xt = Mod("XT60", CS["PACK"], (262, 812, 322, 918), "XT60", None,
             {"in+": (262, 830), "in−": (262, 900), "+": (322, 830), "−": (322, 900)})
    xt.draw_fn = lambda m, s, h: draw_xt60(m, s, h)
    ubec = Mod("UBEC", CS["UBEC"], (400, 744, 560, 822), "5 V UBEC", None,
               {"IN+": (400, 768), "IN−": (400, 798), "+5V": (440, 744), "GND": (520, 744)})
    ubec.draw_fn = lambda m, s, h: draw_power_box(m, s, h, (230, 238, 250), [
        (444, 768, "5 V UBEC", 12, "bold", "la"), (444, 788, "≥ 3 A · only 5 V source", 9, "regular", "la")],
        pin_side={"IN+": "l", "IN−": "l", "+5V": "t", "GND": "t"})
    esc = Mod("ESC", CS["ESC"], (400, 850, 650, 966), "30 A ESC", None,
              {"B+": (400, 880), "B−": (400, 940), "A": (650, 880), "B": (650, 908), "C": (650, 936),
               "SIG": (630, 850), "+5V": (610, 850), "GND": (590, 850)})
    esc.draw_fn = lambda m, s, h: draw_power_box(m, s, h, (230, 238, 250), [
        (420, 898, "30 A brushless ESC", 12, "bold", "la"), (420, 918, "forward-only · 1000–2000 µs", 9, "regular", "la")],
        pin_side={"B+": "l", "B−": "l", "A": "r", "B": "r", "C": "r", "SIG": "t", "+5V": "t", "GND": "t"})
    mot = Mod("MOTOR", CS["MOTOR"], (718, 856, 822, 960), "Motor", draw_motor, {"A": (722, 880), "B": (718, 908), "C": (722, 936)})
    strip = Mod("STRIP", CS["STRIP"], (28, 660, 1112, 716), "5 V / GND strip", None, {})
    strip.label_x = 180
    strip.draw_fn = lambda m, s, h: draw_strip(m, s, h, CAR_RAILS, "distribution strip (perfboard or Wago splice)")
    nano = Mod("NANO", CS["NANO"], NANO_BOX, "Arduino Nano", draw_nano, nano_pins())
    hc = Mod("HC", CS["HC"], (560, 100, 740, 222), "HC-SR04", draw_hcsr04,
             {"VCC": (585, 222), "TRIG": (625, 222), "ECHO": (665, 222), "GND": (705, 222)})
    sg = Mod("SG90", CS["SG90"], (758, 100, 862, 222), "SG90", lambda m, s, h: draw_servo(m, s, h, "SG90", "Kamm flap"),
             {"GND": (786, 222), "5V": (810, 222), "SIG": (834, 222)})
    mg = Mod("MG90S", CS["MG90S"], (876, 100, 980, 222), "MG90S", lambda m, s, h: draw_servo(m, s, h, "MG90S", "steering"),
             {"GND": (904, 222), "5V": (928, 222), "SIG": (952, 222)})
    sw = Mod("V156", CS["V156"], (994, 100, 1080, 222), "V-156", draw_v156, {"COM": (1010, 222), "NO": (1037, 222), "NC": (1064, 222)})
    bus = Mod("BUS", CS["MG90S"], (568, 238, 1112, 270), "servo bus", draw_bus, {})
    ledh = Mod("LEDH", CS["LEDH"], (452, 584, 520, 652), "headlights", None, {})
    ledh.draw_fn = lambda m, s, h: draw_leds(m, s, h, [(470, 590, "white"), (503, 590, "white")],
                                             (440, 600, ["headlights: 2 × white LED", "220 Ω EACH, anode (long leg)", "toward the resistor"]))
    ledb = Mod("LEDB", CS["LEDB"], (530, 584, 572, 652), "brake LED", None, {})
    ledb.draw_fn = lambda m, s, h: draw_leds(m, s, h, [(545, 590, "red")])
    cam = Mod("CAM", CS["CAM"], (880, 744, 1080, 860), "ESP32-CAM", draw_esp32cam, {"5V": (920, 744), "GND": (960, 744)})
    for m in (pk, xt, ubec, esc, mot, strip, nano, hc, sg, mg, sw, bus, ledh, ledb, cam):
        mods[m.key] = m
    y5, yg = CAR_RAILS
    n = nano.pins
    s = CS
    wires += [
        Wire("pk+", s["PACK"], [pk.pins["P+"], xt.pins["in+"]], "red", "pack P+ (HW-288 ⊕)", "XT60 +", "14 AWG", width=4.5),
        Wire("pk-", s["PACK"], [pk.pins["P−"], xt.pins["in−"]], "black", "pack P− (HW-288 ⊖)", "XT60 −", "14 AWG", width=4.5),
        Wire("esc+", s["ESC"], [xt.pins["+"], (350, 830), (350, 880), esc.pins["B+"]], "red", "XT60 + (Y-split)", "ESC +", "16 AWG",
             width=3.6, bal=(350, 855)),
        Wire("esc-", s["ESC"], [xt.pins["−"], (378, 900), (378, 940), esc.pins["B−"]], "black", "XT60 − (Y-split)", "ESC −", "16 AWG",
             width=3.6, bal=(378, 922)),
        Wire("bec", s["ESC"], [esc.pins["+5V"], (610, 826)], "red", "ESC servo-lead red (BEC +5 V)", "CUT + heat-shrink", "—",
             width=2.0, table=True),
        Wire("phA", s["MOTOR"], [esc.pins["A"], mot.pins["A"]], "grey", "ESC A", "motor A", "16 AWG", width=3.6),
        Wire("phB", s["MOTOR"], [esc.pins["B"], mot.pins["B"]], "grey", "ESC B", "motor B", "16 AWG", width=3.6),
        Wire("phC", s["MOTOR"], [esc.pins["C"], mot.pins["C"]], "grey", "ESC C", "motor C", "16 AWG", width=3.6),
        Wire("ub+", s["UBEC"], [xt.pins["+"], (350, 830), (350, 768), ubec.pins["IN+"]], "red", "XT60 + (Y-split)", "UBEC IN+", "20 AWG",
             width=2.8, bal=(350, 795)),
        Wire("ub-", s["UBEC"], [(378, 900), (378, 798), ubec.pins["IN−"]], "black", "XT60 − (Y-split)", "UBEC IN−", "20 AWG",
             width=2.8, bal=(378, 845)),
        Wire("st+", s["STRIP"], [ubec.pins["+5V"], (440, y5)], "red", "UBEC +5V out", "strip +5V rail", "20 AWG", width=2.8),
        Wire("st-", s["STRIP"], [ubec.pins["GND"], (520, yg)], "black", "UBEC GND out", "strip GND rail", "20 AWG", width=2.8),
        Wire("escg", s["STRIP"], [esc.pins["GND"], (590, yg)], "black", "ESC servo-lead black", "strip GND rail", "lead", width=2.0,
             bal=(590, 780)),
        Wire("nn+", s["NANO"], [n["5V"][:2], (n["5V"][0], y5)], "red", "strip +5V rail", "Nano 5V (NOT VIN)", "22 AWG", width=2.6,
             bal=(n["5V"][0], 618)),
        Wire("nn-", s["NANO"], [n["GND"][:2], (n["GND"][0], yg)], "black", "strip GND rail", "Nano GND", "22 AWG", width=2.6,
             bal=(n["GND"][0], 618)),
    ]
    radio_block(mods, wires, (s["LDO"], s["DIV"], s["RA02"]), CAR, CAR_RAILS, "car")
    pe = cfg_pin(CAR, "PIN_ESC")
    a = n[pe][:2]
    wires.append(Wire("escs", s["ESCSIG"], [a, (a[0], 460), (850, 460), (850, 836), (630, 836), esc.pins["SIG"]], "white",
                      "Nano %s" % pe, "ESC servo-lead signal (white/yellow)", "lead", width=2.2, nano=(pe, "PIN_ESC"), bal=(850, 600)))
    ps = cfg_pin(CAR, "PIN_STEER_SERVO")
    wires += [
        Wire("bus+", s["MG90S"], [(1096, BUS_RAILS[0]), (1096, y5)], "red", "strip +5V rail", "servo/sensor bus +5V", "22 AWG",
             width=2.6, bal=(1096, 520)),
        Wire("bus-", s["MG90S"], [(1108, BUS_RAILS[1]), (1108, yg)], "black", "strip GND rail", "servo/sensor bus GND", "22 AWG",
             width=2.6, bal=(1108, 560)),
        Wire("mg+", s["MG90S"], [mg.pins["5V"], (928, BUS_RAILS[0])], "red", "MG90S red", "bus +5V", "servo lead", width=2.0, table=True,
             bal=None),
        Wire("mg-", s["MG90S"], [mg.pins["GND"], (904, BUS_RAILS[1])], "black", "MG90S brown", "bus GND", "servo lead", width=2.0),
        Wire("mgs", s["MG90S"], orth(n[ps][:2], mg.pins["SIG"], 440), "orange", "Nano %s" % ps, "MG90S orange (signal)", "servo lead",
             width=2.2, nano=(ps, "PIN_STEER_SERVO"), bal=(800, 440)),
    ]
    pf = cfg_pin(CAR, "PIN_SPOILER_SERVO")
    wires += [
        Wire("sg+", s["SG90"], [sg.pins["5V"], (810, BUS_RAILS[0])], "red", "SG90 red", "bus +5V", "servo lead", width=2.0),
        Wire("sg-", s["SG90"], [sg.pins["GND"], (786, BUS_RAILS[1])], "black", "SG90 brown", "bus GND", "servo lead", width=2.0),
        Wire("sgs", s["SG90"], orth(n[pf][:2], sg.pins["SIG"], 430), "orange", "Nano %s" % pf, "SG90 orange (signal)",
             "lead + 26 AWG ext.", width=2.2, nano=(pf, "PIN_SPOILER_SERVO"), bal=(720, 430)),
    ]
    pt, pe2, pb = cfg_pin(CAR, "PIN_US_TRIG"), cfg_pin(CAR, "PIN_US_ECHO"), cfg_pin(CAR, "PIN_BUMPER")
    wires += [
        Wire("hc+", s["HC"], [hc.pins["VCC"], (585, BUS_RAILS[0])], "red", "HC-SR04 VCC", "bus +5V", "26 AWG", width=2.0),
        Wire("hc-", s["HC"], [hc.pins["GND"], (705, BUS_RAILS[1])], "black", "HC-SR04 GND", "bus GND", "26 AWG", width=2.0),
        Wire("hct", s["HC"], orth(n[pt][:2], hc.pins["TRIG"], 420), "green", "Nano %s" % pt, "HC-SR04 TRIG", "26 AWG",
             width=2.2, nano=(pt, "PIN_US_TRIG"), bal=(625, 330)),
        Wire("hce", s["HC"], orth(n[pe2][:2], hc.pins["ECHO"], 410), "green", "Nano %s" % pe2, "HC-SR04 ECHO", "26 AWG",
             width=2.2, nano=(pe2, "PIN_US_ECHO"), bal=(665, 330)),
        Wire("swc", s["V156"], [sw.pins["COM"], (1010, BUS_RAILS[1])], "black", "V-156 COM", "bus GND", "26 AWG twisted", width=2.0),
        Wire("swn", s["V156"], orth(n[pb][:2], sw.pins["NO"], 450), "yellow", "Nano %s" % pb, "V-156 NO  (NC stays empty)",
             "26 AWG twisted", width=2.2, nano=(pb, "PIN_BUMPER"), bal=(1037, 350)),
    ]
    ph, pl = cfg_pin(CAR, "PIN_HEADLIGHTS"), cfg_pin(CAR, "PIN_BRAKE_LED")
    ha, la = n[ph][:2], n[pl][:2]
    wires += [
        Wire("hl", s["LEDH"], [ha, (ha[0], 582), (470, 582), (470, 590)], "pink", "Nano %s" % ph, "2 × (220 Ω → white LED)", "26 AWG",
             width=2.2, nano=(ph, "PIN_HEADLIGHTS"), bal=None),
        Wire("hl2", s["LEDH"], [(ha[0], 582), (503, 590)], "pink", "", "", "", width=2.2, table=False),
        Wire("hlk", s["LEDH"], [(470, 632), (470, yg)], "black", "LED cathodes (short leg)", "strip GND rail", "26 AWG", width=1.8,
             bal=(470, 652)),
        Wire("hlk2", s["LEDH"], [(503, 632), (503, yg)], "black", "", "", "", width=1.8, table=False),
        Wire("bl", s["LEDB"], [la, (la[0], 576), (545, 576), (545, 590)], "pink", "Nano %s" % pl, "220 Ω → red brake LED", "26 AWG",
             width=2.2, nano=(pl, "PIN_BRAKE_LED"), bal=None),
        Wire("blk", s["LEDB"], [(545, 632), (545, yg)], "black", "LED cathode (short leg)", "strip GND rail", "26 AWG", width=1.8,
             bal=(545, 652)),
        Wire("cam+", s["CAM"], [cam.pins["5V"], (920, y5)], "red", "strip +5V rail", "ESP32-CAM 5V", "22 AWG", width=2.6),
        Wire("cam-", s["CAM"], [cam.pins["GND"], (960, yg)], "black", "strip GND rail", "ESP32-CAM GND", "22 AWG", width=2.6),
    ]
    return mods, wires


def draw_xt60(m, state, hot):
    if not board(m, state, (252, 240, 200)):
        ghost_title(m)
        return
    text(292, 865, "XT60", 11, inkc(state), "bold", "mm")
    text(292, 882, "plug", 9, inkc(state, True), "regular", "mm")
    for nm, (x, y) in m.pins.items():
        pin_pad(x, y, "", state, hot=nm in hot)
    text(292, 830, "+", 11, inkc(state), "bold", "mm")
    text(292, 900, "−", 11, inkc(state), "bold", "mm")


# ----------------------------------------------------------------------------
# CONTROLLER model
# ----------------------------------------------------------------------------
CTL_RAILS = (654, 682)
KS = dict(NANO=1, TOGGLE=2, STRIP=3, LDO=4, DIV=5, RA02=6, KY=7, POT=8, OLED=9)


def ctrl_model():
    mods, wires = {}, []
    s = KS
    nano = Mod("NANO", s["NANO"], NANO_BOX, "Arduino Nano",
               lambda m, st, h: draw_nano(m, st, h, "ARDUINO NANO", "controller · USB-C = power in"), nano_pins())
    bank = Mod("BANK", s["NANO"], (28, 740, 220, 840), "power bank", draw_bank, {"USB": (220, 790)})
    tog = Mod("TOGGLE", s["TOGGLE"], (28, 856, 236, 976), "MTS-102", draw_toggle_alt, {})
    strip = Mod("STRIP", s["STRIP"], (28, 640, 1112, 696), "5 V / GND strip", None, {})
    strip.label_x = 960
    strip.draw_fn = lambda m, st, h: draw_strip(m, st, h, CTL_RAILS, "")
    ky = Mod("KY", s["KY"], (260, 740, 440, 900), "KY-023", draw_ky023,
             {"SW": (280, 740), "VRy": (315, 740), "VRx": (350, 740), "+5V": (385, 740), "GND": (420, 740)})
    pot = Mod("POT", s["POT"], (460, 740, 580, 900), "pot", draw_pot, {"END5V": (480, 740), "WIPER": (520, 740), "ENDG": (560, 740)})
    oled = Mod("OLED", s["OLED"], (595, 740, 820, 900), "OLED", draw_oled,
               {"GND": (615, 740), "VCC": (645, 740), "SCL": (675, 740), "SDA": (705, 740)})
    for m in (nano, bank, tog, strip, ky, pot, oled):
        mods[m.key] = m
    n = nano.pins
    y5, yg = CTL_RAILS
    usb_in = (382, (NANO_BOX[1] + NANO_BOX[3]) / 2)
    wires.append(Wire("usb", s["NANO"], [bank.pins["USB"], (232, 790), (232, usb_in[1]), usb_in], "grey", "power bank USB",
                      "Nano USB-C jack", "USB-C cable", width=4.5, bal=(232, 600)))
    wires += [
        Wire("k+", s["STRIP"], [n["5V"][:2], (n["5V"][0], y5)], "red", "Nano 5V", "strip +5V rail", "24 AWG", width=2.6, bal=(n["5V"][0], 612)),
        Wire("k-", s["STRIP"], [n["GND"][:2], (n["GND"][0], yg)], "black", "Nano GND", "strip GND rail", "24 AWG", width=2.6, bal=(n["GND"][0], 612)),
    ]
    radio_block(mods, wires, (s["LDO"], s["DIV"], s["RA02"]), CTL, CTL_RAILS, "ctl", dio0=R.pin(CTL, "PIN_LORA_DIO0") != "—")
    jy, jx, jb = cfg_pin(CTL, "PIN_JOY_Y"), cfg_pin(CTL, "PIN_JOY_X"), cfg_pin(CTL, "PIN_JOY_BTN")
    wires += [
        Wire("ky+", s["KY"], [ky.pins["+5V"], (385, y5)], "red", "KY-023 +5V", "strip +5V rail", "26 AWG", width=2.0, bal=(385, 716)),
        Wire("ky-", s["KY"], [ky.pins["GND"], (420, yg)], "black", "KY-023 GND", "strip GND rail", "26 AWG", width=2.0, bal=(420, 716)),
        Wire("kyy", s["KY"], orth(ky.pins["VRy"], n[jy][:2], 610), "green", "KY-023 VRy (throttle)", "Nano %s" % jy, "26 AWG",
             width=2.2, nano=(jy, "PIN_JOY_Y"), bal=(315, 716)),
        Wire("kyx", s["KY"], orth(ky.pins["VRx"], n[jx][:2], 620), "green", "KY-023 VRx (steering)", "Nano %s" % jx, "26 AWG",
             width=2.2, nano=(jx, "PIN_JOY_X"), bal=(350, 716)),
        Wire("kyb", s["KY"], [ky.pins["SW"], (280, 726), (248, 726), (248, 920), (840, 920), (840, 462), (n[jb][0], 462), n[jb][:2]],
             "yellow", "KY-023 SW (button)", "Nano %s" % jb, "26 AWG", width=2.2, nano=(jb, "PIN_JOY_BTN"), bal=(840, 800)),
    ]
    pp = cfg_pin(CTL, "PIN_POT")
    wires += [
        Wire("pt+", s["POT"], [pot.pins["END5V"], (480, y5)], "red", "pot outer leg", "strip +5V rail", "26 AWG", width=2.0, bal=(480, 716)),
        Wire("pt-", s["POT"], [pot.pins["ENDG"], (560, yg)], "black", "pot other outer leg", "strip GND rail", "26 AWG", width=2.0, bal=(560, 716)),
        Wire("ptw", s["POT"], orth(pot.pins["WIPER"], n[pp][:2], 630), "green", "pot wiper (middle)", "Nano %s" % pp, "26 AWG",
             width=2.2, nano=(pp, "PIN_POT"), bal=(520, 716)),
    ]
    _m, mode = active_ctl_macros()
    if mode == "DISPLAY_OLED_SSD1306":
        sda, scl = cfg_pin(CTL, "OLED_I2C_SDA"), cfg_pin(CTL, "OLED_I2C_SCL")
        wires += [
            Wire("ol+", s["OLED"], [oled.pins["VCC"], (645, y5)], "red", "OLED VCC", "strip +5V rail", "26 AWG", width=2.0, bal=(645, 716)),
            Wire("ol-", s["OLED"], [oled.pins["GND"], (615, yg)], "black", "OLED GND", "strip GND rail", "26 AWG", width=2.0, bal=(615, 716)),
            Wire("olc", s["OLED"], orth(oled.pins["SCL"], n[scl][:2], 600), "teal", "OLED SCL", "Nano %s" % scl, "26 AWG",
                 width=2.2, nano=(scl, "OLED_I2C_SCL"), bal=(675, 716)),
            Wire("old", s["OLED"], orth(oled.pins["SDA"], n[sda][:2], 590), "purple", "OLED SDA", "Nano %s" % sda, "26 AWG",
                 width=2.2, nano=(sda, "OLED_I2C_SDA"), bal=(705, 716)),
        ]
    return mods, wires


# ----------------------------------------------------------------------------
# steps (short English on the sheets; the Georgian explanation lives in docs/wiring-guide.md)
# ----------------------------------------------------------------------------
HAND_5V = ("5V trunk", "5 V trunk UBEC → LDO → Nano has no clip: dot of hot glue or Kapton tape every ~3 cm.")


def car_steps():
    v = CAR
    s = CS
    return [
        dict(n=s["PACK"], title="Battery pack + XT60 plug", mods=["PACK", "XT60"], clips=["a1", "a2"], runs=["pack lead"],
             check=["Red = +, black = −. Check polarity at the XT60 with the meter.",
                    "No continuity between XT60 + and −. There is no extra main switch: unplugging the XT60 is the off switch.",
                    "Cells within 0.05 V of each other; the HW-288 may need a 12.6 V wake-up pulse on P+/P−."],
             hand=[(None, "XT60 body rides on the pack under the Velcro strap: unplug the XT60 before lifting the pack out.")]),
        dict(n=s["ESC"], title="30 A ESC: power pair + cut the BEC red wire", mods=["ESC"], clips=["a1", "a2"],
             runs=["esc branch floor", "esc branch top"],
             check=["CUT the red wire of the ESC servo lead and heat-shrink it: the UBEC will be the only 5 V source.",
                    "Y-split at the XT60: 16 AWG pair to the ESC; the thin UBEC pair is added in step %d." % s["UBEC"]],
             hand=[("esc branch floor", "ESC power pair after arch a2 has no clip: small zip-tie or heat-shrink sleeve onto the ESC body."),
                   ("esc branch top", None)]),
        dict(n=s["MOTOR"], title="Motor: three phase wires", mods=["MOTOR"], clips=["b"], runs=["phases"],
             check=["Phases A/B/C in any order; swap any two later if the motor spins backwards.",
                    "One phase per slot of comb b, ≥ 5 mm from the 48T spur. Leave a small service loop at the motor."]),
        dict(n=s["UBEC"], title="5 V UBEC input from the XT60 Y-split", mods=["UBEC"], clips=["a1", "a2"], runs=["ubec branch"],
             check=["20 AWG pair from the same XT60 Y-split (parallel to the ESC pair), red to IN+, black to IN−.",
                    "Its output is NOT connected yet (step %d)." % s["STRIP"]]),
        dict(n=s["STRIP"], title="5 V / GND distribution strip (common ground)", mods=["STRIP"], clips=[], runs=["5V trunk"],
             check=["Meter: NO continuity between the +5 V rail and the GND rail.",
                    "Continuity: pack −, ESC lead black, UBEC GND and the GND rail are one ground.",
                    "The cut ESC red wire touches nothing."],
             hand=[HAND_5V]),
        dict(n=s["NANO"], title="Arduino Nano power: 5V pin, not VIN", mods=["NANO"], clips=[], runs=["5V trunk"],
             check=["+5 V to the Nano 5V pin. NEVER to VIN (VIN needs ≥ 6.5 V; on 5 V the board browns out).",
                    "Nothing on VIN or 3V3. LGT8F328P with a 3.3/5 V switch: keep it on 5 V.",
                    "Unplug the battery while flashing over USB."],
             hand=[HAND_5V]),
        dict(n=s["LDO"], title="3.3 V LDO input", mods=["LDO"], clips=[], runs=["5V trunk"],
             check=["Power up on USB only and measure LDO OUT = 3.25–3.35 V before anything is connected to it.",
                    "The Nano 3V3 pin is NOT used: it is too weak for the Ra-02 transmit peaks."],
             hand=[HAND_5V]),
        dict(n=s["DIV"], title="Level-shift board: 1 kΩ / 2 kΩ dividers", mods=["DIV"], clips=["d1", "d2"], runs=["SPI"],
             check=["Divided lines: SCK, MOSI, NSS, RST (Nano 5 V → 3.3 V). MISO passes straight through.",
                    "Each divider: Nano pin → 1 kΩ → junction → Ra-02 pin; junction → 2 kΩ → GND.",
                    "Every junction must read ≤ 3.6 V (≈ 3.3 V when the pin is HIGH)."]),
        dict(n=s["RA02"], title="Ra-02 LoRa module (3.3 V, SPI, DIO0)", mods=["RA02"], clips=["d1", "d2"], runs=["3V3", "SPI"],
             check=["Screw the 433 MHz antenna on FIRST. Never power the Ra-02 without one.",
                    "3.3V pin from the LDO only, never from 5 V. 10–100 µF + 100 nF right at the pin.",
                    "MISO and DIO0 are direct wires (no resistors)."]),
        dict(n=s["ESCSIG"], title="ESC signal lead → Nano", mods=[], clips=["d1"], runs=["ESC signal"],
             check=["Only signal + black from the ESC lead; the red wire stays cut.",
                    "Optional 10 kΩ from the signal pin to GND keeps the ESC quiet while the Nano boots."]),
        dict(n=s["MG90S"], title="Steering servo MG90S (+ servo/sensor 5 V bus)", mods=["MG90S", "BUS"], clips=[], runs=["MG90S"],
             check=["Servo red to the 5 V bus, never to a Nano pin.",
                    "Leave the horn off until the first power-up has centred it (STEER_CENTER_DEG = %s°)." % v["STEER_CENTER_DEG"]],
             hand=[("MG90S", "MG90S lead has no clip: coil the excess and tape it to the deck.")]),
        dict(n=s["SG90"], title="Kamm-flap servo SG90", mods=["SG90"], clips=["c1", "c2"],
             runs=["rear loom floor", "rear loom top", "rear loom"],
             check=["Fit the horn rearward at SPOILER_DOWN_DEG = %s° so the flap sits flush." % v["SPOILER_DOWN_DEG"],
                    "Check %s° (up) and %s° (air-brake): nothing may bind." % (v["SPOILER_UP_DEG"], v["SPOILER_AIRBRAKE_DEG"])],
             hand=[("rear loom top", "Rear loom over the UBEC top edge has no clip: tape it there; snap it into c1/c2 behind."),
                   ("rear loom floor", None)]),
        dict(n=s["HC"], title="HC-SR04 ultrasonic sensor", mods=["HC"], clips=["e1", "e2"], runs=["nose loom"],
             check=["VCC to the 5 V bus, GND to the bus GND. TRIG and ECHO are 5 V logic: fine on a 5 V Nano.",
                    "Bend the 4 header pins rearward before fitting it into the nose."]),
        dict(n=s["V156"], title="V-156 bumper switch", mods=["V156"], clips=["e1", "e2"], runs=["nose loom", "V-156"],
             check=["COM → GND, NO → pin, NC stays EMPTY. NO only beeps to COM while the lever is pressed.",
                    "Twist the pair, keep it away from the motor phases; 100 nF pin → GND stops false triggers."],
             hand=[("V-156", "Last 2–3 cm to the switch have no clip: one dot of hot glue.")]),
        dict(n=s["LEDH"], title="Headlights: 2 white LEDs", mods=["LEDH"], clips=["e1", "e2"], runs=["nose loom", "headlights"],
             check=["One 220 Ω per LED (≈ 8.6 mA each). Long leg (anode) to the resistor, short leg / flat side to GND.",
                    "Brighter than 20 mA in total? Use an NPN / MOSFET driver."],
             hand=[("headlights", "Last 2–3 cm to the LEDs have no clip: one dot of hot glue.")]),
        dict(n=s["LEDB"], title="Brake / status LED (red)", mods=["LEDB"], clips=["c1", "c2"], runs=["rear loom", "brake LED"],
             check=["220 Ω in series (≈ 14 mA). Long leg to the resistor.",
                    "It shares the rear loom with the SG90 through C-clips c1/c2."],
             hand=[("brake LED", "Last 2–3 cm to the LED have no clip: one dot of hot glue.")]),
        dict(n=s["CAM"], title="ESP32-CAM power (Stage 2, optional)", mods=["CAM"], clips=[], runs=[],
             check=["5 V + GND only, from the UBEC rail; ESP32-CAM 5V pin, not 3V3.",
                    "No data wires to the Nano: FPV video is a separate system.",
                    "It sits flat on the M3 grid of 01a, above the d1/d2 SPI crossover."]),
    ]


def ctrl_steps():
    _m, mode = active_ctl_macros()
    s = KS
    return [
        dict(n=s["NANO"], title="Nano + USB power-bank lead", mods=["NANO", "BANK"], clips=["f4"], runs=["USB-C"],
             check=["Power bank WITHOUT low-load auto-off (the controller only draws ≈ 60–120 mA).",
                    "Zip-tie the lead to arch f4 as a strain relief."]),
        dict(n=s["TOGGLE"], title="Optional MTS-102 power switch", mods=["TOGGLE"], clips=[], runs=[],
             check=["No firmware pin: ECO / SPORT / RACE come from the pot, not the toggle.",
                    "Switch OFF before plugging a PC USB cable: never two 5 V sources together."]),
        dict(n=s["STRIP"], title="5 V / GND strip", mods=["STRIP"], clips=[], runs=[],
             check=["On USB the Nano 5V pin is an OUTPUT (≈ 4.7 V) that feeds the strip.",
                    "Meter: no continuity between +5 V and GND."]),
        dict(n=s["LDO"], title="3.3 V LDO input", mods=["LDO"], clips=[], runs=["5V->LDO"],
             check=["On USB (≈ 4.7 V) a low-dropout HT7333 / MCP1700 has more margin than an AMS1117.",
                    "Measure LDO OUT = 3.25–3.35 V before connecting anything to it."],
             hand=[("5V->LDO", "Short 5 V lead Nano → LDO has no clip: Kapton tape to the floor.")]),
        dict(n=s["DIV"], title="Level-shift board: 1 kΩ / 2 kΩ dividers", mods=["DIV"], clips=["f1"], runs=["SPI"],
             check=["Same board as the car: SCK, MOSI, NSS, RST divided; MISO straight through.",
                    "Every junction ≤ 3.6 V."]),
        dict(n=s["RA02"], title="Ra-02 LoRa module + antenna", mods=["RA02"], clips=["f1", "f5"], runs=["3V3", "SPI", "IPEX"],
             check=["Antenna FIRST: IPEX pigtail through hook f5 to the SMA bulkhead, gentle bend.",
                    "3.3V from the LDO only; 10–100 µF + 100 nF at the pin. MISO / DIO0 direct."]),
        dict(n=s["KY"], title="KY-023 joystick", mods=["KY"], clips=["f2"], runs=["KY-023"],
             check=["Y = throttle (%s), X = steering (%s). Wrong way? JOY_Y_INVERT / JOY_X_INVERT, don't re-wire."
                    % (cfg_pin(CTL, "PIN_JOY_Y"), cfg_pin(CTL, "PIN_JOY_X")),
                    "Drawn rotated 180°: follow the silk-screen names, not the position.",
                    "Hands off the stick at power-up (auto-centre)."]),
        dict(n=s["POT"], title="Speed-limit potentiometer", mods=["POT"], clips=["f3"], runs=["10k pot"],
             check=["Outer legs to +5 V and GND, middle leg (wiper) to %s." % cfg_pin(CTL, "PIN_POT"),
                    "Clockwise lowers the limit? Swap the outer legs or set POT_INVERT 1."]),
        dict(n=s["OLED"], title="Display: 0.96\" SSD1306 OLED (default)", mods=["OLED"], clips=[], runs=["Stage 1"],
             check=["DISPLAY_MODE = %s. Wire ONE display only." % mode,
                    "OLED VCC to 5 V (4-pin modules have a regulator). I²C address 0x3C.",
                    "TFT / 5461AS alternatives use other pins: docs/wiring.md §4."],
             hand=[("Stage 1", "Display leads to the lid have no clip: leave a loose loop or tape them to the lid."),
                   ("Stage 2", None)]),
    ]


# ----------------------------------------------------------------------------
# sheet furniture: border, header, title block
# ----------------------------------------------------------------------------
def new_canvas():
    global img, d
    img = Image.new("RGBA", (W * S, H * S), PAPER + (255,))
    d = ImageDraw.Draw(img)
    del TEXT_BOXES[:]
    del WIRE_SEGS[:]
    bind()
    d.rectangle((Pp(6), Pp(6), Pp(W - 6), Pp(H - 6)), outline=FRAME, width=Pp(1.6))
    d.rectangle((Pp(10), Pp(10), Pp(W - 10), Pp(H - 10)), outline=FRAME, width=Pp(0.8))


def panel(x0, y0, x1, y1, title=None, sub=None):
    d.rectangle((Pp(x0), Pp(y0), Pp(x1), Pp(y1)), fill=PAPER, outline=(150, 154, 162), width=Pp(1))
    if title:
        text(x0 + 10, y0 + 8, title, 11, INK, "bold")
        if sub:
            text(x0 + 18 + tw(title, 11, "bold"), y0 + 10, sub, 9, INK_SOFT, "regular")


def header(device, n, total, title, src):
    lab = "%s · STEP %02d / %02d" % (device, n, total)
    w = tw(lab, 13, "bold") + 22
    d.rectangle((Pp(16), Pp(18), Pp(16 + w), Pp(48)), fill=INK)
    text(16 + w / 2, 33, lab, 13, PAPER, "bold", "mm")
    text(30 + w, 33, title, 21, INK, "bold", "lm")
    legend(70)
    text(W - 18, 33, "pins: %s · clips: cad/parts.py" % src, 9.5, INK_SOFT, "regular", "rm")


def legend(y):
    x = 18
    items = [("new wire (colour, balloon = table row)", "new"), ("already connected (grey)", "old"),
             ("+ power (thick)", "pw"), ("GND", "gnd"), ("3.3 V (long dash)", "33"), ("signal (thin)", "sig")]
    for lab, k in items:
        if k == "new":
            d.line((Pp(x), Pp(y), Pp(x + 24), Pp(y)), fill=WC["blue"], width=Pp(2.2))
            balloon(x + 12, y, 1, register=False)
        elif k == "old":
            d.line((Pp(x), Pp(y), Pp(x + 24), Pp(y)), fill=OLD_WIRE, width=Pp(1.6))
        elif k == "pw":
            d.line((Pp(x), Pp(y), Pp(x + 24), Pp(y)), fill=WC["red"], width=Pp(3.4))
        elif k == "gnd":
            d.line((Pp(x), Pp(y), Pp(x + 24), Pp(y)), fill=WC["black"], width=Pp(3.0))
        elif k == "33":
            R.dashed_path([(x, y), (x + 24, y)], WC["cyan"], 2.2, (8, 4))
        else:
            d.line((Pp(x), Pp(y), Pp(x + 24), Pp(y)), fill=WC["green"], width=Pp(1.8))
        text(x + 30, y, lab, 9.5, INK_SOFT, "regular", "lm")
        x += 30 + tw(lab, 9.5) + 22


def title_block(x0, y0, x1, y1, device, n, total, title):
    d.rectangle((Pp(x0), Pp(y0), Pp(x1), Pp(y1)), outline=FRAME, width=Pp(1.4))
    cx = x0 + 120
    ym = y0 + 24
    yb = y0 + 56
    d.line((Pp(x0), Pp(ym), Pp(x1), Pp(ym)), fill=FRAME, width=Pp(0.8))
    d.line((Pp(x0), Pp(yb), Pp(x1), Pp(yb)), fill=FRAME, width=Pp(0.8))
    d.line((Pp(cx), Pp(y0), Pp(cx), Pp(ym)), fill=FRAME, width=Pp(0.8))
    text(x0 + 6, y0 + 4, "PROJECT", 7.5, INK_SOFT, "regular")
    text(x0 + 6, y0 + 13, "fpv-supercar", 9.5, INK, "bold")
    text(cx + 6, y0 + 4, "SHEET TITLE", 7.5, INK_SOFT, "regular")
    sheet = "%s WIRING — STEP %02d / %02d" % (device, n, total)
    text(cx + 6, y0 + 13, sheet, 9.5, INK, "bold")
    t = title if tw(title, 10, "semibold") < x1 - x0 - 12 else wrap(title, 10, "semibold", x1 - x0 - 12)[0] + " …"
    text(x0 + 6, (ym + yb) / 2, t, 10, INK, "semibold", "lm")
    cols = [("SHEET", "%s-%02d" % ("C" if device == "CAR" else "K", n)), ("SCALE", "not to scale"), ("REV", REV),
            ("DATE", DATE), ("SOURCE", "render_wiring_guide.py")]
    wcol = [60, 82, 38, 76]
    x = x0
    for i, (k, v) in enumerate(cols):
        wdt = wcol[i] if i < len(wcol) else x1 - x
        if i:
            d.line((Pp(x), Pp(yb), Pp(x), Pp(y1)), fill=FRAME, width=Pp(0.8))
        text(x + 5, yb + 4, k, 7.5, INK_SOFT, "regular")
        text(x + 5, yb + 14, v, 9, INK, "semibold")
        x += wdt


def balloon(x, y, n, register=True, owner=None):
    r = 8.5
    d.ellipse((Pp(x - r), Pp(y - r), Pp(x + r), Pp(y + r)), fill=PAPER, outline=INK, width=Pp(1.2))
    text(x, y + 0.5, str(n), 9, INK, "bold", "mm", register=False)
    if register:
        TEXT_BOXES.append((x - r, y - r, x + r, y + r, "balloon %d" % n, owner))


# ----------------------------------------------------------------------------
# drawing a step
# ----------------------------------------------------------------------------
def wire_draw(w, state):
    pts = w.pts
    if state == "old":
        R.line(pts, OLD_WIRE, 1.6)
    else:
        col = WC[w.color]
        R.line(pts, PAPER, w.width + 3.0)
        if w.color in ("white", "yellow"):
            R.line(pts, INK, w.width + 1.4)
        if w.color in DASH:
            R.dashed_path(pts, col, w.width, DASH[w.color])
        else:
            R.line(pts, col, w.width)
    for a, b in zip(pts, pts[1:]):
        WIRE_SEGS.append((a, b, w.wid))


def auto_balloon(w):
    if w.bal:
        return w.bal
    best, L = None, -1
    for a, b in zip(w.pts, w.pts[1:]):
        ln = abs(b[0] - a[0]) + abs(b[1] - a[1])
        if ln > L:
            best, L = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ln
    return best


def number_wires(wires, k):
    i = 0
    for w in wires:
        w.num = None
        if w.step == k and w.table:
            i += 1
            w.num = i


def draw_model(mods, wires, k, ghost_ok=True, balloons=True):
    number_wires(wires, k)
    hotpts = set()
    for w in wires:
        if w.step == k:
            hotpts.update(tuple(p) for p in w.pts)
    ghosts = set()
    if ghost_ok:
        for w in wires:
            if w.step != k:
                continue
            for key, m in mods.items():
                if m.step > k and any(tuple(p) == tuple(q[:2]) for p in w.pts for q in m.pins.values()):
                    ghosts.add(key)
    for w in wires:
        if w.step < k:
            wire_draw(w, "old")
    for key, m in mods.items():
        hot = {nm for nm, p in m.pins.items() if (p[0], p[1]) in hotpts}
        if m.step <= k:
            m.draw_fn(m, "new" if m.step == k else "old", hot)
        elif key in ghosts:
            m.draw_fn(m, "ghost", set())
    for w in wires:
        if w.step == k:
            wire_draw(w, "new")
    for w in wires:
        if w.step != k:
            continue
        for p in (w.pts[0], w.pts[-1]):
            if p[1] in CAR_RAILS + CTL_RAILS + BUS_RAILS:
                d.ellipse((Pp(p[0] - 3.5), Pp(p[1] - 3.5), Pp(p[0] + 3.5), Pp(p[1] + 3.5)), fill=INK)
        if w.wid == "bec":
            cut_mark(w.pts[-1][0], w.pts[-1][1] - 4)
    if balloons:
        for w in wires:
            if w.step == k and w.num:
                x, y = auto_balloon(w)
                balloon(x, y, w.num, owner=w.wid)


def table_panel(wires, k, x0, y0, x1, y1):
    panel(x0, y0, x1, y1, "CONNECTIONS IN THIS STEP")
    y = y0 + 30
    text(x0 + 34, y, "from", 9, INK_SOFT, "semibold")
    text(x0 + 190, y, "to", 9, INK_SOFT, "semibold")
    text(x1 - 8, y, "wire", 9, INK_SOFT, "semibold", "ra")
    d.line((Pp(x0 + 6), Pp(y + 15), Pp(x1 - 6), Pp(y + 15)), fill=(170, 174, 182), width=Pp(0.8))
    y += 22
    for w in wires:
        if w.step != k or not w.table:
            continue
        lf = wrap(w.frm, 9.5, "regular", 140)
        lt = wrap(w.to, 9.5, "regular", x1 - x0 - 190 - 84)
        nl = max(len(lf), len(lt))
        balloon(x0 + 14, y + 6, w.num)
        c = WC[w.color]
        if w.color in DASH:
            R.dashed_path([(x0 + 26, y + 6), (x0 + 30, y + 6)], c, 3, (3, 1))
        d.rectangle((Pp(x0 + 25), Pp(y + 2), Pp(x0 + 30), Pp(y + 11)), fill=c, outline=INK)
        for i, s_ in enumerate(lf):
            text(x0 + 34, y + i * 14, s_, 9.5, INK, "regular")
        for i, s_ in enumerate(lt):
            text(x0 + 190, y + i * 14, s_, 9.5, INK, "regular")
        text(x1 - 8, y, w.gauge, 9, INK_SOFT, "mono", "ra")
        y += nl * 14 + 7
    if y > y1 - 2:
        CHECK.append((False, "table overflow step %d: bottom %d > %d" % (k, y, y1)))


def note_box(lines, x0, y0, x1, title, icon):
    """Boxed note (warning / hand fastening); returns its bottom y."""
    rows = []
    for s_ in lines:
        rows.append(wrap(s_, 9.5, "regular", x1 - x0 - 34))
    h = 30 + sum(len(r) * 14 + 4 for r in rows)
    d.rectangle((Pp(x0), Pp(y0), Pp(x1), Pp(y0 + h)), fill=PAPER, outline=INK, width=Pp(1.1))
    icon(x0 + 15, y0 + 14)
    text(x0 + 30, y0 + 7, title, 10.5, INK, "bold")
    y = y0 + 28
    for r in rows:
        d.ellipse((Pp(x0 + 13), Pp(y + 5), Pp(x0 + 17), Pp(y + 9)), fill=INK)
        for i, ln in enumerate(r):
            text(x0 + 24, y + i * 14, ln, 9.5, INK, "regular")
        y += len(r) * 14 + 4
    return y0 + h


# ----------------------------------------------------------------------------
# insets: where in the printed chassis / controller (live CAD data)
# ----------------------------------------------------------------------------
_MASKS = {}


def clip_boxes():
    return {sp["name"]: P.wire_clip_box(sp) for sp in P.wire_clip_specs()}


def car_view(x0, y0, x1, y1, pad=8):
    X0, X1, Y0, Y1 = -150.0, 166.0, -60.0, 60.0
    sc = min((x1 - x0 - 2 * pad) / (X1 - X0), (y1 - y0 - 2 * pad) / (Y1 - Y0))
    V = R.View(x0 + (x1 - x0 - (X1 - X0) * sc) / 2, X0, y0 + (y1 - y0) / 2, sc)
    V.ctrl = False
    return V


def ctrl_view(x0, y0, x1, y1, pad=8):
    X0, X1, Y0, Y1 = -100.0, 100.0, -72.0, 76.0
    sc = min((x1 - x0 - 2 * pad) / (X1 - X0), (y1 - y0 - 2 * pad) / (Y1 - Y0))
    V = R.View(x0 + (x1 - x0 - (X1 - X0) * sc) / 2, X0, y0 + (y1 - y0) / 2 + (Y1 + Y0) / 2 * sc, sc)
    V.ctrl = True
    return V


def chassis_silhouette(V, key):
    if key not in _MASKS:
        _MASKS[key] = (R.mesh_mask(P.chassis_rear() + P.chassis_front(), V.m3), R.mesh_mask(P.nose_body(), V.m3))
    R.paint_mask(_MASKS[key][0], (214, 218, 226), 255, edge=(110, 116, 128), edge_w=1)
    R.paint_mask(_MASKS[key][1], (230, 236, 246), 200, edge=(130, 140, 160), edge_w=1)


def plan_box(V, r, key, active, col=(170, 190, 220)):
    on = key in active
    R.rect_px(V, r, col if on else (236, 238, 242), 255, outline=LINE if on else (170, 174, 182), width=1.0)


def car_modules_plan(V, active):
    pk, e, u = P.PACK_18650, P.ESC_BOX, P.UBEC_BOX
    plan_box(V, (pk[0], pk[1], pk[3], pk[4]), "PACK", active, (190, 228, 214))
    plan_box(V, (e[0], e[1], e[3], e[4]), "ESC", active)
    plan_box(V, (u[0], u[1], u[3], u[4]), "UBEC", active)
    nl, nw = P.NANO_PCB[0], P.NANO_PCB[1]
    plan_box(V, (P.NANO_C[0] - nl / 2, P.NANO_C[1] - nw / 2, P.NANO_C[0] + nl / 2, P.NANO_C[1] + nw / 2), "NANO", active)
    rl, rw = P.RA02_CAR_PCB[0], P.RA02_CAR_PCB[1]
    plan_box(V, (P.RA02_C[0] - rl / 2, P.RA02_C[1] - rw / 2, P.RA02_C[0] + rl / 2, P.RA02_C[1] + rw / 2), "RA02", active)
    plan_box(V, R.ldo_car(), "LDO", active)
    sx, sy = P.SERVO_SHAFT[0], P.SERVO_SHAFT[1] - P.SERVO_SHAFT_OFFSET
    bx, by = P.SERVO_BODY
    plan_box(V, (sx - bx / 2, sy - by / 2, sx + bx / 2, sy + by / 2), "MG90S", active)
    sg = P.SG90_BODY
    plan_box(V, (sg[0], sg[1], sg[3], sg[4]), "SG90", active)
    hc = mk.bbox(P.hcsr04_board())
    plan_box(V, (hc[0][0], hc[0][1], hc[1][0], hc[1][1]), "HC", active)
    sw = mk.bbox(P.switch_v156())
    plan_box(V, (sw[0][0], sw[0][1], sw[1][0], sw[1][1]), "V156", active)
    mx, _ = P.motor_center(P.CENTER_DIST_HT)
    rb = P.RS2205_OD / 2.0
    plan_box(V, (mx - rb, P.MOTOR_PLATE_Y[1], mx + rb, P.MOTOR_PLATE_Y[1] + P.RS2205_BODY_H), "MOTOR", active)
    if "CAM" in active:
        cb = P.CAM_BOARD
        R.rect_px(V, (cb[0], cb[1], cb[3], cb[4]), (240, 200, 230), 160, outline=LINE, width=1.0, dash=(5, 3))


def ctrl_modules_plan(V, active):
    outer = [V.pt(p) for p in P._ctrl_ring(0.0)]
    inner = [V.pt(p) for p in P._ctrl_ring(-P.CTRL_WALL)]
    R.alpha_poly(outer, (214, 218, 226), 255, outline=(110, 116, 128), width=1.0)
    R.alpha_poly(inner, (248, 248, 250), 255, outline=(150, 156, 166), width=0.8)
    nl, nw = P.NANO_PCB[0], P.NANO_PCB[1]
    c = P.CTRL_NANO
    plan_box(V, (c[0] - nl / 2, c[1] - nw / 2, c[0] + nl / 2, c[1] + nw / 2), "NANO", active)
    plan_box(V, P.cradle_pocket(P.pcb_cradle_spec("ctrl_ra02"))[0], "RA02", active)
    plan_box(V, R.ldo_ctrl(), "LDO", active)
    sx, sy = P.CTRL_STICK
    kw, kh = P.CTRL_STICK_PCB
    plan_box(V, (sx - kw / 2, sy - kh / 2, sx + kw / 2, sy + kh / 2), "KY", active)
    px, py = P.CTRL_POT
    plan_box(V, (px - 8, py - 8, px + 8, py + 8), "POT", active)
    tx, ty = P.CTRL_TOGGLE
    plan_box(V, (tx - 4, ty - 4, tx + 4, ty + 4), "TOGGLE", active)
    cx, cy = P.TFT_C
    bw, bh = P.BEZEL_WINDOW
    plan_box(V, (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2), "OLED", active)
    for (x, w, _z) in (P.CTRL_USB, P.CTRL_SMA):
        yt = P._top_edge_y(x)
        R.rect_px(V, (x - w / 2, yt - P.CTRL_WALL - 0.4, x + w / 2, yt + 0.6), (255, 255, 255), 255, outline=LINE, width=0.8)


def draw_runs(V, runs, keys):
    for r in runs:
        if r.key not in keys:
            R.line([V.pt(p) for p in r.pts], (196, 200, 208), 1.0)
    for r in runs:
        if r.key in keys:
            R.draw_run(V, r)


CAR_TAG_OFF = {"a1": (-1, 0), "a2": (-1, 0), "b": (0, -1), "c1": (0, -1), "c2": (0, 1), "d1": (0, 1), "d2": (0, -1),
               "e1": (0, -1), "e2": (1, 0)}
CTRL_TAG_OFF = {"f1": (1, 0), "f2": (0, 1), "f3": (0, 1), "f4": (1, 0), "f5": (-1, 0)}


def draw_clips(V, ids, size=9.5):
    cb = clip_boxes()
    offs = CTRL_TAG_OFF if V.ctrl else CAR_TAG_OFF
    for cid, name in CLIP_IDS.items():
        if name.startswith("Ctrl") != V.ctrl:
            continue
        b = cb[name]
        on = cid in ids
        a = R.rect_px(V, (b[0], b[1], b[3], b[4]), CLIP_C if on else (240, 214, 186), 255,
                      outline=CLIP_EDGE if on else (200, 170, 140), width=1.0)
        if not on:
            continue
        dx, dy = offs.get(cid, (0, -1))
        cx, cy = (a[0] + a[2]) / 2, (a[1] + a[3]) / 2
        tx = cx + dx * ((a[2] - a[0]) / 2 + 13)
        ty = cy + dy * ((a[3] - a[1]) / 2 + 11)
        sw_ = tw(cid, size, "monob") + 9
        d.line((Pp(cx + dx * (a[2] - a[0]) / 2), Pp(cy + dy * (a[3] - a[1]) / 2), Pp(tx - dx * sw_ / 2), Pp(ty - dy * 8)),
               fill=CLIP_EDGE, width=Pp(1))
        rrect(tx - sw_ / 2, ty - 8, tx + sw_ / 2, ty + 8, fill=PAPER, outline=CLIP_EDGE, width=1.1, r=8)
        text(tx, ty + 0.5, cid, size, CLIP_EDGE, "monob", "mm", register=False)
        TEXT_BOXES.append((tx - sw_ / 2, ty - 8, tx + sw_ / 2, ty + 8, "clip " + cid))


def route_len(runs, keys):
    L = 0.0
    for r in runs:
        if r.key in keys:
            L += sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(r.pts, r.pts[1:]))
    return int(round(L))


def inset(step, x0, y0, x1, y1, car):
    panel(x0, y0, x1, y1, "WHERE IT GOES", "car chassis 01a/01b, top view, front →" if car else "controller floor 16, top view")
    V = car_view(x0 + 6, y0 + 26, x1 - 6, y1 - 26) if car else ctrl_view(x0 + 6, y0 + 26, x1 - 6, y1 - 26)
    if car:
        chassis_silhouette(V, ("car", x0, y0))
        car_modules_plan(V, set(step["mods"]))
        runs = R.car_runs(CAR)
    else:
        ctrl_modules_plan(V, set(step["mods"]))
        runs = R.ctrl_runs()
    draw_runs(V, runs, set(step["runs"]))
    draw_clips(V, set(step["clips"]))
    cl = ", ".join(step["clips"]) if step["clips"] else "none"
    L = route_len(runs, step["runs"])
    text(x0 + 10, y1 - 13, "printed clips: %s%s" % (cl, ("   ·   CAD route ≈ %d mm (+ slack)" % L) if L else ""),
         9.5, INK_SOFT, "semibold", "lm")


# ----------------------------------------------------------------------------
# page builders
# ----------------------------------------------------------------------------
TB = (1138, 896, 1584, 980)      # title block


def step_page(device, model, step, total):
    car = device == "CAR"
    new_canvas()
    mods, wires = model
    header(device, step["n"], total, step["title"], "firmware/%s/config.h" % ("car" if car else "controller"))
    panel(*MAIN)
    draw_model(mods, wires, step["n"])
    caps(step["n"], CS["RA02"] if car else KS["RA02"])
    inset(step, RCOL[0], 92, RCOL[1], 336, car)
    table_panel(wires, step["n"], RCOL[0], 346, RCOL[1], 616)
    y = note_box(step["check"], RCOL[0], 626, RCOL[1], "CHECK", warn_icon)
    hand = [t for _k, t in step.get("hand", []) if t]
    if hand:
        y = note_box(hand, RCOL[0], y + 8, RCOL[1], "NO PRINTED CLIP — FASTEN BY HAND", tie_icon)
    if y > TB[1] - 6:
        CHECK.append((False, "%s step %d: notes overflow into the title block (%d)" % (device, step["n"], y)))
    title_block(*TB, device=device, n=step["n"], total=total, title=step["title"])
    return finish("%s_step_%02d.png" % ("car" if car else "ctrl", step["n"]))


def finish(name):
    run_self_checks(name)
    out = img.convert("RGB").resize((W, H), Image.LANCZOS)
    os.makedirs(OUT_DIR, exist_ok=True)
    out.save(os.path.join(OUT_DIR, name), optimize=True)
    return name


CLIP_WHAT = {
    "a1": "14 AWG pack lead (XT60) out of the 18650 rear corner",
    "a2": "same bus; splits after a2 into the 16 AWG ESC pair and the 20 AWG UBEC pair",
    "b": "3 × 16 AWG motor phases, one per slot (≥ 5 mm from the 48T spur)",
    "c1": "SG90 lead (%s) + brake LED (%s) toward flap bracket 15",
    "c2": "same loom, last hold before bracket 15",
    "d1": "SPI (via 1k/2k) + DIO0 + 3.3 V, plus the ESC signal crossover",
    "d2": "the same SPI / 3.3 V wires, one per slot, into the Ra-02 −Y edge",
    "e1": "nose loom: HC-SR04 %s/%s, V-156 %s, headlights %s",
    "e2": "nose loom, last hold before nose bay 10",
    "f1": "Nano → Ra-02 SPI + DIO0 + 3.3 V",
    "f2": "KY-023 harness (%s / %s / %s, +5 V, GND)",
    "f3": "speed pot (%s wiper, 5 V, GND)",
    "f4": "USB-C power-bank lead strain relief",
    "f5": "Ra-02 IPEX pigtail → SMA bulkhead (gentle bend)",
}


def clip_what(cid):
    s_ = CLIP_WHAT[cid]
    if cid == "c1":
        return s_ % (cfg_pin(CAR, "PIN_SPOILER_SERVO"), cfg_pin(CAR, "PIN_BRAKE_LED"))
    if cid == "e1":
        return s_ % (cfg_pin(CAR, "PIN_US_TRIG"), cfg_pin(CAR, "PIN_US_ECHO"), cfg_pin(CAR, "PIN_BUMPER"), cfg_pin(CAR, "PIN_HEADLIGHTS"))
    if cid == "f2":
        return s_ % (cfg_pin(CTL, "PIN_JOY_Y"), cfg_pin(CTL, "PIN_JOY_X"), cfg_pin(CTL, "PIN_JOY_BTN"))
    if cid == "f3":
        return s_ % cfg_pin(CTL, "PIN_POT")
    return s_


def clip_profile_card(x0, y0, x1, y1):
    panel(x0, y0, x1, y1, "CLIP TYPES", "section views from parts.wire_clip_profile")
    specs = {}
    for sp in P.wire_clip_specs():
        specs.setdefault(sp["kind"], sp)
    cw = (x1 - x0 - 24) / 3.0
    how = {"arch": "zip-tie through the tunnel", "comb": "press one wire per slot", "cclip": "press loom in from above"}
    for i, kind in enumerate(("arch", "comb", "cclip")):
        pts, _pl, _a, _b = P.wire_clip_profile(specs[kind])
        us = [p[0] for p in pts]
        vs = [p[1] for p in pts]
        sc = min((cw - 30) / (max(us) - min(us)), 66 / (max(vs) - min(vs)))
        cx = x0 + 12 + cw * i + cw / 2
        by = y0 + 112
        poly = [(cx + u * sc, by - v * sc) for u, v in pts]
        R.alpha_poly(poly, (250, 214, 170), 255, outline=CLIP_EDGE, width=1.0)
        R.hatch_poly_rect(cx - cw / 2 + 8, by, cx + cw / 2 - 8, by + 6, (150, 154, 162), step=5, width=0.6)
        d.line((Pp(cx - cw / 2 + 8), Pp(by), Pp(cx + cw / 2 - 8), Pp(by)), fill=LINE, width=Pp(1.0))
        text(cx, by + 20, KIND_NAME[kind], 10, INK, "bold", "mm")
        text(cx, by + 35, how[kind], 9, INK_SOFT, "regular", "mm")


def routing_page(device, total, n):
    car = device == "CAR"
    new_canvas()
    title = "Route every bundle through the printed clips"
    header(device, n, total, title, "firmware/%s/config.h" % ("car" if car else "controller"))
    panel(*MAIN, title="HARNESS ROUTING — top view, CAD mm (render_wire_routing.py runs)", sub="front →" if car else "case 16 floor")
    if car:
        V = car_view(MAIN[0] + 10, MAIN[1] + 28, MAIN[2] - 10, 600)
        chassis_silhouette(V, "car_big")
        allm = {"PACK", "ESC", "UBEC", "NANO", "RA02", "LDO", "MG90S", "SG90", "HC", "V156", "MOTOR"}
        car_modules_plan(V, allm)
        runs = R.car_runs(CAR)
        ids = [c for c in CLIP_IDS if not c.startswith("f")]
    else:
        V = ctrl_view(MAIN[0] + 10, MAIN[1] + 28, MAIN[2] - 10, 600)
        ctrl_modules_plan(V, {"NANO", "RA02", "LDO", "KY", "POT", "TOGGLE", "OLED"})
        runs = R.ctrl_runs()
        ids = [c for c in CLIP_IDS if c.startswith("f")]
    draw_runs(V, runs, {r.key for r in runs if r.key != "Stage 2"})
    draw_clips(V, set(ids), size=11)
    for (x, y, s_, anchor) in plan_labels(V, car):
        text(x, y, s_, 10, INK, "semibold", anchor, bg=PAPER)
    cb = {sp["name"]: sp for sp in P.wire_clip_specs()}
    y = 614
    for x, h in ((14, "id"), (54, "part · type"), (230, "what goes through it"), (770, "box from parts.py (mm)")):
        text(MAIN[0] + x, y, h, 9.5, INK_SOFT, "semibold")
    d.line((Pp(MAIN[0] + 8), Pp(y + 16), Pp(MAIN[2] - 8), Pp(y + 16)), fill=(170, 174, 182), width=Pp(0.8))
    y += 24
    for cid in ids:
        sp = cb[CLIP_IDS[cid]]
        b = P.wire_clip_box(sp)
        rrect(MAIN[0] + 12, y - 1, MAIN[0] + 44, y + 15, fill=PAPER, outline=CLIP_EDGE, width=1.1, r=8)
        text(MAIN[0] + 28, y + 7, cid, 10, CLIP_EDGE, "monob", "mm")
        text(MAIN[0] + 54, y, "%s · %s" % (sp["part"], KIND_NAME[sp["kind"]]), 10, INK)
        text(MAIN[0] + 230, y, clip_what(cid), 10, INK)
        text(MAIN[0] + 770, y, "X %s..%s  Y %s..%s  top Z %s" % tuple(R.fmt(v) for v in (b[0], b[3], b[1], b[4], b[5])),
             9.5, INK_SOFT, "mono")
        y += 22 if car else 30
    hand_rows = hand_summary(car)
    yh = y + 6
    text(MAIN[0] + 14, yh, "NO PRINTED CLIP — fasten by hand:", 10, INK, "bold")
    tie_icon(MAIN[0] + 250, yh + 7, 7)
    yh += 20
    for s_ in hand_rows:
        for ln in wrap(s_, 9.5, "regular", MAIN[2] - MAIN[0] - 40):
            text(MAIN[0] + 24, yh, ln, 9.5, INK)
            yh += 14
    if yh > MAIN[3] - 4:
        CHECK.append((False, "routing page %s: hand list overflow %d" % (device, yh)))
    clip_profile_card(RCOL[0], 92, RCOL[1], 262)
    if car:
        order = ["1. Pack lead through a1 + a2, split after a2 (steps 1, 2, 4).",
                 "2. One motor phase per slot of comb b (step 3).",
                 "3. SPI + 3.3 V bundle and the ESC signal through d1, then one wire per slot in d2 (steps 8–10).",
                 "4. SG90 + brake-LED loom: snap into c1, then c2 (steps 12, 16).",
                 "5. Nose loom (HC-SR04, V-156, headlights) through e1, snap into e2 (steps 13–15).",
                 "Use 2.5–3 mm zip-ties in the arches; press looms into combs / C-clips from above."]
        warn = ["Motor phases stay in comb b, ≥ 5 mm from the 48T spur.",
                "SPI / 3.3 V stay away from the battery bus, the phases and the 433 MHz antenna zone.",
                "Nothing crosses over the battery: the pack must still lift straight out.",
                "Nose loom stays clear of the ±21° steering sweep."]
    else:
        order = ["1. Zip-tie the power-bank USB-C lead to arch f4 (step 1).",
                 "2. Nano → Ra-02 SPI + 3.3 V bundle through arch f1 (steps 5–6).",
                 "3. IPEX pigtail through hook f5 to the SMA bulkhead (step 6).",
                 "4. 5-wire KY-023 harness into C-clip f2 (step 7).",
                 "5. Speed-pot leads through arch f3 (step 8).",
                 "Display wires run at lid level, above the floor clips."]
        warn = ["Never kink the IPEX coax (bend radius ≥ 10 mm).",
                "Keep every lead inside the case wall so the lid closes without pinching.",
                "Close the lid (4 × M3 × 10 mm) only after the first power-up test."]
    panel(RCOL[0], 272, RCOL[1], 560, "ORDER OF WORK")
    yy = 300
    for s_ in order:
        for ln in wrap(s_, 9.5, "regular", RCOL[1] - RCOL[0] - 24):
            text(RCOL[0] + 12, yy, ln, 9.5, INK)
            yy += 14
        yy += 4
    if yy > 556:
        CHECK.append((False, "order list overflow %d" % yy))
    yb = note_box(warn, RCOL[0], 572, RCOL[1], "CHECK", warn_icon)
    if yb > TB[1] - 6:
        CHECK.append((False, "routing notes overflow %d" % yb))
    title_block(*TB, device=device, n=n, total=total, title=title)
    return finish("%s_step_%02d.png" % ("car" if car else "ctrl", n))


def hand_summary(car):
    out = []
    for st in (car_steps() if car else ctrl_steps()):
        for _k, t in st.get("hand", []):
            if t and t not in out:
                out.append(t)
    return ["step %s: %s" % (step_of(t, car), t) for t in out]


def step_of(t, car):
    ns = [str(st["n"]) for st in (car_steps() if car else ctrl_steps()) if any(tt == t for _k, tt in st.get("hand", []))]
    return ", ".join(ns)


def plan_labels(V, car):
    if car:
        pk, e, u = P.PACK_18650, P.ESC_BOX, P.UBEC_BOX
        mx, _ = P.motor_center(P.CENTER_DIST_HT)
        hc = mk.bbox(P.hcsr04_board())
        sg = P.SG90_BODY
        return [
            (V.x((pk[0] + pk[3]) / 2), V.y(0), "3S 18650 pack", "mm"),
            (V.x((e[0] + e[3]) / 2), V.y(e[4]) - 12, "ESC", "mm"),
            (V.x((u[0] + u[3]) / 2), V.y(u[1]) + 12, "UBEC", "mm"),
            (V.x(P.NANO_C[0]), V.y(P.NANO_C[1] - 9) + 12, "Nano", "mm"),
            (V.x(P.RA02_C[0] + 16), V.y(P.RA02_C[1] + 6), "Ra-02", "lm"),
            (V.x(mx), V.y(-16), "motor", "mm"),
            (V.x(sg[0]), V.y(sg[1]) + 12, "SG90", "lm"),
            (V.x(hc[1][0]) + 4, V.y(30), "HC-SR04", "rm"),
            (V.x(P.SERVO_SHAFT[0]), V.y(-26), "MG90S", "mm"),
        ]
    c = P.CTRL_NANO
    ra = P.cradle_pocket(P.pcb_cradle_spec("ctrl_ra02"))[0]
    return [
        (V.x(c[0]), V.y(c[1] + 15), "Nano", "mm"),
        (V.x(ra[2]) + 6, V.y((ra[1] + ra[3]) / 2), "Ra-02", "lm"),
        (V.x(P.CTRL_STICK[0]), V.y(P.CTRL_STICK[1] - 19), "KY-023", "mm"),
        (V.x(P.CTRL_POT[0]), V.y(P.CTRL_POT[1] + 14), "pot", "mm"),
        (V.x(P.CTRL_TOGGLE[0]), V.y(P.CTRL_TOGGLE[1] - 10), "toggle", "mm"),
        (V.x(P.TFT_C[0]), V.y(P.TFT_C[1] - 14), "display (lid)", "mm"),
    ]


def powerup_page(device, model, total, n, last_step, points, checklist, order, title):
    car = device == "CAR"
    new_canvas()
    mods, wires = model
    header(device, n, total, title, "firmware/%s/config.h" % ("car" if car else "controller"))
    panel(*MAIN)
    draw_model(mods, wires, last_step + 1, ghost_ok=False, balloons=False)
    caps(last_step + 1, CS["RA02"] if car else KS["RA02"])
    for i, (x, y, lx, ly) in enumerate(points, 1):
        d.line((Pp(x), Pp(y), Pp(lx), Pp(ly)), fill=INK, width=Pp(1.0))
        d.ellipse((Pp(x - 3), Pp(y - 3), Pp(x + 3), Pp(y + 3)), fill=INK)
        d.ellipse((Pp(lx - 11), Pp(ly - 11), Pp(lx + 11), Pp(ly + 11)), fill=(255, 236, 160), outline=INK, width=Pp(1.4))
        text(lx, ly + 0.5, "M%d" % i, 9, INK, "bold", "mm", register=False)
        TEXT_BOXES.append((lx - 11, ly - 11, lx + 11, ly + 11, "probe %d" % i))
    panel(RCOL[0], 92, RCOL[1], 560, "MULTIMETER CHECKS", "M-balloons on the drawing")
    y = 122
    for i, (what, expect) in enumerate(checklist, 1):
        d.ellipse((Pp(RCOL[0] + 10), Pp(y - 2), Pp(RCOL[0] + 32), Pp(y + 20)), fill=(255, 236, 160), outline=INK, width=Pp(1.2))
        text(RCOL[0] + 21, y + 9, "M%d" % i, 8.5, INK, "bold", "mm", register=False)
        TEXT_BOXES.append((RCOL[0] + 10, y - 2, RCOL[0] + 32, y + 20, "m%d" % i))
        ls = wrap(what, 10, "semibold", RCOL[1] - RCOL[0] - 52)
        for j, s_ in enumerate(ls):
            text(RCOL[0] + 40, y + j * 15, s_, 10, INK, "semibold")
        y += len(ls) * 15
        for s_ in wrap(expect, 9.5, "regular", RCOL[1] - RCOL[0] - 52):
            text(RCOL[0] + 40, y, s_, 9.5, (20, 120, 60), "regular")
            y += 14
        y += 9
    if y > 556:
        CHECK.append((False, "checklist overflow %d" % y))
    yb = note_box(order, RCOL[0], 570, RCOL[1], "POWER-UP ORDER", warn_icon)
    if yb > TB[1] - 6:
        CHECK.append((False, "power-up notes overflow %d" % yb))
    title_block(*TB, device=device, n=n, total=total, title=title)
    return finish("%s_step_%02d.png" % ("car" if car else "ctrl", n))


# ----------------------------------------------------------------------------
# self-checks
# ----------------------------------------------------------------------------
def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _seg_hits_box(p, q, b, pad=1.0):
    x0, y0, x1, y1 = b[0] + pad, b[1] + pad, b[2] - pad, b[3] - pad
    if x1 <= x0 or y1 <= y0:
        return False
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
    return t0 < t1


def run_self_checks(name):
    boxes = TEXT_BOXES
    bad = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            if _overlap(boxes[i], boxes[j]):
                bad.append("'%s' x '%s'" % (boxes[i][4], boxes[j][4]))
    CHECK.append((not bad, "%s: %d text boxes, %d overlaps%s" % (name, len(boxes), len(bad), (" -> " + "; ".join(bad[:6])) if bad else "")))
    out = [b[4] for b in boxes if b[0] < 12 or b[1] < 12 or b[2] > W - 12 or b[3] > H - 12]
    CHECK.append((not out, "%s: text inside the drawing border%s" % (name, (" -> " + ", ".join(out)) if out else "")))
    hits = set()
    for (a, b, wid) in WIRE_SEGS:
        for bx in boxes:
            if len(bx) > 5 and bx[5] == wid:
                continue
            if _seg_hits_box(a, b, bx):
                hits.add("%s through '%s'" % (wid, bx[4]))
    CHECK.append((not hits, "%s: wires clear of labels%s" % (name, (" -> " + "; ".join(sorted(hits)[:8])) if hits else "")))


def pin_checks(car_wires, ctl_wires):
    pins = nano_pins()
    for device, wires, defs, macros in (("car", car_wires, CAR, active_car_macros()),
                                        ("controller", ctl_wires, CTL, active_ctl_macros()[0])):
        used, ok = {}, True
        for w in wires:
            if not w.nano:
                continue
            npin, macro = w.nano
            want = cfg_pin(defs, macro)
            if npin != want:
                ok = False
                CHECK.append((False, "%s: wire %s on %s but config.h %s = %s" % (device, w.wid, npin, macro, want)))
            if not any(tuple(p) == tuple(pins[npin][:2]) for p in (w.pts[0], w.pts[-1])):
                ok = False
                CHECK.append((False, "%s: wire %s does not end on the Nano %s pad" % (device, w.wid, npin)))
            if "Nano %s" % npin not in (w.frm, w.to.split(" ")[0] + " " + w.to.split(" ")[1] if " " in w.to else w.to):
                if "Nano %s" % npin not in w.frm and "Nano %s" % npin not in w.to:
                    ok = False
                    CHECK.append((False, "%s: wire %s label does not name Nano %s" % (device, w.wid, npin)))
            used[macro] = npin
        missing = sorted(set(macros) - set(used))
        extra = sorted(set(used) - set(macros))
        if missing or extra or len(set(used.values())) != len(used):
            ok = False
        CHECK.append((ok, "%s pins vs config.h: %d macros drawn (%s)%s%s" % (
            device, len(used), ", ".join("%s=%s" % (m, used[m]) for m in sorted(used)),
            (" MISSING " + ",".join(missing)) if missing else "", (" EXTRA " + ",".join(extra)) if extra else "")))
        for w in wires:
            for p in (w.pts[0], w.pts[-1]):
                for nm in ("VIN", "3V3"):
                    if tuple(p) == tuple(pins[nm][:2]):
                        CHECK.append((False, "%s: wire %s lands on Nano %s" % (device, w.wid, nm)))


def clip_checks(car_st, ctl_st):
    names = {sp["name"] for sp in P.wire_clip_specs()}
    missing = [cid for cid, nm in CLIP_IDS.items() if nm not in names]
    unmapped = sorted(names - set(CLIP_IDS.values()))
    CHECK.append((not missing and not unmapped, "clip ids: %d/%d mapped to parts.wire_clip_specs()%s%s" % (
        len(CLIP_IDS) - len(missing), len(names), (" missing " + ",".join(missing)) if missing else "",
        (" unmapped " + ",".join(unmapped)) if unmapped else "")))
    # every clip-less CAD run must carry a hand-fastening note in some step
    for label, runs, steps in (("car", R.car_runs(CAR), car_st), ("controller", R.ctrl_runs(), ctl_st)):
        bare = sorted(r.key for r in runs if not r.clips)
        covered = {k for st in steps for k, _t in st.get("hand", []) if k}
        miss = [k for k in bare if k not in covered]
        CHECK.append((not miss, "%s: %d clip-less CAD runs, all with a fasten-by-hand note%s" % (
            label, len(bare), (" — MISSING " + ", ".join(miss)) if miss else "")))
        clips_used = {c for st in steps for c in st["clips"]}
        want = {c for c in CLIP_IDS if (c.startswith("f") == (label == "controller"))}
        CHECK.append((clips_used == want, "%s: steps reference every clip (%s)" % (label, ", ".join(sorted(clips_used)))))


# ----------------------------------------------------------------------------
# markdown tables (Georgian headers), embedded verbatim in docs/wiring-guide.md
# ----------------------------------------------------------------------------
def md_table(wires, k):
    number_wires(wires, k)
    rows = ["| # | საიდან | სად | ფერი | მავთული |", "|---|---|---|---|---|"]
    for w in wires:
        if w.step == k and w.table:
            rows.append("| %d | %s | %s | %s | %s |" % (w.num, w.frm, w.to, WC_KA[w.color], w.gauge))
    return "\n".join(rows) if len(rows) > 2 else None


def md_tables(car_wires, ctl_wires, car_st, ctl_st):
    out = {}
    for st in car_st:
        t = md_table(car_wires, st["n"])
        if t:
            out["car_%02d" % st["n"]] = t
    for st in ctl_st:
        t = md_table(ctl_wires, st["n"])
        if t:
            out["ctrl_%02d" % st["n"]] = t
    return out


def md_checks(tables, names):
    if not os.path.exists(GUIDE_MD):
        CHECK.append((False, "docs/wiring-guide.md missing"))
        return
    md = open(GUIDE_MD, encoding="utf-8").read()
    miss = [k for k, t in tables.items() if t not in md]
    CHECK.append((not miss, "docs/wiring-guide.md carries %d/%d generated connection tables%s" % (
        len(tables) - len(miss), len(tables), (" (stale: " + ", ".join(miss) + ")") if miss else "")))
    noref = [f for f in names if ("images/guide/" + f) not in md]
    CHECK.append((not noref, "docs/wiring-guide.md links %d/%d sheets%s" % (len(names) - len(noref), len(names),
                                                                          (" missing " + ", ".join(noref)) if noref else "")))


# ----------------------------------------------------------------------------
def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    car = car_model()
    ctl = ctrl_model()
    cs, ks = car_steps(), ctrl_steps()
    ct, kt = len(cs) + 2, len(ks) + 2
    names = []
    for st in cs:
        names.append(step_page("CAR", car, st, ct))
    names.append(routing_page("CAR", ct, len(cs) + 1))
    n5 = car[0]["NANO"].pins
    names.append(powerup_page("CAR", car, ct, len(cs) + 2, len(cs), [
        (292, 830, 292, 790), (300, CAR_RAILS[0], 300, 636), (110, 230, 100, 300), (220, 324, 190, 450),
        (n5[cfg_pin(CAR, "PIN_BUMPER")][0], 450, 760, 400), (610, 826, 690, 818),
    ], [
        ("XT60 + to − (battery unplugged)", "no beep / high resistance: no short in the power wiring"),
        ("+5 V rail to GND rail", "no beep unpowered; 5.0–5.2 V with the battery in"),
        ("LDO OUT to GND (USB power only)", "3.25–3.35 V"),
        ("each divider junction (SCK / MOSI / NSS / RST)", "≈ 3.3 V when the pin is HIGH, never above 3.6 V"),
        ("Nano %s (bumper) to GND, firmware running" % cfg_pin(CAR, "PIN_BUMPER"), "≈ 5 V released, 0 V with the lever pressed"),
        ("ESC lead red wire", "cut and insulated; nothing on Nano VIN / 3V3"),
    ], [
        "Wheels off the ground, antennas on both Ra-02s.",
        "Controller ON first, then plug the car battery (XT60).",
        "ESC beeps, brake LED slow-blinks 3 s (arming); display shows SAFE until the stick is at 0.",
        "A little throttle: wheels spin. Wrong way? Swap two motor phases.",
        "Failsafe: controller OFF — motor stops within %s ms." % CAR["FAILSAFE_TIMEOUT_MS"],
        "Press the nose flex-lip: throttle cuts, display shows STOP.",
    ], "First power-up: meter checks, then the battery"))
    for st in ks:
        names.append(step_page("CONTROLLER", ctl, st, kt))
    names.append(routing_page("CONTROLLER", kt, len(ks) + 1))
    nk = ctl[0]["NANO"].pins
    names.append(powerup_page("CONTROLLER", ctl, kt, len(ks) + 2, len(ks), [
        (300, CTL_RAILS[0], 300, 620), (110, 230, 100, 300), (220, 324, 190, 450),
        (nk[cfg_pin(CTL, "PIN_POT")][0], 636, 900, 600),
    ], [
        ("+5 V rail to GND rail", "no beep unplugged; ≈ 4.6–5.0 V on USB"),
        ("LDO OUT to GND (USB power)", "3.25–3.35 V"),
        ("each divider junction (SCK / MOSI / NSS / RST)", "≈ 3.3 V when HIGH, never above 3.6 V"),
        ("pot wiper (%s) to GND while turning" % cfg_pin(CTL, "PIN_POT"), "sweeps smoothly 0 → 5 V"),
    ], [
        "Antenna on first. Hands off the joystick while it powers up.",
        "OLED shows LIM / mode within 1 s. 'LORA NOT FOUND' / 'NO RF' → LDO, dividers, NSS / RST.",
        "Pot: LIM moves 30 → 100 % (ECO → SPORT → RACE). Click = lights, double-click = spoiler, hold 0.8 s = assist.",
        "Stick fully back: STOP / E-STOP.",
        "Pairing (no button needed): controller ON, then the car battery. Linked = OLED shows RSSI car/local numbers, not --/--; LINK LOST = no reply.",
        "Controller OFF: the car stops within %s ms (failsafe)." % CAR["FAILSAFE_TIMEOUT_MS"],
    ], "First power-up & pairing test"))
    pin_checks(car[1], ctl[1])
    clip_checks(cs, ks)
    tables = md_tables(car[1], ctl[1], cs, ks)
    if "--md" in sys.argv:
        for k, t in tables.items():
            print("<!-- table %s -->\n%s\n" % (k, t))
    md_checks(tables, names)
    fails = [m for ok, m in CHECK if not ok]
    print("wrote %d sheets to docs/images/guide/ (%d car, %d controller)" % (len(names), ct, kt))
    for ok, m in CHECK:
        if not ok or "--verbose" in sys.argv:
            print(("PASS  " if ok else "FAIL  ") + m)
    if "--verbose" not in sys.argv:
        for ok, m in CHECK:
            if ok and any(k in m for k in ("pins vs", "clip ids", "clip-less", "every clip", "wiring-guide.md")):
                print("PASS  " + m)
        lay = [m for m in fails if ("overlaps" in m or "border" in m or "clear of labels" in m)]
        if not lay:
            print("PASS  layout: %d sheets, 0 text overlaps, all text inside the border, no wire through a label" % len(names))
    print("SELF-CHECK: %s" % ("PASS" if not fails else "FAIL (%d)" % len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
