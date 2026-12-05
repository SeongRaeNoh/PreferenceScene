from __future__ import annotations

import itertools
import math
import random

from . import build as B, core, kit3, param_layout as PL, spec3, view
from .living3 import BUILDERS3, _spans
from .rooms import PI, hanging_plants, hints
from .waiting_room3 import (FELT, LACQUER, UPH_T5F, _base, _mats_into, chair3, fixed_asset, kmats, merge, rot90,
                            round_table3, shift, stool3)

ROOM = "library"
BOOKS = spec3.FIXED["art"][0] + ["#7a4a2c", "#2e4a6e", "#c99a3f", "#5a6b3a"]


def coffee_table3(P, M, w=0.9, d=0.5, h=0.42):
    if P.kit["kit"] != "artdeco":
        return kit3.coffee_table(P, M, w, d, h)
    p = core.Parts()
    _mats_into(p, P, M)
    p.rbox([0, 0, h - 0.02], [w, d, 0.04], "w", r=0.06)
    p.rbox([0, 0, h - 0.044], [w + 0.012, d + 0.012, 0.008], "m", r=0.06)
    for sx in (-w / 2 + 0.12, w / 2 - 0.12):
        p.rbox([sx, 0, (h - 0.048) / 2], [0.1, d - 0.08, h - 0.048], "w", r=0.04)
        p.box([sx, -d / 2 + 0.04 - 0.001, (h - 0.048) / 2], [0.06, 0.004, h - 0.09], "m")
    return p


def side_table3(P, M, s=0.45, h=0.55):
    if P.kit["kit"] != "artdeco":
        return kit3.side_table(P, M, s, h)
    p = core.Parts()
    _mats_into(p, P, M)
    p.cyl([0, 0, h - 0.015], s / 2, 0.03, "w", n=32, sm=True)
    p.cyl([0, 0, h - 0.034], s / 2 + 0.006, 0.008, "m", n=32)
    p.cyl([0, 0, (h - 0.038) / 2], s * 0.16, h - 0.038, "w", r2=s * 0.24, n=24, sm=True)
    p.cyl([0, 0, 0.012], s * 0.34, 0.024, "m", n=28)
    return p


def table3(P, M, w=2.0, d=0.9, h=0.75):
    if P.kit["kit"] != "artdeco":
        return kit3.dining_table(P, M, w, d, h)
    p = core.Parts()
    _mats_into(p, P, M)
    p.rbox([0, 0, h - 0.025], [w, d, 0.05], "w", r=0.08)
    p.rbox([0, 0, h - 0.054], [w + 0.012, d + 0.012, 0.008], "m", r=0.08)
    for sx in (-w / 2 + 0.25, w / 2 - 0.25):
        p.rbox([sx, 0, (h - 0.058) / 2], [0.16, d - 0.25, h - 0.058], "w", r=0.07)
        p.box([sx, -(d - 0.25) / 2 - 0.001, (h - 0.058) / 2], [0.05, 0.004, h - 0.12], "m")
        p.rbox([sx, 0, 0.02], [0.3, d - 0.15, 0.04], "w", r=0.04)
    return p


def desk3(P, M, w=1.5, d=0.75, h=0.76):
    k = P.kit["kit"]
    p = core.Parts()
    _mats_into(p, P, M)
    top = "s" if k == "contemporary" else "w"
    p.rbox([0, 0, h - 0.02], [w, d, 0.04], top, r=0.012)
    if k == "traditional":
        p.rbox([0, 0, h - 0.046], [w + 0.02, d + 0.02, 0.014], "w", r=0.006)
        for sx in (-w / 2 + 0.22, w / 2 - 0.22):
            p.box([sx, 0, (h - 0.054) / 2], [0.42, d - 0.08, h - 0.054], "w")
            for j in range(3):
                z = 0.1 + j * (h - 0.2) / 3 + (h - 0.2) / 6
                p.box([sx, -(d - 0.08) / 2 - 0.006, z], [0.36, 0.012, (h - 0.2) / 3 - 0.03], "w")
                p.sph([sx, -(d - 0.08) / 2 - 0.02, z], 0.014, "m", sm=True)
        p.box([0, -(d - 0.08) / 2 + 0.01, h - 0.11], [w - 0.88, 0.02, 0.1], "w")
        return p
    if k == "artdeco":
        for sx in (-w / 2 + 0.035, w / 2 - 0.035):
            p.rbox([sx, 0, (h - 0.04) / 2 + 0.002], [0.07, d - 0.004, h - 0.04], "w", r=0.03)
        p.box([0, -d / 2 + 0.002, h - 0.02], [w - 0.02, 0.006, 0.012], "m")
        p.rbox([0, -d / 2 + 0.2, h - 0.12], [w * 0.5, 0.36, 0.16], "w", r=0.03)
        p.box([0, -d / 2 + 0.018, h - 0.12], [w * 0.3, 0.006, 0.014], "m")
        return p
    lg = {"industrial": "k", "contemporary": "m"}.get(k, "w")
    kit3._legs(p, k, w - 0.04, d - 0.04, h - 0.04 + 0.004, 0.05, lg, r=0.022)
    dw = w * 0.42 if k != "contemporary" else w * 0.36
    fm = {"industrial": "k", "contemporary": "s"}.get(k, "w")
    p.box([w / 2 - dw / 2 - 0.09, 0.0, h - 0.04 - 0.075], [dw, d - 0.12, 0.15], fm)
    for j in range(2):
        x = w / 2 - 0.09 - dw * (0.25 + 0.5 * j)
        p.box([x, -(d - 0.12) / 2 - 0.006, h - 0.115], [dw / 2 - 0.02, 0.012, 0.12], fm)
        p.sph([x, -(d - 0.12) / 2 - 0.02, h - 0.115], 0.012, "m", sm=True)
    if k == "industrial":
        for sy in (-d / 2 + 0.05, d / 2 - 0.05):
            p.box([0, sy, 0.15], [w - 0.1, 0.025, 0.025], "k")
    return p


def office_chair3(P, M):
    p = core.Parts()
    X = _mats_into(p, P, M)
    for i in range(5):
        a = i * 2 * PI / 5
        p.box([0.15 * math.sin(a), -0.15 * math.cos(a), 0.06], [0.04, 0.3, 0.035], "m", rz=a)
        p.sph([0.29 * math.sin(a), -0.29 * math.cos(a), 0.025], 0.025, "k")
    p.cyl([0, 0, 0.26], 0.025, 0.36, "m", n=16)
    p.rbox([0, 0, 0.49], [0.52, 0.5, 0.1], "u", r=0.04)
    p.rbox([0, 0.22, 0.82], [0.48, 0.09, 0.5], "u", r=0.05)
    p.box([0, 0.24, 0.5], [0.06, 0.04, 0.2], "m")
    for sx in (-0.27, 0.27):
        p.box([sx, 0.0, 0.62], [0.035, 0.3, 0.03], _frk(P))
        p.box([sx, 0.08, 0.565], [0.03, 0.03, 0.09], "m")
    del X
    return p


def _frk(P):
    return {"industrial": "k", "contemporary": "s", "rattan": "c"}.get(P.kit["kit"], "w")


def _carcass(P, M, X):
    k = P.kit["kit"]
    return {"contemporary": X["white"], "industrial": X["wood"] if IND_PIPE else X["black"]}.get(k, X["wood"])


def _lit_mat(p):
    p.mat("led", **{"rgb": [1.0, 0.86, 0.66], "emit": 22.0, "emit_rgb": list(B.cct_rgb(2900)), "rough": 0.4})


def bookcase3(P, M, w, h, d, seed, lit=False, legs=False, shelves=None, fill=0.9, deco=None, trim=True):
    k = P.kit["kit"]
    X = kmats(P, M)
    car = _carcass(P, M, X)
    back = {"industrial": X["wood"]}.get(k)
    lift = 0.12 if (legs and k in ("scandi", "midcentury")) else 0.0
    hb = h - lift - (0.07 if (trim and k in ("traditional", "artdeco")) else 0.0)
    n = shelves or max(2, round(hb / 0.36))
    p = B.bookcase(M, w, hb, d, n, BOOKS, seed, carcass=car, books=True, back=back, fill=fill, deco=deco)
    shift(p, 0, 0, lift)
    p.mat("m", **X["metal"])
    p.mat("k", **X["black"])
    if k == "industrial" and IND_PIPE:
        p.parts = [q for q in p.parts if not (q["p"] == "box" and q["m"] == "c" and q["s"][0] <= 0.026 and q["s"][2] > 0.5)]
        ncol = max(1, round(w / 0.9))
        for i in range(ncol + 1):
            for sy in (-d / 2 + 0.017, d / 2 - 0.017):
                p.cyl([-w / 2 + 0.017 + (w - 0.034) * i / ncol, sy, hb / 2], 0.017, hb, "k", n=16)
    p.mat("cw", **car)
    if lift:
        p.mat("lw", **X["wood"])
        kit3._legs(p, k, w - 0.02, d - 0.02, lift + 0.004, 0.04, "lw", r=0.022)
    if not trim:
        pass
    elif k == "traditional":
        p.rbox([0, -0.004, hb + 0.035], [w + 0.06, d + 0.03, 0.07], "cw", r=0.02)
        p.box([0, -0.012, 0.045], [w + 0.02, d + 0.016, 0.09], "cw")
    elif k == "artdeco":
        p.rbox([0, 0, hb + 0.03], [w - 0.08, d - 0.04, 0.06], "cw", r=0.02)
        for sx in (-w / 2 + 0.0125, w / 2 - 0.0125):
            p.box([sx, -d / 2 - 0.002, hb / 2], [0.014, 0.006, hb - 0.01], "m")
        p.box([0, -d / 2 - 0.002, hb - 0.0125], [w - 0.02, 0.006, 0.014], "m")
        p.box([0, -d / 2 + 0.018, hb + 0.062], [w - 0.12, 0.006, 0.012], "m")
    elif k == "industrial" and not IND_PIPE:
        for sx in (-w / 2 - 0.013, w / 2 + 0.013):
            for sy in (-d / 2 + 0.013, d / 2 - 0.013):
                p.box([sx, sy, (hb + lift) / 2], [0.026, 0.026, hb + lift], "k")
        t = 0.025
        for i in range(n + 1):
            z = 0.08 + (hb - 0.08 - t) * i / n
            p.box([0, -d / 2 - 0.004, lift + z + t / 2], [w - 0.004, 0.008, 0.03], "k")
    elif k == "contemporary":
        p.box([0, 0, 0.03], [w - 0.06, d - 0.06, 0.06], "m")
    if lit:
        _lit_mat(p)
        t = 0.025
        levels = [0.08 + (hb - 0.08 - t) * i / n for i in range(n + 1)]
        for z in levels[1:]:
            p.box([0, -d / 2 + 0.025, lift + z - 0.007], [w - 0.07, 0.014, 0.008], "led")
    return p


def builtin_run(P, M, n, pitch, h, d, lit=False, **fill):
    k = P.kit["kit"]
    run = None
    hu = h - (0.07 if k in ("traditional", "artdeco") else 0.0)
    for i in range(n):
        u = bookcase3(P, M, pitch - 0.004, hu, d, P.seed + i, lit, trim=False, **fill)
        shift(u, -n * pitch / 2 + pitch * (i + 0.5), 0, 0)
        run = u if run is None else merge(run, u)
    L = n * pitch - 0.006
    X = kmats(P, M)
    run.mat("cw", **_carcass(P, M, X))
    run.mat("m", **X["metal"])
    if k == "traditional":
        run.rbox([0, -0.004, hu + 0.035], [L, d + 0.03, 0.07], "cw", r=0.02)
        run.box([0, -0.012, 0.045], [L - 0.004, d + 0.016, 0.09], "cw")
    elif k == "artdeco":
        run.rbox([0, 0, hu + 0.035], [L - 0.006, d - 0.02, 0.07], "cw", r=0.02)
        for i in range(n + 1):
            x = min(max(-n * pitch / 2 + pitch * i, -L / 2 + 0.007), L / 2 - 0.007)
            run.box([x, -d / 2 - 0.002, hu / 2], [0.014, 0.006, hu - 0.01], "m")
    elif k == "contemporary":
        run.box([0, -0.002, 0.03], [L - 0.04, d - 0.06, 0.06], "m")
    elif k == "industrial":
        run.mat("k", **X["black"])
        for i in range(n + 1):
            x = min(max(-n * pitch / 2 + pitch * i, -L / 2 + 0.015), L / 2 - 0.015)
            run.box([x, -d / 2 - 0.006, h / 2], [0.03, 0.012, h - 0.004], "k")
        run.box([0, -d / 2 - 0.006, h - 0.03], [L - 0.004, 0.012, 0.05], "k")
    return run


STACK_H = 1.05
STACK_X, STACK_Y = 3.2, (1.95, 3.55)


def double_case3(P, M, w, h, d, seed, lit=False):
    a = bookcase3(P, M, w, h, d, seed, lit)
    b = bookcase3(P, M, w, h, d, seed + 7, lit)
    rot90(b, 2)
    shift(a, 0, -d / 2 - 0.003, 0)
    shift(b, 0, d / 2 + 0.003, 0)
    return merge(a, b)


def shelf_wall3(P, M, w, n, seed, zgap=0.4, d=0.26, lit=False):
    X = kmats(P, M)
    p = B.shelf_wall(M, w, n, BOOKS, seed, zgap=zgap, d=d, mat=X["wood"] if P.kit["kit"] == "industrial" else
                     _carcass(P, M, X), books=True, brackets=False)
    if lit:
        _lit_mat(p)
        for j in range(1, n):
            p.box([0, -d / 2 + 0.03, j * zgap - 0.007], [w - 0.08, 0.014, 0.008], "led")
    return p


def window_seat3(P, M, w, d=0.5, h=0.45):
    p = B.window_seat(M, P, w, d, h)
    X = kmats(P, M)
    k = P.kit["kit"]
    p.mats["b"] = {"contemporary": X["white"]}.get(k, X["wood"])
    if k == "artdeco":
        p.mat("m", **X["metal"])
        p.box([0, -d / 2 - 0.002, (h - 0.08) * 0.85], [w - 0.04, 0.006, 0.014], "m")
    return p


def ladder3(P, M, h=2.7):
    X = kmats(P, M)
    k = P.kit["kit"]
    p = core.Parts()
    p.mat("l", **({"industrial": X["black"], "contemporary": X["chrome"]}.get(k, X["wood"])))
    p.mat("m", **M.metal("brass"))
    for sx in (-0.22, 0.22):
        p.box([sx, 0, h / 2], [0.035, 0.05, h], "l")
        p.cyl([sx, 0, 0.03], 0.03, 0.04, "m", ax="y", n=14)
    for j in range(8):
        p.cyl([0, 0, 0.32 + j * 0.3], 0.016, 0.44, "l", ax="x", n=12)
    p.box([0, 0.025, h - 0.02], [0.5, 0.05, 0.03], "m")
    return p


def raised_panels(mat, w, h, pw=0.55, ph=0.62):
    p = core.Parts()
    p.mat("f", **mat)
    p.mat("r", **dict(mat, rough=0.5))
    p.box([0, 0, h / 2], [w, 0.012, h], "f")
    nx, nz = max(1, round(w / pw)), max(1, round(h / ph))
    cw, ch = w / nx, h / nz
    fw = 0.07
    for i in range(nx + 1):
        x = -w / 2 + i * cw
        x = min(max(x, -w / 2 + fw / 2), w / 2 - fw / 2)
        p.box([x, -0.012, h / 2], [fw, 0.016, h - 0.004], "r")
    for j in range(nz + 1):
        z = min(max(j * ch, fw / 2), h - fw / 2)
        p.box([0, -0.014, z], [w - 0.004, 0.016, fw], "r")
    return p


NIGHT = spec3.NIGHT
KIT_LIB = {k: dict(v) for k, v in spec3.KIT.items() if k != "Rattan & Cane"}
KIT_LIB["Art Deco"] = dict(kit="artdeco", wood="acg:Wood067", rough=0.06, metal="brass",
                           styles={"art_deco_glam": 1.0}, materials={"wood": 0.5, "metal": 0.5})


KIT_LIB["Scandinavian"].update(wood_mul="#d3b88b")
KIT_LIB["Mid-Century Modern"].update(wood_mul="#78482a")
KIT_LIB["Industrial"].update(wood_mul="#4b3a2e")


LOUNGE_SIDE_LAMPS = False


IND_PIPE = False

WALL_LIB = dict(spec3.WALL)
FEATURE_LIB = {"Plain Paint": None, "Patterned Wallpaper": spec3.FEATURE["Patterned Wallpaper"],
               "Exposed Brick": spec3.FEATURE["Exposed Brick"], "Wood Panelling": dict(panels3="wood"),
               "Fabric Panels": dict(panels3="fabric")}
FLOOR_LIB = {"Polished Hardwood": dict(surface="acg:WoodFloor051", gloss3=0.16),
             "Large Patterned Rug": dict(big_rug=True, surface="acg:WoodFloor043"),
             "Polished Concrete": dict(surface="acg:Concrete030"),
             "Marble Checkerboard": dict(surface="acg:WoodFloor051", checker3=True),
             "Cork Tiles": dict(surface="acg:Cork002")}
SHELF_LIB = {"Floor-to-Ceiling Built-ins": dict(kind="builtin"), "Freestanding Bookcases": dict(kind="freestanding"),
             "Floating Wall Shelves": dict(kind="floating"), "Central Book Stacks": dict(kind="stacks")}
SEAT_LIB = {"Reading Circle": dict(p="circle"), "Window Seats": dict(p="window"), "Lounge Groups": dict(p="lounge"),
            "Reading Corner": dict(p="corner")}
WORK_LIB = {"Writing Desk": dict(kind="desk"), "Long Shared Table": dict(kind="table"),
            "Study Carrels": dict(kind="carrels"), "No Desk": dict(kind="none")}
LIGHT_LIB = {
    "Bright Daylight": dict(spec3.LIGHT3["Bright Daylight"], hdri="reading_room"),


    "Warm Lamp Glow": dict(spec3.LIGHT3["Warm Lamp Glow"]),
    "Green Banker's Lamps": dict(cct=2700, W=80, win=0, wcct=6500, lamps=True, fx=["banker3"], hdri="fireplace",
                                 hdri_s=0.3, ev=0.5, backdrop=NIGHT),
    "Lit Bookshelves": dict(cct=2900, W=80, win=0, wcct=6500, lamps=False, fx=["shelflit3"], hdri="fireplace",
                            hdri_s=0.3, ev=0.4, backdrop=NIGHT),
    "Hidden Cove Glow": dict(spec3.LIGHT3["Hidden Cove Glow"]),
}
DECOR_LIB = {"Books Only": dict(theme="lib_books", n=0, art=0, cats={}),
             "Indoor Plants": dict(theme="lib_plants", n=0, art=0, cats={}),
             "Clock, Trunk & Globe": dict(theme="lib_vintage", n=0, art=0, cats={}),
             "Abstract Paintings": dict(theme="lib_abstract", n=0, art=0, cats={}),
             "Classical Busts": dict(theme="lib_busts", n=0, art=0, cats={})}


UPH_LIB = {k: dict(v) for k, v in UPH_T5F.items()}
UPH_LIB["Mustard Yellow"].update(col="#7a6c00", pillow="#917d1b")


UPH_LIB["Mustard Yellow"].update(col="#8a7a00", pillow="#a38d20")

spec3.SPEC[ROOM] = {
    "furniture_style": ("fstyle", KIT_LIB),
    "wall_color": ("wallcol", WALL_LIB),
    "feature_wall": ("fwall", FEATURE_LIB),
    "flooring_type": ("floor3", FLOOR_LIB),
    "upholstery": ("uphol", UPH_LIB),
    "shelving_configuration": ("shelving3", SHELF_LIB),
    "seating_arrangement": ("libseat3", SEAT_LIB),
    "workspace_integration": ("work3", WORK_LIB),
    "lighting_scheme": ("light3", LIGHT_LIB),
    "decor_theme": ("decor3", DECOR_LIB),
}
spec3.JEV_ALIAS[ROOM] = {}
spec3.ROOM_FIXED[ROOM] = {"window3": ("Fixed", dict(kind="roman"))}
spec3.EXPOSURE[ROOM] = 0.0


CLOCK, TRUNK, GLOBE = "6a6a154724fc", "4caf55c34b3a", "0318ad51a729"
BUSTS = ("13fa87da848f", "dd50296725c5", "3c90214c4588")
DECOR_SPOTS = [(3.2, 4.75), (0.8, 4.75), (3.2, 4.05), (2.75, 0.8), (3.2, 1.5), (1.65, 0.75),
               (0.5, 4.85), (2.7, 4.85), (2.65, 0.55), (5.95, 4.8), (2.0, 2.85), (5.95, 0.6)]


def _put(R, parts, base, typ, x, y, yaw, z=0.0, top=False, **kw):
    o = R.put(R.proc(parts, base, typ, x, y, yaw, z, **kw))
    if o is not None and top:
        R.tops.append(dict(R.top_of(o), id=o["id"]))
    return o


def _got(o, miss, name):
    if o is None:
        miss.append(name)
    return o


def _shelf_old(R, lp, kind, lit):
    P, M, H = R.P, R.M, R.H
    R.shelf_tops3 = []
    miss = []
    if kind == "builtin":


        L = 4 * 0.98
        _got(R.put(R.proc_wall(builtin_run(P, M, 4, 0.98, H - 0.03, 0.38, lit, **_fill(lp)), "builtin_shelf", "bookshelf",
                               3, R.wall_len(3) - L / 2 - 0.004, gap=0.004)), miss, "builtin_shelf")
        if lp["sh_ladder"] == "yes":
            _got(R.put(R.proc_wall(ladder3(P, M, 2.75), "ladder", "ladder", 3, 4.1, gap=0.43)), miss, "ladder")
    elif kind == "freestanding":
        for i, (s, h) in enumerate(((0.55, 1.3), (1.7, 2.1), (2.85, 1.65), (4.0, 2.35))):
            o = _got(R.put(R.proc_wall(bookcase3(P, M, 0.8, h, 0.36, P.seed + 10 + i, lit, legs=True, **_fill(lp, 0.3)),
                                       "bookcase", "bookshelf", 3, s, gap=0.02)), miss, "bookcase")
            if o is not None and h < 1.8:
                R.shelf_tops3.append(dict(R.top_of(o), id=o["id"], hmax=0.6))
        if lp["sh_ladder"] == "yes":
            _got(R.put(R.proc_wall(ladder3(P, M, 2.3), "ladder", "ladder", 3, 4.0, gap=0.41)), miss, "ladder")
    elif kind == "floating":
        for i, s in enumerate((0.85, 2.45, 4.05)):
            _got(R.put(R.proc_wall(shelf_wall3(P, M, 1.25, 4, P.seed + 20 + i, lit=lit), "wall_shelves", "shelf", 3, s,
                                   z=0.95, gap=0.005, placement="wall_mounted")), miss, "wall_shelves")
    else:


        for i, y in enumerate(STACK_Y):
            o = _got(_put(R, double_case3(P, M, 1.25, STACK_H, 0.28, P.seed + 30 + 2 * i, lit), "book_stack", "bookshelf",
                          STACK_X, y, PI / 2), miss, "book_stack")
            if o is not None:
                R.shelf_tops3.append(dict(R.top_of(o), id=o["id"], hmax=0.5))
    return miss


def _seat_old(R, lay):
    P, M = R.P, R.M
    miss = []

    def put(*a, **kw):
        return _got(_put(R, *a, **kw), miss, a[1])
    arm = lambda: chair3(P, M, 0.74, 0.78, 0.44, 0.95)
    if lay == "circle":
        cx, cy, rr = 1.65, 2.65, 0.88
        tb = put(round_table3(P, M, 0.42, 0.46), "reading_table", "coffee_table", cx, cy, 0.0, top=True)
        nest = {"nest": [tb["id"]]} if tb else {}
        if tb:
            R.lamp_tops.append(R.tops[-1])
        for i in range(4):
            a = PI / 4 + i * PI / 2
            x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
            put(arm(), "armchair", "armchair", x, y, B.yaw_to(x, y, cx, cy), **nest)
        R.lamp_spots = [(0.65, 1.3), (2.6, 4.2)]
        R.focus = [(cx, cy)]
    elif lay == "window":
        R.seat_tops3 = []
        for s in (1.85, 4.55):
            o = _got(R.put(R.proc_wall(window_seat3(P, M, 1.22), "window_seat", "window_seat", 2, s, gap=0.005,
                                       ko_ok=True)), miss, "window_seat")
            if o is not None:
                R.seat_tops3.append(dict(R.top_of(o, z=o["z"] + 0.45), id=o["id"]))
        R.lamp_spots = [(0.65, 4.7), (3.2, 4.75)]
        R.focus = [(3.2, 4.4)]
    elif lay == "lounge":


        for yc, L, n in ((1.6, 1.8, 3), (4.0, 1.6, 2)):
            put(chair3(P, M, L, 0.86, 0.44, 0.88, n=n), "sofa", "sofa", 1.0, yc, PI / 2)
            put(coffee_table3(P, M, 0.9, 0.5, 0.42), "coffee_table", "coffee_table", 1.8, yc, PI / 2, top=True)
            put(arm(), "armchair", "armchair", 2.46, yc, -PI / 2)
        if LOUNGE_SIDE_LAMPS:
            for sy in (2.22, 3.38):
                o = put(side_table3(P, M, 0.42, 0.55), "side_table", "side_table", 2.46, sy, 0.0, top=True)
                if o is not None:
                    R.lamp_tops.append(R.tops[-1])
        R.lamp_spots = [(2.6, 2.85), (0.55, 2.85)]
        R.focus = [(1.6, 2.6)]
    else:
        x, y = 1.0, 4.1
        yaw = B.yaw_to(x, y, 3.2, 2.2)
        put(arm(), "armchair", "armchair", x, y, yaw)
        fx, fy = B.rot(0, -0.78, yaw)
        put(stool3(P, M, 0.52, 0.42, 0.42), "footstool", "ottoman", x + fx, y + fy, yaw)
        sx, sy = B.rot(0.62, 0.05, yaw)
        o = put(side_table3(P, M, 0.42, 0.55), "side_table", "side_table", x + sx, y + sy, yaw, top=True)
        if o is not None:
            R.lamp_tops.append(R.tops[-1])
        R.lamp_spots = [(0.65, 3.35), (2.0, 4.75)]
        R.focus = [(x, y)]
    return miss


def _work_old(R, kind):
    P, M = R.P, R.M
    R.desk_tops3 = []
    miss = []

    def put(*a, **kw):
        return _got(_put(R, *a, **kw), miss, a[1])
    if kind == "desk":
        o = put(desk3(P, M), "desk", "desk", 4.5, 3.3, 0.0, top=True)
        if o is not None:
            R.desk_tops3.append(R.tops[-1])
        put(office_chair3(P, M), "desk_chair", "office_chair", 4.5, 3.98, 0.0)
    elif kind == "table":
        o = put(table3(P, M, 2.0, 0.9, 0.75), "work_table", "dining_table", 4.56, 2.75, PI / 2, top=True)
        if o is not None:
            R.desk_tops3.append(R.tops[-1])
        ch = lambda: chair3(P, M, 0.5, 0.52, 0.46, 0.9, arms=())
        for (x, y, yaw) in ((3.82, 2.35, PI / 2), (3.82, 3.15, PI / 2), (5.3, 2.35, -PI / 2), (5.3, 3.15, -PI / 2),
                            (4.56, 1.46, 0.0 + PI), (4.56, 4.04, 0.0)):
            put(ch(), "chair", "chair", x, y, yaw)
    elif kind == "carrels":
        for y in (1.78, 2.75, 3.72):
            p = B.carrel(M, 0.95, 0.62, 0.75, 1.3)
            p.mats["t"] = dict(_carrel_top(P, M))
            o = put(p, "carrel", "desk", 4.12, y, PI / 2)
            if o is not None:
                R.desk_tops3.append(dict(R.top_of(o), id=o["id"]))
            put(chair3(P, M, 0.5, 0.52, 0.46, 0.9, arms=()), "carrel_chair", "chair", 4.8, y, -PI / 2)
    return miss


def _carrel_top(P, M):
    X = kmats(P, M)
    return {"contemporary": X["white"]}.get(P.kit["kit"], X["wood"])


def feature_panels(R):
    F = R.P.feature or {}
    kind = F.get("panels3")
    if not kind:
        return
    M, H = R.M, R.H
    pieces = [(a, b, 0.0, H) for (a, b) in _spans(R, 2)]
    for (w, o, wd, sl, h) in R.sh["windows"]:
        if w == 2:
            pieces += [(o, o + wd, 0.0, sl - 0.01), (o, o + wd, sl + h + 0.01, H)]
    for (a, b, z0, z1) in pieces:
        L, Hh = b - a - 0.01, z1 - z0 - 0.006
        if L < 0.2 or Hh < 0.2:
            continue
        if kind == "wood":
            p = raised_panels({"acg": "acg:Wood049", "tile": [0.8, 0.8], "rough": 0.45}, L, Hh)
        else:
            felt = lambda c: M.fabric(c, "felt", 0.5)
            p = B.panel_grid(M, L, Hh, list(FELT) + [FELT[1], FELT[0]], max(1, round(L / 0.6)), max(1, round(Hh / 0.62)),
                             depth=0.05, gap=0.03, mat_fn=felt)
        R.put(R.proc_wall(p, "feature_panels", "wall_panel", 2, (a + b) / 2, z=z0 + 0.003, gap=0.002, layer="skin",
                          placement="wall_mounted"))


def floor3(R):
    F = R.P.kind["floor3"][2]
    if F.get("gloss3"):
        mat = R.M.acg(R.P.floor["material"], 2.0, rough=F["gloss3"])
        R.put(R.proc(B.floor_skin(mat, R.W - 0.02, R.D - 0.02), "floor_gloss", "floor_skin", R.W / 2, R.D / 2, 0.0,
                     layer="floor"))
    if F.get("checker3"):
        pat = {"kind": "checker", "cols": [[0.93, 0.92, 0.9], [0.07, 0.07, 0.08]], "tile": [2.0, 2.0], "n": 4}
        R.put(R.proc(B.floor_skin({"pat": pat, "rough": 0.12}, R.W - 0.02, R.D - 0.02), "floor_checker", "floor_skin",
                     R.W / 2, R.D / 2, 0.0, layer="floor"))


def _asset(R, a, base, x, y, yaw=0.0, z=0.0, scale=1.0, white=False, **kw):
    if a is None:
        R.dropped.append(f"{base}:no_asset")
        return None
    o = R.aobj(a, base, x, y, yaw, z, scale, None, **kw)
    if white:
        lum = sum(a.get("mean_srgb") or [0.6] * 3) / 3
        o["hsv_tint"] = [0.0, 0.12, round(min(2.0, 0.93 / max(lum, 0.05)), 3)]
    return R.put(o)


def _first_asset(R, a, base, spots, scale=1.0, white=False, **kw):
    for (x, y) in spots:
        o = R.aobj(a, base, x, y, 0.0, 0.0, scale, None, **kw) if a else None
        if o is not None and not R.conflict(o):
            return _asset(R, a, base, x, y, 0.0, 0.0, scale, white, **kw)
    R.dropped.append(f"{base}:no_valid_position")
    return None


GLOBE_SPOTS = [(3.2, 1.55), (2.72, 4.5), (2.75, 0.8), (1.65, 0.75), (2.0, 2.85), (5.95, 4.75), (5.95, 0.6)]


def _vintage(R, extra=()):
    a = fixed_asset("grandfather_clock", CLOCK)
    if a is not None:
        R.first([R.asset_wall(a, "grandfather_clock", 2, s, gap=0.03) for s in (3.2, 5.8, 0.6)])
    t = fixed_asset("chest_trunk", TRUNK)
    _first_asset(R, t, "trunk", [(0.85, 4.9), (3.2, 4.0), (2.75, 0.8), (1.65, 0.8), (2.0, 2.85), (5.95, 4.75),
                                 (5.95, 0.6)] + list(extra))
    g = fixed_asset("globe", GLOBE)
    _first_asset(R, g, "globe", GLOBE_SPOTS + list(extra), scale=2.1)


def _busts(R, spots, n_max=3):
    M = R.M
    n = 0
    for (x, y) in spots:
        if n >= n_max:
            break
        pl = R.put(R.proc(B.plinth(M, 0.4, 1.05, "#f3f1ec"), "pedestal", "plinth", x, y, 0.0))
        if pl is None:
            continue
        a = fixed_asset("sculpture", BUSTS[n])
        if a is not None:
            sc = min(1.0, R.fit_scale(a, 0.36, 0.36, 0.5, lo=0.6, hi=1.3))
            o = R.aobj(a, "bust", x, y, 0.0, 1.05, sc, None, on=pl["id"], placement="on_top")
            lum = sum(a.get("mean_srgb") or [0.6] * 3) / 3
            o["hsv_tint"] = [0.0, 0.12, round(min(2.0, 0.93 / max(lum, 0.05)), 3)]
            R.put(o)
        n += 1


def decor(R):
    P, M = R.P, R.M
    if P.decor.get("param"):
        return
    theme = P.decor.get("theme")
    used = set()
    if theme == "lib_plants":
        n = 0
        for i, (x, y) in enumerate(DECOR_SPOTS):
            if n >= 5:
                break
            a = fixed_asset("plant", w=(0.3, 0.9), h=(0.75, 1.2), k=n, used=used)
            if a is None:
                break
            sc = min(1.5, 1.35 / a["size_h_m"], 0.72 / max(a["size_w_m"], a["size_d_m"]))
            o = _asset(R, a, "plant", x, y, 0.0, 0.0, sc)
            if o is not None:
                used.add(a["uid"])
                n += 1
        hanging_plants(R, 3)
        k = 0
        lamp_ids = {t["id"] for t in R.lamp_tops}
        for t in list(R.tops) + list(getattr(R, "shelf_tops3", [])):
            if k >= 4 or t["w"] < 0.25 or t["id"] in lamp_ids:
                continue
            a = fixed_asset("plant", w=(0.12, min(0.4, t["w"] * 0.5)), d=(0.1, 0.45), h=(0.2, min(0.45, t.get("hmax", 0.6))),
                            k=k, used=used)
            if a is None:
                continue
            if R.put(R.aobj(a, "top_plant", t["x"], t["y"], t["yaw"], t["z"], 1.0, None, on=t["id"],
                            placement="on_top")) is not None:
                used.add(a["uid"])
                k += 1
    elif theme == "lib_vintage":
        _vintage(R)
    elif theme == "lib_abstract":


        cols = spec3.FIXED["art"]
        g2 = 0.075 if (P.feature or {}).get("panels3") else 0.02
        arts = [((2, 3.2, 1.15, 1.45, 0.85, g2),), ((2, 5.8, 0.95, 1.3, 0.95, g2),),
                ((3, 1.7, 1.3, 1.0, 1.25, 0.02), (3, 0.62, 0.9, 1.25, 1.0, 0.02), (2, 0.6, 0.85, 1.1, 1.1, 0.02)),
                ((3, 3.3, 1.2, 0.95, 1.25, 0.02), (2, 0.6, 0.85, 1.1, 1.1, 0.02))]
        kinds = ("mosaic", "stripes", "diamond", "dots")
        for i, cands in enumerate(arts):
            R.first([R.proc_wall(B.painting(M, aw, ah, "black", cols[i % len(cols)], 17 + i, kinds[i]), "art", "painting",
                                 w_, s, z=z, gap=g, placement="wall_mounted") for (w_, s, aw, ah, z, g) in cands])
    elif theme == "lib_busts":
        _busts(R, DECOR_SPOTS)


def banker_lamp(M, s=10.0):
    p = core.Parts()
    p.mat("m", **M.metal("brass"))
    p.mat("g", **{"rgb": [0.06, 0.42, 0.16], "emit": s * 0.35, "emit_rgb": [0.25, 0.95, 0.4], "rough": 0.2})
    p.mat("e", **M.emit(2700, s * 3.0))
    p.rbox([0, 0, 0.015], [0.24, 0.15, 0.03], "m", r=0.02)
    p.cyl([0, 0.03, 0.17], 0.01, 0.28, "m", n=12)
    p.cyl([0, -0.01, 0.33], 0.075, 0.36, "g", ax="x", n=24)
    p.box([0, -0.01, 0.262], [0.3, 0.05, 0.008], "e")
    return p


def _post(R, room):
    if "banker3" not in R.P.fx_kinds:
        return
    tops = list(getattr(R, "desk_tops3", [])) + [t for t in R.tops if t not in getattr(R, "desk_tops3", [])]
    tops += list(getattr(R, "shelf_tops3", [])) + list(getattr(R, "seat_tops3", []))
    n = 0
    for t in tops:
        if n >= 4:
            break
        if t["w"] < 0.3 or t["d"] < 0.15:
            continue
        for frac in ((-0.3, 0.3) if t["w"] > 1.2 else (0.0,)):
            if n >= 4:
                break
            dx, dy = B.rot(frac * t["w"], 0.0, t["yaw"])
            o = R.proc(banker_lamp(R.M), "banker_lamp", "desk_lamp", t["x"] + dx, t["y"] + dy, t["yaw"], t["z"],
                       on=t["id"], placement="on_top", **({"ko_ok": True} if t in getattr(R, "seat_tops3", []) else {}))
            if R.put(o) is not None:
                n += 1
    if n < 2:
        for (x, y) in getattr(R, "lamp_spots", []):
            if n >= 2:
                break
            if R.put(R.proc(banker_lamp(R.M), "banker_lamp", "desk_lamp", x, y, 0.0, 0.0)) is not None:
                n += 1


SH_FILL = {"standard": None, "packed": (0.97, None), "airy": (0.55, 0.45)}


def _fill(lp, std_deco=None) -> dict:
    f = SH_FILL[lp.get("sh_fill", "standard")]
    if f is None:
        return {} if std_deco is None else {"deco": std_deco}
    return {"fill": f[0], "deco": f[1]}


SHELF_VALUES = {
    "sh_where": ("left", "back", "left_back", "centre"),
    "sh_form": ("builtin", "freestanding", "floating"),
    "sh_extent": ("full", "half", "few"),
    "sh_height": ("tall", "mixed", "mid", "low"),
    "sh_ladder": ("no", "yes"),
    "sh_fill": ("standard", "packed", "airy"),
    "sh_finish": ("style", "white", "black", "pale", "walnut", "mahogany", "painted"),
}
SHELF_GEO = ("sh_where", "sh_form", "sh_extent", "sh_height")
SHELF_PRESET = {
    "builtin": dict(sh_where="left", sh_form="builtin", sh_extent="full", sh_height="tall", sh_ladder="yes",
                    sh_fill="standard", sh_finish="style"),
    "freestanding": dict(sh_where="left", sh_form="freestanding", sh_extent="full", sh_height="mixed", sh_ladder="no",
                         sh_fill="standard", sh_finish="style"),
    "floating": dict(sh_where="left", sh_form="floating", sh_extent="full", sh_height="mid", sh_ladder="no",
                     sh_fill="standard", sh_finish="style"),
    "stacks": dict(sh_where="centre", sh_form="freestanding", sh_extent="half", sh_height="low", sh_ladder="no",
                   sh_fill="standard", sh_finish="style"),
}
SH_WALLS = {"left": (3,), "back": (2,), "left_back": (3, 2)}
SH_DEPTH = {"builtin": 0.38, "freestanding": 0.36, "floating": 0.26}
SH_UNIT = {"builtin": (0.98, 0.0), "freestanding": (0.8, 0.35), "floating": (1.25, 0.35)}
SH_H = {"builtin": {"mid": 2.1, "low": 1.05}, "freestanding": {"tall": 2.35, "mid": 1.9, "low": 1.05}}
SH_MIXED = (1.3, 2.1, 1.65, 2.35)
FLOAT_N = {"tall": 6, "mid": 4, "low": 2}
FLOAT_Z = {"tall": 0.45, "mid": 0.95, "low": 0.95}
ISLAND_Y = {"few": ((2.75, 1.25),), "half": tuple((y, 1.25) for y in STACK_Y),
            "full": ((1.6, 0.85), (2.75, 0.85), (3.9, 0.85))}
ISLAND_H = {"low": (STACK_H,), "mid": (1.45,), "mixed": (STACK_H, 1.45)}
MIN_UNIT = PL.MIN_RUN


def _shelf_ok(lp) -> bool:
    w, f, h = lp["sh_where"], lp["sh_form"], lp["sh_height"]
    if w == "centre" and (f != "freestanding" or h == "tall"):
        return False
    if f in ("builtin", "floating") and h == "mixed":
        return False
    return not (lp["sh_ladder"] == "yes" and (w == "centre" or f == "floating" or h == "low"))


def _hard(R, cam, fails, o, name, band=True):
    PL.clear_keepouts(R, o)
    fails += [x for x in PL.hard_fails(R, cam, o, name, parts=True) if band or not x.endswith("curtain_band")]
    return _got(R.put(o), fails, name)


def _shelf_new(R, lp, lit):
    P, M, H = R.P, R.M, R.H
    R.shelf_tops3 = []
    cam, fails = view.EyeCam(R.sh), []
    form, ext, ht = lp["sh_form"], lp["sh_extent"], lp["sh_height"]
    if lp["sh_where"] == "centre":
        hs = ISLAND_H[ht]
        for i, (y, w) in enumerate(ISLAND_Y[ext]):
            o = _hard(R, cam, fails, R.proc(double_case3(P, M, w, hs[i % len(hs)], 0.28, P.seed + 30 + 2 * i, lit),
                                             "book_stack", "bookshelf", STACK_X, y, PI / 2), "book_stack")
            if o is not None:
                R.shelf_tops3.append(dict(R.top_of(o), id=o["id"], hmax=0.5))
        return fails
    d, (uw, gap) = SH_DEPTH[form], SH_UNIT[form]
    walls = SH_WALLS[lp["sh_where"]]
    nfew = 1 if len(walls) > 1 else 2
    first, k = None, 0
    for wall in walls:
        rs = PL.runs(R, wall, d)
        rs = sorted(rs) if wall == 3 else sorted(rs, reverse=True)
        budget = sum(b - a for a, b in rs) / 2 if ext == "half" else None
        for (a, b) in rs:
            L = b - a if budget is None else min(b - a, budget)
            if ext == "few":
                L = min(L, nfew * uw + (nfew - 1) * gap)
            if L < MIN_UNIT:
                break
            if form == "builtin":
                n = max(1, round(L / uw))
                s = a + L / 2 if wall == 3 else b - L / 2
                h = H - 0.03 if ht == "tall" else SH_H["builtin"][ht]
                o = _hard(R, cam, fails, R.proc_wall(builtin_run(P, M, n, L / n, h, d, lit, **_fill(lp)), "builtin_shelf",
                                                     "bookshelf", wall, s, gap=0.004), "builtin_shelf")
                if o is not None and first is None:
                    first = (wall, s, h)
            else:
                n = max(1, int((L + gap + 1e-9) // (uw + gap)))
                w = min(uw, L - 0.02)
                for i in range(n):
                    s = a + w / 2 + i * (w + gap) if wall == 3 else b - w / 2 - i * (w + gap)
                    if form == "freestanding":
                        h = SH_MIXED[k % 4] if ht == "mixed" else SH_H["freestanding"][ht]
                        o = _hard(R, cam, fails, R.proc_wall(bookcase3(P, M, w, h, 0.36, P.seed + 10 + k, lit, legs=True,
                                                                       **_fill(lp, 0.3)), "bookcase", "bookshelf", wall,
                                                             s, gap=0.02), "bookcase")
                        if o is not None and h < 1.8:
                            R.shelf_tops3.append(dict(R.top_of(o), id=o["id"], hmax=0.6))
                        if o is not None and first is None and h >= 1.6:
                            first = (wall, s, h)
                    else:
                        _hard(R, cam, fails, R.proc_wall(shelf_wall3(P, M, w, FLOAT_N[ht], P.seed + 20 + k, lit=lit),
                                                         "wall_shelves", "shelf", wall, s, z=FLOAT_Z[ht], gap=0.005,
                                                         placement="wall_mounted"), "wall_shelves")
                    k += 1
            if budget is not None:
                budget -= L + max(gap, 0.05)
            if ext == "few":
                break
    if lp["sh_ladder"] == "yes":
        if first is None:
            fails.append("ladder")
        else:
            wall, s, h = first
            _hard(R, cam, fails, R.proc_wall(ladder3(P, M, min(2.75, h - 0.05)), "ladder", "ladder", wall, s,
                                             gap=d + 0.05), "ladder")
    return fails


WORK_VALUES = {
    "wk_kind": ("desk", "partner", "table", "carrels", "none"),
    "wk_where": ("right", "window", "centre"),
    "wk_n": ("1", "2", "3", "4", "6"),
    "wk_size": ("standard", "small", "large"),
    "wk_finish": ("style", "white", "black", "pale", "walnut", "mahogany", "painted"),
}
WORK_GEO = ("wk_kind", "wk_where", "wk_n", "wk_size")
WORK_PRESET = {k: dict(v, wk_finish="style") for k, v in (
    ("desk", dict(wk_kind="desk", wk_where="right", wk_n="1", wk_size="standard")),
    ("table", dict(wk_kind="table", wk_where="right", wk_n="6", wk_size="standard")),
    ("carrels", dict(wk_kind="carrels", wk_where="right", wk_n="3", wk_size="standard")),
    ("none", dict(wk_kind="none", wk_where="right", wk_n="1", wk_size="standard")))}
WK_SIZE = {"desk": {"small": (1.2, 0.6), "standard": (1.5, 0.75), "large": (1.9, 0.85)},
           "partner": {"small": (1.5, 0.9), "standard": (1.8, 1.0), "large": (2.1, 1.1)},
           "table": {"small": (1.4, 0.8), "standard": (2.0, 0.9), "large": (2.6, 1.0)},
           "carrels": {"small": (0.8, 0.55), "standard": (0.95, 0.62), "large": (1.1, 0.7)}}
WK_CENTRE = {"right": (4.5, 2.75), "centre": (3.2, 2.75)}
WIN_X = (1.85, 4.55)
WIN_GAP_D = 0.37


def _work_new(R, lp):
    P, M = R.P, R.M
    R.desk_tops3 = []
    kind, where = lp["wk_kind"], lp["wk_where"]
    if kind == "none":
        return []
    cam, fails = view.EyeCam(R.sh), []
    n = int(lp["wk_n"])
    w, d = WK_SIZE[kind][lp["wk_size"]]
    D = R.D

    def top(o):
        if o is not None:
            R.tops.append(dict(R.top_of(o), id=o["id"]))
            R.desk_tops3.append(R.tops[-1])

    def chair(base, x, y, yaw, office=False):
        p = office_chair3(P, M) if office else chair3(P, M, 0.5, 0.52, 0.46, 0.9, arms=())
        _hard(R, cam, fails, R.proc(p, base, "office_chair" if office else "chair", x, y, yaw), base)
    if kind in ("desk", "partner"):
        nd = 1 if kind == "partner" else min(n, 2)
        if where == "window":
            spots = [(x, D - WIN_GAP_D - d / 2, PI) for x in WIN_X[::-1][:nd]] if kind == "desk" else \
                [(WIN_X[1], D - 1.6, 0.0)]
        else:
            cx, cy = WK_CENTRE[where]
            xs = [cx] if nd == 1 else [cx - w / 2 - 0.1, cx + w / 2 + 0.1]
            spots = [(x, cy + 0.55 if kind == "desk" else cy, 0.0) for x in xs]
        for (x, y, yaw) in spots:
            top(_hard(R, cam, fails, R.proc(desk3(P, M, w, d), "desk", "desk", x, y, yaw), "desk"))
            bx, by = B.rot(0.0, d / 2 + (0.305 if kind == "desk" else 0.33), yaw)
            chair("desk_chair", x + bx, y + by, yaw, office=True)
            if kind == "partner":
                chair("desk_chair", x - bx, y - by, yaw + PI, office=True)
    elif kind == "table":
        nc = {1: 2, 2: 2, 3: 4, 4: 4, 6: 6}[n]
        if where == "window":
            x0, y0 = WIN_X[1], D - WIN_GAP_D - d / 2
            top(_hard(R, cam, fails, R.proc(table3(P, M, w, d, 0.75), "work_table", "dining_table", x0, y0, 0.0),
                      "work_table"))
            sp = min(0.7, (w - 0.1) / nc)
            for j in range(nc):
                chair("chair", x0 + (j - (nc - 1) / 2) * sp, y0 - d / 2 - 0.29, PI)
        else:
            cx, cy = (4.56, 2.75) if where == "right" else WK_CENTRE[where]
            yaw = PI / 2 if where == "right" else 0.0
            top(_hard(R, cam, fails, R.proc(table3(P, M, w, d, 0.75), "work_table", "dining_table", cx, cy, yaw),
                      "work_table"))
            offs = (0.0,) if nc == 2 else (-0.4, 0.4)
            seats = [(o_, s_ * (d / 2 + 0.29), 0.0 if s_ > 0 else PI) for s_ in (1, -1) for o_ in offs]
            if nc == 6:
                seats += [(e * (w / 2 + 0.29), 0.0, -e * PI / 2) for e in (1, -1)]
            for (lx, ly, dyaw) in seats:
                dx, dy = B.rot(lx, ly, yaw)
                chair("chair", cx + dx, cy + dy, yaw + dyaw)
    else:
        nc = min(n, 4)

        def carrel(x, y, yaw):
            p = B.carrel(M, w, d, 0.75, 1.3)
            p.mats["t"] = dict(_carrel_top(P, M))
            o = _hard(R, cam, fails, R.proc(p, "carrel", "desk", x, y, yaw), "carrel")
            if o is not None:
                R.desk_tops3.append(dict(R.top_of(o), id=o["id"]))
        if where == "window":
            y0 = D - WIN_GAP_D - d / 2
            for j in range(nc):
                x = 3.2 + (j - (nc - 1) / 2) * (w + 0.02)
                carrel(x, y0, 0.0)
                chair("carrel_chair", x, y0 - d / 2 - 0.37, PI)
        else:
            cx, cy = WK_CENTRE[where]
            for j in range(nc):
                y = cy + (j - (nc - 1) / 2) * (w + 0.02)
                carrel(cx - 0.38, y, PI / 2)
                chair("carrel_chair", cx - 0.38 + d / 2 + 0.37, y, -PI / 2)
    return fails


SEAT_VALUES = {
    "se_kind": ("armchair", "sofa", "sofa_chairs", "loveseat", "chair", "window_seat"),
    "se_n": ("1", "2", "3", "4"),
    "se_plan": ("circle", "facing", "row", "corner"),
    "se_where": ("left", "back_left", "window", "centre"),
    "se_table": ("round", "coffee", "side", "none"),
    "se_groups": ("1", "2"),
    "se_stool": ("no", "yes"),
    "se_fabric": ("room", "leather", "hex"),
}
SEAT_GEO = ("se_kind", "se_n", "se_plan", "se_where", "se_table", "se_groups", "se_stool")
SEAT_PRESET = {
    "circle": dict(se_kind="armchair", se_n="4", se_plan="circle", se_where="left", se_table="round", se_groups="1",
                   se_stool="no"),
    "window": dict(se_kind="window_seat", se_n="2", se_plan="row", se_where="window", se_table="none", se_groups="1",
                   se_stool="no"),
    "lounge": dict(se_kind="sofa_chairs", se_n="2", se_plan="facing", se_where="left", se_table="coffee",
                   se_groups="2", se_stool="no"),
    "corner": dict(se_kind="armchair", se_n="1", se_plan="corner", se_where="back_left", se_table="side",
                   se_groups="1", se_stool="yes"),
}
for _v in SEAT_PRESET.values():
    _v["se_fabric"] = "room"
SEAT_SIZE = {"armchair": (0.74, 0.78), "sofa": (1.8, 0.86), "loveseat": (1.3, 0.84), "chair": (0.5, 0.52)}
SEAT_TYPE = {"armchair": "armchair", "sofa": "sofa", "loveseat": "sofa", "chair": "chair"}
SE_CENTRES = {"left": {1: [(1.65, 2.65)], 2: [(1.6, 1.6), (1.6, 4.0)]},
              "back_left": {1: [(1.0, 4.1)], 2: [(1.0, 4.1), (1.0, 1.35)]},
              "centre": {1: [(3.2, 2.6)], 2: [(2.45, 2.6), (3.95, 2.6)]},
              "window": {1: [(1.85, None)], 2: [(1.85, None), (4.55, None)]}}
ROW_YAW = {"left": PI / 2, "window": 0.0, "centre": 0.0}
TABLE_R = {"round": 0.42, "coffee": 0.45, "side": 0.21, "none": 0.25}
TABLE_X = {"round": 0.42, "coffee": 0.25, "side": 0.21, "none": 0.3}


def _seat_ok(lp) -> bool:
    if lp["se_kind"] == "window_seat" and not (lp["se_where"] == "window" and lp["se_plan"] == "row"):
        return False
    return not (lp["se_kind"] == "sofa_chairs" and lp["se_n"] == "1")


def _seat_piece(P, M, k):
    if k == "armchair":
        return chair3(P, M, 0.74, 0.78, 0.44, 0.95)
    if k == "sofa":
        return chair3(P, M, 1.8, 0.86, 0.44, 0.88, n=3)
    if k == "loveseat":
        return chair3(P, M, 1.3, 0.84, 0.44, 0.88, n=2)
    return chair3(P, M, 0.5, 0.52, 0.46, 0.9, arms=())


def _table(R, cam, fails, t, x, y, yaw):
    P, M = R.P, R.M
    parts, base, typ = {"round": (lambda: round_table3(P, M, 0.42, 0.46), "reading_table", "coffee_table"),
                        "coffee": (lambda: coffee_table3(P, M, 0.9, 0.5, 0.42), "coffee_table", "coffee_table"),
                        "side": (lambda: side_table3(P, M, 0.42, 0.55), "side_table", "side_table")}[t]
    o = _hard(R, cam, fails, R.proc(parts(), base, typ, x, y, yaw), base)
    if o is not None:
        R.tops.append(dict(R.top_of(o), id=o["id"]))
        if t in ("round", "side"):
            R.lamp_tops.append(R.tops[-1])
    return o


def _fit(R, poses, tpos, margin=0.05):
    ex = []
    for (k, x, y, yaw) in poses:
        w_, d_ = SEAT_SIZE[k]
        c, s_ = abs(math.cos(yaw)), abs(math.sin(yaw))
        hx, hy = w_ / 2 * c + d_ / 2 * s_, w_ / 2 * s_ + d_ / 2 * c
        ex.append((x - hx, x + hx, y - hy, y + hy))
    if tpos:
        ex.append((tpos[0] - 0.3, tpos[0] + 0.3, tpos[1] - 0.3, tpos[1] + 0.3))
    dx = max(0.0, margin - min(e[0] for e in ex)) - max(0.0, max(e[1] for e in ex) - (R.W - margin))
    dy = max(0.0, margin - min(e[2] for e in ex)) - max(0.0, max(e[3] for e in ex) - (R.D - margin))
    if not (dx or dy):
        return poses, tpos
    poses = [(k, x + dx, y + dy, yaw) for (k, x, y, yaw) in poses]
    return poses, ((tpos[0] + dx, tpos[1] + dy, tpos[2]) if tpos else None)


def _seat_new(R, lp):
    P, M, D = R.P, R.M, R.D
    cam, fails = view.EyeCam(R.sh), []
    kind, plan, where, table = lp["se_kind"], lp["se_plan"], lp["se_where"], lp["se_table"]
    n, ng = int(lp["se_n"]), int(lp["se_groups"])
    R.seat_tops3, R.focus, spots = [], [], []
    if kind == "window_seat":
        ss = (4.55,) if min(2, n * ng) == 1 else (4.55, 1.85)
        for s in ss:
            o = _hard(R, cam, fails, R.proc_wall(window_seat3(P, M, 1.22), "window_seat", "window_seat", 2, s, gap=0.005,
                                                 ko_ok=True), "window_seat", band=False)
            if o is not None:
                R.seat_tops3.append(dict(R.top_of(o, z=o["z"] + 0.45), id=o["id"]))
        x0 = R.W - ss[0]
        if table != "none":
            _table(R, cam, fails, table, x0, D - 0.5 - 0.3 - TABLE_X[table], 0.0)
        R.focus = [(x0, D - 0.6)]
        R.lamp_spots = PL.floor_spots(R)[:3]
        return fails

    def piece(j):
        k = ("sofa" if j == 0 else "armchair") if kind == "sofa_chairs" else kind
        return k, SEAT_SIZE[k]
    for gi, (cx, cy) in enumerate(SE_CENTRES[where][ng]):
        sd0 = piece(0)[1][1]
        if cy is None:
            cy = D - WIN_GAP_D - sd0 / 2 if plan == "row" else D - 1.5
        poses, tpos = [], None
        if plan == "circle":
            for j in range(n):
                k, (w_, d_) = piece(j)
                a = PI / 4 + j * 2 * PI / n
                r = TABLE_R[table] + 0.1 + d_ / 2
                x, y = cx + r * math.cos(a), cy + r * math.sin(a)
                poses.append((k, x, y, B.yaw_to(x, y, cx, cy)))
            tpos = (cx, cy, 0.0)
        elif plan == "facing":
            na = 1 if kind == "sofa_chairs" else (n + 1) // 2
            for side, idx in ((-1, list(range(na))), (1, list(range(na, n)))):
                for m, j in enumerate(idx):
                    k, (w_, d_) = piece(j)
                    poses.append((k, cx + side * (TABLE_X[table] + 0.2 + d_ / 2),
                                  cy + (m - (len(idx) - 1) / 2) * (w_ + 0.1), PI / 2 if side < 0 else -PI / 2))
            tpos = (cx, cy, PI / 2)
        else:
            f = ROW_YAW.get(where) if plan == "row" else None
            if f is None:
                f = B.yaw_to(cx, cy, 3.2, 2.2)
            lx, ly = (0.5 + sd0 / 2, cy) if (plan == "row" and where == "left") else (cx, cy)
            ux, uy, fx, fy = math.cos(f), math.sin(f), math.sin(f), -math.cos(f)
            ws = [piece(j)[1][0] for j in range(n)]
            span, t = sum(ws) + 0.08 * (n - 1), -(sum(ws) + 0.08 * (n - 1)) / 2
            for j in range(n):
                k, (w_, d_) = piece(j)
                poses.append((k, lx + (t + w_ / 2) * ux, ly + (t + w_ / 2) * uy, f))
                t += w_ + 0.08
            if table == "side":
                tpos = (lx + (span / 2 + 0.3) * ux, ly + (span / 2 + 0.3) * uy, f)
            elif table != "none":
                dist = sd0 / 2 + 0.3 + (0.25 if table == "coffee" else TABLE_R[table])
                tpos = (lx + dist * fx, ly + dist * fy, f)
        poses, tpos = _fit(R, poses, tpos)
        tb = _table(R, cam, fails, table, *tpos) if table != "none" and tpos else None
        nest = {"nest": [tb["id"]]} if (tb is not None and plan == "circle") else {}
        for (k, x, y, yaw) in poses:
            _hard(R, cam, fails, R.proc(_seat_piece(P, M, k), k if k != "loveseat" else "sofa", SEAT_TYPE[k], x, y, yaw,
                                        **nest), k)
        if lp["se_stool"] == "yes" and gi == 0:
            k, x, y, yaw = poses[0]
            sx, sy = B.rot(0, -(SEAT_SIZE[k][1] / 2 + 0.39), yaw)
            _hard(R, cam, fails, R.proc(stool3(P, M, 0.52, 0.42, 0.42), "footstool", "ottoman", x + sx, y + sy, yaw),
                  "footstool")
        R.focus.append((cx, cy))
        k, x, y, yaw = poses[0]
        bx, by = B.rot(-(SEAT_SIZE[k][0] / 2 + 0.35), 0.0, yaw)
        spots.append((round(x + bx, 4), round(y + by, 4)))
    R.lamp_spots = spots + PL.floor_spots(R)[:2]
    return fails


class _Look:

    def __init__(self, P, finish="style", hx=None, fabric="room"):
        self.P, self.fin, self.hx, self.fab = P, finish, hx, fabric

    def __enter__(self):
        P = self.P
        self.keep = (P.kit, P.metal, P.kind.get("uphol"))
        fin = self.fin if not (self.fin == "painted" and not self.hx) else "style"
        if fin == "black":
            P.kit = dict(KIT_LIB["Industrial"], name=P.kit["name"])
        elif fin != "style":
            k = dict(P.kit)
            if fin in ("white", "painted"):
                c = "#f2f0eb" if fin == "white" else self.hx
                k.update(paint=c, wood_mul=c)
                if k["kit"] == "artdeco":
                    k["kit"] = "scandi"
            else:
                tex, rough, mul = FS_WOOD[fin]
                k.update(wood=tex, rough=rough)
                k.pop("wood_mul", None)
                if mul:
                    k["wood_mul"] = mul
                if k["kit"] in ("contemporary", "artdeco"):
                    k["kit"] = "scandi"
            P.kit = k
        if fin != "style":
            P.metal = P.kit["metal"]
        if self.keep[2] and (self.fab == "leather" or (self.fab == "hex" and self.hx)):
            a, v, u = self.keep[2]
            col = self.hx or "#6b3f22"
            u = dict(u, col=col, pillow=PL.shade(col, 0.08))
            if self.fab == "leather":
                u.update(kind="leather", rough=0.38)
            P.kind["uphol"] = (a, v, u)
        return P.kit

    def __exit__(self, *a):
        P = self.P
        P.kit, P.metal = self.keep[0], self.keep[1]
        if self.keep[2] is not None:
            P.kind["uphol"] = self.keep[2]
        return False


def _arr_shelf(R, lp, preset=None):
    lit = "shelflit3" in R.P.fx_kinds
    with _Look(R.P, lp.get("sh_finish", "style"), R.P.kind["shelving3"][2].get("hex")):
        return _shelf_old(R, lp, preset, lit) if preset else _shelf_new(R, lp, lit)


def _arr_work(R, lp, preset=None):
    with _Look(R.P, lp.get("wk_finish", "style"), R.P.kind["work3"][2].get("hex")):
        return _work_old(R, preset) if preset else _work_new(R, lp)


def _arr_seat(R, lp, preset=None):
    with _Look(R.P, hx=R.P.kind["libseat3"][2].get("hex"), fabric=lp.get("se_fabric", "room")):
        return _seat_old(R, preset) if preset else _seat_new(R, lp)


def _pre(R):
    R.front_fill3 = lambda _R: None
    R.vase_spots3 = []
    R.plant_spots = [(5.85, 4.75), (5.9, 1.5)]


def _setup(R2):
    hints(R2)
    _pre(R2)
    floor3(R2)
    for space, lp, pre in getattr(R2.P, "lib3_done", []):
        space.arrange(R2, lp, pre)


SHELF_SPACE = PL.LayoutSpace(values=SHELF_VALUES, geo_keys=SHELF_GEO, presets=SHELF_PRESET, arrange=_arr_shelf,
                             consistent=_shelf_ok, setup=_setup, kinds=("sh_form",),
                             counts=("sh_extent", "sh_ladder"))
WORK_SPACE = PL.LayoutSpace(values=WORK_VALUES, geo_keys=WORK_GEO, presets=WORK_PRESET, arrange=_arr_work,
                            setup=_setup, kinds=("wk_kind",),
                            counts=(("wk_n", "wk_kind", ("desk", "table", "carrels")),))
SEAT_SPACE = PL.LayoutSpace(values=SEAT_VALUES, geo_keys=SEAT_GEO, presets=SEAT_PRESET, arrange=_arr_seat,
                            consistent=_seat_ok, setup=_setup,
                            kinds=("se_kind", "se_plan", "se_table", "se_stool"),
                            counts=("se_n", "se_groups"))

LAYOUT3 = (("shelving_configuration", "shelving3", SHELF_SPACE, "kind"),
           ("workspace_integration", "work3", WORK_SPACE, "kind"),
           ("seating_arrangement", "libseat3", SEAT_SPACE, "p"))


FS_VALUES = {"fs_kit": ("scandi", "midcentury", "traditional", "industrial", "contemporary", "artdeco"),
             "fs_wood": ("kit", "pale", "oak", "walnut", "mahogany", "dark", "painted"),
             "fs_metal": ("kit", "black", "brass", "chrome", "steel")}
FS_KIT = {"scandi": "Scandinavian", "midcentury": "Mid-Century Modern", "traditional": "Traditional",
          "industrial": "Industrial", "contemporary": "Contemporary", "artdeco": "Art Deco"}
FS_WOOD = {"pale": ("acg:Wood050", 0.5, "#d3b88b"), "oak": ("acg:Wood049", 0.5, None),
           "walnut": ("acg:Wood092", 0.35, "#78482a"), "mahogany": ("acg:Wood067", 0.2, None),
           "dark": ("acg:Wood067", 0.25, "#3a2a20")}


def _style(R):
    P = R.P
    F = P.kind["fstyle"][2]
    if "fs_kit" not in F:
        return
    k = dict(KIT_LIB[FS_KIT[F["fs_kit"]]])
    wd, hx = F.get("fs_wood", "kit"), F.get("hex")
    if wd == "painted" and hx:
        k.update(paint=hx, wood_mul=hx)
    elif wd in FS_WOOD:
        tex, rough, mul = FS_WOOD[wd]
        k.update(wood=tex, rough=rough)
        k.pop("wood_mul", None)
        if mul:
            k["wood_mul"] = mul
    if F.get("fs_metal", "kit") != "kit":
        k["metal"] = F["fs_metal"]
    P.kit = dict(k, name=P.kit["name"])
    P.styles, P.style_mats, P.metal = dict(k["styles"]), dict(k["materials"]), k["metal"]


LIB_ITEMS = ("none", "globe", "busts", "vintage", "all")
DECOR_VALUES = dict(PL.DECOR_VALUES, lib_items=LIB_ITEMS)


def _art_hints(R):
    keep = R.objs
    R.objs = [dict(o, placement=None) for o in keep if o.get("layer") is None and
              ((o.get("placement") is None and o.get("z", 0.0) + o["size"][2] > 1.05) or o.get("type") == "shelf")]
    try:
        cands = [(w, a, b) for w in (3, 2) for (a, b) in PL.runs(R, w, 0.7)]
    finally:
        R.objs = keep
    if cands:
        w, a, b = max(cands, key=lambda t: (round(t[2] - t[1], 2), t[0]))
        c, half = (a + b) / 2, min(1.2, (b - a) / 2)
        low = [o["z"] + o["size"][2] for o in R.objs if o.get("layer") is None and o.get("placement") is None and
               PL.proj(R, w, o)[2] < 0.7 and PL.proj(R, w, o)[0] < c + half and PL.proj(R, w, o)[1] > c - half]
        R.art_wall3, R.art_span3, R.art_z3 = w, (c - half, c + half), max([1.2] + [z + 0.25 for z in low])
    spots = PL.floor_spots(R)
    R.vase_spots3 = spots[:3]
    R.plant_spots = list(R.plant_spots) + spots[:6]


def _decor_param(R):
    _art_hints(R)
    PL.decor_param(R)
    it = R.P.decor.get("lib_items", "none")
    extra = PL.floor_spots(R)
    if it in ("vintage", "all"):
        _vintage(R, extra)
    elif it == "globe":
        _first_asset(R, fixed_asset("globe", GLOBE), "globe", GLOBE_SPOTS + extra, scale=2.1)
    if it in ("busts", "all"):
        _busts(R, list(DECOR_SPOTS) + extra)


def library(R):
    hints(R)
    P = R.P
    _style(R)
    _pre(R)
    floor3(R)


    P.lib3_done, traces = [], {}
    for attr, kind, space, key in sorted(LAYOUT3, key=lambda t: any(k in P.kind[t[1]][2] for k in t[2].keys)):
        raw = P.kind[kind][2]
        pre = raw[key]
        tr = PL.place(R, space, raw, pre)
        lp = dict(tr["placed"]) if tr else dict(space.presets[pre])
        same = tr is None or (not tr.get("strict") and all(lp[k] == space.presets[pre][k] for k in space.geo_keys))
        P.lib3_done.append((space, lp, pre if same else None))
        if tr is not None:
            traces[attr] = tr
    if traces:
        R.meta3 = {"attrs": traces, "fails_final": [f for t in traces.values() for f in t["fails_final"]]}
    feature_panels(R)
    decor(R)
    R.decor_param3 = _decor_param
    R.post3 = _post


def _nongeo(space):
    base = dict(next(iter(space.presets.values())))
    if "sh_ladder" in base:
        base["sh_ladder"] = "no"
    return base


def _combos(space):
    base = _nongeo(space)
    out = []
    for c in itertools.product(*[space.values[k] for k in space.geo_keys]):
        lp = dict(base, **dict(zip(space.geo_keys, c)))
        if space.consistent(lp):
            out.append({k: lp[k] for k in space.geo_keys})
    return out


def diversity_plans():
    bases = {"shelving_configuration": "Floor-to-Ceiling Built-ins", "workspace_integration": "Writing Desk",
             "seating_arrangement": "Reading Circle"}
    tagk = {"shelving_configuration": ("shelf", ("sh_where", "sh_form")),
            "workspace_integration": ("work", ("wk_kind", "wk_where")),
            "seating_arrangement": ("seat", ("se_plan", "se_where"))}
    combos = {attr: _combos(space) for attr, _k, space, _p in LAYOUT3}

    def ov(attr, c):
        space = next(s for a, _k, s, _p in LAYOUT3 if a == attr)
        return {"label": "p", "base": bases[attr], "override": dict(_nongeo(space), **c, strict=True)}
    out = []
    for attr, cs in combos.items():
        name, keys = tagk[attr]
        for c in cs:
            out.append(({attr: ov(attr, c)}, {"attr": name, name: "/".join(c[k] for k in keys)}))
    rng = random.Random(2711)
    for _ in range(3000):
        pick = {attr: rng.choice(cs) for attr, cs in combos.items()}
        out.append(({attr: ov(attr, c) for attr, c in pick.items()}, {"attr": "joint"}))
    return out


BUILDERS3[ROOM] = library
