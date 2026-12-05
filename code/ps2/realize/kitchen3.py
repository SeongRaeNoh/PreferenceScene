from __future__ import annotations

import itertools
import math

from . import build as B, core, param_layout as PL, spec3, view
from .living3 import BUILDERS3, _painting
from .rooms import PI, hints, put_asset, skin_wall

ROOM = "kitchen"
WOOD_FIX = {"acg": "acg:Wood049", "tile": [0.8, 0.8], "rough": 0.5}

CAB = {"White": dict(front={"rgb": B.rgb("#f2f1ec"), "rough": 0.35}),
       "Light Oak": dict(front={"acg": "acg:Wood050", "tile": [0.9, 0.9], "rough": 0.5, "res": 1024}),
       "Sage Green": dict(front={"rgb": B.rgb("#8fa38a"), "rough": 0.45}),

       "Navy Blue": dict(front={"rgb": B.rgb("#2b4272"), "rough": 0.45}),
       "Matte Black": dict(front={"rgb": B.rgb("#1c1c1c"), "rough": 0.8})}
UPPER = {"Closed Wall Cabinets": dict(kind="closed"), "Glass-Front Cabinets": dict(kind="glass"),
         "Open Shelves": dict(kind="open"), "No Upper Storage": dict(kind="none")}
COUNTER = {
    "Engineered Quartz": dict(top={"acg": "acg:Granite002A", "tile": [0.35, 0.35], "tint": [0.0, 0.25, 1.3], "rough": 0.12,
                                   "res": 1024}),
    "Butcher Block Wood": dict(top={"acg": "acg:WoodFloor040", "tile": [0.5, 0.5], "rough": 0.45, "res": 1024}, t=0.06),


    "Polished Concrete": dict(top={"acg": "acg:Concrete016", "tile": [1.0, 1.0], "tint": [0.0, 1.0, 0.78], "rough": 0.4,
                                   "res": 1024}),


    "Natural Marble": dict(top={"acg": "acg:Marble012", "tile": [1.2, 1.2], "tint": [0.0, 0.8, 1.15], "rough": 0.08,
                                "res": 1024}),
    "Classic Granite": dict(top={"acg": "acg:Granite001A", "tile": [0.6, 0.6], "tint": [0.0, 0.9, 0.35], "rough": 0.15,
                                 "res": 1024}),


    "Stainless Steel": dict(top={"acg": "acg:Metal012", "tile": [0.5, 0.5], "metal": 1.0, "res": 1024})}
SPLASH = {"Full Slab Extension": dict(same=True),
          "Exposed Brick": dict(mat={"acg": "acg:Bricks051", "tile": [1.25, 1.25], "res": 1024}),
          "White Subway Tile": dict(mat={"acg": "acg:Tiles036", "tile": [0.6, 0.6], "rough": 0.1, "res": 1024}),
          "Hexagon Mosaic": dict(mat={"acg": "acg:Tiles071", "tile": [0.9, 0.9], "tint": [0.0, 1.0, 0.8], "res": 1024}),
          "Patterned Cement Tile": dict(mat={"pat": {"kind": "encaustic", "cols": [B.rgb(c) for c in
                                                     ("#efe8da", "#1f3b5a", "#c0603a", "#1f3b5a")],
                                               "tile": [0.4, 0.4], "n": 2}, "rough": 0.5})}
WALL_K = dict(spec3.WALL, Charcoal="#33363a")
WALL_K["Terracotta"] = "#a9532d"
FLOOR_K = {"Wide Plank Wood": dict(surface="acg:WoodFloor051"),
           "Black-and-White Checkerboard": dict(surface="acg:WoodFloor051", kproc="checker"),
           "Terracotta Tiles": dict(surface="acg:WoodFloor051", kproc="terracotta"),


           "Polished Concrete": dict(surface="acg:Concrete016"),
           "Large Pale Tiles": dict(surface="acg:WoodFloor051", tiles=True)}
LAYOUT_K = {"Island Centered": dict(p="island"), "L-Shape Corner": dict(p="L"), "Peninsula Divider": dict(p="peninsula"),
            "U-Shape Wrap": dict(p="U"), "Galley Corridor": dict(p="galley"), "Straight Single-Wall": dict(p="single")}


_N = spec3.NIGHT
LIGHT_K = {"Bright Daylight": dict(spec3.LIGHT3["Bright Daylight"], hdri="reading_room"),


           "Cool Bright Overhead": dict(spec3.LIGHT3["Cool Bright Overhead"], cct=5600, wb_r=0.0, fx=["k_spots"],
                                        W=80, ev=-0.6, spot_s=1500.0, spot_cct=5600),


           "Pendant Row": dict(cct=2700, W=80, win=0, wcct=6500, lamps=True, fx=["k_pendants"], hdri="fireplace",
                               hdri_s=0.3, ev=-2.2, backdrop=_N, globe_s=150.0),


           "Under-Cabinet Glow": dict(cct=3000, W=80, win=0, wcct=6500, lamps=False, fx=["k_undercab"], hdri="fireplace",
                                      hdri_s=0.3, ev=-2.6, backdrop=_N, strip_s=2400.0),
           "Wall Sconces": dict(cct=2700, W=80, win=0, wcct=6500, lamps=True, fx=["k_sconces"], hdri="fireplace",
                                hdri_s=0.3, ev=0.5, backdrop=_N)}
DINING_K = {"Bar Stools at Counter": dict(kind="stools"), "Small Dining Table": dict(kind="table"),
            "Built-in Banquette": dict(kind="banquette"), "No Seating": dict(kind="none")}
DECOR_K = {"Bare Counters": dict(theme="bare", n=0, art=0, cats={}, bare=True),
           "Cookware on Display": dict(theme="k_cookware", n=0, art=0, cats={}),
           "Potted Herbs": dict(theme="k_herbs", n=0, art=0, cats={}),
           "Art & Ceramics": dict(theme="k_art", n=0, art=0, cats={})}

spec3.SPEC[ROOM] = {"cabinet_color": ("kcab", CAB), "upper_cabinets": ("kupper", UPPER),
                    "countertop_material": ("kcounter", COUNTER), "backsplash_type": ("ksplash", SPLASH),
                    "wall_color": ("wallcol", WALL_K), "flooring_type": ("floor3", FLOOR_K),
                    "spatial_layout": ("klayout", LAYOUT_K), "lighting_scheme": ("light3", LIGHT_K),
                    "dining_seating": ("kdining", DINING_K), "decor_theme": ("decor3", DECOR_K)}
spec3.JEV_ALIAS[ROOM] = {}
spec3.ROOM_FIXED[ROOM] = {"fstyle": ("Fixed", spec3.KIT_FIXED), "uphol": ("Fixed", spec3.UPH_FIXED),
                          "fwall": ("None", None), "window3": ("Fixed", dict(kind="roman"))}
spec3.EXPOSURE[ROOM] = 0.0


GEO = {
    "single": dict(runs=[(2, 0.8, 4.78, 2.45, 1.18)], fridge=(2, 0.4), hood=(2, 1.18), uppers=[(2, 3.35, 4.78)]),
    "island": dict(runs=[(2, 0.8, 4.78, 2.45, 1.18)], fridge=(2, 0.4), hood=(2, 1.18), uppers=[(2, 3.35, 4.78)],
                   extra=[(2.6, 2.1, 0.0, 1.9, 0.9, None)]),


    "peninsula": dict(runs=[(2, 0.02, 4.0, 2.45, None)], fridge=(2, 4.4), hood=None, uppers=[(2, 3.35, 4.0), (2, 0.02, 1.5)],
                      extra=[(3.75, 2.64, -PI / 2, 1.9, 0.9, 0.0)]),
    "L": dict(runs=[(3, 0.0, 1.8, None, 1.05), (2, 0.8, 4.2, 2.45, None)], fridge=(2, 0.4), hood=(3, 1.05),
              uppers=[(2, 3.35, 4.2), (2, 0.8, 1.5)]),


    "U": dict(runs=[(3, 0.0, 1.8, None, 1.05), (2, 0.73, 4.2, 2.45, None), (1, 2.0, 3.4, None, None)], fridge=(1, 3.79),
              hood=(3, 1.05), uppers=[(2, 3.35, 4.2)]),


    "galley": dict(runs=[(3, 0.8, 3.2, 3.0, 1.5)], fridge=(3, 0.39), hood=(3, 1.5), uppers=[(3, 2.0, 3.2)],
                   extra=[(1.85, 2.2, -PI / 2, 2.4, 0.6, None)]),
}
PENDANTS = {"island": [(2.0, 2.1), (2.6, 2.1), (3.2, 2.1)], "peninsula": [(3.75, 2.1), (3.75, 2.65), (3.75, 3.2)],
            "galley": [(1.85, 1.6), (1.85, 2.3), (1.85, 3.0)]}

DINING_AT = {"galley": (3.5, 2.1)}


def _pendant_spots(lay, din):
    if lay in PENDANTS:
        return [(x, y, 0.85, 0.17) for (x, y) in PENDANTS[lay]]
    if din in ("table", "banquette"):
        tx, ty = (1.15, 1.62) if din == "table" else (0.95, 1.62)
        return [(tx, ty + d, 0.915, 0.12) for d in (-0.34, 0.0, 0.34)]
    if din == "stools":
        return [(0.42, y, 0.715, 0.12) for y in (1.12, 1.62, 2.12)]
    return [(x, 2.3, 0.85, 0.17) for x in (1.8, 2.5, 3.2)]


SPOT_ROWS = (3.5, 2.6)
SCONCES = [(2, 4.8 - 1.57, 1.75), (2, 4.8 - 3.13, 1.75), (3, 4.2 - 2.55, 1.8), (3, 4.2 - 3.85, 1.8)]
SCONCE_Y3_FRIDGE_LEFT = 3.3


def uppers3(M, L, kind, front, h=0.72, d=0.34, wood=None, zs=(0.06, 0.48)):
    p = core.Parts()
    p.mat("f", **front)
    p.mat("h", **M.metal("steel"))
    p.mat("i", **M.paint("#f3f1ec", 0.5))
    p.mat("g", **M.glass())
    p.mat("w", **(wood or WOOD_FIX))
    p.mat("d", **M.ceramic("#f6f5f1"))
    p.mat("d2", **M.ceramic("#9db0a3"))
    p.mat("d3", **M.ceramic("#c8784e"))
    p.mat("j", **{"rgb": [0.86, 0.9, 0.9], "rough": 0.05, "trans": 0.6})
    p.mat("k", **M.metal("black"))
    n = max(1, round(L / 0.6))
    uw = L / n
    if kind == "open":
        for z in zs:
            p.box([0, 0.02, z + 0.02], [L, 0.28, 0.04], "w")
            for sx in (-L / 2 + 0.12, L / 2 - 0.12):
                p.box([sx, 0.13, z - 0.04], [0.02, 0.04, 0.08], "k")
            x = -L / 2 + 0.14
            k = 0
            while x < L / 2 - 0.14:
                kk = k % 4
                if kk == 0:
                    for j in range(3):
                        p.cyl([x + 0.05 * j, 0.1, z + 0.15], 0.11, 0.012, "d" if j != 1 else "d2", ax="y", n=24)
                    x += 0.3
                elif kk == 1:
                    for j in range(3):
                        p.sph([x, 0.0, z + 0.07 + 0.05 * j], 0.08, "d3" if j == 1 else "d", sc=(1, 1, 0.45))
                    x += 0.22
                elif kk == 2:
                    for j in range(2):
                        p.cyl([x + 0.1 * j, 0.0, z + 0.13], 0.045, 0.18, "j", n=16)
                        p.cyl([x + 0.1 * j, 0.0, z + 0.23], 0.047, 0.02, "w", n=16)
                    x += 0.26
                else:
                    for j in range(6):
                        p.cyl([x, 0.0, z + 0.05 + 0.014 * j], 0.11, 0.01, "d" if j % 3 else "d2", n=24)
                    x += 0.27
                k += 1
        return p
    for i in range(n):
        cx = -L / 2 + uw * (i + 0.5)
        if kind == "glass":
            p.box([cx, d / 2 - 0.01, h / 2], [uw - 0.004, 0.02, h], "f")
            for sx in (-uw / 2 + 0.01, uw / 2 - 0.01):
                p.box([cx + sx, 0, h / 2], [0.02, d, h], "f")
            p.box([cx, 0, 0.01], [uw - 0.004, d, 0.02], "f")
            p.box([cx, 0, h - 0.01], [uw - 0.004, d, 0.02], "f")
            p.box([cx, d / 2 - 0.022, h / 2], [uw - 0.05, 0.004, h - 0.05], "i")
            for z in (0.02, 0.36):
                p.box([cx, 0.0, z + 0.01], [uw - 0.04, d - 0.04, 0.015], "i")
                for j in range(3):
                    p.cyl([cx - 0.12 + 0.12 * j, d / 2 - 0.06, z + 0.14], 0.1, 0.012, "d" if j != 1 else "d2", ax="y", n=24)
                p.cyl([cx - 0.15, -0.05, z + 0.07], 0.035, 0.1, "d", n=14)
                p.cyl([cx + 0.15, -0.05, z + 0.07], 0.035, 0.1, "d3", n=14)
            fy = -d / 2 - 0.006
            p.box([cx, fy, h / 2], [uw - 0.06, 0.004, h - 0.07], "g")
            for sx in (-uw / 2 + 0.025, uw / 2 - 0.025):
                p.box([cx + sx, fy - 0.004, h / 2], [0.045, 0.016, h - 0.01], "f")
            for z in (0.025, h - 0.025):
                p.box([cx, fy - 0.004, z], [uw - 0.01, 0.016, 0.045], "f")
            p.box([cx + uw / 2 - 0.07, fy - 0.02, 0.09], [0.014, 0.018, 0.12], "h")
        else:
            p.box([cx, 0, h / 2], [uw - 0.004, d, h], "f")
            fy = -d / 2 - 0.006
            for sx in (-uw / 2 + 0.035, uw / 2 - 0.035):
                p.box([cx + sx, fy, h / 2], [0.06, 0.012, h - 0.02], "f")
            for z in (0.035, h - 0.035):
                p.box([cx, fy, z], [uw - 0.02, 0.012, 0.06], "f")
            p.box([cx + uw / 2 - 0.07, fy - 0.014, 0.1], [0.014, 0.018, 0.14], "h")
    return p


def globe_pendant(M, cct, drop=0.8, r=0.14, s=9.0):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("e", **M.emit(cct, s, [1.0, 0.93, 0.8]))
    p.sph([0, 0, r], r, "e", sm=True)
    p.cyl([0, 0, 2 * r - 0.01], 0.075, 0.07, "k", r2=0.035, n=24)
    p.cyl([0, 0, 2 * r + 0.04 + drop / 2], 0.007, drop + 0.04, "k")
    p.cyl([0, 0, 2 * r + 0.06 + drop + 0.015], 0.09, 0.03, "k", n=24)
    return p


def sconce3(M, cct, s=7.0):
    p = core.Parts()
    p.mat("k", **M.metal("brass"))
    p.mat("e", **M.emit(cct, s, [1.0, 0.88, 0.7]))
    p.box([0, -0.01, 0.08], [0.08, 0.02, 0.16], "k")
    p.cyl([0, -0.08, 0.1], 0.008, 0.14, "k", ax="y")
    p.cyl([0, -0.17, 0.12], 0.075, 0.17, "e", r2=0.06, n=24)
    return p


def strip3(M, L, cct, s=36.0):
    p = core.Parts()
    p.mat("e", **M.emit(cct, s))
    p.mat("h", **M.metal("steel"))
    p.box([0, 0, 0.004], [L, 0.035, 0.008], "e")
    p.box([0, 0, 0.016], [L + 0.01, 0.04, 0.016], "h")
    return p


def bench3(M, L, d=0.5, h=0.45, back=0.45):
    p = core.Parts()
    p.mat("b", **WOOD_FIX)
    p.mat("c", **M.fabric("#c49a3a", "linen", 0.5))
    p.box([0, 0, (h - 0.1) / 2], [L, d, h - 0.1], "b")
    p.rbox([0, -0.02, h - 0.05], [L - 0.02, d - 0.04, 0.1], "c", r=0.03, seg=3)
    p.box([0, d / 2 - 0.05, h + back / 2], [L, 0.1, back + 0.02], "b")
    p.rbox([0, d / 2 - 0.14, h + back / 2], [L - 0.04, 0.09, back - 0.04], "c", r=0.03, seg=3)
    return p


def track3(M, L, n, cct=9000, s=30.0, drop=0.3):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("e", **M.emit(cct, s, [0.85, 0.92, 1.0]))
    hh, st = 0.16, 0.05
    zt = hh + st + 0.015
    p.box([0, 0, zt], [L, 0.04, 0.03], "k")
    for sx in (-L / 2 + 0.15, L / 2 - 0.15):
        p.cyl([sx, 0, zt + 0.015 + drop / 2], 0.005, drop, "k")
        p.cyl([sx, 0, zt + 0.015 + drop + 0.01], 0.04, 0.02, "k", n=16)
    for i in range(n):
        x = -L / 2 + L * (i + 0.5) / n
        p.cyl([x, 0, hh + st / 2], 0.01, st, "k")
        p.cyl([x, 0, (hh + 0.025) / 2], 0.065, hh - 0.025, "k", n=24)
        p.cyl([x, 0, 0.0125], 0.066, 0.025, "e", n=24)
    return p


def bar_ledge3(M, L, top, front, d=0.36, h=1.04):
    p = core.Parts()
    p.mat("t", **top)
    p.mat("f", **front)
    p.box([0, 0, h - 0.02], [L, d, 0.04], "t")
    for sx in (-L / 2 + 0.02, L / 2 - 0.02):
        p.box([sx, 0.01, (h - 0.04) / 2], [0.04, d - 0.02, h - 0.04], "f")
    p.box([0, d / 2 - 0.02, (h - 0.04) / 2], [L - 0.08, 0.03, h - 0.04], "f")
    return p


def herb_pot(M, i):
    p = core.Parts()
    p.mat("t", **{"rgb": B.rgb("#b8683f"), "rough": 0.85})
    for k, g in enumerate(("#3f6b35", "#4f7f3c", "#5f8f46")):
        p.mat(f"g{k}", rgb=B.rgb(g), rough=0.75)
    p.cyl([0, 0, 0.06], 0.075, 0.12, "t", r2=0.085, n=20)
    for k in range(5):
        a = 6.283 * (k + 0.3 * (i % 3)) / 5
        p.sph([0.05 * math.cos(a), 0.05 * math.sin(a), 0.17 + 0.03 * (k % 2)],
              0.065, f"g{k % 3}", sc=(1, 1, 1.2 if i % 2 else 0.9))
    p.sph([0, 0, 0.22 + 0.04 * (i % 2)], 0.07, "g1", sc=(1, 1, 1.3))
    return p


def vase3(M, i):
    glaze = ("#2e4a62", "#efe9df", "#b9a07a", "#7a3b2e")[i % 4]
    p = core.Parts()
    p.mat("v", **M.ceramic(glaze))
    h = (0.32, 0.24, 0.36, 0.2)[i % 4]
    r = (0.09, 0.1, 0.075, 0.11)[i % 4]
    p.cyl([0, 0, h * 0.4], r, h * 0.8, "v", r2=r * 0.7, n=24, sm=True)
    p.sph([0, 0, h * 0.8], r * 0.75, "v", sc=(1, 1, 0.6), sm=True)
    p.cyl([0, 0, h * 0.95], r * 0.35, h * 0.12, "v", r2=r * 0.45, n=16, sm=True)
    return p


def pot3(M, kind):
    p = core.Parts()
    p.mat("s", **M.metal("steel"))
    p.mat("r", **{"rgb": B.rgb("#b0302a"), "rough": 0.2})
    p.mat("k", **M.metal("black"))
    p.mat("w", **WOOD_FIX)
    if kind == "stock":
        p.cyl([0, 0, 0.11], 0.13, 0.22, "s", n=28)
        p.cyl([0, 0, 0.225], 0.135, 0.012, "s", n=28)
        p.sph([0, 0, 0.24], 0.025, "k")
        for sx in (-0.15, 0.15):
            p.box([sx, 0, 0.18], [0.04, 0.02, 0.02], "s")
    elif kind == "dutch":
        p.cyl([0, 0, 0.08], 0.14, 0.16, "r", n=28)
        p.sph([0, 0, 0.16], 0.14, "r", sc=(1, 1, 0.25))
        p.sph([0, 0, 0.2], 0.022, "k")
    else:
        p.cyl([0, 0, 0.09], 0.07, 0.18, "s", n=20)
        for k, (dx, dy, hh) in enumerate(((-0.02, 0.0, 0.2), (0.02, 0.01, 0.24), (0.0, -0.02, 0.22))):
            p.cyl([dx, dy, 0.18 + hh / 2], 0.008, hh, "w" if k % 2 else "k")
    return p


def rail3(M, L):
    p = core.Parts()
    p.mat("m", **M.metal("black"))
    p.mat("c", **{"rgb": [0.78, 0.45, 0.28], "metal": 1.0, "rough": 0.3})
    p.mat("s", **M.metal("steel"))
    p.cyl([0, -0.04, 0.0], 0.008, L, "m", ax="x")
    for sx in (-L / 2 + 0.03, L / 2 - 0.03):
        p.box([sx, -0.02, 0.0], [0.02, 0.04, 0.03], "m")
    n = max(3, int(L / 0.24))
    for i in range(n):
        x = -L / 2 + 0.12 + (L - 0.24) * i / max(1, n - 1)
        if i % 3 == 1:
            p.cyl([x, -0.05, -0.17], 0.006, 0.3, "s")
            p.box([x, -0.05, -0.34], [0.06, 0.008, 0.06], "s")
        else:
            r = 0.1 if i % 3 == 0 else 0.13
            p.cyl([x, -0.05, -0.1], 0.006, 0.14, "c")
            p.cyl([x, -0.03, -0.17 - r], r, 0.03, "c", ax="y", n=28)
    return p


def _apron(p, L, depth):
    p.box([0, -depth / 2 - 0.009, 0.8 + 0.03], [L + 0.02, 0.022, 0.06], "t")


def _tops_of_run(R, o, wall, s0, s1, cuts):
    out = []
    blocked = sorted([(c - 0.38, c + 0.38) for c in cuts] +
                     [(o_ - 0.08, o_ + wd + 0.08) for (w_, o_, wd, _sl, _h) in R.sh["windows"] if w_ == wall])
    free, cur = [], s0 + 0.08
    for (a, b) in blocked:
        if a > cur:
            free.append((cur, min(a, s1 - 0.08)))
        cur = max(cur, b)
    free.append((cur, s1 - 0.08))
    for (cur, end) in free:
        if end - cur >= 0.35:
            x, y, yaw = R.wall_xy(wall, (cur + end) / 2, 0.6, 0.005)
            t = {"id": o["id"], "x": round(x, 4), "y": round(y, 4), "yaw": yaw, "w": end - cur, "d": 0.42, "z": 0.9,
                 "hmax": 0.45, "wall": wall, "s0": cur, "s1": end}
            R.tops.append(t)
            out.append(t)
    return out


def _on_top(R, parts, base, typ, t, frac):
    dx = (frac - 0.5) * t["w"]
    ox, oy = B.rot(dx, -0.08, t["yaw"])
    z = t["z"] + (0.02 if t.get("thick") else 0.0)
    return R.put(R.proc(parts, base, typ, t["x"] + ox, t["y"] + oy, t["yaw"], z, on=t["id"], placement="on_top"))


def _spots(tops, n):
    out = []
    tot = sum(t["w"] for t in tops) or 1.0
    for t in tops:
        k = max(1, min(int(t["w"] / 0.32), round(n * t["w"] / tot)))
        out += [(t, (j + 0.5) / k) for j in range(k)]

    out.sort(key=lambda x: (abs(x[1] - 0.5), -x[0]["w"]))
    return out[:max(n, 1)]


LAYOUT_VALUES = {
    "plan": ("single", "L", "U", "galley"),
    "centre": ("none", "island", "peninsula", "table"),
    "isl_len": ("1.2", "1.9", "2.4"),
    "isl_turn": ("along", "across"),
    "fridge": ("back_right", "back_left", "left_front"),
    "hob": ("wall", "island"),
    "isl_body": ("same", "oak", "painted"),
    "waterfall": ("no", "yes"),
}
GEO_KEYS = ("plan", "centre", "isl_len", "isl_turn", "fridge", "hob")
_LP0 = dict(plan="single", centre="none", isl_len="1.9", isl_turn="along", fridge="back_right", hob="wall",
            isl_body="same", waterfall="no")
LAYOUT_PRESET = {"single": dict(_LP0), "island": dict(_LP0, centre="island"), "L": dict(_LP0, plan="L"),
                 "peninsula": dict(_LP0, centre="peninsula", isl_turn="across", fridge="back_left", hob="island"),
                 "U": dict(_LP0, plan="U"), "galley": dict(_LP0, plan="galley", fridge="back_left")}
FRIDGE_OK = {"single": ("back_right", "back_left"), "L": ("back_right", "left_front"), "U": ("back_right",),
             "galley": ("back_left",)}
AISLE = 0.8
XNAME = {"island": ("island", "kitchen_island"), "peninsula": ("peninsula", "kitchen_island"),
         "table": ("island_table", "kitchen_island"), "run2": ("counter_run", "kitchen_cabinet")}
SPAN_BASE = "base"
UPPER_VALUES = {"kind": ("closed", "glass", "open", "none"), "span": ("left", "both", "all"),
                "height": ("standard", "tall"),
                "finish": ("same", "oak", "white", "black", "steel", "glass", "stone", "painted")}
DINING_VALUES = {"kind": ("stools", "table", "banquette", "none"), "where": ("wall", "island", "centre", "right"),
                 "n": ("2", "3", "4", "6"), "shape": ("rect", "round"), "size": ("small", "large")}
DIN_WHERE = {"stools": ("wall", "island"), "table": ("wall", "centre", "right"), "banquette": ("wall", "right"),
             "none": ()}

DIN_DEFAULT = {"stools": ("island", "wall"), "table": ("wall", "right", "centre"), "banquette": ("wall", "right"),
               "none": ()}
DIN_AT = {"wall": (1.15, 1.62, PI / 2), "right": (3.5, 2.1, PI / 2), "centre": (2.3, 1.9, 0.0)}


def _geo(lp):
    plan, cen, fr = lp["plan"], lp["centre"], lp["fridge"]
    hw = lp["hob"] == "wall" or cen not in ("island", "peninsula")
    L = float(lp["isl_len"])
    if plan == "galley":
        g = dict(GEO["galley"], extra=[GEO["galley"]["extra"][0] + ("run2",)], lay="galley")
        g["up"] = {"left": list(g["uppers"]), "right": [], "leg": []}
        return g
    if plan == "single":
        r0, r1 = (0.8, 4.78) if fr == "back_right" else (0.02, 4.0)
        runs = [(2, r0, r1, 2.45, 1.18 if hw else None)]
        fridge, hood = ((2, 0.4) if fr == "back_right" else (2, 4.4)), ((2, 1.18) if hw else None)

        right = [(2, r0, 1.5)] if not hw else ([(2, r0, 0.76)] if r0 < 0.4 else [])
        up = {"left": [(2, 3.35, r1)], "right": right, "leg": []}
        own = up["left"] + (right if fr != "back_right" else [])
    else:
        leg = (3, 0.0, 1.8, None, 1.05 if hw else None)
        hood = (3, 1.05) if hw else None
        if plan == "U":
            runs, fridge, right = [leg, (2, 0.73, 4.2, 2.45, None), (1, 2.0, 3.4, None, None)], (1, 3.79), [(2, 0.73, 1.5)]
        elif fr == "back_right":
            runs, fridge, right = [leg, (2, 0.8, 4.2, 2.45, None)], (2, 0.4), [(2, 0.8, 1.5)]
        else:
            runs, fridge, right = [leg, (2, 0.02, 4.2, 2.45, None)], (3, 2.2), [(2, 0.02, 1.5)]

        up = {"left": [(2, 3.35, 4.2)], "right": right, "leg": [(3, 0.02, 0.63)] if hw else [(3, 0.02, 1.78)]}
        own = up["left"] + (right if plan == "L" else [])
    extra = []
    if cen != "none":
        cx = 2.4 if plan == "U" else 2.6
        if cen == "peninsula":
            x, y, yaw = 3.75, 3.59 - L / 2, -PI / 2
        elif lp["isl_turn"] == "along":
            x, y, yaw = cx, 2.1, 0.0
        else:
            x, y, yaw = cx, 2.6 - L / 2, PI / 2
        extra = [(x, y, yaw, L, 0.8 if cen == "table" else 0.9, None if hw else 0.0, cen)]
    return dict(runs=runs, fridge=fridge, hood=hood, uppers=own, extra=extra, up=up, lay=plan)


def _consistent(lp) -> bool:
    plan, cen = lp["plan"], lp["centre"]
    if lp["fridge"] not in FRIDGE_OK[plan]:
        return False
    if plan == "galley" and cen != "none":
        return False
    if cen == "peninsula" and (plan not in ("single", "L") or lp["fridge"] == "back_right" or lp["isl_turn"] != "across"):
        return False
    return not (lp["hob"] == "island" and cen not in ("island", "peninsula"))


def _up_segs(g, span):
    u = g["up"]
    return u["left"] + (u["right"] if span in ("both", "all") else []) + (u["leg"] if span == "all" else [])


def _upper_look(M, upp, front):
    hx = upp.get("hex")
    mats = {"oak": dict(CAB["Light Oak"]["front"]), "white": {"rgb": B.rgb("#f2f1ec"), "rough": 0.35},
            "black": {"rgb": B.rgb("#1c1c1c"), "rough": 0.8}, "steel": M.metal("steel"), "glass": M.glass(),
            "stone": {"acg": "acg:Concrete016", "tile": [1.0, 1.0], "rough": 0.6}}
    if hx:
        mats["painted"] = {"rgb": B.rgb(hx), "rough": 0.45}
    m = mats.get(upp.get("finish", "same"))
    tall = upp.get("height") == "tall"
    return (m or front), m, (1.0 if tall else 0.72), ((0.06, 0.48, 0.9) if tall else (0.06, 0.48))


def _centre_parts(M, P, lp, ck, L, dep, hob, front, top, k):
    body, hx = lp.get("isl_body", "same"), lp.get("hex")
    if ck == "table":
        return B.table_proc(M, L, dep, 0.9, top=dict(CAB["Light Oak"]["front"]) if body == "oak" else top,
                            legs=M.paint(hx, 0.45) if body == "painted" and hx else M.metal("black"))
    f = dict(CAB["Light Oak"]["front"]) if body == "oak" else (
        {"rgb": B.rgb(hx), "rough": 0.45} if body == "painted" and hx else front)
    p = B.cabinet_run(M, P, L, depth=dep, h=0.9, door="shaker", front=f, top=top, hob_at=hob, seed=P.seed + 7 + k)
    _apron(p, L, dep)
    if lp.get("waterfall") == "yes" and ck in ("island", "peninsula"):
        for sx in (-L / 2 - 0.02, L / 2 + 0.02):
            p.box([sx, 0.0, 0.47], [0.04, dep + 0.02, 0.94], "t")
    return p


def _aisle(R, o, ck, ids) -> list:
    g = dict(o, size=[o["size"][0] + 2 * AISLE, o["size"][1] + 2 * AISLE, o["size"][2]])
    for b in R.objs:
        if b["id"] in ids and not (ck == "peninsula" and b["type"] == "kitchen_cabinet" and abs(b["yaw"]) < 1e-6):
            if core.overlap(g, b, 0.0):
                return [f"{XNAME[ck][0]}:aisle"]
    return []


def _dprefs(dnp):
    pr = dnp.get("prefs")
    if not pr:
        return None
    p = {"styles": [(1.0, pr["styles"])], "materials": [(0.8, pr["materials"])], "colours": [(0.8, pr["colours"])]}
    if pr.get("hex"):
        p["lab"] = [(0.5, [core.srgb2lab(core.hex2rgb(pr["hex"]))])]
    return lambda a: core.asset_score(a, p)


def _tmat(M, dnp):
    pr = dnp.get("prefs") or {}
    mats, hx = pr.get("materials") or {}, pr.get("hex")
    m = max(mats, key=mats.get) if mats else "wood"
    if m == "glass":
        return M.glass()
    if m == "stone":
        return {"acg": "acg:Marble012", "tile": [1.2, 1.2], "rough": 0.1}
    if m == "metal":
        return M.metal("steel")
    if m in ("wood", "wicker", "paper", "plant") or not hx:
        return dict(WOOD_FIX)
    return M.paint(hx, 0.35)


def _stool_line(c, n):
    L, dep = c["L"], c["dep"]
    sp = min(0.6, (L - 0.3) / max(1, n - 1))
    offs = [(i - (n - 1) / 2) * sp for i in range(n)]
    if c["kind"] == "peninsula":
        return [(c["x"] - dep / 2 - 0.33, c["y"] + o, PI / 2) for o in offs]
    if c["kind"] == "run2" or abs(c["yaw"] - PI / 2) < 1e-6:
        return [(c["x"] + dep / 2 + 0.32, c["y"] + o, -PI / 2) for o in offs]
    return [(c["x"] + o, c["y"] - dep / 2 - 0.32, PI) for o in offs]


def _chairs(R, t, ch, n, rnd, cam) -> int:
    tw, td, psi = t["size"][0], t["size"][1], t["yaw"]
    cd = ch["size_d_m"]
    a, b = td / 2 + cd / 2 + 0.03, tw / 2 + cd / 2 + 0.03
    if rnd:
        slots = [(a * math.cos(-PI / 2 + 2 * PI * i / n), a * math.sin(-PI / 2 + 2 * PI * i / n), None) for i in range(n)]
    elif n == 2:
        slots = [(0.0, -a, PI), (0.0, a, 0.0)]
    elif n == 3:
        slots = [(0.0, -a, PI), (-b, 0.0, PI / 2), (b, 0.0, -PI / 2)]
    elif n == 4 and tw < 1.3:
        slots = [(-0.25, -a, PI), (0.25, -a, PI), (-b, 0.0, PI / 2), (b, 0.0, -PI / 2)]
    else:
        slots = [(-0.35, -a, PI), (0.35, -a, PI), (-0.35, a, 0.0), (0.35, a, 0.0), (-b, 0.0, PI / 2), (b, 0.0, -PI / 2)]
    c, s, got = math.cos(psi), math.sin(psi), 0
    for (lx, ly, dy) in slots:
        if got >= n:
            break
        x, y = t["x"] + lx * c - ly * s, t["y"] + lx * s + ly * c
        yaw = math.remainder(psi + dy, 2 * PI) if dy is not None else math.atan2(t["x"] - x, -(t["y"] - y))
        o = R.aobj(ch, "chair", x, y, yaw)
        if not PL.hard_fails(R, cam, o, "chair") and R.put(o) is not None:
            got += 1
    return got


def _snap(R):
    return len(R.objs), len(R.tops), len(R.dropped), dict(R.count), set(R.used), getattr(R, "k_din", None)


def _restore(R, s):
    del R.objs[s[0]:], R.tops[s[1]:], R.dropped[s[2]:]
    R.count, R.used, R.k_din = s[3], s[4], s[5]


def _dine(R, dnp, din, where, cinfo, top, front, cam) -> list:
    M, D, W = R.M, R.D, R.W
    n = int(dnp.get("n", {"stools": "3", "table": "4", "banquette": "2"}[din]))
    ex = _dprefs(dnp)
    if din == "stools":
        stool = R.pick("stool", None, w=(0.3, 0.6), d=(0.3, 0.6), h=(0.62, 0.86), extra=ex)
        if where == "wall":

            if R.put(R.proc_wall(bar_ledge3(M, 1.3 if n <= 3 else 1.9, top, front), "bar_counter", "bar_table", 3,
                                 D - 1.62, gap=0.005)) is None:
                return ["dining:bar_counter"]
            R.k_din = ("ledge",)
            pts = [(0.62, 1.62 + (i - (n - 1) / 2) * 0.5, -PI / 2) for i in range(n)]
        else:
            pts = _stool_line(cinfo, n)
        got = 0
        for (x, y, yaw) in pts:
            o = R.aobj(stool, "stool", x, y, yaw)
            if o is not None and not PL.hard_fails(R, cam, o, "stool") and R.put(o) is not None:
                got += 1
        return [] if got == n else [f"dining:stools {got}/{n}"]
    ch = R.pick("chair", None, w=(0.38, 0.55), d=(0.38, 0.6), h=(0.75, 1.0), extra=ex)
    if din == "banquette":
        bl = 1.3 if dnp.get("size", "small") == "small" else 1.8
        tp = B.table_proc(M, 0.7, 0.7, 0.74, top=_tmat(M, dnp) if dnp.get("prefs") else WOOD_FIX,
                          legs=M.metal("black"), round_=True)
        if where == "wall":
            bw, bs, tx, ty, cx, cy, cyaw, ax = 3, D - 1.62, 0.95, 1.62, 1.62, 1.62, -PI / 2, PI / 2
        else:
            bw, bs, tx, ty, cx, cy, cyaw, ax = 2, W - 3.9, 3.9, D - 0.95, 3.9, D - 1.62, PI, 0.0
        bench = R.proc_wall(bench3(M, bl), "banquette", "bench", bw, bs, gap=0.01)
        tb = R.proc(tp, "table", "dining_table", tx, ty, 0.0)
        if PL.hard_fails(R, cam, bench, "bench") or R.put(bench) is None or \
                PL.hard_fails(R, cam, tb, "table") or R.put(tb) is None:
            return ["dining:banquette"]
        R.k_din = ("banquette", tx, ty, ax)
        if ch is not None and n >= 2:
            o = R.aobj(ch, "chair", cx, cy, cyaw)
            if PL.hard_fails(R, cam, o, "chair") or R.put(o) is None:
                return ["dining:chair"]
        return []
    x, y, yaw = DIN_AT[where]
    if dnp.get("shape", "rect") == "round":
        dia = 0.8 if dnp.get("size", "small") == "small" else 1.1
        t = R.proc(B.table_proc(M, dia, dia, 0.74, top=_tmat(M, dnp), legs=M.metal("black"), round_=True), "table",
                   "dining_table", x, y, 0.0)
    else:
        big = dnp.get("size") == "large"
        ta = R.pick("dining_table", None, w=(1.3, 1.9) if big else (0.75, 1.15), d=(0.75, 1.0) if big else (0.6, 0.9),
                    h=(0.7, 0.8), extra=ex)
        t = R.aobj(ta, "dining_table", x, y, yaw, 0.0, 1.0, None) if ta is not None else None
    if t is None or PL.hard_fails(R, cam, t, "table") or R.put(t) is None:
        return ["dining:table"]
    R.k_din = ("table", x, y, yaw)
    got = _chairs(R, t, ch, n, dnp.get("shape") == "round", cam) if ch is not None else 0
    return [] if got == n else [f"dining:chairs {got}/{n}"]


def _dining(R, dnp, din, cinfo, top, front, cam) -> list:
    if din == "none":
        return []
    vals = DINING_VALUES["where"]
    pr = (dnp.get("rank") or {}).get("where")
    order = sorted(vals, key=lambda v: (-pr.get(v, 0.0), vals.index(v))) if pr else (
        [dnp["where"]] if "where" in dnp else list(DIN_DEFAULT[din]))
    order = [w for w in order if w in DIN_WHERE[din] and (w != "island" or cinfo) and (w != "centre" or not cinfo)]
    if not order:
        return [f"dining:{din}:no_spot"]
    for w in order:
        s = _snap(R)
        if not _dine(R, dnp, din, w, cinfo, top, front, cam):
            R.k_din_where = w
            return []
        _restore(R, s)
    R.k_din_where = order[0]
    return _dine(R, dnp, din, order[0], cinfo, top, front, cam)


def _pendant_gen(R, cinfo):
    if cinfo:
        sp = min(0.6, cinfo["L"] / 3)
        c, s = math.cos(cinfo["yaw"]), math.sin(cinfo["yaw"])
        return [(cinfo["x"] + c * d, cinfo["y"] + s * d, 0.85, 0.17) for d in (-sp, 0.0, sp)]
    k = getattr(R, "k_din", None)
    if k and k[0] in ("table", "banquette"):
        c, s = math.cos(k[3]), math.sin(k[3])
        return [(k[1] + c * d, k[2] + s * d, 0.915, 0.12) for d in (-0.34, 0.0, 0.34)]
    if k and k[0] == "ledge":
        return [(0.42, y, 0.715, 0.12) for y in (1.12, 1.62, 2.12)]
    return [(x, 2.3, 0.85, 0.17) for x in (1.8, 2.5, 3.2)]


def kitchen(R):
    hints(R)
    P = R.P
    W, D = R.W, R.D
    R.front_fill3 = lambda _R: None
    R.plant_spots, R.lamp_spots = [], []

    kproc = P.kind["floor3"][2].get("kproc")
    if kproc:
        if kproc == "checker":
            mat = {"pat": {"kind": "checker", "cols": [[0.93, 0.92, 0.89], [0.07, 0.07, 0.08]], "tile": [1.2, 1.2], "n": 4},
                   "rough": 0.25}
        else:
            mat = {"pat": {"kind": "mosaic", "cols": [B.rgb(c) for c in ("#b4633e", "#a65736", "#c2744b", "#d6c9b3")],
                           "tile": [1.2, 1.2], "n": 4, "seed": 5}, "rough": 0.85}
        R.put(R.proc(B.floor_skin(mat, W - 0.02, D - 0.02), "floor_tiles", "floor_skin", W / 2, D / 2, 0.0, layer="floor"))

    raw = P.kind["klayout"][2]
    PL.place(R, SPACE, raw, raw["p"])


def _arrange(R, lp, preset=None):
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    g = _geo(lp)
    G = GEO[preset] if preset else g
    lay = preset or g["lay"]
    front = P.kind["kcab"][2]["front"]
    upp = P.kind["kupper"][2]
    upk = upp["kind"]
    cp = P.kind["kcounter"][2]
    top = dict(cp["top"])
    sp = P.kind["ksplash"][2]
    splash = top if sp.get("same") else sp["mat"]
    dnp = P.kind["kdining"][2]
    din = dnp["kind"]
    din_b1 = preset is not None and not any(k in dnp for k in DINING_VALUES if k != "kind")
    theme = P.decor.get("theme")
    fx = set(P.fx_kinds)
    cam = view.EyeCam(R.sh)
    fails = []
    R.k_din = None

    steel = M.metal("steel")
    fw, fs = G["fridge"]
    fr_o = R.put(R.proc_wall(B.tall_unit(M, 0.75, 2.05, 0.65, steel, fridge=True), "fridge", "fridge", fw, fs, gap=0.01))
    if fr_o is None:
        fails.append("fridge")
    if G.get("hood"):
        R.put(R.proc_wall(B.range_hood(M, 0.6, "steel"), "hood", "range_hood", G["hood"][0], G["hood"][1], z=1.6,
                          gap=0.005, placement="wall_mounted"))

    tt = cp.get("t", 0.04)


    slab = 0.02 if tt > 0.045 else 0.0
    walltops, seg_lines, run_ids = [], [], []
    for i, (wall, s0, s1, sk, hb) in enumerate(G["runs"]):
        L, sc = s1 - s0 - 0.02, (s0 + s1) / 2
        p = B.cabinet_run(M, P, L, depth=0.6, h=0.9, door="shaker", front=front, top=top,
                          sink_at=None if sk is None else sc - sk, hob_at=None if hb is None else sc - hb,
                          seed=P.seed + i, faucet_h=0.18, slab=slab)
        _apron(p, L, 0.6)
        if slab:
            p.box([0, -0.01, 0.9 + slab / 2], [L + 0.02, 0.62, slab], "t")


        o = R.put(R.proc_wall(p, "counter", "kitchen_cabinet", wall, sc, gap=0.005, nest=list(run_ids)))
        if o is None:
            fails.append(f"run:{wall}")
            continue
        run_ids.append(o["id"])
        walltops += _tops_of_run(R, o, wall, s0, s1, [c for c in (sk, hb) if c is not None])
        if wall == 1:
            continue
        skin_wall(R, wall, splash, z0=0.9, z1=1.45, s0=s0, s1=s1, base="backsplash")
        seg_lines.append((wall, s0, s1))
    up_open = "span" in upp
    if up_open:
        ufront, uwood, uh, uzs = _upper_look(M, upp, front)
    segs = _up_segs(g, upp["span"]) if up_open and upp["span"] != SPAN_BASE else G["uppers"]
    if up_open and upp["span"] == SPAN_BASE:
        old = ((getattr(P, "open", None) or {}).get("upper_cabinets") or {}).get("override", {}).get("span")
        same = old in UPPER_VALUES["span"] and [tuple(x) for x in _up_segs(g, old)] == [tuple(x) for x in segs]
        R.keep3_same = (set(getattr(R, "keep3_same", ())) | {("upper_cabinets", "span")} if same else
                        set(getattr(R, "keep3_same", ())) - {("upper_cabinets", "span")})
    for (wall, s0, s1) in segs:
        if upk == "none" or s1 - s0 < 0.45:
            continue
        if not up_open:
            R.put(R.proc_wall(uppers3(M, s1 - s0 - 0.02, upk, front), "upper", "wall_cabinet", wall, (s0 + s1) / 2,
                              z=1.45 if upk != "open" else 1.47, gap=0.005, placement="wall_mounted"))
        elif R.put(R.proc_wall(uppers3(M, s1 - s0 - 0.02, upk, ufront, h=uh, wood=uwood, zs=uzs), "upper",
                               "wall_cabinet", wall, (s0 + s1) / 2, z=1.45 if upk != "open" else 1.47, gap=0.005,
                               placement="wall_mounted")) is None:
            fails.append("upper")

    xtops, cinfo = [], None
    for k, ex in enumerate(G.get("extra", [])):
        x, y, yaw, L, dep, hob = ex[:6]
        ck = ex[6] if len(ex) > 6 else {"island": "island", "peninsula": "peninsula"}.get(lay, "run2")
        base, typ = XNAME[ck]
        ob = R.proc(_centre_parts(M, P, lp, ck, L, dep, hob, front, top, k), base, typ, x, y, yaw, nest=list(run_ids))
        if preset is None and ck != "run2":
            fails += _aisle(R, ob, ck, run_ids + ([fr_o["id"]] if fr_o else [])) + PL.hard_fails(R, cam, ob, base)
        o = R.put(ob)
        if o is None:
            fails.append(base)
        else:
            cinfo = dict(kind=ck, x=x, y=y, yaw=yaw, L=L, dep=dep)
            for (a, b) in (((-L / 2 + 0.08, -0.35), (0.35, L / 2 - 0.08)) if hob is not None else ((-L / 2 + 0.08, L / 2 - 0.08),)):
                ox, oy = B.rot((a + b) / 2, 0.0, yaw)
                t = {"id": o["id"], "x": round(x + ox, 4), "y": round(y + oy, 4), "yaw": yaw, "w": b - a, "d": dep - 0.2,
                     "z": 0.9, "hmax": 0.45}
                R.tops.append(t)
                xtops.append(t)

    stool = R.pick("stool", None, w=(0.3, 0.6), d=(0.3, 0.6), h=(0.62, 0.86)) if din_b1 and din == "stools" else None
    dx, dy = DINING_AT.get(lay, (1.15, 1.62))
    if not din_b1:
        fails += _dining(R, dnp, din, cinfo, top, front, cam)
    elif din == "stools":
        if lay == "island":
            pts = [(x, 1.33, PI) for x in (2.0, 2.6, 3.2)]
        elif lay == "peninsula":
            pts = [(2.97, y, PI / 2) for y in (2.1, 2.65, 3.2)]
        elif lay == "galley":
            pts = [(2.47, y, -PI / 2) for y in (1.55, 2.2, 2.85)]
        else:


            bl = R.put(R.proc_wall(bar_ledge3(M, 1.3, top, front), "bar_counter", "bar_table", 3, D - 1.62, gap=0.005))
            pts = [(0.62, y, -PI / 2) for y in (1.12, 1.62, 2.12)] if bl else []
        for (x, y, yaw) in pts:
            put_asset(R, "stool", "stool", x, y, yaw, a=stool)
    elif din == "table":
        ta = R.pick("dining_table", None, w=(0.75, 1.15), d=(0.6, 0.9), h=(0.7, 0.8))
        ch = R.pick("chair", None, w=(0.38, 0.55), d=(0.38, 0.6), h=(0.75, 1.0))
        if ta is not None:
            t = R.put(R.aobj(ta, "dining_table", dx, dy, PI / 2, 0.0, 1.0, None))
            if t is not None and ch is not None:
                tw, td = t["size"][0], t["size"][1]
                cd = ch["size_d_m"]
                for (x, y, yaw) in ((dx + td / 2 + cd / 2 + 0.03, dy - 0.25, -PI / 2),
                                    (dx + td / 2 + cd / 2 + 0.03, dy + 0.25, -PI / 2),
                                    (dx, dy - tw / 2 - cd / 2 - 0.03, PI), (dx, dy + tw / 2 + cd / 2 + 0.03, 0.0)):
                    put_asset(R, "chair", "chair", x, y, yaw, a=ch)
    elif din == "banquette":
        ch = R.pick("chair", None, w=(0.38, 0.55), d=(0.38, 0.6), h=(0.75, 1.0))
        tp = B.table_proc(M, 0.7, 0.7, 0.74, top=WOOD_FIX, legs=M.metal("black"), round_=True)
        if lay == "galley":
            R.put(R.proc_wall(bench3(M, 1.3), "banquette", "bench", 2, W - 3.9, gap=0.01))
            R.put(R.proc(tp, "table", "dining_table", 3.9, D - 0.95, 0.0))
            if ch is not None:
                put_asset(R, "chair", "chair", 3.9, D - 1.62, PI, a=ch)
        else:
            R.put(R.proc_wall(bench3(M, 1.3), "banquette", "bench", 3, D - 1.62, gap=0.01))
            R.put(R.proc(tp, "table", "dining_table", 0.95, 1.62, 0.0))
            if ch is not None:
                put_asset(R, "chair", "chair", 1.62, 1.62, -PI / 2, a=ch)

    cct = P.lighting["ceiling_cct_K"]
    if "k_pendants" in fx:
        for (x, y, drop, r) in (_pendant_spots(lay, din) if din_b1 and preset else _pendant_gen(R, cinfo)):
            p = globe_pendant(M, cct, drop=drop, r=r, s=P.light.get("globe_s", 9.0))
            lo, hi = p.bbox()
            R.put(R.proc(p, "pendant", "ceiling_lamp", x, y, 0.0, H - (hi[2] - lo[2]) - 0.005, layer="ceiling",
                         placement="ceiling"))
    if "k_spots" in fx:
        for y in SPOT_ROWS:
            p = track3(M, 3.2, 5, cct=P.light.get("spot_cct", 9000), s=P.light.get("spot_s", 30.0))
            lo, hi = p.bbox()
            R.put(R.proc(p, "track_spots", "ceiling_lamp", 2.4, y, 0.0, H - (hi[2] - lo[2]) - 0.003, layer="ceiling",
                         placement="ceiling"))
    if "k_sconces" in fx:
        for (w, s, z) in SCONCES:
            if lay == "galley" and w == 3:
                if s > 1.0:
                    R.put(R.proc_wall(sconce3(M, cct), "sconce", "wall_lamp", 2, W - 0.95, z=z, gap=0.005,
                                      placement="wall_mounted"))
                continue
            if w == 3 and s < 0.5:
                s = D - (SCONCE_Y3_FRIDGE_LEFT if G["fridge"] == (2, 4.4) else (3.85 if lay in ("L", "U") else 3.45))
            R.put(R.proc_wall(sconce3(M, cct), "sconce", "wall_lamp", w, s, z=z, gap=0.005, placement="wall_mounted"))
    if "k_undercab" in fx:
        for (wall, s0, s1) in seg_lines:
            cuts = sorted((o_, o_ + wd) for (w_, o_, wd, _sl, _h) in R.sh["windows"] if w_ == wall)
            pieces, cur = [], s0
            for (a, b) in cuts:
                if a > cur:
                    pieces.append((cur, min(a - 0.03, s1)))
                cur = max(cur, b + 0.03)
            pieces.append((cur, s1))
            for (a, b) in pieces:
                if b - a > 0.3:
                    R.put(R.proc_wall(strip3(M, b - a - 0.06, cct, P.light.get("strip_s", 36.0)), "undercab", "led_strip",
                                      wall, (a + b) / 2, z=1.418, gap=0.04, placement="wall_mounted"))

    tops = [t for t in walltops if t["x"] < 4.1] + xtops
    if theme == "k_cookware":
        if lay == "galley":
            rw, s_lo, s_hi = 3, 1.9, 2.75
        else:
            rw = 2
            s_hi = min(4.65, max(s1 for (w, s0, s1) in seg_lines if w == 2) - 0.12) if any(w == 2 for (w, _, _) in seg_lines) else 4.6
            s_lo = 3.4
            if fw == 2 and fs > s_lo:
                s_hi = min(s_hi, fs - 0.42)
        sup = next((t["id"] for t in walltops if t["wall"] == rw), None)
        R.put(R.proc_wall(rail3(M, s_hi - s_lo), "rail", "pot_rack", rw, (s_lo + s_hi) / 2, z=0.96, gap=0.005,
                          placement="wall_mounted", **({"on": sup} if sup else {})))
        for (t, f), kind in zip(_spots(tops, 4), ("dutch", "stock", "crock", "dutch")):
            _on_top(R, pot3(M, kind), "cookware", "cookware", t, f)
    elif theme == "k_herbs":
        k = 0
        for (t, f) in _spots(tops, 14):
            if k < 9 and _on_top(R, herb_pot(M, k), "herb", "plant", t, f) is not None:
                k += 1
    elif theme == "k_art":
        for i, (y, z, w_, h_) in enumerate(((1.3, 1.55, 0.5, 0.65), (1.95, 1.65, 0.42, 0.5), (1.95, 1.2, 0.42, 0.3))):
            if lay == "galley":
                R.put(R.proc_wall(_painting(R, w_, h_, i), "art", "painting", 2, W - (3.55 if i == 0 else 4.08),
                                  z=z + (0.15 if din == "banquette" else 0.0), gap=0.02, placement="wall_mounted"))
                continue
            if din == "banquette" and z < 1.4:
                continue
            R.put(R.proc_wall(_painting(R, w_, h_, i), "art", "painting", 3, D - y, z=z, gap=0.02, placement="wall_mounted"))
        for i, (t, f) in enumerate(_spots(tops, 4)):
            _on_top(R, vase3(M, i), "vase", "vase", t, f)
    return fails


SPACE = PL.LayoutSpace(values=LAYOUT_VALUES, geo_keys=GEO_KEYS, presets=LAYOUT_PRESET, arrange=_arrange,
                       consistent=_consistent, kinds=("plan", "centre"),

                       counts=(("hob", "centre", ("island", "peninsula")),))


def diversity_plans():
    lps = []
    for plan in LAYOUT_VALUES["plan"]:
        for fr in FRIDGE_OK[plan]:
            for cen in LAYOUT_VALUES["centre"]:
                turns = ("across",) if cen == "peninsula" else LAYOUT_VALUES["isl_turn"]
                hobs = ("wall", "island") if cen in ("island", "peninsula") else ("wall",)
                combos = [("1.9", "along", "wall")] if cen == "none" else \
                    list(itertools.product(LAYOUT_VALUES["isl_len"], turns, hobs))
                for L, turn, hob in combos:
                    lp = dict(plan=plan, centre=cen, isl_len=L, isl_turn=turn, fridge=fr, hob=hob)
                    if _consistent(dict(_LP0, **lp)):
                        lps.append(lp)
    dins = [("stools", w, n, "rect", "small") for w in ("wall", "island") for n in ("2", "3", "4")] + \
        [("table", w, n, s, z) for w in ("wall", "centre", "right")
         for (n, s, z) in (("2", "round", "small"), ("4", "rect", "small"), ("6", "rect", "large"))] + \
        [("banquette", w, "2", "round", "small") for w in ("wall", "right")] + [("none", "wall", "2", "rect", "small")]
    ups = [("closed", "left"), ("closed", "both"), ("closed", "all"), ("open", "both"), ("none", "left")]
    out = []
    for lp in lps:
        for (dk, w, n, s, z) in dins:
            for (uk, span) in ups:
                plan = {"spatial_layout": {"label": "p", "base": "Island Centered", "override": dict(lp, strict=True)},
                        "dining_seating": {"label": "d", "base": "Bar Stools at Counter",
                                           "override": dict(kind=dk, where=w, n=n, shape=s, size=z)},
                        "upper_cabinets": {"label": "u", "base": "Closed Wall Cabinets",
                                           "override": dict(kind=uk, span=span, height="standard", finish="same")}}
                out.append((plan, {"plan/centre": f"{lp['plan']}/{lp['centre']}", "dining": dk,
                                   "fridge": lp["fridge"]}))
    return out


BUILDERS3[ROOM] = kitchen
