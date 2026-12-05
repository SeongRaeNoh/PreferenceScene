from __future__ import annotations

import math

from . import build as B, core, kit3, spec3, view
from .rooms import (PI, decor_on_tops, fixtures, floor_plants, hanging_plants, hints, lamp_candidates,
                    perimeter_spots, skin_wall, surfaces)


def _first(R, parts, base, typ, spots, top=False, **kw):
    o = R.first([R.proc_wall(parts, base, typ, w, s, gap=0.02, **kw) for (w, s) in spots])
    if o is not None and top:
        R.tops.append(dict(R.top_of(o), id=o["id"]))
    return o


def tv3(M, w=1.65, h=0.95):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("sc", **{"rgb": [0.02, 0.025, 0.035], "rough": 0.06})
    z0 = 0.1
    p.box([0, 0, z0 + h / 2], [w, 0.045, h], "k")
    p.box([0, -0.025, z0 + h / 2], [w - 0.04, 0.006, h - 0.04], "sc")
    p.box([0, 0.0, z0 / 2], [0.08, 0.04, z0 + 0.004], "k")
    p.box([0, 0.0, 0.006], [0.5, 0.22, 0.012], "k")
    return p


def seat3(R, kind, x, y, yaw):
    P, M = R.P, R.M
    if kind in ("sofa", "loveseat", "chair"):
        k = "armchair" if kind == "chair" else kind
        return R.put(R.proc(kit3.sofa3(P, M, k), k, "armchair" if k == "armchair" else "sofa", x, y, yaw))
    if kind == "bench":
        return R.put(R.proc(kit3.bench3(P, M), "bench", "bench", x, y, yaw))
    if kind == "pouf":
        return R.put(R.proc(kit3.ottoman3(P, M), "pouf", "ottoman", x, y, yaw))
    if kind == "cushion":
        i = R.count.get("floor_cushion", 0)
        p = B.floor_cushion6(M, P.textile(i % 3), None, stack=2 if i == 0 else 1)
        return R.put(R.proc(p, "floor_cushion", "cushion", x, y, yaw))
    if kind in ("U", "L"):
        w, d = getattr(R, "_u_dims", (3.0, 2.4) if kind == "U" else (2.6, 2.0))

        return R.put(R.proc(kit3.sectional3(P, M, kind, w, d, one=True), "sectional", "sofa", x, y, yaw))
    return None


def _face(x, y, tx, ty):
    return math.atan2(tx - x, -(ty - y))


TVX = 3.1


def seat_plan(lay, cfg, W, D):
    if lay == "conversation":
        N, S, Wv, E = (3.0, 3.65, 0.0), (3.0, 1.25, PI), (1.6, 2.45, PI / 2), (4.4, 2.45, -PI / 2)
        plan = {"sofa_chairs": [("sofa",) + N, ("chair",) + Wv, ("chair",) + E],
                "three_piece": [("sofa",) + N, ("loveseat", 1.6, 2.35, PI / 2), ("chair",) + E],


                "loveseats": [("loveseat", 1.25, 2.9, PI / 2), ("loveseat", 3.95, 2.9, -PI / 2)],
                "bench_ottoman": [("bench",) + N, ("pouf",) + Wv, ("pouf",) + E, ("bench",) + S],
                "floor_cushions": [("cushion",) + N, ("cushion",) + S, ("cushion",) + Wv, ("cushion",) + E,
                                   ("cushion", 2.0, 3.3, 0.0), ("cushion", 4.0, 3.3, 0.0)],
                "u_sectional": [("U", 3.0, 2.6, 0.0)]}
        return plan[cfg], ((2.6, 2.9) if cfg == "loveseats" else (3.0, 2.45))
    if lay == "tv":

        tv = (TVX, D - 0.25)
        sx, sy = TVX, 1.55
        Wl, El = (TVX - 1.7, 1.75), (TVX + 1.7, 1.75)
        plan = {"sofa_chairs": [("sofa", sx, sy, PI), ("chair",) + Wl + (_face(*Wl, *tv),),
                                ("chair",) + El + (_face(*El, *tv),)],
                "three_piece": [("sofa", sx, sy, PI), ("chair",) + Wl + (_face(*Wl, *tv),),
                                ("loveseat", TVX + 2.0, 1.95, _face(TVX + 2.0, 1.95, *tv))],
                "loveseats": [("loveseat", TVX - 1.05, 1.6, PI), ("loveseat", TVX + 1.05, 1.6, PI)],
                "bench_ottoman": [("bench", sx, 1.7, PI), ("pouf",) + Wl + (PI,), ("pouf",) + El + (PI,),
                                  ("bench", sx, 0.95, PI)],
                "floor_cushions": [("cushion", sx, 1.75, PI), ("cushion", sx - 1.2, 2.05, PI),
                                   ("cushion", sx + 1.2, 2.05, PI), ("cushion", sx - 0.8, 0.95, PI),
                                   ("cushion", sx + 0.8, 0.95, PI)],
                "u_sectional": [("U", TVX, 1.95, PI)]}
        return plan[cfg], (TVX, 2.6)
    if lay == "wall":

        N, Wv, E = (2.75, D - 0.5, 0.0), (0.5, 0.6, PI / 2), (W - 0.5, 2.6, -PI / 2)
        plan = {"sofa_chairs": [("sofa",) + N, ("chair",) + Wv, ("chair",) + E],


                "three_piece": [("sofa", 1.15, D - 0.5, 0.0), ("loveseat", 3.05, D - 0.5, 0.0), ("chair",) + Wv],
                "loveseats": [("loveseat", 1.05, D - 0.5, 0.0), ("loveseat", 3.05, D - 0.5, 0.0)],
                "bench_ottoman": [("bench",) + N, ("pouf",) + Wv, ("pouf",) + E],
                "floor_cushions": [("cushion",) + N, ("cushion",) + Wv, ("cushion",) + E, ("cushion", 1.6, D - 0.5, 0.0)],
                "u_sectional": [("U", 2.3, D - 1.25, 0.0)]}
        return plan[cfg], (3.2, 2.6)

    Nh, Wc, Ec = (1.75, D - 0.5, 0.0), (1.0, 2.5, PI * 0.75), (2.85, 3.1, -PI / 2)
    plan = {"sofa_chairs": [("sofa",) + Nh, ("chair",) + Wc, ("chair",) + Ec],
            "three_piece": [("sofa",) + Nh, ("loveseat", 3.0, 3.2, -PI / 2), ("chair",) + Wc],
            "loveseats": [("loveseat", 0.85, 3.4, PI / 2), ("loveseat", 2.75, 3.4, -PI / 2)],
            "bench_ottoman": [("bench", 1.75, D - 0.4, 0.0), ("pouf", 1.0, 2.65, 0.0), ("pouf", 2.7, 3.0, 0.0)],
            "floor_cushions": [("cushion", 1.75, 4.3, 0.0), ("cushion", 0.75, 3.4, 0.0), ("cushion", 2.85, 3.4, 0.0),
                               ("cushion", 1.75, 2.55, 0.0)],

            "u_sectional": [("U", 1.9, D - 1.07, 0.0)]}
    return plan[cfg], (1.8, 3.4)


import itertools

from . import param_layout as PL

LAYOUT_VALUES = {
    "focus": ("table", "tv", "open"),
    "form": ("around", "u", "l", "facing", "row", "walls"),
    "anchor": ("centre", "back", "left"),
    "spacing": ("standard", "compact", "airy"),
    "angle": ("square", "angled"),
    "dining": ("no", "yes"),
}
LAYOUT_KEYS = tuple(LAYOUT_VALUES)
GEO_KEYS = LAYOUT_KEYS
LAYOUT_PRESET = {
    "conversation": dict(focus="table", form="around", anchor="centre", spacing="standard", angle="square", dining="no"),
    "tv": dict(focus="tv", form="u", anchor="centre", spacing="standard", angle="angled", dining="no"),
    "wall": dict(focus="open", form="walls", anchor="back", spacing="standard", angle="square", dining="no"),
    "hybrid": dict(focus="table", form="u", anchor="back", spacing="compact", angle="angled", dining="yes"),
}
SEAT_VALUES = {
    "main": ("sofa", "long_sofa", "loveseat", "u_sectional", "l_sectional", "bench", "cushions", "armchair"),
    "second": ("none", "sofa", "loveseat", "bench"),
    "chairs": ("0", "1", "2", "4"),
    "poufs": ("0", "1", "2"),
    "chair_shape": ("club", "wing", "armless"),
    "chair_frame": ("room", "scandi", "industrial", "midcentury", "traditional", "rattan", "contemporary"),
}
SEAT_KEYS = ("main", "second", "chairs", "poufs")
SEAT_PRESET = {"u_sectional": ("u_sectional", "none", "0", "0"), "sofa_chairs": ("sofa", "none", "2", "0"),
               "three_piece": ("sofa", "loveseat", "1", "0"), "floor_cushions": ("cushions", "none", "0", "0"),
               "loveseats": ("loveseat", "loveseat", "0", "0"), "bench_ottoman": ("bench", "bench", "0", "2")}
TABLE_VALUES = {
    "focus": ("coffee", "side", "all"),
    "table_shape": ("rect", "round", "oval", "square"),
    "table_size": ("standard", "small", "large"),
    "table_top": ("kit", "glass", "marble", "black", "white", "painted"),
    "table_legs": ("kit", "tapered", "splayed", "turned", "block", "pedestal", "metal", "chrome"),
}
KIT_NAME = {"scandi": "Scandinavian", "industrial": "Industrial", "midcentury": "Mid-Century Modern",
            "traditional": "Traditional", "rattan": "Rattan & Cane", "contemporary": "Contemporary"}
TABLE_DIMS = {"rect": {"standard": (1.1, 0.62), "small": (0.8, 0.5), "large": (1.4, 0.8)},
              "oval": {"standard": (1.1, 0.62), "small": (0.8, 0.5), "large": (1.4, 0.8)},
              "round": {"standard": (0.85, 0.85), "small": (0.6, 0.6), "large": (1.05, 1.05)},
              "square": {"standard": (0.85, 0.85), "small": (0.65, 0.65), "large": (1.0, 1.0)}}
SPACING = {"compact": 0.3, "standard": 0.45, "airy": 0.7}
U_DIMS = {"u_sectional": {"compact": (2.8, 2.2), "standard": (3.0, 2.4), "airy": (3.2, 2.6)},
          "l_sectional": {"compact": (2.4, 1.9), "standard": (2.6, 2.0), "airy": (2.8, 2.2)}}
TV_VIEW = {"back": 1.6, "centre": 2.0}
TV_VIEW_D = {"compact": -0.2, "standard": 0.0, "airy": 0.3}
WALL_BACK_GAP, WIN_WALL_GAP = 0.04, 0.4

N_CUSHION = 5


def _design(P, side=False):
    k = P.kit
    if "table_shape" not in k:
        return None
    return k if k.get("focus", "coffee") in (("side", "all") if side else ("coffee", "all")) else None


def _table_parts(R, dz, w, d, h, side=False):
    P, M = R.P, R.M
    X = kit3.mats(P, M)
    shape, top, legs = dz.get("table_shape", "rect"), dz.get("table_top", "kit"), dz.get("table_legs", "kit")
    if side:
        shape = "round" if shape in ("round", "oval") else "square"
    else:
        w, d = TABLE_DIMS[shape]["small" if (w, d) == (0.8, 0.5) else dz.get("table_size", "standard")]
    hx = dz.get("hex")
    tm = {"kit": X["wood"], "glass": X["glass"], "marble": M.acg("acg:Marble012", 1.0, rough=0.15),
          "black": M.gloss("#141414"), "white": X["white"], "painted": M.gloss(hx) if hx else X["white"]}[top]
    p = core.Parts()
    p.mat("t", **tm)
    p.mat("l", **(X["black"] if legs == "metal" else X["chrome"] if legs == "chrome" else X["wood"]))
    th = 0.012 if top == "glass" else 0.045 if top in ("marble", "black") else 0.035
    zt = h - th / 2
    if shape == "round":
        p.cyl([0, 0, zt], w / 2, th, "t", n=40, sm=True)
    elif shape == "oval":
        p.rbox([0, 0, zt], [w, d, th], "t", r=min(w, d) / 2 - 0.005, seg=8)
    else:
        p.rbox([0, 0, zt], [w, d, th], "t", r=0.02, seg=3)
    lh = h - th
    fw, fd = (w * 0.68, d * 0.68) if shape in ("round", "oval") else (w, d)
    if legs == "pedestal":
        p.cyl([0, 0, lh / 2], 0.045, lh, "l", n=20, sm=True)
        p.cyl([0, 0, 0.0125], min(w, d) * 0.28, 0.025, "l", n=28, sm=True)
    elif legs == "block":
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.box([sx * (fw / 2 - 0.07), sy * (fd / 2 - 0.07), lh / 2], [0.09, 0.09, lh], "l")
    else:
        kn = {"kit": P.kit["kit"], "tapered": "scandi", "splayed": "midcentury", "turned": "traditional",
              "metal": "industrial", "chrome": "contemporary"}[legs]
        spl = 0.12 if legs == "splayed" else P.kit.get("splay", 0.0) if legs == "kit" else 0.0
        kit3._legs(p, kn, fw, fd, lh, 0.05 if side else 0.09, splay=spl)
    return p


def _ctable(R, w, d, h, side=False):
    P = R.P
    dz = _design(P, side)
    if dz is None:
        return kit3.side_table(P, R.M, w, h) if side else kit3.coffee_table(P, R.M, w, d, h)
    return _table_parts(R, dz, w, d, h, side)


def _chair(R, sp):
    P, M = R.P, R.M
    shape, frame = sp.get("chair_shape", "club"), sp.get("chair_frame", "room")
    keep = P.kit
    if frame in KIT_NAME:
        P.kit = dict(spec3.KIT_LR[KIT_NAME[frame]], name=KIT_NAME[frame])
    try:
        if shape == "club":
            return kit3.sofa3(P, M, "armchair")
        w, d, n = kit3.SEAT_DIMS["armchair"]
        return kit3.seat_run(P, M, w, d, n, arms=("L", "R") if shape == "wing" else (), wing=shape == "wing",
                             pillows=False)
    finally:
        P.kit = keep


def _seat_open(sp) -> bool:
    return any(k in sp for k in SEAT_VALUES)


def _seat_cfg(sp):
    if not _seat_open(sp):
        return sp["kind"]
    sig = _seat_sig(sp)
    return next((c for c, s in SEAT_PRESET.items() if s == sig), None)


def _seat_sig(sp):
    sig = tuple(sp.get(k, v) for k, v in zip(SEAT_KEYS, ("sofa", "none", "0", "0")))
    if sp.get("focus") == "chairs" and sp.get("kind") in SEAT_PRESET:
        m, s2, _c, pf = SEAT_PRESET[sp["kind"]]
        sig = (m, s2, sig[2] if sig[2] != "0" else "1", pf)
    return sig


def _kinds(sp):
    m, s2, c, pf = _seat_sig(sp) if _seat_open(sp) else SEAT_PRESET[sp["kind"]]
    out = ["cushion"] * N_CUSHION if m == "cushions" else ["chair" if m == "armchair" else m]
    if s2 != "none":
        out.append(s2)
    return out + ["chair"] * int(c) + ["pouf"] * int(pf)


def _parts(R, k, sp, ud=None):
    P, M = R.P, R.M
    if k in ("sofa", "loveseat"):
        return kit3.sofa3(P, M, k), k, "sofa"
    if k == "long_sofa":
        return kit3.seat_run(P, M, 2.6, 0.92, 4), "sofa", "sofa"
    if k == "chair":
        return _chair(R, sp), "armchair", "armchair"
    if k == "bench":
        return kit3.bench3(P, M), "bench", "bench"
    if k == "pouf":
        return kit3.ottoman3(P, M), "pouf", "ottoman"
    if k == "cushion":
        i = R.count.get("floor_cushion", 0)
        return B.floor_cushion6(M, P.textile(i % 3), None, stack=2 if i == 0 else 1), "floor_cushion", "cushion"
    return kit3.sectional3(P, M, "U" if k == "u_sectional" else "L", ud[0], ud[1], one=True), "sectional", "sofa"


def _dims(R, k, sp, ud=None):
    lo, hi = _parts(R, k, sp, ud)[0].bbox()
    return hi[0] - lo[0], hi[1] - lo[1]


def _slots(form, kinds, tw, td, gap, angled, dims):
    def N(k):
        return (k, 0.0, td / 2 + gap + dims(k)[1] / 2, 0.0)

    def S(k):
        return (k, 0.0, -(td / 2 + gap + dims(k)[1] / 2), PI)

    def side(k, sgn):
        x = sgn * (tw / 2 + gap + dims(k)[1] / 2)
        if angled:
            y = 0.35 * (td / 2 + gap)
            return (k, x, y, _face(x, y, 0.0, 0.0))
        return (k, x, 0.0, -sgn * PI / 2)

    def corner(k, sx, sy):
        r = max(dims(k)) / 2
        x, y = sx * (tw / 2 + gap + r), sy * (td / 2 + gap + r)
        return (k, x, y, _face(x, y, 0.0, 0.0))
    slot = {"N": N, "S": S, "W": lambda k: side(k, -1), "E": lambda k: side(k, 1),
            "cSW": lambda k: corner(k, -1, -1), "cSE": lambda k: corner(k, 1, -1),
            "cNW": lambda k: corner(k, -1, 1), "cNE": lambda k: corner(k, 1, 1)}
    rest, out = list(kinds), []
    if rest[0] == "u_sectional":
        out.append(("u_sectional", 0.0, 0.41, 0.0))
        rest, order = rest[1:], ["S", "cSW", "cSE"]
    elif rest[0] == "l_sectional":
        out.append(("l_sectional", -0.46, 0.41, 0.0))
        rest, order = rest[1:], ["E", "S", "cSE", "cSW"]
    elif form == "row":
        ws = [dims(k)[0] for k in rest]
        x = -(sum(ws) + 0.12 * (len(ws) - 1)) / 2
        for k, w in zip(rest, ws):
            out.append((k, x + w / 2, td / 2 + gap + dims(k)[1] / 2, 0.0))
            x += w + 0.12
        return out, []
    else:
        order = {"around": ["N", "W", "E", "S", "cSW", "cSE", "cNW", "cNE"],
                 "u": ["N", "W", "E", "cSW", "cSE", "S", "cNW", "cNE"],
                 "l": ["N", "W", "cSW", "S", "cNW", "cSE"],
                 "facing": ["W", "E", "N", "S", "cSW", "cSE"]}.get(form, ["N", "W", "E", "S"])
    out += [slot[s](k) for k, s in zip(rest, order)]
    return out, rest[len(order):]


def _put_checked(R, o, name, cam, fails):
    PL.clear_keepouts(R, o)
    hf = PL.hard_fails(R, cam, o, name)
    if hf:
        fails += hf
        return None
    o2 = R.put(o)
    if o2 is None:
        fails.append(name)
    return o2


def _general(R, lp, sp):
    P, M = R.P, R.M
    W, D = R.W, R.D
    cam = view.EyeCam(R.sh)
    fails = []
    focus, form, anchor = lp["focus"], lp["form"], lp["anchor"]
    gap, angled, dining = SPACING[lp["spacing"]], lp["angle"] == "angled", lp["dining"] == "yes"
    kinds = _kinds(sp)
    low = kinds[0] == "cushion"
    sect = kinds[0] if kinds[0] in U_DIMS else None
    ud = U_DIMS[sect][lp["spacing"]] if sect else None
    dz = _design(P)
    tw, td = TABLE_DIMS[dz.get("table_shape", "rect")][dz.get("table_size", "standard")] if dz else (1.1, 0.62)
    if sect == "u_sectional" and not dz:
        tw, td = (0.9, 0.55) if ud[0] - 2 * 0.92 > 1.1 else (0.5, 0.8)
    turn = form == "facing" and not sect
    if turn:
        tw, td = td, tw
    cache = {}

    def dims(k):
        if k not in cache:
            cache[k] = _dims(R, k, sp, ud)
        return cache[k]
    cx = 1.8 if dining else (TVX if focus == "tv" else 3.0)
    th = PI if focus == "tv" else (PI / 2 if anchor == "left" else 0.0)
    if form == "walls":
        pl, extra = [], []
    else:
        pl, extra = _slots(form, kinds, tw, td, gap, angled, dims)
        fails += [f"seat:{k}:no_slot" for k in extra]
        top = max(ly + abs(math.cos(a)) * dims(k)[1] / 2 + abs(math.sin(a)) * dims(k)[0] / 2 for (k, _x, ly, a) in pl)
        if focus == "tv":
            cy = D - 0.46 - TV_VIEW.get(anchor, 2.0) - TV_VIEW_D[lp["spacing"]]
        elif anchor == "back":
            cy = D - WALL_BACK_GAP - top
            xr = max(lx + abs(math.cos(a)) * dims(k)[0] / 2 + abs(math.sin(a)) * dims(k)[1] / 2 for (k, lx, _y, a) in pl)
            xl = max(abs(math.cos(a)) * dims(k)[0] / 2 + abs(math.sin(a)) * dims(k)[1] / 2 - lx for (k, lx, _y, a) in pl)
            cx = max(min(cx, 4.0 - xr), 0.15 + xl)

        elif anchor == "left":
            cx, cy = WIN_WALL_GAP + top, 2.45
        else:
            cy = 2.6 if dining else 2.45
    if focus == "tv":
        tv = _first(R, kit3.sideboard(P, M, 1.8, 0.45, 0.5), "tv_stand", "tv_stand", [(2, W - cx)])
        if tv is None:
            fails.append("tv_stand")
        else:
            R.put(R.proc(tv3(M), "tv", "tv", tv["x"], tv["y"] + 0.04, 0.0, tv["z"] + tv["size"][2], on=tv["id"],
                         placement="on_top"))
    c, s_ = math.cos(th), math.sin(th)
    placed = []
    if form == "walls":
        walls = (3, 2) if anchor == "left" else (2, 3)
        for k in kinds:
            w, d = dims(k)
            spot = None
            for wall in walls:
                rs = [r for r in PL.runs(R, wall, d) if r[1] - r[0] >= w + 0.1 and
                      not (dining and wall == 2 and r[0] < W - 3.75)]
                if rs:
                    r = max(rs, key=lambda r: r[1] - r[0])
                    spot = (wall, (r[0] + r[1]) / 2)
                    break
            if spot is None:
                fails.append(f"seat:{k}:no_wall")
                continue
            x, y, yaw = R.wall_xy(spot[0], spot[1], d, WALL_BACK_GAP)
            parts, base, typ = _parts(R, k, sp, ud)
            o = _put_checked(R, R.proc(parts, base, typ, x, y, yaw), f"seat:{k}", cam, fails)
            if o is not None:
                placed.append(o)
        cx, cy = 3.0 if not dining else 1.8, 2.6
    else:
        for (k, lx, ly, la) in pl:
            parts, base, typ = _parts(R, k, sp, ud)
            o = R.proc(parts, base, typ, cx + c * lx - s_ * ly, cy + s_ * lx + c * ly, la + th)
            o = _put_checked(R, o, f"seat:{k}", cam, fails)
            if o is not None:
                placed.append(o)

    if focus != "open" and not (focus == "tv" and sect == "u_sectional"):
        sid = next((o["id"] for o in R.objs if o["id"].startswith("sectional")), None)
        ct = R.proc(_ctable(R, tw if not turn else td, td if not turn else tw, 0.32 if low else 0.42), "coffee_table",
                    "coffee_table", cx, cy, th + (PI / 2 if turn else 0.0), **({"nest": [sid]} if sid else {}))
        ct = _put_checked(R, ct, "coffee_table", cam, fails)
        if ct is not None:
            R.tops.append(dict(R.top_of(ct), id=ct["id"]))

    sofa = next((o for o in placed if o["id"].startswith(("sofa", "sectional", "loveseat", "bench"))), None)
    if sofa is not None:
        for sgn in (-1, 1):
            dx = sofa["size"][0] / 2 + 0.33
            x, y = PL.local(sofa, sgn * dx, 0.0)
            o = R.proc(_ctable(R, 0.48, 0.48, 0.52 if not low else 0.4, side=True), "side_table", "side_table", x, y,
                       sofa["yaw"])
            if PL.hard_fails(R, cam, o, "side_table") or R.put(o) is None:
                continue
            R.tops.append(dict(R.top_of(o), id=o["id"]))
            R.lamp_tops.append(R.tops[-1])
    if dining:
        tx2, ty2 = 4.85, 2.3
        tb = _put_checked(R, R.proc(kit3.dining_table(P, M, 1.4, 0.85, 0.75), "dining_table", "dining_table", tx2, ty2,
                                    PI / 2), "dining_table", cam, fails)
        if tb is not None:
            R.tops.append(dict(R.top_of(tb), id=tb["id"]))
            lo, hi = kit3.dining_chair3(P, M).bbox()
            ox = tb["size"][1] / 2 + (hi[1] - lo[1]) / 2 + 0.04
            oy = min(0.38, tb["size"][0] / 4 + 0.05)
            for (dx, dy) in ((-ox, -oy), (-ox, oy), (ox, -oy), (ox, oy)):
                R.put(R.proc(kit3.dining_chair3(P, M), "dining_chair", "chair", tx2 + dx, ty2 + dy,
                             PI / 2 if dx < 0 else -PI / 2))
        R.pendant_line = [(tx2, ty2)]


    kit = P.kit["kit"]
    mc = kit == "midcentury"
    sbw = 1.9 if mc else 1.6
    if focus != "tv":
        spots = sorted(((r[1] - r[0], wall, (r[0] + r[1]) / 2) for wall in (2, 3) for r in PL.runs(R, wall, 0.45)
                        if r[1] - r[0] >= sbw + 0.1), reverse=True)
        if spots:
            _first(R, kit3.sideboard(P, M, sbw, 0.45, 0.66 if mc else 0.78), "sideboard", "sideboard",
                   [(w_, s) for _, w_, s in spots], top=True)
    theme = P.decor.get("theme")
    books = "full" if theme == "collector" else None
    R.storage = _first(R, kit3.tall_storage(P, M, 1.0, 1.95, 0.4, books=books, acc=spec3.FIXED["art"][0], seed=P.seed),
                       "storage", "bookshelf" if books or kit == "industrial" else "cabinet",
                       [(3, D - 0.55), (3, 0.6), (2, 5.4)], top=False)
    if R.storage is not None and (books or kit == "industrial"):
        o = R.storage
        R.shelf_tops = [{"id": o["id"], "x": o["x"], "y": o["y"], "yaw": o["yaw"], "w": 0.9, "d": 0.3, "z": 1.95,
                         "hmax": 0.4}]
    R.focus = [(cx, cy)]
    spots = PL.floor_spots(R)
    R.lamp_spots = spots[:4]
    R.plant_spots = spots[:6]
    return fails


def _old_arrange(R, lay, cfg, sp=None):
    P, M = R.P, R.M
    W, D = R.W, R.D
    low = cfg == "floor_cushions"
    kit = P.kit["kit"]
    side_spots = {"conversation": [(2, 4.15), (2, 3.3), (3, 0.95)], "tv": [],
                  "wall": [(2, 5.35), (3, 4.3)], "hybrid": [(2, 4.6), (3, 0.95)]}.get(lay, [(2, 4.15)])
    if lay == "tv":
        st = kit3.sideboard(P, M, 1.8, 0.45, 0.5)
        tv = _first(R, st, "tv_stand", "tv_stand", [(2, W - TVX)])
        if tv is not None:
            R.put(R.proc(tv3(M), "tv", "tv", tv["x"], tv["y"] + 0.04, 0.0, tv["z"] + tv["size"][2], on=tv["id"],
                         placement="on_top"))
    seats, (fx, fy) = seat_plan(lay, cfg, W, D)
    if cfg == "u_sectional":
        R._u_dims = {"tv": (3.0, 2.0), "hybrid": (2.9, 2.1)}.get(lay, (3.0, 2.4))
    miss = []
    for (kind, x, y, yaw) in seats:
        if sp is not None and kind == "chair":
            o = R.put(R.proc(_chair(R, sp), "armchair", "armchair", x, y, yaw))
        else:
            o = seat3(R, kind, x, y, yaw)
        if o is None:
            miss.append(f"seat:{kind}")
        if kind == "U" and o is not None:
            R._u = (x, y, yaw)

    tx, ty, tyaw = fx, fy, 0.0
    if lay == "tv":
        ty = 2.6
    if cfg == "loveseats" and lay in ("conversation", "hybrid"):
        tyaw = PI / 2
    cw, cd = (1.1, 0.62)
    if cfg == "u_sectional" and getattr(R, "_u", None):
        ux, uy, uyaw = R._u
        uw, ud = R._u_dims
        inner = ud / 2 - 0.92
        tx, ty = ux + B.rot(0, (inner - ud / 2) / 2 + 0.05, uyaw)[0], uy + B.rot(0, (inner - ud / 2) / 2 + 0.05, uyaw)[1]
        cw, cd = (0.9, 0.55) if uw - 2 * 0.92 > 1.1 else (0.5, 0.8)
    if lay != "wall" and not (lay == "tv" and cfg == "u_sectional"):

        sect = next((o["id"] for o in R.objs if o["id"].startswith("sectional")), None)
        for (w_, d_) in ((cw, cd), (0.8, 0.5)):
            ct = R.put(R.proc(_ctable(R, w_, d_, 0.32 if low else 0.42), "coffee_table", "coffee_table",
                              tx, ty, tyaw, **({"nest": [sect]} if sect else {})))
            if ct is not None:
                R.tops.append(dict(R.top_of(ct), id=ct["id"]))
                break

    sofa = next((o for o in R.objs if o["id"].startswith(("sofa", "sectional", "loveseat", "bench"))), None)
    if sofa is not None:
        for sgn in (-1, 1):
            dx = sofa["size"][0] / 2 + 0.33
            x, y = sofa["x"] + B.rot(sgn * dx, 0, sofa["yaw"])[0], sofa["y"] + B.rot(sgn * dx, 0, sofa["yaw"])[1]
            o = R.put(R.proc(_ctable(R, 0.48, 0.48, 0.52 if not low else 0.4, side=True), "side_table", "side_table", x, y,
                             sofa["yaw"]))
            if o is not None:
                R.tops.append(dict(R.top_of(o), id=o["id"]))
                R.lamp_tops.append(R.tops[-1])
    if lay == "hybrid":
        tx2, ty2 = 4.85, 2.3
        tb = R.put(R.proc(kit3.dining_table(P, M, 1.4, 0.85, 0.75), "dining_table", "dining_table", tx2, ty2, PI / 2))
        if tb is not None:
            R.tops.append(dict(R.top_of(tb), id=tb["id"]))
            ch = kit3.dining_chair3(P, M)
            lo, hi = ch.bbox()
            ox = tb["size"][1] / 2 + (hi[1] - lo[1]) / 2 + 0.04
            oy = min(0.38, tb["size"][0] / 4 + 0.05)
            for (dx, dy) in ((-ox, -oy), (-ox, oy), (ox, -oy), (ox, oy)):
                R.put(R.proc(kit3.dining_chair3(P, M), "dining_chair", "chair", tx2 + dx, ty2 + dy,
                             PI / 2 if dx < 0 else -PI / 2))
        R.pendant_line = [(tx2, ty2)]

    if side_spots:
        mc = kit == "midcentury"
        _first(R, kit3.sideboard(P, M, 1.9 if mc else 1.6, 0.45, 0.66 if mc else 0.78), "sideboard", "sideboard",
               side_spots, top=True)
    theme = P.decor.get("theme")
    books = "full" if theme == "collector" else None
    R.storage = _first(R, kit3.tall_storage(P, M, 1.0, 1.95, 0.4, books=books, acc=spec3.FIXED["art"][0], seed=P.seed),
                       "storage", "bookshelf" if books or kit == "industrial" else "cabinet",
                       [(3, D - 0.55), (3, 0.6), (2, 5.4)], top=False)

    if R.storage is not None and (books or kit == "industrial"):
        o = R.storage
        R.shelf_tops = [{"id": o["id"], "x": o["x"], "y": o["y"], "yaw": o["yaw"], "w": 0.9, "d": 0.3, "z": 1.95,
                         "hmax": 0.4}]
    R.focus = [(tx, ty)]
    R.lamp_spots = [(2.3, D - 0.35), (0.4, 1.35), (5.0, D - 0.35), (0.4, 0.45)]
    R.plant_spots = [(2.35, D - 0.4), (0.45, 3.65), (0.45, 1.4), (W * 0.5 + 1.6, D - 0.4), (5.0, 4.0), (0.45, 0.45)]
    return miss


def _arrange(R, lp, preset=None):
    sp = R.P.kind["seating"][2]
    cfg = _seat_cfg(sp)
    if preset is not None and cfg is not None:
        return _old_arrange(R, preset, cfg, sp if _seat_open(sp) else None)
    return _general(R, lp, sp)


def _consistent(lp) -> bool:
    f, fo, a = lp["focus"], lp["form"], lp["anchor"]
    if fo == "walls" and (f != "open" or a == "centre"):
        return False
    if f == "tv" and (fo in ("around", "facing", "walls") or a == "left"):
        return False
    return True


SPACE = PL.LayoutSpace(values=LAYOUT_VALUES, geo_keys=GEO_KEYS, presets=LAYOUT_PRESET, arrange=_arrange,
                       consistent=_consistent, kinds=("focus", "form", "dining"))


def living_room(R):
    hints(R)
    P = R.P
    if P.decor.get("param"):
        R.decor_param3 = PL.decor_param
        R.vase_spots3 = [(2.3, R.D - 0.3), (0.35, 3.62), (5.2, R.D - 0.3)]
    raw = P.kind["layout"][2]

    PL.place(R, SPACE, raw, raw["p"])


SEAT_SETS = list(SEAT_PRESET.values()) + [("long_sofa", "none", "2", "0"), ("sofa", "none", "2", "1"),
                                          ("l_sectional", "none", "1", "0"), ("armchair", "none", "3", "1"),
                                          ("sofa", "sofa", "0", "0"), ("loveseat", "none", "2", "0")]


def diversity_plans():
    out = []
    for combo in itertools.product(*LAYOUT_VALUES.values()):
        lp = dict(zip(LAYOUT_KEYS, combo))
        if not _consistent(lp):
            continue
        for s in SEAT_SETS:
            plan = {"layout_type": {"label": "p", "base": "Conversation Circle", "override": dict(lp, strict=True)},
                    "seating_config": {"label": "s", "base": "Sofa & Accent Chairs",
                                       "override": dict(zip(SEAT_KEYS, s), chair_shape="club", chair_frame="room")}}
            out.append((plan, {"form": lp["form"], "focus": lp["focus"], "seats": "+".join(s)}))
    return out


def _slats(mat, w, h, pitch=0.085, sw=0.045, depth=0.04):
    p = core.Parts()
    p.mat("w", **mat)
    p.mat("b", **{"rgb": [0.05, 0.045, 0.04], "rough": 0.9})
    p.box([0, 0.012, h / 2], [w, 0.008, h], "b")
    for i in range(int(w / pitch)):
        p.box([-w / 2 + pitch * (i + 0.5), -0.008, h / 2], [sw, depth, h], "w")
    return p


def _spans(R, fw):
    wins = [(o, o + wd) for (w, o, wd, sl, h) in R.sh["windows"] if w == fw]
    spans, cur = [], 0.0
    for (a, b) in sorted(wins):
        if a - cur > 0.2:
            spans.append((cur, a))
        cur = b
    if R.wall_len(fw) - cur > 0.2:
        spans.append((cur, R.wall_len(fw)))
    return spans


def _formwork(w, h, pw=1.2, ph=0.6, lw=0.015, hole=0.015):
    p = core.Parts()
    p.mat("j", **{"rgb": [0.36, 0.35, 0.33], "rough": 0.9})
    p.mat("t", **{"rgb": [0.13, 0.125, 0.12], "rough": 0.9})
    nx, nz = max(1, round(w / pw)), max(1, round(h / ph))
    pw, ph = w / nx, h / nz
    for i in range(nx + 1):
        p.box([min(max(-w / 2 + i * pw, -w / 2 + lw / 2), w / 2 - lw / 2), -0.002, h / 2], [lw, 0.004, h], "j")
    for k in range(1, nz):
        p.box([0, -0.002, k * ph], [w, 0.004, lw], "j")
    for i in range(nx):
        for k in range(nz):
            for fx in (0.25, 0.75):
                p.cyl([-w / 2 + (i + fx) * pw, -0.003, (k + 0.5) * ph], hole, 0.006, "t", ax="y", n=12)
    return p


def feature_wall(R):
    F = R.P.feature
    if not F:
        return
    M = R.M
    fw = getattr(R.P, "feature_wall_idx", 2)
    if F.get("material"):
        skin_wall(R, fw, M.acg(F["material"], F.get("tile", 1.0)), base="feature")
        if F.get("formwork"):
            for (a, b) in _spans(R, fw):
                R.put(R.proc_wall(_formwork(b - a - 0.04, R.H - 0.02), "formwork", "wall_panel", fw, (a + b) / 2,
                                  gap=0.014, placement="wall_mounted", layer="skin"))
    elif F.get("pat"):
        pat = dict(F["pat"], cols=[B.rgb(c) for c in F["pat"]["cols"]])
        skin_wall(R, fw, {"pat": pat, "rough": 0.75}, base="feature")
    elif F.get("slats"):
        mat = {"acg": F["slats"], "tile": [0.6, 0.6], "rough": 0.55}
        H = R.H
        wins = [(o, o + wd, sl, sl + h) for (w, o, wd, sl, h) in R.sh["windows"] if w == fw]
        spans, cur = [], 0.0
        for (a, b, sl, hd) in sorted(wins):
            if a - cur > 0.2:
                spans.append((cur, a))
            cur = b
        if R.wall_len(fw) - cur > 0.2:
            spans.append((cur, R.wall_len(fw)))
        sl_kw = {k: F[k] for k in ("pitch", "sw", "depth") if k in F}
        for (a, b) in spans:
            R.put(R.proc_wall(_slats(mat, b - a - 0.02, H - 0.01, **sl_kw), "feature_slats", "wall_panel", fw,
                              (a + b) / 2, gap=0.001, placement="wall_mounted", layer="skin"))


def big_tiles(R):
    if R.P.floor.get("weave3"):


        pat = {"kind": "weave", "cols": [[0.76, 0.68, 0.49], [0.66, 0.58, 0.4], [0.5, 0.43, 0.28]],
               "tile": [0.9, 0.9], "n": 12, "strands": 4, "seed": 3}
        R.put(R.proc(B.floor_skin({"pat": pat, "rough": 0.9}, R.W - 0.02, R.D - 0.02), "floor_cover", "floor_skin",
                     R.W / 2, R.D / 2, 0.0, layer="floor"))
    if not R.P.big_tiles:
        return


    R.objs[:] = [o for o in R.objs if not str(o.get("id", "")).startswith("floor_gloss")]
    mat = {"pat": {"kind": "grid", "cols": [B.rgb("#ece4d2"), B.rgb("#5f5a53")], "tile": [1.8, 1.8], "n": 3},
           "rough": 0.22}
    R.put(R.proc(B.floor_skin(mat, R.W - 0.02, R.D - 0.02), "floor_tiles", "floor_skin", R.W / 2, R.D / 2, 0.0,
                 layer="floor"))


def big_rug(R):
    if not R.P.big_rug:
        return
    w, d = R.W - 0.24, R.D - 0.24
    p = core.Parts()
    p.mat("b", **{"rgb": B.rgb("#1f2d4a"), "rough": 0.9})
    p.mat("bd", **{"pat": {"kind": "diamond", "cols": [B.rgb(c) for c in ("#1f2d4a", "#d9b77c", "#8a2b2b")],
                           "tile": [0.24, 0.24], "n": 1}, "rough": 0.9})
    p.mat("l", **{"rgb": B.rgb("#e9dcc0"), "rough": 0.9})
    p.mat("f", **{"pat": {"kind": "encaustic", "cols": [B.rgb(c) for c in ("#8a2b2b", "#d9b77c", "#1f2d4a", "#efe3c8")],
                          "tile": [1.1, 1.1], "n": 2}, "rough": 0.9})
    p.box([0, 0, 0.006], [w, d, 0.008], "b")
    p.box([0, 0, 0.0075], [w - 0.16, d - 0.16, 0.007], "bd")
    p.box([0, 0, 0.009], [w - 0.64, d - 0.64, 0.006], "b")
    p.box([0, 0, 0.0105], [w - 0.72, d - 0.72, 0.005], "l")
    p.box([0, 0, 0.012], [w - 0.8, d - 0.8, 0.004], "f")
    R.put(R.proc(p, "big_rug", "rug", R.W / 2, R.D / 2, 0.0, layer="floor"))


def windows3(R):
    P, M = R.P, R.M
    win = P.window
    kind = win["kind"]
    if kind == "none":
        return
    cats = core.catalog()["curtains"]
    for (w, o, wd, sill, h) in R.sh["windows"]:
        s = o + wd / 2
        head = sill + h
        if kind in ("sheer", "linen_panels", "velvet"):
            if kind == "sheer":

                fab = {"rgb": B.rgb(win["col"]) if win.get("col") else [0.97, 0.97, 0.96], "rough": 0.9, "trans": 0.55}
                extra, base = 0.36, "sheer"
            else:
                fab = M.fabric(win["col"], "linen" if kind == "linen_panels" else "velvet", 0.45)
                extra, base = (0.6 if kind == "velvet" else 0.5), "curtain"
            extra = min(extra, getattr(R, "curtain_extra3", extra))

            for (z, hh) in ((0.0, head + 0.15), (max(0.0, sill - 0.12), h + 0.3)):
                closed = kind == "sheer" and getattr(R, "sheer_closed3", False)
                ob = R.proc_wall(B.curtain(M, wd + extra, hh, fab, sheer=closed), base, "curtain", w, s, z=z, gap=0.03,
                                 placement="wall_mounted", ko_ok=True)
                if not R.conflict(ob):
                    R.put(ob)
                    break
            else:
                R.dropped.append(f"{base}:{w}:{s:.1f}")
        else:
            mat = {"blinds": M.metal(win.get("metal", "steel")),
                   "roman": M.acg("acg:Wicker010A", 0.6),
                   "shutters": M.paint(win.get("col", "#f3f1ec"), 0.5)}[kind]
            fn = {"blinds": B.blinds, "roman": B.roman_shade, "shutters": B.shutters}[kind]
            p = fn(M, wd - 0.02, h - 0.02, mat)
            lo, hi = p.bbox()
            z = sill + 0.01 if kind != "roman" else sill + h - 0.01 - (hi[2] - lo[2])
            R.put(R.proc_wall(p, kind, "window_blind", w, s, z=z, gap=0.004, placement="wall_mounted", ko_ok=True))
    del cats


def fixtures3(R):
    P, M = R.P, R.M
    L = P.light
    lit = P.lighting["lamps_on"]
    cct = P.lighting["ceiling_cct_K"]
    s_lamp = 4.0 * L.get("lamp_s", 1.0)
    kinds = list(P.fx_kinds)
    if "downlights" in kinds:
        keep = P.fx_kinds
        P.fx_kinds = ["downlights"]
        fixtures(R)
        P.fx_kinds = keep
    if "table_lamps" in kinds and not getattr(R, "lamps_placed3", False):
        tops = list(R.lamp_tops) or sorted([t for t in R.tops if 0.3 <= t["w"] and t["z"] < 1.1],
                                           key=lambda t: -t["w"] * t["d"])[:2]
        for t in tops:
            p = B.glow_lamp(M, "table", lit, P.metal, base_col="#efe9df", cct=L.get("lamp_cct", 2400), s=s_lamp)
            R.put(R.proc(p, "table_lamp", "table_lamp", t["x"], t["y"], t["yaw"], t["z"], on=t["id"], placement="on_top"))
    n_floor = kinds.count("floor_lamp")
    placed = 0
    for (x, y) in (lamp_candidates(R) if n_floor else []):
        if placed >= n_floor:
            break
        p = B.glow_lamp(M, "floor", lit, P.metal, cct=L.get("lamp_cct", 2400), s=s_lamp)
        if R.put(R.proc(p, "floor_lamp", "floor_lamp", x, y, 0.0), why="lamp_spot") is not None:
            placed += 1
    if "pendant_statement" in kinds:
        x, y = (R.focus or [(R.W / 2, R.D / 2)])[0]
        p = B.pendant(M, "drum", cct, True, "#e9e1d0", drop=0.95, r=0.45)
        lo, hi = p.bbox()
        R.put(R.proc(p, "pendant", "ceiling_lamp", x, y, 0.0, R.H - (hi[2] - lo[2]) - 0.005, layer="ceiling",
                     placement="ceiling"))
    if "reading_arms" in kinds:
        for (w, s, z) in getattr(R, "reading_spots3", []):
            R.put(R.proc_wall(reading_arm(M, L.get("arm_cct", cct), L.get("arm_s", 60.0), L.get("arm_bulb", False)),
                              "reading_lamp", "wall_lamp", w, s, z=z,
                              gap=0.005, placement="wall_mounted", ko_ok=True))
    if "chandelier_low" in kinds:
        x, y = (R.focus or [(R.W / 2, R.D / 2)])[0]
        x, y = 0.6 * x + 0.4 * R.W / 2, 0.6 * y + 0.4 * R.D / 2
        p = B.chandelier(M, "brass", True, r=0.5, tiers=2, drop=0.85)
        lo, hi = p.bbox()
        R.put(R.proc(p, "chandelier", "ceiling_lamp", x, y, 0.0, R.H - (hi[2] - lo[2]) - 0.005, layer="ceiling",
                     placement="ceiling"))
    if "cove_bright" in kinds:
        for w in (2, 3):
            Lw = R.wall_len(w) - 0.3
            R.put(R.proc_wall(B.cove(M, Lw, cct, 28.0), "cove", "led_strip", w, R.wall_len(w) / 2, z=R.H - 0.04,
                              gap=0.06, layer="ceiling", ps2_hide="ceiling", placement="ceiling"))


def reading_arm(M, cct, s=60.0, bulb=False):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("e", **M.emit(cct, s, [1.0, 1.0, 1.0]))
    p.box([0, -0.01, 0.30], [0.08, 0.02, 0.14], "k")
    p.cyl([0, -0.2, 0.30], 0.008, 0.38, "k", ax="y")
    p.cyl([0, -0.39, 0.22], 0.008, 0.16, "k")
    p.cyl([0, -0.42, 0.085], 0.095, 0.15, "k", r2=0.035, n=24)
    p.cyl([0, -0.42, 0.01], 0.088, 0.006, "e", n=24)
    if bulb:

        p.sph([0, -0.42, -0.025], 0.045, "e", sm=True)
    return p


def _painting(R, w, h, i, frame="thin"):
    cols = list(spec3.FIXED["art"][i % len(spec3.FIXED["art"])])
    kinds = ["mosaic", "stripes", "mural", "diamond", "grid", "dots", "checker"]
    return B.painting(R.M, w, h, frame, cols, R.P.seed * 100 + i, kinds[i % len(kinds)])


def _floor_vase(M):
    p = core.Parts()
    p.mat("v", **M.ceramic("#2e4a62"))
    p.cyl([0, 0, 0.3], 0.17, 0.6, "v", r2=0.12, n=28, sm=True)
    p.sph([0, 0, 0.6], 0.13, "v", sc=(1, 1, 0.6), sm=True)
    p.cyl([0, 0, 0.74], 0.06, 0.16, "v", r2=0.08, n=20, sm=True)
    return p


def _art_span(R):
    return getattr(R, "art_span3", (2.55, 5.05))


def decor3(R):
    P, M = R.P, R.M
    fn = getattr(R, "decor_param3", None)
    if fn is not None and P.decor.get("param"):
        return fn(R)
    theme = P.decor.get("theme")
    if theme == "bare":
        return
    s0, s1 = _art_span(R)
    aw, az = getattr(R, "art_wall3", 2), getattr(R, "art_z3", None)
    if theme == "statement":
        if hasattr(R, "art_span3"):
            sx, pw = (s0 + s1) / 2, min(1.5, s1 - s0 - 0.1)
        else:
            sx, pw = min(max(R.focus[0][0] if R.focus else 3.6, s0 + 0.8), s1 - 0.8), 1.5
        R.put(R.proc_wall(_painting(R, pw, pw / 1.5, 0), "art", "painting", aw, sx, z=az or 1.2, gap=0.02,
                          placement="wall_mounted"))
        for (x, y) in getattr(R, "vase_spots3", [(2.3, R.D - 0.3), (0.35, 3.62), (5.2, R.D - 0.3)]):
            if R.put(R.proc(_floor_vase(M), "floor_vase", "vase", x, y, 0.0)) is not None:
                break
    elif theme == "gallery":
        n, cols = getattr(R, "gallery_n3", (11, 4))
        span = s1 - s0
        cw = span / cols
        z0, rh = az or 1.02, 0.5
        for i in range(n):
            r_, c_ = divmod(i, cols)
            w = cw * (0.72 if i % 3 else 0.84)
            h = rh * (0.78 if i % 2 else 0.9)
            s = s0 + cw * (c_ + 0.5)
            z = z0 + r_ * rh + (rh - h) / 2
            R.put(R.proc_wall(_painting(R, w, h, i, "black"), "art", "painting", aw, s, z=z, gap=0.02,
                              placement="wall_mounted"))
    elif theme == "jungle":
        floor_plants(R, 6, big=True)
        hanging_plants(R, 3)
        P.decor_cats = {"plant": 4}
        decor_on_tops(R, 4)
    elif theme == "collector":
        b2 = kit3.tall_storage(P, M, 1.0, 1.95, 0.4, books="full", acc=spec3.FIXED["art"][1], seed=P.seed + 1)
        o2 = _first(R, b2, "storage", "bookshelf", [(3, 0.6), (2, 5.4), (2, 2.65)])
        a = R.pick("wall_clock", None, w=(0.25, 0.7))
        if a is not None:
            R.put(R.asset_wall(a, "wall_clock", 2, 3.6, gap=0.02, z=1.75, placement="wall_mounted"))


        lamp_ids = {o["on"] for o in R.objs if o.get("type") == "table_lamp" and o.get("on")}
        tops = [t for t in list(R.tops) + list(getattr(R, "shelf_tops", [])) if t["id"] not in lamp_ids]
        if o2 is not None:
            tops.append({"id": o2["id"], "x": o2["x"], "y": o2["y"], "yaw": o2["yaw"], "w": 0.9, "d": 0.3, "z": 1.95, "hmax": 0.4})
        ids = {t["id"] for t in tops}
        tops += [dict(R.top_of(o), id=o["id"]) for o in R.objs if o["id"].startswith("sideboard") and o["id"] not in ids]
        keep, R.tops = R.tops, tops
        decor_on_tops(R, max(P.n_decor, 2 * len(tops)))
        R.tops = keep


def front_fill3(R):
    _first(R, kit3.sideboard(R.P, R.M, 1.2, 0.42, 0.72), "sideboard", "sideboard", [(1, 1.95), (1, 3.3)], top=False)


def finish3(R, room):
    hints(R)
    surfaces(R)
    feature_wall(R)
    big_tiles(R)
    big_rug(R)
    windows3(R)
    getattr(R, "front_fill3", front_fill3)(R)
    fixtures3(R)
    decor3(R)
    cam = view.EyeCam(R.sh)
    spots = sorted(perimeter_spots(R, 0.42), key=lambda p: -math.hypot(p[0] - cam.o[0], p[1] - cam.o[1]))
    R.eye_log = view.clear_eye(R, list(R.plant_spots) + spots)


BUILDERS3 = {"living_room": living_room}
