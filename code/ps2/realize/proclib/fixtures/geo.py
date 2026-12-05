from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..core import parts as cparts
from ..core.mesh import MeshBuilder, Rx, T, circle
from ..storage import casework as cw

PI = math.pi
REVEAL = cw.REVEAL
FRONT_T = 0.019
CT = 0.018
GAP_T = 0.002
HANDLE_PROJ = {"none": 0.0, "bar": cw.HANDLE_PROJ["bar"], "knob": cw.HANDLE_PROJ["knob"], "edge": 0.012}
CW_STYLE = {"slab": "flat", "shaker": "shaker", "fluted": "fluted"}


SLOT_UV = ((0.80, 0.80), (0.72, 0.50), (0.50, 0.50), (0.98, 0.50))


def ring(cx, cy, z, a, b, r, n=5):
    r = max(1e-4, min(r, a - 1e-4, b - 1e-4))
    pts = []
    for (sx, sy, a0) in ((1, -1, -PI / 2), (1, 1, 0.0), (-1, 1, PI / 2), (-1, -1, PI)):
        ox, oy = cx + sx * (a - r), cy + sy * (b - r)
        for i in range(n):
            t = a0 + i * (PI / 2) / (n - 1)
            pts.append((ox + r * math.cos(t), oy + r * math.sin(t), z))
    return np.array(pts)


def egg_ring(cx, cy, z, a_front, a_back, b, n=24, square=0.0):
    pts = []
    for i in range(n):
        t = -PI / 2 + 2 * PI * i / n
        s, c = math.sin(t), math.cos(t)
        a = a_back + (a_front - a_back) * max(0.0, -s)
        if square > 0 and s > 0:
            e = 2.0 / (1.0 + 3.0 * square)
            c = math.copysign(abs(c) ** e, c)
            s = abs(s) ** e
        pts.append((cx + a * c, cy + b * s, z))
    return np.array(pts)


def shell(mb: MeshBuilder, rings, role, smooth=True):
    rings = [np.asarray(r, float) for r in rings]
    mb.loft(rings + [rings[0]], role, closed=True, caps=False, smooth=smooth)


def basin_rings(cx, cy, z_rim, a, b, r, depth, *, rim=0.012, wall=0.012, lip=0.03, n=6, drain=0.018,
                below=True, shape=(0.93, 0.9, 0.62, 0.57, 0.35, 0.33)):
    s1x, s1y, s2x, s2y, s3x, s3y = shape
    zb = z_rim - depth
    inner = [(z_rim - 0.45 * depth, a * s1x, b * s1y), (zb + 0.25 * depth, a * s2x, b * s2y),
             (zb + 0.004, a * s3x, b * s3y)]

    def rr(z, ha, hb, rad=None):
        rad = min(ha, hb) * 0.9 if rad is None else rad
        return ring(cx, cy, z, ha, hb, rad, n)

    rings = []
    if below:
        ao, bo = a + lip, b + lip
        rings.append(ring(cx, cy, z_rim, ao, bo, r + lip, n))
        rings.append(ring(cx, cy, z_rim + rim, ao - 0.003, bo - 0.003, r + lip - 0.003, n))
        rings.append(ring(cx, cy, z_rim + rim, a, b, r, n))
    else:
        rings.append(ring(cx, cy, z_rim, a + wall, b + wall, r + wall, n))
        rings.append(ring(cx, cy, z_rim, a, b, r, n))
    rings += [rr(z, ha, hb, r * 0.95 if k == 0 else None) for k, (z, ha, hb) in enumerate(inner)]
    rings.append(rr(zb + 0.002, drain, drain))
    rings.append(rr(zb - wall, drain, drain))
    rings += [rr(z - wall, ha + wall, hb + wall, (r * 0.95 + wall) if k == 0 else None)
              for k, (z, ha, hb) in reversed(list(enumerate(inner)))]
    if below:
        rings.append(ring(cx, cy, z_rim, a + wall, b + wall, r + wall, n))
    return rings


def revolve(prof, segs=20):
    prof = np.asarray(prof, float)
    k = len(prof)
    a = np.arange(segs) * 2 * PI / segs
    V = np.stack([prof[:, 0:1] * np.cos(a)[None], prof[:, 0:1] * np.sin(a)[None], np.repeat(prof[:, 1:2], segs, 1)],
                 -1).reshape(-1, 3)
    faces = []
    for i in range(k - 1):
        for j in range(segs):
            j1 = (j + 1) % segs
            q = [i * segs + j, i * segs + j1, (i + 1) * segs + j1, (i + 1) * segs + j]
            if prof[i, 0] < 1e-7:
                q = [q[0], q[2], q[3]]
            elif prof[i + 1, 0] < 1e-7:
                q = q[:3]
            faces.append(q)
    return V, faces


def revolve_uv(mb: MeshBuilder, prof, role, slot=None, segs=20, smooth=True):
    V, faces = revolve(prof, segs)
    uv = None
    if slot is not None:
        uv = np.tile(np.array(SLOT_UV[slot], float), (sum(len(f) for f in faces), 1))
    mb.emit(V, faces, role, smooth=smooth, uv=uv)


def edge_profile(ya, yb, zb, zt, edge, front=True):
    h = zt - zb
    dep = yb - ya
    if edge == "crisp":
        P = [(0, 0), (dep, 0), (dep, h), (0, h)]
    elif edge == "soft":
        c, c2 = min(0.006, 0.3 * h), min(0.003, 0.2 * h)
        P = [(0, c2), (c2, 0), (dep, 0), (dep, h), (c, h), (0, h - c)]
    else:
        R = min(0.02, 0.7 * dep, 0.45 * h)
        r2 = min(0.008, 0.25 * h)
        P = [(0, r2)]
        P += [(r2 - r2 * math.cos(t), r2 - r2 * math.sin(t)) for t in np.linspace(0, PI / 2, 4)[1:]]
        P += [(dep, 0), (dep, h)]
        P += [(R - R * math.sin(t), h - R + R * math.cos(t)) for t in np.linspace(0, PI / 2, 6)]
        P += [(0, h - R)]
    out = []
    for (u, v) in P:
        out.append((ya + u, zb + v) if front else (yb - u, zb + v))

    clean = [out[0]]
    for p in out[1:]:
        if abs(p[0] - clean[-1][0]) > 1e-9 or abs(p[1] - clean[-1][1]) > 1e-9:
            clean.append(p)
    if abs(clean[0][0] - clean[-1][0]) < 1e-9 and abs(clean[0][1] - clean[-1][1]) < 1e-9:
        clean.pop()
    return clean


def counter(mb: MeshBuilder, x0, x1, y0, y1, z_top, tt, edge, *, nose=0.03, apron=0.0, back_nose=0.0,
            back_apron=0.0, holes=(), role="top"):
    zb = z_top - tt
    ya, yb = y0 + nose, y1 - back_nose
    hs = sorted(holes)
    cur = x0
    for (hx0, hx1, hy0, hy1) in hs:
        if hx0 > cur + 1e-6:
            mb.box([cur, ya, zb], [hx0, yb, z_top], role)
        if hy0 > ya + 1e-6:
            mb.box([hx0, ya, zb], [hx1, hy0, z_top], role)
        if yb > hy1 + 1e-6:
            mb.box([hx0, hy1, zb], [hx1, yb, z_top], role)
        cur = hx1
    if x1 > cur + 1e-6:
        mb.box([cur, ya, zb], [x1, yb, z_top], role)
    if nose > 0:
        cw.prism_yz(mb, edge_profile(y0, ya, zb - apron, z_top, edge, front=True), x0, x1, role)
    if back_nose > 0:
        cw.prism_yz(mb, edge_profile(yb, y1, zb - back_apron, z_top, edge, front=False), x0, x1, role)


@dataclass(frozen=True)
class FrontOpt:
    style: str = "shaker"
    handle: str = "bar"
    ornament: str = "simple"
    edge: str = "soft"
    front_role: str = "front"
    handle_role: str = "handle"
    glass_role: str = "glass"


def _cwopt(o: FrontOpt):
    return cw.CaseOpt(style=CW_STYLE.get(o.style, "flat"), handle=o.handle if o.handle in cw.HANDLES else "none",
                      ornament=o.ornament, edge=o.edge, front_role=o.front_role, handle_role=o.handle_role,
                      glass_role=o.glass_role)


def edge_pull(mb: MeshBuilder, x0, x1, zb, zt, yf, yb, at_top=True, role="handle", length=None):
    w = x1 - x0
    L = length or min(0.3, 0.55 * w)
    cx = (x0 + x1) / 2
    hp = HANDLE_PROJ["edge"]
    if at_top:
        mb.box([cx - L / 2, yf - hp, zt - 0.022], [cx + L / 2, yf - hp + 0.002, zt + 0.0012], role)
        mb.box([cx - L / 2, yf - hp + 0.002, zt], [cx + L / 2, yb - 0.004, zt + 0.0012], role)
    else:
        mb.box([cx - L / 2, yf - hp, zb - 0.0012], [cx + L / 2, yf - hp + 0.002, zb + 0.022], role)
        mb.box([cx - L / 2, yf - hp + 0.002, zb - 0.0012], [cx + L / 2, yb - 0.004, zb], role)


def draw_front(mb: MeshBuilder, o: FrontOpt, x0, x1, zb, zt, yf, yb, kind="door", side=0, handle_z=None,
               pull_top=True, handle=True):
    style = "glass" if kind == "glass" else o.style
    if style == "beadboard" and kind != "drawer" and (x1 - x0) > 0.1 and (zt - zb) > 0.1:
        cparts.front_panel(mb, x0, x1, zb, zt, yf, yb, style="beadboard", role=o.front_role)
    else:
        st = "glass" if style == "glass" else CW_STYLE.get(style, "flat")
        if style == "beadboard":
            st = "flat"
        cw.front(mb, x0, x1, zb, zt, yf, yb, st, _cwopt(o), kind=kind if kind != "glass" else "door", side=side)
    if not handle or o.handle == "none":
        return
    if o.handle == "edge":
        at_top = pull_top if kind != "drawer" else True
        edge_pull(mb, x0, x1, zb, zt, yf, yb, at_top=at_top, role=o.handle_role,
                  length=None if kind == "drawer" else min(0.12, 0.4 * (x1 - x0)))
        return
    cw.handle(mb, o.handle, "door" if kind == "glass" else kind, x0, x1, zb, zt, yf, o.handle_role, side, handle_z)


@dataclass(frozen=True)
class Unit:
    kind: str
    x0: float
    x1: float


def plan_units(x0, x1, specials, target=0.6):
    sp = []
    for kind, c, wd in sorted(specials, key=lambda s: s[1]):
        a, b = max(x0, c - wd / 2), min(x1, c + wd / 2)
        if b - a > 0.05:
            sp.append([kind, a, b])
    for i in range(len(sp) - 1):
        if sp[i][2] > sp[i + 1][1]:
            m = (sp[i][2] + sp[i + 1][1]) / 2
            sp[i][2], sp[i + 1][1] = m, m
    out, cur, k = [], x0, 0
    segs = []
    for s in sp:
        segs.append(("gap", cur, s[1]))
        segs.append(tuple(s))
        cur = s[2]
    segs.append(("gap", cur, x1))
    merged = []
    for s in segs:
        if s[0] == "gap" and s[2] - s[1] < 0.15:
            if s[2] - s[1] <= 1e-6:
                continue
            if merged:
                p = merged[-1]
                merged[-1] = (p[0], p[1], s[2])
            else:
                merged.append(("pre", s[1], s[2]))
            continue
        if merged and merged[-1][0] == "pre":
            pre = merged.pop()
            s = (s[0], pre[1], s[2])
        merged.append(s)
    for s in merged:
        if s[0] == "gap":
            n = max(1, int(round((s[2] - s[1]) / target)))
            for j in range(n):
                a = s[1] + (s[2] - s[1]) * j / n
                b = s[1] + (s[2] - s[1]) * (j + 1) / n
                out.append(Unit("drawers" if k % 3 == 1 else "door", a, b))
                k += 1
        elif s[0] != "pre":
            out.append(Unit(s[0], s[1], s[2]))
    return out


def unit_cells(u: Unit, zf0, zf1):
    H = zf1 - zf0
    dh = min(0.16, 0.26 * H)
    w = u.x1 - u.x0
    cells = []

    def doors(zb, zt):
        if w < 0.65:
            return [("door", u.x0, u.x1, zb, zt, 1 if u.x0 + u.x1 < 0 else -1)]
        m = (u.x0 + u.x1) / 2
        return [("door", u.x0, m, zb, zt, 1), ("door", m, u.x1, zb, zt, -1)]

    if u.kind in ("drawers", "hob"):
        m = zf0 + (H - dh) / 2
        cells += [("drawer", u.x0, u.x1, zf0, m, 0), ("drawer", u.x0, u.x1, m, zf1 - dh, 0),
                  ("drawer", u.x0, u.x1, zf1 - dh, zf1, 0)]
    elif u.kind == "panel":
        cells += doors(zf0, zf1)
    else:
        cells.append(("drawer", u.x0, u.x1, zf1 - dh, zf1, 0))
        cells += doors(zf0, zf1 - dh)
    return cells


def leg_xs(x0, x1, step=0.9, inset=0.05):
    n = max(1, int(math.ceil((x1 - x0 - 2 * inset) / step)))
    return [x0 + inset + (x1 - x0 - 2 * inset) * i / n for i in range(n + 1)]


def cabinets(mb: MeshBuilder, o: FrontOpt, units, *, x0, x1, y_face, y_back, z_under, base, base_h,
             prefix="run", no_rail=(), back_panel_t=0.008, back_kick=False, handles=True):
    yc = y_face + FRONT_T + GAP_T
    zf0, zf1 = base_h, z_under
    with mb.in_part(f"{prefix}_body"):
        mb.box([x0, yc, base_h], [x0 + CT, y_back, z_under], "frame")
        mb.box([x1 - CT, yc, base_h], [x1, y_back, z_under], "frame")
        mb.box([x0 + CT, yc, base_h], [x1 - CT, y_back, base_h + CT], "frame")
        mb.box([x0 + CT, y_back - back_panel_t, base_h + CT], [x1 - CT, y_back, z_under], "frame")
        for u in units[1:]:
            mb.box([u.x0 - CT / 2, yc, base_h + CT], [u.x0 + CT / 2, y_back - back_panel_t, z_under], "frame")

        spans = [(x0 + CT, x1 - CT)]
        for (a, b) in sorted(no_rail):
            nxt = []
            for (s, e) in spans:
                if b <= s or a >= e:
                    nxt.append((s, e))
                    continue
                if a > s:
                    nxt.append((s, a))
                if b < e:
                    nxt.append((b, e))
            spans = nxt
        for (s, e) in spans:
            if e - s > 0.02:
                mb.box([s, yc, z_under - CT], [e, yc + 0.08, z_under], "frame")
                mb.box([s, y_back - back_panel_t - 0.08, z_under - CT], [e, y_back - back_panel_t, z_under], "frame")
    if base_h > 0:
        if base == "legs":
            ys = (yc + 0.045, y_back - 0.05)
            i = 0
            for x in leg_xs(x0, x1):
                for y in ys:
                    with mb.in_part(f"{prefix}_leg{i}"):
                        mb.cyl([x, y, 0.0], 0.026, 0.012, "leg", segs=16)
                        mb.cyl([x, y, 0.012], 0.017, base_h - 0.012, "leg", segs=16, r_top=0.019)
                    i += 1
        else:
            with mb.in_part(f"{prefix}_base"):
                if base == "flush":
                    mb.box([x0, y_face, 0], [x1, y_back, base_h - REVEAL], "frame", chamfer=0.002)
                    mb.box([x0 + CT, y_face + 0.012, base_h - REVEAL], [x1 - CT, y_back, base_h], "gap")
                else:
                    mb.box([x0 + 0.002, y_face + 0.06, 0], [x1 - 0.002, y_back - (0.06 if back_kick else 0.0),
                                                            base_h], "gap")
    cells = []
    for u in units:
        cells += unit_cells(u, zf0, zf1)
    with mb.in_part(f"{prefix}_gap"):
        for (k, a, b, zb, zt, s) in cells:
            mb.box([a + 0.0005, yc - GAP_T, zb + 0.0005], [b - 0.0005, yc, zt - 0.0005], "gap")
    for i, (k, a, b, zb, zt, s) in enumerate(cells):
        with mb.in_part(f"{prefix}_front{i}"):
            draw_front(mb, o, a + REVEAL / 2, b - REVEAL / 2, zb + REVEAL / 2, zt - REVEAL / 2, y_face,
                       yc - GAP_T, kind=k, side=s, handle=handles)
    return {"yc": yc, "cells": cells}


TAPS = ("straight", "gooseneck", "cross")


def _arc_path(y, zc, R, n=10, down=0.03):
    pts = [(y - R + R * math.cos(t), zc + R * math.sin(t)) for t in np.linspace(0, PI, n)]
    pts.append((y - 2 * R, zc - down))
    return pts


def tap(mb: MeshBuilder, kind, x, y, z0, H, reach, role="handle", part="tap", ornament="simple"):
    r = 0.0105 if H < 0.3 else 0.012
    with mb.in_part(part):
        mb.cyl([x, y, z0], 0.026, 0.008, role, segs=20)
        if kind == "straight":
            rb = 0.016
            mb.cyl([x, y, z0 + 0.008], rb, H - 0.008, role, segs=18)
            zs = z0 + H - r
            mb.tube([x, y, zs], [x, y - reach, zs], r, None, role, segs=12)
            mb.cyl([x, y - reach, zs - r - 0.006], r * 0.8, 0.006 + r * 0.3, role, segs=12)
            zl = z0 + 0.45 * H
            mb.tube([x + rb - 0.004, y, zl], [x + rb + 0.045, y + 0.012, zl + 0.03], 0.0055, None, role, segs=8)
            return
        if kind == "gooseneck":
            R = max(0.025, min(reach / 2, (H - 0.05) / 2 - r))
            zc = z0 + H - R - r
            path = [(y, z0 + 0.008), (y, zc - 0.0001)] + _arc_path(y, zc, R, 12, down=min(0.04, zc - z0 - 0.04))
            P3 = np.array([[x, py, pz] for (py, pz) in path])
            mb.cyl([x, y, z0 + 0.008], 0.018, min(0.05, 0.3 * H), role, segs=18)
            mb.sweep(P3, circle(12, r), role, caps=True, smooth=True, up=(1, 0, 0))
            zl = z0 + min(0.035, 0.2 * H)
            mb.tube([x + 0.016, y, zl], [x + 0.05, y + 0.015, zl + 0.022], 0.006, None, role, segs=8)
            return

        dx = 0.075
        hp = 0.45 * H
        for sx in (-1, 1):
            mb.cyl([x + sx * dx, y, z0], 0.022, 0.008, role, segs=16)
            mb.cyl([x + sx * dx, y, z0 + 0.008], 0.014, hp - 0.008, role, segs=16)
            zc = z0 + hp
            mb.cyl([x + sx * dx, y, zc], 0.006, 0.02, role, segs=10)
            for ang in (PI / 4, 3 * PI / 4):
                ca, sa = math.cos(ang) * 0.028, math.sin(ang) * 0.028
                mb.tube([x + sx * dx - ca, y - sa, zc + 0.016], [x + sx * dx + ca, y + sa, zc + 0.016], 0.0045,
                        None, role, segs=8)
        zb_ = z0 + 0.32 * H
        mb.tube([x - dx, y, zb_], [x + dx, y, zb_], 0.011, None, role, segs=12)
        R = max(0.025, min(reach / 2, (H - 0.32 * H) / 2 - r - 0.005))
        zc = z0 + H - R - r
        path = [(y, zb_), (y, zc - 0.0001)] + _arc_path(y, zc, R, 12, down=0.025)
        P3 = np.array([[x, py, pz] for (py, pz) in path])
        mb.sweep(P3, circle(12, r), role, caps=True, smooth=True, up=(1, 0, 0))


def tap_depth(kind):
    return 0.03


def vessel(mb: MeshBuilder, x, y, z0, R, H, role="stone", segs=32, ry=1.0):
    prof = [(0, z0), (R * 0.45, z0), (R * 0.72, z0 + 0.12 * H), (R * 0.93, z0 + 0.45 * H), (R, z0 + 0.82 * H),
            (R, z0 + H), (R - 0.009, z0 + H), (R - 0.014, z0 + 0.8 * H), (R * 0.85, z0 + 0.42 * H),
            (R * 0.5, z0 + 0.14 * H), (0.016, z0 + 0.1 * H), (0.016, z0 + 0.05 * H), (0, z0 + 0.05 * H)]
    from ..core.mesh import S
    with mb.at(T(x, y, 0) @ S(1, ry, 1)):
        mb.lathe(prof, role, segs=segs)
