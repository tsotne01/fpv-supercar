#!/usr/bin/env python3
"""Generate every printable fpv-supercar part as a binary STL and verify it.

    python cad/generate_stl.py            # writes cad/stl/*.stl

Pure Python (standard library only).  Each part is built by ``parts.py``,
rotated into its print orientation, dropped onto the bed corner, written, then
read back from disk and checked:

  * triangle count > 0, every coordinate finite (no NaN / Inf)
  * positive enclosed volume, no degenerate facets, closed (watertight) shells
  * fits the Elegoo Neptune 4 safe envelope: X <= 200, Y <= 200, Z <= 240 mm

Then it runs the engineering checks (all hard failures):

  * gear layout: M1.0 centre distances, spur ground clearance, pinion/spur
    interpenetration through a full pinion pitch, motor slot / plate webs
  * controller: every module footprint stays inside the case wall
  * aerodynamic + ground-effect DoD (``aero_checks``): drag-shape proxy, roof
    and overall height, silhouette frontal area vs the previous tall-cockpit
    revision, nose height / slope / taper, Venturi tunnel areas (measured on
    the keel meshes), diffuser angle, ground clearance; Kamm flap travel
  * packaging (``packaging_checks``): roof clearance over every internal
    component, LiPo / electronics envelopes, FPV camera view cone + sight line
  * modularity (``modularity_checks``): battery lift-out (nothing over the
    18650 / LiPo footprints), snap-fit and tongue clearances, barb
    engagement, beam strain, bolt count
  * retention (``retention_checks``): Nano / Ra-02 snap cradles in 01a and 16
    (pocket fit, M3 grid, flexed clip beams, case wall, bosses, USB-C run, TFT
    header), 18650 saddle fit, Velcro slots, lap joint, ESC / UBEC U-cradles
    (channel, pack, rail, clip beams, floor vents, lead ends), printability
  * built-in wire management (``wire_clip_checks``, part of retention): the
    zip-tie arches, cable combs and snap C-clips on 01a / 01b / 16 vs the
    cradles, saddle, ribs, M3 / PAD / SPLITTER holes, Velcro slots, vents, the
    02 mount, the spinning 42T / 48T spur, pinion and motor bells (3D), the
    +/-21 deg steering sweep, tie rod + horn, flexed hatch beams, battery
    lift-out, roof, ESP32-CAM deck, case wall, M3 bosses, TFT header, KY-023
    and pot; walls >= 1.2 mm, strap tunnels >= 3.2 mm, 0 islands

The script exits non-zero if any check fails.
"""
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import meshkit as mk  # noqa: E402
import parts as P     # noqa: E402

OUT_DIR = os.path.join(HERE, "stl")


# --------------------------------------------------------------------------
# Drivetrain / layout checks (hard failures)
# --------------------------------------------------------------------------
def _gear_poly(teeth, rot, cx=0.0, cy=0.0):
    c, s = math.cos(rot), math.sin(rot)
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in P.gear_profile(teeth)]


def _polys_overlap(a, b, ca, ra, cb, rb):
    """True if two gear outlines interpenetrate (vertex containment or edge crossing).
    Only vertices / edges inside the other gear's tip circle are tested."""
    near_a = [p for p in a if math.hypot(p[0] - cb[0], p[1] - cb[1]) <= rb + 0.01]
    near_b = [p for p in b if math.hypot(p[0] - ca[0], p[1] - ca[1]) <= ra + 0.01]
    if any(mk.point_in_polygon(x, y, b) for x, y in near_a):
        return True
    if any(mk.point_in_polygon(x, y, a) for x, y in near_b):
        return True
    ea = [(a[i], a[(i + 1) % len(a)]) for i in range(len(a)) if a[i] in near_a]
    eb = [(b[i], b[(i + 1) % len(b)]) for i in range(len(b)) if b[i] in near_b]
    return any(mk._segments_cross(p, q, r, s) for p, q in ea for r, s in eb)


def gear_mesh_clearance(spur_teeth, cd, phases=12):
    """Rotate a meshed pinion/spur pair through one pinion pitch; return the
    number of interpenetrating phases (0 = clean mesh) and the radial tip gap."""
    zp, zs = P.PINION_TEETH, spur_teeth
    alpha = math.radians(P.MOTOR_ANGLE)
    rs_tip, rp_tip = P.MODULE * (zs + 2) / 2.0, P.MODULE * (zp + 2) / 2.0
    pc = (cd * math.cos(alpha), cd * math.sin(alpha))
    bad = 0
    for k in range(phases):
        d = (2 * math.pi / zp) * k / phases            # pinion turns d, spur turns -d * zp / zs
        spur = _gear_poly(zs, alpha + math.pi / zs - d * zp / zs)
        pin = _gear_poly(zp, alpha + math.pi + d, *pc)
        if _polys_overlap(spur, pin, (0.0, 0.0), rs_tip, pc, rp_tip):
            bad += 1
    root_s = P.MODULE * zs / 2.0 - 1.25 * P.MODULE
    root_p = P.MODULE * zp / 2.0 - 1.25 * P.MODULE
    tip_gap = min(cd - rp_tip - root_s, cd - rs_tip - root_p)
    return bad, tip_gap


def design_checks():
    """Engineering checks on the parametric layout.  Returns (messages, failures)."""
    msgs, fails = [], []

    def req(ok, text):
        (msgs if ok else fails).append(("PASS  " if ok else "FAIL  ") + text)

    cd = P.MODULE * (P.PINION_TEETH + P.SPUR_TEETH) / 2.0
    cd_ht = P.MODULE * (P.PINION_TEETH + P.SPUR_TEETH_HT) / 2.0
    req(abs(P.CENTER_DIST - cd) < 1e-9 and abs(P.CENTER_DIST - 28.0) < 1e-9,
        "M%.1f 14T/42T centre distance = MODULE*(14+42)/2 = %.1f mm (3:1)" % (P.MODULE, P.CENTER_DIST))
    req(abs(P.CENTER_DIST_HT - cd_ht) < 1e-9 and abs(P.CENTER_DIST_HT - 31.0) < 1e-9,
        "M%.1f 14T/48T centre distance = %.1f mm (%.2f:1)" % (P.MODULE, P.CENTER_DIST_HT, P.SPUR_TEETH_HT / P.PINION_TEETH))
    req(P.BEARING_OD == 22.0 and P.AXLE_D == 8.0 and P.BEARING_W == 7.0, "bearing pockets take a 608zz (22 x 8 x 7)")
    req(P.AXLE_HEX_AF / math.cos(math.radians(30)) < P.AXLE_D, "axle hex corners pass an 8 mm bore")

    # ground clearance: hard limit, analytic tip radius AND the posed spur mesh
    for teeth, need in ((P.SPUR_TEETH, 5.0), (P.SPUR_TEETH_HT, P.MIN_GROUND_CLEARANCE)):
        tip_r = P.MODULE * (teeth + 2) / 2.0
        clear = P.AXLE_Z - tip_r
        posed = P._pose_y(P.spur(teeth), P.REAR_AXLE_X, P.SPUR_Y0, P.AXLE_Z)
        zmin = mk.bbox(posed)[0][2]
        req(clear >= need - 1e-9 and clear >= P.MIN_GROUND_CLEARANCE - 1e-9 and zmin >= P.MIN_GROUND_CLEARANCE - 1e-6,
            "ground clearance %dT spur: AXLE_Z %.1f - tip r %.1f = %.1f mm (mesh low point Z %.2f), need >= %.1f"
            % (teeth, P.AXLE_Z, tip_r, clear, zmin, need))

    # gear pairs mesh without interpenetration at the slot ends
    for teeth, c in ((P.SPUR_TEETH, P.CENTER_DIST), (P.SPUR_TEETH_HT, P.CENTER_DIST_HT)):
        bad, gap = gear_mesh_clearance(teeth, c)
        req(bad == 0 and gap > 0, "14T/%dT at %.1f mm: %d/12 overlapping phases, tip-to-root gap %.2f mm"
            % (teeth, c, bad, gap))

    # motor slot spans exactly 28..31 mm and every motor hole stays inside the plate
    c0, c1 = P.motor_center(P.CENTER_DIST), P.motor_center(P.CENTER_DIST_HT)
    span = math.hypot(c1[0] - c0[0], c1[1] - c0[1])
    outline = P.MOTOR_PLATE_OUTLINE()
    holes = P.motor_plate_holes()
    inside = all(mk.point_in_polygon(x, y, outline) for h in holes for x, y in h)
    min_web = min(_dist_to_ring(p, outline) for h in holes for p in h)
    req(abs(span - (P.CENTER_DIST_HT - P.CENTER_DIST)) < 1e-6 and inside and min_web >= 1.5,
        "motor slot %.1f..%.1f mm (travel %.1f mm), all slots inside the plate, min edge web %.1f mm"
        % (P.CENTER_DIST, P.CENTER_DIST_HT, span, min_web))
    # motor bell (r 14 mm, Y -9.5..12) vs axle, spur plane, motor foot and gussets
    bell_r, bell_y = 14.0, (P.MOTOR_PLATE_Y[1], 12.0)
    axle_gap = P.CENTER_DIST - bell_r - P.AXLE_D / 2.0
    spur_gap = P.SPUR_Y0 - bell_y[1]
    foot_gap = min(c0[1], c1[1]) - bell_r - (P.CH_TOP + 4.0)
    gusset_y = P.MOTOR_PLATE_Y[0] + 0.5                     # gussets brace the -Y face of the plate
    req(axle_gap > 2.0 and spur_gap > 2.0 and foot_gap > 2.0 and gusset_y < bell_y[0],
        "motor bell clears axle %.1f mm, spur plane %.1f mm, motor foot %.1f mm; gussets on the far side (Y <= %.1f)"
        % (axle_gap, spur_gap, foot_gap, gusset_y))
    # 02 motor-foot bolts must keep >= 4.0 mm radial wrench margin to every gusset
    g_min_clear = min(abs(px - gx) - 2.0 - 2.75 for px, _py in P.PAD_HOLES[4:] for gx, _gh in P.GUSSETS)
    req(g_min_clear >= 4.0, "02 motor-foot bolts clear gussets by >= 4.0 mm (measured %.1f mm)" % g_min_clear)
    # RS2205 (measured 18 mm body + 13 mm M5 shaft) on the +Y face of the motor plate
    tip, (trap0, trap1) = P.rs2205_shaft_tip_y(), P.rs2205_nut_trap_y()
    rs_top = P.MOTOR_PLATE_Y[1] + P.RS2205_BODY_H
    lead = P.rs2205_lead_exit_y()
    req(trap0 < tip <= trap1 and P.SPUR_Y0 - rs_top >= 2.0 and lead > P.MOTOR_PLATE_Y[1] > P.MOTOR_PLATE_Y[0],
        "RS2205 shaft tip Y %.1f in 03b M5 nut trap Y %.1f..%.1f (%.1f mm into it); bell top Y %.1f clears spur plane "
        "%.1f mm; radial leads at Y %.1f exit in front of the plate (Y %.0f..%.0f)"
        % (tip, trap0, trap1, tip - trap0, rs_top, P.SPUR_Y0 - rs_top, lead, P.MOTOR_PLATE_Y[0], P.MOTOR_PLATE_Y[1]))
    # measured ESC / UBEC on edge in the deck corridors: 18650 pack, rails, 02 pads, roof, 11 side-clip beams
    pack = P.PACK_18650
    mount = P.rear_motor_axle_mount()
    clip_beams = []
    for c in P.canopy_clips():
        (cx0, cy0, _z0), (cx1, _y1, _z1) = mk.bbox(c)
        if cx0 > P.CANOPY_SPLIT_X - 20.0:                        # side clips of 11 / 11b near the corridors
            clip_beams.append((cx0, cx1, cy0))
    for name, b in (("ESC", P.ESC_BOX), ("UBEC", P.UBEC_BOX)):
        yin, yout = min(abs(b[1]), abs(b[4])), max(abs(b[1]), abs(b[4]))
        g_pack = yin - pack[4]
        g_rail = P.RAIL_Y0 - yout
        ylo, yhi = min(b[1], b[4]), max(b[1], b[4])
        g_pad = b[0] - max(p[0] for t in mount for p in t if ylo - 1.0 <= p[1] <= yhi + 1.0)   # 02 pad / tower front
        roof = min(P.canopy_inner_z(x, y) for x in P.stations(b[0], b[3], 1.0) for y in P.stations(b[1], b[4], 1.0)) - b[5]
        g_clip = min([(cy0 - 1.0) - yout for cx0, cx1, cy0 in clip_beams if cx0 - 0.5 < b[3] and b[0] < cx1 + 0.5] or [99.0])
        req(g_pack >= 1.5 and g_rail >= 1.5 and g_pad >= 2.0 and roof >= 5.0 and g_clip >= 0.2,
            "%s %.0f x %.0f x %.0f on edge X %.1f..%.1f, |Y| %.1f..%.1f: 18650 +%.1f, rail +%.1f, 02 pad +%.1f, "
            "roof +%.1f, 11 clip beam (1 mm flex) %s"
            % (name, b[3] - b[0], b[5] - b[2], yout - yin, b[0], b[3], yin, yout, g_pack, g_rail, g_pad, roof,
               ("+%.1f" % g_clip) if g_clip < 90 else "n/a (no clip in X span)"))
    # Kamm flap 4-bar linkage transmission check across 0..FLAP_MAX_DEG (no over-centre jam!)
    px, pz = P.FLAP_PIVOT
    hx0, hz0 = P.FLAP_HORN
    sx, sz = P.SG90_SHAFT
    r_sg = 9.5
    p0 = (hx0, hz0)
    rod_len = math.hypot(p0[0] - (sx - r_sg), p0[1] - sz)
    min_trans = 180.0
    flap_ok = True
    for deg in range(0, int(P.FLAP_MAX_DEG) + 1):
        a = math.radians(deg)
        dx, dz = hx0 - px, hz0 - pz
        hx = px + dx * math.cos(a) + dz * math.sin(a)
        hz = pz - dx * math.sin(a) + dz * math.cos(a)
        dist = math.hypot(hx - sx, hz - sz)
        if not (abs(r_sg - rod_len) + 1.0 <= dist <= r_sg + rod_len - 0.5):
            flap_ok = False
            break
        cos_mu = (r_sg ** 2 + rod_len ** 2 - dist ** 2) / (2.0 * r_sg * rod_len)
        mu = math.degrees(math.acos(max(-1.0, min(1.0, cos_mu))))
        min_trans = min(min_trans, mu, 180.0 - mu)
    req(flap_ok and min_trans >= 45.0,
        "Kamm flap 4-bar linkage 0..%.0f deg: valid stroke, min transmission angle %.1f deg (>= 45 deg)"
        % (P.FLAP_MAX_DEG, min_trans))
    # spur passes through the chassis gear well
    tip_ht = P.MODULE * (P.SPUR_TEETH_HT + 2) / 2.0
    gx0, gy0, gx1, gy1 = P.GEAR_SLOT
    req(gx0 < P.REAR_AXLE_X - tip_ht - 1.0 and gx1 > P.REAR_AXLE_X + tip_ht + 1.0 and gy0 < P.SPUR_Y0 - 1.0
        and gy1 > P.SPUR_Y0 + P.GEAR_WIDTH + 1.0, "48T spur clears the chassis gear well (X %.0f..%.0f)" % (gx0, gx1))
    # controller: every module footprint sits inside the wall (SDF <= -wall - 0.5 mm)
    inner = -(P.CTRL_WALL + 0.5)
    sx, sy = P.CTRL_STICK
    pw, ph = P.CTRL_STICK_PCB
    cx, cy = P.TFT_C
    bw, bh = P.TFT_BAY
    probes = {"KY-023 PCB": [(sx + a * pw / 2, sy + b * ph / 2) for a in (-1, 1) for b in (-1, 1)],
              "pot body": [(P.CTRL_POT[0] + 8.5 * math.cos(k), P.CTRL_POT[1] + 8.5 * math.sin(k)) for k in range(0, 7)],
              "toggle": [(P.CTRL_TOGGLE[0] + 6.0 * math.cos(k), P.CTRL_TOGGLE[1] + 6.0 * math.sin(k)) for k in range(0, 7)],
              "TFT bay rim": [(cx + a * (bw / 2 + 1.2), cy + b * (bh / 2 + 1.2)) for a in (-1, 1) for b in (-1, 1)],
              "Nano cradle": _corners(mk.bbox(P.pcb_cradle(P.pcb_cradle_spec("ctrl_nano")))),
              "Ra-02 cradle": _corners(mk.bbox(P.pcb_cradle(P.pcb_cradle_spec("ctrl_ra02"))))}
    worst = {k: max(P.ctrl_sdf(x, y) for x, y in v) for k, v in probes.items()}
    rim_vs_stick = (sx + pw / 2 < cx - bw / 2 - 1.2) or (sy + ph / 2 < cy - bh / 2 - 1.2)
    (mn, mx) = mk.bbox(P.controller_bottom())
    size = (mx[0] - mn[0], mx[1] - mn[1])
    req(all(v <= inner for v in worst.values()) and rim_vs_stick and size[0] <= 190.0 and size[1] <= 126.0,
        "controller %.0f x %.0f mm; module clearance to the wall: %s"
        % (size[0], size[1], ", ".join("%s %.1f" % (k, -v - P.CTRL_WALL) for k, v in worst.items())))
    msgs.append("INFO  Ackermann: kingpins +/-%.0f mm, wheelbase %.0f mm -> steering-arm angle %.1f deg"
                % (P.KINGPIN_Y, P.FRONT_AXLE_X - P.REAR_AXLE_X, P.ACKERMANN_DEG))
    return msgs, fails


def _corners(bb):
    (x0, y0, _z0), (x1, y1, _z1) = bb
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _dist_to_ring(p, ring):
    best = float("inf")
    for i in range(len(ring)):
        (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % len(ring)]
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((p[0] - x0) * dx + (p[1] - y0) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(p[0] - x0 - t * dx, p[1] - y0 - t * dy))
    return best


# --------------------------------------------------------------------------
# Aerodynamic DoD metrics (hard failures)
# --------------------------------------------------------------------------
def _facets(tris):
    for a, b, c in tris:
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        ln = math.sqrt(nx * nx + ny * ny + nz * nz)
        if ln > 0:
            yield ln / 2.0, nx / ln, ny / ln, nz / ln, a, b, c


def zbuffer_x(tris, cell=0.5):
    """Front-most X of the mesh at every Y-Z cell centre (looking down -X)."""
    us = [p[1] for t in tris for p in t]
    vs = [p[2] for t in tris for p in t]
    u0, v0 = min(us) - cell, min(vs) - cell
    nu = int((max(us) - u0) / cell) + 2
    nv = int((max(vs) - v0) / cell) + 2
    buf = [-1e9] * (nu * nv)
    for t in tris:
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = t
        det = (y1 - y0) * (z2 - z0) - (y2 - y0) * (z1 - z0)
        if abs(det) < 1e-9:
            continue
        b = ((x1 - x0) * (z2 - z0) - (x2 - x0) * (z1 - z0)) / det        # X = x0 + b (y - y0) + c (z - z0)
        c = ((y1 - y0) * (x2 - x0) - (y2 - y0) * (x1 - x0)) / det
        pts = [((y - u0) / cell, (z - v0) / cell) for _x, y, z in t]
        j0 = max(0, int(math.ceil(min(p[1] for p in pts) - 0.5)))
        j1 = min(nv - 1, int(math.floor(max(p[1] for p in pts) - 0.5)))
        edges = ((pts[0], pts[1]), (pts[1], pts[2]), (pts[2], pts[0]))
        for j in range(j0, j1 + 1):
            v = j + 0.5
            xs = [pa + (v - qa) * (pb - pa) / (qb - qa) for (pa, qa), (pb, qb) in edges if (qa - v) * (qb - v) <= 0 and qa != qb]
            if len(xs) < 2:
                continue
            i0 = max(0, int(math.ceil(min(xs) - 0.5)))
            i1 = min(nu - 1, int(math.floor(max(xs) - 0.5)))
            zc = v0 + v * cell
            row = j * nu
            for i in range(i0, i1 + 1):
                d = x0 + b * (u0 + (i + 0.5) * cell - y0) + c * (zc - z0)
                if d > buf[row + i]:
                    buf[row + i] = d
    return u0, v0, nu, nv, cell, buf


def cd_proxy_windward(tris):
    """Modified-Newtonian proxy with Newtonian shadowing: only the windward
    facet area that the oncoming flow actually reaches counts (facets hidden
    behind other surfaces - shut-line end caps, internal clips, brackets - are
    in the shadow, Cp = 0).  Each facet is sampled at 4 points against a
    Y-Z z-buffer of the whole mesh."""
    u0, v0, nu, nv, cell, buf = zbuffer_x(tris)
    num = den = 0.0
    for area, nx, ny, nz, a, b, c in _facets(tris):
        if nx <= 1e-6:
            continue
        cx, cy, cz = [(a[k] + b[k] + c[k]) / 3.0 for k in range(3)]
        vis = 0
        for px, py, pz in ((cx, cy, cz), ((cx + a[0]) / 2, (cy + a[1]) / 2, (cz + a[2]) / 2),
                           ((cx + b[0]) / 2, (cy + b[1]) / 2, (cz + b[2]) / 2), ((cx + c[0]) / 2, (cy + c[1]) / 2, (cz + c[2]) / 2)):
            i = int((py - u0) / cell)
            j = int((pz - v0) / cell)
            yc, zc = u0 + (i + 0.5) * cell, v0 + (j + 0.5) * cell
            xp = px - (ny * (yc - py) + nz * (zc - pz)) / nx               # facet plane at the cell centre
            if xp >= buf[j * nu + i] - 0.05:
                vis += 1
        f = vis / 4.0
        num += area * f * nx ** 3
        den += area * f * nx
    return num / den, den


def cd_proxy(tris):
    """Modified-Newtonian frontal pressure proxy over every forward-facing
    facet: sum(A nx^3) / sum(A nx).  A flat wall facing +X scores 1.0."""
    num = den = 0.0
    for area, nx, _ny, _nz, _a, _b, _c in _facets(tris):
        if nx > 0:
            num += area * nx ** 3
            den += area * nx
    return num / den, den


def section_extent(tris, x):
    """(ymin, ymax, zmin, zmax) of the mesh cut by the plane X = x."""
    ys, zs = [], []
    for tri in tris:
        for i in range(3):
            p, q = tri[i], tri[(i + 1) % 3]
            if (p[0] - x) * (q[0] - x) < 0 or p[0] == x:
                t = 0.0 if p[0] == q[0] else (x - p[0]) / (q[0] - p[0])
                ys.append(p[1] + t * (q[1] - p[1]))
                zs.append(p[2] + t * (q[2] - p[2]))
    if not ys:
        return None
    return min(ys), max(ys), min(zs), max(zs)


UPPER_HOOD_NZ = math.cos(math.radians(45.0))


def hood_slope(tris):
    """Area-weighted pitch angle atan(nx/nz) of the upper hood: forward-facing
    facets within 45 deg of horizontal (the flanks below that are sides)."""
    s = a_sum = 0.0
    for area, nx, _ny, nz, _a, _b, _c in _facets(tris):
        if nx > 0 and nz >= UPPER_HOOD_NZ:
            s += area * math.degrees(math.atan2(nx, nz))
            a_sum += area
    return s / a_sum


def centreline_slope(tris, x0, x1):
    """Mean local slope (deg) of the nose top line, 1 mm steps."""
    xs = P.stations(x0, x1, 1.0)
    z = [section_extent(tris, x)[3] for x in xs]
    return sum(math.degrees(math.atan2(z[i] - z[i + 1], xs[i + 1] - xs[i])) for i in range(len(z) - 1)) / (len(z) - 1)


def diffuser_angle(tris):
    """Area-weighted kick-up angle of the down- and rearward-facing ramp underside."""
    s = a_sum = 0.0
    for area, nx, _ny, nz, _a, _b, _c in _facets(tris):
        if nz < -0.2 and nx < -0.02:
            s += area * math.degrees(math.atan2(-nx, -nz))
            a_sum += area
    return s / a_sum


def silhouette_area(tris, cell=0.5, axes=(1, 2)):
    """Projected (shadow) area in mm^2 of a mesh on the plane of ``axes``
    (default Y-Z = frontal area), scan-converted on a ``cell`` mm grid."""
    ia, ib = axes
    us = [p[ia] for t in tris for p in t]
    vs = [p[ib] for t in tris for p in t]
    u0, v0 = min(us) - cell, min(vs) - cell
    nu = int((max(us) - u0) / cell) + 2
    nv = int((max(vs) - v0) / cell) + 2
    grid = bytearray(nu * nv)
    for t in tris:
        pts = [((p[ia] - u0) / cell, (p[ib] - v0) / cell) for p in t]
        (a0, b0), (a1, b1), (a2, b2) = pts
        if abs((a1 - a0) * (b2 - b0) - (a2 - a0) * (b1 - b0)) < 1e-9:
            continue
        j0 = max(0, int(math.ceil(min(b0, b1, b2) - 0.5)))
        j1 = min(nv - 1, int(math.floor(max(b0, b1, b2) - 0.5)))
        edges = ((pts[0], pts[1]), (pts[1], pts[2]), (pts[2], pts[0]))
        for j in range(j0, j1 + 1):
            v = j + 0.5
            xs = []
            for (pa, qa), (pb, qb) in edges:
                if (qa - v) * (qb - v) <= 0 and qa != qb:
                    xs.append(pa + (v - qa) * (pb - pa) / (qb - qa))
            if len(xs) < 2:
                continue
            i0 = max(0, int(math.ceil(min(xs) - 0.5)))
            i1 = min(nu - 1, int(math.floor(max(xs) - 0.5)))
            if i1 >= i0:
                grid[j * nu + i0: j * nu + i1 + 1] = b"\x01" * (i1 - i0 + 1)
    return grid.count(1) * cell * cell


def _crossings(tris, x):
    """Points where mesh edges cross the plane X = x, as (y, z)."""
    out = []
    for tri in tris:
        for i in range(3):
            p, q = tri[i], tri[(i + 1) % 3]
            if (p[0] - x) * (q[0] - x) < 0:
                t = (x - p[0]) / (q[0] - p[0])
                out.append((p[1] + t * (q[1] - p[1]), p[2] + t * (q[2] - p[2])))
    return out


def _ray_z(tris, x, y):
    """Z of every intersection of the vertical line (x, y) with the mesh."""
    out = []
    for (ax, ay, az), (bx, by, bz), (cx, cy, cz) in tris:
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        l1 = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / d
        l2 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
        l3 = 1.0 - l1 - l2
        if min(l1, l2, l3) >= -1e-9:
            out.append(l1 * az + l2 * bz + l3 * cz)
    return out


def tunnel_measure(keels, diffuser, x):
    """Measured +Y Venturi tunnel at station x: (open width, roof Z, open area).
    The width is the free span between keel / strake walls round each channel
    probe; ahead of the diffuser the roof is the deck underside (Z 7), in the
    diffuser it is the ramp underside found by a vertical ray."""
    if x >= P.DIFFUSER_X[0]:
        mesh, probes = keels + diffuser, (37.0,)
    else:
        mesh, probes = diffuser, (32.0, 44.5)
    # only side-wall diagonals (cap-face edges at Z 4 / 7 would cross inside the solid)
    ys = sorted(y for y, z in _crossings(mesh, x) if P.KEEL_Z + 0.02 < z < P.CH_Z0 - 0.02 and y > 0)
    width, roof = 0.0, []
    for py in probes:
        lo, hi = max(y for y in ys if y < py), min(y for y in ys if y > py)
        width += hi - lo
        hits = [z for z in _ray_z(mesh, x, py) if z > P.KEEL_Z + 0.5]
        roof.append(min(hits) if hits else P.CH_Z0)
    rz = sum(roof) / len(roof)
    return width, rz, width * rz


def _assembly_dict():
    return {label: (tris, mat) for label, tris, mat in P.assembly()}


def aero_checks(max_dims, asm=None):
    """Measure the assembled exterior aero meshes; return (rows, failures, info)."""
    asm = asm or _assembly_dict()
    nose, can = P.nose_splitter(), P.canopy()
    pod_l, pod_r = P.side_pod_left(), P.side_pod_right()
    body = nose + can + pod_l + pod_r
    cd_body, a_body = cd_proxy_windward(body)
    cd_nose, a_nose = cd_proxy_windward(nose)
    cd_can, _ = cd_proxy_windward(can)
    cd_raw, _ = cd_proxy(body)
    nb = P.nose_body()
    tip = section_extent(nb, 174.0)
    tip_top = max(p[2] for t in nb for p in t if p[0] >= 172.0)
    slope = hood_slope(nb)
    w168 = section_extent(nb, 168.0)
    w_max = max(section_extent(nb, x)[1] for x in P.stations(P.NOSE_X0 + 0.01, P.NOSE_X1 - 0.01, 1.0))
    taper = w168[1] / w_max
    diffuser = P.rear_diffuser()
    diff = diffuser_angle(diffuser)
    canopy_top = mk.bbox(can)[1][2]
    car = [t for label, (tris, _m) in asm.items() if label != "glass" for t in tris]
    (cmn, cmx) = mk.bbox(car)
    height = cmx[2]
    a_front = silhouette_area(car)
    a_prev = P.PREVIOUS["a_front"]
    red = 100.0 * (1.0 - a_front / a_prev)
    # Venturi tunnels measured on the keel + diffuser meshes
    keels = P.keels_front() + P.keels_rear()
    t_in = tunnel_measure(keels, diffuser, P.TUNNEL_X[0] - 1.0)
    t_th = tunnel_measure(keels, diffuser, P.TUNNEL_THROAT_X - 1.0)      # between 2 mm wall stations
    t_en = tunnel_measure(keels, diffuser, -124.0)
    t_ex = tunnel_measure(keels, diffuser, P.DIFFUSER_X[1] + 4.0)
    low_body = min(mk.bbox(m)[0][2] for m in (P.chassis_front(), P.chassis_rear(), diffuser, pod_l, nose))
    clear = [P.AXLE_Z - P.MODULE * (z + 2) / 2.0 for z in (P.SPUR_TEETH, P.SPUR_TEETH_HT)]
    bx, by, bz = max_dims
    rows = [
        ("Cd_proxy body, windward (nose+canopy+pods)", "%.3f (was %.3f / %.3f)" % (cd_body, P.PREVIOUS["cd_body"], P.PRE_VARIANT_A["cd_body"]),
         "<= 0.270", cd_body <= 0.270 and cd_body < P.PREVIOUS["cd_body"]),
        ("Cd_proxy nose + splitter, windward", "%.3f (was %.3f / %.3f)" % (cd_nose, P.PREVIOUS["cd_nose"], P.PRE_VARIANT_A["cd_nose"]),
         "<= 0.295", cd_nose <= 0.295),
        ("  (canopy 11+11b alone, windward, info)", "%.3f" % cd_can, "-", None),
        ("  (body, every facet incl. hidden, info)", "%.3f (was %.3f)" % (cd_raw, P.PREVIOUS["cd_body_all"]), "-", None),
        ("Canopy roof max Z (unmanned teardrop)", "%.1f mm (was %.0f)" % (canopy_top, P.PREVIOUS["canopy_top"]), "<= 62.0", canopy_top <= 62.0 + 1e-6),
        ("Overall car height", "%.1f mm (was %.0f)" % (height, P.PREVIOUS["height"]), "<= 68 (DoD 70)", height <= 68.0),
        ("Frontal area A_front (silhouette)", "%.0f mm2 (was %.0f)" % (a_front, a_prev), "-", None),
        ("A_front reduction vs tall cockpit + wing", "%.1f %%" % red, ">= 30 %", red >= 30.0),
        ("Nose Z top at X = 174", "%.1f mm" % tip[3], "<= 16.0", tip[3] <= 16.0),
        ("Nose tip Z top, X >= 172 (no splitter)", "%.1f mm" % tip_top, "<= 20.0", tip_top <= 20.0),
        ("Upper hood mean slope (area-wtd, nz>=.71)", "%.1f deg" % slope, "<= 24.0", slope <= 24.0),
        ("Nose half-width X=168 / max", "%.1f / %.1f = %.0f %%" % (w168[1], w_max, 100 * taper), "<= 75 %", taper <= 0.75),
        ("Venturi tunnel width inlet/throat/entry", "%.1f / %.1f / %.1f mm" % (t_in[0], t_th[0], t_en[0]),
         "throat narrowest", t_th[0] < min(t_in[0], t_en[0])),
        ("Tunnel area inlet : throat (roof Z 7)", "%.0f : %.0f mm2 = %.2f" % (t_in[2], t_th[2], t_in[2] / t_th[2]), ">= 1.40", t_in[2] / t_th[2] >= 1.40),
        ("Diffuser exit : throat area", "%.0f : %.0f mm2 = %.2f (roof Z %.1f)" % (t_ex[2], t_th[2], t_ex[2] / t_th[2], t_ex[1]),
         ">= 2.50", t_ex[2] / t_th[2] >= 2.50),
        ("Diffuser Venturi ramp angle", "%.1f deg" % diff, "10.0..16.5", 10.0 <= diff <= 16.5),
        ("Keel / skirt / splitter low point Z", "%.1f mm" % low_body, ">= 4.0", low_body >= 4.0 - 1e-6),
        ("Ground clearance 42T / 48T spur", "%.1f / %.1f mm" % tuple(clear), ">= 5.0 / 2.0", clear[0] >= 5.0 - 1e-9 and clear[1] >= 2.0 - 1e-9),
        ("Largest STL (Neptune 4 envelope)", "%.1f x %.1f x %.1f" % (bx, by, bz), "<= 200x200x240",
         bx <= 200.0 and by <= 200.0 and bz <= 240.0),
    ]
    fails = [r[0].strip() for r in rows if r[3] is False]
    info = {"cd_body": cd_body, "cd_nose": cd_nose, "cd_raw": cd_raw, "height": height, "canopy_top": canopy_top, "a_front": a_front,
            "a_reduction": red, "diffuser_deg": diff, "tunnel": (t_in, t_th, t_en, t_ex), "spur_clear": clear,
            "length": cmx[0] - cmn[0], "width": cmx[1] - cmn[1]}
    return rows, fails, info


INTERNAL = ("chassis front", "chassis rear", "rear motor/axle mount", "pinion", "spur 42T", "bushings", "axle",
            "knuckles", "tie rod + horn", "flap bracket", "motor", "motor band", "battery", "electronics", "sensors",
            "switch")


def packaging_checks(asm=None):
    """Roof clearance over every internal component and the FPV camera view."""
    asm = asm or _assembly_dict()
    best = (float("inf"), None, None)
    for label in INTERNAL:
        for t in asm[label][0]:
            for x, y, z in t:
                if not (P.CANOPY_X0 <= x <= P.CANOPY_X1):
                    continue
                if abs(y) >= P.CANOPY_W(x) - P.CANOPY_TH or z <= P.CANOPY_Z0(x):
                    continue
                c = P.canopy_inner_z(x, y) - z
                if c < best[0]:
                    best = (c, label, (x, y, z))
    x0, x1, hw, zt = P.BATTERY_BAY
    grid = [(x, y) for x in P.stations(x0, x1, 2.0) for y in P.stations(-hw, hw, 2.0)]
    bat = min(P.canopy_inner_z(x, y) for x, y in grid) - zt
    elec = []
    for cx, cy, hx, hy in ((P.NANO_C[0], P.NANO_C[1], P.NANO_PCB[0] / 2, P.NANO_PCB[1] / 2),
                           (P.RA02_C[0], P.RA02_C[1], P.RA02_CAR_PCB[0] / 2, P.RA02_CAR_PCB[1] / 2)):
        elec += [P.canopy_inner_z(x, y) for x in P.stations(cx - hx, cx + hx, 2.0) for y in P.stations(cy - hy, cy + hy, 2.0)]
    ele = min(elec) - P.ELECTRONICS_TOP
    # canopy-borne features (clips, tongues, camera cradle) vs non-chassis components, 0.5 mm margin
    feats = [c for clip in P.canopy_clips() for c in (clip, mk.mirror(clip, "y"))] + [P.camera_cradle()]
    hits = 0
    # lens shroud: exact radial test (its bounding box spans the whole steering bay)
    sx0, sx1 = P.CAM_SHROUD_X
    for label in INTERNAL[3:]:
        for t in asm[label][0]:
            for x, y, z in t:
                if sx0 - 0.5 < x < sx1 + 0.5:
                    rr = math.hypot(y, z - P.CAM_LENS_Z) - P._shroud_r(min(max(x, sx0), sx1))
                    if -0.5 < rr < P.CAM_SHROUD_WALL + 0.5 and z < P.canopy_outer_z(x, y):
                        hits += 1
    for f in feats:
        (fx0, fy0, fz0), (fx1, fy1, fz1) = mk.bbox(f)
        for label in INTERNAL[3:]:
            for t in asm[label][0]:
                for x, y, z in t:
                    if fx0 - 0.5 < x < fx1 + 0.5 and fy0 - 0.5 < y < fy1 + 0.5 and fz0 - 0.5 < z < fz1 + 0.5:
                        hits += 1
    cradle = mk.bbox(P.camera_cradle())
    horn_top = mk.bbox(P.servo_horn())[1][2]
    # camera: no canopy / nose vertex inside the upper half view cone; hood sight line
    lx, lz = P.CAM_LENS_FRONT_X, P.CAM_LENS_Z
    blocked, s_max = 0, -1.0
    for m in (P.canopy_hatch(), asm["nose"][0]):
        for t in m:
            for x, y, z in t:
                if x <= lx + 0.5:
                    continue
                r = P._cam_view_r(x)
                if z >= lz and y * y + (z - lz) ** 2 < (r - 0.05) ** 2:
                    blocked += 1
                if abs(y) <= 3.0 and z < lz:                     # below the axis: what bounds the road view
                    s_max = max(s_max, (z - lz) / (x - lx))
    dep = -math.degrees(math.atan(s_max))
    road = lx + lz / -s_max - P.NOSE_X1 if s_max < 0 else float("inf")
    head = (lz - P.CAM_HEAD / 2.0, lz + P.CAM_HEAD / 2.0)
    rows = [
        ("Roof clearance to internal components", "%.1f mm (closest: %s)" % (best[0], best[1]), ">= 1.0", best[0] >= 1.0),
        ("Roof over 25 mm LiPo bay (Z <= %.0f)" % zt, "%.1f mm" % bat, ">= 10.0", bat >= 10.0),
        ("Roof over Nano + Ra-02 25 mm envelope", "%.1f mm" % ele, ">= 5.0", ele >= 5.0),
        ("Canopy clips / cradle vs components", "%d vertices in 0.5 mm margin" % hits, "0", hits == 0),
        ("Camera head + cradle Z envelope", "%.1f..%.1f / %.1f..%.1f mm" % (head[0], head[1], cradle[0][2], cradle[1][2]),
         "within 34..58", head[0] >= 34.0 and cradle[0][2] >= 34.0 and cradle[1][2] <= 58.0),
        ("Cradle above MG90S horn", "%.1f mm" % (cradle[0][2] - horn_top), ">= 2.0", cradle[0][2] - horn_top >= 2.0),
        ("Upper half view cone (11 deg) obstruction", "%d vertices" % blocked, "0", blocked == 0),
        ("Look-down over cowl / hood (road view)", "%.1f deg -> road from %.0f mm ahead" % (dep, road), ">= 5 deg",
         dep >= 5.0),
    ]
    fails = [r[0].strip() for r in rows if r[3] is False]
    info = {"roof_clear": best[0], "roof_closest": best[1], "battery_roof": bat, "elec_roof": ele, "cam_dep": dep,
            "cam_road": road, "cam_head": head, "cradle_z": (cradle[0][2], cradle[1][2])}
    return rows, fails, info


def lift_out_footprints():
    """(x0, y0, x1, y1) of the 3S 18650 + HW-288 pack and the LiPo option (render stand-in)."""
    pk = P.PACK_18650
    (lmn, lmx) = mk.bbox(P.hardware_dark())
    return [(pk[0], pk[1], pk[3], pk[4]), (lmn[0], lmn[1], lmx[0], lmx[1])]


def _verts_in(tris, x0, x1, y0, y1, z0, z1):
    return [p for t in tris for p in t if x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and z0 <= p[2] <= z1]


def modularity_checks(asm=None):
    """Tool-free covers: battery lift-out, snap / tongue clearances, beam strain, bolt count."""
    asm = asm or _assembly_dict()
    # 1) battery lift-out with the canopy off and the Velcro undone: nothing (saddle fences, cradles,
    #    lips) may reach over the footprint of either pack above the deck -> it drops / lifts straight in Z
    x0, x1, hw, _zt = P.BATTERY_BAY
    skip = {"canopy hatch", "glass", "battery", "camera", "lens"}       # the 11b tail cover stays on
    blockers = []
    for fx0, fy0, fx1, fy1 in lift_out_footprints():
        for label, (tris, _m) in asm.items():
            if label in skip or label in blockers:
                continue
            for t in tris:
                if (max(p[0] for p in t) > fx0 + 0.05 and min(p[0] for p in t) < fx1 - 0.05 and max(p[1] for p in t) > fy0 + 0.05
                        and min(p[1] for p in t) < fy1 - 0.05 and max(p[2] for p in t) > P.CH_TOP + 0.05):
                    blockers.append(label)
                    break
    # 2) snap clearances measured on the meshes
    can, pod = P.canopy(), P.side_pod_left()
    chassis = asm["chassis front"][0] + asm["chassis rear"][0]
    gaps, engage, strains = [], [], []
    stations = [(x, can, True, True) for x in P.CANOPY_REAR_CLIP_X] + \
        [(x, can, False, False) for x in P.CANOPY_SIDE_CLIP_X] + [(x, pod, True, True) for x in P.POD_CLIP_X]
    for x, mesh, outside, locking in stations:
        wx0, wx1, wz0, wz1 = P.snap_window(x)
        tip = _verts_in(mesh, wx0 - 1.0, wx1 + 1.0, P.RAIL_Y0 + 0.01, P.RAIL_Y1 - 0.01, wz0 - 2.0, wz1 + 2.0)
        if outside:
            beam = _verts_in(mesh, wx0, wx1, P.RAIL_Y1, P.RAIL_Y1 + 3.0, 13.0, 21.0)
            gaps.append(min(p[1] for p in beam) - P.RAIL_Y1)
            depth = P.RAIL_Y1 - min(p[1] for p in tip)
        else:
            beam = _verts_in(mesh, wx0, wx1, P.RAIL_Y0 - 3.0, P.RAIL_Y0, 13.0, 21.0)
            gaps.append(P.RAIL_Y0 - max(p[1] for p in beam))
            depth = max(p[1] for p in tip) - P.RAIL_Y0
        gaps += [min(p[0] for p in tip) - wx0, wx1 - max(p[0] for p in tip)]
        if locking:
            gaps.append(wz1 - max(p[2] for p in tip))
        engage.append(depth)
        top = P.SNAP_ATTACH_Z[0] if mesh is can else P.pod_lip_z(x, P.RAIL_Y1 + 1.0) - 1.1
        L = top - (wz0 + wz1) / 2.0
        strains.append(100.0 * 1.5 * P.SNAP_BEAM_T * depth / (L * L))
    # 3) vertical-lift check: 11 lifts straight +Z cleanly past 10 & 11b sleeve; 11b clears axle 05b
    nose_x0 = min(p[0] for t in P.nose_body() for p in t)
    hatch_x1 = max(p[0] for t in asm["canopy hatch"][0] for p in t)
    lift_gap_front = nose_x0 - hatch_x1
    # 11b axle arch: min Z over axle X [-105, -95] on Y > 46 (side walls)
    kamm_pts = [p[2] for t in asm["kamm tail cover"][0] for p in t if -105.0 <= p[0] <= -95.0 and abs(p[1]) > 46.0]
    axle_top_z = P.AXLE_Z + P.AXLE_HEX_AF / (2.0 * math.cos(math.radians(30.0)))
    kamm_axle_clear = (min(kamm_pts) - axle_top_z) if kamm_pts else 10.0
    n_now = sum(n for _j, _h, n in P.FASTENERS)
    covers_now = sum(n for j, _h, n in P.FASTENERS if j.startswith(("11", "12")))
    hatch_x = (P.CANOPY_SPLIT_X, P.CANOPY_X1)
    prev = P.FASTENERS_PREVIOUS
    rows = [
        ("Battery lift-out: 18650 pack + LiPo footprints", "%d blocking parts" % len(blockers) + (" (%s)" % ", ".join(blockers) if blockers else ""),
         "0", not blockers),
        ("Snap clip clearances (%d faces)" % len(gaps), "%.2f .. %.2f mm" % (min(gaps), max(gaps)), "0.20 .. 0.45",
         min(gaps) >= 0.20 - 1e-6 and max(gaps) <= 0.45 + 1e-6),
        ("Barb engagement in rail windows", "%.2f .. %.2f mm" % (min(engage), max(engage)), ">= 0.60", min(engage) >= 0.60 - 1e-6),
        ("Cantilever peak strain 1.5*t*y/L^2", "%.2f %% (max)" % max(strains), "<= 2.0 % (PLA)", max(strains) <= 2.0),
        ("Vertical-lift nose gap / 11b axle clear", "%.2f mm / %.1f mm" % (lift_gap_front, kamm_axle_clear), ">= 0.20 / >= 2.0",
         lift_gap_front >= 0.20 and kamm_axle_clear >= 2.0),
        ("Snap clips: 11b locking / 11+11b detent / pods", "%d / %d / %d" % (2 * len(P.CANOPY_REAR_CLIP_X), 2 * len(P.CANOPY_SIDE_CLIP_X),
                                                                   2 * len(P.POD_CLIP_X)), "-", None),
        ("Battery hatch 11 span vs LiPo bay", "X %.0f..%.0f covers %.0f..%.0f" % (hatch_x + (x0, x1)), "covers bay",
         hatch_x[0] <= x0 - 3.0 and hatch_x[1] >= x1),
        ("Screws on covers 11 / 11b / 12", "%d (was %d)" % (covers_now, prev["covers_11_12"]), "0", covers_now == 0),
        ("Structural M3 bolts, whole car", "%d (was %d, -%.0f %%)" % (n_now, prev["total"], 100.0 * (1 - n_now / prev["total"])),
         "< previous", n_now < prev["total"]),
    ]
    fails = [r[0].strip() for r in rows if r[3] is False]
    info = {"gaps": (min(gaps), max(gaps)), "engage": (min(engage), max(engage)), "strain": max(strains),
            "bolts": (prev["total"], n_now), "covers": (prev["covers_11_12"], covers_now), "blockers": blockers}
    return rows, fails, info


# --------------------------------------------------------------------------
# Measured-hardware retention: PCB snap cradles, 18650 saddle, ESC / UBEC edge cradles
# --------------------------------------------------------------------------
def _rect_gap(a, b):
    """Plan gap between rectangles (x0, y0, x1, y1); negative = overlap depth."""
    dx = max(b[0] - a[2], a[0] - b[2])
    dy = max(b[1] - a[3], a[1] - b[3])
    if dx < 0 and dy < 0:
        return max(dx, dy)
    return math.hypot(max(dx, 0.0), max(dy, 0.0))


def _rect_circle_gap(r, c, rad):
    qx, qy = min(max(c[0], r[0]), r[2]), min(max(c[1], r[1]), r[3])
    return math.hypot(c[0] - qx, c[1] - qy) - rad


def _plan(b):
    return (b[0], b[1], b[3], b[4])


def _beam_gap(rect):
    """Plan clearance of rect to every 11 side-clip beam (both sides) deflected CLIP_FLEX inboard."""
    best = 99.0
    for bx0, bx1, face in P.side_clip_beams():
        for s in (-1, 1):
            ya, yb = sorted((s * (face - P.CLIP_FLEX), s * (face + P.SNAP_BEAM_T)))
            best = min(best, _rect_gap(rect, (bx0, ya, bx1, yb)))
    return best


def _floating(boxes, bases):
    """Boxes that neither stand on a base Z nor sit fully on top of another box (printing islands)."""
    bad = 0
    for b in boxes:
        if any(abs(b[2] - z) < 1e-6 for z in bases):
            continue
        if not any(abs(o[5] - b[2]) < 1e-6 and o[0] <= b[0] + 1e-6 and o[1] <= b[1] + 1e-6 and o[3] >= b[3] - 1e-6
                   and o[4] >= b[4] - 1e-6 for o in boxes if o is not b):
            bad += 1
    return bad


def retention_checks():
    """Snap cradles (01a, 16), 18650 saddle and ESC / UBEC edge cradles vs every neighbour."""
    rows = []
    cr = {w: P.pcb_cradle_spec(w) for w in ("car_nano", "car_ra02", "ctrl_nano", "ctrl_ra02")}
    fp = {w: _plan(sum(mk.bbox(P.pcb_cradle(sp)), ())) for w, sp in cr.items()}
    cboxes = {w: [b for _k, b in P.pcb_cradle_boxes(sp)] for w, sp in cr.items()}
    t_walls = min(min(b[3] - b[0], b[4] - b[1]) for w in cr for k, b in P.pcb_cradle_boxes(cr[w]) if k in ("wall", "finger"))
    strain = 0.0
    for w, sp in cr.items():
        pocket, top = P.cradle_pocket(sp)
        pw, ph = pocket[2] - pocket[0], pocket[3] - pocket[1]
        lx, ly = sp["size"] if sp["axis"] == "x" else sp["size"][::-1]
        L = top - sp["z0"]
        strain = max(strain, 100.0 * 1.5 * P.CRADLE_WALL * P.CRADLE_TAB / (L * L))
        label = {"car_nano": "01a Nano", "car_ra02": "01a Ra-02", "ctrl_nano": "16 Nano", "ctrl_ra02": "16 Ra-02"}[w]
        fit_ok = abs(pw - lx - 2 * P.CRADLE_FIT) < 1e-6 and abs(ph - ly - 2 * P.CRADLE_FIT) < 1e-6
        rows.append(("%s cradle pocket / seat / rim" % label, "%.1f x %.1f (PCB %.0f x %.0f), Z %.1f / %.1f"
                     % (pw, ph, lx, ly, sp["seat"], top), "+0.25 / side", fit_ok and top - sp["seat"] > P.NANO_PCB[2]))
    # car cradles: M3 grid, flexed clip beams, battery, lap joint, ESP32-CAM deck above
    m3 = min(_rect_circle_gap(fp[w], h, P.M3 / 2) for w in ("car_nano", "car_ra02") for h in P.M3_GRID)
    beam = min(_beam_gap(fp[w]) for w in ("car_nano", "car_ra02"))
    pk = P.PACK_18650
    nano_pack = fp["car_nano"][0] - pk[3]
    cam = P.CAM_BOARD[2] - P.cradle_pocket(cr["car_ra02"])[1]
    rows.append(("01a cradles: M3 grid / clip beam / 18650", "%.1f / %.1f (1 mm flex) / %.1f mm" % (m3, beam, nano_pack),
                 ">=1.5/>=1.0/>=0.5", m3 >= 1.5 and beam >= 1.0 and nano_pack >= 0.5))
    rows.append(("01a Ra-02 cradle rim to ESP32-CAM deck", "%.1f mm (deck Z %.1f)" % (cam, P.CAM_BOARD[2]), ">= 3.0", cam >= 3.0))
    # controller cradles: wall, bosses, USB-C run, TFT PCB + header above
    sdf = {w: -max(P.ctrl_sdf(x, y) for x, y in ((fp[w][0], fp[w][1]), (fp[w][2], fp[w][1]), (fp[w][2], fp[w][3]),
                                                  (fp[w][0], fp[w][3]))) - P.CTRL_WALL for w in ("ctrl_nano", "ctrl_ra02")}
    boss = min(_rect_circle_gap(fp[w], b, 4.0) for w in ("ctrl_nano", "ctrl_ra02") for b in P.CTRL_BOSS)
    ux, uw, _uz = P.CTRL_USB
    notch = (ux - uw / 2, P._top_edge_y(ux) - P.CTRL_WALL, ux + uw / 2, P._top_edge_y(ux))
    usb_n = min(_rect_gap(fp[w], notch) for w in ("ctrl_nano", "ctrl_ra02"))
    x_end, yc = fp["ctrl_nano"][0], P.CTRL_NANO[1]
    run = next(k * 0.1 for k in range(1, 600) if P.ctrl_sdf(x_end - k * 0.1, yc) > -P.CTRL_WALL)
    hdr = P.TFT_HEADER_X - 1.27 - fp["ctrl_ra02"][2]
    tft_z = P.CTRL_TOP - P.TFT_BOSS_H - 1.6 - max(P.cradle_pocket(cr[w])[1] for w in ("ctrl_nano", "ctrl_ra02"))
    rows.append(("16 cradles: case wall / M3 boss / USB notch", "%.1f / %.1f / %.1f mm" % (min(sdf.values()), boss, usb_n),
                 ">=0.5/>=2.0/>=2.0", min(sdf.values()) >= 0.5 and boss >= 2.0 and usb_n >= 2.0))
    rows.append(("16 Nano USB-C run / Ra-02 to TFT header / TFT Z", "%.1f / %.1f / %.1f mm" % (run, hdr, tft_z),
                 ">=15/>=2.0/>=10", run >= 15.0 and hdr >= 2.0 and tft_z >= 10.0))
    rows.append(("Snap finger bump / peak strain", "%.1f mm / %.2f %%" % (P.CRADLE_TAB, strain), "<= 2.0 % (PLA)", strain <= 2.0))
    # 18650 saddle
    sad = P.battery_saddle_boxes()
    fits = []
    for name, _part, b in sad:
        if name == "rear fence":
            fits.append(pk[0] - b[3])
        elif name == "side stop":
            fits.append(min(abs(b[1]), abs(b[4])) - pk[4])
        else:
            fits.append(b[0] - pk[3])
    ret = P.retention_boxes()
    vw, vh = P.VELCRO_SLOT
    slots = [(x - vw / 2, y - vh / 2, x + vw / 2, y + vh / 2) for x, y in P.VELCRO_SLOTS]
    allp = [_plan(b) for _n, _p, b in ret] + [fp["car_nano"], fp["car_ra02"]]
    velcro = min(_rect_gap(a, s) for a in allp for s in slots)
    rows.append(("18650 saddle fit: rear / sides / front", "%.2f / %.2f / %.2f mm, H %.0f" % (fits[0], min(fits[1:3]), min(fits[3:]), P.SADDLE_H),
                 "0.1 .. 0.5", all(0.1 <= f <= 0.5 for f in fits)))
    lap_ok = all(b[3] <= -P.LAP + 1e-6 for _n, part, b in ret if part == "01b") and \
        all(b[0] >= P.LAP - 1e-6 for _n, part, b in ret if part == "01a") and fp["car_nano"][0] >= P.LAP and fp["car_ra02"][0] >= P.LAP
    rows.append(("Saddle / cradles vs Velcro slots, lap joint", "%.1f mm, %s" % (velcro, "outside X +/-%.0f" % P.LAP if lap_ok else "IN LAP"),
                 ">= 1.0, outside", velcro >= 1.0 and lap_ok))
    # ESC / UBEC edge cradles
    for name, b, boxes in (("ESC", P.ESC_BOX, P.esc_cradle_boxes()), ("UBEC", P.UBEC_BOX, P.ubec_cradle_boxes())):
        inner = [x for n, _p, x in boxes if "inner" in n]
        outer = [x for n, _p, x in boxes if "outer" in n]
        chan = min(abs(o[1] if b[1] > 0 else o[4]) for o in outer) - max(abs(i[4] if b[1] > 0 else i[1]) for i in inner)
        g_pack = min(min(abs(i[1]), abs(i[4])) for i in inner) - pk[4]
        g_rail = P.RAIL_Y0 - max(max(abs(o[1]), abs(o[4])) for o in outer)
        g_beam = min(_beam_gap(_plan(x)) for _n, _p, x in boxes)
        ends = min(min(x[0] for x in inner + outer) - b[0], b[3] - max(x[3] for x in inner + outer))
        rows.append(("%s U-cradle channel / 18650 / rail" % name, "%.1f (module %.0f) / %.1f / %.1f mm" % (chan, abs(b[4] - b[1]), g_pack, g_rail),
                     "+0.4 / >=0.5 / >=0.5", abs(chan - abs(b[4] - b[1]) - 2 * P.EDGE_FIT) < 1e-6 and g_pack >= 0.5 and g_rail >= 0.5))
        if name == "ESC":
            vents = [(x0 - r, yc - r, x1 + r, yc + r) for x0, x1, yc, r in P.esc_vent_slots()]
            g_vent = min(_rect_gap(_plan(x), v) for _n, _p, x in boxes for v in vents)
            spans = sorted({(x[0], x[3]) for _n, _p, x in boxes})
            rows.append(("ESC ribs: X spans / clip beam / floor vents", "%s / %.1f / %.1f mm" % (
                " + ".join("%.1f..%.1f" % sp for sp in spans), g_beam, g_vent), "no lap / >=1.0 / >=0.5", g_beam >= 1.0 and g_vent >= 0.5))
        else:
            n_out = len(outer)
            rows.append(("UBEC ribs: clip beam / lead ends / outer pieces", "%.1f / %.1f mm / %d (broken at X %.0f)" % (
                g_beam, ends, n_out, P.CANOPY_SIDE_CLIP_X[1]), ">=0.5 / >=2.0", g_beam >= 0.5 and ends >= 2.0))
    allb = [b for _n, _p, b in ret] + [b for w in ("car_nano", "car_ra02") for b in cboxes[w]]
    cb = [b for w in ("ctrl_nano", "ctrl_ra02") for b in cboxes[w]]
    t_min = min(min(b[3] - b[0], b[4] - b[1]) for b in allb + cb)
    floating = _floating(allb, (P.CH_TOP,)) + _floating(cb, (P.CTRL_FLOOR,))
    rows.append(("Retention walls / ledges printable on the bed", "%d boxes, min %.1f mm (walls %.1f), %d floating" % (
        len(allb) + len(cb), t_min, t_walls, floating), ">=1.2, 0 floating", t_min >= 1.2 - 1e-6 and floating == 0))
    wrows, winfo = wire_clip_checks()
    rows += wrows
    fails = [r[0].strip() for r in rows if r[3] is False]
    info = {"beam": beam, "m3": m3, "velcro": velcro, "fits": fits, "strain": strain, "cam": cam, "run": run, "wire": winfo}
    return rows, fails, info


# --------------------------------------------------------------------------
# Built-in wire clips / zip-tie arches / combs (01a, 01b, 16)
# --------------------------------------------------------------------------
def _box_gap3(a, b):
    """3D gap between boxes (x0, y0, z0, x1, y1, z1); negative = overlap depth."""
    d = [max(b[k] - a[k + 3], a[k] - b[k + 3]) for k in range(3)]
    if all(v < 0 for v in d):
        return max(d)
    return math.sqrt(sum(max(v, 0.0) ** 2 for v in d))


def _box_samples(b, step=0.5):
    """Points on the six faces of box b (every face corner included)."""
    def axis(lo, hi):
        n = max(1, int(math.ceil((hi - lo) / step)))
        return [lo + (hi - lo) * k / n for k in range(n + 1)]
    xs, ys, zs = axis(b[0], b[3]), axis(b[1], b[4]), axis(b[2], b[5])
    pts = set()
    for x in xs:
        for y in ys:
            pts.update(((x, y, b[2]), (x, y, b[5])))
        for z in zs:
            pts.update(((x, b[1], z), (x, b[4], z)))
    for y in ys:
        for z in zs:
            pts.update(((b[0], y, z), (b[3], y, z)))
    return list(pts)


def rotating_envelopes():
    """(name, (axis x, axis z), radius, y0, y1) of every spinning drivetrain part next to the 01b deck:
    spur teeth + hub (42T / 48T), pinion teeth + collar over the 28..31 mm slot, A2212 / RS2205 bells, axle."""
    ax, az = P.REAR_AXLE_X, P.AXLE_Z
    y0 = P.SPUR_Y0
    out = []
    for n in (P.SPUR_TEETH, P.SPUR_TEETH_HT):
        out.append(("%dT spur" % n, (ax, az), P.MODULE * (n + 2) / 2.0, y0, y0 + P.GEAR_WIDTH))
    out.append(("spur hub", (ax, az), 13.5 / 2.0, y0 + P.GEAR_WIDTH, y0 + P.GEAR_WIDTH + 14.8))
    out.append(("rear axle", (ax, az), P.AXLE_HEX_AF / math.sqrt(3.0), -85.5, 85.5))
    rp = P.MODULE * (P.PINION_TEETH + 2) / 2.0
    for cd in (P.CENTER_DIST, P.CENTER_DIST_HT):
        mc = P.motor_center(cd)
        out.append(("pinion", mc, rp, y0, y0 + P.GEAR_WIDTH + 6.0))
    a, r = P.motor_center(P.CENTER_DIST), P.RS2205_OD / 2.0
    out += [("A2212 bell", a, 14.0, -9.5, 12.0), ("A2212 stator", a, 13.0, -13.0, -9.5), ("A2212 shaft", a, 1.6, 12.0, 32.0)]
    b = P.motor_center(P.CENTER_DIST_HT)
    y = P.MOTOR_PLATE_Y[1]
    out += [("RS2205 bell", b, r, y + 3.0, y + P.RS2205_BODY_H), ("RS2205 base", b, r - 0.5, y, y + 3.0),
            ("RS2205 shaft", b, P.RS2205_BORE / 2.0, y + P.RS2205_BODY_H, P.rs2205_shaft_tip_y())]
    return out


def _spin_gap(box3, envs):
    best = (99.0, "")
    for x, y, z in _box_samples(box3):
        for name, (cx, cz), r, y0, y1 in envs:
            dd = _sd_cyl_y(x - cx, y, z, cz, r, y0, y1)
            if dd < best[0]:
                best = (dd, name)
    return best


def _steer_plan_gap(rect, lock=21.0, step=1.5):
    """Plan (Z ignored = conservative) gap from rect to the steered knuckle body, steering arm, stub axle and
    wheel + tyre over +/-lock deg, both sides (same shapes as steering_sweep_clearance)."""
    arm_end = (-P.STEER_ARM, -P.STEER_ARM * math.tan(math.radians(P.ACKERMANN_DEG)))
    R = P.WHEEL_OD / 2.0 + 1.6
    w0 = P.TRACK_HALF - P.WHEEL_W / 2.0 - P.KINGPIN_Y
    w1 = P.TRACK_HALF + P.WHEEL_W / 2.0 - P.KINGPIN_Y
    pts = [(p[0], p[1]) for p in _box_samples((rect[0], rect[1], 0.0, rect[2], rect[3], 0.0))]
    best = 99.0
    for k in range(int(round(2 * lock / step)) + 1):
        a = math.radians(-lock + k * step)
        ca, sa = math.cos(a), math.sin(a)
        for x, y in pts:
            s = 1.0 if y > 0 else -1.0
            dx, dy = x - P.FRONT_AXLE_X, s * y - P.KINGPIN_Y
            lx, ly = ca * dx + sa * dy, -sa * dx + ca * dy
            qx, qy = abs(lx) - R, max(w0 - ly, ly - w1)
            wheel = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0)
            qx, qy = abs(lx) - 5.0, max(5.0 - ly, ly - 47.35)
            stub = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0)
            best = min(best, P._sd_rrect(lx, ly, (0.0, 0.0), (6.0, 6.0), 2.5),
                       P._sd_capsule(lx, ly, (-8.0, 0.0), arm_end, 5.0), wheel, stub)
    return best


def _profile_simple(pts):
    n = len(pts)
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if mk._segments_cross(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]):
                return False
    return True


def _clip_wall(sp):
    """Thinnest printed section of a clip (legs / roof, teeth / base, walls / base)."""
    if sp["kind"] == "arch":
        return min(sp["leg"], sp["roof"])
    if sp["kind"] == "comb":
        return min(sp["tooth"], sp["foot"])
    return min(sp["tw"], sp["foot"])


def wire_clip_checks():
    """Every built-in wire clip vs cradles, holes, moving / flexing parts, battery lift-out and printability."""
    rows = []
    specs = P.wire_clip_specs()
    bx = {sp["name"]: P.wire_clip_box(sp) for sp in specs}
    by_part = {p: [sp for sp in specs if sp["part"] == p] for p in ("01a", "01b", "16")}

    def rect(name):
        return _plan(bx[name])

    def holes_gap(names, circles):
        return min(_rect_circle_gap(rect(n), c, r) for n in names for c, r in circles)

    car = [sp["name"] for sp in by_part["01a"] + by_part["01b"]]
    ctrl = [sp["name"] for sp in by_part["16"]]
    # ---- fixed printed features + holes on the decks ----------------------------------------------
    cradle_fp = {w: _plan(sum(mk.bbox(P.pcb_cradle(P.pcb_cradle_spec(w))), ())) for w in
                 ("car_nano", "car_ra02", "ctrl_nano", "ctrl_ra02")}
    printed = {"01a": [_plan(b) for _n, part, b in P.retention_boxes("01a")] + [cradle_fp["car_nano"], cradle_fp["car_ra02"]],
               "01b": [_plan(b) for _n, part, b in P.retention_boxes("01b")],
               "16": [cradle_fp["ctrl_nano"], cradle_fp["ctrl_ra02"]]}
    bxs, bys = P.SERVO_SHAFT[0], P.SERVO_SHAFT[1] - P.SERVO_SHAFT_OFFSET
    for ey in (bys - P.SERVO_EAR_PITCH / 2, bys + P.SERVO_EAR_PITCH / 2):
        printed["01a"].append((bxs - 3.0, ey - 2.1, bxs + 3.0, ey + 2.1))                 # MG90S ear posts
    sw = sum(mk.bbox(P.switch_pad()), ())
    printed["01a"].append(_plan(sw))
    for s in (-1, 1):                                                                       # canopy / pod rails
        ya, yb = sorted((s * P.RAIL_Y0, s * P.RAIL_Y1))
        printed["01a"].append((P.RAIL_FRONT_X[0], ya, P.RAIL_FRONT_X[1], yb))
        printed["01b"].append((P.RAIL_REAR_X[0], ya, P.RAIL_REAR_X[1], yb))
    g_print = min(_rect_gap(rect(sp["name"]), r) for p in ("01a", "01b", "16") for sp in by_part[p] for r in printed[p])
    others = [(a["name"], b["name"]) for i, a in enumerate(specs) for b in specs[i + 1:] if a["part"] == b["part"]]
    g_self = min(_rect_gap(rect(a), rect(b)) for a, b in others)
    # cradles / Velcro / M3 / PAD / SPLITTER / bracket / diffuser / kingpin holes and deck slots
    m3 = [(c, P.M3 / 2.0) for c in P.M3_GRID]
    nano_m2 = [((P.NANO_C[0] + sx * P.NANO_PITCH[0] / 2, P.NANO_C[1] + sy * P.NANO_PITCH[1] / 2), P.M2_PILOT / 2.0)
               for sx in (-1, 1) for sy in (-1, 1)]
    kp = [((P.FRONT_AXLE_X, s * P.KINGPIN_Y), 5.75 / math.sqrt(3.0)) for s in (-1, 1)]
    spl = [(c, P.M3 / 2.0) for c in P.SPLITTER_HOLES]
    pads = [(c, P.M3 / 2.0) for c in P.PAD_HOLES + P.BRACKET_HOLES + P.DIFFUSER_OUTER_HOLES]
    a_names = [sp["name"] for sp in by_part["01a"]]
    b_names = [sp["name"] for sp in by_part["01b"]]
    g_m3 = holes_gap(a_names, m3)
    g_stand = holes_gap(a_names, [(c, 2.75) for c, _r in m3])           # a dia 5.5 standoff / screw head still fits
    g_small = holes_gap(a_names, nano_m2 + kp)
    g_spl = holes_gap(a_names, spl)
    g_pad = holes_gap(b_names, pads)
    vw, vh = P.VELCRO_SLOT
    slots = [(x - vw / 2, y - vh / 2, x + vw / 2, y + vh / 2) for x, y in P.VELCRO_SLOTS]
    g_velcro = min(_rect_gap(rect(n), s) for n in b_names for s in slots)
    vents = [(x0 - r, yc - r, x1 + r, yc + r) for x0, x1, yc, r in P.esc_vent_slots()] + \
        [(-71.0 - 1.25, yc - 1.25, -53.0 + 1.25, yc + 1.25) for yc in (-8.0, -3.0, 2.0, 7.0)]
    g_vent = min(_rect_gap(rect(n), v) for n in b_names for v in vents)
    g_gear_slot = min(_rect_gap(rect(n), (P.GEAR_SLOT[0], P.GEAR_SLOT[1], P.GEAR_SLOT[2], P.GEAR_SLOT[3])) for n in b_names)
    # 02 mount footprint on 01b: motor foot, upright pads, motor plate, gussets
    ax = P.REAR_AXLE_X
    mount = [(ax + 18 - 30, -28.0, ax + 18 + 30, -13.0), (ax - 27, -45.0, ax + 27, -32.0), (ax - 27, 32.0, ax + 27, 45.0),
             (ax - 12, P.MOTOR_PLATE_Y[0], ax + 48, P.MOTOR_PLATE_Y[1])] + \
        [(gx - 2.0, -28.0, gx + 2.0, P.MOTOR_PLATE_Y[0] + 0.5) for gx, _h in P.GUSSETS]
    g_mount = min(_rect_gap(rect(n), m) for n in b_names for m in mount)
    fb = mk.bbox([t for t in P.flap_bracket() if max(p[2] for p in t) < P.CH_TOP + 2.5])
    g_bracket = min(_rect_gap(rect(n), (fb[0][0], fb[0][1], fb[1][0], fb[1][1])) for n in b_names)
    # ---- moving / flexing parts -------------------------------------------------------------------
    envs = rotating_envelopes()
    spin = {n: _spin_gap(bx[n], envs) for n in b_names}
    spur48 = [e for e in envs if e[0] in ("%dT spur" % P.SPUR_TEETH_HT,)]
    spur_g = min(_spin_gap(bx[n], spur48)[0] for n in b_names)
    comb = "Motor phase comb"
    bells = [e for e in envs if "bell" in e[0] or "base" in e[0] or "stator" in e[0]]
    comb_spur, comb_bell = _spin_gap(bx[comb], spur48)[0], _spin_gap(bx[comb], bells)[0]
    comb_slot = _rect_gap(rect(comb), (P.GEAR_SLOT[0], P.GEAR_SLOT[1], P.GEAR_SLOT[2], P.GEAR_SLOT[3]))
    worst_spin = min(spin.values())
    xt = ("XT60 bus arch A", "XT60 bus arch B")
    fence = [_plan(b) for nm, _p, b in P.retention_boxes("01b") if nm == "rear fence"][0]
    g_fence = min(_rect_gap(rect(n), fence) for n in xt)
    g_xvent = min(_rect_gap(rect(n), v) for n in xt for v in vents)
    g_xmount = min(_rect_gap(rect(n), m) for n in xt for m in mount)
    beam = min(_beam_gap(rect(n)) for n in car)
    steer = min(_steer_plan_gap(rect(n)) for n in a_names)
    tr = sum(mk.bbox(P.tie_rod()), ())
    tr = (tr[0] - 2.0, tr[1] - 6.0, tr[2], tr[3] + 2.0, tr[4] + 6.0, tr[5])               # +/-20 deg horn throw
    sr = 22.5                                                                               # horn tip radius about the shaft
    horn = (P.SERVO_SHAFT[0] - sr, P.SERVO_SHAFT[1] - sr, 30.5, P.SERVO_SHAFT[0] + sr, P.SERVO_SHAFT[1] + sr, 37.9)
    g_link = min(min(_box_gap3(bx[n], tr), _box_gap3(bx[n], horn)) for n in a_names)
    servo = (bxs - P.SERVO_BODY[0] / 2, bys - P.SERVO_BODY[1] / 2, bxs + P.SERVO_BODY[0] / 2, bys + P.SERVO_BODY[1] / 2)
    g_servo = min(_rect_gap(rect(n), servo) for n in a_names)
    # ---- battery lift-out, covers above ----------------------------------------------------------
    g_lift = min(_rect_gap(rect(n), f) for n in car for f in lift_out_footprints())
    nose_x0 = P.NOSE_X0
    g_nose = min(nose_x0 - bx[n][3] for n in a_names)
    spi = ("SPI crossover arch", "SPI crossover comb")
    cam = P.CAM_BOARD[2] - max(bx[n][5] for n in spi)
    ra = mk.bbox(P.ra02_breakout(P.RA02_C, P.CH_TOP + 6.0, along_x=True))
    ant = (ra[0][0], ra[0][1], P.RAIL_FRONT_X[1], P.RAIL_Y0)                                # 433 MHz keep-out above Ra-02
    g_ant = min(_rect_gap(rect(n), ant) for n in spi)

    def roof(n):
        b = bx[n]
        pts = [(b[0] + (b[3] - b[0]) * i / 4.0, b[1] + (b[4] - b[1]) * j / 4.0) for i in range(5) for j in range(5)]
        return min(P.canopy_inner_z(x, y) for x, y in pts) - b[5]
    g_roof = min(roof(n) for n in car)
    # ---- controller --------------------------------------------------------------------------------
    def wall(n):
        r = rect(n)
        pts = [(p[0], p[1]) for p in _box_samples((r[0], r[1], 0.0, r[2], r[3], 0.0), 1.0)]
        return -max(P.ctrl_sdf(x, y) for x, y in pts) - P.CTRL_WALL
    g_wall = min(wall(n) for n in ctrl)
    g_boss = holes_gap(ctrl, [(b, 4.0) for b in P.CTRL_BOSS])
    cx, cy = P.TFT_C
    hdr = (P.TFT_HEADER_X - 1.27, cy - 17.8, P.TFT_HEADER_X + 1.27, cy + 17.8)              # 14-pin row, pins hang down
    g_hdr = min(_rect_gap(rect(n), hdr) for n in ctrl)
    sx, sy = P.CTRL_STICK
    stick = (sx - P.CTRL_STICK_PCB[0] / 2, sy - P.CTRL_STICK_PCB[1] / 2, sx + P.CTRL_STICK_PCB[0] / 2 + 3.0, sy + P.CTRL_STICK_PCB[1] / 2)
    g_stick = min(_rect_gap(rect(n), stick) for n in ctrl)                                  # KY-023 PCB + its +X pins
    g_pot = holes_gap(ctrl, [(P.CTRL_POT, 8.0), ((P.CTRL_TOGGLE[0], P.CTRL_TOGGLE[1]), 4.2)])
    z_ctrl = max(bx[n][5] for n in ctrl)
    usb = bx["Ctrl USB-C strain relief"]
    ux, uw, uz = P.CTRL_USB
    usb_axis = abs((usb[0] + usb[3]) / 2.0 - ux)
    hook = bx["Ctrl IPEX hook"]
    sma_axis = abs((hook[0] + hook[3]) / 2.0 - P.CTRL_SMA[0])
    g_ipex = hook[1] - cradle_fp["ctrl_ra02"][3]
    # ---- printability ------------------------------------------------------------------------------
    t_min = min(_clip_wall(sp) for sp in specs)
    strap = min(sp["slot"][0] for sp in specs if sp["kind"] == "arch")
    strap_h = min(sp["slot"][1] for sp in specs if sp["kind"] == "arch")
    floating, open_e = 0, 0
    for sp in specs:
        pts, _plane, _w0, _w1 = P.wire_clip_profile(sp)
        on_bed = [p for p in pts if abs(p[1]) < 1e-9]
        m = P.wire_clip(sp)
        r = mk.mesh_report(m)
        open_e += r["open_edges"] + r["degenerate"]
        if len(on_bed) < 2 or not _profile_simple(pts) or abs(r["min"][2] - sp["base"]) > 1e-6 or min(p[1] for p in pts) < -1e-9:
            floating += 1
    n = {p: len(v) for p, v in by_part.items()}
    rows += [
        ("Wire clips built in: 01a / 01b / 16", "%d / %d / %d (%d arches, %d combs, %d C-clips)" % (
            n["01a"], n["01b"], n["16"], sum(sp["kind"] == "arch" for sp in specs), sum(sp["kind"] == "comb" for sp in specs),
            sum(sp["kind"] == "cclip" for sp in specs)), "-", None),
        ("Clips vs cradles / saddle / ribs / posts / rails", "%.1f mm (clip-to-clip %.1f)" % (g_print, g_self), ">= 1.0",
         g_print >= 1.0 and g_self >= 1.0),
        ("Clips vs M3 grid / dia 5.5 standoff / M2+kingpin", "%.2f / %.2f / %.1f mm" % (g_m3, g_stand, g_small), ">=1.0/>=0.4/>=1.0",
         g_m3 >= 1.0 and g_stand >= 0.4 and g_small >= 1.0),
        ("Clips vs SPLITTER / PAD+bracket+diffuser holes", "%.1f / %.1f mm" % (g_spl, g_pad), ">= 1.0", g_spl >= 1.0 and g_pad >= 1.0),
        ("Clips vs Velcro slots / ESC+motor vents / spur well", "%.1f / %.1f / %.1f mm" % (g_velcro, g_vent, g_gear_slot),
         ">=1.0/>=1.0/>=4.0", g_velcro >= 1.0 and g_vent >= 1.0 and g_gear_slot >= 4.0),
        ("01b clips vs 02 foot/pads/plate/gussets / 15", "%.1f / %.1f mm" % (g_mount, g_bracket), ">= 1.0",
         g_mount >= 1.0 and g_bracket >= 1.0),
        ("XT60 arches: 18650 fence / motor vents / 02 foot", "%.1f / %.1f / %.1f mm" % (g_fence, g_xvent, g_xmount),
         ">= 1.0 each", g_fence >= 1.0 and g_xvent >= 1.0 and g_xmount >= 1.0),
        ("01b clips vs 48T spur / any spinning part (3D)", "%.1f / %.1f mm (%s)" % (spur_g, worst_spin[0], worst_spin[1]),
         ">= 4.0 / >= 1.0", spur_g >= 4.0 and worst_spin[0] >= 1.0),
        ("Phase comb: 48T spur / spur well / motor bell", "%.1f / %.1f / %.1f mm" % (comb_spur, comb_slot, comb_bell),
         ">= 5.0 each", comb_spur >= 5.0 and comb_slot >= 5.0 and comb_bell >= 5.0),
        ("01a clips: steering sweep / tie rod+horn / MG90S", "%.1f (plan, +/-21 deg) / %.1f / %.1f mm" % (steer, g_link, g_servo),
         ">=1.5/>=1.0/>=1.0", steer >= 1.5 and g_link >= 1.0 and g_servo >= 1.0),
        ("01a clips: nose wall / ESP32-CAM deck / 433 MHz zone", "%.1f / %.1f / %.1f mm" % (g_nose, cam, g_ant), ">=1.0/>=5.0/>=1.0",
         g_nose >= 1.0 and cam >= 5.0 and g_ant >= 1.0),
        ("Car clips: flexed hatch beams / lift-out / roof", "%.1f / %.1f / %.1f mm" % (beam, g_lift, g_roof), ">=1.0/>=1.0/>=10",
         beam >= 1.0 and g_lift >= 1.0 and g_roof >= 10.0),
        ("16 cleats: case wall / M3 boss / TFT header", "%.1f / %.1f / %.1f mm" % (g_wall, g_boss, g_hdr), ">=1.0/>=2.0/>=2.0",
         g_wall >= 1.0 and g_boss >= 2.0 and g_hdr >= 2.0),
        ("16 cleats: KY-023+pins / pot+toggle / top Z", "%.1f / %.1f mm / Z %.1f" % (g_stick, g_pot, z_ctrl), ">=2.0/>=2.0/<=10",
         g_stick >= 2.0 and g_pot >= 2.0 and z_ctrl <= 10.0 + 1e-6),
        ("16 USB-C relief / IPEX hook on axis, hook-Ra-02", "%.1f / %.1f mm off, %.1f mm" % (usb_axis, sma_axis, g_ipex), "<=1.0, >=2.0",
         usb_axis <= 1.0 and sma_axis <= 1.0 and g_ipex >= 2.0),
        ("Clip walls / strap tunnel / islands / open edges", "min %.1f mm / %.1f x %.1f mm / %d / %d" % (t_min, strap, strap_h, floating, open_e),
         ">=1.2/>=3.2x1.5/0/0", t_min >= P.CLIP_MIN_T - 1e-6 and strap >= 3.2 and strap_h >= 1.5 and floating == 0 and open_e == 0),
    ]
    info = {"boxes": bx, "spur48": spur_g, "spin": worst_spin, "comb": (comb_spur, comb_slot, comb_bell), "steer": steer,
            "link": g_link, "m3": (g_m3, g_stand), "vent": g_vent, "mount": g_mount, "lift": g_lift, "beam": beam,
            "wall": g_wall, "hdr": g_hdr, "boss": g_boss, "cam": cam, "roof": g_roof, "fence": g_fence, "t_min": t_min,
            "spl": g_spl, "pad": g_pad, "slot": g_gear_slot, "servo": g_servo, "nose": g_nose, "ant": g_ant,
            "stick": g_stick, "pot": g_pot, "ipex": g_ipex, "xvent": g_xvent, "xmount": g_xmount, "print": g_print,
            "self": g_self, "velcro": g_velcro, "bracket": g_bracket, "small": g_small, "zctrl": z_ctrl}
    return rows, info


# --------------------------------------------------------------------------
# Variant A: sealed nose, hidden switch, boxed steering, tight camera port
# --------------------------------------------------------------------------
def _basis(v):
    """Orthonormal (ex = v, ey, ez) for a parallel view from direction v."""
    ex = mk_norm(v)
    up = (0.0, 0.0, 1.0) if abs(ex[2]) < 0.95 else (1.0, 0.0, 0.0)
    ey = mk_norm((up[1] * ex[2] - up[2] * ex[1], up[2] * ex[0] - up[0] * ex[2], up[0] * ex[1] - up[1] * ex[0]))
    ez = (ex[1] * ey[2] - ex[2] * ey[1], ex[2] * ey[0] - ex[0] * ey[2], ex[0] * ey[1] - ex[1] * ey[0])
    return ex, ey, ez


def mk_norm(v):
    ln = math.sqrt(sum(c * c for c in v))
    return tuple(c / ln for c in v)


def visible_vertices(targets, occluders, dirs, cell=0.4, found=None):
    """Number of target vertices that an orthographic viewer looking from each
    direction in ``dirs`` can see past the occluder meshes (z-buffer)."""
    pts = list({p for t in targets for p in t})
    # bounding spheres: cull occluders cheaply per view direction
    tx0 = [min(p[k] for p in pts) for k in range(3)]
    tx1 = [max(p[k] for p in pts) for k in range(3)]
    tc = [(tx0[k] + tx1[k]) / 2.0 for k in range(3)]
    tr = math.sqrt(sum((tx1[k] - tx0[k]) ** 2 for k in range(3))) / 2.0 + 1.0
    spheres = []
    for t in occluders:
        cx = (t[0][0] + t[1][0] + t[2][0]) / 3.0
        cy = (t[0][1] + t[1][1] + t[2][1]) / 3.0
        cz = (t[0][2] + t[1][2] + t[2][2]) / 3.0
        r = max(math.sqrt((p[0] - cx) ** 2 + (p[1] - cy) ** 2 + (p[2] - cz) ** 2) for p in t)
        spheres.append((cx - tc[0], cy - tc[1], cz - tc[2], r + tr, t))
    hits = 0
    for v in dirs:
        ex, ey, ez = _basis(v)
        pr = lambda p: (p[0] * ex[0] + p[1] * ex[1] + p[2] * ex[2], p[0] * ey[0] + p[1] * ey[1] + p[2] * ey[2],
                        p[0] * ez[0] + p[1] * ez[1] + p[2] * ez[2])
        tp = [pr(p) for p in pts]
        y0, y1 = min(p[1] for p in tp) - 1.0, max(p[1] for p in tp) + 1.0
        z0, z1 = min(p[2] for p in tp) - 1.0, max(p[2] for p in tp) + 1.0
        xmin = min(p[0] for p in tp)
        occ = []
        for dx, dy, dz, rr, t in spheres:
            a = dx * ex[0] + dy * ex[1] + dz * ex[2]
            if a < -rr:                                                  # wholly behind the targets
                continue
            b = dx * ey[0] + dy * ey[1] + dz * ey[2]
            c = dx * ez[0] + dy * ez[1] + dz * ez[2]
            if b * b + c * c > rr * rr:                                  # off the target window
                continue
            q = [pr(p) for p in t]
            if max(p[0] for p in q) < xmin or max(p[1] for p in q) < y0 or min(p[1] for p in q) > y1 or                     max(p[2] for p in q) < z0 or min(p[2] for p in q) > z1:
                continue
            occ.append(q)
        # frame the z-buffer on the target window
        occ += [((-1e6, y0, z0), (-1e6, y1, z0), (-1e6, y1, z1)), ((-1e6, y0, z0), (-1e6, y1, z1), (-1e6, y0, z1))]
        u0, w0, nu, nv, c, buf = zbuffer_x(occ, cell)
        for k, (x, y, z) in enumerate(tp):
            i, j = int((y - u0) / c), int((z - w0) / c)
            if not (0 <= i < nu and 0 <= j < nv) or x > buf[j * nu + i] + 0.05:
                hits += 1
                if found is not None:
                    found.append((v, pts[k]))
    return hits


def _sd_box_z(d2, z, z0, z1):
    dz = max(z0 - z, z - z1)
    if d2 <= 0 and dz <= 0:
        return max(d2, dz)
    return math.hypot(max(d2, 0.0), max(dz, 0.0))


def _sd_cyl_y(x, y, z, zc, r, y0, y1):
    rad = math.hypot(x, z - zc) - r
    ax = max(y0 - y, y - y1)
    if rad <= 0 and ax <= 0:
        return max(rad, ax)
    return math.hypot(max(rad, 0.0), max(ax, 0.0))


def steering_sweep_clearance(meshes, lock=21.0, step=2.5):
    """Min distance from the surfaces of ``meshes`` to the steered knuckle
    (body, stub axle, steering arm) and TRUE wheel + tyre Y envelope (19..41 mm from kingpin)
    over +/-lock degrees."""
    zc = P.AXLE_Z - P.CH_TOP
    arm_end = (-P.STEER_ARM, -P.STEER_ARM * math.tan(math.radians(P.ACKERMANN_DEG)))
    R = P.WHEEL_OD / 2.0 + 1.6
    w0 = P.TRACK_HALF - P.WHEEL_W / 2.0 - P.KINGPIN_Y
    w1 = P.TRACK_HALF + P.WHEEL_W / 2.0 - P.KINGPIN_Y
    angs = [math.radians(-lock + k * step) for k in range(int(round(2 * lock / step)) + 1)]
    rot = [(math.cos(a), math.sin(a)) for a in angs]
    cache = {}

    def dist(p):
        r = cache.get(p)
        if r is not None:
            return r
        x, y, z = p
        best = (float("inf"), "")
        s = 1.0 if y > 0 else -1.0
        dx, dy = x - P.FRONT_AXLE_X, s * y - P.KINGPIN_Y               # left-side frame (mirror the right)
        lz = z - P.CH_TOP
        for ca, sa in rot:
            lx, ly = ca * dx + sa * dy, -sa * dx + ca * dy
            if abs(lx) > 40.0 or ly < -25.0 or ly > 60.0:
                continue
            for dd, name in (
                (_sd_box_z(P._sd_rrect(lx, ly, (0.0, 0.0), (6.0, 6.0), 2.5), lz, 0.0, 19.5), "knuckle"),
                (_sd_cyl_y(lx, ly, lz, zc, 5.0, 5.0, 25.0), "stub base"),
                (_sd_cyl_y(lx, ly, lz, zc, 3.425, 25.0, 47.35), "stub axle"),
                (_sd_box_z(P._sd_capsule(lx, ly, (-8.0, 0.0), arm_end, 5.0), lz, 14.5, 19.5), "steering arm"),
                (_sd_cyl_y(lx, ly, lz, zc, R, w0, w1), "wheel + tyre"),
            ):
                if dd < best[0]:
                    best = (dd, name)
        cache[p] = best
        return best

    best = (float("inf"), "")
    for m in meshes:
        for t in m:
            if not any(60.0 < p[0] < 150.0 and abs(p[1]) > 20.0 for p in t):
                continue
            dv = [dist(p) for p in t]
            for d in dv:
                if d[0] < best[0]:
                    best = d
            e = max(math.dist(t[i], t[(i + 1) % 3]) for i in range(3))
            if e <= 1.5 or min(d[0] for d in dv) > e + 3.0:               # face cannot dip closer than its vertices
                continue
            n = int(math.ceil(e / 1.5))
            for i in range(n + 1):
                for j in range(n + 1 - i):
                    u, v = i / n, j / n
                    w = 1.0 - u - v
                    d = dist(tuple(u * t[0][k] + v * t[1][k] + w * t[2][k] for k in range(3)))
                    if d[0] < best[0]:
                        best = d
    return best


def variant_a_checks(asm=None):
    asm = asm or _assembly_dict()
    rows = []
    nb = P.nose_body()
    hatch = P.canopy_hatch()
    # 1) shut line + contour continuity 10 / 11
    gap = min(p[0] for t in nb for p in t) - max(p[0] for t in hatch for p in t)
    dev = 0.0
    w, h, z0 = P._canopy_dims(P.CANOPY_X1)
    for k in range(41):
        t = math.pi / 2 * k / 40.0
        y, z = P._se_point(w, h, t, P.canopy_n(P.CANOPY_X1), z0)
        dev = max(dev, abs(P.nose_skin_z(P.NOSE_X0, y) - z) if y < w - 0.05 else 0.0)
    rows.append(("10 / 11 shut line (X %.1f)" % P.CANOPY_X1, "%.2f mm gap, contour dev %.2f mm" % (gap, dev), "0.30 / <= 0.30",
                 abs(gap - 0.30) < 0.02 and dev <= 0.30))
    # 2) exterior visibility (orthographic z-buffer)
    occ_base = [t for lb, (tris, _m) in asm.items() if lb not in ("glass", "lens", "switch") for t in tris]
    sw = P.switch_v156()
    dirs17 = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (0, 1) if (a, b, c) != (0, 0, 0)]
    vis_sw = visible_vertices(sw, occ_base + P.switch_body_v156(), dirs17)     # the body self-shadows its lever
    rows.append(("V-156-1C25 hidden (17 view dirs, none below)", "%d visible vertices" % vis_sw, "0", vis_sw == 0))
    steer = asm["tie rod + horn"][0]
    occ = [t for lb, (tris, _m) in asm.items() if lb not in ("glass", "lens", "tie rod + horn") for t in tris]
    dirs9 = [(0, 0, 1)] + [(sx, sy * 1.18, 0.78) for sx in (-1, 1) for sy in (-1, 1)] + [(sx, sy, 0.36) for sx in (-1, 1) for sy in (-1, 1)]
    vis_st = visible_vertices(steer, occ, dirs9)
    rows.append(("MG90S horn + tie rod hidden (top + 8x 3/4)", "%d visible vertices" % vis_st, "0", vis_st == 0))
    # 3) steering sweep vs the new skirts / nose / switch
    clr, what = steering_sweep_clearance([P.canopy_hatch(shroud=False), nb, sw, P.switch_pad()])
    rows.append(("+/-20 deg steering sweep vs 10 / 11 + skirts", "%.1f mm (closest: %s)" % (clr, what), ">= 1.0", clr >= 1.0))
    # 4) HC-SR04 + V-156 inside the sealed nose
    worst = (float("inf"), "")
    for name, m in (("HC-SR04 PCB", P.hcsr04_board()), ("transducer cans", P.hcsr04_cans()), ("V-156-1C25", sw)):
        for t in m:
            for x, y, z in t:
                if x >= P.NOSE_X0:
                    zi = P.nose_skin_z(x, y, P.NOSE_TH)
                else:
                    zi = P.canopy_inner_z(x, y) if abs(y) < P.CANOPY_W(x) - P.CANOPY_TH else P.CH_Z0
                if name == "transducer cans":
                    continue                                           # the cans pass through the eye bores by design
                if zi - z < worst[0]:
                    worst = (zi - z, name)
    rows.append(("HC-SR04 PCB / V-156 to inner skin", "%.1f mm (closest: %s)" % worst, ">= 0.5", worst[0] >= 0.5))
    rec, proud = P.eye_bezel_step()
    rows.append(("HC-SR04 eye: bezel vs skin step", "%.1f recess / %.1f proud mm (axis +%.0f deg)" % (rec, proud, P.EYE_TILT),
                 "<= 4.5", max(rec, proud) <= 4.5))
    pre = P.nub_gap()
    strain = 100.0 * 1.5 * P.FLEX_T * (pre + 0.5) / P.FLEX_LEN ** 2
    rows.append(("Flex-lip panel: roller pre-travel / strain", "%.1f mm / %.2f %% at %.1f mm push" % (pre, strain, pre + 0.5), "<= 2.0 %",
                 strain <= 2.0 and 0.2 <= pre <= 1.0))
    # 5) windshield lens port: recessed hood, nothing of the bay visible through it
    sh = P.camera_shroud()
    rim = [p for t in sh for p in t if abs(math.hypot(p[1], p[2] - P.CAM_LENS_Z) - P._shroud_r(p[0])) < 0.02 and
           p[2] >= P.canopy_outer_z(p[0], p[1]) - 0.05]
    wy = max(p[1] for p in rim) - min(p[1] for p in rim)
    x15 = P.CAM_LENS_FRONT_X + (7.5 - P.CAM_SHROUD_CLR - P.CAM_VIEW_R0) / math.tan(math.radians(P.CAM_VIEW_HALF_ANGLE))
    dirs_port = [(1.0, 0.0, 0.10), (1.0, 0.0, 0.35), (1.0, 0.3, 0.2), (1.0, -0.3, 0.2), (1.0, 0.6, 0.45), (1.0, -0.6, 0.45),
                 (0.6, 0.0, 1.0)]
    vis_port = 0
    for lb in ("tie rod + horn", "electronics", "chassis front"):            # yellow / blue / grey bay parts
        bay = [t for t in asm[lb][0] if all(abs(p[1]) < 30.0 and 60.0 < p[0] < 115.0 and p[2] > P.CH_TOP + 1.0 for p in t)]
        occ_port = [t for lb2, (tris, _m) in asm.items() if lb2 not in ("glass", "lens", lb) for t in tris]
        vis_port += visible_vertices(bay, occ_port, dirs_port) if bay else 0
    recess = max(rim, key=lambda p: abs(p[1]))[0] - x15                     # side lip of the mouth to the dia 15 station
    rows.append(("Lens port (mouth %.1f mm): bay seen, 7 views" % wy, "%d vertices; D15 bezel %.1f mm deep"
                 % (vis_port, recess), "0", vis_port == 0))
    fails = [r[0].strip() for r in rows if r[3] is False]
    info = {"shut": gap, "contour_dev": dev, "vis_switch": vis_sw, "vis_steer": vis_st, "sweep": (clr, what),
            "inside": worst, "eye_step": (rec, proud), "flex": (pre, strain), "port": (vis_port, recess, wy)}
    return rows, fails, info


def flap_checks():
    """Kamm flap: flush in cruise, clears the canopy tail through full travel."""
    rows = []
    gap0 = P.CANOPY_X0 - mk.bbox(P.flap_posed(0.0))[1][0]
    gapm = P.CANOPY_X0 - mk.bbox(P.flap_posed(P.FLAP_MAX_DEG))[1][0]
    te0 = mk.bbox([t for t in P.flap_posed(0.0) if min(p[0] for p in t) < P.FLAP_TE_X + 0.5])[1][2]
    tem = mk.bbox([t for t in P.flap_posed(P.FLAP_MAX_DEG) if min(p[0] for p in t) < P.FLAP_TE_X + 3.0])[1][2]
    rows.append(("Kamm flap gap to canopy tail 0 / %.0f deg" % P.FLAP_MAX_DEG, "%.2f / %.2f mm" % (gap0, gapm), ">= 0.3", min(gap0, gapm) >= 0.3))
    rows.append(("Kamm flap trailing-edge lift at %.0f deg" % P.FLAP_MAX_DEG, "+%.1f mm" % (tem - te0), "-", None))
    fails = [r[0].strip() for r in rows if r[3] is False]
    return rows, fails


def run_all_checks(max_dims):
    asm = _assembly_dict()
    msgs, dfails = design_checks()
    arows, afails, ainfo = aero_checks(max_dims, asm)
    prow, pfails, pinfo = packaging_checks(asm)
    frows, ffails = flap_checks()
    mrows, mfails, minfo = modularity_checks(asm)
    vrows, vfails, vinfo = variant_a_checks(asm)
    rrows, rfails, rinfo = retention_checks()
    return {"design": (msgs, dfails), "aero": (arows + frows, afails + ffails, ainfo), "variant": (vrows, vfails, vinfo),
            "packaging": (prow, pfails, pinfo), "modularity": (mrows, mfails, minfo), "retention": (rrows, rfails, rinfo)}


def export_and_verify(write=True):
    """Build, write (optional), read back and verify every STL.  Returns (rows, failures)."""
    lim = P.BED_LIMIT
    failures, rows = [], []
    if write:
        os.makedirs(OUT_DIR, exist_ok=True)
        keep = {f for f, _t, _m, _b in P.PARTS}
        for f in os.listdir(OUT_DIR):                 # drop STLs of retired parts (wing, pylons)
            if f.endswith(".stl") and f not in keep:
                os.remove(os.path.join(OUT_DIR, f))
    for fname, title, _mat, build in P.PARTS:
        path = os.path.join(OUT_DIR, fname)
        if write:
            mk.write_stl(path, mk.place_on_bed(build()), title)
        back = mk.read_stl(path)                     # verify what is actually on disk
        r = mk.mesh_report(back)
        sx, sy, sz = r["size"]
        mxx, mxy, mxz = r["max"]
        problems = []
        if r["triangles"] <= 0:
            problems.append("no triangles")
        if not r["finite"]:
            problems.append("NaN/Inf coordinates")
        if not r["volume"] > 0:
            problems.append("non-positive volume %.3f" % r["volume"])
        if r["degenerate"]:
            problems.append("%d degenerate facets" % r["degenerate"])
        if r["open_edges"]:
            problems.append("%d open edges" % r["open_edges"])
        if min(r["min"]) < -1e-3:
            problems.append("below bed origin")
        if not (mxx <= lim[0] and mxy <= lim[1] and mxz <= lim[2]):
            problems.append("exceeds %gx%gx%g envelope (%.1f x %.1f x %.1f)" % (lim + (mxx, mxy, mxz)))
        if problems:
            failures.append((fname, problems))
        rows.append((fname, r["triangles"], sx, sy, sz, r["volume"] / 1000.0, os.path.getsize(path), problems))
    return rows, failures


def _print_table(title, rows):
    print("\n" + title)
    print("  %-44s %-40s %-16s %s" % ("metric", "measured", "target", "result"))
    for name, val, target, ok in rows:
        print("  %-44s %-40s %-16s %s" % (name, val, target, "-" if ok is None else ("PASS" if ok else "FAIL")))


def main():
    t0 = time.time()
    lim = P.BED_LIMIT
    rows, failures = export_and_verify(write=True)
    w = max(len(r[0]) for r in rows)
    print("fpv-supercar STL export  ->  %s" % os.path.relpath(OUT_DIR, os.getcwd()))
    print("Elegoo Neptune 4 envelope check: every part must fit %g x %g x %g mm\n" % lim)
    print("%-*s %8s %26s %9s %9s  %s" % (w, "file", "tris", "size X x Y x Z (mm)", "vol cm3", "bytes", "checks"))
    for fname, n, sx, sy, sz, vol, size, problems in rows:
        dims = "%6.1f x %6.1f x %6.1f" % (sx, sy, sz)
        print("%-*s %8d %26s %9.1f %9d  %s" % (w, fname, n, dims, vol, size, "FAIL: " + "; ".join(problems) if problems else "OK"))
    max_dims = tuple(max(r[k] for r in rows) for k in (2, 3, 4))
    res = run_all_checks(max_dims)
    msgs, dfails = res["design"]
    print("\nDrivetrain / layout checks")
    for m in msgs + dfails:
        print("  " + m)
    _print_table("Aerodynamic + ground-effect DoD metrics", res["aero"][0])
    _print_table("Packaging + FPV camera", res["packaging"][0])
    _print_table("Modularity: tool-free snap-fit covers", res["modularity"][0])
    _print_table("Variant A: sealed nose, hidden switch, boxed steering, lens port", res["variant"][0])
    _print_table("Measured-hardware retention: snap cradles, 18650 saddle, ESC / UBEC edge cradles", res["retention"][0])
    dt = time.time() - t0
    print("\n%d parts, %d triangles, %.2f s" % (len(rows), sum(r[1] for r in rows), dt))
    for f in dfails:
        failures.append(("design", [f]))
    for key in ("aero", "packaging", "modularity", "variant", "retention"):
        for f in res[key][1]:
            failures.append((key, [f]))
    if failures:
        print("\nVERIFICATION FAILED:")
        for fname, problems in failures:
            print("  %s: %s" % (fname, "; ".join(problems)))
        return 1
    print("All checks passed: STLs finite, positive volume, watertight, <= %g x %g x %g mm; gear clearance, "
          "aero / ground-effect, packaging, snap-fit modularity and measured-hardware retention DoD met." % lim)
    return 0


if __name__ == "__main__":
    sys.exit(main())
