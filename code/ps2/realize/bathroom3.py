from __future__ import annotations

import math

from . import build as B, core, kit3, param_layout as PL, spec3, view
from .living3 import BUILDERS3, _painting
from .rooms import PI, hints, skin_wall, wall_asset

ROOM = "bathroom"
WOOD_FIX = {"acg": "acg:Wood049", "tile": [0.8, 0.8], "rough": 0.45}
YV = 1.5
XT = 1.75
SH_W, SH_D = 1.0, 0.9
TILE_Z = 1.2

TILE = {"White Subway Tile": dict(mat={"acg": "acg:Tiles036", "tile": [0.6, 0.6], "rough": 0.1, "res": 1024}),
        "Large Beige Porcelain": dict(mat={"rgb": B.rgb("#d8c6a4"), "rough": 0.25}, joints=(0.6, 0.6, "#a08e6e")),
        "White Marble": dict(mat={"acg": "acg:Marble012", "tile": [1.2, 1.2], "tint": [0.0, 0.8, 1.15], "rough": 0.08,
                                  "res": 1024}),
        "Patterned Cement Tile": dict(mat={"pat": {"kind": "encaustic", "cols": [B.rgb(c) for c in
                                                   ("#efe8da", "#1f3b5a", "#c0603a", "#1f3b5a")],
                                           "tile": [0.4, 0.4], "n": 2}, "rough": 0.5}),


        "Smooth Concrete": dict(mat={"acg": "acg:Concrete016", "tile": [0.8, 0.8], "tint": [0.0, 0.2, 0.78], "rough": 0.6,
                                     "res": 1024})}


WALL_B = dict(spec3.WALL, Charcoal="#1f2022", Terracotta="#5c3115")
FLOOR_B = {"Large Pale Tiles": dict(surface="acg:WoodFloor044", tiles=True),
           "Black-and-White Checkerboard": dict(surface="acg:WoodFloor044", bproc="checker"),


           "Small Hexagon Mosaic": dict(surface="acg:WoodFloor044", bproc="hex"),
           "Wood-look Planks": dict(surface="acg:WoodFloor044"),
           "Polished Concrete": dict(surface="acg:Concrete030"),
           "Terrazzo": dict(surface="acg:Terrazzo013")}
VANITY = {"Floating Double Vanity": dict(kind="floating", w=1.14, basins=2), "Washstand on Legs": dict(kind="washstand", w=0.8, basins=1),
          "Wall-Hung Console": dict(kind="console3", w=1.1, basins=1), "Built-In Vanity Cabinet": dict(kind="builtin", w=1.14, basins=1),
          "Pedestal Sink": dict(kind="pedestal", w=0.55, basins=1)}
SHOWER = {"Frameless Glass Walk-in": dict(kind="walkin"), "Black-Framed Glass Enclosure": dict(kind="framed"),
          "Bathtub with Curtain": dict(kind="tub"), "Open Shower with Bench": dict(kind="open_bench")}
STORAGE = {"Tall Closed Cabinet": dict(kind="tall"), "Open Towel Shelves": dict(kind="shelves"), "Wall Niches": dict(kind="niches"),
           "Over-Toilet Cabinet": dict(kind="over"), "No Extra Storage": dict(kind="none")}

MIRROR = {"Oversized Full Wall": dict(kind="full", w=1.15, h=None), "Antique Ornate Frame": dict(kind="ornate", w=0.74, h=0.92),
          "Tri-Fold Medicine Cabinet": dict(kind="trifold", w=0.8, h=0.7), "Asymmetrical Cluster": dict(kind="cluster", w=0.75, h=0.7)}


CLUSTER = (("round", 0.26, -0.17, 0.0), ("rect", (0.26, 0.46), 0.29, 0.0), ("round", 0.13, 0.29, 0.52))
_N = spec3.NIGHT
LIGHT_B = {"Bright Daylight": dict(spec3.LIGHT3["Bright Daylight"], hdri="reading_room", ev=0.3),


           "Cool Bright Overhead": dict(spec3.LIGHT3["Cool Bright Overhead"], cct=5600, wb_r=0.0, ev=-0.3, fx=["b_spots"]),
           "Mirror Sconces": dict(cct=3000, W=80, win=0, wcct=6500, lamps=True, fx=["b_sconces"], hdri="fireplace", hdri_s=0.3,
                                  ev=0.5, backdrop=_N),


           "Bare Bulb Pendants": dict(cct=3000, W=80, win=0, wcct=6500, lamps=True, fx=["b_bulbs"], hdri="fireplace",
                                      hdri_s=0.3, ev=0.1, wb_r=0.1, backdrop=_N),
           "Hidden Strip Glow": dict(cct=2700, W=80, win=0, wcct=6500, lamps=False, fx=["b_cove"], hdri="fireplace",
                                     hdri_s=0.3, ev=0.5, backdrop=_N)}


WINDOW_B = {"Frosted Glass": dict(kind="blinds", own="frosted"), "Stained Glass": dict(kind="blinds", own="stained"),
            "Bamboo Roman Shade": dict(kind="blinds", own="roman"), "Venetian Blinds": dict(kind="blinds", metal="steel"),
            "Wooden Shutters": dict(kind="shutters", col="#f3f1ec")}
DECOR_B = {"Bare Surfaces": dict(theme="bare", n=0, art=0, cats={}, bare=True),
           "Potted Plants": dict(theme="b_plants", n=0, art=0, cats={}), "Framed Prints": dict(theme="b_prints", n=0, art=0, cats={}),
           "Woven Baskets": dict(theme="b_baskets", n=0, art=0, cats={}), "Ceramic Vessels": dict(theme="b_vessels", n=0, art=0, cats={})}

spec3.SPEC[ROOM] = {"wall_tile": ("btile", TILE), "wall_color": ("wallcol", WALL_B), "flooring_type": ("floor3", FLOOR_B),
                    "vanity_layout": ("bvan", VANITY), "shower_configuration": ("bshower", SHOWER),
                    "storage_solution": ("bsto", STORAGE), "mirror_type": ("bmirror", MIRROR),
                    "lighting_scheme": ("light3", LIGHT_B), "window_treatment": ("window3", WINDOW_B),
                    "decor_theme": ("decor3", DECOR_B)}
spec3.JEV_ALIAS[ROOM] = {}
spec3.ROOM_FIXED[ROOM] = {"fstyle": ("Fixed", spec3.KIT_FIXED), "uphol": ("Fixed", spec3.UPH_FIXED), "fwall": ("None", None)}
spec3.EXPOSURE[ROOM] = 0.4


def joints(w, h, pw, ph, col, lw=0.008):
    p = core.Parts()
    p.mat("j", **{"rgb": B.rgb(col), "rough": 0.6})
    nx, nz = max(1, round(w / pw)), max(1, round(h / ph))
    for i in range(nx + 1):
        p.box([min(max(-w / 2 + i * w / nx, -w / 2 + lw / 2), w / 2 - lw / 2), -0.002, h / 2], [lw, 0.004, h], "j")
    for k in range(1, nz):
        p.box([0, -0.002, k * h / nz], [w, 0.004, lw], "j")
    return p


def console3(M, w, d=0.5, ch=0.86):
    p = core.Parts()
    p.mat("t", **{"rgb": B.rgb("#ece9e2"), "rough": 0.2})
    p.mat("c", **M.ceramic())
    p.mat("m", **M.metal("chrome"))
    p.box([0, 0, ch - 0.035], [w, d, 0.07], "t")
    p.cyl([0, -0.02, ch + 0.07], 0.2, 0.14, "c", r2=0.21, n=28)
    p.cyl([0, d / 2 - 0.08, ch + 0.16], 0.014, 0.32, "m")
    p.box([0, d / 2 - 0.16, ch + 0.31], [0.02, 0.16, 0.02], "m")
    return p


def towel_shelves(M, w, h, d, wood=None):
    p = core.Parts()
    p.mat("w", **(wood or WOOD_FIX))
    for i, c in enumerate(("#f4f2ec", "#9fb4c0", "#e8dccb")):
        p.mat(f"t{i}", **M.fabric(c, "cotton", 0.3))
    p.mat("b", **M.ceramic("#f2efe8"))
    p.mat("g", **{"rgb": [0.55, 0.7, 0.62], "rough": 0.05, "trans": 0.5})
    for sx in (-w / 2 + 0.015, w / 2 - 0.015):
        p.box([sx, 0, h / 2], [0.03, d, h], "w")
    n = 5
    for j in range(n):
        z = 0.06 + j * (h - 0.1) / (n - 1)
        p.box([0, 0, z], [w, d, 0.025], "w")
        if j == n - 1:
            continue
        if j % 2 == 0:
            for k in range(3):
                p.rbox([0, 0.0, z + 0.03 + 0.06 * k], [w - 0.1, d - 0.08, 0.055], f"t{(j + k) % 3}", r=0.015, seg=2)
        else:
            for k, x in enumerate((-w / 4, 0.0, w / 4)):
                p.cyl([x, 0, z + 0.1], 0.04, 0.18 + 0.03 * k, "b" if k != 1 else "g", n=14)
    return p


def tall_cabinet(M, w, h, d, front=None, handle="steel", handles=True):
    p = core.Parts()
    p.mat("f", **(front or WOOD_FIX))
    p.mat("g", **{"rgb": [0.05, 0.05, 0.05], "rough": 0.9})
    p.mat("h", **M.metal(handle))
    p.box([0, 0, 0.04], [w - 0.02, d - 0.03, 0.08], "g")
    p.box([0, 0, 0.08 + (h - 0.08) / 2], [w, d, h - 0.08], "f")
    p.box([0, -d / 2 - 0.002, 0.08 + (h - 0.08) * 0.42], [w - 0.01, 0.004, 0.006], "g")
    p.box([0, -d / 2 - 0.002, 0.08 + (h - 0.08) / 2], [0.006, 0.004, h - 0.1], "g")
    for sx in ((-0.05, 0.05) if handles else ()):
        p.box([sx, -d / 2 - 0.018, 0.08 + (h - 0.08) * 0.42 + 0.25], [0.014, 0.02, 0.22], "h")
    return p


def sconce3(M, cct, s=7.0):
    p = core.Parts()
    p.mat("k", **M.metal("chrome"))
    p.mat("e", **M.emit(cct, s, [1.0, 0.9, 0.74]))
    p.box([0, -0.01, 0.1], [0.07, 0.02, 0.2], "k")
    p.cyl([0, -0.06, 0.12], 0.007, 0.08, "k", ax="y")
    p.cyl([0, -0.11, 0.12], 0.055, 0.22, "e", n=24)
    return p


BULB_FIT = 0.2


def bulb3(M, drop):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("b", **M.metal("brass"))
    p.mat("g", **{"rgb": [1.0, 0.66, 0.3], "rough": 0.05, "trans": 0.75, "emit": 0.9, "emit_rgb": B.cct_rgb(1800)})
    p.mat("f", **{"rgb": [1.0, 0.85, 0.55], "emit": 30.0, "emit_rgb": B.cct_rgb(2100), "rough": 0.5})
    r = 0.045
    p.sph([0, 0, r * 1.2], r, "g", sc=(1, 1, 1.2))
    p.cyl([0, 0, r * 1.2], 0.004, 0.045, "f", n=8)
    p.cyl([0, 0, 0.1125], 0.017, 0.025, "g", r2=0.015, n=16)
    p.cyl([0, 0, 0.15], 0.019, 0.05, "b", n=16)
    p.cyl([0, 0, 0.175 + drop / 2], 0.004, drop, "k", n=8)
    p.cyl([0, 0, 0.1875 + drop], 0.05, 0.025, "k", n=24)
    return p


def frosted(M, w, h):
    p = core.Parts()
    p.mat("f", **{"rgb": [0.93, 0.95, 0.97], "rough": 0.22, "trans": 0.85, "emit": 0.3, "emit_rgb": B.cct_rgb(6500)})
    p.box([0, 0, h / 2], [w, 0.012, h], "f")
    return p


def stained3(M, w, h):
    p = core.Parts()
    for k, c, tr, em in (("bl", "#2a4fa0", 0.7, 0.5), ("am", "#d48a22", 0.7, 0.5), ("ru", "#a51f35", 0.7, 0.5),
                         ("pa", "#f0dca0", 0.85, 0.35), ("pb", "#dfe9ef", 0.85, 0.35)):
        p.mat(k, **{"rgb": B.rgb(c), "rough": 0.1, "trans": tr, "emit": em, "emit_rgb": B.rgb(c)})
    p.mat("ld", **M.paint("#2a2a2a", 0.5))
    bw, t, lw, yl = 0.075, 0.008, 0.009, -0.011
    nx, nz = max(2, round((w - 2 * bw) / 0.11)), max(2, round((h - 2 * bw) / 0.11))
    px, pz = (w - 2 * bw) / nx, (h - 2 * bw) / nz
    for sx in (-1, 1):
        for z in (bw / 2, h - bw / 2):
            p.box([sx * (w / 2 - bw / 2), 0, z], [bw, t, bw], "ru")
    for i in range(nx):
        for z in (bw / 2, h - bw / 2):
            p.box([-w / 2 + bw + (i + 0.5) * px, 0, z], [px, t, bw], ("bl", "am")[i % 2])
    for k in range(nz):
        for sx in (-1, 1):
            p.box([sx * (w / 2 - bw / 2), 0, bw + (k + 0.5) * pz], [bw, t, pz], ("bl", "am")[k % 2])
    fx_, fz_ = (w - 2 * bw) / 4, (h - 2 * bw) / 3
    for i in range(4):
        for k in range(3):
            p.box([-w / 2 + bw + (i + 0.5) * fx_, 0, bw + (k + 0.5) * fz_], [fx_, t, fz_], ("pa", "pb")[(i + k) % 2])
    rm = 0.45 * min(fx_, fz_)
    p.cyl([0, -0.006, h / 2], rm, 0.004, "ru", ax="y", n=32)
    p.cyl([0, -0.0085, h / 2], rm * 0.45, 0.002, "am", ax="y", n=24)
    for x in (-w / 2 + lw / 2, w / 2 - lw / 2, -w / 2 + bw, w / 2 - bw):
        p.box([x, yl, h / 2], [lw, 0.006, h], "ld")
    for z in (lw / 2, h - lw / 2, bw, h - bw):
        p.box([0, yl - 0.0005, z], [w, 0.006, lw], "ld")
    for i in (1, 2, 3):
        p.box([-w / 2 + bw + i * fx_, yl, h / 2], [lw, 0.006, h - 2 * bw], "ld")
    for k in (1, 2):
        p.box([0, yl - 0.0005, bw + k * fz_], [w - 2 * bw, 0.006, lw], "ld")
    for i in range(1, nx):
        for z in (bw / 2, h - bw / 2):
            p.box([-w / 2 + bw + i * px, yl, z], [lw, 0.006, bw], "ld")
    for k in range(1, nz):
        for sx in (-1, 1):
            p.box([sx * (w / 2 - bw / 2), yl - 0.0005, bw + k * pz], [bw, 0.006, lw], "ld")
    return p


def hexfloor(M, w, d, F=0.095, g=0.009):
    p = core.Parts()
    p.mat("g", **{"rgb": B.rgb("#3e4144"), "rough": 0.85})
    p.mat("t", **{"rgb": B.rgb("#f3f2ee"), "rough": 0.18})
    p.box([0, 0, 0.002], [w, d, 0.004], "g")
    rc, rt = F / math.sqrt(3), (F - g) / math.sqrt(3)
    half = (F - g) / 2
    j = 0
    while True:
        y = -d / 2 + rt + j * 1.5 * rc
        if y > d / 2 - rt:
            break
        x = -w / 2 + half + (F / 2 if j % 2 else 0.0)
        while x <= w / 2 - half:
            p.cyl([x, y, 0.0065], rt, 0.004, "t", n=6)
            x += F
        j += 1
    return p


def spots3(M, L, n, cct=9000, s=18.0):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("e", **M.emit(cct, s, [0.85, 0.92, 1.0]))
    hh, st = 0.14, 0.10
    p.box([0, 0, hh + st + 0.015], [L, 0.04, 0.03], "k")
    for i in range(n):
        x = -L / 2 + L * (i + 0.5) / n
        p.cyl([x, 0, hh + st / 2], 0.009, st, "k", n=12)
        p.cyl([x, 0, 0.03 + (hh - 0.03) / 2], 0.05, hh - 0.03, "k", n=24)
        p.cyl([x, 0, 0.015], 0.052, 0.03, "e", n=24)
    return p


def mirror3(M, kind, w, h, closed=False):
    p = core.Parts()
    p.mat("mr", **M.mirror())
    p.mat("gd", **M.metal("gold"))
    p.mat("cr", **M.metal("chrome"))
    p.mat("cb", **M.paint("#f2f2f0", 0.4))
    p.mat("gp", **M.paint("#222222", 0.6))
    if kind == "full":
        p.box([0, 0, h / 2], [w, 0.012, h], "mr")
        for (cx, cz, sx, sz) in ((0, 0.006, w, 0.012), (0, h - 0.006, w, 0.012), (-w / 2 + 0.006, h / 2, 0.012, h),
                                 (w / 2 - 0.006, h / 2, 0.012, h)):
            p.box([cx, -0.004, cz], [sx, 0.008, sz], "cr")
    elif kind == "ornate":


        fw = 0.13
        p.mat("ag", **{"rgb": B.rgb("#a8873e"), "metal": 1.0, "rough": 0.4})
        p.mat("dk", **M.paint("#3b2f18", 0.6))
        p.box([0, 0, h / 2], [w - 2 * fw + 0.02, 0.012, h - 2 * fw + 0.02], "mr")

        def band(o, b, dep, back, m_):
            for (cx, cz, sx, sz) in ((0, o + b / 2, w - 2 * o, b), (0, h - o - b / 2, w - 2 * o, b),
                                     (-w / 2 + o + b / 2, h / 2, b, h - 2 * o), (w / 2 - o - b / 2, h / 2, b, h - 2 * o)):
                p.box([cx, back - dep / 2, cz], [sx, dep, sz], m_)
        band(0.0, fw, 0.03, 0.006, "ag")
        band(0.025, 0.06, 0.05, 0.004, "gd")
        band(fw - 0.022, 0.024, 0.04, 0.005, "dk")
        for sx in (-1, 1):
            for z in (fw / 2, h - fw / 2):
                p.sph([sx * (w / 2 - fw / 2), -0.05, z], 0.055, "gd", sc=(1.5, 0.35, 0.55))
                p.sph([sx * (w / 2 - fw / 2), -0.052, z], 0.055, "gd", sc=(0.55, 0.35, 1.5))
        p.sph([0, -0.03, h + 0.06], 0.13, "gd", sc=(1.7, 0.4, 0.75))
        for sx in (-1, 1):
            p.sph([sx * 0.2, -0.03, h + 0.02], 0.06, "ag", sc=(1.5, 0.35, 0.6))
        p.sph([0, -0.03, -0.03], 0.08, "gd", sc=(1.6, 0.4, 0.55))
    else:
        d = 0.15
        p.box([0, d / 2 - 0.005, h / 2], [w, 0.01, h], "cb")
        for (cx, cz, sx, sz) in ((0, 0.01, w, 0.02), (0, h - 0.01, w, 0.02)):
            p.box([cx, 0, cz], [sx, d, sz], "cb")
        for sx in (-w / 2 + 0.01, w / 2 - 0.01, -w / 6, w / 6):
            p.box([sx, 0, h / 2], [0.02, d, h], "cb")
        if not closed:
            for z in (h * 0.36, h * 0.68):
                p.box([w / 3, 0, z], [w / 3 - 0.02, d - 0.02, 0.012], "cb")
            p.mat("b1", **M.ceramic("#2e6a8a"))
            p.mat("b2", **M.ceramic("#c8784e"))
            p.mat("b3", **M.ceramic("#e8dccb"))
            for k, (bx, z, r_, hb) in enumerate(((0.2, 0.36, 0.025, 0.12), (0.27, 0.36, 0.03, 0.09),
                                                 (0.34, 0.36, 0.022, 0.14), (0.22, 0.68, 0.028, 0.1),
                                                 (0.31, 0.68, 0.024, 0.13))):
                p.cyl([bx * w / 0.8, 0.0, h * z + 0.006 + hb / 2], r_, hb, f"b{k % 3 + 1}", n=14)
        dw = w / 3 - 0.012
        for i in ((0, 1, 2) if closed else (0, 1)):
            cx = -w / 3 + i * w / 3
            p.box([cx, -d / 2 - 0.006, h / 2], [dw, 0.012, h - 0.02], "mr")
            p.sph([cx + dw / 2 - 0.03, -d / 2 - 0.016, h * 0.45], 0.012, "cr")
        for gx in ((-w / 6, w / 6) if closed else (-w / 6,)):
            p.box([gx, -d / 2 - 0.004, h / 2], [0.012, 0.004, h - 0.02], "gp")
        if not closed:
            a = math.radians(75)
            hx, hy = w / 2, -d / 2 - 0.006
            p.box([hx - math.cos(a) * dw / 2, hy - math.sin(a) * dw / 2, h / 2], [dw, 0.012, h - 0.02], "mr", rz=a)
    return p


def round_mirror3(M, r, frame=0.022):
    p = core.Parts()
    p.mat("mr", **M.mirror())
    p.mat("fr", **M.metal("black"))
    p.cyl([0, 0.002, r + frame], r + frame, 0.014, "fr", ax="y", n=48)
    p.cyl([0, -0.006, r + frame], r, 0.006, "mr", ax="y", n=48)
    return p


def rect_mirror3(M, w, h, frame=0.022):
    p = core.Parts()
    p.mat("mr", **M.mirror())
    p.mat("fr", **M.metal("black"))
    p.box([0, 0.002, h / 2], [w, 0.014, h], "fr")
    p.box([0, -0.006, h / 2], [w - 2 * frame, 0.006, h - 2 * frame], "mr")
    return p


def roman3(M, w, h):
    p = core.Parts()
    p.mat("s", **{"acg": "acg:Wicker010A", "tile": [0.6, 0.6], "rough": 0.7})
    drop = h * 0.62
    p.box([0, 0, h - drop / 2], [w, 0.012, drop], "s")
    for k in range(3):
        p.cyl([0, -0.025, h - drop - 0.03 + k * 0.075], 0.038, w, "s", ax="x")
    return p


def basket3(M, r, h, i):
    p = core.Parts()
    p.mat("b", **{"acg": ("acg:Wicker005", "acg:Wicker010A", "acg:Wicker004")[i % 3], "tile": [0.4, 0.4], "rough": 0.7})
    p.mat("t", **M.fabric(("#f4f2ec", "#9fb4c0", "#e8dccb")[i % 3], "cotton", 0.3))
    p.cyl([0, 0, h / 2], r, h, "b", r2=r * 1.08, n=28)
    p.cyl([0, 0, h + 0.02], r * 0.85, 0.06, "t", ax="x", n=14)
    return p


def vessel3(M, i, big=False):

    glaze = (("#2e4a62", "#a4552f")[i % 2] if big else ("#efe9df", "#b9a07a", "#2e4a62", "#8a8f86", "#d9cbb0")[i % 5])
    p = core.Parts()
    p.mat("v", **M.ceramic(glaze))
    h = (0.8, 0.62)[i % 2] if big else (0.24, 0.3, 0.2)[i % 3]
    r = (0.19, 0.17)[i % 2] if big else (0.08, 0.065, 0.09)[i % 3]
    p.cyl([0, 0, h * 0.42], r, h * 0.84, "v", r2=r * 0.72, n=28, sm=True)
    p.sph([0, 0, h * 0.82], r * 0.78, "v", sc=(1, 1, 0.55), sm=True)
    p.cyl([0, 0, h * 0.95], r * 0.32, h * 0.12, "v", r2=r * 0.42, n=18, sm=True)
    return p


PLANT_FLOOR = ((1.3, 2.72), (0.28, 1.92), (0.26, 1.03))


def pot_plant(M, i, h=0.3):
    p = core.Parts()
    p.mat("p", **M.ceramic(("#f2efe8", "#b8683f", "#7a8c9e")[i % 3]))
    for k, g in enumerate(("#3f6b35", "#4f7f3c", "#5f8f46")):
        p.mat(f"g{k}", rgb=B.rgb(g), rough=0.75)
    p.cyl([0, 0, 0.06], 0.075, 0.12, "p", r2=0.085, n=20)
    for k in range(6):
        import math
        a = 6.283 * k / 6
        p.sph([0.06 * math.cos(a), 0.06 * math.sin(a), 0.12 + h * 0.45], 0.07, f"g{k % 3}", sc=(1, 1, 1.6))
    p.sph([0, 0, 0.12 + h * 0.7], 0.08, "g1", sc=(1, 1, 1.5))
    return p


def mat3(M):
    p = core.Parts()
    p.mat("m", **{"acg": "acg:Wicker010A", "tile": [0.35, 0.35], "rough": 0.8})
    p.box([0, 0, 0.006], [0.8, 0.5, 0.012], "m")
    return p


VAN_VALUES = {"v_kind": ("floating", "washstand", "console", "builtin", "pedestal"),
              "v_w": ("narrow", "standard", "wide"), "v_basins": ("1", "2"), "v_wall": ("left", "back"),
              "v_slot": ("centre", "shower", "far"),
              "v_finish": PL.KIT_VALUES, "v_basin": ("inset", "vessel"),
              "v_bcol": ("white", "black", "copper", "glass", "hex"), "v_metal": ("chrome", "brass", "black")}
SH_VALUES = {"s_kind": ("walkin", "framed", "tub", "bench", "freestanding", "curtain"),
             "s_size": ("compact", "standard", "large"), "s_place": ("back", "left", "window"),
             "s_metal": ("chrome", "black", "brass"), "s_glass": ("clear", "frosted"),
             "s_fabric": ("white", "hex", "clear"), "s_col": ("white", "copper", "hex"), "s_feet": ("claw", "plinth")}
ST_VALUES = {"t_kind": ("tall", "shelves", "niches", "over", "none", "chest", "baskets", "wall_shelves"),
             "t_width": ("narrow", "standard", "wide"), "t_place": ("toilet", "vanity", "free"),
             "t_finish": PL.KIT_VALUES, "t_handle": ("black", "brass", "chrome", "none")}
VAN_GEO, SH_GEO, ST_GEO = tuple(VAN_VALUES)[:5], tuple(SH_VALUES)[:3], tuple(ST_VALUES)[:3]
VAN_LOOK, SH_LOOK, ST_LOOK = tuple(VAN_VALUES)[5:], tuple(SH_VALUES)[3:], tuple(ST_VALUES)[3:]


VAN_RANK, SH_RANK, ST_RANK = ("v_w", "v_basins", "v_wall", "v_slot"), ("s_size", "s_place"), ("t_width", "t_place")
GEO_KEYS = VAN_GEO + SH_GEO + ST_GEO
LAYOUT_VALUES = {k: {**VAN_VALUES, **SH_VALUES, **ST_VALUES}[k] for k in GEO_KEYS}
PRE_V = {"Floating Double Vanity": ("floating", dict(v_kind="floating", v_basins="2")),
         "Washstand on Legs": ("washstand", dict(v_kind="washstand", v_basins="1")),
         "Wall-Hung Console": ("console", dict(v_kind="console", v_basins="1")),
         "Built-In Vanity Cabinet": ("builtin", dict(v_kind="builtin", v_basins="1")),
         "Pedestal Sink": ("pedestal", dict(v_kind="pedestal", v_basins="1"))}
PRE_S = {"Frameless Glass Walk-in": ("walkin", dict(s_kind="walkin")),
         "Black-Framed Glass Enclosure": ("framed", dict(s_kind="framed")),
         "Bathtub with Curtain": ("tub", dict(s_kind="tub")), "Open Shower with Bench": ("bench", dict(s_kind="bench"))}
PRE_T = {"Tall Closed Cabinet": ("tall", dict(t_kind="tall")), "Open Towel Shelves": ("shelves", dict(t_kind="shelves")),
         "Wall Niches": ("niches", dict(t_kind="niches")), "Over-Toilet Cabinet": ("over", dict(t_kind="over")),
         "No Extra Storage": ("none", dict(t_kind="none"))}
_COMMON = dict(v_w="standard", v_wall="left", v_slot="centre", s_size="standard", s_place="back", t_width="standard",
               t_place="toilet")
LAYOUT_PRESET = {f"{a}|{b}|{c}": dict(_COMMON, **va, **sa, **ta) for (a, va) in PRE_V.values()
                 for (b, sa) in PRE_S.values() for (c, ta) in PRE_T.values()}
V_STD = {"floating": 1.14, "washstand": 0.8, "console": 1.1, "builtin": 1.14, "pedestal": 0.55}
ST_W = {"tall": (0.3, 0.36, 0.6), "shelves": (0.3, 0.36, 0.6), "niches": (0.45, 0.6, 0.9), "over": (0.45, 0.6, 0.8),
        "chest": (0.5, 0.7, 1.0), "wall_shelves": (0.5, 0.7, 1.0), "baskets": (1, 2, 3)}
WALL_OF = {"left": 3, "back": 2}
FREE_GAP = 0.12
VIS_Y = 1.0
TOILET_PAD = 0.15
COPPER = {"rgb": [0.72, 0.42, 0.26], "metal": 1.0, "rough": 0.3}


def _vw(kind, w):
    if kind == "pedestal":
        return {"narrow": 0.48, "standard": 0.55, "wide": 0.65}[w]
    return {"narrow": 0.6, "standard": V_STD[kind], "wide": 1.5}[w]


def _sh_dims(kind, size):
    if kind in ("tub", "freestanding"):
        return {"compact": 1.3, "standard": 1.45, "large": 1.7}[size], (0.78 if kind == "tub" else 0.74)
    return {"compact": 0.9, "standard": SH_W, "large": 1.4}[size], SH_D


def _look(P, kind, keys):
    prm = P.kind[kind][2]
    lk = {k: prm[k] for k in keys if k in prm}
    if lk and prm.get("hex"):
        lk["hex"] = prm["hex"]
    return lk or None


def _basin_mat(M, col, hx):
    if col == "black":
        return M.ceramic("#2a2a2a")
    if col == "copper":
        return dict(COPPER)
    if col == "glass":
        return M.glass("#dcebe6")
    return M.ceramic(hx) if col == "hex" and hx else M.ceramic()


def _vanity_piece(R, kind, w, basins):
    P, M = R.P, R.M
    vtop = {"rgb": B.rgb("#ece9e2"), "rough": 0.2}
    lk = _look(P, "bvan", VAN_LOOK)
    if lk is None:
        return console3(M, w) if kind == "console" else B.vanity(M, P, kind, w, basins, WOOD_FIX, vtop, P.seed)
    fin, met = lk.get("v_finish", "fixed"), lk.get("v_metal", "chrome")
    with PL.Kit(P, fin, lk.get("hex"), met):
        front = WOOD_FIX if fin == "fixed" else kit3.mats(P, M)["wood"]
        p = console3(M, w) if kind == "console" else B.vanity(M, P, kind, w, basins, front, vtop, P.seed)
    p.mats["m"] = M.metal(met)
    p.mats["c"] = _basin_mat(M, lk.get("v_bcol", "white"), lk.get("hex"))
    if kind == "console" and fin != "fixed":
        p.mats["t"] = front
    if lk.get("v_basin") == "vessel" and kind in ("floating", "builtin"):
        for bx in ([0.0] if basins == 1 else [-w / 4, w / 4]):
            p.cyl([bx, -0.03, 0.93], 0.2, 0.14, "c", r2=0.21, n=28)
    return p


def shower3(M, P, kind, w, d, lk=None, tile=None, flip=False, h=2.05):
    lk = lk or {}
    f = -1.0 if flip else 1.0
    hx = lk.get("hex")
    p = core.Parts()
    p.mat("m", **M.metal(lk.get("s_metal", "black" if kind == "framed" else "chrome")))
    p.mat("g", **({"rgb": [0.93, 0.95, 0.97], "rough": 0.25, "trans": 0.8} if lk.get("s_glass") == "frosted"
                  else M.glass()))
    p.mat("tr", **(tile or M.ceramic("#e8e8e6")))
    col = lk.get("s_col", "white")
    p.mat("c", **(dict(COPPER) if col == "copper" else M.ceramic(hx) if col == "hex" and hx else M.ceramic()))
    p.mat("in", **M.ceramic("#e4e2dc"))
    fab = lk.get("s_fabric", "white")
    p.mat("cu", **({"rgb": [0.94, 0.96, 0.97], "rough": 0.15, "trans": 0.7} if fab == "clear" else
                   M.fabric(hx if fab == "hex" and hx else "#f1eee8", "linen")))
    if kind == "freestanding":
        claw = lk.get("s_feet", "claw") == "claw"
        zb = 0.14 if claw else 0.1
        p.rbox([0, 0, zb + 0.28], [w, d, 0.56], "c", r=0.14)
        p.rbox([0, 0, zb + 0.555], [w - 0.12, d - 0.12, 0.012], "in", r=0.1)
        if claw:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    p.sph([sx * (w / 2 - 0.16), sy * (d / 2 - 0.12), 0.072], 0.06, "m", sc=(1, 1, 1.2))
        else:
            p.box([0, 0, 0.05], [w - 0.24, d - 0.2, 0.1], "c")
        p.cyl([f * (w / 2 - 0.09), 0, zb + 0.66], 0.014, 0.2, "m")
        p.box([f * (w / 2 - 0.15), 0, zb + 0.76], [0.14, 0.02, 0.02], "m")
        return p
    if kind == "tub":
        p.box([0, 0, 0.29], [w, d, 0.58], "c")
        p.box([0, 0, 0.575], [w - 0.1, d - 0.12, 0.012], "in")
        for i in range(16):
            x = -w / 2 + w * (i + 0.5) / 16 * 0.55
            p.box([f * x, -d / 2 + (0.02 if i % 2 else 0), 1.25], [w / 16 * 0.62, 0.012, 1.5], "cu",
                  rz=0.5 if i % 2 else -0.5)
        p.cyl([0, -d / 2, 2.02], 0.012, w, "m", ax="x")
        p.cyl([f * (w / 2 - 0.2), d / 2 - 0.06, 1.95], 0.1, 0.02, "m")
        return p
    p.box([0, 0, 0.02], [w, d, 0.04], "tr")
    p.cyl([0, d / 2 - 0.25, h - 0.05], 0.13, 0.02, "m")
    p.box([0, d / 2 - 0.12, h - 0.04], [0.025, 0.24, 0.025], "m")
    p.box([0, d / 2 - 0.02, 1.05], [0.06, 0.04, 0.16], "m")
    if kind == "walkin":
        gw = min(0.76, w - 0.3)
        gx = f * (-w / 2 + gw / 2)
        p.box([gx, -d / 2 + 0.01, h / 2 + 0.03], [gw, 0.01, h - 0.06], "g")
        p.box([gx, -d / 2 + 0.01, h + 0.01], [gw, 0.02, 0.02], "m")
        p.box([gx, -d / 2 + 0.35, h + 0.01], [0.02, 0.7, 0.02], "m")
    elif kind == "framed":
        xs = f * (w / 2 - 0.01)
        p.box([0, -d / 2 + 0.01, h / 2 + 0.03], [w, 0.01, h - 0.06], "g")
        p.box([xs, 0, h / 2 + 0.03], [0.01, d, h - 0.06], "g")
        for x in (-w / 2, 0.0, w / 2):
            p.box([x, -d / 2 + 0.01, h / 2 + 0.03], [0.03, 0.03, h - 0.06], "m")
        p.box([xs, 0.0, h / 2 + 0.03], [0.03, 0.03, h - 0.06], "m")
        for z in (0.06, h, h * 0.55):
            p.box([0, -d / 2 + 0.01, z], [w, 0.03, 0.03], "m")
            p.box([xs, 0, z], [0.03, d, 0.03], "m")
        p.box([f * (-w / 2 + w * 0.25), -d / 2 - 0.02, 1.05], [0.02, 0.03, 0.35], "m")
    elif kind == "bench":
        p.box([0, d / 2 - 0.22, 0.24], [w, 0.44, 0.48], "tr")
    else:
        for i in range(12):
            x = -w / 2 + w * (i + 0.5) / 12 * 0.6
            p.box([f * x, -d / 2 + (0.02 if i % 2 else 0), 1.12], [w / 12 * 0.62, 0.012, 1.8], "cu",
                  rz=0.5 if i % 2 else -0.5)
        p.cyl([0, -d / 2, h], 0.012, w, "m", ax="x")
    return p


def chest3(M, w, h, d, front, metal, handles=True):
    p = core.Parts()
    p.mat("f", **front)
    p.mat("g", **{"rgb": [0.03, 0.03, 0.03], "rough": 0.9})
    p.mat("k", **M.metal(metal))
    p.box([0, 0, 0.04], [w - 0.04, d - 0.04, 0.08], "g")
    p.box([0, 0.004, 0.08 + (h - 0.08) / 2], [w, d - 0.008, h - 0.08], "f")
    p.box([0, -d / 2 - 0.001, 0.08 + (h - 0.08) / 2], [w - 0.02, 0.002, h - 0.12], "g")
    rows, cols = 4, max(1, round(w / 0.3))
    fh, fw = (h - 0.12) / rows, w / cols
    for r in range(rows):
        for c in range(cols):
            x, z = -w / 2 + fw * (c + 0.5), 0.1 + fh * (r + 0.5)
            p.box([x, -d / 2 - 0.006, z], [fw - 0.025, 0.008, fh - 0.025], "f")
            if handles:
                p.box([x, -d / 2 - 0.016, z], [0.07, 0.012, 0.014], "k")
    return p


def wall_shelves3(M, w, front, n=3, gap=0.32, d=0.24):
    p = core.Parts()
    p.mat("w", **front)
    for i, c in enumerate(("#f4f2ec", "#9fb4c0", "#e8dccb")):
        p.mat(f"t{i}", **M.fabric(c, "cotton", 0.3))
    p.mat("b", **M.ceramic("#f2efe8"))
    for j in range(n):
        z = j * gap
        p.box([0, 0, z + 0.02], [w, d, 0.04], "w")
        if j % 2 == 0:
            for k in range(2):
                p.rbox([-w / 4, 0, z + 0.07 + 0.06 * k], [w / 2 - 0.08, d - 0.06, 0.055], f"t{(j + k) % 3}", r=0.015,
                       seg=2)
        for k, x in enumerate((w / 8, w / 4 + 0.04, 3 * w / 8 + 0.02)):
            p.cyl([x, 0, z + 0.13], 0.03, 0.18 + 0.02 * k, "b", n=14)
    return p


def _store_piece(R, kind, w, tmat):
    P, M = R.P, R.M
    lk = _look(P, "bsto", ST_LOOK) or {}
    fin, hk = lk.get("t_finish", "fixed"), lk.get("t_handle")
    front = WOOD_FIX
    if fin != "fixed":
        with PL.Kit(P, fin, lk.get("hex")):
            front = kit3.mats(P, M)["wood"]
    met = hk if hk in ("black", "brass", "chrome") else "steel"
    wm = dict(placement="wall_mounted")
    if kind == "tall":
        return tall_cabinet(M, w, 1.9, 0.4, front, met, hk != "none"), "tall_cabinet", "cabinet", 0.0, 0.005, {}
    if kind == "shelves":
        return towel_shelves(M, w, 1.75, 0.36, front), "shelves", "shelf", 0.0, 0.005, {}
    if kind == "niches":
        return (B.niche_wall(M, w, R.H - 0.01, 0.16, tmat, ["#f2efe8", "#9fb4c0", "#c8784e"], P.seed), "niche_wall",
                "wall_niche", 0.0, 0.002, {})
    if kind == "over":
        p = B.wall_cabinets(M, w, "closed", front, depth=0.26, h=0.75, seed=P.seed)
        if hk:
            p.mats["h"] = M.metal(met)
        return p, "wall_cabinet", "cabinet", None, 0.005, wm
    if kind == "chest":
        return chest3(M, w, 0.85, 0.42, front, met, hk != "none"), "chest", "cabinet", 0.0, 0.005, {}
    if kind == "wall_shelves":
        return wall_shelves3(M, w, front), "wall_shelves", "shelf", 1.1, 0.005, wm
    return None


def _first_fit(R, cam, name, make, spots, pad=0.0):
    for (wall, s) in spots:
        n0 = dict(R.count)
        o = make(wall, s)
        if o is not None:
            probe = dict(o, size=[o["size"][0] + 2 * pad] + list(o["size"][1:])) if pad else o
            if not R.conflict(probe) and not PL.hard_fails(R, cam, o, name):
                return R.put(o), (wall, s)
        R.count = n0
    return None, None


def _wall_spots(R, w, walls=(2, 3)):
    out = []
    for wall in walls:
        hi = R.W - 0.05 - w / 2 if wall == 2 else min(R.D - 0.05 - w / 2, R.D - VIS_Y)
        s = 0.05 + w / 2
        while s <= hi + 1e-9:
            out.append((wall, round(s, 3)))
            s += 0.05
    return out


def _place_vanity(R, cam, parts, z, wall, slot, shower, w):
    lo, hi = parts.bbox()
    rs = PL.runs(R, wall, hi[1] - lo[1] + 0.005, {"shower": 0.1, "bathtub": 0.1})
    R.van_runs3 = list(rs)
    if wall == 3:
        rs = [(a, min(b, R.D - VIS_Y + w / 2)) for (a, b) in rs]
    rs = [(a, b) for (a, b) in rs if b - a >= w]
    if not rs:
        return None, None
    ss0, ss1, _ = PL.proj(R, wall, shower) if shower else (0.0, 0.0, 0.0)
    dist = lambda s: max(0.0, ss0 - s, s - ss1)
    cands = sorted({round(s, 4) for (a, b) in rs for s in (a + w / 2, b - w / 2, (a + b) / 2)}, key=dist)
    if slot == "far":
        cands = cands[::-1]
    elif slot == "centre":
        a, b = max(rs, key=lambda r: (round(r[1] - r[0], 2), -dist((r[0] + r[1]) / 2)))
        cands = [round((a + b) / 2, 4)] + cands
    return _first_fit(R, cam, "vanity", lambda wl, s: R.proc_wall(parts, "vanity", "vanity", wl, s, z=z, gap=0.005),
                      [(wall, s) for s in cands])


def _arrange(R, lp, preset=None):
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    tile = P.kind["btile"][2]
    tmat = tile["mat"]
    gen = preset is None
    cam = view.EyeCam(R.sh)
    fails = []
    R.gen3 = gen

    shk = lp["s_kind"]
    slk = _look(P, "bshower", SH_LOOK)
    place = lp["s_place"] if gen else "back"
    if not gen and slk is None:
        old = P.kind["bshower"][2]["kind"]
        sp = B.shower(M, P, old, w=SH_W if old != "tub" else 0.95, d=SH_D, tile=tmat)
    else:
        sp = shower3(M, P, shk, *_sh_dims(shk, lp["s_size"]), slk, tile=tmat, flip=place != "back")
    lo, hi = sp.bbox()
    sw, sd = hi[0] - lo[0], hi[1] - lo[1]
    g = FREE_GAP if shk == "freestanding" else 0.005
    if place == "back":
        sx, sy, syaw = sw / 2 + g, D - sd / 2 - g, 0.0
    elif place == "left":
        sx, sy, syaw = sd / 2 + g, D - sw / 2 - g, PI / 2
    else:
        sx, sy, syaw = W - sw / 2 - g, D - sd / 2 - g, 0.0

    for w in (2, 3):
        skin_wall(R, w, tmat, z0=0.0, z1=TILE_Z, base="wall_tile")
    if not gen:
        rects = [(2, W - SH_W - 0.02, W), (3, 0.0, SH_D + 0.02)]
    elif shk == "freestanding":
        rects = []
    elif place == "back":
        rects = [(2, W - sw - 0.025, W), (3, 0.0, sd + 0.025)]
    else:
        rects = [(2, W - sd - 0.025, W), (3, 0.0, sw + 0.025)]
    for (w, s0, s1) in rects:
        skin_wall(R, w, tmat, z0=TILE_Z, s0=s0, s1=s1, base="wall_tile")
    if tile.get("joints"):
        pw_, ph_, col = tile["joints"]
        for (w, s0, s1, z0, z1) in [(2, 0.0, W, 0.0, TILE_Z), (3, 0.0, D, 0.0, TILE_Z)] + \
                [(w, s0, s1, TILE_Z, H - 0.01) for (w, s0, s1) in rects]:
            a, b = s0 + 0.03, s1 - 0.03
            R.put(R.proc_wall(joints(b - a, z1 - z0, pw_, ph_, col), "tile_joints", "wall_panel", w, (a + b) / 2,
                              z=z0, gap=0.017, placement="wall_mounted", layer="skin"))
    if P.kind["floor3"][2].get("bproc") == "hex":
        R.put(R.proc(hexfloor(M, W - 0.02, D - 0.02), "floor_tiles", "floor_skin", W / 2, D / 2, 0.0, layer="floor"))
    if P.kind["floor3"][2].get("bproc") == "checker":
        mat = {"pat": {"kind": "checker", "cols": [[0.93, 0.92, 0.89], [0.07, 0.07, 0.08]], "tile": [1.2, 1.2], "n": 4},
               "rough": 0.2}
        R.put(R.proc(B.floor_skin(mat, W - 0.02, D - 0.02), "floor_tiles", "floor_skin", W / 2, D / 2, 0.0, layer="floor"))
    tub = shk in ("tub", "freestanding")
    so = R.proc(sp, "bathtub" if tub else "shower", "bathtub" if tub else "shower", sx, sy, syaw)
    if gen:
        fails += PL.hard_fails(R, cam, so, "shower")
    shower = R.put(so)
    if shower is None:
        fails.append("shower")

    vk = P.kind["bvan"][2]
    if gen:
        vkind, vw, nb = lp["v_kind"], _vw(lp["v_kind"], lp["v_w"]), int(lp["v_basins"])
    else:
        vkind, vw, nb = ("console" if vk["kind"] == "console3" else vk["kind"]), vk["w"], vk["basins"]
    vp = _vanity_piece(R, vkind, vw, nb)
    vlo, _vhi = vp.bbox()
    vz = vlo[2] if vlo[2] > 0.01 else 0.0
    mk = P.kind["bmirror"][2]
    mw = mk["w"]
    if gen:
        vwall = WALL_OF[lp["v_wall"]]
        van, spot = _place_vanity(R, cam, vp, vz, vwall, lp["v_slot"], shower, vw)
        vs = spot[1] if spot else (R.D - YV if vwall == 3 else R.W - XT)
        if van is None:
            fails.append("vanity")
        else:
            a, b = next(((a, b) for (a, b) in R.van_runs3 if a - 1e-6 <= vs <= b + 1e-6), (vs - mw / 2, vs + mw / 2))
            mw = max(0.3, min(mw, 2 * min(vs - a, b - vs)))
    else:
        vwall, vs = 3, D - YV
        van = R.put(R.proc_wall(vp, "vanity", "vanity", 3, D - YV, z=vz, gap=0.005))
    vessel = vkind in ("washstand", "console")
    zc = 0.86 + (0.14 if vessel else 0.0)
    if van is not None and vkind != "pedestal":
        bas = [0.0] if nb == 1 else [-vw / 4, vw / 4]
        for (a, b) in ((-vw / 2 + 0.04, bas[0] - 0.24), (bas[-1] + 0.24, vw / 2 - 0.04)):
            if b - a >= 0.12:
                ox, oy = B.rot((a + b) / 2, -0.06, van["yaw"])
                R.tops.append({"id": van["id"], "x": round(van["x"] + ox, 4), "y": round(van["y"] + oy, 4),
                               "yaw": van["yaw"], "w": b - a, "d": 0.28, "z": zc, "hmax": 0.35})
    zm = 1.36 if vessel else 1.15
    nest = {"nest": [van["id"]]} if van else {}
    mirror_ids = []
    if gen and van is None:
        pass
    elif mk["kind"] == "cluster":
        for (k, sz, dy, dz) in CLUSTER:
            mp = round_mirror3(M, sz) if k == "round" else rect_mirror3(M, *sz)
            o = R.proc_wall(mp, "mirror", "mirror", vwall, vs - dy if gen else D - (YV + dy), z=zm - 0.04 + dz,
                            gap=0.006, placement="wall_mounted", **nest)
            if gen and PL.hard_fails(R, cam, o, "mirror"):
                fails.append("mirror:curtain_or_eye")
            o = R.put(o)
            mirror_ids += [o["id"]] if o else []
    else:
        mh = mk["h"] or (H - 0.22 - zm)
        o = R.proc_wall(mirror3(M, mk["kind"], mw, mh, closed=lp["t_kind"] == "none"), "mirror", "mirror",
                        vwall, vs, z=zm, gap=0.006, placement="wall_mounted", **nest)
        if gen and PL.hard_fails(R, cam, o, "mirror"):
            fails.append("mirror:curtain_or_eye")
        o = R.put(o)
        mirror_ids += [o["id"]] if o else []
    if gen and van is not None and not mirror_ids:
        fails.append("mirror")
    R.mirror_ids3 = mirror_ids

    tk = lp["t_kind"]
    ta = None
    if not gen:
        gap_t = 0.02
        if tk == "niches":
            nwall = B.niche_wall(M, 0.6, H - 0.01, 0.16, tmat, ["#f2efe8", "#9fb4c0", "#c8784e"], P.seed)
            if R.put(R.proc_wall(nwall, "niche_wall", "wall_niche", 2, W - XT, gap=0.002)) is not None:
                gap_t = 0.18
        ta = R.pick("toilet", None, w=(0.34, 0.5), d=(0.48, 0.8), h=(0.68, 1.0))
        toilet = wall_asset(R, "toilet", "toilet", 2, W - XT, gap=gap_t, a=ta)
        twall, ts = 2, W - XT
    else:
        toilet, (twall, ts) = _place_toilet(R, cam, lp, tmat)
        if toilet is None:
            fails.append("toilet")
            twall, ts = 2, W - XT
    th = toilet["size"][2] if toilet else 0.8
    R.van3, R.toilet3 = (vwall, vs, van), (twall, ts, toilet)
    if not gen:
        if tk == "tall":
            R.put(R.proc_wall(tall_cabinet(M, 0.36, 1.9, 0.4), "tall_cabinet", "cabinet", 2, W - 2.2, gap=0.005))
        elif tk == "shelves":
            R.put(R.proc_wall(towel_shelves(M, 0.36, 1.75, 0.36), "shelves", "shelf", 2, W - 2.2, gap=0.005))
        elif tk == "over":
            p = B.wall_cabinets(M, 0.6, "closed", WOOD_FIX, depth=0.26, h=0.75, seed=P.seed)
            R.put(R.proc_wall(p, "wall_cabinet", "cabinet", 2, W - (XT + 0.03), z=max(1.25, th + 0.4), gap=0.005,
                              placement="wall_mounted"))
        return fails
    if tk != "none" and not (tk == "niches" and lp["t_place"] == "toilet"):
        if not _place_storage(R, cam, lp, tmat, th):
            fails.append("storage")
    return fails


def _place_toilet(R, cam, lp, tmat):
    P, M = R.P, R.M
    ta = R.pick("toilet", None, w=(0.34, 0.5), d=(0.48, 0.8), h=(0.68, 1.0))
    if ta is None:
        return None, (None, None)
    niche = lp["t_kind"] == "niches" and lp["t_place"] == "toilet"
    nw = ST_W["niches"][ST_VALUES["t_width"].index(lp["t_width"])]
    spots = _wall_spots(R, max(nw if niche else 0.0, ta["size_w_m"] + 2 * TOILET_PAD))
    ref = {2: R.W - XT, 3: R.D - YV}
    spots.sort(key=lambda t: (t[0] != 2, abs(t[1] - ref[t[0]])))
    for (wall, s) in spots:
        n0 = dict(R.count)
        nwo = None
        if niche:
            nwo = R.proc_wall(B.niche_wall(M, nw, R.H - 0.01, 0.16, tmat, ["#f2efe8", "#9fb4c0", "#c8784e"], P.seed),
                              "niche_wall", "wall_niche", wall, s, gap=0.002)
            if R.conflict(nwo):
                R.count = n0
                continue
            R.objs.append(nwo)
        o = R.asset_wall(ta, "toilet", wall, s, gap=0.18 if niche else 0.02)
        probe = dict(o, size=[o["size"][0] + 2 * TOILET_PAD] + list(o["size"][1:]))
        if not R.conflict(probe) and not PL.hard_fails(R, cam, o, "toilet"):
            if nwo is not None:
                R.objs.remove(nwo)
                R.put(nwo)
            return R.put(o), (wall, s)
        if nwo is not None:
            R.objs.remove(nwo)
        R.count = n0
    return None, (None, None)


def _place_storage(R, cam, lp, tmat, th):
    P, M = R.P, R.M
    tk, place = lp["t_kind"], lp["t_place"]
    w = ST_W[tk][ST_VALUES["t_width"].index(lp["t_width"])]
    twall, ts, _t = R.toilet3
    vwall, vs, _v = R.van3
    bw = 0.42 if tk == "baskets" else w
    spots = _wall_spots(R, bw)
    if place == "toilet":
        spots.sort(key=lambda t: (t[0] != twall, abs(t[1] - ts)))
    elif place == "vanity":
        spots.sort(key=lambda t: (t[0] != vwall, abs(t[1] - vs)))
    else:
        def far(t):
            x, y, _ = R.wall_xy(t[0], t[1], 0.4)
            return -math.hypot(x - cam.o[0], y - cam.o[1])
        spots.sort(key=far)
    if tk == "baskets":
        ok = 0
        for i in range(int(w)):
            def mk(wall, s, i=i):
                x, y, yaw = R.wall_xy(wall, s, 0.4, 0.03)
                return R.proc(basket3(M, 0.18, 0.36, i), "basket", "storage_basket", x, y, yaw)
            o, _sp = _first_fit(R, cam, "storage", mk, spots)
            ok += o is not None
        return ok == int(w)
    parts, base, typ, z, gap, kw = _store_piece(R, tk, w, tmat)
    if z is None:
        z, spots = max(1.25, th + 0.4), [(twall, ts)]
    o, _sp = _first_fit(R, cam, "storage", lambda wall, s: R.proc_wall(parts, base, typ, wall, s, z=z, gap=gap, **kw),
                        spots)
    return o is not None


def _consistent(lp) -> bool:
    if lp["s_place"] == "window" and lp["s_kind"] != "freestanding":
        return False
    if lp["v_basins"] == "2" and (lp["v_kind"] in ("console", "pedestal") or _vw(lp["v_kind"], lp["v_w"]) < 1.1):
        return False
    if lp["t_kind"] == "over" and lp["t_place"] != "toilet":
        return False
    return True


SPACE = PL.LayoutSpace(values=LAYOUT_VALUES, geo_keys=GEO_KEYS, presets=LAYOUT_PRESET, arrange=_arrange,
                       consistent=_consistent,
                       groups=(("shower", SH_GEO, ("shower",)), ("vanity", VAN_GEO, ("vanity", "mirror")),
                               ("storage", ST_GEO, ("storage", "toilet"))),
                       kinds=("v_kind", "s_kind", "t_kind"),


                       counts=("v_basins", ("t_width", "t_kind", ("baskets",))))


def _raw(P):
    raw, rank, strict = {}, {}, False
    for kind, keys in (("bvan", VAN_GEO), ("bshower", SH_GEO), ("bsto", ST_GEO)):
        prm = P.kind[kind][2]
        raw.update({k: prm[k] for k in keys if k in prm})
        rank.update(prm.get("rank") or {})
        strict = strict or bool(prm.get("strict"))
    if rank:
        raw["rank"] = rank
    if strict:
        raw["strict"] = True
    return raw, "|".join((PRE_V[P.kind["bvan"][1]][0], PRE_S[P.kind["bshower"][1]][0], PRE_T[P.kind["bsto"][1]][0]))


def bathroom(R):
    hints(R)
    P = R.P
    R.front_fill3 = lambda _R: None
    R.plant_spots, R.lamp_spots = [], []
    R.decor_param3 = PL.decor_param
    raw, preset = _raw(P)
    PL.place(R, SPACE, raw, preset)
    _lights(R)
    _decor(R)
    R.post3 = post3


def _lights(R):
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    fx = set(P.fx_kinds)
    cct = P.lighting["ceiling_cct_K"]
    gen, (vwall, vs, _v) = R.gen3, R.van3
    mirror_ids = R.mirror_ids3
    if "b_sconces" in fx:
        for (w, s) in (((vwall, vs + 0.52), (vwall, vs - 0.52)) if gen else ((3, D - y) for y in (0.98, 2.02))):
            R.put(R.proc_wall(sconce3(M, cct), "sconce", "wall_lamp", w, s, z=1.5, gap=0.005, placement="wall_mounted",
                              **({"nest": list(mirror_ids)} if mirror_ids else {})))
    if "b_bulbs" in fx:
        for (x, y, zb) in ((0.36, 0.97, 1.32), (0.58, 1.05, 1.52), (0.38, 2.02, 1.42)):
            if gen:
                a = (D - vs if vwall == 3 else W - vs) + (y - YV)
                x, y = (x, a) if vwall == 3 else (a, D - x)
            p = bulb3(M, H - zb - BULB_FIT - 0.003)
            R.put(R.proc(p, "bulb", "ceiling_lamp", x, y, 0.0, zb, layer="ceiling", placement="ceiling"))
    if "b_spots" in fx:
        for y in (1.0, 2.05):
            p = spots3(M, 2.4, 3)
            lo, hi = p.bbox()
            R.put(R.proc(p, "track_spots", "ceiling_lamp", 1.8, y, 0.0, H - (hi[2] - lo[2]) - 0.003, layer="ceiling",
                         placement="ceiling"))
    if "b_cove" in fx:
        for w in (2, 3):
            cuts = sorted((o_, o_ + wd) for (w_, o_, wd, _sl, _h) in R.sh["windows"] if w_ == w)
            pieces, cur = [], 0.1
            for (a, b) in cuts:
                pieces.append((cur, a - 0.05))
                cur = b + 0.05
            pieces.append((cur, R.wall_len(w) - 0.1))
            for (a, b) in pieces:
                if b - a > 0.3:
                    R.put(R.proc_wall(B.cove(M, b - a, cct, 28.0), "cove", "led_strip", w, (a + b) / 2, z=H - 0.3,
                                      gap=0.05, placement="wall_mounted"))


def _put_at(R, gen, make, pt):
    if not gen:
        return R.put(make(*pt))
    for q in [pt] + PL.floor_spots(R):
        n0 = dict(R.count)
        o = make(*q)
        if o is not None and not R.conflict(o):
            return R.put(o)
        R.count = n0
    return None


def _decor(R):
    P, M = R.P, R.M
    W, D = R.W, R.D
    gen = R.gen3
    tw, ts, _t = R.toilet3
    vwall, vs, _v = R.van3
    sto = R.meta3["placed"]["t_kind"] if getattr(R, "meta3", None) else P.kind["bsto"][2]["kind"]
    if P.decor.get("param"):
        R.art_wall3, R.art_span3, R.art_z3 = tw, (ts - 0.45, ts + 0.45), 1.25
        R.vase_spots3 = PL.floor_spots(R)[:3]
        R.plant_spots = PL.floor_spots(R)[:6]
        return
    theme = P.decor.get("theme")
    tops = list(R.tops)
    if theme == "b_plants":
        a = R.pick("plant", None, h=(0.7, 1.3))
        if a is not None:
            _put_at(R, gen, lambda x, y: R.aobj(a, "plant", x, y, 0.0), (2.8, 2.5))
        for i, t in enumerate(tops[:2]):
            R.put(R.proc(pot_plant(M, i, 0.42), "plant", "plant", t["x"], t["y"], t["yaw"], t["z"], on=t["id"],
                         placement="on_top"))


        n_pot = 2 - min(2, len(tops))
        for (x, y) in (list(PLANT_FLOOR) + (PL.floor_spots(R) if gen else [])):
            if n_pot > 0 and R.put(R.proc(pot_plant(M, 2 - n_pot, 0.42), "plant", "plant", x, y, 0.0)) is not None:
                n_pot -= 1
        _put_at(R, gen, lambda x, y: R.proc(pot_plant(M, 2, 0.45), "plant", "plant", x, y, 0.0), (3.1, 2.75))
    elif theme == "b_prints":
        spans = [(2, W - 2.62, 0.72, 0.28, 0.36), (2, W - 2.98, 0.72, 0.28, 0.36), (2, W - 2.8, 1.16, 0.4, 0.3)]
        if sto not in ("over", "niches"):
            spans += [(tw, ts, 1.3, 0.36, 0.44), (tw, ts, 1.84, 0.3, 0.22)] if gen else \
                [(2, W - 1.75, 1.3, 0.36, 0.44), (2, W - 1.75, 1.84, 0.3, 0.22)]
        for i, (w, s, z, w_, h_) in enumerate(spans):
            R.put(R.proc_wall(_painting(R, w_, h_, i, "black"), "art", "painting", w, s, z=z, gap=0.02,
                              placement="wall_mounted"))
    elif theme == "b_baskets":
        for i, (x, y, r, h) in enumerate(((2.62, 2.76, 0.2, 0.42), (3.04, 2.76, 0.18, 0.36))):
            _put_at(R, gen, lambda x_, y_, r=r, h=h, i=i: R.proc(basket3(M, r, h, i), "basket", "storage_basket", x_, y_,
                                                                  0.0), (x, y))
        if gen:
            a = D - vs if vwall == 3 else W - vs
            R.put(R.proc(mat3(M), "bath_mat", "rug", *((0.95, a, PI / 2) if vwall == 3 else (a, D - 0.95, 0.0)),
                         layer="floor"))
        else:
            R.put(R.proc(mat3(M), "bath_mat", "rug", 0.95, YV, PI / 2, layer="floor"))
    elif theme == "b_vessels":
        for i, (x, y) in enumerate(((2.65, 2.74), (3.02, 2.7))):
            _put_at(R, gen, lambda x_, y_, i=i: R.proc(vessel3(M, i, big=True), "floor_vase", "vase", x_, y_, 0.0), (x, y))
        for i, t in enumerate((tops * 3)[:3]):
            ox, oy = B.rot((i - 1) * 0.12 if len(tops) < 2 else 0.0, 0.0, t["yaw"])
            R.put(R.proc(vessel3(M, i + 2), "vase", "vase", t["x"] + ox, t["y"] + oy, t["yaw"], t["z"], on=t["id"],
                         placement="on_top"))


def diversity_plans():
    vans = [dict(v_kind=k, v_w=w, v_basins="1", v_wall=wl, v_slot=sl) for k in ("floating", "washstand", "pedestal")
            for w in VAN_VALUES["v_w"] for wl in VAN_VALUES["v_wall"] for sl in VAN_VALUES["v_slot"]]
    shs = [dict(s_kind=k, s_size=s, s_place=p) for k in ("walkin", "tub", "freestanding") for s in SH_VALUES["s_size"]
           for p in SH_VALUES["s_place"] if p != "window" or k == "freestanding"]
    sts = [dict(t_kind=k, t_width=w, t_place=p) for k in ST_VALUES["t_kind"] if k not in ("baskets", "none")
           for w in ST_VALUES["t_width"] for p in ST_VALUES["t_place"] if k != "over" or p == "toilet"] + \
        [dict(t_kind="none", t_width="standard", t_place="toilet")]
    out = []
    for v in vans:
        for s in shs:
            for t in sts:
                plan = {"vanity_layout": {"label": "v", "base": "Floating Double Vanity", "override": dict(v, strict=True)},
                        "shower_configuration": {"label": "s", "base": "Frameless Glass Walk-in",
                                                 "override": dict(s, strict=True)},
                        "storage_solution": {"label": "t", "base": "Tall Closed Cabinet", "override": dict(t, strict=True)}}
                out.append((plan, {"vanity wall/slot": f"{v['v_wall']}/{v['v_slot']}",
                                   "shower kind/place": f"{s['s_kind']}/{s['s_place']}", "storage kind": t["t_kind"]}))
    return out


def post3(R, room):
    P, M = R.P, R.M
    own = P.window.get("own")
    if not own:
        return
    R.objs[:] = [o for o in R.objs if not str(o.get("id", "")).startswith("blinds_")]
    for (w, o, wd, sill, h) in R.sh["windows"]:
        s = o + wd / 2
        if own == "frosted":
            R.put(R.proc_wall(frosted(M, wd - 0.01, h - 0.01), "frosted", "window_blind", w, s, z=sill + 0.005, gap=0.003,
                              placement="wall_mounted", ko_ok=True))
        elif own == "stained":
            R.put(R.proc_wall(stained3(M, wd - 0.01, h - 0.01), "stained_glass", "window_blind", w, s, z=sill + 0.005,
                              gap=0.003, placement="wall_mounted", ko_ok=True))
        else:
            p = roman3(M, wd - 0.02, h - 0.02)
            lo, hi = p.bbox()
            R.put(R.proc_wall(p, "roman", "window_blind", w, s, z=sill + h - 0.01 - (hi[2] - lo[2]), gap=0.004,
                              placement="wall_mounted", ko_ok=True))


BUILDERS3[ROOM] = bathroom
