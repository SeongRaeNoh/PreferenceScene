from __future__ import annotations

import colorsys
import hashlib
import math
import random

from . import core

PI = math.pi
STYLE_W = 0.7
YAW = {"-y": 0.0, "+y": PI, "+x": PI / 2, "-x": -PI / 2}


def rgb(h):
    return [round(x, 4) for x in core.hex2rgb(h)]


def hexmix(a, b, t):
    ca, cb = core.hex2rgb(a), core.hex2rgb(b)
    return "#" + core.rgb2hex([x + (y - x) * t for x, y in zip(ca, cb)])


def hsvadj(h, sat=1.0, val=1.0):
    r, g, b = core.hex2rgb(h)
    hh, s, v = colorsys.rgb_to_hsv(r, g, b)
    return "#" + core.rgb2hex(colorsys.hsv_to_rgb(hh, min(1.0, s * sat), min(1.0, v * val)))


def lum(srgb):
    lin = core._lin(srgb)
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def cct_rgb(K):
    t = K / 100.0
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * math.log(t) - 161.12 if t <= 66 else 288.12 * (t - 60) ** -0.0755
    b = 255 if t >= 66 else (0 if t <= 19 else 138.52 * math.log(t - 10) - 305.04)
    return [round(max(0, min(255, c)) / 255, 3) for c in (r, g, b)]


def rnd(*key):
    return random.Random(int(hashlib.md5(":".join(map(str, key)).encode()).hexdigest()[:12], 16))


def yaw_to(x, y, tx, ty):
    return math.atan2(tx - x, -(ty - y))


def rot(dx, dy, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return c * dx - s * dy, s * dx + c * dy


class Mats:

    def __init__(self, P):
        self.P = P

    def wood(self, tone=None, tile=1.2, wash=True):
        d = {"acg": self.P.wood_mat(tone), "tile": [tile, tile], "rough": 0.55}
        t = self.P.wash_tint() if wash else None
        if t:
            d["tint"] = t
        return d

    def paint(self, h, rough=0.6):
        return {"rgb": rgb(h), "rough": rough}

    def gloss(self, h):
        return {"rgb": rgb(h), "rough": 0.1}

    def metal(self, kind=None):
        k = kind or self.P.metal
        return {"black": {"rgb": [0.035, 0.035, 0.035], "metal": 0.7, "rough": 0.38},
                "brass": {"rgb": [0.86, 0.66, 0.34], "metal": 1.0, "rough": 0.26},
                "chrome": {"rgb": [0.93, 0.93, 0.95], "metal": 1.0, "rough": 0.07},
                "steel": {"rgb": [0.74, 0.74, 0.76], "metal": 1.0, "rough": 0.3},
                "gold": {"rgb": [0.9, 0.7, 0.3], "metal": 1.0, "rough": 0.2}}[k]

    def fabric(self, h, kind=None, tile=0.5):
        mid = self.P.uph_mat(kind)
        base = core.catalog()["mat_by_id"][mid]["mean_srgb"]


        return {"acg": mid, "tile": [tile, tile], "mul": rgb(h), "rough": 0.85}

    def acg(self, mid, tile=1.0, tint=None, rough=None):
        d = {"acg": mid, "tile": [tile, tile]}
        if tint:
            d["tint"] = tint
        if rough is not None:
            d["rough"] = rough
        return d

    def glass(self, tint="#f0f4f5"):
        return {"rgb": rgb(tint), "rough": 0.02, "trans": 1.0}

    def mirror(self):
        return {"rgb": [0.96, 0.96, 0.96], "metal": 1.0, "rough": 0.015}

    def ceramic(self, h="#f6f6f4"):
        return {"rgb": rgb(h), "rough": 0.12}

    def emit(self, K=2700, s=8.0, base=None):
        c = cct_rgb(K)
        return {"rgb": base or c, "emit": s, "emit_rgb": c, "rough": 0.5}


def books_row(p, x0, x1, y, z, depth, maxh, cols, r, mkey="bk", fill=0.9, lean=True):
    x = x0 + 0.01
    i = 0
    while x < x1 - 0.03:
        if r.random() > fill:
            x += r.uniform(0.04, 0.12)
            continue
        t = r.uniform(0.018, 0.045)
        h = min(maxh, r.uniform(0.17, 0.3))
        d = min(depth - 0.02, r.uniform(0.13, 0.22))
        k = f"{mkey}{r.randrange(len(cols))}"
        if x + t > x1 - 0.01:
            break
        p.box([x + t / 2, y + (depth - d) / 2 - depth / 2 + 0.005, z + h / 2], [t, d, h], k)
        x += t + 0.002
        i += 1
    return i


def book_mats(p, M, acc, r):
    base = ["#7a2e2a", "#2c4a6b", "#3e5b3a", "#c7b48a", "#8a6a3b", "#262626", "#e5ddd0", "#6b4c7a", "#a8442f",
            "#d9c9a3"] + list(acc)
    cols = [base[i] for i in r.sample(range(len(base)), 7)]
    for i, c in enumerate(cols):
        p.mat(f"bk{i}", **M.paint(c, 0.7))
    return cols


def bookcase(M, w, h, d, shelves, acc, seed, carcass=None, books=True, back=None, fill=0.88, deco=None):
    p = core.Parts()
    r = rnd("bookcase", seed)
    p.mat("c", **(carcass or M.wood()))
    p.mat("bkp", **(back or carcass or M.wood()))
    t = 0.025
    p.box([-w / 2 + t / 2, 0, h / 2], [t, d, h], "c")
    p.box([w / 2 - t / 2, 0, h / 2], [t, d, h], "c")
    p.box([0, d / 2 - 0.006, h / 2], [w, 0.012, h], "bkp")
    p.box([0, 0, h - t / 2], [w, d, t], "c")
    p.box([0, -0.005, 0.04], [w - 2 * t, d - 0.01, 0.08], "c")
    cols = book_mats(p, M, acc, r)
    ncol = max(1, round(w / 0.9))
    for k in range(1, ncol):
        p.box([-w / 2 + k * w / ncol, 0, h / 2], [t, d - 0.01, h - 0.05], "c")
    levels = [0.08 + (h - 0.08 - t) * i / shelves for i in range(shelves + 1)]
    for zi, z in enumerate(levels[:-1]):
        p.box([0, 0, z + t / 2], [w - 2 * t, d - 0.01, t], "c")
        gap = levels[zi + 1] - z - t
        if books:
            for k in range(ncol):
                x0 = -w / 2 + k * w / ncol + t
                x1 = -w / 2 + (k + 1) * w / ncol - t / 2
                if deco and r.random() < deco:
                    x1 = x0 + (x1 - x0) * r.uniform(0.45, 0.7)
                books_row(p, x0, x1, 0, z + t, d, gap - 0.03, cols, r, fill=fill)
    return p


def cabinet_run(M, P, L, depth=0.6, h=0.9, door="flat", front=None, top=None, handles=True, sink_at=None,
                hob_at=None, plinth=0.1, seed=0, faucet_h=0.32, slab=0.0):
    p = core.Parts()
    p.mat("f", **(front or M.paint("#f2f2f0")))
    p.mat("t", **(top or M.acg("acg:Marble012", 1.2)))
    p.mat("k", **M.paint("#1d1d1d", 0.8))
    p.mat("h", **M.metal())
    p.mat("s", **M.metal("steel"))
    p.mat("gl", **{"rgb": [0.02, 0.02, 0.02], "rough": 0.08})
    tt = 0.04
    hb = h - tt
    p.box([0, 0.02, plinth / 2], [L, depth - 0.07, plinth], "k")
    n = max(1, round(L / 0.6))
    uw = L / n
    for i in range(n):
        cx = -L / 2 + uw * (i + 0.5)
        p.box([cx, 0.01, plinth + (hb - plinth) / 2], [uw - 0.004, depth - 0.04, hb - plinth], "f")
        fy = -depth / 2 + 0.02 - 0.009
        if door == "shaker":
            fh = hb - plinth - 0.02
            for dx in (-uw / 2 + 0.04, uw / 2 - 0.04):
                p.box([cx + dx, fy - 0.006, plinth + 0.01 + fh / 2], [0.07, 0.012, fh], "f")
            for dz in (plinth + 0.045, hb - 0.035):
                p.box([cx, fy - 0.006, dz], [uw - 0.02, 0.012, 0.07], "f")
        if handles:
            if door == "drawers" or i % 2 == 0:
                p.box([cx, fy - 0.02, hb - 0.08], [min(0.3, uw * 0.5), 0.018, 0.016], "h")
            else:
                p.box([cx + uw / 2 - 0.06, fy - 0.02, hb - 0.2], [0.016, 0.018, 0.22], "h")
    p.box([0, -0.01, h - tt / 2], [L + 0.02, depth + 0.02, tt], "t")
    zs = h + slab
    if sink_at is not None:
        p.box([sink_at, 0.0, zs + 0.002], [0.6, 0.42, 0.006], "s")
        p.cyl([sink_at, 0.17, h + faucet_h / 2], 0.014, faucet_h, "s")
        p.box([sink_at, 0.08, h + faucet_h - 0.01], [0.025, 0.2, 0.025], "s")
    if hob_at is not None:
        p.box([hob_at, -0.02, zs + 0.004], [0.6, 0.52, 0.008], "gl")
        for dx, dy in ((-0.14, -0.12), (0.14, -0.12), (-0.14, 0.1), (0.14, 0.1)):
            p.cyl([hob_at + dx, dy - 0.02, zs + 0.009], 0.075, 0.002, "s", n=24)
    return p


def wall_cabinets(M, L, kind="closed", front=None, depth=0.34, h=0.72, acc=(), seed=0):
    p = core.Parts()
    r = rnd("upper", seed)
    p.mat("f", **(front or M.paint("#f2f2f0")))
    p.mat("h", **M.metal())
    p.mat("g", **M.glass())
    p.mat("w", **M.wood())
    p.mat("d", **M.ceramic())
    p.mat("d2", **M.ceramic(acc[0] if acc else "#9aa5ad"))
    n = max(1, round(L / 0.6))
    uw = L / n
    if kind == "open":
        for zi, z in enumerate((0.0, 0.42)):
            p.box([0, 0, z + 0.02], [L, 0.28, 0.04], "w")
            x = -L / 2 + 0.08
            while x < L / 2 - 0.12:
                k = r.random()
                if k < 0.45:
                    for j in range(r.randint(3, 6)):
                        p.cyl([x, 0.0, z + 0.04 + 0.012 * j + 0.006], 0.11, 0.01, "d" if j % 2 == 0 else "d2", n=20)
                    x += 0.27
                elif k < 0.75:
                    for j in range(3):
                        p.cyl([x + j * 0.11, 0.0, z + 0.04 + 0.05], 0.05, 0.1, "d2" if j == 1 else "d", r2=0.04, n=16)
                    x += 0.36
                else:
                    x += 0.2
        return p
    for i in range(n):
        cx = -L / 2 + uw * (i + 0.5)
        p.box([cx, 0, h / 2], [uw - 0.004, depth, h], "f")
        if kind == "glass":
            p.box([cx, -depth / 2 - 0.004, h / 2], [uw - 0.1, 0.006, h - 0.1], "g")
            p.box([cx, -depth / 2 + 0.03, h / 2], [uw - 0.1, 0.02, 0.012], "w")
            for j in range(3):
                p.cyl([cx - 0.15 + j * 0.15, -depth / 2 + 0.09, 0.12 + 0.035], 0.045, 0.07, "d" if j != 1 else "d2", n=14)
                p.cyl([cx - 0.15 + j * 0.15, -depth / 2 + 0.09, h / 2 + 0.06], 0.04, 0.09, "d2" if j != 1 else "d", n=14)
        p.box([cx + uw / 2 - 0.05, -depth / 2 - 0.012, 0.07], [0.016, 0.018, 0.12], "h")
    return p


def tall_unit(M, w, h, depth=0.62, front=None, fridge=False):
    p = core.Parts()
    p.mat("f", **(front or M.paint("#f2f2f0")))
    p.mat("h", **M.metal("steel" if fridge else None))
    p.box([0, 0, h / 2], [w, depth, h], "f")
    p.box([0, -depth / 2 - 0.002, h * 0.62], [w - 0.01, 0.004, 0.004], "h")
    p.box([w / 2 - 0.06, -depth / 2 - 0.02, h * 0.45], [0.02, 0.03, 0.5], "h")
    p.box([w / 2 - 0.06, -depth / 2 - 0.02, h * 0.78], [0.02, 0.03, 0.25], "h")
    return p


def range_hood(M, w=0.6, kind="steel"):
    p = core.Parts()
    p.mat("m", **M.metal(kind))
    p.box([0, 0, 0.06], [w + 0.2, 0.5, 0.12], "m")
    p.box([0, 0.12, 0.42], [0.3, 0.25, 0.6], "m")
    return p


def wardrobe(M, w, h, front, handle="h", d=0.6, hk=None):
    p = core.Parts()
    p.mat("f", **front)
    p.mat("h", **M.metal(None if hk in (None, "none") else hk))
    p.mat("k", **M.paint("#202020", 0.8))
    n = max(2, round(w / 0.5))
    dw = w / n
    p.box([0, 0, 0.04], [w, d - 0.04, 0.08], "k")
    for i in range(n):
        cx = -w / 2 + dw * (i + 0.5)
        p.box([cx, 0, 0.08 + (h - 0.08) / 2], [dw - 0.006, d, h - 0.08], "f")
        hx = cx + (dw / 2 - 0.05) * (1 if i % 2 == 0 else -1)
        if hk != "none":
            p.box([hx, -d / 2 - 0.015, 1.05], [0.018, 0.02, 0.45], "h")
    return p


def platform(M, w, d, h=0.24, tone=None):
    p = core.Parts()
    p.mat("w", **M.wood(tone, 1.0))
    p.box([0, 0, h / 2], [w, d, h], "w")
    p.box([0, -d / 2 - 0.16, h / 4], [w * 0.7, 0.32, h / 2], "w")
    return p


def top_style(P):
    return max(P.styles, key=P.styles.get) if P.styles else "none"


def bed5(M, P, w=1.6, l=2.05, frame="wood", drawers=False, kids=False, opts=None):
    o = opts or {}
    p = core.Parts()
    acc, st = P.acc, top_style(P)
    build_dark = dark = st in ("industrial",)
    fab_col = hexmix(acc[1], "#7a7a7a", 0.25) if P.pal.get("sat", 1) > 0 else hexmix(acc[1], "#3a3a3a", 0.3)
    if frame == "wood":
        p.mat("fr", **(o["wood"] if o.get("wood") else M.wood("dark" if build_dark else None)))
    elif frame == "fabric":
        p.mat("fr", **M.fabric(fab_col, "velvet" if st in ("art_deco_glam", "traditional_classic") else "linen", 0.5))
    else:
        p.mat("fr", **(M.metal(o["metal"]) if o.get("metal") else M.metal()))
    p.mat("mt", **M.paint("#f4f3f0", 0.9))
    p.mat("du", **M.fabric(P.main, "cotton", 0.6))
    p.mat("sh", **M.fabric("#f3f2ee", "cotton", 0.6))
    p.mat("pl", **M.fabric("#f1f0ec", "cotton"))
    p.mat("pa", **M.fabric(acc[2], "linen"))
    p.mat("th", **M.fabric(acc[1], "linen" if not P.flags.get("boho") else "wool", 0.5))
    p.mat("lg", **(M.metal(o.get("metal") or "black") if dark or frame == "metal" else
                   (o["wood"] if o.get("wood") else M.wood("dark" if build_dark else None))))
    hb = (0.85 if kids else 1.1) if frame != "fabric" else (0.95 if kids else 1.28)
    base = 0.34 if frame != "metal" else 0.3
    legh = 0.0
    if frame == "metal":
        r = 0.018
        for sx in (-w / 2, w / 2):
            p.cyl([sx, l / 2 - 0.02, hb / 2], r, hb, "fr")
            p.cyl([sx, -l / 2 + 0.02, 0.33], r, 0.66, "fr")
        for z in (0.5, hb - 0.03):
            p.cyl([0, l / 2 - 0.02, z], r * 0.9, w, "fr", ax="x")
        p.cyl([0, -l / 2 + 0.02, 0.62], r * 0.9, w, "fr", ax="x")
        nsp = 7 if not kids else 5
        for k in range(1, nsp + 1):
            x = -w / 2 + w * k / (nsp + 1)
            p.cyl([x, l / 2 - 0.02, 0.5 + (hb - 0.53) / 2], 0.008, hb - 0.53, "fr")
            p.cyl([x * 0.98, -l / 2 + 0.02, 0.45], 0.007, 0.34, "fr")
        for sx in (-w / 2 + 0.01, w / 2 - 0.01):
            p.box([sx, 0, 0.26], [0.03, l - 0.04, 0.05], "fr")
        top = 0.29
    else:
        lg = o.get("legs")
        if lg == "tapered" or (lg is None and st == "mid_century_modern"):
            legh = 0.18
            for sx in (-w / 2 + 0.08, w / 2 - 0.08):
                for sy in (-l / 2 + 0.1, l / 2 - 0.14):
                    p.cyl([sx, sy, legh / 2], 0.028, legh, "lg", r2=0.016)
        elif lg == "block" or (lg is None and (st in ("industrial",) or frame == "fabric")):
            legh = 0.08
            for sx in (-w / 2 + 0.06, w / 2 - 0.06):
                for sy in (-l / 2 + 0.06, l / 2 - 0.1):
                    p.box([sx, sy, legh / 2], [0.05, 0.05, legh], "lg")
        rail = base - legh
        p.box([0, -0.02, legh + rail / 2], [w + 0.08, l - 0.04, rail], "fr")
        if frame == "fabric":
            p.box([0, l / 2 - 0.07, hb / 2], [w + 0.16, 0.1, hb], "fr")
            n = 6 if w > 1.2 else 4
            for k in range(n):
                p.box([-w / 2 - 0.05 + (w + 0.1) * (k + 0.5) / n, l / 2 - 0.135, 0.42 + (hb - 0.46) / 2],
                      [(w + 0.1) / n - 0.022, 0.05, hb - 0.5], "fr")
        elif o.get("hb") == "slats" or (o.get("hb") is None and st == "mid_century_modern"):
            p.box([0, l / 2 - 0.03, legh + 0.35], [w + 0.1, 0.05, 0.12], "fr")
            for k in range(9):
                p.box([-w / 2 + (w + 0.0) * (k + 0.5) / 9, l / 2 - 0.03, legh + 0.62], [w / 9 - 0.04, 0.035, 0.48], "fr")
            p.box([0, l / 2 - 0.03, legh + 0.9], [w + 0.14, 0.06, 0.05], "fr")
            hb = legh + 0.925
        elif o.get("hb") == "arch" or (o.get("hb") is None and P.flags.get("boho")):
            p.mat("rt", **M.acg("acg:Wicker010A", 0.4))
            p.box([0, l / 2 - 0.04, 0.55], [w + 0.1, 0.06, 0.5], "rt")
            p.cyl([0, l / 2 - 0.04, 0.8], (w + 0.1) / 2, 0.06, "rt", ax="y", n=28)
            p.box([0, l / 2 - 0.04, 0.32], [w + 0.14, 0.08, 0.06], "fr")
            hb = 0.8 + (w + 0.1) / 2
        else:
            low = (o["hb"] == "low") if o.get("hb") else st in ("modern_minimalist", "japandi", "contemporary")
            hh = 0.75 if low else hb
            p.box([0, l / 2 - 0.04, hh / 2], [w + 0.12, 0.08, hh], "fr")
            if not low:
                p.box([0, l / 2 - 0.04, hh - 0.03], [w + 0.2, 0.11, 0.06], "fr")
            hb = hh
        if drawers:
            p.mat("dr", **(M.wood() if frame != "fabric" else M.paint(hexmix(acc[1], "#ffffff", 0.5))))
            p.mat("h", **M.metal())
            for k in range(2):
                p.box([-w / 2 - 0.045, -l / 2 + 0.38 + k * 0.7, legh + rail / 2], [0.012, 0.64, rail - 0.08], "dr")
                p.box([-w / 2 - 0.06, -l / 2 + 0.38 + k * 0.7, legh + rail / 2 + 0.04], [0.02, 0.2, 0.02], "h")
        top = base
    mt = 0.22
    p.box([0, -0.02, top + mt / 2], [w - 0.04, l - 0.14, mt], "mt")
    zt = top + mt
    dl = l * 0.7
    yc = -l / 2 + 0.02 + dl / 2
    drop = min(0.3, zt - 0.06)
    p.box([0, yc, zt + 0.03], [w + 0.02, dl, 0.06], "du")
    for sx in (-1, 1):
        p.box([sx * (w / 2 + 0.005), yc, zt + 0.06 - drop / 2], [0.03, dl, drop], "du")
    p.box([0, -l / 2 + 0.01, zt + 0.06 - drop / 2], [w + 0.05, 0.03, drop], "du")
    p.box([0, yc + dl / 2 + 0.07, zt + 0.035], [w - 0.02, 0.16, 0.05], "sh")
    p.box([0, -l / 2 + 0.36, zt + 0.07], [w + 0.03, 0.42, 0.03], "th")
    p.box([0, -l / 2 - 0.012, zt + 0.07 - 0.11], [w + 0.07, 0.022, 0.24], "th")
    n_pl = 2 if w > 1.2 else 1
    for k in range(n_pl):
        sx = 0 if n_pl == 1 else (-w / 4 + 0.01) * (1 if k == 0 else -1)
        p.sph([sx, l / 2 - 0.28, zt + 0.1], 1.0, "pl", sc=(min(0.33, w / 4 - 0.02), 0.17, 0.09))
        p.sph([sx * 0.95, l / 2 - 0.47, zt + 0.12], 1.0, "pa", sc=(min(0.26, w / 4 - 0.06), 0.06, 0.13))
    return p


def bed_proc(M, P, w=1.6, l=2.05, frame="wood", drawers=True, kids=False):
    p = core.Parts()
    acc = P.acc
    p.mat("fr", **(M.wood() if frame == "wood" else M.fabric(hexmix(acc[1], "#8a8a8a", 0.35), "linen")
                   if frame == "fabric" else M.metal()))
    p.mat("mt", **M.paint("#f4f2ee", 0.9))
    p.mat("du", **M.fabric(P.textile(0), "cotton", 0.6))
    p.mat("pl", **M.fabric(hexmix(P.textile(1), "#ffffff", 0.45), "cotton"))
    p.mat("th", **M.fabric(P.textile(2), "linen"))
    p.mat("h", **M.metal())
    base = 0.36 if drawers else 0.3
    hb = 1.05 if not kids else 0.85
    if frame == "metal":
        for sx in (-w / 2, w / 2):
            p.cyl([sx, l / 2 - 0.02, hb / 2], 0.02, hb, "fr")
            p.cyl([sx, -l / 2 + 0.02, 0.3], 0.02, 0.6, "fr")
        for z in (0.55, hb - 0.03):
            p.box([0, l / 2 - 0.02, z], [w, 0.03, 0.03], "fr")
        for k in range(1, 9):
            p.box([-w / 2 + w * k / 9, l / 2 - 0.02, 0.75], [0.015, 0.015, 0.42], "fr")
        p.box([0, 0, 0.24], [w, l, 0.06], "fr")
        if drawers:
            p.box([0, 0, 0.12], [w - 0.06, l - 0.2, 0.2], "fr")
    else:
        p.box([0, 0, base / 2], [w + 0.06, l, base], "fr")
        p.box([0, l / 2 - 0.05, hb / 2], [w + 0.1, 0.1 if frame == "wood" else 0.14, hb], "fr")
        if frame == "fabric":
            for k in range(4):
                p.box([-w / 2 + w * (k + 0.5) / 4, l / 2 - 0.125, 0.62], [w / 4 - 0.02, 0.05, 0.62], "fr")
    if drawers:
        p.mat("dr", **(M.wood() if frame != "fabric" else M.paint(hexmix(acc[1], "#ffffff", 0.5))))
        for k in range(2):
            p.box([-w / 2 - 0.035, -l / 2 + 0.35 + k * 0.7, 0.17], [0.012, 0.64, 0.24], "dr")
            p.box([-w / 2 - 0.05, -l / 2 + 0.35 + k * 0.7, 0.22], [0.02, 0.2, 0.02], "h")
        p.box([0, -l / 2 - 0.006, 0.17], [w * 0.8, 0.012, 0.22], "dr")
        p.box([0, -l / 2 - 0.02, 0.22], [0.25, 0.02, 0.02], "h")
    top = base if frame != "metal" else 0.27
    p.box([0, -0.03, top + 0.11], [w - 0.04, l - 0.12, 0.22], "mt")
    p.box([0, -0.18, top + 0.235], [w + 0.02, l - 0.45, 0.05], "du")
    p.box([0, -l / 2 + 0.55, top + 0.27], [w + 0.03, 0.42, 0.04], "th")
    for sx in ((-w / 4, w / 4) if w > 1.2 else (0,)):
        p.box([sx, l / 2 - 0.3, top + 0.3], [min(0.62, w / 2 - 0.08), 0.2, 0.16], "pl")
    return p


def vanity(M, P, kind, w, basins=1, front=None, top=None, seed=0):
    p = core.Parts()
    p.mat("f", **(front or M.wood()))
    p.mat("t", **(top or M.acg("acg:Marble012", 1.0)))
    p.mat("c", **M.ceramic())
    p.mat("m", **M.metal())
    d = 0.5
    ch = 0.86
    if kind in ("floating", "builtin", "corner", "washstand"):
        z0 = 0.32 if kind == "floating" else 0.0
        bh = ch - z0 - 0.04
        if kind == "washstand":
            for sx in (-w / 2 + 0.04, w / 2 - 0.04):
                for sy in (-d / 2 + 0.04, d / 2 - 0.04):
                    p.box([sx, sy, 0.2], [0.04, 0.04, 0.4], "f")
            p.box([0, 0, 0.55], [w, d, 0.3], "f")
            p.box([0, 0, 0.25], [w - 0.08, d - 0.08, 0.02], "f")
            z0 = 0.0
        else:
            p.box([0, 0, z0 + bh / 2], [w, d, bh], "f")
            nd = max(1, round(w / 0.5))
            for i in range(nd):
                cx = -w / 2 + w * (i + 0.5) / nd
                p.box([cx, -d / 2 - 0.004, z0 + bh * 0.5], [w / nd - 0.01, 0.006, 0.004], "m")
                p.box([cx, -d / 2 - 0.015, z0 + bh - 0.06], [0.16, 0.015, 0.015], "m")
        p.box([0, 0, ch - 0.02], [w + 0.02, d + 0.02, 0.04], "t")
    elif kind == "console":
        p.box([0, 0, ch - 0.04], [w, d, 0.08], "t")
        for sx in (-w / 2 + 0.05, w / 2 - 0.05):
            p.box([sx, -d / 2 + 0.05, (ch - 0.08) / 2], [0.025, 0.025, ch - 0.08], "m")
        p.box([0, -d / 2 + 0.05, 0.2], [w - 0.1, 0.02, 0.02], "m")
        p.box([0, 0, 0.2], [w - 0.12, d - 0.1, 0.02], "m")
    else:
        p.cyl([0, 0.02, (ch - 0.1) / 2], 0.09, ch - 0.1, "c", r2=0.12, n=24)
        p.sph([0, 0.0, ch - 0.07], 0.26, "c", sc=(1.0, 0.8, 0.3))
        p.box([0, 0.2, ch - 0.02], [0.5, 0.12, 0.06], "c")
    xs = [0.0] if basins == 1 else [-w / 4, w / 4]
    for bx in xs:
        if kind == "pedestal":
            bz = ch
        elif kind == "washstand":
            p.cyl([bx, -0.02, ch + 0.07], 0.2, 0.14, "c", r2=0.21, n=28)
            bz = ch + 0.14
        else:
            p.box([bx, -0.03, ch + 0.004], [0.42, 0.32, 0.01], "c")
            bz = ch
        p.cyl([bx, d / 2 - 0.09, bz + 0.12], 0.014, 0.24, "m")
        p.box([bx, d / 2 - 0.17, bz + 0.235], [0.02, 0.16, 0.02], "m")
    return p


def shower(M, P, kind, w=1.2, d=0.95, h=2.05, tile=None):
    p = core.Parts()
    p.mat("g", **M.glass())
    p.mat("m", **M.metal("chrome" if kind != "framed" else "black"))
    p.mat("tr", **(tile or M.ceramic("#e8e8e6")))
    p.mat("c", **M.ceramic())
    if kind == "tub":
        p.box([0, 0, 0.29], [w + 0.5, 0.78, 0.58], "c")
        p.box([0, 0, 0.56], [w + 0.4, 0.66, 0.02], "tr")
        p.mat("cu", **M.fabric(hexmix(P.textile(1), "#ffffff", 0.3), "cotton"))
        W = w + 0.5
        n = 16
        for i in range(n):
            x = -W / 2 + W * (i + 0.5) / n * 0.55
            p.box([x, -0.39 + (0.02 if i % 2 else 0), 1.25], [W / n * 0.62, 0.012, 1.5], "cu", rz=0.5 if i % 2 else -0.5)
        p.cyl([0, -0.39, 2.02], 0.012, W, "m", ax="x")
        p.cyl([W / 2 - 0.2, 0.33, 1.95], 0.1, 0.02, "m")
        p.cyl([W / 2 - 0.2, 0.37, 1.97], 0.012, 0.12, "m", ax="y")
        return p
    p.box([0, 0, 0.02], [w, d, 0.04], "tr")
    p.cyl([0, d / 2 - 0.25, h - 0.05], 0.13, 0.02, "m")
    p.box([0, d / 2 - 0.12, h - 0.04], [0.025, 0.24, 0.025], "m")
    p.box([0, d / 2 - 0.02, 1.05], [0.06, 0.04, 0.16], "m")
    if kind == "walkin":
        p.box([-w / 2 + 0.38, -d / 2 + 0.01, h / 2 + 0.03], [0.76, 0.01, h - 0.06], "g")
        p.box([-w / 2 + 0.38, -d / 2 + 0.01, h + 0.01], [0.76, 0.02, 0.02], "m")
        p.box([-w / 2 + 0.38, -d / 2 + 0.35, h + 0.01], [0.02, 0.7, 0.02], "m")
    elif kind == "framed":
        for x0, x1 in ((-w / 2, w / 2),):
            p.box([0, -d / 2 + 0.01, h / 2 + 0.03], [w, 0.01, h - 0.06], "g")
            p.box([x1 - 0.01, 0, h / 2 + 0.03], [0.01, d, h - 0.06], "g")
        for x in (-w / 2, -w / 2 + w * 0.5, w / 2):
            p.box([x, -d / 2 + 0.01, h / 2 + 0.03], [0.03, 0.03, h - 0.06], "m")
        p.box([w / 2 - 0.01, 0.0, h / 2 + 0.03], [0.03, 0.03, h - 0.06], "m")
        for z in (0.06, h, h * 0.55):
            p.box([0, -d / 2 + 0.01, z], [w, 0.03, 0.03], "m")
            p.box([w / 2 - 0.01, 0, z], [0.03, d, 0.03], "m")
        p.box([-w / 2 + w * 0.25, -d / 2 - 0.02, 1.05], [0.02, 0.03, 0.35], "m")
    else:
        p.box([0, d / 2 - 0.22, 0.24], [w, 0.44, 0.48], "tr")
    return p


def mirror(M, P, kind, w, h):
    p = core.Parts()
    p.mat("mr", **M.mirror())
    p.mat("fr", **(M.metal("gold") if kind == "ornate" else M.metal()))
    p.mat("cb", **M.paint("#f2f2f0", 0.4))
    if kind == "full":
        p.box([0, 0, h / 2], [w, 0.012, h], "mr")
    elif kind == "ornate":
        p.box([0, 0, h / 2], [w - 0.16, 0.012, h - 0.16], "mr")
        for (cx, cz, sx, sz) in ((0, 0.04, w, 0.08), (0, h - 0.04, w, 0.08), (-w / 2 + 0.04, h / 2, 0.08, h),
                                 (w / 2 - 0.04, h / 2, 0.08, h)):
            p.box([cx, 0.0, cz], [sx, 0.05, sz], "fr")
        p.sph([0, -0.02, h + 0.03], 0.09, "fr", sc=(1.6, 0.4, 0.6))
        for sx in (-1, 1):
            p.sph([sx * (w / 2 - 0.04), -0.02, h - 0.04], 0.06, "fr", sc=(1, 0.5, 1))
            p.sph([sx * (w / 2 - 0.04), -0.02, 0.04], 0.06, "fr", sc=(1, 0.5, 1))
    elif kind == "trifold":
        p.box([0, 0, h / 2], [w, 0.14, h], "cb")
        for i in range(3):
            p.box([-w / 3 + i * w / 3, -0.075, h / 2], [w / 3 - 0.01, 0.01, h - 0.02], "mr")
    return p


def painting(M, w, h, frame, cols, seed, kind="mural", depth=0.035):
    p = core.Parts()
    r = rnd("art", seed)
    pat = {"kind": kind, "cols": [rgb(c) for c in cols], "tile": [w, h], "seed": r.randrange(1000),
           "n": r.choice([3, 4, 5, 6])}
    p.mat("cv", pat=pat, rough=0.8)
    fw = {"thin": 0.025, "gilded": 0.09, "canvas": 0.0, "wood": 0.05, "white": 0.05, "black": 0.03}[frame]
    if fw:
        p.mat("fr", **(M.metal("gold") if frame == "gilded" else M.paint("#111111", 0.5) if frame in ("thin", "black")
                       else M.paint("#f4f4f2", 0.5) if frame == "white" else M.wood("mid")))
        for (cx, cz, sx, sz) in ((0, fw / 2, w, fw), (0, h - fw / 2, w, fw), (-w / 2 + fw / 2, h / 2, fw, h),
                                 (w / 2 - fw / 2, h / 2, fw, h)):
            p.box([cx, 0, cz], [sx, depth + (0.015 if frame == "gilded" else 0), sz], "fr")
        if frame in ("white", "wood"):
            p.mat("mt", **M.paint("#f7f5f0", 0.8))
            p.box([0, 0.004, h / 2], [w - 2 * fw, depth - 0.01, h - 2 * fw], "mt")
            p.box([0, -0.002, h / 2], [w - 2 * fw - 0.12, depth - 0.008, h - 2 * fw - 0.12], "cv")
            return p
    p.box([0, 0.003, h / 2], [w - 2 * fw, depth - 0.006, h - 2 * fw], "cv")
    return p


def picture_light(M, w):
    p = core.Parts()
    p.mat("m", **M.metal("brass"))
    p.mat("e", **M.emit(3000, 12.0))
    p.box([0, -0.07, 0.03], [w, 0.05, 0.03], "m")
    p.box([0, -0.07, 0.012], [w - 0.02, 0.03, 0.006], "e")
    p.box([0, -0.02, 0.03], [0.03, 0.1, 0.02], "m")
    return p


def plinth(M, w, h, col="#f5f5f3"):
    p = core.Parts()
    p.mat("p", **M.paint(col, 0.5))
    p.box([0, 0, h / 2], [w, w, h], "p")
    return p


def vitrine(M, w, d, h, base_col="#f5f5f3"):
    p = core.Parts()
    p.mat("b", **M.paint(base_col, 0.5))
    p.mat("g", **M.glass())
    p.mat("m", **M.metal())
    p.box([0, 0, 0.45], [w, d, 0.9], "b")
    p.box([0, 0, 0.9 + (h - 0.9) / 2], [w - 0.01, d - 0.01, h - 0.9], "g")
    p.box([0, 0, h - 0.006], [w, d, 0.012], "m")
    return p


def partition(M, L, h, col, t=0.14):
    p = core.Parts()
    p.mat("p", **M.paint(col, 0.6))
    p.mat("k", **M.paint("#2a2a2a", 0.6))
    p.box([0, 0, 0.03 + (h - 0.03) / 2], [L, t, h - 0.03], "p")
    for sx in (-L / 2 + 0.25, L / 2 - 0.25):
        p.box([sx, 0, 0.015], [0.5, 0.5, 0.03], "k")
    return p


def bench(M, P, L, d=0.42, h=0.45, uph=False, legs="wood"):
    p = core.Parts()
    p.mat("t", **(M.fabric(P.textile(0), None) if uph else M.wood()))
    p.mat("l", **(M.metal() if legs == "metal" else M.wood()))
    p.box([0, 0, h - 0.04], [L, d, 0.08 if not uph else 0.1], "t")
    for sx in (-L / 2 + 0.06, L / 2 - 0.06):
        p.box([sx, 0, (h - 0.08) / 2], [0.05, d - 0.06, h - 0.08], "l")
    return p


def curtain(M, w, h, fabric, sheer=False, rod=True):
    p = core.Parts()
    p.mat("c", **fabric)
    p.mat("r", **M.metal())
    pw = w * (0.5 if sheer else 0.3)
    for side in (-1, 1):
        n = 9 if sheer else 7
        for i in range(n):
            x = side * (w / 2 - pw + pw * (i + 0.5) / n)
            p.box([x, 0.0 + (0.012 if i % 2 else 0), h / 2], [pw / n * 1.18, 0.008, h - 0.02], "c",
                  rz=0.55 if i % 2 else -0.55)
    if rod:
        p.cyl([0, -0.02, h + 0.01], 0.012, w + 0.2, "r", ax="x")
    return p


def blinds(M, w, h, mat):
    p = core.Parts()
    p.mat("s", **mat)
    p.mat("k", **M.metal("black"))
    n = int(h / 0.05)
    for i in range(n):
        p.box([0, 0, 0.025 + i * 0.05], [w, 0.045, 0.004], "s", rz=0.0)
    p.box([0, 0, h + 0.02], [w + 0.02, 0.06, 0.04], "k")
    return p


def roman_shade(M, w, h, mat):
    p = core.Parts()
    p.mat("s", **mat)
    drop = h * 0.45
    p.box([0, 0, h - drop / 2], [w, 0.012, drop], "s")
    for k in range(3):
        p.cyl([0, -0.02, h - drop - 0.03 + k * 0.08], 0.04, w, "s", ax="x")
    return p


def shutters(M, w, h, mat):
    p = core.Parts()
    p.mat("w", **mat)
    n = 4 if w > 1.2 else 2
    pw = w / n
    for i in range(n):
        cx = -w / 2 + pw * (i + 0.5)
        for sx in (-pw / 2 + 0.025, pw / 2 - 0.025):
            p.box([cx + sx, 0, h / 2], [0.05, 0.035, h], "w")
        for z in (0.03, h / 2, h - 0.03):
            p.box([cx, 0, z], [pw - 0.06, 0.035, 0.06], "w")
        k = 0.09
        z = 0.1
        while z < h - 0.1:
            if abs(z - h / 2) > 0.05:
                p.box([cx, 0, z], [pw - 0.08, 0.05, 0.012], "w", rz=0.0)
            z += k
    return p


def pendant(M, kind, cct, lit, shade_col="#1c1c1c", drop=0.7, r=0.22):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("s", **(M.paint(shade_col, 0.4) if kind != "glass" else M.glass("#f6efe0")))
    p.mat("e", **(M.emit(min(cct, 3000), 18.0 if lit else 0.0) if lit else M.paint("#f2eee4", 0.3)))
    p.cyl([0, 0, drop / 2 + 0.2], 0.006, drop, "k")
    p.cyl([0, 0, 0.01], 0.05, 0.02, "k")
    if kind == "dome":
        p.cyl([0, 0, 0.16], r, 0.18, "s", r2=0.05, n=28)
        p.sph([0, 0, 0.08], 0.05, "e")
    elif kind == "drum":
        p.cyl([0, 0, 0.14], r, 0.26, "s", n=28)
        p.sph([0, 0, 0.12], 0.05, "e")
    elif kind == "globe":
        p.sph([0, 0, 0.12], r, "s")
        p.sph([0, 0, 0.12], 0.05, "e")
    p.box([0, 0, drop + 0.2 + 0.015], [0.12, 0.12, 0.03], "k")
    return p


def glow_lamp(M, kind, lit, metal="black", shade_col="#f1e4c8", cct=2700, base_col=None, s=4.0):
    p = core.Parts()
    p.mat("k", **M.metal(metal))
    p.mat("s", **(M.emit(cct, s, rgb(shade_col)) if lit else M.fabric(shade_col, "linen", 0.4)))
    if kind == "floor":
        p.cyl([0, 0, 0.015], 0.16, 0.03, "k", n=24)
        p.cyl([0, 0, 0.72], 0.013, 1.38, "k")
        p.cyl([0, 0, 1.46], 0.23, 0.32, "s", r2=0.2, n=28)
    else:
        p.mat("b", **(M.ceramic(base_col) if base_col else M.metal(metal)))
        p.cyl([0, 0, 0.01], 0.075, 0.02, "k", n=20)
        p.sph([0, 0, 0.15], 0.095, "b", sc=(1, 1, 1.25))
        p.cyl([0, 0, 0.3], 0.012, 0.12, "k")
        p.cyl([0, 0, 0.455], 0.17, 0.25, "s", r2=0.14, n=28)
    return p


def hanging_plant(M, seed=0, cord=0.7, pot_col="#f2efe8"):
    p = core.Parts()
    greens = ["#3f6b35", "#4f7f3c", "#5f8f46", "#36592f"]
    for i, g in enumerate(greens):
        p.mat(f"g{i}", rgb=rgb(g), rough=0.75)
    p.mat("c", **M.metal("black"))
    p.mat("p", **M.ceramic(pot_col))
    top = 1.2 + cord
    p.cyl([0, 0, top - cord / 2], 0.004, cord, "c")
    p.cyl([0, 0, 1.13], 0.13, 0.15, "p", r2=0.15, n=24)
    for k in range(7):
        a = 2 * math.pi * (k + 0.5 * rnd(seed, "hp", k).random()) / 7
        p.sph([0.12 * math.cos(a), 0.12 * math.sin(a), 1.24], 0.09, f"g{k % 4}", sc=(1.2, 1.2, 0.8))
    for k in range(6):
        a = 2 * math.pi * (k + 0.3) / 6
        L = 0.35 + 0.45 * rnd(seed, "vine", k).random()
        p.sph([0.15 * math.cos(a), 0.15 * math.sin(a), 1.13 - L / 2], 0.045, f"g{(k + 1) % 4}", sc=(1.0, 1.0, L / 0.09))
    return p


def edison_cluster(M, n=5, lit=True, spread=0.5, drop=0.9, seed=0):
    p = core.Parts()
    r = rnd("edison", seed)
    p.mat("k", **M.metal("black"))
    p.mat("e", **(M.emit(2200, 22.0, base=[1.0, 0.62, 0.25]) if lit else M.glass("#e8c48a")))
    p.box([0, 0, drop + 0.02], [spread * 2 + 0.1, 0.12, 0.04], "k")
    for i in range(n):
        x = -spread + 2 * spread * i / max(1, n - 1)
        dz = r.uniform(0.0, 0.35)
        p.cyl([x, 0, (drop - dz) / 2 + dz + 0.1], 0.005, drop - dz - 0.1, "k")
        p.cyl([x, 0, dz + 0.12], 0.018, 0.04, "k")
        p.sph([x, 0, dz + 0.06], 0.055, "e", sc=(1, 1, 1.35))
    return p


def chandelier(M, metal, lit, r=0.42, tiers=2, drop=0.55):
    p = core.Parts()
    p.mat("m", **M.metal(metal))
    p.mat("e", **(M.emit(2800, 14.0) if lit else M.glass("#f6efe0")))
    p.mat("g", **M.glass("#fbf7ee"))
    p.cyl([0, 0, drop * 0.5 + 0.25], 0.012, drop, "m")
    for t in range(tiers):
        rr = r * (1 - 0.35 * t)
        z = 0.18 + 0.2 * t
        n = 8 - 2 * t
        p.cyl([0, 0, z], 0.03, 0.12, "m")
        for i in range(n):
            a = 2 * PI * i / n + t * 0.3
            x, y = rr * math.cos(a), rr * math.sin(a)
            p.box([x / 2, y / 2, z], [abs(x) + 0.015, abs(y) + 0.015, 0.012], "m")
            p.cyl([x, y, z + 0.04], 0.02, 0.08, "m")
            p.sph([x, y, z + 0.11], 0.035, "e", sc=(1, 1, 1.5))
    p.sph([0, 0, 0.06], 0.07, "g")
    p.box([0, 0, drop + 0.25 + 0.015], [0.14, 0.14, 0.03], "m")
    return p


def downlight(M, cct, s=14.0):
    p = core.Parts()
    p.mat("e", **M.emit(cct, s))
    p.mat("r", **M.paint("#f0f0f0", 0.4))
    p.cyl([0, 0, 0.006], 0.07, 0.012, "r", n=20)
    p.cyl([0, 0, 0.004], 0.055, 0.008, "e", n=20)
    return p


def cove(M, L, cct, s=10.0):
    p = core.Parts()
    p.mat("e", **M.emit(cct, s))
    p.box([0, 0, 0.01], [L, 0.03, 0.02], "e")
    return p


def skin(mat, w, h, t=0.012):
    p = core.Parts()
    p.mat("s", **mat)
    p.box([0, 0, h / 2], [w, t, h], "s")
    return p


def floor_skin(mat, w, d, t=0.004):
    p = core.Parts()
    p.mat("s", **mat)
    p.box([0, 0, t / 2], [w, d, t], "s")
    return p


def panel_grid(M, w, h, cols, nx, nz, depth=0.05, gap=0.03, mat_fn=None):
    p = core.Parts()
    for i, c in enumerate(cols):
        p.mat(f"p{i}", **(mat_fn(c) if mat_fn else M.paint(c)))
    pw, ph = (w - gap * (nx + 1)) / nx, (h - gap * (nz + 1)) / nz
    for i in range(nx):
        for j in range(nz):
            p.box([-w / 2 + gap + pw / 2 + i * (pw + gap), 0, gap + ph / 2 + j * (ph + gap)], [pw, depth, ph],
                  f"p{(i * 7 + j * 3) % len(cols)}")
    return p


def slats(M, w, h, tone=None, pitch=0.09, sw=0.045, depth=0.045):
    p = core.Parts()
    p.mat("w", **M.wood(tone, 0.8))
    p.mat("b", **M.paint("#1a1a1a", 0.9))
    p.box([0, 0.015, h / 2], [w, 0.01, h], "b")
    n = int(w / pitch)
    for i in range(n):
        p.box([-w / 2 + pitch * (i + 0.5), -0.005, h / 2], [sw, depth, h], "w")
    return p


def green_wall(M, w, h, seed=0):
    p = core.Parts()
    r = rnd("green", seed)
    greens = ["#2f5a2a", "#3f7a33", "#58913f", "#2a4a2e", "#6aa04a", "#47703a"]
    for i, c in enumerate(greens):
        p.mat(f"g{i}", **M.paint(c, 0.75))
    p.mat("b", **M.paint("#2b2f2a", 0.9))
    p.box([0, 0.03, h / 2], [w, 0.02, h], "b")
    nx, nz = int(w / 0.16), int(h / 0.16)
    for i in range(nx):
        for j in range(nz):
            x = -w / 2 + 0.08 + i * (w - 0.16) / max(1, nx - 1) + r.uniform(-0.03, 0.03)
            z = 0.08 + j * (h - 0.16) / max(1, nz - 1) + r.uniform(-0.03, 0.03)
            p.sph([x, -0.02, z], r.uniform(0.07, 0.11), f"g{r.randrange(len(greens))}", sc=(1.2, 0.55, 1.0))
    return p


def cubbies(M, w, h, cols, d=0.35, n=3, seed=0, frame=None):
    p = core.Parts()
    p.mat("f", **(frame or M.paint("#f4f4f2", 0.5)))
    for i, c in enumerate(cols):
        p.mat(f"b{i}", **M.fabric(c, "cotton", 0.4))
    m = max(2, round(w / 0.36))
    cw, chh = w / m, h / n
    for i in range(m + 1):
        p.box([-w / 2 + i * cw, 0, h / 2], [0.02, d, h], "f")
    for j in range(n + 1):
        p.box([0, 0, j * chh + 0.01], [w + 0.02, d, 0.02], "f")
    p.box([0, d / 2 - 0.005, h / 2], [w, 0.01, h], "f")
    r = rnd("cubby", seed)
    for i in range(m):
        for j in range(n):
            if r.random() < 0.7:
                p.box([-w / 2 + (i + 0.5) * cw, -0.02, j * chh + 0.02 + (chh - 0.08) / 2],
                      [cw - 0.06, d - 0.08, chh - 0.08], f"b{(i + j) % len(cols)}")
    return p


def board(M, w, h, kind="chalk"):
    p = core.Parts()
    p.mat("b", **M.paint("#23392e" if kind == "chalk" else "#f8f8f8", 0.85 if kind == "chalk" else 0.2))
    p.mat("f", **M.wood("mid"))
    p.mat("c", **M.paint("#e8e8e0" if kind == "chalk" else "#2d4f9a", 0.9))
    p.box([0, 0, h / 2], [w, 0.02, h], "f")
    p.box([0, -0.006, h / 2], [w - 0.06, 0.02, h - 0.06], "b")
    for k in range(5):
        p.box([-w / 4 + (k % 3) * 0.12, -0.018, h * (0.3 + 0.12 * k)], [0.25 + 0.05 * k, 0.003, 0.012], "c")
    return p


def screen(M, w, h, cols, seed, lit=True):
    p = core.Parts()
    p.mat("k", **{"rgb": [0.02, 0.02, 0.02], "rough": 0.2})
    p.mat("s", pat={"kind": "mural", "cols": [rgb(c) for c in cols], "tile": [w, h], "seed": seed}, emit=2.5 if lit else 0,
          rough=0.3)
    p.box([0, 0, h / 2], [w, 0.04, h], "k")
    p.box([0, -0.021, h / 2], [w - 0.04, 0.003, h - 0.04], "s")
    return p


def window_seat(M, P, w, d=0.5, h=0.45):
    p = core.Parts()
    p.mat("b", **M.wood())
    p.mat("c", **M.fabric(P.textile(0), None))
    p.mat("q", **M.fabric(P.textile(1), "cotton"))
    p.box([0, 0, (h - 0.08) / 2], [w, d, h - 0.08], "b")
    p.box([0, 0, h - 0.04], [w - 0.02, d - 0.02, 0.08], "c")
    for sx in (-w / 2 + 0.3, w / 2 - 0.3):
        p.box([sx, d / 2 - 0.1, h + 0.17], [0.42, 0.14, 0.34], "q", rz=0.0)
    return p


def banquette(M, P, L1, L2, d=0.55, h=0.45, back=0.5):
    p = core.Parts()
    p.mat("b", **M.wood())
    p.mat("c", **M.fabric(P.textile(0), None))
    p.box([0, 0, (h - 0.08) / 2], [L1, d, h - 0.08], "b")
    p.box([0, 0, h - 0.04], [L1, d, 0.08], "c")
    p.box([0, d / 2 - 0.06, h + back / 2], [L1, 0.12, back], "c")
    x2 = -L1 / 2 + d / 2
    y2 = d / 2 - L2 / 2
    p.box([x2, y2 - d / 2, (h - 0.08) / 2], [d, L2 - d, h - 0.08], "b")
    p.box([x2, y2 - d / 2, h - 0.04], [d, L2 - d, 0.08], "c")
    p.box([-L1 / 2 + 0.06, y2 - d / 2, h + back / 2], [0.12, L2 - d, back], "c")
    return p


def sofa_proc(M, P, shape="U", w=3.0, d=2.4, seat_d=0.9, h=0.78, col=None):
    p = core.Parts()
    p.mat("f", **M.fabric(col or P.textile(0), None, 0.5))
    p.mat("q", **M.fabric(hexmix(col or P.textile(0), "#ffffff", 0.25), None, 0.5))
    p.mat("l", **M.paint("#1b1b1b", 0.5))
    sh, bh = 0.42, h


    p.mat("p1", **M.fabric(soft_col(P.textile(1)), None, 0.3))
    p.mat("p2", **M.fabric(soft_col(P.textile(2)), None, 0.3))
    pil = []

    def run(x0, y0, x1, y1, back_side):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        sx, sy = abs(x1 - x0), abs(y1 - y0)
        p.rbox([cx, cy, 0.04 + (sh - 0.04) / 2], [sx, sy, sh - 0.04], "f", r=0.045)
        if back_side == "+y":
            p.rbox([cx, y1 - 0.11, sh + (bh - sh) / 2], [sx, 0.22, bh - sh], "f", r=0.06)
            pil.extend([(x0 + 0.42, y1 - 0.29, 0.0), (x1 - 0.42, y1 - 0.29, 0.0)])
        elif back_side == "-x":
            p.rbox([x0 + 0.11, cy, sh + (bh - sh) / 2], [0.22, sy, bh - sh], "f", r=0.06)
            pil.append((x0 + 0.29, cy, math.pi / 2))
        elif back_side == "+x":
            p.rbox([x1 - 0.11, cy, sh + (bh - sh) / 2], [0.22, sy, bh - sh], "f", r=0.06)
            pil.append((x1 - 0.29, cy, math.pi / 2))
    if shape in ("straight", "loveseat"):
        run(-w / 2, -seat_d / 2, w / 2, seat_d / 2, "+y")
        for sx in (-w / 2 + 0.09, w / 2 - 0.09):
            p.box([sx, 0, 0.3], [0.18, seat_d, 0.6], "f")
        n = 2 if shape == "loveseat" else 3
        for i in range(n):
            p.box([-w / 2 + 0.18 + (w - 0.36) * (i + 0.5) / n, seat_d / 2 - 0.32, sh + 0.2],
                  [(w - 0.36) / n - 0.03, 0.18, 0.36], "q")
        d = seat_d
    elif shape == "L":
        run(-w / 2, d / 2 - seat_d, w / 2, d / 2, "+y")
        run(-w / 2, -d / 2, -w / 2 + seat_d, d / 2 - seat_d, "-x")
    else:
        run(-w / 2, d / 2 - seat_d, w / 2, d / 2, "+y")
        run(-w / 2, -d / 2, -w / 2 + seat_d, d / 2 - seat_d, "-x")
        run(w / 2 - seat_d, -d / 2, w / 2, d / 2 - seat_d, "+x")
    for (x, y) in ((-w / 2 + 0.05, -d / 2 + 0.05), (w / 2 - 0.05, -d / 2 + 0.05), (-w / 2 + 0.05, d / 2 - 0.05),
                   (w / 2 - 0.05, d / 2 - 0.05)):
        p.box([x, y, 0.02], [0.05, 0.05, 0.04], "l")
    for i, (x, y, rz) in enumerate(pil):
        p.rbox([x, y, sh - 0.02 + 0.2], [0.44, 0.14, 0.4], "p1" if i % 2 == 0 else "p2", r=0.065, rz=rz, seg=4)
    return p


def soft_col(h, lo=0.22):
    return hexmix(h, "#f2efe9", 0.35) if lum(rgb(h)) < lo else h


def floor_cushion6(M, col, kind=None, stack=1, w=0.64, h=0.12):
    p = core.Parts()
    c = soft_col(col)
    p.mat("c", **M.fabric(c, kind, 0.35))
    p.mat("t", **M.fabric(hexmix(c, "#202020", 0.3), kind, 0.35))
    z = 0.0
    for i in range(stack):
        ww = w - 0.04 * i
        p.rbox([0, 0, z + h / 2], [ww, ww, h], "c", r=0.05, seg=4)
        z += h - 0.012
    p.sph([0, 0, z + 0.006], 0.024, "t", sc=(1, 1, 0.45), sm=True)
    return p


def pouf6(M, col, kind=None, shape="round", r=0.26, h=0.42):
    p = core.Parts()
    c = soft_col(col)
    p.mat("c", **M.fabric(c, kind, 0.3))
    if shape == "round":
        p.cyl([0, 0, h / 2], r, h - 0.12, "c", n=40, sm=True)
        p.sph([0, 0, h - 0.06], r, "c", sc=(1, 1, 0.24), sm=True)
        p.sph([0, 0, 0.06], r, "c", sc=(1, 1, 0.24), sm=True)
        p.sph([0, 0, h - 0.002], 0.03, "c", sc=(1, 1, 0.3), sm=True)
    else:
        p.mat("l", **M.wood("dark", wash=False))
        w = 2 * r
        p.rbox([0, 0, 0.08 + (h - 0.08) / 2], [w, w, h - 0.08], "c", r=0.06, seg=4)
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.cyl([sx * (w / 2 - 0.06), sy * (w / 2 - 0.06), 0.045], 0.018, 0.09, "l", r2=0.022, n=16)
    return p


def pillow6(M, col, w=0.44, h=0.42, t=0.14, kind=None):
    p = core.Parts()
    p.mat("c", **M.fabric(soft_col(col), kind, 0.3))
    p.rbox([0, 0, h / 2], [w, t, h], "c", r=0.065, seg=4)
    return p


def floor_cushions(M, P, n=4, seed=0):
    p = core.Parts()
    r = rnd("cush", seed)
    for i in range(3):
        p.mat(f"c{i}", **M.fabric(P.textile(i), None, 0.4))
    return p


def tent(M, P, r=0.6, h=1.6):
    p = core.Parts()
    p.mat("c", **M.fabric(hexmix(P.textile(1), "#f4efe6", 0.5), "cotton"))
    p.mat("w", **M.wood("light"))
    p.cyl([0, 0, h / 2], r, h, "c", r2=0.03, n=6)
    for a in range(4):
        x, y = 0.25 * math.cos(a * PI / 2 + 0.4), 0.25 * math.sin(a * PI / 2 + 0.4)
        p.cyl([x * 0.2, y * 0.2, h + 0.1], 0.012, 0.25, "w")
    return p


def niche_wall(M, w, h, d, wall_mat, items_cols, seed=0):
    p = core.Parts()
    p.mat("w", **wall_mat)
    p.mat("n", **M.paint("#e9e6e0", 0.5))
    for i, c in enumerate(items_cols):
        p.mat(f"i{i}", **M.ceramic(c))
    nh, nw = 0.42, w - 0.3
    z1, z2 = 1.0, 1.55
    p.box([0, 0, z1 / 2], [w, d, z1], "w")
    p.box([0, 0, (z1 + nh) + (z2 - z1 - nh) / 2], [w, d, z2 - z1 - nh], "w")
    p.box([0, 0, (z2 + nh) + (h - z2 - nh) / 2], [w, d, h - z2 - nh], "w")
    for z in (z1, z2):
        p.box([-w / 2 + 0.075, 0, z + nh / 2], [0.15, d, nh], "w")
        p.box([w / 2 - 0.075, 0, z + nh / 2], [0.15, d, nh], "w")
        p.box([0, d / 2 - 0.02, z + nh / 2], [nw, 0.04, nh], "n")
        for k in range(3):
            p.cyl([-nw / 3 + k * nw / 3, -0.02, z + 0.08 + 0.01 * k], 0.035, 0.16 + 0.02 * k, f"i{k % len(items_cols)}", n=14)
    return p


def shelf_wall(M, w, n, acc, seed, zgap=0.38, d=0.24, mat=None, books=True, brackets=False):
    p = core.Parts()
    r = rnd("wshelf", seed)
    p.mat("s", **(mat or M.wood()))
    cols = book_mats(p, M, acc, r)
    p.mat("o", **M.ceramic(acc[0] if acc else "#cccccc"))
    for j in range(n):
        z = j * zgap
        p.box([0, 0, z + 0.015], [w, d, 0.03], "s")
        if brackets:
            p.mat("k", **M.metal("black"))
            for sx in (-w / 2 + 0.15, w / 2 - 0.15):
                p.box([sx, d / 2 - 0.1, z - 0.06], [0.02, 0.2, 0.12], "k")
        if books:
            books_row(p, -w / 2 + 0.02, w * r.uniform(0.0, 0.25), 0, z + 0.03, d, zgap - 0.06, cols, r)
            p.cyl([w / 2 - 0.15, 0, z + 0.03 + 0.08], 0.05, 0.16, "o", r2=0.035, n=16)
    return p


def table_proc(M, w, d, h=0.75, top=None, legs=None, round_=False):
    p = core.Parts()
    p.mat("t", **(top or M.wood()))
    p.mat("l", **(legs or M.wood()))
    if round_:
        p.cyl([0, 0, h - 0.02], w / 2, 0.04, "t", n=32)
        p.cyl([0, 0, (h - 0.04) / 2], 0.05, h - 0.04, "l")
        p.cyl([0, 0, 0.015], 0.25, 0.03, "l")
    else:
        p.box([0, 0, h - 0.02], [w, d, 0.04], "t")
        for sx in (-w / 2 + 0.05, w / 2 - 0.05):
            for sy in (-d / 2 + 0.05, d / 2 - 0.05):
                p.box([sx, sy, (h - 0.04) / 2], [0.045, 0.045, h - 0.04], "l")
    return p


def carrel(M, w=1.1, d=0.62, h=0.75, ph=1.25):
    p = core.Parts()
    p.mat("t", **M.wood())
    p.mat("p", **M.paint("#5d6b73", 0.8))
    p.box([0, 0, h - 0.02], [w, d, 0.04], "t")
    for sx in (-w / 2 + 0.015, w / 2 - 0.015):
        p.box([sx, 0, ph / 2], [0.03, d, ph], "p")
    p.box([0, d / 2 - 0.015, (ph + h) / 2], [w, 0.03, ph - h], "p")
    p.box([0, d / 2 - 0.1, h / 2], [w - 0.04, 0.02, h - 0.04], "t")
    return p


def mag_rack(M, P, w=0.5, h=0.9):
    p = core.Parts()
    p.mat("w", **M.wood())
    for i, c in enumerate(P.acc):
        p.mat(f"m{i}", **M.paint(c, 0.4))
    p.box([0, 0.08, h / 2], [w, 0.03, h], "w")
    for j, z in enumerate((0.25, 0.55, 0.85)):
        p.box([0, -0.03, z - 0.12], [w, 0.2, 0.02], "w")
        p.box([0, -0.12, z - 0.07], [w, 0.015, 0.1], "w")
        for k in range(3):
            p.box([-w / 3 + k * w / 3, -0.05, z - 0.01], [w / 3 - 0.03, 0.01, 0.24], f"m{(j + k) % len(P.acc)}", rz=0.0)
    return p


class Room:
    def __init__(self, P, rest=False):
        self.P = P
        self.rest_on_parts = rest
        self.M = Mats(P)
        self.sh = core.SHELLS[P.room]
        self.W, self.D, self.H = self.sh["W"], self.sh["D"], self.sh["H"]
        self.objs: list = []
        self.tops: list = []
        self.dropped: list = []
        self.ko = core.keepouts(self.sh)
        self.used: set = set()
        self.count: dict = {}

    def nid(self, base):
        self.count[base] = self.count.get(base, 0) + 1
        return f"{base}_{self.count[base]}"


    def conflict(self, o):
        if not core.inside(self.sh, o):
            return "outside"
        lay = o.get("layer")
        if lay not in ("skin", "floor", "ceiling") and not o.get("ko_ok"):
            for k in self.ko:
                if core.overlap(o, k, 0.01):
                    return k["id"]
        if lay in ("floor", "ceiling"):
            return None
        for b in self.objs:
            lb = b.get("layer")
            if lb in ("floor", "ceiling") or (lay == "skin") != (lb == "skin"):
                continue
            if o.get("on") == b["id"] or b.get("on") == o["id"] or o["id"] in b.get("nest", ()) or \
                    b["id"] in o.get("nest", ()):
                continue
            if core.overlap(o, b, 0.01):
                return b["id"]
        return None

    def put(self, o, top=None, why=""):
        if o is None:
            return None
        c = self.conflict(o)
        if c:
            self.dropped.append(f"{o['id']}:{c}{':' + why if why else ''}")
            return None
        self.objs.append(o)
        if top:
            self.tops.append(dict(top, id=o["id"]))
        if str(o.get("asset", "")).startswith("ps2:") is False:
            self.used.add(o["asset"])
        return o

    def first(self, cands):
        for o in cands:
            if o is not None and not self.conflict(o):
                return self.put(o)
        if cands:
            self.dropped.append(f"{cands[0]['id'] if cands[0] else '?'}:no_valid_position")
        return None


    def wall_xy(self, wall, s, depth, gap=0.01):
        return core.on_wall(self.sh, wall, s, depth, gap)

    def wall_len(self, wall):
        return self.W if wall in (0, 2) else self.D


    def proc(self, parts, base, typ, x, y, yaw, z=0.0, **kw):
        o = parts.to_object(self.nid(base), typ, round(x, 4), round(y, 4), round(yaw, 5), round(z, 4), **kw)
        return self.rest(o)

    def rest(self, o):
        if o is None or not self.rest_on_parts or not o.get("on") or \
                o.get("placement") in ("wall_mounted", "ceiling") or o.get("layer") in ("skin", "floor", "ceiling"):
            return o
        sup = next((b for b in self.objs if b["id"] == o["on"]), None)
        if sup is not None:
            o["z"] = core.rest_z(sup, o)
        return o

    def proc_wall(self, parts, base, typ, wall, s, z=0.0, gap=0.01, **kw):
        lo, hi = parts.bbox()
        x, y, yaw = self.wall_xy(wall, s, hi[1] - lo[1], gap)
        return self.proc(parts, base, typ, x, y, yaw, z, **kw)


    def pick(self, t, slot=None, w=None, d=None, h=None, uniq=True, k=0, extra=None):
        cands = []
        jp = self.P.jev_assets.get(slot) if slot else None
        prefs = self.P.prefs(t)
        for a in core.pool(t):
            if uniq and a["uid"] in self.used:
                continue
            if w and not (w[0] <= a["size_w_m"] <= w[1]):
                continue
            if d and not (d[0] <= a["size_d_m"] <= d[1]):
                continue
            if h and not (h[0] <= a["size_h_m"] <= h[1]):
                continue
            s = core.asset_score(a, prefs) + STYLE_W * self.P.style_bonus(t, a["uid"])
            if jp is not None:
                s += 1.5 * math.log(jp.get(a["uid"], 0.0) + 0.002)
            if extra:
                s += extra(a)
            tie = int(hashlib.md5(f"{self.P.seed}:{a['uid']}".encode()).hexdigest()[:6], 16) / 16 ** 6 * 1e-3
            cands.append((s + tie, a))
        cands.sort(key=lambda x: -x[0])
        if not cands:
            return None
        return cands[min(k, len(cands) - 1)][1]

    def aobj(self, a, base, x, y, yaw, z=0.0, scale=1.0, role=None, **kw):
        if a is None:
            return None
        o = {"id": self.nid(base), "asset": a["uid"], "type": a["type"], "x": round(x, 4), "y": round(y, 4),
             "z": round(z, 4), "yaw": round(yaw, 5),
             "size": [round(a["size_w_m"] * scale, 4), round(a["size_d_m"] * scale, 4), round(a["size_h_m"] * scale, 4)]}
        t = self.P.tint_for(a, role)
        if t:
            o["hsv_tint"] = t
        o.update(kw)
        return self.rest(o)

    def fit_scale(self, a, w=None, d=None, h=None, lo=0.75, hi=1.25):
        s = []
        for lim, dim in ((w, a["size_w_m"]), (d, a["size_d_m"]), (h, a["size_h_m"])):
            if lim:
                s.append(lim / max(dim, 1e-3))
        sc = min(s) if s else 1.0
        return max(lo, min(hi, sc))

    def asset_wall(self, a, base, wall, s, gap=0.02, scale=1.0, z=0.0, role=None, **kw):
        if a is None:
            return None
        x, y, yaw = self.wall_xy(wall, s, a["size_d_m"] * scale, gap)
        return self.aobj(a, base, x, y, yaw, z, scale, role, **kw)

    def top_of(self, o, inset=0.04, z=None):
        return {"x": o["x"], "y": o["y"], "yaw": o["yaw"], "w": max(0.0, o["size"][0] - 2 * inset),
                "d": max(0.0, o["size"][1] - 2 * inset), "z": o["z"] + o["size"][2] if z is None else z}
