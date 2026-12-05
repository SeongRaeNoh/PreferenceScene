from __future__ import annotations

import math

import numpy as np

from ..core import parts
from ..core.mesh import MeshBuilder, T, Rx, Rz, rounded_rect


EDGE_R = {"crisp": 0.012, "soft": 0.03, "rounded": 0.05}
CUSH_R = {"crisp": 0.022, "soft": 0.035, "rounded": 0.05}
CROWN = {"crisp": 0.008, "soft": 0.014, "rounded": 0.02}
PIPE = {"plain": 0.0, "simple": 0.0045, "detailed": 0.006, "ornate": 0.006}


SELF_WELT = 0.0035
SEAM_GAP = 0.016


def welt(p):
    return (PIPE[p.ornament], "piping") if PIPE[p.ornament] else (SELF_WELT, "uph")
ARM_W = {"square": 0.15, "rolled": 0.17, "sloped": 0.09, "wood_frame": 0.075, "none": 0.0}
ARM_H = {"square": 0.62, "rolled": 0.58, "sloped": 0.60, "wood_frame": 0.60, "none": 0.0}
BACK_T = {"tight": 0.24, "tufted": 0.24, "channel": 0.24}
LOOSE_FRAME, LOOSE_CUSH = 0.11, 0.17
BACK_FRAC = {"low": 0.55, "medium": 0.78, "high": 1.0}
SEAT_H = 0.44
SKIRT_TOP = 0.19
PLINTH_H = 0.07
FEET_H = 0.06
from ..core.pillows import TILT


def back_total(back_style):
    return LOOSE_FRAME + LOOSE_CUSH if back_style == "loose" else BACK_T[back_style]


from ..core.pillows import SINK, Surface, pillow_fit, pillow_mesh, put_pillow


def leg_spec(p):
    fs = p.frame_style
    if fs == "wood_tapered":
        kind = "tapered" if p.edge == "crisp" else "round_tapered"
        if p.ornament == "plain":
            kind = "square" if p.edge == "crisp" else "round"
        return kind, 0.05, "leg", 0.0
    if fs == "wood_splayed":
        return "round_tapered", 0.05, "leg", 0.13
    if fs == "wood_turned":
        return "turned", 0.065, "leg", 0.0
    if fs == "metal":
        return ("hairpin" if p.ornament in ("detailed", "ornate") else "square"), 0.03, "metal", 0.0
    return "round", 0.045, "leg", 0.0


def foot(mb, x, y, h, p, sx, sy, part, top_x=None, x_lim=None):
    if p.base == "legs":
        kind, t, role, splay = leg_spec(p)
        if splay > 0:
            off = splay * h * 0.7
            tx, ty = x - sx * off, y - sy * off
            if top_x is not None:
                tx = top_x
                x = top_x + sx * off
                if x_lim is not None:
                    x = max(-x_lim, min(x_lim, x))
            sphi = math.hypot(x - tx, y - ty) / math.sqrt((x - tx) ** 2 + (y - ty) ** 2 + h * h)
            rb, rt = t / 2 * 0.6, t / 2
            with mb.in_part(part):
                mb.tube([x, y, rb * sphi], [tx, ty, h - rt * sphi - 0.0002], rb, rt, role, segs=12)
            return
        parts.leg(mb, (top_x if top_x is not None else x, y), h, kind, t, role, part=part)
    elif p.base == "block_feet":
        if p.frame_style == "wood_turned":
            r = 0.042
            prof = [(0, 0), (r * 0.55, 0), (r * 0.9, h * 0.22), (r, h * 0.5), (r * 0.85, h * 0.78), (r * 0.6, h * 0.92),
                    (r * 0.62, h), (0, h)]
            with mb.in_part(part), mb.at(T(x, y, 0)):
                mb.lathe(prof, "leg", segs=14)
        else:
            role = "metal" if p.frame_style == "metal" else "leg"
            t = 0.05 if p.frame_style == "metal" else 0.07
            parts.leg(mb, (x, y), h, "block", t, role, part=part)
    else:
        parts.leg(mb, (x, y), h, "square", 0.04, "leg", part=part)


def arm(mb, p, xo, side, aw, D, z_b, ah, deck_top, er, part):
    st = p.arm_style
    xi = xo - side * aw
    x0, x1 = min(xo, xi), max(xo, xi)
    xc = (x0 + x1) / 2
    body = "cane" if p.frame_style == "rattan" else "uph"
    with mb.in_part(part):
        if st == "square":
            r = min(er * 1.4, aw / 2.2, (ah - z_b) / 3)
            mb.rbox([xc, 0, (z_b + ah) / 2], [aw, D, ah - z_b], body, r=r)
        elif st == "rolled":


            rr = aw / 2 - 0.002
            xr = xo - side * rr
            px0, px1 = (min(xi, xo - side * 0.045), max(xi, xo - side * 0.045))
            mb.rbox([(px0 + px1) / 2, 0.01, (z_b + ah - rr) / 2], [px1 - px0, D - 0.02, ah - rr - z_b], body,
                    r=min(er, 0.03))
            mb.tube([xr, -D / 2 + 0.012, ah - rr], [xr, D / 2, ah - rr], rr, None, body, segs=20)
            prole = "piping" if PIPE[p.ornament] else body
            mb.tube([xr, -D / 2 + 0.004, ah - rr], [xr, -D / 2 + 0.012, ah - rr], rr * 0.93, None, body, segs=20)
            with mb.at(T(xr, -D / 2, ah - rr) @ Rx(-math.pi / 2)):
                mb.lathe([(rr * 0.74, 0.0), (rr * 0.97, 0.0), (rr * 0.97, 0.008), (rr * 0.74, 0.008),
                          (rr * 0.74, 0.0)], prole,
                         segs=20)
            if p.ornament == "ornate":
                with mb.at(T(xr, -D / 2, ah - rr) @ Rx(math.pi / 2)):
                    mb.lathe([(0, 0), (0.016, 0), (0.014, -0.004), (0, -0.006)], "piping", segs=10)
        elif st == "sloped":
            h0, h1 = ah - 0.16, ah
            r = min(er, aw / 2.5)
            rings = []
            for yy, top in ((-D / 2, h0), (-D / 2 + 0.15, h0 + 0.65 * (h1 - h0)), (D / 2, h1)):
                o = rounded_rect(aw, top - z_b, r, n=3)
                rings.append(np.c_[xc + o[:, 0], np.full(len(o), yy), (z_b + top) / 2 + o[:, 1]][::-1])
            mb.loft(rings, body, closed=True, caps=True, smooth=True)
        elif st == "wood_frame":
            t, rt = 0.045, 0.036
            mb.rbox([xc, 0, ah - rt / 2], [aw, D, rt], "frame", r=min(er, 0.012))
            for yy in (-D / 2 + t / 2 + 0.01, D / 2 - t / 2 - 0.01):
                if p.frame_style == "wood_turned":
                    r = t / 2
                    hh = ah - rt - z_b
                    prof = [(0, 0), (r * 0.8, 0), (r * 0.9, 0.15 * hh), (r * 0.6, 0.3 * hh), (r * 0.85, 0.6 * hh),
                            (r * 0.6, 0.85 * hh), (r, hh), (0, hh)]
                    with mb.at(T(xc, yy, z_b)):
                        mb.lathe(prof, "frame", segs=12)
                else:
                    mb.box([xc - t / 2, yy - t / 2, z_b], [xc + t / 2, yy + t / 2, ah - rt], "frame",
                           chamfer=0.004 if p.edge != "crisp" else 0.0)
            ya, yb = -D / 2 + t + 0.01, D / 2 - t - 0.01
            if p.frame_style == "rattan":
                mb.box([x0 if side > 0 else x1 - 0.028, ya, z_b], [x0 + 0.028 if side > 0 else x1, yb, ah - rt],
                       "cane")
            else:
                mb.rbox([xc, (ya + yb) / 2, (z_b + deck_top + 0.1) / 2], [aw, yb - ya, deck_top + 0.1 - z_b],
                        "uph", r=min(er, 0.02))


def back_scale(p, D):
    return 1.0 if D >= 0.7 else min(1.0, 0.68 * D / back_total(p.back_style))


def back(mb, p, x0, x1, D, deck_top, top, er, prefix, tuft=None):
    body = "cane" if p.frame_style == "rattan" else "uph"
    bs = p.back_style
    kb = back_scale(p, D)
    if bs == "loose":
        fb = LOOSE_FRAME * kb
        with mb.in_part(f"{prefix}_back"):
            mb.rbox([(x0 + x1) / 2, D / 2 - fb / 2, (deck_top + top - 0.05) / 2], [x1 - x0, fb, top - 0.05 - deck_top],
                    body, r=min(max(er, 0.03), fb / 2.2))
        return D / 2 - fb
    fb = BACK_T[bs] * kb
    with mb.in_part(f"{prefix}_back"):
        if bs == "channel":
            ct = 0.08 * kb
            mb.rbox([(x0 + x1) / 2, D / 2 - (fb - ct) / 2, (deck_top + top) / 2], [x1 - x0, fb - ct, top - deck_top],
                    body, r=min(max(er, 0.03), (fb - ct) / 2.2))
            n = max(3, int(round((x1 - x0) / 0.14)))
            cw = (x1 - x0) / n
            for i in range(n):
                mb.rbox([x0 + (i + 0.5) * cw, D / 2 - fb + ct / 2, (deck_top + top - 0.01) / 2],
                        [cw - 0.012, ct, top - 0.01 - deck_top], "uph", r=min(0.04, cw / 2.2))
            return D / 2 - fb
        mb.rbox([(x0 + x1) / 2, D / 2 - fb / 2, (deck_top + top) / 2], [x1 - x0, fb, top - deck_top], body,
                r=min(max(er, 0.04), fb / 2.2))
        if bs == "tufted":
            rb = 0.016
            prof = [(0, 0), (rb, 0.0), (rb * 0.9, rb * 0.3), (rb * 0.5, rb * 0.5), (0, rb * 0.55)]
            z0, z1 = deck_top + 0.2, top - 0.07
            nz = 3 if z1 - z0 > 0.25 else 2
            x0, x1 = tuft or (x0, x1)
            nx = max(2, int(round((x1 - x0 - 0.1) / 0.17)))
            yf = D / 2 - fb
            pts = {}
            for k in range(nz):
                zz = z0 + (z1 - z0) * k / max(1, nz - 1)
                off = 0.5 if k % 2 else 0.0
                for i in range(nx + (0 if k % 2 else 1)):
                    xx = x0 + 0.05 + (x1 - x0 - 0.1) * (i + off) / nx
                    pts[(k, i)] = (xx, zz)
                    with mb.at(T(xx, yf, zz) @ Rx(math.pi / 2)):
                        mb.lathe(prof, "piping", segs=10)
            wr = 0.0035
            for (k, i), (xa, za) in pts.items():
                for j in ((i - 1, i) if k % 2 == 0 else (i, i + 1)):
                    if (k + 1, j) in pts:
                        xb, zb = pts[(k + 1, j)]
                        mb.tube([xa, yf - wr + 0.001, za], [xb, yf - wr + 0.001, zb], wr, None, "piping", segs=6)
            return D / 2 - fb - rb * 0.55
    return D / 2 - fb


def seat_run(mb, p, L, D, top, sh, ct, z_b, n, *, arms=(True, True), has_back=True, ins=(0.0, 0.0),
             ext=(0.0, 0.0), pillows=0, legs_at=("l", "r"), prefix="r0", skirt_faces=None, joint=(False, False),
             deck_t=None, surf=None):
    er = EDGE_R[p.edge]
    deck_top = sh - ct
    aw = ARM_W[p.arm_style] * min(1.0, L / 1.2) if p.arm_style != "none" else 0.0
    awl, awr = (aw if arms[0] else 0.0), (aw if arms[1] else 0.0)
    ah = max(sh + 0.08, min(ARM_H.get(p.arm_style, 0.6), top - 0.05))
    xl, xr = -L / 2 + awl, L / 2 - awr
    body = "cane" if p.frame_style == "rattan" else "uph"

    with mb.in_part(f"{prefix}_deck"):
        mb.rbox([(xl + xr) / 2, 0, (z_b + deck_top) / 2], [xr - xl, D, deck_top - z_b], body,
                r=min(er, 0.025, (deck_top - z_b) / 3))
    for k, (on, side) in enumerate(((arms[0], -1), (arms[1], 1))):
        if on and aw > 0:
            arm(mb, p, side * L / 2, side, aw, D, z_b, ah, deck_top, er, f"{prefix}_arm{'LR'[k]}")

    yb = D / 2
    if has_back:
        bx0, bx1 = xl - ext[0], xr + ext[1]
        yb = back(mb, p, bx0, bx1, D, deck_top, top, er, prefix, tuft=(xl + ins[0], xr - ins[1]))
        if p.back_style == "loose":
            cx0, cx1 = xl + ins[0] - ext[0], xr - ins[1] + ext[1]
            nb = max(1, n)
            cw = (cx1 - cx0) / nb
            lc = LOOSE_CUSH * back_scale(p, D)
            for i in range(nb):
                wr_, wrole = welt(p)
                parts.cushion(mb, [cx0 + (i + 0.5) * cw, yb - lc / 2, (deck_top + top) / 2],
                              [cw - (SEAM_GAP if nb > 1 else 0.006), lc, top - deck_top], "uph",
                              r=min(0.07, CUSH_R[p.edge] * 1.6, lc / 2.2), piping=wr_, piping_role=wrole,
                              part=f"{prefix}_bc{i}")
            yb = yb - lc

    sx0, sx1 = xl + ins[0], xr - ins[1]
    cw = (sx1 - sx0) / n
    surf = surf if surf is not None else Surface()
    pr, wrole = welt(p)
    cr, crown = CUSH_R[p.edge], CROWN[p.edge]
    for i in range(n):
        cx, sxw = sx0 + (i + 0.5) * cw, cw - (SEAM_GAP if n > 1 else 0.0)
        c = [cx, (-D / 2 + yb) / 2, deck_top + ct / 2]
        s = [sxw, yb + D / 2, ct]
        parts.cushion(mb, c, s, "uph", r=cr, crown=crown, piping=pr, piping_role=wrole, part=f"{prefix}_seat{i}")
        surf.add(cx, c[1], sxw - 2 * pr, s[1] - 2 * pr, deck_top + ct, crown, min(cr, 0.49 * (ct - crown)))
        if pr:
            surf.add(cx, c[1], sxw, s[1], deck_top + ct - crown - cr + pr, 0.0, 0.0)

    if pillows and has_back:
        span = sx1 - sx0
        rise = top - sh
        if pillows == 1:
            xs, pw = [0.5 * (sx0 + sx1)], min(0.46, span * 0.7)
        else:
            k = pillows if pillows <= 4 else 4
            pw = min(0.48, span / k - 0.03 if k > 2 else 0.46)
            if k == 2:
                xs = [sx0 + 0.04 + pw / 2, sx1 - 0.04 - pw / 2]
                if span < 2 * pw + 0.1:
                    pw = (span - 0.1) / 2
                    xs = [sx0 + 0.04 + pw / 2, sx1 - 0.04 - pw / 2]
                    if pw < 0.3:
                        xs, pw = [0.5 * (sx0 + sx1)], min(0.46, span * 0.7)
            else:
                xs = list(np.linspace(sx0 + 0.03 + pw / 2, sx1 - 0.03 - pw / 2, k))
        ph, pt = pillow_fit(pw, rise - 0.02)
        if ph < 0.12:
            xs = []
        fronts = [yb]
        y_min = -D / 2 + 0.03
        for i, x in enumerate(xs):
            fronts.append(put_pillow(mb, x, pw, ph, pt, yb - 0.0005, surf, "pillow", f"{prefix}_pillow{i}",
                                     y_min=y_min))
        ys = min(fronts) - 0.003
        if pillows > 4 and xs and ys - y_min > 0.12:
            pw2 = pw * 0.72
            for j, x in enumerate([0.5 * (xs[q] + xs[q + 1]) for q in range(len(xs) - 1)]):
                put_pillow(mb, x, pw2, min(pw2, ph * 0.8), pt * 0.9, ys, surf, "pillow", f"{prefix}_pillowf{j}",
                           tilt=TILT * 1.5, y_min=y_min)

    inset = max(0.045, min(er, 0.025) + 0.02)
    if p.base == "plinth":
        rp = 0.04
        lo = [-L / 2 + (0 if joint[0] else rp), -D / 2 + rp, 0.0]
        hi = [L / 2 - (0 if joint[1] else rp), D / 2 - rp, z_b]
        if joint[0] == "ext":
            lo[0] = -L / 2 - rp
        if joint[1] == "ext":
            hi[0] = L / 2 + rp
        role = "metal" if p.frame_style == "metal" else "leg"
        with mb.in_part(f"{prefix}_plinth"):
            mb.box(lo, hi, role, chamfer=0.003 if p.edge != "crisp" else 0.0)
    else:
        kind, t, _, _ = leg_spec(p) if p.base == "legs" else ("block", 0.07, "leg", 0.0)
        t = max(t, 0.05 if p.base != "legs" else t)
        ins_ = 0.12 if p.base == "skirt" else inset
        xs = []
        if "l" in legs_at:
            xs.append((-L / 2 + ins_ + t / 2, -1))
        if "r" in legs_at:
            xs.append((L / 2 - ins_ - t / 2, 1))
        if L > 1.8 and "m" in legs_at:
            xs.append((0.0, 0))
        thin = p.base == "legs" and p.arm_style in ("sloped", "wood_frame")
        deck_r = min(er, 0.025, (deck_top - z_b) / 3)
        for i, (x, sx) in enumerate(xs):
            top_x = None
            if thin and sx and arms[0 if sx < 0 else 1] and aw > 0:
                top_x = sx * (L / 2 - aw - deck_r - t / 2 - 0.004)
            for j, sy in enumerate((-1, 1)):
                y = sy * (D / 2 - ins_ - t / 2)
                foot(mb, x, y, z_b, p, sx, sy, f"{prefix}_leg{i}{j}", top_x=top_x, x_lim=L / 2 - 0.02 - t * 0.3)
        if p.base == "skirt" and skirt_faces is not None:
            skirt(mb, L, D, z_b, skirt_faces, prefix, n)
    return {"yb": yb, "xl": xl, "xr": xr, "sx0": sx0, "sx1": sx1, "deck_top": deck_top, "surf": surf}


def skirt(mb, L, D, z_top, faces, prefix, n):
    st = 0.016
    front, left, right, bk = faces
    z0 = 0.012
    with mb.in_part(f"{prefix}_skirt"):
        if front is not None:
            fx0, fx1 = front
            k = max(1, n)
            w = (fx1 - fx0) / k
            for i in range(k):
                mb.box([fx0 + i * w + (0.002 if i else 0), -D / 2, z0], [fx0 + (i + 1) * w - (0.002 if i < k - 1 else 0),
                                                                         -D / 2 + st, z_top], "uph")
                if i:
                    mb.box([fx0 + i * w - 0.03, -D / 2 + st, z0], [fx0 + i * w + 0.03, -D / 2 + st + 0.004, z_top],
                           "uph")
            mb.tube([fx0 + 0.005, -D / 2 + 0.006, z_top - 0.006], [fx1 - 0.005, -D / 2 + 0.006, z_top - 0.006], 0.006,
                    None, "piping", segs=8)
        y0 = -D / 2 + (st if front is not None else 0.0)
        y1 = D / 2 - (st if bk else 0.0)
        if left:
            mb.box([-L / 2, y0, z0], [-L / 2 + st, y1, z_top], "uph")
        if right:
            mb.box([L / 2 - st, y0, z0], [L / 2, y1, z_top], "uph")
        if bk:
            mb.box([-L / 2, D / 2 - st, z0], [L / 2, D / 2, z_top], "uph")


        b = 0.09
        if front is not None:
            mb.box([front[0] + 0.01, -D / 2 + st, z_top - 0.02], [front[1] - 0.01, -D / 2 + b, z_top], "uph")
        if bk:
            mb.box([-L / 2 + b, D / 2 - b, z_top - 0.02], [L / 2 - b, D / 2 - st, z_top], "uph")
        if left:
            mb.box([-L / 2 + st, -D / 2 + b, z_top - 0.02], [-L / 2 + b, D / 2 - b, z_top], "uph")
        if right:
            mb.box([L / 2 - b, -D / 2 + b, z_top - 0.02], [L / 2 - st, D / 2 - b, z_top], "uph")


def z_base(p, deck_top, deck_t):
    if p.base == "legs":
        return deck_top - deck_t
    return {"block_feet": FEET_H, "skirt": SKIRT_TOP, "plinth": PLINTH_H}[p.base]


def n_pillows(p, piece):
    k = {"none": 0, "two": 2, "four": 4, "many": 6}[p.pillows]
    if piece == "armchair":
        return min(k, 1)
    return k


def build_run_piece(p, piece, w, d, h, n):
    mb = MeshBuilder()
    backed = piece in ("sofa", "loveseat", "armchair", "banquette")
    if backed:
        sh = 0.45 if piece == "banquette" else SEAT_H
        ct = 0.15 if p.edge == "rounded" else 0.14
        if piece == "banquette":
            ct = 0.10
        deck_t = 0.13
        arms = (p.arm_style != "none", p.arm_style != "none") if piece != "banquette" else (False, False)
    else:
        sh = h
        ct = 0.10 if piece == "bench" else 0.12
        deck_t = 0.07 if piece == "bench" else 0.14
        arms = (False, False)
    deck_top = sh - ct
    z_b = z_base(p, deck_top, deck_t)
    seat_run(mb, p, w, d, h, sh, ct, z_b, n, arms=arms, has_back=backed, pillows=n_pillows(p, piece) if backed else 0,
             legs_at=("l", "r", "m"), skirt_faces=((-w / 2, w / 2), True, True, True))
    return mb.build()


def build_sectional(p, shape, w, d, h, n):
    mb = MeshBuilder()
    sd = float(np.clip((0.385 if shape == "U" else 0.45) * d, 0.78, 0.95))
    sh = SEAT_H
    ct = 0.15 if p.edge == "rounded" else 0.14
    deck_top = sh - ct
    z_b = z_base(p, deck_top, 0.13)
    fbt = back_total(p.back_style)
    fb = LOOSE_FRAME if p.back_style == "loose" else BACK_T[p.back_style]
    Ls = d - sd
    has_arm = p.arm_style != "none"

    ins = (fbt, fbt if shape == "U" else 0.0)
    arms_b = (False, has_arm and shape == "L")
    with mb.at(T(0, d / 2 - sd / 2, 0)):
        seat_run(mb, p, w, sd, h, sh, ct, z_b, n, arms=arms_b, ins=ins,
                 pillows={0: 0, 2: 2, 4: 2 if shape == "U" else 3, 6: 6}[n_pillows(p, "sofa")],
                 legs_at=("l", "r", "m"), prefix="b", joint=(False, False),
                 skirt_faces=((-w / 2 + sd, w / 2 - (sd if shape == "U" else 0.0)), True, True, True))
    ns = 2 if Ls > 1.1 else 1

    side_k = {0: 0, 2: 0, 4: 1, 6: 2}[n_pillows(p, "sofa")]
    with mb.at(T(-w / 2 + sd / 2, -d / 2 + Ls / 2, 0) @ Rz(math.pi / 2)):
        seat_run(mb, p, Ls, sd, h, sh, ct, z_b, ns, arms=(has_arm, False), ext=(0.0, sd - fb), pillows=side_k,
                 legs_at=("l",), prefix="l", joint=(False, "ext"),
                 skirt_faces=((-Ls / 2, Ls / 2), True, False, True))
    if shape == "U":
        with mb.at(T(w / 2 - sd / 2, -d / 2 + Ls / 2, 0) @ Rz(-math.pi / 2)):
            seat_run(mb, p, Ls, sd, h, sh, ct, z_b, ns, arms=(False, has_arm), ext=(sd - fb, 0.0), pillows=side_k,
                     legs_at=("r",), prefix="r", joint=("ext", False),
                     skirt_faces=((-Ls / 2, Ls / 2), False, True, True))
    return mb.build()


def build_window_seat(p, w, d, h, n):
    mb = MeshBuilder()
    sh, ct = 0.45, 0.08
    deck_top = sh - ct
    with mb.in_part("plinth"):
        mb.box([-w / 2 + 0.04, -d / 2 + 0.05, 0], [w / 2 - 0.04, d / 2, PLINTH_H], "leg")
    ft = 0.02
    style = {"plain": "flat", "simple": "shaker", "detailed": "shaker", "ornate": "fluted"}[p.ornament]
    with mb.in_part("body"):
        mb.box([-w / 2, -d / 2 + ft, PLINTH_H], [w / 2, d / 2, deck_top], "frame")
        k = max(1, int(round(w / 0.6)))
        pw = w / k
        for i in range(k):
            parts.front_panel(mb, -w / 2 + i * pw + 0.0015, -w / 2 + (i + 1) * pw - 0.0015, PLINTH_H + 0.0015,
                              deck_top - 0.0015, -d / 2, -d / 2 + ft, style, "frame", "cane")
        mb.box([-w / 2 + 0.001, -d / 2 + ft - 0.002, PLINTH_H], [w / 2 - 0.001, -d / 2 + ft, deck_top], "gap")
    surf = Surface()
    cw = w / n
    pr, wrole = welt(p)
    cr, crown = CUSH_R[p.edge], CROWN[p.edge]
    for i in range(n):
        cx, sxw = -w / 2 + (i + 0.5) * cw, cw - (SEAM_GAP if n > 1 else 0.0)
        parts.cushion(mb, [cx, 0, deck_top + ct / 2], [sxw, d, ct], "uph", r=min(cr, 0.035), crown=min(crown, 0.01),
                      piping=pr, piping_role=wrole, part=f"seat{i}")
        surf.add(cx, 0, sxw - 2 * pr, d - 2 * pr, sh, min(crown, 0.01), min(cr, 0.035, 0.49 * (ct - crown)))
        if pr:
            surf.add(cx, 0, sxw, d, sh - min(crown, 0.01) - min(cr, 0.035) + pr, 0.0, 0.0)
    k = n_pillows(p, "window_seat")
    if k:
        kk = min(k, 4)
        rise = h - sh
        pw = min(0.44, w / kk - 0.04)
        ph = min(0.44, (rise - 0.002 - 0.15 * math.sin(TILT)) / math.cos(TILT))
        xs = [-w / 2 + 0.05 + pw / 2, w / 2 - 0.05 - pw / 2] if kk == 2 else \
            list(np.linspace(-w / 2 + 0.03 + pw / 2, w / 2 - 0.03 - pw / 2, kk))
        fr = [put_pillow(mb, x, pw, ph, 0.15, d / 2, surf, "pillow", f"pillow{i}", z_top=h) for i, x in enumerate(xs)]
        if k > 4:
            for j, x in enumerate([0.5 * (xs[0] + xs[1]), 0.5 * (xs[-2] + xs[-1])]):
                put_pillow(mb, x, pw * 0.7, ph * 0.7, 0.13, min(fr) - 0.003, surf, "pillow", f"pillowf{j}",
                           tilt=TILT * 1.5)
    md = mb.build()
    return md


def build_floor_cushion(p, w, d, h):
    mb = MeshBuilder()
    bh = 0.006
    k = max(1, int(round((h - bh) / 0.108)))
    lt = (h - bh) / k
    z = 0.0
    pr = PIPE[p.ornament] or (0.004 if p.ornament != "plain" else 0.0)
    crown = min(CROWN[p.edge] * 1.4, lt * 0.25)
    for i in range(k):
        s = 1.0 - 0.06 * i
        parts.cushion(mb, [0, 0, z + lt / 2], [w * s, d * s, lt], "uph", r=min(0.05, lt * 0.45, CUSH_R[p.edge] * 1.3),
                      crown=crown, piping=pr or None, part=f"cushion{i}")
        z += lt
    rb = 0.024
    with mb.in_part("button"), mb.at(T(0, 0, z)):
        mb.lathe([(0, 0), (rb, 0), (rb * 0.85, bh * 0.6), (rb * 0.5, bh * 0.95), (0, bh)], "piping", segs=12)
    return mb.build()
