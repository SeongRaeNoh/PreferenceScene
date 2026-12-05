from __future__ import annotations

import math

import numpy as np

from ..core.mesh import MeshBuilder, Rx, Rz, T, circle
from ..storage import casework as cw
from . import geo as G
from .geo import CT, FRONT_T, GAP_T, REVEAL, FrontOpt

OVER = 0.03
APRON = 0.06
BASE_H = {"toe_kick": 0.10, "flush": 0.10, "legs": 0.12}
TOP_T = {"std": 0.04, "thick": 0.06}
FAUCET = 0.1825
HOB_H = 0.01
SINK_W, SINK_D, SINK_DEPTH = 0.56, 0.40, 0.18


def counter_top_z(h, sink, hob, thick):
    extra = 0.02 if thick else 0.0
    if sink:
        return h - FAUCET + extra
    if hob:
        return h - HOB_H
    return h


def _sink_and_hob(mb, p, sx, hx, yc, y_back, z_top, h, tap_kind, tap_role="handle", orn="simple", mirror_y=False):
    holes = []
    if sx is not None:
        yb_rim = y_back - 0.095
        yf_rim = max(yc + 0.012, yb_rim - SINK_D - 0.06)
        hb = (yb_rim - yf_rim) / 2 - 0.03
        cy = (yb_rim + yf_rim) / 2
        ha = SINK_W / 2 - 0.03
        with mb.in_part("sink"):
            G.shell(mb, G.basin_rings(sx, cy, z_top, ha, hb, 0.03, min(SINK_DEPTH, z_top - 0.3), rim=0.002,
                                      wall=0.006, lip=0.03, n=4, drain=0.03,
                                      shape=(0.995, 0.99, 0.985, 0.98, 0.95, 0.94)), "metal")
        holes.append((sx - ha - 0.006, sx + ha + 0.006, cy - hb - 0.006, cy + hb + 0.006))
        ty = y_back - 0.05
        G.tap(mb, tap_kind, sx, ty, z_top, h - z_top, reach=ty - cy, role=tap_role, part="tap", ornament=orn)
    if hx is not None:
        hd = min(0.52, y_back - yc - 0.04)
        cy = (y_back + yc) / 2
        hw = 0.6
        ht = h - z_top if sx is None else min(HOB_H, h - z_top)
        with mb.in_part("hob"):
            mb.box([hx - hw / 2, cy - hd / 2, z_top], [hx + hw / 2, cy + hd / 2, z_top + ht * 0.6], "glass",
                   chamfer=0.002)
            for dx in (-0.14, 0.14):
                for dy in (-hd * 0.24, hd * 0.24):
                    rr = 0.075 if dy < 0 else 0.06
                    prof = [(rr - 0.006, z_top + ht * 0.6), (rr, z_top + ht * 0.6), (rr, z_top + ht),
                            (rr - 0.006, z_top + ht)]
                    with mb.at(T(hx + dx, cy + dy, 0)):
                        mb.lathe(prof + [prof[0]], "metal", segs=24, smooth=False)
    return holes


def run(mb: MeshBuilder, p, w, d, h, sx=None, hx=None):
    thick = p.counter == "thick"
    tt = TOP_T[p.counter]
    z_top = counter_top_z(h, sx is not None, hx is not None, thick)
    base_h = BASE_H[p.base]
    o = FrontOpt(p.door_style, p.handles, p.ornament, p.edge)
    x0, x1 = -w / 2 + 0.01, w / 2 - 0.01
    y_face = -d / 2 + OVER
    yc = y_face + FRONT_T + GAP_T
    specials = []
    if sx is not None:
        specials.append(("sink", sx, 0.8))
    if hx is not None:
        specials.append(("hob", hx, 0.8))
    units = G.plan_units(x0, x1, specials)
    no_rail = [(sx - SINK_W / 2 - 0.01, sx + SINK_W / 2 + 0.01)] if sx is not None else []
    G.cabinets(mb, o, units, x0=x0, x1=x1, y_face=y_face, y_back=d / 2, z_under=z_top - tt - APRON, base=p.base,
               base_h=base_h, prefix="run", no_rail=no_rail)
    holes = _sink_and_hob(mb, p, sx, hx, yc, d / 2, z_top, h, p.tap, orn=p.ornament)
    with mb.in_part("counter"):

        G.counter(mb, -w / 2, w / 2, -d / 2, d / 2, z_top, tt, p.edge, nose=yc + d / 2, apron=APRON, holes=holes)


def island(mb: MeshBuilder, p, w, d, h, sx=None, hx=None):
    thick = p.counter == "thick"
    tt = TOP_T[p.counter]
    z_top = counter_top_z(h, sx is not None, hx is not None, thick)
    base_h = BASE_H[p.base]
    o = FrontOpt(p.door_style, p.handles, p.ornament, p.edge)
    x0, x1 = -w / 2 + 0.01, w / 2 - 0.01
    case_d = min(0.6, d - 2 * OVER - FRONT_T - 0.05)
    y_face_w = d / 2 - OVER
    y_case_back = y_face_w - case_d
    y_panel = y_case_back - FRONT_T
    z_under = z_top - tt - APRON
    specials = []
    if sx is not None:
        specials.append(("sink", sx, 0.8))
    if hx is not None:
        specials.append(("hob", hx, 0.8))
    units = G.plan_units(x0, x1, specials)
    munits = [G.Unit(u.kind, -u.x1, -u.x0) for u in reversed(units)]
    no_rail = [(-sx - SINK_W / 2 - 0.01, -sx + SINK_W / 2 + 0.01)] if sx is not None else []
    with mb.at(Rz(math.pi)):
        G.cabinets(mb, o, munits, x0=-x1, x1=-x0, y_face=-y_face_w, y_back=-y_case_back, z_under=z_under,
                   base=p.base, base_h=base_h, prefix="run", no_rail=no_rail, back_panel_t=CT, back_kick=True)

    pan = G.plan_units(x0, x1, [], target=0.6)
    with mb.in_part("island_panels"):
        po = FrontOpt(p.door_style, "none", p.ornament, p.edge)
        for u in pan:
            G.draw_front(mb, po, u.x0 + REVEAL / 2, u.x1 - REVEAL / 2, base_h + REVEAL / 2, z_under - REVEAL / 2,
                         y_panel, y_case_back, kind="door", handle=False)
    yc_w = y_face_w - FRONT_T - GAP_T
    holes = []
    if sx is not None or hx is not None:

        with mb.at(Rz(math.pi)):
            holes_m = _sink_and_hob(mb, p, -sx if sx is not None else None, -hx if hx is not None else None,
                                    -yc_w, -y_case_back, z_top, h, p.tap, orn=p.ornament)
        holes = [(-b, -a, -d_, -c) for (a, b, c, d_) in holes_m]
    with mb.in_part("counter"):
        G.counter(mb, -w / 2, w / 2, -d / 2, d / 2, z_top, tt, p.edge, nose=0.03, apron=APRON,
                  back_nose=d / 2 - yc_w, back_apron=APRON, holes=holes)
    over = y_panel - (-d / 2)
    if p.ornament in ("detailed", "ornate") and over > 0.12:

        cd = min(0.2, over - 0.03)
        chh = min(0.22, z_under - base_h - 0.05)
        for k, xc in enumerate((x0 + 0.06, x1 - 0.06)):
            with mb.in_part(f"corbel{k}"):
                curve = [(y_panel, z_top - tt - chh), (y_panel, z_top - tt), (y_panel - cd, z_top - tt)]
                curve += [(y_panel - cd + cd * (1 - math.cos(t)), z_top - tt - chh * math.sin(t) * 0.8)
                          for t in np.linspace(0.15, math.pi / 2, 6)]
                cw.prism_yz(mb, curve, xc - 0.025, xc + 0.025, "frame")


def bar(mb: MeshBuilder, p, w, d, h):
    tt = 0.04
    z_top = h
    et = 0.04
    with mb.in_part("bar_body"):
        for sx in (-1, 1):
            xa = -w / 2 + 0.01 if sx < 0 else w / 2 - 0.01 - et
            mb.box([xa, -d / 2 + 0.03, 0], [xa + et, d / 2, z_top - tt], "frame", chamfer=0.002)
        mb.box([-w / 2 + 0.01 + et, d / 2 - 0.02, 0], [w / 2 - 0.01 - et, d / 2, z_top - tt], "frame")
    with mb.in_part("bar_panels"):
        po = FrontOpt(p.door_style, "none", p.ornament, p.edge)
        xa, xb = -w / 2 + 0.01 + et, w / 2 - 0.01 - et
        n = max(1, int(round((xb - xa) / 0.45)))
        for j in range(n):
            a = xa + (xb - xa) * j / n
            b = xa + (xb - xa) * (j + 1) / n
            G.draw_front(mb, po, a + REVEAL / 2, b - REVEAL / 2, 0.12, z_top - tt - 0.03, d / 2 - 0.02 - FRONT_T,
                         d / 2 - 0.02, kind="door", handle=False)
        mb.box([xa, d / 2 - 0.02 - 0.012, 0.0], [xb, d / 2 - 0.02, 0.12 - 0.002], "gap")
    with mb.in_part("foot_rail"):
        zr = 0.24
        yr = -d / 2 + 0.07
        mb.tube([-w / 2 + 0.01 + et, yr, zr], [w / 2 - 0.01 - et, yr, zr], 0.014, None, "handle", segs=14)
    with mb.in_part("counter"):
        G.counter(mb, -w / 2, w / 2, -d / 2, d / 2, z_top, tt, p.edge, nose=0.03, apron=0.03)


def _plate_upright(mb, x, y, z, r, slot):
    prof = [(0, -0.005), (r * 0.62, -0.005), (r * 0.66, -0.002), (r, 0.004), (r, 0.007), (r * 0.62, 0.002),
            (0, 0.002)]
    with mb.at(T(x, y, z + r) @ Rx(math.pi / 2)):
        G.revolve_uv(mb, prof, "stone" if slot is None else "pattern", slot, segs=20)


def _plate_flat(mb, x, y, z, r, slot):
    prof = [(0, z), (r * 0.6, z), (r * 0.64, z + 0.004), (r, z + 0.012), (r - 0.004, z + 0.014),
            (r * 0.6, z + 0.007), (0, z + 0.007)]
    with mb.at(T(x, y, 0)):
        G.revolve_uv(mb, prof, "stone" if slot is None else "pattern", slot, segs=20)
    return z + 0.012


def _bowl(mb, x, y, z, r, hgt, slot):
    prof = [(0, z), (r * 0.45, z), (r * 0.8, z + 0.3 * hgt), (r, z + hgt), (r - 0.005, z + hgt),
            (r * 0.76, z + 0.35 * hgt), (r * 0.4, z + 0.12 * hgt), (0, z + 0.12 * hgt)]
    with mb.at(T(x, y, 0)):
        G.revolve_uv(mb, prof, "stone" if slot is None else "pattern", slot, segs=18)


def _cup(mb, x, y, z, slot):
    r, hgt = 0.036, 0.09
    prof = [(0, z), (r * 0.8, z), (r, z + 0.012), (r, z + hgt), (r - 0.004, z + hgt), (r - 0.004, z + 0.01),
            (0, z + 0.01)]
    with mb.at(T(x, y, 0)):
        G.revolve_uv(mb, prof, "stone" if slot is None else "pattern", slot, segs=16)


def _jar(mb, x, y, z, hgt, lid_role="top"):
    r = 0.045
    prof = [(0, z), (r, z), (r, z + hgt - 0.03), (r * 0.82, z + hgt - 0.018), (0, z + hgt - 0.018)]
    with mb.at(T(x, y, 0)):
        mb.lathe(prof, "glass", segs=16)
        mb.lathe([(0, z + hgt - 0.018), (r * 0.9, z + hgt - 0.018), (r * 0.9, z + hgt), (0, z + hgt)], lid_role,
                 segs=16)


def open_items(mb, x0, x1, y_back, z, top, start, prefix):
    x = x0 + 0.02
    k = start
    j = 0
    widths = (0.3, 0.22, 0.25, 0.26)
    first = True
    while first or x + widths[k % 4] <= x1 - 0.02:
        first = False
        kk = k % 4
        with mb.in_part(f"{prefix}{j}"):
            if kk == 0:
                r = min(0.11, (top - z) / 2)
                for i in range(3):
                    _plate_upright(mb, x + 0.11 + 0.05 * i, y_back - 0.03 - 0.022 * i, z, r,
                                   None if i != 1 else 0)
            elif kk == 1:
                zz = z
                for i in range(3):
                    _bowl(mb, x + 0.1, y_back - 0.13, zz, 0.08 - 0.008 * i, 0.06, 1 if i == 1 else None)
                    zz += 0.06 * 0.12 + 0.0
            elif kk == 2:
                for i in range(2):
                    _jar(mb, x + 0.06 + 0.11 * i, y_back - 0.12, z, 0.18 - 0.03 * i)
            else:
                zz = z
                for i in range(6):
                    zz = _plate_flat(mb, x + 0.12, y_back - 0.13, zz, 0.11, None if i % 3 else 0)
        x += widths[kk]
        k += 1
        j += 1


def upper(mb: MeshBuilder, p, w, d, h, kind):
    if kind == "open":
        st = 0.035
        z1 = 0.08
        z2 = h - 0.22 - st
        for k, zs in enumerate((z1, z2)):
            with mb.in_part(f"shelf{k}"):
                G.counter(mb, -w / 2, w / 2, -d / 2, d / 2, zs + st, st, p.edge, nose=0.03)
            with mb.in_part(f"brackets{k}"):
                for sx in (-w / 2 + 0.12, w / 2 - 0.12):
                    mb.box([sx - 0.012, d / 2 - 0.006, zs - 0.08], [sx + 0.012, d / 2, zs], "metal")
                    mb.box([sx - 0.012, -d / 2 + 0.05, zs - 0.006], [sx + 0.012, d / 2 - 0.006, zs], "metal")

                    cw.prism_yz(mb, [(d / 2 - 0.006, zs - 0.08), (d / 2 - 0.006, zs - 0.006),
                                     (-d / 2 + 0.1, zs - 0.006)], sx - 0.003, sx + 0.003, "metal")
        open_items(mb, -w / 2 + 0.1, w / 2 - 0.1, d / 2, z1 + st, z2, 3, "dish_a")
        open_items(mb, -w / 2 + 0.1, w / 2 - 0.1, d / 2, z2 + st, h, 0, "dish_b")
        return
    orn = p.ornament
    ch = cw.crown_height(orn) if orn in ("detailed", "ornate") else 0.0
    ov = cw.crown_over(orn) if ch > 0 else 0.0
    hp = G.HANDLE_PROJ[p.handles]
    yf = -d / 2 + max(hp, ov)
    yc = yf + FRONT_T + GAP_T
    wc = w - 2 * ov
    X0, X1 = -wc / 2, wc / 2
    zt = h - ch
    with mb.in_part("upper_body"):
        mb.box([X0, yc, 0], [X0 + CT, d / 2, zt], "frame")
        mb.box([X1 - CT, yc, 0], [X1, d / 2, zt], "frame")
        mb.box([X0 + CT, yc, 0], [X1 - CT, d / 2, CT], "frame")
        mb.box([X0 + CT, yc, zt - CT], [X1 - CT, d / 2, zt], "frame")
        mb.box([X0 + CT, d / 2 - 0.008, CT], [X1 - CT, d / 2, zt - CT], "frame" if kind == "closed" else "top")
    cells = cw.layout_cells("doors", wc, 0.0, zt, door="glass" if kind == "glass" else "door")
    xs = sorted({round(c.x1, 5) for c in cells if c.x1 < X1 - 1e-6})
    if kind == "glass":
        zsh = zt * 0.5
        with mb.in_part("upper_body"):
            mb.box([X0 + CT, yc + 0.004, zsh - 0.009], [X1 - CT, d / 2 - 0.008, zsh + 0.009], "top")
            for x in xs:
                mb.box([x - CT / 2, yc, CT], [x + CT / 2, d / 2 - 0.008, zsh - 0.009], "frame")
                mb.box([x - CT / 2, yc, zsh + 0.009], [x + CT / 2, d / 2 - 0.008, zt - CT], "frame")

        j = 0
        for zl in (CT, zsh + 0.009):
            room_h = (zsh - 0.009 - CT) if zl == CT else (zt - CT - zl)
            r = min(0.1, (room_h - 0.03) / 2)
            for c in cells:
                a, b = c.x0 + CT, c.x1 - CT
                if b - a < 2 * r + 0.02:
                    continue
                with mb.in_part(f"dish{j}"):
                    n = min(4, max(1, int((b - a - 2 * r - 0.02) / 0.05) + 1))
                    for i in range(n):
                        xx = a + 0.01 + r + (b - a - 2 * r - 0.02) * (i / (n - 1) if n > 1 else 0.5)
                        _plate_upright(mb, xx, d / 2 - 0.008 - 0.012 - 0.016 * i, zl, r, (None, 0, None, 1)[i % 4])
                    _cup(mb, a + 0.05, yc + 0.06, zl, None)
                    if b - a > 0.3:
                        _cup(mb, b - 0.05, yc + 0.06, zl, 1)
                j += 1
    else:
        for x in xs:
            with mb.in_part("upper_body"):
                mb.box([x - CT / 2, yc, CT], [x + CT / 2, d / 2 - 0.008, zt - CT], "frame")
    o = FrontOpt(p.door_style, p.handles, orn, p.edge)
    with mb.in_part("upper_gap"):
        for c in cells:
            mb.box([c.x0 + 0.0005, yc - GAP_T, c.zb + 0.0005], [c.x1 - 0.0005, yc, c.zt - 0.0005], "gap")
    for i, c in enumerate(cells):
        with mb.in_part(f"upper_front{i}"):
            G.draw_front(mb, o, c.x0 + REVEAL / 2, c.x1 - REVEAL / 2, c.zb + REVEAL / 2, c.zt - REVEAL / 2, yf,
                         yc - GAP_T, kind=c.kind, side=c.side, handle_z=c.zb + 0.1, pull_top=False)
    if ch > 0:
        cw.crown(mb, w, d, zt, orn, role="frame", prefix="upper")


def hood(mb: MeshBuilder, p, w, d, h):
    if p.hood == "chimney":
        fw, fd = min(0.3, 0.45 * w), min(0.25, 0.55 * d)
        zs, zc = 0.05, min(0.26, 0.4 * h)
        with mb.in_part("hood_canopy"):
            mb.box([-w / 2, -d / 2, 0.012], [w / 2, d / 2, zs], "metal", chamfer=0.002)
            mb.box([-w / 2 + 0.02, -d / 2 + 0.02, 0.0], [w / 2 - 0.02, d / 2 - 0.0, 0.012], "gap")
            r0 = np.array([[-w / 2, -d / 2, zs], [w / 2, -d / 2, zs], [w / 2, d / 2, zs], [-w / 2, d / 2, zs]])
            r1 = np.array([[-fw / 2, d / 2 - fd, zc], [fw / 2, d / 2 - fd, zc], [fw / 2, d / 2, zc],
                           [-fw / 2, d / 2, zc]])
            mb.loft([r0, r1], "metal", closed=True, caps=True, smooth=False)
        with mb.in_part("hood_flue"):
            mb.box([-fw / 2, d / 2 - fd, zc], [fw / 2, d / 2, h], "metal")
            mb.box([-fw / 2 - 0.002, d / 2 - fd - 0.002, h - 0.05], [fw / 2 + 0.002, d / 2, h - 0.048], "gap")
        return
    if p.hood == "plaster":
        lh = 0.07
        with mb.in_part("hood_ledge"):
            G.counter(mb, -w / 2, w / 2, -d / 2, d / 2, lh, lh - 0.012, p.edge, nose=0.03)
            mb.box([-w / 2 + 0.02, -d / 2 + 0.03, 0.0], [w / 2 - 0.02, d / 2, 0.012], "gap")
        with mb.in_part("hood_breast"):


            top_d = min(0.26, 0.5 * d)
            yf = -d / 2 + 0.035
            zv = min(lh + 0.16, lh + 0.3 * (h - lh))
            zs = lh + 0.62 * (h - lh)
            prof = [(yf, lh), (d / 2, lh), (d / 2, h), (d / 2 - top_d, h), (d / 2 - top_d, zs), (yf, zv)]
            cw.prism_yz(mb, prof, -w / 2 + 0.01, w / 2 - 0.01, "frame")
        return

    vis = 0.03
    hp = G.HANDLE_PROJ[p.handles]
    yf = -d / 2 + max(hp, vis)
    yc = yf + FRONT_T + GAP_T
    zb = 0.05
    with mb.in_part("hood_visor"):
        mb.box([-w / 2 + 0.01, -d / 2, 0.0], [w / 2 - 0.01, d / 2, zb], "metal", chamfer=0.003)
        mb.box([-w / 2 + 0.04, -d / 2 + 0.03, -0.0], [w / 2 - 0.04, d / 2 - 0.03, 0.004], "gap")
    with mb.in_part("hood_body"):
        mb.box([-w / 2, yc, zb], [-w / 2 + CT, d / 2, h], "frame")
        mb.box([w / 2 - CT, yc, zb], [w / 2, d / 2, h], "frame")
        mb.box([-w / 2 + CT, yc, h - CT], [w / 2 - CT, d / 2, h], "frame")
        mb.box([-w / 2 + CT, d / 2 - 0.008, zb], [w / 2 - CT, d / 2, h - CT], "frame")
    cells = cw.layout_cells("doors", w, zb, h)
    o = FrontOpt(p.door_style, p.handles, p.ornament, p.edge)
    with mb.in_part("hood_gap"):
        for c in cells:
            mb.box([c.x0 + 0.0005, yc - GAP_T, c.zb + 0.0005], [c.x1 - 0.0005, yc, c.zt - 0.0005], "gap")
    for i, c in enumerate(cells):
        with mb.in_part(f"hood_front{i}"):
            G.draw_front(mb, o, c.x0 + REVEAL / 2, c.x1 - REVEAL / 2, c.zb + REVEAL / 2, c.zt - REVEAL / 2, yf,
                         yc - GAP_T, kind="door", side=c.side, handle_z=c.zb + 0.09, pull_top=False)


def fridge(mb: MeshBuilder, p, w, d, h):
    hp = 0.045
    dt = 0.06
    yf = -d / 2 + hp
    yb = yf + dt
    zg = 0.08
    zd = 0.80
    with mb.in_part("fridge_body"):
        mb.rbox([0, (yb + 0.004 + d / 2) / 2, h / 2], [w, d / 2 - yb - 0.004, h], "metal", r=0.008, seg=2)
    with mb.in_part("fridge_gap"):
        mb.box([-w / 2 + 0.004, yb, zg], [w / 2 - 0.004, yb + 0.004, h - 0.004], "gap")
        mb.box([-w / 2 + 0.02, yf + 0.03, 0.0], [w / 2 - 0.02, yb + 0.004, zg - 0.002], "gap")
    rev = 0.004
    doors = [(-w / 2, -rev / 2, zd + rev / 2, h), (rev / 2, w / 2, zd + rev / 2, h), (-w / 2, w / 2, zg, zd - rev / 2)]
    for i, (a, b, z0, z1) in enumerate(doors):
        with mb.in_part(f"fridge_door{i}"):
            mb.rbox([(a + b) / 2, (yf + yb) / 2, (z0 + z1) / 2], [b - a, dt, z1 - z0], "metal", r=0.01, seg=2)
            if i < 2:
                hx = b - 0.05 if i == 0 else a + 0.05
                za, zb = zd + 0.35, min(h - 0.15, zd + 0.95)
                mb.tube([hx, yf - hp + 0.01, za], [hx, yf - hp + 0.01, zb], 0.01, None, "metal", segs=12)
                for zz in (za + 0.03, zb - 0.03):
                    mb.tube([hx, yf - hp + 0.01, zz], [hx, yf, zz], 0.007, None, "metal", segs=8)
            else:
                zz = zd - 0.08
                mb.tube([-0.25, yf - hp + 0.01, zz], [0.25, yf - hp + 0.01, zz], 0.01, None, "metal", segs=12)
                for xx in (-0.22, 0.22):
                    mb.tube([xx, yf - hp + 0.01, zz], [xx, yf, zz], 0.007, None, "metal", segs=8)
