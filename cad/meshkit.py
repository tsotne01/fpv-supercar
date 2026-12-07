"""meshkit - a tiny, dependency-free mesh kernel for the fpv-supercar CAD suite.

A solid is a plain list of triangles ``((x, y, z), (x, y, z), (x, y, z))`` with
counter-clockwise winding seen from outside (outward normals).  Every
primitive below emits one closed shell, so a part is just the concatenation of
its shells; slicers union overlapping shells when they slice.

Primitives
    prism / extrude   2D polygon-with-holes (earcut) extruded along an axis
    star_band         ring prism between two star-shaped outlines (gears,
                      tubes, hex bores, collars with radial set-screw windows)
    loft              closed cross-sections swept through stations (body shells)
"""
import math
import struct

TAU = 2.0 * math.pi


# --------------------------------------------------------------------------
# 2D profiles (all returned counter-clockwise)
# --------------------------------------------------------------------------
def circle(cx, cy, r, n=32, phase=0.0):
    return [(cx + r * math.cos(phase + TAU * i / n), cy + r * math.sin(phase + TAU * i / n))
            for i in range(n)]


def regular_polygon(cx, cy, r_corner, n, phase=0.0):
    return circle(cx, cy, r_corner, n, phase)


def hexagon(cx, cy, across_flats, phase=0.0):
    """Hexagon with a vertex at ``phase`` (flats at phase +/- 30 deg)."""
    return circle(cx, cy, across_flats / math.sqrt(3.0), 6, phase)


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rrect(cx, cy, w, h, r, seg=6, step=None):
    """Rounded rectangle.  With ``step`` the straight edges are subdivided, so
    two rounded rectangles sharing corner centres correspond point-to-point."""
    hx, hy = w / 2.0 - r, h / 2.0 - r
    corners = [(hx, -hy, -90.0), (hx, hy, 0.0), (-hx, hy, 90.0), (-hx, -hy, 180.0)]
    pts = []
    for k, (ox, oy, a0) in enumerate(corners):
        for j in range(seg + 1):
            a = math.radians(a0 + 90.0 * j / seg)
            pts.append((cx + ox + r * math.cos(a), cy + oy + r * math.sin(a)))
        if step:
            nx, ny, na = corners[(k + 1) % 4]
            a = math.radians(na)
            p0 = pts[-1]
            p1 = (cx + nx + r * math.cos(a), cy + ny + r * math.sin(a))
            n = max(1, int(round(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / step)))
            for j in range(1, n):
                t = j / n
                pts.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))
    return pts


def slot(x0, y0, x1, y1, r, seg=8):
    """Stadium (obround) slot between two centres."""
    a = math.atan2(y1 - y0, x1 - x0)
    pts = [(x1 + r * math.cos(a - math.pi / 2 + math.pi * j / seg),
            y1 + r * math.sin(a - math.pi / 2 + math.pi * j / seg)) for j in range(seg + 1)]
    pts += [(x0 + r * math.cos(a + math.pi / 2 + math.pi * j / seg),
             y0 + r * math.sin(a + math.pi / 2 + math.pi * j / seg)) for j in range(seg + 1)]
    return pts


def capsule(p0, r0, p1, r1, seg=10):
    """Tapered capsule: convex hull of two circles."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    d = math.hypot(dx, dy)
    a = math.atan2(dy, dx)
    b = math.asin(max(-1.0, min(1.0, (r0 - r1) / d)))
    h = math.pi / 2 - b
    pts = [(p1[0] + r1 * math.cos(a - h + 2 * h * j / seg), p1[1] + r1 * math.sin(a - h + 2 * h * j / seg))
           for j in range(seg + 1)]
    span = TAU - 2 * h
    pts += [(p0[0] + r0 * math.cos(a + h + span * j / seg), p0[1] + r0 * math.sin(a + h + span * j / seg))
            for j in range(seg + 1)]
    return pts


def thick_polyline(pts, thickness):
    """Closed outline of an open centre-line offset by +/- thickness/2."""
    n = len(pts)
    left, right = [], []
    for i in range(n):
        if i == 0:
            tx, ty = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
            ln = math.hypot(tx, ty)
            nx, ny, scale = -ty / ln, tx / ln, 1.0
        elif i == n - 1:
            tx, ty = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
            ln = math.hypot(tx, ty)
            nx, ny, scale = -ty / ln, tx / ln, 1.0
        else:
            ax, ay = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
            bx, by = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
            la, lb = math.hypot(ax, ay), math.hypot(bx, by)
            n1 = (-ay / la, ax / la)
            n2 = (-by / lb, bx / lb)
            nx, ny = n1[0] + n2[0], n1[1] + n2[1]
            ln = math.hypot(nx, ny)
            nx, ny = nx / ln, ny / ln
            scale = 1.0 / max(0.5, nx * n1[0] + ny * n1[1])  # miter, clamped
        h = thickness / 2.0 * scale
        left.append((pts[i][0] + nx * h, pts[i][1] + ny * h))
        right.append((pts[i][0] - nx * h, pts[i][1] - ny * h))
    return left + right[::-1]


def signed_area(pts):
    s = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return s / 2.0


def ensure_ccw(pts):
    return list(pts) if signed_area(pts) > 0 else list(reversed(pts))


def ensure_cw(pts):
    return list(pts) if signed_area(pts) < 0 else list(reversed(pts))


def clean_ring(pts, eps=1e-6):
    """Drop duplicate and (near-)collinear vertices: a vertex closer than
    ``eps`` mm to the chord of its neighbours is removed (avoids slivers)."""
    pts = [(float(x), float(y)) for x, y in pts]
    changed = True
    while changed and len(pts) > 3:
        changed = False
        out = []
        n = len(pts)
        for i in range(n):
            p, q, r = pts[i - 1], pts[i], pts[(i + 1) % n]
            if abs(q[0] - p[0]) < eps and abs(q[1] - p[1]) < eps:
                changed = True
                continue
            cr = (q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0])
            chord = math.hypot(r[0] - p[0], r[1] - p[1])
            if chord > 0 and abs(cr) / chord < eps:
                changed = True
                continue
            out.append(q)
        pts = out
    return pts


def point_in_polygon(x, y, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _segments_cross(p1, p2, p3, p4):
    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return 0 if abs(v) < 1e-12 else (1 if v > 0 else -1)
    return (orient(p1, p2, p3) * orient(p1, p2, p4) < 0) and (orient(p3, p4, p1) * orient(p3, p4, p2) < 0)


def validate_profile(outer, holes, name="profile"):
    """Raise if a hole leaves the outline or two holes touch (guards typos)."""
    def bbox(p):
        xs = [q[0] for q in p]
        ys = [q[1] for q in p]
        return min(xs), min(ys), max(xs), max(ys)

    for hi, h in enumerate(holes):
        for x, y in h:
            if not point_in_polygon(x, y, outer):
                raise ValueError("%s: hole %d vertex (%.2f, %.2f) outside outline" % (name, hi, x, y))
    boxes = [bbox(h) for h in holes]
    for i in range(len(holes)):
        for j in range(i + 1, len(holes)):
            a, b = boxes[i], boxes[j]
            if a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]:
                continue
            hit = any(point_in_polygon(x, y, holes[j]) for x, y in holes[i]) or \
                any(point_in_polygon(x, y, holes[i]) for x, y in holes[j])
            if not hit:
                for k in range(len(holes[i])):
                    p1, p2 = holes[i][k], holes[i][(k + 1) % len(holes[i])]
                    for m in range(len(holes[j])):
                        if _segments_cross(p1, p2, holes[j][m], holes[j][(m + 1) % len(holes[j])]):
                            hit = True
                            break
                    if hit:
                        break
            if hit:
                raise ValueError("%s: holes %d and %d overlap" % (name, i, j))


# --------------------------------------------------------------------------
# Earcut: polygon-with-holes triangulation (port of mapbox/earcut, MIT/ISC)
# --------------------------------------------------------------------------
class _Node(object):
    __slots__ = ("i", "x", "y", "prev", "next", "steiner")

    def __init__(self, i, x, y):
        self.i, self.x, self.y = i, x, y
        self.prev = self.next = None
        self.steiner = False


def _area(p, q, r):
    return (q.y - p.y) * (r.x - q.x) - (q.x - p.x) * (r.y - q.y)


def _equals(a, b):
    return a.x == b.x and a.y == b.y


def _insert_node(i, x, y, last):
    p = _Node(i, x, y)
    if last is None:
        p.prev = p.next = p
    else:
        p.next = last.next
        p.prev = last
        last.next.prev = p
        last.next = p
    return p


def _remove_node(p):
    p.next.prev = p.prev
    p.prev.next = p.next


def _signed_area_data(data, start, end):
    s = 0.0
    j = end - 1
    for i in range(start, end):
        s += (data[j][0] - data[i][0]) * (data[i][1] + data[j][1])
        j = i
    return s


def _linked_list(data, start, end, clockwise):
    last = None
    if clockwise == (_signed_area_data(data, start, end) > 0):
        for i in range(start, end):
            last = _insert_node(i, data[i][0], data[i][1], last)
    else:
        for i in range(end - 1, start - 1, -1):
            last = _insert_node(i, data[i][0], data[i][1], last)
    if last is not None and _equals(last, last.next):
        _remove_node(last)
        last = last.next
    return last


def _filter_points(start, end=None):
    if start is None:
        return start
    if end is None:
        end = start
    p = start
    while True:
        again = False
        if not p.steiner and (_equals(p, p.next) or _area(p.prev, p, p.next) == 0):
            _remove_node(p)
            p = end = p.prev
            if p is p.next:
                break
            again = True
        else:
            p = p.next
        if not (again or p is not end):
            break
    return end


def _point_in_triangle(ax, ay, bx, by, cx, cy, px, py):
    return ((cx - px) * (ay - py) >= (ax - px) * (cy - py) and
            (ax - px) * (by - py) >= (bx - px) * (ay - py) and
            (bx - px) * (cy - py) >= (cx - px) * (by - py))


def _is_ear(ear):
    a, b, c = ear.prev, ear, ear.next
    if _area(a, b, c) >= 0:
        return False
    ax, ay, bx, by, cx, cy = a.x, a.y, b.x, b.y, c.x, c.y
    x0, x1 = min(ax, bx, cx), max(ax, bx, cx)
    y0, y1 = min(ay, by, cy), max(ay, by, cy)
    p = c.next
    while p is not a:
        px, py = p.x, p.y
        if (x0 <= px <= x1 and y0 <= py <= y1 and not (px == ax and py == ay) and
                _point_in_triangle(ax, ay, bx, by, cx, cy, px, py) and
                _area(p.prev, p, p.next) >= 0):
            return False
        p = p.next
    return True


def _sign(v):
    return 1 if v > 0 else (-1 if v < 0 else 0)


def _on_segment(p, q, r):
    return min(p.x, r.x) <= q.x <= max(p.x, r.x) and min(p.y, r.y) <= q.y <= max(p.y, r.y)


def _intersects(p1, q1, p2, q2):
    o1 = _sign(_area(p1, q1, p2))
    o2 = _sign(_area(p1, q1, q2))
    o3 = _sign(_area(p2, q2, p1))
    o4 = _sign(_area(p2, q2, q1))
    if o1 != o2 and o3 != o4:
        return True
    if o1 == 0 and _on_segment(p1, p2, q1):
        return True
    if o2 == 0 and _on_segment(p1, q2, q1):
        return True
    if o3 == 0 and _on_segment(p2, p1, q2):
        return True
    if o4 == 0 and _on_segment(p2, q1, q2):
        return True
    return False


def _locally_inside(a, b):
    if _area(a.prev, a, a.next) < 0:
        return _area(a, b, a.next) >= 0 and _area(a, a.prev, b) >= 0
    return _area(a, b, a.prev) < 0 or _area(a, a.next, b) < 0


def _cure_local_intersections(start, tris):
    p = start
    while True:
        a, b = p.prev, p.next.next
        if (not _equals(a, b) and _intersects(a, p, p.next, b) and
                _locally_inside(a, b) and _locally_inside(b, a)):
            tris.append((a.i, p.i, b.i))
            _remove_node(p)
            _remove_node(p.next)
            p = start = b
        p = p.next
        if p is start:
            break
    return _filter_points(p)


def _intersects_polygon(a, b):
    p = a
    while True:
        if (p.i != a.i and p.next.i != a.i and p.i != b.i and p.next.i != b.i and
                _intersects(p, p.next, a, b)):
            return True
        p = p.next
        if p is a:
            return False


def _middle_inside(a, b):
    p = a
    inside = False
    px, py = (a.x + b.x) / 2.0, (a.y + b.y) / 2.0
    while True:
        if ((p.y > py) != (p.next.y > py) and p.next.y != p.y and
                px < (p.next.x - p.x) * (py - p.y) / (p.next.y - p.y) + p.x):
            inside = not inside
        p = p.next
        if p is a:
            return inside


def _is_valid_diagonal(a, b):
    return (a.next.i != b.i and a.prev.i != b.i and not _intersects_polygon(a, b) and
            ((_locally_inside(a, b) and _locally_inside(b, a) and _middle_inside(a, b) and
              (_area(a.prev, a, b.prev) != 0 or _area(a, b.prev, b) != 0)) or
             (_equals(a, b) and _area(a.prev, a, a.next) > 0 and _area(b.prev, b, b.next) > 0)))


def _split_polygon(a, b):
    a2 = _Node(a.i, a.x, a.y)
    b2 = _Node(b.i, b.x, b.y)
    an, bp = a.next, b.prev
    a.next = b
    b.prev = a
    a2.next = an
    an.prev = a2
    b2.next = a2
    a2.prev = b2
    bp.next = b2
    b2.prev = bp
    return b2


def _split_earcut(start, tris):
    a = start
    while True:
        b = a.next.next
        while b is not a.prev:
            if a.i != b.i and _is_valid_diagonal(a, b):
                c = _split_polygon(a, b)
                a = _filter_points(a, a.next)
                c = _filter_points(c, c.next)
                _earcut_linked(a, tris, 0)
                _earcut_linked(c, tris, 0)
                return
            b = b.next
        a = a.next
        if a is start:
            return


def _earcut_linked(ear, tris, pass_):
    if ear is None:
        return
    stop = ear
    while ear.prev is not ear.next:
        prev, nxt = ear.prev, ear.next
        if _is_ear(ear):
            tris.append((prev.i, ear.i, nxt.i))
            _remove_node(ear)
            ear = nxt.next
            stop = nxt.next
            continue
        ear = nxt
        if ear is stop:
            if pass_ == 0:
                _earcut_linked(_filter_points(ear), tris, 1)
            elif pass_ == 1:
                ear = _cure_local_intersections(_filter_points(ear), tris)
                _earcut_linked(ear, tris, 2)
            else:
                _split_earcut(ear, tris)
            break


def _sector_contains_sector(m, p):
    return _area(m.prev, m, p.prev) < 0 and _area(p.next, m, m.next) < 0


def _find_hole_bridge(hole, outer):
    p = outer
    hx, hy = hole.x, hole.y
    qx = -float("inf")
    m = None
    if _equals(hole, p):
        return p
    while True:
        if _equals(hole, p.next):
            return p.next
        if hy <= p.y and hy >= p.next.y and p.next.y != p.y:
            x = p.x + (hy - p.y) * (p.next.x - p.x) / (p.next.y - p.y)
            if x <= hx and x > qx:
                qx = x
                m = p if p.x < p.next.x else p.next
                if x == hx:
                    return m
        p = p.next
        if p is outer:
            break
    if m is None:
        return None
    stop = m
    mx, my = m.x, m.y
    tan_min = float("inf")
    p = m
    while True:
        if (hx >= p.x and p.x >= mx and hx != p.x and
                _point_in_triangle(hx if hy < my else qx, hy, mx, my, qx if hy < my else hx, hy, p.x, p.y)):
            tan = abs(hy - p.y) / (hx - p.x)
            if _locally_inside(p, hole) and (
                    tan < tan_min or (tan == tan_min and (p.x > m.x or (p.x == m.x and _sector_contains_sector(m, p))))):
                m = p
                tan_min = tan
        p = p.next
        if p is stop:
            break
    return m


def _eliminate_holes(data, ranges, outer):
    queue = []
    for start, end in ranges:
        lst = _linked_list(data, start, end, False)
        if lst is lst.next:
            lst.steiner = True
        left = lst
        p = lst
        while True:
            if p.x < left.x or (p.x == left.x and p.y < left.y):
                left = p
            p = p.next
            if p is lst:
                break
        queue.append(left)
    queue.sort(key=lambda n: (n.x, n.y))
    for hole in queue:
        bridge = _find_hole_bridge(hole, outer)
        if bridge is None:
            continue
        rev = _split_polygon(bridge, hole)
        _filter_points(rev, rev.next)
        outer = _filter_points(bridge, bridge.next)
    return outer


def _fix_t_junctions(verts, tris, eps=1e-7):
    """Split cap triangles whose edges pass through another ring vertex.

    Earcut may span collinear edges of neighbouring holes with one triangle
    edge; the walls still use every vertex, so split to keep shells closed."""
    order = sorted(range(len(verts)), key=lambda i: verts[i][0])
    xs = [verts[i][0] for i in order]
    import bisect
    out = []
    work = list(tris)
    while work:
        i, j, k = work.pop()
        split = None
        for a, b, c in ((i, j, k), (j, k, i), (k, i, j)):
            ax, ay = verts[a]
            bx, by = verts[b]
            lo, hi = (ax, bx) if ax < bx else (bx, ax)
            ylo, yhi = (ay, by) if ay < by else (by, ay)
            ln = math.hypot(bx - ax, by - ay)
            if ln == 0:
                continue
            for q in order[bisect.bisect_left(xs, lo - eps):bisect.bisect_right(xs, hi + eps)]:
                if q == a or q == b:
                    continue
                qx, qy = verts[q]
                if not (ylo - eps <= qy <= yhi + eps):
                    continue
                if (qx == ax and qy == ay) or (qx == bx and qy == by):
                    continue
                if abs((bx - ax) * (qy - ay) - (by - ay) * (qx - ax)) / ln < eps:
                    t = ((qx - ax) * (bx - ax) + (qy - ay) * (by - ay)) / (ln * ln)
                    if eps < t < 1 - eps:
                        split = (a, b, c, q)
                        break
            if split:
                break
        if split:
            a, b, c, q = split
            work.append((a, q, c))
            work.append((q, b, c))
        else:
            out.append((i, j, k))
    return out


def earcut(rings):
    """Triangulate ``[outer, hole, hole, ...]``. Returns (vertices, index triples)."""
    verts = [p for ring in rings for p in ring]
    n0 = len(rings[0])
    outer = _linked_list(verts, 0, n0, True)
    tris = []
    if outer is None or outer.next is outer.prev:
        return verts, tris
    if len(rings) > 1:
        ranges = []
        s = n0
        for ring in rings[1:]:
            ranges.append((s, s + len(ring)))
            s += len(ring)
        outer = _eliminate_holes(verts, ranges, outer)
    _earcut_linked(outer, tris, 0)
    if len(rings) > 1:
        tris = _fix_t_junctions(verts, tris)
    return verts, tris


# --------------------------------------------------------------------------
# Solid primitives
# --------------------------------------------------------------------------
def _flip(tris):
    return [(a, c, b) for a, b, c in tris]


def prism(outer, holes=(), z0=0.0, z1=1.0, name="prism"):
    """Extrude a polygon with holes from z0 to z1 (closed shell)."""
    outer = ensure_ccw(clean_ring(outer))
    holes = [ensure_cw(clean_ring(h)) for h in holes]
    if holes:
        validate_profile(outer, holes, name)
    verts, idx = earcut([outer] + holes)
    out = []
    for i, j, k in idx:
        a, b, c = verts[i], verts[j], verts[k]
        cr = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if cr == 0:
            continue
        if cr < 0:
            b, c = c, b
        out.append(((a[0], a[1], z1), (b[0], b[1], z1), (c[0], c[1], z1)))
        out.append(((a[0], a[1], z0), (c[0], c[1], z0), (b[0], b[1], z0)))
    for ring in [outer] + holes:
        n = len(ring)
        for i in range(n):
            (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % n]
            a, b, c, d = (x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)
            out.append((a, b, c))
            out.append((a, c, d))
    return out


def tapered_prism(levels, holes=(), name="tapered_prism"):
    """Prism whose outline changes with height (chamfers, knife edges).

    ``levels`` is ``[(z, outline), ...]`` bottom to top; every outline has the
    same vertex count and vertex i corresponds between levels.  ``holes`` are
    vertical through-holes that must lie inside the bottom and top outlines.
    Emits one closed shell (caps are earcut with the holes, walls are quads)."""
    rings = []
    for z, ring in levels:
        ring = [(float(x), float(y)) for x, y in ring]
        if signed_area(ring) < 0:
            ring = ring[::-1]
        rings.append((z, ring))
    n = len(rings[0][1])
    if any(len(r) != n for _z, r in rings):
        raise ValueError("%s: levels need equal vertex counts" % name)
    holes = [ensure_cw(clean_ring(h)) for h in holes]
    (z0, bot), (z1, top) = rings[0], rings[-1]
    if holes:
        validate_profile(bot, holes, name)
        validate_profile(top, holes, name)
    out = []
    for ring, z, up in ((bot, z0, False), (top, z1, True)):
        verts, idx = earcut([ring] + holes)
        for i, j, k in idx:
            a, b, c = verts[i], verts[j], verts[k]
            cr = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if cr == 0:
                continue
            if (cr < 0) == up:
                b, c = c, b
            out.append(((a[0], a[1], z), (b[0], b[1], z), (c[0], c[1], z)))
    for (za, ra), (zb, rb) in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            a, b = (ra[i][0], ra[i][1], za), (ra[j][0], ra[j][1], za)
            c, d = (rb[j][0], rb[j][1], zb), (rb[i][0], rb[i][1], zb)
            out.append((a, b, c))
            out.append((a, c, d))
    for h in holes:
        m = len(h)
        for i in range(m):
            (x0, y0), (x1, y1) = h[i], h[(i + 1) % m]
            a, b, c, d = (x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)
            out.append((a, b, c))
            out.append((a, c, d))
    return out


def offset_edges(ring, dists):
    """Move edge i of a CCW ring inwards by ``dists[i]`` (0 keeps it) and
    return the new vertices (intersections of neighbouring offset lines)."""
    n = len(ring)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        nx, ny = -dy / ln, dx / ln               # inward normal of a CCW ring
        d = dists[i]
        lines.append(((x0 + nx * d, y0 + ny * d), (dx, dy)))
    out = []
    for i in range(n):
        (p, u), (q, v) = lines[i - 1], lines[i]
        den = u[0] * v[1] - u[1] * v[0]
        if abs(den) < 1e-12:
            out.append(q)
            continue
        t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
        out.append((p[0] + u[0] * t, p[1] + u[1] * t))
    return out


def map_plane(tris, plane):
    """Map profile coordinates (u, v, w) into a world plane.

    'xy': (u, v, w) -> (x, y, z)     'xz': (u, v, w) -> (x=u, y=w, z=v)
    'yz': (u, v, w) -> (x=w, y=u, z=v)
    """
    if plane == "xy":
        return tris
    if plane == "xz":
        return [((a[0], a[2], a[1]), (c[0], c[2], c[1]), (b[0], b[2], b[1])) for a, b, c in tris]
    if plane == "yz":
        return [((a[2], a[0], a[1]), (b[2], b[0], b[1]), (c[2], c[0], c[1])) for a, b, c in tris]
    raise ValueError(plane)


def extrude(outer, holes=(), w0=0.0, w1=1.0, plane="xy", name="extrude"):
    """Extrude a 2D profile drawn in ``plane`` between w0 and w1 along its normal axis."""
    return map_plane(prism(outer, holes, w0, w1, name), plane)


def _ang(p):
    return math.atan2(p[1], p[0]) % TAU


def _star_resample(poly, angles):
    poly = ensure_ccw(poly)
    n = len(poly)
    ang = [_ang(p) for p in poly]
    k = min(range(n), key=lambda i: ang[i])
    poly = poly[k:] + poly[:k]
    ang = ang[k:] + ang[:k]
    res = []
    j = 0
    for th in angles:
        while j + 1 < n and ang[j + 1] <= th:
            j += 1
        if th < ang[0]:
            a, b = poly[-1], poly[0]
        else:
            a, b = poly[j], poly[(j + 1) % n]
        dx, dy = math.cos(th), math.sin(th)
        ex, ey = b[0] - a[0], b[1] - a[1]
        den = dx * ey - dy * ex
        if abs(den) < 1e-15:
            res.append(a)
            continue
        s = (a[0] * dy - a[1] * dx) / den
        s = max(0.0, min(1.0, s))
        res.append((a[0] + s * ex, a[1] + s * ey))
    return res


def star_band(outer, inner, z0, z1, keep=None):
    """Ring prism between two outlines that are star-shaped about the origin.

    Both outlines are resampled on the union of their vertex angles, so any
    pair (gear + hex bore, tube, rounded-rect wall) gives a clean closed band.
    ``keep(theta)`` may drop angular cells (radial windows / notches); every
    contiguous run of kept cells becomes its own capped shell.
    """
    angs = sorted(set(round(_ang(p), 10) for p in list(outer) + list(inner)))
    O = _star_resample(outer, angs)
    I = _star_resample(inner, angs)
    n = len(angs)
    cells = list(range(n))
    if keep is not None:
        kept = []
        for i in cells:
            a0 = angs[i]
            a1 = angs[(i + 1) % n] + (TAU if i == n - 1 else 0.0)
            if keep(((a0 + a1) / 2.0) % TAU):
                kept.append(i)
    else:
        kept = cells
    out = []

    def cell(i):
        j = (i + 1) % n
        o0, o1, i0, i1 = O[i], O[j], I[i], I[j]
        top = [(o0[0], o0[1], z1), (o1[0], o1[1], z1), (i1[0], i1[1], z1), (i0[0], i0[1], z1)]
        bot = [(o0[0], o0[1], z0), (o1[0], o1[1], z0), (i1[0], i1[1], z0), (i0[0], i0[1], z0)]
        out.append((top[0], top[1], top[2]))
        out.append((top[0], top[2], top[3]))
        out.append((bot[0], bot[2], bot[1]))
        out.append((bot[0], bot[3], bot[2]))
        # outer wall
        out.append((bot[0], bot[1], top[1]))
        out.append((bot[0], top[1], top[0]))
        # inner wall (faces the bore)
        out.append((bot[2], bot[3], top[3]))
        out.append((bot[2], top[3], top[2]))

    def cap(i, start):
        o, ii = O[i], I[i]
        a, b = (ii[0], ii[1], z0), (o[0], o[1], z0)
        c, d = (o[0], o[1], z1), (ii[0], ii[1], z1)
        if start:
            out.append((a, b, c))
            out.append((a, c, d))
        else:
            out.append((b, a, d))
            out.append((b, d, c))

    if len(kept) == n:
        for i in kept:
            cell(i)
        return out
    kset = set(kept)
    for i in kept:
        cell(i)
        if (i - 1) % n not in kset:
            cap(i, True)
        if (i + 1) % n not in kset:
            cap((i + 1) % n, False)
    return out


def _newell(poly):
    nx = ny = nz = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0, z0 = poly[i]
        x1, y1, z1 = poly[(i + 1) % n]
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    return nx, ny, nz


def _centroid(poly):
    n = float(len(poly))
    return (sum(p[0] for p in poly) / n, sum(p[1] for p in poly) / n, sum(p[2] for p in poly) / n)


def _cap(poly, direction):
    nx, ny, nz = _newell(poly)
    ax = max(range(3), key=lambda k: abs((nx, ny, nz)[k]))
    keep = [k for k in range(3) if k != ax]
    pts2 = [(p[keep[0]], p[keep[1]]) for p in poly]
    verts, idx = earcut([pts2])
    out = []
    for i, j, k in idx:
        a, b, c = poly[i], poly[j], poly[k]
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        cx, cy, cz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        d = cx * direction[0] + cy * direction[1] + cz * direction[2]
        if d == 0:
            continue
        out.append((a, b, c) if d > 0 else (a, c, b))
    return out


def loft(sections):
    """Sweep closed 3D sections (equal vertex count) into a capped solid."""
    n = len(sections[0])
    assert all(len(s) == n for s in sections), "loft sections need equal point counts"
    c0, c1 = _centroid(sections[0]), _centroid(sections[-1])
    d = (c1[0] - c0[0], c1[1] - c0[1], c1[2] - c0[2])
    N = _newell(sections[0])
    if N[0] * d[0] + N[1] * d[1] + N[2] * d[2] < 0:
        sections = [list(reversed(s)) for s in sections]
    out = []
    for s0, s1 in zip(sections, sections[1:]):
        for i in range(n):
            a0, b0 = s0[i], s0[(i + 1) % n]
            a1, b1 = s1[i], s1[(i + 1) % n]
            out.append((a0, b0, b1))
            out.append((a0, b1, a1))
    out += _cap(sections[0], (-d[0], -d[1], -d[2]))
    out += _cap(sections[-1], d)
    return out


# --------------------------------------------------------------------------
# Transforms
# --------------------------------------------------------------------------
def affine(tris, m, t=(0.0, 0.0, 0.0)):
    det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) -
           m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) +
           m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))

    def f(p):
        x, y, z = p
        return (m[0][0] * x + m[0][1] * y + m[0][2] * z + t[0],
                m[1][0] * x + m[1][1] * y + m[1][2] * z + t[1],
                m[2][0] * x + m[2][1] * y + m[2][2] * z + t[2])
    if det < 0:
        return [(f(a), f(c), f(b)) for a, b, c in tris]
    return [(f(a), f(b), f(c)) for a, b, c in tris]


def translate(tris, dx=0.0, dy=0.0, dz=0.0):
    return [((a[0] + dx, a[1] + dy, a[2] + dz), (b[0] + dx, b[1] + dy, b[2] + dz),
             (c[0] + dx, c[1] + dy, c[2] + dz)) for a, b, c in tris]


def rot_matrix(axis, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    if axis == "x":
        return ((1, 0, 0), (0, c, -s), (0, s, c))
    if axis == "y":
        return ((c, 0, s), (0, 1, 0), (-s, 0, c))
    return ((c, -s, 0), (s, c, 0), (0, 0, 1))


def rotate(tris, axis, deg):
    return affine(tris, rot_matrix(axis, deg))


def mirror(tris, axis):
    m = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    k = "xyz".index(axis)
    m[k][k] = -1
    return affine(tris, m)


def merge(*groups):
    out = []
    for g in groups:
        out.extend(g)
    return out


def bbox(tris):
    xs = [p[0] for t in tris for p in t]
    ys = [p[1] for t in tris for p in t]
    zs = [p[2] for t in tris for p in t]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def place_on_bed(tris):
    """Translate so the bounding box minimum sits at the origin (bed corner)."""
    (x0, y0, z0), _ = bbox(tris)
    return translate(tris, -x0, -y0, -z0)


# --------------------------------------------------------------------------
# STL I/O and checks
# --------------------------------------------------------------------------
def _normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    ln = math.sqrt(nx * nx + ny * ny + nz * nz)
    if ln == 0:
        return 0.0, 0.0, 0.0
    return nx / ln, ny / ln, nz / ln


def write_stl(path, tris, title="fpv-supercar part"):
    header = ("fpv-supercar | %s" % title).encode("ascii", "replace")[:80].ljust(80, b" ")
    buf = bytearray(header)
    buf += struct.pack("<I", len(tris))
    pack = struct.Struct("<12fH").pack
    for a, b, c in tris:
        n = _normal(a, b, c)
        buf += pack(n[0], n[1], n[2], a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2], 0)
    with open(path, "wb") as f:
        f.write(bytes(buf))


def read_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    n = struct.unpack_from("<I", data, 80)[0]
    if len(data) != 84 + 50 * n:
        raise ValueError("%s: truncated or ASCII STL" % path)
    unpack = struct.Struct("<12fH").unpack_from
    tris = []
    off = 84
    for _ in range(n):
        v = unpack(data, off)
        tris.append(((v[3], v[4], v[5]), (v[6], v[7], v[8]), (v[9], v[10], v[11])))
        off += 50
    return tris


def mesh_report(tris):
    """Triangle count, bbox, signed volume, finiteness, degenerate & open-edge counts."""
    finite = True
    inf = float("inf")
    mn = [inf, inf, inf]
    mx = [-inf, -inf, -inf]
    vol = 0.0
    area = 0.0
    degenerate = 0
    edges = {}
    for a, b, c in tris:
        for p in (a, b, c):
            for k in range(3):
                v = p[k]
                if not math.isfinite(v):
                    finite = False
                if v < mn[k]:
                    mn[k] = v
                if v > mx[k]:
                    mx[k] = v
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) +
                a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        ar = 0.5 * math.sqrt((uy * vz - uz * vy) ** 2 + (uz * vx - ux * vz) ** 2 + (ux * vy - uy * vx) ** 2)
        area += ar
        if ar < 1e-9:
            degenerate += 1
        ka = (round(a[0], 3), round(a[1], 3), round(a[2], 3))
        kb = (round(b[0], 3), round(b[1], 3), round(b[2], 3))
        kc = (round(c[0], 3), round(c[1], 3), round(c[2], 3))
        for e in ((ka, kb), (kb, kc), (kc, ka)):
            edges[e] = edges.get(e, 0) + 1
    open_edges = 0
    for (p, q), cnt in edges.items():
        diff = cnt - edges.get((q, p), 0)
        if diff > 0:
            open_edges += diff
    return {
        "triangles": len(tris),
        "min": tuple(mn),
        "max": tuple(mx),
        "size": tuple(mx[k] - mn[k] for k in range(3)),
        "volume": vol,
        "area": area,
        "finite": finite,
        "degenerate": degenerate,
        "open_edges": open_edges,
    }
