from __future__ import annotations

import hashlib
import itertools
import json
import math

from . import build as B, core, param_layout as PL, spec3, view
from .living3 import BUILDERS3
from .rooms import PI, hints

ROOM = "children_room"
W_, D_, H_ = 4.4, 4.0, 2.7


WALL_CR = {"Warm White": "#f0ebe1", "Blush Pink": "#efc3c8", "Sage Green": "#a7b796", "Sunny Yellow": "#f1d36e",
           "Sky Blue": "#a8cde6"}
FEATURE_CR = {"Plain Paint": None, "Polka Dots": dict(kids="dots"), "Geometric Shapes": dict(kids="geo"),
              "Landscape Mural": dict(kids="mural"),
              "Floral Wallpaper": dict(pat={"kind": "encaustic", "cols": ["#f4ecdc", "#d9607a", "#f2c14e", "#7fa36b"],
                                            "tile": [0.96, 0.96], "n": 4})}
FLOOR_CR = {"Hardwood with Rug": dict(surface="acg:WoodFloor044", rug3=True),


            "Wall-to-Wall Carpet": dict(surface="acg:Carpet016", carpet3="#6d86a8"),
            "Cork Floor": dict(surface="acg:Cork002", cork3=True),
            "Foam Play Mats": dict(surface="acg:WoodFloor039", foam3=True)}
BED_CR = {"Single Bed": dict(kind="single"), "Bunk Bed": dict(kind="bunk"), "House-Frame Bed": dict(kind="house"),
          "Canopy Bed": dict(kind="canopy"), "Low Floor Bed": dict(kind="floor")}
FIN_CR = {"Natural Light Wood": dict(kind="wood"), "White Painted": dict(kind="white"),
          "Bright Primary Colours": dict(kind="primary"), "Rattan & Cane": dict(kind="rattan")}
STORAGE_CR = {"Wall Shelves": dict(kind="shelves"), "Closed Cupboards": dict(kind="closed"),
              "Cubby Grid": dict(kind="cubby"), "Toy Chest": dict(kind="chest")}
ACT_CR = {"Art & Craft Corner": dict(kind="art"), "Reading Nook": dict(kind="reading"),
          "Music Corner": dict(kind="music"), "Study Desk Station": dict(kind="study")}
LIGHT_CR = {
    "Bright Daylight": dict(spec3.LIGHT3["Bright Daylight"], hdri="reading_room"),


    "Warm Lamp Glow": dict(cct=3300, W=80, win=0, wcct=6500, lamps=True, fx=["cr_warm"], hdri="fireplace", hdri_s=0.3,
                           ev=-2.2, lamp_cct=1900, shade_s=5.0, pool_cct=2400, pool_s=1800.0, wb_r=0.3,
                           backdrop=spec3.NIGHT),


    "Fairy Lights": dict(cct=4000, W=80, win=0, wcct=6500, lamps=False, fx=["cr_fairy"], hdri="fireplace", hdri_s=0.3,
                         ev=-0.6, wb_r=0.0, backdrop=spec3.NIGHT),


    "Task Lamps": dict(cct=5000, W=80, win=0, wcct=6500, lamps=False, fx=["cr_task"], hdri="photo_studio_01",
                       hdri_s=0.3, ev=0.0, s_task=600.0, backdrop=spec3.NIGHT),


    "Playful Pendant": dict(cct=4000, W=80, win=0, wcct=6500, lamps=False, fx=["cr_pendant"], hdri="fireplace",
                            hdri_s=0.3, ev=-0.4, pool_cct=3800, pool_s=700.0, stripe_s=1.1, backdrop=spec3.NIGHT),
}
WINDOW_CR = {"Sheer Curtains": dict(kind="sheer"),
             "Patterned Curtains": dict(kind="linen_panels", col="#d8392b", print3=True),
             "Blackout Roller Blind": dict(kind="blinds", metal="steel", roller3=True),
             "Wooden Shutters": dict(kind="shutters", col="#f3f1ec"),
             "Bamboo Roman Shade": dict(kind="roman")}
DECOR_CR = {"Bare Surfaces": dict(theme="bare", n=0, art=0, cats={}, bare=True),
            "Framed Prints": dict(theme="cr_prints", n=0, cats={}),
            "Plush Toys": dict(theme="cr_plush", n=0, cats={}),
            "Learning Props": dict(theme="cr_learn", n=0, cats={})}
KIT_CR = dict(kit="scandi", wood="acg:Wood050", rough=0.45, metal="black",
              styles={"kids_playful": 0.5, "scandinavian": 0.5}, materials={"fabric": 0.7, "wood": 0.3})
UPH_CR = dict(col="#3e6d9c", pillow="#e9c46a", kind="cotton", pref={"fabric": 1.0})

spec3.SPEC[ROOM] = {
    "feature_wall": ("fwall", FEATURE_CR),
    "wall_color": ("wallcol", WALL_CR),
    "flooring_type": ("floor3", FLOOR_CR),
    "bed_type": ("bedtype", BED_CR),
    "furniture_finish": ("finish3", FIN_CR),
    "storage_solution": ("storage3", STORAGE_CR),
    "activity_zone": ("activity3", ACT_CR),
    "lighting_scheme": ("light3", LIGHT_CR),
    "window_treatment": ("window3", WINDOW_CR),
    "decor_theme": ("decor3", DECOR_CR),
}
spec3.JEV_ALIAS[ROOM] = {}
spec3.ROOM_FIXED[ROOM] = {"fstyle": ("Fixed", KIT_CR), "uphol": ("Fixed", UPH_CR)}
spec3.EXPOSURE[ROOM] = -0.3
spec3.FEATURE_WALL_IDX[ROOM] = 3

PRIMARY = ("#d32f2f", "#f2c12e", "#2a5db0")
KID_COLS = ["#e53935", "#fdd835", "#1e88e5", "#43a047", "#fb8c00", "#8e24aa"]
BIN_COLS = ["#5e9c8f", "#d4a73c", "#8a8f96", "#d9776a"]
BOOK_COLS = ["#c0392b", "#2e86c1", "#f1c40f", "#27ae60", "#8e44ad", "#e67e22"]
BEDDING = dict(du="#e7e1d6", th="#6f8faf", pl="#f6f5f2", mt="#f4f3ef")
FAIRY = (2300, 26.0)
FAIRY3 = (2300, 32.0, 0.026)


PENDANT_XY, PENDANT_CORD, PENDANT_R = (1.2, 2.2), 0.36, 0.29


def _fk(R):
    ov = getattr(R, "fin_ov3", None)
    if ov:
        return ov
    f = R.P.kind["finish3"][2]
    return f["kind"], f.get("hex")


def fin(R, i=0, part="frame"):
    k, hx = _fk(R)
    M = R.M
    if k == "wood":
        return {"acg": "acg:Wood050", "tile": [0.8, 0.8], "rough": 0.5}
    if k == "white":
        return M.paint("#f4f3ef", 0.35)
    if k == "primary":
        return M.paint(PRIMARY[i % 3], 0.32)
    if k == "dark":
        return {"acg": "acg:Wood092", "tile": [0.8, 0.8], "rough": 0.35}
    if k == "painted":
        return M.paint(hx or "#f4f3ef", 0.35)
    if k == "metal":
        return {"rgb": B.rgb(hx) if hx else [0.1, 0.1, 0.1], "metal": 0.7, "rough": 0.35}


    if part == "panel":
        return {"pat": {"kind": "weave", "cols": [[0.88, 0.74, 0.5], [0.76, 0.6, 0.38], [0.15, 0.09, 0.04]],
                        "tile": [0.24, 0.24], "n": 4, "strands": 3, "seed": 5}, "rough": 0.7}
    return {"pat": {"kind": "weave", "cols": [[0.84, 0.69, 0.45], [0.71, 0.55, 0.33], [0.2, 0.13, 0.06]],
                    "tile": [0.3, 0.3], "n": 5, "strands": 2, "seed": 3}, "rough": 0.65}


def _rattan(R, p):
    if _fk(R)[0] != "rattan":
        return p
    keys = {k for k, md in p.mats.items() if (md.get("pat") or {}).get("kind") == "weave" and
            (md.get("pat") or {}).get("seed") in (3, 5)}
    for q in p.parts:
        if q["p"] == "box" and q["m"] in keys:
            r = min(0.03, 0.45 * min(q["s"]))
            if r >= 0.006:
                q["p"], q["r"], q["seg"] = "rbox", round(r, 4), 3
    return p


def _fabric(M, col, kind="cotton"):
    return M.fabric(col, kind, 0.5)


def _rehash(o):
    o["asset"] = "ps2:" + hashlib.sha1(json.dumps(o["proc"], sort_keys=True).encode()).hexdigest()[:20]


def _mattress(p, w, l, z0, mt=0.18):
    p.box([0, 0, z0 + mt / 2], [w - 0.04, l - 0.06, mt], "mt")
    zt = z0 + mt
    dl = l * 0.68
    yc = -l / 2 + 0.03 + dl / 2
    drop = min(0.2, mt)
    p.box([0, yc, zt + 0.03], [w - 0.02, dl, 0.06], "du")
    for sx in (-1, 1):
        p.box([sx * (w / 2 - 0.02), yc, zt + 0.06 - drop / 2], [0.025, dl, drop], "du")
    p.box([0, -l / 2 + 0.04, zt + 0.06 - drop / 2], [w - 0.02, 0.025, drop], "du")
    p.box([0, -l / 2 + 0.33, zt + 0.065], [w, 0.3, 0.03], "th")
    p.sph([0, l / 2 - 0.26, zt + 0.08], 1.0, "pl", sc=(min(0.3, w / 2 - 0.1), 0.15, 0.08))
    return zt


HEAD_H = {"none": 0.0, "low": 0.68, "tall": 1.15}


def bed_parts(R, w=0.95, l=1.95, form=None, head="standard"):
    P, M = R.P, R.M
    k = form or P.kind["bedtype"][2]["kind"]
    p = core.Parts()
    p.mat("fr", **fin(R, 0, "frame"))
    p.mat("pn", **fin(R, 2, "panel"))
    p.mat("p2", **fin(R, 1, "panel"))
    p.mat("mt", **M.paint(BEDDING["mt"], 0.9))
    p.mat("du", **_fabric(M, BEDDING["du"]))
    p.mat("th", **_fabric(M, BEDDING["th"], "linen"))
    p.mat("pl", **_fabric(M, BEDDING["pl"]))
    hw, hl = w / 2, l / 2
    tops = []
    if k in ("single", "canopy", "posts"):
        p.box([0, 0, 0.25], [w + 0.04, l, 0.22], "fr")
        ph = 0.92 if head != "tall" else HEAD_H["tall"] + 0.06
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.box([sx * (hw + 0.03), sy * (hl + 0.03), (ph if sy > 0 else 0.6) / 2], [0.06, 0.06,
                      ph if sy > 0 else 0.6], "fr")
        hh = HEAD_H.get(head, 0.86 if k == "single" else 0.72)
        if hh:
            p.box([0, hl + 0.03, 0.12 + (hh - 0.12) / 2], [w, 0.04, hh - 0.12], "pn")
        p.box([0, -hl - 0.03, 0.12 + 0.43 / 2], [w, 0.04, 0.43], "pn")
        tops.append(_mattress(p, w, l, 0.36))
        if k in ("canopy", "posts"):
            ch = 1.85


            if k == "canopy":
                p.mat("cn", **{"rgb": [0.74, 0.6, 0.86], "rough": 0.9, "trans": 0.3})
            for sx in (-1, 1):
                for sy in (-1, 1):
                    p.box([sx * (hw + 0.03), sy * (hl + 0.03), ch / 2], [0.04, 0.04, ch], "fr")
            for sy in (-1, 1):
                p.box([0, sy * (hl + 0.03), ch - 0.02], [w + 0.1, 0.04, 0.04], "fr")
            for sx in (-1, 1):
                p.box([sx * (hw + 0.03), 0, ch - 0.02], [0.04, l + 0.1, 0.04], "fr")
            if k == "posts":
                return _rattan(R, p), tops
            p.box([0, 0, ch + 0.008], [w + 0.14, l + 0.14, 0.016], "cn")
            for sy in (-1, 1):
                p.box([0, sy * (hl + 0.075), ch - 0.11], [w + 0.16, 0.012, 0.24], "cn")
            for sx in (-1, 1):
                p.box([sx * (hw + 0.075), 0, ch - 0.11], [0.012, l + 0.16, 0.24], "cn")
            for sx in (-1, 1):
                for sy, dw, z0, n in ((1, 0.46, 0.12, 7), (-1, 0.46, 0.12, 7)):
                    y0 = sy * (hl + 0.03) - sy * dw
                    for i in range(n):
                        y = y0 + sy * dw * (i + 0.5) / n
                        p.box([sx * (hw + 0.005) - (0.012 if i % 2 else 0.0) * sx, y, z0 + (ch - z0) / 2],
                              [0.012, dw / n * 1.25, ch - z0], "cn", rz=0.55 if i % 2 else -0.55)
    elif k == "bunk":
        top = 1.72
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.box([sx * (hw + 0.035), sy * (hl + 0.035), top / 2], [0.07, 0.07, top], "fr")
        p.box([0, 0, 0.22], [w + 0.02, l, 0.16], "fr")
        tops.append(_mattress(p, w, l, 0.3))
        p.box([0, 0, 1.14], [w + 0.02, l, 0.12], "fr")
        tops.append(_mattress(p, w, l, 1.2, 0.16))
        for sy in (-1, 1):
            p.box([0, sy * (hl + 0.025), 0.1 + 0.26], [w, 0.035, 0.52], "pn")
            p.box([0, sy * (hl + 0.025), 1.2 + 0.24], [w, 0.035, 0.46], "pn")
        for sx in (-1, 1):
            y0 = -hl + (0.52 if sx < 0 else 0.0)
            for z in (1.5, 1.67):
                p.box([sx * (hw + 0.02), (y0 + hl) / 2, z], [0.04, hl - y0, 0.05], "p2")
        xl = -hw - 0.11
        for y in (-hl + 0.08, -hl + 0.46):
            p.box([xl, y, top / 2], [0.045, 0.045, top], "p2")
        for z in (0.36, 0.66, 0.96, 1.26, 1.56):
            p.box([xl, -hl + 0.27, z], [0.035, 0.38, 0.035], "p2")
    elif k == "house":
        p.box([0, 0, 0.13], [w + 0.04, l, 0.18], "fr")
        tops.append(_mattress(p, w, l, 0.22))
        zw, rise, m = 1.2, 0.62, 0.05
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.box([sx * (hw + 0.025), sy * (hl + 0.025), zw / 2], [m, m, zw], "fr")
            p.box([sx * (hw + 0.025), 0, zw - m / 2], [m, l + 0.05, m], "fr")
        n = 14
        for sy in (-1, 1):
            for sx in (-1, 1):
                for i in range(n):
                    t = (i + 0.5) / n
                    p.box([sx * (hw + 0.025) * (1 - t), sy * (hl + 0.025), zw + rise * t], [0.075, m, 0.075], "p2")
        p.box([0, 0, zw + rise], [0.07, l + 0.1, 0.07], "p2")
        hp = {"none": 0.0, "tall": 0.8}.get(head, 0.4)
        if hp:
            p.box([0, hl + 0.03, 0.22 + hp / 2], [w, 0.035, hp], "pn")
    else:
        p.box([0, 0, 0.07], [w + 0.1, l + 0.06, 0.1], "fr")
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.box([sx * (hw + 0.02), sy * (hl + 0.0), 0.01], [0.06, 0.06, 0.02], "fr")
        tops.append(_mattress(p, w, l, 0.12, 0.2))
        hp = {"low": 0.4, "tall": 0.85}.get(head, 0.0)
        if hp:
            p.box([0, hl + 0.05, hp / 2], [w + 0.06, 0.04, hp], "pn")
    return _rattan(R, p), tops


def nightstand(R, w=0.42, d=0.36, h=0.5):
    p = core.Parts()
    p.mat("f", **fin(R, 2, "frame"))
    p.mat("d", **fin(R, 1, "panel"))
    p.mat("k", **R.M.metal("black"))
    p.box([0, 0.01, h / 2], [w, d - 0.02, h], "f")
    p.box([0, -d / 2 + 0.006, h * 0.62], [w - 0.05, 0.012, h * 0.3], "d")
    p.box([0, -d / 2 + 0.006, h * 0.24], [w - 0.05, 0.012, h * 0.3], "d")
    for z in (h * 0.62, h * 0.24):
        p.cyl([0, -d / 2 - 0.006, z], 0.018, 0.02, "k", ax="y", n=12)
    return _rattan(R, p)


def cupboard(R, w, d, h, doors, tall=False):
    p = core.Parts()
    p.mat("c", **fin(R, 0, "frame"))
    p.mat("g", **{"rgb": [0.05, 0.05, 0.05], "rough": 0.9})
    p.mat("k", **R.M.metal("black"))
    p.box([0, 0.01, 0.04], [w - 0.04, d - 0.04, 0.08], "g")
    p.box([0, 0.006, 0.08 + (h - 0.08) / 2], [w, d - 0.012, h - 0.08], "c")
    p.box([0, -d / 2 + 0.002, 0.08 + (h - 0.08) / 2], [w - 0.02, 0.004, h - 0.1], "g")
    dw = (w - 0.03) / doors
    for i in range(doors):
        x = -w / 2 + 0.015 + dw * (i + 0.5)
        p.mat(f"d{i}", **fin(R, i + 1, "panel"))
        p.box([x, -d / 2 - 0.006, 0.09 + (h - 0.1) / 2], [dw - 0.018, 0.014, h - 0.12], f"d{i}")
        kx = x + (dw / 2 - 0.06) * (1 if i % 2 == 0 else -1)
        if tall:
            p.box([kx, -d / 2 - 0.025, h * 0.55], [0.018, 0.02, 0.32], "k")
        else:
            p.cyl([kx, -d / 2 - 0.022, h - 0.12], 0.02, 0.024, "k", ax="y", n=12)
    return _rattan(R, p)


def open_shelf(R, w, d, h, rows=2, baskets=True, seed=0):
    p = core.Parts()
    p.mat("c", **fin(R, 0, "frame"))
    p.mat("s", **fin(R, 1, "frame"))
    p.mat("w", **{"acg": "acg:Wicker005", "tile": [0.2, 0.2], "rough": 0.8})
    for i, c in enumerate(BIN_COLS):
        p.mat(f"b{i}", **_fabric(R.M, c))
    for sx in (-1, 1):
        p.box([sx * (w / 2 - 0.012), 0, h / 2], [0.024, d, h], "c")
    p.box([0, d / 2 - 0.006, h / 2], [w, 0.012, h], "c")
    lv = h / rows
    for r in range(rows + 1):
        p.box([0, 0, min(h - 0.012, r * lv + 0.012)], [w - 0.02, d, 0.024], "s")
    if baskets:
        n = max(2, int((w - 0.06) / 0.34))
        bw = (w - 0.06) / n
        for r in range(rows):
            for i in range(n):
                k = (i + r + seed) % 3
                bh = lv - 0.09
                p.box([-w / 2 + 0.03 + bw * (i + 0.5), -0.01, r * lv + 0.024 + bh / 2], [bw - 0.05, d - 0.08, bh],
                      "w" if k == 0 else f"b{(i + r) % len(BIN_COLS)}")
    return _rattan(R, p)


def wall_shelves(R, w=1.9, d=0.24, n=2, gap=0.29):
    p = core.Parts()
    p.mat("s", **fin(R, 0, "frame"))
    p.mat("t", **fin(R, 2, "frame"))
    p.mat("w", **{"acg": "acg:Wicker005", "tile": [0.2, 0.2], "rough": 0.8})
    for i, c in enumerate(BIN_COLS):
        p.mat(f"b{i}", **_fabric(R.M, c))
    for j in range(n):
        z = j * gap
        p.box([0, 0, z + 0.015], [w, d, 0.03], "s" if j % 2 == 0 else "t")
        for sx in (-w / 2 + 0.18, w / 2 - 0.18):
            p.box([sx, d / 2 - 0.08, z - 0.05], [0.025, 0.14, 0.1], "s")
        xs = [-w / 2 + 0.2 + i * 0.36 for i in range(int((w - 0.2) / 0.36))]
        for i, x in enumerate(xs):
            bh = (0.16, 0.13, 0.17)[(i + j) % 3]
            p.box([x, -0.005, z + 0.03 + bh / 2], [0.28, d - 0.05, bh], "w" if (i + j) % 2 == 0 else f"b{(i + j) % 4}")
    return _rattan(R, p)


def toy_chest(R, w=0.9, d=0.5, h=0.5):
    p = core.Parts()
    p.mat("c", **fin(R, 0, "panel"))
    p.mat("l", **fin(R, 1, "frame"))
    p.mat("k", **R.M.metal("black"))
    p.mat("g", **{"rgb": [0.05, 0.05, 0.05], "rough": 0.9})
    p.box([0, 0, (h - 0.08) / 2 + 0.02], [w, d, h - 0.06], "c")


    p.box([0, 0, h - 0.045], [w - 0.01, d - 0.01, 0.006], "g")
    p.cyl([0, 0, h - 0.09], d / 2 + 0.02, w + 0.04, "l", ax="x", n=32)
    for sx in (-0.3, 0.3):
        p.cyl([sx * w, 0, h - 0.09], d / 2 + 0.03, 0.05, "k", ax="x", n=32)
    for sx in (-1, 1):
        p.box([sx * (w / 2 + 0.012), 0, h * 0.6], [0.02, 0.18, 0.04], "k")
    p.box([0, -d / 2 - 0.025, h - 0.1], [0.12, 0.02, 0.1], "k")
    for sx in (-1, 1):
        p.box([sx * w / 4, -d / 2 - 0.004, h * 0.42], [w / 2 - 0.1, 0.008, h * 0.5], "l")
    return _rattan(R, p)


def kid_table(R, w=0.75, d=0.55, h=0.52):
    p = core.Parts()
    p.mat("t", **fin(R, 0, "frame"))
    p.mat("l", **fin(R, 2, "frame"))
    p.box([0, 0, h - 0.02], [w, d, 0.04], "t")
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.box([sx * (w / 2 - 0.05), sy * (d / 2 - 0.05), (h - 0.04) / 2], [0.045, 0.045, h - 0.04], "l")
    return _rattan(R, p)


def kid_chair(R, s=0.32, zs=0.3, back=0.3, i=1):
    p = core.Parts()
    p.mat("s", **fin(R, i, "frame"))
    p.mat("b", **fin(R, i + 1, "panel"))
    p.box([0, 0, zs - 0.015], [s, s, 0.03], "s")
    for sx in (-1, 1):
        for sy in (-1, 1):
            hh = zs + (back if sy > 0 else 0.0)
            p.box([sx * (s / 2 - 0.02), sy * (s / 2 - 0.02), hh / 2], [0.03, 0.03, hh], "s")
    p.box([0, s / 2 - 0.02, zs + back * 0.6], [s - 0.04, 0.025, back * 0.6], "b")
    return _rattan(R, p)


def easel(R, w=0.62, h=1.4):
    p = core.Parts()
    p.mat("f", **fin(R, 0, "frame"))
    p.mat("t", **fin(R, 1, "frame"))
    p.mat("pp", **{"rgb": [0.97, 0.97, 0.96], "rough": 0.9})
    p.mat("pa", pat={"kind": "mural", "cols": [B.rgb(c) for c in ("#5fb0e8", "#f7e39a", "#4caf50", "#e53935")],
                     "tile": [0.52, 0.5], "seed": 3}, rough=0.8)
    for sx in (-1, 1):
        p.box([sx * (w / 2 - 0.03), -0.06, h / 2], [0.04, 0.04, h], "f")
    p.box([0, 0.2, (h - 0.1) / 2], [0.04, 0.04, h - 0.1], "f")
    p.box([0, 0.07, h - 0.3], [0.04, 0.3, 0.03], "f")
    p.box([0, -0.1, 0.62], [w, 0.1, 0.03], "t")
    p.box([0, -0.085, 0.64 + 0.29], [w - 0.06, 0.012, 0.56], "pp")
    p.box([0, -0.092, 0.64 + 0.29], [w - 0.12, 0.004, 0.5], "pa")
    for i, x in enumerate((-0.2, -0.07, 0.06, 0.19)):
        p.mat(f"c{i}", **R.M.paint(KID_COLS[i], 0.3))
        p.cyl([x, -0.1, 0.665], 0.035, 0.06, f"c{i}", n=14)
    return _rattan(R, p)


def craft_items(R):
    p = core.Parts()
    p.mat("pp", **{"rgb": [0.97, 0.97, 0.96], "rough": 0.9})
    p.mat("dr", pat={"kind": "dots", "cols": [B.rgb("#fffdf5"), B.rgb("#e53935")], "tile": [0.3, 0.3], "n": 3},
          rough=0.9)
    p.box([-0.12, 0.0, 0.003], [0.3, 0.22, 0.006], "pp")
    p.box([-0.1, 0.02, 0.0075], [0.28, 0.2, 0.003], "dr")
    for i, (x, y) in enumerate(((0.16, -0.12), (0.22, -0.02), (0.16, 0.09))):
        p.mat(f"c{i}", **R.M.paint(KID_COLS[i + 2], 0.3))
        p.cyl([x, y, 0.035], 0.035, 0.07, f"c{i}", n=14)
    p.mat("cup", **R.M.paint("#2a5db0", 0.4))
    p.cyl([0.03, 0.15, 0.05], 0.04, 0.1, "cup", n=14)
    for i in range(5):
        p.mat(f"k{i}", **R.M.paint(KID_COLS[i], 0.4))
        p.cyl([0.03 + 0.016 * (i - 2), 0.15, 0.13], 0.006, 0.08, f"k{i}", n=6)
    return p


def piano(R, w=1.2, d=0.5, h=1.1):
    p = core.Parts()
    p.mat("b", **fin(R, 0, "frame"))
    p.mat("c", **fin(R, 2, "panel"))
    p.mat("w", **{"rgb": [0.96, 0.96, 0.94], "rough": 0.3})
    p.mat("k", **{"rgb": [0.03, 0.03, 0.03], "rough": 0.3})
    p.box([0, 0.08, h / 2], [w, d - 0.16, h], "b")
    for sx in (-1, 1):
        p.box([sx * (w / 2 - 0.03), -0.08, 0.38], [0.06, d - 0.1, 0.76], "b")
    p.box([0, -0.02, 0.72], [w - 0.12, d - 0.1, 0.06], "b")
    p.box([0, -0.12, 0.77], [w - 0.14, 0.17, 0.025], "w")
    for i in range(22):
        if i % 7 in (2, 6):
            continue
        p.box([-(w - 0.2) / 2 + i * (w - 0.2) / 21, -0.09, 0.79], [0.014, 0.1, 0.018], "k")
    p.box([0, 0.0, 0.92], [w - 0.12, 0.03, 0.22], "c")
    p.box([0, 0.03, 0.4], [w - 0.14, 0.02, 0.5], "c")
    return _rattan(R, p)


def stool(R, r=0.17, h=0.46):
    p = core.Parts()
    p.mat("s", **fin(R, 1, "frame"))
    p.mat("l", **fin(R, 0, "frame"))
    p.cyl([0, 0, h - 0.025], r, 0.05, "s", n=24)
    for a in (0.0, PI / 2, PI, 3 * PI / 2):
        p.box([0.6 * r * math.cos(a), 0.6 * r * math.sin(a), (h - 0.05) / 2], [0.035, 0.035, h - 0.05], "l")
    return _rattan(R, p)


def desk(R, w=1.1, d=0.55, h=0.72):
    p = core.Parts()
    p.mat("t", **fin(R, 0, "frame"))
    p.mat("d", **fin(R, 1, "panel"))
    p.mat("pp", **{"rgb": [0.97, 0.97, 0.96], "rough": 0.9})
    p.mat("k", **R.M.metal("black"))
    p.box([0, 0, h - 0.018], [w, d, 0.036], "t")
    p.box([-w / 2 + 0.03, 0, (h - 0.036) / 2], [0.04, d - 0.04, h - 0.036], "t")
    p.box([w / 2 - 0.19, 0, (h - 0.036) / 2], [0.36, d - 0.04, h - 0.036], "t")
    for z in (0.14, 0.36, 0.56):
        p.box([w / 2 - 0.19, -d / 2 + 0.012, z], [0.32, 0.012, 0.18], "d")
        p.box([w / 2 - 0.19, -d / 2 - 0.004, z + 0.05], [0.1, 0.012, 0.015], "k")
    p.box([-0.12, -0.06, h + 0.003], [0.36, 0.26, 0.006], "pp")
    for i, c in enumerate(BOOK_COLS[:4]):
        p.mat(f"bk{i}", **R.M.paint(c, 0.6))
        p.box([-w / 2 + 0.15, 0.12, h + 0.02 + i * 0.035], [0.22 - 0.02 * i, 0.16, 0.032], f"bk{i}")
    p.mat("cup", **R.M.paint("#2a5db0", 0.4))
    p.cyl([0.2, 0.15, h + 0.05], 0.04, 0.1, "cup", n=14)
    return _rattan(R, p)


def low_bookcase(R, w=0.8, h=0.86, d=0.3):
    return _rattan(R, B.bookcase(R.M, w, h, d, 2, BOOK_COLS, R.P.seed + 5, carcass=fin(R, 0, "frame"), deco=0.3,
                                  fill=0.85))


def drawer_unit(R, w=0.8, d=0.45, h=0.62, rows=3):
    p = core.Parts()
    p.mat("c", **fin(R, 0, "frame"))
    p.mat("k", **R.M.metal("black"))
    p.box([0, 0.0, h / 2], [w, d, h], "c")
    cols = max(1, int(round(w / 0.45)))
    dw, dh = (w - 0.04) / cols, (h - 0.06) / rows
    for r in range(rows):
        for c in range(cols):
            i = r * cols + c
            p.mat(f"d{i}", **fin(R, i + 1, "panel"))
            x, z = -w / 2 + 0.02 + dw * (c + 0.5), 0.04 + dh * (r + 0.5)
            p.box([x, -d / 2 - 0.006, z], [dw - 0.02, 0.012, dh - 0.02], f"d{i}")
            p.cyl([x, -d / 2 - 0.02, z], 0.018, 0.02, "k", ax="y", n=12)
    return _rattan(R, p)


def bean_bag(M, col, r=0.42):
    p = core.Parts()
    p.mat("f", **M.fabric(col, "cotton", 0.6))
    p.sph([0, 0, 0.26], 1.0, "f", sc=(r, r, 0.26), sm=True)
    p.sph([0, 0.14, 0.46], 1.0, "f", sc=(r * 0.8, r * 0.5, 0.24), sm=True)
    return p


def pouf(M, col, r=0.34, h=0.36):
    p = core.Parts()
    p.mat("f", **M.fabric(col, "cotton", 0.6))
    p.cyl([0, 0, h / 2 - 0.02], r, h - 0.04, "f", n=32)
    p.sph([0, 0, h - 0.04], 1.0, "f", sc=(r * 0.98, r * 0.98, 0.05), sm=True)
    return p


def egg_chair(M, col):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("w", **{"acg": "acg:Wicker005", "tile": [0.2, 0.2], "rough": 0.8})
    p.mat("c", **M.fabric(col, "cotton", 0.6))
    p.cyl([0, 0.3, 0.02], 0.3, 0.04, "k", n=24)
    p.cyl([0, 0.3, 0.98], 0.025, 1.92, "k")
    p.cyl([0, 0.12, 1.93], 0.02, 0.4, "k", ax="y")
    p.cyl([0, -0.06, 1.72], 0.008, 0.38, "k")
    p.sph([0, 0.06, 1.05], 1.0, "w", sc=(0.42, 0.24, 0.5))
    for sx in (-1, 1):
        p.sph([sx * 0.34, -0.08, 1.05], 1.0, "w", sc=(0.08, 0.26, 0.48))
    p.sph([0, -0.12, 0.62], 1.0, "w", sc=(0.42, 0.3, 0.08))
    p.sph([0, -0.16, 0.72], 1.0, "c", sc=(0.32, 0.24, 0.08), sm=True)
    p.sph([0, 0.0, 1.0], 1.0, "c", sc=(0.28, 0.06, 0.24), sm=True)
    return p


def desk3(R, kind="standard", w=1.1, d=0.55, h=0.72):
    if kind == "standard":
        return desk(R, w, d, h)
    p = core.Parts()
    p.mat("t", **fin(R, 0, "frame"))
    p.mat("d", **fin(R, 1, "panel"))
    p.mat("pp", **{"rgb": [0.97, 0.97, 0.96], "rough": 0.9})
    p.mat("k", **R.M.metal("black"))
    if kind == "floating":
        p.box([0, 0, -0.015], [w, d, 0.03], "t")
        p.box([0, d / 2 - 0.015, -0.1], [w - 0.1, 0.03, 0.14], "t")
        zt = 0.0
    else:
        tt = 0.025 if kind == "slim" else 0.07
        zt = h
        p.box([0, 0, h - tt / 2], [w, d, tt], "t")
        if kind == "slim":
            for sx in (-1, 1):
                for sy in (-1, 1):
                    p.box([sx * (w / 2 - 0.04), sy * (d / 2 - 0.04), (h - tt) / 2], [0.025, 0.025, h - tt], "k")
        else:
            for sx in (-1, 1):
                p.box([sx * (w / 2 - 0.2), 0, (h - tt) / 2], [0.38, d - 0.03, h - tt], "t")
                for z in (0.14, 0.36, 0.56):
                    p.box([sx * (w / 2 - 0.2), -d / 2 + 0.006, z], [0.34, 0.012, 0.18], "d")
                    p.box([sx * (w / 2 - 0.2), -d / 2 - 0.004, z + 0.05], [0.1, 0.012, 0.015], "k")
    p.box([-0.12, -0.06, zt + 0.003], [0.36, 0.26, 0.006], "pp")
    for i, c in enumerate(BOOK_COLS[:3]):
        p.mat(f"bk{i}", **R.M.paint(c, 0.6))
        p.box([-w / 2 + 0.15, 0.12, zt + 0.02 + i * 0.035], [0.22 - 0.02 * i, 0.16, 0.032], f"bk{i}")
    return _rattan(R, p)


def _mirror_x(p):
    for q in p.parts:
        q["c"][0] = -q["c"][0]
        if q.get("rz"):
            q["rz"] = -q["rz"]
    return p


def anglepoise(M, floor=False, cct=5800, s=150.0):
    p = core.Parts()
    stem = 0.42 if not floor else 1.4
    reach = 0.36 if not floor else 0.55
    rb = 0.1 if not floor else 0.17
    rh = 0.15 if not floor else 0.19
    p.mat("k", **M.metal("black"))
    p.mat("h", **M.paint("#f6f6f3", 0.3))
    p.mat("e", **M.emit(cct, s, [1.0, 1.0, 1.0]))
    p.cyl([0, 0, 0.015], rb, 0.03, "k", n=24)
    p.cyl([0, 0, 0.03 + stem / 2], 0.018, stem, "h")
    p.sph([0, 0, 0.03 + stem], 0.032, "k")
    n = 6
    for i in range(n):
        t = (i + 0.5) / n
        p.cyl([0, -reach * t, 0.03 + stem + 0.1 * math.sin(math.pi * t)], 0.016, reach / n + 0.01, "h", ax="y")
    zc = 0.03 + stem - 0.12
    p.sph([0, -reach, zc + 0.11], 0.03, "k")
    p.cyl([0, -reach, zc], rh, 0.22, "h", r2=0.05, n=28)
    p.cyl([0, -reach, zc - 0.108], rh - 0.01, 0.006, "e", n=28)
    p.sph([0, -reach, zc - 0.085], 0.06, "e")
    return p


def fairy_string(M, L, loops, sag=0.15, pitch=0.1):
    p = core.Parts()
    K, s, rb = FAIRY3
    p.mat("e", **M.emit(K, s, [1.0, 0.86, 0.58]))
    p.mat("w", **{"rgb": [0.08, 0.08, 0.07], "rough": 0.6})
    seg = L / loops
    n = max(4, int(seg / pitch))
    for j in range(loops):
        prev = None
        for i in range(n + 1):
            t = i / n
            x = -L / 2 + seg * (j + t)
            z = sag - 4 * sag * t * (1 - t) + 0.025
            if 0 < i < n:
                p.sph([x, -0.02, z - 0.02], rb, "e")
            if prev is not None:
                p.box([(x + prev[0]) / 2, -0.02, (z + prev[1]) / 2], [abs(x - prev[0]) + 0.004, 0.004, 0.004], "w")
            prev = (x, z)
    return p


def playful_pendant(M, r=0.34, cord=0.46, L=None):
    L = L or {}
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("e", **M.emit(L.get("pool_cct", 4000), L.get("pool_s", 30.0), [1.0, 1.0, 1.0]))
    n = 9
    for i in range(n):
        c = KID_COLS[i % len(KID_COLS)]
        p.mat(f"s{i}", **{"rgb": B.rgb(c), "emit": L.get("stripe_s", 1.2), "emit_rgb": B.rgb(c), "rough": 0.45})
        z0 = -r + 2 * r * i / n
        zc = z0 + r / n
        rr = math.sqrt(max(0.0, r * r - zc * zc))
        p.cyl([0, 0, r + zc], max(0.05, rr), 2 * r / n + 0.002, f"s{i}", n=32)
    p.cyl([0, 0, 0.01], 0.14, 0.02, "e", n=28)
    p.cyl([0, 0, 2 * r + cord / 2], 0.007, cord, "k")
    p.cyl([0, 0, 2 * r + cord + 0.015], 0.07, 0.03, "k", n=20)
    return p


def tube_shade(p, zc, r, h, m, n=24, t=0.012, cap=False):
    w = 2 * math.pi * r / n * 1.08
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        p.box([r * math.cos(a), r * math.sin(a), zc], [t, w, h], m, rz=a)
    if cap:
        p.cyl([0, 0, zc + h / 2 - 0.003], r + t / 2, 0.006, m, n=n)


def warm_lamp(M, kind, L):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("s", **M.emit(L.get("lamp_cct", 1900), L.get("shade_s", 2.0), B.rgb("#e2a65c")))
    p.mat("e", **M.emit(L.get("pool_cct", 2400), L.get("pool_s", 600.0) * (1.0 if kind == "floor" else 0.4),
                        [1.0, 1.0, 1.0]))
    if kind == "floor":
        p.cyl([0, 0, 0.015], 0.17, 0.03, "k", n=24)
        p.cyl([0, 0, 0.81], 0.014, 1.56, "k")
        tube_shade(p, 1.48, 0.25, 0.36, "s")
        p.cyl([0, 0, 1.62], 0.21, 0.004, "e", n=28)
    else:
        p.mat("b", **M.ceramic("#efe9df"))
        p.cyl([0, 0, 0.01], 0.085, 0.02, "k", n=20)
        p.sph([0, 0, 0.16], 0.1, "b", sc=(1, 1, 1.25))
        p.cyl([0, 0, 0.39], 0.012, 0.26, "k")
        tube_shade(p, 0.47, 0.18, 0.3, "s", cap=True)
        p.cyl([0, 0, 0.58], 0.15, 0.004, "e", n=28)
    return p


def teddy(M, col, h=0.45, seed=0):
    k = h / 0.47
    p = core.Parts()
    p.mat("f", **M.fabric(col, "velvet", 0.3))
    p.mat("m", **M.fabric(B.hexmix(col, "#ffffff", 0.55), "velvet", 0.3))
    p.mat("e", **{"rgb": [0.02, 0.02, 0.02], "rough": 0.3})
    p.sph([0, 0, 0.17 * k], 1.0, "f", sc=(0.14 * k, 0.12 * k, 0.17 * k), sm=True)
    p.sph([0, 0, 0.37 * k], 0.11 * k, "f", sm=True)
    for sx in (-1, 1):
        p.sph([sx * 0.075 * k, 0.0, 0.46 * k], 0.04 * k, "f", sm=True)
        p.sph([sx * 0.075 * k, -0.11 * k, 0.05 * k], 1.0, "f", sc=(0.05 * k, 0.09 * k, 0.05 * k), sm=True)
        p.sph([sx * 0.135 * k, -0.03 * k, 0.21 * k], 1.0, "f", sc=(0.04 * k, 0.045 * k, 0.09 * k), sm=True)
        p.sph([sx * 0.038 * k, -0.095 * k, 0.4 * k], 0.012 * k, "e")
    p.sph([0, -0.09 * k, 0.345 * k], 0.045 * k, "m", sm=True)
    p.sph([0, -0.12 * 1.0 * k, 0.17 * k], 1.0, "m", sc=(0.08 * k, 0.03 * k, 0.09 * k), sm=True)
    return p


SEG7 = {"A": "abcefg", "b": "cdefg", "C": "adef", "1": "bc", "2": "abdeg", "3": "abcdg"}


def chalkboard(M, w, h, letters=False):
    p = core.Parts()
    p.mat("b", **M.paint("#23392e", 0.85))
    p.mat("f", **M.wood("mid"))
    p.mat("c", **M.paint("#e8e8e0", 0.9))
    p.box([0, 0, h / 2], [w, 0.02, h], "f")
    p.box([0, -0.006, h / 2], [w - 0.06, 0.02, h - 0.06], "b")
    x0 = -w / 2 + 0.08 if not letters else 0.04
    for k in range(4):
        lw = ((w / 2 - 0.12) if letters else (w - 0.16)) * (0.85 - 0.15 * (k % 3))
        p.box([x0 + lw / 2, -0.018, h * (0.78 - 0.17 * k)], [lw, 0.003, 0.014], "c")
    if letters:
        gw, gh, t = 0.11, 0.2, 0.018
        for row, (txt, zc) in enumerate((("AbC", h * 0.7), ("123", h * 0.36))):
            for j, ch in enumerate(txt):
                cx = -w / 2 + 0.12 + j * (gw + 0.07) + gw / 2
                seg = {"a": (cx, zc + gh / 2, gw, t), "d": (cx, zc - gh / 2, gw, t), "g": (cx, zc, gw, t),
                       "b": (cx + gw / 2, zc + gh / 4, t, gh / 2), "c": (cx + gw / 2, zc - gh / 4, t, gh / 2),
                       "e": (cx - gw / 2, zc - gh / 4, t, gh / 2), "f": (cx - gw / 2, zc + gh / 4, t, gh / 2)}
                for k_ in SEG7[ch]:
                    x, z, sx, sz = seg[k_]
                    p.box([x, -0.018, z], [sx, 0.003, sz], "c")
    p.box([0, -0.03, 0.02], [w - 0.04, 0.05, 0.02], "f")
    return p


def world_map(M, w=0.9, h=0.56):
    p = core.Parts()
    p.mat("f", **M.wood("mid"))
    p.mat("o", **M.paint("#3d7fb8", 0.7))
    p.mat("g", **M.paint("#6aa84f", 0.7))
    p.mat("s", **M.paint("#d9c27a", 0.7))
    p.box([0, 0, h / 2], [w, 0.02, h], "f")
    p.box([0, -0.006, h / 2], [w - 0.05, 0.012, h - 0.05], "o")
    for (x, z, a, b, m) in ((-0.28, 0.66, 0.1, 0.12, "g"), (-0.2, 0.33, 0.05, 0.11, "g"), (0.0, 0.66, 0.06, 0.08, "s"),
                            (0.02, 0.4, 0.07, 0.13, "s"), (0.2, 0.62, 0.16, 0.1, "g"), (0.3, 0.3, 0.06, 0.05, "s")):
        p.sph([x * w / 0.9, -0.013, z * h], 1.0, m, sc=(a * w / 0.9, 0.002, b * h / 0.56))
    return p


def print_frame(R, w, h, i):
    cols = [["#5fb0e8", "#f7e39a", "#4caf50", "#e53935"], ["#fdd835", "#1e88e5", "#ffffff", "#e53935"],
            ["#f8bbd0", "#43a047", "#fffde7", "#fb8c00"], ["#1e88e5", "#ffffff", "#fdd835", "#8e24aa"]][i % 4]
    kind = ("mural", "dots", "mosaic", "stripes", "mural", "diamond")[i % 6]
    return B.painting(R.M, w, h, ("wood", "black")[i % 2], cols, 7 + i, kind)


def feature_parts(R, kind):
    M = R.M
    L, Hh = D_ - 0.004, H_ - 0.006
    p = core.Parts()
    if kind == "mural":
        p.mat("bg", pat={"kind": "mural", "cols": [B.rgb(c) for c in ("#7fc0ea", "#dff1f8", "#7fb860", "#f7d33c")],
                         "tile": [L, Hh], "seed": 1}, rough=0.8)
    else:
        p.mat("bg", **M.paint("#f6f1e6", 0.75))
    p.box([0, 0, Hh / 2], [L, 0.012, Hh], "bg")
    cols = KID_COLS[:5]
    for i, c in enumerate(cols):
        p.mat(f"c{i}", **M.paint(c, 0.55))
    yf = -0.0085
    if kind == "dots":
        r, dx, dz = 0.115, 0.44, 0.38
        for row in range(int(Hh / dz) + 1):
            z = 0.2 + row * dz
            if z + r > Hh - 0.02:
                break
            off = (dx / 2) * (row % 2)
            nx = int((L - 0.2) / dx) + 1
            for j in range(nx):
                x = -L / 2 + 0.16 + off + j * dx
                if x + r > L / 2 - 0.02:
                    continue
                p.cyl([x, yf, z], r, 0.004, f"c{(row * 2 + j) % len(cols)}", ax="y", n=28)
    elif kind == "geo":
        s, dx, dz = 0.34, 0.6, 0.55
        for row in range(int(Hh / dz) + 1):
            z = 0.32 + row * dz
            if z + s / 2 > Hh - 0.02:
                break
            off = (dx / 2) * (row % 2)
            for j in range(int((L - 0.3) / dx) + 1):
                x = -L / 2 + 0.25 + off + j * dx
                if x + s / 2 > L / 2 - 0.02:
                    continue
                m = f"c{(row + 2 * j) % len(cols)}"
                t = (row + j) % 3
                if t == 0:
                    p.box([x, yf, z], [s, 0.004, s], m)
                elif t == 1:
                    p.cyl([x, yf, z], s * 0.62, 0.004, m, ax="y", n=3)
                else:
                    p.cyl([x, yf, z], s * 0.58, 0.004, m, ax="y", n=4)
    else:
        p.mat("h1", **M.paint("#5f9e45", 0.8))
        p.mat("h2", **M.paint("#86bf5a", 0.8))
        p.mat("tr", **M.paint("#7a4e2d", 0.8))
        p.mat("lf", **M.paint("#2f7d32", 0.8))
        p.mat("lf2", **M.paint("#4c9a3b", 0.8))
        p.mat("sun", **M.paint("#f9d437", 0.5))
        p.mat("cl", **M.paint("#fbfbfb", 0.7))
        for (x, r, m, y) in ((-1.02, 0.96, "h2", yf), (0.88, 1.1, "h1", yf - 0.0025), (-0.1, 0.84, "h2", yf - 0.005)):
            p.arch([x, y, 0.0], r, 0.002, 0.002, m, n=40)
        for (x, ht, cr) in ((-1.55, 1.75, 0.34), (-0.75, 1.45, 0.28), (0.25, 1.95, 0.38), (1.2, 1.6, 0.3),
                            (1.7, 1.85, 0.26)):
            p.box([x, yf - 0.008, ht / 2], [0.09, 0.003, ht], "tr")
            p.cyl([x, yf - 0.0105, ht + cr * 0.35], cr, 0.003, "lf", ax="y", n=30)
            p.cyl([x + cr * 0.45, yf - 0.013, ht + cr * 0.05], cr * 0.6, 0.003, "lf2", ax="y", n=24)
        p.cyl([1.25, yf, 2.3], 0.24, 0.004, "sun", ax="y", n=36)
        for (x, z) in ((-1.0, 2.35), (0.15, 2.5)):
            for dx, rr in ((-0.16, 0.11), (0.0, 0.15), (0.17, 0.11)):
                p.cyl([x + dx, yf, z], rr, 0.004, "cl", ax="y", n=24)
    return p


def _put_wall(R, parts, base, typ, wall, s, z=0.0, gap=0.01, **kw):
    return R.put(R.proc_wall(parts, base, typ, wall, s, z=z, gap=gap, **kw))


BED_VALUES = {"form": ("single", "bunk", "house", "canopy", "floor", "posts"), "bed_w": ("0.95", "1.2"),
              "bed_place": ("corner_back", "corner_left", "under_window", "centre_left"),
              "bed_head": ("standard", "none", "low", "tall"),
              "bed_col": ("room", "white", "pale", "dark", "painted", "metal")}
STORE_VALUES = {"sto": ("shelves", "closed", "cubby", "chest", "baskets", "bookcase", "wardrobe", "drawers", "rail"),
                "sto_place": ("window", "back", "left", "bed_foot"), "sto_w": ("narrow", "standard", "wide"),
                "sto_two": ("no", "yes"), "sto_col": ("room", "white", "pale", "dark", "painted", "multi")}
ACT_VALUES = {"act": ("art", "reading", "music", "study"), "act_place": ("left", "back"),
              "act_seat": ("standard", "bean_bag", "pouf", "egg_chair"), "act_size": ("compact", "standard", "large"),
              "act_desk": ("standard", "slim", "heavy", "floating"),
              "act_col": ("room", "white", "pale", "dark", "painted")}
FIN_VALUES = {"kind": ("wood", "white", "primary", "rattan", "dark", "painted")}
BED_GEO, STO_GEO, ACT_GEO = ("form", "bed_w", "bed_place"), ("sto", "sto_place", "sto_w", "sto_two"), \
    ("act", "act_place", "act_seat", "act_size")
GEO_KEYS = BED_GEO + STO_GEO + ACT_GEO
SPACE_VALUES = dict(BED_VALUES, **STORE_VALUES, **ACT_VALUES)
BED_PRESET = {k: dict(form=k, bed_w="0.95", bed_place="corner_back", bed_head="standard", bed_col="room")
              for k in ("single", "bunk", "house", "canopy", "floor")}
STORE_PRESET = {k: dict(sto=k, sto_place="window", sto_w="standard", sto_two="yes", sto_col="room")
                for k in ("shelves", "closed", "cubby")}
STORE_PRESET["chest"] = dict(sto="chest", sto_place="bed_foot", sto_w="standard", sto_two="no", sto_col="room")
ACT_PRESET = {k: dict(act=k, act_place="left", act_seat="standard", act_size="standard", act_desk="standard",
                      act_col="room") for k in ("art", "reading", "music", "study")}
PRESETS = {f"{b}|{s_}|{a}": dict(BED_PRESET[b], **STORE_PRESET[s_], **ACT_PRESET[a])
           for b in BED_PRESET for s_ in STORE_PRESET for a in ACT_PRESET}
COL_FIN = {"white": "white", "pale": "wood", "dark": "dark", "painted": "painted", "metal": "metal", "multi": "primary"}
OPEN_SIDE = {"corner_back": -1, "corner_left": 1, "under_window": 1, "centre_left": -1}
HEAD_WALL = {"corner_back": 3, "corner_left": 2, "under_window": 1, "centre_left": 3}
STO_STD_W = {"shelves": 1.3, "closed": 1.3, "cubby": 1.3, "chest": 0.9, "baskets": 1.2, "bookcase": 0.9, "wardrobe": 0.9,
             "drawers": 0.8, "rail": 1.2}
STO_D = {"shelves": 0.24, "closed": 0.42, "cubby": 0.38, "chest": 0.5, "baskets": 0.38, "bookcase": 0.3, "wardrobe": 0.55,
         "drawers": 0.45, "rail": 0.46}
STO_W = {"narrow": 0.7, "wide": 1.7}
TALL_STO = ("wardrobe", "rail")
GAPS_CR = {"bed": 0.1, "nightstand": 0.1}
WIN_S = 1.4
ACT_Y = {"art": 2.05, "reading": 1.9, "music": 1.75, "study": 1.75}
SOFT_XY = {"art": (1.75, 1.3), "reading": (0.85, 1.0), "music": (1.05, 1.75), "study": (1.1, 1.5)}
PLACE_KEYS = ("bed_place", "sto_place", "sto_two", "act_place")
SHIFTS = [0.0] + [sg * 0.15 * i for i in range(1, 11) for sg in (-1, 1)]


class _Fin:

    def __init__(self, R, col, hx=None):
        self.R, self.k, self.hx = R, COL_FIN.get(col), hx

    def __enter__(self):
        if self.k:
            self.keep = getattr(self.R, "fin_ov3", None)
            self.R.fin_ov3 = (self.k, self.hx)

    def __exit__(self, *a):
        if self.k:
            self.R.fin_ov3 = self.keep
        return False


def _hex(P, kind):
    return P.kind[kind][2].get("hex")


def _arrange(R, lp, preset=None):
    if preset is not None:
        return _arrange_b1(R, lp)
    return _arrange_param(R, lp)


def _arrange_b1(R, lp):
    P, M = R.P, R.M
    W, D = R.W, R.D

    with _Fin(R, lp["bed_col"], _hex(P, "bedtype")):
        bp, tops = bed_parts(R, head=lp["bed_head"])
    lo, hi = bp.bbox()
    bw, bl = hi[0] - lo[0], hi[1] - lo[1]
    bx, by = bl / 2 + 0.02, D - bw / 2 - 0.02
    bed = R.put(R.proc(bp, "bed", "bed", bx, by, PI / 2))
    R.bed3 = (bed, bx, by, bw, bl, tops)
    yb = D - bw - 0.02
    ns = _put_wall(R, nightstand(R), "nightstand", "nightstand", 3, D - (yb - 0.25), gap=0.02)
    R.ns_top = dict(R.top_of(ns), id=ns["id"]) if ns else None

    sto = P.kind["storage3"][2]["kind"]
    R.top_under = None
    with _Fin(R, lp["sto_col"], _hex(P, "storage3")):
        if sto == "closed":
            _put_wall(R, cupboard(R, 1.3, 0.42, 0.62, 3), "cupboard", "cabinet", 2, 1.4, gap=0.01)
            _put_wall(R, cupboard(R, 0.48, 0.52, 1.85, 1, tall=True), "wardrobe", "wardrobe", 2, 0.28, gap=0.01)
        elif sto == "cubby":
            _put_wall(R, _rattan(R, B.cubbies(M, 1.3, 0.62, BIN_COLS, d=0.38, n=2, seed=P.seed, frame=fin(R, 0))),
                      "cubbies", "storage", 2, 1.4, gap=0.01)
            _put_wall(R, _rattan(R, B.cubbies(M, 0.48, 1.45, BIN_COLS[::-1], d=0.38, n=4, seed=P.seed + 1,
                                             frame=fin(R, 0))),
                      "cubby_tower", "storage", 2, 0.28, gap=0.01)
        elif sto == "shelves":


            _put_wall(R, wall_shelves(R, w=1.3, n=1), "low_wall_shelf", "shelf", 2, 1.4, z=0.3, gap=0.005,
                      placement="wall_mounted")
            _put_wall(R, wall_shelves(R), "wall_shelves", "shelf", 2, W - bl / 2 - 0.02, z=1.95, gap=0.005,
                      placement="wall_mounted")
        else:
            R.put(R.proc(toy_chest(R), "toy_chest", "chest", bl + 0.04 + 0.27, by, PI / 2))

    act = P.kind["activity3"][2]["kind"]
    R.act_top = None
    with _Fin(R, lp["act_col"], _hex(P, "activity3")):
        if act == "art":
            _put_wall(R, easel(R), "easel", "easel", 3, D - 2.05, gap=0.06)
            t = R.put(R.proc(kid_table(R), "kids_table", "table", 0.95, 1.3, 0.0))
            if t:
                R.act_top = dict(R.top_of(t), id=t["id"])
                R.put(R.proc(craft_items(R), "craft", "decor", t["x"] - 0.08, t["y"], 0.0, t["z"] + t["size"][2],
                             on=t["id"], placement="on_top"))
            R.put(R.proc(kid_chair(R), "kids_chair", "chair", 1.6, 1.3, -PI / 2))
            R.put(R.proc(kid_chair(R, i=2), "kids_chair", "chair", 0.95, 0.72, PI))
        elif act == "reading":
            _put_wall(R, low_bookcase(R), "low_bookcase", "bookshelf", 3, D - 1.9, gap=0.01)
            a = R.pick("bean_bag", None)
            if a is not None:
                R.put(R.aobj(a, "bean_bag", 0.85, 1.0, -0.35, 0.0, 1.0, "textile"))
            for k, (x, y, st) in enumerate(((1.55, 1.85, 3), (1.95, 1.15, 1))):
                cp = B.floor_cushion6(M, ("#e9c46a", "#e76f51", "#2a9d8f")[k % 3], "cotton", stack=st)
                R.put(R.proc(cp, "floor_cushion", "cushion", x, y, 0.3 * k))
        elif act == "music":
            _put_wall(R, piano(R), "piano", "piano", 3, D - 1.75, gap=0.02)
            R.put(R.proc(stool(R), "piano_stool", "stool", 0.88, 1.75, 0.0))
        else:
            if lp["act_desk"] == "floating":
                o2 = _put_wall(R, desk3(R, "floating"), "desk", "desk", 3, D - 1.75, z=0.72, gap=0.02,
                               placement="wall_mounted")
            else:
                o2 = _put_wall(R, desk3(R, lp["act_desk"]), "desk", "desk", 3, D - 1.75, gap=0.02)
            if o2:
                R.act_top = dict(R.top_of(o2), id=o2["id"])
            R.put(R.proc(kid_chair(R, 0.38, 0.44, 0.38), "desk_chair", "chair", 0.95, 1.6, -PI / 2))
    R.above_bed3, R.act_wall3, R.act3, R.gen3 = (2, W - bl / 2 - 0.02), (3, D - 1.95), act, False
    return []


def _bed_pose(R, place, bw, bl):
    W, D = R.W, R.D
    if place == "corner_back":
        return bl / 2 + 0.02, D - bw / 2 - 0.02, PI / 2
    if place == "corner_left":
        return bw / 2 + 0.02, D - bl / 2 - 0.02, 0.0
    if place == "under_window":
        return W - bl / 2 - 0.02, D - bw / 2 - 0.02, -PI / 2
    return bl / 2 + 0.02, D / 2, PI / 2


def _ok(R, cam, o, name, fails, parts=True):
    if o is None:
        fails.append(name)
        return None
    PL.clear_keepouts(R, o)
    f = PL.hard_fails(R, cam, o, name, parts=parts)


    if (o.get("type") in view.MOVABLE or str(o["id"]).startswith(view.MOVABLE_IDS)) and cam.occludes(o)[0]:
        f.append(f"{name}:occluder")
    if f:
        fails += f
        return None
    o2 = R.put(o)
    if o2 is None:
        fails.append(name)
    return o2


def _sto_parts(R, kind, w, low, k=0):
    P, M = R.P, R.M
    if kind == "shelves":
        return (wall_shelves(R, w=w, n=1 if low else 2), "low_wall_shelf" if low else "wall_shelves", "shelf",
                0.3 if low else 1.15, dict(placement="wall_mounted"))
    if kind == "closed":
        return cupboard(R, w, 0.42, 0.62, max(2, int(round(w / 0.43)))), "cupboard", "cabinet", 0.0, {}
    if kind == "cubby":
        return (_rattan(R, B.cubbies(M, w, 0.62 if low else 1.25, BIN_COLS, d=0.38, n=2 if low else 3, seed=P.seed + k,
                                     frame=fin(R, 0))), "cubbies", "storage", 0.0, {})
    if kind == "chest":
        return toy_chest(R, w=w), "toy_chest", "chest", 0.0, {}
    if kind == "baskets":
        return open_shelf(R, w, 0.38, 0.62 if low else 1.0, rows=2 if low else 3, seed=k), "basket_shelf", "storage", \
            0.0, {}
    if kind == "bookcase":
        return (_rattan(R, B.bookcase(M, w, 0.62 if low else 1.6, 0.3, 2 if low else 4, BOOK_COLS, P.seed + 5 + k,
                                      carcass=fin(R, 0, "frame"), deco=0.3, fill=0.85)), "bookcase", "bookshelf", 0.0, {})
    if kind == "wardrobe":
        return cupboard(R, w, 0.55, 1.85, 2 if w > 0.6 else 1, tall=True), "wardrobe", "wardrobe", 0.0, {}
    if kind == "drawers":
        return drawer_unit(R, w, 0.45, 0.62 if low else 1.0, 3 if low else 5), "drawers", "dresser", 0.0, {}
    from .bedroom3 import clothes_rail
    return clothes_rail(M, w), "clothes_rail", "clothes_rack", 0.0, {}


def _storage(R, lp, bed, bl, cam, fails):
    P, M = R.P, R.M
    kind, place = lp["sto"], lp["sto_place"]
    w = STO_W.get(lp["sto_w"], STO_STD_W[kind])
    gap = 0.005 if kind == "shelves" else 0.01
    if place == "window":
        parts, base, typ, z, kw = _sto_parts(R, kind, min(w, 1.3), True)
        o = R.proc_wall(parts, base, typ, 2, WIN_S, z=z, gap=gap, **kw)
    elif place == "bed_foot":
        parts, base, typ, z, kw = _sto_parts(R, kind, w, True)
        lo, hi = parts.bbox()
        fx, fy = PL.local(bed, 0.0, -(bl / 2 + 0.04 + (hi[1] - lo[1]) / 2))
        o = R.proc(parts, base, typ, fx, fy, bed["yaw"])
    else:
        wall = 2 if place == "back" else 3
        zn = PL.zone(R, wall, STO_D[kind], None, GAPS_CR)
        if zn is None:
            fails.append("storage:no_run")
            return None
        _, s0, s1 = zn
        w = min(w, s1 - s0 - 0.1)

        def far(s):
            x, y, _ = core.on_wall(R.sh, wall, s, 0.3, 0.0)
            return math.hypot(x - cam.o[0], y - cam.o[1])
        s = max((s0 + 0.05 + w / 2, s1 - 0.05 - w / 2), key=far)
        parts, base, typ, z, kw = _sto_parts(R, kind, w, False)
        o = R.proc_wall(parts, base, typ, wall, s, z=z, gap=gap, **kw)
    R.storage = _ok(R, cam, o, "storage", fails)
    if lp["sto_two"] == "yes":
        if kind == "shelves":
            wall, s = R.above_bed3
            s = min(max(s, 1.0), R.wall_len(wall) - 1.0)
            o = R.proc_wall(wall_shelves(R), "wall_shelves", "shelf", wall, s, z=1.95, gap=0.005,
                            placement="wall_mounted")
        elif kind in ("closed", "wardrobe"):
            o = R.proc_wall(cupboard(R, 0.48, 0.52, 1.85, 1, tall=True), "wardrobe", "wardrobe", 2, 0.28, gap=0.01)
        elif kind == "drawers":
            o = R.proc_wall(drawer_unit(R, 0.48, 0.45, 1.2, 6), "drawer_tower", "dresser", 2, 0.28, gap=0.01)
        else:
            o = R.proc_wall(_rattan(R, B.cubbies(M, 0.48, 1.45, BIN_COLS[::-1], d=0.38, n=4, seed=P.seed + 1,
                                                frame=fin(R, 0))), "cubby_tower", "storage", 2, 0.28, gap=0.01)
        _ok(R, cam, o, "storage2", fails)
    return R.storage


def _act_group(R, lp, wall, shift, cam):
    P, M = R.P, R.M
    act, seat, size = lp["act"], lp["act_seat"], lp["act_size"]
    hx = _hex(P, "activity3")
    ya = ACT_Y[act]
    (px, py), (ux, uy), (nx, ny), _ = core.wall_frame(R.sh, wall)
    dyaw = math.atan2(nx, -ny) - PI / 2
    s_a = {3: R.D - ya, 2: R.W - 1.7}[wall] + shift
    fails = []

    def s_of(y):
        return s_a + (ya - y)

    def xy(x, y):
        s = s_of(y)
        return px + ux * s + nx * x, py + uy * s + ny * x

    def on_wall(parts, base, typ, y, gap, z=0.0, **kw):
        return _ok(R, cam, R.proc_wall(parts, base, typ, wall, s_of(y), z=z, gap=gap, **kw), base, fails)

    def on_floor(parts, base, typ, x, y, yaw, **kw):
        X, Y = xy(x, y)
        return _ok(R, cam, R.proc(parts, base, typ, X, Y, yaw + dyaw, **kw), base, fails)

    def soft_seat():
        X, Y = xy(*SOFT_XY[act])
        part = {"bean_bag": bean_bag, "pouf": pouf, "egg_chair": egg_chair}[seat](M, hx or UPH_CR["col"])
        typ = {"bean_bag": "bean_bag", "pouf": "pouf", "egg_chair": "chair"}[seat]
        yaw = math.atan2(cam.o[0] - X, -(cam.o[1] - Y))
        return _ok(R, cam, R.proc(part, seat, typ, X, Y, yaw), seat, fails)
    soft = seat != "standard"
    if act == "art":
        on_wall(easel(R), "easel", "easel", 2.05, 0.06)
        t = on_floor(kid_table(R), "kids_table", "table", 0.95, 1.3, 0.0)
        if t:
            R.act_top = dict(R.top_of(t), id=t["id"])
            cx, cy = PL.local(t, -0.08, 0.0)
            R.put(R.proc(craft_items(R), "craft", "decor", cx, cy, t["yaw"], t["z"] + t["size"][2], on=t["id"],
                         placement="on_top"))
        if soft:
            soft_seat()
        else:
            on_floor(kid_chair(R), "kids_chair", "chair", 1.6, 1.3, -PI / 2)
            if size != "compact":
                on_floor(kid_chair(R, i=2), "kids_chair", "chair", 0.95, 0.72, PI)
    elif act == "reading":
        on_wall(low_bookcase(R), "low_bookcase", "bookshelf", 1.9, 0.01)
        if soft:
            soft_seat()
        else:
            a = R.pick("bean_bag", None)
            if a is not None:
                X, Y = xy(0.85, 1.0)
                _ok(R, cam, R.aobj(a, "bean_bag", X, Y, -0.35 + dyaw, 0.0, 1.0, "textile"), "bean_bag", fails)
        if size != "compact":
            for k, (x, y, st) in enumerate(((1.55, 1.85, 3), (1.95, 1.15, 1))):
                cp = B.floor_cushion6(M, ("#e9c46a", "#e76f51", "#2a9d8f")[k % 3], "cotton", stack=st)
                on_floor(cp, "floor_cushion", "cushion", x, y, 0.3 * k)
    elif act == "music":
        on_wall(piano(R), "piano", "piano", 1.75, 0.02)
        soft_seat() if soft else on_floor(stool(R), "piano_stool", "stool", 0.88, 1.75, 0.0)
    else:
        dk = lp["act_desk"]
        if dk == "floating":
            o2 = on_wall(desk3(R, dk), "desk", "desk", 1.75, 0.02, z=0.72, placement="wall_mounted")
        else:
            o2 = on_wall(desk3(R, dk), "desk", "desk", 1.75, 0.02)
        if o2:
            R.act_top = dict(R.top_of(o2), id=o2["id"])
        soft_seat() if soft else on_floor(kid_chair(R, 0.38, 0.44, 0.38), "desk_chair", "chair", 0.95, 1.6, -PI / 2)
    if size == "large":
        p = core.Parts()
        p.mat("r", **{"rgb": B.rgb(hx or "#9cc5a1"), "rough": 0.9})
        p.mat("e", **{"rgb": B.rgb("#f4efe3"), "rough": 0.9})
        p.box([0, 0, 0.018], [1.9, 1.5, 0.008], "r")
        p.box([0, 0, 0.0235], [1.6, 1.2, 0.003], "e")
        X, Y = xy(1.15, ya - 0.45)
        R.put(R.proc(p, "play_rug", "rug", X, Y, dyaw, layer="floor"))
        on_floor(pouf(M, "#e76f51"), "pouf", "pouf", 1.9, ya + 0.55, 0.0)
    R.act_wall3 = (wall, s_of(1.95))
    return fails


def _arrange_param(R, lp):
    P = R.P
    W, D = R.W, R.D
    cam = view.EyeCam(R.sh)
    fails = []
    R.bed3, R.ns_top, R.top_under, R.act_top, R.act3, R.gen3 = (None, 0.0, 0.0, 0.0, 0.0, [0.0]), None, None, None, \
        lp["act"], True
    R.above_bed3, R.act_wall3, R.storage = None, None, None
    place = lp["bed_place"]
    with _Fin(R, lp["bed_col"], _hex(P, "bedtype")):
        bp, tops = bed_parts(R, float(lp["bed_w"]), 1.95, lp["form"], lp["bed_head"])
    sgn = OPEN_SIDE[place]
    if sgn > 0:
        _mirror_x(bp)
    lo, hi = bp.bbox()
    bw, bl = hi[0] - lo[0], hi[1] - lo[1]
    x, y, yaw = _bed_pose(R, place, bw, bl)
    bed = _ok(R, cam, R.proc(bp, "bed", "bed", x, y, yaw), "bed", fails)
    R.bed3 = (bed, x, y, bw, bl, tops)
    if bed is None:
        return fails
    R.above_bed3 = (3, D - y) if place == "centre_left" else (2, W - x)
    nx_, ny_ = PL.local(bed, sgn * (bw / 2 + 0.25), bl / 2 - 0.18)
    ns = _ok(R, cam, R.proc(nightstand(R), "nightstand", "nightstand", nx_, ny_, yaw), "nightstand", fails)
    R.ns_top = dict(R.top_of(ns), id=ns["id"]) if ns else None
    with _Fin(R, lp["sto_col"], _hex(P, "storage3")):
        _storage(R, lp, bed, bl, cam, fails)
    wall = 3 if lp["act_place"] == "left" else 2
    with _Fin(R, lp["act_col"], _hex(P, "activity3")):
        for sh in SHIFTS:
            sn = (len(R.objs), dict(R.count), len(R.dropped), len(R.tops))
            R.act_top = None
            f = _act_group(R, lp, wall, sh, cam)
            if not f:
                break
            del R.objs[sn[0]:]
            R.count = sn[1]
            del R.dropped[sn[2]:]
            del R.tops[sn[3]:]
        else:
            R.act_top, R.act_wall3 = None, None
            fails.append("activity")
    return fails


def _consistent(lp) -> bool:
    if lp["sto"] in TALL_STO and lp["sto_place"] in ("window", "bed_foot"):
        return False
    if lp["sto"] == "shelves" and lp["sto_place"] == "bed_foot":
        return False
    if lp["sto_two"] == "yes" and lp["sto"] in ("chest", "rail"):
        return False
    return True


SPACE = PL.LayoutSpace(values=SPACE_VALUES, geo_keys=GEO_KEYS, presets=PRESETS, arrange=_arrange,
                       consistent=_consistent, keep=("front_fill3", "curtain_extra3", "sheer_closed3", "lamps_placed3"),
                       groups=(("bed", BED_GEO, ("bed", "nightstand")), ("storage", STO_GEO, ("storage", "storage2")),
                               ("activity", ACT_GEO, ("activity",))),
                       kinds=("form", "sto", "act", "act_seat"),


                       counts=("sto_two", ("act_size", lambda b, P, v: "large" in (v, b["act_size"]) or
                                           b["act"] == "reading" or (b["act"] == "art" and b["act_seat"] == "standard"))))


def _raw(P):
    raw, rank, strict = {}, {}, False
    for kind in ("bedtype", "storage3", "activity3"):
        prm = P.kind[kind][2]
        raw.update({k: v for k, v in prm.items() if k in SPACE_VALUES})
        rank.update(prm.get("rank") or {})
        strict = strict or bool(prm.get("strict"))
    preset = "|".join(P.kind[k][2]["kind"] for k in ("bedtype", "storage3", "activity3"))
    if rank and not strict:
        pre = PRESETS[preset]
        for k in PLACE_KEYS:
            vals = SPACE_VALUES[k]


            pr = dict(rank.get(k) or {v: 0.5 if v == pre[k] else 0.5 / (len(vals) - 1) for v in vals})
            third = sorted(pr.values(), reverse=True)[:PL.TOPK][-1]
            if pr.get(pre[k], 0.0) < third:
                pr[pre[k]] = third
            rank[k] = pr
    if rank:
        raw["rank"] = rank
    if strict:
        raw["strict"] = True
    return raw, preset


def diversity_plans():
    out = []
    for form, bw, bp in itertools.product(*(BED_VALUES[k] for k in BED_GEO)):
        for sto, sp, two in itertools.product(STORE_VALUES["sto"], STORE_VALUES["sto_place"], STORE_VALUES["sto_two"]):
            for act, ap in itertools.product(ACT_VALUES["act"], ACT_VALUES["act_place"]):
                lp = dict(PRESETS["single|closed|art"], form=form, bed_w=bw, bed_place=bp, sto=sto, sto_place=sp,
                          sto_two=two, act=act, act_place=ap)
                if not _consistent(lp):
                    continue
                plan = {"bed_type": {"label": "b", "base": "Single Bed",
                                     "override": dict(form=form, bed_w=bw, bed_place=bp, strict=True)},
                        "storage_solution": {"label": "s", "base": "Closed Cupboards",
                                             "override": dict(sto=sto, sto_place=sp, sto_two=two, strict=True)},
                        "activity_zone": {"label": "a", "base": "Art & Craft Corner",
                                          "override": dict(act=act, act_place=ap, strict=True)}}
                out.append((plan, {"bed": f"{form}/{bp}", "storage": f"{sto}/{sp}", "activity": f"{act}/{ap}"}))
    return out


def children_room(R):
    hints(R)
    P, M = R.P, R.M
    W, D = R.W, R.D
    R.front_fill3 = lambda _R: None
    R.curtain_extra3 = 0.06
    R.sheer_closed3 = True
    R.lamps_placed3 = True

    raw, preset = _raw(P)
    PL.place(R, SPACE, raw, preset)
    bed, _bx, _by, bw, bl, tops = R.bed3
    act = R.act3

    fx = P.fx_kinds
    L = P.light
    if "cr_warm" in fx:


        if R.ns_top:
            t = R.ns_top
            R.put(R.proc(warm_lamp(M, "table", L), "table_lamp", "table_lamp", t["x"], t["y"], t["yaw"], t["z"],
                         on=t["id"], placement="on_top"))
        extra = tuple(PL.floor_spots(R)[:4]) if R.gen3 else ()
        for (x, y) in ((2.42, 2.7), (2.42, 2.4), (2.6, 3.2)) + extra:
            if R.put(R.proc(warm_lamp(M, "floor", L), "standing_lamp", "lamp_floor", x, y, 0.0)) is not None:
                break
    if "cr_task" in fx:
        st = L.get("s_task", 150.0)

        def lamp_at(parts, bx, by, yaw, z=0.0, **kw):
            lo_, hi_ = parts.bbox()
            dx, dy = B.rot(0.0, (lo_[1] + hi_[1]) / 2, yaw)
            typ = "lamp_floor" if not kw.get("on") else "desk_lamp"
            return R.put(R.proc(parts, "task_lamp", typ, bx + dx, by + dy, yaw, z, **kw))
        if R.ns_top:
            t = R.ns_top
            lamp_at(anglepoise(M, s=st), t["x"] - 0.06, t["y"], PI / 2, t["z"], on=t["id"], placement="on_top")
        ok = None
        if R.act_top and act == "study":
            t = R.act_top
            ok = lamp_at(anglepoise(M, s=st), t["x"] - 0.1, t["y"] + 0.3, 0.0, t["z"], on=t["id"], placement="on_top")
        if ok is None:
            extra = tuple((x_, y_, 0.0) for x_, y_ in PL.floor_spots(R)[:4]) if R.gen3 else ()
            for (x, y, yaw) in ((1.8, 2.1, -PI / 2), (2.55, 2.2, -PI / 2), (1.5, 0.75, -PI / 2), (3.6, 2.9, PI / 2),
                                (2.9, 1.2, PI)) + extra:
                if lamp_at(anglepoise(M, floor=True, s=st), x, y, yaw) is not None:
                    break
    if "cr_pendant" in fx:
        pp = playful_pendant(M, r=PENDANT_R, cord=PENDANT_CORD, L=L)
        lo_, hi_ = pp.bbox()
        R.put(R.proc(pp, "pendant", "ceiling_lamp", *PENDANT_XY, 0.0, H_ - (hi_[2] - lo_[2]) - 0.005, layer="ceiling",
                     placement="ceiling"))
    if "cr_fairy" in fx:
        for (wall, s, Lw, loops) in ((3, D / 2, D - 0.3, 5), (2, W / 2, W - 0.3, 6)):
            fp = fairy_string(M, Lw, loops)
            lo_, hi_ = fp.bbox()
            R.put(R.proc_wall(fp, "fairy_lights", "string_lights", wall, s, z=H_ - 0.035 - (hi_[2] - lo_[2]), gap=0.012,
                              placement="wall_mounted", ko_ok=True))

    th = P.decor.get("theme")
    above_bed = R.above_bed3 or (2, W - bl / 2 - 0.02)
    if th == "cr_prints":
        n = 0
        for k, (dx, w_, h_) in enumerate(((-0.62, 0.42, 0.5), (0.0, 0.52, 0.4), (0.62, 0.42, 0.5))):
            if R.put(R.proc_wall(print_frame(R, w_, h_, k), "art", "painting", above_bed[0], above_bed[1] + dx,
                                 z=1.95 + (0.5 - h_) / 2,
                                 gap=0.02, placement="wall_mounted")) is not None:
                n += 1
        for k, z in enumerate((1.05, 1.65)):
            R.put(R.proc_wall(print_frame(R, 0.4, 0.5, 3 + k), "art", "painting", 2, 0.27, z=z, gap=0.02,
                              placement="wall_mounted"))
        if n == 0:
            for k, s in enumerate((1.05, 1.75)):
                R.put(R.proc_wall(print_frame(R, 0.3, 0.22, 5 + k), "art", "painting", 2, s, z=2.43, gap=0.02,
                                  placement="wall_mounted", ko_ok=True))
    elif th == "cr_learn":


        aw_, as_ = R.act_wall3 or (3, D - 1.95)
        R.put(R.proc_wall(chalkboard(M, 1.0, 0.7, letters=True), "board", "board", aw_, as_, z=1.45, gap=0.02,
                          placement="wall_mounted"))
        mp = R.put(R.proc_wall(world_map(M, 1.35, 0.5), "world_map", "painting", above_bed[0], above_bed[1], z=1.95,
                               gap=0.01,
                               placement="wall_mounted"))
        if mp is None:
            R.put(R.proc_wall(world_map(M, 0.8, 0.26), "world_map", "painting", 2, 1.4, z=2.42, gap=0.01,
                              placement="wall_mounted", ko_ok=True))
        g = R.pick("globe", None, w=(0.25, 0.42), h=(0.32, 0.5))
        if g is not None:
            extra = tuple(PL.floor_spots(R)[:4]) if R.gen3 else ()
            for (x, y) in ((2.6, 2.5), (3.3, 2.7), (2.2, 1.0)) + extra:
                if R.put(R.aobj(g, "globe", x, y, 0.3, 0.0, 1.3, None)) is not None:
                    break
    elif th == "cr_plush":
        cols = ["#b07a4a", "#e79ab0", "#7fa8d6", "#f0c64a", "#f2efe9", "#9a9a9a", "#c98b5a"]
        _, bx_, by_, bw_, bl_, tops_ = R.bed3
        if bed is not None and R.gen3:
            zt, dyaw = tops_[0] + 0.06, bed["yaw"] - PI / 2
            spots = [(dy, 0.97 + 0.25 * k - bl_ / 2, 0.15 * k, cols[k], 0.46, zt) for k, dy in enumerate((-0.2, 0.18))]
            spots.append((-0.1, bl_ / 2 - 0.58, 0.0, cols[2], 0.4, tops_[1] + 0.06) if len(tops_) > 1 else
                         (0.0, 0.47 - bl_ / 2, 0.0, cols[2], 0.4, zt))
            for (dx_, dy_, yw, c_, h_, z_) in spots:
                X, Y = PL.local(bed, dx_, dy_)
                R.put(R.proc(teddy(M, c_, h_), "plush", "plush_toy", X, Y, yw + dyaw, z_, on=bed["id"]))
        elif bed is not None:
            zt = tops_[0] + 0.06
            for k, dy in enumerate((-0.2, 0.18)):
                R.put(R.proc(teddy(M, cols[k], 0.46), "plush", "plush_toy", bl_ - 0.95 - 0.25 * k, by_ + dy, 0.15 * k, zt,
                             on=bed["id"]))
            if len(tops_) > 1:
                R.put(R.proc(teddy(M, cols[2], 0.4), "plush", "plush_toy", 0.6, by_ - 0.1, 0.0, tops_[1] + 0.06, on=bed["id"]))
            else:
                R.put(R.proc(teddy(M, cols[2], 0.4), "plush", "plush_toy", bl_ - 0.45, by_, 0.0, zt, on=bed["id"]))
        for k, (x, y, h_) in enumerate(((2.35, 1.85, 0.55), (2.95, 2.45, 0.5), (1.8, 2.55, 0.48), (3.3, 1.6, 0.44))):
            R.put(R.proc(teddy(M, cols[3 + k], h_), "plush", "plush_toy", x, y, 0.4 + 0.15 * k))

    F = P.feature
    if F and F.get("kids"):
        _put_wall(R, feature_parts(R, F["kids"]), "feature", "wall_panel", 3, D / 2, gap=0.001,
                  placement="wall_mounted", layer="skin")

    fl = P.kind["floor3"][2]
    if fl.get("rug3"):
        p = core.Parts()
        p.mat("b", **{"rgb": B.rgb("#3d5a80"), "rough": 0.9})
        p.mat("f", **{"rgb": B.rgb("#d9c7a7"), "rough": 0.9})
        p.box([0, 0, 0.005], [2.3, 1.6, 0.01], "b")
        p.box([0, 0, 0.0115], [2.0, 1.3, 0.003], "f")
        R.put(R.proc(p, "rug", "rug", 2.5, 1.75, 0.0, layer="floor"))
    if fl.get("foam3"):
        mat = {"pat": {"kind": "foam", "cols": [B.rgb(c) for c in ("#e53935", "#fdd835", "#1e88e5", "#43a047")],
                       "tile": [4.2, 4.2], "n": 7, "seed": 2}, "rough": 0.75}
        R.put(R.proc(B.floor_skin(mat, W - 0.02, D - 0.02, 0.014), "foam_mats", "floor_mat", W / 2, D / 2, 0.0,
                     layer="floor"))
    if fl.get("cork3"):
        mat = {"pat": {"kind": "foam", "cols": [[0.8, 0.64, 0.45], [0.7, 0.53, 0.35], [0.55, 0.4, 0.25], [0.86, 0.72, 0.52]],
                       "tile": [1.0, 1.0], "n": 60, "seed": 7}, "rough": 0.55}
        R.put(R.proc(B.floor_skin(mat, W - 0.02, D - 0.02), "cork_skin", "floor_skin", W / 2, D / 2, 0.0, layer="floor"))
    R.focus = [(2.25, 1.9)]
    R.plant_spots = []
    R.lamp_spots = []
    R.art_wall3 = 2
    R.post3 = post3


def post3(R, room):
    P, M = R.P, R.M
    win = P.window
    if win.get("print3"):
        pat = {"pat": {"kind": "stripes", "cols": [B.rgb(win["col"]), B.rgb("#f6e7c1")], "tile": [0.5, 0.5], "n": 4},
               "rough": 0.85}
        for o in R.objs:
            if str(o["id"]).startswith("curtain") and isinstance(o.get("proc"), dict):
                o["proc"]["mats"]["c"] = pat
                _rehash(o)
    if win.get("roller3"):
        R.objs[:] = [o for o in R.objs if not str(o["id"]).startswith("blinds")]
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
            R.put(R.proc_wall(p, "roller_blind", "window_blind", w, o0 + wd / 2, z=sill + h + 0.08 - (hi[2] - lo[2]),
                              gap=0.004, placement="wall_mounted", ko_ok=True))
    fl = P.kind["floor3"][2]
    if fl.get("carpet3"):
        m = core.catalog()["mat_by_id"].get(P.floor["material"]) or {}
        t = core.fit_tint(m.get("mean_srgb") or [0.5, 0.5, 0.5], core.hex2rgb(fl["carpet3"]),
                          ((-0.5, 0.5), (0.0, 2.0), (0.4, 1.6)))
        if t and t != [0.0, 1.0, 1.0]:
            room["floor"]["hsv_tint"] = t


BUILDERS3[ROOM] = children_room
