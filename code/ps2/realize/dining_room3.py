from __future__ import annotations

import itertools
import math

from . import build as B, core, kit3, param_layout as PL, spec3, view
from .library3 import KIT_LIB
from .living3 import BUILDERS3
from .rooms import PI, hints
from .waiting_room3 import LACQUER, kmats

ROOM = "dining_room"
core.SHELLS[ROOM] = dict(W=5.6, D=4.8, H=2.8, door=(0, 4.5, 0.9),
                         windows=[(3, 0.8, 1.3, 0.8, 1.5), (3, 2.5, 1.3, 0.8, 1.5)])
core.RENDER_ROOM_TYPE[ROOM] = "dining"


TABLE_H = 0.75


TABLE_DIMS = {"Long Rectangular Table": (2.4, 1.0), "Oval Table": (2.0, 1.1), "Round Table": (1.2, 1.2),
              "Square Table": (1.2, 1.2)}
SEATS = {"Long Rectangular Table": 8, "Oval Table": 6, "Round Table": 4, "Square Table": 4}

SIDES = {"Long Rectangular Table": dict(N=3, S=3, E=1, W=1), "Oval Table": dict(N=2, S=2, E=1, W=1),
         "Round Table": dict(N=1, S=1, E=1, W=1), "Square Table": dict(N=1, S=1, E=1, W=1)}
BENCH_LEN = {"Long Rectangular Table": 2.2, "Oval Table": 1.5, "Round Table": 1.1, "Square Table": 0.85}

RATTAN_OPEN = True

IND_SLATS = True

IND_PIPES = True
CLOTH_DROP = 0.3


LAMP_GROUP = True
PAIR_U = 0.28
CHAIR_W, CHAIR_D = 0.47, 0.5
BENCH_D, SEAT_H = 0.4, 0.46
GAP = 0.06
BQ_D, BQ_SEAT, BQ_TOP = 0.55, 0.45, 0.78
BQ_TOP_W2 = 0.95

WIN_BQ = (1.05, 4.1)
BQ_CUSHION = 0.75
BQ_WALL3 = 0.13
WALL2_GAP = 0.035
TABLE_C = (2.4, 2.85)
WINDOW_YC = 2.7
STORE_X = 4.0
CURTAIN_EXTRA = 0.16
SET_IN = {"rect": (0.17, 0.17), "square": (0.17, 0.17), "oval": (0.21, 0.17), "round": (0.18, 0.18)}

ROUND_SPREAD = 64.0 * PI / 180
PENDANT_SP = {"Long Rectangular Table": 0.8, "Oval Table": 0.65, "Round Table": 0.4, "Square Table": 0.38}
PENDANT_Z0, PENDANT_R = 1.5, 0.15
CHANDELIER = dict(r=0.55, tiers=3, drop=0.8)
SCONCES = [(2, 5.6 - 0.75, 1.75), (2, 5.6 - 2.05, 1.75), (2, 5.6 - 2.95, 1.75), (3, 0.35, 1.75)]


LAMP_SPOTS = [(0.4, 4.4), (0.65, 1.5), (2.9, 4.42), (0.65, 2.5)]
N_FLOOR_LAMPS = 2


LW = {"acg": "acg:Wood048", "tile": [0.6, 0.6], "rough": 0.5}
CLOTH = "#f4f2ec"
DISH = ("#f6f5f1", "#9db0a3", "#c8784e")
GLASSWARE = {"rgb": [0.9, 0.93, 0.95], "rough": 0.05, "trans": 0.85}
TERRACOTTA = ("#b4633e", "#a65736", "#c2744b", "#d6c9b3")
FLOWERS = ("#f5f2ea", "#e79ab0", "#e8735a", "#f1c64a")
BOTTLES = ([0.05, 0.15, 0.07], [0.24, 0.1, 0.03], [0.05, 0.05, 0.05])
FOILS = ("#7a1426", "#c9a54a", "#1b1b1b")


NIGHT = spec3.NIGHT
WALL_DR = dict(spec3.WALL)
FEATURE_DR = {"Plain Paint": None,
              "Patterned Wallpaper": dict(spec3.FEATURE["Patterned Wallpaper"]),
              "Wood Panelling": dict(panels3="wood"),
              "Exposed Brick": dict(spec3.FEATURE["Exposed Brick"]),
              "Raw Concrete": dict(material="acg:Concrete024", tile=1.0, formwork=True)}
FLOOR_DR = {"Wide Plank Hardwood": dict(surface="acg:WoodFloor051"),
            "Herringbone Parquet": dict(surface="acg:WoodFloor034"),
            "Marble Checkerboard": dict(surface="acg:WoodFloor051", checker3=True),
            "Terracotta Tiles": dict(surface="acg:WoodFloor051", terra3=True),
            "Polished Concrete": dict(surface="acg:Concrete030")}
LIGHT_DR = {
    "Bright Daylight": dict(spec3.LIGHT3["Bright Daylight"], hdri="reading_room"),

    "Statement Chandelier": dict(cct=3000, W=100, win=0, wcct=6500, lamps=False, fx=["dr_chandelier"],
                                 hdri="fireplace", hdri_s=0.3, ev=0.5, backdrop=NIGHT),

    "Pendant Row": dict(cct=2700, W=80, win=0, wcct=6500, lamps=True, fx=["dr_pendants"], hdri="fireplace",
                        hdri_s=0.3, ev=-2.2, backdrop=NIGHT, globe_s=150.0),

    "Wall Sconces": dict(cct=2700, W=80, win=0, wcct=6500, lamps=True, fx=["dr_sconces"], hdri="fireplace",
                         hdri_s=0.3, ev=0.5, backdrop=NIGHT),


    "Warm Lamp Glow": dict(cct=2600, W=80, win=0, wcct=6500, lamps=True, fx=["dr_floor_lamps"], hdri="fireplace",
                           hdri_s=0.3, ev=-2.4, lamp_cct=1900, shade_s=6.0, pool_cct=2400, pool_s=1800.0,
                           backdrop=NIGHT, wb_r=0.1),


}


KIT_DR = {("Art Deco" if k == "Rattan & Cane" else k): dict(KIT_LIB["Art Deco"] if k == "Rattan & Cane" else v)
          for k, v in spec3.KIT.items()}


KIT_DR["Scandinavian"].update(wood_mul="#ede5d5")
KIT_DR["Mid-Century Modern"].update(wood_mul="#78482a", splay=0.12)


KIT_DR["Industrial"].update(wood_mul="#6b5e52", rough=0.9,
                            steel={"rgb": [0.02, 0.02, 0.022], "metal": 0.25, "rough": 0.5})
TABLE_DR = {"Long Rectangular Table": dict(shape="rect"), "Oval Table": dict(shape="oval"),
            "Round Table": dict(shape="round"), "Square Table": dict(shape="square")}
SEATING_DR = {"Chairs All Around": dict(p="chairs"), "Bench and Chairs": dict(p="bench"),
              "Corner Banquette": dict(p="corner"), "Window Banquette": dict(p="window")}
STORAGE_DR = {"Low Sideboard": dict(kind="sideboard"), "Glass-Front Cabinet": dict(kind="glass"),
              "Open Plate Shelves": dict(kind="plates"), "Wine Rack Wall": dict(kind="wine")}
WINDOW_DR = {k: dict(spec3.WINDOW3[k]) for k in ("Sheer Curtains", "Linen Side Panels", "Heavy Velvet Drapes",
                                                 "Venetian Blinds", "Wooden Shutters")}
SETTING_DR = {"Bare Table": dict(kind="bare"), "White Tablecloth": dict(kind="cloth"),
              "Full Place Settings": dict(kind="places"), "Flower Centrepiece": dict(kind="flowers")}

spec3.SPEC[ROOM] = {
    "wall_color": ("wallcol", WALL_DR),
    "feature_wall": ("fwall", FEATURE_DR),
    "flooring_type": ("floor3", FLOOR_DR),
    "lighting_scheme": ("light3", LIGHT_DR),
    "furniture_style": ("fstyle", KIT_DR),
    "table_shape": ("dr_table", TABLE_DR),
    "seating_arrangement": ("dr_seating", SEATING_DR),
    "storage_solution": ("dr_storage", STORAGE_DR),
    "window_treatment": ("window3", WINDOW_DR),
    "table_setting": ("dr_setting", SETTING_DR),
}
spec3.JEV_ALIAS[ROOM] = {}
spec3.ROOM_FIXED[ROOM] = {"uphol": ("Fixed", spec3.UPH_FIXED),
                          "decor3": ("Fixed", dict(theme="bare", n=0, art=0, cats={}, bare=True))}
spec3.EXPOSURE[ROOM] = 0.0
spec3.FEATURE_WALL_IDX[ROOM] = 2


def _mats(p, P, M, keys):
    X = kmats(P, M)
    k = P.kit["kit"]
    src = {"w": X["wood"], "k": X["black"], "m": X["metal"], "s": X["white"], "h": X["chrome"], "c": X["cane"],
           "lw": LW, "g": X["glass"], "gp": X["gap"], "i": M.paint("#f3f1ec", 0.5),
           "f": X["paint"] if k == "scandi" else (X["white"] if k == "contemporary" else X["wood"])}
    for key in keys:
        if key == "u":
            u = P.kind["uphol"][2]
            p.mat("u", **M.fabric(u["col"], u["kind"], 0.5))
        else:
            p.mat(key, **src[key])
    return X


def _dish_mats(p, M):
    p.mat("d", **M.ceramic(DISH[0]))
    p.mat("d2", **M.ceramic(DISH[1]))
    p.mat("d3", **M.ceramic(DISH[2]))
    p.mat("gl", **GLASSWARE)


def _plates_up(p, x0, x1, y, z, r=0.1, pitch=0.22):
    n = max(1, int((x1 - x0) / pitch))
    for j in range(n):
        x = x0 + (x1 - x0) * (j + 0.5) / n
        p.cyl([x, y, z + r + 0.002], r, 0.012, "d2" if j % 3 == 1 else "d", ax="y", n=28)


def _stack(p, x, y, z, kind, j=0):
    if kind == "plates":
        for i in range(6):
            p.cyl([x, y, z + 0.006 + 0.0125 * i], 0.1, 0.011, "d" if i % 3 else "d3", n=28)
    elif kind == "bowls":
        for i in range(3):
            p.sph([x, y, z + 0.035 + 0.045 * i], 0.075, "d3" if (i + j) % 3 == 1 else "d", sc=(1, 1, 0.45))
    else:
        for dx in (-0.045, 0.045):
            p.cyl([x + dx, y, z + 0.056], 0.034, 0.11, "gl", n=18)


def _w(pose, lx, ly, lyaw=0.0):
    tx, ty, yaw = pose
    c, s = math.cos(yaw), math.sin(yaw)
    a = lyaw + yaw
    return tx + c * lx - s * ly, ty + s * lx + c * ly, math.atan2(math.sin(a), math.cos(a))


NORMAL = {"N": (0.0, 1.0), "S": (0.0, -1.0), "E": (1.0, 0.0), "W": (-1.0, 0.0)}
SEAT_YAW = {"N": 0.0, "S": PI, "E": -PI / 2, "W": PI / 2}


def _side_xy(side, u, dist):
    nx, ny = NORMAL[side]
    return (nx * dist, ny * dist + u) if side in ("E", "W") else (nx * dist + u, ny * dist)


def _half(side, w, d):
    return d / 2 if side in ("N", "S") else w / 2


def _offsets(side, n, shape, w, d):
    if n == 1:
        return [0.0]
    if shape in ("round", "square"):
        return [-PAIR_U, PAIR_U] if n == 2 else [PAIR_U * (2 * i / (n - 1) - 1) for i in range(n)]
    L = w if side in ("N", "S") else d
    return [L * ((i + 0.5) / n - 0.5) for i in range(n)]


def _edge(shape, side, u, w, d):
    a, b = w / 2, d / 2
    if shape == "round":
        return math.sqrt(max(0.0, a * a - u * u))
    if shape == "oval":
        return b * math.sqrt(max(0.0, 1 - (u / a) ** 2)) if side in ("N", "S") else \
            a * math.sqrt(max(0.0, 1 - (u / b) ** 2))
    return _half(side, w, d)


def seat_plan(arr, tv):
    s = SIDES[tv]
    small = s["N"] == 1
    if arr == "chairs":
        out = {k: ("chair", n) for k, n in s.items()}
    elif arr == "bench":
        out = {"S": ("bench", 2 if small else s["S"]), "E": ("chair", 1), "W": ("chair", 1)}
        if not small:
            out["N"] = ("chair", s["N"])
    elif arr == "corner":
        out = {"N": ("banq", s["N"]), "W": ("banq", s["W"]), "S": ("chair", s["S"]), "E": ("chair", s["E"])}
    else:
        out = {"N": ("banq", 2 if small else s["N"]), "S": ("chair", 2 if small else s["S"])}
        if not small:
            out.update(E=("chair", 1), W=("chair", 1))
    if sum(n for _, n in out.values()) != SEATS[tv]:
        raise ValueError(f"seat_plan({arr}, {tv}) does not give SEATS = {SEATS[tv]}")
    return out


def table_pose(D, arr, w, d):
    if arr in ("chairs", "bench"):
        return TABLE_C[0], TABLE_C[1], 0.0
    if arr == "corner":
        return BQ_WALL3 + BQ_D + GAP + w / 2, D - WALL2_GAP - BQ_D - GAP - d / 2, 0.0
    return BQ_WALL3 + BQ_D + GAP + d / 2, WINDOW_YC, PI / 2


TOP_T = {"industrial": 0.05, "contemporary": 0.022, "traditional": 0.04, "midcentury": 0.032, "scandi": 0.035,
         "rattan": 0.035, "artdeco": 0.05}


def _leg_span(shape, w, d):
    if shape == "round":
        q = 0.42 * w / 2
        return q, q
    if shape == "oval":
        return 0.55 * w / 2, 0.5 * d / 2
    return w / 2 - 0.07, d / 2 - 0.07


def table3(P, M, shape, w, d, h=TABLE_H, top=None):
    k = P.kit["kit"]
    p = core.Parts()
    _mats(p, P, M, ("w", "k", "m", "s", "h", "c", "lw", "g"))
    tt = TOP_T[k]
    zt = h - tt


    zl = h - tt / 2 if shape == "oval" and k != "contemporary" else zt
    m = "g" if k == "contemporary" else "w"
    if top:
        p.mat("t", **top)
        m = "t"
    if shape == "round":
        p.cyl([0, 0, h - tt / 2], w / 2, tt, m, n=56, sm=(m != "g"))
    elif shape == "oval":
        p.sph([0, 0, h - tt / 2], w / 2, m, sc=(1.0, round(d / w, 5), round(tt / w, 5)), sm=True)
    elif k in ("scandi", "midcentury"):
        p.rbox([0, 0, h - tt / 2], [w, d, tt], m, r=0.012)
    elif k == "artdeco":
        p.rbox([0, 0, h - tt / 2], [w, d, tt], m, r=0.08)
    else:
        p.box([0, 0, h - tt / 2], [w, d, tt], m)
    lx, ly = _leg_span(shape, w, d)
    rect = shape in ("rect", "square")
    if k == "traditional":
        if shape == "round":
            p.cyl([0, 0, zt - 0.008], w / 2 + 0.012, 0.016, "w", n=56, sm=True)
            p.cyl([0, 0, 0.07 + (zt - 0.07) / 2], 0.075, zt - 0.07, "w", r2=0.11, n=24, sm=True)
            p.sph([0, 0, zt * 0.42], 0.13, "w", sm=True)
            for i in range(4):
                a = i * PI / 2 + PI / 4
                p.rbox([0.21 * math.cos(a), 0.21 * math.sin(a), 0.035], [0.44, 0.08, 0.07], "w", r=0.025, rz=a)
        else:
            if rect:
                p.rbox([0, 0, zt - 0.008], [w + 0.024, d + 0.024, 0.016], "w", r=0.006)
            p.box([0, 0, zl - 0.055], [2 * lx + 0.05, 2 * ly + 0.05, 0.1], "w")
            kit3._legs(p, "traditional", 2 * lx + 0.06, 2 * ly + 0.06, zl - 0.04, 0.03, "w", r=0.024)
    elif k == "scandi":
        if rect:
            p.rbox([0, 0, zt - 0.036], [2 * lx + 0.03, 2 * ly + 0.03, 0.07], "w", r=0.01)
        kit3._legs(p, "scandi", 2 * lx + 0.1, 2 * ly + 0.1, zl, 0.05, "w", r=0.024)
    elif k == "midcentury":
        hl = zl
        if rect:
            p.rbox([0, 0, zt - 0.03], [2 * lx + 0.03, 2 * ly + 0.03, 0.058], "w", r=0.01)
            hl = zt - 0.056
        kit3._legs(p, "midcentury", 2 * (lx - 0.06) + 0.1, 2 * (ly - 0.06) + 0.1, hl, 0.05, "w", r=0.024,
                   splay=P.kit.get("splay", 0.0))
    elif k == "industrial":
        for sx in (-lx, lx):
            for sy in (-ly, ly):
                p.box([sx, sy, zl / 2], [0.05, 0.05, zl], "k")
        for sy in (-ly, ly):
            p.box([0, sy, 0.1], [2 * lx - 0.05, 0.03, 0.03], "k")
            p.box([0, sy, zl - 0.03], [2 * lx - 0.05, 0.03, 0.05], "k")
        for sx in (-lx, lx):
            p.box([sx, 0, 0.1], [0.03, 2 * ly - 0.05, 0.03], "k")
            p.box([sx, 0, zl - 0.03], [0.03, 2 * ly - 0.05, 0.05], "k")
    elif k == "rattan":
        xs = (0.0,) if shape in ("round", "square") else (-0.3 * w, 0.3 * w)
        for x in xs:
            p.cyl([x, 0, 0.02], 0.26, 0.04, "lw", n=32, sm=True)
            p.cyl([x, 0, 0.04 + (zl - 0.046) / 2], 0.17, zl - 0.046, "c", r2=0.22, n=32, sm=True)
            p.cyl([x, 0, zl - 0.015], 0.235, 0.024, "lw", n=32, sm=True)
        if len(xs) == 2:
            p.cyl([0, 0, 0.3], 0.025, 0.6 * w - 0.32, "lw", ax="x", n=12, sm=True)
    elif k == "artdeco":


        if shape in ("rect", "square"):
            p.rbox([0, 0, zt - 0.004], [w + 0.012, d + 0.012, 0.008], "m", r=0.08)
        elif shape == "round":
            p.cyl([0, 0, zt - 0.004], w / 2 + 0.006, 0.008, "m", n=56)
        else:
            a, b = w / 2 + 0.002, d / 2 + 0.002
            per = PI * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))
            ns = max(24, round(per / 0.06))
            for i in range(ns):
                t = 2 * PI * (i + 0.5) / ns
                dx, dy = -a * math.sin(t), b * math.cos(t)
                p.box([a * math.cos(t), b * math.sin(t), h - tt / 2], [math.hypot(dx, dy) * 2 * PI / ns * 1.04, 0.006,
                      0.016], "m", rz=round(math.atan2(dy, dx), 4))
        if shape in ("round", "square"):
            p.cyl([0, 0, 0.02], 0.34, 0.04, "w", n=48, sm=True)
            p.cyl([0, 0, 0.026], 0.346, 0.012, "m", n=48)
            p.cyl([0, 0, 0.0565], 0.25, 0.037, "w", n=40, sm=True)
            hc = zt + 0.002 - 0.073
            p.cyl([0, 0, 0.073 + hc / 2], 0.12, hc, "w", r2=0.18, n=36, sm=True)
            p.cyl([0, 0, 0.1], 0.13, 0.012, "m", n=36)
            p.cyl([0, 0, zt - 0.03], 0.186, 0.014, "m", n=36)
        else:
            sx0, sd, fd = (0.275 * w, d - 0.35, d - 0.32) if shape == "oval" else (w / 2 - 0.3, d - 0.25, d - 0.15)
            zs = zl if shape == "oval" else zt - 0.006
            for sx in (-sx0, sx0):
                p.rbox([sx, 0, zs / 2], [0.16, sd, zs], "w", r=0.07)
                for sy in (-1, 1):
                    p.box([sx, sy * (sd / 2 + 0.001), zs / 2 + 0.02], [0.05, 0.004, zs - 0.12], "m")
                p.rbox([sx, 0, 0.02], [0.3, fd, 0.04], "w", r=0.04)
                p.rbox([sx, 0, 0.026], [0.312, fd + 0.012, 0.012], "m", r=0.04)
            p.cyl([0, 0, 0.12], 0.016, 2 * sx0 - 0.15, "m", ax="x", n=16)
    else:

        if shape == "round":
            p.cyl([0, 0, 0.015], 0.32, 0.03, "h", n=40)
            p.cyl([0, 0, 0.03 + (zt - 0.082) / 2], 0.1, zt - 0.082, "s", n=32, sm=True)
            p.cyl([0, 0, zt - 0.027], 0.85 * w / 2, 0.05, "s", n=56, sm=True)
        elif shape == "oval":
            a = 0.85 * w / 2
            p.sph([0, 0, zt - 0.027], a, "s", sc=(1.0, round(d / w, 5), round(0.025 / a, 5)), sm=True)
            for sx in (-lx, lx):
                for sy in (-ly, ly):
                    p.cyl([sx, sy, (zt - 0.027) / 2], 0.02, zt - 0.027, "h", n=16)
        else:
            p.rbox([0, 0, zt - 0.031], [2 * lx + 0.06, 2 * ly + 0.06, 0.06], "s", r=0.012)
            for sx in (-lx, lx):
                for sy in (-ly, ly):
                    p.cyl([sx, sy, (zt - 0.06) / 2], 0.02, zt - 0.06, "h", n=16)
    return _coat(p, P, M, "table")


def chair3(P, M, w=CHAIR_W, d=CHAIR_D, sh=SEAT_H, bh=0.9):
    k = P.kit["kit"]
    p = core.Parts()
    kit3.seat_mats(p, P, M)
    yb = d / 2 - 0.025
    if k == "scandi":
        p.rbox([0, 0, sh - 0.065], [w, d, 0.035], "w", r=0.01)
        for x in (-w / 2 + 0.035, w / 2 - 0.035):
            p.cyl([x, -d / 2 + 0.04, (sh - 0.08) / 2 + 0.002], 0.012, sh - 0.08 + 0.004, "w", r2=0.019, n=14, sm=True)
            p.cyl([x, yb, (sh - 0.08 + bh) / 2], 0.016, bh - sh + 0.08, "w", r2=0.019, n=14, sm=True)
        p.rbox([0, yb, bh - 0.035], [w - 0.01, 0.04, 0.07], "w", r=0.02)
        for i in range(5):
            p.cyl([-w / 2 + 0.08 + (w - 0.16) * i / 4, yb, (sh + bh - 0.07) / 2], 0.007, bh - sh - 0.07, "w", n=10)
    elif k == "industrial":
        p.box([0, 0, sh - 0.06], [w, d, 0.02], "k")
        for x in (-w / 2 + 0.015, w / 2 - 0.015):
            for y in (-d / 2 + 0.015, yb):
                top = bh if y > 0 else sh - 0.05
                p.box([x, y, top / 2], [0.024, 0.024, top], "k")
            p.box([x, 0, 0.12], [0.016, d - 0.03, 0.016], "k")
        if IND_SLATS:
            for z in (bh - 0.06, bh - 0.19):
                p.box([0, yb - 0.017, z], [w - 0.01, 0.022, 0.085], "w")
                for x in (-w / 2 + 0.015, w / 2 - 0.015):
                    p.sph([x, yb - 0.03, z], 0.008, "k")
        else:
            p.box([0, yb, bh - 0.12], [w - 0.04, 0.014, 0.22], "k")
    elif k == "midcentury":
        p.rbox([0, 0, sh - 0.065], [w, d, 0.03], "w", r=0.012)
        hl = sh - 0.078
        o = P.kit.get("splay", 0.0) * hl
        for x in (-w / 2 + 0.07, w / 2 - 0.07):
            for y in (-d / 2 + 0.07, d / 2 - 0.07):
                kit3.splay_leg(p, x, y, hl + 0.002, 0.02, 0.011, o if x > 0 else -o, o if y > 0 else -o, "w")
        for x in (-w / 2 + 0.05, w / 2 - 0.05):
            p.box([x, yb, (sh + bh - 0.2) / 2], [0.03, 0.025, bh - 0.2 - sh + 0.06], "w")
        p.rbox([0, yb + 0.004, bh - 0.11], [w - 0.02, 0.03, 0.2], "w", r=0.012)
    elif k == "traditional":
        p.box([0, 0, sh - 0.1], [w, d, 0.08], "w")
        kit3._legs(p, "traditional", w, d, sh - 0.14 + 0.004, 0.03, "w", r=0.018)
        for x in (-w / 2 + 0.025, w / 2 - 0.025):
            p.box([x, yb, (sh - 0.06 + bh + 0.06) / 2], [0.04, 0.04, bh + 0.06 - sh + 0.06], "w")
            p.sph([x, yb, bh + 0.08], 0.028, "w", sm=True)
        p.rbox([0, yb, bh - 0.02], [w + 0.02, 0.045, 0.1], "w", r=0.02)
        p.box([0, yb, (sh + bh - 0.07) / 2], [0.13, 0.022, bh - sh - 0.07], "w")
    elif k == "rattan":
        p.box([0, 0, sh - 0.06], [w - 0.03, d - 0.03, 0.03], "c")
        for x in (-w / 2 + 0.018, w / 2 - 0.018):
            for y in (-d / 2 + 0.018, yb):
                top = bh if y > 0 else sh - 0.04
                p.cyl([x, y, top / 2], 0.017, top, "lw", n=12, sm=True)
        if RATTAN_OPEN:
            zb0, zb1, pw = sh + 0.06, bh - 0.05, w - 0.06
            p.cyl([0, yb, zb0], 0.012, w - 0.02, "lw", ax="x", n=12, sm=True)
            for i in range(9):
                p.box([-pw / 2 + pw * (i + 0.5) / 9, yb + 0.003, (zb0 + zb1) / 2], [0.01, 0.006, zb1 - zb0], "c")
            for j in range(7):
                p.box([0, yb - 0.003, zb0 + (zb1 - zb0) * (j + 0.5) / 7], [pw, 0.006, 0.01], "c")
        else:
            p.box([0, yb, (sh + bh - 0.05) / 2 + 0.03], [w - 0.06, 0.02, bh - sh - 0.11], "c")
        p.cyl([0, yb, bh - 0.01], 0.016, w - 0.02, "lw", ax="x", n=12, sm=True)
        p.cyl([0, -d / 2 + 0.018, sh - 0.06], 0.014, w - 0.05, "lw", ax="x", n=12, sm=True)
    elif k == "artdeco":


        p.mat("w", **LACQUER)
        p.rbox([0, 0, sh - 0.065], [w, d, 0.04], "w", r=0.015)
        p.box([0, -d / 2 - 0.001, sh - 0.065], [w - 0.04, 0.006, 0.014], "m")
        hl = sh - 0.085 + 0.004
        for x in (-w / 2 + 0.045, w / 2 - 0.045):
            for y in (-d / 2 + 0.05, d / 2 - 0.05):
                p.cyl([x, y, hl / 2 + 0.02], 0.016, hl - 0.04, "w", r2=0.028, n=16, sm=True)
                p.cyl([x, y, 0.02], 0.021, 0.04, "m", n=16)
        r0 = (w - 0.004) / 2
        zc, z0, zb0 = bh - r0, sh - 0.08, sh + 0.05
        p.rbox([0, yb, (z0 + zc) / 2], [w - 0.004, 0.04, zc - z0], "w", r=0.012)
        p.cyl([0, yb, zc], r0, 0.036, "w", ax="y", n=48)
        xo = r0 - 0.0375
        for sy in (-1, 1):
            p.arch([0, yb + sy * 0.0195, zc], r0 - 0.03, r0 - 0.045, 0.004, "m", n=36)
            for x in (-xo, xo):
                p.box([x, yb + sy * 0.0215, (zb0 + 0.0075 + zc) / 2], [0.015, 0.004, zc - zb0 - 0.0075], "m")
            p.box([0, yb + sy * 0.0215, zb0], [2 * xo + 0.015, 0.004, 0.015], "m")
    else:
        p.rbox([0, 0, sh - 0.065], [w, d, 0.04], "s", r=0.015)
        p.rbox([0, yb, (sh - 0.06 + bh) / 2], [w, 0.035, bh - sh + 0.06], "s", r=0.015)
        for x in (-w / 2 + 0.04, w / 2 - 0.04):
            for y in (-d / 2 + 0.04, d / 2 - 0.05):
                p.cyl([x, y, (sh - 0.085) / 2 + 0.002], 0.01, sh - 0.085 + 0.004, "h", n=12)
    p.rbox([0, -0.012, sh - 0.022], [w - 0.05, d - 0.08, 0.045], "u", r=0.015)
    return _coat(p, P, M, "seat")


def bench3(P, M, L, d=BENCH_D, h=SEAT_H):
    k = P.kit["kit"]
    p = core.Parts()
    kit3.seat_mats(p, P, M)
    pad = 0.06
    if k == "rattan" and RATTAN_OPEN:
        top = h - pad
        for sx in (-L / 2 + 0.03, L / 2 - 0.03):
            for sy in (-d / 2 + 0.03, d / 2 - 0.03):
                p.cyl([sx, sy, top / 2], 0.022, top, "lw", n=12, sm=True)
            for z in (0.1, top - 0.03):
                p.cyl([sx, 0, z], 0.015, d - 0.06, "lw", ax="y", n=12, sm=True)
        p.box([0, 0, top - 0.012], [L - 0.05, d - 0.05, 0.024], "c")
        nv = max(6, int((L - 0.12) / 0.045))
        for sy in (-d / 2 + 0.03, d / 2 - 0.03):
            for z in (0.1, top - 0.03):
                p.cyl([0, sy, z], 0.015, L - 0.06, "lw", ax="x", n=12, sm=True)
            for i in range(nv):
                p.box([-L / 2 + 0.06 + (L - 0.12) * (i + 0.5) / nv, sy, (0.1 + top - 0.03) / 2],
                      [0.01, 0.006, top - 0.13], "c")
            for j in range(3):
                p.box([0, sy - 0.006 * (1 if sy < 0 else -1), 0.1 + (top - 0.13) * (j + 1) / 4],
                      [L - 0.1, 0.006, 0.01], "c")
        p.rbox([0, 0, h - pad / 2 + 0.002], [L - 0.02, d - 0.02, pad - 0.004], "u", r=0.02)
        return p
    if k == "artdeco":

        p.mat("w", **LACQUER)
        top, ft = h - pad, 0.06
        p.rbox([0, 0, top - ft / 2], [L, d, ft], "w", r=0.02)
        for sy in (-1, 1):
            p.box([0, sy * (d / 2 + 0.001), top - ft / 2], [L - 0.04, 0.006, 0.016], "m")
        hl = top - ft + 0.004
        for sx in (-L / 2 + 0.07, L / 2 - 0.07) + ((0.0,) if L > 1.6 else ()):
            for sy in (-d / 2 + 0.06, d / 2 - 0.06):
                p.cyl([sx, sy, hl / 2 + 0.02], 0.016, hl - 0.04, "w", r2=0.028, n=16, sm=True)
                p.cyl([sx, sy, 0.02], 0.021, 0.04, "m", n=16)
        p.rbox([0, 0, h - pad / 2 + 0.002], [L - 0.02, d - 0.02, pad - 0.004], "u", r=0.02)
        return _coat(p, P, M, "seat")
    kit3.base3(p, k, L, d, h - pad)
    p.rbox([0, 0, h - pad / 2 + 0.002], [L - 0.02, d - 0.02, pad - 0.004], "u", r=0.02)
    if L > 1.6 and k not in ("rattan", "industrial"):
        top = h - pad - (0.08 if k in ("contemporary", "traditional") else 0.046)
        for sy in (-d / 2 + 0.06, d / 2 - 0.06):
            if k == "midcentury":
                kit3.splay_leg(p, 0.0, sy, top, 0.022, 0.011, 0.0, 0.03 if sy > 0 else -0.03, "w")
            else:
                p.cyl([0, sy, top / 2], 0.016, top, "h" if k == "contemporary" else "w", r2=0.022, n=14, sm=True)
    return _coat(p, P, M, "seat")


def banquette3(P, M, L, n, ends=(), c0=0.0, d=BQ_D, sh=BQ_SEAT, top=BQ_TOP):
    k = P.kit["kit"]
    p = core.Parts()
    _mats(p, P, M, ("w", "k", "m", "s", "h", "c", "lw", "f", "gp", "u"))
    ct, bt, et = 0.1, 0.05, 0.03
    zc = sh - ct
    yf = -d / 2
    fin = {"contemporary": "s", "rattan": "lw"}.get(k, "w")
    z0 = 0.12 if k == "midcentury" else 0.0
    xa = -L / 2 + (et if "L" in ends else 0.0)
    xb = L / 2 - (et if "R" in ends else 0.0)
    Lp, xm = xb - xa, (xa + xb) / 2
    zb = top - 0.03 if k in ("industrial", "rattan") else top
    if k == "artdeco":
        zb = top - 0.016
    p.box([xm, -bt / 2, z0 + (zc - z0) / 2], [Lp, d - bt, zc - z0], fin)
    p.box([xm, d / 2 - bt / 2, z0 + (zb - z0) / 2], [Lp, bt, zb - z0], "c" if k == "rattan" else fin)
    for e in ends:
        sx = -L / 2 + et / 2 if e == "L" else L / 2 - et / 2
        p.box([sx, 0, z0 + (top - z0) / 2], [et, d, top - z0], fin)
    nseg = max(1, round(Lp / 0.6))
    seg = Lp / nseg
    if k == "scandi":
        for i in range(nseg):
            p.box([xa + seg * (i + 0.5), yf - 0.006, 0.08 + (zc - 0.11) / 2], [seg - 0.03, 0.012, zc - 0.11], "f")
        p.box([xm, yf - 0.002, 0.025], [Lp - 0.01, 0.004, 0.05], "gp")
    elif k == "industrial":
        p.box([xm, yf - 0.006, zc - 0.02], [Lp, 0.012, 0.04], "k")
        p.box([xm, yf - 0.006, 0.04], [Lp, 0.012, 0.08], "k")
        if IND_SLATS:
            for x in (xa + 0.015, xb - 0.015):
                p.box([x, yf - 0.006, (zc + 0.04) / 2], [0.03, 0.012, zc - 0.12], "k")
            nr = max(2, int(Lp / 0.15))
            for i in range(nr):
                x = xa + 0.05 + (Lp - 0.1) * i / (nr - 1)
                for z in (zc - 0.02, 0.04):
                    p.sph([x, yf - 0.013, z], 0.007, "k")
            for f in (1 / 3, 2 / 3):
                p.box([xm, yf - 0.002, 0.08 + (zc - 0.12) * f], [Lp - 0.04, 0.004, 0.006], "gp")
        else:
            for i in range(nseg + 1):
                x = min(max(xa + seg * i, xa + 0.015), xb - 0.015)
                p.box([x, yf - 0.006, (zc + 0.04) / 2], [0.03, 0.012, zc - 0.12], "k")
        p.box([xm, d / 2 - bt / 2, top - 0.015], [Lp, bt + 0.008, 0.03], "k")
    elif k == "midcentury":
        for i in range(int(Lp / 0.12)):
            p.box([xa + 0.06 + 0.12 * i, yf - 0.002, (z0 + zc) / 2], [0.006, 0.004, zc - z0 - 0.04], "gp")
        nl = max(2, int(Lp / 0.9) + 1)
        for i in range(nl):
            x = xa + 0.08 + (Lp - 0.16) * i / (nl - 1)
            for y, oy in ((yf + 0.06, -0.03), (d / 2 - bt - 0.04, 0.02)):
                kit3.splay_leg(p, x, y, z0 + 0.004, 0.02, 0.011, 0.0, oy, "w")
    elif k == "traditional":
        for i in range(nseg):
            p.box([xa + seg * (i + 0.5), yf - 0.007, 0.085 + (zc - 0.13) / 2], [seg - 0.1, 0.014, zc - 0.13], "w")
        p.box([xm, yf - 0.012, 0.035], [Lp, 0.024, 0.07], "w")
        p.rbox([xm, yf - 0.012, zc - 0.0125], [Lp, 0.024, 0.025], "w", r=0.008)
    elif k == "rattan":
        for i in range(nseg):
            p.box([xa + seg * (i + 0.5), yf - 0.004, (zc + 0.04) / 2], [seg - 0.06, 0.008, zc - 0.08], "c")
        p.box([xm, d / 2 - bt / 2, top - 0.015], [Lp, bt + 0.006, 0.03], "lw")
    elif k == "artdeco":

        for z in (zc - 0.02, 0.03):
            p.box([xm, yf - 0.002, z], [Lp, 0.006, 0.014], "m")
        zs0, zs1 = 0.04, zc - 0.03
        for i in range(1, nseg):
            p.box([xa + seg * i, yf - 0.002, (zs0 + zs1) / 2], [0.008, 0.006, zs1 - zs0], "m")
        p.box([xm, d / 2 - bt / 2, top - 0.008], [Lp, bt + 0.008, 0.016], "m")
    else:
        p.box([xm, yf - 0.003, 0.025], [Lp, 0.006, 0.05], "h")
    p.rbox([xm - 0.0025, -bt / 2, zc + ct / 2 + 0.001], [Lp - 0.015, d - bt - 0.02, ct - 0.004], "u", r=0.03)
    ca = xa + c0
    cw = (xb - ca) / max(1, n)
    hb = top - sh - 0.03
    for i in range(n):
        p.rbox([ca + cw * (i + 0.5), d / 2 - bt - 0.053, sh + 0.004 + hb / 2], [cw - 0.02, 0.1, hb], "u", r=0.03)
    return _coat(p, P, M, "built")


def sideboard3(P, M, w=1.5, d=0.45, h=0.8):
    if P.kit["kit"] == "artdeco":

        X = kmats(P, M)
        p = core.Parts()
        p.mat("w", **X["wood"])
        p.mat("m", **X["metal"])
        pl, n = 0.1, 3
        p.rbox([0, 0, pl + (h - pl) / 2], [w, d, h - pl], "w", r=0.05)
        p.rbox([0, 0, pl / 2], [w - 0.16, d - 0.1, pl], "w", r=0.02)
        p.box([0, -d / 2 + 0.048, pl - 0.01], [w - 0.18, 0.006, 0.014], "m")
        p.box([0, -d / 2 - 0.002, h - 0.025], [w - 0.1, 0.006, 0.014], "m")
        fw = (w - 0.12) / n
        for i in range(n):
            x = -w / 2 + 0.06 + fw * (i + 0.5)
            p.box([x, -d / 2 - 0.004, pl + (h - pl) / 2], [fw - 0.006, 0.006, h - pl - 0.08], "w")
            if i:
                p.box([x - fw / 2, -d / 2 - 0.007, pl + (h - pl) / 2], [0.008, 0.006, h - pl - 0.08], "m")
            p.box([x + (fw / 2 - 0.05) * (1 if i % 2 else -1), -d / 2 - 0.014, pl + (h - pl) * 0.55],
                  [0.012, 0.012, 0.16], "m")
        return p
    if P.kit["kit"] != "industrial":
        return kit3.sideboard(P, M, w, d, h)
    X = kit3.mats(P, M)
    p = core.Parts()
    p.mat("w", **X["wood"])
    p.mat("l", **X["black"])
    lh = 0.12
    for sx in (-w / 2 + 0.02, w / 2 - 0.02):
        for sy in (-d / 2 + 0.02, d / 2 - 0.02):
            p.box([sx, sy, (h - 0.04) / 2], [0.04, 0.04, h - 0.04], "l")
    p.box([0, 0, h - 0.02], [w, d, 0.04], "w")
    p.box([0, 0, lh + (h - 0.04 - lh) / 2], [w - 0.08, d - 0.08, h - 0.04 - lh], "w")
    for sy in (-d / 2 + 0.02, d / 2 - 0.02):
        p.box([0, sy, lh - 0.015], [w - 0.08, 0.03, 0.03], "l")
    fw = (w - 0.08) / 3
    for i in range(3):
        x = -w / 2 + 0.04 + fw * (i + 0.5)
        p.box([x, -d / 2 + 0.033, lh + (h - 0.04 - lh) / 2], [fw - 0.012, 0.014, h - 0.06 - lh], "w")
        p.box([x + (fw / 2 - 0.06) * (1 if i < 2 else -1), -d / 2 + 0.017, lh + (h - 0.04 - lh) * 0.55],
              [0.014, 0.018, 0.16], "l")
    return p


def glass_cabinet3(P, M, w=1.1, d=0.45, h=2.0, doors=True):
    k = P.kit["kit"]
    p = core.Parts()
    _mats(p, P, M, ("w", "k", "m", "s", "h", "c", "lw", "g", "i"))
    _dish_mats(p, M)
    cm = {"contemporary": "s", "industrial": "k", "rattan": "lw"}.get(k, "w")
    base = {"scandi": 0.14, "midcentury": 0.16, "rattan": 0.12}.get(k, 0.08)
    t = 0.03
    ztop = h - 0.04
    for sx in (-w / 2 + t / 2, w / 2 - t / 2):
        p.box([sx, 0, base + (ztop - base) / 2], [t, d, ztop - base], "c" if k == "rattan" else cm)
    p.box([0, 0, h - 0.02], [w, d, 0.04], "w" if k == "industrial" else cm)
    p.box([0, 0, base + 0.015], [w - 2 * t, d, 0.03], cm)
    p.box([0, d / 2 - 0.01, (base + 0.03 + ztop) / 2], [w - 2 * t, 0.02, ztop - base - 0.03], "i")
    sm = "g" if k == "contemporary" else ("w" if k == "industrial" else cm)
    zs = [base + 0.03 + (ztop - base - 0.03) * f for f in (0.0, 0.25, 0.5, 0.75)]
    iw = w - 2 * t
    for j, z in enumerate(zs):
        if j:
            p.box([0, -0.01, z + 0.009], [iw - 0.004, d - 0.06, 0.018], sm)
            z += 0.018
        _plates_up(p, -iw / 2 + 0.03, iw / 2 - 0.03, d / 2 - 0.06, z, r=0.095, pitch=0.2)
        _stack(p, -iw / 4, -0.07, z, ("plates", "glasses", "bowls", "glasses")[j], j)
        _stack(p, iw / 4, -0.07, z, ("glasses", "bowls", "glasses", "plates")[j], j)

    dw = iw / 2
    z0, z1 = base + 0.03, ztop
    hd = z1 - z0
    for sgn in ((-1, 1) if doors else ()):
        cx = sgn * dw / 2
        p.box([cx, -d / 2 - 0.006, z0 + hd / 2], [dw - 0.06, 0.004, hd - 0.06], "g")
        for sx in (-dw / 2 + 0.022, dw / 2 - 0.022):
            p.box([cx + sx, -d / 2 - 0.009, z0 + hd / 2], [0.044, 0.018, hd], cm)
        for zz in (z0 + 0.022, z1 - 0.022):
            p.box([cx, -d / 2 - 0.009, zz], [dw - 0.088, 0.018, 0.044], cm)
        p.box([cx - sgn * (dw / 2 - 0.06), -d / 2 - 0.026, z0 + hd * 0.48], [0.014, 0.016, 0.14], "m")
    if k in ("scandi", "midcentury", "rattan"):
        kit3._legs(p, k, w, d, base, 0.05, "lw" if k == "rattan" else "w", r=0.022,
                   splay=P.kit.get("splay", 0.0) if k == "midcentury" else 0.0)
    elif k == "traditional":
        p.box([0, 0, base / 2], [w + 0.02, d + 0.012, base], "w")
        p.rbox([0, 0, h + 0.025], [w + 0.06, d + 0.04, 0.05], "w", r=0.012)
    elif k == "contemporary":
        p.box([0, 0, base / 2], [w - 0.06, d - 0.06, base], "h")
    elif k == "artdeco":

        _deco_trims(p, w, d, h, base, h - 0.04)
    else:
        p.box([0, 0, base / 2], [w, d, base], "k")
    return p


def _deco_trims(p, w, d, h, base, ztop):
    p.rbox([0, 0, base / 2], [w - 0.04, d - 0.04, base], "w", r=0.015)
    p.box([0, -d / 2 + 0.019, base - 0.012], [w - 0.06, 0.006, 0.012], "m")
    for sx in (-w / 2 + 0.008, w / 2 - 0.008):
        p.box([sx, -d / 2 - 0.002, (base + ztop) / 2], [0.012, 0.006, ztop - base], "m")
    p.rbox([0, 0, h + 0.029], [w - 0.08, d - 0.04, 0.062], "w", r=0.02)
    p.box([0, -d / 2 + 0.019, h + 0.03], [w - 0.12, 0.006, 0.012], "m")


def plate_shelves3(P, M, w=1.3, n=3, gz=0.38, d=0.26):
    k = P.kit["kit"]
    p = core.Parts()
    _mats(p, P, M, ("w", "k", "m", "s", "h", "c", "lw"))
    _dish_mats(p, M)
    cm = {"contemporary": "s", "rattan": "lw"}.get(k, "w")
    brk = {"industrial": "k", "contemporary": "h", "midcentury": "m", "artdeco": "m"}.get(k, cm)
    hb = (n - 1) * gz + 0.36
    p.box([0, d / 2 - 0.02, hb / 2], [w, 0.04, hb], "c" if k == "rattan" else cm)
    if k == "rattan":
        for sx in (-w / 2 + 0.015, w / 2 - 0.015):
            p.box([sx, d / 2 - 0.043, hb / 2], [0.03, 0.006, hb], "lw")
    pipes = k == "industrial" and IND_PIPES
    if pipes:
        yp, zt0 = -d / 2 + 0.05, 0.1 + (n - 1) * gz + 0.12
        for sx in (-w / 2 + 0.12, w / 2 - 0.12):
            p.cyl([sx, yp, (0.02 + zt0) / 2], 0.014, zt0 - 0.02, "k", n=14)
            for zz in (0.02, zt0):
                p.cyl([sx, (yp + d / 2 - 0.04) / 2, zz], 0.013, d / 2 - 0.04 - yp, "k", ax="y", n=14)
                p.cyl([sx, d / 2 - 0.046, zz], 0.035, 0.012, "k", ax="y", n=18)
    for j in range(n):
        z = 0.1 + j * gz
        p.box([0, -0.02, z + 0.0175], [w, d - 0.04, 0.035], cm)
        for sx in (-w / 2 + 0.12, w / 2 - 0.12):
            if not pipes:
                p.box([sx, -0.01, z - 0.05], [0.025, d - 0.06, 0.1], brk)
        zt = z + 0.035
        if j == 1:
            _plates_up(p, -w / 2 + 0.04, w / 2 - 0.04, d / 2 - 0.08, zt, r=0.1, pitch=0.21)
        else:
            _plates_up(p, -w / 2 + 0.04, -0.06, d / 2 - 0.08, zt, r=0.1, pitch=0.21)
            for i, kind in enumerate(("plates", "bowls", "glasses") if j == 0 else ("glasses", "bowls", "glasses")):
                _stack(p, 0.06 + 0.2 * i, -0.02, zt, kind, j)
    if k == "traditional":
        p.rbox([0, d / 2 - 0.05, hb + 0.02], [w + 0.04, 0.1, 0.04], "w", r=0.01)
    if k == "artdeco":

        for j in range(n):
            p.box([0, -d / 2 - 0.001, 0.1 + j * gz + 0.0175], [w - 0.01, 0.006, 0.012], "m")
        p.rbox([0, d / 2 - 0.05, hb + 0.019], [w - 0.06, 0.1, 0.042], "w", r=0.012)
        p.box([0, d / 2 - 0.101, hb + 0.02], [w - 0.1, 0.006, 0.01], "m")
    return p


def wine_rack3(P, M, w=1.2, d=0.35, h=2.0, cols=8, rows=13):
    k = P.kit["kit"]
    p = core.Parts()
    _mats(p, P, M, ("w", "k", "m", "s", "h", "c", "lw", "i"))
    for i, c in enumerate(BOTTLES):
        p.mat(f"b{i}", rgb=list(c), rough=0.08)
    for i, c in enumerate(FOILS):
        p.mat(f"f{i}", rgb=B.rgb(c), rough=0.35, **({"metal": 0.8} if i == 1 else {}))
    cm = {"contemporary": "s", "industrial": "k", "rattan": "lw"}.get(k, "w")
    base = {"scandi": 0.12, "midcentury": 0.14, "rattan": 0.1}.get(k, 0.06)
    t = 0.04
    ztop = h - 0.04
    for sx in (-w / 2 + t / 2, w / 2 - t / 2):
        p.box([sx, 0, base + (ztop - base) / 2], [t, d, ztop - base], "c" if k == "rattan" else cm)
    p.box([0, 0, h - 0.02], [w, d, 0.04], "w" if k == "industrial" else cm)
    p.box([0, d / 2 - 0.006, (base + ztop) / 2], [w - 2 * t, 0.012, ztop - base], "i")
    iw, ih = w - 2 * t, ztop - base
    cw, ch = iw / cols, ih / rows
    lt = 0.016
    for j in range(1, cols):
        p.box([-iw / 2 + cw * j, -0.003, base + ih / 2], [lt, d - 0.024, ih], cm)
    for i in range(rows):
        p.box([0, -0.006, base + ch * i + lt / 2], [iw, d - 0.024, lt], cm)
    for i in range(rows):
        zc = base + ch * i + lt + 0.039
        for j in range(cols):
            x = -iw / 2 + cw * (j + 0.5)
            g, f = f"b{(3 * i + 5 * j) % 7 % 3}", f"f{(i + 2 * j) % 3}"
            p.cyl([x, 0.03, zc], 0.038, 0.21, g, ax="y", n=18)
            p.sph([x, -0.075, zc], 0.038, g, sc=(1, 0.55, 1))
            p.cyl([x, -0.115, zc], 0.014, 0.07, g, ax="y", n=12)
            p.cyl([x, -0.16, zc], 0.016, 0.03, f, ax="y", n=12)
    if k in ("scandi", "midcentury", "rattan"):
        kit3._legs(p, k, w, d, base, 0.05, "lw" if k == "rattan" else "w", r=0.022,
                   splay=P.kit.get("splay", 0.0) if k == "midcentury" else 0.0)
    elif k == "traditional":
        p.box([0, 0, base / 2], [w + 0.02, d + 0.012, base], "w")
        p.rbox([0, 0, h + 0.025], [w + 0.06, d + 0.04, 0.05], "w", r=0.012)
    elif k == "contemporary":
        p.box([0, 0, base / 2], [w - 0.06, d - 0.06, base], "h")
    elif k == "artdeco":
        _deco_trims(p, w, d, h, base, ztop)
    else:
        p.box([0, 0, base / 2], [w, d, base], "k")
    return p


PLEAT_W, PLEAT_A = 0.05, 0.5


def _pleats(p, pts, hz, drop):
    for i, (x, y, a, L) in enumerate(pts):
        o = 0.01 if i % 2 else 0.0
        h = drop - (0.012 if i % 2 else 0.0)
        p.box([round(x + o * math.sin(a), 4), round(y - o * math.cos(a), 4), round(hz - 0.002 - h / 2, 4)],
              [L * 1.18, 0.006, h], "cl", rz=round(a + (PLEAT_A if i % 2 else -PLEAT_A), 4))


def tablecloth3(M, shape, w, d, drop=None, col=None):
    drop = CLOTH_DROP if drop is None else drop
    p = core.Parts()
    p.mat("cl", **M.fabric(col or CLOTH, "cotton", 0.35))
    tt, e = 0.006, 0.015
    hz = drop + 0.062 if shape in ("rect", "square") else drop + 0.002
    pts = []
    if shape in ("rect", "square"):
        a, b = w / 2 + e, d / 2 + e
        p.rbox([0, 0, hz - tt / 2], [2 * a, 2 * b, tt], "cl", r=0.004)
        for (x0, y0, x1, y1) in ((-a, -b, a, -b), (a, -b, a, b), (a, b, -a, b), (-a, b, -a, -b)):
            L = math.hypot(x1 - x0, y1 - y0)
            n = max(2, round(L / PLEAT_W))
            ang = math.atan2(y1 - y0, x1 - x0)
            pts += [(x0 + (x1 - x0) * (i + 0.5) / n, y0 + (y1 - y0) * (i + 0.5) / n, ang, L / n) for i in range(n)]
        _pleats(p, pts, hz, drop)
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.cyl([sx * (a - 0.005), sy * (b - 0.005), (hz - 0.002) / 2], 0.035, hz - 0.002, "cl", r2=0.012,
                      n=16, sm=True)
        return p
    if shape == "round":
        R0 = w / 2 + e
        p.cyl([0, 0, hz - tt / 2], R0, tt, "cl", n=56)
        n = max(8, round(2 * PI * R0 / PLEAT_W))
        pts = [(R0 * math.cos(t), R0 * math.sin(t), t + PI / 2, 2 * PI * R0 / n)
               for t in (2 * PI * (i + 0.5) / n for i in range(n))]
        _pleats(p, pts, hz, drop)
        return p
    a, b = w / 2 + e, d / 2 + e
    p.sph([0, 0, hz - tt / 2], a, "cl", sc=(1.0, round(b / a, 5), round(tt / (2 * a), 5)), sm=True)
    per = PI * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))
    n = max(8, round(per / PLEAT_W))
    for i in range(n):
        t = 2 * PI * (i + 0.5) / n
        dx, dy = -a * math.sin(t), b * math.cos(t)
        pts.append((a * math.cos(t), b * math.sin(t), math.atan2(dy, dx), math.hypot(dx, dy) * 2 * PI / n))
    _pleats(p, pts, hz, drop)
    return p


def tablecloth3_it1(M, shape, w, d, drop=0.25):
    p = core.Parts()
    p.mat("cl", **M.fabric(CLOTH, "cotton", 0.35))
    hz = drop + 0.006
    if shape in ("rect", "square"):
        p.rbox([0, 0, hz / 2], [w + 0.03, d + 0.03, hz], "cl", r=0.008)
    elif shape == "round":
        p.cyl([0, 0, hz / 2], w / 2 + 0.04, hz, "cl", r2=w / 2 + 0.015, n=56, sm=True)
    else:
        a, b = w / 2, d / 2
        e2 = 1 - (b / a) ** 2
        k = 13
        for i in range(k):
            c = -a * e2 + 2 * a * e2 * i / (k - 1)
            rho = b * math.sqrt(max(0.0, 1 - c * c / (a * a * e2)))
            hi = hz - 0.0004 * abs(i - (k - 1) / 2)
            p.cyl([round(c, 4), 0, hi / 2], rho + 0.04, hi, "cl", r2=rho + 0.015, n=40, sm=True)
    return p


def setting3(M):
    p = core.Parts()
    p.mat("d", **M.ceramic(DISH[0]))
    p.mat("st", **M.metal("steel"))
    p.mat("gl", **GLASSWARE)
    p.cyl([0, 0, 0.007], 0.12, 0.014, "d", n=36)
    p.box([-0.15, -0.01, 0.0025], [0.02, 0.19, 0.005], "st")
    p.box([0.15, -0.01, 0.0025], [0.016, 0.21, 0.005], "st")
    gx, gy = 0.11, 0.12
    p.cyl([gx, gy, 0.002], 0.03, 0.004, "gl", n=20)
    p.cyl([gx, gy, 0.05], 0.004, 0.092, "gl", n=10)
    p.sph([gx, gy, 0.135], 0.038, "gl", sc=(1, 1, 1.3), sm=True)
    return p


def flowers3(M):
    p = core.Parts()
    p.mat("v", **M.ceramic("#efe9df"))
    p.mat("lf", rgb=B.rgb("#3f6b35"), rough=0.7)
    p.mat("lf2", rgb=B.rgb("#577f3e"), rough=0.7)
    for i, c in enumerate(FLOWERS):
        p.mat(f"fl{i}", rgb=B.rgb(c), rough=0.6)
    p.cyl([0, 0, 0.13], 0.075, 0.26, "v", r2=0.11, n=28, sm=True)
    p.cyl([0, 0, 0.3], 0.06, 0.12, "lf", n=16)
    cz, R0 = 0.32, 0.2
    for i in range(8):
        a = 2 * PI * (i + 0.5) / 8
        p.sph([0.19 * math.cos(a), 0.19 * math.sin(a), cz + 0.02], 0.07, "lf2" if i % 2 else "lf", sc=(1, 1, 0.45))
    n = 34
    for i in range(n):
        cth = 0.15 + 0.85 * (i + 0.5) / n
        sth = math.sqrt(1 - cth * cth)
        ph = i * 2.39996
        p.sph([round(R0 * sth * math.cos(ph), 4), round(R0 * sth * math.sin(ph), 4), round(cz + R0 * cth, 4)], 0.045,
              f"fl{i % len(FLOWERS)}", sm=True)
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
    p.box([0, -0.0225, 0.08], [0.09, 0.045, 0.16], "k")
    p.cyl([0, -0.1, 0.1], 0.008, 0.12, "k", ax="y")
    p.cyl([0, -0.19, 0.12], 0.075, 0.17, "e", r2=0.06, n=24)
    return p


def warm_floor_lamp(M, L, r=0.24):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("s", **M.emit(L.get("lamp_cct", 1900), L.get("shade_s", 2.0), B.rgb("#e2a65c")))
    p.mat("e", **M.emit(L.get("pool_cct", 2400), L.get("pool_s", 500.0), [1.0, 1.0, 1.0]))
    p.cyl([0, 0, 0.015], 0.19, 0.03, "k", n=24)
    p.cyl([0, 0, 0.88], 0.016, 1.7, "k")
    n, h, zc = 24, 0.42, 1.62
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        p.box([r * math.cos(a), r * math.sin(a), zc], [0.012, 2 * math.pi * r / n * 1.08, h], "s", rz=a)
    p.cyl([0, 0, 1.78], r - 0.04, 0.004, "e", n=28)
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
        x = min(max(-w / 2 + i * cw, -w / 2 + fw / 2), w / 2 - fw / 2)
        p.box([x, -0.012, h / 2], [fw, 0.016, h - 0.004], "r")
    for j in range(nz + 1):
        z = min(max(j * ch, fw / 2), h - fw / 2)
        p.box([0, -0.014, z], [w - 0.004, 0.016, fw], "r")
    return p


def feature_panels(R):
    if (R.P.feature or {}).get("panels3") != "wood":
        return
    p = raised_panels({"acg": "acg:Wood049", "tile": [0.8, 0.8], "rough": 0.45}, R.W - 0.01, R.H - 0.006)
    R.put(R.proc_wall(p, "feature_panels", "wall_panel", 2, R.W / 2, z=0.003, gap=0.002, layer="skin",
                      placement="wall_mounted"))


def floor3(R):
    F = R.P.kind["floor3"][2]
    W, D = R.W, R.D
    if F.get("checker3"):
        mat = {"pat": {"kind": "checker", "cols": [[0.93, 0.92, 0.9], [0.07, 0.07, 0.08]], "tile": [2.0, 2.0], "n": 4},
               "rough": 0.12}
        R.put(R.proc(B.floor_skin(mat, W - 0.02, D - 0.02), "floor_checker", "floor_skin", W / 2, D / 2, 0.0,
                     layer="floor"))
    if F.get("terra3"):
        mat = {"pat": {"kind": "mosaic", "cols": [B.rgb(c) for c in TERRACOTTA], "tile": [1.2, 1.2], "n": 4, "seed": 5},
               "rough": 0.85}
        R.put(R.proc(B.floor_skin(mat, W - 0.02, D - 0.02), "floor_tiles", "floor_skin", W / 2, D / 2, 0.0,
                     layer="floor"))


def storage(R):
    P, M = R.P, R.M
    kind = P.kind["dr_storage"][2]["kind"]
    s = R.W - STORE_X
    if kind == "sideboard":
        return R.put(R.proc_wall(_coat(sideboard3(P, M), P, M, "store"), "sideboard", "sideboard", 2, s, gap=WALL2_GAP))
    if kind == "glass":
        return R.put(R.proc_wall(_coat(glass_cabinet3(P, M), P, M, "store"), "display_cabinet", "cabinet", 2, s,
                                 gap=WALL2_GAP))
    if kind == "plates":
        return R.put(R.proc_wall(_coat(plate_shelves3(P, M), P, M, "store"), "plate_shelves", "shelf", 2, s, z=0.95,
                                 gap=0.003, placement="wall_mounted"))
    return R.put(R.proc_wall(_coat(wine_rack3(P, M), P, M, "store"), "wine_rack", "wine_rack", 2, s, gap=WALL2_GAP))


def seating(R, arr, tv, shape, w, d, pose):
    P, M = R.P, R.M
    plan = seat_plan(arr, tv)
    places = []
    for side, (kind, n) in plan.items():
        offs = _offsets(side, n, shape, w, d)
        places += [(side, u, i, n) for i, u in enumerate(offs)]
        if kind == "chair":
            for u in offs:
                x, y, a = _w(pose, *_side_xy(side, u, _half(side, w, d) + GAP + CHAIR_D / 2), SEAT_YAW[side])
                R.put(R.proc(chair3(P, M), "chair", "chair", x, y, a))
        elif kind == "bench":
            x, y, a = _w(pose, *_side_xy(side, 0.0, _half(side, w, d) + GAP + BENCH_D / 2), SEAT_YAW[side])
            R.put(R.proc(bench3(P, M, BENCH_LEN[tv]), "bench", "bench", x, y, a))
    tx, ty, _ = pose
    if arr == "corner":
        x0, x1 = BQ_WALL3, tx + w / 2 + 0.03
        b2 = R.put(R.proc(banquette3(P, M, x1 - x0, plan["N"][1], ends=("L", "R"), c0=BQ_D, top=BQ_TOP_W2),
                          "banquette", "bench", (x0 + x1) / 2, R.D - WALL2_GAP - BQ_D / 2, 0.0))
        y0, y1 = ty - d / 2 - 0.03, R.D - WALL2_GAP - BQ_D
        R.put(R.proc(banquette3(P, M, y1 - y0, plan["W"][1], ends=("L",)), "banquette", "bench",
                     BQ_WALL3 + BQ_D / 2, (y0 + y1) / 2, PI / 2, **({"nest": [b2["id"]]} if b2 else {})))
    elif arr == "window":
        L = WIN_BQ[1] - WIN_BQ[0]
        n = max(plan["N"][1], round(L / BQ_CUSHION))
        R.put(R.proc(banquette3(P, M, L, n, ends=("L", "R")), "banquette", "bench",
                     BQ_WALL3 + BQ_D / 2, (WIN_BQ[0] + WIN_BQ[1]) / 2, PI / 2))
    return places


def table_setting(R, table, places, shape, w, d, pose):
    P, M = R.P, R.M
    sp = P.kind["dr_setting"][2]
    kind = sp["kind"]
    prm = any(k in sp for k in SETTING_VALUES)
    if table is None or (kind == "bare" and not prm):
        return
    if prm:
        return _setting_params(R, table, places, shape, w, d, pose, sp)
    tid = table["id"]
    if kind == "cloth":
        cl = tablecloth3(M, shape, w, d)
        R.put(R.proc(cl, "tablecloth", "tablecloth", pose[0], pose[1], pose[2], TABLE_H + 0.007 - cl.bbox()[1][2],
                     nest=[tid]))
    elif kind == "flowers":
        R.put(R.proc(flowers3(M), "flower_vase", "vase", pose[0], pose[1], 0.0, TABLE_H, on=tid, placement="on_top"))
    else:
        _place_settings(R, tid, places, shape, w, d, pose, TABLE_H)


def _place_settings(R, tid, places, shape, w, d, pose, z, even=False, **kw):
    M = R.M
    for side, u, i, n in places:
        if shape == "round":
            nx, ny = NORMAL[side]


            sp = min(ROUND_SPREAD, 2 * PI / (4 * n)) if even else ROUND_SPREAD
            a = math.atan2(ny, nx) + (i - (n - 1) / 2) * sp
            rr = w / 2 - SET_IN[shape][0]
            lx, ly = rr * math.cos(a), rr * math.sin(a)
            lyaw = math.atan2(lx, -ly)
        else:
            lx, ly = _side_xy(side, u, _edge(shape, side, u, w, d) - SET_IN[shape][side in ("E", "W")])
            lyaw = SEAT_YAW[side] + PI
        x, y, a = _w(pose, lx, ly, lyaw)
        R.put(R.proc(setting3(M), "place_setting", "tableware", x, y, a, z, on=tid, placement="on_top", **kw))


def _setting_params(R, table, places, shape, w, d, pose, sp):
    M = R.M
    tid, hx = table["id"], sp.get("hex")
    z, kw = TABLE_H, {}
    if sp.get("cloth", "none") != "none":
        cl = tablecloth3(M, shape, w, d, col=hx if sp["cloth"] == "colour" else None)
        co = R.put(R.proc(cl, "tablecloth", "tablecloth", pose[0], pose[1], pose[2], TABLE_H + 0.007 - cl.bbox()[1][2],
                          nest=[tid]))
        if co is not None:
            z, kw = TABLE_H + 0.007, {"nest": [co["id"]]}
    c = sp.get("centre", "none")
    if c == "flowers":
        R.put(R.proc(flowers3(M), "flower_vase", "vase", pose[0], pose[1], 0.0, z, on=tid, placement="on_top", **kw))
    elif c != "none":
        R.put(R.proc(_centre3(M, c, hx), "centrepiece", "vase" if c == "vase" else "tabletop_decor", pose[0],
                     pose[1], 0.0, z, on=tid, placement="on_top", **kw))
    if sp.get("places") == "all":
        _place_settings(R, tid, places, shape, w, d, pose, z, even=True, **kw)


def _centre3(M, kind, hx=None):
    p = core.Parts()
    p.mat("lf", rgb=B.rgb("#4f7a43"), rough=0.7)
    p.mat("gl", **GLASSWARE)
    if kind == "vase":
        p.mat("v", **(M.ceramic(hx) if hx else GLASSWARE))
        p.cyl([0, 0, 0.12], 0.05, 0.24, "v", r2=0.065, n=24, sm=True)
        p.cyl([0, 0, 0.37], 0.005, 0.3, "lf", n=8)
        for i in range(7):
            a = i * 2.4
            p.sph([round(0.045 * math.cos(a), 4), round(0.045 * math.sin(a), 4), 0.3 + 0.03 * i], 0.035, "lf",
                  sc=(1, 0.5, 0.3))
    elif kind == "candles":
        p.mat("wx", **M.ceramic(hx or "#f3ecdc"))
        p.mat("fl", **M.emit(1900, 6.0, [1.0, 0.8, 0.5]))
        for (x, y, h) in ((-0.13, 0.0, 0.2), (0.0, 0.05, 0.14), (0.13, -0.02, 0.17)):
            p.cyl([x, y, 0.006], 0.058, 0.012, "gl", n=24)
            p.cyl([x, y, 0.012 + h / 2], 0.042, h, "wx", n=24, sm=True)
            p.sph([x, y, 0.012 + h + 0.016], 0.009, "fl", sc=(1, 1, 2))
    elif kind == "bowl":
        p.mat("b", **M.ceramic("#f4f1ea"))
        light = hx is None or sum(core.hex2rgb(hx)) / 3 > 0.85
        cols = ("#e8892b", "#f1c84a", "#8fbf4a") if light else (hx, hx, hx)
        for i, c in enumerate(cols):
            p.mat(f"fr{i}", rgb=B.rgb(c), rough=0.45)
        p.sph([0, 0, 0.06], 0.17, "b", sc=(1, 1, 0.35), sm=True)
        for i in range(7):
            a = 2 * PI * i / 7
            r = 0.0 if i == 0 else 0.085
            p.sph([round(r * math.cos(a), 4), round(r * math.sin(a), 4), 0.11 + (0.03 if i == 0 else 0.0)], 0.045,
                  f"fr{i % 3}", sm=True)
    elif kind == "carafe":
        p.mat("lq", **({"rgb": B.rgb(hx), "rough": 0.1, "trans": 0.5} if hx else
                       {"rgb": [0.85, 0.92, 0.95], "rough": 0.05, "trans": 0.8}))
        p.cyl([0, 0, 0.11], 0.07, 0.22, "gl", n=28, sm=True)
        p.cyl([0, 0, 0.26], 0.025, 0.08, "gl", n=16)
        p.cyl([0, 0, 0.075], 0.064, 0.14, "lq", n=28)
    else:
        p.mat("bk", **M.paint("#1a1a1a", 0.4))
        p.mat("au", **({"rgb": B.rgb(hx), "metal": 1.0, "rough": 0.25} if hx else M.metal("brass")))
        p.cyl([0, 0, 0.02], 0.07, 0.04, "bk", n=24)
        p.sph([0, 0, 0.15], 0.08, "au", sc=(1, 0.6, 1.4), sm=True)
    return p


def _post(R, room):
    P, M = R.P, R.M
    fx = P.fx_kinds
    L = P.light
    cct = P.lighting["ceiling_cct_K"]
    tx, ty, yaw = R.pose3
    if "dr_chandelier" in fx:
        p = B.chandelier(M, "brass", True, **CHANDELIER)
        lo, hi = p.bbox()
        R.put(R.proc(p, "chandelier", "ceiling_lamp", tx, ty, 0.0, R.H - (hi[2] - lo[2]) - 0.005, layer="ceiling",
                     placement="ceiling"))
    if "dr_pendants" in fx:
        sp = getattr(R, "psp3", None) or PENDANT_SP[R.tv3]
        drop = R.H - 0.005 - PENDANT_Z0 - (2 * PENDANT_R + 0.09)
        for u in (-sp, 0.0, sp):
            x, y, _ = _w(R.pose3, u, 0.0)
            p = globe_pendant(M, cct, drop=drop, r=PENDANT_R, s=L.get("globe_s", 9.0))
            lo, hi = p.bbox()
            R.put(R.proc(p, "pendant", "ceiling_lamp", x, y, 0.0, R.H - (hi[2] - lo[2]) - 0.005, layer="ceiling",
                         placement="ceiling"))
    if "dr_sconces" in fx:
        for (w, s, z) in SCONCES:
            R.put(R.proc_wall(sconce3(M, cct), "sconce", "wall_lamp", w, s, z=z, gap=0.003, placement="wall_mounted"))
    if "dr_floor_lamps" in fx:
        cam = view.EyeCam(R.sh)
        n = 0
        spots = [(x, y, 0.24) for (x, y) in LAMP_SPOTS]
        bq = getattr(R, "banq3", None)
        if LAMP_GROUP and (bq == "corner" if bq is not None else P.kind["dr_seating"][2]["p"] == "corner"):


            x_end, x_st = tx + getattr(R, "hx3", TABLE_DIMS[R.tv3][0] / 2) + 0.03, STORE_X - 0.75
            g = ((x_end + x_st) / 2, R.D - 0.38, min(0.24, (x_st - x_end) / 2 - 0.016))
            spots = [g, spots[3], spots[0], spots[2], spots[1]]
        for (x, y, r) in spots:
            if n >= N_FLOOR_LAMPS:
                break
            if r < 0.2:
                continue
            o = R.proc(warm_floor_lamp(M, L, r=r), "standing_lamp", "lamp_floor", x, y, 0.0)
            if R.conflict(o) or cam.occludes(o)[0]:
                continue
            R.put(o)
            n += 1


def dining_room(R):
    hints(R)
    P, M = R.P, R.M
    R.front_fill3 = lambda _R: None
    R.plant_spots, R.lamp_spots, R.vase_spots3 = [], [], []
    R.art_wall3, R.art_span3 = 2, (0.4, 2.4)
    R.curtain_extra3 = CURTAIN_EXTRA


    R.sheer_closed3 = True


    P.metal = "black"
    floor3(R)
    feature_panels(R)


    raw = P.kind["dr_seating"][2]
    PL.place(R, SPACE, raw, raw["p"])
    R.post3 = _post


def _schema_arrange(R):
    P, M = R.P, R.M
    storage(R)
    tv = P.kind["dr_table"][1]
    shape = P.kind["dr_table"][2]["shape"]
    w, d = TABLE_DIMS[tv]
    arr = P.kind["dr_seating"][2]["p"]
    pose = table_pose(R.D, arr, w, d)
    R.pose3, R.tv3 = pose, tv
    R.focus = [(pose[0], pose[1])]
    table = R.put(R.proc(table3(P, M, shape, w, d), "dining_table", "dining_table", *pose))
    places = seating(R, arr, tv, shape, w, d, pose)
    table_setting(R, table, places, shape, w, d, pose)


SEAT_VALUES = {
    "place": ("centre", "window", "back", "corner"),
    "orient": ("across", "along"),
    "banq": ("none", "corner", "window", "back"),
    "long": ("chairs", "bench", "benches"),
    "ends": ("chairs", "none"),
    "gap": ("standard", "wide"),
}
SEAT_KEYS = tuple(SEAT_VALUES)
SEAT_GEO = SEAT_KEYS
SEAT_PRESET = {
    "chairs": dict(place="centre", orient="across", banq="none", long="chairs", ends="chairs", gap="standard"),
    "bench": dict(place="centre", orient="across", banq="none", long="bench", ends="chairs", gap="standard"),
    "corner": dict(place="corner", orient="across", banq="corner", long="chairs", ends="chairs", gap="standard"),
    "window": dict(place="window", orient="along", banq="window", long="chairs", ends="chairs", gap="standard"),
}
TABLE_VALUES = {"shape": ("rect", "oval", "round", "square"), "size": ("small", "medium", "large"),
                "top": ("kit", "glass", "stone", "walnut")}
SIZE_DIMS = {("rect", "small"): (1.4, 0.9), ("rect", "medium"): (1.8, 0.95), ("rect", "large"): (2.4, 1.0),
             ("oval", "small"): (1.6, 1.0), ("oval", "medium"): (2.0, 1.1), ("oval", "large"): (2.4, 1.2),
             ("round", "small"): (1.0, 1.0), ("round", "medium"): (1.2, 1.2), ("round", "large"): (1.5, 1.5),
             ("square", "small"): (0.9, 0.9), ("square", "medium"): (1.2, 1.2), ("square", "large"): (1.5, 1.5)}


STORE_VALUES = {"kind": ("sideboard", "glass", "plates", "wine", "hutch", "open", "builtin"),
                "width": ("narrow", "standard", "wide"), "spot": ("right", "middle", "left"),
                "finish": ("style", "painted")}
STORE_W = {"sideboard": 1.5, "glass": 1.1, "plates": 1.3, "wine": 1.2, "hutch": 1.5, "open": 1.1, "builtin": None}
STORE_D = {"sideboard": 0.45, "glass": 0.45, "plates": 0.26, "wine": 0.35, "hutch": 0.45, "open": 0.45,
           "builtin": 0.6}
WIDTH_DR = {"narrow": 0.8, "wide": 2.0}
SPOT_X = {"right": STORE_X, "middle": 2.8, "left": 1.2}
SETTING_VALUES = {"cloth": ("none", "white", "colour"), "places": ("none", "all"),
                  "centre": ("none", "flowers", "vase", "candles", "bowl", "carafe", "sculpture")}
STYLE_VALUES = {"seat3": ("fixed", "hex"), "coat3": ("no", "chairs", "all")}
PLACE_WALLS = {"centre": (), "window": (3,), "back": (2,), "corner": (2, 3)}
BANQ_WALLS = {"none": (), "corner": (2, 3), "window": (3,), "back": (2,)}
WALL_T = 0.15
WIDE_GAP = 0.3
COAT_KEYS = ("w", "s", "k", "c", "lw", "f", "l")


def _coat(p, P, M, piece):
    if piece == "paint":
        hx, coat = P.kind["dr_storage"][2].get("hex"), "all"
    else:
        hx, coat = P.kit.get("hex"), P.kit.get("coat3")
    if not hx:
        return p
    if piece != "paint" and P.kit.get("seat3") == "hex" and "u" in p.mats:
        p.mat("u", **M.fabric(hx, P.kind["uphol"][2]["kind"], 0.5))
    if coat == "all" or (coat == "chairs" and piece == "seat"):
        for key in COAT_KEYS:
            if key in p.mats:
                p.mat(key, **M.paint(hx, 0.35))
    return p


def _wn(side, yaw):
    nx, ny = NORMAL[side]
    c, s = math.cos(yaw), math.sin(yaw)
    return c * nx - s * ny, s * nx + c * ny


def _facing(side, yaw):
    nx, ny = _wn(side, yaw)
    if abs(nx) > abs(ny):
        return 1 if nx > 0 else 3
    return 2 if ny > 0 else 0


def _n_long(shape, w):
    if shape == "rect":
        return max(1, int((w - 0.2) / 0.6 + 1e-9))
    if shape == "oval":
        return max(1, int(0.75 * w / 0.6 + 1e-9))
    return 1 if w < 1.4 else 2


def _bench_len(shape, w):
    return {"rect": w - 0.2, "oval": 0.75 * w, "round": w * 1.1 / 1.2, "square": w * 0.85 / 1.2}[shape]


def _table_spec(P):
    tp, tv = P.kind["dr_table"][2], P.kind["dr_table"][1]
    if "size" in tp:
        w, d = SIZE_DIMS[(tp["shape"], tp["size"])]
        return tp["shape"], w, d, tp.get("top", "kit")
    w, d = TABLE_DIMS[tv]
    return tp["shape"], w, d, "kit"


def _top_mat(P, M, top):
    if top == "glass":
        return kmats(P, M)["glass"]
    if top == "stone":
        return M.paint(P.kind["dr_table"][2].get("hex") or "#ebe7df", 0.18)
    if top == "walnut":
        keep = P.kit
        try:
            P.kit = dict(KIT_DR["Mid-Century Modern"], name="Mid-Century Modern")
            return kmats(P, M)["wood"]
        finally:
            P.kit = keep
    return None


def _checked(R, cam, o, name, curtain=True):
    PL.clear_keepouts(R, o)
    if curtain:
        f = PL.hard_fails(R, cam, o, name, parts=True)
    else:
        f = [f"{name}:eye_near"] if PL.eye_near(cam, o) < PL.EYE_MIN_D else []
    o2 = R.put(o)
    return f + ([] if o2 is not None else [name]), o2


def _general(R, lp, preset=None):
    P, M = R.P, R.M
    cam = view.EyeCam(R.sh)
    shape, w, d, top = _table_spec(P)
    yaw = 0.0 if lp["orient"] == "across" else PI / 2
    gap = GAP if lp["gap"] == "standard" else WIDE_GAP
    hx, hy = (w / 2, d / 2) if lp["orient"] == "across" else (d / 2, w / 2)
    walls, bq = PLACE_WALLS[lp["place"]], BANQ_WALLS[lp["banq"]]
    kinds = {}
    for side in ("N", "S", "E", "W"):
        fw = _facing(side, yaw)
        if fw in walls:
            kinds[side] = "banq" if fw in bq else "wall"
        elif side in ("N", "S"):
            kinds[side] = "chair"
        else:
            kinds[side] = "chair" if lp["ends"] == "chairs" else "none"
    x, y = (TABLE_C[0], WINDOW_YC) if lp["place"] == "window" else TABLE_C
    for side, kd in kinds.items():
        fw = _facing(side, yaw)
        if kd == "banq" and fw == 3:
            x = BQ_WALL3 + BQ_D + GAP + hx
        elif kd == "banq" and fw == 2:
            y = R.D - WALL2_GAP - BQ_D - GAP - hy
        elif kd == "wall" and fw == 3:
            x = WALL_T + hx
        elif kd == "wall" and fw == 2:
            y = R.D - WALL_T - hy
    pose = (x, y, yaw)
    open_long = [s for s in ("N", "S") if kinds[s] == "chair"]
    if lp["long"] != "chairs" and open_long:
        cx, cy = cam.o[0] - x, cam.o[1] - y
        open_long.sort(key=lambda s: -(_wn(s, yaw)[0] * cx + _wn(s, yaw)[1] * cy))
        for s in open_long[:1] if lp["long"] == "bench" else open_long:
            kinds[s] = "bench"
    small = shape in ("round", "square")
    nl = _n_long(shape, w)
    nplace = {s: 2 if small and kinds[s] in ("bench", "banq") else (nl if s in ("N", "S") or small else 1)
              for s in kinds}
    fails, places = [], []
    f, table = _checked(R, cam, R.proc(table3(P, M, shape, w, d, top=_top_mat(P, M, top)), "dining_table",
                                       "dining_table", *pose), "table")
    fails += f
    if table is None:
        return fails
    for side in ("N", "S", "E", "W"):
        kd, n = kinds[side], nplace[side]
        if kd in ("none", "wall"):
            continue
        offs = _offsets(side, n, shape, w, d)
        places += [(side, u, i, n) for i, u in enumerate(offs)]
        if kd == "chair":
            for u in offs:
                ox, oy, oa = _w(pose, *_side_xy(side, u, _half(side, w, d) + gap + CHAIR_D / 2), SEAT_YAW[side])
                fails += _checked(R, cam, R.proc(chair3(P, M), "chair", "chair", ox, oy, oa), "chair")[0]
        elif kd == "bench":
            ox, oy, oa = _w(pose, *_side_xy(side, 0.0, _half(side, w, d) + gap + BENCH_D / 2), SEAT_YAW[side])
            fails += _checked(R, cam, R.proc(bench3(P, M, _bench_len(shape, w)), "bench", "bench", ox, oy, oa),
                              "bench")[0]
    n_of = {_facing(s, yaw): nplace[s] for s in kinds if kinds[s] == "banq"}
    if lp["banq"] == "corner":
        x0, x1 = BQ_WALL3, x + hx + 0.03
        f, b2 = _checked(R, cam, R.proc(banquette3(P, M, x1 - x0, n_of[2], ends=("L", "R"), c0=BQ_D, top=BQ_TOP_W2),
                                        "banquette", "bench", (x0 + x1) / 2, R.D - WALL2_GAP - BQ_D / 2, 0.0),
                         "banquette", curtain=False)
        y0, y1 = y - hy - 0.03, R.D - WALL2_GAP - BQ_D
        fails += f + _checked(R, cam, R.proc(banquette3(P, M, y1 - y0, n_of[3], ends=("L",)), "banquette", "bench",
                                             BQ_WALL3 + BQ_D / 2, (y0 + y1) / 2, PI / 2,
                                             **({"nest": [b2["id"]]} if b2 else {})), "banquette", curtain=False)[0]
    elif lp["banq"] == "window":
        L = WIN_BQ[1] - WIN_BQ[0]
        fails += _checked(R, cam, R.proc(banquette3(P, M, L, max(n_of[3], round(L / BQ_CUSHION)), ends=("L", "R")),
                                         "banquette", "bench", BQ_WALL3 + BQ_D / 2, (WIN_BQ[0] + WIN_BQ[1]) / 2,
                                         PI / 2), "banquette", curtain=False)[0]
    elif lp["banq"] == "back":
        x0, x1 = max(0.05, x - hx - 0.3), min(R.W - 0.05, x + hx + 0.3)
        fails += _checked(R, cam, R.proc(banquette3(P, M, x1 - x0, n_of[2], ends=("L", "R"), top=BQ_TOP_W2),
                                         "banquette", "bench", (x0 + x1) / 2, R.D - WALL2_GAP - BQ_D / 2, 0.0),
                          "banquette", curtain=False)[0]
    fails += _storage_params(R, cam)
    table_setting(R, table, places, shape, w, d, pose)
    tv = P.kind["dr_table"][1]
    R.pose3, R.tv3, R.hx3, R.banq3 = pose, tv, hx, lp["banq"]
    R.psp3 = PENDANT_SP[tv] * w / TABLE_DIMS[tv][0]
    R.focus = [(x, y)]
    if preset is not None:
        R.meta3 = {"seat_preset": preset, "placed": dict(lp), "fails_final": fails}
    return fails


def _storage_params(R, cam):
    P, M = R.P, R.M
    sp = P.kind["dr_storage"][2]
    kind, width = sp.get("kind", "sideboard"), sp.get("width", "standard")
    target = R.W - SPOT_X[sp.get("spot", "right")]
    rs = PL.runs(R, 2, STORE_D[kind])
    if kind == "builtin":
        fit = rs
    else:
        wd = STORE_W[kind] if width == "standard" else WIDTH_DR[width]
        fit = [r for r in rs if r[1] - r[0] >= wd - 1e-9]
    if not fit:
        return ["storage"]
    a, b = min(fit, key=lambda r: (round(max(0.0, r[0] - target, target - r[1]), 2), -round(r[1] - r[0], 2)))
    if kind == "builtin":
        wd = b - a - 0.02 if width == "standard" else min(WIDTH_DR[width], b - a - 0.02)
    s = min(max(target, a + wd / 2), b - wd / 2)
    paint = sp.get("finish") == "painted"

    def fin(p):
        p = _coat(p, P, M, "store")
        return _coat(p, P, M, "paint") if paint else p
    if kind == "sideboard":
        objs = [R.proc_wall(fin(sideboard3(P, M, w=wd)), "sideboard", "sideboard", 2, s, gap=WALL2_GAP)]
    elif kind == "glass":
        objs = [R.proc_wall(fin(glass_cabinet3(P, M, w=wd)), "display_cabinet", "cabinet", 2, s, gap=WALL2_GAP)]
    elif kind == "open":
        objs = [R.proc_wall(fin(glass_cabinet3(P, M, w=wd, doors=False)), "dish_dresser", "cabinet", 2, s,
                            gap=WALL2_GAP)]
    elif kind == "plates":
        objs = [R.proc_wall(fin(plate_shelves3(P, M, w=wd)), "plate_shelves", "shelf", 2, s, z=0.95, gap=0.003,
                            placement="wall_mounted")]
    elif kind == "wine":
        objs = [R.proc_wall(fin(wine_rack3(P, M, w=wd, cols=max(3, round(8 * wd / 1.2)))), "wine_rack", "wine_rack",
                            2, s, gap=WALL2_GAP)]
    elif kind == "hutch":
        objs = [R.proc_wall(fin(sideboard3(P, M, w=wd)), "hutch_base", "sideboard", 2, s, gap=WALL2_GAP),
                R.proc_wall(fin(plate_shelves3(P, M, w=wd, n=2)), "hutch_shelves", "shelf", 2, s, z=1.12, gap=0.003,
                            placement="wall_mounted")]
    else:
        front = M.paint(sp["hex"], 0.35) if paint and sp.get("hex") else kmats(P, M)["wood"]
        objs = [R.proc_wall(fin(B.wardrobe(M, wd, R.H - 0.04, front)), "built_in_cabinets", "cabinet", 2, s,
                            gap=0.005)]
    fails = []
    for o in objs:
        fails += _checked(R, cam, o, "storage")[0]
    return fails


def _arrange(R, lp, preset=None):
    P = R.P
    if preset is not None and "size" not in P.kind["dr_table"][2] and "spot" not in P.kind["dr_storage"][2]:
        _schema_arrange(R)
        return []
    return _general(R, lp, preset)


def _consistent(lp) -> bool:
    if lp["banq"] != "none" and lp["banq"] != lp["place"]:
        return False
    if lp["banq"] == "window" and lp["orient"] != "along":
        return False
    return not (lp["banq"] == "back" and lp["orient"] != "across")


SPACE = PL.LayoutSpace(values=SEAT_VALUES, geo_keys=SEAT_GEO, presets=SEAT_PRESET, arrange=_arrange,
                       consistent=_consistent, keep=("curtain_extra3", "sheer_closed3"),
                       kinds=("banq", "long"),
                       counts=("ends",))


def diversity_plans():
    seats = [dict(zip(SEAT_KEYS, c)) for c in itertools.product(*SEAT_VALUES.values())]
    stores = [(k, "standard", "right") for k in STORE_VALUES["kind"]] + \
        [("sideboard", "standard", s) for s in ("middle", "left")]
    out = []
    for lp in (s for s in seats if _consistent(s)):
        for shape, size in itertools.product(TABLE_VALUES["shape"], TABLE_VALUES["size"]):
            for kind, width, spot in stores:
                plan = {"seating_arrangement": {"label": "p", "base": "Chairs All Around",
                                                "override": dict(lp, strict=True)},
                        "table_shape": {"label": "t", "base": "Long Rectangular Table",
                                        "override": {"shape": shape, "size": size, "top": "kit"}},
                        "storage_solution": {"label": "s", "base": "Low Sideboard",
                                             "override": {"kind": kind, "width": width, "spot": spot,
                                                          "finish": "style"}}}
                out.append((plan, {"place/banq": f"{lp['place']}/{lp['banq']}", "table": f"{shape}/{size}",
                                   "storage_kind": kind}))
    return out


BUILDERS3[ROOM] = dining_room
