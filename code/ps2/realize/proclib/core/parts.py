from __future__ import annotations

import math

import numpy as np

from .mesh import MeshBuilder, TAU, circle, rounded_rect


def cushion(mb: MeshBuilder, center, size, role="uph", r=0.04, crown=0.0, piping=None, piping_role="piping",
            seg=3, part=None):
    part = part or mb.new_part("cushion")
    c, s = np.asarray(center, float), np.asarray(size, float)
    pr = float(piping or 0.0)
    body = s - 2 * pr * np.array([1, 1, 0])
    with mb.in_part(part):
        mb.rbox(c, body, role, r=r, seg=seg, crown=crown)
        if pr > 0:
            rr = max(r, pr * 1.5)
            for zz in (c[2] - s[2] / 2 + r, c[2] + s[2] / 2 - crown - r):
                outline = rounded_rect(body[0], body[1], rr, n=4)
                path = np.c_[outline + c[:2], np.full(len(outline), zz)]
                path = np.vstack([path, path[:1]])
                mb.sweep(path, circle(8, pr), piping_role, closed=True, caps=False, smooth=True)


def seam_line(mb: MeshBuilder, pts, r=0.004, role="piping", part=None):
    with mb.in_part(part or mb.cur_part):
        mb.sweep(np.asarray(pts, float), circle(6, r), role, closed=True, caps=True, smooth=True)


def tufting(mb: MeshBuilder, x0, x1, z0, z1, y, nx, nz, r=0.012, role="uph", part=None):
    from .mesh import Rx, T
    prof = [(0, 0), (r, 0.0), (r * 0.9, r * 0.3), (r * 0.5, r * 0.5), (0, r * 0.55)]
    with mb.in_part(part or mb.new_part("tuft")):
        for i in range(nx):
            for k in range(nz):
                xx = x0 + (i + 0.5) * (x1 - x0) / nx
                zz = z0 + (k + 0.5) * (z1 - z0) / nz
                with mb.at(T(xx, y, zz) @ Rx(math.pi / 2)):
                    mb.lathe(prof, role, segs=10)


LEG_KINDS = ("square", "tapered", "round", "round_tapered", "turned", "splayed", "block", "hairpin")


def leg(mb: MeshBuilder, top_xy, h, kind="tapered", t=0.04, role="leg", foot_xy=None, part=None, segs=12):
    from .mesh import T
    x, y = top_xy
    fx, fy = foot_xy if foot_xy is not None else (x, y)
    with mb.in_part(part or mb.new_part("leg")):
        if kind == "square":
            mb.box([x - t / 2, y - t / 2, 0], [x + t / 2, y + t / 2, h], role)
        elif kind == "block":
            mb.box([x - t / 2, y - t / 2, 0], [x + t / 2, y + t / 2, h], role, chamfer=min(0.006, t / 8))
        elif kind == "tapered":
            b = t * 0.55
            ring0 = np.array([[fx - b / 2, fy - b / 2, 0], [fx + b / 2, fy - b / 2, 0], [fx + b / 2, fy + b / 2, 0],
                              [fx - b / 2, fy + b / 2, 0]])
            ring1 = np.array([[x - t / 2, y - t / 2, h], [x + t / 2, y - t / 2, h], [x + t / 2, y + t / 2, h],
                              [x - t / 2, y + t / 2, h]])
            mb.loft([ring0, ring1], role, closed=True, caps=True, smooth=False)
        elif kind in ("round", "round_tapered", "splayed"):
            rb = t / 2 * (0.6 if kind != "round" else 1.0)
            mb.tube([fx, fy, 0.0], [x, y, h], rb, t / 2, role, segs=segs)
        elif kind == "turned":
            r = t / 2
            prof = [(0, 0), (r * 0.75, 0), (r * 0.8, 0.02 * h), (r * 0.55, 0.06 * h), (r * 0.5, 0.35 * h),
                    (r * 0.8, 0.45 * h), (r * 0.55, 0.52 * h), (r * 0.6, 0.8 * h), (r * 0.95, 0.86 * h),
                    (r, 0.9 * h), (r, h), (0, h)]
            with mb.at(T(x, y, 0)):
                mb.lathe(prof, role, segs=segs)
        elif kind == "hairpin":
            rod = max(0.006, t / 6)
            d = t * 1.6
            for sx in (-1, 1):
                mb.tube([fx + sx * rod, fy, 0.0], [x + sx * d / 2, y, h], rod / 2 + 0.002, None, role, segs=8)
            mb.box([fx - rod * 1.5, fy - rod, 0], [fx + rod * 1.5, fy + rod, rod], role)
        else:
            raise ValueError(f"leg kind {kind!r} not in {LEG_KINDS}")


def leg_set(mb: MeshBuilder, w, d, h, kind="tapered", t=0.04, inset=0.03, role="leg", splay=0.0, n=4,
            part_prefix="leg"):
    xs = [-(w / 2 - inset - t / 2), w / 2 - inset - t / 2]
    ys = [-(d / 2 - inset - t / 2), d / 2 - inset - t / 2]
    pos = [(x, y) for x in xs for y in ys]
    if n == 6:
        pos += [(0.0, ys[0]), (0.0, ys[1])]
    for i, (x, y) in enumerate(pos):
        foot = None
        if splay > 0:
            off = splay * h
            foot = (x, y)
            x = x - math.copysign(off, x) if abs(x) > 1e-9 else x
            y = y - math.copysign(off, y)
        leg(mb, (x, y), h, kind, t, role, foot_xy=foot, part=f"{part_prefix}{i}")


def plinth(mb: MeshBuilder, w, d, h, recess=0.03, role="frame", part="plinth", back_flush=True):
    y0 = -d / 2 + recess
    y1 = d / 2 if back_flush else d / 2 - recess
    with mb.in_part(part):
        mb.box([-w / 2 + recess, y0, 0], [w / 2 - recess, y1, h], role)


def pedestal(mb: MeshBuilder, h, r_foot, r_col, role="leg", part="pedestal", segs=24, foot_h=0.03):
    prof = [(0, 0), (r_foot, 0), (r_foot, foot_h * 0.6), (r_foot * 0.8, foot_h), (r_col * 1.3, foot_h * 1.6),
            (r_col, foot_h * 2.5), (r_col, h - 0.02), (r_col * 1.5, h - 0.01), (r_col * 1.5, h), (0, h)]
    with mb.in_part(part):
        mb.lathe(prof, role, segs=segs)


def trestle(mb: MeshBuilder, w, d, h, t=0.05, inset=0.08, role="leg", part_prefix="trestle", stretcher=True):
    for i, sx in enumerate((-1, 1)):
        x = sx * (w / 2 - inset - t / 2)
        with mb.in_part(f"{part_prefix}{i}"):
            mb.box([x - t / 2, -d / 2 + 0.02, 0], [x + t / 2, d / 2 - 0.02, t], role)
            mb.box([x - t / 2, -t / 2, t], [x + t / 2, t / 2, h - t], role)
            mb.box([x - t / 2, -d / 2 + 0.06, h - t], [x + t / 2, d / 2 - 0.06, h], role)
    if stretcher:
        xi = w / 2 - inset - t
        with mb.in_part(f"{part_prefix}_stretcher"):
            mb.box([-xi, -t / 3, h * 0.35], [xi, t / 3, h * 0.35 + t * 0.7], role)


def sled(mb: MeshBuilder, w, d, h, t=0.02, role="metal", part_prefix="sled"):
    for i, sx in enumerate((-1, 1)):
        x = sx * (w / 2 - t / 2)
        pts = [[x, -d / 2 + t / 2, t / 2], [x, d / 2 - t / 2, t / 2], [x, d / 2 - t / 2, h - t / 2],
               [x, -d / 2 + t / 2, h - t / 2]]
        with mb.in_part(f"{part_prefix}{i}"):
            for a, b in zip(pts, pts[1:] + pts[:1]):
                lo = np.minimum(a, b) - t / 2
                hi = np.maximum(a, b) + t / 2
                mb.box(lo, hi, role)


FRONT_KINDS = ("door", "drawer", "open", "glass")
HANDLE_KINDS = ("bar", "knob", "cup", "edge_pull", "cutout", "none")
HANDLE_PROJ = {"bar": 0.025, "knob": 0.025, "cup": 0.012, "edge_pull": 0.015, "cutout": 0.002,
               "none": 0.0}
FRONT_STYLES = ("flat", "shaker", "fluted", "beadboard", "cane")


def case(mb: MeshBuilder, w, d, h, rows, *, t=0.018, z0=0.0, top_t=None, top_role="top", body_role="frame",
         front_role="front", handle="bar", handle_role="handle", reveal=0.003, handle_proj=None, front_t=0.018,
         back=True, part_prefix="case", open_role="frame", glass_role="glass", front_style="flat", cane_role="cane"):
    top_t = t if top_t is None else top_t
    hp = (HANDLE_PROJ[handle] if handle_proj is None else handle_proj) if handle != "none" else 0.0
    yf = -d / 2 + hp
    yb = yf + front_t
    cells = []
    with mb.in_part(f"{part_prefix}_body"):
        mb.box([-w / 2, yb, z0], [-w / 2 + t, d / 2, z0 + h - top_t], body_role)
        mb.box([w / 2 - t, yb, z0], [w / 2, d / 2, z0 + h - top_t], body_role)
        mb.box([-w / 2 + t, yb, z0], [w / 2 - t, d / 2, z0 + t], body_role)
        if back:
            mb.box([-w / 2 + t, d / 2 - 0.006, z0 + t], [w / 2 - t, d / 2, z0 + h - top_t], body_role)
    with mb.in_part(f"{part_prefix}_top"):
        mb.box([-w / 2, yf, z0 + h - top_t], [w / 2, d / 2, z0 + h], top_role)

    fz0, fz1 = z0, z0 + h - top_t
    shares = np.array([max(1e-6, r[0]) for r in rows], float)
    shares = shares / shares.sum()
    with mb.in_part(f"{part_prefix}_gap"):
        mb.box([-w / 2 + 0.001, yb - 0.002, fz0 + 0.001], [w / 2 - 0.001, yb, fz1 - 0.001], "gap")
    zc = fz0
    for k, (sh, kinds) in enumerate(rows):
        zt = zc + float(shares[k]) * (fz1 - fz0)
        n = max(1, len(kinds))
        for j, kind in enumerate(kinds):
            x0 = -w / 2 + j * w / n
            x1 = x0 + w / n
            cells.append((kind, x0, x1, zc, zt))
            pn = f"{part_prefix}_front{k}_{j}"
            with mb.in_part(pn):
                fx0, fx1 = x0 + reveal / 2, x1 - reveal / 2
                fzb, fzt = zc + reveal / 2, zt - reveal / 2
                if kind in ("door", "drawer"):
                    front_panel(mb, fx0, fx1, fzb, fzt, yf, yb - 0.002, front_style, front_role, cane_role)
                    _handle(mb, handle, kind, fx0, fx1, fzb, fzt, yf, hp, handle_role, j, n, pn)
                elif kind == "glass":
                    fr = 0.03
                    mb.box([fx0, yf, fzb], [fx1, yb - 0.002, fzb + fr], front_role)
                    mb.box([fx0, yf, fzt - fr], [fx1, yb - 0.002, fzt], front_role)
                    mb.box([fx0, yf, fzb + fr], [fx0 + fr, yb - 0.002, fzt - fr], front_role)
                    mb.box([fx1 - fr, yf, fzb + fr], [fx1, yb - 0.002, fzt - fr], front_role)
                    mb.box([fx0 + fr, yf + 0.006, fzb + fr], [fx1 - fr, yf + 0.010, fzt - fr], glass_role)
                    _handle(mb, handle, "door", fx0, fx1, fzb, fzt, yf, hp, handle_role, j, n, pn)
                elif kind == "open":
                    mb.box([max(fx0, -w / 2 + t), yb, zc], [min(fx1, w / 2 - t), d / 2 - 0.006, zc + t], open_role)
        zc = zt
    return {"cells": cells, "front_y": yf, "body_y": yb, "inner": (-w / 2 + t, w / 2 - t, yb, d / 2 - 0.006)}


def _handle(mb, kind, front, x0, x1, zb, zt, yf, hp, role, j, n, part):
    if kind == "none" or hp <= 0:
        return
    if front == "drawer":
        cx, cz = (x0 + x1) / 2, (zb + zt) / 2
    else:
        cx = x1 - 0.04 if (j % 2 == 0 and n > 1) or n == 1 else x0 + 0.04
        cz = zb + 0.75 * (zt - zb) if zt - zb > 0.9 else (zb + zt) / 2
    y0 = yf - hp
    if kind == "bar":
        L = min(0.16, 0.5 * (x1 - x0)) if front == "drawer" else min(0.2, 0.4 * (zt - zb))
        r = 0.006
        if front == "drawer":
            mb.box([cx - L / 2, y0, cz - r], [cx + L / 2, y0 + 2 * r, cz + r], role)
            for sx in (-1, 1):
                mb.box([cx + sx * L * 0.4 - r / 2, y0 + 2 * r, cz - r / 2], [cx + sx * L * 0.4 + r / 2, yf, cz + r / 2],
                       role)
        else:
            mb.box([cx - r, y0, cz - L / 2], [cx + r, y0 + 2 * r, cz + L / 2], role)
            for sz in (-1, 1):
                mb.box([cx - r / 2, y0 + 2 * r, cz + sz * L * 0.4 - r / 2], [cx + r / 2, yf, cz + sz * L * 0.4 + r / 2],
                       role)
    elif kind == "knob":
        from .mesh import Rx, T
        r = 0.015
        prof = [(0, 0), (r * 0.4, 0), (r * 0.45, hp * 0.5), (r, hp * 0.8), (r * 0.9, hp), (0, hp)]
        with mb.at(T(cx, yf, cz) @ Rx(math.pi / 2)):
            mb.lathe(prof, role, segs=12)
    elif kind == "cup":
        mb.box([cx - 0.045, y0, cz - 0.012], [cx + 0.045, yf, cz + 0.012], role)
    elif kind == "cutout":
        mb.box([cx - 0.05, y0, cz - 0.01], [cx + 0.05, yf, cz + 0.01], "gap")
    elif kind == "edge_pull":
        mb.box([x0 + 0.02, y0, zt - 0.012], [x1 - 0.02, yf, zt], role)


def front_panel(mb: MeshBuilder, x0, x1, zb, zt, yf, yb, style="flat", role="front", cane_role="cane"):
    w, h, t = x1 - x0, zt - zb, yb - yf
    if style == "flat" or w < 0.08 or h < 0.08:
        mb.box([x0, yf, zb], [x1, yb, zt], role)
        return
    rail = min(0.06, 0.18 * min(w, h))
    if style in ("shaker", "cane"):
        rec = min(0.006, t * 0.4)
        mb.box([x0 + rail, yf + rec, zb + rail], [x1 - rail, yb, zt - rail], cane_role if style == "cane" else role)
        mb.box([x0, yf, zb], [x0 + rail, yb, zt], role)
        mb.box([x1 - rail, yf, zb], [x1, yb, zt], role)
        mb.box([x0 + rail, yf, zb], [x1 - rail, yb, zb + rail], role)
        mb.box([x0 + rail, yf, zt - rail], [x1 - rail, yb, zt], role)
    elif style == "fluted":
        rib = 0.006
        mb.box([x0, yf + rib, zb], [x1, yb, zt], role)
        n = max(2, int(round(w / 0.022)))
        pw = w / n
        for i in range(n):
            mb.box([x0 + i * pw + 0.0015, yf, zb], [x0 + (i + 1) * pw - 0.0015, yf + rib + 0.0005, zt], role,
                   chamfer=rib * 0.45)
    elif style == "beadboard":
        g = 0.003
        mb.box([x0, yf + 0.004, zb], [x1, yb, zt], "gap")
        n = max(2, int(round(w / 0.07)))
        pw = w / n
        for i in range(n):
            mb.box([x0 + i * pw + (g / 2 if i else 0), yf, zb], [x0 + (i + 1) * pw - (g / 2 if i < n - 1 else 0),
                                                                  yf + 0.0045, zt], role)
    else:
        raise ValueError(f"front style {style!r} not in {FRONT_STYLES}")


def frame(mb: MeshBuilder, w, h, bar, depth, role="frame", y0=None, z0=0.0, profile="flat", part="frame"):
    y0 = -depth / 2 if y0 is None else y0
    with mb.in_part(part):
        for (ax, ay), (bx, by), (cx, cy), (dx, dy) in _mitre_quads(w, h, bar):
            pts = np.array([[ax, ay], [bx, by], [cx, cy], [dx, dy]])
            _prism_xz(mb, pts, y0, y0 + depth, role, z0)
        if profile == "stepped":
            lip = bar * 0.4
            for (ax, ay), (bx, by), (cx, cy), (dx, dy) in _mitre_quads(w - 2 * (bar - lip), h - 2 * (bar - lip), lip):
                pts = np.array([[ax, ay], [bx, by], [cx, cy], [dx, dy]]) + [0, bar - lip]
                _prism_xz(mb, pts, y0 - 0.0, y0 + depth * 0.3, role, z0)


def _mitre_quads(w, h, b):
    o = [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]
    i = [(-w / 2 + b, b), (w / 2 - b, b), (w / 2 - b, h - b), (-w / 2 + b, h - b)]
    return [(o[k], o[(k + 1) % 4], i[(k + 1) % 4], i[k]) for k in range(4)]


def _prism_xz(mb, pts_xz, y0, y1, role, z0=0.0):
    from .mesh import Rx, T

    with mb.at(T(0, 0, z0) @ Rx(math.pi / 2)):
        mb.prism(pts_xz, -y1, -y0, role)


def fold_profile(w, depth, folds, kind="wave", n_per_fold=8, gather=1.0):
    m = max(2, int(folds * n_per_fold) + 1)
    t = np.linspace(0, 1, m)
    x = -w / 2 + t * w * gather
    if kind == "flat":
        y = np.zeros(m)
    else:
        ph = t * folds * TAU
        y = np.sin(ph)
        if kind == "pinch":
            y = np.sign(y) * np.abs(y) ** 0.5
        y = y * depth / 2
    return np.c_[x, y]


def wall_panel_grid(mb: MeshBuilder, w, h, nx, nz, depth, gap=0.004, role="frame", gap_role="gap", z0=0.0,
                    part="panels", chamfer=0.002):
    with mb.in_part(part):
        mb.box([-w / 2, depth / 2 - 0.002, z0], [w / 2, depth / 2, z0 + h], gap_role)
        cw, ch = w / nx, h / nz
        for i in range(nx):
            for k in range(nz):
                x0 = -w / 2 + i * cw + gap / 2
                zb = z0 + k * ch + gap / 2
                mb.box([x0, -depth / 2, zb], [x0 + cw - gap, depth / 2 - 0.002, zb + ch - gap], role, chamfer=chamfer)
