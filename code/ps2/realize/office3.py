from __future__ import annotations

import itertools
import math

from . import build as B, core, kit3, param_layout as PL, spec3, view
from .library3 import (KIT_LIB, LIGHT_LIB, banker_lamp, builtin_run, coffee_table3, desk3, feature_panels,
                       office_chair3, side_table3)
from .living3 import BUILDERS3, _slats
from .rooms import PI, hints
from .waiting_room3 import _base, _mats_into, chair3, fixed_asset, round_table3, stool3

ROOM = "office"


SHELL = dict(W=5.4, D=4.4, H=2.8, door=(0, 4.3, 0.9), windows=[(2, 1.1, 1.1, 0.8, 1.5), (2, 2.7, 1.1, 0.8, 1.5)])
CURTAIN_EXTRA = 0.3
STORE_Y = (0.9, 3.3)
DESK_X = 3.7
EXEC_DIMS = (1.8, 0.85, 0.76)
EXEC_XY = (DESK_X, 2.55)
L_MAIN = (1.6, 0.7)
L_RET = (0.55, 1.0)
L_H = 0.75
L_MAIN_XY = (DESK_X, 3.1)
TWIN_DIMS = (1.3, 0.65, 0.75)
N_TWIN = 2
TWIN_Y = 2.75
TWIN_CHAIR = 0.3
STAND_DIMS = (1.4, 0.7, 1.08)
STAND_XY = (DESK_X, 2.5)
STOOL_DIMS = (0.4, 0.75)
N_FILING = 4
FILING_DIMS = (0.47, 0.6, 1.32)
N_FILE_DRAWERS = 4
SHELF_UNITS, SHELF_PITCH, SHELF_D = 4, 0.82, 0.36
CUBE_GRID, CUBE_CELL, CUBE_D = (4, 3), 0.4, 0.4
CUBE_EMPTY = ((3, 2), (1, 1))
CREDENZA_DIMS = (1.8, 0.45, 0.75)
N_CREDENZA_DOORS = 4
MEET_R, MEET_H, N_MEET_CHAIRS, MEET_XY = 0.55, 0.75, 4, (1.72, 2.45)
SOFA_DIMS, SOFA_XY = (1.55, 0.84), (1.5, 3.6)
COFFEE_DIMS, COFFEE_XY = (1.0, 0.55, 0.42), (1.5, 2.6)
ARM_XY, ARM_YAW = (0.8, 3.78), 0.3
ARM_SIDE = (0.62, -0.05)
N_PAINTINGS, N_PHOTOS = 2, 6
WHITEBOARD_DIMS, PINBOARD_DIMS = (1.2, 0.9), (0.95, 0.75)
Z1 = (0.05, 1.33)
Z2 = (3.36, 4.35)


LAMP_SPOTS = [(4.4, 3.78)]
PLANT_SPOTS = [(2.96, 3.72), (2.5, 3.72), (0.42, 3.98)]

PLANT_W = 0.44
HANG_SPOTS = [(0.85, 3.98), (0.42, 3.55)]
N_FLOOR_PLANTS, N_HANG_PLANTS, N_TOP_PLANTS = 2, 2, 6
PLANT_SHELF = ((1, 3), (3, 4))
TOP_PLANT_MAX_H = 0.45


BINDER_COLS = ["#1f2a44", "#262626", "#8a1f1f", "#5b6770", "#e9e6df", "#2d5a3d"]
BOX_COLS = ["#8a8f96", "#2f4058", "#b89a6a", "#e4e0d6"]
MARKER_COLS = ["#1d4ed8", "#c62828", "#1b1b1b", "#2e7d32"]
NOTE_COLS = ["#f4d03f", "#f5a3c0", "#8ecae6", "#a7d98b", "#f7f4ea", "#f6a04d"]
BRIGHT = [["#e63946", "#f4a261", "#2a9d8f", "#1d3557"], ["#ffb703", "#219ebc", "#fb8500", "#023047"]]
GREYS = [["#bdbdbd", "#f0f0f0", "#4a4a4a", "#ffffff"], ["#9e9e9e", "#e0e0e0", "#2e2e2e", "#f5f5f5"],
         ["#cfcfcf", "#fafafa", "#616161", "#e8e8e8"]]

core.SHELLS[ROOM] = SHELL
core.RENDER_ROOM_TYPE[ROOM] = "office"


NIGHT = spec3.NIGHT
KIT_OF = {k: dict(v) for k, v in KIT_LIB.items()}
WALL_OF = dict(spec3.WALL)
FEATURE_OF = {"Plain Paint": None,
              "Exposed Brick": dict(spec3.FEATURE["Exposed Brick"]),
              "Wood Slats": dict(slats3="acg:Wood048"),
              "Fabric Panels": dict(panels3="fabric"),
              "Raw Concrete": dict(spec3.FEATURE["Raw Concrete"])}
FLOOR_OF = {"Wide Plank Hardwood": dict(surface="acg:WoodFloor051"),
            "Herringbone Parquet": dict(surface="acg:WoodFloor034"),
            "Carpet Tiles": dict(surface="acg:Carpet004", carpet3=True),
            "Polished Concrete": dict(surface="acg:Concrete030"),
            "Cork Tiles": dict(surface="acg:Cork002")}


def _lv(d, **kw):
    o = dict(d, **kw)
    o["fx"] = list(o["fx"])
    return o


LIGHT_OF = {
    "Bright Daylight": _lv(spec3.LIGHT3["Bright Daylight"], hdri="reading_room"),
    "Cool Bright Overhead": _lv(spec3.LIGHT3["Cool Bright Overhead"]),

    "Warm Lamp Glow": _lv(spec3.LIGHT3["Warm Lamp Glow"], fx=["table_lamps", "floor_lamp"]),
    "Green Banker's Lamps": _lv(LIGHT_LIB["Green Banker's Lamps"]),
    "Hidden Cove Glow": _lv(spec3.LIGHT3["Hidden Cove Glow"]),
}
DESK_OF = {"Executive Desk": dict(kind="exec"), "L-Shaped Desk": dict(kind="l"),
           "Twin Facing Desks": dict(kind="twin"), "Standing Desk": dict(kind="stand")}
STORE_OF = {"Filing Cabinets": dict(kind="filing"), "Floor-to-Ceiling Bookshelves": dict(kind="shelves"),
            "Cube Shelving": dict(kind="cubes"), "Low Credenza": dict(kind="credenza")}
SEAT_OF = {"Meeting Table": dict(kind="meeting"), "Lounge Sofa": dict(kind="sofa"),
           "Reading Armchair": dict(kind="armchair"), "No Extra Seating": dict(kind="none")}
WINDOW_OF = {"Sheer Curtains": dict(spec3.WINDOW3["Sheer Curtains"]),
             "Linen Side Panels": dict(spec3.WINDOW3["Linen Side Panels"]),
             "Venetian Blinds": dict(spec3.WINDOW3["Venetian Blinds"]),
             "Blackout Roller Blind": dict(kind="none", roller3=True),
             "Wooden Shutters": dict(spec3.WINDOW3["Wooden Shutters"])}
DECOR_OF = {"Bare Surfaces": dict(theme="bare", n=0, art=0, cats={}, bare=True),
            "Indoor Plants": dict(theme="of_plants", n=0, art=0, cats={}),
            "Abstract Paintings": dict(theme="of_abstract", n=0, art=0, cats={}),
            "Whiteboard & Pinboard": dict(theme="of_boards", n=0, art=0, cats={}),
            "Framed Photographs": dict(theme="of_photos", n=0, art=0, cats={})}
UPH_OF = dict(spec3.UPH_FIXED)
FIXED_METAL = "black"


spec3.SPEC[ROOM] = {
    "wall_color": ("wallcol", WALL_OF),
    "feature_wall": ("fwall", FEATURE_OF),
    "flooring_type": ("floor3", FLOOR_OF),
    "lighting_scheme": ("light3", LIGHT_OF),
    "furniture_style": ("fstyle", KIT_OF),
    "desk_type": ("odesk3", DESK_OF),
    "storage_solution": ("ostore3", STORE_OF),
    "seating_area": ("oseat3", SEAT_OF),
    "window_treatment": ("window3", WINDOW_OF),
    "decor_theme": ("decor3", DECOR_OF),
}
spec3.JEV_ALIAS[ROOM] = {}
spec3.ROOM_FIXED[ROOM] = {"uphol": ("Fixed", UPH_OF)}
spec3.EXPOSURE[ROOM] = 0.0
spec3.FEATURE_WALL_IDX[ROOM] = 2


OWN_BASES = {
    "feature_wall": ("feature", "formwork", "feature_slats", "feature_panels"),
    "flooring_type": ("floor_cover", "floor_gloss"),
    "lighting_scheme": ("table_lamp", "floor_lamp", "banker_lamp", "downlight", "cove"),
    "desk_type": ("desk", "desk_chair", "stool"),
    "storage_solution": ("file_cabinet", "builtin_shelf", "cube_shelf", "credenza", "cabinet"),
    "seating_area": ("meeting_table", "meeting_chair", "sofa", "coffee_table", "armchair", "footstool", "side_table"),
    "window_treatment": ("sheer", "curtain", "blinds", "shutters", "roller_blind"),
    "decor_theme": ("art", "whiteboard", "pinboard", "photo", "plant", "top_plant", "hanging_plant"),
}
OWN_BASES["furniture_style"] = OWN_BASES["desk_type"] + OWN_BASES["storage_solution"] + OWN_BASES["seating_area"]


def _fin(k):
    return {"contemporary": "s", "industrial": "k"}.get(k, "w")


def _pull(p, k, x, y, z, side=-1, vertical=False):
    yy = y + side * 0.012
    if k in ("scandi", "traditional"):
        p.sph([x, yy, z], 0.014, "w" if k == "scandi" else "m", sm=True)
    elif vertical:
        p.box([x, yy, z], [0.014, 0.014, 0.12], "m")
    else:
        p.box([x, yy, z], [0.12, 0.014, 0.016], "st" if k == "industrial" else "m")


def _leg1(p, k, x, y, h, m="w", r=0.022, splay=0.0, ox=0.0, oy=0.0):
    if k == "midcentury" and splay:
        kit3.splay_leg(p, x, y, h, r * 1.35, r * 0.7, ox * splay * h, oy * splay * h, m)
    elif k in ("scandi", "midcentury"):
        p.cyl([x, y, h / 2], r * 0.75, h, m, r2=r * 1.35, n=16, sm=True)
    elif k == "traditional":
        p.cyl([x, y, h * 0.12], r * 1.5, h * 0.24, m, n=16, sm=True)
        p.sph([x, y, h * 0.36], r * 2.0, m, sm=True)
        p.cyl([x, y, h * 0.66], r * 1.1, h * 0.52, m, r2=r * 1.6, n=16, sm=True)
    elif k == "industrial":
        p.box([x, y, h / 2], [0.04, 0.04, h], m)
    elif k == "contemporary":
        p.cyl([x, y, h / 2], 0.014, h, m, n=12)
    else:
        p.cyl([x, y, h / 2 + 0.02], 0.016, h - 0.04, m, r2=0.028, n=16, sm=True)
        p.cyl([x, y, 0.02], 0.021, 0.04, "m", n=16)


def _put(R, parts, base, typ, x, y, yaw, z=0.0, top=False, **kw):
    o = R.put(R.proc(parts, base, typ, x, y, yaw, z, **kw))
    if o is not None and top:
        R.tops.append(dict(R.top_of(o), id=o["id"]))
    return o


def _slot(o, lx, ly, w, d, z):
    dx, dy = B.rot(lx, ly, o["yaw"])
    return {"id": o["id"], "x": round(o["x"] + dx, 4), "y": round(o["y"] + dy, 4), "yaw": o["yaw"], "w": w, "d": d,
            "z": z}


def exec_desk3(P, M, w=EXEC_DIMS[0], d=EXEC_DIMS[1], h=EXEC_DIMS[2]):
    k = P.kit["kit"]
    p = core.Parts()
    _mats_into(p, P, M)
    p.mat("st", **M.metal("steel"))
    p.mat("gp", **{"rgb": [0.03, 0.03, 0.03], "rough": 0.9})
    fm = _fin(k)
    pan = "w" if k == "industrial" else fm
    tt = {"industrial": 0.06, "traditional": 0.045, "contemporary": 0.02}.get(k, 0.04)
    lift = {"scandi": 0.13, "midcentury": 0.17}.get(k, 0.0)
    plinth = 0.08 if k in ("traditional", "artdeco", "contemporary") else 0.0
    zb, zt = lift + plinth, h - tt + 0.003
    bw, bd, pw = w - 0.06, d - 0.08, 0.46
    if k == "contemporary":
        p.box([0, 0, h - tt / 2], [w, d, tt], "g")
    elif k == "artdeco":
        p.rbox([0, 0, h - tt / 2], [w, d, tt], "w", r=0.03)
        p.box([0, -d / 2 - 0.002, h - tt / 2], [w - 0.08, 0.006, tt * 0.5], "m")
    elif k == "traditional":
        p.rbox([0, 0, h - tt / 2], [w, d, tt], "w", r=0.012)
        p.rbox([0, 0, h - tt - 0.006], [w - 0.03, d - 0.03, 0.016], "w", r=0.006)
    else:
        p.rbox([0, 0, h - tt / 2], [w, d, tt], "w", r=0.022 if k == "scandi" else 0.008)
    for sx in (-1, 1):
        x = sx * (bw / 2 - pw / 2)
        if k == "artdeco":
            p.rbox([x, 0, (zb + zt) / 2], [pw, bd, zt - zb], pan, r=0.04)
        else:
            p.box([x, 0, (zb + zt) / 2], [pw, bd, zt - zb], pan)
        fh = (zt - zb - 0.05) / 3
        for j in range(3):
            z = zb + 0.025 + fh * (j + 0.5)
            p.box([x, bd / 2 + 0.006, z], [pw - 0.04, 0.012, fh - 0.02], "k" if k == "industrial" else fm)
            _pull(p, k, x, bd / 2 + 0.012, z, +1)
    cw = bw - 2 * pw + 0.02
    p.box([0, -bd / 2 + 0.04, (zb + zt) / 2], [cw, 0.03, zt - zb], pan)
    if k == "traditional":
        p.box([0, 0, plinth / 2], [bw + 0.02, bd + 0.02, plinth], "w")
        for x, fw in ((-(bw / 2 - pw / 2), pw - 0.08), (0.0, cw - 0.1), (bw / 2 - pw / 2, pw - 0.08)):
            yf = -bd / 2 - 0.006 if x else -bd / 2 + 0.025 - 0.006
            p.box([x, yf, (zb + zt) / 2], [fw, 0.012, zt - zb - 0.1], "w")
        p.sph([0, -bd / 2 + 0.01, zt - 0.07], 0.016, "m", sm=True)
    elif k == "artdeco":
        p.rbox([0, 0, plinth / 2], [bw - 0.1, bd - 0.1, plinth], "w", r=0.02)
        p.box([0, -bd / 2 + 0.048, plinth / 2], [bw - 0.14, 0.004, 0.012], "m")
        for z in (zb + 0.12, zt - 0.1):
            for x, fw, yf in ((-(bw / 2 - pw / 2), pw - 0.06, -bd / 2), (0.0, cw - 0.02, -bd / 2 + 0.025),
                              (bw / 2 - pw / 2, pw - 0.06, -bd / 2)):
                p.box([x, yf - 0.003, z], [fw, 0.006, 0.016], "m")
    elif k == "contemporary":
        p.box([0, 0, plinth / 2], [bw - 0.08, bd - 0.08, plinth], "m")
        p.box([0, -bd / 2 - 0.003, zt - 0.03], [bw - 0.02, 0.006, 0.012], "m")
    elif k == "industrial":
        for x in (-bw / 2, -bw / 2 + pw, bw / 2 - pw, bw / 2):
            for y in (-bd / 2, bd / 2):
                p.box([x, y, (zt + 0.0) / 2], [0.035, 0.035, zt], "k")
        for z in (0.04, zt - 0.02):
            p.box([0, -bd / 2 - 0.002, z], [bw + 0.03, 0.03, 0.035], "k")
        for x in (-(bw / 2 - pw / 2), bw / 2 - pw / 2):
            p.box([x, -bd / 2 - 0.004, (zb + zt) / 2], [0.03, 0.008, zt - 0.1], "k")
    else:
        for x0 in (-(bw / 2 - pw / 2), bw / 2 - pw / 2):
            for lx in (x0 - pw / 2 + 0.06, x0 + pw / 2 - 0.06):
                for ly in (-bd / 2 + 0.06, bd / 2 - 0.06):
                    _leg1(p, k, lx, ly, lift + 0.004, "w", 0.022, 0.12, 1 if lx > 0 else -1, 1 if ly > 0 else -1)
        if k == "midcentury":
            for i in range(5):
                p.box([-cw / 2 + cw * (i + 1) / 6, -bd / 2 + 0.024, (zb + zt) / 2], [0.008, 0.004, zt - zb - 0.06],
                      "gp")
    return p


def _desk_frame(p, k, pts, h, tt):
    if k == "artdeco":
        return
    for (x, y) in pts:
        lg = {"industrial": "k", "contemporary": "m"}.get(k, "w")
        _leg1(p, k, x, y, h - tt + 0.004, lg, 0.024, 0.08, 1 if x > 0 else -1, 1 if y > 0 else -1)


def l_desk3(P, M):
    (wm, dm), (wr, lr), h = L_MAIN, L_RET, L_H
    k = P.kit["kit"]
    p = core.Parts()
    _mats_into(p, P, M)
    p.mat("st", **M.metal("steel"))
    fm = _fin(k)
    tt = {"industrial": 0.05, "contemporary": 0.02}.get(k, 0.04)
    top = "g" if k == "contemporary" else "w"
    rx, ry = -wm / 2 + wr / 2, -dm / 2 - lr / 2
    if k == "artdeco":
        p.rbox([0, 0, h - tt / 2], [wm, dm, tt], "w", r=0.03)
        p.rbox([rx, ry, h - tt / 2], [wr, lr, tt], "w", r=0.03)
        for (cx, cy, sx, sy) in ((0, -dm / 2 - 0.002, wm - 0.62, 0.006), (rx + wr / 2 + 0.002, ry, 0.006, lr - 0.06)):
            p.box([cx, cy, h - tt / 2], [sx, sy, tt * 0.5], "m")

        p.rbox([wm / 2 - 0.04, 0, (h - tt) / 2 + 0.002], [0.08, dm - 0.04, h - tt], "w", r=0.035)
        p.rbox([rx, -dm / 2 - lr + 0.04, (h - tt) / 2 + 0.002], [wr - 0.04, 0.08, h - tt], "w", r=0.035)
        for z in (0.12, h - tt - 0.1):
            p.box([wm / 2 - 0.04, -dm / 2 + 0.018, z], [0.084, 0.006, 0.016], "m")
            p.box([rx, -dm / 2 - lr + 0.038, z], [wr - 0.06, 0.084, 0.016], "m")
        p.rbox([-wm / 2 + 0.04, 0.0, (h - tt) / 2 + 0.002], [0.08, dm - 0.04, h - tt], "w", r=0.035)
    else:
        p.rbox([0, 0, h - tt / 2], [wm, dm, tt], top, r=0.02 if k == "scandi" else 0.006)
        p.rbox([rx, ry, h - tt / 2], [wr, lr, tt], top, r=0.02 if k == "scandi" else 0.006)
        i = 0.06
        pts = [(wm / 2 - i, -dm / 2 + i), (wm / 2 - i, dm / 2 - i), (-wm / 2 + i, dm / 2 - i),
               (-wm / 2 + wr - i, -dm / 2 - i)]
        _desk_frame(p, k, pts, h, tt)
        if k == "traditional":
            p.box([0, 0, h - tt - 0.05], [wm - 0.1, dm - 0.1, 0.1], "w")
            p.box([rx, ry, h - tt - 0.05], [wr - 0.1, lr - 0.06, 0.1], "w")
            p.rbox([0, 0, h - tt - 0.006], [wm - 0.02, dm - 0.02, 0.014], "w", r=0.005)
        elif k == "industrial":
            p.box([wm / 2 - 0.06, 0, 0.16], [0.03, dm - 0.12, 0.03], "k")
            p.box([0, dm / 2 - 0.06, 0.16], [wm - 0.12, 0.03, 0.03], "k")
            p.box([0, -dm / 2 + 0.02, h - tt - 0.025], [wm - 0.1, 0.03, 0.05], "k")
        elif k == "contemporary":
            p.box([0, 0, h - tt - 0.03], [wm - 0.12, 0.1, 0.06], "s")

    uw, ud, uh = wr - 0.06, 0.5, h - tt - 0.02
    uy = -dm / 2 - lr + 0.04 + ud / 2 + (0.06 if k == "artdeco" else 0.0)
    p.box([rx, uy, uh / 2 + 0.002], [uw, ud, uh], "k" if k == "industrial" else fm)
    fh = (uh - 0.06) / 3
    for j in range(3):
        z = 0.03 + fh * (j + 0.5)
        p.box([rx + uw / 2 + 0.006, uy, z], [0.012, ud - 0.04, fh - 0.02], "k" if k == "industrial" else fm)
        if k in ("scandi", "traditional"):
            p.sph([rx + uw / 2 + 0.024, uy, z], 0.014, "w" if k == "scandi" else "m", sm=True)
        else:
            p.box([rx + uw / 2 + 0.019, uy, z], [0.014, 0.12, 0.016], "st" if k == "industrial" else "m")
    return p


def stand_desk3(P, M, w=STAND_DIMS[0], d=STAND_DIMS[1], h=STAND_DIMS[2]):
    k = P.kit["kit"]
    p = core.Parts()
    _mats_into(p, P, M)
    tt = {"industrial": 0.05, "contemporary": 0.02}.get(k, 0.04)
    top = "g" if k == "contemporary" else "w"
    if k == "artdeco":
        p.rbox([0, 0, h - tt / 2], [w, d, tt], "w", r=0.03)
        p.box([0, -d / 2 - 0.002, h - tt / 2], [w - 0.06, 0.006, tt * 0.5], "m")
        for sx in (-1, 1):
            p.rbox([sx * (w / 2 - 0.05), 0, (h - tt) / 2 + 0.002], [0.07, d - 0.06, h - tt], "w", r=0.03)
            for z in (0.15, h - tt - 0.15):
                p.box([sx * (w / 2 - 0.05), -d / 2 + 0.028, z], [0.074, 0.006, 0.016], "m")
        p.cyl([0, -d / 2 + 0.12, 0.25], 0.014, w - 0.16, "m", ax="x", n=14)
        return p
    p.rbox([0, 0, h - tt / 2], [w, d, tt], top, r=0.02 if k == "scandi" else 0.006)
    if k == "contemporary":
        for sx in (-1, 1):
            x = sx * (w / 2 - 0.14)
            p.box([x, 0, (h - tt) / 2 + 0.01], [0.07, 0.05, h - tt - 0.02], "m")
            p.box([x, 0, 0.015], [0.07, d - 0.06, 0.03], "m")
        p.box([0, 0, h - tt - 0.03], [w - 0.2, 0.12, 0.06], "s")
        p.cyl([0, -0.12, 0.25], 0.012, w - 0.3, "m", ax="x", n=12)
        return p
    i = 0.06
    pts = [(sx * (w / 2 - i), sy * (d / 2 - i)) for sx in (-1, 1) for sy in (-1, 1)]
    _desk_frame(p, k, pts, h, tt)
    sm = {"industrial": "k"}.get(k, "w")
    for sx in (-1, 1):
        p.box([sx * (w / 2 - i), 0, 0.3], [0.03, d - 2 * i, 0.03], sm)
    p.box([0, -d / 2 + i, 0.25], [w - 2 * i, 0.03, 0.03], "m" if k != "industrial" else "k")
    if k == "traditional":
        p.box([0, 0, h - tt - 0.05], [w - 0.1, d - 0.1, 0.1], "w")
        p.rbox([0, 0, h - tt - 0.006], [w - 0.02, d - 0.02, 0.014], "w", r=0.005)
        p.box([0, 0, 0.2], [w - 0.14, d - 0.14, 0.025], "w")
    elif k == "industrial":
        p.box([0, d / 2 - i, 0.3], [w - 2 * i, 0.03, 0.03], "k")
    return p


def tall_stool3(P, M, s=STOOL_DIMS[0], h=STOOL_DIMS[1]):
    k = P.kit["kit"]
    p = core.Parts()
    _mats_into(p, P, M)
    _base(p, k, s, s, h - 0.08, ft=0.04)
    p.rbox([0, 0, h - 0.04 + 0.003], [s + 0.02, s + 0.02, 0.08], "u", r=0.035)
    q = s / 2 - 0.07
    fr = "k" if k == "industrial" else "m"
    for a in range(4):
        x, y = (0, q) if a % 2 == 0 else (q, 0)
        x, y = (x, y) if a < 2 else (-x, -y)
        p.box([x, y, 0.28], [2 * q if a % 2 == 0 else 0.02, 0.02 if a % 2 == 0 else 2 * q, 0.02], fr)
    return p


def desks(R, kind=None):
    P, M = R.P, R.M
    kind = kind or P.kind["odesk3"][2]["kind"]
    lamps, deco = [], []
    if kind == "exec":
        w, d, h = EXEC_DIMS
        o = _put(R, exec_desk3(P, M), "desk", "desk", EXEC_XY[0], EXEC_XY[1], 0.0, top=True)
        if o is not None:
            lamps += [_slot(o, -0.3 * w, -0.06, 0.3, 0.3, h), _slot(o, 0.3 * w, -0.06, 0.3, 0.3, h)]
            deco.append(_slot(o, 0.0, 0.12, 0.28, 0.28, h))
        _put(R, office_chair3(P, M), "desk_chair", "office_chair", EXEC_XY[0], EXEC_XY[1] + d / 2 + 0.45, 0.0)
    elif kind == "l":
        (wm, dm), (wr, lr) = L_MAIN, L_RET
        x0, y0 = L_MAIN_XY
        parts = l_desk3(P, M)
        lo, hi = parts.bbox()
        o = R.put(R.proc(parts, "desk", "desk", x0 + (lo[0] + hi[0]) / 2, y0 + (lo[1] + hi[1]) / 2, 0.0))
        nest = {}
        if o is not None:
            cx, cy = x0 - o["x"], y0 - o["y"]
            rx, ry = cx - wm / 2 + wr / 2, cy - dm / 2 - lr / 2
            R.tops.append(_slot(o, cx, cy, wm - 0.08, dm - 0.08, L_H))
            lamps += [_slot(o, cx + 0.3 * wm, cy + 0.05, 0.3, 0.3, L_H), _slot(o, rx, ry + 0.15, 0.3, 0.3, L_H)]
            deco.append(_slot(o, rx, ry - 0.28, 0.28, 0.28, L_H))
            nest = {"nest": [o["id"]]}
        _put(R, office_chair3(P, M), "desk_chair", "office_chair", x0 + 0.3, y0 - dm / 2 - 0.5, PI, **nest)
    elif kind == "twin":
        w, d, h = TWIN_DIMS
        lo, hi = desk3(P, M, w, d, h).bbox()
        bd = hi[1] - lo[1]
        for i, (y, yaw) in enumerate(((TWIN_Y - bd / 2, 0.0), (TWIN_Y + bd / 2, PI))[:N_TWIN]):
            o = _put(R, desk3(P, M, w, d, h), "desk", "desk", DESK_X, y, yaw, top=True)
            if o is not None:
                lamps.append(_slot(o, -0.3 * w, 0.1, 0.3, 0.3, h))
                deco.append(_slot(o, 0.3 * w, 0.1, 0.28, 0.28, h))
            cy = y - bd / 2 - TWIN_CHAIR if i == 0 else y + bd / 2 + TWIN_CHAIR
            _put(R, office_chair3(P, M), "desk_chair", "office_chair", DESK_X, cy, PI if i == 0 else 0.0)
    elif kind == "writing":

        w, d, h = WRITING_DIMS
        o = _put(R, desk3(P, M, w, d, h), "desk", "desk", DESK_X, WRITING_Y, PI, top=True)
        if o is not None:
            lamps += [_slot(o, -0.3 * w, 0.1, 0.3, 0.3, h), _slot(o, 0.3 * w, 0.1, 0.3, 0.3, h)]
            deco.append(_slot(o, 0.0, 0.12, 0.28, 0.28, h))
        _put(R, office_chair3(P, M), "desk_chair", "office_chair", DESK_X, WRITING_Y + d / 2 + 0.45, 0.0)
    else:
        w, d, h = STAND_DIMS
        o = _put(R, stand_desk3(P, M), "desk", "desk", STAND_XY[0], STAND_XY[1], 0.0, top=True)
        if o is not None:
            lamps += [_slot(o, -0.3 * w, 0.08, 0.3, 0.3, h), _slot(o, 0.3 * w, 0.08, 0.3, 0.3, h)]
            deco.append(_slot(o, 0.0, 0.1, 0.28, 0.28, h))
        _put(R, tall_stool3(P, M), "stool", "stool", STAND_XY[0] - 0.3, STAND_XY[1] - d / 2 - 0.42, 0.0)
    R.lamp_slots3, R.deco_slots3 = lamps, deco


def filing3(P, M, w=FILING_DIMS[0], d=FILING_DIMS[1], h=FILING_DIMS[2], n=N_FILE_DRAWERS):
    k = P.kit["kit"]
    p = core.Parts()
    _mats_into(p, P, M)
    p.mat("st", **M.metal("steel"))
    p.mat("gp", **{"rgb": [0.03, 0.03, 0.03], "rough": 0.9})
    p.mat("lb", **M.paint("#f2efe6", 0.6))
    fm = _fin(k)
    lift = {"scandi": 0.1, "midcentury": 0.14}.get(k, 0.0)
    pl = 0.07 if k in ("traditional", "artdeco", "contemporary", "industrial") else 0.0
    zb = lift + pl
    crown = 0.04 if k in ("traditional", "industrial") else 0.0
    hb = h - zb - crown
    p.box([0, 0.004, zb + hb / 2], [w, d - 0.008, hb], fm)
    p.box([0, -d / 2 - 0.0015, zb + hb / 2], [w - 0.03, 0.002, hb - 0.03], "gp")
    fh = (hb - 0.03) / n
    for j in range(n):
        z = zb + 0.015 + fh * (j + 0.5)
        p.box([0, -d / 2 - 0.009, z], [w - 0.03, 0.012, fh - 0.012], fm)
        _pull(p, k, 0, -d / 2 - 0.015, z + fh * 0.18)
        p.box([0, -d / 2 - 0.016, z + fh * 0.34], [0.09, 0.002, 0.035], "lb")
        p.box([0, -d / 2 - 0.017, z + fh * 0.34], [0.1, 0.002, 0.004], "st" if k != "artdeco" else "m")
    if k == "traditional":
        p.box([0, 0.004, pl / 2], [w + 0.02, d + 0.01, pl], "w")
        p.rbox([0, 0.002, h - crown / 2], [w + 0.03, d + 0.02, crown], "w", r=0.01)
    elif k == "industrial":
        p.box([0, 0.004, pl / 2], [w - 0.04, d - 0.05, pl], "k")
        p.box([0, 0.0, h - crown / 2], [w + 0.016, d + 0.012, crown], "w")
    elif k == "artdeco":
        p.rbox([0, 0.004, pl / 2], [w - 0.03, d - 0.04, pl], "w", r=0.015)
        p.box([0, -d / 2 + 0.01, pl - 0.008], [w - 0.03, 0.006, 0.012], "m")
        for sx in (-w / 2 + 0.005, w / 2 - 0.005):
            p.box([sx, -d / 2 - 0.004, zb + hb / 2], [0.01, 0.006, hb - 0.004], "m")
    elif k == "contemporary":
        p.box([0, 0.004, pl / 2], [w - 0.04, d - 0.05, pl], "m")
    else:
        for sx in (-1, 1):
            for sy in (-1, 1):
                _leg1(p, k, sx * (w / 2 - 0.05), sy * (d / 2 - 0.06), lift + 0.004, "w", 0.02, 0.12, sx, sy)
    return p


def cube3(P, M, cols=CUBE_GRID[0], rows=CUBE_GRID[1], cell=CUBE_CELL, d=CUBE_D, seed=0):
    k = P.kit["kit"]
    p = core.Parts()
    X = _mats_into(p, P, M)
    for i, c in enumerate(BOX_COLS):
        p.mat(f"bx{i}", **M.fabric(c, "cotton", 0.4))
    for i, c in enumerate(BINDER_COLS):
        p.mat(f"bd{i}", **M.paint(c, 0.55))
    p.mat("lb", **M.paint("#f2efe6", 0.6))
    fm = _fin(k)
    t = 0.022 if k != "industrial" else 0.016
    lift = {"scandi": 0.1, "midcentury": 0.14}.get(k, 0.0)
    pl = 0.06 if k in ("traditional", "artdeco", "contemporary") else 0.0
    zb = lift + pl
    w, h = cols * cell + t, rows * cell + t
    for i in range(cols + 1):
        p.box([-w / 2 + t / 2 + i * cell, 0, zb + h / 2], [t, d, h], fm)
    for j in range(rows + 1):
        p.box([0, 0, zb + t / 2 + j * cell], [w, d, t], fm if (k != "industrial" or j < rows) else "w")
    p.box([0, d / 2 - 0.006, zb + h / 2], [w - 0.004, 0.012, h - 0.004], fm if k != "industrial" else "w")
    if k == "industrial":
        p.box([0, 0, zb + h + 0.017], [w + 0.02, d + 0.01, 0.034], "w")
    r = B.rnd("office_cubes", seed)
    empty = set(CUBE_EMPTY)
    for i in range(cols):
        for j in range(rows):
            if (i, j) in empty:
                continue
            x0 = -w / 2 + t + i * cell
            z0 = zb + t + j * cell
            inner = cell - t
            if (i + j) % 2 == 0:
                p.box([x0 + inner / 2, -0.01, z0 + (inner - 0.04) / 2], [inner - 0.04, d - 0.06, inner - 0.04],
                      f"bx{(i + 2 * j) % len(BOX_COLS)}")
                p.box([x0 + inner / 2, -d / 2 + 0.019, z0 + inner * 0.72], [0.09, 0.002, 0.03], "k")
            else:
                x = x0 + 0.012
                c = r.randrange(len(BINDER_COLS))
                while x + 0.06 < x0 + inner - 0.01:
                    bt = 0.055 + 0.012 * r.random()
                    bh = min(inner - 0.03, 0.31)
                    p.box([x + bt / 2, -d / 2 + 0.02 + 0.13, z0 + bh / 2], [bt, 0.26, bh], f"bd{c % len(BINDER_COLS)}")
                    p.box([x + bt / 2, -d / 2 + 0.019, z0 + bh * 0.62], [bt * 0.6, 0.002, 0.07], "lb")
                    x += bt + 0.003
                    c += 1
    if k == "traditional":
        p.box([0, 0, pl / 2], [w + 0.02, d + 0.01, pl], "w")
        p.rbox([0, -0.002, zb + h + 0.02], [w + 0.04, d + 0.025, 0.04], "w", r=0.01)
    elif k == "artdeco":
        p.rbox([0, 0, pl / 2], [w - 0.04, d - 0.04, pl], "w", r=0.015)
        p.box([0, -d / 2 - 0.002, zb + h - t / 2], [w - 0.01, 0.006, 0.012], "m")
        p.box([0, -d / 2 - 0.002, zb + t / 2], [w - 0.01, 0.006, 0.012], "m")
    elif k == "contemporary":
        p.box([0, 0, pl / 2], [w - 0.06, d - 0.06, pl], "m")
    elif k in ("scandi", "midcentury"):
        for sx in (-1, 1):
            for sy in (-1, 1):
                _leg1(p, k, sx * (w / 2 - 0.06), sy * (d / 2 - 0.06), lift + 0.004, "w", 0.02, 0.12, sx, sy)
    del X
    return p


def credenza3(P, M, w=CREDENZA_DIMS[0], d=CREDENZA_DIMS[1], h=CREDENZA_DIMS[2], n=N_CREDENZA_DOORS):
    k = P.kit["kit"]
    if k in ("scandi", "midcentury", "traditional", "contemporary"):
        return kit3.sideboard(P, M, w, d, h)
    p = core.Parts()
    X = _mats_into(p, P, M)
    p.mat("st", **M.metal("steel"))
    p.mat("gp", **{"rgb": [0.03, 0.03, 0.03], "rough": 0.9})
    if k == "industrial":
        for sx in (-w / 2 + 0.02, w / 2 - 0.02):
            for sy in (-d / 2 + 0.02, d / 2 - 0.02):
                p.box([sx, sy, h / 2], [0.04, 0.04, h], "k")
        p.box([0, 0, h - 0.02], [w, d, 0.04], "w")
        p.box([0, 0, 0.1], [w - 0.04, d - 0.04, 0.03], "k")
        p.box([0, 0.01, (0.115 + h - 0.04) / 2], [w - 0.08, d - 0.06, h - 0.155], "w")
        fw = (w - 0.1) / n
        for i in range(n):
            x = -w / 2 + 0.05 + fw * (i + 0.5)
            p.box([x, -d / 2 + 0.025, (0.115 + h - 0.04) / 2], [fw - 0.012, 0.012, h - 0.17], "w")
            p.box([x + (fw / 2 - 0.05) * (1 if i % 2 else -1), -d / 2 + 0.012, h * 0.55], [0.014, 0.014, 0.14], "st")
        for z in (0.115, h - 0.045):
            p.box([0, -d / 2 + 0.014, z], [w - 0.06, 0.012, 0.025], "k")
        return p

    pl = 0.1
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
    del X
    return p


def _binder_rows(run, n, pitch, h, d, k):
    hu = h - (0.07 if k in ("traditional", "artdeco") else 0.0)
    ns = max(2, round(hu / 0.36))
    t = 0.025
    levels = [0.08 + (hu - 0.08 - t) * i / ns for i in range(ns + 1)]
    for i, c in enumerate(BINDER_COLS):
        run.mat(f"bd{i}", **{"rgb": B.rgb(c), "rough": 0.55})
    run.mat("lb", **{"rgb": B.rgb("#f2efe6"), "rough": 0.6})
    r = B.rnd("office_binders", n, pitch)

    def books_out(x0, x1, zb):
        run.parts = [q for q in run.parts if not (str(q["m"]).startswith("bk") and q["m"] != "bkp" and
                                                  x0 - 0.01 <= q["c"][0] <= x1 + 0.01 and
                                                  abs(q["c"][2] - q["s"][2] / 2 - zb) < 0.003)]
    for u in range(n):
        x0 = -n * pitch / 2 + pitch * u + 0.03
        x1 = x0 + pitch - 0.06
        for lv in ((1, 4), (2, 5), (3, 1), (5, 2))[u % 4]:
            if lv >= ns:
                continue
            zb = levels[lv] + t
            books_out(x0, x1, zb)
            bh = min(levels[lv + 1] - zb - 0.03, 0.3)
            x, c = x0, r.randrange(len(BINDER_COLS))
            while x + 0.07 < x1:
                bt = 0.058 + 0.014 * r.random()
                run.box([x + bt / 2, -d / 2 + 0.03 + 0.125, zb + bh / 2], [bt, 0.25, bh], f"bd{c % len(BINDER_COLS)}")
                run.box([x + bt / 2, -d / 2 + 0.029, zb + bh * 0.6], [bt * 0.6, 0.002, 0.075], "lb")
                x += bt + 0.002
                c += 1 + (r.random() < 0.3)
    slots = []
    for (u, lv) in PLANT_SHELF:
        if u >= n or lv >= ns:
            continue
        xm = -n * pitch / 2 + pitch * (u + 0.5)
        zb = levels[lv] + t
        books_out(xm, xm + pitch / 2, zb)
        slots.append((xm + pitch / 4 - 0.01, -d / 2 + 0.16, zb, pitch / 2 - 0.08))
    return run, slots


def storage(R, kind=None):
    P, M, D, H = R.P, R.M, R.D, R.H
    kind = kind or P.kind["ostore3"][2]["kind"]
    yc = sum(STORE_Y) / 2
    R.store_tops3 = []
    if kind == "filing":
        w, d, h = FILING_DIMS
        lo, hi = filing3(P, M).bbox()
        pitch = hi[0] - lo[0] + 0.008
        for i in range(N_FILING):
            y = yc + (i - (N_FILING - 1) / 2) * pitch
            o = R.put(R.proc_wall(filing3(P, M), "file_cabinet", "file_cabinet", 3, D - y, gap=0.02))
            if o is not None and i in (0, 2):
                R.store_tops3.append(dict(R.top_of(o, inset=0.08), id=o["id"], z=h))
    elif kind == "shelves":
        L = SHELF_UNITS * SHELF_PITCH
        run, slots = _binder_rows(builtin_run(P, M, SHELF_UNITS, SHELF_PITCH, H - 0.1, SHELF_D), SHELF_UNITS,
                                  SHELF_PITCH, H - 0.1, SHELF_D, P.kit["kit"])
        lo, hi = run.bbox()
        o = R.put(R.proc_wall(run, "builtin_shelf", "bookshelf", 3, D - STORE_Y[1] + L / 2 + 0.002, gap=0.004))
        if o is not None:
            for (x, y, z, w) in slots:
                R.store_tops3.append(_slot(o, x - (lo[0] + hi[0]) / 2, y - (lo[1] + hi[1]) / 2, w, 0.2, z) |
                                     {"hmax": 0.24})
    elif kind == "cubes":
        parts = cube3(P, M, seed=P.seed)
        lo, hi = parts.bbox()
        o = R.put(R.proc_wall(parts, "cube_shelf", "storage", 3, D - yc, gap=0.02))
        if o is not None:
            cols, rows = CUBE_GRID
            t = 0.022 if P.kit["kit"] != "industrial" else 0.016
            w = cols * CUBE_CELL + t
            zb = {"scandi": 0.1, "midcentury": 0.14}.get(P.kit["kit"], 0.0) + \
                (0.06 if P.kit["kit"] in ("traditional", "artdeco", "contemporary") else 0.0)
            for (i, j) in CUBE_EMPTY:
                x = -w / 2 + t + i * CUBE_CELL + (CUBE_CELL - t) / 2
                R.store_tops3.append(_slot(o, x - (lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, CUBE_CELL - 0.06, 0.25,
                                           zb + t + j * CUBE_CELL) | {"hmax": CUBE_CELL - t - 0.03})
    else:
        w, d, h = CREDENZA_DIMS
        o = R.put(R.proc_wall(credenza3(P, M), "credenza", "sideboard", 3, D - yc, gap=0.02))
        if o is not None:
            for fx in (-0.3, 0.3):
                R.store_tops3.append(_slot(o, fx * w, 0.0, 0.3, 0.3, o["size"][2]))


def seating(R, kind=None):
    P, M = R.P, R.M
    kind = kind or P.kind["oseat3"][2]["kind"]
    R.seat_tops3 = []
    if kind == "meeting":
        cx, cy = MEET_XY
        tb = _put(R, round_table3(P, M, MEET_R, MEET_H), "meeting_table", "table", cx, cy, 0.0)
        nest = {"nest": [tb["id"]]} if tb else {}
        if tb:
            R.seat_tops3.append(dict(R.top_of(tb, inset=0.2), id=tb["id"], z=MEET_H))
        for i in range(N_MEET_CHAIRS):
            a = PI / 4 + i * 2 * PI / N_MEET_CHAIRS
            x, y = cx + 0.78 * math.cos(a), cy + 0.78 * math.sin(a)
            _put(R, chair3(P, M, 0.48, 0.52, 0.46, 0.88, arms=()), "meeting_chair", "chair", x, y,
                 B.yaw_to(x, y, cx, cy), **nest)
    elif kind == "sofa":
        (sw, sd), (x, y) = SOFA_DIMS, SOFA_XY
        _put(R, chair3(P, M, sw, sd, 0.44, 0.86, n=2), "sofa", "sofa", x, y, 0.0)
        w, d, h = COFFEE_DIMS
        o = _put(R, coffee_table3(P, M, w, d, h), "coffee_table", "coffee_table", COFFEE_XY[0], COFFEE_XY[1], 0.0)
        if o is not None:
            R.seat_tops3.append(dict(R.top_of(o, inset=0.12), id=o["id"], z=h))
    elif kind == "armchair":

        x, y = ARM_XY
        yaw = ARM_YAW
        _put(R, chair3(P, M, 0.74, 0.78, 0.44, 0.95), "armchair", "armchair", x, y, yaw)
        fx, fy = B.rot(0, -0.8, yaw)
        _put(R, stool3(P, M, 0.52, 0.42, 0.42), "footstool", "ottoman", x + fx, y + fy, yaw)
        sx, sy = B.rot(ARM_SIDE[0], ARM_SIDE[1], yaw)
        o = _put(R, side_table3(P, M, 0.42, 0.55), "side_table", "side_table", x + sx, y + sy, yaw)
        if o is not None:
            R.seat_tops3.append(dict(R.top_of(o, inset=0.08), id=o["id"], z=0.55))
    elif kind == "pair":

        for x, yaw in ((PAIR_X[0], 0.25), (PAIR_X[1], -0.25)):
            _put(R, chair3(P, M, 0.74, 0.78, 0.44, 0.95), "armchair", "armchair", x, PAIR_Y, yaw)
        o = _put(R, side_table3(P, M, 0.42, 0.55), "side_table", "side_table", sum(PAIR_X) / 2, PAIR_Y + 0.12, 0.0)
        if o is not None:
            R.seat_tops3.append(dict(R.top_of(o, inset=0.08), id=o["id"], z=0.55))


def floor_cover(R):
    if not R.P.kind["floor3"][2].get("carpet3"):
        return
    base = [0.47, 0.47, 0.46]
    pat = {"kind": "carpet_tile", "cols": [base, [c * 0.86 for c in base], [c * 0.55 for c in base]],
           "tile": [1.0, 1.0], "n": 2, "stripes": 14}
    R.put(R.proc(B.floor_skin({"pat": pat, "rough": 0.92}, R.W - 0.02, R.D - 0.02), "floor_cover", "floor_skin",
                 R.W / 2, R.D / 2, 0.0, layer="floor"))


def feature_slats(R):
    F = R.P.feature or {}
    if not F.get("slats3"):
        return
    mat = {"acg": F["slats3"], "tile": [0.6, 0.6], "rough": 0.55}
    H = R.H
    wins = sorted((o, o + wd, sl, sl + h) for (w, o, wd, sl, h) in R.sh["windows"] if w == 2)
    pieces, cur = [], 0.0
    for (a, b, sl, hd) in wins:
        if a - cur > 0.2:
            pieces.append((cur, a, 0.0, H))
        pieces += [(a, b, 0.0, sl - 0.01), (a, b, hd + 0.01, H)]
        cur = b
    if R.wall_len(2) - cur > 0.2:
        pieces.append((cur, R.wall_len(2), 0.0, H))
    for (a, b, z0, z1) in pieces:
        L, Hh = b - a - 0.02, z1 - z0 - 0.01
        if L < 0.2 or Hh < 0.15:
            continue
        R.put(R.proc_wall(_slats(mat, L, Hh), "feature_slats", "wall_panel", 2, (a + b) / 2, z=z0 + 0.004, gap=0.001,
                          placement="wall_mounted", layer="skin"))


def roller_blinds(R):
    if not R.P.window.get("roller3"):
        return
    M = R.M
    for (w, o0, wd, sill, h) in R.sh["windows"]:
        p = core.Parts()
        p.mat("f", **M.fabric("#1f2a44", "cotton", 0.4))
        p.mat("k", **M.paint("#e8e6e1", 0.4))
        p.mat("b", **M.metal("black"))
        drop = h * 0.5
        p.cyl([0, 0, drop + 0.04], 0.04, wd + 0.08, "k", ax="x")
        p.box([0, 0.0, drop / 2 + 0.03], [wd - 0.02, 0.006, drop], "f")
        p.box([0, 0.0, 0.03], [wd - 0.01, 0.022, 0.03], "b")
        lo, hi = p.bbox()
        R.put(R.proc_wall(p, "roller_blind", "window_blind", w, o0 + wd / 2, z=sill + h - (hi[2] - lo[2]),
                          gap=0.004, placement="wall_mounted", ko_ok=True))


def whiteboard3(M, w=WHITEBOARD_DIMS[0], h=WHITEBOARD_DIMS[1], seed=0):
    p = core.Parts()
    p.mat("b", **{"rgb": B.rgb("#f7f7f5"), "rough": 0.12})
    p.mat("f", **M.metal("steel"))
    for i, c in enumerate(MARKER_COLS):
        p.mat(f"k{i}", **{"rgb": B.rgb(c), "rough": 0.5})
    p.box([0, 0, h / 2 + 0.03], [w, 0.018, h], "f")
    p.box([0, -0.006, h / 2 + 0.03], [w - 0.04, 0.012, h - 0.04], "b")
    p.box([0, -0.035, 0.0125], [w * 0.55, 0.05, 0.025], "f")
    for j in range(4):
        p.cyl([-w * 0.2 + j * 0.06, -0.035, 0.034], 0.009, 0.13, f"k{j}", ax="x", n=10)
    r = B.rnd("office_whiteboard", seed)
    y, lw = -0.0128, 0.009
    x0, x1, z0 = -w / 2 + 0.07, -w / 2 + w * 0.55, 0.03
    for (cx, cz, sx, sz) in ((x0 + 0.17, z0 + h - 0.1, 0.36, 0.0035), (x0 + 0.17, z0 + h - 0.16, 0.36, 0.0035),
                             (x0 - 0.01, z0 + h - 0.13, 0.0035, 0.06), (x0 + 0.35, z0 + h - 0.13, 0.0035, 0.06)):
        p.box([cx, y, cz], [sx, 0.002, sz], "k1")
    p.box([x0 + 0.17, y - 0.0005, z0 + h - 0.13], [0.26, 0.002, 0.016], "k1")
    for row in range(6):
        z = z0 + h - 0.24 - row * 0.085
        x = x0 + (0.04 if row % 3 else 0.0)
        col = "k0" if row < 4 else "k2"
        while x < x1:
            L = 0.03 + 0.09 * r.random()
            if x + L > x1:
                break
            p.box([x + L / 2, y, z], [L, 0.002, lw], col)
            x += L + 0.025
    bx = w / 2 - 0.42
    for i, (cx, cz) in enumerate(((bx, z0 + h - 0.15), (bx + 0.22, z0 + h - 0.38), (bx - 0.02, z0 + h - 0.38))):
        for (dx, dz, sx, sz) in ((0, 0.05, 0.16, 0.0035), (0, -0.05, 0.16, 0.0035), (-0.08, 0, 0.0035, 0.1),
                                 (0.08, 0, 0.0035, 0.1)):
            p.box([cx + dx, y, cz + dz], [sx, 0.002, sz], "k2" if i else "k3")
    p.box([bx + 0.1, y, z0 + h - 0.26], [0.0035, 0.002, 0.12], "k3")
    p.box([bx - 0.02, y, z0 + h - 0.26], [0.0035, 0.002, 0.12], "k3")
    for i, bh in enumerate((0.12, 0.2, 0.09, 0.16)):
        p.box([bx - 0.08 + i * 0.07, y, z0 + 0.1 + bh / 2], [0.04, 0.002, bh], "k3" if i % 2 else "k1")
    p.box([bx + 0.02, y, z0 + 0.09], [0.32, 0.002, 0.0035], "k2")
    return p


def pinboard3(M, w=PINBOARD_DIMS[0], h=PINBOARD_DIMS[1], seed=0):
    p = core.Parts()
    p.mat("ck", **{"acg": "acg:Cork002", "tile": [1.6, 1.6], "mul": B.rgb("#94653b"), "rough": 0.9})
    p.mat("fr", **M.metal("steel"))
    for i, c in enumerate(NOTE_COLS):
        p.mat(f"n{i}", **{"rgb": B.rgb(c), "rough": 0.8})
    p.mat("pn", **{"rgb": B.rgb("#c62828"), "rough": 0.3})
    p.box([0, 0, h / 2], [w, 0.014, h], "ck")
    for (cx, cz, sx, sz) in ((0, 0.01, w, 0.02), (0, h - 0.01, w, 0.02), (-w / 2 + 0.01, h / 2, 0.02, h - 0.04),
                             (w / 2 - 0.01, h / 2, 0.02, h - 0.04)):
        p.box([cx, -0.004, cz], [sx, 0.022, sz], "fr")
    r = B.rnd("office_pinboard", seed)
    nx, nz = 5, 3
    cw, ch = (w - 0.08) / nx, (h - 0.08) / nz
    k = 0
    for i in range(nx):
        for j in range(nz):
            if r.random() < 0.15:
                continue
            sw = cw * (0.62 + 0.25 * r.random())
            sh = ch * (0.55 + 0.3 * r.random()) if r.random() < 0.6 else sw
            cx = -w / 2 + 0.04 + cw * (i + 0.5) + (cw - sw) * (r.random() - 0.5) * 0.6
            cz = 0.04 + ch * (j + 0.5) + (ch - sh) * (r.random() - 0.5) * 0.6
            p.box([cx, -0.008 - 0.0004 * k, cz], [sw, 0.0015, sh], f"n{k % len(NOTE_COLS)}")
            p.sph([cx, -0.012 - 0.0004 * k, cz + sh / 2 - 0.015], 0.007, "pn")
            k += 1
    return p


def photo3(M, w, h, i, seed):
    p = core.Parts()
    fw = 0.03
    p.mat("fr", **M.paint("#111111", 0.4))
    p.mat("mt", **M.paint("#f7f7f5", 0.8))
    p.mat("im", pat={"kind": ("mural", "fresco")[i % 2], "cols": [B.rgb(c) for c in GREYS[i % 3]], "tile": [w, h],
                     "seed": seed}, rough=0.6)
    for (cx, cz, sx, sz) in ((0, fw / 2, w, fw), (0, h - fw / 2, w, fw), (-w / 2 + fw / 2, h / 2, fw, h),
                             (w / 2 - fw / 2, h / 2, fw, h)):
        p.box([cx, 0, cz], [sx, 0.03, sz], "fr")
    p.box([0, 0.004, h / 2], [w - 2 * fw, 0.02, h - 2 * fw], "mt")
    m = 0.15 * min(w, h)
    p.box([0, -0.0075, h / 2], [w - 2 * fw - 2 * m, 0.003, h - 2 * fw - 2 * m], "im")
    return p


def _wall_piece(R, parts, base, typ, wall, s, z):
    return R.put(R.proc_wall(parts, base, typ, wall, s, z=z, gap=0.02, placement="wall_mounted"))


def decor(R):
    P, M = R.P, R.M
    theme = P.decor.get("theme")
    W, D = R.W, R.D

    w1, s1 = getattr(R, "dec1_3", None) or (2, W - sum(Z1) / 2)
    s2 = D - sum(Z2) / 2
    if theme == "of_abstract":
        kinds = ("mosaic", "stripes")
        for i, (wall, s, aw, ah, z) in enumerate(((w1, s1, 1.15, 0.95, 1.12), (3, s2, 0.85, 1.12, 1.03))[:N_PAINTINGS]):
            _wall_piece(R, B.painting(M, aw, ah, "canvas", BRIGHT[i % 2], P.seed * 100 + 31 + i, kinds[i % 2],
                                      depth=0.045), "art", "painting", wall, s, z)
    elif theme == "of_boards":
        _wall_piece(R, whiteboard3(M, seed=P.seed), "whiteboard", "whiteboard", w1, s1, 0.98)
        _wall_piece(R, pinboard3(M, seed=P.seed), "pinboard", "pinboard", 3, s2, 1.15)
    elif theme == "of_photos":
        spots = [(w1, s1 - 0.31, 1.08, 0.52, 0.4), (w1, s1 + 0.31, 1.08, 0.52, 0.4), (w1, s1 - 0.31, 1.58, 0.52, 0.4),
                 (w1, s1 + 0.31, 1.58, 0.52, 0.4), (3, s2 - 0.24, 1.25, 0.42, 0.56), (3, s2 + 0.24, 1.25, 0.42, 0.56)]
        for i, (wall, s, z, pw, ph) in enumerate(spots[:N_PHOTOS]):
            _wall_piece(R, photo3(M, pw, ph, i, P.seed * 100 + 51 + i), "photo", "painting", wall, s, z)
    elif theme == "of_plants":
        plants(R)


def plants(R):
    used, n = set(), 0
    for (x, y) in getattr(R, "plant_spots3", PLANT_SPOTS):
        if n >= N_FLOOR_PLANTS:
            break
        a = fixed_asset("plant", w=(0.3, 0.6), h=(1.0, 1.6), k=n, used=used)
        if a is None:
            break
        sc = min(1.4, 1.35 / a["size_h_m"], PLANT_W / max(a["size_w_m"], a["size_d_m"]))
        o = R.aobj(a, "plant", x, y, 0.0, 0.0, sc, None)
        if not R.conflict(o) and R.put(o) is not None:
            used.add(a["uid"])
            n += 1
    for _ in range(N_FLOOR_PLANTS - n):
        R.dropped.append("plant:no_valid_position")
    for i, (x, y) in enumerate(HANG_SPOTS[:N_HANG_PLANTS]):
        p = B.hanging_plant(R.M, R.P.seed * 10 + i, cord=0.55)
        lo, hi = p.bbox()
        R.put(R.proc(p, "hanging_plant", "plant", x, y, 0.0, R.H - (hi[2] - lo[2]) - 0.01, layer="ceiling",
                     placement="ceiling"))
    tops = list(getattr(R, "deco_slots3", [])) + list(getattr(R, "store_tops3", [])) + list(getattr(R, "seat_tops3", []))
    k = 0
    for t in tops:
        if k >= N_TOP_PLANTS:
            break
        a = fixed_asset("plant", w=(0.12, min(0.32, t["w"])), d=(0.1, min(0.4, max(0.12, t["d"] + 0.1))),
                        h=(0.15, min(TOP_PLANT_MAX_H, t.get("hmax", TOP_PLANT_MAX_H))), k=k, used=used)
        if a is None:
            continue
        o = R.aobj(a, "top_plant", t["x"], t["y"], t["yaw"], t["z"], 1.0, None, on=t["id"], placement="on_top")
        if not R.conflict(o) and R.put(o) is not None:
            used.add(a["uid"])
            k += 1


def _post(R, room):
    if "banker3" not in R.P.fx_kinds:
        return
    n = 0
    for t in getattr(R, "lamp_slots3", []):
        if n >= 4:
            break
        o = R.proc(banker_lamp(R.M), "banker_lamp", "desk_lamp", t["x"], t["y"], t["yaw"], t["z"], on=t["id"],
                   placement="on_top")
        if R.put(o) is not None:
            n += 1


FORM_KIT = {"scandi": "Scandinavian", "industrial": "Industrial", "midcentury": "Mid-Century Modern",
            "traditional": "Traditional", "contemporary": "Contemporary", "artdeco": "Art Deco"}
FIN_VALUES = ("style",) + tuple(FORM_KIT) + ("painted",)

DESK_VALUES = {"desk": ("exec", "l", "twin", "stand", "writing"), "desk_at": ("centre", "window", "side"),
               "desk_fin": FIN_VALUES}
STORE_VALUES = {"store": ("filing", "shelves", "cubes", "credenza", "cabinets"), "store_wall": ("left", "back"),
                "store_w": ("narrow", "standard", "wide"), "store_at": ("middle", "front", "back"),
                "store_fin": FIN_VALUES}
SEAT_VALUES = {"seat": ("meeting", "sofa", "armchair", "none", "pair"), "seat_at": ("corner", "centre", "front"),
               "seat_fin": FIN_VALUES}
LAYOUT_VALUES = {**DESK_VALUES, **STORE_VALUES, **SEAT_VALUES}
DESK_GEO, STORE_GEO, SEAT_GEO = ("desk", "desk_at"), ("store", "store_wall", "store_w", "store_at"), ("seat", "seat_at")
GEO_KEYS = DESK_GEO + STORE_GEO + SEAT_GEO
ATTR_KIND = {"desk_type": "odesk3", "storage_solution": "ostore3", "seating_area": "oseat3"}
SEAT_AT0 = {"meeting": "centre", "sofa": "corner", "armchair": "corner", "none": "corner"}
PRESETS = {f"{d}|{s}|{t}": dict(desk=d, desk_at="centre", desk_fin="style", store=s, store_wall="left",
                                store_w="standard", store_at="middle", store_fin="style", seat=t, seat_at=a,
                                seat_fin="style")
           for d in ("exec", "l", "twin", "stand") for s in ("filing", "shelves", "cubes", "credenza")
           for t, a in SEAT_AT0.items()}
WRITING_DIMS, WRITING_Y = (1.5, 0.75, 0.76), 2.5
PAIR_X, PAIR_Y = (1.0, 2.2), 3.6
FACE0 = {"exec": -PI / 2, "writing": -PI / 2, "l": PI / 2, "twin": PI / 2, "stand": PI / 2}

DESK_FACE = {"window": PI / 2, "side": PI}
DESK_PIVOT = (DESK_X, 2.55)
WIN_BACK = 0.15
SIDE_GAP, SIDE_Y = 0.15, 2.35
STORE_N = {"filing": {"narrow": 2, "standard": N_FILING, "wide": 6},
           "shelves": {"narrow": 2, "standard": SHELF_UNITS, "wide": 5},
           "cubes": {"narrow": 2, "standard": CUBE_GRID[0], "wide": 6}}
STORE_LEN = {"credenza": {"narrow": 1.2, "standard": CREDENZA_DIMS[0], "wide": 2.4},
             "cabinets": {"narrow": 1.0, "standard": 1.8, "wide": 2.4}}
STORE_DEPTH = {"filing": FILING_DIMS[1], "shelves": SHELF_D, "cubes": CUBE_D, "credenza": CREDENZA_DIMS[1],
               "cabinets": 0.6}
SEAT_SHIFT = {"corner": (0.0, 0.0), "centre": (0.3, -0.9), "front": (0.3, -1.8)}
MEET_SHIFT = {"corner": (-0.15, 0.55), "centre": (0.0, 0.0), "front": (0.0, -1.0)}

TONE_OF = {"pale": ("acg:Wood050", 0.5, "#d3b88b"), "oak": ("acg:Wood049", 0.45, None),
           "walnut": ("acg:Wood092", 0.35, "#78482a"), "mahogany": ("acg:Wood067", 0.15, None),
           "ebony": ("acg:Wood067", 0.12, "#2a2624"), "white": ("acg:Wood050", 0.3, "#ecebe6")}
STYLE_VALUES = {"form": tuple(FORM_KIT), "tone": ("kit",) + tuple(TONE_OF) + ("painted",),
                "hardware": ("kit", "black", "brass", "chrome", "steel")}


def style_override(form, tone, hardware, hx=None) -> dict:
    k = KIT_OF[FORM_KIT[form]]
    ov = {"kit": k["kit"], "wood": k["wood"], "rough": k["rough"], "metal": k["metal"], "wood_mul": k.get("wood_mul"),
          "paint": None}
    if tone in TONE_OF:
        ov["wood"], ov["rough"], ov["wood_mul"] = TONE_OF[tone]
    elif tone == "painted" and hx:
        ov.update(wood_mul=hx, paint=hx, rough=0.2)
    if hardware != "kit":
        ov["metal"] = hardware
    return ov


class _Finish:

    def __init__(self, P, fin, hexcol=None):
        self.P, self.fin, self.hex = P, fin, hexcol

    def __enter__(self):
        self.keep = self.P.kit
        if self.fin in FORM_KIT:
            self.P.kit = dict(KIT_OF[FORM_KIT[self.fin]], name=FORM_KIT[self.fin])
        elif self.fin == "painted" and self.hex:
            self.P.kit = dict(self.P.kit, paint=self.hex, wood_mul=self.hex, rough=0.2)
        return self.P.kit

    def __exit__(self, *a):
        self.P.kit = self.keep
        return False


def _xf(o, d, piv, t):
    c, s = math.cos(d), math.sin(d)
    x, y = o["x"] - piv[0], o["y"] - piv[1]
    o["x"], o["y"] = round(piv[0] + c * x - s * y + t[0], 4), round(piv[1] + s * x + c * y + t[1], 4)
    o["yaw"] = round(math.atan2(math.sin(o["yaw"] + d), math.cos(o["yaw"] + d)), 5)
    return o


def _transfer(R, objs, name, cam, d=0.0, piv=(0.0, 0.0), t=(0.0, 0.0)):
    move = bool(d) or bool(t[0]) or bool(t[1])
    fails, ids = [], set()
    for o in objs:
        b, n = o["id"].rsplit("_", 1)
        R.count[b] = max(R.count.get(b, 0), int(n))
        if move:
            _xf(o, d, piv, t)
        PL.clear_keepouts(R, o)
        if R.put(o) is None:
            fails.append(f"{name}:{o['type']}")
            continue
        ids.add(o["id"])
        fails += PL.hard_fails(R, cam, o, name)
    return fails, ids


def _desks_g(R, lp, cam):
    R2 = PL.scratch(R)
    n0, t0 = len(R2.objs), len(R2.tops)
    desks(R2, lp["desk"])
    objs = R2.objs[n0:]
    d, t = 0.0, (0.0, 0.0)
    if lp["desk_at"] != "centre":
        d = DESK_FACE[lp["desk_at"]] - FACE0[lp["desk"]]
        d = math.atan2(math.sin(d), math.cos(d))
        c, s = math.cos(d), math.sin(d)
        px, py = DESK_PIVOT
        pts = [(px + c * (x - px) - s * (y - py), py + s * (x - px) + c * (y - py)) for o in objs
               for (x, y) in core.corners(o)]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        if lp["desk_at"] == "window":
            t = (DESK_X - (min(xs) + max(xs)) / 2, R.D - WIN_BACK - max(ys))
        else:
            t = (R.W - SIDE_GAP - max(xs), SIDE_Y - (min(ys) + max(ys)) / 2)
    fails, ids = _transfer(R, objs, "desk", cam, d, DESK_PIVOT, t)
    fails += [f"desk:{x.split(':')[0]}" for x in R2.dropped]
    mv = lambda q: _xf(dict(q), d, DESK_PIVOT, t)
    R.lamp_slots3 = [mv(q) for q in R2.lamp_slots3 if q["id"] in ids]
    R.deco_slots3 = [mv(q) for q in R2.deco_slots3 if q["id"] in ids]
    R.tops += [mv(q) for q in R2.tops[t0:] if q["id"] in ids]
    return fails


def _storage_g(R, lp, cam):
    P, M, D, H = R.P, R.M, R.D, R.H
    kind, size, k = lp["store"], lp["store_w"], P.kit["kit"]
    R.store_tops3 = []
    if kind == "filing":
        lo, hi = filing3(P, M).bbox()
        n, pitch = STORE_N[kind][size], hi[0] - lo[0] + 0.008
        L = n * pitch
    elif kind in ("shelves", "cubes"):
        n = STORE_N[kind][size]
        L = n * SHELF_PITCH if kind == "shelves" else n * CUBE_CELL + (0.022 if k != "industrial" else 0.016)
    else:
        L = STORE_LEN[kind][size]
    wall = 3 if lp["store_wall"] == "left" else 2
    if wall == 3:
        if kind == "shelves":
            a = {"middle": STORE_Y[1] - L / 2 - 0.002, "front": 0.02 + L / 2, "back": D - 0.02 - L / 2}[lp["store_at"]]
        else:
            a = {"middle": sum(STORE_Y) / 2, "front": STORE_Y[0] + L / 2, "back": STORE_Y[1] - L / 2}[lp["store_at"]]
        a = max(a, 0.02 + L / 2)
        if a + L / 2 > D - 0.02:
            return ["storage:too_long"]
        sc = D - a
    else:
        z = PL.zone(R, 2, STORE_DEPTH[kind])
        if z is None or z[2] - z[1] < L:
            return ["storage:no_run"]
        sc = (z[1] + z[2]) / 2
    out = []
    if kind == "filing":
        for i in range(n):
            o = R.proc_wall(filing3(P, M), "file_cabinet", "file_cabinet", wall, sc + (i - (n - 1) / 2) * pitch,
                            gap=0.02)
            out.append((o, [dict(R.top_of(o, inset=0.08), id=o["id"], z=FILING_DIMS[2])] if i in (0, 2) else []))
    elif kind == "shelves":
        run, slots = _binder_rows(builtin_run(P, M, n, SHELF_PITCH, H - 0.1, SHELF_D), n, SHELF_PITCH, H - 0.1,
                                  SHELF_D, k)
        lo, hi = run.bbox()
        o = R.proc_wall(run, "builtin_shelf", "bookshelf", wall, sc, gap=0.004)
        out.append((o, [_slot(o, x - (lo[0] + hi[0]) / 2, y - (lo[1] + hi[1]) / 2, w, 0.2, z) | {"hmax": 0.24}
                        for (x, y, z, w) in slots]))
    elif kind == "cubes":
        parts = cube3(P, M, cols=n, seed=P.seed)
        lo, hi = parts.bbox()
        o = R.proc_wall(parts, "cube_shelf", "storage", wall, sc, gap=0.02)
        t = 0.022 if k != "industrial" else 0.016
        zb = {"scandi": 0.1, "midcentury": 0.14}.get(k, 0.0) + (0.06 if k in ("traditional", "artdeco", "contemporary")
                                                                 else 0.0)
        w = n * CUBE_CELL + t
        out.append((o, [_slot(o, -w / 2 + t + i * CUBE_CELL + (CUBE_CELL - t) / 2 - (lo[0] + hi[0]) / 2,
                              -(lo[1] + hi[1]) / 2, CUBE_CELL - 0.06, 0.25, zb + t + j * CUBE_CELL)
                        | {"hmax": CUBE_CELL - t - 0.03} for (i, j) in CUBE_EMPTY if i < n]))
    elif kind == "credenza":
        o = R.proc_wall(credenza3(P, M, w=L), "credenza", "sideboard", wall, sc, gap=0.02)
        out.append((o, [_slot(o, fx * L, 0.0, 0.3, 0.3, o["size"][2]) for fx in (-0.3, 0.3)]))
    else:
        X = kit3.mats(P, M)
        o = R.proc_wall(B.wardrobe(M, L, H - 0.04, X["white"] if k == "contemporary" else X["wood"]), "cabinet",
                        "wardrobe", wall, sc, gap=0.005)
        out.append((o, []))
    fails = []
    for o, tops in out:
        PL.clear_keepouts(R, o)
        if R.put(o) is None:
            fails.append("storage")
            continue
        fails += PL.hard_fails(R, cam, o, "storage")
        R.store_tops3 += tops
    return fails


def _seating_g(R, lp, cam):
    R2 = PL.scratch(R)
    n0 = len(R2.objs)
    seating(R2, lp["seat"])
    t = (0.0, 0.0) if lp["seat"] == "none" else (MEET_SHIFT if lp["seat"] == "meeting" else SEAT_SHIFT)[lp["seat_at"]]
    fails, ids = _transfer(R, R2.objs[n0:], "seat", cam, 0.0, (0.0, 0.0), t)
    fails += [f"seat:{x.split(':')[0]}" for x in R2.dropped]
    R.seat_tops3 = [_xf(dict(q), 0.0, (0.0, 0.0), t) for q in R2.seat_tops3 if q["id"] in ids]
    return fails


def _general_hints(R, lp):
    desk = next((o for o in R.objs if o["type"] == "desk"), None)
    R.focus = [(desk["x"], desk["y"])] if desk else [(DESK_X, 2.45)]
    spots = PL.floor_spots(R)
    R.lamp_spots3 = list(LAMP_SPOTS) + spots[:2]
    R.plant_spots3 = list(PLANT_SPOTS) + spots[:4]
    if lp["store_wall"] == "back":
        R.dec1_3 = (3, R.D - sum(STORE_Y) / 2)


def _arrange(R, lp, preset=None):
    P = R.P
    hx = {a: P.kind[k][2].get("hex") for a, k in (("desk", "odesk3"), ("store", "ostore3"), ("seat", "oseat3"))}
    if preset is not None:
        with _Finish(P, lp["desk_fin"], hx["desk"]):
            desks(R, lp["desk"])
        with _Finish(P, lp["store_fin"], hx["store"]):
            storage(R, lp["store"])
        with _Finish(P, lp["seat_fin"], hx["seat"]):
            seating(R, lp["seat"])
        return []
    cam = view.EyeCam(R.sh)
    fails = []
    with _Finish(P, lp["desk_fin"], hx["desk"]):
        fails += _desks_g(R, lp, cam)
    with _Finish(P, lp["store_fin"], hx["store"]):
        fails += _storage_g(R, lp, cam)
    with _Finish(P, lp["seat_fin"], hx["seat"]):
        fails += _seating_g(R, lp, cam)
    _general_hints(R, lp)
    return fails


SPACE = PL.LayoutSpace(values=LAYOUT_VALUES, geo_keys=GEO_KEYS, presets=PRESETS, arrange=_arrange,
                       groups=(("desk", DESK_GEO, ("desk",)), ("storage", STORE_GEO, ("storage",)),
                               ("seating", SEAT_GEO, ("seat",))),
                       kinds=("desk", "store", "seat"),

                       counts=(("store_w", "store", ("filing",)),))


def _raw(P) -> dict:
    raw, rank = {}, {}
    for kind in ATTR_KIND.values():
        p = P.kind[kind][2]
        raw.update({k: v for k, v in p.items() if k in LAYOUT_VALUES})
        rank.update(p.get("rank") or {})
        if p.get("strict"):
            raw["strict"] = True
    if rank:
        raw["rank"] = rank
    return raw


def _preset(P) -> str:
    return "|".join(P.kind[k][2]["kind"] for k in ATTR_KIND.values())


def diversity_plans():
    store_pos = [("left", a) for a in STORE_VALUES["store_at"]] + [("back", "middle")]
    out = []
    for desk, at in itertools.product(DESK_VALUES["desk"], DESK_VALUES["desk_at"]):
        for store, (wall, sat), size in itertools.product(STORE_VALUES["store"], store_pos, STORE_VALUES["store_w"]):
            for seat in SEAT_VALUES["seat"]:
                for st in (SEAT_VALUES["seat_at"] if seat != "none" else ("corner",)):
                    plan = {"desk_type": {"label": "d", "base": "Executive Desk", "override": dict(
                                desk=desk, desk_at=at, desk_fin="style", strict=True)},
                            "storage_solution": {"label": "s", "base": "Filing Cabinets", "override": dict(
                                store=store, store_wall=wall, store_w=size, store_at=sat, store_fin="style", strict=True)},
                            "seating_area": {"label": "t", "base": "Meeting Table", "override": dict(
                                seat=seat, seat_at=st, seat_fin="style", strict=True)}}
                    out.append((plan, {"desk/desk_at": f"{desk}/{at}", "store": store, "store_wall": wall,
                                       "seat/seat_at": f"{seat}/{st}"}))
    return out


def office(R):
    hints(R)
    R.P.metal = FIXED_METAL
    R.front_fill3 = lambda _R: None
    R.vase_spots3 = []
    R.sheer_closed3 = True
    R.curtain_extra3 = CURTAIN_EXTRA
    R.plant_spots = [(x, y) for (x, y) in PLANT_SPOTS]
    R.focus = [(DESK_X, 2.45)]
    floor_cover(R)
    feature_slats(R)
    feature_panels(R)


    PL.place(R, SPACE, _raw(R.P), _preset(R.P))
    roller_blinds(R)
    decor(R)
    R.lamp_tops = list(R.lamp_slots3)
    R.lamp_spots = list(getattr(R, "lamp_spots3", LAMP_SPOTS))
    R.post3 = _post


BUILDERS3[ROOM] = office
