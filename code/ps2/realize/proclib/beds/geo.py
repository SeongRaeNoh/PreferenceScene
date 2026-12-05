from __future__ import annotations

import math

import numpy as np

from ..core import parts
from ..core.mesh import MeshBuilder, T, Rx, Rz, ccw, earcut
from ..core.rng import rng
from ..seating.geo import SINK, Surface, pillow_mesh, put_pillow

EDGE_R = {"crisp": 0.006, "soft": 0.02, "rounded": 0.045}

FORMS = {"standard": (0.34, 0.22, False, 0.06), "single": (0.36, 0.18, True, 0.05),
         "low_floor": (0.12, 0.20, False, 0.03), "bunk": (0.30, 0.18, True, 0.05),
         "canopy": (0.36, 0.18, True, 0.06), "house": (0.22, 0.18, True, 0.06)}
HB_T = {"none": 0.0, "low_panel": 0.05, "tall_padded": 0.11, "channel": 0.13, "slatted": 0.06, "metal_bars": 0.04}
POST = 0.06


def M_xzy():
    M = np.eye(4)
    M[:3, :3] = [[1, 0, 0], [0, 0, 1], [0, 1, 0]]
    return M


def leg_kind(p):
    if p.ornament in ("detailed", "ornate"):
        return "turned", 0.07
    if p.ornament == "simple":
        return ("tapered" if p.edge == "crisp" else "round_tapered"), 0.06
    return ("square" if p.edge == "crisp" else "round"), 0.055


def board(mb, p, style, W, yb, top, z_m, rail_top, part, posts=False, padded_from=None, post_top=None):
    t = HB_T[style]
    er = EDGE_R[p.edge]
    x0, x1 = -W / 2, W / 2
    with mb.in_part(part):
        if posts and style != "metal_bars":
            if posts is True:
                for sx in (-1, 1):
                    xc = sx * (W / 2 - POST / 2)
                    mb.box([xc - POST / 2, yb - POST, 0], [xc + POST / 2, yb, post_top or top], "frame",
                           chamfer=min(er, 0.01))
            x0, x1 = -W / 2 + POST, W / 2 - POST
        if style == "low_panel":
            yf = yb - min(t, POST if posts else t)
            zb = 0.0 if not posts else rail_top - 0.12
            if p.ornament == "plain":
                mb.box([x0, yf, zb], [x1, yb, top], "frame", chamfer=min(er, 0.01))
            else:
                mb.box([x0, yf, zb], [x1, yb, top - 0.038], "frame", chamfer=min(er, 0.006))
                mb.box([x0 + 0.002, yf + 0.004, top - 0.038], [x1 - 0.002, yb, top - 0.035], "gap")
                mb.box([x0, yf, top - 0.035], [x1, yb, top], "frame", chamfer=min(er, 0.008))
            if p.ornament in ("detailed", "ornate"):
                zz0, zz1 = max(zb, z_m - 0.02) + 0.04, top - 0.08
                if zz1 - zz0 > 0.12:
                    mw = (x1 - x0) - 0.16
                    n = 2 if mw > 1.0 else 1
                    for k in range(n):
                        cx = x0 + 0.08 + (k + 0.5) * mw / n
                        with mb.at(T(cx, 0, zz0)):
                            parts.frame(mb, mw / n - 0.06, zz1 - zz0, 0.03, 0.012, "frame", y0=yf, z0=0.0,
                                        profile="stepped" if p.ornament == "ornate" else "flat", part=part)
        elif style in ("tall_padded", "channel"):
            zb = padded_from if padded_from is not None else rail_top - 0.08
            if not posts:
                for sx in (-1, 1):
                    xc = sx * (W / 2 - 0.12)
                    yc = yb - (t if style == "tall_padded" else 0.05) / 2
                    mb.box([xc - 0.03, yc - 0.02, 0], [xc + 0.03, yc + 0.02, zb], "leg")
            if style == "tall_padded":
                r = min(max(er, 0.03), t / 2.2)
                mb.rbox([(x0 + x1) / 2, yb - t / 2, (zb + top) / 2], [x1 - x0, t, top - zb], "uph", r=r)
                if p.ornament == "ornate":
                    rb = 0.012
                    prof = [(0, 0), (rb, 0.0), (rb * 0.9, rb * 0.3), (rb * 0.5, rb * 0.5), (0, rb * 0.55)]
                    za, zc = max(zb + 0.12, z_m + 0.12), top - 0.1
                    nz = max(2, int((zc - za) / 0.14) + 1)
                    nx = max(2, int(round((x1 - x0 - 0.2) / 0.18)))
                    for k in range(nz):
                        zz = za + (zc - za) * k / max(1, nz - 1)
                        for i in range(nx + (0 if k % 2 else 1)):
                            xx = x0 + 0.1 + (x1 - x0 - 0.2) * (i + (0.5 if k % 2 else 0.0)) / nx
                            with mb.at(T(xx, yb - t, zz) @ Rx(math.pi / 2)):
                                mb.lathe(prof, "piping", segs=10)
                elif p.ornament == "detailed":
                    o = r * 0.55
                    pts = [[x0 + o, yb - t + 0.002, zb + o], [x1 - o, yb - t + 0.002, zb + o],
                           [x1 - o, yb - t + 0.002, top - o], [x0 + o, yb - t + 0.002, top - o]]
                    for a, b in zip(pts, pts[1:] + pts[:1]):
                        mb.tube(a, b, 0.005, None, "piping", segs=8)
            else:
                bt = 0.05
                mb.rbox([(x0 + x1) / 2, yb - bt / 2, (zb + top) / 2], [x1 - x0, bt, top - zb], "uph",
                        r=min(max(er, 0.015), bt / 2.2))
                n = max(4, int(round((x1 - x0) / 0.15)))
                cw = (x1 - x0) / n
                for i in range(n):
                    mb.rbox([x0 + (i + 0.5) * cw, yb - bt - (t - bt) / 2, (zb + 0.03 + top) / 2],
                            [cw - 0.004, t - bt, top - zb - 0.03], "uph", r=min(0.045, cw / 2.3))
        elif style == "slatted":
            pt = POST
            if not posts:
                for sx in (-1, 1):
                    xc = sx * (W / 2 - pt / 2)
                    if p.ornament in ("detailed", "ornate"):
                        r = pt / 2
                        prof = [(0, 0), (r * 0.8, 0), (r * 0.8, 0.3 * top), (r * 0.6, 0.45 * top), (r * 0.85, 0.6 * top),
                                (r * 0.6, 0.8 * top), (r * 0.9, 0.93 * top), (r, top), (0, top)]
                        with mb.at(T(xc, yb - pt / 2, 0)):
                            mb.lathe(prof, "frame", segs=14)
                    else:
                        mb.box([xc - pt / 2, yb - pt, 0], [xc + pt / 2, yb, top], "frame", chamfer=min(er, 0.01))
                x0, x1 = -W / 2 + pt, W / 2 - pt
            rt = 0.05
            zr0 = max(rail_top - 0.05, 0.05)
            mb.box([x0, yb - 0.045, top - rt], [x1, yb, top], "frame", chamfer=min(er, 0.008))
            mb.box([x0, yb - 0.045, zr0], [x1, yb, zr0 + rt], "frame", chamfer=min(er, 0.008))
            n = max(3, int(round((x1 - x0) / 0.085)))
            sw = 0.045
            for i in range(n):
                cx = x0 + (i + 0.5) * (x1 - x0) / n
                mb.box([cx - sw / 2, yb - 0.025, zr0 + rt], [cx + sw / 2, yb, top - rt], "frame",
                       chamfer=min(er, 0.004))
        elif style == "metal_bars":
            r = 0.018
            xs = (-W / 2 + r, W / 2 - r)
            yc = yb - r
            fin = p.ornament in ("detailed", "ornate")
            ptop = top - (2 * r if fin else 0.0)
            for xc in xs:
                mb.cyl([xc, yc, 0], r, ptop, "metal", segs=14)
                if fin:
                    with mb.at(T(xc, yc, ptop)):
                        mb.lathe([(0, 0), (r * 0.7, 0), (r * 1.0, r * 0.6), (r * 0.95, r * 1.3), (r * 0.5, r * 1.85),
                                  (0, 2 * r)], "metal", segs=14)
            zr = (max(rail_top + 0.02, z_m - 0.1), ptop - 0.06)
            for zz in zr:
                mb.tube([xs[0] + r, yc, zz], [xs[1] - r, yc, zz], r * 0.75, None, "metal", segs=12)
            n = max(4, int(round((xs[1] - xs[0]) / 0.1)))
            for i in range(1, n):
                xx = xs[0] + (xs[1] - xs[0]) * i / n
                mb.tube([xx, yc, zr[0]], [xx, yc, zr[1]], 0.0075, None, "metal", segs=8)
                if p.ornament == "ornate" and i % 2:
                    with mb.at(T(xx, yc, (zr[0] + zr[1]) / 2 - 0.02)):
                        mb.lathe([(0, 0), (0.016, 0.01), (0.018, 0.02), (0.016, 0.03), (0, 0.04)], "metal", segs=10)


def base(mb, p, fw, y0, y1, rail_top, legs_h, prefix="frame", leg_xy=None):
    er = EDGE_R[p.edge]
    if p.under == "legs":
        with mb.in_part(prefix):
            mb.box([-fw / 2, y0, legs_h], [fw / 2, y1, rail_top], "frame", chamfer=min(er, 0.01))
        kind, t = leg_kind(p)
        role = "leg"
        pts = leg_xy if leg_xy is not None else \
            [(sx * (fw / 2 - 0.05 - t / 2), sy) for sx in (-1, 1) for sy in (y0 + 0.05 + t / 2, y1 - 0.05 - t / 2)]
        for i, (x, y) in enumerate(pts):
            parts.leg(mb, (x, y), legs_h, kind, t, role, part=f"{prefix}_leg{i}")
    elif p.under == "platform":
        rec = 0.07
        with mb.in_part(prefix):
            mb.box([-fw / 2 + rec, y0 + rec, 0], [fw / 2 - rec, y1, 0.1], "gap")
            mb.box([-fw / 2, y0, 0.1], [fw / 2, y1, rail_top], "frame", chamfer=min(er, 0.012))
    else:
        ft, hp = 0.02, 0.012
        bx = fw / 2 - ft - hp
        by0 = y0 + ft + hp
        with mb.in_part(prefix):
            mb.box([-fw / 2 + 0.04, by0 + 0.03, 0], [fw / 2 - 0.04, y1, 0.03], "gap")
            mb.box([-bx, by0, 0.03], [bx, y1, rail_top], "frame", chamfer=min(er, 0.008))
        zb, zt = 0.03, rail_top - 0.02
        style = {"plain": "flat", "simple": "flat", "detailed": "shaker", "ornate": "shaker"}[p.ornament]

        L = y1 - by0
        k = 2 if L > 1.4 else 1
        for side, ang in ((1, math.pi / 2), (-1, -math.pi / 2)):
            with mb.at(T(side * bx, (by0 + y1) / 2, 0) @ Rz(ang)):
                for i in range(k):
                    xa = -L / 2 + 0.05 + i * (L - 0.1) / k
                    xb = xa + (L - 0.1) / k - 0.004
                    with mb.in_part(f"drawer_{'R' if side > 0 else 'L'}{i}"):
                        parts.front_panel(mb, xa, xb, zb, zt, -ft, 0.0, style, "front")
                        cx, cz = (xa + xb) / 2, (zb + zt) / 2
                        mb.box([cx - 0.06, -ft - hp, cz - 0.008], [cx + 0.06, -ft, cz + 0.008], "handle")
        with mb.at(T(0, by0, 0)):
            kk = 2 if fw > 1.2 else 1
            for i in range(kk):
                xa = -bx + 0.03 + i * (2 * bx - 0.06) / kk
                xb = xa + (2 * bx - 0.06) / kk - 0.004
                with mb.in_part(f"drawer_F{i}"):
                    parts.front_panel(mb, xa, xb, zb, zt, -ft, 0.0, style, "front")
                    cx, cz = (xa + xb) / 2, (zb + zt) / 2
                    mb.box([cx - 0.06, -ft - hp, cz - 0.008], [cx + 0.06, -ft, cz + 0.008], "handle")


def duvet(mb, p, mw, y0, y1, z_m, mr, gen, prefix, outer_max, frame_half=0.0, rail_top=0.0):
    st = p.bedding_style
    t = 0.035 if st != "relaxed" else 0.045
    gap = 0.004 if st != "relaxed" else 0.035
    hi = mw / 2 + gap
    ho = min(hi + t, outer_max)
    t = ho - hi
    drop = min(0.24 if st == "relaxed" else 0.15, z_m - 0.05)
    if hi < frame_half + 0.002:
        drop = min(drop, z_m - rail_top - 0.004)
    foot_bottom = max(z_m - drop + 0.01, rail_top + 0.003)
    rr = max(mr + 0.01, 0.03 if st != "relaxed" else 0.06)
    ri = max(rr - t, mr + 0.004)
    n_arc = 5

    outer, inner = [(-ho, z_m - drop)], [(-hi, z_m - drop)]
    for k in range(n_arc + 1):
        a = math.pi - k * (math.pi / 2) / n_arc
        outer.append((-ho + rr + rr * math.cos(a), z_m + t - rr + rr * math.sin(a)))
        inner.append((-hi + ri + ri * math.cos(a), z_m - ri + ri * math.sin(a)))
    for k in range(n_arc + 1):
        a = math.pi / 2 - k * (math.pi / 2) / n_arc
        outer.append((ho - rr + rr * math.cos(a), z_m + t - rr + rr * math.sin(a)))
        inner.append((hi - ri + ri * math.cos(a), z_m - ri + ri * math.sin(a)))
    outer.append((ho, z_m - drop))
    inner.append((hi, z_m - drop))
    prof = np.array(outer + inner[::-1])
    is_out = np.r_[np.ones(len(outer), bool), np.zeros(len(inner), bool)]
    if not np.allclose(ccw(prof), prof):
        prof, is_out = prof[::-1].copy(), is_out[::-1].copy()
    ny = 10
    ys = np.linspace(y0, y1, ny)
    amp = 0.02 if st == "relaxed" else 0.0
    ph = gen.uniform(0, 2 * math.pi, 3)
    rings = []
    for y in ys:
        ring = np.c_[prof[:, 0], np.full(len(prof), y), prof[:, 1]]
        if amp:
            taper = np.clip((y1 - 0.25 - y) / 0.25, 0, 1) * np.clip((y - y0) / 0.15, 0, 1)
            xo = ring[:, 0]
            lift = amp * taper * (0.6 + 0.4 * np.sin(2.3 * xo + ph[0])) * (0.5 + 0.5 * np.sin(5.0 * y + ph[1]))
            on_top = is_out & (ring[:, 2] > z_m + t - rr)
            ring[:, 2] += np.where(on_top, lift, 0.0)
        rings.append(ring)
    with mb.in_part(f"{prefix}_duvet"):
        mb.loft(rings, "bedding", closed=True, caps=False, smooth=True)
        tri = earcut(prof)
        mb.emit(rings[0], [tt[::-1] for tt in tri], "bedding")
        mb.emit(rings[-1], [tt for tt in tri], "bedding")
    with mb.in_part(f"{prefix}_duvet_foot"):
        mb.box([-(hi - ri), y0, foot_bottom], [hi - ri, y0 + t, z_m], "bedding")
    top = z_m + t
    return ho, top, t


def pillow_extent(pw, ph, pt, tilt):
    V, _ = pillow_mesh(pw, ph, pt)
    z = -V[:, 1] * math.sin(-tilt) + V[:, 2] * math.cos(-tilt)
    return float(z.max() - z.min())


TILTS = (22, 45, 65, 80)


def pillows_on(mb, p, mw, y_back, y_mh, surf, z_m, n_extra_accent, prefix, single_row_width=0.85, lean=True,
               z_cap=None):
    cnt = {"two": 2, "four": 4, "six": 4}[p.pillow_count]
    acc = (2 if p.pillow_count == "six" else 0) + n_extra_accent
    per = 2 if mw >= single_row_width else 1
    rows = []
    s = cnt
    while s > 0:
        rows.append(("linen", min(per, s)))
        s -= per
    if acc:
        rows.append(("pillow", min(acc, 2 * per)))
    rows = rows[:3]
    yb = y_back
    for k, (role, n) in enumerate(rows):
        acc_row = role == "pillow"
        pw = min(0.62 if not acc_row else 0.42, mw / n - 0.03)
        ph = 0.42 if not acc_row else min(0.40, pw)
        pt = 0.15 if not acc_row else 0.13
        t0 = 22 if lean else 62
        if z_cap is not None:
            for td in TILTS:
                if td < t0:
                    continue
                if z_m - SINK + pillow_extent(pw, ph, pt, math.radians(min(85, td + 10 * k))) <= z_cap + 0.01:
                    t0 = td
                    break
            else:
                t0 = TILTS[-1]
        tilt = math.radians(min(85, t0 + 10 * k))
        xs = [0.0] if n == 1 else list(np.linspace(-mw / 2 + 0.02 + pw / 2, mw / 2 - 0.02 - pw / 2, n))
        fronts = [put_pillow(mb, x, pw, ph, pt, yb - 0.0005, surf, role, f"{prefix}_pillow{k}{i}", tilt=tilt,
                             z_cap=z_cap) for i, x in enumerate(xs)]
        yb = min(fronts) - 0.003
    return yb


def throw(mb, ho, y0, y1, top, prefix):
    ya, yb = y0 + 0.19, min(y0 + 0.61, y1 - 0.02)
    if yb - ya < 0.2:
        return
    with mb.in_part(f"{prefix}_throw"):
        mb.rbox([0, (ya + yb) / 2, top + 0.015], [2 * ho, yb - ya, 0.03], "throw", r=0.012)
        for sx in (-1, 1):
            mb.box([min(sx * ho, sx * (ho + 0.012)), ya + 0.01, top - 0.18],
                   [max(sx * ho, sx * (ho + 0.012)), yb - 0.01, top + 0.012], "throw")


def sleeping_level(mb, p, mw, ml_y0, ml_y1, z0, mt, y_back, outer_max, gen, prefix, lean=True, z_cap=None,
                   frame_half=0.0, rail_top=None):
    mr = 0.04
    z_m = z0 + mt
    with mb.in_part(f"{prefix}_mattress"):
        mb.rbox([0, (ml_y0 + ml_y1) / 2, z0 + mt / 2], [mw, ml_y1 - ml_y0, mt], "linen", r=mr)
    surf = Surface()
    surf.add(0, (ml_y0 + ml_y1) / 2, mw, ml_y1 - ml_y0, z_m, 0.0, mr)
    L = ml_y1 - ml_y0
    y_front = pillows_on(mb, p, mw, y_back, ml_y1, surf, z_m, 2 if p.bedding_style == "layered" else 0, prefix,
                         lean=lean, z_cap=z_cap)
    frac = 0.68 if p.bedding_style == "tucked" else 0.72
    t_drop = 0.035 if p.bedding_style != "relaxed" else 0.045
    dy0 = ml_y0 - 0.004 - t_drop
    dy1 = min(ml_y0 + frac * L, y_front - 0.01)
    ho, top, t = duvet(mb, p, mw, dy0, dy1, z_m, mr, gen, prefix, outer_max, frame_half,
                       z0 if rail_top is None else rail_top)
    if p.bedding_style == "layered":
        throw(mb, ho, dy0, dy1, top, prefix)
    return z_m


def heights(p, H, z_m):


    hb = {"none": 0.0, "low_panel": z_m + 0.50, "tall_padded": H, "channel": H, "slatted": z_m + 0.55,
          "metal_bars": z_m + 0.60}[p.headboard]
    hb = min(H, hb)
    if p.footboard == "none":
        fb = 0.0
    elif p.footboard == "low":
        fb = min(H, z_m + 0.04)
    elif p.headboard != "none":
        fb = min(H, z_m + float(np.clip(0.45 * (hb - z_m), 0.15, 0.30)))
    else:
        fb = min(H, z_m + 0.18)
    return hb, fb


def foot_style(p):
    return {"none": "low_panel", "tall_padded": "tall_padded", "channel": "channel", "slatted": "slatted",
            "metal_bars": "metal_bars", "low_panel": "low_panel"}[p.headboard]


def build_bed(p, W, L, H, seed, metal_frame=False):
    mb = MeshBuilder()
    gen = rng("beds", seed)
    form = p.form
    rail_top, mt, posts, side = FORMS[form]
    tb = HB_T[p.headboard] if p.headboard != "none" else 0.0
    fst = foot_style(p)
    tf = HB_T[fst] if p.footboard != "none" else 0.0
    if posts:
        tb, tf = max(tb, POST if p.headboard != "none" else 0.0), max(tf, POST if p.footboard != "none" else 0.0)
    if form in ("canopy", "house"):
        tb, tf = max(tb, POST), max(tf, POST)
    if form == "bunk":
        return build_bunk(mb, p, W, L, H, gen)
    boards = p.headboard != "none" or p.footboard != "none" or form in ("canopy", "house")
    fw = W - 2 * side if boards else W
    y0f, y1f = -L / 2 + tf, L / 2 - tb
    if p.headboard == "metal_bars" and not posts:
        y1f = L / 2
    legs_h = 0.16 if form == "standard" else (0.08 if form == "low_floor" else 0.14)
    base(mb, p, fw, y0f, y1f, rail_top, legs_h)
    z_m = rail_top + mt
    hb, fb = heights(p, H, z_m)
    if form in ("canopy", "house"):
        hb, fb = min(H, z_m + 0.3), min(H, z_m + 0.06)
    pmode = "inset" if form in ("canopy", "house") else posts
    if p.headboard != "none":
        board(mb, p, p.headboard, W, L / 2, hb, z_m, rail_top, "headboard", posts=pmode)
    if p.footboard != "none":
        with mb.at(Rz(math.pi)):
            board(mb, p, fst, W, L / 2, fb, z_m, rail_top, "footboard", posts=pmode)
    mw = fw - (0.06 if boards else 0.12)
    y_back = L / 2 - tb - (0.0066 if p.headboard == "tall_padded" and p.ornament == "ornate" else 0.0)
    if p.headboard == "none":
        y_back = y1f - 0.01
    sleeping_level(mb, p, mw, y0f + 0.06, min(y1f, L / 2 - tb) - 0.01, rail_top, mt, y_back, W / 2 - 0.016, gen,
                   "s0", lean=p.headboard != "none", z_cap=H if form not in ("canopy", "house") else min(H, 1.1),
                   frame_half=fw / 2)
    if form == "canopy":
        canopy(mb, p, W, L, H, tb, tf)
    elif form == "house":
        house(mb, p, W, L, H)
    return mb.build()


def canopy(mb, p, W, L, H, tb, tf):
    pt = POST
    rt = 0.016
    zt = H - rt
    with mb.in_part("canopy_frame"):
        for sx in (-1, 1):
            for sy in (-1, 1):
                xc, yc = sx * (W / 2 - pt / 2), sy * (L / 2 - pt / 2)
                mb.box([xc - pt / 2, yc - pt / 2, 0], [xc + pt / 2, yc + pt / 2, zt], "frame")
        for sy in (-1, 1):
            yc = sy * (L / 2 - pt / 2)
            mb.box([-W / 2 + pt, yc - 0.02, zt - 0.04], [W / 2 - pt, yc + 0.02, zt], "frame")
        for sx in (-1, 1):
            xc = sx * (W / 2 - pt / 2)
            mb.box([xc - 0.02, -L / 2 + pt, zt - 0.04], [xc + 0.02, L / 2 - pt, zt], "frame")
    with mb.in_part("canopy_roof"):
        mb.box([-W / 2, -L / 2, zt], [W / 2, L / 2, H], "fabric")
        for sy in (-1, 1):
            y0 = sy * (L / 2) - (0.012 if sy > 0 else 0)
            mb.box([-W / 2 + pt, y0, zt - 0.22], [W / 2 - pt, y0 + 0.012, zt], "fabric")
        for sx in (-1, 1):
            x0 = sx * (W / 2) - (0.012 if sx > 0 else 0)
            mb.box([x0, -L / 2 + pt, zt - 0.22], [x0 + 0.012, L / 2 - pt, zt], "fabric")

    for sx in (-1, 1):
        prof = parts.fold_profile(0.42, 0.04, 5, "pinch")
        with mb.in_part(f"drape{'L' if sx < 0 else 'R'}"), \
                mb.at(T(sx * (W / 2 - pt / 2), L / 2 - pt - 0.21, 0) @ Rz(math.pi / 2)):
            mb.sheet(prof, 0.12, zt - 0.22, 0.006, "fabric")


def house(mb, p, W, L, H):
    m = POST
    zw = 1.2 if H > 1.5 else H * 0.62
    rise = H - zw
    with mb.in_part("house"):
        for sx in (-1, 1):
            for sy in (-1, 1):
                xc, yc = sx * (W / 2 - m / 2), sy * (L / 2 - m / 2)
                mb.box([xc - m / 2, yc - m / 2, 0], [xc + m / 2, yc + m / 2, zw], "frame")
            xc = sx * (W / 2 - m / 2)
            mb.box([xc - m / 2, -L / 2 + m, zw - m], [xc + m / 2, L / 2 - m, zw], "frame")
        for sy in (-1, 1):
            yc = sy * (L / 2 - m / 2)
            for sx in (-1, 1):
                a = np.array([sx * (W / 2 - m / 2), yc, zw - m / 2])
                b = np.array([0.0, yc, H - m * 0.9])
                mb.tube(a, b, m / 2, None, "front", segs=8)
        mb.box([-m / 2, -L / 2 + m, H - m], [m / 2, L / 2 - m, H], "front")


def build_bunk(mb, p, W, L, H, gen):
    lad = 0.1
    s = H / 1.72
    x0 = -W / 2 + lad
    bw = W - lad
    xc = x0 + bw / 2
    pt = 0.07
    with mb.in_part("bunk_frame"):
        for sx in (-1, 1):
            for sy in (-1, 1):
                px, py = xc + sx * (bw / 2 - pt / 2), sy * (L / 2 - pt / 2)
                mb.box([px - pt / 2, py - pt / 2, 0], [px + pt / 2, py + pt / 2, H], "frame",
                       chamfer=min(EDGE_R[p.edge], 0.01))
        for zz0, zz1 in ((0.14, 0.30), (1.04 * s, 1.18 * s)):
            mb.box([xc - bw / 2 + pt, -L / 2 + pt, zz0], [xc + bw / 2 - pt, L / 2 - pt, zz1], "frame")
        for sy in (-1, 1):
            y = sy * (L / 2 - 0.0175)
            for zz0, zz1 in ((0.30, 0.62), (1.18 * s, 1.60 * s)):
                mb.box([xc - bw / 2 + pt, y - 0.0175, zz0], [xc + bw / 2 - pt, y + 0.0175, zz1], "front")
        for sx in (-1, 1):
            ya = -L / 2 + pt + (0.5 if sx < 0 else 0.0)
            for zz in (1.46 * s, 1.62 * s):
                mb.box([xc + sx * (bw / 2 - 0.02) - 0.02, ya, zz], [xc + sx * (bw / 2 - 0.02) + 0.02, L / 2 - pt,
                                                                    zz + 0.05], "front")
    with mb.in_part("ladder"):
        lx = -W / 2 + 0.0225
        for y in (-L / 2 + 0.08, -L / 2 + 0.46):
            mb.box([lx - 0.0225, y - 0.0225, 0], [lx + 0.0225, y + 0.0225, 1.62 * s], "front")
        for zz in (0.36, 0.66, 0.96, 1.26):
            mb.box([lx - 0.0175, -L / 2 + 0.1025, zz * s], [lx + 0.0175, -L / 2 + 0.4375, zz * s + 0.035], "front")
        mb.box([lx + 0.0225, -L / 2 + 0.08 - 0.0225, 1.50 * s], [xc - bw / 2, -L / 2 + 0.08 + 0.0225, 1.54 * s],
               "front")
    mw = bw - 2 * pt - 0.02
    ya, yb = -L / 2 + pt + 0.07, L / 2 - pt - 0.01
    with mb.at(T(xc, 0, 0)):
        sleeping_level(mb, p, mw, ya, yb, 0.30, 0.18, L / 2 - pt, bw / 2 - 0.012, gen, "s0", z_cap=1.04 * s - 0.01,
                       frame_half=bw / 2 - pt)
        sleeping_level(mb, p, mw, ya, yb, 1.18 * s, 0.16, L / 2 - pt, bw / 2 - 0.012, gen, "s1", z_cap=H - 0.002,
                       frame_half=bw / 2 - pt)
    return mb.build()
