#!/usr/bin/env python3
"""Render the 3S 18650 + HW-288 BMS + 12.6V CC/CV charger wiring schematic (Pillow only).

    python cad/render_battery_bms.py   -> docs/images/battery_bms_wiring_diagram.png

Tailored to 3x 18650 (3.7 V, one matched set: 2200 mAh OR 2900 mAh, never mixed) + HW-288 3S 40A balanced BMS + adjustable 12.6 V PSU,
feeding the fpv-supercar XT60 harness. Drawn at 2x and downsampled for crisp anti-aliasing.
"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "docs", "images", "battery_bms_wiring_diagram.png")

W, H = 2200, 1460
S = 2

SLATE_TOP, SLATE_FLOOR = (38, 45, 57), (12, 14, 19)
PANEL, PANEL_EDGE = (24, 29, 38), (74, 85, 104)
BLOCK, BLOCK_EDGE = (36, 43, 55), (98, 110, 130)
PCB_GREEN, PCB_EDGE = (22, 92, 52), (82, 200, 120)
CELL_TEAL, CELL_EDGE = (16, 128, 118), (64, 214, 196)
INK, INK_SOFT, INK_DIM = (240, 243, 248), (174, 184, 200), (120, 130, 148)
RED = (240, 68, 56)
BLACK_WIRE = (18, 20, 26)
BLACK_RIM = (135, 142, 158)
ORANGE = (255, 156, 20)
YELLOW = (255, 214, 24)
CYAN = (32, 214, 255)
BLUE = (78, 148, 255)
GREEN = (74, 218, 112)
WARN_BG, WARN_EDGE = (108, 18, 24), (255, 92, 74)
GOOD_BG, GOOD_EDGE = (18, 72, 46), (74, 218, 112)

_FONTS = {
    "regular": ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"],
    "bold": ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "semibold": ["seguisb.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "mono": ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "courbd.ttf"],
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
            f = ImageFont.load_default()
        _CACHE[key] = f
    return _CACHE[key]


d = None


def P(v):
    return int(round(v * S))


def text(x, y, s, size=16, color=INK, style="regular", anchor="la"):
    d.text((P(x), P(y)), s, font=font(size, style), fill=color, anchor=anchor)


def rect(x0, y0, x1, y1, fill=None, outline=None, width=2, r=10):
    d.rounded_rectangle((P(x0), P(y0), P(x1), P(y1)), radius=P(r), fill=fill, outline=outline, width=P(width))


def dashed_rect(x0, y0, x1, y1, color, width=2, dash=10, gap=7):
    for (ax, ay, bx, by) in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        vertical = (ax == bx)
        pos, end = (min(ay, by), max(ay, by)) if vertical else (min(ax, bx), max(ax, bx))
        while pos < end:
            nxt = min(pos + dash, end)
            if vertical:
                d.line((P(ax), P(pos), P(ax), P(nxt)), fill=color, width=P(width))
            else:
                d.line((P(pos), P(ay), P(nxt), P(ay)), fill=color, width=P(width))
            pos += dash + gap


def wire(pts, color, width=5, rim=None):
    px = [(P(x), P(y)) for x, y in pts]
    if rim is not None:
        d.line(px, fill=rim, width=P(width + 3), joint="curve")
    d.line(px, fill=color, width=P(width), joint="curve")


def dot(x, y, r=6, color=ORANGE):
    d.ellipse((P(x - r), P(y - r), P(x + r), P(y + r)), fill=color, outline=(255, 255, 255), width=P(1))


def pad(x, y, label, align="center", color=(218, 224, 232)):
    rect(x - 20, y - 13, x + 20, y + 13, fill=(190, 198, 210), outline=(255, 255, 255), width=2, r=4)
    text(x, y, label, size=13, color=(15, 20, 28), style="bold", anchor="mm")


def draw_cell(x0, y0, x1, y1, title, polarity_top_plus=True):
    # Cylindrical battery body
    rect(x0, y0 + 10, x1, y1 - 10, fill=CELL_TEAL, outline=CELL_EDGE, width=2, r=12)
    # Top terminal cap
    cap_col = RED if polarity_top_plus else BLACK_RIM
    bot_col = BLACK_RIM if polarity_top_plus else RED
    rect((x0 + x1) / 2 - 22, y0, (x0 + x1) / 2 + 22, y0 + 12, fill=cap_col, outline=INK, width=2, r=4)
    rect((x0 + x1) / 2 - 28, y1 - 12, (x0 + x1) / 2 + 28, y1, fill=bot_col, outline=INK, width=2, r=4)
    # Plus / minus symbols
    text((x0 + x1) / 2, y0 + 36, "+" if polarity_top_plus else "-", size=26,
         color=(255, 230, 225) if polarity_top_plus else (210, 220, 235), style="bold", anchor="mm")
    text((x0 + x1) / 2, y1 - 36, "-" if polarity_top_plus else "+", size=26,
         color=(210, 220, 235) if polarity_top_plus else (255, 230, 225), style="bold", anchor="mm")
    # Label inside
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    text(cx, cy - 16, title, size=16, color=INK, style="bold", anchor="mm")
    text(cx, cy + 8, "18650 3.7V", size=14, color=(220, 248, 244), style="mono", anchor="mm")
    text(cx, cy + 28, "2900 mAh", size=13, color=(200, 238, 232), style="regular", anchor="mm")


def render():
    global d
    canvas = Image.new("RGB", (W * S, H * S), SLATE_FLOOR)
    d = ImageDraw.Draw(canvas)

    # Vertical background gradient
    for y in range(H * S):
        t = y / (H * S - 1)
        c = tuple(int(SLATE_TOP[i] * (1 - t) + SLATE_FLOOR[i] * t) for i in range(3))
        d.line((0, y, W * S, y), fill=c)

    # Header
    text(40, 28, "3S 18650 BATTERY PACK + HW-288 BMS + 12.6 V CHARGER", size=30, color=INK, style="bold")
    text(40, 68, "3 x DAC Components 18650 (3.7 V 2900 mAh)  +  HW-288 3S 40A Balanced BMS  +  Adjustable 12.6 V CV/CC Supply -> XT60 Car Feed",
         size=15, color=INK_SOFT, style="regular")
    text(2160, 42, "fpv-supercar power pack guide", size=15, color=CYAN, style="mono", anchor="ra")
    text(2160, 66, "generated by cad/render_battery_bms.py", size=13, color=INK_DIM, style="mono", anchor="ra")

    # =========================================================================
    # LEFT PANEL: 3S 18650 PACK + HW-288 BMS
    # =========================================================================
    rect(40, 108, 1210, 960, fill=PANEL, outline=PANEL_EDGE, width=2, r=14)
    text(64, 124, "1. SERIES CELL PACK & HW-288 (3S 40A) BMS WIRING", size=19, color=CYAN, style="bold")
    text(64, 150, "Verify all 3 cells are within <= 0.05 V before soldering!  Thick 14-16 AWG wire on power paths; 18-20 AWG on 4.2V / 8.4V taps.",
         size=13, color=INK_SOFT)

    # Three 18650 cells placed cleanly with alternating polarity so series straps are short!
    # Wait: let's match physical orientation:
    # Cell 1 (left): TOP = -, BOTTOM = +  -> Top is 0V (B-), Bottom bridges to Cell 2 -
    # Cell 2 (mid):  TOP = +, BOTTOM = -  -> Bottom is -, Top bridges to Cell 3 -
    # Cell 3 (right):TOP = -, BOTTOM = +  -> Top is -, Bottom is 12.6V (B+)
    c_w = 114
    c1_x0, c1_x1 = 95, 95 + c_w
    c2_x0, c2_x1 = 250, 250 + c_w
    c3_x0, c3_x1 = 405, 405 + c_w
    cy0, cy1 = 260, 600

    draw_cell(c1_x0, cy0, c1_x1, cy1, "CELL 1", polarity_top_plus=False)
    draw_cell(c2_x0, cy0, c2_x1, cy1, "CELL 2", polarity_top_plus=True)
    draw_cell(c3_x0, cy0, c3_x1, cy1, "CELL 3", polarity_top_plus=False)

    c1_mx = (c1_x0 + c1_x1) / 2
    c2_mx = (c2_x0 + c2_x1) / 2
    c3_mx = (c3_x0 + c3_x1) / 2

    # Series straps between cells
    # 4.2V bridge: Cell 1 bottom (+) <-> Cell 2 bottom (-)
    wire([(c1_mx, cy1), (c1_mx, 640), (c2_mx, 640), (c2_mx, cy1)], YELLOW, width=7, rim=INK)
    rect(175, 622, 280, 658, fill=(56, 50, 18), outline=YELLOW, width=2, r=6)
    text(227, 640, "4.2 V (B1)", size=14, color=YELLOW, style="bold", anchor="mm")
    dot(c2_mx, 640, r=6, color=YELLOW)

    # 8.4V bridge: Cell 2 top (+) <-> Cell 3 top (-)
    wire([(c2_mx, cy0), (c2_mx, 220), (c3_mx, 220), (c3_mx, cy0)], BLUE, width=7, rim=INK)
    rect(330, 202, 435, 238, fill=(20, 44, 80), outline=BLUE, width=2, r=6)
    text(382, 220, "8.4 V (B2)", size=14, color=CYAN, style="bold", anchor="mm")
    dot(c3_mx, 220, r=6, color=BLUE)

    # HW-288 3S 40A PCB (drawn vertically matching exact pad layout of photo 6440.jpg!)
    bx0, by0, bx1, by1 = 650, 240, 920, 620
    rect(bx0, by0, bx1, by1, fill=PCB_GREEN, outline=PCB_EDGE, width=3, r=10)
    # White silkscreen banner "3S 40A"
    rect(bx0 + 78, by0 + 12, bx0 + 192, by0 + 44, fill=(240, 244, 248), outline=None, r=4)
    text(bx0 + 135, by0 + 28, "3S 40A  HW-288", size=14, color=(14, 65, 36), style="bold", anchor="mm")

    # Visual landmarks on the PCB matching photo 6440.jpg
    # Left: 2 columns of black MOSFETs
    for row in range(5):
        ry = by0 + 68 + row * 42
        rect(bx0 + 22, ry, bx0 + 66, ry + 32, fill=(24, 26, 32), outline=(90, 96, 110), width=1, r=3)
        rect(bx0 + 76, ry, bx0 + 120, ry + 32, fill=(24, 26, 32), outline=(90, 96, 110), width=1, r=3)
    text(bx0 + 71, by0 + 292, "10x MOSFETs", size=11, color=(190, 235, 200), anchor="mm")

    # Bottom-right: 3x 430 (43 ohm) balance resistors
    for col in range(3):
        rx = bx0 + 150 + col * 34
        rect(rx, by0 + 230, rx + 26, by0 + 282, fill=(26, 28, 34), outline=(180, 186, 198), width=1, r=2)
        text(rx + 13, by0 + 256, "430", size=10, color=INK, style="mono", anchor="mm")
    text(bx0 + 195, by0 + 298, "3x 43 ohm balance", size=11, color=(190, 235, 200), anchor="mm")

    # Exact 6 PCB solder pads from photo 6440.jpg:
    p_0v = (bx0 + 32, by0 + 28)
    p_84v = (bx1 - 32, by0 + 28)
    p_42v = (bx0 + 32, by1 - 24)
    p_pmin = (bx0 + 105, by1 - 24)
    p_ppls = (bx0 + 170, by1 - 24)
    p_126v = (bx1 - 32, by1 - 24)

    pad(*p_0v, "0V")
    pad(*p_84v, "8.4V")
    pad(*p_42v, "4.2V")
    pad(*p_pmin, "P-")
    pad(*p_ppls, "P+")
    pad(*p_126v, "12.6")

    text(p_pmin[0], p_pmin[1] - 24, "(-)", size=12, color=INK, style="bold", anchor="mm")
    text(p_ppls[0], p_ppls[1] - 24, "(+)", size=12, color=INK, style="bold", anchor="mm")

    # Wire routes from Cells -> HW-288 Pad outer edges (never cross pad labels)
    # 1) 0V (Cell 1 Top -) -> Top-left pad 0V left edge
    wire([(c1_mx, cy0), (c1_mx, 185), (600, 185), (600, p_0v[1]), (p_0v[0] - 20, p_0v[1])], BLACK_WIRE, width=7, rim=BLACK_RIM)
    text(350, 174, "0 V (B-)  ·  14-16 AWG Black", size=13, color=INK, style="bold", anchor="mm")

    # 2) 4.2V (B1 tap) -> Bottom-left pad 4.2V left edge
    wire([(c2_mx, 640), (575, 640), (575, p_42v[1]), (p_42v[0] - 20, p_42v[1])], YELLOW, width=4)
    text(455, 656, "4.2 V balance tap  ·  18-20 AWG", size=13, color=YELLOW, style="bold", anchor="mm")

    # 3) 8.4V (B2 tap) -> Top-right pad 8.4V right edge
    wire([(c3_mx, 220), (555, 220), (555, 198), (945, 198), (945, p_84v[1]), (p_84v[0] + 20, p_84v[1])], BLUE, width=4)
    text(785, 184, "8.4 V balance tap  ·  18-20 AWG", size=13, color=CYAN, style="bold", anchor="mm")

    # 4) 12.6V (Cell 3 Bottom +) -> Bottom-right pad 12.6V right edge
    wire([(c3_mx, cy1), (c3_mx, 695), (945, 695), (945, p_126v[1]), (p_126v[0] + 20, p_126v[1])], RED, width=7)
    text(690, 712, "12.6 V (B+)  ·  14-16 AWG Red", size=13, color=RED, style="bold", anchor="mm")

    # Outputs P+ and P- -> XT60 Female (Battery side) from bottom edge of pads
    xt_x0, xt_y0, xt_x1, xt_y1 = 1005, 515, 1175, 635
    rect(xt_x0, xt_y0, xt_x1, xt_y1, fill=(215, 158, 12), outline=(255, 215, 90), width=3, r=10)
    text((xt_x0 + xt_x1) / 2, xt_y0 + 26, "XT60 (FEMALE)", size=16, color=(20, 16, 8), style="bold", anchor="mm")
    text((xt_x0 + xt_x1) / 2, xt_y0 + 50, "Battery Pack Plug", size=13, color=(35, 28, 12), anchor="mm")
    text(xt_x0 + 44, xt_y1 - 28, "+ (flat)", size=13, color=(150, 12, 12), style="bold", anchor="mm")
    text(xt_x1 - 46, xt_y1 - 28, "- (bevel)", size=13, color=(15, 15, 20), style="bold", anchor="mm")

    # Wire P+ -> XT60 + (red) and P- -> XT60 - (black) cleanly without crossing
    wire([(p_ppls[0], p_ppls[1] + 13), (p_ppls[0], 668), (1048, 668), (1048, xt_y1)], RED, width=7)
    wire([(p_pmin[0], p_pmin[1] + 13), (p_pmin[0], 750), (1128, 750), (1128, xt_y1)], BLACK_WIRE, width=7, rim=BLACK_RIM)

    text(900, 772, "COMMON PORT (Charge IN & Motor OUT through XT60)  ·  14-16 AWG silicone", size=13, color=ORANGE, style="bold", anchor="mm")

    # Important note box inside left panel about thin wires seen on user's photos
    rect(64, 800, 1185, 938, fill=WARN_BG, outline=WARN_EDGE, width=2, r=10)
    text(84, 818, "IMPORTANT HARDWARE FIX BEFORE POWERING ON:", size=15, color=(255, 160, 150), style="bold")
    text(84, 846, "1) The thin copper strands on your cell '-' and thin tan wires on HW-288 are TOO THIN for brushless ESC current.", size=14, color=INK)
    text(84, 870, "   Replace 0V, 12.6V, P+, P-, and series bridges with 14-16 AWG wire (or nickel strips + 14-16 AWG to the BMS/XT60).", size=14, color=INK)
    text(84, 896, "2) Keep soldering under 2 seconds per 18650 terminal (lightly scuff + flux first, pre-tin wire), and insulate HW-288", size=14, color=INK)
    text(84, 918, "   with Kapton/heat-shrink so BMS solder joints CANNOT touch the aluminum cell cans.", size=14, color=INK)

    # =========================================================================
    # RIGHT PANEL: MODE A (CAR) & MODE B (CHARGING)
    # =========================================================================
    # Top-Right: MODE A — DRIVING THE CAR
    rect(1235, 108, 2160, 480, fill=PANEL, outline=PANEL_EDGE, width=2, r=14)
    text(1260, 124, "2A. DRIVING MODE (Connect XT60 to Car)", size=19, color=GREEN, style="bold")
    text(1260, 150, "Unplug charger first. Plug battery XT60 into car harness XT60.", size=13, color=INK_SOFT)

    rect(1265, 186, 1435, 290, fill=(215, 158, 12), outline=(255, 215, 90), width=2, r=8)
    text(1350, 215, "CAR XT60", size=16, color=(20, 16, 8), style="bold", anchor="mm")
    text(1350, 240, "11.1 - 12.6 V", size=14, color=(25, 20, 10), style="mono", anchor="mm")
    text(1350, 266, "+ Red / - Black", size=12, color=(40, 30, 15), anchor="mm")

    rect(1520, 180, 1825, 255, fill=BLOCK, outline=BLOCK_EDGE, width=2, r=8)
    text(1672, 202, "30A Brushless ESC", size=15, color=INK, style="bold", anchor="mm")
    text(1672, 224, "A2212 / RS2205  ·  Signal D3", size=13, color=INK_SOFT, anchor="mm")
    text(1672, 243, "RED +5V BEC WIRE CUT!", size=12, color=WARN_EDGE, style="bold", anchor="mm")

    rect(1520, 275, 1825, 355, fill=BLOCK, outline=BLOCK_EDGE, width=2, r=8)
    text(1672, 298, "BlueSky 5 V UBEC (>= 3 A)", size=15, color=ORANGE, style="bold", anchor="mm")
    text(1672, 320, "Feeds Nano 5V, MG90S, SG90,", size=13, color=INK_SOFT, anchor="mm")
    text(1672, 340, "HC-SR04 & 3.3V LDO (Ra-02)", size=13, color=INK_SOFT, anchor="mm")

    wire([(1435, 212), (1520, 212)], RED, width=5)
    wire([(1470, 212), (1470, 298), (1520, 298)], RED, width=5)
    dot(1470, 212, r=5, color=RED)

    wire([(1435, 232), (1520, 232)], BLACK_WIRE, width=5, rim=BLACK_RIM)
    wire([(1485, 232), (1485, 324), (1520, 324)], BLACK_WIRE, width=5, rim=BLACK_RIM)
    dot(1485, 232, r=5, color=BLACK_RIM)

    # Discharge surge tip
    rect(1265, 376, 2135, 464, fill=BLOCK, outline=ORANGE, width=2, r=8)
    text(1282, 392, "18650 DISCHARGE TIP FOR BRUSHLESS LAUNCHES:", size=14, color=ORANGE, style="bold")
    text(1282, 416, "Standard 2900 mAh 18650 cells have higher internal resistance than RC LiPo. On sudden 100% launch spikes,", size=13, color=INK)
    text(1282, 438, "voltage can sag and trigger HW-288 over-current cutoff. Start with the controller Speed Dial at 60-80%!", size=13, color=INK)

    # Bottom-Right: MODE B — CHARGING WITH 12.6V BENCH CHARGER
    rect(1235, 502, 2160, 960, fill=PANEL, outline=PANEL_EDGE, width=2, r=14)
    text(1260, 518, "2B. CHARGING MODE (Adjustable 12V CV/CC Power Supply)", size=19, color=ORANGE, style="bold")
    text(1260, 544, "Unplug battery XT60 from the car completely!  Plug into XT60 charging pigtail -> PSU.", size=13, color=INK_SOFT)

    rect(1265, 580, 1615, 745, fill=BLOCK, outline=CYAN, width=3, r=10)
    text(1440, 602, "ADJUSTABLE CV/CC CHARGER", size=16, color=CYAN, style="bold", anchor="mm")
    rect(1290, 622, 1590, 696, fill=(14, 22, 32), outline=(80, 130, 180), width=2, r=6)
    text(1365, 648, "12.60 V", size=24, color=RED, style="mono", anchor="mm")
    text(1365, 678, "VOLTAGE SET", size=11, color=INK_SOFT, anchor="mm")
    text(1515, 648, "1.00 - 1.50 A", size=22, color=ORANGE, style="mono", anchor="mm")
    text(1515, 678, "CURRENT LIMIT", size=11, color=INK_SOFT, anchor="mm")
    text(1440, 722, "+ Red Output       - Black Output", size=13, color=INK_SOFT, anchor="mm")

    rect(1720, 605, 1920, 720, fill=(215, 158, 12), outline=(255, 215, 90), width=2, r=8)
    text(1820, 632, "PACK XT60", size=16, color=(20, 16, 8), style="bold", anchor="mm")
    text(1820, 658, "+ to P+ (Red)", size=13, color=(150, 12, 12), style="bold", anchor="mm")
    text(1820, 682, "- to P- (Black)", size=13, color=(15, 15, 20), style="bold", anchor="mm")

    wire([(1615, 642), (1720, 642)], RED, width=6)
    wire([(1615, 684), (1720, 684)], BLACK_WIRE, width=6, rim=BLACK_RIM)

    # Exact charging checklist
    rect(1265, 765, 2135, 940, fill=GOOD_BG, outline=GOOD_EDGE, width=2, r=10)
    text(1285, 782, "SAFE CHARGING SEQUENCE (STEP BY STEP):", size=14, color=GREEN, style="bold")
    text(1285, 808, "1. Set PSU to EXACTLY 12.60 V and 1.0 - 1.5 A BEFORE connecting battery (12.0 V only charges ~80%; >12.6 V damages cells!).", size=13, color=INK)
    text(1285, 832, "2. Double-check multimeter polarity: + PSU -> XT60 + (P+),  - PSU -> XT60 - (P-).  Connect battery.", size=13, color=INK)
    text(1285, 856, "3. Charger holds 1.0-1.5 A (CC) until 12.6 V, then current tapers down (CV). HW-288's 43 ohm resistors balance at 4.2 V/cell.", size=13, color=INK)
    text(1285, 880, "4. DONE when current drops below ~0.10 A (~2.5-3 hrs from empty). Unplug XT60 FIRST, then turn OFF bench PSU!", size=13, color=INK)
    text(1285, 906, "WARNING: Never leave charging unattended, and never leave battery plugged into an unpowered bench PSU (can back-drain!).", size=13, color=(255, 195, 120), style="bold")

    # =========================================================================
    # BOTTOM PANEL: SAFETY CHECKLIST + PHYSICAL FIT IN CAR BAY
    # =========================================================================
    rect(40, 982, 1180, 1425, fill=PANEL, outline=PANEL_EDGE, width=2, r=14)
    text(64, 1000, "3. PRE-ASSEMBLY SAFETY CHECKLIST (MUST PASS BEFORE SOLDERING)", size=18, color=YELLOW, style="bold")
    checks = [
        ("Cell Voltage Balance:", "Measure all 3 cells individually. Must be within <= 0.05 V (e.g. 3.82 V, 3.84 V, 3.83 V). Charge separately first if needed."),
        ("Pad Order Check:", "Match HW-288 markings strictly: 0V -> C1(-),  4.2V -> C1(+)/C2(-),  8.4V -> C2(+)/C3(-),  12.6V -> C3(+)."),
        ("Wake-Up Activation:", "Many HW-288 boards sleep with 0 V on P+/P- after assembly until 12.6 V is briefly applied to P+/P- to wake the MOSFETs."),
        ("Short-Circuit Protection:", "Put fish-paper rings on cell + ends, wrap completed pack in Kapton/electrical tape or big heat-shrink."),
        ("Never Charge Through ESC:", "Never leave the car connected while charging. Always isolate the pack via its XT60 plug."),
        ("Matched Cells Only:", "Never mix 2200 mAh (purple) and 2900 mAh (teal) cells in one 3S pack. Build it from 3 cells of ONE set."),
    ]
    yy = 1040
    for head, desc in checks:
        text(66, yy, "- " + head, size=14, color=INK, style="bold")
        text(275, yy, desc, size=13, color=INK_SOFT)
        yy += 64

    rect(1205, 982, 2160, 1425, fill=PANEL, outline=PANEL_EDGE, width=2, r=14)
    text(1230, 1000, "4. PHYSICAL PLACEMENT IN VARIANT A CAR BAY (cad/parts.py Verified)", size=18, color=CYAN, style="bold")

    # Top-down / cross-section schematic of how 3x 18650 + HW-288 fits on deck
    # Deck outline: X -48..+26, Y -45.5..+45.5 (RAIL_Y0 = 45.5 mm)
    dx0, dy0, dx1, dy1 = 1240, 1050, 1660, 1380
    rect(dx0, dy0, dx1, dy1, fill=(28, 34, 44), outline=BLUE, width=2, r=8)
    text(1450, 1068, "01b CHASSIS DECK (91 mm clear width)", size=13, color=BLUE, style="bold", anchor="mm")

    # 3 flat cells placed TRANSVERSELY across Y (65 mm wide across Y = +/-32.5, 55.8 mm along X = -46..+9.8)
    for idx, off_x in enumerate((-74, 0, 74)):
        cx = 1445 + off_x
        rect(cx - 32, 1095, cx + 32, 1320, fill=CELL_TEAL, outline=CELL_EDGE, width=2, r=8)
        if idx != 1:
            text(cx, 1122 if idx == 0 else 1295, f"#{idx + 1}", size=12, color=INK, style="bold", anchor="mm")

    # BMS PCB mounted flat on top of pack
    dashed_rect(1365, 1142, 1525, 1278, ORANGE, width=2, dash=8, gap=5)
    rect(1375, 1172, 1515, 1248, fill=(22, 82, 48), outline=PCB_EDGE, width=2, r=6)
    text(1445, 1200, "HW-288 BMS", size=13, color=INK, style="bold", anchor="mm")
    text(1445, 1222, "(55 x 41 on top)", size=11, color=(200, 245, 215), anchor="mm")

    text(1450, 1358, "Transverse X -46..+9.8 clears Nano & edge ESC/UBEC", size=13, color=GREEN, style="bold", anchor="mm")

    # Fitment specs on right side of Box 4
    specs = [
        ("Transverse Width:", ["Cells 65 mm across Y = +/-32.5 mm vs 91 mm clear deck;"]),
        ("ESC / UBEC Clear:", ["ESC 51x26x9 on edge, Y 34.5..43.5: +2.0 mm to pack, +2.0 to rail.",
                               "UBEC 35x16x7 on edge, Y -42..-35: +2.5 mm to pack, +3.5 to rail."]),
        ("Printed Saddle (7 mm fences):", ["Rear fence X -47.7..-46.2 + side stops Y +/-32.7 on 01b, front",
                                           "stops X 10..11.6 on 01a: 0.2 mm fit, lifts straight out (+Z)."]),
        ("Bay Length:", ["55.8 mm along X = -46..+9.8 -> 02 +6 mm, Nano cradle +0.9 mm."]),
        ("Roof Clearance:", ["Pack (19 mm) + BMS (6 mm) = Z 37 vs 57 mm roof -> +20 mm headroom."]),
    ]
    sy = 1046
    for k, lines in specs:
        text(1690, sy, k, size=14, color=CYAN, style="bold")
        sy += 20
        for ln in lines:
            text(1690, sy, ln, size=13, color=INK_SOFT)
            sy += 20
        sy += 14

    out = canvas.resize((W, H), Image.Resampling.LANCZOS)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.save(OUT, optimize=True)
    print(f"Saved: {OUT} ({W}x{H})")


if __name__ == "__main__":
    render()
