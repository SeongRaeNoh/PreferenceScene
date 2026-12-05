from __future__ import annotations

import math

import numpy as np

from ..core.materials import swatch_uv
from ..core.mesh import Ry, T

N_COLS = 7
SLOT_UV = tuple(swatch_uv(k, N_COLS) for k in range(N_COLS))
PAGE = 6


_C = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
_F = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]


def slot_box(mb, lo, hi, slots, role="pattern"):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    V = lo + _C * (hi - lo)
    uv = np.array([SLOT_UV[slots[i]] for i in range(6) for _ in range(4)], float)
    mb.emit(V, _F, role, uv=uv)


def _spine(k, s):
    return k + 3 * (int(math.floor(s * 2000.0)) % 2)


def book(mb, x, y0, z, t, dep, h, k):
    k = _spine(k, x)
    slot_box(mb, [x, y0, z], [x + t, y0 + dep, z + h], (k, k, k, PAGE, k, PAGE))


def flat_book(mb, x0, y0, z, L, dep, t, k):
    k = _spine(k, z)
    """Book lying flat: spine on the front, covers on top and bottom, page edges at both ends and at the back."""
    slot_box(mb, [x0, y0, z], [x0 + L, y0 + dep, z + t], (PAGE, PAGE, k, PAGE, k, k))


def _vase(mb, x, y, z, r, h, role="stone"):
    prof = [(0, 0), (r * 0.62, 0), (r * 0.9, h * 0.18), (r, h * 0.42), (r * 0.72, h * 0.72), (r * 0.42, h * 0.86),
            (r * 0.5, h), (0, h)]
    with mb.at(T(x, y, z)):
        mb.lathe(prof, role, segs=16)


def _bookend(mb, x, y0, y1, z, h, facing, role="metal"):
    th = 0.004
    if facing > 0:
        mb.box([x - th, y0, z], [x, y1, z + h], role)
        mb.box([x, y0, z], [x + 0.07, y1, z + 0.003], role)
    else:
        mb.box([x, y0, z], [x + th, y1, z + h], role)
        mb.box([x - 0.07, y0, z], [x, y1, z + 0.003], role)


def fill_books(mb, r, x0, x1, ya, yb, z0, H, mode, exact_h=None, objects=True):
    L = x1 - x0
    D = yb - ya
    items = []
    used = 0.0
    hmax = min(H - 0.012, 0.36)
    if hmax < 0.06 or L < 0.06:
        return 0.0, items
    setback = r.uniform(0.008, 0.025)

    def run(xs, xe, lean_end=True):
        nonlocal used
        x = xs
        base_h = r.uniform(0.62, 0.9) * hmax
        last = None
        while True:
            t = float(r.uniform(0.016, 0.048))
            h = float(min(hmax, max(0.1, base_h * r.uniform(0.8, 1.12))))
            dep = float(min(D - setback - 0.004, r.uniform(0.15, 0.24)))
            if x + t > xe:
                break
            k = int(r.integers(0, 3))
            yj = ya + setback + float(r.uniform(-0.002, 0.002))
            book(mb, x, max(ya, yj), z0, t, dep, h, k)
            items.append(((x, yj, z0), (x + t, yj + dep, z0 + h), z0))
            used += t
            last = (x + t, h, dep, yj)
            x += t + 0.0006

        gap = xe - x
        if lean_end and last is not None and 0.04 < gap and r.random() < 0.6:
            t = float(r.uniform(0.02, 0.035))
            a = math.radians(float(r.uniform(12, 24)))
            h = float(min(last[1], (hmax - t * math.sin(a)) / math.cos(a)))
            dep = last[2]
            k = int(r.integers(0, 3))

            xp = x + h * math.sin(a)
            xr = xp + t * math.cos(a)
            if xr < xe:
                with mb.at(T(xp, last[3], z0) @ Ry(-a)):
                    book(mb, 0.0, 0.0, 0.0, t, dep, h, k)
                items.append(((x, last[3], z0), (xr, last[3] + dep, z0 + h * math.cos(a) + t * math.sin(a)), z0))
                used += xr - x
                x = xr
        return x

    def stack(xs, n):
        nonlocal used
        Lb = float(min(L * 0.45, r.uniform(0.17, 0.26)))
        z = z0
        dep = float(min(D - setback - 0.004, r.uniform(0.15, 0.22)))
        for j in range(n):
            t = float(r.uniform(0.02, 0.04))
            if z + t > z0 + hmax * 0.6:
                break
            Lj = Lb * float(r.uniform(0.86, 1.0))
            flat_book(mb, xs, ya + setback, z, Lj, dep, t, int(r.integers(0, 3)))
            items.append(((xs, ya + setback, z), (xs + Lj, ya + setback + dep, z + t), z))
            z += t
        used += Lb
        return xs + Lb, z

    if exact_h is not None:
        t = 0.03
        dep = float(min(D - setback - 0.004, 0.2))
        book(mb, x0 + 0.003, ya + setback, z0, t, dep, exact_h, int(r.integers(0, 3)))
        items.append(((x0 + 0.003, ya + setback, z0), (x0 + 0.003 + t, ya + setback + dep, z0 + exact_h), z0))
        used += t
        x0 = x0 + 0.003 + t + 0.001
        L = x1 - x0
        if L < 0.06:
            return used, items

    if mode == "full":
        x = x0 + 0.003
        if r.random() < 0.25 and L > 0.5:
            x, _ = stack(x, int(r.integers(3, 6)))
            x += 0.004
        run(x, x1 - 0.003)
    elif mode == "sparse":
        target = L * float(r.uniform(0.2, 0.4))
        if r.random() < 0.5:
            xs = x0 + 0.003
        else:
            xs = x1 - 0.003 - target
        if r.random() < 0.35 and L > 0.4:
            stack(x0 + 0.01, int(r.integers(2, 4)))
        else:
            run(max(x0 + 0.003, xs), min(x1 - 0.003, xs + target), lean_end=False)
    else:
        a = x0 + 0.003
        seg = L * float(r.uniform(0.35, 0.5))
        if objects and seg > 0.12:
            _bookend(mb, a + 0.004, ya + setback + 0.02, ya + setback + 0.12, z0, min(0.15, hmax * 0.7), +1)
            items.append(((a, ya, z0), (a + 0.07, ya + 0.12, z0 + 0.15), z0))
            run(a + 0.006, a + seg, lean_end=False)
        else:
            run(a, a + seg, lean_end=False)
        rest0 = a + seg + 0.03
        if objects and x1 - rest0 > 0.3:
            xe, zt = stack(rest0, int(r.integers(2, 4)))
            rv = min(0.06, (xe - rest0) * 0.3)
            vh = min(hmax - (zt - z0) - 0.01, 0.12)
            if vh > 0.05:
                _vase(mb, (rest0 + xe) / 2, ya + setback + 0.09, zt, rv, vh)
                items.append(((rest0, ya, zt), (xe, ya + 0.2, zt + vh), zt))
            rest0 = xe + 0.03
        if objects and x1 - rest0 > 0.12:
            rv = min(0.07, (x1 - rest0) * 0.3, D * 0.35)
            vh = min(hmax, rv * 3.2)
            _vase(mb, (rest0 + x1) / 2, (ya + yb) / 2, z0, rv, vh)
            items.append(((rest0, ya, z0), (x1, yb, z0 + vh), z0))
            used += 2 * rv
    return used / max(1e-9, x1 - x0 + (0 if exact_h is None else 0.034)), items


def fill_baskets(mb, r, x0, x1, ya, yb, z0, H, mode, exact_h=None, single=False):
    L, D = x1 - x0, yb - ya
    items = []
    used = 0.0
    if single:
        pick = {"sparse": 0.35, "styled": 0.65, "full": 1.0}[mode]
        if exact_h is None and r.random() > pick:
            return 0.0, items
        bh = exact_h if exact_h is not None else min(H - 0.03, 0.26)
        role = "cane" if r.random() < 0.4 else "pattern"
        _basket(mb, x0 + 0.02, x1 - 0.02, ya + 0.02, yb - 0.02, z0, bh, role, int(r.integers(0, 3)))
        items.append(((x0 + 0.02, ya + 0.02, z0), (x1 - 0.02, yb - 0.02, z0 + bh), z0))
        return (L - 0.04) / L, items
    bw = 0.28
    n = max(1, int((L + 0.03) / (bw + 0.04)))
    take = {"sparse": max(1, int(round(n * 0.34))), "styled": max(1, int(round(n * 0.6))), "full": n}[mode]
    idx = list(range(n))
    chosen = sorted(r.choice(idx, size=take, replace=False).tolist()) if take < n else idx
    if exact_h is not None and 0 not in chosen:
        chosen = [0] + chosen[1:]
    pitch = L / n
    for j, i in enumerate(chosen):
        xa = x0 + i * pitch + 0.02
        xb = x0 + (i + 1) * pitch - 0.02
        bh = float(min(H - 0.02, (0.16, 0.13, 0.17)[(i + j) % 3]))
        if exact_h is not None and j == 0:
            bh = exact_h
        role = "cane" if (i % 2 == 0) else "pattern"
        _basket(mb, xa, xb, ya + 0.02, yb - 0.02, z0, bh, role, i % 3)
        items.append(((xa, ya + 0.02, z0), (xb, yb - 0.02, z0 + bh), z0))
        used += xb - xa
    return used / L, items


def _basket(mb, xa, xb, ya, yb, z0, bh, role, k):
    c = [(xa + xb) / 2, (ya + yb) / 2, z0 + bh / 2]
    s = [xb - xa, yb - ya, bh]
    if role == "pattern":
        mb.rbox(c, s, "pattern", r=min(0.015, bh * 0.2), seg=2)
        _recolour_last(mb, k)
        mb.box([c[0] - 0.04, ya - 0.0, z0 + bh * 0.62], [c[0] + 0.04, ya + 0.004, z0 + bh * 0.62 + 0.022], "gap")
    else:
        mb.rbox(c, s, role, r=min(0.012, bh * 0.15), seg=2)


def _recolour_last(mb, k):
    uv = mb._uv[-1]
    mb._uv[-1] = np.tile(np.array(SLOT_UV[k], float), (len(uv), 1))


def fill_towels(mb, r, x0, x1, ya, yb, z0, H, mode, level, exact_h=None):
    L, D = x1 - x0, yb - ya
    items = []
    n_st = {"sparse": 1, "styled": 2, "full": 3}[mode]
    th = 0.055
    top = z0
    if level % 2 == 0 or exact_h is not None:
        n = min(n_st, max(1, int((H - 0.02) / th)))
        tw = L - 0.04
        for j in range(n):
            mb.rbox([(x0 + x1) / 2, (ya + yb) / 2, top + th / 2], [tw, D - 0.05, th], "pattern", r=0.015, seg=2)
            _recolour_last(mb, (level + j) % 3)
            top += th + 0.0
        items.append(((x0 + 0.02, ya + 0.025, z0), (x1 - 0.02, yb - 0.025, top), z0))
        if exact_h is not None and top - z0 < exact_h:
            hh = exact_h - (top - z0)
            mb.rbox([(x0 + x1) / 2, (ya + yb) / 2, top + hh / 2], [tw, D - 0.05, hh], "pattern", r=0.015, seg=2)
            _recolour_last(mb, (level + n) % 3)
        return (L - 0.04) / L, items
    nb = {"sparse": 1, "styled": 2, "full": 3}[mode]
    xs = [x0 + L * (j + 0.5) / nb for j in range(nb)]
    for j, x in enumerate(xs):
        rr = min(0.04, L / nb * 0.4, D * 0.3)
        hb = float(min(H - 0.02, 0.18 + 0.03 * j))
        mb.cyl([x, (ya + yb) / 2, z0], rr, hb, "glass" if j == 1 else "stone", segs=14)
        items.append(((x - rr, (ya + yb) / 2 - rr, z0), (x + rr, (ya + yb) / 2 + rr, z0 + hb), z0))
    return nb * 0.08 / L, items
