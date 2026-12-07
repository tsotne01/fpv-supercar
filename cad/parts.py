"""Parametric part library for the fpv-supercar (1:12, PLA, modular).

Car frame (mm): +X forward, +Y left, +Z up, ground at Z = 0, chassis centre
at X = 0.  Most parts are modelled directly in the car frame so the assembly
is exact; ``print_*`` functions return the printable orientation and
``generate_stl.py`` drops each one onto the bed corner.

Only the printed parts live in the STL files.  ``hardware_*`` builders return
render-only stand-ins (motor, battery, servos, sensors, tyres) used by
``render_previews.py`` to show how the electronics fit.
"""
import math

import meshkit as mk
from meshkit import capsule, circle, extrude, hexagon, rect, rrect, slot, star_band

# --------------------------------------------------------------------------
# Printer envelope: Elegoo Neptune 4 bed is 225 x 225 x 265 mm; every part
# must fit 200 x 200 x 240 mm to leave room for a brim / skirt.
# --------------------------------------------------------------------------
BED_LIMIT = (200.0, 200.0, 240.0)

# Fasteners (mm)
M3 = 3.3           # M3 clearance hole
M3_PILOT = 2.8     # M3 self-tapping pilot
M2_PILOT = 1.8     # M2 / servo screw pilot
SEG = 20           # facets for small holes

# Drivetrain -----------------------------------------------------------------
MODULE = 1.0               # M1.0: the 48T spur still clears the ground under 54 mm wheels
PINION_TEETH = 14
SPUR_TEETH = 42
SPUR_TEETH_HT = 48
GEAR_WIDTH = 8.0
PRESSURE_ANGLE = 20.0
CENTER_DIST = MODULE * (PINION_TEETH + SPUR_TEETH) / 2.0       # 28.0 mm
CENTER_DIST_HT = MODULE * (PINION_TEETH + SPUR_TEETH_HT) / 2.0  # 31.0 mm
MIN_GROUND_CLEARANCE = 2.0  # hard limit for every spur tip (mm)
MOTOR_ANGLE = 25.0          # motor sits forward + up of the axle (deg)
MOTOR_HOLES = (16.0, 19.0)  # A2212/10T and RS2205 share the 16 x 19 M3 cross
A2212_BORE = 3.2            # 3.17 mm shaft
RS2205_BORE = 5.0           # M5 prop shaft
RS2205_OD = 28.0            # measured 27.5..28.0 mm bell
RS2205_BODY_H = 18.0        # base + bell height from the mount face
RS2205_SHAFT_L = 13.0       # M5 prop shaft above the bell (31 mm overall)
M5_NUT_AF = 8.1

# Bearings / axle (608zz = 8 x 22 x 7) ----------------------------------------
BEARING_OD = 22.0
BUSHING_OD = 21.75         # 0.25 mm diametral clearance inside 22 mm pocket
BEARING_W = 7.0
AXLE_D = 8.0
BUSHING_ID = 8.35
AXLE_HEX_AF = 6.9           # hex corners 7.97 mm, slide through 8 mm bore AND 7.15 mm spur hex
HEX_BORE_AF = 7.15          # mating hex socket in wheels / spur

# Wheels & layout ---------------------------------------------------------
WHEEL_OD = 54.0
WHEEL_W = 22.0
AXLE_Z = WHEEL_OD / 2.0
TRACK_HALF = 76.0             # +6.0 mm per side so full +/-21 deg front tyres clear boxed hatch/skirts by >= 1.4 mm
FRONT_AXLE_X = 105.0
REAR_AXLE_X = -100.0
KINGPIN_Y = 40.0
STEER_ARM = 16.0
ACKERMANN_DEG = math.degrees(math.atan2(KINGPIN_Y, FRONT_AXLE_X - REAR_AXLE_X))

# Chassis -----------------------------------------------------------------
CH_Z0 = 7.0
CH_T = 5.0
CH_TOP = CH_Z0 + CH_T
CH_HALF_W = 57.5
CH_FRONT = 140.0
CH_REAR = -140.0
LAP = 10.0                  # lap joint spans X in [-LAP, +LAP]
NARROW_X0, NARROW_X1, NARROW_HALF_W = 62.0, 72.0, 46.0
RAIL_Y0, RAIL_Y1, RAIL_H = 45.5, 51.5, 10.0
RAIL_TOP = CH_TOP + RAIL_H
LEDGE_HOLE_Y = 51.5
RAIL_FRONT_X = (LAP, 58.0)          # stops 4.3 mm clear behind hatch wheel skirts
RAIL_REAR_X = (-130.0, LAP)         # rear rails run past rear clip behind tyre
POD_TAB_X = (-32.0, 28.0)           # locating feet + deck retention pins
LAP_HOLES = [(sx * 5.0, sy * 30.0) for sx in (-1, 1) for sy in (-1, 1)] + \
    [(0.0, sy * LEDGE_HOLE_Y) for sy in (-1, 1)]

# Tool-free snap-fit retention (PLA compliant cantilevers) -------------------
SNAP_CLR = 0.30                     # print clearance on every snap / tongue interface
SNAP_WIN_Z = (15.0, 19.0)           # catch windows cut through the chassis rails
SNAP_WIN_HALF_X = 4.0
SNAP_BEAM_T = 1.4                   # cantilever thickness (deflects in Y)
SNAP_BARB = 1.0                     # barb depth measured from the beam face
SNAP_ATTACH_Z = (27.0, 30.0)        # canopy clips hang from a block at this height
CANOPY_REAR_CLIP_X = (-120.0,)      # 11b: locking clips + rear-extended thumb tabs clear of tyre
CANOPY_SIDE_CLIP_X = (-66.0, -40.0, 22.0, 50.0)   # 45 deg detent clips (lift-off hatch + 11b front)
CANOPY_SPLIT_X = -56.0              # 11 battery hatch (front) / 11b Kamm-tail cover (rear) shut line
CANOPY_LAP = 6.0                    # 11b recessed sleeve under the vertical-lift hatch
POD_CLIP_X = (-54.0, -10.0, 36.0)   # side-pod locking clips, outside the rails (6+ mm between windows)
TONGUE_X = (49.0, 62.0)             # kept only as front alignment guide zone reference
KEEPER_Y = (RAIL_Y0, RAIL_Y1 - 2.5)
KEEPER_ROOF_T = 2.0
TONGUE_T = 2.8

# Battery bay: 2S / 3S LiPo up to 76 x 36 x 25 mm, lifted straight out
BATTERY_BAY = (-48.0, 26.0, 18.0, CH_TOP + 25.0)    # x0, x1, half-width, top Z
ELECTRONICS_TOP = CH_TOP + 25.0     # Nano + Ra-02 envelope (25 mm above the deck)

# Electronics footprints (car frame)
NANO_C = (35.0, -30.0)
NANO_PITCH = (43.18, 15.24)        # classic Nano M2 pattern: kept only as corner rest pads (+ M2 pilot)
RA02_C = (40.0, 30.0)
M3_GRID = [(x, y) for x in (26.0, 36.0, 46.0, 56.0) for y in (-12.0, 0.0, 12.0)]   # universal M3 grid in 01a

# Real modules measured from the owner's parts (render stand-ins + blueprint).
# Arduino Nano USB-C clone: 45 x 18 mm PCB (~47 mm over the USB-C shroud) with
# PE0 / PE1 pads in the corners and NO M2 mounting holes.
NANO_PCB = (45.0, 18.0, 1.6)       # L x W x t
NANO_USB_SHROUD = 2.0              # USB-C receptacle overhangs the PCB end by ~2 mm
# Ai-Thinker Ra-02 breakout: 19 x 25 mm blue PCB, IPEX pigtail, dual bottom pin
# headers and NO corner holes.  In the car it lies 25 mm along X (clear of the
# +Y hatch clip beam); in the controller 25 mm along Y (IPEX toward the SMA).
RA02_PCB = (19.0, 25.0, 1.6)       # controller: X x Y x t
RA02_CAR_PCB = (RA02_PCB[1], RA02_PCB[0], RA02_PCB[2])   # car: 25 along X x 19 along Y

# Printed snap cradles for the hole-less PCBs (01a and 16).  The PCB drops on
# end ledges / corner rest pads (centre open for solder joints and bent header
# wires) inside a 1.4 mm wall pocket with +0.25 mm slip per side; two compliant
# fingers (cut free by 0.8 mm slits) carry 0.4 mm snap bumps over its top edge.
CRADLE_FIT = 0.25                  # slip fit per side round every PCB
CRADLE_WALL = 1.4
CRADLE_LIP = 1.0                   # wall rim above the PCB top face
CRADLE_TAB = 0.4                   # inward snap bump over the PCB top edge
CRADLE_TAB_L = 8.0                 # snap finger length (Nano); Ra-02 uses 6 mm
CRADLE_SLIT = 0.8                  # slit either side of a snap finger (2 extrusion lines)
NANO_SEAT_DZ = 6.0                 # PCB underside above the deck (car) / floor (controller: 5.0)
NANO_USB_CUT = 13.0                # open USB-C end: plug overmold is ~12 x 6.5 mm
RA02_NOTCH = 6.0                   # IPEX pigtail notch in both short end walls

# 3S 18650 + HW-288 saddle: low vertical fences, 0.2 mm off the pack, so the
# pack cannot slide in X / Y but still lifts straight out (+Z) once unstrapped.
PACK_FIT = 0.2
SADDLE_H = 7.0                     # Z CH_TOP .. CH_TOP + 7
SADDLE_REAR_T = 1.5                # rear fence on 01b
SADDLE_SIDE_T = 1.4                # side corner stops on 01b
SADDLE_FRONT_T = 1.6               # front stops on 01a (ahead of the lap joint)
SADDLE_REAR_Y = 28.0               # rear fence spans Y -28..+28 (corner gaps = lead exits)
SADDLE_SIDE_X = 10.0               # side stops run X x0 .. x0 + 10
SADDLE_FRONT_Y = (18.5, 30.0)      # |Y| of the front stops: the 36 mm LiPo option still passes between them
VELCRO_SLOTS = [(xc, s * 21.0) for xc in (-38.0, -18.0) for s in (-1, 1)]   # 12 x 3 strap slots in 01b
VELCRO_SLOT = (12.0, 3.0)

# On-edge ESC / UBEC: twin vertical guide ribs (U-channels) standing on the deck.
EDGE_RIB_T = 1.2
EDGE_FIT = 0.2                     # per side
ESC_RIB_H = 12.0                   # Z 12..24
UBEC_RIB_H = 9.0                   # Z 12..21
LAP_RIB_CLR = (1.5, 0.5)           # ESC ribs stop 1.5 mm behind / start 0.5 mm ahead of the lap joint
UBEC_RIB_INSET = 3.0               # UBEC ribs stop 3 mm short of each end (JST leads exit freely)
CLIP_FLEX = 1.0                    # 11 side-clip beams deflect ~1 mm inboard while the hatch is pressed on
# 30A brushless ESC (heatsink + red PCB + green capacitor) and BlueSky 5 V UBEC
# (heatshrink, red JST leads) stand on edge in the clear deck corridors between
# the transverse 18650 pack (Y +/-32.5) and the rails (Y +/-45.5).  Both stay
# out of the 11 hatch side-clip beams at X -40 (beam inner face Y 43.8, deflects
# ~1 mm inboard while the hatch is pressed on): the ESC sits forward of that
# clip, between it and the X 22 clip; the UBEC sits 1.5 mm inboard of it.
ESC_SIZE = (51.0, 26.0, 9.0)       # L (incl. capacitor) x W x T
ESC_BOX = (-34.5, 34.5, CH_TOP, 16.5, 43.5, CH_TOP + ESC_SIZE[1])        # +Y corridor, on edge
UBEC_SIZE = (35.0, 16.0, 7.0)      # L x W x T
UBEC_BOX = (-52.0, -42.0, CH_TOP, -17.0, -35.0, CH_TOP + UBEC_SIZE[1])   # -Y corridor, on edge
# 3S 18650 pack (3 x 18.6 mm over the wrap x 65 mm), transverse across Y
CELL_D, CELL_L, CELLS = 18.6, 65.0, 3
PACK_18650 = (BATTERY_BAY[0] + 2.0, -CELL_L / 2.0, CH_TOP,
              BATTERY_BAY[0] + 2.0 + CELLS * CELL_D, CELL_L / 2.0, BATTERY_BAY[3])   # X -46..+9.8, Y +/-32.5
SERVO_SHAFT = (70.0, 0.0)          # MG90S output shaft
SERVO_BODY = (12.2, 22.8)          # x, y
SERVO_SHAFT_OFFSET = 5.4           # shaft offset from body centre along Y
SERVO_EAR_PITCH = 27.8
SPLITTER_HOLES = [(120.0, -10.0), (120.0, 10.0), (133.0, -10.0), (133.0, 10.0)]   # inboard of the V-156 pad

# Rear drive module (part 02) placement
SPUR_Y0 = 15.0                      # spur + pinion plane Y in [15, 23]
MOTOR_PLATE_Y = (-14.0, -9.0)       # shifted +4 mm so both A2212 and RS2205 shafts reach pinion lock
UPRIGHT_Y = 35.0                    # inner face of each bearing tower
GEAR_SLOT = (-130.0, 13.0, -70.0, 25.0)   # spur well (48T tip radius 25 mm)
PAD_HOLES = [(REAR_AXLE_X - 22, -38.5), (REAR_AXLE_X + 22, -38.5),
             (REAR_AXLE_X - 22, 38.5), (REAR_AXLE_X + 22, 38.5),
             (REAR_AXLE_X + 4, -23.0), (REAR_AXLE_X + 32, -23.0)]
# 15 flap bracket: 3 x M3; the two at +Y also clamp the diffuser flange
BRACKET_HOLES = [(-134.0, 10.0), (-134.0, 22.0), (-134.0, -29.0)]
DIFFUSER_OUTER_HOLES = [(-131.0, -53.8), (-131.0, 53.8)]
DIFFUSER_HOLES = DIFFUSER_OUTER_HOLES + BRACKET_HOLES[:2]

# Ground-effect underbody: twin Venturi tunnels between a centre keel and
# outer keels hanging 3 mm under the deck (keel bottom Z 4, tunnel roof Z 7)
KEEL_Z = 4.0
TUNNEL_Y_IN = 26.0                  # tunnel inner wall = centre-keel edge
TUNNEL_X = (62.0, -140.0)           # inlet (behind the front wheels) -> diffuser entry
TUNNEL_Y_OUT = None                 # set below (needs pchip)

# Kamm tail flap (14) + SG90 bracket (15)
FLAP_LE_X, FLAP_TE_X = -124.4, -141.0
FLAP_HALF_W = 44.0
FLAP_T = 2.0
FLAP_PIVOT = (-125.0, 44.5)         # x, z of the 1.75 mm filament hinge pin
FLAP_MAX_DEG = 18.0                 # airbrake / trim travel (cruise = 0, flush)
FLAP_KNUCKLE_Y = (29.6, 32.4)
CHEEK_Y = (26.0, 29.3)
SG90_BODY = (-140.0, -24.0, 15.0, -117.5, -1.3, 26.8)    # lying on its side, shaft along +Y
SG90_SHAFT = (-122.85, 20.9)        # x, z
FLAP_HORN = (-133.0, 39.5)          # x, z of flap horn hole (clean >= 70 deg transmission angle)


def motor_center(cd=CENTER_DIST):
    a = math.radians(MOTOR_ANGLE)
    return REAR_AXLE_X + cd * math.cos(a), AXLE_Z + cd * math.sin(a)


def hole(x, y, d, n=SEG):
    return circle(x, y, d / 2.0, n)


def cyl(cx, cy, r, z0, z1, n=40, bore=None, axis="z"):
    """Cylinder / tube.  axis 'z': (cx, cy) in XY; 'y': (cx, cy) = (x, z); 'x': (y, z)."""
    if bore:
        body = star_band(circle(0, 0, r, n), circle(0, 0, bore / 2.0, n), z0, z1)
        body = mk.translate(body, cx, cy, 0)
    else:
        body = mk.prism(circle(cx, cy, r, n), (), z0, z1)
    if axis == "z":
        return body
    if axis == "y":
        return mk.map_plane(body, "xz")
    return mk.map_plane(body, "yz")


def box(x0, y0, z0, x1, y1, z1):
    return mk.prism(rect(x0, y0, x1, y1), (), z0, z1)


# --------------------------------------------------------------------------
# Gears (involute, module 1.0, 20 deg)
# --------------------------------------------------------------------------
def gear_profile(teeth, module=MODULE, backlash=0.12, flank_pts=6):
    pa = math.radians(PRESSURE_ANGLE)
    rp = module * teeth / 2.0
    ra = rp + module
    rf = rp - 1.25 * module
    rb = rp * math.cos(pa)
    inv = lambda a: math.tan(a) - a
    half_p = (math.pi * module / 2.0 - backlash) / (2.0 * rp)

    def psi(r):
        return half_p + inv(pa) - inv(math.acos(min(1.0, rb / r)))

    r0 = max(rb, rf + 0.05)
    radii = [r0 + (ra - r0) * k / (flank_pts - 1) for k in range(flank_pts)]
    pitch = mk.TAU / teeth
    pts = []
    for t in range(teeth):
        c = t * pitch
        if rf < r0:
            pts.append((rf, c - psi(r0) - 0.004))
        for r in radii:
            pts.append((r, c - psi(r)))
        for k in (1, 2):
            pts.append((ra, c - psi(ra) + 2 * psi(ra) * k / 3.0))
        for r in reversed(radii):
            pts.append((r, c + psi(r)))
        if rf < r0:
            pts.append((rf, c + psi(r0) + 0.004))
        a0 = c + psi(r0) + 0.004
        a1 = c + pitch - psi(r0) - 0.004
        for k in (1, 2, 3):
            pts.append((rf, a0 + (a1 - a0) * k / 4.0))
    return [(r * math.cos(a), r * math.sin(a)) for r, a in pts]


def gear(teeth, bore_poly, hub_od=None, hub_h=0.0, hub_bore=None):
    body = star_band(gear_profile(teeth), bore_poly, 0.0, GEAR_WIDTH)
    if hub_od:
        body += star_band(circle(0, 0, hub_od / 2.0, 48), hub_bore or bore_poly, GEAR_WIDTH, GEAR_WIDTH + hub_h)
    return body


def pinion_a2212():
    """03a: 14T pinion, 3.2 mm bore, solid reinforced collar with radial M3 set-screw bore."""
    bore = circle(0, 0, A2212_BORE / 2.0, 48)
    g = star_band(gear_profile(PINION_TEETH), bore, 0.0, GEAR_WIDTH)
    # Collar from Z=8..14 (Y=23..29 in assembly), radial hole at Z=10.0 (Y=25.0)
    # Built as full thick boss + radial drill tunnel approximated by clean notched ring + solid upper cap
    collar = circle(0, 0, 7.6, 48)
    z1, z2, z3, z4 = GEAR_WIDTH, GEAR_WIDTH + 0.6, GEAR_WIDTH + 3.4, GEAR_WIDTH + 6.0
    g += star_band(collar, bore, z1, z2)
    # 2.6 mm radial pilot slot (allows M3 grub screw to tap cleanly into solid walls & press flat)
    half_ang = math.asin(min(0.9, 1.35 / 4.2))
    g += star_band(collar, bore, z2, z3, keep=lambda a: not (a < half_ang or a > mk.TAU - half_ang))
    g += star_band(collar, bore, z3, z4)
    return g


def pinion_rs2205():
    """03b: 14T pinion, 5.0 mm bore + recessed hexagonal M5 nut trap (Y=20..26.5) for short RS2205 shafts."""
    bore = circle(0, 0, RS2205_BORE / 2.0, 48)
    # Teeth span 0..8, nut trap recessed from Z=5.0..11.5 so M5 prop nut reaches even short M5 shafts
    g = star_band(gear_profile(PINION_TEETH), bore, 0.0, 5.0)
    g += star_band(gear_profile(PINION_TEETH), hexagon(0, 0, M5_NUT_AF), 5.0, GEAR_WIDTH)
    collar = circle(0, 0, 7.2, 48)
    g += star_band(collar, hexagon(0, 0, M5_NUT_AF), GEAR_WIDTH, GEAR_WIDTH + 3.5)
    return g


def spur(teeth):
    """04 / 04b: spur with 7.15 mm hex socket + 15 mm hub reaching +Y bearing inner race (Y=23..37.8)."""
    # Hub extends +14.8 mm (+Y from Y=23 to 37.8) to register solidly against +Y 608zz/05a inner race (UPRIGHT_Y+3=38)
    return gear(teeth, hexagon(0, 0, HEX_BORE_AF, math.radians(0)), hub_od=13.5, hub_h=14.8)


# --------------------------------------------------------------------------
# 01a / 01b chassis halves (lap joint at X = 0)
# --------------------------------------------------------------------------
def rail_windows():
    return sorted(CANOPY_REAR_CLIP_X + CANOPY_SIDE_CLIP_X + POD_CLIP_X)


def snap_window(x):
    """(x0, x1, z0, z1) of the catch window cut through a rail at clip station x."""
    return x - SNAP_WIN_HALF_X, x + SNAP_WIN_HALF_X, SNAP_WIN_Z[0], SNAP_WIN_Z[1]


def _rail(x0, x1, side):
    """Canopy / pod rail with through windows (in Y) that the snap barbs catch."""
    wins = []
    for x in rail_windows():
        if x0 + 2.0 < x - SNAP_WIN_HALF_X and x + SNAP_WIN_HALF_X < x1 - 2.0:
            a, b, c, d = snap_window(x)
            wins.append(rect(a, c, b, d))
    r = extrude(rect(x0, CH_TOP, x1, RAIL_TOP), wins, RAIL_Y0, RAIL_Y1, "xz", "rail")
    return r if side > 0 else mk.mirror(r, "y")


def tongue_keeper(side):
    """Hood on the front rail tip: the canopy slide tongue pushes in from -X."""
    x0, x1 = TONGUE_X
    z_slot = RAIL_TOP + TONGUE_T + SNAP_CLR
    prof = [(x0 + 1.0, z_slot), (x1 - 2.0, z_slot), (x1 - 2.0, RAIL_TOP), (x1, RAIL_TOP),
            (x1, z_slot + KEEPER_ROOF_T), (x0 + 2.2, z_slot + KEEPER_ROOF_T), (x0, z_slot + 0.6)]
    k = extrude(prof, (), KEEPER_Y[0], KEEPER_Y[1], "xz", "keeper")
    return k if side > 0 else mk.mirror(k, "y")


# --------------------------------------------------------------------------
# Ground-effect underbody keels (part of 01a / 01b)
# --------------------------------------------------------------------------
def _keel(outline, holes, name):
    """Keel prism (Z 4..7) taking every plate hole that lies inside it; a hole
    straddling a keel edge is a layout error."""
    ring = mk.ensure_ccw(outline)
    keep = []
    for h in holes:
        inside = [mk.point_in_polygon(x, y, ring) for x, y in h]
        if all(inside):
            keep.append(h)
        elif any(inside):
            raise ValueError("%s: hole at (%.1f, %.1f) straddles the keel edge" % (name, h[0][0], h[0][1]))
    return mk.prism(ring, keep, KEEL_Z, CH_Z0, name)


def _outer_keel_ring(x0, x1, side):
    xs = stations(x0, x1, 2.0)[::-1]                 # +X -> -X along the tunnel wall
    pts = [(x, TUNNEL_Y_OUT(x)) for x in xs] + [(x0, CH_HALF_W), (x1, CH_HALF_W)]
    return [(x, side * y) for x, y in pts]


def keels_front(holes=()):
    x0, x1 = -LAP, TUNNEL_X[0]
    out = _keel(rect(x0, -TUNNEL_Y_IN, x1, TUNNEL_Y_IN), holes, "keel_centre_front")
    for s in (-1, 1):
        out += _keel(_outer_keel_ring(x0, x1, s), holes, "keel_outer_front")
    return out


def keels_rear(holes=()):
    x0, x1 = -122.0, -LAP                            # the diffuser flange continues them to X -140
    yi = TUNNEL_Y_IN
    gy = GEAR_SLOT[1] - 1.0                          # step round the spur well
    centre = [(x0, -yi), (x1, -yi), (x1, yi), (GEAR_SLOT[2] + 1.0, yi), (GEAR_SLOT[2] + 1.0, gy), (x0, gy)]
    out = _keel(centre, holes, "keel_centre_rear")
    for s in (-1, 1):
        out += _keel(_outer_keel_ring(x0, x1, s), holes, "keel_outer_rear")
    return out


def _tube_at(x, y, od, bore, z0, z1):
    return mk.translate(star_band(circle(0, 0, od / 2.0, 32), circle(0, 0, bore / 2.0, 32), z0, z1), x, y, 0)


def _lap_holes():
    return [hole(x, y, M3) for x, y in LAP_HOLES]


# --------------------------------------------------------------------------
# Retention for the measured electronics + battery (01a, 01b, 16)
# --------------------------------------------------------------------------
def side_clip_beams():
    """(x0, x1, inner |Y| face) of every 11 / 11b side-clip beam (they hang inside the rails)."""
    hw = SNAP_WIN_HALF_X - SNAP_CLR
    return [(x - hw, x + hw, RAIL_Y0 - SNAP_CLR - SNAP_BEAM_T) for x in CANOPY_SIDE_CLIP_X]


def _split_span(a, b, gaps, min_len=3.0):
    """[a, b] minus the open intervals ``gaps``; pieces shorter than min_len are dropped."""
    out = [(a, b)]
    for g0, g1 in gaps:
        nxt = []
        for p, q in out:
            if g1 <= p or g0 >= q:
                nxt.append((p, q))
                continue
            if g0 > p:
                nxt.append((p, g0))
            if g1 < q:
                nxt.append((g1, q))
        out = nxt
    return [(p, q) for p, q in out if q - p >= min_len]


def pcb_cradle_spec(which):
    """Parameters of one PCB snap cradle.  ``which``: car_nano, car_ra02, ctrl_nano, ctrl_ra02.

    size = PCB (along, across) in the local frame whose 'along' axis is world X
    (axis 'x') or world Y (axis 'y'); usb = +1 / -1 opens that 'along' end."""
    if which == "car_nano":
        return dict(name=which, c=NANO_C, size=NANO_PCB[:2], axis="x", z0=CH_TOP, seat=CH_TOP + NANO_SEAT_DZ,
                    usb=1, notch=False, ledge=1.4, tab_l=CRADLE_TAB_L, pads=NANO_PITCH, pad_od=5.5)
    if which == "car_ra02":
        return dict(name=which, c=RA02_C, size=RA02_CAR_PCB[:2], axis="x", z0=CH_TOP, seat=CH_TOP + 6.0,
                    usb=0, notch=True, ledge=1.2, tab_l=6.0, pads=None, pad_od=0.0)
    if which == "ctrl_nano":
        return dict(name=which, c=CTRL_NANO, size=NANO_PCB[:2], axis="x", z0=CTRL_FLOOR, seat=CTRL_FLOOR + 5.0,
                    usb=-1, notch=False, ledge=1.4, tab_l=CRADLE_TAB_L, pads=NANO_PITCH, pad_od=5.0)
    if which == "ctrl_ra02":
        return dict(name=which, c=CTRL_RA02, size=(RA02_PCB[1], RA02_PCB[0]), axis="y", z0=CTRL_FLOOR,
                    seat=CTRL_FLOOR + 5.0, usb=0, notch=True, ledge=1.2, tab_l=6.0, pads=None, pad_od=0.0)
    raise ValueError(which)


def cradle_pocket(sp):
    """World (x0, y0, x1, y1) of the PCB pocket (PCB + CRADLE_FIT per side) and the wall top Z."""
    a, b = sp["size"][0] / 2.0 + CRADLE_FIT, sp["size"][1] / 2.0 + CRADLE_FIT
    cx, cy = sp["c"]
    top = sp["seat"] + NANO_PCB[2] + CRADLE_LIP
    if sp["axis"] == "x":
        return (cx - a, cy - b, cx + a, cy + b), top
    return (cx - b, cy - a, cx + b, cy + a), top


def _cradle_rect(sp, u0, v0, u1, v1):
    """Local (along u, across v) rectangle -> world (x0, y0, x1, y1); axis 'y' turns +90 deg: (u, v) -> (-v, u)."""
    cx, cy = sp["c"]
    if sp["axis"] == "x":
        return (cx + u0, cy + v0, cx + u1, cy + v1)
    return (cx - v1, cy + u0, cx - v0, cy + u1)


def pcb_cradle_boxes(sp):
    """[(kind, (x0, y0, z0, x1, y1, z1))] for every wall / finger / ledge of a PCB snap cradle."""
    A, B = sp["size"][0] / 2.0 + CRADLE_FIT, sp["size"][1] / 2.0 + CRADLE_FIT
    t, z0, seat = CRADLE_WALL, sp["z0"], sp["seat"]
    _pocket, top = cradle_pocket(sp)
    tl, sl = sp["tab_l"] / 2.0, CRADLE_SLIT
    out = []

    def add(kind, u0, v0, u1, v1, za, zb):
        x0, y0, x1, y1 = _cradle_rect(sp, u0, v0, u1, v1)
        out.append((kind, (x0, y0, za, x1, y1, zb)))
    for s in (-1, 1):                                     # long walls, each with a free snap finger
        v0, v1 = (B, B + t) if s > 0 else (-B - t, -B)
        add("wall", -A - t, v0, -tl - sl, v1, z0, top)
        add("finger", -tl, v0, tl, v1, z0, top)
        add("wall", tl + sl, v0, A + t, v1, z0, top)
    for e in (-1, 1):                                     # end walls + end ledges
        u0, u1 = (A, A + t) if e > 0 else (-A - t, -A)
        l0, l1 = (A - sp["ledge"], A) if e > 0 else (-A, -A + sp["ledge"])
        if sp["usb"] == e:                                # open USB-C end: full-height cut-out
            h = NANO_USB_CUT / 2.0
            for va, vb in ((-B, -h), (h, B)):
                add("wall", u0, va, u1, vb, z0, top)
                add("ledge", l0, va, l1, vb, z0, seat)
            continue
        if sp["notch"]:                                   # IPEX pigtail notch down to the PCB underside
            h = RA02_NOTCH / 2.0
            add("wall", u0, -B, u1, B, z0, seat)
            for va, vb in ((-B, -h), (h, B)):
                add("wall", u0, va, u1, vb, seat, top)
        else:
            add("wall", u0, -B, u1, B, z0, top)
        add("ledge", l0, -B, l1, B, z0, seat)
    return out


def _tab_profile(face, d, zc, top):
    """Snap bump: flat 0.4 mm catch at zc over the PCB edge, lead-in chamfer up to the rim."""
    return mk.ensure_ccw([(face + d * CRADLE_TAB, zc), (face - d * 0.3, zc), (face - d * 0.3, top),
                          (face, top), (face + d * CRADLE_TAB, zc + 0.25)])


def pcb_cradle(sp):
    """Mesh of a PCB snap cradle (walls, fingers + bumps, ledges, optional M2 corner rest pads)."""
    parts = []
    for _kind, b in pcb_cradle_boxes(sp):
        parts += box(*b)
    A, B = sp["size"][0] / 2.0 + CRADLE_FIT, sp["size"][1] / 2.0 + CRADLE_FIT
    _pocket, top = cradle_pocket(sp)
    zc = sp["seat"] + NANO_PCB[2] + 0.1
    tl = sp["tab_l"] / 2.0
    cx, cy = sp["c"]
    for s in (-1, 1):
        if sp["axis"] == "x":                             # finger on the +/-Y wall, bump points -s*Y
            parts += extrude(_tab_profile(cy + s * B, -s, zc, top), (), cx - tl, cx + tl, "yz", "snap_bump")
        else:                                             # local v = +/-B is world x = cx -/+ B
            parts += extrude(_tab_profile(cx - s * B, s, zc, top), (), cy - tl, cy + tl, "xz", "snap_bump")
    if sp["pads"]:                                        # corner rest pads keep the classic M2 pattern usable
        px, py = sp["pads"]
        for sx in (-1, 1):
            for sy in (-1, 1):
                parts += _tube_at(cx + sx * px / 2, cy + sy * py / 2, sp["pad_od"], M2_PILOT, sp["z0"], sp["seat"])
    return parts


def battery_saddle_boxes():
    """[(name, part, (x0, y0, z0, x1, y1, z1))]: rear fence + side stops on 01b, front stops on 01a."""
    x0, y0, _z0, x1, y1, _z1 = PACK_18650
    top = CH_TOP + SADDLE_H
    out = [("rear fence", "01b", (x0 - PACK_FIT - SADDLE_REAR_T, -SADDLE_REAR_Y, CH_TOP, x0 - PACK_FIT, SADDLE_REAR_Y, top))]
    for s in (-1, 1):
        ya, yb = sorted((s * (y1 + PACK_FIT), s * (y1 + PACK_FIT + SADDLE_SIDE_T)))
        out.append(("side stop", "01b", (x0, ya, CH_TOP, x0 + SADDLE_SIDE_X, yb, top)))
    xf = max(LAP, x1 + PACK_FIT)
    for s in (-1, 1):
        ya, yb = sorted((s * SADDLE_FRONT_Y[0], s * SADDLE_FRONT_Y[1]))
        out.append(("front stop", "01a", (xf, ya, CH_TOP, xf + SADDLE_FRONT_T, yb, top)))
    return out


def _edge_ribs(b, spans, h, name, part):
    """Twin vertical ribs flanking an on-edge module box b over the X spans; an outer rib whose
    face reaches into a flexed side-clip beam is broken round that clip."""
    x0, y0, _z0, x1, y1, _z1 = b
    s = 1 if y0 > 0 else -1
    yin, yout = min(abs(y0), abs(y1)), max(abs(y0), abs(y1))
    ribs = [("inner", yin - EDGE_FIT - EDGE_RIB_T, yin - EDGE_FIT), ("outer", yout + EDGE_FIT, yout + EDGE_FIT + EDGE_RIB_T)]
    gaps = [(bx0 - 1.2, bx1 + 1.2) for bx0, bx1, _face in side_clip_beams()]
    out = []
    for side, ra, rb in ribs:
        for xa, xb in spans:
            pieces = _split_span(xa, xb, gaps) if side == "outer" else [(xa, xb)]
            for p, q in pieces:
                ya, yb = sorted((s * ra, s * rb))
                out.append(("%s %s rib" % (name, side), part, (p, ya, CH_TOP, q, yb, CH_TOP + h)))
    return out


def esc_cradle_boxes():
    """Split U-channel for the on-edge ESC: 01b behind the lap joint, 01a ahead of it."""
    x0, x1 = ESC_BOX[0], ESC_BOX[3]
    return (_edge_ribs(ESC_BOX, [(x0, -LAP - LAP_RIB_CLR[0])], ESC_RIB_H, "ESC", "01b") +
            _edge_ribs(ESC_BOX, [(LAP + LAP_RIB_CLR[1], x1)], ESC_RIB_H, "ESC", "01a"))


def ubec_cradle_boxes():
    x0, x1 = UBEC_BOX[0], UBEC_BOX[3]
    return _edge_ribs(UBEC_BOX, [(x0 + UBEC_RIB_INSET, x1 - UBEC_RIB_INSET)], UBEC_RIB_H, "UBEC", "01b")


def retention_boxes(part=None):
    """Every battery-saddle / edge-cradle box on the chassis, optionally only for part '01a' / '01b'."""
    allb = battery_saddle_boxes() + esc_cradle_boxes() + ubec_cradle_boxes()
    return [r for r in allb if part is None or r[1] == part]


def esc_vent_slots():
    """(x0, x1, yc, r) of the ESC floor vents: inside the ESC channel, clear of both ribs."""
    return [(-33.0, -14.0, yc, 1.25) for yc in (36.5, 40.0)]


# --------------------------------------------------------------------------
# Built-in wire management (01a, 01b, 16): zip-tie arches, cable combs, snap C-clips
# --------------------------------------------------------------------------
# Every clip is ONE simple profile extruded straight up from its deck / floor
# (no islands, no supports, no bridges longer than the 3.6 mm strap tunnel):
#   arch  - zip-tie anchor: inverted U whose tunnel runs ACROSS the wire; the deck is
#           the tunnel floor, a 2.5..3.6 mm strap passes under the roof and round the loom
#   comb  - n open-top slots (one wire / pair each) with 45 deg lead-in snap pinches
#   cclip - open-top snap U-channel with 0.3..0.5 mm lead-in lips (servo ribbon, loom, coax)
# Profiles: arch in (along wire, Z), extruded across it; comb / cclip in (across wire, Z),
# extruded along it.  Legs, roofs, teeth, walls and bases are all >= 1.2 mm.
TIE_SLOT = (3.6, 1.8)               # strap tunnel W (along the wire) x H under the roof
TIE_LEG, TIE_ROOF = 1.4, 1.6
CLIP_MIN_T = 1.2


def _arch(name, part, wire, c, base, across, H=None, leg=TIE_LEG, slot=TIE_SLOT, note=""):
    roof = TIE_ROOF if H is None else H - slot[1]
    return dict(name=name, part=part, kind="arch", wire=wire, c=c, base=base, across=across, leg=leg,
                slot=slot, roof=roof, H=slot[1] + roof, L=slot[0] + 2 * leg, note=note)


def _comb(name, part, wire, c, base, n, ws, depth, L, tooth=1.6, pinch=0.3, foot=1.2, note=""):
    return dict(name=name, part=part, kind="comb", wire=wire, c=c, base=base, n=n, ws=ws, depth=depth, L=L,
                tooth=tooth, pinch=pinch, foot=foot, H=foot + depth, across=n * ws + (n + 1) * tooth, note=note)


def _cclip(name, part, wire, c, base, wi, depth, L, tw=1.4, foot=1.2, lip=0.5, note=""):
    return dict(name=name, part=part, kind="cclip", wire=wire, c=c, base=base, wi=wi, depth=depth, L=L,
                tw=tw, foot=foot, lip=lip, H=foot + depth, across=wi + 2 * tw, note=note)


def wire_clip_specs(part=None):
    """Every built-in wire clip.  part: '01a', '01b', '16' or None (all)."""
    B, F = CH_TOP, CTRL_FLOOR
    ub = UBEC_BOX
    specs = [
        # 01b (a): XT60 / 14-16 AWG battery bus, two strap arches behind the 18650 fence, clear of the motor vents
        _arch("XT60 bus arch A", "01b", "y", (-52.2, 13.0), B, 6.6, note="14-16 AWG pack lead -> XT60 junction"),
        _arch("XT60 bus arch B", "01b", "y", (-52.2, 27.0), B, 6.6, note="XT60 junction -> ESC / UBEC branches"),
        # 01b (b): 3 x 16 AWG motor phase comb, where the leads turn from the ESC corridor toward the motor
        _comb("Motor phase comb", "01b", "y", (-60.0, 36.0), B, 3, 3.4, 4.2, 4.0, note="ESC A/B/C -> RS2205"),
        # 01b (c): SG90 (D6) ribbon + brake LED (A1) pair, -Y corridor aft of the UBEC, inboard of the clip beam
        _cclip("Servo / brake C-clip fwd", "01b", "x", (ub[0] - 5.0, -34.5), B, 5.0, 4.4, 5.0,
               note="D6 SG90 + A1 brake LED"),
        _cclip("Servo / brake C-clip aft", "01b", "x", (-68.5, -34.5), B, 5.0, 4.4, 5.0, note="-> 15 flap bracket"),
        # 01a (d): centre SPI crossover under the ESP32-CAM deck, in the 5.5 mm bands between M3 grid rows
        _arch("SPI crossover arch", "01a", "y", (41.0, -6.0), B, 14.2, leg=1.2, slot=(3.2, 1.8),
              note="D2, D9-D13 via 1k/2k + 3.3 V"),
        _comb("SPI crossover comb", "01a", "y", (41.0, 6.0), B, 4, 1.8, 4.0, 3.0, tooth=1.4, pinch=0.15,
              note="4 slots x 2 Dupont leads"),
        # 01a (e): nose loom ahead of the MG90S, clear of the steering sweep, splitter bolts and switch pad
        _arch("Nose loom arch", "01a", "x", (91.0, 10.0), B, 9.0, note="HC-SR04 D7/D8, V-156 D4, A0 LEDs"),
        _cclip("Nose loom C-clip", "01a", "x", (101.0, 10.0), B, 6.5, 5.4, 5.0, note="-> 10 nose bay"),
        # 16 (f): controller floor cleats, Z 2.5..10
        _arch("Ctrl SPI arch", "16", "x", (10.5, 22.0), F, 12.0, note="Nano <-> Ra-02 SPI + 3.3 V"),
        _cclip("Ctrl front C-clip", "16", "x", (-30.0, -8.0), F, 5.0, 4.4, 5.0, note="KY-023 5 leads"),
        _arch("Ctrl front arch", "16", "x", (24.0, -8.0), F, 9.0, note="KY-023 + B1K pot (A2)"),
        _arch("Ctrl USB-C strain relief", "16", "y", (CTRL_USB[0], 52.0), F, 8.0, H=7.5,
              note="power-bank lead rests on top, strap through the tunnel"),
        _cclip("Ctrl IPEX hook", "16", "y", (CTRL_SMA[0], 47.0), F, 1.6, 2.4, 3.0, foot=5.1, lip=0.3,
               note="1.13 mm IPEX pigtail -> SMA"),
    ]
    return [s for s in specs if part is None or s["part"] == part]


def wire_clip_profile(sp):
    """(profile points (u, v), plane, w0, w1) in the clip's local frame (centred on 0, v = height above base)."""
    k, H = sp["kind"], sp["H"]
    if k == "arch":                                       # (along wire, Z), extruded across the wire
        a, sw, sh = sp["L"] / 2.0, sp["slot"][0] / 2.0, sp["slot"][1]
        pts = [(-a, 0.0), (-sw, 0.0), (-sw, sh), (sw, sh), (sw, 0.0), (a, 0.0), (a, H), (-a, H)]
        plane = "yz" if sp["wire"] == "y" else "xz"
        return pts, plane, -sp["across"] / 2.0, sp["across"] / 2.0
    if k == "comb":                                       # (across wire, Z), extruded along the wire
        Wc, ws, t, p, f = sp["across"], sp["ws"], sp["tooth"], sp["pinch"], sp["foot"]
        pts = [(-Wc / 2.0, 0.0), (Wc / 2.0, 0.0)]
        for i in range(sp["n"], -1, -1):                  # tooth i, right to left, then slot i (left of it)
            x0 = -Wc / 2.0 + i * (ws + t)
            pts += [(x0 + t, H), (x0, H)]
            if i > 0:
                pts += [(x0 - p, H - 0.5), (x0, H - 1.0), (x0, f), (x0 - ws, f), (x0 - ws, H - 1.0), (x0 - ws + p, H - 0.5)]
        pts = [(round(u, 6), round(v, 6)) for u, v in pts]   # shared slot / tooth corners must coincide exactly
        plane = "xz" if sp["wire"] == "y" else "yz"
        return pts, plane, -sp["L"] / 2.0, sp["L"] / 2.0
    if k == "cclip":
        wi, Wo, f, lip = sp["wi"] / 2.0, sp["across"] / 2.0, sp["foot"], sp["lip"]
        pts = [(-Wo, 0.0), (Wo, 0.0), (Wo, H), (wi, H), (wi - lip, H - 0.6), (wi, H - 1.2), (wi, f),
               (-wi, f), (-wi, H - 1.2), (-wi + lip, H - 0.6), (-wi, H), (-Wo, H)]
        plane = "xz" if sp["wire"] == "y" else "yz"
        return pts, plane, -sp["L"] / 2.0, sp["L"] / 2.0
    raise ValueError(k)


def wire_clip_box(sp):
    """World (x0, y0, z0, x1, y1, z1) of one clip."""
    cx, cy = sp["c"]
    along = sp["L"] / 2.0
    across = sp["across"] / 2.0
    hx, hy = (across, along) if sp["wire"] == "y" else (along, across)
    return (cx - hx, cy - hy, sp["base"], cx + hx, cy + hy, sp["base"] + sp["H"])


def wire_clip(sp):
    pts, plane, w0, w1 = wire_clip_profile(sp)
    m = extrude(pts, (), w0, w1, plane, sp["name"])
    return mk.translate(m, sp["c"][0], sp["c"][1], sp["base"])


def wire_clips(part):
    out = []
    for sp in wire_clip_specs(part):
        out += wire_clip(sp)
    return out


def chassis_front():
    w, nw = CH_HALF_W, NARROW_HALF_W
    outline = [(LAP, -w), (NARROW_X0, -w), (NARROW_X1, -nw), (CH_FRONT - 5, -nw), (CH_FRONT, -nw + 5),
               (CH_FRONT, nw - 5), (CH_FRONT - 5, nw), (NARROW_X1, nw), (NARROW_X0, w), (LAP, w)]
    holes = []
    nano = [(NANO_C[0] + sx * NANO_PITCH[0] / 2, NANO_C[1] + sy * NANO_PITCH[1] / 2) for sx in (-1, 1) for sy in (-1, 1)]
    holes += [hole(x, y, M2_PILOT, 12) for x, y in nano]      # optional M2 through the Nano corner rest pads
    holes += [hole(x, y, M3) for x, y in M3_GRID]                                               # universal M3 grid
    # MG90S steering servo pocket + ear posts
    bx, by = SERVO_SHAFT[0], SERVO_SHAFT[1] - SERVO_SHAFT_OFFSET
    holes.append(rect(bx - SERVO_BODY[0] / 2 - 0.3, by - SERVO_BODY[1] / 2 - 0.3,
                      bx + SERVO_BODY[0] / 2 + 0.3, by + SERVO_BODY[1] / 2 + 0.3))
    ears = [(bx, by - SERVO_EAR_PITCH / 2), (bx, by + SERVO_EAR_PITCH / 2)]
    holes += [hole(x, y, M2_PILOT, 12) for x, y in ears]
    # Kingpin bolts screw TOP-DOWN into captive M3 hex nut pockets on Z=7..9.6 (clear of splitter below!)
    kp_upper = [hole(FRONT_AXLE_X, s * KINGPIN_Y, M3) for s in (-1, 1)]
    kp_lower = [hexagon(FRONT_AXLE_X, s * KINGPIN_Y, 5.75) for s in (-1, 1)]
    splitter_holes = [hole(x, y, M3) for x, y in SPLITTER_HOLES]
    holes += splitter_holes
    plate = mk.prism(outline, holes + kp_upper, CH_Z0 + 2.6, CH_TOP, "chassis_front_top")
    plate += mk.prism(outline, holes + kp_lower, CH_Z0, CH_Z0 + 2.6, "chassis_front_nut")
    tongue = mk.prism(rect(-LAP, -w, LAP, w), _lap_holes(), CH_Z0, CH_Z0 + CH_T / 2, "front_tongue")
    parts = plate + tongue + keels_front(holes + _lap_holes()) + switch_pad()
    for s in (-1, 1):
        parts += _rail(RAIL_FRONT_X[0], RAIL_FRONT_X[1], s)   # no drooping keeper hood; vertical lift hatch!
    parts += pcb_cradle(pcb_cradle_spec("car_nano"))            # hole-less USB-C Nano snap cradle (+ M2 rest pads)
    parts += pcb_cradle(pcb_cradle_spec("car_ra02"))            # Ra-02 19 x 25 snap cradle, 25 mm along X
    for _name, _part, b in retention_boxes("01a"):              # 18650 front stops + ESC front U-cradle
        parts += box(*b)
    for x, y in ears:
        parts += mk.prism(rect(x - 3.0, y - 2.1, x + 3.0, y + 2.1), [hole(x, y, M2_PILOT, 12)],
                          CH_TOP, CH_TOP + 11.0, "servo_post")
    parts += wire_clips("01a")                                  # SPI crossover arch + comb, nose loom arch + C-clip
    return parts


def chassis_rear():
    w = CH_HALF_W
    outline = [(CH_REAR + 4, -w), (-LAP, -w), (-LAP, w), (CH_REAR + 4, w), (CH_REAR, w - 4), (CH_REAR, -w + 4)]
    holes = [rect(*GEAR_SLOT)]
    holes += [hole(x, y, M3) for x, y in PAD_HOLES + BRACKET_HOLES + DIFFUSER_OUTER_HOLES]
    vw, vh = VELCRO_SLOT
    for xc, yc in VELCRO_SLOTS:                   # battery Velcro strap slots
        holes.append(rect(xc - vw / 2, yc - vh / 2, xc + vw / 2, yc + vh / 2))
    for vx0, vx1, yc, r in esc_vent_slots():      # ESC vents under the ESC channel -> low-pressure tunnel roof
        holes.append(slot(vx0, yc, vx1, yc, r, 6))
    for yc in (-8.0, -3.0, 2.0, 7.0):             # motor cooling vents
        holes.append(slot(-71.0, yc, -53.0, yc, 1.25, 6))
    plate = mk.prism(outline, holes, CH_Z0, CH_TOP, "chassis_rear")
    tongue = mk.prism(rect(-LAP, -w, LAP, w), _lap_holes(), CH_Z0 + CH_T / 2, CH_TOP, "rear_tongue")
    parts = plate + tongue + keels_rear(holes)
    for s in (-1, 1):
        parts += _rail(RAIL_REAR_X[0], RAIL_REAR_X[1], s)
    for _name, _part, b in retention_boxes("01b"):              # 18650 saddle + ESC rear U-cradle + UBEC cradle
        parts += box(*b)
    parts += wire_clips("01b")                                  # XT60 bus arches, motor phase comb, servo C-clips
    return parts


# --------------------------------------------------------------------------
# 02 rear motor + axle mount (bearing towers with 22 mm 608zz pockets)
# --------------------------------------------------------------------------
def _upright_outline():
    pts = [(REAR_AXLE_X - 17, CH_TOP), (REAR_AXLE_X + 17, CH_TOP)]
    for k in range(25):
        a = math.pi * k / 24
        pts.append((REAR_AXLE_X + 17 * math.cos(a), AXLE_Z + 17 * math.sin(a)))
    return pts


# Motor plate (part 02), drawn in the XZ plane: du from the axle, dv from the chassis top
# top trimmed to 41 mm (Z 53) so the low teardrop roof clears it; the 48T slot end keeps a 3.5 mm web
_PLATE_UV = [(-12, 0), (48, 0), (48, 34), (42, 41), (20, 41), (-12, 24)]
GUSSETS = ((REAR_AXLE_X + 44, 18.0), (REAR_AXLE_X - 8, 14.0))     # (x centre, height above chassis)


def MOTOR_PLATE_OUTLINE():
    return [(REAR_AXLE_X + du, CH_TOP + dv) for du, dv in _PLATE_UV]


def motor_plate_holes():
    """Axle clearance, 28..31 mm motor-boss slot and the 16 x 19 cross as slots."""
    ax, az = REAR_AXLE_X, AXLE_Z
    c0, c1 = motor_center(CENTER_DIST), motor_center(CENTER_DIST_HT)
    holes = [circle(ax, az, 6.0, 40), slot(c0[0], c0[1], c1[0], c1[1], 3.5, 10)]
    phi = math.radians(MOTOR_ANGLE)
    # cross pattern clocked 50 deg to the slot so every slot keeps a web
    for rad, off in ((MOTOR_HOLES[0] / 2, 50), (MOTOR_HOLES[0] / 2, 230), (MOTOR_HOLES[1] / 2, 140), (MOTOR_HOLES[1] / 2, 320)):
        a = phi + math.radians(off)
        dx, dz = rad * math.cos(a), rad * math.sin(a)
        holes.append(slot(c0[0] + dx, c0[1] + dz, c1[0] + dx, c1[1] + dz, M3 / 2.0, 6))
    return holes


def rear_motor_axle_mount():
    ax, az = REAR_AXLE_X, AXLE_Z
    parts = []
    for s in (-1, 1):
        yc = s * 38.5
        parts += mk.prism(rrect(ax, yc, 54.0, 13.0, 3.0),
                          [hole(x, y, M3) for x, y in PAD_HOLES[:4] if (y > 0) == (s > 0)],
                          CH_TOP, CH_TOP + 4.0, "upright_pad")
        y_in, y_mid, y_out = UPRIGHT_Y, UPRIGHT_Y + 3.0, UPRIGHT_Y + 3.0 + BEARING_W
        shoulder = extrude(_upright_outline(), [circle(ax, az, 6.0, 48)], y_in, y_mid, "xz", "shoulder")
        pocket = extrude(_upright_outline(), [circle(ax, az, BEARING_OD / 2.0, 64)], y_mid, y_out, "xz", "pocket")
        if s < 0:
            shoulder = mk.mirror(shoulder, "y")
            pocket = mk.mirror(pocket, "y")
        parts += shoulder + pocket
    # adjustable slotted motor plate: 28.0 mm (42T) .. 31.0 mm (48T) centre distance
    parts += extrude(MOTOR_PLATE_OUTLINE(), motor_plate_holes(), MOTOR_PLATE_Y[0], MOTOR_PLATE_Y[1], "xz", "motor_plate")
    parts += mk.prism(rrect(ax + 18, -20.5, 60.0, 15.0, 3.0), [hole(x, y, M3) for x, y in PAD_HOLES[4:]],
                      CH_TOP, CH_TOP + 4.0, "motor_foot")
    for gx, h in GUSSETS:
        tri = [(-28.0, CH_TOP + 3.5), (MOTOR_PLATE_Y[0] + 0.5, CH_TOP + 3.5), (MOTOR_PLATE_Y[0] + 0.5, CH_TOP + h)]
        parts += extrude(tri, (), gx - 2.0, gx + 2.0, "yz", "gusset")
    return parts


# --------------------------------------------------------------------------
# 05a bushing, 05b axle
# --------------------------------------------------------------------------
def bushing():
    return star_band(circle(0, 0, BUSHING_OD / 2.0, 64), circle(0, 0, BUSHING_ID / 2.0, 48), 0.0, BEARING_W)


def rear_axle():
    """05b: printable 6.9 mm full-hex axle (171 mm, Y -85.5..+85.5), lies flat;
    7.97 mm hex corners fit 8 mm 608zz/05a bearings AND slide through 7.15 mm spur hex."""
    hx = hexagon(0, 0, AXLE_HEX_AF)
    core = circle(0, 0, 1.3, 16)
    return extrude(hx, [core], 0.0, 171.0, "yz", "axle")


# --------------------------------------------------------------------------
# 06 / 07 steering knuckles, 08 tie rod + servo horn
# --------------------------------------------------------------------------
def knuckle_left():
    """Local frame: kingpin axis at origin, Z = 0 on chassis top, stub along +Y."""
    zc = AXLE_Z - CH_TOP
    # 19.5 mm tall block -> M3x25 drops top-down into 01a captive nut (Z=7.0..9.6)
    parts = mk.prism(rrect(0, 0, 12.0, 12.0, 2.5), [hole(0, 0, M3)], 0.0, 19.5, "knuckle")
    parts += extrude(circle(0, zc, 5.0, 40), [circle(0, zc, 1.3, 16)], 5.0, 25.0, "xz", "stub_base")
    # 6.85 mm journal ends at Y=47.35 (world 87.35 = 0.35 mm proud of wheel face 87.0) -> washer locks stub without pinching wheel
    parts += extrude(circle(0, zc, 3.425, 40), [circle(0, zc, 1.3, 16)], 25.0, 47.35, "xz", "stub")
    end = (-STEER_ARM, -STEER_ARM * math.tan(math.radians(ACKERMANN_DEG)))
    arm = capsule((-8.0, 0.0), 5.0, end, 3.8)
    parts += mk.prism(arm, [hole(end[0], end[1], M3)], 14.5, 19.5, "steer_arm")
    return parts


def knuckle_right():
    return mk.mirror(knuckle_left(), "y")


def tie_rod_end_y():
    return KINGPIN_Y - STEER_ARM * math.tan(math.radians(ACKERMANN_DEG))


TIE_ROD_Z = CH_TOP + 19.5


def tie_rod():
    x = FRONT_AXLE_X - STEER_ARM
    ye = tie_rod_end_y()
    holes = [hole(x, -ye, M3), hole(x, ye, M3), slot(x - 3.6, 0, x + 3.6, 0, 1.7, 8)]
    return mk.prism(rrect(x, 0, 14.0, 2 * ye + 10.0, 6.5), holes, TIE_ROD_Z, TIE_ROD_Z + 3.0, "tie_rod")


def servo_horn():
    """Horn in car frame: M2 counterbored MG90S hub above the tie rod, drop pin into tie-rod slot."""
    sx, sy = SERVO_SHAFT
    px = FRONT_AXLE_X - STEER_ARM
    z0 = TIE_ROD_Z + 3.4
    parts = mk.prism(capsule((sx, sy), 6.0, (px, sy), 3.5), [hole(sx, sy, 2.4, 24)], z0 + 1.0, z0 + 3.0, "horn_top")
    parts += _tube_at(sx, sy, 8.2, 4.6, z0 - 4.0, z0 + 1.01)
    parts += _tube_at(px, sy, 7.0, 4.6, z0, z0 + 1.01)
    parts += cyl(px, sy, 1.45, TIE_ROD_Z - 1.0, z0 + 0.01, 20)
    return parts


# --------------------------------------------------------------------------
# 09 wheel
# --------------------------------------------------------------------------
def wheel():
    """Local: axis +Z, outer face on Z = 0 (prints face-down)."""
    R = WHEEL_OD / 2.0
    rin = R - 4.0
    parts = star_band(circle(0, 0, R, 96), circle(0, 0, rin, 96), 0.0, 3.0)
    parts += star_band(circle(0, 0, R - 2.0, 96), circle(0, 0, rin, 96), 3.0, WHEEL_W - 3.0)   # tread channel
    parts += star_band(circle(0, 0, R, 96), circle(0, 0, rin, 96), WHEEL_W - 3.0, WHEEL_W)
    parts += star_band(circle(0, 0, 7.5, 48), hexagon(0, 0, HEX_BORE_AF), 0.0, WHEEL_W)
    for k in range(5):
        a = mk.TAU * k / 5 + math.pi / 2
        for da in (-0.13, 0.13):          # twin-spoke pairs
            b = a + da
            p0 = (6.5 * math.cos(a), 6.5 * math.sin(a))
            p1 = ((rin + 0.8) * math.cos(b), (rin + 0.8) * math.sin(b))
            parts += mk.prism(capsule(p0, 2.2, p1, 1.5, 10), (), 0.0, 5.0, "spoke")
    parts += star_band(circle(0, 0, 12.0, 64), circle(0, 0, 7.2, 64), 0.0, 6.0)   # centre-lock ring
    return parts


# --------------------------------------------------------------------------
# Lofted body helpers
# --------------------------------------------------------------------------
def pchip(xs, ys):
    """Monotone cubic interpolator through knots."""
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = max(k for k in range(n - 1) if xs[k] <= x)
        t = (x - xs[i]) / h[i]
        h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        return h00 * ys[i] + h10 * h[i] * m[i] + h01 * ys[i + 1] + h11 * h[i] * m[i + 1]
    return f


# Venturi tunnel outer wall |Y| along X: 26 mm wide inlet -> 16 mm throat at
# X -40 -> 24 mm at the diffuser entry (the tunnel inner wall is TUNNEL_Y_IN)
TUNNEL_Y_OUT = pchip([-140, -122, -90, -40, 20, 62], [50.0, 50.0, 46.0, 42.0, 47.0, 52.0])
TUNNEL_THROAT_X = -40.0


def tunnel_section(x):
    """(width, roof Z, open area) of ONE tunnel at station x (ground to roof)."""
    k = math.tan(math.radians(DIFFUSER_ANGLE))
    roof = CH_Z0 if x >= DIFFUSER_X[0] else CH_Z0 + (DIFFUSER_X[0] - x) * k
    w = TUNNEL_Y_OUT(max(x, DIFFUSER_X[0])) - TUNNEL_Y_IN
    return w, roof, w * roof


def _se(t, n):
    c, s = math.cos(t), math.sin(t)
    return math.copysign(abs(c) ** (2.0 / n), c), abs(s) ** (2.0 / n)


def arch_section(x, w, z0, h, th, n=2.6, m=28, t0=0.0, t1=math.pi):
    """Thick superellipse arch (open at the bottom) as a closed section at X = x."""
    outer, inner = [], []
    for k in range(m + 1):
        t = t0 + (t1 - t0) * k / m
        cy, sz = _se(t, n)
        outer.append((x, w * cy, z0 + h * sz))
        inner.append((x, (w - th) * cy, z0 + (h - th) * sz))
    return outer + inner[::-1]


def stations(x0, x1, step):
    n = max(1, int(round((x1 - x0) / step)))
    return [x0 + (x1 - x0) * k / n for k in range(n + 1)]


# --------------------------------------------------------------------------
# 10 front splitter + sealed teardrop wedge nose (Variant A)
# --------------------------------------------------------------------------
# Speedtail / XL1-style sealed nose: one continuous loft from the canopy shut
# line (X 115.3, a 0.30 mm gap ahead of the 11 hatch front edge) to the knife
# tip at X 178.  The rear sections reproduce the hatch's front section (a
# vertical flank up to the Z 38.5 cowl line, then the n = 3 roof arc), so 10
# and 11 read as one teardrop, and blend into a near-elliptic wedge
# superellipse (n = 2.2) by X 150.  No intakes, keels or fins: the two 16 mm
# HC-SR04 transducers sit in flush eye rings in the nose skin, the module
# clips into a pocket behind them, and the V-156-1C25 bumper switch lies
# inside the nose cavity behind a U-slit flex-lip panel at the splitter line.
NOSE_SHUT = 0.30                    # shut line to the 11 hatch (same as SNAP_CLR)
NOSE_X0, NOSE_X1 = 115.0 + NOSE_SHUT, 180.0
NOSE_N = 2.2
NOSE_W = pchip([115.3, 135, 145, 155, 162, 168, 174, 180], [48.8, 48.8, 46.6, 42.0, 37.0, 32.4, 28.6, 25.0])
NOSE_TOP = pchip([115.3, 128, 140, 150, 157, 162, 166, 169, 172, 175, 178, 180],
                 [46.0, 43.6, 40.4, 36.6, 32.8, 28.8, 24.4, 20.4, 16.6, 13.6, 11.4, 10.4])
NOSE_TH = 2.4
NOSE_TIP_R = 2.5                    # plan + side quarter-ellipse rounding of the tip
NOSE_BLEND_X = 150.0                # canopy-matching box section -> wedge superellipse
NOSE_SOLID_X = 178.0                # thin wall ahead of here becomes a solid tip
NOSE_T_K = 0.38 * math.pi / 2       # box section: flank / roof-arc parameter split

# HC-SR04 (2 x 16 mm transducers, 26 mm pitch) in flush eye rings
EYE_Y = 13.0
EYE_Z = 21.5                        # raised +1.5 mm so lower PCB edge clears splitter cleanly
EYE_BLEND_LEVELS = 12                # skin -> bezel blend rings
EYE_TILT = 20.0                     # sensor axis pitched up (deg): skin follows the droop
EYE_R = 8.1                         # 16.2 mm bore for the 16 mm cans
EYE_BEZEL = 0.7                     # flat flush bezel ring round the can
EYE_WIN_R = 11.0                    # blend radius from bezel to the nose skin
EYE_DEPTH = 8.5                     # sleeve depth (8.5 mm): leaves 3.5 mm behind sleeves for HC-49S crystal!
EYE_PCB_OFFSET = 12.0               # transducer can length where PCB sits
EYE_SLEEVE_R = 9.4
HCSR04_PCB = (45.5, 20.5, 1.6)      # real w x h x t

# V-156-1C25 bumper microswitch: lies flat (10.3 mm side vertical) on a pad on
# the chassis deck inside the nose, hinge-roller lever forward on its outboard
# face; the flex-lip panel ahead of the roller pushes it inboard on impact.
SWITCH_L, SWITCH_W, SWITCH_H = 27.8, 10.3, 15.9
SWITCH_PAD_T = 1.5
SWITCH_X0 = 110.0
SWITCH_Y = (-30.6, -30.6 + SWITCH_H)          # +1.0 mm inboard so roller has >= 1.0 mm clearance to inner nose skin
SWITCH_Z0 = CH_TOP + SWITCH_PAD_T
SWITCH_HOLE_PITCH = 22.2
FLEX_T = 1.0                        # flex-lip panel thickness (hinged at its front edge)
FLEX_SLIT = 0.85                    # U-slit >= 4 layers wide so bottom slit never welds shut
FLEX_LEN = 14.0
FLEX_LIP = (NOSE_TH - 0.05, NOSE_TH + 1.6)   # deeper labyrinth lips behind wider 0.85 mm U-slit
FLEX_LIP_W = 1.8                    # lip overlap past each slit edge (mm along the skin)


def _se_point(w, h, t, n, z0=CH_Z0):
    c, s = _se(t, n)
    return w * c, z0 + h * s


def _se_z(y, w, h, n, z0=CH_Z0):
    """Height of a superellipse arch (half-width w, height h) at |y| <= w."""
    r = min(1.0, abs(y) / w)
    return z0 + h * max(0.0, 1.0 - r ** n) ** (1.0 / n)


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _nose_scale(x):
    """(plan, height) scale of the tip rounding (quarter ellipse)."""
    x0 = NOSE_X1 - NOSE_TIP_R
    if x <= x0:
        return 1.0, 1.0
    q = min(1.0, (x - x0) / NOSE_TIP_R)
    e = math.sqrt(max(0.0, 1.0 - q * q))
    return 0.8 + 0.2 * e, max(0.12, e)


def _nose_beta(x):
    return 1.0 - _smooth((x - NOSE_X0) / (NOSE_BLEND_X - NOSE_X0))


_BOX_K = []


def _nose_box(w, h, t, inset):
    """Canopy-matching section: vertical flank to the cowl line, then the
    hatch's n = 3 roof arc (same proportions as 11 at X 115)."""
    if not _BOX_K:
        _BOX_K.extend([(CANOPY_Z0(CANOPY_X1) - CH_Z0) / (CANOPY_TOP(CANOPY_X1) - CH_Z0), canopy_n(CANOPY_X1)])
    ks, n = _BOX_K
    zs = CH_Z0 + h * ks
    if t <= NOSE_T_K:
        return w - inset, CH_Z0 + (zs - CH_Z0) * t / NOSE_T_K
    c, s = _se((t - NOSE_T_K) / (math.pi / 2 - NOSE_T_K) * math.pi / 2, n)
    return (w - inset) * c, zs + (h * (1.0 - ks) - inset) * s


def nose_pt(x, t, inset=0.0):
    """(y, z) of the +Y half nose section at station x, parameter t in
    [0, pi/2] (0: flank foot on the splitter, pi/2: roof centre line);
    ``inset`` gives the wall's inner surface."""
    fw, fh = _nose_scale(x)
    w, h = NOSE_W(x) * fw, (NOSE_TOP(x) - CH_Z0) * fh
    c, s = _se(t, NOSE_N)
    y, z = (w - inset) * c, CH_Z0 + (h - inset) * s
    b = _nose_beta(x)
    if b > 0.0:
        by, bz = _nose_box(w, h, t, inset)
        y, z = y + b * (by - y), z + b * (bz - z)
    if t >= math.pi / 2 - 1e-12:
        y = 0.0
    return y, z


def nose_section_dims(x):
    fw, fh = _nose_scale(x)
    return NOSE_W(x) * fw, (NOSE_TOP(x) - CH_Z0) * fh


def nose_skin_z(x, y, inset=0.0):
    """Z of the nose skin (or the wall's inner surface) above |y| at station
    x; CH_Z0 outboard of the flank, None outside the nose's X range."""
    if not (NOSE_X0 <= x <= NOSE_X1):
        return None
    y = abs(y)
    if y >= nose_pt(x, 0.0, inset)[0]:
        return CH_Z0
    t = _bisect(lambda t: nose_pt(x, t, inset)[0] - y, 0.0, math.pi / 2, 30)
    return nose_pt(x, t, inset)[1]


def nose_inside(x, y, z):
    """True if (x, y, z) lies inside the nose's outer skin."""
    zs = nose_skin_z(x, y)
    return zs is not None and CH_Z0 <= z <= zs


def _root(f, lo, hi, tol=1e-4, n=40):
    """Illinois (modified regula falsi) root of f on [lo, hi]."""
    flo, fhi = f(lo), f(hi)
    side = 0
    for _ in range(n):
        x = (lo * fhi - hi * flo) / (fhi - flo)
        fx = f(x)
        if abs(fx) < tol or hi - lo < tol:
            return x
        if (fx > 0) == (fhi > 0):
            hi, fhi = x, fx
            if side == -1:
                flo /= 2.0
            side = -1
        else:
            lo, flo = x, fx
            if side == 1:
                fhi /= 2.0
            side = 1
    return x


def _bisect(f, lo, hi, n=48):
    """Root of a monotone f on [lo, hi] (f(lo) and f(hi) of opposite sign)."""
    flo = f(lo)
    for _ in range(n):
        mid = (lo + hi) / 2.0
        if (f(mid) > 0) == (flo > 0):
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def _nose_t_at_y(x, y, inset=0.0):
    return _bisect(lambda t: nose_pt(x, t, inset)[0] - y, 0.0, math.pi / 2)


def _v3(a, b, k=1.0):
    return (a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2])


def eye_frame():
    """Centre (on the skin), axis d and face-plane basis (e1, e2) of the +Y eye."""
    def z_err(x):
        return nose_pt(x, _nose_t_at_y(x, EYE_Y))[1] - EYE_Z
    xc = _bisect(z_err, 140.0, NOSE_X1 - 1.0)
    pc = (xc, EYE_Y, EYE_Z)
    a = math.radians(EYE_TILT)
    d = (math.cos(a), 0.0, math.sin(a))
    e1 = (0.0, 1.0, 0.0)
    e2 = (-math.sin(a), 0.0, math.cos(a))
    return pc, d, e1, e2


def _eye_local(p, frame):
    pc, d, e1, e2 = frame
    q = (p[0] - pc[0], p[1] - pc[1], p[2] - pc[2])
    dot = lambda a, b: a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    return dot(q, e1), dot(q, e2), dot(q, d)


def _eye_world(u, v, s, frame):
    pc, d, e1, e2 = frame
    return tuple(pc[k] + u * e1[k] + v * e2[k] + s * d[k] for k in range(3))


def _eye_window(frame):
    """Parameter-space box (x0, x1, t0, t1) holding the skin round the eye."""
    xs, ts = [], []
    pc = frame[0]
    for i in range(89):
        x = pc[0] - 22.0 + 0.5 * i
        if not (NOSE_X0 < x < NOSE_SOLID_X):
            continue
        for j in range(121):
            t = 0.25 + (math.pi / 2 - 0.25) * j / 120.0
            y, z = nose_pt(x, t)
            u, v, _s = _eye_local((x, y, z), frame)
            if u * u + v * v <= EYE_WIN_R * EYE_WIN_R:
                xs.append(x)
                ts.append(t)
    return min(xs) - 0.5, max(xs) + 0.5, min(ts) - 0.015, min(max(ts) + 0.01, math.pi / 2 - 0.02)


def _switch_roller():
    """(x, y, z, r) of the V-156-1C25 roller in the car frame."""
    return (SWITCH_X0 + SWITCH_L + 9.5, SWITCH_Y[0] - 0.8 - 2.4, SWITCH_Z0 + SWITCH_W / 2.0, 2.4)


def _flex_window():
    """Parameter box (x0, x1, t0, t1) of the -Y flex-lip panel (mirrored +Y
    values): it starts just ahead of the roller and straddles its height."""
    rx, _ry, rz, _r = _switch_roller()
    x0 = rx - 3.0
    x1 = x0 + FLEX_LEN
    t_mid = _bisect(lambda t: nose_pt(x0 + 3.0, t)[1] - rz, 0.0, math.pi / 2)
    # +/- 5 mm along the skin
    dz = lambda t: math.hypot(*[a - b for a, b in zip(nose_pt(x0 + 3.0, t), nose_pt(x0 + 3.0, t_mid))])
    t0 = _bisect(lambda t: dz(t) - 5.0 if t < t_mid else -1.0, 0.02, t_mid)
    t1 = _bisect(lambda t: 5.0 - dz(t) if t > t_mid else 1.0, t_mid, min(math.pi / 2 - 0.05, t_mid + 0.6))
    return x0, x1, t0, t1


def _grid(nodes, step):
    """Sorted nodes subdivided so no interval exceeds ``step``."""
    nodes = sorted(set(round(n, 9) for n in nodes))
    out = [nodes[0]]
    for a, b in zip(nodes, nodes[1:]):
        k = max(1, int(math.ceil((b - a) / step - 1e-9)))
        out += [a + (b - a) * i / k for i in range(1, k + 1)]
    return out


class _NoseLayout(object):
    """Cached station / parameter grids shared by every nose patch."""

    def __init__(self):
        self.eye = eye_frame()
        self.ew = _eye_window(self.eye)
        self.fw = _flex_window()
        ex0, ex1, et0, et1 = self.ew
        fx0, fx1, ft0, ft1 = self.fw
        assert fx1 + 2.0 < ex0 or ft1 < et0, "flex-lip panel overlaps the eye window"
        xs = _grid([NOSE_X0, fx0, fx0 + FLEX_SLIT, fx1, ex0, ex1, NOSE_SOLID_X], 2.0)
        xs = sorted(set(xs) | set(_grid([ex0, ex1], 0.8)) | set(_grid([fx0 + FLEX_SLIT, fx1], 1.0)))
        self.xs = xs
        tip = _grid([NOSE_SOLID_X, NOSE_X1 - NOSE_TIP_R, NOSE_X1], 1.0)
        tip += [NOSE_X1 - 0.6, NOSE_X1 - 0.25]
        self.x_tip = sorted(set(round(x, 9) for x in tip))
        dt = (math.pi / 2) / 44.0
        self.ts = _grid([0.0, ft0, ft1, ft0 + 0.0, et0, et1, math.pi / 2], dt)
        self.ts = sorted(set(self.ts) | set(_grid([et0, et1], dt / 2.0)))
        # the slit is FLEX_SLIT wide along the skin at the panel's mid station
        xm = (fx0 + fx1) / 2.0
        k = FLEX_SLIT / math.hypot(*[a - b for a, b in zip(nose_pt(xm, ft0 + 0.01), nose_pt(xm, ft0))]) * 0.01
        self.flex_gap_t = k


_LAYOUT = []


def nose_layout():
    if not _LAYOUT:
        _LAYOUT.append(_NoseLayout())
    return _LAYOUT[0]


def _strip(xs, ts, inset_out=0.0, inset_in=NOSE_TH):
    """Closed wall patch over stations xs and parameters ts (+Y half)."""
    secs = []
    for x in xs:
        outer = [nose_pt(x, t, inset_out) for t in ts]
        inner = [nose_pt(x, t, inset_in) for t in reversed(ts)]
        secs.append([(x, y, z) for y, z in outer + inner])
    return mk.loft(secs)


def _sub(seq, lo, hi):
    return [v for v in seq if lo - 1e-9 <= v <= hi + 1e-9]


def _eye_ring(L):
    """Flush eye ring (+Y): fills the eye window with a skin-following blend
    into a flat bezel, a 16.2 mm bore along the sensor axis, the 12 mm sleeve
    and a funnel back to the wall's inner surface (one closed shell)."""
    frame = L.eye
    ex0, ex1, et0, et1 = L.ew
    xs, ts = _sub(L.xs, ex0, ex1), _sub(L.ts, et0, et1)
    loop = [(x, et0) for x in xs] + [(ex1, t) for t in ts[1:]] + [(x, et1) for x in reversed(xs[:-1])] + \
        [(ex0, t) for t in reversed(ts[1:-1])]
    wo, wi, ang, rad = [], [], [], []
    for x, t in loop:
        y, z = nose_pt(x, t)
        wo.append((x, y, z))
        y, z = nose_pt(x, t, NOSE_TH)
        wi.append((x, y, z))
        u, v, _s = _eye_local(wo[-1], frame)
        ang.append(math.atan2(v, u))
        rad.append(math.hypot(u, v))
    un = [ang[0]]                                   # unwrap; the loop must be star-shaped
    for a in ang[1:]:
        while a - un[-1] > math.pi:
            a -= 2 * math.pi
        while a - un[-1] < -math.pi:
            a += 2 * math.pi
        un.append(a)
    steps = [b - a for a, b in zip(un, un[1:])]
    assert all(s > 0 for s in steps) or all(s < 0 for s in steps), "eye window is not star-shaped"
    r_bez = EYE_R + EYE_BEZEL
    assert min(rad) > r_bez + 1.0, "eye window too tight"
    pc, d, _e1, _e2 = frame

    def s_skin(u, v):
        p0 = _eye_world(u, v, 0.0, frame)

        def f(s):
            p = _v3(p0, d, s)
            zs = nose_skin_z(p[0], p[1])
            return 5.0 if zs is None else p[2] - zs
        return _root(f, -14.0, 14.0)

    J = EYE_BLEND_LEVELS
    r_dish = min(rad) - 0.2
    loops = [wo]
    for j in range(1, J):
        f = j / float(J - 1)
        lvl = []
        for a, r in zip(un, rad):
            rr = r + (r_bez - r) * f
            u, v = rr * math.cos(a), rr * math.sin(a)
            w = _smooth((rr - r_bez) / (r_dish - r_bez))              # circular dish: the window corners stay on the skin
            lvl.append(_eye_world(u, v, w * s_skin(u, v) if w > 0 else 0.0, frame))
        loops.append(lvl)
    circ = lambda r, s: [_eye_world(r * math.cos(a), r * math.sin(a), s, frame) for a in un]
    loops += [circ(EYE_R, 0.0), circ(EYE_R, -EYE_DEPTH), circ(EYE_SLEEVE_R, -EYE_DEPTH), wi]
    tris = []
    n = len(loop)
    for la, lb in zip(loops, loops[1:] + loops[:1]):
        for k in range(n):
            a, b, c, e = la[k], la[(k + 1) % n], lb[(k + 1) % n], lb[k]
            tris.append((a, b, c))
            tris.append((a, c, e))
    if mk.mesh_report(tris)["volume"] < 0:
        tris = [(a, c, b) for a, b, c in tris]
    return tris


def _box_local(u0, u1, v0, v1, s0, s1, frame):
    b = box(u0, v0, s0, u1, v1, s1)
    pc, d, e1, e2 = frame
    m = ((e1[0], e2[0], d[0]), (e1[1], e2[1], d[1]), (e1[2], e2[2], d[2]))
    return mk.affine(b, m, pc)


def hcsr04_pocket(L):
    """+Y half: hook clip over the PCB top edge at s = -EYE_PCB_OFFSET
    with 3.5 mm open cavity ahead of PCB for the central HC-49S crystal."""
    pw, ph, pt = HCSR04_PCB
    s_front = -EYE_PCB_OFFSET
    s_back = s_front - pt
    v_top = ph / 2.0
    # Bridge root runs along top edge of sleeve back (-EYE_DEPTH) to PCB clip at -EYE_PCB_OFFSET
    out = _box_local(-3.0, 3.0, 8.2, v_top + 1.5, -EYE_DEPTH - 0.01, -EYE_DEPTH + 1.0, L.eye)
    out += _box_local(-3.0, 3.0, v_top + 0.3, v_top + 1.5, s_back - 1.6, -EYE_DEPTH + 0.5, L.eye)
    out += _box_local(-3.0, 3.0, v_top - 2.2, v_top + 1.5, s_back - 1.6, s_back - 0.2, L.eye)
    return out


def _flex_panel(L):
    """+Y flex-lip panel: FLEX_T thick skin, hinged on its front edge, with a
    U-slit round the other three sides and a nub that reaches the roller."""
    fx0, fx1, ft0, ft1 = L.fw
    g = L.flex_gap_t
    xs = _sub(L.xs, fx0 + FLEX_SLIT, fx1)
    ts = [t for t in L.ts if ft0 + g - 1e-9 <= t <= ft1 - g + 1e-9]
    ts = sorted(set([ft0 + g, ft1 - g] + ts))
    panel = _strip(xs, ts, 0.0, FLEX_T)
    # nub on the inner face at the free (rear) end, pointing inboard to the roller
    rx, ry, rz, rr = _switch_roller()
    xn = fx0 + FLEX_SLIT + 1.2
    t_n = _bisect(lambda t: nose_pt(xn, t, FLEX_T)[1] - rz, ft0 + g, ft1 - g)
    yi = nose_pt(xn, t_n, FLEX_T)[0]
    y_tip = -ry + rr + 0.6                              # 0.6 mm pre-travel gap to the roller (mirrored side)
    nub = box(xn - 1.2, y_tip, rz - 1.6, xn + 1.2, yi + 0.4, rz + 1.6)
    return panel + nub, (yi - y_tip)


def _slit_lips(L):
    """Labyrinth lips fixed to the wall behind the U-slit (+Y): they overlap
    the panel edges 1.35 mm inboard of its inner face, so no line of sight
    passes the 0.5 mm slit while the panel keeps its full push travel."""
    fx0, fx1, ft0, ft1 = L.fw
    g = L.flex_gap_t
    dt = g * FLEX_LIP_W / FLEX_SLIT
    a, b = FLEX_LIP

    def ts_between(lo, hi):
        return sorted(set([lo, hi] + [t for t in L.ts if lo < t < hi]))
    xs = sorted(set([fx0 - FLEX_LIP_W] + _sub(L.xs, fx0 - FLEX_LIP_W, fx1)))
    lips = _strip(xs, ts_between(ft1 - g - dt, ft1 + dt), a, b)
    lips += _strip(xs, ts_between(ft0 - dt, ft0 + g + dt), a, b)
    xr = sorted(set([fx0 - FLEX_LIP_W, fx0 + FLEX_SLIT - 0.1] + _sub(L.xs, fx0 - FLEX_LIP_W, fx0 + FLEX_SLIT - 0.1)))
    lips += _strip(xr, ts_between(ft0 - dt, ft1 + dt), a, b)
    return lips


def eye_bezel_step():
    """(max recess, max proud) in mm between the flat bezel ring and the
    nose skin, measured along the sensor axis round the bezel's outer edge."""
    frame = nose_layout().eye
    d = frame[1]
    r = EYE_R + EYE_BEZEL
    rec = proud = 0.0
    for k in range(72):
        a = 2 * math.pi * k / 72
        p0 = _eye_world(r * math.cos(a), r * math.sin(a), 0.0, frame)

        def f(s):
            p = _v3(p0, d, s)
            zs = nose_skin_z(p[0], p[1])
            return 5.0 if zs is None else p[2] - zs
        s = _root(f, -14.0, 14.0)
        rec, proud = max(rec, s), max(proud, -s)
    return rec, proud


def nub_gap():
    """Free travel (mm) between the flex-lip nub tip and the V-156 roller."""
    panel, _len = _flex_panel(nose_layout())
    rx, ry, rz, rr = _switch_roller()
    pts = [q for t in panel for q in t if abs(q[0] - rx) < 2.5 and abs(q[2] - rz) < 2.0]
    return min(abs(q[1]) for q in pts) - (abs(ry) + rr)


def _nose_half():
    L = nose_layout()
    ex0, ex1, et0, et1 = L.ew
    fx0, fx1, ft0, ft1 = L.fw
    xs, ts = L.xs, L.ts
    full = lambda a, b: _strip(_sub(xs, a, b), ts)
    parts = full(NOSE_X0, fx0) + full(fx1, ex0) + full(ex1, NOSE_SOLID_X)
    # flex-lip band: wall below and above the panel; the U-slit stays open
    xf = _sub(xs, fx0, fx1)
    parts += _strip(xf, _sub(ts, 0.0, ft0)) + _strip(xf, _sub(ts, ft1, math.pi / 2))
    panel, _nub = _flex_panel(L)
    parts += panel + _slit_lips(L)
    # eye band: wall below and above the eye window, the ring fills the window
    xe = _sub(xs, ex0, ex1)
    parts += _strip(xe, _sub(ts, 0.0, et0)) + _strip(xe, _sub(ts, et1, math.pi / 2))
    parts += _eye_ring(L) + hcsr04_pocket(L)
    # solid tip
    secs = []
    for x in L.x_tip:
        pts = [nose_pt(x, t) for t in ts] + [(0.0, CH_Z0)]
        secs.append([(x, y, z) for y, z in pts])
    parts += mk.loft(secs)
    return parts


def splitter():
    """Knife-edge splitter: 0.4 mm vertical lip, 20 deg top chamfer,
    kingpin reliefs (under 01a nut traps) & shallow HC-SR04 PCB clearance trough."""
    half = [(100.0, -46.0), (136.0, -46.0), (141.0, -62.0), (168.0, -62.0), (178.0, -49.0), (182.0, -28.0), (184.0, 0.0)]
    ring = half + [(x, -y) for x, y in reversed(half[:-1])]
    front = {(168.0, -62.0), (178.0, -49.0), (182.0, -28.0), (184.0, 0.0), (182.0, 28.0), (178.0, 49.0)}
    n = len(ring)
    dists = [7.0 if (ring[i] in front and ring[(i + 1) % n] in front | {(168.0, 62.0)}) else 0.0 for i in range(n)]
    ring_ccw = ring if mk.signed_area(ring) > 0 else ring[::-1]
    if ring_ccw is not ring:
        dists = dists[::-1][1:] + dists[::-1][:1]
    top = mk.offset_edges(ring_ccw, dists)
    holes = [hole(x, y, M3) for x, y in SPLITTER_HOLES]
    # Split vertically so top 2 mm (Z 5.0..7.0) holds a recessed PCB clearance slot (X 146..158, Y -24..+24)
    base = mk.tapered_prism([(4.0, ring_ccw), (4.4, ring_ccw), (5.2, mk.offset_edges(ring_ccw, [d * 0.31 for d in dists]))], holes, "splitter_bot")
    pcb_slot = rect(145.0, -24.0, 159.0, 24.0)
    upper = mk.tapered_prism([(5.2, mk.offset_edges(ring_ccw, [d * 0.31 for d in dists])), (CH_Z0, top)], holes + [pcb_slot], "splitter_top")
    return base + upper


_NOSE_CACHE = []


def nose_body():
    """Sealed nose shell without the splitter plate (used by the aero checks)."""
    if not _NOSE_CACHE:
        h = _nose_half()
        _NOSE_CACHE.append(h + mk.mirror(h, "y"))
    return list(_NOSE_CACHE[0])


def nose_splitter():
    return splitter() + nose_body()


def switch_pad():
    """V-156-1C25 mounting pad on the chassis deck inside the nose (part of
    01a): 2 x M2 pilots on the switch's 22.2 mm hole pitch."""
    xc = SWITCH_X0 + SWITCH_L / 2.0
    yc = (SWITCH_Y[0] + SWITCH_Y[1]) / 2.0
    holes = [hole(xc + s * SWITCH_HOLE_PITCH / 2.0, yc, M2_PILOT, 12) for s in (-1, 1)]
    pad = mk.prism(rrect(xc, yc, SWITCH_L + 2.0, SWITCH_H + 2.0, 2.0), holes, CH_TOP, SWITCH_Z0, "switch_pad")
    # lever guard + locating fence: the switch body's outboard face seats
    # against it; it hides the hinge lever + roller from the rear and guards
    # the lever (stays outside the knuckle sweep, kingpin 9 mm behind)
    y0 = SWITCH_Y[0]
    guard = box(SWITCH_X0 + 4.0, y0 - 6.6, CH_TOP - 0.2, SWITCH_X0 + 5.6, y0, SWITCH_Z0 + SWITCH_W)
    return pad + guard


# --------------------------------------------------------------------------
# 11 unmanned teardrop canopy / battery hatch (tool-free snap fit)
# --------------------------------------------------------------------------
# No cockpit: the roof only has to clear the electronics, so the fuselage is a
# low teardrop (max 62 mm) that peaks over the battery and tapers into a
# truncated Kamm tail over the rear drive bay.  No roof scoop: the open Kamm
# tail and the floor vents (which exhaust into the Venturi tunnels) cool the
# ESC and motor.  Sections are superellipses whose exponent grows from n = 3
# (front) to n = 4.4 (tail) so the boxier tail clears the bearing towers.
CANOPY_X0, CANOPY_X1 = -122.0, 115.0
CANOPY_W = pchip([-142, 55, 62, 85, 115], [RAIL_Y1, RAIL_Y1, RAIL_Y1, 50.4, 48.8])
CANOPY_TOP = pchip([-142, -122, -100, -80, -55, -25, 5, 30, 55, 80, 95, 105, 115],
                   [47.0, 51.0, 56.0, 58.6, 60.6, 61.8, 62.0, 61.4, 59.8, 57.4, 54.2, 50.6, 46.0])
# the cowl lifts over the steering (knuckles, tie rod, stub-axle sweep)
CANOPY_Z0 = pchip([-142, 66, 84, 115], [RAIL_TOP, RAIL_TOP, 38.5, 38.5])
CANOPY_TH = 2.2
CANOPY_N_FRONT, CANOPY_N_TAIL = 3.0, 4.4
SEAM_EPS = 0.0                      # left/right canopy halves meet exactly on the roof centre line


def canopy_n(x):
    t = max(0.0, min(1.0, (-30.0 - x) / 65.0))
    return CANOPY_N_FRONT + (CANOPY_N_TAIL - CANOPY_N_FRONT) * t * t * (3 - 2 * t)


# FPV camera: 24-pin FPC camera head (OV2640 of the ESP32-CAM, or the FPC
# OV7670) in a cradle under the windshield roof, lens axis at Y 0, looking +X.
# The camera board (ESP32-CAM) lies flat on the deck M3 grid (render only).
CAM_LENS_Z = 50.0
CAM_HEAD = 8.5                      # FPC camera head, square
CAM_MOUNT_X = 77.8                  # head back face
CAM_HEAD_FRONT_X = 82.8
CAM_LENS_FRONT_X = 88.0             # lens barrel front
CAM_LENS_R = 4.0
CAM_VIEW_R0 = 5.0                   # clearance radius round the lens barrel
CAM_VIEW_HALF_ANGLE = 11.0          # aperture flare (deg) of the upper half cone
CAM_DOWN_DEG = 6.0                  # the lens window also opens 6 deg below the axis (road view)
CAM_CRADLE_WALL = 1.4
CAM_FIT = 0.20                      # head slip fit in the cradle
CAM_BOARD = (30.0, -20.25, CH_TOP + 14.0, 57.0, 20.25, CH_TOP + 18.5)   # ESP32-CAM on standoffs


def _cam_view_r(x):
    if x < CAM_LENS_FRONT_X:
        return None
    return CAM_VIEW_R0 + (x - CAM_LENS_FRONT_X) * math.tan(math.radians(CAM_VIEW_HALF_ANGLE))


def _canopy_dims(x, grow=0.0):
    return CANOPY_W(x) + grow, CANOPY_TOP(x) - CANOPY_Z0(x) + grow, CANOPY_Z0(x)


def _canopy_th(x):
    return CANOPY_TH if x < CANOPY_X1 - 3.0 else CANOPY_TH + (0.6 - CANOPY_TH) * (x - CANOPY_X1 + 3.0) / 3.0


def _cam_gap(x, grow=0.0, th=None):
    """Half-angle (section parameter d = pi/2 - t, from the roof centre) of the
    lens port at station x.  The port is the exact intersection of the skin
    with the lens shroud's outer cone (so the black shroud fills it flush and
    the mouth reads as one clean round bezel), trimmed at the bottom by the
    6 deg look-down line and stopped 4 mm short of the 10 / 11 shut line."""
    if x < CAM_SHROUD_X[0] or x > CANOPY_X1 - 4.0:
        return None
    rc = _shroud_r(x) + CAM_SHROUD_WALL
    w, h, z0 = _canopy_dims(x, grow)
    th = _canopy_th(x) if th is None else th
    n = canopy_n(x)
    z_down = CAM_LENS_Z - (x - CAM_LENS_FRONT_X) * math.tan(math.radians(CAM_DOWN_DEG))
    best = None
    for ww, hh in ((w, h), (w - th, h - th)):
        def inside(d):
            y, z = _se_point(ww, hh, math.pi / 2 - d, n, z0)
            return y * y + (z - CAM_LENS_Z) ** 2 < rc * rc and z >= z_down - 0.3
        if not inside(0.0):
            continue
        lo, hi = 0.0, None
        for k in range(1, 161):
            d = 1.3 * k / 160.0
            if inside(d):
                lo = d
            else:
                hi = d
                break
        if hi is None:
            d_cut = lo
        else:
            for _ in range(30):
                mid = 0.5 * (lo + hi)
                lo, hi = (mid, hi) if inside(mid) else (lo, mid)
            d_cut = lo
        best = d_cut if best is None else max(best, d_cut)
    return None if best is None else best + 0.002


def _gap_t(x, half_gap):
    w = CANOPY_W(x)
    n = canopy_n(x)
    return math.acos(min(1.0, (half_gap / w) ** (n / 2.0)))


def _canopy_stations(x0=CANOPY_X0, x1=CANOPY_X1):
    xs = set(round(x, 4) for x in stations(x0, x1, 2.5))
    if max(x0, 66.0) < min(x1, 112.0):
        xs |= set(round(x, 4) for x in stations(max(x0, 66.0), min(x1, 112.0), 1.0))
    if max(x0, CAM_SHROUD_X[0]) < min(x1, CANOPY_X1 - 3.9):
        xs |= set(round(x, 4) for x in stations(max(x0, CAM_SHROUD_X[0]), min(x1, CANOPY_X1 - 3.9), 0.5))
    if x1 >= CANOPY_X1:
        xs |= {CANOPY_X1 - 3.0, CANOPY_X1 - 1.5}
    return sorted(xs)


def _canopy_half(side, xs, t_lo, t_hi, gap_fn, grow=0.0, th_fn=_canopy_th, m=44):
    """One side (+Y: side=1) of the canopy arch between parameter t_lo (base)
    and the roof centre line, minus a centre-line gap gap_fn(x) (radians)."""
    secs = []
    for x in xs:
        w, h, z0 = _canopy_dims(x, grow)
        n = canopy_n(x)
        th = th_fn(x)
        g = gap_fn(x)
        t_top = math.pi / 2 + SEAM_EPS if g is None else math.pi / 2 - g
        t_top = min(t_top, t_hi)
        outer, inner = [], []
        for k in range(m + 1):
            t = t_lo + (t_top - t_lo) * k / m
            outer.append(_se_point(w, h, t, n, z0))
            inner.append(_se_point(w - th, h - th, t, n, z0))
        sec = outer + inner[::-1]
        secs.append([(x, side * y, z) for y, z in sec])
    return mk.loft(secs)


def canopy_shell_gap(x):
    return _cam_gap(x)


def canopy_inner_z(x, y):
    w, h, z0 = _canopy_dims(x)
    th = _canopy_th(x)
    return _se_z(y, w - th, h - th, canopy_n(x), z0)


def canopy_outer_z(x, y):
    w, h, z0 = _canopy_dims(x)
    return _se_z(y, w, h, canopy_n(x), z0)


def camera_cradle():
    """Sleeve for the 8.5 mm FPC camera head hanging from the windshield roof,
    with a front lip that stops the head and centres the lens barrel."""
    c, half = CAM_LENS_Z, CAM_HEAD / 2.0 + CAM_FIT
    wo = half + CAM_CRADLE_WALL
    z_lo, z_hi = c - wo, c + half
    xa, xb, xf = CAM_MOUNT_X, CAM_HEAD_FRONT_X, CAM_HEAD_FRONT_X + 1.2
    parts = box(xa, -wo, z_lo, xb, wo, c - half)                       # floor
    for s in (-1, 1):
        y0, y1 = sorted((s * half, s * wo))
        parts += box(xa, y0, c - half - 0.01, xb, y1, z_hi + 0.01)     # cheeks
    roof = [(xa, z_hi), (xf, z_hi), (xf, canopy_inner_z(xf, 0.0) + 0.8), (xa, canopy_inner_z(xa, 0.0) + 0.8)]
    parts += extrude(roof, (), -wo, wo, "xz", "cradle_roof")
    # tapered lens hood: cradle section -> 5 mm octagon round the lens (no blunt face in the aperture)
    zm = (z_lo + z_hi) / 2.0
    back = [(wo, zm), (wo, z_hi), (0.0, z_hi), (-wo, z_hi), (-wo, zm), (-wo, z_lo), (0.0, z_lo), (wo, z_lo)]
    front = [(5.0 * math.cos(math.radians(45 * k)), c + 5.0 * math.sin(math.radians(45 * k))) for k in range(8)]
    hood = mk.tapered_prism([(xb, back), (xb + 3.0, front)], [circle(0.0, c, CAM_LENS_R + 0.3, 32)], "lens_hood")
    return parts + mk.map_plane(hood, "yz")


# --- tool-free retention -----------------------------------------------------
def _barb_profile(face_y, direction, locking):
    """YZ profile of a barb on a beam face at |Y| = face_y pointing +Y
    (direction=1) or -Y (direction=-1).  Locking barbs have a square catch
    face (thumb release); detent barbs a 45 deg return face (pull to release)."""
    z0, z1 = SNAP_WIN_Z[0] + SNAP_CLR, SNAP_WIN_Z[1] - SNAP_CLR
    tip = face_y + direction * SNAP_BARB
    root = face_y - direction * 0.4                                   # sinks into the beam
    if locking:
        pts = [(root, z0), (face_y, z0), (tip, z0 + 1.7), (tip, z1), (root, z1)]
    else:
        pts = [(root, z0), (face_y, z0), (tip, z0 + 1.0), (tip, z1 - 1.0), (face_y, z1), (root, z1)]
    return mk.ensure_ccw(pts)


def _pointed(x, hw, y0, y1, n):
    """Plan outline X +/- hw, Y y0..y1 with knife-edged (pointed) ends."""
    ym = (y0 + y1) / 2.0
    return [(x - hw + n, y0), (x + hw - n, y0), (x + hw, ym), (x + hw - n, y1), (x - hw + n, y1), (x - hw, ym)]


def snap_clip(x, outside, locking, top_z, attach_y=None, tab=False):
    """+Y side compliant cantilever clip at station x.  ``outside``: the beam
    runs down the rail's outer face (barb points -Y), else its inner face."""
    hw = SNAP_WIN_HALF_X - SNAP_CLR
    if outside:
        b0 = RAIL_Y1 + SNAP_CLR
        b1 = b0 + SNAP_BEAM_T
        face, d = b0, -1
    else:
        b1 = RAIL_Y0 - SNAP_CLR
        b0 = b1 - SNAP_BEAM_T
        face, d = b1, 1
    z_bot = SNAP_WIN_Z[0] + SNAP_CLR - 1.0
    parts = mk.prism(_pointed(x, hw, b0, b1, 1.2), (), z_bot, top_z, "snap_beam")     # knife-edged in the airflow
    parts += extrude(_barb_profile(face, d, locking), (), x - hw, x + hw, "yz", "barb")
    if attach_y is not None:                                          # bridge to the canopy wall
        ya, yb = sorted((attach_y, b1 if outside else b0))
        parts += mk.prism(_pointed(x, hw, ya, yb, 2.0), (), SNAP_ATTACH_Z[0], SNAP_ATTACH_Z[1], "snap_block")
    if tab:                                                           # thumb release tab (reaches clear aft behind tyre when locking clip on 11b)
        tx0, tx1 = (-135.0, x + hw) if x < -110.0 else (x - hw, x + hw)
        parts += mk.prism(rect(tx0, b1 - 0.01, tx1, b1 + 3.2), (), z_bot, z_bot + 1.6, "thumb_tab")
    return parts


def canopy_clips(lo=-1e9, hi=1e9):
    out = []
    for x in CANOPY_REAR_CLIP_X:
        if lo <= x <= hi:
            out.append(snap_clip(x, True, True, SNAP_ATTACH_Z[1], CANOPY_W(x) - 0.8, tab=True))
    for x in CANOPY_SIDE_CLIP_X:
        if lo <= x <= hi:
            out.append(snap_clip(x, False, False, SNAP_ATTACH_Z[1], CANOPY_W(x) - CANOPY_TH + 0.8))
    return out


def canopy_tongue():
    """Unused in vertical-lift hatch mode (kept empty helper for backwards compatibility)."""
    return []


def _shell(x0, x1):
    xs = _canopy_stations(x0, x1)
    return _canopy_half(1, xs, 0.0, math.pi, canopy_shell_gap) + _canopy_half(-1, xs, 0.0, math.pi, canopy_shell_gap)


def _canopy_half_var(side, xs, t_lo_fn, t_hi, gap_fn, grow=0.0, th_fn=_canopy_th, m=44):
    secs = []
    for x in xs:
        w, h, z0 = _canopy_dims(x, grow)
        n = canopy_n(x)
        th = th_fn(x)
        g = gap_fn(x)
        tl = t_lo_fn(x)
        t_top = math.pi / 2 + SEAM_EPS if g is None else math.pi / 2 - g
        t_top = min(t_top, t_hi)
        outer, inner = [], []
        for k in range(m + 1):
            t = tl + (t_top - tl) * k / m
            outer.append(_se_point(w, h, t, n, z0))
            inner.append(_se_point(w - th, h - th, t, n, z0))
        sec = outer + inner[::-1]
        secs.append([(x, side * y, z) for y, z in sec])
    return mk.loft(secs)


# Front fenders / inner wheel-arch splash skirts (part of 11): the hatch flank
# continues straight down to the deck from the side-pod nose (X 62.3, 0.30 mm
# shut line) to the 10 shut line, so the MG90S, horn and tie rod are boxed in.
# Over the knuckle / stub-axle sweep the skirt bottom rises in a quarter-
# ellipse wheel arch to Z 35.5 (knuckle top Z 34), so the hatch still lifts
# straight off and the wheels keep the full +/-20 deg lock.
SKIRT_X0 = 62.0 + SNAP_CLR            # side-pod nose (POD_X1) + shut line
SKIRT_Z0 = CH_TOP + 0.4
SKIRT_ARCH = (89.5, 95.5, 36.5)      # stays < CANOPY_Z0(95.5)=38.5 -> 0 open edges; hides tie rod at X 89 and clears 74.5-track tyres!
SKIRT_RELIEF = (76.0, 80.0, 98.0, 101.0, 1.2)   # wall thinned 2.2 -> 1.0 mm where the steering arm swings


def skirt_bottom_z(x):
    xa, xb, zb = SKIRT_ARCH
    if x <= xa:
        return SKIRT_Z0
    if x >= xb:
        return zb
    q = (xb - x) / (xb - xa)
    return SKIRT_Z0 + (zb - SKIRT_Z0) * math.sqrt(max(0.0, 1.0 - q * q))


def skirt_th(x):
    a, b, c, d, cut = SKIRT_RELIEF
    if x <= a or x >= d:
        return CANOPY_TH
    f = 1.0 if b <= x <= c else _smooth((x - a) / (b - a) if x < b else (d - x) / (d - c))
    return CANOPY_TH - cut * f


def wheel_skirts():
    """Both inner wheel-arch skirts (car frame)."""
    xs = sorted(set(stations(SKIRT_X0, SKIRT_ARCH[0], 2.5) + stations(SKIRT_ARCH[0], SKIRT_ARCH[1], 0.5) +
                    stations(SKIRT_ARCH[1], CANOPY_X1, 2.5) + stations(SKIRT_RELIEF[0], SKIRT_RELIEF[1], 1.0) +
                    stations(SKIRT_RELIEF[2], SKIRT_RELIEF[3], 1.0)))
    secs = []
    for x in xs:
        w, z0, zt = CANOPY_W(x), skirt_bottom_z(x), CANOPY_Z0(x) + 0.6
        th = skirt_th(x)
        prof = [(w, z0), (w, zt), (w - th, zt), (w - th, z0)]
        secs.append([(x, y, z) for y, z in prof])
    s = mk.loft(secs)
    return s + mk.mirror(s, "y")


# FPV lens shroud (printed with 11, finished matte black): a thin cone that
# hugs the 11 deg view cone from the lens barrel to the windshield skin, so
# the aperture shows only the lens - nothing of the steering bay behind it.
CAM_SHROUD_WALL = 0.9
CAM_SHROUD_CLR = 0.15
CAM_SHROUD_X = (CAM_HEAD_FRONT_X + 2.4, CANOPY_X1 - 3.5)


def _shroud_r(x):
    """Inner radius of the shroud at station x (wraps the lens barrel, then the view cone)."""
    r0 = CAM_LENS_R + 0.3
    if x <= CAM_LENS_FRONT_X - 1.4:
        return r0
    if x <= CAM_LENS_FRONT_X:
        return r0 + (CAM_VIEW_R0 + CAM_SHROUD_CLR - r0) * (x - CAM_LENS_FRONT_X + 1.4) / 1.4
    return _cam_view_r(x) + CAM_SHROUD_CLR


def camera_shroud(K=48, J=22):
    xs, xl = CAM_SHROUD_X

    def gen_end(phi, dr):
        """Station where this generator meets the windshield's outer skin."""
        def f(x):
            r = _shroud_r(x) + dr
            y, z = r * math.cos(phi), CAM_LENS_Z + r * math.sin(phi)
            return z - canopy_outer_z(x, y)
        if f(xl) < 0:
            return xl
        return _bisect(f, xs, xl, 40) if f(xs) < 0 else xs + 0.2

    rings = []
    for dr in (0.0, CAM_SHROUD_WALL):
        loops = [[] for _ in range(J + 1)]
        for k in range(K):
            phi = 2 * math.pi * k / K
            xe = gen_end(phi, dr)
            for j in range(J + 1):
                x = xs + (xe - xs) * j / J
                r = _shroud_r(x) + dr
                loops[j].append((x, r * math.cos(phi), CAM_LENS_Z + r * math.sin(phi)))
        rings.append(loops)
    inner, outer = rings
    chain = inner + outer[::-1]
    tris = []
    for la, lb in zip(chain, chain[1:] + chain[:1]):
        for k in range(K):
            a, b, c, e = la[k], la[(k + 1) % K], lb[(k + 1) % K], lb[k]
            tris.append((a, b, c))
            tris.append((a, c, e))
    if mk.mesh_report(tris)["volume"] < 0:
        tris = [(a, c, b) for a, b, c in tris]
    return tris


def port_bezel_split(tris):
    """Split hatch triangles into (red body, matte-black port bezel): the cut
    wall of the lens port (faces spanning the outer and inner skin) and the
    camera cradle are finished black with the lens shroud, so the mouth
    reads as one clean black bezel."""
    body, rim = [], []
    x0, x1 = CAM_SHROUD_X[0] - 0.5, CANOPY_X1 - 3.5
    cradle = set(camera_cradle())                                       # seen through the port: also matte black
    for t in tris:
        if t in cradle:
            rim.append(t)
            continue
        if all(x0 <= p[0] <= x1 and p[2] > CAM_LENS_Z - 12.0 for p in t):
            on_out = any(abs(p[2] - canopy_outer_z(p[0], p[1])) < 2e-3 for p in t)
            on_in = any(abs(p[2] - canopy_inner_z(p[0], p[1])) < 2e-3 for p in t)
            if on_out and on_in:
                rim.append(t)
                continue
        body.append(t)
    return body, rim


def canopy_hatch(shroud=True):
    """11: vertical-lift teardrop battery hatch (0 screws, 6 detent clips).
    Carries the boxed steering splash skirts and FPV camera cradle + shroud."""
    parts = _shell(CANOPY_SPLIT_X, CANOPY_X1)
    for c in canopy_clips(CANOPY_SPLIT_X, CANOPY_X1):
        parts += c + mk.mirror(c, "y")
    parts += camera_cradle() + wheel_skirts()
    return parts + camera_shroud() if shroud else parts


def _rear_axle_t_lo(x):
    if x <= -111.5 or x >= -88.5:
        return 0.0
    u = abs(x - REAR_AXLE_X) / 11.5
    target_z = RAIL_TOP + (35.5 - RAIL_TOP) * math.sqrt(max(0.0, 1.0 - u * u))
    w, h, z0 = _canopy_dims(x)
    th = _canopy_th(x)
    frac = max(0.0, min(0.95, (target_z - z0) / (h - th)))
    return math.asin(frac ** (canopy_n(x) / 2.0))


def kamm_cover():
    """11b: Kamm-tail drive-bay cover with rear axle wheel-arch relief,
    rear-extended thumb-release locking clips, and 6 mm lap sleeve under hatch 11."""
    xs_main = sorted(set(_canopy_stations(CANOPY_X0, CANOPY_SPLIT_X)) |
                     set(round(x, 4) for x in stations(-111.5, -88.5, 1.5)))
    parts = _canopy_half_var(1, xs_main, _rear_axle_t_lo, math.pi, canopy_shell_gap) + \
            _canopy_half_var(-1, xs_main, _rear_axle_t_lo, math.pi, canopy_shell_gap)
    off = CANOPY_TH + SNAP_CLR
    xs = stations(CANOPY_SPLIT_X - 0.5, CANOPY_SPLIT_X + CANOPY_LAP, 1.0)
    for s in (-1, 1):
        parts += _canopy_half(s, xs, 0.0, math.pi, lambda x: None, grow=-off, th_fn=lambda x: 1.6, m=30)
    for c in canopy_clips(CANOPY_X0, CANOPY_SPLIT_X):
        parts += c + mk.mirror(c, "y")
    return parts


def canopy():
    """Both canopy pieces in the car frame (aero measurements)."""
    return canopy_hatch() + kamm_cover()


def canopy_glass():
    """Render-only tinted glazing skins over the canopy (windscreen + side
    glass); the windscreen carries the same lens aperture as the shell."""
    parts = []
    xs = sorted(set(round(x, 4) for x in stations(58.0, 108.0, 2.0)) |
                set(x for x in _canopy_stations(58.0, 108.0) if CAM_SHROUD_X[0] - 1.0 <= x <= 108.0))
    thin = lambda x: 0.4

    def gap(x):
        g0 = _cam_gap(x)
        g1 = _cam_gap(x, grow=0.5, th=0.4)
        gs = [g for g in (g0, g1) if g is not None]
        return max(gs) + 0.01 if gs else None
    parts += _canopy_half(1, xs, 0.22 * math.pi, math.pi, gap, grow=0.5, th_fn=thin, m=30)
    parts += _canopy_half(-1, xs, 0.22 * math.pi, math.pi, gap, grow=0.5, th_fn=thin, m=30)
    xs = stations(-48.0, 44.0, 4.0)
    for t0, t1 in ((0.20, 0.34), (0.66, 0.80)):
        secs = []
        for x in xs:
            w, h, z0 = _canopy_dims(x, 0.5)
            secs.append(arch_section(x, w, z0, h, 0.4, n=canopy_n(x), m=24, t0=t0 * math.pi, t1=t1 * math.pi))
        parts += mk.loft(secs)
    return parts


# --------------------------------------------------------------------------
# 12 side pods / skirts (left + mirrored right), tool-free snap fit
# --------------------------------------------------------------------------
# The pod's lower edge is a chined skirt (Z ~4.5) that seals the outside of
# the Venturi tunnels.  Each pod hangs three long compliant cantilevers from
# its inner top lip; their barbs catch the rail windows from outside.
POD_X0, POD_X1 = -70.0, 62.0
POD_LINE = [(59.4, 14.0), (59.4, 7.4), (60.6, 5.5), (63.2, 5.7), (66.6, 9.2), (68.8, 13.5), (69.8, 23.5),
            (66.6, 32.5), (59.5, 38.8), (52.3, 41.0)]
POD_TH = 2.2


def _pod_line_fine(sub=4):
    """POD_LINE refined with a Catmull-Rom spline (smooth skirt section)."""
    p = POD_LINE
    out = []
    for i in range(len(p) - 1):
        p0, p1, p2, p3 = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, len(p) - 1)]
        for k in range(sub):
            t = k / float(sub)
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[c] + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2 +
                                    (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3) for c in range(2)))
    return out + [p[-1]]


def _pod_scale(x):
    e = min(x - POD_X0, POD_X1 - x)
    t = max(0.0, min(1.0, e / 26.0))
    return 0.58 + 0.42 * (t * t * (3 - 2 * t))


def _pod_point(y, z, s):
    return 57.5 + (y - 57.5) * (s if y > 57.5 else 1.0), 9.2 + (z - 9.2) * (0.75 + 0.25 * s)


def pod_lip_z(x, y):
    """Z of the pod's inner top lip centre line at |Y| = y (last POD_LINE segment)."""
    s = _pod_scale(x)
    (ya, za), (yb, zb) = [_pod_point(py, pz, s) for py, pz in POD_LINE[-2:]]
    return za + (zb - za) * (y - ya) / (yb - ya)


def pod_clips():
    out = []
    for x in POD_CLIP_X:
        top = pod_lip_z(x, RAIL_Y1 + SNAP_CLR + SNAP_BEAM_T) - 0.2
        out.append(snap_clip(x, True, True, top, tab=True))
    return out


def side_pod_left():
    secs = []
    for x in stations(POD_X0, POD_X1, 2.5):
        s = _pod_scale(x)
        line = [_pod_point(y, z, s) for y, z in _pod_line_fine()]
        th = POD_TH if x < POD_X1 - 4.0 else POD_TH + (0.8 - POD_TH) * (x - POD_X1 + 4.0) / 4.0   # thin leading lip
        prof = mk.thick_polyline(line, th)
        secs.append([(x, y, z) for y, z in prof])
    parts = mk.loft(secs)
    for x in POD_TAB_X:                                               # locating feet on the deck ledge (+0.2 clearance)
        parts += mk.prism(rect(x - 6.0, RAIL_Y1 + SNAP_CLR, x + 6.0, 60.0), (), CH_TOP + 0.2, CH_TOP + 2.5, "pod_tab")
    for c in pod_clips():
        parts += c
    return parts


def side_pod_right():
    return mk.mirror(side_pod_left(), "y")


# --------------------------------------------------------------------------
# 13 ground-effect rear diffuser (Venturi tunnel exit)
# --------------------------------------------------------------------------
DIFFUSER_ANGLE = 13.0               # venturi ramp angle (deg): 10..16.5 keeps the flow attached
DIFFUSER_X = (-140.0, -181.0)
DIFFUSER_T = 3.0
DIFFUSER_STRAKES = ((TUNNEL_Y_IN, 2.0), (38.0, 1.6), (51.5, 2.8))   # |Y|, thickness


def rear_diffuser():
    """Flange pieces continue the keels from X -122 to -140 (the tunnels stay
    open between them); the ramp underside starts flush with the tunnel roof
    (Z 7) and kicks up at 13 deg; strakes continue the keel lines at Z 4.
    Outer flanges widened to +/-57.0 mm (>= 3.3 mm web) with Z 4..5.4 bottom pockets."""
    xa, xb = DIFFUSER_X
    yo = TUNNEL_Y_OUT(xa)
    centre = rect(xa, -TUNNEL_Y_IN, -122.0, TUNNEL_Y_IN)
    cb_c = [hole(x, y, 6.2) for x, y in BRACKET_HOLES[:2]]
    hl_c = [hole(x, y, M3) for x, y in BRACKET_HOLES[:2]]
    parts = mk.prism(centre, cb_c, KEEL_Z, KEEL_Z + 1.4, "diffuser_flange_cb")
    parts += mk.prism(centre, hl_c, KEEL_Z + 1.4, CH_Z0, "diffuser_flange")
    for s in (-1, 1):
        ring = [(xa, s * yo), (-122.0, s * yo), (-122.0, s * 57.5), (-136.0, s * 57.5), (xa, s * 55.5)]
        cb_o = [hole(-131.0, s * 53.8, 5.8)]
        hl_o = [hole(-131.0, s * 53.8, M3)]
        parts += mk.prism(mk.ensure_ccw(ring), cb_o, KEEL_Z, KEEL_Z + 1.4, "diffuser_flange_o_cb")
        parts += mk.prism(mk.ensure_ccw(ring), hl_o, KEEL_Z + 1.4, CH_Z0, "diffuser_flange_o")
    k = math.tan(math.radians(DIFFUSER_ANGLE))
    rise = (xa - xb) * k
    ramp = [(xa, CH_Z0), (xb, CH_Z0 + rise), (xb, CH_Z0 + rise + DIFFUSER_T), (xa, CH_Z0 + DIFFUSER_T)]
    parts += extrude(mk.ensure_ccw(ramp), (), -55.0, 55.0, "xz", "diffuser_ramp")
    for yc, t in DIFFUSER_STRAKES:
        fin = [(xa, KEEL_Z), (xb + 3.0, KEEL_Z), (xb, KEEL_Z + 2.5), (xb, CH_Z0 + rise + 0.4), (xa, CH_Z0 + 0.4)]
        for s in (-1, 1):
            parts += extrude(mk.ensure_ccw(fin), (), s * yc - t / 2, s * yc + t / 2, "xz", "diffuser_strake")
    return parts


# --------------------------------------------------------------------------
# 14 active Kamm-tail flap, 15 SG90 flap bracket
# --------------------------------------------------------------------------
# In cruise the flap is the last 17 mm of the teardrop roof (flush, same
# superellipse sections).  The SG90 lies on its side low in the rear bay and
# pushes the flap horn through a 1 mm wire link: 0 deg = flush, up to 18 deg
# trailing edge up as an airbrake / downforce trim.
def _flap_t_lo(x):
    w = CANOPY_W(x)
    n = canopy_n(x)
    return math.acos(min(1.0, (FLAP_HALF_W / w) ** (n / 2.0)))


def kamm_flap():
    xs = stations(FLAP_TE_X, FLAP_LE_X, 1.0)
    t_lo = max(_flap_t_lo(x) for x in xs)
    parts = []
    for s in (-1, 1):
        parts += _canopy_half(s, xs, t_lo, math.pi, lambda x: None, th_fn=lambda x: FLAP_T, m=20)
    px, pz = FLAP_PIVOT
    for s in (-1, 1):                                                  # hinge knuckles
        zt = canopy_inner_z(px, FLAP_KNUCKLE_Y[1]) + 0.6
        prof = [(px - 2.3, pz), (px + 1.2, pz), (px + 1.2, zt), (px - 2.3, zt)]
        k = extrude(prof, (), FLAP_KNUCKLE_Y[0], FLAP_KNUCKLE_Y[1], "xz", "knuckle")
        k += extrude(circle(px, pz, 2.3, 24), [circle(px, pz, 0.95, 16)], FLAP_KNUCKLE_Y[0], FLAP_KNUCKLE_Y[1], "xz", "knuckle_eye")
        parts += k if s > 0 else mk.mirror(k, "y")
    hx, hz = FLAP_HORN                                                 # control horn above the servo
    zt = canopy_inner_z(hx, 0.0) + 0.6
    horn = [(hx - 2.4, hz - 2.4), (hx + 2.4, hz - 2.4), (hx + 2.4, zt), (hx - 2.4, zt)]
    parts += extrude(horn, [circle(hx, hz, 0.75, 12)], 0.3, 1.9, "xz", "flap_horn")
    return parts


def flap_bracket():
    """Base on the chassis tail (3 x M3, two shared with the diffuser), two
    hinge cheeks for the 1.75 mm pin, SG90 cradle + ear posts. (>= 3.8 mm screw webs)."""
    x0, y0, z0, x1, y1, z1 = SG90_BODY
    base = [(-141.5, -34.5), (-112.6, -34.5), (-112.6, y1 + 0.3), (-128.0, y1 + 0.3), (-128.0, 30.0), (-141.5, 30.0)]
    parts = mk.prism(base, [hole(x, y, M3) for x, y in BRACKET_HOLES], CH_TOP, z0, "bracket_base")
    px, pz = FLAP_PIVOT
    cheek = [(-133.0, CH_TOP), (-121.6, CH_TOP), (-121.6, pz - 4.0), (px + 2.6, pz - 1.5)]
    for k in range(1, 12):
        a = -math.pi / 6 + (math.pi + math.pi / 3) * k / 12
        cheek.append((px + 2.6 * math.cos(a), pz + 2.6 * math.sin(a)))
    cheek += [(px - 2.6, pz - 2.0), (-133.0, pz - 12.0)]
    for s in (-1, 1):
        c = extrude(mk.ensure_ccw(cheek), [circle(px, pz, 0.95, 16)], CHEEK_Y[0], CHEEK_Y[1], "xz", "cheek")
        parts += c if s > 0 else mk.mirror(c, "y")
    # SG90 side rails (0.3 mm clearance) and ear posts (M2 pilots along Y)
    parts += box(x0 + 3.0, y0 - 1.8, z0 - 0.01, x1 - 3.0, y0 - 0.3, z0 + 6.0)
    parts += box(x0 + 3.0, y1 + 0.3, z0 - 0.01, -128.5, y1 + 1.8, z0 + 6.0)
    ear_y = y0 + 15.7 - 2.5                                           # SG90 ear tab underside
    for xa, xb in ((x0 - 4.6, x0 - 0.3), (x1 + 0.3, x1 + 4.6)):
        post = extrude(rect(xa, z0 - 0.01, xb, z1), [hole((xa + xb) / 2, (z0 + z1) / 2, M2_PILOT, 12)],
                       ear_y - 3.4, ear_y - 0.3, "xz", "ear_post")
        parts += post
    return parts


# --------------------------------------------------------------------------
# 16 / 17 / 18 ergonomic handheld controller with a 3.5" TFT FPV display bay
# --------------------------------------------------------------------------
# Gamepad / FPV-radio planform: a rounded centre body blended (smooth union)
# into two swept palm-grip wings.  The outline is the zero level set of a
# signed-distance field, so walls, lid lip and clearances are offsets of it.
CTRL_BODY = ((0.0, 11.0), (58.0, 51.0), 20.0)         # centre, half size, corner radius
CTRL_GRIPS = (((58.0, 2.0), (68.0, -36.0)), 24.0)     # capsule axis (right grip; left is mirrored), radius
CTRL_BLEND = 26.0
CTRL_WALL = 2.5
CTRL_FLOOR = 2.5
CTRL_TOP = 32.0                                       # height of the bottom shell
CTRL_LID_T = 2.5
CTRL_N = 360                                          # outline samples
CTRL_STAR = (0.0, 0.0)                                # the planform is star-shaped about this point
CTRL_BOSS = [(-50.0, 52.0), (50.0, 52.0), (-78.0, -46.0), (78.0, -46.0)]   # 4 x M3 case screws
TFT_C = (0.0, 20.0)                                   # 3.5" 320x480 TFT window centre
TFT_WINDOW = (76.0, 52.0)                             # active-area opening
TFT_BAY = (100.4, 58.4)                               # PCB locating rim (inside)
TFT_HOLES = (92.0, 51.0)                              # 4 x M3 PCB bosses (MSP3520-style module)
TFT_BOSS_H = 3.6
TFT_HEADER_X = 46.0                                   # MSP3520 14-pin SPI header row (pins hang below the TFT PCB)
CTRL_STICK = (-64.0, -27.0)                           # KY-023, left thumb
CTRL_STICK_PCB = (34.0, 26.0)
CTRL_POT = (62.0, -16.0)                              # speed-limit pot, right thumb
CTRL_TOGGLE = (70.0, -36.0)                          # mode toggle (MTS-102, 6.2 mm), right thumb
CTRL_NANO = (-22.0, 22.0)                             # USB-C Nano 45 x 18 snap cradle (+ M2 corner rest pads)
CTRL_RA02 = (30.0, 28.0)                              # Ra-02 19 x 25 breakout snap cradle
CTRL_SMA = (34.0, 7.0, 14.0)                          # top-edge notch: x centre, width, from Z
CTRL_USB = (-34.0, 12.0, 8.0)                         # USB-C / power-bank cable exit: x, width, from Z
BEZEL_PLUG = (75.6, 51.6)
BEZEL_FLANGE = (88.0, 64.0, 5.0)
BEZEL_WINDOW = (48.0, 17.0)                           # 5461AS face (50.4 x 19) / 0.96" OLED glass
BEZEL_POCKET = (50.8, 19.4)
OLED_HOLES = (23.5, 24.0)                             # 0.96" OLED module M2 pattern


def _sd_rrect(px, py, c, half, r):
    qx = abs(px - c[0]) - half[0] + r
    qy = abs(py - c[1]) - half[1] + r
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def _sd_capsule(px, py, a, b, r):
    bx, by = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((px - a[0]) * bx + (py - a[1]) * by) / (bx * bx + by * by)))
    return math.hypot(px - a[0] - t * bx, py - a[1] - t * by) - r


def _smin(a, b, k):
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k / 4.0


def ctrl_sdf(x, y):
    c, half, r = CTRL_BODY
    (a, b), rg = CTRL_GRIPS
    d = _sd_rrect(x, y, c, half, r)
    d = _smin(d, _sd_capsule(x, y, a, b, rg), CTRL_BLEND)
    d = _smin(d, _sd_capsule(x, y, (-a[0], a[1]), (-b[0], b[1]), rg), CTRL_BLEND)
    return d


def ctrl_outline(level=0.0, n=CTRL_N):
    """CCW outline of the level set ctrl_sdf = level, sampled on rays from
    CTRL_STAR (the planform is star-shaped about it; checked by ray marching)."""
    ox, oy = CTRL_STAR
    pts = []
    for i in range(n):
        a = mk.TAU * i / n
        ca, sa = math.cos(a), math.sin(a)
        f = lambda r: ctrl_sdf(ox + r * ca, oy + r * sa) - level
        sign_changes, prev = 0, f(0.0)
        for k in range(1, 241):
            cur = f(k * 0.5)
            if (cur > 0) != (prev > 0):
                sign_changes += 1
            prev = cur
        if sign_changes != 1:
            raise ValueError("controller outline is not star-shaped at %.1f deg" % math.degrees(a))
        lo, hi = 0.0, 120.0
        for _ in range(40):
            mid = (lo + hi) / 2.0
            if f(mid) > 0:
                hi = mid
            else:
                lo = mid
        pts.append((ox + lo * ca, oy + lo * sa))
    return pts


_OUTLINE_CACHE = {}


def _ctrl_ring(level):
    if level not in _OUTLINE_CACHE:
        _OUTLINE_CACHE[level] = ctrl_outline(level)
    return _OUTLINE_CACHE[level]


def _ctrl_band(level_out, level_in, z0, z1, keep=None):
    """star_band between two outline offsets, built about CTRL_STAR."""
    ox, oy = CTRL_STAR
    rel = lambda ring: [(x - ox, y - oy) for x, y in ring]
    band = star_band(rel(_ctrl_ring(level_out)), rel(_ctrl_ring(level_in)), z0, z1, keep=keep)
    return mk.translate(band, ox, oy, 0.0)


def _ang_window(x, y, half_w):
    """Angular window (about CTRL_STAR) covering a wall notch at (x +/- half_w, y)."""
    ox, oy = CTRL_STAR
    a0 = math.atan2(y - oy, x - half_w - ox) % mk.TAU
    a1 = math.atan2(y - oy, x + half_w - ox) % mk.TAU
    return min(a0, a1), max(a0, a1)


def _top_edge_y(x):
    lo, hi = 0.0, 120.0
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if ctrl_sdf(x, mid) > 0:
            hi = mid
        else:
            lo = mid
    return lo


def _ctrl_notches():
    out = []
    for x, w, z in (CTRL_SMA, CTRL_USB):
        out.append((_ang_window(x, _top_edge_y(x), w / 2.0), z))
    return out


def controller_bottom():
    parts = mk.prism(_ctrl_ring(0.0), (), 0.0, CTRL_FLOOR, "ctrl_floor")
    notches = _ctrl_notches()
    zs = sorted(set([CTRL_FLOOR, CTRL_TOP] + [z for _w, z in notches]))
    for z0, z1 in zip(zs, zs[1:]):
        open_w = [w for w, z in notches if z <= z0]

        def keep(a, open_w=open_w):
            return not any(lo <= a <= hi for lo, hi in open_w)
        parts += _ctrl_band(0.0, -CTRL_WALL, z0, z1, keep=keep if open_w else None)
    for x, y in CTRL_BOSS:
        parts += _tube_at(x, y, 8.0, 2.6, CTRL_FLOOR, CTRL_TOP)
    parts += pcb_cradle(pcb_cradle_spec("ctrl_nano"))           # hole-less USB-C Nano: USB end open toward -X
    parts += pcb_cradle(pcb_cradle_spec("ctrl_ra02"))           # Ra-02 19 x 25, IPEX notches toward the SMA edge
    parts += wire_clips("16")                                   # floor cleats: SPI, front harness, USB-C relief, IPEX hook
    return parts


def controller_top():
    """Lid in assembly position (plate Z 32..34.5); lip, TFT rim and bosses below."""
    holes = [hole(x, y, 3.4) for x, y in CTRL_BOSS]
    cx, cy = TFT_C
    ww, wh = TFT_WINDOW
    holes.append(rect(cx - ww / 2, cy - wh / 2, cx + ww / 2, cy + wh / 2))
    sx, sy = CTRL_STICK
    holes.append(circle(sx, sy, 13.0, 48))
    holes += [hole(sx + ex * 13.3, sy + ey * 10.2, 3.2) for ex in (-1, 1) for ey in (-1, 1)]
    px, py = CTRL_POT
    holes.append(circle(px, py, 3.6, 24))
    holes.append(rect(px + 6.5, py - 1.1, px + 9.0, py + 1.1))          # pot anti-rotation tab
    holes.append(circle(CTRL_TOGGLE[0], CTRL_TOGGLE[1], 3.1, 24))
    parts = mk.prism(_ctrl_ring(0.0), holes, CTRL_TOP, CTRL_TOP + CTRL_LID_T, "ctrl_lid")
    # locating lip inside the wall, broken at the case screws and wall notches
    ox, oy = CTRL_STAR
    skip = [(math.atan2(y - oy, x - ox) % mk.TAU, 6.5 / math.hypot(x - ox, y - oy)) for x, y in CTRL_BOSS]
    notch = [w for w, _z in _ctrl_notches()]

    def keep(a):
        if any(abs((a - c + math.pi) % mk.TAU - math.pi) < hw for c, hw in skip):
            return False
        return not any(lo - 0.03 <= a <= hi + 0.03 for lo, hi in notch)
    parts += _ctrl_band(-(CTRL_WALL + 0.3), -(CTRL_WALL + 1.8), CTRL_TOP - 3.0, CTRL_TOP + 0.01, keep=keep)
    # 3.5" TFT bay: PCB locating rim + 4 x M3 bosses
    bw, bh = TFT_BAY
    parts += mk.prism(rect(cx - bw / 2 - 1.2, cy - bh / 2 - 1.2, cx + bw / 2 + 1.2, cy + bh / 2 + 1.2),
                      [rect(cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2)], CTRL_TOP - TFT_BOSS_H, CTRL_TOP + 0.01, "tft_rim")
    for ex in (-1, 1):
        for ey in (-1, 1):
            parts += _tube_at(cx + ex * TFT_HOLES[0] / 2, cy + ey * TFT_HOLES[1] / 2, 6.0, M3_PILOT,
                              CTRL_TOP - TFT_BOSS_H, CTRL_TOP + 0.01)
    return parts


def display_bezel():
    """18: Stage-1 adapter that snaps into the TFT window: flange on the lid,
    plug through the window with two snap ridges, 48 x 17 window, friction
    pocket for a 5461AS and 4 x M2 pilots for a 0.96" OLED."""
    cx, cy = TFT_C
    z_lid0, z_lid1 = CTRL_TOP, CTRL_TOP + CTRL_LID_T
    pw, ph = BEZEL_PLUG
    fw, fh, fr = BEZEL_FLANGE
    ww, wh = BEZEL_WINDOW
    win = rect(cx - ww / 2, cy - wh / 2, cx + ww / 2, cy + wh / 2)
    oled = [hole(cx + ex * OLED_HOLES[0] / 2, cy + ey * OLED_HOLES[1] / 2, M2_PILOT, 12) for ex in (-1, 1) for ey in (-1, 1)]
    parts = mk.prism(rect(cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2), [win] + oled, z_lid0 - 1.2, z_lid1, "bezel_plug")
    parts += mk.prism(rrect(cx, cy, fw, fh, fr, 6), [win] + oled, z_lid1, z_lid1 + 1.6, "bezel_flange")
    for ey in (-1, 1):                                   # snap ridges: 0.45 mm proud, catch under the lid
        y0 = cy + ey * ph / 2
        ya, yb = sorted((y0 - ey * 0.5, y0 + ey * 0.45))
        parts += mk.prism(rect(cx - 12.0, ya, cx + 12.0, yb), (), z_lid0 - 1.1, z_lid0 - 0.2, "snap")
    qw, qh = BEZEL_POCKET
    parts += mk.prism(rect(cx - qw / 2 - 1.2, cy - qh / 2 - 1.2, cx + qw / 2 + 1.2, cy + qh / 2 + 1.2),
                      [rect(cx - qw / 2, cy - qh / 2, cx + qw / 2, cy + qh / 2)], z_lid0 - 7.2, z_lid0 - 1.19, "pocket")
    return parts


# --------------------------------------------------------------------------
# Printable part registry (print orientation, before bed placement)
# --------------------------------------------------------------------------
def _side_by_side(a, b, gap=8.0, axis=0):
    (amn, amx), (bmn, bmx) = mk.bbox(a), mk.bbox(b)
    d = [0.0, 0.0, 0.0]
    d[axis] = amx[axis] + gap - bmn[axis]
    for k in range(3):
        if k != axis and k != 2:
            d[k] = amn[k] - bmn[k]
    d[2] = amn[2] - bmn[2]
    return a + mk.translate(b, *d)


def print_knuckle(left=True):
    m = knuckle_left() if left else knuckle_right()
    return mk.rotate(m, "x", 180)     # flat block/arm top face down; stub axle prints horizontally!


def print_tie_rod_horn():
    horn = mk.rotate(servo_horn(), "x", 180)
    horn = mk.rotate(horn, "z", 90)
    return _side_by_side(tie_rod(), horn, 6.0, 0)


def print_pods():
    return _side_by_side(side_pod_left(), side_pod_right(), 8.0, 1)


def print_bushings():
    """05a: 2x 608-size PLA bushings + 2x 14mm wheel spacers + 1x 52.8mm center axle spacer + 4x 16mm hub washers."""
    parts = bushing() + mk.translate(bushing(), BEARING_OD + 5.0, 0.0, 0.0)
    # 2x 20.0mm outer bearing spacers (Y=45..65 on rear axle)
    parts += mk.translate(star_band(circle(0, 0, 6.0, 32), circle(0, 0, 4.15, 32), 0.0, 20.0), 6.0, 26.0, 0.0)
    parts += mk.translate(star_band(circle(0, 0, 6.0, 32), circle(0, 0, 4.15, 32), 0.0, 20.0), 22.0, 26.0, 0.0)
    # 1x 52.8mm center axle spacer (Y=-38..+14.8, clamping -Y bearing inner race to spur gear face)
    parts += mk.translate(star_band(circle(0, 0, 6.0, 32), circle(0, 0, 4.15, 32), 0.0, 52.8), 38.0, 26.0, 0.0)
    # 4x 16mm wheel retainer washer caps (OD 16 mm, bore 3.3 mm, T 2.4 mm)
    for k in range(4):
        parts += mk.translate(star_band(circle(0, 0, 8.0, 40), circle(0, 0, 1.65, 24), 0.0, 2.4), 8.0 + k * 19.0, 45.0, 0.0)
    return parts



# --------------------------------------------------------------------------
# Fastener inventory (structural M3 joints; motor screws and M2 electronics
# screws are not counted).  Frequent-access covers 11 and 12 are tool-free.
# --------------------------------------------------------------------------
FASTENERS = [
    ("01a/01b chassis lap splice", "M3 x 12 + nut", len(LAP_HOLES)),
    ("02 rear motor / axle bulkhead", "M3 x 16", len(PAD_HOLES)),
    ("06/07 kingpins", "M3 x 25", 2),
    ("08 tie rod + steering arms", "M3 x 12", 2),
    ("09 wheel retainers", "M3 x 10 + 16mm cap", 4),
    ("10 splitter", "M3 x 10", len(SPLITTER_HOLES)),
    ("13 diffuser outer flange", "M3 x 12", len(DIFFUSER_OUTER_HOLES)),
    ("15 flap bracket (2 also clamp 13)", "M3 x 16", len(BRACKET_HOLES)),
    ("11 battery hatch", "tool-free: 6 detent clips + rear sleeve", 0),
    ("11b Kamm-tail cover", "tool-free: 2 rear locking tabs + 2 detents", 0),
    ("12 side skirts", "tool-free: 3 locking clips per side", 0),
]
# previous revision (tall cockpit + GT wing), from its hardware list
FASTENERS_PREVIOUS = {"total": 47, "covers_11_12": 14}

# The teardrop revision just before Variant A (open twin-intake nose with
# fins, exposed V-156 tab, open steering bay), same scripts and method.
PRE_VARIANT_A = {"cd_body": 0.244, "cd_nose": 0.280}

# Previous revision measured with the same scripts (tall 92 mm cockpit,
# roof scoop, 122 mm GT wing on swan-neck pylons).
PREVIOUS = {"height": 122.0, "canopy_top": 92.0,
            "cd_body": 0.253, "cd_nose": 0.280,        # windward (shadowed) proxy, same method as now
            "cd_body_all": 0.273,                      # every forward facet, the metric it was signed off with
            "a_front": 13108.0}                        # mm2, whole-car Y-Z silhouette, 0.5 mm grid


PARTS = [
    ("01a_chassis_front.stl", "Chassis front half", "chassis", chassis_front),
    ("01b_chassis_rear.stl", "Chassis rear half", "chassis", chassis_rear),
    ("02_rear_motor_axle_mount.stl", "Rear motor + axle mount", "drive", rear_motor_axle_mount),
    ("03a_pinion_14t_a2212_3mm2.stl", "Pinion 14T A2212 3.2 mm", "gear", pinion_a2212),
    ("03b_pinion_14t_rs2205_m5.stl", "Pinion 14T RS2205 M5", "gear", pinion_rs2205),
    ("04_spur_gear_42t.stl", "Spur gear 42T", "gear", lambda: spur(SPUR_TEETH)),
    ("04b_spur_gear_48t.stl", "Spur gear 48T", "gear", lambda: spur(SPUR_TEETH_HT)),
    ("05a_bushing_608_printable.stl", "608-size PLA bushings x2", "bearing", print_bushings),
    ("05b_rear_axle_shaft.stl", "Rear axle 8 mm hex-end", "bearing", rear_axle),
    ("06_front_steering_knuckle_left.stl", "Steering knuckle L", "steer", lambda: print_knuckle(True)),
    ("07_front_steering_knuckle_right.stl", "Steering knuckle R", "steer", lambda: print_knuckle(False)),
    ("08_steering_tie_rod_and_horn.stl", "Tie rod + servo horn", "steer", print_tie_rod_horn),
    ("09_wheel_rim.stl", "Wheel rim 54 x 22", "wheel", wheel),
    ("10_aero_front_splitter_nose.stl", "Sealed Variant A nose + splitter", "aero", nose_splitter),
    ("11_aero_teardrop_canopy_hatch.stl", "Teardrop battery hatch", "aero", canopy_hatch),
    ("11b_aero_kamm_tail_cover.stl", "Kamm-tail drive-bay cover", "aero", kamm_cover),
    ("12_aero_side_skirts_arches.stl", "Side skirts L + R, snap-fit", "aero", print_pods),
    ("13_aero_rear_diffuser.stl", "Venturi diffuser 13 deg", "aero_dark", rear_diffuser),
    ("14_active_kamm_tail_flap.stl", "Active Kamm-tail flap", "aero", kamm_flap),
    ("15_kamm_flap_servo_bracket.stl", "SG90 flap bracket", "drive", flap_bracket),
    ("16_controller_bottom.stl", "Ergonomic controller shell", "ctrl", controller_bottom),
    ("17_controller_top.stl", "Controller lid + TFT bay", "ctrl_lid", lambda: mk.rotate(controller_top(), "x", 180)),
    ("18_controller_display_bezel.stl", "TFT-window display bezel", "ctrl_bezel", lambda: mk.rotate(display_bezel(), "x", 180)),
]


# --------------------------------------------------------------------------
# Assembly (car frame) for renders
# --------------------------------------------------------------------------
def _pose_y(local, x, y, z, toward_plus_y=True):
    """Map a part whose axis is local +Z onto the car Y axis."""
    m = mk.rotate(local, "x", -90 if toward_plus_y else 90)
    return mk.translate(m, x, y, z)


def hardware_motor():
    mx, mz = motor_center()
    parts = cyl(mx, mz, 13.0, -13.0, -9.5, 48, axis="y")            # stator base
    parts += cyl(mx, mz, 14.0, -9.5, 12.0, 48, axis="y")            # rotating bell
    parts += cyl(mx, mz, 1.6, 12.0, 32.0, 16, axis="y")             # 3.17 shaft
    return parts


def rs2205_shaft_tip_y():
    """Y of the RS2205 M5 shaft tip: bell on the +Y face of the motor plate."""
    return MOTOR_PLATE_Y[1] + RS2205_BODY_H + RS2205_SHAFT_L


def rs2205_nut_trap_y():
    """Y span of the recessed M5 nut trap in 03b (pinion local Z 5.0 .. GEAR_WIDTH + 3.5)."""
    return SPUR_Y0 + 5.0, SPUR_Y0 + GEAR_WIDTH + 3.5


def rs2205_lead_exit_y():
    """Y of the radial phase-lead exit (mid-height of the 3 mm stator base)."""
    return MOTOR_PLATE_Y[1] + 1.5


def hardware_motor_rs2205(cd=CENTER_DIST_HT):
    """RS2205 2300KV (measured): Ø28 x 18 mm base + bell, 13 mm M5 shaft, radial leads.

    Bolted to the +Y face of the motor plate (Y -9), so the bell spans Y -9..+9
    and the shaft tip reaches Y +22, inside the 03b M5 nut trap (Y 20..26.5).
    """
    mx, mz = motor_center(cd)
    y0 = MOTOR_PLATE_Y[1]
    r = RS2205_OD / 2.0
    parts = cyl(mx, mz, r - 0.5, y0, y0 + 3.0, 48, axis="y")                           # stator base
    parts += cyl(mx, mz, r, y0 + 3.0, y0 + RS2205_BODY_H, 48, axis="y")               # bell
    parts += cyl(mx, mz, RS2205_BORE / 2.0, y0 + RS2205_BODY_H, rs2205_shaft_tip_y(), 16, axis="y")   # M5 shaft
    ly = rs2205_lead_exit_y()
    parts += box(mx - 2.5, ly - 1.0, mz - r - 6.0, mx + 2.5, ly + 1.0, mz - r + 0.5)   # radial lead exit (down)
    return parts


def hardware_motor_bands():
    mx, mz = motor_center()
    return cyl(mx, mz, 14.25, -2.0, 4.0, 48, axis="y")


def hardware_dark():
    """3S LiPo (25 mm tall) in the battery bay (render-only stand-in)."""
    x0, x1, hw, zt = BATTERY_BAY
    return box(x0 + 2.0, -hw + 1.0, CH_TOP, x1 - 2.0, hw - 1.0, zt)


def hardware_sg90():
    x0, y0, z0, x1, y1, z1 = SG90_BODY
    parts = box(x0, y0, z0, x1, y1, z1)
    ey = y0 + 15.7 - 2.5
    parts += box(x0 - 4.85, ey, z0, x1 + 4.85, ey + 2.5, z1)          # ear tabs
    return parts


def hardware_blue():
    bx, by = SERVO_SHAFT[0], SERVO_SHAFT[1] - SERVO_SHAFT_OFFSET
    parts = box(bx - 6.0, by - 11.3, CH_Z0, bx + 6.0, by + 11.3, CH_Z0 + 22.5)     # MG90S
    parts += box(bx - 6.0, by - 16.2, CH_TOP + 11.0, bx + 6.0, by + 16.2, CH_TOP + 13.5)
    parts += cyl(SERVO_SHAFT[0], SERVO_SHAFT[1], 5.8, CH_Z0 + 22.5, TIE_ROD_Z - 0.6, 32)
    parts += box(*ESC_BOX)                                                            # 30A ESC 51 x 26 x 9, on edge (+Y corridor)
    parts += box(*UBEC_BOX)                                                           # 5 V UBEC 35 x 16 x 7, on edge (-Y corridor)
    parts += nano_board(NANO_C, CH_TOP + NANO_SEAT_DZ, usb=1)                         # USB-C Nano in its snap cradle
    parts += ra02_breakout(RA02_C, CH_TOP + 6.0, along_x=True)                        # Ra-02 25 x 19 in its snap cradle
    parts += box(*CAM_BOARD)                                                          # ESP32-CAM board
    parts += hcsr04_board()                                                           # HC-SR04 behind the eyes
    parts += hardware_sg90()                                                          # flap servo
    return parts


def ra02_breakout(c, z0, along_x=False):
    """Ai-Thinker Ra-02 breakout PCB (19 x 25 mm, no holes) centred on c, bottom at z0
    (25 mm along Y, or along X with ``along_x``)."""
    pw, ph, pt = RA02_CAR_PCB if along_x else RA02_PCB
    return box(c[0] - pw / 2.0, c[1] - ph / 2.0, z0, c[0] + pw / 2.0, c[1] + ph / 2.0, z0 + pt)


def nano_board(c, z0, usb=1):
    """USB-C Nano clone (45 x 18 x 1.6 PCB, no holes) + its USB-C shroud at the +X (usb=1) / -X end."""
    l, w, t = NANO_PCB
    parts = box(c[0] - l / 2, c[1] - w / 2, z0, c[0] + l / 2, c[1] + w / 2, z0 + t)
    xe = c[0] + usb * l / 2
    xa, xb = sorted((xe - usb * 7.0, xe + usb * NANO_USB_SHROUD))
    parts += box(xa, c[1] - 4.5, z0 + t, xb, c[1] + 4.5, z0 + t + 3.3)
    return parts


def hcsr04_pin_tip(pin_len=8.0):
    """Tip of the HC-SR04 4-pin header left straight (+pin_len along the PCB's
    upward in-plane axis from the top edge), and the inner nose ceiling Z there."""
    pc, d, e1, e2 = eye_frame()
    ph = HCSR04_PCB[1]
    tip = tuple(pc[i] + e1[i] * (-EYE_Y) + e2[i] * (ph / 2.0 + pin_len) + d[i] * (-EYE_PCB_OFFSET) for i in range(3))
    return tip, nose_pt(tip[0], math.pi / 2, NOSE_TH)[1]


def hardware_silver():
    parts = []
    parts += hcsr04_cans()
    px, pz = FLAP_PIVOT
    parts += cyl(px, pz, 0.85, -FLAP_KNUCKLE_Y[1] - 0.6, FLAP_KNUCKLE_Y[1] + 0.6, 12, axis="y")   # hinge pin
    sx, sz = SG90_SHAFT                                                               # servo horn (-X arm) + wire link
    hx, hz = FLAP_HORN
    parts += cyl(sx, sz, 3.0, SG90_BODY[4], SG90_BODY[4] + 1.6, 20, axis="y")
    parts += box(sx - 10.5, SG90_BODY[4] + 1.6, sz - 1.2, sx, SG90_BODY[4] + 3.0, sz + 1.2)
    parts += _rod((sx - 9.5, 1.1, sz), (hx, 1.1, hz), 0.5)
    return parts


def _rod(p0, p1, r):
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    m = cyl(0, 0, r, 0, L, 10)
    # rotate +Z onto direction
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.acos(dz / L))
    m = mk.rotate(m, "y", pitch)
    m = mk.rotate(m, "z", yaw)
    return mk.translate(m, *p0)


def hardware_black(include_switch=True):
    """Matte-black stand-ins: FPC camera head + lens barrel and the
    V-156-1C25 bump switch hidden in the nose."""
    parts = []
    # 24-pin FPC camera head in the windshield cradle + lens barrel
    zl, hh = CAM_LENS_Z, CAM_HEAD / 2.0
    parts += box(CAM_MOUNT_X, -hh, zl - hh, CAM_HEAD_FRONT_X, hh, zl + hh)
    parts += cyl(0.0, zl, CAM_LENS_R, CAM_HEAD_FRONT_X - 0.1, CAM_LENS_FRONT_X - 1.0, 32, axis="x")
    if include_switch:
        parts += switch_v156()
    return parts


def switch_body_v156():
    x0, (y0, y1), z0 = SWITCH_X0, SWITCH_Y, SWITCH_Z0
    return box(x0, y0, z0, x0 + SWITCH_L, y1, z0 + SWITCH_W)


def switch_v156():
    """V-156-1C25 lying flat on its pad inside the nose (hidden): body, hinge
    lever on the outboard face, roller just behind the flex-lip nub."""
    x0, (y0, y1), z0 = SWITCH_X0, SWITCH_Y, SWITCH_Z0
    parts = box(x0, y0, z0, x0 + SWITCH_L, y1, z0 + SWITCH_W)
    parts += box(x0 + 6.0, y0 - 0.8, z0 + 2.5, x0 + SWITCH_L + 9.0, y0, z0 + SWITCH_W - 2.5)
    rx, ry, rz, rr = _switch_roller()
    parts += cyl(rx, ry, rr, rz - 2.6, rz + 2.6, 20)
    return parts


def hcsr04_board():
    """HC-SR04 PCB seated at s = -EYE_PCB_OFFSET behind the sleeves (render stand-in)."""
    L = nose_layout()
    pw, ph, pt = HCSR04_PCB
    return _box_local(-EYE_Y - pw / 2.0, -EYE_Y + pw / 2.0, -ph / 2.0, ph / 2.0, -EYE_PCB_OFFSET - pt, -EYE_PCB_OFFSET, L.eye)


def hcsr04_cans():
    """The two 16 mm transducer cans; their mesh faces sit 0.3 mm behind the flush bezel plane."""
    L = nose_layout()
    can = mk.translate(cyl(0.0, 0.0, 7.95, -EYE_PCB_OFFSET, -0.3, 40), 0.0, 0.0, 0.0)
    pc, d, e1, e2 = L.eye
    m = ((e1[0], e2[0], d[0]), (e1[1], e2[1], d[1]), (e1[2], e2[2], d[2]))
    c = mk.affine(can, m, pc)
    return c + mk.mirror(c, "y")


def hardware_lens():
    """Render-only lens glass + bezel ring (reads as the camera eye)."""
    zl = CAM_LENS_Z
    return cyl(0.0, zl, CAM_LENS_R, CAM_LENS_FRONT_X - 1.0, CAM_LENS_FRONT_X, 32, bore=5.0, axis="x") +         cyl(0.0, zl, 2.6, CAM_LENS_FRONT_X - 0.8, CAM_LENS_FRONT_X - 0.1, 24, axis="x")


def flap_posed(deg=0.0):
    """Flap 14 rotated about its hinge pin: +deg lifts the trailing edge."""
    px, pz = FLAP_PIVOT
    m = mk.translate(kamm_flap(), -px, 0.0, -pz)
    return mk.translate(mk.rotate(m, "y", deg), px, 0.0, pz)


def gear_phases(spur_teeth):
    """Local Z rotations (deg) that put the pinion and spur in mesh in the assembly."""
    a = -MOTOR_ANGLE                     # line of centres in the gears' local frame (local y -> world -z)
    return a + 180.0 / spur_teeth, a + 180.0


def hardware_tyres():
    parts = []
    R = WHEEL_OD / 2.0
    tyre = star_band(circle(0, 0, R + 1.6, 96), circle(0, 0, R - 2.0, 96), 3.3, WHEEL_W - 3.3)
    tyre += star_band(circle(0, 0, R + 0.9, 96), circle(0, 0, R - 2.0, 96), 2.6, WHEEL_W - 2.6)
    for x in (FRONT_AXLE_X, REAR_AXLE_X):
        parts += _pose_y(tyre, x, TRACK_HALF + WHEEL_W / 2, AXLE_Z, toward_plus_y=False)
        parts += _pose_y(tyre, x, -TRACK_HALF - WHEEL_W / 2, AXLE_Z, toward_plus_y=True)
    return parts


def assembly():
    """List of (label, triangles, material-key) in the car frame."""
    out = [("chassis front", chassis_front(), "chassis"), ("chassis rear", chassis_rear(), "chassis"),
           ("rear motor/axle mount", rear_motor_axle_mount(), "drive")]
    mx, mz = motor_center()
    rs, rp = gear_phases(SPUR_TEETH)
    out.append(("pinion", _pose_y(mk.rotate(pinion_a2212(), "z", rp), mx, SPUR_Y0, mz), "pinion"))
    out.append(("spur 42T", _pose_y(mk.rotate(spur(SPUR_TEETH), "z", rs), REAR_AXLE_X, SPUR_Y0, AXLE_Z), "gear"))
    out.append(("bushings", _pose_y(bushing(), REAR_AXLE_X, UPRIGHT_Y + 3.0, AXLE_Z) +
                _pose_y(bushing(), REAR_AXLE_X, -UPRIGHT_Y - 3.0 - BEARING_W, AXLE_Z), "bearing"))
    axle = mk.rotate(rear_axle(), "z", 90)
    out.append(("axle", mk.translate(axle, REAR_AXLE_X, -85.5, AXLE_Z), "axle"))
    wl = []
    for x in (FRONT_AXLE_X, REAR_AXLE_X):
        wl += _pose_y(wheel(), x, TRACK_HALF + WHEEL_W / 2, AXLE_Z, toward_plus_y=False)
        wl += _pose_y(wheel(), x, -TRACK_HALF - WHEEL_W / 2, AXLE_Z, toward_plus_y=True)
    out.append(("wheels", wl, "wheel"))
    out.append(("tyres", hardware_tyres(), "rubber"))
    kl = mk.translate(knuckle_left(), FRONT_AXLE_X, KINGPIN_Y, CH_TOP)
    kr = mk.translate(knuckle_right(), FRONT_AXLE_X, -KINGPIN_Y, CH_TOP)
    out.append(("knuckles", kl + kr, "steer"))
    out.append(("tie rod + horn", tie_rod() + servo_horn(), "steer"))
    out.append(("nose", nose_splitter(), "aero"))
    hatch, rim = port_bezel_split(canopy_hatch(shroud=False))
    out.append(("canopy hatch", hatch, "aero"))
    out.append(("kamm tail cover", kamm_cover(), "aero"))
    out.append(("glass", canopy_glass(), "glass"))
    out.append(("side pods", side_pod_left() + side_pod_right(), "aero"))
    out.append(("diffuser", rear_diffuser(), "aero_dark"))
    out.append(("kamm flap", flap_posed(0.0), "aero"))
    out.append(("flap bracket", flap_bracket(), "drive"))
    out.append(("motor", hardware_motor(), "metal"))
    out.append(("motor band", hardware_motor_bands(), "motor_red"))
    out.append(("battery", hardware_dark(), "battery"))
    out.append(("electronics", hardware_blue(), "pcb"))
    out.append(("sensors", hardware_silver(), "mesh"))
    out.append(("camera", hardware_black(include_switch=False) + camera_shroud() + rim, "black"))
    out.append(("switch", switch_v156(), "black"))
    out.append(("lens", hardware_lens(), "lens"))
    return out


def controller_assembly(stage=2, explode=0.0):
    """Controller in the car-independent frame.  stage 2: 3.5" TFT showing FPV
    video; stage 1: drop-in bezel 18 with a 5461AS.  ``explode`` lifts the lid."""
    z_lid = CTRL_TOP + explode
    out = [("controller bottom", controller_bottom(), "ctrl"),
           ("controller lid", mk.translate(controller_top(), 0, 0, explode), "ctrl_lid")]
    z = z_lid + CTRL_LID_T
    sx, sy = CTRL_STICK
    hw = cyl(sx, sy, 2.2, z - 6.0, z + 9.0, 16) + cyl(sx, sy, 10.0, z + 9.0, z + 13.0, 40) + \
        cyl(sx, sy, 7.5, z + 13.0, z + 16.0, 40)
    px, py = CTRL_POT
    hw += cyl(px, py, 8.0, z + 0.4, z + 13.0, 40) + cyl(px, py, 6.5, z + 13.0, z + 14.0, 40)
    tx, ty = CTRL_TOGGLE
    hw += cyl(tx, ty, 4.2, z, z + 2.2, 24) + _rod((tx, ty, z + 2.0), (tx, ty + 4.5, z + 13.0), 1.4)
    out.append(("controls", hw, "black"))
    out.append(("toggle cap", cyl(tx, ty + 4.6, 2.0, z + 12.0, z + 14.0, 16), "motor_red"))
    cx, cy = TFT_C
    ww, wh = TFT_WINDOW
    if stage == 2:
        out.append(("tft pcb", box(cx - 49.0, cy - 27.5, z_lid - TFT_BOSS_H - 1.6, cx + 49.0, cy + 27.5, z_lid - TFT_BOSS_H), "pcb"))
        out.append(("tft panel", box(cx - 42.5, cy - 27.5, z_lid - TFT_BOSS_H, cx + 42.5, cy + 27.5, z_lid - 1.6), "display"))
        zs = z_lid - 0.4                       # render-only video layer just under the lid window
        x0, x1, y0, y1 = cx - ww / 2 + 0.6, cx + ww / 2 - 0.6, cy - wh / 2 + 0.6, cy + wh / 2 - 0.6
        yh = cy + 4.0
        out.append(("sky", box(x0, yh, zs, x1, y1, zs + 0.05), "sky"))
        out.append(("ground", box(x0, y0, zs, x1, yh, zs + 0.05), "ground"))
        road = mk.prism([(cx - 22.0, y0), (cx + 22.0, y0), (cx + 2.5, yh), (cx - 2.5, yh)], (), zs + 0.12, zs + 0.15)
        out.append(("road", road, "road"))
        hud = box(x0 + 4, yh - 0.3, zs + 0.22, cx - 8, yh + 0.3, zs + 0.25) + box(cx + 8, yh - 0.3, zs + 0.22, x1 - 4, yh + 0.3, zs + 0.25)
        hud += box(cx - 4, cy + 3.7, zs + 0.22, cx + 4, cy + 4.3, zs + 0.25) + box(cx - 0.3, cy, zs + 0.22, cx + 0.3, cy + 8, zs + 0.25)
        hud += box(x0 + 3, y1 - 6, zs + 0.22, x0 + 21, y1 - 3, zs + 0.25)              # battery bar
        for k in range(5):                                                         # speed tape
            hud += box(x1 - 7, y0 + 8 + 6 * k, zs + 0.22, x1 - 3, y0 + 9.5 + 6 * k, zs + 0.25)
        hud += box(x0 + 3, y0 + 3, zs + 0.22, x0 + 15, y0 + 5, zs + 0.25)            # RSSI
        out.append(("hud", hud, "hud"))
    else:
        out.append(("bezel", mk.translate(display_bezel(), 0, 0, explode), "ctrl_bezel"))
        zd = z_lid - 1.2
        out.append(("5461AS", box(cx - 25.2, cy - 9.5, zd - 7.0, cx + 25.2, cy + 9.5, zd), "display"))
        segs = []
        for d in range(4):
            x0 = cx - 21.0 + d * 11.0
            y0 = cy - 6.5
            for yy in (y0, y0 + 6.0, y0 + 12.0):
                segs += box(x0 + 1.2, yy, zd, x0 + 6.0, yy + 1.0, zd + 0.3)
            for xx in (x0 + 0.4, x0 + 6.0):
                segs += box(xx, y0 + 1.0, zd, xx + 1.0, y0 + 6.0, zd + 0.3)
                segs += box(xx, y0 + 7.0, zd, xx + 1.0, y0 + 12.0, zd + 0.3)
        out.append(("digits", segs, "led"))
    # SMA antenna through the top-edge notch, USB-C / power-bank lead through its slot
    ax, _aw, _az = CTRL_SMA
    ux, _uw, _uz = CTRL_USB
    yt = _top_edge_y(ax)
    ant = cyl(ax, 22.0, 3.2, yt - 6.0, yt + 6.0, 24, axis="y") + cyl(ax, yt + 6.0, 4.0, 18.0, 96.0, 32)
    out.append(("antenna", ant, "black"))
    out.append(("usb lead", cyl(ux, 13.0, 2.4, _top_edge_y(ux) - 8.0, _top_edge_y(ux) + 22.0, 20, axis="y"), "black"))
    pcb = nano_board(CTRL_NANO, CTRL_FLOOR + 5.0, usb=-1)
    pcb += ra02_breakout(CTRL_RA02, CTRL_FLOOR + 5.0)                       # Ra-02 19 x 25 breakout
    pcb += box(sx - CTRL_STICK_PCB[0] / 2, sy - CTRL_STICK_PCB[1] / 2, z_lid - 6.6, sx + CTRL_STICK_PCB[0] / 2,
               sy + CTRL_STICK_PCB[1] / 2, z_lid - 5.0)
    out.append(("pcbs", pcb, "pcb"))
    return out
