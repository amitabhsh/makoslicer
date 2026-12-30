#!/usr/bin/env python3
"""Write the independent validation models for MakoSlicer as binary STL files.

Usage: python3 tools/make_models.py OUTDIR [--huge]

Every shape is an original procedural construction. Only numpy is used, so the
file shares no code with the slicer under test. Each model is one binary STL
file made of one or more shells. Every shell is checked for closure (each
undirected edge used by exactly two triangles, in opposite directions), for
outward orientation (positive signed volume) and for degenerate triangles.
Shells of one model may overlap; each shell is closed on its own.
"""

import argparse
import os
import struct
import sys

import numpy as np

EPS = 1e-9
HEADER = b"MakoSlicer independent validation model"


# ---------------------------------------------------------------- 2D polygons

def _area2(poly):
    """Twice the signed area of a polygon given as an (n, 2) array."""
    x = poly[:, 0]
    y = poly[:, 1]
    return float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y))


def _cross(ox, oy, ax, ay, bx, by):
    """Z component of (a - o) x (b - o), broadcasting over arrays."""
    return (ax - ox) * (by - oy) - (ay - oy) * (bx - ox)


def _in_polygon(p, poly):
    """Even-odd point-in-polygon test for one point."""
    x, y = p
    xs = poly[:, 0]
    ys = poly[:, 1]
    xn = np.roll(xs, -1)
    yn = np.roll(ys, -1)
    crosses = (ys > y) != (yn > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xint = xs + (y - ys) * (xn - xs) / (yn - ys)
    return bool(np.count_nonzero(crosses & (x < xint)) % 2)


def _segments(pts, ring, remaining):
    """All boundary segments of the current ring and of the holes not yet bridged."""
    idx = np.asarray(ring, dtype=np.int64)
    segs = [np.stack([pts[idx], pts[np.roll(idx, -1)]], axis=1)]
    for s, n in remaining:
        ia = np.arange(s, s + n)
        ib = s + (np.arange(n) + 1) % n
        segs.append(np.stack([pts[ia], pts[ib]], axis=1))
    return np.concatenate(segs)


def _segment_clear(p, q, segs):
    """True when the open segment p-q crosses no segment in segs."""
    ax, ay = segs[:, 0, 0], segs[:, 0, 1]
    bx, by = segs[:, 1, 0], segs[:, 1, 1]
    d1 = _cross(p[0], p[1], q[0], q[1], ax, ay)
    d2 = _cross(p[0], p[1], q[0], q[1], bx, by)
    d3 = _cross(ax, ay, bx, by, p[0], p[1])
    d4 = _cross(ax, ay, bx, by, q[0], q[1])
    return not np.any((d1 * d2 < 0) & (d3 * d4 < 0))


def _ear_free(pa, pb, pc, rest):
    """True when no remaining vertex lies in the closed triangle pa-pb-pc."""
    xs = rest[:, 0]
    ys = rest[:, 1]
    d1 = _cross(pa[0], pa[1], pb[0], pb[1], xs, ys)
    d2 = _cross(pb[0], pb[1], pc[0], pc[1], xs, ys)
    d3 = _cross(pc[0], pc[1], pa[0], pa[1], xs, ys)
    inside = (d1 >= -EPS) & (d2 >= -EPS) & (d3 >= -EPS)
    same = np.zeros(len(rest), dtype=bool)
    for v in (pa, pb, pc):
        same |= np.abs(rest - v).max(axis=1) < EPS
    return not np.any(inside & ~same)


def _ear_clip(pts, ring):
    """Ear clipping of one weakly simple counter-clockwise ring.

    Proper ears are clipped first. A straight vertex (collinear neighbours) is
    removed only when no proper ear exists, and then its zero-area triangle is
    kept so that the cap still uses every boundary edge that the walls use.
    """
    idx = list(ring)
    tris = []
    i = 0
    fails = 0
    while len(idx) > 3:
        n = len(idx)
        i %= n
        a, b, c = idx[(i - 1) % n], idx[i], idx[(i + 1) % n]
        pa, pb, pc = pts[a], pts[b], pts[c]
        cr = _cross(pa[0], pa[1], pb[0], pb[1], pc[0], pc[1])
        if cr > EPS and _ear_free(pa, pb, pc, pts[np.asarray(idx)]):
            tris.append((a, b, c))
            del idx[i]
            fails = 0
            continue
        i += 1
        fails += 1
        if fails > n:
            straight = _straight_index(pts, idx)
            if straight is None:
                raise ValueError("ear clipping found no ear")
            j = straight
            tris.append((idx[(j - 1) % len(idx)], idx[j], idx[(j + 1) % len(idx)]))
            del idx[j]
            fails = 0
    tris.append(tuple(idx))
    return tris


def _straight_index(pts, idx):
    """Index in idx of a vertex whose neighbours are collinear with it, or None."""
    n = len(idx)
    for j in range(n):
        a, b, c = idx[(j - 1) % n], idx[j], idx[(j + 1) % n]
        pa, pb, pc = pts[a], pts[b], pts[c]
        if abs(_cross(pa[0], pa[1], pb[0], pb[1], pc[0], pc[1])) <= EPS:
            return j
    return None


def triangulate(outer, holes=()):
    """Triangulate a polygon with holes by bridging the holes and ear clipping.

    Returns (points, triangles, edges). points is (n, 2); triangles is (m, 3)
    counter-clockwise index triples; edges is (k, 2) with the original boundary
    edges, the interior lying on their left.
    """
    outer = np.asarray(outer, dtype=float)
    if _area2(outer) < 0:
        outer = outer[::-1]
    loops = []
    for h in holes:
        h = np.asarray(h, dtype=float)
        if _area2(h) > 0:
            h = h[::-1]
        loops.append(h)
    pts = np.vstack([outer] + loops)
    ranges = []
    start = len(outer)
    for h in loops:
        ranges.append((start, len(h)))
        start += len(h)
    edges = []
    for s, n in [(0, len(outer))] + ranges:
        for i in range(n):
            edges.append((s + i, s + (i + 1) % n))
    ring = list(range(len(outer)))
    order = sorted(range(len(ranges)),
                   key=lambda k: -pts[ranges[k][0]:ranges[k][0] + ranges[k][1], 0].max())
    for pos_k, k in enumerate(order):
        hs, hn = ranges[k]
        hidx = list(range(hs, hs + hn))
        j = max(range(hn), key=lambda q: pts[hs + q, 0])
        p = pts[hs + j]
        segs = _segments(pts, ring, [ranges[m] for m in order[pos_k + 1:]])
        best = None
        for c in sorted(set(ring), key=lambda c: float(np.sum((pts[c] - p) ** 2))):
            q = pts[c]
            if not _segment_clear(p, q, segs):
                continue
            mid = 0.5 * (p + q)
            if not _in_polygon(mid, outer):
                continue
            if any(_in_polygon(mid, h) for h in loops):
                continue
            best = c
            break
        if best is None:
            raise ValueError("no visible bridge for a hole")
        pos = ring.index(best)
        rot = hidx[j:] + hidx[:j] + [hidx[j]]
        ring = ring[:pos + 1] + rot + [best] + ring[pos + 1:]
    tris = _ear_clip(pts, ring)
    return (pts, np.asarray(tris, dtype=np.int64).reshape(-1, 3),
            np.asarray(edges, dtype=np.int64).reshape(-1, 2))


def rect(x0, y0, x1, y1):
    """Counter-clockwise rectangle outline."""
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def circle(cx, cy, r, n):
    """Regular n-gon approximating a circle, counter-clockwise."""
    a = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    return np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)])


# ------------------------------------------------------------------ closed solids

def prism(outline, holes=(), w0=0.0, w1=1.0, plane="xy"):
    """Closed prism over a 2D outline with holes, extruded from w0 to w1.

    plane "xy": the outline is (x, y) and the extrusion runs along z.
    plane "xz": the outline is (x, z) and the extrusion runs along y.
    """
    pts, tris, edges = triangulate(outline, holes)
    n = len(pts)
    u = pts[:, 0]
    v = pts[:, 1]
    verts = np.empty((2 * n, 3))
    if plane == "xy":
        verts[:n] = np.column_stack([u, v, np.full(n, w1)])
        verts[n:] = np.column_stack([u, v, np.full(n, w0)])
    elif plane == "xz":
        verts[:n] = np.column_stack([u, np.full(n, w1), v])
        verts[n:] = np.column_stack([u, np.full(n, w0), v])
    else:
        raise ValueError(plane)
    top = tris
    bottom = tris[:, ::-1] + n
    p = edges[:, 0]
    q = edges[:, 1]
    wall1 = np.column_stack([n + p, n + q, q])
    wall2 = np.column_stack([n + p, q, p])
    idx = np.concatenate([top, bottom, wall1, wall2])
    return orient(verts[idx])


def signed_volume(tris):
    """Signed volume of a closed shell given as (n, 3, 3) triangles."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def orient(tris):
    """Flip the whole shell when its signed volume is negative."""
    if signed_volume(tris) < 0:
        return tris[:, ::-1, :].copy()
    return tris


def fan(ring, center, outward):
    """Triangle fan from center to a planar ring, each triangle facing outward."""
    r0 = ring
    r1 = np.roll(ring, -1, axis=0)
    c = np.broadcast_to(center, ring.shape)
    tri = np.stack([c, r0, r1], axis=1)
    nrm = np.cross(r0 - c, r1 - c)
    flip = nrm @ np.asarray(outward, dtype=float) < 0
    tri[flip] = tri[flip][:, [0, 2, 1]]
    return tri


def tube(grid, centers, start_cap, end_cap):
    """Closed surface from a ring grid P of shape (nu, nv, 3).

    The u index wraps around; the v index runs from the start ring to the end
    ring, which are closed by fans. centers (nv, 3) lie on the axis of each ring
    and fix the outward side. start_cap and end_cap are (center, outward) pairs.
    """
    nu, nv, _ = grid.shape
    nxt = (np.arange(nu) + 1) % nu
    a = grid[:, :-1]
    d = grid[:, 1:]
    b = grid[nxt, :-1]
    c = grid[nxt, 1:]
    t1 = np.stack([a, b, c], axis=2).reshape(-1, 3, 3)
    t2 = np.stack([a, c, d], axis=2).reshape(-1, 3, 3)
    body = np.concatenate([t1, t2])
    jj = np.tile(np.arange(nv - 1), nu)
    jj = np.concatenate([jj, jj])
    nrm = np.cross(body[:, 1] - body[:, 0], body[:, 2] - body[:, 0])
    mid = body.mean(axis=1) - centers[jj]
    if float(np.einsum("ij,ij->i", nrm, mid).sum()) < 0:
        body = body[:, ::-1].copy()
    s_fan = fan(grid[:, 0], start_cap[0], start_cap[1])
    e_fan = fan(grid[:, -1], end_cap[0], end_cap[1])
    return orient(np.concatenate([body, s_fan, e_fan]))


# --------------------------------------------------------------- shell checks

def shell_report(tris):
    """Closure, degeneracy and volume of one shell of float triangles."""
    flat = np.ascontiguousarray(tris.reshape(-1, 3), dtype=np.float32)
    view = flat.view(np.dtype((np.void, 12))).reshape(-1)
    uniq, inv = np.unique(view, return_inverse=True)
    ids = np.asarray(inv).reshape(-1, 3).astype(np.int64)
    nvert = len(uniq)
    a = ids.reshape(-1)
    b = np.roll(ids, -1, axis=1).reshape(-1)
    degenerate = int(np.count_nonzero(a == b))
    lo = np.minimum(a, b)
    hi = np.maximum(a, b)
    key = lo * nvert + hi
    sign = np.where(a < b, 1.0, -1.0)
    ukey, kinv, counts = np.unique(key, return_inverse=True, return_counts=True)
    sums = np.bincount(np.asarray(kinv).reshape(-1), weights=sign, minlength=len(ukey))
    open_edges = int(np.count_nonzero(counts != 2))
    unpaired = int(np.count_nonzero(np.abs(sums) > 0.5))
    vol = signed_volume(tris.astype(np.float64))
    return {
        "closed": open_edges == 0 and unpaired == 0 and degenerate == 0,
        "open_edges": open_edges,
        "unpaired": unpaired,
        "degenerate": degenerate,
        "volume": vol,
    }


# ------------------------------------------------------------------ the models

def model_cube():
    return [prism(rect(-10, -10, 10, 10), (), 0.0, 20.0)]


def model_calib():
    shells = []
    plate_holes = [circle(88, 32, 2.5, 24), circle(110, 32, 2.5, 24)]
    shells.append(prism(rect(0, 0, 120, 40), plate_holes, 0.0, 3.0))
    # 45 degree overhang: underside from the tip at (25, 20) down to (8, 3)
    shells.append(prism([(5, 3), (5, 20), (25, 20), (8, 3)], (), 0.0, 20.0, "xz"))
    # 20 degree overhang: underside from the tip at (65, 13) down to (37.53, 3)
    run = 10.0 / np.tan(np.radians(20.0))
    shells.append(prism([(35, 3), (35, 13), (65, 13), (65 - run, 3)], (), 0.0, 20.0, "xz"))
    # bridge with a clearance of 7 mm under it
    shells.append(prism([(75, 3), (75, 14), (106, 14), (106, 3), (101, 3), (101, 10),
                         (80, 10), (80, 3)], (), 0.0, 20.0, "xz"))
    # thin walls of 0.4, 0.8 and 1.2 mm
    for y0, t in ((25.0, 0.4), (27.0, 0.8), (30.0, 1.2)):
        shells.append(prism(rect(5, y0, 20, y0 + t), (), 3.0, 13.0))
    # three pegs of 6 mm diameter
    for x in (40.0, 50.0, 60.0):
        shells.append(prism(circle(x, 33.0, 3.0, 32), (), 3.0, 13.0))
    # spherical cap of radius 8 and height 5 standing on the bed, separate from the plate
    radius, height = 8.0, 5.0
    cx, cy = 132.0, 20.0
    zc = height - radius
    theta_b = np.arccos(-zc / radius)
    shells.append(sphere_cap(cx, cy, zc, radius, theta_b))
    return shells


def sphere_cap(cx, cy, zc, radius, theta_b, nu=96, nv=60):
    """Spherical cap with its flat base on z = 0."""
    th = np.linspace(1e-3, theta_b, nv)
    ph = np.linspace(0.0, 2.0 * np.pi, nu, endpoint=False)
    t = th[None, :]
    p = ph[:, None]
    grid = np.stack([cx + radius * np.sin(t) * np.cos(p),
                     cy + radius * np.sin(t) * np.sin(p),
                     zc + radius * np.cos(t) * np.ones_like(p)], axis=2)
    centers = np.tile([cx, cy, zc], (nv, 1)).astype(float)
    top = (np.array([cx, cy, zc + radius]), np.array([0.0, 0.0, 1.0]))
    base = (np.array([cx, cy, 0.0]), np.array([0.0, 0.0, -1.0]))
    return tube(grid, centers, top, base)


def model_tee():
    outline = [(-5, 0), (5, 0), (5, 50), (60, 50), (60, 60), (-60, 60), (-60, 50), (-5, 50)]
    return [prism(outline, (), 0.0, 20.0, "xz")]


def model_vase():
    nu, nv = 400, 250
    th = np.linspace(0.0, 2.0 * np.pi, nu, endpoint=False)
    z = np.linspace(0.0, 120.0, nv)
    radius = 26.0 + 7.0 * np.sin(np.pi * z / 120.0)
    twist = np.pi * z / 120.0
    lobes = 1.0 + 0.16 * np.cos(5.0 * (th[:, None] - twist[None, :]))
    r = radius[None, :] * lobes
    grid = np.stack([r * np.cos(th)[:, None], r * np.sin(th)[:, None],
                     np.broadcast_to(z, (nu, nv))], axis=2)
    centers = np.column_stack([np.zeros(nv), np.zeros(nv), z])
    bottom = (np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.0, -1.0]))
    top = (np.array([0.0, 0.0, 120.0]), np.array([0.0, 0.0, 1.0]))
    return [tube(grid, centers, bottom, top)]


def model_gear():
    teeth, r_root, r_tip = 60, 54.0, 60.0
    pitch = 2.0 * np.pi / teeth
    outline = []
    for k in range(teeth):
        a = k * pitch
        for frac, r in ((0.0, r_root), (0.2, r_tip), (0.45, r_tip), (0.65, r_root)):
            outline.append((r * np.cos(a + frac * pitch), r * np.sin(a + frac * pitch)))
    holes = [circle(0.0, 0.0, 10.0, 48)]
    for k in range(6):
        ang = k * np.pi / 3.0
        holes.append(circle(30.0 * np.cos(ang), 30.0 * np.sin(ang), 4.0, 24))
    return [prism(outline, holes, 0.0, 12.0)]


def model_shark():
    nu, nv = 200, 250
    t = np.linspace(0.0, 1.0, nv)
    x = -75.0 + 150.0 * t
    s = np.sin(np.pi * t)
    w = 0.5 + 19.0 * np.power(s, 0.6) * (1.0 - 0.35 * t)
    h = 0.5 + 17.0 * np.power(s, 0.5) * (1.0 - 0.25 * t)
    zc = 0.9 * h
    phi = np.linspace(0.0, 2.0 * np.pi, nu, endpoint=False)
    y = w[None, :] * np.cos(phi)[:, None]
    z = np.maximum(zc[None, :] + h[None, :] * np.sin(phi)[:, None], 0.0)
    grid = np.stack([np.broadcast_to(x, (nu, nv)), y, z], axis=2)
    centers = np.column_stack([x, np.zeros(nv), zc])
    nose = (np.array([x[0], 0.0, zc[0]]), np.array([-1.0, 0.0, 0.0]))
    tail = (np.array([x[-1], 0.0, zc[-1]]), np.array([1.0, 0.0, 0.0]))
    body = tube(grid, centers, nose, tail)
    shells = [body]
    shells.append(prism([(-38, 22), (-22, 46), (-10, 26), (-6, 22)], (), -1.0, 1.0, "xz"))
    shells.append(prism([(62, -1.5), (80, -22), (84, -20), (74, 0), (84, 20), (80, 22), (62, 1.5)],
                        (), 8.0, 14.0))
    fin = [(-5, 16), (10, 30), (10, 28), (-2, 14)]
    shells.append(prism(fin, (), 2.0, 8.0))
    shells.append(prism([(px, -py) for px, py in fin], (), 2.0, 8.0))
    return shells


def model_bumpy(nu, nv, radius=50.0):
    th0 = 0.5 * np.pi / nv
    th = np.linspace(th0, np.pi - th0, nv)
    phi = np.linspace(0.0, 2.0 * np.pi, nu, endpoint=False)
    t = th[None, :]
    p = phi[:, None]
    disp = 0.012 * np.sin(t) ** 2 * (np.sin(7.0 * p + 3.0 * t) * np.cos(5.0 * t)
                                     + 0.5 * np.sin(13.0 * p - 4.0 * t)
                                     + 0.3 * np.sin(23.0 * p) * np.sin(9.0 * t))
    r = radius * (1.0 + disp)
    grid = np.stack([r * np.sin(t) * np.cos(p), r * np.sin(t) * np.sin(p), r * np.cos(t)], axis=2)
    centers = np.zeros((nv, 3))
    north = (np.array([0.0, 0.0, radius]), np.array([0.0, 0.0, 1.0]))
    south = (np.array([0.0, 0.0, -radius]), np.array([0.0, 0.0, -1.0]))
    return [tube(grid, centers, north, south)]


def _part_outline(kind):
    """Outline and holes of one small part of the 25-part plate."""
    if kind == 0:
        return rect(-12, -8, 12, 8), []
    if kind == 1:
        return list(circle(0, 0, 12, 40)), []
    if kind == 2:
        return [(-13, -7.5), (13, -7.5), (0, 15)], []
    if kind == 3:
        return [(-12, -12), (12, -12), (12, -4), (-4, -4), (-4, 12), (-12, 12)], []
    if kind == 4:
        return list(circle(0, 0, 13, 40)), [circle(0, 0, 7, 24)]
    if kind == 5:
        star = []
        for k in range(10):
            r = 13.0 if k % 2 == 0 else 6.0
            a = np.pi / 2 + k * np.pi / 5
            star.append((r * np.cos(a), r * np.sin(a)))
        return star, []
    return list(circle(0, 0, 12, 6)), []


def model_plate25():
    shells = []
    for i in range(25):
        row, col = divmod(i, 5)
        cx = -80.0 + 40.0 * col
        cy = -80.0 + 40.0 * row
        outline, holes = _part_outline(i % 6)
        outline = np.asarray(outline, dtype=float) + np.array([cx, cy])
        holes = [np.asarray(h, dtype=float) + np.array([cx, cy]) for h in holes]
        height = 3.0 + (i * 7) % 17
        shells.append(prism(outline, holes, 0.0, height))
    return shells


def model_lattice():
    shells = []
    ticks = [-45.0 + 10.0 * k for k in range(10)]
    levels = [5.0 + 5.0 * k for k in range(7)]
    for x in ticks:
        for y in ticks:
            shells.append(prism(rect(x - 1, y - 1, x + 1, y + 1), (), 0.0, 40.0))
    for y in ticks:
        for z in levels:
            shells.append(prism(rect(-50, y - 1, 50, y + 1), (), z - 1, z + 1))
    for x in ticks:
        for z in levels:
            shells.append(prism(rect(x - 1, -50, x + 1, 50), (), z - 1, z + 1))
    return shells


# ---------------------------------------------------------------- output

def normalise(shells):
    """Centre the model on x = y = 0 and put its lowest point on z = 0."""
    allv = np.concatenate([s.reshape(-1, 3) for s in shells])
    lo = allv.min(axis=0)
    hi = allv.max(axis=0)
    shift = np.array([-(lo[0] + hi[0]) / 2.0, -(lo[1] + hi[1]) / 2.0, -lo[2]])
    return [s + shift for s in shells]


def write_stl(path, shells):
    tris = np.concatenate(shells).astype(np.float32)
    n = len(tris)
    rec = np.zeros(n, dtype=[("normal", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    rec["v"] = tris
    nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]).astype(np.float64)
    length = np.linalg.norm(nrm, axis=1)
    length[length == 0] = 1.0
    rec["normal"] = (nrm / length[:, None]).astype(np.float32)
    with open(path, "wb") as f:
        f.write(HEADER.ljust(80, b" "))
        f.write(struct.pack("<I", n))
        rec.tofile(f)
    return n


def summarise(name, shells):
    """Self-check of one model; returns a row for the table and the problems found."""
    problems = []
    vol = 0.0
    for k, s in enumerate(shells):
        rep = shell_report(s)
        vol += rep["volume"]
        if not rep["closed"]:
            problems.append("%s shell %d: open %d, unpaired %d, degenerate %d"
                            % (name, k, rep["open_edges"], rep["unpaired"], rep["degenerate"]))
        if rep["volume"] <= 0:
            problems.append("%s shell %d: volume %.3f not positive" % (name, k, rep["volume"]))
    allv = np.concatenate([s.reshape(-1, 3) for s in shells])
    size = allv.max(axis=0) - allv.min(axis=0)
    tri_count = sum(len(s) for s in shells)
    return {"name": name, "triangles": tri_count, "size": size, "volume": vol,
            "shells": len(shells), "problems": problems}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("outdir")
    ap.add_argument("--huge", action="store_true", help="also write bumpy4m.stl (4 million triangles)")
    ap.add_argument("--sizes", action="store_true", help="also write the bumpy ball with 10 thousand to 3 million triangles")
    args = ap.parse_args(argv)
    os.makedirs(args.outdir, exist_ok=True)

    builders = [
        ("cube20.stl", model_cube),
        ("calib.stl", model_calib),
        ("tee.stl", model_tee),
        ("vase.stl", model_vase),
        ("gear.stl", model_gear),
        ("shark.stl", model_shark),
        ("bumpy1m.stl", lambda: model_bumpy(1000, 501)),
    ]
    if args.huge:
        builders.append(("bumpy4m.stl", lambda: model_bumpy(2000, 1001)))
    if args.sizes:
        for label, nu, nv in (("10k", 100, 51), ("30k", 174, 87), ("100k", 316, 159), ("300k", 548, 275), ("3m", 1732, 867)):
            builders.append(("bumpy%s.stl" % label, lambda nu=nu, nv=nv: model_bumpy(nu, nv)))
    builders += [
        ("plate25.stl", model_plate25),
        ("lattice.stl", model_lattice),
    ]

    rows = []
    all_problems = []
    for name, build in builders:
        shells = normalise(build())
        row = summarise(name, shells)
        all_problems.extend(row["problems"])
        write_stl(os.path.join(args.outdir, name), shells)
        rows.append(row)
        print("wrote %s" % os.path.join(args.outdir, name), file=sys.stderr)

    print("%-14s %11s %28s %14s %7s  %s" % ("model", "triangles", "size X x Y x Z (mm)",
                                            "volume (mm3)", "shells", "closed"))
    for r in rows:
        sx, sy, sz = r["size"]
        status = "ok" if not r["problems"] else "FAIL"
        print("%-14s %11d %28s %14.1f %7d  %s" % (
            r["name"], r["triangles"], "%.2f x %.2f x %.2f" % (sx, sy, sz),
            r["volume"], r["shells"], status))
    print("volume = sum of shell volumes; overlapping shells count their overlap twice.")
    for p in all_problems:
        print("PROBLEM: " + p)
    return 1 if all_problems else 0


if __name__ == "__main__":
    sys.exit(main())
