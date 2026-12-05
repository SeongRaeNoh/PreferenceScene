from __future__ import annotations

import math

import numpy as np

from ..core import parts as cparts
from ..core.mesh import MeshBuilder, Rx, Ry, S, T, circle
from ..storage import casework as cw
from . import geo as G
from .geo import CT, FRONT_T, GAP_T, REVEAL, FrontOpt


TAP_STACK = {"builtin": 0.245, "floating": 0.245, "pedestal": 0.245, "washstand": 0.385, "console": 0.32}
VESSEL_H = 0.14


def _basin_inset(mb, cx, cy, z_top, a, b, depth, part):
    with mb.in_part(part):
        G.shell(mb, G.basin_rings(cx, cy, z_top, a, b, min(a, b) * 0.55, depth, rim=0.01, wall=0.012, lip=0.022,
                                  n=6, drain=0.016), "stone")
    return (cx - a - 0.012, cx + a + 0.012, cy - b - 0.012, cy + b + 0.012)


def vanity(mb: MeshBuilder, p, w, d, h, kind):
    ch = h - TAP_STACK[kind]
    nb = 2 if kind == "floating" and w > 0.9 else 1
    xs = [0.0] if nb == 1 else [-w / 4, w / 4]
    o = FrontOpt(p.door_style, p.handles, p.ornament, p.edge)
    ty = d / 2 - 0.05
    if kind in ("builtin", "floating"):
        tt = 0.03
        base_h = 0.08 if kind == "builtin" else 0.0
        hp = G.HANDLE_PROJ[p.handles]
        y_face = -d / 2 + max(0.02, hp)
        yc = y_face + FRONT_T + GAP_T
        x0, x1 = -w / 2 + 0.01, w / 2 - 0.01
        if kind == "builtin":
            units = [G.Unit("sink", x0, x1)] if nb == 1 else [G.Unit("sink", x0, 0.0), G.Unit("sink", 0.0, x1)]
        else:
            units = [G.Unit("drawers2", x0, 0.0), G.Unit("drawers2", 0.0, x1)] if w > 0.7 else \
                [G.Unit("drawers2", x0, x1)]
        holes = []
        ba = min(0.24, (w / nb) / 2 - 0.1)
        bb = min(0.17, (ty - 0.04 - yc) / 2 - 0.03)
        cy = ty - 0.045 - 0.022 - bb
        bdep = min(0.15, ch - tt - base_h - 0.05)
        for i, bx in enumerate(xs):
            holes.append(_basin_inset(mb, bx, cy, ch, ba, bb, bdep, f"basin{i}"))
            G.tap(mb, p.tap, bx, ty, ch, h - ch, reach=ty - cy, role="handle", part=f"tap{i}", ornament=p.ornament)
        no_rail = [(bx - ba - 0.02, bx + ba + 0.02) for bx in xs]
        _vanity_case(mb, o, units, x0, x1, y_face, d / 2, ch - tt, base_h, no_rail)
        with mb.in_part("vanity_top"):
            G.counter(mb, -w / 2, w / 2, -d / 2, d / 2, ch, tt, p.edge, nose=yc + d / 2, apron=0.0, holes=holes)
        return
    if kind == "washstand":
        tt = 0.03
        ap = 0.13
        lt = 0.045
        with mb.in_part("stand_frame"):
            for sx in (-1, 1):
                for sy in (-1, 1):
                    x = sx * (w / 2 - 0.02 - lt / 2)
                    y = sy * (d / 2 - 0.02 - lt / 2)
                    ring0 = np.array([[x - lt * 0.32, y - lt * 0.32, 0], [x + lt * 0.32, y - lt * 0.32, 0],
                                      [x + lt * 0.32, y + lt * 0.32, 0], [x - lt * 0.32, y + lt * 0.32, 0]])
                    ring1 = np.array([[x - lt / 2, y - lt / 2, ch - tt], [x + lt / 2, y - lt / 2, ch - tt],
                                      [x + lt / 2, y + lt / 2, ch - tt], [x - lt / 2, y + lt / 2, ch - tt]])
                    mb.loft([ring0, ring1], "leg", closed=True, caps=True, smooth=False)
            xa, xb = -w / 2 + 0.02 + lt, w / 2 - 0.02 - lt
            ya, yb = -d / 2 + 0.02, d / 2 - 0.02
            za = ch - tt - ap
            mb.box([xa, yb - 0.02, za], [xb, yb, ch - tt], "leg")
            for sx in (-1, 1):
                x = -w / 2 + 0.02 + 0.01 if sx < 0 else w / 2 - 0.02 - 0.03
                mb.box([x, ya + lt, za], [x + 0.02, yb - lt, ch - tt], "leg")
            mb.box([xa, ya + 0.02, za], [xb, ya + 0.04, za + 0.02], "leg")

            zs = 0.18
            n = 6
            for k in range(n):
                yy = ya + lt + (yb - ya - 2 * lt) * (k + 0.5) / n
                mb.box([xa, yy - 0.022, zs], [xb, yy + 0.022, zs + 0.02], "leg")
            for yy in (ya + lt / 2 + 0.005, yb - lt / 2 - 0.005):
                mb.box([xa, yy - 0.012, zs - 0.025], [xb, yy + 0.012, zs], "leg")
        yfd = -d / 2 + max(0.006, G.HANDLE_PROJ[p.handles])
        with mb.in_part("stand_drawer"):
            G.draw_front(mb, o, xa + 0.004, xb - 0.004, za + 0.024, ch - tt - 0.003, yfd, yfd + FRONT_T,
                         kind="drawer")
            mb.box([xa + 0.01, yfd + FRONT_T, za + 0.02], [xb - 0.01, yb - 0.02, ch - tt - 0.012], "leg")
        with mb.in_part("vanity_top"):
            G.counter(mb, -w / 2, w / 2, -d / 2, d / 2, ch, tt, p.edge, nose=0.03)
        R = min(0.2, w / 2 - 0.08, (ty - 0.04 + d / 2) / 2 - 0.02)
        cy = ty - 0.04 - R
        with mb.in_part("basin0"):
            G.vessel(mb, 0.0, cy, ch, R, VESSEL_H)
        G.tap(mb, p.tap, 0.0, ty, ch, h - ch, reach=ty - cy, part="tap0", ornament=p.ornament)
        return
    if kind == "console":
        tt = ch
        with mb.in_part("vanity_top"):
            G.counter(mb, -w / 2, w / 2, -d / 2, d / 2, ch, tt, p.edge, nose=0.03)
        R = min(0.2, w / 2 - 0.08, (ty - 0.04 + d / 2) / 2 - 0.02)
        cy = ty - 0.04 - R
        with mb.in_part("basin0"):
            G.vessel(mb, 0.0, cy, ch, R, VESSEL_H)
        G.tap(mb, p.tap, 0.0, ty, ch, h - ch, reach=ty - cy, part="tap0", ornament=p.ornament)
        return

    wall = 0.02
    deck = 0.1
    a, b = w / 2 - wall, (d - deck - 0.012 - wall) / 2
    cy = d / 2 - deck - b - 0.012
    bdep = 0.16
    with mb.in_part("basin0"):
        G.shell(mb, G.basin_rings(0.0, cy, ch, a, b, b * 0.98, bdep, wall=wall, n=7, drain=0.016, below=False,
                                  shape=(0.97, 0.95, 0.66, 0.62, 0.35, 0.33)), "stone")

        mb.rbox([0, d / 2 - (deck + 0.03) / 2, ch - 0.03], [2 * a * 0.92, deck + 0.03, 0.06], "stone", r=0.012, seg=2)
    zb = ch - bdep - wall
    with mb.in_part("pedestal"):
        rings = []
        for (z, ha, hb) in ((0.0, 0.12, 0.1), (0.03, 0.115, 0.095), (0.25 * zb, 0.085, 0.07), (0.8 * zb, 0.08, 0.065),
                            (zb, 0.1, 0.075)):
            rings.append(G.ring(0.0, cy + 0.02, z, ha, hb, min(ha, hb) * 0.8, 5))
        mb.loft(rings, "stone", closed=True, caps=True, smooth=True)
    G.tap(mb, p.tap, 0.0, ty, ch, h - ch, reach=ty - cy, part="tap0", ornament=p.ornament)


def _vanity_case(mb, o, units, x0, x1, y_face, y_back, z_under, base_h, no_rail):
    yc = y_face + FRONT_T + GAP_T
    with mb.in_part("vanity_body"):
        mb.box([x0, yc, base_h], [x0 + CT, y_back, z_under], "frame")
        mb.box([x1 - CT, yc, base_h], [x1, y_back, z_under], "frame")
        mb.box([x0 + CT, yc, base_h], [x1 - CT, y_back, base_h + CT], "frame")
        mb.box([x0 + CT, y_back - 0.012, base_h + CT], [x1 - CT, y_back, z_under], "frame")
        for u in units[1:]:
            mb.box([u.x0 - CT / 2, yc, base_h + CT], [u.x0 + CT / 2, y_back - 0.012, z_under - CT], "frame")
        spans = [(x0 + CT, x1 - CT)]
        for (a, b) in no_rail:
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
                mb.box([s, yc, z_under - CT], [e, y_back - 0.012, z_under], "frame")
    if base_h > 0:
        with mb.in_part("vanity_base"):
            mb.box([x0 + 0.002, y_face + 0.05, 0], [x1 - 0.002, y_back, base_h], "gap")
    zf0, zf1 = base_h, z_under
    cells = []
    for u in units:
        if u.kind == "drawers2":
            m = (zf0 + zf1) / 2
            cells += [("drawer", u.x0, u.x1, zf0, m, 0), ("drawer", u.x0, u.x1, m, zf1, 0)]
        else:
            cells += G.unit_cells(u, zf0, zf1)
    with mb.in_part("vanity_gap"):
        for (k, a, b, zb, zt, s) in cells:
            mb.box([a + 0.0005, yc - GAP_T, zb + 0.0005], [b - 0.0005, yc, zt - 0.0005], "gap")
    for i, (k, a, b, zb, zt, s) in enumerate(cells):
        with mb.in_part(f"vanity_front{i}"):
            G.draw_front(mb, o, a + REVEAL / 2, b - REVEAL / 2, zb + REVEAL / 2, zt - REVEAL / 2, y_face, yc - GAP_T,
                         kind=k, side=s)


def fittings(mb: MeshBuilder, x, y_wall, h, z_valve=1.05, head="rain", arm_top=None, prefix="fit"):
    top = h if arm_top is None else arm_top
    ar = 0.011
    with mb.in_part(f"{prefix}_valve"):
        with mb.at(T(x, y_wall, z_valve) @ Rx(math.pi / 2)):
            mb.lathe([(0, 0), (0.07, 0), (0.07, 0.006), (0.06, 0.012), (0, 0.012)], "handle", segs=24)
            mb.lathe([(0, 0.012), (0.022, 0.012), (0.02, 0.04), (0, 0.04)], "handle", segs=16)
        mb.tube([x, y_wall - 0.035, z_valve], [x + 0.07, y_wall - 0.04, z_valve + 0.02], 0.006, None, "handle", segs=8)
    with mb.in_part(f"{prefix}_rail"):
        xr = x + 0.18
        z0, z1 = z_valve + 0.05, min(top - 0.3, z_valve + 0.85)
        for zz in (z0, z1):
            mb.box([xr - 0.015, y_wall - 0.035, zz - 0.02], [xr + 0.015, y_wall, zz + 0.02], "handle", chamfer=0.003)
        mb.tube([xr, y_wall - 0.025, z0], [xr, y_wall - 0.025, z1], 0.01, None, "handle", segs=12)
        zh = z0 + 0.6 * (z1 - z0)
        mb.tube([xr, y_wall - 0.035, zh - 0.12], [xr, y_wall - 0.06, zh + 0.08], 0.013, 0.017, "handle", segs=12)
        mb.cyl([xr, y_wall - 0.06, zh + 0.08], 0.035, 0.012, "handle", segs=18)
    with mb.in_part(f"{prefix}_head"):
        L = 0.32
        za = top - ar
        mb.box([x - 0.03, y_wall - 0.01, za - 0.03], [x + 0.03, y_wall, za + 0.011], "handle")
        mb.tube([x, y_wall - 0.01, za], [x, y_wall - L, za], ar, None, "handle", segs=12)
        if head == "rain":
            mb.cyl([x, y_wall - L - 0.06, za - ar - 0.012], 0.11, 0.012, "handle", segs=28)
            mb.cyl([x, y_wall - L, za - ar - 0.004], 0.015, 0.006, "handle", segs=10)
        else:
            mb.box([x - 0.11, y_wall - L - 0.17, za - ar - 0.01], [x + 0.11, y_wall - L + 0.05, za - ar], "handle",
                   chamfer=0.002)


def shower(mb: MeshBuilder, p, w, d, h, kind):
    tz = 0.04
    with mb.in_part("tray"):
        mb.box([-w / 2, -d / 2, 0], [w / 2, d / 2, tz], "top", chamfer=0.003)
    with mb.in_part("drain"):
        yd = d / 2 - 0.09 if kind != "bench" else -d / 2 + 0.09
        mb.box([-0.3 * w, yd - 0.02, tz], [0.3 * w, yd + 0.02, tz + 0.003], "metal")
    fx = 0.12 * w
    if kind == "walkin":
        gw = 0.76 * w
        g0, g1 = -d / 2 + 0.012, -d / 2 + 0.022
        with mb.in_part("glass0"):
            mb.box([-w / 2 + 0.02, g0, tz + 0.025], [-w / 2 + gw, g1, h - 0.02], "glass")
        with mb.in_part("profile"):
            mb.box([-w / 2, g0 - 0.008, tz], [-w / 2 + gw, g1 + 0.008, tz + 0.025], "metal")
            mb.box([-w / 2, g0 - 0.008, tz], [-w / 2 + 0.02, g1 + 0.008, h - 0.02], "metal")
        with mb.in_part("stabiliser"):
            xs = -w / 2 + gw - 0.06
            mb.box([xs - 0.02, g0 - 0.004, h - 0.02 - 0.03], [xs + 0.02, g1 + 0.004, h - 0.02], "metal")
            mb.tube([xs, g1 + 0.004, h - 0.011], [xs, d / 2, h - 0.011], 0.011, None, "metal", segs=12)
        fittings(mb, fx, d / 2, h, head="rain", arm_top=h - 0.03, prefix="fit")
        return
    if kind == "framed":
        pt = 0.025
        yg = -d / 2 + 0.008 + pt / 2
        xg = w / 2 - pt / 2
        zt = h
        door_x = -w / 2 + 0.5 * w
        zr = (tz, 0.55 * h, zt - pt)
        with mb.in_part("frame"):
            for xv in (-w / 2, door_x - pt / 2, w / 2 - pt):
                mb.box([xv, yg - pt / 2, tz], [xv + pt, yg + pt / 2, zt], "metal")
            for z in zr:
                mb.box([-w / 2 + pt, yg - pt / 2, z], [w / 2 - pt, yg + pt / 2, z + pt], "metal")
            for yv in (d / 2 - pt,):
                mb.box([xg - pt / 2, yv, tz], [xg + pt / 2, yv + pt, zt], "metal")
            for z in zr:
                mb.box([xg - pt / 2, yg + pt / 2, z], [xg + pt / 2, d / 2 - pt, z + pt], "metal")
        k = 0
        for (a, b) in ((-w / 2 + pt, door_x - pt / 2), (door_x + pt / 2, w / 2 - pt)):
            for j in range(2):
                za, zb = zr[j] + pt, zr[j + 1]
                with mb.in_part(f"glass{k}"):
                    mb.box([a, yg - 0.004, za], [b, yg + 0.004, zb], "glass")
                k += 1
        for j in range(2):
            za, zb = zr[j] + pt, zr[j + 1]
            with mb.in_part(f"glass{k}"):
                mb.box([xg - 0.004, yg + pt / 2, za], [xg + 0.004, d / 2 - pt, zb], "glass")
            k += 1
        with mb.in_part("door_handle"):
            hx = door_x - pt - 0.05
            y0 = -d / 2
            zh1 = min(1.05, zr[1] - 0.04)
            zh0 = zh1 - 0.4
            mb.tube([hx, y0 + 0.008, zh0], [hx, y0 + 0.008, zh1], 0.008, None, "handle", segs=10)
            for zz in (zh0 + 0.03, zh1 - 0.03):
                mb.tube([hx, y0 + 0.012, zz], [hx, yg - 0.004, zz], 0.006, None, "handle", segs=8)
        fittings(mb, fx - 0.1, d / 2, h, head="square", arm_top=h - 0.05, prefix="fit")
        return

    bd, bh = min(0.44, 0.48 * d), 0.48
    with mb.in_part("bench"):
        mb.box([-w / 2, d / 2 - bd, tz], [w / 2, d / 2, bh - 0.04], "top")
        mb.box([-w / 2, d / 2 - bd - 0.02, bh - 0.04], [w / 2, d / 2, bh], "top", chamfer=0.006)
    fittings(mb, fx, d / 2, h, z_valve=1.15, head="rain", prefix="fit")


def bathtub(mb: MeshBuilder, p, w, d, h, style):
    td = min(0.78, d - 0.05)
    yt0 = d / 2 - td
    cyt = (yt0 + d / 2) / 2
    th = 0.58
    if style == "built_in":
        with mb.in_part("tub_surround"):
            dt = 0.05
            ia, ib = w / 2 - 0.13, td / 2 - 0.12
            hole = (-ia - 0.012, ia + 0.012, cyt - ib - 0.012, cyt + ib + 0.012)
            G.counter(mb, -w / 2, w / 2, yt0, d / 2, th, dt, p.edge, nose=0.03, holes=[hole])
            mb.box([-w / 2, yt0, 0], [w / 2, yt0 + 0.05, th - dt], "top")
            mb.box([-w / 2, d / 2 - 0.05, 0], [w / 2, d / 2, th - dt], "top")
            mb.box([-w / 2, yt0 + 0.05, 0], [-w / 2 + 0.05, d / 2 - 0.05, th - dt], "top")
            mb.box([w / 2 - 0.05, yt0 + 0.05, 0], [w / 2, d / 2 - 0.05, th - dt], "top")
            mb.box([-w / 2 + 0.05, yt0 + 0.05, 0], [w / 2 - 0.05, d / 2 - 0.05, 0.03], "top")
        with mb.in_part("tub"):
            G.shell(mb, G.basin_rings(0.0, cyt, th, ia, ib, ib * 0.8, 0.42, rim=0.008, wall=0.012, lip=0.03, n=7,
                                      drain=0.02, shape=(0.97, 0.94, 0.85, 0.75, 0.75, 0.6)), "stone")
    else:
        wall = 0.02
        rim = th if style == "freestanding" else 0.62
        z_low = 0.06 if style == "freestanding" else 0.14
        roll = 0.012 if style == "clawfoot" else 0.0
        a = w / 2 - 0.05 - wall - roll
        b = td / 2 - 0.04 - wall - roll
        depth = rim - z_low - wall
        with mb.in_part("tub"):
            rings = G.basin_rings(0.0, cyt, rim, a, b, b * 0.97, depth, wall=wall, n=7, drain=0.022, below=False,
                                  shape=(0.98, 0.95, 0.9, 0.84, 0.85, 0.75))
            if style == "clawfoot":
                rings = [G.ring(0, cyt, rim - 0.05, a + wall + 0.004, b + wall + 0.004, b * 0.97 + wall + 0.004, 7),
                         G.ring(0, cyt, rim - 0.016, a + wall + roll, b + wall + roll, b * 0.97 + wall + roll, 7),
                         G.ring(0, cyt, rim, a + wall + 0.004, b + wall + 0.004, b * 0.97 + wall + 0.004, 7)] + rings[1:]
            G.shell(mb, rings, "stone")
        if style == "freestanding":
            with mb.in_part("tub_base"):
                br = [G.ring(0, cyt, z, a * f, b * g, b * g * 0.95, 7)
                      for (z, f, g) in ((0.0, 0.72, 0.5), (0.02, 0.7, 0.48), (z_low + 0.002, 0.66, 0.44))]
                mb.loft(br, "stone", closed=True, caps=True, smooth=True)
        else:
            for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
                fx, fy = sx * a * 0.6, cyt + sy * b * 0.4
                with mb.in_part(f"foot{k}"):
                    with mb.at(T(fx, fy, 0)):
                        prof = [(0, 0), (0.028, 0.0), (0.036, 0.012), (0.036, 0.03), (0.026, 0.048), (0.016, 0.06),
                                (0.02, 0.1), (0.03, z_low + 0.0035), (0, z_low + 0.0035)]
                        mb.lathe(prof, "leg", segs=16)
                        for ang in (0.4, 2.1, 3.8, 5.3):
                            c, s_ = math.cos(ang), math.sin(ang)
                            mb.tube([0.012 * c, 0.012 * s_, 0.07], [0.038 * c, 0.038 * s_, 0.016], 0.008, 0.006,
                                    "leg", segs=6)

    rr = 0.012
    zr = h - rr
    yr = -d / 2 + rr
    xr = w / 2 - rr
    rail_r = 0.008
    with mb.in_part("rail"):
        path = [[-w / 2 + 0.012, yr, zr], [xr - 0.08, yr, zr]]
        path += [[xr - 0.08 + 0.08 * math.sin(t), yr + 0.08 - 0.08 * math.cos(t), zr]
                 for t in np.linspace(0.2, math.pi / 2 - 0.2, 4)]
        path += [[xr, yr + 0.08, zr], [xr, d / 2 - 0.012, zr]]
        mb.sweep(np.array(path), circle(12, rail_r), "metal", caps=True, smooth=True)
        fl = [(0, 0), (rr, 0), (rr, 0.004), (rr * 0.8, 0.012), (0, 0.012)]
        with mb.at(T(-w / 2, yr, zr) @ Ry(math.pi / 2)):
            mb.lathe(fl, "metal", segs=16)
        with mb.at(T(xr, d / 2, zr) @ Rx(math.pi / 2)):
            mb.lathe(fl, "metal", segs=16)
    gw = 0.55 * w
    folds = 8
    ring_r, ring_t = rr, 0.0012
    zc = zr - (ring_r - 2 * ring_t - rail_r)
    zc_top = zc - ring_r
    x_c0 = -w / 2 + 0.015
    with mb.in_part("curtain_rings"):
        for k in range(0, 2 * folds + 1, 2):
            x = x_c0 + gw * k / (2 * folds)
            with mb.at(T(x, yr, zc) @ Ry(math.pi / 2)):
                prof = [(ring_r - ring_t + ring_t * math.cos(t), ring_t * math.sin(t)) for t in
                        np.linspace(0, 2 * math.pi, 7)[:-1]]
                mb.lathe(prof + [prof[0]], "metal", segs=12, smooth=True)
    with mb.in_part("curtain"):
        fd = 2 * (rr - 0.001)
        pl = cparts.fold_profile(gw, fd, folds=folds, kind="wave", n_per_fold=8, gather=1.0)
        pl = pl + np.array([x_c0 + gw / 2, yr])
        mb.sheet(pl, 0.62, zc_top, 0.0015, "fabric", smooth=True)
    fittings(mb, w / 2 - 0.3, d / 2, h, z_valve=0.85, head="rain", arm_top=h - 0.12, prefix="fit")


def toilet(mb: MeshBuilder, p, w, d, h, form):
    z_rim = min(0.42, 0.55 * h)
    back_d = 0.17 if form != "close_coupled" else 0.0
    yb = d / 2 - back_d
    pan_len = yb - (-d / 2)
    bb = pan_len / 2
    cy = -d / 2 + bb
    a_back, a_front = min(0.18, w / 2 - 0.01), min(0.15, w / 2 - 0.04)
    sq = 0.6
    z0 = 0.0 if form != "wall_hung" else max(0.12, z_rim - 0.26)
    fb = min(0.13, bb * 0.55)
    foot_y = min(cy + bb - fb - 0.03, fb - 0.03)
    trap_y = cy - 0.02 if form == "wall_hung" else foot_y
    with mb.in_part("toilet_pan"):
        rings = [G.egg_ring(0, cy, z_rim - 0.03, a_front, a_back, bb, square=sq),
                 G.egg_ring(0, cy + 0.002, z_rim, a_front - 0.006, a_back - 0.006, bb - 0.006, square=sq),
                 G.egg_ring(0, cy - 0.02, z_rim, a_front - 0.035, a_back - 0.045, bb - 0.065, square=0.2),
                 G.egg_ring(0, cy - 0.03, z_rim - 0.09, a_front - 0.06, a_back - 0.07, bb - 0.11, square=0.1),
                 G.egg_ring(0, cy - 0.04, z_rim - 0.2, 0.05, 0.06, 0.07),
                 G.egg_ring(0, trap_y, z0 + 0.05, 0.03, 0.03, 0.03),
                 G.egg_ring(0, trap_y, z0, 0.03, 0.03, 0.03)]
        if form == "wall_hung":
            rings += [G.egg_ring(0, cy + 0.02, z0, a_front * 0.55, a_back * 0.7, bb * 0.75, square=0.5),
                      G.egg_ring(0, cy + 0.01, z0 + 0.08, a_front * 0.9, a_back * 0.95, bb * 0.96, square=0.6)]
        else:
            rings += [G.egg_ring(0, foot_y, 0.0, 0.085, 0.1, fb, square=0.6),
                      G.egg_ring(0, foot_y, 0.02, 0.08, 0.095, fb - 0.004, square=0.6),
                      G.egg_ring(0, cy + 0.01, z_rim - 0.17, a_front * 0.7, a_back * 0.8, bb * 0.8, square=0.6)]
        G.shell(mb, rings, "stone")
    s_front = -d / 2 + 0.006
    s_back = (d / 2 - 0.17 - 0.006) if form == "close_coupled" else yb - 0.012
    scy, sb = (s_front + s_back) / 2, (s_back - s_front) / 2
    with mb.in_part("toilet_seat"):
        st = 0.02
        sr = [G.egg_ring(0, scy, z_rim, a_front - 0.008, a_back - 0.008, sb, square=sq),
              G.egg_ring(0, scy, z_rim + st, a_front - 0.008, a_back - 0.008, sb, square=sq),
              G.egg_ring(0, scy + 0.004, z_rim + st + 0.022, a_front - 0.02, a_back - 0.02, sb - 0.018, square=sq),
              G.egg_ring(0, scy + 0.006, z_rim + st + 0.03, a_front - 0.045, a_back - 0.045, sb - 0.048, square=sq)]
        mb.loft(sr, "stone", closed=True, caps=True, smooth=True)
        for sx in (-1, 1):
            mb.cyl([sx * 0.07, s_back - 0.02, z_rim], 0.014, st + 0.012, "handle", segs=12)
    if form == "close_coupled":
        tw, td_ = min(0.38, w - 0.01), 0.17
        with mb.in_part("toilet_tank"):
            mb.rbox([0, d / 2 - td_ / 2, (z_rim - 0.02 + h - 0.025) / 2], [tw - 0.02, td_, h - 0.025 - z_rim + 0.02],
                    "stone", r=0.02, seg=3)
            mb.rbox([0, d / 2 - td_ / 2, h - 0.0125], [w, td_, 0.025], "stone", r=0.008, seg=2)
            mb.cyl([0, d / 2 - td_ / 2, h - 0.004], 0.022, 0.004, "handle", segs=18)
    else:
        with mb.in_part("toilet_duct"):
            mb.box([-w / 2, yb, 0], [w / 2, d / 2, h], "frame", chamfer=0.004)
            pz = h - 0.2
            mb.rbox([0, yb - 0.003, pz], [0.24, 0.006, 0.16], "handle", r=0.003, seg=1)
            for sx in (-1, 1):
                mb.rbox([sx * 0.055, yb - 0.007, pz], [0.1, 0.004, 0.12], "handle", r=0.002, seg=1)
