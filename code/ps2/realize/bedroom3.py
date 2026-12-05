from __future__ import annotations

import itertools
import math

from . import build as B, core, kit3, param_layout as PL, spec3, view
from .living3 import BUILDERS3, _first
from .rooms import hints

BW, BL = 1.6, 2.05


LAYOUT_VALUES = {
    "head": ("back", "window", "right"),
    "slot": ("centre", "offset", "corner", "diagonal", "floating"),
    "corner": ("back_left", "back_right", "front_left", "front_right"),
    "bed_w": ("0.95", "1.4", "1.6", "1.8"),
    "bedside": ("pair", "one", "none"),
    "lamps": ("yes", "no"),
    "platform": ("no", "yes"),
    "store": ("window", "back"),

    "ns_kit": PL.KIT_VALUES,
}
LAYOUT_KEYS = tuple(LAYOUT_VALUES)
GEO_KEYS = ("head", "slot", "corner", "bed_w", "bedside", "platform", "store")
LAYOUT_PRESET = {
    "sym": dict(head="back", slot="centre", corner="back_left", bed_w="1.6", bedside="pair", lamps="yes",
                platform="no", store="window", ns_kit="fixed"),
    "platform": dict(head="back", slot="centre", corner="back_left", bed_w="1.6", bedside="pair", lamps="no",
                     platform="yes", store="window", ns_kit="fixed"),
    "corner": dict(head="back", slot="corner", corner="back_left", bed_w="1.6", bedside="one", lamps="no",
                   platform="no", store="back", ns_kit="fixed"),
    "side": dict(head="window", slot="corner", corner="front_left", bed_w="0.95", bedside="none", lamps="no",
                 platform="no", store="window", ns_kit="fixed"),
}
STORE_VALUES = {
    "kind": ("builtin", "armoire", "dresser", "tallboy", "sideboard", "open_shelves", "rail", "underbed"),
    "width": ("narrow", "standard", "wide", "fill"),
    "kit": LAYOUT_VALUES["ns_kit"],
    "handle": ("black", "brass", "chrome", "none"),
}
STORE_PKEYS = ("width", "kit", "handle")
BED_VALUES = {
    "hb": ("panel", "low", "slats", "arch", "padded", "rails"),
    "wood": ("oak", "pale", "walnut", "mahogany", "rough", "painted"),
    "metal": ("black", "brass", "chrome", "steel"),
    "legs": ("base", "block", "tapered"),
}
HB_FRAME = {"panel": "wood", "low": "wood", "slats": "wood", "arch": "wood", "padded": "fabric", "rails": "metal"}
DECOR_VALUES = PL.DECOR_VALUES

HEAD_WALL = {"back": 2, "window": 3, "right": 1}
STORE_WALL = {"back": 2, "window": 3, "right": 1}
CORNER_END, SIDE_WALL, CORNER_XY = PL.CORNER_END, PL.SIDE_WALL, PL.CORNER_XY
OFFSET = 0.6
FLOAT_GAP = 0.75
NS_GAP, BED_GAP = 0.38, 0.30
GAPS = {"nightstand": NS_GAP, "bed": BED_GAP}
STORE_DEPTH = {"builtin": 0.625, "armoire": 0.6, "dresser": 0.5, "tallboy": 0.5, "sideboard": 0.45,
               "open_shelves": 0.38, "rail": 0.46, "underbed": 0.0}
STORE_STD_W = {"armoire": 1.2, "dresser": 1.4, "tallboy": 0.9, "sideboard": 1.5, "open_shelves": 1.2, "rail": 1.3}
WIDTH = {"narrow": 0.8, "wide": 1.9}
WOOD_ID = {"oak": ("acg:Wood049", 0.55), "pale": ("acg:Wood050", 0.5), "walnut": ("acg:Wood092", 0.35),
           "mahogany": ("acg:Wood067", 0.2), "rough": ("acg:Planks037A", 0.75)}


def _f(x) -> float:
    return float(x)


def _bed_opts(P, fp):
    if not any(k in fp for k in BED_VALUES):
        return None
    o = {}
    if fp.get("hb") in ("panel", "low", "slats", "arch"):
        o["hb"] = fp["hb"]
    w = fp.get("wood")
    if w == "painted" and fp.get("hex"):
        o["wood"] = {"rgb": B.rgb(fp["hex"]), "rough": 0.45}
    elif w in WOOD_ID:
        o["wood"] = {"acg": WOOD_ID[w][0], "tile": [1.2, 1.2], "rough": WOOD_ID[w][1]}
    if fp.get("metal") in BED_VALUES["metal"]:
        o["metal"] = fp["metal"]
    if fp.get("legs") in BED_VALUES["legs"]:
        o["legs"] = fp["legs"]
    return o


def bed3(R, w=BW, side_drawers=True):
    P, M = R.P, R.M
    bd = P.kind["bedding"][2]
    fp = P.kind["bedframe"][2]
    fr = fp["frame"]
    drawers = P.kind["storage3"][2]["kind"] == "underbed"
    keep = (P.acc, P.main)
    P.acc, P.main = [bd["col"], bd["throw"], bd["pillow"]], bd["col"]
    try:
        opts = _bed_opts(P, fp)
        p = B.bed5(M, P, w, BL, fr, drawers=drawers) if opts is None else \
            B.bed5(M, P, w, BL, fr, drawers=drawers, opts=opts)
    finally:
        P.acc, P.main = keep
    if fr == "fabric":
        p.mats["fr"] = M.fabric(fp.get("fab") or spec3.FIXED["headboard"], "velvet", 0.5)
    if bd.get("quilt"):
        p.mats["du"] = {"pat": {"kind": "mosaic", "cols": [B.rgb(c) for c in bd["quilt"]], "tile": [0.5, 0.5], "n": 5},
                        "rough": 0.85}
    if drawers:
        p.mat("dq", **M.paint("#ece7dc", 0.45))
        p.mat("dh", **M.metal("black"))
        for k in (range(2) if side_drawers else ()):
            y = -BL / 2 + 0.42 + k * 0.72
            p.box([w / 2 + 0.03, y, 0.17], [0.03, 0.66, 0.24], "dq")
            p.box([w / 2 + 0.05, y, 0.24], [0.012, 0.22, 0.02], "dh")
        for sx in (-w / 4, w / 4):
            p.box([sx, -BL / 2 - 0.03, 0.17], [w / 2 - 0.08, 0.03, 0.24], "dq")
            p.box([sx, -BL / 2 - 0.05, 0.24], [0.22, 0.012, 0.02], "dh")
    lo, hi = p.bbox()
    return p, (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])


def dresser3(P, M, w=1.3, d=0.5, h=0.92, rows=4, cols=2, handle="black"):
    mt = kit3.mats(P, M)
    p = core.Parts()
    p.mat("w", **mt["wood"])
    p.mat("g", **mt["gap"])
    p.mat("k", **M.metal("black" if handle in (None, "none") else handle))
    p.box([0, 0, 0.05], [w - 0.06, d - 0.06, 0.1], "g")
    p.box([0, 0.004, 0.1 + (h - 0.1) / 2], [w, d - 0.008, h - 0.1], "w")
    p.box([0, -d / 2 - 0.0015, 0.1 + (h - 0.1) / 2], [w - 0.03, 0.002, h - 0.13], "g")
    fh = (h - 0.14) / rows
    for r in range(rows):
        z = 0.12 + fh * (r + 0.5)
        for c in range(cols):
            x = -w / 2 + w / cols * (c + 0.5)
            p.box([x, -d / 2 - 0.009, z], [w / cols - 0.03, 0.012, fh - 0.025], "w")
            if handle != "none":
                p.box([x, -d / 2 - 0.022, z + fh * 0.12], [0.16, 0.014, 0.018], "k")
    return p


def clothes_rail(M, w=1.3, h=1.65, metal="black"):
    p = core.Parts()
    p.mat("k", **M.metal(metal))
    cols = ["#22355c", "#b5482f", "#e6d5b8", "#2e5e4e", "#d9a441", "#3d3d3d", "#efe8dc", "#8c3b2e", "#7a8c9e"]
    for i, c in enumerate(cols):
        p.mat(f"c{i}", **M.fabric(c, "cotton", 0.6))
    for sx in (-w / 2, w / 2):
        p.cyl([sx, 0, h / 2], 0.014, h, "k")
        p.box([sx, 0, 0.015], [0.05, 0.46, 0.03], "k")
    p.cyl([0, 0, h], 0.012, w + 0.04, "k", ax="x")
    p.box([0, 0, 0.16], [w - 0.03, 0.36, 0.015], "k")
    n = len(cols)
    for i in range(n):
        x = -w / 2 + 0.1 + (w - 0.2) * i / (n - 1)
        L = (0.72, 0.95, 0.8, 1.05, 0.7, 0.9)[i % 6]
        p.box([x, 0, h - 0.05 - L / 2], [0.055, 0.44, L], f"c{i}")
        p.cyl([x, 0, h - 0.03], 0.006, 0.05, "k")
    for j, x in enumerate((-0.35, 0.0, 0.35)):
        for dx in (-0.06, 0.06):
            p.box([x + dx, -0.02, 0.2], [0.09, 0.26, 0.08], f"c{(j * 3 + 5) % n}")
    return p


def storage3(R, zone):
    P, M = R.P, R.M
    sp = P.kind["storage3"][2]
    kind = sp["kind"]
    if zone is None:
        return None
    wall, s0, s1 = zone
    L, sc = s1 - s0, (s0 + s1) / 2
    if not any(k in sp for k in STORE_PKEYS):
        if kind == "builtin":
            p = B.wardrobe(M, L - 0.02, R.H - 0.04, kit3.mats(P, M)["wood"])
            return R.put(R.proc_wall(p, "wardrobe", "wardrobe", wall, sc, gap=0.005))
        if kind == "dresser":
            return _first(R, dresser3(P, M, min(1.4, L - 0.1)), "dresser", "dresser", [(wall, sc)], top=True)
        if kind == "open_shelves":
            p = kit3.tall_storage(P, M, min(1.2, L - 0.1), 1.95, 0.38, books="full", acc=spec3.FIXED["art"][0],
                                  seed=P.seed)
            return _first(R, p, "shelves", "bookshelf", [(wall, sc)])
        if kind == "rail":
            x, y, yaw = R.wall_xy(wall, sc, 0.46, 0.12)
            return R.put(R.proc(clothes_rail(M, min(1.3, L - 0.1)), "clothes_rail", "clothes_rack", x, y, yaw))
        return None

    width, hk = sp.get("width", "standard"), sp.get("handle", "black")

    def wd(std):
        if width == "fill" or std is None:
            return L - 0.1
        return min(WIDTH.get(width, std), L - 0.1)
    with PL.Kit(P, sp.get("kit", "fixed"), sp.get("hex"), hk):
        X = kit3.mats(P, M)
        front = X["wood"]
        if kind == "builtin":
            w = L - 0.02 if width in ("fill", "standard") else min(WIDTH[width], L - 0.02)
            p = B.wardrobe(M, w, R.H - 0.04, front, hk=hk)
            return R.put(R.proc_wall(p, "wardrobe", "wardrobe", wall, sc, gap=0.005))
        if kind == "armoire":
            return _first(R, kit3.tall_storage(P, M, wd(1.2), 2.0, 0.6), "armoire", "wardrobe", [(wall, sc)])
        if kind == "dresser":
            return _first(R, dresser3(P, M, wd(1.4), handle=hk), "dresser", "dresser", [(wall, sc)], top=True)
        if kind == "tallboy":
            return _first(R, dresser3(P, M, wd(0.9), 0.5, 1.3, rows=6, cols=1, handle=hk), "tallboy", "dresser",
                          [(wall, sc)], top=True)
        if kind == "sideboard":
            return _first(R, kit3.sideboard(P, M, wd(1.5), 0.45, 0.78), "sideboard", "sideboard", [(wall, sc)],
                          top=True)
        if kind == "open_shelves":
            p = kit3.tall_storage(P, M, wd(1.2), 1.95, 0.38, books="full", acc=spec3.FIXED["art"][0], seed=P.seed)
            return _first(R, p, "shelves", "bookshelf", [(wall, sc)])
        if kind == "rail":
            x, y, yaw = R.wall_xy(wall, sc, 0.46, 0.12)
            m = hk if hk in ("black", "brass", "chrome", "steel") else "black"
            return R.put(R.proc(clothes_rail(M, wd(1.3), metal=m), "clothes_rail", "clothes_rack", x, y, yaw))
    return None


def _nightstand(R, x, y, yaw, z=0.0, lamp=False, lit=False, kitn=None, hexcol=None, **kw):
    P, M = R.P, R.M
    if kitn in (None, "fixed"):
        parts = kit3.side_table(P, M, 0.48, 0.55)
    else:
        with PL.Kit(P, kitn, hexcol):
            parts = kit3.side_table(P, M, 0.48, 0.55)
    o = R.put(R.proc(parts, "nightstand", "nightstand", x, y, yaw, z, **kw))
    if o is None:
        return None
    t = dict(R.top_of(o), id=o["id"])
    R.tops.append(t)
    R.lamp_tops.append(t)
    if lamp:
        p = B.glow_lamp(M, "table", lit, P.metal, base_col="#efe9df", cct=P.light.get("lamp_cct", 2400),
                        s=4.0 * P.light.get("lamp_s", 1.0), **({} if lit else {"shade_col": "#8f8a82"}))

        R.put(R.proc(p, "table_lamp", "table_lamp", t["x"], t["y"], t["yaw"], t["z"], on=t["id"], placement="on_top"))
    return o


def _bed_pose(R, lp, bw, bl):
    W, D = R.W, R.D
    slot, corner = lp["slot"], lp["corner"]
    if slot == "diagonal":
        ex, ey, dx, dy = CORNER_XY[corner]
        t = (bw + bl) / 2 + 0.03 * math.sqrt(2.0)
        x, y = ex * W + dx * t / math.sqrt(2.0), ey * D + dy * t / math.sqrt(2.0)
        return x, y, math.atan2(dx, -dy), {"wall": None}
    wall = HEAD_WALL[lp["head"]]
    L = R.wall_len(wall)
    end = CORNER_END[wall].get(corner)
    if slot in ("centre", "floating"):
        a, end = L / 2, None
    elif end is None:
        return None
    elif slot == "corner":
        sg = 0.12 if SIDE_WALL[(wall, end)] in {w for (w, *_r) in R.sh["windows"]} else 0.01
        a = sg + bw / 2 if end == "lo" else L - sg - bw / 2
    else:
        a = OFFSET + bw / 2 if end == "lo" else L - OFFSET - bw / 2
    x, y, yaw = PL.wall_pose(R, wall, a, bl / 2, FLOAT_GAP if slot == "floating" else 0.03)
    return x, y, yaw, {"wall": wall, "a": a, "end": end}


def _arrange(R, lp, preset=None):
    P, M = R.P, R.M
    W, D = R.W, R.D
    lit = "table_lamps" in P.fx_kinds
    slot, bedside = lp["slot"], lp["bedside"]
    fails = []
    bw0 = _f(lp["bed_w"])
    nom = _bed_pose(R, lp, bw0 + 0.2, BL + 0.04)
    if nom is None:
        return ["corner not on the head wall"]
    if lp["platform"] == "yes" and slot not in ("centre", "offset", "corner"):
        return ["platform needs a wall bed"]
    cam = view.EyeCam(R.sh)

    sd = (math.cos(nom[2]) * (cam.o[0] - nom[0]) + math.sin(nom[2]) * (cam.o[1] - nom[1])) > 0
    bp, (bw, bl, bh) = bed3(R, bw0, side_drawers=sd)
    x, y, yaw, info = _bed_pose(R, lp, bw, bl)
    wall = info["wall"]
    zb, plat, on = 0.0, None, {}
    if lp["platform"] == "yes":
        pw = bw + {"pair": 1.7, "one": 1.0, "none": 0.5}[bedside]
        a_pl = info["a"]
        if bedside == "one":
            a_pl = a_pl + 0.35 * _ns_side(R, lp, info, bw)
        L = R.wall_len(wall)
        a_pl = min(max(a_pl, pw / 2 + 0.005), L - pw / 2 - 0.005)
        plat = R.put(R.proc_wall(B.platform(M, pw, bl + 0.45, 0.24), "platform", "platform", wall,
                                 PL.wall_s(R, wall, a_pl), gap=0.005))
        if plat is None:
            fails.append("platform")
        zb = 0.24 if plat else 0.0
        on = {"on": plat["id"]} if plat else {}
    kw = dict(on)
    if preset == "corner":
        kw.update(ko_ok=True, nest=["reading_lamp_1", "reading_lamp_2"])
    elif preset == "side":
        R.curtain_extra3 = 0.12
        kw.update(ko_ok=True)
    bed = R.proc(bp, "bed", "bed", x, y, yaw, zb, **kw)
    if preset is None:
        bed["nest"] = ["reading_lamp_1", "reading_lamp_2"]
        PL.clear_keepouts(R, bed)
        fails += PL.hard_fails(R, cam, bed, "bed", parts=True)
    bed = R.put(bed)
    if bed is None:
        return fails + ["bed"]

    sides = {"pair": (-1, 1), "one": (_ns_side(R, lp, info, bw),), "none": ()}[bedside]
    lamp = lp["lamps"] == "yes" or lit
    kitn = lp.get("ns_kit", "fixed")
    ns = {}
    for sgn in sides:
        if wall is not None and slot != "floating":
            a_ns = info["a"] + sgn * (bw / 2 + 0.06 + 0.24)
            nx, ny, nyaw = PL.wall_pose(R, wall, a_ns, 0.24, 0.03)
        else:
            nx, ny = PL.local(bed, sgn * (bw / 2 + 0.06 + 0.24), bl / 2 - 0.24)
            nyaw = yaw
        if preset is None:
            o = R.proc(kit3.side_table(P, M, 0.48, 0.55), "probe", "nightstand", nx, ny, nyaw, zb, **on)
            R.count["probe"] = 0
            if PL.hard_fails(R, cam, o, "nightstand"):
                fails.append("nightstand:curtain_or_eye")
                continue
        o = _nightstand(R, nx, ny, nyaw, zb, lamp=lamp, lit=lit, kitn=kitn, hexcol=lp.get("hex"), **on)
        if o is None:
            fails.append("nightstand")
        else:
            ns[sgn] = o
    R.lamps_placed3 = True
    if lit and not sides:
        spots = [(bl + 0.3, 0.35)] if preset == "side" else \
            [PL.local(bed, sgn * (bw / 2 + 0.32), bl / 2 - 0.3) for sgn in (1, -1)]
        for (fx, fy) in spots:
            lo = R.proc(B.glow_lamp(M, "floor", True, P.metal, cct=P.light.get("lamp_cct", 2400),
                                    s=4.0 * P.light.get("lamp_s", 1.0)), "floor_lamp", "floor_lamp", fx, fy, 0.0)
            if R.put(lo) is not None:
                break

    if preset is None:
        R.curtain_extra3 = PL.curtain_extra(R)
    kind = P.kind["storage3"][2]["kind"]
    sw = STORE_WALL[lp["store"]]
    bed_s = None
    if wall == sw and slot != "floating":
        s0, s1, _ = PL.proj(R, sw, bed)
        bed_s = (s0, s1)
    zone = PL.zone(R, sw, STORE_DEPTH[kind], bed_s, GAPS) if kind != "underbed" else None
    R.zone3_rule = zone
    if preset == "corner":
        xn = 0.12 + bw + 0.06 + 0.24
        zone = (2, 0.05, W - xn - 0.62)
    elif preset in ("sym", "platform", "side"):
        zone = (3, 0.05, 1.08)
    R.storage = storage3(R, zone) if kind != "underbed" else None
    if kind != "underbed":
        if R.storage is None:
            fails.append("storage")
        elif preset is None:
            fails += PL.hard_fails(R, cam, R.storage, "storage")
    R.zone3 = zone
    if preset:
        _preset_hints(R, preset, bw, bl, info, zb)
    else:
        _general_hints(R, lp, bed, bw, bl, info, ns, zb)
    return fails


def _ns_side(R, lp, info, bw):
    end = info.get("end")
    if lp["slot"] == "corner" and end:
        return 1 if end == "lo" else -1
    if lp["slot"] == "offset" and end:
        return -1 if end == "lo" else 1
    if info.get("wall") is None:
        return 1
    cam = view.EyeCam(R.sh)
    best = None
    for sgn in (-1, 1):
        x, y, _ = PL.wall_pose(R, info["wall"], info["a"] + sgn * (bw / 2 + 0.3), 0.24, 0.03)
        d = math.hypot(x - cam.o[0], y - cam.o[1])
        if best is None or d > best[0] + 1e-9:
            best = (d, sgn)
    return best[1]


def _preset_hints(R, lay, bw, bl, info, zb):
    W, D = R.W, R.D
    if lay in ("sym", "platform"):
        cx = W / 2
        xs = [cx + sgn * (bw / 2 + 0.06 + 0.24) for sgn in (-1, 1)]
        R.reading_spots3 = [(2, W - x, 1.2 + zb) for x in xs]
        R.art_span3, R.art_z3 = (W - cx - 0.9, W - cx + 0.9), 1.45 + zb
        R.focus = [(cx, D - bl / 2)]
        R.vase_spots3 = [(W - 0.45, D - 0.4), (0.4, 0.5)]
        R.plant_spots = [(W - 0.45, D - 0.4), (0.4, 2.65), (W - 0.45, 1.3)]
        R.lamp_spots = [(0.45, 0.85), (W - 0.45, D - 0.45)]
    elif lay == "corner":
        bx, by = 0.12 + bw / 2, D - bl / 2 - 0.03
        xn = 0.12 + bw + 0.06 + 0.24
        R.reading_spots3 = [(2, W - xn, 1.2), (3, 0.5, 1.25)]
        R.art_span3, R.art_z3 = (W - (0.12 + bw) + 0.12, W - 0.24), 1.45
        R.focus = [(bx, by)]
        R.vase_spots3 = [(xn + 0.5, D - 0.35), (0.45, 0.85)]
        R.plant_spots = [(0.45, 0.85), (xn + 0.5, D - 0.4), (W - 0.45, 1.3)]
        R.lamp_spots = [(xn + 0.5, D - 0.3), (0.45, 0.85)]
    else:
        by = 0.01 + bw / 2
        R.reading_spots3 = [(3, D - by - 0.33, 1.3), (3, D - by + 0.33, 1.3)]
        R.art_span3, R.art_z3 = (W - 3.0, W - 1.0), 1.2
        R.focus = [(bl / 2, by)]
        R.vase_spots3 = [(W - 0.45, D - 0.4), (2.4, D - 0.4)]
        R.plant_spots = [(W - 0.45, D - 0.4), (2.6, D - 0.4), (W - 0.45, 1.3)]
        R.lamp_spots = [(W - 0.45, 0.5)]


def _general_hints(R, lp, bed, bw, bl, info, ns, zb):
    W, D, H = R.W, R.D, R.H
    wall, slot = info["wall"], lp["slot"]
    R.focus = [(bed["x"], bed["y"])]
    rs = []
    if wall is not None:
        for sgn in (-1, 1):
            if sgn in ns:
                o = ns[sgn]
                a = o["x"] if wall == 2 else o["y"]
                rs.append((wall, PL.wall_s(R, wall, a), 1.2 + zb))
                continue
            side = SIDE_WALL.get((wall, info.get("end"))) if slot == "corner" else None
            sgn_c = (-1 if info.get("end") == "lo" else 1) if info.get("end") else None
            if side not in (None, 0) and sgn == sgn_c:
                (px, py), (ux, uy), _n, Ls = core.wall_frame(R.sh, side)
                hx, hy = PL.local(bed, 0.0, bl / 2)
                s_head = (hx - px) * ux + (hy - py) * uy
                s_corner = 0.0 if abs(s_head) < abs(Ls - s_head) else Ls
                rs.append((side, 0.5 if s_corner == 0.0 else Ls - 0.5, 1.25 + zb))
            else:
                rs.append((wall, PL.wall_s(R, wall, info["a"] + sgn * 0.33), 1.3 + zb))
    else:
        ex, ey, dx, dy = CORNER_XY[lp["corner"]]
        cx, cy = ex * W, ey * D
        for w in (2 if ey == 1 else 0, 3 if ex == 0 else 1):
            if w == 0:
                continue
            (px, py), (ux, uy), _n, Lw = core.wall_frame(R.sh, w)
            s_c = (cx - px) * ux + (cy - py) * uy
            rs.append((w, s_c + (0.9 if s_c < Lw / 2 else -0.9), 1.25))
    R.reading_spots3 = rs

    if wall == 2:
        s_bed = W - info["a"]
        R.art_span3, R.art_z3 = (max(0.24, s_bed - 0.9), min(W - 0.24, s_bed + 0.9)), 1.45 + zb
    else:
        tall = [o for o in R.objs if o.get("layer") is None and o.get("placement") is None and
                o.get("z", 0.0) + o["size"][2] > 1.05]
        keep = R.objs
        R.objs = tall
        try:
            runs = PL.runs(R, 2, 0.7, GAPS) or [(0.24, W - 0.24)]
        finally:
            R.objs = keep
        s0, s1 = max(runs, key=lambda r: r[1] - r[0])
        c, half = (s0 + s1) / 2, min(1.0, (s1 - s0) / 2)
        low = [o["z"] + o["size"][2] for o in R.objs if o.get("layer") is None and o.get("placement") is None and
               PL.proj(R, 2, o)[2] < 0.7 and PL.proj(R, 2, o)[0] < c + half and PL.proj(R, 2, o)[1] > c - half]
        R.art_span3, R.art_z3 = (max(0.24, c - half), min(W - 0.24, c + half)), max([1.2] + [z + 0.25 for z in low])
    spots = PL.floor_spots(R)
    R.vase_spots3 = spots[:3]
    R.plant_spots = spots[:6]
    R.lamp_spots = [PL.local(bed, sgn * (bw / 2 + 0.32), bl / 2 - 0.3) for sgn in (1, -1)] + spots[:2]


def _consistent(lp) -> bool:
    if lp["slot"] in ("offset", "corner") and CORNER_END[HEAD_WALL[lp["head"]]].get(lp["corner"]) is None:
        return False
    if lp["platform"] == "yes" and lp["slot"] not in ("centre", "offset", "corner"):
        return False
    return True


SPACE = PL.LayoutSpace(values=LAYOUT_VALUES, geo_keys=GEO_KEYS, presets=LAYOUT_PRESET, arrange=_arrange,
                       consistent=_consistent, keep=("curtain_extra3", "sheer_closed3", "gallery_n3"),
                       kinds=("platform",),


                       counts=("bedside", ("lamps", lambda b, P, v: b["bedside"] != "none" and
                                           "table_lamps" not in (getattr(P, "fx_kinds", None) or ()))))


def bedroom(R):
    hints(R)
    P = R.P
    raw = P.kind["bedlayout"][2]
    R.front_fill3 = lambda _R: None
    R.curtain_extra3 = 0.3
    R.sheer_closed3 = True
    R.gallery_n3 = (8, 4)
    R.decor_param3 = PL.decor_param

    PL.place(R, SPACE, raw, raw["p"])
    R.art_wall3 = 2


def diversity_plans():
    pos = []
    for head in ("back", "window", "right"):
        pos += [(head, "centre", "back_left"), (head, "floating", "back_left")]
        for slot in ("offset", "corner"):
            pos += [(head, slot, c) for c in CORNER_END[HEAD_WALL[head]]]
    pos += [("back", "diagonal", c) for c in LAYOUT_VALUES["corner"]]
    stores = [(k, w) for k in STORE_VALUES["kind"] if k != "underbed" for w in STORE_VALUES["width"]] + \
        [("underbed", "standard")]
    out = []
    for (head, slot, corner) in pos:
        for bw, side, plat, store in itertools.product(LAYOUT_VALUES["bed_w"], LAYOUT_VALUES["bedside"],
                                                       LAYOUT_VALUES["platform"], LAYOUT_VALUES["store"]):
            lp = dict(head=head, slot=slot, corner=corner, bed_w=bw, bedside=side, platform=plat, store=store, strict=True)
            if not _consistent(dict(LAYOUT_PRESET["sym"], **lp)):
                continue
            for kind, width in stores:
                plan = {"furniture_layout": {"label": "p", "base": "Centred Symmetrical", "override": lp},
                        "storage_solution": {"label": "s", "base": "Freestanding Dresser",
                                             "override": {"kind": kind, "width": width, "kit": "fixed", "handle": "black"}}}
                out.append((plan, {"head/slot": f"{head}/{slot}", "storage_kind": kind}))
    return out


BUILDERS3["bedroom"] = bedroom
