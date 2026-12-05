from __future__ import annotations

import itertools
import math
import random

from . import build as B, core, param_layout as PL, spec3, view
from .living3 import BUILDERS3
from .rooms import PI, decor_on_tops, floor_plants, hints, put_asset

ROOM = "gallery"
W_, D_, H_ = 8.4, 6.4, 3.4

WALL_GAL = {"Gallery White": "#f4f3ef", "Terracotta": spec3.WALL["Terracotta"],
            "Deep Red": "#8c1c22", "Navy Blue": "#22355c",
            "Charcoal": "#3a3d42", "Blush Pink": "#ebc6c2"}
HANG_GAL = {"Sparse Single Row": dict(kind="row"), "Salon Hang": dict(kind="salon"),
            "Symmetrical Grid": dict(kind="grid"), "Hung from Rail": dict(kind="rail")}
ART_GAL = {"Abstract Paintings": dict(kind="abstract"), "Black-and-White Photographs": dict(kind="photo"),
           "Classical Paintings": dict(kind="classical"), "Textile Hangings": dict(kind="textile")}
FEATURE_GAL = {"Plain Paint": None, "Exposed Brick": dict(material="acg:Bricks051", tile=1.0),
               "Wood Panelling": dict(slats="acg:Wood048", pitch=0.2, sw=0.188, depth=0.02),


               "Raw Concrete": dict(material="acg:Concrete031", tile=1.0, formwork=True)}
FLOOR_GAL = {"Polished Concrete": dict(surface="acg:Concrete030"), "Herringbone Parquet": dict(surface="acg:WoodFloor034"),
             "Large Format Tile": dict(surface="acg:Tiles076", tiles=True), "Terrazzo": dict(surface="acg:Terrazzo013")}
DISPLAY_GAL = {"White Plinths": dict(kind="plinths"), "Glass Vitrines": dict(kind="vitrines"),
               "Freestanding Partitions": dict(kind="partitions")}
SEAT_GAL = {"No Seating": dict(kind="none"), "Simple Benches": dict(kind="benches"), "Lounge Sofas": dict(kind="lounge")}


ARR_GAL = {"Along the Walls": dict(p="walls"), "One Central Group": dict(p="center"), "Two Separate Groups": dict(p="two"),
           "Central Row": dict(p="row"), "Scattered Clusters": dict(p="clusters"), "Central Island": dict(p="island")}
LIGHT_GAL = {
    "Bright Daylight": dict(spec3.LIGHT3["Bright Daylight"], hdri="reading_room"),


    "Warm Lamp Glow": dict(cct=2600, W=80, win=0, wcct=6500, lamps=True, fx=["g_lamps"], hdri="fireplace", hdri_s=0.3,
                           ev=-3.0, lamp_cct=1900, shade_s=6.0, pool_cct=2400, pool_s=1800.0, backdrop=spec3.NIGHT),
    "Picture Lights in the Dark": dict(cct=3000, W=80, win=0, wcct=6500, lamps=False, fx=["g_picture"], hdri="fireplace",
                                       hdri_s=0.3, ev=-0.1, backdrop=spec3.NIGHT),
    "Cool Bright Overhead": dict(cct=6500, W=400, win=0, wcct=6500, lamps=False, fx=["downlights"],
                                 hdri="photo_studio_01", hdri_s=0.3, ev=0.2, backdrop=spec3.NIGHT),
}
DECOR_GAL = {"No Decor": dict(theme="bare", n=0, art=0, cats={}, bare=True), "Floor Plants": dict(theme="g_plants", cats={}),
             "Floor Sculptures": dict(theme="g_sculpt", cats={}), "Clock, Trunk & Globe": dict(theme="g_vintage", cats={}),
             "Video Screens": dict(theme="g_screens", cats={})}
KIT_GAL = dict(kit="scandi", wood="acg:Wood049", rough=0.45, metal="black",
               styles={"modern_minimalist": 0.6, "contemporary": 0.4}, materials={"fabric": 0.6, "wood": 0.2, "metal": 0.2})
UPH_GAL = dict(col="#7d8186", pillow="#9a9ea3", kind="cotton", pref={"fabric": 1.0})

spec3.SPEC[ROOM] = {
    "hanging_style": ("hang3", HANG_GAL),
    "art_type": ("art3", ART_GAL),
    "wall_color": ("wallcol", WALL_GAL),
    "feature_wall": ("fwall", FEATURE_GAL),
    "flooring_type": ("floor3", FLOOR_GAL),
    "display_fixtures": ("display3", DISPLAY_GAL),
    "seating_integration": ("gseat3", SEAT_GAL),
    "furniture_arrangement": ("arrange3", ARR_GAL),
    "lighting_scheme": ("light3", LIGHT_GAL),
    "decor_theme": ("decor3", DECOR_GAL),
}
spec3.JEV_ALIAS[ROOM] = {}
spec3.ROOM_FIXED[ROOM] = {"fstyle": ("Fixed", KIT_GAL), "uphol": ("Fixed", UPH_GAL),
                          "window3": ("Fixed", dict(kind="sheer"))}
spec3.EXPOSURE[ROOM] = 0.2
spec3.FEATURE_WALL_IDX[ROOM] = 2

BRIGHT = [["#e63946", "#f4a261", "#2a9d8f", "#1d3557"], ["#ffb703", "#219ebc", "#fb8500", "#023047"],
          ["#ef476f", "#ffd166", "#06d6a0", "#118ab2"], ["#d62828", "#f77f00", "#fcbf49", "#003049"]]
GREYS = [["#bdbdbd", "#f0f0f0", "#4a4a4a", "#ffffff"], ["#9e9e9e", "#e0e0e0", "#2e2e2e", "#f5f5f5"],
         ["#cfcfcf", "#fafafa", "#616161", "#e8e8e8"]]


OLD = [["#9fb0b8", "#e6d6a8", "#4b4a2a", "#c98f3c"], ["#c3b48a", "#ead9b0", "#3f4a2e", "#b5763a"]]
TEXTILE = [["#b5482f", "#e6c27a", "#22355c", "#f1e9d6"], ["#2e5e4e", "#d9a441", "#8c3b2e", "#efe8dc"],
           ["#1f3b5a", "#c65d3b", "#e9d8b4", "#3d3d3d"]]


def artwork(R, w, h, i):
    M = R.M
    k = R.P.kind["art3"][2]["kind"]
    seed = R.P.seed * 100 + i
    if k == "abstract":
        return B.painting(M, w, h, "canvas", BRIGHT[i % 4], seed, ("stripes", "mosaic", "dots", "checker", "diamond")[i % 5],
                          depth=0.045)
    p = core.Parts()
    if k == "photo":
        fw = 0.035
        p.mat("fr", **M.paint("#111111", 0.4))
        p.mat("mt", **M.paint("#f7f7f5", 0.8))
        p.mat("im", pat={"kind": ("mural", "fresco")[i % 2], "cols": [B.rgb(c) for c in GREYS[i % 3]], "tile": [w, h],
                         "seed": seed}, rough=0.6)
        for (cx, cz, sx, sz) in ((0, fw / 2, w, fw), (0, h - fw / 2, w, fw), (-w / 2 + fw / 2, h / 2, fw, h),
                                 (w / 2 - fw / 2, h / 2, fw, h)):
            p.box([cx, 0, cz], [sx, 0.03, sz], "fr")
        p.box([0, 0.004, h / 2], [w - 2 * fw, 0.02, h - 2 * fw], "mt")
        m = 0.16 * min(w, h)
        p.box([0, -0.0075, h / 2], [w - 2 * fw - 2 * m, 0.003, h - 2 * fw - 2 * m], "im")
        return p
    if k == "classical":
        fw = min(0.11, 0.12 * min(w, h))
        p.mat("fr", **M.metal("gold"))
        p.mat("fi", **{"rgb": [0.55, 0.4, 0.16], "metal": 1.0, "rough": 0.35})
        for (cx, cz, sx, sz) in ((0, fw / 2, w, fw), (0, h - fw / 2, w, fw), (-w / 2 + fw / 2, h / 2, fw, h),
                                 (w / 2 - fw / 2, h / 2, fw, h)):
            p.box([cx, 0, cz], [sx, 0.07, sz], "fr")


        fl = 0.03
        for (cx, cz, sx, sz) in ((0, fw + fl / 2, w - 2 * fw, fl), (0, h - fw - fl / 2, w - 2 * fw, fl),
                                 (-w / 2 + fw + fl / 2, h / 2, fl, h - 2 * fw), (w / 2 - fw - fl / 2, h / 2, fl, h - 2 * fw)):
            p.box([cx, -0.02, cz], [sx, 0.012, sz], "fi")
        iw, ih = w - 2 * fw, h - 2 * fw
        if i % 2 == 0:
            p.mat("cv", pat={"kind": "mural", "cols": [B.rgb(c) for c in OLD[(i // 2) % 2]], "tile": [iw, ih],
                             "seed": seed}, rough=0.7)
            p.box([0, 0.0, h / 2], [iw, 0.03, ih], "cv")
        else:
            p.mat("cv", **M.paint("#4a3a26", 0.7))
            p.mat("bd", **M.paint("#15110d", 0.7))
            p.mat("sk", **M.paint("#dcb28a", 0.6))
            p.mat("hr", **M.paint("#2a1c12", 0.7))
            p.mat("cl", **M.paint("#ece4d2", 0.6))
            p.box([0, 0.0, h / 2], [iw, 0.03, ih], "cv")
            p.sph([0, -0.016, fw + ih * 0.16], 1.0, "bd", sc=(iw * 0.42, 0.002, ih * 0.3))
            p.sph([0, -0.018, fw + ih * 0.4], 1.0, "cl", sc=(iw * 0.17, 0.002, ih * 0.06))
            p.sph([0, -0.019, fw + ih * 0.7], 1.0, "hr", sc=(iw * 0.2, 0.002, ih * 0.2))
            p.sph([0, -0.021, fw + ih * 0.62], 1.0, "sk", sc=(iw * 0.16, 0.002, ih * 0.2))
        return p

    cols = [B.rgb(c) for c in TEXTILE[i % 3]]
    p.mat("cl", pat={"kind": ("diamond", "weave", "stripes")[i % 3], "cols": cols, "tile": [w, w] if i % 3 != 1 else
                     [w / 2, w / 2], "n": (3, 6, 7)[i % 3], "strands": 3, "seed": seed}, rough=0.95)
    p.mat("rd", **{"acg": "acg:Wood066", "tile": [0.5, 0.5], "rough": 0.5})
    p.mat("fg", **M.fabric(TEXTILE[i % 3][3], "cotton", 0.3))
    fr = 0.09
    p.box([0, 0, fr + (h - fr - 0.05) / 2], [w, 0.012, h - fr - 0.05], "cl")
    p.cyl([0, -0.012, h - 0.025], 0.022, w + 0.06, "rd", ax="x", n=16)
    for j in range(int(w / 0.045)):
        p.box([-w / 2 + 0.02 + j * 0.045, 0.0, fr / 2 + 0.005], [0.012, 0.008, fr], "fg")
    return p


def layout(kind):
    out = []
    if kind == "row":
        for s in (2.75, 5.0, 7.25):
            out.append((2, s, 0.98, 1.5, 1.15))
        out.append((3, 1.3, 1.02, 1.35, 1.05))
    elif kind == "salon":


        rng = random.Random(7)
        for (s0, s1, wall) in ((1.85, 8.05, 2), (0.15, 2.3, 3)):
            s = s0
            while s < s1 - 0.3:
                cw = min(rng.choice((0.45, 0.6, 0.75, 0.95, 1.15)), s1 - s)
                z = 0.35 + rng.uniform(0.0, 0.25)
                while True:
                    h = rng.choice((0.32, 0.42, 0.55, 0.7, 0.9))
                    if z + h > 3.2:
                        break
                    w = max(0.28, cw - rng.choice((0.0, 0.08, 0.16, 0.24)))
                    out.append((wall, s + cw / 2 + rng.uniform(-0.03, 0.03) * (cw - w > 0.05), z, w, h))
                    z += h + rng.uniform(0.11, 0.16)
                s += cw + 0.08
    elif kind == "grid":


        for c in range(5):
            for r in range(2):
                out.append((2, 2.5 + c * 1.2, 1.1 + r * 1.03, 0.85, 0.68))
        for c in range(2):
            for r in range(2):
                out.append((3, 0.75 + c * 1.2, 1.1 + r * 1.03, 0.85, 0.68))
    else:
        for (s, zb, w, h) in ((2.55, 1.35, 0.9, 0.7), (3.85, 0.85, 1.0, 1.3), (5.15, 1.55, 0.85, 0.65), (6.35, 1.05, 0.9, 1.0),
                              (7.5, 1.45, 0.8, 0.7)):
            out.append((2, s, zb, w, h))
        for (s, zb, w, h) in ((0.75, 1.3, 0.85, 0.75), (1.85, 0.95, 0.8, 1.05)):
            out.append((3, s, zb, w, h))
    return out


def rail_parts(M, L, drops, z_rail=3.22):
    p = core.Parts()
    p.mat("r", **M.metal("black"))
    p.mat("w", **{"rgb": [0.12, 0.12, 0.12], "metal": 0.5, "rough": 0.4})
    zmin = min(zt for (_x, zt, _w) in drops)
    p.box([0, 0, z_rail - zmin + 0.025], [L, 0.05, 0.05], "r")
    for (x, zt, w) in drops:
        for sx in (-0.32 * w, 0.32 * w):
            p.box([x + sx, -0.012, (z_rail - zmin) / 2 + (zt - zmin)], [0.01, 0.01, z_rail - zt], "w")
    return p, zmin


def picture_light(M, L, s=45.0):
    p = core.Parts()
    p.mat("m", **M.metal("brass"))
    p.mat("e", **M.emit(3000, s, [1.0, 0.95, 0.85]))
    p.box([0, -0.08, 0.035], [L, 0.06, 0.035], "m")
    p.box([0, -0.08, 0.012], [L - 0.02, 0.04, 0.008], "e")
    p.box([0, -0.025, 0.035], [0.03, 0.1, 0.025], "m")
    return p


def vitrine(M, w=0.9, d=0.55, h=1.6, zb=0.9, base=None):
    p = core.Parts()
    p.mat("b", **(base or M.paint("#f3f2ee", 0.45)))
    p.mat("g", **{"rgb": [0.93, 0.96, 0.97], "rough": 0.02, "trans": 1.0})
    p.mat("k", **M.metal("black"))
    p.mat("e", **M.emit(4000, 10.0, [1.0, 1.0, 1.0]))
    p.box([0, 0, zb / 2], [w, d, zb], "b")
    p.box([0, 0, zb + (h - zb) / 2], [w - 0.02, d - 0.02, h - zb], "g")
    e = 0.018
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.box([sx * (w / 2 - e / 2), sy * (d / 2 - e / 2), zb + (h - zb) / 2], [e, e, h - zb], "k")
    for z in (zb + e / 2, h - e / 2):
        for sy in (-1, 1):
            p.box([0, sy * (d / 2 - e / 2), z], [w, e, e], "k")
        for sx in (-1, 1):
            p.box([sx * (w / 2 - e / 2), 0, z], [e, d, e], "k")
    p.box([0, 0, h - 0.03], [w - 0.1, 0.04, 0.008], "e")
    return p


def partition(M, L=2.0, h=2.3, t=0.14, mat=None):
    p = core.Parts()
    p.mat("p", **(mat or M.paint("#f2f1ed", 0.6)))
    p.mat("k", **M.paint("#2a2a2a", 0.6))
    p.box([0, 0, 0.03 + (h - 0.03) / 2], [L, t, h - 0.03], "p")
    for sx in (-L / 2 + 0.25, L / 2 - 0.25):
        p.box([sx, 0, 0.015], [0.5, 0.5, 0.03], "k")
    return p


def partition_cross(M, L=2.2, h=1.4, t=0.14, mat=None):
    p = core.Parts()
    p.mat("p", **(mat or M.paint("#f2f1ed", 0.6)))
    p.mat("k", **M.paint("#2a2a2a", 0.6))
    p.box([0, 0, 0.03 + (h - 0.03) / 2], [L, t, h - 0.03], "p")
    p.box([0, 0, 0.03 + (h - 0.03) / 2], [t, L, h - 0.03], "p")
    for sx in (-1, 1):
        p.box([sx * (L / 2 - 0.2), 0, 0.015], [0.4, 0.4, 0.03], "k")
        p.box([0, sx * (L / 2 - 0.2), 0.015], [0.4, 0.4, 0.03], "k")
    return p


SLOTS = {
    "walls": dict(plinths=[(2.55, 5.6, 0), (3.75, 5.6, 0), (4.95, 5.6, 0), (6.15, 5.6, 0)],
                  vitrines=[(2.7, 5.55, 0), (4.2, 5.55, 0), (5.7, 5.55, 0)],


                  partitions=[(2.75, 5.8, 0.0), (5.5, 5.8, 0.0)],
                  benches=[(0.75, 3.0, PI / 2), (7.45, 5.65, 0)],
                  lounge=((0.62, 3.6, PI / 2), [(1.77, 2.15, PI), (1.77, 5.0, 0.0)], (1.77, 3.6, PI / 2))),


    "island": dict(plinths=[(3.875, 2.95, 0), (4.525, 2.95, 0), (3.875, 3.6, 0), (4.525, 3.6, 0)],
                   vitrines=[(3.72, 3.0, 0), (4.68, 3.0, 0), (4.2, 3.65, 0)],
                   partitions=[(4.2, 3.85, 0), (4.2, 2.55, PI / 2)],
                   benches=[(4.2, 2.25, 0), (4.2, 4.35, 0)],
                   lounge=((4.2, 1.35, PI), [(2.75, 3.3, PI / 2), (5.65, 3.3, -PI / 2)], (4.2, 2.25, 0.0))),


    "clusters": dict(plinths=[(2.0, 4.65, 0.3), (2.6, 4.4, 0.3), (5.65, 4.45, -0.3), (6.25, 4.15, -0.3)],
                     vitrines=[(2.25, 4.55, 0.35), (5.95, 4.35, -0.35), (2.7, 1.65, 0.0)],
                     partitions=[(2.75, 1.75, 0.45), (6.3, 4.9, -0.3)],
                     benches=[(2.45, 3.45, 0.35), (5.7, 3.2, -0.35)],
                     lounge=((2.6, 1.15, PI), [(1.45, 2.05, PI / 2), (3.75, 2.05, -PI / 2)], (2.6, 2.05, 0.0))),
}

BENCH_ISLAND_PART = [(3.35, 2.45, PI / 2), (5.05, 2.45, PI / 2)]

LOUNGE_G1 = ((2.3, 5.0, 0.0), [(1.15, 4.05, PI / 2), (3.45, 4.05, -PI / 2)], (2.3, 4.1, 0.0))


SCULPT_SPOTS = ((0.85, 5.6), (6.95, 5.65), (0.8, 1.45), (3.7, 5.75), (7.75, 3.2), (0.8, 2.15), (5.4, 5.8))


ROW_Y, ROW_X = 3.2, (1.0, 6.9)
ROW_SEQ = {("plinths", "none"): "FFFF", ("plinths", "benches"): "FBFFBF", ("plinths", "lounge"): "FASAF",
           ("vitrines", "none"): "FFF", ("vitrines", "benches"): "FBFBF", ("vitrines", "lounge"): "FASAF",
           ("partitions", "none"): "FF", ("partitions", "benches"): "FBF", ("partitions", "lounge"): "FASA"}
ROW_BENCH = {"plinths": 1.4, "vitrines": 1.3, "partitions": 1.4}
ROW_W = {"plinths": 0.5, "vitrines": 0.9, "partitions": 2.0, "A": 0.8, "S": 1.9}


def row_slots(disp, seat):
    seq = ROW_SEQ[(disp, seat)]
    wd = [ROW_W[disp] if c == "F" else ROW_BENCH[disp] if c == "B" else ROW_W[c] for c in seq]
    L = ROW_X[1] - ROW_X[0]
    gap = 0.6 if (disp == "partitions" and seat == "none") else (L - sum(wd)) / max(1, len(seq) - 1)
    x = (ROW_X[0] + ROW_X[1]) / 2 - (sum(wd) + gap * (len(seq) - 1)) / 2
    xs = []
    for w in wd:
        xs.append(round(x + w / 2, 3))
        x += w + gap
    fx = [(x_, ROW_Y, 0.0) for x_, c in zip(xs, seq) if c == "F"]
    out = dict(plinths=fx, vitrines=fx, partitions=fx, benches=[(x_, ROW_Y, 0.0) for x_, c in zip(xs, seq) if c == "B"],
               bench_len=ROW_BENCH[disp], gap=round(gap, 3))
    if "S" in seq:
        xs_ = xs[seq.index("S")]
        out["lounge"] = ((xs_, ROW_Y, PI), [(x_, ROW_Y, PI) for x_, c in zip(xs, seq) if c == "A"], (xs_, ROW_Y + 0.85, 0.0))
    return out


_LOUNGE_C = ((4.1, 3.45, 0.0), [(2.6, 2.75, PI / 2), (5.6, 2.75, -PI / 2)], (4.1, 2.45, 0.0))


def center_slots(disp, seat):
    out = dict(plinths=[], vitrines=[], partitions=[], benches=[], lounge=_LOUNGE_C, narrow=True)
    if disp == "partitions":
        if seat != "lounge":
            out["cross"] = [(4.1, 3.3, 2.2, 1.4)]
            out["benches"], out["bench_len"] = [(2.7, 3.3, PI / 2), (5.5, 3.3, PI / 2)], 1.4
            return out
        out["partitions"] = [(4.25, 4.35, 0.0), (3.15, 3.05, PI / 2)]
        out["lounge"] = ((4.45, 3.55, 0.0), [(3.95, 2.6, PI / 2), (6.25, 2.9, -PI / 2)], (5.1, 2.7, 0.0))
        return out
    if seat == "lounge":
        out["plinths"] = [(3.27, 4.25, 0), (3.82, 4.25, 0), (4.37, 4.25, 0), (4.92, 4.25, 0)]
        out["vitrines"] = [(3.15, 4.25, 0), (4.1, 4.25, 0), (5.05, 4.25, 0)]
        return out
    out["plinths"] = [(3.83, 3.03, 0), (4.37, 3.03, 0), (3.83, 3.57, 0), (4.37, 3.57, 0)]
    out["vitrines"] = [(3.62, 3.0, 0), (4.58, 3.0, 0), (4.1, 3.6, 0)]
    ys = (2.5, 4.1) if disp == "plinths" else (2.42, 4.15)
    out["benches"] = [(4.1, ys[0], 0.0), (4.1, ys[1], 0.0)]
    return out


def two_slots(disp, seat):
    out = dict(plinths=[], vitrines=[], partitions=[], benches=[], narrow=True)
    lounge = ((2.35, 1.45, PI), [(1.15, 2.35, PI / 2), (3.55, 2.35, -PI / 2)], (2.35, 2.35, 0.0))
    if disp == "partitions":
        if seat == "lounge":
            out["cross"] = [(5.95, 4.45, 2.0, 1.4)]
            out["lounge"] = lounge
        else:
            out["cross"] = [(2.35, 2.0, 1.7, 1.4), (5.95, 4.45, 1.7, 1.4)]
            out["benches"] = [(3.6, 2.0, PI / 2), (5.95, 3.3, 0.0)]
            out["bench_len"] = 1.3
        return out
    if seat == "lounge":
        out["lounge"] = lounge
        out["plinths"] = [(5.68, 4.2, 0), (6.22, 4.2, 0), (5.68, 4.74, 0), (6.22, 4.74, 0)]
        out["vitrines"] = [(5.48, 4.2, 0), (6.44, 4.2, 0), (5.96, 4.8, 0)]
        return out
    out["plinths"] = [(2.08, 2.0, 0), (2.62, 2.0, 0), (5.68, 4.5, 0), (6.22, 4.5, 0)]
    out["vitrines"] = [(1.9, 2.05, 0), (2.85, 2.05, 0), (5.95, 4.55, 0)]
    out["benches"] = [(2.35, 1.4, 0.0), (5.95, 3.9, 0.0)]
    out["bench_len"] = 1.4
    return out


G_LAMP_SPOTS = ((0.5, 5.92), (0.45, 5.05), (6.55, 6.05), (6.7, 5.95), (0.45, 4.2), (2.3, 0.45), (7.95, 1.7))


def warm_floor_lamp(M, L):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("s", **M.emit(L.get("lamp_cct", 1900), L.get("shade_s", 2.0), B.rgb("#e2a65c")))
    p.mat("e", **M.emit(L.get("pool_cct", 2400), L.get("pool_s", 500.0), [1.0, 1.0, 1.0]))
    p.cyl([0, 0, 0.015], 0.19, 0.03, "k", n=24)
    p.cyl([0, 0, 0.88], 0.016, 1.7, "k")
    w, n, r, h, zc = 0.0, 24, 0.3, 0.42, 1.62
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        p.box([r * math.cos(a), r * math.sin(a), zc], [0.012, 2 * math.pi * r / n * 1.08, h], "s", rz=a)
    p.cyl([0, 0, 1.78], 0.26, 0.004, "e", n=28)
    return p


def screen(M, w, h, cols, seed, s=0.9):
    p = core.Parts()
    p.mat("k", **{"rgb": [0.02, 0.02, 0.02], "rough": 0.2})
    for i, c in enumerate(cols):
        p.mat(f"e{i}", rgb=B.rgb(c), emit=s, emit_rgb=B.rgb(c), rough=0.3)
    p.mat("ew", rgb=[1.0, 1.0, 1.0], emit=s, emit_rgb=[1.0, 1.0, 1.0], rough=0.3)
    p.box([0, 0, h / 2], [w, 0.05, h], "k")
    iw, ih, y = w - 0.08, h - 0.08, -0.0265
    z0 = 0.04
    if seed == 1:
        p.box([0, y, z0 + ih * 0.7], [iw, 0.003, ih * 0.6], "e0")
        p.box([0, y, z0 + ih * 0.2], [iw, 0.003, ih * 0.4], "e1")
        p.cyl([iw * 0.25, y - 0.002, z0 + ih * 0.72], ih * 0.14, 0.003, "e2", ax="y", n=28)
        p.arch([-iw * 0.22, y - 0.003, z0], iw * 0.28, 0.002, 0.003, "e3", n=36)
        p.arch([iw * 0.22, y - 0.004, z0], iw * 0.2, 0.002, 0.003, "e1", n=36)
        for dx, rr in ((-0.12, 0.06), (0.0, 0.08), (0.12, 0.06)):
            p.cyl([-iw * 0.15 + dx, y - 0.002, z0 + ih * 0.8], rr, 0.003, "ew", ax="y", n=20)
    else:
        n = len(cols)
        for i in range(n):
            p.box([-iw / 2 + iw * (i + 0.5) / n, y, z0 + ih / 2], [iw / n, 0.003, ih], f"e{i}")
        p.cyl([0, y - 0.002, z0 + ih * 0.55], ih * 0.22, 0.003, "ew", ax="y", n=28)


    p.mat("pk", rgb=[0.03, 0.03, 0.03], emit=0.05, emit_rgb=[1.0, 1.0, 1.0], rough=0.3)
    p.mat("pr", rgb=[0.9, 0.05, 0.05], emit=s, emit_rgb=[1.0, 0.05, 0.05], rough=0.3)
    rd = 0.17 * min(iw, ih) + 0.03
    zc = z0 + ih * 0.5
    p.cyl([0, y - 0.004, zc], rd, 0.003, "pk", ax="y", n=32)
    nt = 9
    for i in range(nt):
        hh = rd * 1.1 * (1 - i / nt)
        p.box([-rd * 0.4 + (i + 0.5) * rd * 1.2 / nt, y - 0.006, zc], [rd * 1.2 / nt + 0.002, 0.003, hh], "ew")
    p.box([0, y - 0.003, z0 + 0.06], [iw * 0.9, 0.003, 0.05], "ew")
    p.box([-iw * 0.45 + iw * 0.3, y - 0.005, z0 + 0.06], [iw * 0.6, 0.003, 0.05], "pr")
    return p


def globe_stand(M, r=0.3, h=1.05):
    p = core.Parts()
    p.mat("w", **{"acg": "acg:Wood066", "tile": [0.5, 0.5], "rough": 0.5})
    p.mat("b", **M.metal("brass"))
    p.mat("o", pat={"kind": "mosaic", "cols": [B.rgb(c) for c in ("#2f6f9f", "#6aa84f", "#d9c27a", "#2f6f9f")],
                    "tile": [0.4, 0.4], "n": 5, "seed": 4}, rough=0.5)
    for a in (0.0, 2 * PI / 3, 4 * PI / 3):
        p.box([0.2 * math.cos(a), 0.2 * math.sin(a), (h - r) / 2], [0.04, 0.04, h - r], "w")
    p.cyl([0, 0, h - r - 0.02], 0.26, 0.03, "w", n=24)
    p.sph([0, 0, h], r, "o", sm=True)
    p.cyl([0, 0, h], r + 0.03, 0.015, "b", ax="y", n=32)
    return p


ARR_VALUES = {
    "form": ("walls", "group", "two", "row", "ring", "scatter"),
    "where": ("centre", "back", "left", "back_left", "front_left", "back_right"),
    "spacing": ("tight", "normal", "wide"),
    "facing": ("inward", "entrance", "back_wall", "left_wall"),
}
ARR_KEYS = tuple(ARR_VALUES)


ARR_PRESET = {"walls": dict(form="walls", where="centre", spacing="normal", facing="inward"),
              "center": dict(form="group", where="centre", spacing="tight", facing="entrance"),
              "two": dict(form="two", where="centre", spacing="tight", facing="inward"),
              "row": dict(form="row", where="centre", spacing="normal", facing="back_wall"),
              "clusters": dict(form="scatter", where="centre", spacing="normal", facing="inward"),
              "island": dict(form="group", where="centre", spacing="normal", facing="inward")}
DISP_VALUES = {
    "kind": ("plinths", "pedestals", "vitrines", "partitions"),
    "n": ("1", "2", "3", "4", "6"),
    "finish": ("white", "black", "light_wood", "dark_wood", "metal", "painted"),
    "height": ("varied", "equal", "low", "tall"),
    "exhibit": ("sculptures", "vases", "mixed", "empty"),
}
DISP_DEFAULT = {"plinths": dict(kind="plinths", n="4", finish="white", height="varied", exhibit="sculptures"),
                "pedestals": dict(kind="pedestals", n="4", finish="white", height="varied", exhibit="sculptures"),
                "vitrines": dict(kind="vitrines", n="3", finish="white", height="varied", exhibit="mixed"),
                "partitions": dict(kind="partitions", n="2", finish="white", height="varied", exhibit="mixed")}
SEAT_VALUES = {
    "kind": ("none", "benches", "sofa", "armchairs", "lounge"),
    "n": ("1", "2", "3", "4"),
    "bench": ("wood", "padded", "slab", "metal"),
    "style": ("modern", "midcentury", "classic", "industrial"),
    "cover": ("fabric", "leather"),
    "colour": ("grey", "dark", "light", "hex"),

}
SEAT_DEFAULT = dict(n="2", bench="wood", style="modern", cover="fabric", colour="grey")
GDECOR_VALUES = {
    "plants": ("0", "2", "4", "6"),
    "sculptures": ("0", "1", "2", "3"),
    "antique": ("none", "clock", "trunk", "globe", "all"),
    "screens": ("0", "1", "2"),
    "objects": ("0", "2", "4"),
    "object_kind": ("books", "vessels", "ornaments", "mix"),
}
GDECOR_PRESET = {"bare": dict(plants="0", sculptures="0", antique="none", screens="0", objects="0", object_kind="mix"),
                 "g_plants": dict(plants="6", sculptures="0", antique="none", screens="0", objects="0", object_kind="mix"),
                 "g_sculpt": dict(plants="0", sculptures="3", antique="none", screens="0", objects="0", object_kind="mix"),
                 "g_vintage": dict(plants="0", sculptures="0", antique="all", screens="0", objects="0", object_kind="mix"),
                 "g_screens": dict(plants="0", sculptures="0", antique="none", screens="2", objects="0", object_kind="mix")}
OBJ_CATS = {"books": {"books": 1}, "vessels": {"vase": 1, "tableware": 1}, "ornaments": {"sculpture": 1, "tabletop_decor": 1},
            "mix": {"books": 1, "vase": 1, "tabletop_decor": 1}}
SEAT_STYLE = {"modern": None, "midcentury": {"mid_century_modern": 1.0},
              "classic": {"traditional_classic": 0.6, "victorian_antique": 0.4},
              "industrial": {"industrial": 0.7, "rustic_farmhouse": 0.3}}
SEAT_COL = {"dark": "#2e2e30", "light": "#e9e4da"}
BENCH_COL = {"grey": "#9a9da1", "dark": "#2e2e30", "light": "#f1f0ec"}
SEAT_COVER = {"fabric": None, "leather": {"leather": 3.0}}
GAP = {"tight": 0.06, "normal": 0.35, "wide": 0.9}
STANDOFF = 0.5
SEAT_GAP = 0.3
GAL_EYE_D = 2.5

WHERE = {"centre": (4.1, 3.3), "back": (4.0, 4.7), "left": (1.9, 3.1), "back_left": (2.1, 4.7),
         "front_left": (2.2, 1.7), "back_right": (5.9, 4.6)}
TWO = {"centre": ((2.35, 2.0), (5.95, 4.45)), "back": ((2.2, 4.6), (5.9, 4.6)),
       "left": ((2.1, 1.8), (2.1, 4.8))}
TWO_OF = {"centre": "centre", "back": "back", "back_left": "back", "back_right": "back", "left": "left",
          "front_left": "left"}
SCATTER = ((1.7, 4.9), (4.4, 2.3), (5.9, 4.7), (2.0, 1.8), (3.6, 4.2), (5.6, 3.1), (1.5, 3.3), (4.6, 5.4),
           (2.9, 2.9), (6.3, 5.7), (3.2, 1.4), (1.2, 5.7))
SCAT_C, SCAT_S = (4.0, 3.6), {"tight": 0.55, "normal": 0.8, "wide": 1.0}
SCAT_YAW = (0.0, 0.5, -0.4, 0.9, -0.8, 0.25, 1.2, -0.15, 0.7, -1.1, 0.4, -0.6)
NUDGE = ((0.0, 0.0),) + tuple((round(r * math.cos(a * PI / 4), 3), round(r * math.sin(a * PI / 4), 3))
                              for r in (0.15, 0.3, 0.5) for a in range(8))
SET_SIZE = {"sofa": (2.0, 0.92), "armchair": (0.85, 0.92), "coffee_table": (1.26, 0.63)}
FACE_YAW = {"entrance": 0.0, "back_wall": PI, "left_wall": -PI / 2, "inward": PI}


def _f(v) -> int:
    return int(str(v))


def _disp(P):
    raw = P.kind["display3"][2]
    d = dict(DISP_DEFAULT[raw["kind"]], **{k: raw[k] for k in DISP_VALUES if k in raw})
    d["hex"] = raw.get("hex")
    return d


def _seat(P):
    raw = P.kind["gseat3"][2]
    d = dict(SEAT_DEFAULT, **{k: raw[k] for k in SEAT_VALUES if k in raw})
    d["hex"] = raw.get("hex")
    return d


def _old_geo(dp, sp) -> bool:
    return (dp["kind"] in ("plinths", "vitrines", "partitions") and dp["n"] == DISP_DEFAULT[dp["kind"]]["n"] and
            dp["height"] == "varied" and (sp["kind"] in ("none", "lounge") or (sp["kind"] == "benches" and sp["n"] == "2")))


def _fin(M, f, hx, white):
    if f == "black":
        return M.paint("#1d1d1f", 0.45)
    if f == "light_wood":
        return {"acg": "acg:Wood049", "tile": [0.6, 0.6], "rough": 0.55}
    if f == "dark_wood":
        return {"acg": "acg:Wood067", "tile": [0.6, 0.6], "rough": 0.3}
    if f == "metal":
        return M.metal("steel")
    if f == "painted" and hx:
        return M.paint(hx, 0.45)
    return M.paint(white, 0.5)


def pedestal(M, h, mat, r=0.2):
    p = core.Parts()
    p.mat("p", **mat)
    p.cyl([0, 0, 0.03], r + 0.05, 0.06, "p", n=28)
    p.cyl([0, 0, h / 2], r, h - 0.08, "p", n=28)
    p.box([0, 0, h - 0.025], [2 * r + 0.1, 2 * r + 0.1, 0.05], "p")
    return p


def _fix_h(dp, k):
    h, kind = dp["height"], dp["kind"]
    if kind in ("plinths", "pedestals"):
        return {"varied": (0.95, 1.12, 0.8, 1.05)[k % 4], "equal": 1.0, "low": (0.45, 0.6)[k % 2],
                "tall": (1.3, 1.45)[k % 2]}[h], 0.0
    if kind == "vitrines":
        return {"low": (1.1, 0.75), "tall": (2.1, 0.9)}.get(h, (1.6, 0.9))
    return {"low": 1.4, "tall": 2.8}.get(h, 2.3), 0.0


def _fix_wd(dp):
    return {"plinths": (0.5, 0.5), "pedestals": (0.5, 0.5), "vitrines": (0.9, 0.55)}.get(dp["kind"], (2.0, 0.5))


def _fixture_body(R, dp, k, x, y, yaw, L=None, h=None):
    M, kind, fin, hx = R.M, dp["kind"], dp["finish"], dp.get("hex")
    hh, zb = _fix_h(dp, k)
    if kind == "plinths":
        if fin == "white":
            parts = B.plinth(M, 0.5, hh)
        else:
            parts = core.Parts()
            parts.mat("p", **_fin(M, fin, hx, "#f5f5f3"))
            parts.box([0, 0, hh / 2], [0.5, 0.5, hh], "p")
        return R.proc(parts, "plinth", "display_plinth", x, y, yaw)
    if kind == "pedestals":
        return R.proc(pedestal(M, hh, _fin(M, fin, hx, "#f5f5f3")), "pedestal", "display_plinth", x, y, yaw)
    if kind == "vitrines":
        base = None if fin == "white" else _fin(M, fin, hx, "#f3f2ee")
        return R.proc(vitrine(M, h=hh, zb=zb, base=base), "vitrine", "display_case", x, y, yaw)
    mat = None if fin == "white" else _fin(M, fin, hx, "#f2f1ed")
    return R.proc(partition(M, L or 2.0, h or hh, mat=mat), "partition", "partition", x, y, yaw)


def _fixture_extras(R, dp, k, o, x, y, yaw, L=None, h=None, z_art=None):
    kind, ex = dp["kind"], dp["exhibit"]
    if ex == "empty":
        return
    hh, zb = _fix_h(dp, k)
    if kind in ("plinths", "pedestals"):
        t = {"sculptures": "sculpture", "vases": "vase", "mixed": ("sculpture", "vase")[k % 2]}[ex]
        a = R.pick(t, None, w=(0.12, 0.42), d=(0.08, 0.42), h=(0.3, 0.7))
        if a is not None:
            sc = R.fit_scale(a, 0.42, 0.42, 0.7, lo=0.5, hi=1.3)
            R.put(R.aobj(a, "sculpture_small" if t == "sculpture" else "exhibit", x, y, yaw, hh, sc, None, on=o["id"],
                         placement="on_top"))
    elif kind == "vitrines":
        t = {"sculptures": "sculpture", "vases": "vase", "mixed": ("vase", "sculpture", "vase")[k % 3]}[ex]
        a = R.pick(t, None, w=(0.1, 0.5), d=(0.08, 0.4), h=(0.18, 0.55))
        if a is not None:
            sc = min(1.0, R.fit_scale(a, 0.6, 0.38, 0.5, lo=0.4, hi=1.0))
            R.put(R.aobj(a, "exhibit", x, y, yaw, 0.91 if zb == 0.9 else zb + 0.01, sc, None, nest=[o["id"]],
                         placement="on_top"))
    else:
        L, h = L or 2.0, h or hh
        aw, ah = (1.15, 0.9) if L > 1.5 else (0.95, 0.8)
        if h < 2.0:
            ah = min(ah, h - 0.5)
        z = z_art if z_art is not None else (1.05 if h >= 2.0 else (h - ah) / 2 + 0.05)
        for side in (-1, 1):
            p = artwork(R, aw, ah, 20 + 2 * k + (side > 0))
            lo, hi = p.bbox()
            off = 0.07 + 0.006 + (hi[1] - lo[1]) / 2
            dx, dy = B.rot(0, side * off, yaw)
            R.put(p.to_object(R.nid("art"), "painting", round(x + dx, 4), round(y + dy, 4),
                              round(yaw + (PI if side > 0 else 0.0), 5), z, nest=[o["id"]], placement="wall_mounted"))


def _bench_parts(R, sp, L):
    M, P, b = R.M, R.P, sp["bench"]
    if b == "wood":
        return B.bench(M, P, L, 0.44, 0.45, legs="metal")
    if b == "padded":
        return B.bench(M, P, L, 0.44, 0.45, uph=True, legs="metal")
    col = sp["hex"] if sp["colour"] == "hex" and sp.get("hex") else BENCH_COL.get(sp["colour"], "#f1f0ec")
    p = core.Parts()
    p.mat("s", **M.paint(col, 0.5))
    if b == "slab":
        p.box([0, 0, 0.225], [L, 0.44, 0.45], "s")
        return p
    p.mat("f", **M.metal("steel"))
    p.box([0, 0, 0.43], [L, 0.44, 0.04], "s")
    for sx in (-L / 2 + 0.04, L / 2 - 0.04):
        for sy in (-0.18, 0.18):
            p.box([sx, sy, 0.205], [0.03, 0.03, 0.41], "f")
        p.box([sx, 0, 0.03], [0.03, 0.4, 0.03], "f")
    return p


class _SeatLook:

    def __init__(self, P, sp):
        self.P, self.sp = P, sp

    def __enter__(self):
        P, sp = self.P, self.sp
        self.keep = (P.styles, P.uph_pref, P.acc)
        if SEAT_STYLE.get(sp["style"]):
            P.styles = dict(SEAT_STYLE[sp["style"]])
        if SEAT_COVER.get(sp["cover"]):
            P.uph_pref = dict(SEAT_COVER[sp["cover"]])
        col = sp["hex"] if sp["colour"] == "hex" else SEAT_COL.get(sp["colour"])
        if col:
            P.acc = [col, col, P.acc[2]]
        return self

    def __exit__(self, *a):
        self.P.styles, self.P.uph_pref, self.P.acc = self.keep
        return False


def _old_arrange(R, arr, dp, sp):
    P, M = R.P, R.M
    disp, seat = dp["kind"], sp["kind"]
    sl = (row_slots(disp, seat) if arr == "row" else center_slots(disp, seat) if arr == "center" else
          two_slots(disp, seat) if arr == "two" else SLOTS[arr])
    part_L, part_h = sl.get("part", (2.0, 2.3))
    if disp in ("plinths", "vitrines"):
        for k, (x, y, yaw) in enumerate(sl[disp]):
            o = R.put(_fixture_body(R, dp, k, x, y, yaw))
            if o is not None:
                _fixture_extras(R, dp, k, o, x, y, yaw)
    else:
        mat = None if dp["finish"] == "white" else _fin(M, dp["finish"], dp.get("hex"), "#f2f1ed")
        for k, (x, y, cL, ch) in enumerate(sl.get("cross", ())):
            o = R.put(R.proc(partition_cross(M, cL, ch, mat=mat), "partition", "partition", x, y, 0.0))
            if o is None or dp["exhibit"] == "empty":
                continue
            n = 0
            for yaw in (0.0, PI / 2):
                for u in (-1, 1):
                    for side in (-1, 1):
                        ah = 0.55
                        p = artwork(R, 0.36 * cL, ah, 20 + 2 * k + n)
                        n += 1
                        lo, hi = p.bbox()
                        dx, dy = B.rot(u * cL * 0.29, side * (0.07 + 0.006 + (hi[1] - lo[1]) / 2), yaw)
                        R.put(p.to_object(R.nid("art"), "painting", round(x + dx, 4), round(y + dy, 4),
                                          round(yaw + (PI if side > 0 else 0.0), 5), (ch - ah) / 2 + 0.05, nest=[o["id"]],
                                          placement="wall_mounted"))
        for k, (x, y, yaw) in enumerate(sl["partitions"]):
            o = R.put(_fixture_body(R, dp, k, x, y, yaw, L=part_L, h=part_h))
            if o is not None:
                _fixture_extras(R, dp, k, o, x, y, yaw, L=part_L, h=part_h, z_art=sl.get("part_z", 1.05))
    with _SeatLook(P, sp):
        if seat == "benches":
            for k, (x, y, yaw) in enumerate(BENCH_ISLAND_PART if (arr == "island" and disp == "partitions") else sl["benches"]):
                R.put(R.proc(_bench_parts(R, sp, sl.get("bench_len", 1.6)), "bench", "bench", x, y, yaw))
        elif seat == "lounge":
            (x, y, syaw), chs, (tx, ty, tyaw) = LOUNGE_G1 if (arr == "clusters" and disp == "partitions") else sl["lounge"]
            row = arr == "row" or sl.get("narrow")
            put_asset(R, "sofa", "sofa", x, y, syaw, w=(1.7, 2.0) if row else (1.7, 2.3), d=(0.75, 1.0), h=(0.6, 0.92),
                      role="textile")
            ca = R.pick("armchair", None, w=(0.65, 0.85) if row else (0.65, 0.95), d=(0.65, 0.95), h=(0.6, 0.98))
            for (cx, cy, cyaw) in chs:
                if ca is not None:
                    put_asset(R, "armchair", "armchair", cx, cy, cyaw, a=ca, role="textile")
            put_asset(R, "coffee_table", "coffee_table", tx, ty, tyaw, w=(0.8, 1.3), d=(0.45, 0.8), h=(0.3, 0.48))


def _set_local(sp):
    k = sp["kind"]
    if k == "lounge":
        return [("coffee_table", 0.0, 0.0, 0.0), ("sofa", 0.0, 1.0, 0.0), ("armchair", -1.5, 0.3, PI / 2),
                ("armchair", 1.5, 0.3, -PI / 2)]
    if k == "sofa":
        return [("coffee_table", 0.0, 0.0, 0.0), ("sofa", 0.0, 1.0, 0.0)]
    n = _f(sp["n"])
    ch = [(0.0, 0.95, 0.0)] if n == 1 else \
        [(-1.3, 0.0, PI / 2), (1.3, 0.0, -PI / 2), (0.0, 0.95, 0.0), (0.0, -0.95, PI)][:n]
    return [("coffee_table", 0.0, 0.0, 0.0)] + [("armchair", x, y, a) for (x, y, a) in ch]


def _ext(w, d, yaw):
    c, s = abs(math.cos(yaw)), abs(math.sin(yaw))
    return w * c + d * s, w * s + d * c


def _set_box(sp):
    xs, ys = [], []
    for t, dx, dy, a in _set_local(sp):
        ex, ey = _ext(*SET_SIZE[t], a)
        xs += [dx - ex / 2, dx + ex / 2]
        ys += [dy - ey / 2, dy + ey / 2]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(xs) - min(xs), max(ys) - min(ys)


def _units(dp, sp, form):
    w, d = _fix_wd(dp)
    F = [dict(k="F", i=i, w=w, d=d) for i in range(_f(dp["n"]))]
    S = []
    if sp["kind"] == "benches":
        L = 1.6 if form in ("walls", "scatter", "ring") else 1.4
        S = [dict(k="B", i=i, w=L, d=0.44) for i in range(_f(sp["n"]))]
    elif sp["kind"] in ("sofa", "armchairs", "lounge"):
        cx, cy, w_, d_ = _set_box(sp)
        S = [dict(k="S", i=0, w=w_, d=d_, c=(cx, cy))]
    return F, S


def _block(F, c, g):
    n = len(F)
    if not n:
        return [], (0.0, 0.0)
    w, d = F[0]["w"], F[0]["d"]
    if w > 1.5:
        cols, px, py = (1 if n <= 2 else 2), w + max(g, 0.3), d + max(g, 1.0)
    else:
        cols, px, py = math.ceil(math.sqrt(n)), w + g, d + g
    rows = math.ceil(n / cols)
    out = []
    for i, u in enumerate(F):
        r, q = divmod(i, cols)
        m = min(cols, n - r * cols)
        out.append((u, c[0] + (q - (m - 1) / 2) * px, c[1] + ((rows - 1) / 2 - r) * py, 0.0))
    return out, ((cols - 1) / 2 * px + w / 2, (rows - 1) / 2 * py + d / 2)


def _seats_round(S, c, hx, hy, g, facing):
    gg = max(g, SEAT_GAP)
    out = []
    for u in S:
        if u["k"] != "S":
            continue
        yaw = FACE_YAW[facing]
        ex, ey = _ext(u["w"], u["d"], yaw)
        if facing == "left_wall":
            out.append((u, c[0] + hx + gg + ex / 2, c[1], yaw))
        else:
            out.append((u, c[0], c[1] - hy - gg - ey / 2, yaw))
    bs = [u for u in S if u["k"] == "B"]
    sides = ("front", "back", "left", "right") if facing == "inward" else \
        ("right",) if facing == "left_wall" else ("front",)
    per = {s: [u for j, u in enumerate(bs) if sides[j % len(sides)] == s] for s in sides}
    for s, us in per.items():
        for j, u in enumerate(us):
            off = (j - (len(us) - 1) / 2) * (u["w"] + gg)
            if s == "front":
                out.append((u, c[0] + off, c[1] - hy - gg - 0.22, 0.0))
            elif s == "back":
                out.append((u, c[0] + off, c[1] + hy + gg + 0.22, 0.0))
            else:
                sg = -1 if s == "left" else 1
                out.append((u, c[0] + sg * (hx + gg + 0.22), c[1] + off, PI / 2))
    return out


def _line(R, us, start, end, fixed, axis, yaw_of, g, align):
    wid = [_ext(u["w"], u["d"], yaw_of(u))[axis] for u in us]
    tot = sum(wid) + g * max(0, len(us) - 1)
    a = start if align == "lo" else end - tot if align == "hi" else (start + end) / 2 - tot / 2
    a = max(start, min(a, end - tot)) if tot <= end - start else start
    out = []
    for u, w in zip(us, wid):
        yaw = yaw_of(u)
        other = fixed(_ext(u["w"], u["d"], yaw)[1 - axis])
        p = (a + w / 2, other) if axis == 0 else (other, a + w / 2)
        out.append((u, p[0], p[1], yaw))
        a += w + g
    return out


def _plan(R, lp, F, S, sp):
    W, D = R.W, R.D
    form, where, g, facing = lp["form"], lp["where"], GAP[lp["spacing"]], lp["facing"]
    if form == "walls":
        fw = 3 if where in ("left", "front_left") else 2
        sw = 2 if where in ("back", "back_left", "back_right") else 3
        al = {"back_left": "lo", "front_left": "lo", "back_right": "hi"}.get(where, "mid")
        out = []
        for wall in (2, 3):
            us = (F if fw == wall else []) + (S if sw == wall else [])
            if wall == 2:
                out += _line(R, us, 0.4, 6.8, lambda dd: D - STANDOFF - dd / 2, 0, lambda u: 0.0, g, al)
            else:
                out += _line(R, us, 0.45, 5.95, lambda dd: STANDOFF + dd / 2, 1, lambda u: PI / 2, g, al)
        return out
    if form in ("group", "two"):
        cs = [WHERE[where]] if form == "group" else list(TWO[TWO_OF[where]])
        if form == "two":
            if any(u["k"] == "S" for u in S):
                parts = [([], S), (F, [])]
            else:
                parts = [(F[0::2], S[0::2]), (F[1::2], S[1::2])]
        else:
            parts = [(F, S)]
        out = []
        for c, (fs, ss) in zip(cs, parts):
            blk, (hx, hy) = _block(fs, c, g)
            out += blk + _seats_round(ss, c, hx, hy, g, facing)
        return out
    if form == "row":
        c = WHERE[where]
        axis = 1 if where in ("left", "back_left") else 0
        seq, m = list(F), len(F) + len(S)
        for j, u in enumerate(S):
            seq.insert(min(len(seq), int((j + 0.5) * m / len(S))), u)
        yaw_f = 0.0 if axis == 0 else PI / 2

        def yaw_of(u):
            return FACE_YAW[facing] if u["k"] == "S" else yaw_f
        lo, hi = (0.6, W - 1.0) if axis == 0 else (0.6, D - 0.6)
        tot = sum(_ext(u["w"], u["d"], yaw_of(u))[axis] for u in seq) + g * max(0, len(seq) - 1)
        a0 = max(lo, c[axis] - tot / 2)
        a0 = min(a0, hi - tot) if tot <= hi - lo else lo
        return _line(R, seq, a0, a0 + tot, lambda dd: c[1 - axis], axis, yaw_of, g, "lo")
    if form == "ring":
        c = WHERE[where]
        items = [u for u in F] + [u for u in S if u["k"] == "B"]
        centre = []
        for u in S:
            if u["k"] == "S":
                for t, _dx, _dy, _a in _set_local(sp):
                    pu = dict(k="P", t=t, w=SET_SIZE[t][0], d=SET_SIZE[t][1])
                    (centre if t == "coffee_table" else items).append(pu)
        if not centre and S and F:
            centre, items = [items[0]], items[1:]
        per = sum(max(u["w"], u["d"]) for u in items) + g * len(items)
        r = max(1.3, per / (2 * PI))
        cx, cy = min(max(c[0], 0.6 + r), W - 0.9 - r), min(max(c[1], 0.6 + r), D - 0.6 - r)
        out = [(u, cx, cy, 0.0) for u in centre]
        for j, u in enumerate(items):
            a = -PI / 2 + 2 * PI * j / max(1, len(items))
            x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            seat = u["k"] == "P"
            out.append((u, x, y, math.atan2(cx - x, -(cy - y)) if seat else a + PI / 2))
        return out

    s = SCAT_S[lp["spacing"]]
    out = []
    for j, u in enumerate(F + S):
        px, py = SCATTER[j % len(SCATTER)]
        x, y = SCAT_C[0] + s * (px - SCAT_C[0]), SCAT_C[1] + s * (py - SCAT_C[1])
        out.append((u, x, y, FACE_YAW[facing] if u["k"] == "S" else SCAT_YAW[j % len(SCAT_YAW)]))
    return out


def _chk(R, cam, o, name):
    PL.clear_keepouts(R, o)
    f = PL.hard_fails(R, cam, o, name, parts=bool(o.get("proc")))
    if PL.eye_near(cam, o) < GAL_EYE_D:
        f.append(f"{name}:eye_gallery")
    if R.conflict(o):
        f.append(f"{name}:conflict")
    return f


def _try(R, cam, make, name):
    for (dx, dy) in NUDGE:
        cnt = dict(R.count)
        objs, ok = [], True
        for o in make(dx, dy):
            if o is None or _chk(R, cam, o, name):
                ok = False
                break
            R.objs.append(o)
            objs.append(o)
        if ok:
            for o in objs:
                if not str(o.get("asset", "")).startswith("ps2:"):
                    R.used.add(o["asset"])
            return objs
        for o in objs:
            R.objs.remove(o)
        R.count.clear()
        R.count.update(cnt)
    return None


def _general(R, lp, dp, sp):
    F, S = _units(dp, sp, lp["form"])
    plan = _plan(R, lp, F, S, sp)
    cam = view.EyeCam(R.sh)
    fails = []
    with _SeatLook(R.P, sp):
        picks = {}

        def pick(t):
            if t not in picks:
                picks[t] = R.pick(t, None, w={"sofa": (1.7, 2.0), "armchair": (0.65, 0.85), "coffee_table": (0.8, 1.3)}[t],
                                  d={"sofa": (0.75, 1.0), "armchair": (0.65, 0.95), "coffee_table": (0.45, 0.8)}[t],
                                  h={"sofa": (0.6, 0.92), "armchair": (0.6, 0.98), "coffee_table": (0.3, 0.48)}[t])
            return picks[t]

        def asset(t, x, y, yaw):
            a = pick(t)
            return None if a is None else R.aobj(a, t, x, y, yaw, 0.0, 1.0, None if t == "coffee_table" else "textile")
        for (u, x, y, yaw) in plan:
            k = u["k"]
            if k == "F":
                got = _try(R, cam, lambda dx, dy: [_fixture_body(R, dp, u["i"], x + dx, y + dy, yaw)], f"F{u['i']}")
                if got:
                    o = got[0]
                    _fixture_extras(R, dp, u["i"], o, o["x"], o["y"], o["yaw"])
            elif k == "B":
                got = _try(R, cam, lambda dx, dy: [R.proc(_bench_parts(R, sp, u["w"]), "bench", "bench", x + dx, y + dy,
                                                          yaw)], f"B{u['i']}")
            elif k == "P":
                got = _try(R, cam, lambda dx, dy: [asset(u["t"], x + dx, y + dy, yaw)], u["t"])
            else:
                bx, by = B.rot(u["c"][0], u["c"][1], yaw)

                def make(dx, dy):
                    out = []
                    for t, ox, oy, oa in _set_local(sp):
                        rx, ry = B.rot(ox, oy, yaw)
                        out.append(asset(t, x - bx + rx + dx, y - by + ry + dy, yaw + oa))
                    return out
                got = _try(R, cam, make, "seats")
            if not got:
                fails.append(f"{k}{u.get('i', '')}:{u.get('t', '')}".rstrip(":"))
    return fails


def _arrange(R, lp, preset=None):
    dp, sp = _disp(R.P), _seat(R.P)
    if preset is not None and _old_geo(dp, sp):
        _old_arrange(R, preset, dp, sp)
        return []
    return _general(R, lp, dp, sp)


SPACE = PL.LayoutSpace(values=ARR_VALUES, geo_keys=ARR_KEYS, presets=ARR_PRESET, arrange=_arrange,
                       keep=("curtain_extra3", "front_fill3", "lamps_placed3"),
                       kinds=("form",))


def _decor_param(R):
    P, M, D, L = R.P, R.M, R.D, R.P.light
    d = dict(GDECOR_PRESET[P.decor.get("theme", "bare")], **{k: P.decor[k] for k in GDECOR_VALUES if k in P.decor})
    if _f(d["plants"]):
        R.plant_spots = [(0.5, 5.9), (6.65, 5.95), (0.5, 1.65), (7.9, 5.9), (2.3, 0.5), (7.9, 3.5), (4.4, 0.5)]
        floor_plants(R, _f(d["plants"]), big=True)
    free = list(SCULPT_SPOTS)
    for k in range(_f(d["sculptures"])):
        a = R.pick("sculpture", None, w=(0.35, 1.4), d=(0.3, 1.3), h=(1.0, 2.3))
        if a is None:
            continue
        sc = R.fit_scale(a, 1.1, 1.1, 1.9, lo=0.8, hi=1.6)
        for (x, y) in list(free):
            if R.put(R.aobj(a, "floor_sculpture", x, y, 0.4, 0.0, sc, None)) is not None:
                free.remove((x, y))
                break
    ant = d["antique"]
    if ant in ("clock", "all"):
        R.put(R.asset_wall(R.pick("grandfather_clock", None, h=(1.6, 2.2), w=(0.4, 0.56)), "grandfather_clock", 3, D - 1.32,
                           gap=0.03))
    if ant in ("trunk", "all"):
        a = R.pick("chest_trunk", None, w=(0.7, 0.95), h=(0.4, 0.75))
        if a is not None:
            R.put(R.asset_wall(a, "trunk", 3, D - 0.52, gap=0.03, scale=R.fit_scale(a, 0.95, 0.6, 0.6, lo=0.9, hi=1.1)))
    if ant in ("globe", "all"):
        R.first([R.proc(globe_stand(M), "floor_globe", "globe_stand", x, y, 0.0) for (x, y) in ((1.15, 1.0), (1.3, 1.6),
                                                                                              (7.3, 5.6))])
    ns = _f(d["screens"])
    if ns:
        ss = 2.0 if L.get("win", 0) > 0 else 7.0 if "g_lamps" in P.fx_kinds else 0.9
        _put = lambda p, wall, s: R.put(R.proc_wall(p, "screen", "screen", wall, s, z=1.25, gap=0.02,
                                                    placement="wall_mounted"))
        _put(screen(M, 1.2, 0.9, ["#4cc9f0", "#2f6fd6", "#ffd21f", "#2fbf4a"], 1, s=ss), 3, D - 1.35)
        if ns > 1:
            _put(screen(M, 1.45, 0.82, ["#ff006e", "#3a86ff", "#ffbe0b", "#8338ec"], 2, s=ss), 2, 0.95)
    no = _f(d["objects"])
    if no:
        R.tops = [dict(R.top_of(o), id=o["id"]) for o in R.objs if o["type"] in ("coffee_table", "bench")]
        P.decor_cats, P.n_decor = dict(OBJ_CATS[d["object_kind"]]), no
        decor_on_tops(R, no)


def diversity_plans():
    pts = []
    for form in ARR_VALUES["form"]:
        wh = ARR_VALUES["where"] if form != "scatter" else ("centre",)
        if form == "two":
            wh = ("centre", "back", "left")
        fc = ARR_VALUES["facing"] if form in ("group", "two", "row") else ("inward",)
        pts += [dict(form=form, where=w, spacing=s, facing=f) for w in wh for s in ARR_VALUES["spacing"] for f in fc]
    seats = [("none", "2")] + [("benches", n) for n in SEAT_VALUES["n"]] + [("sofa", "2")] + \
        [("armchairs", n) for n in SEAT_VALUES["n"]] + [("lounge", "2")]
    out = []
    for lp in pts:
        for kind, n in itertools.product(DISP_VALUES["kind"], DISP_VALUES["n"]):
            for sk, sn in seats:
                plan = {"furniture_arrangement": {"label": "a", "base": "Along the Walls", "override": dict(lp, strict=True)},
                        "display_fixtures": {"label": "d", "base": "White Plinths", "override": {"kind": kind, "n": n}},
                        "seating_integration": {"label": "s", "base": "No Seating", "override": {"kind": sk, "n": sn}}}
                out.append((plan, {"form": lp["form"], "display": kind, "seating": sk}))
    return out


def gallery(R):
    hints(R)
    P, M = R.P, R.M
    W, D = R.W, R.D
    R.front_fill3 = lambda _R: None
    R.lamps_placed3 = True
    R.curtain_extra3 = 0.2
    hang = P.kind["hang3"][2]["kind"]
    lights = []

    works = layout(hang)
    gap = 0.045 if P.feature and P.feature.get("slats") else 0.02
    if hang == "rail":
        for wall, (s0, s1) in ((2, (1.8, 8.15)), (3, (0.1, 2.55))):
            drops = [(s - (s0 + s1) / 2, zb + h, w) for (wl, s, zb, w, h) in works if wl == wall]
            rp, zmin = rail_parts(M, s1 - s0, drops)
            R.put(R.proc_wall(rp, "hanging_rail", "rail", wall, (s0 + s1) / 2, z=zmin, gap=gap + 0.02,
                              placement="wall_mounted", layer="skin"))
    for i, (wall, s, zb, w, h) in enumerate(works):
        if R.put(R.proc_wall(artwork(R, w, h, i), "art", "painting", wall, s, z=zb, gap=gap + 0.01,
                             placement="wall_mounted")) is not None:
            lights.append((wall, s, zb + h + 0.04, min(0.8, max(0.3, w * 0.55))))


    raw = P.kind["arrange3"][2]
    PL.place(R, SPACE, raw, raw["p"])

    fx, L = P.fx_kinds, P.light
    if "g_lamps" in fx:
        n = 0
        for (x, y) in G_LAMP_SPOTS:
            if n < 4 and R.put(R.proc(warm_floor_lamp(M, L), "standing_lamp", "lamp_floor", x, y, 0.0)) is not None:
                n += 1
    if "g_picture" in fx:
        for (wall, s, z, Lw) in lights:
            R.put(R.proc_wall(picture_light(M, Lw), "picture_light", "wall_lamp", wall, s, z=z, gap=gap,
                              placement="wall_mounted"))

    th = P.decor.get("theme")
    if P.decor.get("gp"):
        _decor_param(R)
    elif th == "g_plants":
        R.plant_spots = [(0.5, 5.9), (6.65, 5.95), (0.5, 1.65), (7.9, 5.9), (2.3, 0.5), (7.9, 3.5), (4.4, 0.5)]
        floor_plants(R, 6, big=True)
    elif th == "g_sculpt":
        free = list(SCULPT_SPOTS)
        for k in range(3):
            a = R.pick("sculpture", None, w=(0.35, 1.4), d=(0.3, 1.3), h=(1.0, 2.3))
            if a is None:
                continue
            sc = R.fit_scale(a, 1.1, 1.1, 1.9, lo=0.8, hi=1.6)
            for (x, y) in list(free):
                if R.put(R.aobj(a, "floor_sculpture", x, y, 0.4, 0.0, sc, None)) is not None:
                    free.remove((x, y))
                    break
    elif th == "g_vintage":
        put = lambda t, base, s, **kw: R.put(R.asset_wall(R.pick(t, None, **kw), base, 3, s, gap=0.03))
        put("grandfather_clock", "grandfather_clock", D - 1.32, h=(1.6, 2.2), w=(0.4, 0.56))
        a = R.pick("chest_trunk", None, w=(0.7, 0.95), h=(0.4, 0.75))
        if a is not None:
            R.put(R.asset_wall(a, "trunk", 3, D - 0.52, gap=0.03, scale=R.fit_scale(a, 0.95, 0.6, 0.6, lo=0.9, hi=1.1)))
        R.first([R.proc(globe_stand(M), "floor_globe", "globe_stand", x, y, 0.0) for (x, y) in ((1.15, 1.0), (1.3, 1.6),
                                                                                              (7.3, 5.6))])
    elif th == "g_screens":
        _put = lambda p, wall, s: R.put(R.proc_wall(p, "screen", "screen", wall, s, z=1.25, gap=0.02,
                                                    placement="wall_mounted"))


        ss = 2.0 if L.get("win", 0) > 0 else 7.0 if "g_lamps" in fx else 0.9


        _put(screen(M, 1.2, 0.9, ["#4cc9f0", "#2f6fd6", "#ffd21f", "#2fbf4a"], 1, s=ss), 3, D - 1.35)
        _put(screen(M, 1.45, 0.82, ["#ff006e", "#3a86ff", "#ffbe0b", "#8338ec"], 2, s=ss), 2, 0.95)
    R.focus = [(W / 2, D / 2)]
    R.lamp_spots = []
    R.art_wall3 = 2


BUILDERS3[ROOM] = gallery
