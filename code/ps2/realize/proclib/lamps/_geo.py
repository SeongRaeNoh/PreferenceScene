from __future__ import annotations

import math

import numpy as np

from ..chairs._geo import fit

TAU = 2 * math.pi


def _signed_volume(V, faces):
    V = np.asarray(V, float)
    vol = 0.0
    for f in faces:
        p0 = V[f[0]]
        for i in range(1, len(f) - 1):
            vol += float(np.dot(p0, np.cross(V[f[i]], V[f[i + 1]])))
    return vol / 6.0


def closed_loft(mb, rings, role, smooth=True, uv=None, **kw):
    rings = [np.asarray(r, float) for r in rings]
    k, n = len(rings), len(rings[0])
    V = np.concatenate(rings)
    faces = []
    for i in range(k):
        i1 = (i + 1) % k
        for j in range(n):
            j1 = (j + 1) % n
            faces.append([i * n + j, i * n + j1, i1 * n + j1, i1 * n + j])
    if _signed_volume(V, faces) < 0:
        faces = [f[::-1] for f in faces]
    if uv is None:

        ul = [np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(np.vstack([r, r[:1]]), axis=0), axis=1))])
              for r in rings]
        vl = np.concatenate([[0.0], np.cumsum([np.linalg.norm(rings[(i + 1) % k].mean(0) - rings[i].mean(0))
                                               for i in range(k)])])
        uvs = []
        for f in faces:
            for c in f:
                i, j = divmod(c, n)
                uvs.append((ul[i][j], vl[i]))
        uv = np.array(uvs)
    mb.emit(V, faces, role, smooth=smooth, uv=uv, **kw)


def revolve(mb, prof, role, segs=24, closed=True, mod=None, smooth=True, cx=0.0, cy=0.0, **kw):
    prof = np.asarray(prof, float)
    if not closed:
        from ..core.mesh import T
        with mb.at(T(cx, cy, 0.0)):
            mb.lathe(prof, role, segs=segs, smooth=smooth, **kw)
        return
    a = np.arange(segs) * TAU / segs
    f = np.ones(segs) if mod is None else np.array([mod(x) for x in a])
    ca, sa = np.cos(a) * f, np.sin(a) * f
    rings = [np.c_[cx + r * ca, cy + r * sa, np.full(segs, z)] for r, z in prof]
    closed_loft(mb, rings, role, smooth=smooth, **kw)


def offset_polyline(prof, t):
    p = np.asarray(prof, float)
    d = np.gradient(p, axis=0)
    nrm = np.c_[-d[:, 1], d[:, 0]]
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)

    q = p + t * nrm
    q[:, 0] = np.maximum(q[:, 0], 1e-4)
    return q


def shell_loop(outer, t):
    outer = np.asarray(outer, float)
    inner = offset_polyline(outer, t)
    return np.vstack([outer, inner[::-1]])


def torus_ring(mb, r, z, rt, role, segs=24, tsegs=6, cx=0.0, cy=0.0, **kw):
    b = np.arange(tsegs) * TAU / tsegs
    prof = np.c_[r + rt * np.cos(b), z + rt * np.sin(b)]
    revolve(mb, prof, role, segs=segs, cx=cx, cy=cy, **kw)


def arc_pts(c, r, a0, a1, n):
    a = np.linspace(a0, a1, n)
    return np.c_[c[0] + r * np.cos(a), c[1] + r * np.sin(a)]


def outline(kind, w, h, s, rc=0.0, n=48, zc=None):
    zc = h / 2 if zc is None else zc
    W, H = w - 2 * s, h - 2 * s
    if kind == "ellipse":
        a = np.arange(n) * TAU / n
        return np.c_[W / 2 * np.cos(a), zc + H / 2 * np.sin(a)]
    if kind == "rrect" and rc - s > 1e-4:
        r = min(rc - s, W / 2 - 1e-4, H / 2 - 1e-4)
        pts = []
        k = 5
        for cx, cz, a0 in ((W / 2 - r, -H / 2 + r, -math.pi / 2), (W / 2 - r, H / 2 - r, 0.0),
                           (-W / 2 + r, H / 2 - r, math.pi / 2), (-W / 2 + r, -H / 2 + r, math.pi)):
            for i in range(k + 1):
                a = a0 + i * (math.pi / 2) / k
                pts.append((cx + r * math.cos(a), zc + cz + r * math.sin(a)))
        return np.array(pts)
    if kind == "rrect":

        pts = []
        for cx, cz in ((W / 2, -H / 2), (W / 2, H / 2), (-W / 2, H / 2), (-W / 2, -H / 2)):
            pts += [(cx, zc + cz)] * 6
        return np.array(pts, float)
    return np.array([[-W / 2, zc - H / 2], [W / 2, zc - H / 2], [W / 2, zc + H / 2], [-W / 2, zc + H / 2]])


def ring_loft(mb, kind, w, h, prof, role, rc=0.0, n=48, closed=True, smooth=False, **kw):
    rings = []
    for s, y in prof:
        o = outline(kind, w, h, s, rc=rc, n=n)
        rings.append(np.c_[o[:, 0], np.full(len(o), y), o[:, 1]])
    if closed:
        closed_loft(mb, rings, role, smooth=smooth, **kw)
    else:
        mb.loft(rings, role, closed=True, caps=False, smooth=smooth, **kw)


def flat_panel(mb, kind, w, h, y0, y1, role, s=0.0, rc=0.0, n=48, uv_origin=None, **kw):
    o = outline(kind, w, h, s, rc=rc, n=n)
    if kind == "rrect" and rc - s <= 1e-4:
        o = outline("rect", w, h, s)
    m = len(o)
    front = np.c_[o[:, 0], np.full(m, y0), o[:, 1]]
    back = np.c_[o[:, 0], np.full(m, y1), o[:, 1]]
    from ..core.mesh import earcut
    tri = earcut(o)
    lo = o.min(0) if uv_origin is None else np.asarray(uv_origin, float)
    uvf = [(front[i, 0] - lo[0], front[i, 2] - lo[1]) for t in tri for i in t]

    mb.emit(front, [list(t) for t in tri], role, uv=np.array(uvf), **kw)
    mb.emit(back, [list(t)[::-1] for t in tri], role, **kw)
    mb.loft([back, front], role, closed=True, caps=False, smooth=False, **kw)


def ellipsoid(mb, c, r, role, segs=16, rings=8, **kw):
    from ..core.mesh import S, T
    b = np.linspace(-math.pi / 2, math.pi / 2, rings + 1)
    prof = np.c_[np.cos(b), np.sin(b)]
    prof[0, 0] = prof[-1, 0] = 0.0
    with mb.at(T(*c) @ S(r[0], r[1], r[2])):
        mb.lathe(prof, role, segs=segs, **kw)


def flat_ellipse(mb, c, rx, rz, y0, y1, role, n=20, uv_const=None, **kw):
    a = np.arange(n) * TAU / n
    o = np.c_[c[0] + rx * np.cos(a), c[1] + rz * np.sin(a)]
    poly_relief(mb, o, y0, y1, role, uv_const=uv_const, **kw)


def poly_relief(mb, o, y0, y1, role, uv_const=None, **kw):
    from ..core.mesh import ccw, earcut
    o = ccw(np.asarray(o, float))
    m = len(o)
    front = np.c_[o[:, 0], np.full(m, y0), o[:, 1]]
    back = np.c_[o[:, 0], np.full(m, y1), o[:, 1]]
    tri = earcut(o)
    faces = [list(t) for t in tri]

    def uvc(k):
        return None if uv_const is None else np.tile(np.asarray(uv_const, float), (k, 1))
    mb.emit(front, faces, role, uv=uvc(3 * len(tri)), **kw)
    mb.emit(back, [f[::-1] for f in faces], role, uv=uvc(3 * len(tri)), **kw)

    sides = [[m + j, m + (j + 1) % m, (j + 1) % m, j] for j in range(m)]
    mb.emit(np.vstack([front, back]), sides, role, uv=uvc(4 * m), **kw)
