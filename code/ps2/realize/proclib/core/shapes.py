from __future__ import annotations

import math

import numpy as np

from .mesh import MeshData, circle


XZ = np.array([[1.0, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])

YZ = np.array([[0.0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]])


def offset_convex(pts, e):
    p = np.asarray(pts, float)
    if abs(e) < 1e-12:
        return p.copy()
    d_prev = p - np.roll(p, 1, axis=0)
    d_next = np.roll(p, -1, axis=0) - p
    n_prev = np.c_[d_prev[:, 1], -d_prev[:, 0]]
    n_next = np.c_[d_next[:, 1], -d_next[:, 0]]
    n_prev /= np.maximum(np.linalg.norm(n_prev, axis=1, keepdims=True), 1e-12)
    n_next /= np.maximum(np.linalg.norm(n_next, axis=1, keepdims=True), 1e-12)
    m = n_prev + n_next
    den = 1.0 + np.sum(n_prev * n_next, axis=1, keepdims=True)
    return p - e * m / np.maximum(den, 1e-6)


def rounded_poly(poly, rc, n=4):
    rc = max(float(rc), 4e-4)
    inner = offset_convex(poly, rc)
    k = len(inner)
    out = []
    for i in range(k):
        a, b, c = inner[i - 1], inner[i], inner[(i + 1) % k]
        e1, e2 = b - a, c - b
        a0 = math.atan2(-e1[0], e1[1])
        a1 = math.atan2(-e2[0], e2[1])
        while a1 < a0 - 1e-9:
            a1 += 2 * math.pi
        for j in range(n + 1):
            t = a0 + (a1 - a0) * j / n
            out.append((b[0] + rc * math.cos(t), b[1] + rc * math.sin(t)))
    return np.array(out)


def rect_poly(w, d, cx=0.0, cy=0.0):
    return np.array([[cx - w / 2, cy - d / 2], [cx + w / 2, cy - d / 2], [cx + w / 2, cy + d / 2],
                     [cx - w / 2, cy + d / 2]])


def trap_poly(wf, wr, y0, y1):
    return np.array([[-wf / 2, y0], [wf / 2, y0], [wr / 2, y1], [-wr / 2, y1]])


def ring_poly(poly, rc, n=4):
    def ring(e):
        return rounded_poly(offset_convex(poly, e), max(rc - e, 4e-4), n)
    return ring


def ring_ellipse(a, b, m=48, cx=0.0, cy=0.0):
    def ring(e):
        t = np.arange(m) * 2 * math.pi / m
        return np.c_[cx + (a - e) * np.cos(t), cy + (b - e) * np.sin(t)]
    return ring


def edge_profile(kind, t, ogee=False):
    if ogee and t >= 0.02:
        c = min(0.016, 0.45 * t)
        prof = [(c, 0.0), (0.7 * c, 0.18 * t), (0.25 * c, 0.4 * t), (0.0, 0.55 * t)]
        r = min(0.006, 0.2 * t) if kind == "crisp" else min(0.012, 0.35 * t)
        for j in range(4):
            a = (j / 3) * math.pi / 2
            prof.append((r * (1 - math.cos(a)), t - r + r * math.sin(a)))
        return prof
    if kind == "crisp":
        c = min(0.0015, t / 5)
        return [(c, 0.0), (0.0, c), (0.0, t - c), (c, t)]
    r = min(0.006, t / 3) if kind == "soft" else min(0.5 * t, 0.03)
    n = 2 if kind == "soft" else 4
    prof = []
    for j in range(n + 1):
        a = -math.pi / 2 + (j / n) * math.pi / 2
        prof.append((r * (1 - math.cos(a)), r + r * math.sin(a)))
    if t - 2 * r > 1e-4:
        pass
    else:
        prof = prof[:-1]
    for j in range(n + 1):
        a = (j / n) * math.pi / 2
        prof.append((r * (1 - math.cos(a)), t - r + r * math.sin(a)))
    out = [prof[0]]
    for p in prof[1:]:
        if abs(p[1] - out[-1][1]) > 1e-6 or abs(p[0] - out[-1][0]) > 1e-6:
            out.append(p)
    return out


def slab(mb, ring, z0, z1, role, profile=None, smooth=True):
    t = z1 - z0
    prof = profile if profile is not None else [(0.0, 0.0), (0.0, t)]
    rings = [np.c_[ring(e), np.full(len(ring(e)), z0 + z)] for e, z in prof]
    mb.loft(rings, role, closed=True, caps=True, smooth=smooth)


def band(mb, ring_out, ring_in, z0, z1, role):
    o0 = np.c_[ring_out, np.full(len(ring_out), z0)]
    o1 = np.c_[ring_out, np.full(len(ring_out), z1)]
    i1 = np.c_[ring_in, np.full(len(ring_in), z1)]
    i0 = np.c_[ring_in, np.full(len(ring_in), z0)]
    mb.loft([o0, o1, i1, i0, o0], role, closed=True, caps=False, smooth=False)


def thick_grid(mb, A, B, role, smooth=True):
    A, B = np.asarray(A, float), np.asarray(B, float)
    k, n = A.shape[:2]
    V = np.concatenate([A.reshape(-1, 3), B.reshape(-1, 3)])
    off = k * n
    F = []
    for i in range(k - 1):
        for j in range(n - 1):
            a, b, c, d = i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j
            F.append([a, b, c, d])
            F.append([off + d, off + c, off + b, off + a])
    for j in range(n - 1):
        F.append([off + j, off + j + 1, j + 1, j])
        i = (k - 1) * n
        F.append([i + j, i + j + 1, off + i + j + 1, off + i + j])
    for i in range(k - 1):
        a, d = i * n, (i + 1) * n
        F.append([a, d, off + d, off + a])
        a, d = i * n + n - 1, (i + 1) * n + n - 1
        F.append([off + a, off + d, d, a])
    F = np.array(F)
    vol = 0.0
    for f in F:
        p0, p1, p2, p3 = V[f]
        vol += np.dot(p0, np.cross(p1, p2)) + np.dot(p0, np.cross(p2, p3))
    if vol < 0:
        F = F[:, ::-1]
    mb.emit(V, F, role, smooth=smooth)


def curved_strip(mb, x0, x1, zb, zt, yfront, t, role, nx=9, ztop=None):
    xs = np.linspace(x0, x1, nx)
    rows = []
    for zz in (zb, zt):
        rows.append([(x, yfront(x, zz if ztop is None or zz == zb else ztop(x)),
                      zz if (ztop is None or zz == zb) else ztop(x)) for x in xs])
    A = np.array(rows)
    B = A.copy()
    B[:, :, 1] += t
    thick_grid(mb, A, B, role)


def section(kind, t, n=3):
    sq = rect_poly(t, t)
    if kind == "round":
        a = np.arange(4 * (n + 1)) * 2 * math.pi / (4 * (n + 1)) + math.pi / 4
        return np.c_[t / 2 * np.cos(a), t / 2 * np.sin(a)]
    return rounded_poly(sq, 0.0008 if kind == "square" else 0.28 * t, n)


def straight_leg(mb, foot, top, z0, z1, t_foot, t_top, kind, role):
    s0, s1 = section(kind, t_foot), section(kind, t_top)
    rings = []
    for f in (0.0, 0.5, 1.0):
        s = s0 * (1 - f) + s1 * f
        c = np.asarray(foot) * (1 - f) + np.asarray(top) * f
        rings.append(np.c_[s + c, np.full(len(s), z0 + (z1 - z0) * f)])
    mb.loft(rings, role, closed=True, caps=True, smooth=(kind == "round"))


def turned_profile(h, r, style="simple"):
    if style in ("plain", "simple"):
        pts = [(0.70, 0.0), (0.72, 0.03), (0.55, 0.08), (0.62, 0.11), (0.55, 0.14), (0.78, 0.75), (0.86, 0.80),
               (0.86, 0.84), (1.0, 0.86), (1.0, 1.0)]
    else:
        pts = [(0.66, 0.0), (0.74, 0.025), (0.5, 0.07), (0.56, 0.1), (0.5, 0.13), (0.62, 0.2), (0.9, 0.3),
               (0.62, 0.42), (0.5, 0.47), (0.7, 0.5), (0.5, 0.53), (0.58, 0.6), (0.82, 0.72), (0.66, 0.78),
               (0.95, 0.81), (1.0, 0.84), (1.0, 1.0)]
    return [(0.0, 0.0)] + [(r * a, h * b) for a, b in pts] + [(0.0, h)]


def tube_between(mb, p0, p1, r, role, segs=12):
    mb.tube(p0, p1, r, r, role, segs=segs)


def loop_path(y0, y1, z0, z1, rc, n=4):
    poly = rect_poly(y1 - y0, z1 - z0, (y0 + y1) / 2, (z0 + z1) / 2)
    pts = rounded_poly(poly, rc, n)
    return np.c_[np.zeros(len(pts)), pts[:, 0], pts[:, 1]]


def sweep_loop(mb, path, prof, role):
    p = np.vstack([path, path[:1]])
    mb.sweep(p, prof, role, closed=True, caps=True, smooth=True)


def fit(md: MeshData, dims) -> MeshData:
    lo, hi = md.bbox()
    size = hi - lo
    dims = np.asarray(dims, float)
    sc = dims / np.maximum(size, 1e-9)
    V = (md.V - lo) * sc + np.array([-dims[0] / 2, -dims[1] / 2, 0.0])
    meta = dict(md.meta)
    meta["fit"] = float(np.max(np.abs(sc - 1.0)))
    return MeshData(V, md.idx, md.sizes, md.uv, md.role, md.roles, md.part, md.parts, md.smooth, meta)


def disc(n=16, r=1.0):
    return circle(n, r)
