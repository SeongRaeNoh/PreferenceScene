from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..core import parts as cparts
from ..core.mesh import MeshBuilder, Rx, T

HANDLES = ("none", "bar", "knob", "cutout", "cup", "edge")
HANDLE_PROJ = {"none": 0.0, "bar": 0.025, "knob": 0.025, "cutout": 0.0, "cup": 0.02,
               "edge": 0.012}
FRONT_STYLES = ("flat", "shaker", "fluted", "cane", "glass", "beadboard")


ORN = ("plain", "simple", "detailed", "ornate")
REVEAL = 0.003
NOTCH_H = 0.028


@dataclass(frozen=True)
class CaseOpt:
    style: str = "flat"
    handle: str = "bar"
    ornament: str = "simple"
    edge: str = "soft"
    t: float = 0.018
    front_t: float = 0.019
    top_t: float = 0.024
    top_over: float = 0.0
    top: bool = True
    back: bool = True
    body_role: str = "frame"
    top_role: str = "top"
    front_role: str = "front"
    handle_role: str = "handle"
    glass_role: str = "glass"
    cane_role: str = "cane"


def _edge_r(edge, t):
    return {"crisp": 0.0, "soft": min(0.003, t * 0.2), "rounded": min(0.008, t * 0.45)}[edge]


def board(mb, lo, hi, role, edge="crisp", part=None):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    r = _edge_r(edge, float(np.min(hi - lo)))
    if edge == "rounded" and r > 0.002:
        mb.rbox((lo + hi) / 2, hi - lo, role, r=r, seg=2, smooth=True, part=part)
    else:
        mb.box(lo, hi, role, chamfer=r, part=part)


def prism_xz(mb, pts_xz, y0, y1, role):
    with mb.at(Rx(math.pi / 2)):
        mb.prism(np.asarray(pts_xz, float), -y1, -y0, role)


def prism_yz(mb, pts_yz, x0, x1, role):
    from ..core.mesh import Rz

    M = Rz(math.pi / 2) @ Rx(math.pi / 2)
    with mb.at(M):

        mb.prism(np.asarray(pts_yz, float), x0, x1, role)


@dataclass(frozen=True)
class Cell:
    kind: str
    x0: float
    x1: float
    zb: float
    zt: float
    side: int = 0


def _door_sides(n):
    if n == 1:
        return [1]
    s = []
    for j in range(n):
        if n % 2 == 1 and j == n - 1:
            s.append(-1)
        else:
            s.append(1 if j % 2 == 0 else -1)
    return s


def _cols(x0, x1, n):
    return [(x0 + (x1 - x0) * j / n, x0 + (x1 - x0) * (j + 1) / n) for j in range(n)]


def layout_cells(layout, w, z0, z1, tall=False, small=False, door="door"):
    H = z1 - z0
    X0, X1 = -w / 2, w / 2
    out = []
    if layout == "doors":
        n = max(1, int(round(w / (0.55 if tall else 0.52))))
        for (a, b), s in zip(_cols(X0, X1, n), _door_sides(n)):
            out.append(Cell(door, a, b, z0, z1, s))
        return out
    if layout == "drawers":
        if tall:
            nr = max(4, min(12, int(round(H / 0.2))))
        else:
            nr = max(2, min(6, int(round(H / 0.19))))
        nc = 1 if w < 1.0 else (2 if w < 1.7 else 3)

        sh = np.linspace(1.18, 0.85, nr)
        zs = z0 + np.concatenate([[0], np.cumsum(sh)]) / sh.sum() * H
        for r in range(nr):
            ncr = 2 if (nc == 1 and r == nr - 1 and w >= 0.7) else nc
            for (a, b) in _cols(X0, X1, ncr):
                out.append(Cell("drawer", a, b, zs[r], zs[r + 1], 0))
        return out
    if layout == "mixed":
        if small:
            zt = z1 - min(0.2, 0.36 * H)
            out.append(Cell("drawer", X0, X1, zt, z1, 0))
            out.append(Cell("open", X0, X1, z0, zt, 0))
            return out
        if tall:
            zd = z0 + min(0.5, 0.24 * H)
            n = max(1, int(round(w / 0.55)))
            for (a, b), s in zip(_cols(X0, X1, n), _door_sides(n)):
                out.append(Cell(door, a, b, zd, z1, s))
            nd = 1 if w < 1.0 else 2
            for k in range(2):
                for (a, b) in _cols(X0, X1, nd):
                    out.append(Cell("drawer", a, b, z0 + (zd - z0) * k / 2, z0 + (zd - z0) * (k + 1) / 2, 0))
            return out
        if w >= 1.15:
            a, b = X0 + w / 3, X1 - w / 3
            if w >= 1.75:
                a, b = X0 + w * 0.36, X1 - w * 0.36
            out.append(Cell(door, X0, a, z0, z1, 1))
            nr = 3 if H > 0.42 else 2
            for r in range(nr):
                out.append(Cell("drawer", a, b, z0 + H * r / nr, z0 + H * (r + 1) / nr, 0))
            out.append(Cell(door, b, X1, z0, z1, -1))
            return out
        zt = z1 - min(0.2, 0.3 * H)
        n = max(1, int(round(w / 0.5)))
        for (a, b) in _cols(X0, X1, n):
            out.append(Cell("drawer", a, b, zt, z1, 0))
        for (a, b), s in zip(_cols(X0, X1, n), _door_sides(n)):
            out.append(Cell(door, a, b, z0, zt, s))
        return out
    if layout == "open":
        n = max(1, int(round(w / 0.6)))
        for (a, b) in _cols(X0, X1, n):
            out.append(Cell("open", a, b, z0, z1, 0))
        return out
    raise ValueError(f"layout {layout!r}")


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


def handle(mb: MeshBuilder, kind, front_kind, x0, x1, zb, zt, yf, role="handle", side=0, z_abs=None, yb=None):
    if kind == "edge":
        edge_pull(mb, x0, x1, zb, zt, yf, yb if yb is not None else yf + 0.019, at_top=True, role=role)
        return
    hp = HANDLE_PROJ[kind]
    if kind in ("none", "cutout") or hp <= 0:
        return
    w, h = x1 - x0, zt - zb
    vertical = front_kind in ("door", "glass")
    if vertical:
        half = {"bar": 0.0065, "knob": 0.016, "cup": min(0.09, 0.6 * w) / 2 + 0.006}[kind]
        inset = max(0.045, half + 0.015)
        cx = x1 - inset if side >= 0 else x0 + inset
        if side == 0:
            cx = (x0 + x1) / 2
        L = min(0.22 if h > 0.9 else 0.14, 0.4 * h)
        if z_abs is not None:
            cz = min(max(z_abs, zb + L / 2 + 0.05), zt - L / 2 - 0.05)
        elif h > 0.9:
            cz = zb + 0.6 * h
        else:
            cz = zt - max(0.07, L / 2 + 0.04)
    else:
        cx = (x0 + x1) / 2
        L = min(0.18, 0.45 * w)
        cz = (zb + zt) / 2 if h < 0.25 else zt - 0.07
    y0 = yf - hp
    if kind == "bar":
        rb, rp = 0.006, 0.0045
        yb = y0 + rb
        if vertical:
            mb.tube([cx, yb, cz - L / 2], [cx, yb, cz + L / 2], rb, None, role, segs=10)
            for sz in (-1, 1):
                mb.tube([cx, yb, cz + sz * (L / 2 - 0.012)], [cx, yf, cz + sz * (L / 2 - 0.012)], rp, None, role,
                        segs=8)
        else:
            mb.tube([cx - L / 2, yb, cz], [cx + L / 2, yb, cz], rb, None, role, segs=10)
            for sx in (-1, 1):
                mb.tube([cx + sx * (L / 2 - 0.012), yb, cz], [cx + sx * (L / 2 - 0.012), yf, cz], rp, None, role,
                        segs=8)
    elif kind == "knob":
        r = 0.016
        prof = [(0, 0), (r * 0.42, 0), (r * 0.36, hp * 0.35), (r * 0.55, hp * 0.6), (r, hp * 0.82),
                (r * 0.92, hp * 0.97), (r * 0.6, hp), (0, hp)]
        with mb.at(T(cx, yf, cz) @ Rx(math.pi / 2)):
            mb.lathe(prof, role, segs=14)
    elif kind == "cup":
        cw = min(0.09, 0.6 * w)
        pts = [(cx + cw / 2 * math.cos(a), cz + 0.028 * math.sin(a)) for a in np.linspace(0, math.pi, 10)]
        prism_xz(mb, pts, y0, yf, role)
        mb.box([cx - cw / 2 - 0.006, yf - 0.003, cz - 0.004], [cx + cw / 2 + 0.006, yf, cz + 0.034], role)


def front(mb: MeshBuilder, x0, x1, zb, zt, yf, yb, style, opt: CaseOpt, kind="door", side=0, notch=False):
    fr = opt.front_role
    w, h, t = x1 - x0, zt - zb, yb - yf
    er = _edge_r(opt.edge, t) * 0.6
    top = zt
    if notch:
        nw = min(0.14, 0.45 * w)
        cx = (x0 + x1) / 2 if kind == "drawer" or side == 0 else (x1 - nw / 2 - 0.03 if side > 0 else x0 + nw / 2 + 0.03)
        a, b = cx - nw / 2, cx + nw / 2
        top = zt - NOTCH_H
        mb.box([x0, yf, top], [a, yb, zt], fr, chamfer=er)
        mb.box([b, yf, top], [x1, yb, zt], fr, chamfer=er)
        mb.box([a, yf + 0.012, top], [b, yb, top + 0.004], fr)
    zt = top
    h = zt - zb
    small = w < 0.1 or h < 0.1
    if style == "beadboard":
        if not small and not notch and kind != "drawer":
            cparts.front_panel(mb, x0, x1, zb, zt, yf, yb, style="beadboard", role=fr)
            return
        style = "flat"
    if style == "flat" or small or (style == "glass" and kind == "drawer"):
        if opt.edge == "rounded" and not small:
            mb.rbox([(x0 + x1) / 2, (yf + yb) / 2, (zb + zt) / 2], [w, t, h], fr, r=min(0.006, t * 0.4), seg=2)
        else:
            mb.box([x0, yf, zb], [x1, yb, zt], fr, chamfer=er)
        return
    rail = min(0.065, 0.2 * min(w, h + (NOTCH_H if notch else 0)))
    if notch:
        rail_t = max(0.012, rail - NOTCH_H)
    else:
        rail_t = rail
    if style in ("shaker", "cane", "glass"):
        rec = min(0.007, t * 0.4)

        mb.box([x0, yf, zb], [x0 + rail, yb, zt], fr, chamfer=er)
        mb.box([x1 - rail, yf, zb], [x1, yb, zt], fr, chamfer=er)
        mb.box([x0 + rail, yf, zb], [x1 - rail, yb, zb + rail], fr, chamfer=er)
        mb.box([x0 + rail, yf, zt - rail_t], [x1 - rail, yb, zt], fr, chamfer=er)
        px0, px1, pz0, pz1 = x0 + rail, x1 - rail, zb + rail, zt - rail_t
        if style == "glass":
            mb.box([px0, yf + 0.007, pz0], [px1, yf + 0.011, pz1], opt.glass_role)

            if opt.ornament in ("detailed", "ornate") and pz1 - pz0 > 0.5:
                nb = 2 if pz1 - pz0 < 1.2 else 3
                for k in range(1, nb + 1):
                    z = pz0 + (pz1 - pz0) * k / (nb + 1)
                    mb.box([px0, yf + 0.002, z - 0.008], [px1, yf + 0.007, z + 0.008], fr)
            return
        if style == "cane":
            mb.box([px0, yf + rec, pz0], [px1, yb, pz1], opt.cane_role)
            return

        mb.box([px0, yf + rec, pz0], [px1, yb, pz1], fr)
        if opt.ornament in ("detailed", "ornate") and px1 - px0 > 0.08 and pz1 - pz0 > 0.08:
            m = min(0.03, 0.18 * (px1 - px0))
            mb.box([px0 + m, yf + rec * 0.35, pz0 + m], [px1 - m, yf + rec, pz1 - m], fr, chamfer=rec * 0.5)
        if opt.ornament == "ornate" and px1 - px0 > 0.1 and pz1 - pz0 > 0.1:
            b = 0.006
            for (lo, hi) in (([px0, yf + rec - 0.004, pz0], [px0 + b, yf + rec, pz1]),
                             ([px1 - b, yf + rec - 0.004, pz0], [px1, yf + rec, pz1]),
                             ([px0 + b, yf + rec - 0.004, pz0], [px1 - b, yf + rec, pz0 + b]),
                             ([px0 + b, yf + rec - 0.004, pz1 - b], [px1 - b, yf + rec, pz1])):
                mb.box(lo, hi, fr)
        return
    if style == "fluted":
        rib = 0.007
        mb.box([x0, yf + rib, zb], [x1, yb, zt], fr)
        n = max(3, int(round(w / 0.024)))
        pw = w / n
        k = np.linspace(0, math.pi, 7)
        for i in range(n):
            cx = x0 + (i + 0.5) * pw
            hw = pw / 2 - 0.0008
            prof = [(cx + hw * math.cos(a), yf + rib - rib * math.sin(a)) for a in k]
            mb.prism(prof, zb, zt, fr, smooth=True)
        return
    raise ValueError(f"front style {style!r} not in {FRONT_STYLES}")


def case(mb: MeshBuilder, w, d, h, cells, *, z0=0.0, opt: CaseOpt = CaseOpt(), prefix="case", handle_z=None,
         open_shelves=True):
    t = opt.t
    ft = opt.front_t if any(c.kind != "open" for c in cells) else 0.0
    hp = HANDLE_PROJ[opt.handle]
    ov = opt.top_over if opt.top else 0.0
    yf = -d / 2 + max(hp, ov)
    yb = yf + ft
    cw = w - 2 * ov
    X0, X1 = -cw / 2, cw / 2
    zt_body = z0 + h - (opt.top_t if opt.top else 0.0)
    with mb.in_part(f"{prefix}_body"):
        mb.box([X0, yb, z0], [X0 + t, d / 2, zt_body], opt.body_role)
        mb.box([X1 - t, yb, z0], [X1, d / 2, zt_body], opt.body_role)
        mb.box([X0 + t, yb, z0], [X1 - t, d / 2, z0 + t], opt.body_role)
        if not opt.top:
            mb.box([X0 + t, yb, zt_body - t], [X1 - t, d / 2, zt_body], opt.body_role)
        if opt.back:
            mb.box([X0 + t, d / 2 - 0.008, z0 + t], [X1 - t, d / 2, zt_body], opt.body_role)

        xs = sorted({round(c.x1 * cw / w, 5) for c in cells if c.x1 < w / 2 - 1e-6})
        for x in xs:
            full = [c for c in cells if abs(c.x1 * cw / w - x) < 1e-5]
            zz0 = max(z0 + t, min(c.zb for c in full))
            zz1 = min(zt_body - (t if not opt.top else 0.0), max(c.zt for c in full))
            if zz1 - zz0 > 0.02:
                mb.box([x - t / 2, yb, zz0], [x + t / 2, d / 2 - 0.008, zz1], opt.body_role)
        for c in cells:
            if c.kind in ("open", "glass") and open_shelves and c.zt - c.zb > 0.36:
                xa, xb = c.x0 * cw / w, c.x1 * cw / w
                zm = (c.zb + c.zt) / 2 - t / 2
                mb.box([max(xa, X0 + t), yb + (0.0 if c.kind == "open" else 0.004), zm],
                       [min(xb, X1 - t), d / 2 - 0.008, zm + t], opt.body_role)
            xa, xb = c.x0 * cw / w, c.x1 * cw / w
            if c.kind == "open" and c.zb > z0 + t + 1e-4:
                mb.box([max(xa, X0 + t), yb, c.zb - t / 2], [min(xb, X1 - t), d / 2 - 0.008, c.zb + t / 2],
                       opt.body_role)
            if c.kind == "open" and c.zt < zt_body - t - 1e-4:
                mb.box([max(xa, X0 + t), yb, c.zt - t / 2], [min(xb, X1 - t), d / 2 - 0.008, c.zt + t / 2],
                       opt.body_role)
    if opt.top:
        with mb.in_part(f"{prefix}_top"):
            ytop = -d / 2 + (max(hp, ov) - ov)
            if opt.ornament in ("detailed", "ornate") and ov >= 0.012:
                zm = zt_body + 0.45 * opt.top_t
                mb.box([-w / 2, ytop, zt_body], [w / 2, d / 2, zm], opt.top_role, chamfer=0.003)
                board(mb, [-w / 2 + 0.007, ytop + 0.007, zm], [w / 2 - 0.007, d / 2, z0 + h], opt.top_role,
                      "rounded" if opt.edge != "crisp" else "soft")
            else:
                board(mb, [-w / 2, ytop, zt_body], [w / 2, d / 2, z0 + h], opt.top_role, opt.edge)
    closed = [c for c in cells if c.kind in ("door", "drawer")]
    if closed:
        with mb.in_part(f"{prefix}_gap"):
            for c in closed:
                mb.box([c.x0 * cw / w + 0.0005, yb - 0.002, c.zb + 0.0005], [c.x1 * cw / w - 0.0005, yb,
                                                                            c.zt - 0.0005], "gap")
    for i, c in enumerate(cells):
        if c.kind == "open":
            continue
        xa, xb = c.x0 * cw / w + REVEAL / 2, c.x1 * cw / w - REVEAL / 2
        za, zb_ = c.zb + REVEAL / 2, c.zt - REVEAL / 2
        y_back = yb - 0.002 if c.kind != "glass" else yb
        with mb.in_part(f"{prefix}_front{i}"):
            front(mb, xa, xb, za, zb_, yf, y_back, opt.style if c.kind != "glass" else "glass", opt, c.kind,
                  c.side, notch=(opt.handle == "cutout"))
            handle(mb, opt.handle, c.kind, xa, xb, za, zb_, yf, opt.handle_role, c.side, handle_z, yb=y_back)
    return {"front_y": yf, "body_y": yb, "top_z": z0 + h, "inner": (X0 + t, X1 - t, yb, d / 2 - 0.008),
            "cells": cells, "carcass_w": cw}


SUPPORTS = ("legs", "splayed", "plinth", "bracket_feet")


def leg_kind(ornament, edge):
    if ornament in ("detailed", "ornate"):
        return "turned"
    if ornament == "simple":
        return "tapered" if edge == "crisp" else "round_tapered"
    return "square" if edge == "crisp" else "round"


def support_height(kind, h, tall=False):
    if kind == "plinth":
        return 0.08 if h > 0.5 else 0.06
    if kind == "bracket_feet":
        return 0.1 if h > 0.6 else 0.075
    if tall:
        return 0.12
    return 0.12 if h < 0.65 else 0.17


def support(mb: MeshBuilder, kind, w, d, h, *, ornament="simple", edge="soft", prefix="base", leg_role="leg",
            body_role="frame", back_flush=True):
    if kind in ("legs", "splayed"):
        n = 6 if w > 1.4 else 4
        lk = "round_tapered" if kind == "splayed" else leg_kind(ornament, edge)
        lt = 0.045 if lk != "turned" else 0.05
        cparts.leg_set(mb, w, d, h, kind=lk, t=lt, inset=0.02, role=leg_role, splay=0.12 if kind == "splayed" else 0,
                       n=n, part_prefix=f"{prefix}_leg")
        return
    if kind == "plinth":
        if ornament in ("detailed", "ornate"):
            with mb.in_part(f"{prefix}_plinth"):
                mb.box([-w / 2, -d / 2, 0], [w / 2, d / 2, h * 0.75], body_role)
                mb.box([-w / 2 + 0.006, -d / 2 + 0.006, h * 0.75], [w / 2 - 0.006, d / 2, h], body_role, chamfer=0.004)
        else:
            cparts.plinth(mb, w, d, h, recess=0.035, role=body_role, part=f"{prefix}_plinth", back_flush=back_flush)
        return
    if kind == "bracket_feet":
        fw = min(0.16, 0.22 * w, 0.4 * d)
        th = 0.024

        z1, s1 = 0.5 * h, 0.42 * fw
        prof = [(0.0, 0.0), (0.0, h), (fw, h)]
        prof += [(fw - (fw - s1) * math.sin(a), z1 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 7)]
        prof = np.array(prof)
        k = 0
        for sx in (-1, 1):
            for sy in (-1, 1):
                with mb.in_part(f"{prefix}_foot{k}"):
                    xc = sx * w / 2
                    yc = sy * d / 2

                    px = np.c_[xc - sx * prof[:, 0], prof[:, 1]]
                    y0, y1 = (yc, yc + th) if sy < 0 else (yc - th, yc)
                    prism_xz(mb, px, y0, y1, body_role)

                    py = np.c_[yc - sy * prof[:, 0], prof[:, 1]]
                    x0, x1 = (xc, xc + th) if sx < 0 else (xc - th, xc)
                    prism_yz(mb, py, x0, x1, body_role)
                k += 1
        return
    raise ValueError(f"support {kind!r}")


def crown_height(ornament):
    return {"plain": 0.0, "simple": 0.03, "detailed": 0.07, "ornate": 0.1}[ornament]


def crown_over(ornament):
    return {"plain": 0.0, "simple": 0.008, "detailed": 0.025, "ornate": 0.035}[ornament]


def crown(mb: MeshBuilder, w, d, z, ornament, role="frame", prefix="case", back_y=None):
    H, ov = crown_height(ornament), crown_over(ornament)
    if H <= 0:
        return
    yb = d / 2 if back_y is None else back_y
    with mb.in_part(f"{prefix}_crown"):
        if ornament == "simple":
            mb.box([-w / 2, -d / 2, z], [w / 2, yb, z + H], role, chamfer=0.003)
            return
        cw, cd = w - 2 * ov, d - ov
        f = H * 0.4
        mb.box([-cw / 2, -d / 2 + ov, z], [cw / 2, yb, z + f], role)
        s = ov * 0.55
        mb.box([-cw / 2 - s, -d / 2 + ov - s, z + f], [cw / 2 + s, yb, z + f + H * 0.25], role, chamfer=s * 0.8)
        mb.box([-w / 2, -d / 2, z + f + H * 0.25], [w / 2, yb, z + H], role, chamfer=0.004)
        if ornament == "ornate":
            n = max(4, int(cw / 0.05))
            for i in range(n):
                x = -cw / 2 + (i + 0.5) * cw / n
                mb.box([x - 0.009, -d / 2 + ov - 0.012, z + f * 0.45], [x + 0.009, -d / 2 + ov, z + f], role)
        del cd
