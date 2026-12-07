#!/usr/bin/env python3
"""Render PNG previews of the fpv-supercar CAD suite (Pillow only, no numpy).

    python cad/generate_stl.py        # first, writes cad/stl/*.stl
    python cad/render_previews.py     # writes docs/images/*.png

Every image is rendered from the real CAD geometry (``parts.py`` in the car
frame; the parts contact sheet loads the exported STL files from disk), no
AI imagery.  The software renderer smooth-shades (Gouraud/Phong-style): each
triangle corner gets a normal averaged over its neighbours wherever the
dihedral angle is below 38 deg (sharper edges stay crisp), triangles are
subdivided with interpolated normals, depth-sorted (painter's algorithm)
and lit by a studio rig - key / fill / rim lights with Blinn-Phong
highlights plus a Fresnel-weighted reflection of an overhead softbox and a
horizon band.  Soft ground contact shadows, a mirrored floor reflection and
supersampled anti-aliasing finish the stage.  Internal touching faces of
overlapping shells are culled so they never show as seam lines.

Outputs: supercar_assembled_iso, supercar_assembled_side_top,
parts_exploded_grid, controller_preview, aero_dod_report, and the social
renders supercar_story_9x16 (1080 x 1920) and supercar_social_16x9
(1920 x 1080).
"""
import math
import os
import sys
import time
from multiprocessing import Pool

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import meshkit as mk  # noqa: E402
import parts as P     # noqa: E402

REPO = os.path.dirname(HERE)
IMG_DIR = os.path.join(REPO, "docs", "images")
STL_DIR = os.path.join(HERE, "stl")

# base colour (sRGB), specular strength, shininess, emissive, depth bias (mm)
MATERIALS = {
    "chassis": ((62, 67, 78), 0.25, 24, False, 0.0),
    "drive": ((84, 92, 108), 0.30, 30, False, 0.0),
    "gear": ((246, 142, 28), 0.35, 40, False, 0.0),
    "pinion": ((252, 196, 64), 0.50, 50, False, 0.0),
    "bearing": ((236, 204, 96), 0.40, 40, False, 0.0),
    "axle": ((196, 199, 206), 0.60, 60, False, 0.0),
    "wheel": ((206, 210, 218), 0.55, 50, False, 0.0),
    "rubber": ((30, 30, 33), 0.10, 12, False, 0.0),
    "steer": ((255, 132, 10), 0.35, 40, False, 0.0),
    "aero": ((206, 18, 36), 0.55, 60, False, 0.0),
    "aero_dark": ((38, 40, 47), 0.50, 55, False, 0.0),
    "glass": ((20, 26, 36), 0.90, 90, False, -4.0),
    "metal": ((172, 178, 186), 0.70, 60, False, 0.0),
    "motor_red": ((214, 42, 42), 0.50, 40, False, -0.5),
    "battery": ((44, 48, 58), 0.30, 30, False, 0.0),
    "pcb": ((28, 104, 206), 0.35, 40, False, 0.0),
    "black": ((24, 24, 27), 0.40, 40, False, 0.0),
    "ctrl": ((48, 54, 66), 0.30, 30, False, 0.0),
    "ctrl_lid": ((0, 150, 162), 0.40, 40, False, 0.0),
    "display": ((14, 14, 18), 0.80, 80, False, 0.0),
    "led": ((255, 50, 36), 0.0, 1, True, -0.6),
    "lens": ((34, 64, 112), 0.95, 120, False, -0.5),
    "mesh": ((58, 61, 68), 0.30, 30, False, 0.0),
    "ctrl_bezel": ((240, 128, 24), 0.40, 40, False, 0.0),
    "sky": ((92, 156, 226), 0.0, 1, True, -1.5),
    "ground": ((62, 122, 72), 0.0, 1, True, -1.5),
    "road": ((70, 72, 82), 0.0, 1, True, -1.9),
    "hud": ((140, 255, 170), 0.0, 1, True, -2.3),
}
EMISSIVE = {k for k, v in MATERIALS.items() if v[3]}

LIGHTS = [  # direction toward the light, intensity
    ((0.45, -0.35, 1.0), 0.78),
    ((-0.85, -0.55, 0.35), 0.30),
    ((-0.40, 0.90, 0.55), 0.30),
]
SUN = (0.35, -0.25, 1.0)


def _norm(v):
    ln = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / ln, v[1] / ln, v[2] / ln) if ln else (0.0, 0.0, 1.0)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


LIGHTS = [(_norm(d), i) for d, i in LIGHTS]
SUN = _norm(SUN)


_FONT_NAMES = {
    "regular": ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Helvetica.ttf"],
    "bold": ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Helvetica-Bold.ttf"],
    "black": ["seguibl.ttf", "ariblk.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
    "light": ["segoeuil.ttf", "segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"],
    "semibold": ["seguisb.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
}
_FONT_CACHE = {}


def font(size, bold=False, style=None):
    style = style or ("bold" if bold else "regular")
    k = (size, style)
    if k in _FONT_CACHE:
        return _FONT_CACHE[k]
    f = None
    for n in _FONT_NAMES[style]:
        try:
            f = ImageFont.truetype(n, size)
            break
        except OSError:
            pass
    if f is None:
        try:
            f = ImageFont.load_default(size=size)
        except TypeError:
            f = ImageFont.load_default()
    _FONT_CACHE[k] = f
    return f


# --------------------------------------------------------------------------
# Mesh preparation: normals, crease edges, subdivision for depth sorting
# --------------------------------------------------------------------------
def drop_internal_pairs(tris):
    """Remove coincident, opposite-facing triangle pairs (where two closed
    shells of one part touch face to face); they are internal to the solid."""
    key = lambda p: (round(p[0], 3), round(p[1], 3), round(p[2], 3))
    seen = {}
    for i, t in enumerate(tris):
        seen.setdefault(frozenset(key(p) for p in t), []).append(i)
    drop = set()
    for ids in seen.values():
        if len(ids) < 2:
            continue
        for i in ids:
            for j in ids:
                if i < j and i not in drop and j not in drop:
                    ka = [key(p) for p in tris[i]]
                    kb = [key(p) for p in tris[j]]
                    k = kb.index(ka[0]) if ka[0] in kb else -1
                    if k >= 0 and kb[(k + 1) % 3] == ka[2]:      # reversed winding
                        drop.update((i, j))
    tris = [t for i, t in enumerate(tris) if i not in drop]
    return drop_touching_caps(tris)


def drop_touching_caps(tris):
    """Remove coplanar, opposite-facing faces that overlap (end caps of
    overlapping wall patches, differently triangulated): they are internal
    and would otherwise show as dotted seams in the painter's sort."""
    planes = {}
    for i, (a, b, c) in enumerate(tris):
        n = _norm(_cross((b[0] - a[0], b[1] - a[1], b[2] - a[2]), (c[0] - a[0], c[1] - a[1], c[2] - a[2])))
        k = (round(n[0], 3) + 0.0, round(n[1], 3) + 0.0, round(n[2], 3) + 0.0,
             round(n[0] * a[0] + n[1] * a[1] + n[2] * a[2], 2) + 0.0)
        planes.setdefault(k, []).append(i)
    drop = set()
    for (nx, ny, nz, off), ids in planes.items():
        opp = planes.get((-nx + 0.0, -ny + 0.0, -nz + 0.0, -off + 0.0))
        if not opp:
            continue
        n = (nx, ny, nz)
        u = _norm(_cross(n, (0.0, 0.0, 1.0) if abs(nz) < 0.9 else (1.0, 0.0, 0.0)))
        v = _cross(n, u)
        to2 = lambda p: (p[0] * u[0] + p[1] * u[1] + p[2] * u[2], p[0] * v[0] + p[1] * v[1] + p[2] * v[2])
        o2 = [[to2(p) for p in tris[j]] for j in opp]
        for i in ids:
            q = [to2(p) for p in tris[i]]
            cx, cy = (q[0][0] + q[1][0] + q[2][0]) / 3.0, (q[0][1] + q[1][1] + q[2][1]) / 3.0
            for (ax, ay), (bx, by), (qx, qy) in o2:
                d1 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
                d2 = (qx - bx) * (cy - by) - (qy - by) * (cx - bx)
                d3 = (ax - qx) * (cy - qy) - (ay - qy) * (cx - qx)
                if (d1 >= 0 and d2 >= 0 and d3 >= 0) or (d1 <= 0 and d2 <= 0 and d3 <= 0):
                    drop.add(i)
                    break
    return [t for i, t in enumerate(tris) if i not in drop]


CREASE_DEG = 38.0                   # normals are averaged across edges flatter than this


class Prepped(object):
    """One material group: triangles, smooth per-corner normals (averaged
    over neighbours within CREASE_DEG), feature edges and the render facets
    (triangles subdivided to ``max_edge`` mm, normals interpolated)."""

    def __init__(self, tris, mat, max_edge):
        self.mat = mat
        tris = [t for t in drop_internal_pairs(tris)]
        self.tris = tris
        self.normals, self.cent, areas = [], [], []
        for a, b, c in tris:
            n = _cross((b[0] - a[0], b[1] - a[1], b[2] - a[2]), (c[0] - a[0], c[1] - a[1], c[2] - a[2]))
            areas.append(math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]))
            self.normals.append(_norm(n))
            self.cent.append(((a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3, (a[2] + b[2] + c[2]) / 3))

        def key(p):
            return (round(p[0], 3), round(p[1], 3), round(p[2], 3))
        # ---- smooth corner normals (crease-angle rule)
        vt = {}
        for ti, t in enumerate(tris):
            for p in t:
                vt.setdefault(key(p), []).append(ti)
        cos_c = math.cos(math.radians(CREASE_DEG))
        self.vn = []
        for ti, t in enumerate(tris):
            n0 = self.normals[ti]
            cn = []
            for p in t:
                sx = sy = sz = 0.0
                for tj in vt[key(p)]:
                    nj = self.normals[tj]
                    if nj[0] * n0[0] + nj[1] * n0[1] + nj[2] * n0[2] >= cos_c:
                        w = areas[tj]
                        sx += nj[0] * w
                        sy += nj[1] * w
                        sz += nj[2] * w
                cn.append(_norm((sx, sy, sz)) if sx or sy or sz else n0)
            self.vn.append(cn)
        # ---- edges: manifold feature edges only (no seams on shell overlaps)
        emap = {}
        self.edge_tris = []
        counts = []
        tri_e = []
        for ti, (a, b, c) in enumerate(tris):
            ka, kb, kc = key(a), key(b), key(c)
            ids = []
            for p, q in ((ka, kb), (kb, kc), (kc, ka)):
                k = (p, q) if p < q else (q, p)
                e = emap.get(k)
                if e is None:
                    e = len(self.edge_tris)
                    emap[k] = e
                    self.edge_tris.append([ti, -1])
                    counts.append(1)
                else:
                    counts[e] += 1
                    if self.edge_tris[e][1] < 0:
                        self.edge_tris[e][1] = ti
                ids.append(e)
            tri_e.append(ids)
        cos_lim = math.cos(math.radians(60.0))
        self.manifold = [counts[e] == 2 and t2 >= 0 for e, (t1, t2) in enumerate(self.edge_tris)]
        self.static = []
        for e, (t1, t2) in enumerate(self.edge_tris):
            if not self.manifold[e]:
                self.static.append(False)
            else:
                n1, n2 = self.normals[t1], self.normals[t2]
                self.static.append(n1[0] * n2[0] + n1[1] * n2[1] + n1[2] * n2[2] < cos_lim)
        # ---- render facets: subdivide, carrying the corner normals
        L2s = max_edge * max_edge
        L2f = max(max_edge, min(4.0 * max_edge, 4.0)) ** 2               # flat faces only need depth-sort sized facets
        sub = []
        for ti, (a, b, c) in enumerate(tris):
            e = tri_e[ti]
            na, nb, nc = self.vn[ti]
            n0 = self.normals[ti]
            flat = min(na[0] * n0[0] + na[1] * n0[1] + na[2] * n0[2], nb[0] * n0[0] + nb[1] * n0[1] + nb[2] * n0[2],
                       nc[0] * n0[0] + nc[1] * n0[1] + nc[2] * n0[2]) > 0.9995
            L2 = L2f if flat else L2s
            stack = [(a, b, c, na, nb, nc, e[0], e[1], e[2])]
            while stack:
                a, b, c, na, nb, nc, ea, eb, ec = stack.pop()
                dab = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2
                dbc = (b[0] - c[0]) ** 2 + (b[1] - c[1]) ** 2 + (b[2] - c[2]) ** 2
                dca = (c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2 + (c[2] - a[2]) ** 2
                m = max(dab, dbc, dca)
                if m <= L2:
                    sub.append((a, b, c, _norm((na[0] + nb[0] + nc[0], na[1] + nb[1] + nc[1], na[2] + nb[2] + nc[2])),
                                ea, eb, ec, ti))
                elif m == dab:
                    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)
                    nm = _norm((na[0] + nb[0], na[1] + nb[1], na[2] + nb[2]))
                    stack.append((a, mid, c, na, nm, nc, ea, -1, ec))
                    stack.append((mid, b, c, nm, nb, nc, ea, eb, -1))
                elif m == dbc:
                    mid = ((b[0] + c[0]) / 2, (b[1] + c[1]) / 2, (b[2] + c[2]) / 2)
                    nm = _norm((nb[0] + nc[0], nb[1] + nc[1], nb[2] + nc[2]))
                    stack.append((a, b, mid, na, nb, nm, ea, eb, -1))
                    stack.append((a, mid, c, na, nm, nc, -1, eb, ec))
                else:
                    mid = ((c[0] + a[0]) / 2, (c[1] + a[1]) / 2, (c[2] + a[2]) / 2)
                    nm = _norm((nc[0] + na[0], nc[1] + na[1], nc[2] + na[2]))
                    stack.append((a, b, mid, na, nb, nm, ea, -1, ec))
                    stack.append((mid, b, c, nm, nb, nc, -1, eb, ec))
        self.sub = sub


def prep_all(objects, max_edge):
    return [Prepped(tris, mat, max_edge) for _label, tris, mat in objects]


# --------------------------------------------------------------------------
# Camera + renderer
# --------------------------------------------------------------------------
def all_points(preps):
    for p in preps:
        for t in p.tris:
            for v in t:
                yield v


def scene_bbox(preps):
    mn = [float("inf")] * 3
    mx = [-float("inf")] * 3
    for v in all_points(preps):
        for k in range(3):
            mn[k] = min(mn[k], v[k])
            mx[k] = max(mx[k], v[k])
    return mn, mx


def camera(preps, direction, ortho=False, persp=2.4, target=None, up=(0.0, 0.0, 1.0)):
    mn, mx = scene_bbox(preps)
    c = target or tuple((mn[k] + mx[k]) / 2 for k in range(3))
    diag = math.sqrt(sum((mx[k] - mn[k]) ** 2 for k in range(3)))
    d = _norm(direction)
    eye = tuple(c[k] + d[k] * diag * persp for k in range(3))
    f = (-d[0], -d[1], -d[2])
    r = _norm(_cross(f, up))
    u = _cross(r, f)
    return {"eye": eye, "r": r, "u": u, "f": f, "ortho": ortho}


def _projector(cam):
    ex, ey, ez = cam["eye"]
    rx, ry, rz = cam["r"]
    ux, uy, uz = cam["u"]
    fx, fy, fz = cam["f"]
    if cam["ortho"]:
        def proj(p):
            dx, dy, dz = p[0] - ex, p[1] - ey, p[2] - ez
            return (dx * rx + dy * ry + dz * rz, dx * ux + dy * uy + dz * uz, dx * fx + dy * fy + dz * fz)
    else:
        def proj(p):
            dx, dy, dz = p[0] - ex, p[1] - ey, p[2] - ez
            w = dx * fx + dy * fy + dz * fz
            return ((dx * rx + dy * ry + dz * rz) / w, (dx * ux + dy * uy + dz * uz) / w, w)
    return proj


def fit_view(preps, cam, W, H, margin=0.06, extra=()):
    proj = _projector(cam)
    xs, ys = [], []
    for v in list(all_points(preps)) + list(extra):
        x, y, _ = proj(v)
        xs.append(x)
        ys.append(y)
    bw, bh = max(xs) - min(xs), max(ys) - min(ys)
    s = min(W * (1 - 2 * margin) / bw, H * (1 - 2 * margin) / bh)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    return s, W / 2 - s * cx, H / 2 + s * cy


# studio lighting: key softbox front-left-above, fill, two rim lights; an
# overhead softbox strip + horizon band in the reflection environment
STAGES = {
    "light": {"amb": (0.30, 0.12), "env_top": 1.00, "env_hor": 0.55, "env_floor": 0.30, "spec": 1.0,
              "bg": ((247, 248, 251), (214, 219, 228)), "shadow": (70, 76, 90)},
    "dark": {"amb": (0.20, 0.14), "env_top": 1.00, "env_hor": 0.28, "env_floor": 0.06, "spec": 1.15,
             "bg": ((44, 51, 63), (13, 15, 20)), "shadow": (4, 5, 8)},
}


def _env(r, st):
    """Studio environment radiance (0..1) seen along reflected direction r."""
    z = r[2]
    if z > 0.0:
        soft = max(0.0, min(1.0, (z - 0.55) / 0.25))                     # overhead softbox
        band = math.exp(-((z - 0.12) / 0.07) ** 2)                       # bright horizon band (wall lights)
        return st["env_top"] * soft * soft + st["env_hor"] * band + 0.10 * z
    return st["env_floor"] * max(0.0, 1.0 + z * 2.0)


def _shade(mat, n, vdir, st=None):
    st = st or STAGES["light"]
    base, ks, shin, emit, _bias = MATERIALS[mat]
    if emit:
        return base
    nx, ny, nz = n
    ndv = nx * vdir[0] + ny * vdir[1] + nz * vdir[2]
    if ndv < 0.0:                                                        # smooth normal turned past the silhouette
        nx, ny, nz = nx - ndv * vdir[0], ny - ndv * vdir[1], nz - ndv * vdir[2]
        ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        nx, ny, nz = nx / ln, ny / ln, nz / ln
        ndv = 0.0
    a0, a1 = st["amb"]
    amb = a0 + a1 * nz
    dif = 0.0
    spec = 0.0
    for (lx, ly, lz), inten in LIGHTS:
        d = nx * lx + ny * ly + nz * lz
        if d > 0:
            dif += d * inten
            hx, hy, hz = _norm((lx + vdir[0], ly + vdir[1], lz + vdir[2]))
            s = nx * hx + ny * hy + nz * hz
            if s > 0:
                spec += ks * inten * s ** shin
    # glossy reflection of the studio (Schlick Fresnel)
    rx, ry, rz = 2 * ndv * nx - vdir[0], 2 * ndv * ny - vdir[1], 2 * ndv * nz - vdir[2]
    f0 = 0.04 + 0.5 * max(0.0, ks - 0.5)
    fres = f0 + (1.0 - f0) * (1.0 - ndv) ** 5
    refl = ks * fres * _env((rx, ry, rz), st) * 1.6
    k = amb + dif * (1.0 - 0.35 * ks * fres)
    add = 255.0 * (spec * 0.85 * st["spec"] + refl)
    return (max(0, min(255, int(base[0] * k + add))), max(0, min(255, int(base[1] * k + add))),
            max(0, min(255, int(base[2] * k + add))))


def background(W, H, top=(247, 248, 251), bottom=(214, 219, 228)):
    grad = Image.linear_gradient("L").resize((W, H))
    return ImageOps.colorize(grad, top, bottom).convert("RGB")


def _facets(preps, cam, scr, st, mirror=False, lines=True, lw=1):
    """Visible render facets as (depth, pa, pb, pc, colour, edge flags, height)."""
    ortho = cam["ortho"]
    eye = cam["eye"]
    vf = (-cam["f"][0], -cam["f"][1], -cam["f"][2])
    polys = []
    for pr in preps:
        if mirror and (pr.mat == "glass" and False):
            continue
        bias = MATERIALS[pr.mat][4]
        facing = []
        for n, c in zip(pr.normals, pr.cent):
            if mirror:
                n, c = (n[0], n[1], -n[2]), (c[0], c[1], -c[2])
            vdir = vf if ortho else _norm((eye[0] - c[0], eye[1] - c[1], eye[2] - c[2]))
            facing.append(n[0] * vdir[0] + n[1] * vdir[1] + n[2] * vdir[2] > 0)
        edraw = None
        if lines:
            edraw = [pr.manifold[e] and (pr.static[e] or facing[t1] != facing[t2])
                     for e, (t1, t2) in enumerate(pr.edge_tris)]
        cache = {}
        for a, b, c, n, ea, eb, ec, ti in pr.sub:
            if not facing[ti]:
                continue
            if mirror:
                a, b, c, n = (a[0], a[1], -a[2]), (b[0], b[1], -b[2]), (c[0], c[1], -c[2]), (n[0], n[1], -n[2])
            pa = cache.get(a)
            if pa is None:
                pa = cache[a] = scr(a)
            pb = cache.get(b)
            if pb is None:
                pb = cache[b] = scr(b)
            pc = cache.get(c)
            if pc is None:
                pc = cache[c] = scr(c)
            cx, cy, cz = (a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0, (a[2] + b[2] + c[2]) / 3.0
            vdir = vf if ortho else _norm((eye[0] - cx, eye[1] - cy, eye[2] - cz))
            col = _shade(pr.mat, n, vdir, st)
            fl = (ea >= 0 and edraw[ea], eb >= 0 and edraw[eb], ec >= 0 and edraw[ec]) if lines else None
            polys.append(((pa[2] + pb[2] + pc[2]) / 3.0 + bias, (pa[0], pa[1]), (pb[0], pb[1]), (pc[0], pc[1]), col, fl,
                          abs(cz)))
    polys.sort(key=lambda t: -t[0])
    return polys


def _paint(draw, polys, lw, mask=None, fade=None):
    for _d, pa, pb, pc, col, fl, h in polys:
        draw.polygon((pa, pb, pc), fill=col, outline=col)
        if mask is not None:
            v = int(255 * max(0.0, 1.0 - h / fade) ** 1.6)
            mask.polygon((pa, pb, pc), fill=v, outline=v)
        if fl and (fl[0] or fl[1] or fl[2]):
            lc = (int(col[0] * 0.55), int(col[1] * 0.55), int(col[2] * 0.55))
            if fl[0]:
                draw.line((pa, pb), fill=lc, width=lw)
            if fl[1]:
                draw.line((pb, pc), fill=lc, width=lw)
            if fl[2]:
                draw.line((pc, pa), fill=lc, width=lw)


def render(preps, cam, W, H, ss=2, fit=None, bg=None, shadow=True, lines=True, margin=0.06, stage="light",
           reflect=0.0, floor_z=0.0):
    """Render prepared meshes.  ``fit`` = (scale, ox, oy) in output pixels.
    ``reflect`` > 0 mirrors the car in a glossy floor at ``floor_z``."""
    st = STAGES[stage]
    Ws, Hs = W * ss, H * ss
    if fit is None:
        fit = fit_view(preps, cam, W, H, margin)
    s, ox, oy = fit[0] * ss, fit[1] * ss, fit[2] * ss
    proj = _projector(cam)
    img = (bg.resize((Ws, Hs)) if bg is not None else background(Ws, Hs, *st["bg"]))

    def scr(p):
        x, y, w = proj(p)
        return ox + s * x, oy - s * y, w
    lw = max(1, int(round(ss * 0.8)))
    if reflect > 0.0:
        layer = Image.new("RGB", (Ws, Hs), (0, 0, 0))
        mask = Image.new("L", (Ws, Hs), 0)
        shifted = [p for p in preps if p.mat not in EMISSIVE]
        polys = _facets(shifted, cam, lambda p: scr((p[0], p[1], p[2] + 2 * floor_z)), st, mirror=True, lines=False)
        _paint(ImageDraw.Draw(layer), polys, lw, ImageDraw.Draw(mask), 46.0)
        layer = layer.filter(ImageFilter.GaussianBlur(1.2 * ss))
        mask = mask.filter(ImageFilter.GaussianBlur(2.0 * ss)).point(lambda v, a=reflect: int(v * a))
        img = Image.composite(layer, img, mask)
    if shadow:
        sw = W / 2400.0 * ss
        for sun, blur, alpha, zmax in ((SUN, 26, 0.34, 1e9), ((0.0, 0.0, 1.0), 9, 0.42, 1e9), ((0.0, 0.0, 1.0), 2.5, 0.55, 6.0)):
            mask = Image.new("L", (Ws, Hs), 0)
            md = ImageDraw.Draw(mask)
            sx, sy, sz = sun
            for pr in preps:
                if pr.mat == "glass" or pr.mat in EMISSIVE:
                    continue
                for tri in pr.tris:
                    if min(p[2] for p in tri) - floor_z > zmax:
                        continue
                    pts = []
                    for p in tri:
                        h = max(p[2] - floor_z, 0.0) / sz
                        q = scr((p[0] - sx * h, p[1] - sy * h, floor_z))
                        pts.append((q[0], q[1]))
                    md.polygon(pts, fill=255)
            mask = mask.filter(ImageFilter.GaussianBlur(max(1.0, blur * sw * 2)))
            mask = mask.point(lambda v, a=alpha: int(v * a))
            img = Image.composite(Image.new("RGB", (Ws, Hs), st["shadow"]), img, mask)
    polys = _facets(preps, cam, scr, st, lines=lines)
    _paint(ImageDraw.Draw(img), polys, lw)
    return img.resize((W, H), Image.LANCZOS)


# --------------------------------------------------------------------------
# Images
# --------------------------------------------------------------------------
LEGEND = [("aero", "Teardrop hatch + Kamm cover / nose / skirts / flap"), ("aero_dark", "Venturi diffuser 13°"),
          ("chassis", "Chassis + Venturi keels"), ("drive", "Drive mount + flap bracket"), ("gear", "M1.0 gears (5 mm ground clearance)"),
          ("steer", "Ackermann steering"), ("wheel", "54 mm wheels"), ("pcb", "Electronics (ref.)"),
          ("metal", "Motor / sensors (ref.)"), ("lens", "FPV camera in the windshield")]


def _text(draw, xy, text, size, bold=False, fill=(28, 32, 40), anchor="la"):
    draw.text(xy, text, font=font(size, bold), fill=fill, anchor=anchor)


def _legend(img, x, y, items, size=26):
    d = ImageDraw.Draw(img)
    for i, (mat, label) in enumerate(items):
        col = MATERIALS[mat][0]
        yy = y + i * int(size * 1.55)
        d.rounded_rectangle((x, yy, x + size, yy + size), radius=6, fill=col, outline=(30, 30, 30))
        _text(d, (x + size + 14, yy + size // 2), label, size - 2, anchor="lm", fill=(40, 46, 58))


def hero_iso(objs_prepped, path):
    W, H = 2400, 1500
    cam = camera(objs_prepped, (1.0, -1.18, 0.78), persp=2.6)
    fit = fit_view(objs_prepped, cam, W, H, margin=0.0)
    s, ox, oy = fit
    s *= 0.80
    ox = W * 0.56 - (W / 2 - ox) * 0.80
    oy = H * 0.52 - (H / 2 - oy) * 0.80
    img = render(objs_prepped, cam, W, H, ss=2, fit=(s, ox, oy), reflect=0.20, lines=False)
    d = ImageDraw.Draw(img)
    _text(d, (70, 60), "FPV SUPERCAR  ·  1:12 MODULAR PLA BUILD", 58, True)
    _text(d, (72, 134), "Variant A sealed nose: flush HC-SR04 eyes, hidden V-156 bump switch  ·  62 mm teardrop + Kamm tail  ·  "
          "Venturi underbody  ·  snap-fit hatch", 28, fill=(70, 78, 92))
    _legend(img, 72, H - len(LEGEND) * 40 - 60, LEGEND)
    _text(d, (W - 70, H - 60), "M1.0 14T/42T (3:1) · A2212 / RS2205 · 608zz pockets · every part ≤ 200×200×240 mm",
          26, fill=(70, 78, 92), anchor="rs")
    img.save(path, optimize=True)


def _dim(d, p0, p1, label, size=28, col=(40, 46, 58), offset=(0, 0), vertical=False):
    d.line((p0, p1), fill=col, width=3)
    for p in (p0, p1):
        if vertical:
            d.line(((p[0] - 12, p[1]), (p[0] + 12, p[1])), fill=col, width=3)
        else:
            d.line(((p[0], p[1] - 12), (p[0], p[1] + 12)), fill=col, width=3)
    mid = ((p0[0] + p1[0]) / 2 + offset[0], (p0[1] + p1[1]) / 2 + offset[1])
    tw = d.textlength(label, font=font(size, True))
    d.rectangle((mid[0] - tw / 2 - 10, mid[1] - size * 0.7, mid[0] + tw / 2 + 10, mid[1] + size * 0.7), fill=(244, 246, 250))
    _text(d, mid, label, size, True, fill=col, anchor="mm")


INSET_PARTS = ("spur 42T", "pinion", "axle", "bushings", "motor", "motor band", "diffuser")


def _spur_inset(canvas, at, size):
    """Magnified side view of the rear drive with the wheels hidden: shows the
    M1.0 42T spur tip, its 5 mm gap to the ground and the tyre outline."""
    w, h = size
    objs = [o for o in P.assembly() if o[0] in INSET_PARTS]
    preps = prep_all(objs, 3.0)
    cam = camera(preps, (0.0, -1.0, 0.0), ortho=True)
    proj = _projector(cam)
    cx = P.REAR_AXLE_X
    s = (h - 90) / 62.0
    vx, vy, _ = proj((cx, 0.0, 0.0))
    fit = (s, w / 2 - s * vx, h - 40 + s * vy)
    img = render(preps, cam, w, h, ss=2, fit=fit, bg=background(w, h, (252, 253, 254), (236, 239, 245)), shadow=False)
    d = ImageDraw.Draw(img)
    scr = lambda x, z: _screen(cam, fit, (x, 0.0, z))
    g0, g1 = scr(cx - 45, 0.0), scr(cx + 45, 0.0)
    d.line((g0, g1), fill=(120, 128, 142), width=3)
    c = scr(cx, P.AXLE_Z)
    r = s * (P.WHEEL_OD / 2.0 + 1.6)
    for k in range(0, 360, 8):                                  # dashed tyre outline
        a0, a1 = math.radians(k), math.radians(k + 4)
        d.line(((c[0] + r * math.cos(a0), c[1] - r * math.sin(a0)), (c[0] + r * math.cos(a1), c[1] - r * math.sin(a1))),
               fill=(90, 96, 110), width=2)
    clr = P.AXLE_Z - P.MODULE * (P.SPUR_TEETH + 2) / 2.0
    tip = scr(cx, clr)
    xd = tip[0] + 70
    d.line(((tip[0] - 6, tip[1]), (xd + 10, tip[1])), fill=(200, 40, 40), width=2)
    d.line(((xd, tip[1]), (xd, g0[1])), fill=(200, 40, 40), width=3)
    for yy in (tip[1], g0[1]):
        d.line(((xd - 8, yy), (xd + 8, yy)), fill=(200, 40, 40), width=3)
    _text(d, (xd + 14, (tip[1] + g0[1]) / 2), "%.1f mm" % clr, 24, True, fill=(200, 40, 40), anchor="lm")
    _text(d, (14, 12), "REAR DRIVE (wheels hidden)", 22, True)
    _text(d, (14, 40), "M%.1f 14T/%dT · tyre outline dashed" % (P.MODULE, P.SPUR_TEETH), 20, fill=(76, 84, 98))
    frame = Image.new("RGB", (w + 4, h + 4), (40, 46, 58))
    frame.paste(img, (2, 2))
    canvas.paste(frame, at)


def _callout(d, tip, at, label, size=26, col=(40, 46, 58)):
    d.line((at, tip), fill=col, width=3)
    d.ellipse((tip[0] - 7, tip[1] - 7, tip[0] + 7, tip[1] + 7), fill=col)
    tw = d.textlength(label, font=font(size, True))
    x0 = at[0] - tw / 2 - 12
    d.rounded_rectangle((x0, at[1] - size * 0.8, x0 + tw + 24, at[1] + size * 0.8), radius=8, fill=(250, 251, 253), outline=col, width=2)
    _text(d, (at[0], at[1]), label, size, True, fill=col, anchor="mm")


def _screen(cam, fit, p):
    x, y, _w = _projector(cam)(p)
    return fit[1] + fit[0] * x, fit[2] - fit[0] * y


def side_top(objs_prepped, path):
    W, H = 2400, 1900
    mn, mx = scene_bbox(objs_prepped)
    L, Wd, Ht = mx[0] - mn[0], mx[1] - mn[1], mx[2] - 0.0
    panel_h, y_side, y_top = 860, 120, 120 + 860 + 40
    s = min((W - 520) / L, (panel_h - 230) / max(Ht, Wd))
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    canvas = background(W, H)
    # side view: camera on the -Y side, nose to the right, ground at 70 % panel height
    cam = camera(objs_prepped, (0.0, -1.0, 0.0), ortho=True)
    vx, vy, _ = _projector(cam)((cx, 0.0, 0.0))
    fit = (s, W / 2 - s * vx, panel_h * 0.70 + s * vy)
    canvas.paste(render(objs_prepped, cam, W, panel_h, ss=2, fit=fit, bg=background(W, panel_h), shadow=False, reflect=0.12),
                 (0, y_side))
    d = ImageDraw.Draw(canvas)
    sp = lambda p: (lambda q: (q[0], q[1] + y_side))(_screen(cam, fit, p))
    g0, g1 = sp((mn[0] - 12, 0, 0)), sp((mx[0] + 12, 0, 0))
    d.line((g0, g1), fill=(120, 128, 142), width=3)
    _text(d, (g0[0] - 12, g0[1]), "ground", 24, fill=(110, 118, 132), anchor="rm")
    x0, x1 = sp((mn[0], 0, 0))[0], sp((mx[0], 0, 0))[0]
    gy = g0[1]
    _dim(d, (x0, gy + 75), (x1, gy + 75), "overall length %.0f mm" % L)
    ztop = sp((0, 0, mx[2]))[1]
    _dim(d, (x1 + 110, gy), (x1 + 110, ztop), "%.0f mm" % Ht, vertical=True)
    # callouts: spur ground clearance (magnified inset), windshield lens, flush HC-SR04 eyes, flex-lip switch
    _spur_inset(canvas, (40, y_side + 110), (470, 380))
    d = ImageDraw.Draw(canvas)
    _callout(d, sp((P.CAM_LENS_FRONT_X + 6, 0, P.CAM_LENS_Z)), (sp((P.CAM_LENS_FRONT_X, 0, 0))[0] - 90, y_side + 150),
             "FPV lens in recessed black bezel")
    eye = P.nose_layout().eye[0]
    _callout(d, sp((eye[0], -eye[1], eye[2])), (x1 + 10, y_side + 230), "flush HC-SR04 eyes, sealed nose")
    fx0, fx1, _t0, _t1 = P.nose_layout().fw
    _callout(d, sp(((fx0 + fx1) / 2, -40.0, P._switch_roller()[2])), (x1 - 300, gy + 150), "flex-lip → hidden V-156 switch")
    _callout(d, sp((-160.0, 0, 9.0)), (sp((-160.0, 0, 0))[0] + 60, gy + 150), "13° Venturi diffuser")
    _callout(d, sp((-133.0, 0, 48.0)), (sp((-133.0, 0, 0))[0] + 40, y_side + 150), "SG90 Kamm-tail flap")
    _callout(d, sp((-60.0, 0, 4.5)), (sp((-60.0, 0, 0))[0] + 36, gy + 150), "keels Z 4 · tunnels → diffuser")
    _text(d, (70, 70), "SIDE PROFILE", 44, True)
    _text(d, (420, 78), "orthographic, right flank  ·  nose → right  ·  Variant A sealed nose", 28, fill=(80, 88, 102))
    # top view
    cam = camera(objs_prepped, (0.0, 0.0, 1.0), ortho=True, up=(0.0, 1.0, 0.0))
    vx, vy, _ = _projector(cam)((cx, cy, 0.0))
    fit = (s, W / 2 - s * vx, panel_h / 2 + s * vy)
    canvas.paste(render(objs_prepped, cam, W, panel_h, ss=2, fit=fit, bg=background(W, panel_h), shadow=False), (0, y_top))
    d = ImageDraw.Draw(canvas)
    tp = lambda p: (lambda q: (q[0], q[1] + y_top))(_screen(cam, fit, p))
    _text(d, (70, y_top + 10), "TOP VIEW", 44, True)
    _text(d, (330, y_top + 18), "teardrop planform, Kamm tail · nose → right", 28, fill=(80, 88, 102))
    _dim(d, (x1 + 110, tp((0, mx[1], 0))[1]), (x1 + 110, tp((0, mn[1], 0))[1]), "%.0f mm" % Wd, vertical=True)
    _text(d, (W - 70, H - 40), "track %.0f mm · wheelbase %.0f mm · wheels %.0f × %.0f mm"
          % (2 * P.TRACK_HALF, P.FRONT_AXLE_X - P.REAR_AXLE_X, P.WHEEL_OD, P.WHEEL_W), 26, fill=(70, 78, 92), anchor="rs")
    canvas.save(path, optimize=True)


def _grid_cell(args):
    fname, title, mat, cw, ch = args
    tris = mk.read_stl(os.path.join(STL_DIR, fname))
    r = mk.mesh_report(tris)
    preps = [Prepped(tris, mat if mat in MATERIALS else "chassis", max(3.0, max(r["size"]) / 22.0))]
    cam = camera(preps, (1.0, -1.35, 1.05), persp=2.8)
    img = render(preps, cam, cw, ch, ss=2, margin=0.10, bg=background(cw, ch, (252, 253, 254), (232, 236, 242)))
    return fname, title, r, img.tobytes(), img.size


def parts_grid(path):
    cols, cw, ch, lab = 5, 540, 420, 92
    items = [(f, t, m, cw, ch) for f, t, m, _b in P.PARTS]
    with Pool(min(8, os.cpu_count() or 2)) as pool:
        cells = pool.map(_grid_cell, items)
    rows = (len(cells) + cols - 1) // cols
    pad, head = 22, 150
    W = cols * cw + (cols + 1) * pad
    H = head + rows * (ch + lab) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (226, 230, 237))
    d = ImageDraw.Draw(sheet)
    _text(d, (pad + 10, 40), "FPV SUPERCAR · PRINTABLE PARTS (cad/stl)", 50, True)
    _text(d, (pad + 12, 104), "%d STL files rendered from disk in print orientation · bed envelope 200 × 200 × 240 mm "
          "(Elegoo Neptune 4)" % len(cells), 26, fill=(70, 78, 92))
    for i, (fname, title, r, raw, size) in enumerate(cells):
        cx = pad + (i % cols) * (cw + pad)
        cy = head + pad + (i // cols) * (ch + lab + pad)
        d.rounded_rectangle((cx - 2, cy - 2, cx + cw + 2, cy + ch + lab + 2), radius=14, fill=(250, 251, 253),
                            outline=(200, 205, 214))
        sheet.paste(Image.frombytes("RGB", size, raw), (cx, cy))
        sx, sy, sz = r["size"]
        _text(d, (cx + 16, cy + ch + 14), fname, 21, True)
        _text(d, (cx + 16, cy + ch + 48), "%s  ·  %.0f × %.0f × %.0f mm" % (title, sx, sy, sz), 20, fill=(76, 84, 98))
        tag = MATERIALS.get(P.PARTS[i][2], MATERIALS["chassis"])[0]
        d.rounded_rectangle((cx + cw - 34, cy + 14, cx + cw - 14, cy + 34), radius=5, fill=tag)
    sheet.save(path, optimize=True)


def controller_preview(path):
    W, H = 2400, 1300
    canvas = background(W, H)
    views = ((2, 0.0, "Stage 2 · 3.5\" TFT 320×480 live FPV video"),
             (1, 42.0, "Stage 1 · bezel 18 + 5461AS, lid lifted"))
    for k, (stage, explode, _label) in enumerate(views):
        preps = prep_all(P.controller_assembly(stage, explode), 4.0)
        cam = camera(preps, (0.35, -1.25, 1.55), persp=2.6)
        img = render(preps, cam, W // 2, H - 170, ss=2, margin=0.07, bg=background(W // 2, H - 170))
        canvas.paste(img, (k * (W // 2), 150))
    d = ImageDraw.Draw(canvas)
    _text(d, (70, 52), "ERGONOMIC FPV CONTROLLER", 52, True)
    _text(d, (72, 118), "16 shell + 17 lid + 18 bezel · %.0f × %.0f mm gamepad grips · KY-023 left thumb · speed pot + mode "
          "toggle right thumb · Nano/ESP32 + Ra-02 · SMA + USB-C exits" % _ctrl_size(), 26, fill=(70, 78, 92))
    for k, (_s, _e, label) in enumerate(views):
        _text(d, ((2 * k + 1) * W // 4, H - 48), label, 30, True, fill=(60, 66, 80), anchor="mm")
    canvas.save(path, optimize=True)


def _ctrl_size():
    (mn, mx) = mk.bbox(P.controller_bottom())
    return mx[0] - mn[0], mx[1] - mn[1]


# --------------------------------------------------------------------------
# Aero + modularity DoD scorecard
# --------------------------------------------------------------------------
GOOD, BAD, INFO = (24, 128, 72), (196, 40, 40), (120, 128, 142)
NEW_FILL, OLD_LINE = (206, 18, 36), (92, 100, 116)


def _mask_from_rle(rec):
    im = Image.new("L", (rec["nu"], rec["nv"]), 0)
    px = im.load()
    for j, runs in rec["rows"]:
        for i0, i1 in runs:
            for i in range(i0, i1 + 1):
                px[i, j] = 255
    return im


def _mask_from_mesh(tris, ia, ib, cell=0.5):
    us = [p[ia] for t in tris for p in t]
    vs = [p[ib] for t in tris for p in t]
    u0, v0 = min(us) - 1, min(0.0, min(vs)) - 1
    nu, nv = int((max(us) - u0) / cell) + 3, int((max(vs) - v0) / cell) + 3
    im = Image.new("L", (nu, nv), 0)
    d = ImageDraw.Draw(im)
    for t in tris:
        d.polygon([((p[ia] - u0) / cell, (p[ib] - v0) / cell) for p in t], fill=255, outline=255)
    return {"cell": cell, "u0": u0, "v0": v0, "nu": nu, "nv": nv}, im


def _silhouette_panel(canvas, box_xy, new_rec, new_im, old_rec, old_im, title, sub, scale, u_mid, ground_px):
    """Draw the new silhouette (filled) over the previous one (outline) at a
    common mm scale; v (Z) grows upward from the ground line."""
    x0, y0, x1, y1 = box_xy
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle(box_xy, radius=16, fill=(250, 251, 253), outline=(200, 205, 214), width=2)
    _text(d, (x0 + 24, y0 + 18), title, 28, True)
    _text(d, (x0 + 24, y0 + 56), sub, 21, fill=(76, 84, 98))
    cx, gy = (x0 + x1) / 2.0, y1 - ground_px

    def place(rec, im, fill, outline_only):
        k = scale * rec["cell"]
        w, h = int(rec["nu"] * k), int(rec["nv"] * k)
        m = im.transpose(Image.FLIP_TOP_BOTTOM).resize((w, h), Image.LANCZOS)
        left = cx + (rec["u0"] - u_mid) * scale
        top = gy - (rec["v0"] + rec["nv"] * rec["cell"]) * scale
        if outline_only:
            edge = m.point(lambda v: 255 if v > 127 else 0).filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
            layer = Image.new("RGB", m.size, fill)
            canvas.paste(layer, (int(left), int(top)), edge)
        else:
            alpha = m.point(lambda v: int(v * 0.82))
            canvas.paste(Image.new("RGB", m.size, fill), (int(left), int(top)), alpha)
    place(new_rec, new_im, NEW_FILL, False)
    place(old_rec, old_im, OLD_LINE, True)
    d = ImageDraw.Draw(canvas)
    d.line(((x0 + 30, gy), (x1 - 30, gy)), fill=(120, 128, 142), width=3)
    return d, cx, gy


def _badge(d, x, y, ok):
    label, col = ("PASS", GOOD) if ok else (("INFO", INFO) if ok is None else ("FAIL", BAD))
    d.rounded_rectangle((x, y - 15, x + 76, y + 15), radius=7, fill=col)
    _text(d, (x + 38, y), label, 18, True, fill=(255, 255, 255), anchor="mm")


def _section(d, x, y, w, title, rows):
    d.rectangle((x, y, x + w, y + 40), fill=(40, 46, 58))
    _text(d, (x + 16, y + 20), title, 23, True, fill=(255, 255, 255), anchor="lm")
    y += 54
    for i, (name, val, target, ok) in enumerate(rows):
        if i % 2 == 0:
            d.rectangle((x, y - 17, x + w, y + 17), fill=(240, 243, 247))
        _text(d, (x + 14, y), name.strip(), 20, fill=(40, 46, 58) if ok is not None else (96, 104, 118), anchor="lm")
        _text(d, (x + 560, y), val, 20, True, fill=(28, 32, 40), anchor="lm")
        _text(d, (x + w - 300, y), target, 19, fill=(76, 84, 98), anchor="lm")
        _badge(d, x + w - 92, y, ok)
        y += 34
    return y + 14


def _underbody(canvas, box_xy):
    """View from below (ortho) with the Venturi tunnels tinted."""
    x0, y0, x1, y1 = box_xy
    w, h = x1 - x0, y1 - y0
    keep = ("chassis front", "chassis rear", "diffuser", "side pods", "nose", "wheels", "tyres", "spur 42T", "kamm flap")
    objs = [(lb, mk.rotate(t, "x", 180), m) for lb, t, m in P.assembly() if lb in keep]
    preps = prep_all(objs, 6.0)
    cam = camera(preps, (0.0, 0.0, 1.0), ortho=True, up=(0.0, 1.0, 0.0))
    fit = fit_view(preps, cam, w, h - 70, margin=0.05)
    fit = (fit[0], fit[1], fit[2] + 60)
    img = render(preps, cam, w, h, ss=2, fit=fit, bg=background(w, h, (252, 253, 254), (236, 239, 245)), shadow=False)
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    sc = lambda x, y: _screen(cam, fit, (x, -y, -P.KEEL_Z))         # rotated frame: Y and Z flipped
    xs = P.stations(P.DIFFUSER_X[1], P.TUNNEL_X[0], 2.0)
    for s in (-1, 1):
        ring = [sc(x, s * P.TUNNEL_Y_IN) for x in xs] + [sc(x, s * P.TUNNEL_Y_OUT(max(x, P.DIFFUSER_X[0]))) for x in reversed(xs)]
        od.polygon(ring, fill=(40, 140, 255, 92), outline=(20, 90, 200, 255))
    img = Image.alpha_composite(img.convert("RGBA"), over).convert("RGB")
    d = ImageDraw.Draw(img)
    _text(d, (20, 16), "UNDERBODY (view from below)", 26, True)
    _text(d, (20, 52), "blue: twin Venturi tunnels between Z 4 keels / skirts, roof Z 7 → 13° diffuser", 19, fill=(76, 84, 98))
    widths = {}
    for x, lab in ((P.TUNNEL_X[0] - 6, "inlet"), (P.TUNNEL_THROAT_X, "throat (narrowest)"), (-160.0, "13° diffuser")):
        ym = (P.TUNNEL_Y_IN + P.TUNNEL_Y_OUT(max(x, P.DIFFUSER_X[0]))) / 2.0
        p = max((sc(x, s * ym) for s in (-1, 1)), key=lambda q: q[1])
        ly = h - 70
        d.line((p, (p[0], ly - 18)), fill=(20, 70, 170), width=3)
        d.ellipse((p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6), fill=(20, 70, 170))
        tw = d.textlength(lab, font=font(22, True))
        d.rounded_rectangle((p[0] - tw / 2 - 12, ly - 18, p[0] + tw / 2 + 12, ly + 18), radius=8, fill=(20, 70, 170))
        _text(d, (p[0], ly), lab, 22, True, fill=(255, 255, 255), anchor="mm")
    _text(d, (w - 20, 52), "nose → right", 19, fill=(76, 84, 98), anchor="ra")
    frame = Image.new("RGB", (w + 4, h + 4), (200, 205, 214))
    frame.paste(img, (2, 2))
    canvas.paste(frame, (x0 - 2, y0 - 2))


def aero_report(path):
    import json
    import generate_stl as G
    rows, failures = G.export_and_verify(write=False)
    max_dims = tuple(max(r[k] for r in rows) for k in (2, 3, 4))
    res = G.run_all_checks(max_dims)
    W, H = 2400, 2380
    canvas = background(W, H)
    d = ImageDraw.Draw(canvas)
    n_fail = len(res["design"][1]) + sum(len(res[k][1]) for k in ("aero", "packaging", "modularity", "variant")) + len(failures)
    _text(d, (60, 50), "AERO + MODULARITY DoD REPORT", 52, True)
    _text(d, (62, 112), "Unmanned teardrop + Kamm tail · Variant A sealed nose · Venturi ground effect · tool-free snap-fit covers · "
          "values measured on the generated meshes by cad/generate_stl.py", 23, fill=(70, 78, 92))
    col = GOOD if n_fail == 0 else BAD
    d.rounded_rectangle((W - 420, 44, W - 60, 104), radius=12, fill=col)
    _text(d, (W - 240, 74), "ALL CHECKS PASS" if n_fail == 0 else "%d CHECKS FAIL" % n_fail, 28, True, fill=(255, 255, 255), anchor="mm")
    lw = 1290
    stl_ok = not failures
    big = max(rows, key=lambda r: r[2] * r[3] * r[4])
    stl_rows = [("STL files: watertight, finite, volume > 0", "%d / %d OK, %d triangles" % (len(rows) - len(failures), len(rows),
                                                                                         sum(r[1] for r in rows)), "all", stl_ok),
                ("Largest STL (Neptune 4 bed)", "%.0f × %.0f × %.0f mm" % max_dims, "≤ 200×200×240", None if stl_ok else False)]
    stl_rows[1] = (stl_rows[1][0], stl_rows[1][1], stl_rows[1][2], max_dims[0] <= 200 and max_dims[1] <= 200 and max_dims[2] <= 240)
    aero = [r for r in res["aero"][0]]
    y = 160
    y = _section(d, 50, y, lw, "AERODYNAMICS + GROUND EFFECT", aero)
    y = _section(d, 50, y, lw, "PACKAGING + FPV CAMERA", res["packaging"][0])
    y = _section(d, 50, y, lw, "MODULARITY: TOOL-FREE SNAP-FIT COVERS", res["modularity"][0])
    y = _section(d, 50, y, lw, "VARIANT A: SEALED NOSE · HIDDEN SWITCH · BOXED STEERING · LENS PORT", res["variant"][0])
    y = _section(d, 50, y, lw, "PRINTABILITY", stl_rows)
    assert y < H - 60, "DoD report overflows (%d px)" % y
    # silhouettes: previous revision (outline) vs now (filled), whole car incl. wheels
    ref = json.load(open(os.path.join(HERE, "reference", "previous_silhouettes.json")))
    car = [t for lb, tris, _m in P.assembly() if lb != "glass" for t in tris]
    ainfo = res["aero"][2]
    rx0, rx1 = 1380, W - 50
    fr, fi = _mask_from_mesh(car, 1, 2)
    d, cx, gy = _silhouette_panel(canvas, (rx0, 160, rx1, 720), fr, fi, ref["front_yz"], _mask_from_rle(ref["front_yz"]),
                                  "FRONT SILHOUETTE", "grey outline: previous 92 mm cockpit + 122 mm GT wing · red: now",
                                  2.95, 0.0, 95)
    _text(d, (rx0 + 24, 672), "A_front %.0f → %.0f mm²  (−%.1f %%)" % (P.PREVIOUS["a_front"], ainfo["a_front"], ainfo["a_reduction"]),
          26, True, fill=NEW_FILL)
    _text(d, (rx1 - 24, 672), "height %.0f → %.0f mm" % (P.PREVIOUS["height"], ainfo["height"]), 26, True, fill=(40, 46, 58), anchor="ra")
    sr, si = _mask_from_mesh(car, 0, 2)
    d, cx, gy = _silhouette_panel(canvas, (rx0, 750, rx1, 1230), sr, si, ref["side_xz"], _mask_from_rle(ref["side_xz"]),
                                  "SIDE SILHOUETTE", "nose → right · teardrop roof %.0f mm, Kamm tail + flush flap" % ainfo["canopy_top"],
                                  2.3, 0.0, 80)
    _text(d, (rx0 + 24, 1176), "Cd proxy (windward) %.3f → %.3f → %.3f" % (P.PREVIOUS["cd_body"], P.PRE_VARIANT_A["cd_body"],
                                                                         ainfo["cd_body"]), 24, True, fill=NEW_FILL)
    gc = ainfo["spur_clear"]
    _text(d, (rx1 - 24, 1178), "spur clearance 42T %.1f / 48T %.1f mm" % tuple(gc), 22, True, fill=(40, 46, 58), anchor="ra")
    _underbody(canvas, (rx0, 1260, rx1, 1950))
    d = ImageDraw.Draw(canvas)
    _text(d, (60, H - 30), "Cd proxy = modified-Newtonian windward shape factor Σ A·nx³ / Σ A·nx with Newtonian shadowing (flat plate 1.0, "
          "sphere 0.5); previous revision re-measured with the same method. It ranks shapes; it is not a wind-tunnel Cd.",
          18, fill=(96, 104, 118))
    canvas.save(path, optimize=True)


# --------------------------------------------------------------------------
# Studio stage: dark-slate cyclorama, reflective floor plinth (social renders)
# --------------------------------------------------------------------------
SLATE_TOP, SLATE_MID, SLATE_FLOOR = (40, 47, 59), (24, 28, 36), (11, 13, 17)
INK, INK_SOFT, ACCENT = (240, 243, 248), (160, 170, 186), (226, 34, 52)


def stage_background(W, H, horizon, plinths=()):
    """Dark-slate gradient wall above ``horizon`` (px), darker floor below,
    plus soft elliptical light pools / plinth discs ``(cx, cy, rx, ry)``."""
    wall = ImageOps.colorize(Image.linear_gradient("L").resize((W, max(1, horizon))), SLATE_TOP, SLATE_MID)
    floor = ImageOps.colorize(Image.linear_gradient("L").resize((W, max(1, H - horizon))), SLATE_MID, SLATE_FLOOR)
    img = Image.new("RGB", (W, H))
    img.paste(wall, (0, 0))
    img.paste(floor, (0, horizon))
    glow = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow)
    for cx, cy, rx, ry in plinths:                                       # light pool on the floor
        gd.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=150)
    glow = glow.filter(ImageFilter.GaussianBlur(max(8, W // 30)))
    img = Image.composite(Image.new("RGB", (W, H), (58, 66, 82)), img, glow)
    rim = Image.new("L", (W, H), 0)                                      # plinth: crisp disc edge + top sheen
    rd = ImageDraw.Draw(rim)
    for cx, cy, rx, ry in plinths:
        rd.ellipse((cx - rx * 0.92, cy - ry * 0.92, cx + rx * 0.92, cy + ry * 0.92), outline=110, width=max(2, W // 700))
    rim = rim.filter(ImageFilter.GaussianBlur(1.2))
    img = Image.composite(Image.new("RGB", (W, H), (120, 132, 152)), img, rim)
    # vignette
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse((-W * 0.25, -H * 0.15, W * 1.25, H * 1.15), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(W // 8)).point(lambda v: 255 - v)
    return Image.composite(Image.new("RGB", (W, H), (6, 7, 10)), img, vig.point(lambda v: int(v * 0.55)))


def _fit_box(preps, cam, box, margin=0.02):
    """Fit (scale, ox, oy) so the meshes fill ``box`` = (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    s, ox, oy = fit_view(preps, cam, x1 - x0, y1 - y0, margin)
    return s, ox + x0, oy + y0


def studio_shot(canvas, preps, cam, box, reflect=0.30, ss=2):
    """Render ``preps`` into ``box`` of ``canvas`` over the existing stage."""
    W, H = canvas.size
    fit = _fit_box(preps, cam, box)
    img = render(preps, cam, W, H, ss=ss, fit=fit, bg=canvas, stage="dark", reflect=reflect, lines=False)
    return img, fit


def _floor_ellipse(cam, fit, center, r):
    pts = [_screen(cam, fit, (center[0] + r[0] * math.cos(a), center[1] + r[1] * math.sin(a), 0.0))
           for a in [2 * math.pi * k / 64 for k in range(64)]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2)


def _spaced(d, xy, text, size, style, fill, spacing, anchor="mm"):
    f = font(size, style=style)
    widths = [d.textlength(ch, font=f) for ch in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else xy[0]
    for ch, w in zip(text, widths):
        d.text((x, xy[1]), ch, font=f, fill=fill, anchor="l" + anchor[1])
        x += w + spacing
    return total


def _pill(canvas, box, text, size, icon=None):
    """Dark-glass pill badge: translucent fill, hairline border, accent dot."""
    x0, y0, x1, y1 = box
    r = (y1 - y0) // 2
    over = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    od.rounded_rectangle(box, radius=r, fill=(255, 255, 255, 20), outline=(255, 255, 255, 70), width=2)
    cy = (y0 + y1) / 2
    od.ellipse((x0 + r * 0.55, cy - size * 0.22, x0 + r * 0.55 + size * 0.44, cy + size * 0.22), fill=ACCENT + (255,))
    out = Image.alpha_composite(canvas.convert("RGBA"), over).convert("RGB")
    d = ImageDraw.Draw(out)
    d.text((x0 + r * 0.55 + size * 0.44 + size * 0.5, cy), text, font=font(size, style="semibold"), fill=INK, anchor="lm")
    return out


def _story_pill_width(text, size):
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    return d.textlength(text, font=font(size, style="semibold"))


BADGES = ("62 mm Teardrop Aero", "Venturi Ground Effect", "Windshield FPV Cam", "433 MHz LoRa · Brushless")
HERO_DIR = (1.0, -1.22, 0.50)
SIDE_DIR = (0.0, -1.0, 0.0)


def story_9x16(car, path):
    """Instagram Story 1080 x 1920: header, side profile, 3/4 hero, 2 x 2 spec pills.
    Top 260 px and bottom 280 px stay clear of content (app UI)."""
    W, H = 1080, 1920
    safe_top, safe_bot = 260, H - 280
    side_box = (70, 520, W - 70, 760)
    hero_box = (20, 800, W - 20, 1330)
    side_cam = camera(car, SIDE_DIR, ortho=True)
    hero_cam = camera(car, HERO_DIR, persp=3.4)
    side_fit = _fit_box(car, side_cam, side_box)
    hero_fit = _fit_box(car, hero_cam, hero_box)
    mn, mx = scene_bbox(car)
    c = ((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2)
    plinths = [_floor_ellipse(hero_cam, hero_fit, c, (175.0, 140.0)), _floor_ellipse(side_cam, side_fit, c, (175.0, 60.0))]
    sx, sy, srx, sry = plinths[1]
    plinths[1] = (sx, sy, srx, 16.0)
    canvas = stage_background(W, H, int(hero_fit[2] - hero_fit[0] * 0.0) - 60, plinths)
    canvas = render(car, side_cam, W, H, ss=2, fit=side_fit, bg=canvas, stage="dark", reflect=0.26, lines=False)
    canvas = render(car, hero_cam, W, H, ss=2, fit=hero_fit, bg=canvas, stage="dark", reflect=0.32, lines=False)
    d = ImageDraw.Draw(canvas)
    _spaced(d, (W / 2, safe_top + 70), "FPV SUPERCAR", 96, "black", INK, 10)
    d.line(((W / 2 - 44, safe_top + 138), (W / 2 + 44, safe_top + 138)), fill=ACCENT, width=4)
    d.text((W / 2, safe_top + 182), "1:12 Open-Source 3D Printed Hypercar", font=font(38, style="light"), fill=INK_SOFT, anchor="mm")
    # 2 x 2 dark-glass pills
    size, ph, gap = 30, 84, 22
    pw = int(max(_story_pill_width(t, size) for t in BADGES) + size * 2.6)
    pw = min(pw, (W - 2 * 60 - gap) // 2)
    gx0 = (W - (2 * pw + gap)) // 2
    gy0 = safe_bot - (2 * ph + gap) - 18
    for i, t in enumerate(BADGES):
        x = gx0 + (i % 2) * (pw + gap)
        y = gy0 + (i // 2) * (ph + gap)
        canvas = _pill(canvas, (x, y, x + pw, y + ph), t, size)
    assert gy0 > hero_box[3] - 40 and gy0 + 2 * ph + gap <= safe_bot
    canvas.save(path, optimize=True)


def social_16x9(car, path):
    """Social 1920 x 1080: minimal title, 3/4 hero, side profile, four spec pills."""
    W, H = 1920, 1080
    hero_box = (560, 120, W - 40, 900)
    side_box = (70, 470, 640, 640)
    hero_cam = camera(car, HERO_DIR, persp=3.4)
    side_cam = camera(car, SIDE_DIR, ortho=True)
    hero_fit = _fit_box(car, hero_cam, hero_box)
    side_fit = _fit_box(car, side_cam, side_box)
    mn, mx = scene_bbox(car)
    c = ((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2)
    hp = _floor_ellipse(hero_cam, hero_fit, c, (175.0, 140.0))
    sp_ = _floor_ellipse(side_cam, side_fit, c, (175.0, 60.0))
    canvas = stage_background(W, H, int(H * 0.52), [hp, (sp_[0], sp_[1], sp_[2], 12.0)])
    canvas = render(car, side_cam, W, H, ss=2, fit=side_fit, bg=canvas, stage="dark", reflect=0.24, lines=False)
    canvas = render(car, hero_cam, W, H, ss=2, fit=hero_fit, bg=canvas, stage="dark", reflect=0.32, lines=False)
    d = ImageDraw.Draw(canvas)
    _spaced(d, (90, 150), "FPV SUPERCAR", 80, "black", INK, 7, anchor="lm")
    d.line(((92, 212), (172, 212)), fill=ACCENT, width=4)
    d.text((90, 262), "1:12 Open-Source 3D Printed Hypercar", font=font(34, style="light"), fill=INK_SOFT, anchor="lm")
    size, ph, gap = 27, 70, 20
    widths = [int(_story_pill_width(t, size) + size * 2.6) for t in BADGES]
    x = (W - (sum(widths) + gap * (len(widths) - 1))) // 2
    y = H - 60 - ph
    for t, pw in zip(BADGES, widths):
        canvas = _pill(canvas, (x, y, x + pw, y + ph), t, size)
        x += pw + gap
    canvas.save(path, optimize=True)



def _studio_job(name):
    """Pool worker: prepare the assembly once and render one studio image."""
    path = os.path.join(IMG_DIR, name)
    car = prep_all(P.assembly(), RENDER_EDGE)
    {"supercar_assembled_iso.png": hero_iso, "supercar_assembled_side_top.png": side_top,
     "supercar_story_9x16.png": story_9x16, "supercar_social_16x9.png": social_16x9}[name](car, path)
    return name


RENDER_EDGE = 1.5                   # mm: curved faces are cut to this so the smooth shading reads continuous


def main():
    t0 = time.time()
    missing = [f for f, _t, _m, _b in P.PARTS if not os.path.exists(os.path.join(STL_DIR, f))]
    if missing:
        print("missing STL files (run python cad/generate_stl.py first): %s" % ", ".join(missing))
        return 1
    os.makedirs(IMG_DIR, exist_ok=True)
    studio = ["supercar_assembled_iso.png", "supercar_assembled_side_top.png", "supercar_story_9x16.png",
              "supercar_social_16x9.png"]
    out = {
        "grid": os.path.join(IMG_DIR, "parts_exploded_grid.png"),
        "ctrl": os.path.join(IMG_DIR, "controller_preview.png"),
        "dod": os.path.join(IMG_DIR, "aero_dod_report.png"),
    }
    parts_grid(out["grid"])
    print("  wrote %s (%.1f s)" % (os.path.relpath(out["grid"], REPO), time.time() - t0))
    with Pool(min(len(studio), os.cpu_count() or 2)) as pool:
        job = pool.map_async(_studio_job, studio)
        controller_preview(out["ctrl"])
        print("  wrote %s (%.1f s)" % (os.path.relpath(out["ctrl"], REPO), time.time() - t0))
        aero_report(out["dod"])
        print("  wrote %s (%.1f s)" % (os.path.relpath(out["dod"], REPO), time.time() - t0))
        for name in job.get():
            out[name] = os.path.join(IMG_DIR, name)
            print("  wrote %s (%.1f s)" % (os.path.relpath(out[name], REPO), time.time() - t0))
    for p in out.values():
        im = Image.open(p)
        ext = im.convert("L").getextrema()
        assert ext[1] - ext[0] > 100, "%s looks blank" % p
        print("  %s  %dx%d  %d KB" % (os.path.relpath(p, REPO), im.size[0], im.size[1], os.path.getsize(p) // 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
