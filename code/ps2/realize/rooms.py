from __future__ import annotations

import math

from . import build as B
from . import core

PI = math.pi
OPS: dict = {}


def hints(R):
    for k, v in (("focus", []), ("rug", None), ("art_spans", []), ("lamp_tops", []), ("lamp_spots", []),
                 ("plant_spots", []), ("desk_tops", []), ("extra_rugs", [])):
        if not hasattr(R, k):
            setattr(R, k, v)


def put_asset(R, t, base, x, y, yaw, z=0.0, slot=None, w=None, d=None, h=None, fit=None, role=None, top=False,
              a=None, extra=None, **kw):
    a = a or R.pick(t, slot, w, d, h, extra=extra)
    if a is None:
        R.dropped.append(f"{base}:no_asset")
        return None
    sc = R.fit_scale(a, *fit) if fit else 1.0
    o = R.aobj(a, base, x, y, yaw, z, sc, role, **kw)
    return R.put(o, top=R.top_of(o) if top else None)


def wall_asset(R, t, base, wall, s, gap=0.02, z=0.0, slot=None, w=None, d=None, h=None, fit=None, role=None,
               top=False, a=None, **kw):
    a = a or R.pick(t, slot, w, d, h)
    if a is None:
        R.dropped.append(f"{base}:no_asset")
        return None
    sc = R.fit_scale(a, *fit) if fit else 1.0
    x, y, yaw = R.wall_xy(wall, s, a["size_d_m"] * sc, gap)
    o = R.aobj(a, base, x, y, yaw, z, sc, role, **kw)
    return R.put(o, top=R.top_of(o) if top else None)


def asset_dims(R, t, slot=None, w=None, d=None, h=None, fit=None):
    a = R.pick(t, slot, w, d, h)
    if a is None:
        return None, (0, 0, 0), 1.0
    sc = R.fit_scale(a, *fit) if fit else 1.0
    return a, (a["size_w_m"] * sc, a["size_d_m"] * sc, a["size_h_m"] * sc), sc


def skin_wall(R, wall, mat, z0=0.0, z1=None, s0=0.0, s1=None, base="skin", t=0.012):
    z1 = R.H - 0.005 if z1 is None else z1
    s1 = R.wall_len(wall) if s1 is None else s1
    wins = sorted((o, o + wd, sl, sl + h) for (w, o, wd, sl, h) in R.sh["windows"] if w == wall)
    pieces = []
    cur = s0
    for (a, b, sl, hd) in wins:
        if b <= s0 or a >= s1:
            continue
        if a > cur:
            pieces.append((cur, a, z0, z1))
        if sl > z0:
            pieces.append((max(a, s0), min(b, s1), z0, min(sl, z1)))
        if hd < z1:
            pieces.append((max(a, s0), min(b, s1), max(hd, z0), z1))
        cur = b
    if cur < s1:
        pieces.append((cur, s1, z0, z1))
    for (a, b, za, zb) in pieces:
        if b - a < 0.02 or zb - za < 0.02:
            continue
        p = B.skin(mat, b - a - 0.004, zb - za - 0.002, t)
        o = R.proc_wall(p, base, "wall_panel", wall, (a + b) / 2, z=za, gap=0.001, placement="wall_mounted",
                        layer="skin")
        R.put(o)


def tile_of(mid, default=1.0):
    m = core.catalog()["mat_by_id"].get(mid)
    if m and m.get("physical_size_cm"):
        return round(m["physical_size_cm"][0] / 100.0, 3)
    return default


def art_cols(P, i):
    acc = P.acc
    base = [acc[i % 3], acc[(i + 1) % 3], B.hexmix(acc[(i + 2) % 3], "#ffffff", 0.5), B.hexmix(P.wall_hex, "#000000", 0.25)]
    return base


ART_KINDS = {"abstract": ["checker", "stripes", "diamond", "mosaic", "dots", "grid"], "scenic": ["mural", "fresco", "mural"],
             "mixed": ["mural", "checker", "fresco", "stripes", "diamond", "mural"]}


def art_kind(P, i):
    st = max(P.styles, key=P.styles.get) if P.styles else "none"
    fam = "abstract" if st in ("modern_minimalist", "industrial", "mid_century_modern", "contemporary", "retro_pop",
                              "art_deco_glam", "scandinavian", "japandi") else \
        "scenic" if st in ("traditional_classic", "victorian_antique", "rustic_farmhouse", "french_country", "coastal") else "mixed"
    if P.decor.get("abstract"):
        fam = "abstract"
    ks = ART_KINDS[fam]
    return ks[i % len(ks)]


FLOOR_GLOSS = {"Concrete": 0.2, "Terrazzo": 0.18, "Marble": 0.1, "Travertine": 0.3, "Tiles": 0.25}


def surfaces(R):
    P, M = R.P, R.M
    acc = P.walls.get("accent")
    if acc:
        if acc.get("pat"):
            cols = [B.rgb(B.hexmix(P.wall_hex, "#ffffff", 0.35)), B.rgb(P.acc[0]), B.rgb(P.acc[1]),
                    B.rgb(B.hexmix(P.acc[2], P.wall_hex, 0.5))]
            mat = {"pat": {"kind": {"damask": "diamond"}.get(acc["pat"], acc["pat"]), "cols": cols, "tile": [0.7, 0.7],
                           "n": 4}, "rough": 0.8}
        else:
            mat = M.acg(acc["material"], tile_of(acc["material"]), tint=P.surf_tint(
                core.catalog()["mat_by_id"].get(acc["material"], {}).get("mean_srgb") or [0.5, 0.5, 0.5]))
        skin_wall(R, 2, mat, base="accent")
    if P.walls.get("pat"):
        cols = [B.rgb(P.wall_hex), B.rgb(B.hexmix(P.wall_hex, P.acc[0], 0.35)), B.rgb(B.hexmix(P.wall_hex, "#ffffff", 0.4))]
        mat = {"pat": {"kind": "diamond", "cols": cols, "tile": [0.5, 0.5], "n": 6}, "rough": 0.85}
        for w in (2, 3):
            skin_wall(R, w, mat, base="wallpaper")
    if P.flags.get("wall_pat"):
        k = {"geo": "checker", "floral": "encaustic"}.get(P.flags["wall_pat"], P.flags["wall_pat"])
        cols = [B.rgb(B.hexmix(P.wall_hex, "#ffffff", 0.2)), B.rgb(P.acc[0]), B.rgb(P.acc[1]), B.rgb(P.acc[2])]
        mat = {"pat": {"kind": k, "cols": cols, "tile": [R.wall_len(3), 1.3] if k == "mural" else [0.6, 0.6], "n": 5},
               "rough": 0.8}
        skin_wall(R, 3, mat, z0=0.0, z1=1.3, base="theme_wall")
    fmid = P.floor.get("material")
    ffam = core.catalog()["mat_by_id"].get(fmid, {}).get("family", "")
    if not P.floor.get("proc") and ffam in FLOOR_GLOSS:


        mat = M.acg(fmid, tile_of(fmid, 2.0), tint=P.floor_tint(fmid), rough=FLOOR_GLOSS[ffam])
        R.put(R.proc(B.floor_skin(mat, R.W - 0.02, R.D - 0.02), "floor_gloss", "floor_skin", R.W / 2, R.D / 2, 0.0,
                     layer="floor"))
    if P.floor.get("proc") == "herringbone":
        mat = {"pat": {"kind": "herringbone", "cols": [[0.86, 0.86, 0.85], [0.78, 0.78, 0.77], [0.6, 0.6, 0.6]],
                       "tile": [0.9, 0.9], "n": 8}, "rough": 0.3}
        R.put(R.proc(B.floor_skin(mat, R.W - 0.02, R.D - 0.02), "floor_tiles", "floor_skin", R.W / 2, R.D / 2, 0.0,
                     layer="floor"))
    if P.floor.get("proc") in ("weave", "carpet_tile"):
        if P.floor["proc"] == "weave":
            pat = {"kind": "weave", "cols": [[0.71, 0.6, 0.41], [0.62, 0.51, 0.33], [0.4, 0.31, 0.19]],
                   "tile": [0.48, 0.48], "n": 8, "strands": 3, "seed": 3}
        else:
            base = B.rgb(B.hexmix(P.acc[2], "#7a7a7a", 0.6))
            pat = {"kind": "carpet_tile", "cols": [base, [c * 0.88 for c in base], [c * 0.6 for c in base]],
                   "tile": [1.0, 1.0], "n": 2, "stripes": 14}
        R.put(R.proc(B.floor_skin({"pat": pat, "rough": 0.9}, R.W - 0.02, R.D - 0.02), "floor_cover", "floor_skin",
                     R.W / 2, R.D / 2, 0.0, layer="floor"))
    if P.floor.get("proc") == "foam":
        x, y, w, d = getattr(R, "foam_area", None) or (R.W / 2, R.D / 2, 2.4, 2.0)
        cols = [B.rgb(B.hexmix(c, "#ffffff", 0.2)) for c in P.acc] + [B.rgb("#f1ede4")]
        mat = {"pat": {"kind": "foam", "cols": cols, "tile": [w, d], "n": max(2, round(w / 0.6))}, "rough": 0.75}
        R.put(R.proc(B.floor_skin(mat, w, d, 0.014), "foam_mats", "floor_mat", x, y, 0.0, layer="floor"))


def window_treatment(R):
    P, M = R.P, R.M
    if getattr(R, "_win_done", False):
        return
    R._win_done = True
    kind = (P.window or {}).get("kind")
    if kind is None:
        kind = "sheer" if P.light.get("sheer") else R.default_window
    if getattr(R, "window_force", None):
        kind = R.window_force
    short = getattr(R, "short_curtains", False)
    if kind == "none":
        return
    cats = core.catalog()["curtains"]
    for (w, o, wd, sill, h) in R.sh["windows"]:
        s = o + wd / 2
        head = sill + h
        if kind in ("curtain", "velvet", "layered"):
            fab = (P.window or {}).get("fabric")
            tcol = P.curtain_hex if kind != "velvet" else B.hsvadj(P.textile(0), 1.2, 0.55)
            if kind == "layered":
                tcol = "#d9cbb0"
            if not fab:
                lab = core.srgb2lab(core.hex2rgb(tcol))
                fab = min(cats, key=lambda c: math.dist(core.srgb2lab(c["mean_srgb"]), lab))["uid"]
            c = next(c for c in cats if c["uid"] == fab)
            tint = core.fit_tint(c["mean_srgb"], core.hex2rgb(tcol), ((-0.5, 0.5), (0.2, 1.6), (0.5, 1.3)))
            if kind == "layered":
                sh = B.curtain(M, wd + 0.1, head + 0.1, {"rgb": [0.97, 0.97, 0.96], "rough": 0.9, "trans": 0.55}, sheer=True,
                               rod=False)
                R.put(R.proc_wall(sh, "sheer", "curtain", w, s, gap=0.03, placement="wall_mounted", ko_ok=True))
            fabk = {"velvet": "velvet", "layered": "linen"}.get(kind, "linen")
            placed = False
            for (z, hh) in ((0.0, head + 0.18), (max(0.0, sill - 0.12), h + 0.3))[1 if short else 0:]:
                p = B.curtain(M, wd + (0.5 if kind == "velvet" else 0.36), hh, M.fabric(tcol, fabk, 0.45), sheer=False)
                ob = R.proc_wall(p, "curtain", "curtain", w, s, z=z, gap=0.17 if kind == "layered" else 0.03,
                                 placement="wall_mounted", ko_ok=True)
                if not R.conflict(ob):
                    R.put(ob)
                    placed = True
                    break
            if not placed:
                R.dropped.append(f"curtain:{w}:{s:.1f}")
        elif kind == "sheer":
            p = B.curtain(M, wd + 0.5, head + 0.12, {"rgb": [0.97, 0.97, 0.96], "rough": 0.9, "trans": 0.55}, sheer=False)
            for z, hh in ((0.0, head + 0.12), (max(0.0, sill - 0.1), h + 0.22))[1 if short else 0:]:
                p = B.curtain(M, wd + 0.36, hh, {"rgb": [0.97, 0.97, 0.96], "rough": 0.9, "trans": 0.55}, sheer=False)
                ob = R.proc_wall(p, "sheer", "curtain", w, s, z=z, gap=0.03, placement="wall_mounted", ko_ok=True)
                if not R.conflict(ob):
                    R.put(ob)
                    break
        else:
            mat = {"blinds": M.metal("steel" if P.metal == "chrome" else P.metal),
                   "roman": M.acg(core.catalog()["mat_by_id"].get("acg:Wicker010A", {}).get("id", "acg:Wicker005"), 0.6),
                   "shutters": M.paint("#f2f0ea", 0.5) if P.wood == "light" else M.wood()}[kind]
            fn = {"blinds": B.blinds, "roman": B.roman_shade, "shutters": B.shutters}[kind]
            p = fn(M, wd - 0.02, h - 0.02, mat)
            lo, hi = p.bbox()
            z = sill + 0.01 if kind != "roman" else sill + h - 0.01 - (hi[2] - lo[2])
            R.put(R.proc_wall(p, kind, "window_blind", w, s, z=z, gap=0.004, placement="wall_mounted", ko_ok=True))


def fixtures(R):
    P, M = R.P, R.M
    H = R.H
    lit = P.lighting["lamps_on"]
    cct = P.lighting["ceiling_cct_K"]
    foci = R.focus or [(R.W / 2, R.D / 2)]
    fx_done = {}
    for fx in P.fx_kinds:
        if fx in ("chandelier", "pendant_single"):
            name = "chandelier" if fx == "chandelier" else "pendant"
            if fx == "chandelier" and P.flags.get("playful"):
                name = "playful"
            if fx == "chandelier" and P.light.get("big"):
                name = "pendant_big"
            fxp = P.fx.get(name, {})
            a = R.pick("ceiling_lamp", None, h=(0.25, 1.2), extra=lambda a: 2.0 * math.log(fxp.get(a["uid"], 0) + 0.003))
            x, y = foci[0]
            if a is not None:
                sc = R.fit_scale(a, 0.9, 0.9, 0.9, lo=0.6, hi=1.6)
                o = R.aobj(a, "ceiling_lamp", x, y, 0.0, H - a["size_h_m"] * sc - 0.005, sc, None,
                           placement="ceiling", layer="ceiling")
                R.put(o)
        elif fx == "pendant_row":
            pts = R.pendant_line if getattr(R, "pendant_line", None) else [foci[0]]
            n = 3 if len(pts) > 1 else (2 if P.light.get("big") else 1)
            kind = {"industrial": "dome", "modern_minimalist": "globe", "scandinavian": "dome"}.get(
                max(P.styles, key=P.styles.get), "drum")
            col = B.hexmix(P.acc[0], "#202020", 0.3)
            r = 0.3 if P.light.get("big") else 0.2
            if len(pts) > 1:
                (x0, y0), (x1, y1) = pts[0], pts[-1]
                pts = [(x0 + (x1 - x0) * i / (n - 1), y0 + (y1 - y0) * i / (n - 1)) for i in range(n)]
            else:
                x, y = pts[0]
                pts = [(x + (i - (n - 1) / 2) * 0.9, y) for i in range(n)]
            for (x, y) in pts:
                p = B.pendant(M, kind, cct, True, col, drop=0.75, r=r)
                lo, hi = p.bbox()
                R.put(R.proc(p, "pendant", "ceiling_lamp", x, y, 0.0, H - (hi[2] - lo[2]) - 0.005, layer="ceiling",
                             placement="ceiling"))
        elif fx == "edison_pendants":
            x, y = foci[0]
            p = B.edison_cluster(M, 5, True, 0.55, 0.9, P.seed)
            lo, hi = p.bbox()
            R.put(R.proc(p, "edison", "ceiling_lamp", x, y, getattr(R, "edison_yaw", 0.0), H - (hi[2] - lo[2]) - 0.005,
                         layer="ceiling", placement="ceiling"))
        elif fx == "downlights":
            nx, ny = max(2, round(R.W / 1.5)), max(2, round(R.D / 1.5))
            for i in range(nx):
                for j in range(ny):
                    p = B.downlight(M, cct)
                    R.put(R.proc(p, "downlight", "downlight", R.W * (i + 0.5) / nx, R.D * (j + 0.5) / ny, 0.0, H - 0.013,
                                 layer="ceiling", ps2_hide="ceiling", placement="ceiling"))
        elif fx == "cove":
            for w in (2, 3):
                L = R.wall_len(w) - 0.3
                R.put(R.proc_wall(B.cove(M, L, cct, 9.0), "cove", "led_strip", w, R.wall_len(w) / 2, z=H - 0.04,
                                  gap=0.06, layer="ceiling", ps2_hide="ceiling", placement="ceiling"))
        elif fx in ("sconces", "mirror_sconces", "reading_lamps"):
            spots = getattr(R, "sconce_spots", []) if fx != "mirror_sconces" else getattr(R, "mirror_sconce_spots", [])
            if fx == "reading_lamps":
                spots = getattr(R, "reading_spots", [])
            if fx == "sconces" and not spots:
                spots = [(2, R.W * f, 1.75) for f in (0.2, 0.8)] + [(3, R.D * f, 1.75) for f in (0.15, 0.85)]
            sp = P.fx.get("sconce", {})
            a = R.pick("wall_lamp", None, h=(0.15, 0.7), uniq=False,
                       extra=lambda a: 2.0 * math.log(sp.get(a["uid"], 0) + 0.003))
            for (w, s, z) in spots:
                if a is not None:
                    wall_asset(R, "wall_lamp", "sconce", w, s, gap=0.015, z=z, a=a, fit=(0.35, 0.3, 0.45),
                               placement="wall_mounted")
        elif fx == "desk_lamp":
            sp = P.fx.get("desk_lamp", {})
            for t in R.desk_tops:
                a = R.pick("table_lamp", None, h=(0.3, 0.7), extra=lambda a: 2.0 * math.log(sp.get(a["uid"], 0) + 0.003))
                on_top(R, t, a, "desk_lamp", frac=0.35, typ="desk_lamp")
        elif fx == "table_lamps":


            tops = list(R.lamp_tops) or sorted([t for t in R.tops if 0.3 <= t["w"] and t["z"] < 1.1],
                                               key=lambda t: -t["w"] * t["d"])[:2]
            for t in tops:
                p = B.glow_lamp(M, "table", lit, P.metal, base_col=B.hexmix(P.acc[1], "#f4f1ea", 0.35))
                o = R.proc(p, "table_lamp", "table_lamp", t["x"], t["y"], t["yaw"], t["z"], on=t["id"],
                           placement="on_top")
                R.put(o)
        elif fx == "floor_lamp":
            if fx_done.get("floor_lamp"):
                continue
            fx_done["floor_lamp"] = True
            n = max(1, P.fx_kinds.count("floor_lamp"))
            placed = 0
            for (x, y) in lamp_candidates(R):
                if placed >= n:
                    break
                p = B.glow_lamp(M, "floor", lit, P.metal)
                if R.put(R.proc(p, "floor_lamp", "floor_lamp", x, y, 0.0), why="lamp_spot") is not None:
                    placed += 1
        elif fx == "picture_lights":
            for (w, s, z, L) in getattr(R, "picture_light_spots", []):
                R.put(R.proc_wall(B.picture_light(M, L), "picture_light", "wall_lamp", w, s, z=z, gap=0.02,
                                  placement="wall_mounted"))
        elif fx == "shelf_lights":
            for (w, s, z, L) in getattr(R, "shelf_light_spots", []):
                R.put(R.proc_wall(B.picture_light(M, L), "shelf_light", "wall_lamp", w, s, z=z, gap=0.02,
                                  placement="wall_mounted"))


def on_top(R, t, a, base, frac=0.0, dy=0.0, typ=None, role=None):
    if a is None or t is None:
        return None
    sc = min(1.0, R.fit_scale(a, t["w"] * 0.45, t["d"] * 0.9, 0.7, lo=0.4, hi=1.0))
    dx = frac * t["w"] / 2
    x, y = t["x"] + B.rot(dx, dy, t["yaw"])[0], t["y"] + B.rot(dx, dy, t["yaw"])[1]
    o = R.aobj(a, base, x, y, t["yaw"], t["z"], sc, role, on=t["id"], placement="on_top")
    if typ:
        o["type"] = typ
    return R.put(o)


SMALL = {"vase": (0.1, 0.45), "books": (0.05, 0.3), "candle": (0.05, 0.3), "tabletop_decor": (0.08, 0.4),
         "sculpture": (0.12, 0.5), "plant": (0.15, 0.55), "basket": (0.1, 0.4), "flowers": (0.15, 0.5),
         "tableware": (0.03, 0.3), "cookware": (0.05, 0.35), "small_appliance": (0.15, 0.45),
         "coffee_machine": (0.2, 0.45), "toy": (0.08, 0.45), "globe": (0.2, 0.55), "cushion": (0.1, 0.5)}


def decor_seq(P, n):
    cats = [(c, w) for c, w in sorted(P.decor_cats.items()) if c in SMALL and w > 0]
    out = []
    if not cats:
        return out
    tot = {c: 0 for c, _ in cats}
    for i in range(n):
        c = max(cats, key=lambda cw: (cw[1] - tot[cw[0]], cw[0]))[0]
        tot[c] += 1
        out.append(c)
    return out


def decor_on_tops(R, n=None):
    P = R.P
    n = P.n_decor if n is None else n
    seq = decor_seq(P, n)
    tops = [t for t in R.tops if t["w"] > 0.2 and t["d"] > 0.15]
    if not seq or not tops:
        return
    fr = [-0.6, 0.6, 0.0, -0.3, 0.3]
    k = 0
    for i, c in enumerate(seq):
        for _ in range(len(tops) * len(fr)):
            t = tops[k % len(tops)]
            f = fr[(k // len(tops)) % len(fr)]
            k += 1
            hmax = min(SMALL[c][1], t.get("hmax", 0.6))
            a = R.pick(c, None, w=(0.03, min(0.45, t["w"] * 0.4)), d=(0.02, t["d"] * 0.95), h=(SMALL[c][0], hmax))
            if a is None:
                break
            role = "decor" if c in ("vase", "tabletop_decor", "candle", "basket", "toy", "cushion") else None
            if role and i % 3:
                role = ("decor", "decor2", "decor3")[i % 3]
            if on_top(R, t, a, c, frac=f * 0.75, role=role) is not None:
                break


SEAT_T = ("sofa", "armchair", "bed", "chair", "office_chair", "bench", "sectional", "loveseat")


def perimeter_spots(R, inset=0.4):
    W, D = R.W, R.D
    out = [(inset, D - inset), (W - inset, D - inset), (inset, inset + 0.05), (W - inset, inset + 0.05)]
    for w in (2, 3, 1, 0):
        L = R.wall_len(w)
        for k in range(1, int(L / 1.0) + 1):
            s = k * 1.0 - 0.25
            if inset < s < L - inset:
                x, y = {2: (s, D - inset), 3: (inset, s), 1: (W - inset, s), 0: (s, inset)}[w]
                out.append((x, y))
    return out


def lamp_candidates(R):
    out = list(R.lamp_spots)
    for o in R.objs:
        if o.get("type") in SEAT_T and o.get("layer") not in ("floor", "ceiling"):
            for sgn in (-1, 1):
                for extra in (0.32, 0.6):
                    dx = o["size"][0] / 2 + extra
                    dy = o["size"][1] * 0.3
                    ox, oy = B.rot(sgn * dx, dy, o["yaw"])
                    out.append((o["x"] + ox, o["y"] + oy))
    return out + perimeter_spots(R, 0.35)


def floor_plants(R, n, big=False):
    if n <= 0:
        return 0
    spots = list(R.plant_spots) + perimeter_spots(R, 0.4)
    h = (1.15, 2.0) if big else (0.7, 1.8)
    placed = 0
    for i, (x, y) in enumerate(spots):
        if placed >= n:
            break
        a = R.pick("plant", None, w=(0.3, 0.9), h=h, k=0)
        if a is None:
            a = R.pick("plant", None, w=(0.25, 0.9), h=(0.7, 2.0), k=0, uniq=False)
        if put_asset(R, "plant", "plant", x, y, 0.0, a=a, fit=(0.8, 0.8, 1.9 if big else 1.6)) is not None:
            placed += 1
    return placed


def hanging_plants(R, n):
    if n <= 0:
        return 0
    cands = []
    for (w, o, wd, s, h) in R.sh["windows"]:
        for f in (-0.12, wd + 0.12):
            x, y, _ = R.wall_xy(w, o + f, 0.5, 0.05)
            cands.append((x, y))
    cands += [(0.45, R.D - 0.45), (R.W - 0.45, R.D - 0.45), (R.W * 0.5, R.D - 0.45)]
    placed = 0
    for i, (x, y) in enumerate(cands):
        if placed >= n:
            break
        p = B.hanging_plant(R.M, R.P.seed * 10 + i, cord=0.55 + 0.15 * (i % 2))
        lo, hi = p.bbox()
        o = R.proc(p, "hanging_plant", "plant", x, y, 0.0, R.H - (hi[2] - lo[2]) - 0.01, layer="ceiling",
                   placement="ceiling")
        if core.inside(R.sh, o) and R.put(o) is not None:
            placed += 1
    return placed


def wall_art(R, n=None):
    P, M = R.P, R.M
    n = P.decor.get("art", 1) if n is None else n
    if n <= 0 or not R.art_spans:
        return
    frame = {"industrial": "black", "modern_minimalist": "thin", "traditional_classic": "gilded",
             "victorian_antique": "gilded", "art_deco_glam": "gilded", "bohemian": "wood", "rustic_farmhouse": "wood",
             "scandinavian": "white", "japandi": "wood", "mid_century_modern": "wood"}.get(max(P.styles, key=P.styles.get), "thin")
    if P.decor.get("gallery") and n >= 3:
        wall, s0, s1, zmin = R.art_spans[0]
        sc = (s0 + s1) / 2
        span = min(s1 - s0, 2.6)
        cols = getattr(R, "art_cols", None) or (3 if n <= 6 else 4)
        rows = math.ceil(n / cols)
        cw = span / cols
        z0 = max(zmin + 0.18, 1.0)
        rh = min(0.55, (R.H - 0.25 - z0) / rows)
        for i in range(n):
            r_, c_ = divmod(i, cols)
            w = cw * (0.72 if (i % 3) else 0.82)
            h = rh * (0.78 if (i % 2) else 0.9)
            s = sc - span / 2 + cw * (c_ + 0.5)
            z = z0 + r_ * rh + (rh - h) / 2
            p = B.painting(M, w, h, frame, art_cols(P, i), P.seed * 100 + i, art_kind(P, i))
            R.put(R.proc_wall(p, "art", "painting", wall, s, z=z, gap=0.02, placement="wall_mounted"))
        return
    k = 0
    for (wall, s0, s1, zmin) in R.art_spans:
        if k >= n:
            break
        L = s1 - s0
        m = 1 if (L < 1.6 or n - k == 1) else 2
        for j in range(m):
            w = min(1.1, L / m * 0.7)
            h = w * 0.75
            s = s0 + L * (j + 0.5) / m
            z = max(zmin + 0.22, 1.45 - h / 2)
            if z + h > R.H - 0.15:
                continue
            p = B.painting(M, w, h, frame, art_cols(P, k), P.seed * 100 + k, art_kind(P, k))
            if R.put(R.proc_wall(p, "art", "painting", wall, s, z=z, gap=0.02, placement="wall_mounted")):
                k += 1


STAGE_ROOMS = ("living_room", "bedroom")


def stage_level(P):
    if P.decor.get("bare") or (P.room == "bedroom" and P.v.get("decor_density") == "Sparse"):
        return 0
    if P.room not in STAGE_ROOMS:
        return None
    n = P.decor.get("n", 4)
    return 1 if n <= 2 else (2 if n <= 8 else 3)


def stage_lamp(R, lvl):
    if R.P.room not in STAGE_ROOMS or any(o.get("type") in ("floor_lamp", "table_lamp") for o in R.objs):
        return
    lit = R.P.lighting["lamps_on"]
    for (x, y) in lamp_candidates(R):
        p = B.glow_lamp(R.M, "floor", lit, R.P.metal)
        if R.put(R.proc(p, "floor_lamp", "floor_lamp", x, y, 0.0), why="stage_lamp") is not None:
            return


def stage_rug(R, lvl, room):
    if R.P.room != "living_room" or room.get("rug") or not R.rug:
        return
    x, y, w, d = R.rug
    f = 0.72 if lvl == 0 else 0.85
    w, d = max(1.6, w * f), max(1.2, d * f)
    col = R.P.rug_hex
    p = core.Parts()
    p.mat("r", **R.M.fabric(B.hexmix(col, "#ffffff", 0.1), "felt", 0.6))
    p.mat("b", **R.M.fabric(B.hexmix(col, "#202020", 0.3), "felt", 0.6))
    p.box([0, 0, 0.006], [w, d, 0.012], "b")
    p.box([0, 0, 0.0125], [w - 0.14, d - 0.14, 0.003], "r")
    R.put(R.proc(p, "stage_rug", "rug", x, y, 0.0, layer="floor"))


def finish(R, room):
    hints(R)
    P = R.P
    surfaces(R)
    window_treatment(R)
    front_fill(R)
    fixtures(R)
    lvl = stage_level(P)
    if lvl is not None:
        stage_lamp(R, lvl)
    n_pl = P.decor_cats.get("plant", 0) if not P.decor.get("bare") else 0
    n_tops = len([t for t in R.tops if t["w"] > 0.2 and t["d"] > 0.15])
    if lvl == 0:
        floor_plants(R, 1, big=True)
        P.decor_cats = {"vase": 1} if not P.decor_cats else P.decor_cats
        low = sorted([t for t in R.tops if t["w"] > 0.3 and t["z"] < 0.6], key=lambda t: -t["w"] * t["d"])
        tops, R.tops = R.tops, (low[:1] or R.tops[:1])
        decor_on_tops(R, 1)
        R.tops = tops
    elif n_pl >= 5:
        fp = floor_plants(R, min(6, n_pl // 2 + 1), big=True)
        hp = hanging_plants(R, 3 if n_pl >= 8 else 2)
        P.decor_cats["plant"] = 3
        nd = max(3, P.n_decor - fp - hp)
        decor_on_tops(R, max(nd, (lvl or 0) * n_tops))
    else:
        floor_plants(R, max(min(4, (n_pl + 1) // 2), 1 if lvl else 0))
        if lvl and P.room == "living_room":
            P.decor_cats.pop("cushion", None)
            P.decor_cats.setdefault("basket", 1)
        decor_on_tops(R, None if not lvl else max(P.n_decor, lvl * n_tops))
    art = P.decor.get("art", 1)
    wall_art(R, art if lvl is None else max(art, max(1, lvl)))
    if P.rug and R.rug:
        x, y, w, d = R.rug
        if not P.flags.get("floor_rug"):
            w, d = max(1.2, w * 0.62), max(0.9, d * 0.62)
        rug = next((r for r in core.catalog()["rugs"] if r["id"] == P.rug), None)
        room["rug"] = {"material": P.rug, "x": round(x, 3), "y": round(y, 3), "yaw": 0.0, "size": [round(w, 2), round(d, 2)]}
        if rug:
            t = core.fit_tint(rug["mean_srgb"], core.hex2rgb(P.rug_hex), ((-0.5, 0.5), (0.3, 1.8), (0.2, 1.6)))
            if t != [0.0, 1.0, 1.0]:
                room["rug"]["hsv_tint"] = t
    if lvl is not None:
        stage_rug(R, lvl, room)

    from . import view
    cam = view.EyeCam(R.sh)
    spots = sorted(perimeter_spots(R, 0.42), key=lambda p: -math.hypot(p[0] - cam.o[0], p[1] - cam.o[1]))
    R.eye_log = view.clear_eye(R, list(R.plant_spots) + spots)
    for i, (x, y, w, d) in enumerate(R.extra_rugs):
        col = P.textile(i + 1)
        p = core.Parts()
        p.mat("r", **R.M.fabric(B.hexmix(col, "#ffffff", 0.15), "felt", 0.6))
        p.mat("b", **R.M.fabric(B.hexmix(col, "#202020", 0.35), "felt", 0.6))
        p.box([0, 0, 0.006], [w, d, 0.012], "b")
        p.box([0, 0, 0.0125], [w - 0.16, d - 0.16, 0.003], "r")
        R.put(R.proc(p, "zone_rug", "rug", x, y, 0.0, layer="floor"))


def quad_occupancy(R, x0, x1, y0, y1, step=0.2):
    door = next(k for k in R.ko if "door" in k["id"])
    objs = [o for o in R.objs if o.get("layer") not in ("floor", "ceiling", "skin") and o.get("z", 0.0) < 0.6]
    n = hit = 0
    y = y0 + step / 2
    while y < y1:
        x = x0 + step / 2
        while x < x1:
            if not (abs(x - door["x"]) <= door["size"][0] / 2 + 0.3 and y <= door["size"][1] + 0.3):
                n += 1
                for o in objs:
                    c, s_ = math.cos(o["yaw"]), math.sin(o["yaw"])
                    u, v = c * (x - o["x"]) + s_ * (y - o["y"]), -s_ * (x - o["x"]) + c * (y - o["y"])
                    if abs(u) <= o["size"][0] / 2 and abs(v) <= o["size"][1] / 2:
                        hit += 1
                        break
            x += step
        y += step
    return hit / max(1, n)


def front_fill(R, target=0.15):
    for fn in getattr(R, "front_fill", []):
        if quad_occupancy(R, R.W / 2, R.W, 0.0, R.D / 2) >= target:
            break
        fn(R)


def fill_plant(x, y, h=(1.0, 1.9)):
    def f(R):
        a = R.pick("plant", None, w=(0.3, 0.9), h=h)
        put_asset(R, "plant", "plant", x, y, 0.0, a=a, fit=(0.8, 0.8, h[1]))
    return f


def fill_wall(t, wall, s, base=None, top=True, **kw):
    def f(R):
        o = wall_asset(R, t, base or t, wall, s, top=top, **kw)
        if o is not None and top and o["size"][2] < 1.2:
            R.tops[-1]["hmax"] = 0.5
    return f


def fill_chair(x, y, lamp=None, table=None):
    def f(R):
        yaw = B.yaw_to(x, y, R.W / 2, R.D / 2)
        if put_asset(R, "armchair", "accent_chair", x, y, yaw, w=(0.6, 0.95), d=(0.6, 0.95), h=(0.6, 1.1),
                     role="textile2") is not None:
            if table:
                o = put_asset(R, "side_table", "side_table", table[0], table[1], 0.0, w=(0.3, 0.55), d=(0.3, 0.55),
                              h=(0.4, 0.65), top=True)
                if o is not None:
                    R.lamp_tops.append(R.tops[-1])
            if lamp:
                R.lamp_spots.insert(0, lamp)
    return f


OPS[("bedroom", "furniture_layout")] = {
    "Symmetrical Center": "bed centred on the back wall; one nightstand asset used twice, mirrored; bench at the foot; "
                          "storage on the left wall flanking the window",
    "Asymmetrical Corner": "bed in the back-right corner against two walls; one nightstand on the left only; "
                           "reading armchair angled near the window; storage on the back wall's left part",
    "Raised Platform": "procedural wooden platform (bed width + 1.5 m, 0.24 m high, front step); bed and "
                       "nightstands stand on it",
    "Window-Facing": "bed headboard on the right wall, bed centred on the window axis and facing the window on "
                     "the left wall; storage along the back wall"}
OPS[("bedroom", "storage_solution")] = {
    "Built-in Wardrobes": "procedural full-height wardrobe wall (doors 0.5 m, bar handles) in the storage zone(s)",
    "Freestanding Dresser": "dresser asset (0.8-1.6 m) in the storage zone, decor on top",
    "Open Shelving": "procedural open bookcase (1.9 m) with books, baskets and objects",
    "Under-bed Focus": "procedural storage bed with visible drawers; no other storage furniture"}
OPS[("bedroom", "bed_frame_material")] = {
    "Solid Wood": "bed asset ranked by JEV choice over 49 beds (wooden frame) + style; procedural wooden frame if under-bed storage",
    "Upholstered Fabric": "bed asset ranked by JEV choice (upholstered headboard); procedural padded headboard if under-bed",
    "Metal Frame": "bed asset ranked by JEV choice (metal frame); procedural tube frame if under-bed"}


def make_bed(R):
    P = R.P
    frame = P.kind["bed"][2]["frame"]


    parts = B.bed5(R.M, P, 1.6, 2.05, frame, drawers=P.kind["storage"][2]["kind"] == "underbed")
    lo, hi = parts.bbox()
    dims = (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
    return (lambda x, y, yaw, z=0.0, **kw: R.proc(parts, "bed", "bed", x, y, yaw, z, **kw)), dims


def storage_unit(R, kind, wall, s0, s1, idx=0):
    P, M = R.P, R.M
    L = s1 - s0
    if L < 0.5:
        return None
    if kind == "builtin":
        front = M.paint(B.hexmix(P.wall_hex, "#ffffff", 0.5), 0.45) if P.wood == "light" else M.wood()
        p = B.wardrobe(M, L - 0.02, R.H - 0.04, front)
        return R.put(R.proc_wall(p, "wardrobe", "wardrobe", wall, (s0 + s1) / 2))
    if kind == "dresser" and idx == 0:
        a = R.pick("dresser", None, w=(0.7, min(1.7, L - 0.05)), h=(0.6, 1.3), d=(0.35, 0.65))
        o = wall_asset(R, "dresser", "dresser", wall, (s0 + s1) / 2, a=a, top=True)
        if o is not None:
            R.art_spans.insert(0, (wall, (s0 + s1) / 2 - o["size"][0] / 2, (s0 + s1) / 2 + o["size"][0] / 2,
                                   o["size"][2]))
        return o
    if kind == "open_shelves" and idx == 0:
        w = min(1.3, L - 0.05)
        p = B.bookcase(M, w, 1.85, 0.36, 5, P.acc, P.seed, deco=0.45, fill=0.8)
        o = R.put(R.proc_wall(p, "shelves", "bookshelf", wall, (s0 + s1) / 2))
        if o:
            R.tops.append({"id": o["id"], "x": o["x"], "y": o["y"], "yaw": o["yaw"], "w": w - 0.1, "d": 0.3, "z": 1.85,
                           "hmax": 0.5})
        return o
    return None


def bedroom(R):
    hints(R)
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    R.default_window = "curtain"
    window_treatment(R)
    lay = P.v["furniture_layout"]
    sto = P.kind["storage"][2]["kind"]
    mkbed, (bw, bl, bh) = make_bed(R)
    na, (nw, nd, nh), nsc = asset_dims(R, "nightstand", None, w=(0.35, 0.65), d=(0.3, 0.6), h=(0.4, 0.75))
    plat = None
    zones = []
    if lay in ("Symmetrical Center", "Raised Platform"):
        cx = W / 2
        zb = 0.0
        if lay == "Raised Platform":
            pw, pd = bw + 1.6, bl + 0.4
            plat = R.put(R.proc_wall(B.platform(M, pw, pd, 0.24), "platform", "platform", 2, W - cx, gap=0.005))
            zb = 0.24
        bed = R.put(mkbed(cx, D - bl / 2 - 0.03, 0.0, zb, **({"on": plat["id"]} if plat else {})))
        for sgn in (-1, 1):
            x = cx + sgn * (bw / 2 + 0.06 + nw / 2)
            o = R.aobj(na, "nightstand", x, D - nd / 2 - 0.03, 0.0, zb, nsc, None, **({"on": plat["id"]} if plat else {}))
            if R.put(o, top=R.top_of(o)):
                R.lamp_tops.append(R.tops[-1])
        R.reading_spots = [(2, W - (cx + sgn * (bw / 2 + 0.06 + nw / 2)), 1.25) for sgn in (-1, 1)]
        if lay == "Symmetrical Center" and bed:
            put_asset(R, "bench", "bench", cx, D - bl - 0.32, 0.0, w=(0.8, 1.7), h=(0.35, 0.6), fit=(bw * 0.85, 0.5, 0.55),
                      role="textile2")
        R.art_spans.append((2, W - cx - bw / 2, W - cx + bw / 2, (bh if lay == "Symmetrical Center" else bh + 0.24)))
        zones = [(3, D - 1.12, D - 0.05), (3, 0.05, 1.1)]
        R.focus = [(cx, D - bl / 2)]
        R.rug = (cx, D - bl * 0.62, bw + 1.3, bl * 0.85)
        R.lamp_spots = [(0.45, 0.5)]
        R.plant_spots = [(cx + bw / 2 + nw + 0.35, D - 0.35)]
        R.desk_zone = [(1, 1.15, 2.4)]
    elif lay == "Asymmetrical Corner":
        bx, by = W - bw / 2 - 0.03, D - bl / 2 - 0.03
        bed = R.put(mkbed(bx, by, 0.0))
        x = W - bw - 0.08 - nw / 2
        o = R.aobj(na, "nightstand", x, D - nd / 2 - 0.03, 0.0, 0.0, nsc, None)
        if R.put(o, top=R.top_of(o)):
            R.lamp_tops.append(R.tops[-1])
        R.reading_spots = [(2, W - x, 1.25)]
        ax, ay = 0.95, 0.95
        put_asset(R, "armchair", "armchair", ax, ay, B.yaw_to(ax, ay, W * 0.55, D * 0.6), w=(0.6, 1.0), h=(0.6, 1.1),
                  role="textile2")
        R.lamp_spots = [(0.38, 0.4)]
        zones = [(2, W - (W - bw - nw - 0.2), W - 0.05)]
        R.art_spans.append((2, W - bx - bw / 2 - 0.2, W - bx + bw * 0.1, bh))
        R.focus = [(bx, by)]
        R.rug = (bx - 0.35, by - 0.3, bw + 1.0, bl * 0.9)
        R.plant_spots = [(0.4, D - 0.4)]
        R.desk_zone = [(3, D - 1.12, D - 0.05)]
    else:
        cy = 2.6
        bed = R.put(mkbed(W - bl / 2 - 0.03, cy, -PI / 2))
        for sgn in (-1, 1):
            y = cy + sgn * (bw / 2 + 0.06 + nw / 2)
            o = R.aobj(na, "nightstand", W - nd / 2 - 0.03, y, -PI / 2, 0.0, nsc, None)
            if R.put(o, top=R.top_of(o)):
                R.lamp_tops.append(R.tops[-1])
        R.reading_spots = [(1, cy + sgn * (bw / 2 + 0.06 + nw / 2), 1.25) for sgn in (-1, 1)]
        put_asset(R, "bench", "bench", W - bl - 0.33, cy, -PI / 2, w=(0.8, 1.7), h=(0.35, 0.6), fit=(bw * 0.85, 0.5, 0.55),
                  role="textile2")
        zones = [(2, W - 2.9, W - 0.05)]
        R.focus = [(W - bl / 2, cy)]
        R.rug = (W - bl * 0.65, cy, bl * 0.95, bw + 1.2)
        R.lamp_spots = [(0.45, D - 0.45)]
        R.plant_spots = [(0.4, 0.45)]
        R.desk_zone = [(3, D - 1.12, D - 0.05)]
    for i, (wall, s0, s1) in enumerate(zones):
        o = storage_unit(R, sto, wall, s0, s1, i)
        if o is None and i == 0 and sto in ("dresser", "open_shelves"):
            continue
        if sto == "builtin" or (o is None and i > 0):
            continue
    if sto != "dresser":
        for (wall, s0, s1) in zones[:1]:
            R.art_spans.append((wall, s0 + 0.1, s1 - 0.1, 1.95 if sto in ("builtin", "open_shelves") else 0.9))
    if "desk_lamp" in P.fx_kinds:
        for (wall, s0, s1) in getattr(R, "desk_zone", []):
            a = R.pick("desk", None, w=(0.9, min(1.4, s1 - s0)), d=(0.45, 0.75), h=(0.7, 0.8))
            o = wall_asset(R, "desk", "desk", wall, (s0 + s1) / 2, a=a, top=True)
            if o is not None:
                R.desk_tops.append(R.tops[-1])
                x, y, yaw = R.wall_xy(wall, (s0 + s1) / 2, o["size"][1] + 0.55, 0.02)
                put_asset(R, "office_chair", "desk_chair", x, y, yaw + PI, w=(0.4, 0.75), h=(0.75, 1.15))
                break
    if P.decor.get("rug") or P.flags.get("rug"):
        P.rug = P.rug or "acg:Carpet016.rrect.border-Fabric040"
    R.front_fill = [fill_chair(W - 0.7, 1.75, lamp=(W - 0.32, 1.12), table=(W - 0.33, 2.45)),
                    fill_plant(W - 0.38, 1.2), fill_plant(2.6, 0.4, (0.6, 1.2))]


OPS[("living_room", "layout_type")] = {
    "Open Conversation": "coffee table at the room centre; seating on 2-4 sides, every piece facing the table, none against a wall",
    "TV-Centric Focal": "TV stand + TV on the back wall; every seat faces the TV",
    "Symmetrical Formal": "sofa centred on the back wall, two matching chairs facing each other, mirrored side tables, lamps and plants",
    "Asymmetrical Cozy": "seating tucked into the back-left corner (sofa on the back wall, chair angled), the rest of the floor open",
    "Modular Lounge": "low procedural modular seating as an island in the middle of the room, at least 0.8 m from every wall",
    "Multi-Functional Hybrid": "lounge group on the left half plus a dining table with four chairs on the right half"}
OPS[("living_room", "seating_config")] = {
    "Large U-Sectional": "procedural U-shaped sectional (3.0 x 2.4 m) in the palette fabric",
    "Sofa & Accent Chairs": "sofa asset (JEV) + two armchair assets tinted to a contrasting accent",
    "Classic 3-Piece Set": "sofa + loveseat + armchair, all tinted to the same accent",
    "Low Floor Cushions": "five procedural floor cushions and two pouf assets around a low table",
    "Paired Loveseats": "two copies of one loveseat asset facing each other",
    "Bench & Ottoman Cluster": "two bench assets and two ottoman assets around the table"}
OPS[("living_room", "window_treatment")] = {
    "Sheer Curtains": "procedural translucent white pleated curtains (transmission 0.55)",
    "Industrial Blinds": "procedural horizontal metal slat blinds inside the window",
    "Bamboo Roman Shades": "procedural woven (ambientCG Wicker) shade folded in the upper 45% of the window",
    "Layered Linen Panels": "sheer full-width layer + beige linen curtain pair (JEV fabric)",
    "Heavy Velvet Drapes": "floor-length curtain pair in a dark fabric (JEV) tinted to a deep accent",
    "Wooden Shutters": "procedural louvred shutter panels over the window"}


def seat(R, kind, x, y, yaw, role="textile"):
    P, M = R.P, R.M
    if kind == "sofa":
        return put_asset(R, "sofa", "sofa", x, y, yaw, slot="sofa", w=(1.8, 2.6), d=(0.75, 1.15), h=(0.6, 1.05), role=role)
    if kind == "loveseat":
        a = getattr(R, "_loveseat", None) or R.pick("sofa", "sofa", w=(1.2, 1.85), d=(0.7, 1.05), h=(0.6, 1.05))
        R._loveseat = a
        return put_asset(R, "sofa", "loveseat", x, y, yaw, a=a, role=role)
    if kind == "chair":
        a = getattr(R, "_chair", None) or R.pick("armchair", "chair", w=(0.6, 1.0), d=(0.6, 1.0), h=(0.6, 1.1))
        R._chair = a
        return put_asset(R, "armchair", "armchair", x, y, yaw, a=a, role=role)
    if kind == "bench":
        a = getattr(R, "_bench", None) or R.pick("bench", "bench", w=(1.0, 1.9), h=(0.35, 0.6))
        R._bench = a
        return put_asset(R, "bench", "bench", x, y, yaw, a=a, role=role)
    if kind == "pouf":


        i = R.count.get("pouf", 0)
        shape = "round" if (P.flags.get("boho") or max(P.styles, key=P.styles.get) in ("bohemian", "japandi",
                                                                                         "scandinavian")) else "square"
        col = P.textile(1 + i % 2) if role == "textile" else P.textile(1)
        p = B.pouf6(M, col, None, shape)
        return R.put(R.proc(p, "pouf", "ottoman", x, y, yaw))
    if kind == "cushion":

        i = R.count.get("floor_cushion", 0)
        p = B.floor_cushion6(M, P.textile(i % 3), None, stack=2 if i == 0 else 1)
        return R.put(R.proc(p, "floor_cushion", "cushion", x, y, yaw))
    if kind in ("U", "L", "modular"):
        p = B.sofa_proc(M, P, "U" if kind == "U" else "L", 3.0 if kind == "U" else 2.6, 2.4 if kind == "U" else 2.0)
        return R.put(R.proc(p, "sectional", "sofa", x, y, yaw))
    return None


def living_room(R):
    hints(R)
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    R.default_window = "curtain"
    window_treatment(R)
    lay = P.v["layout_type"]
    cfg = P.kind["seating"][2]["kind"]
    glass = P.flags.get("glass")
    stone = P.flags.get("stone")
    ex = (lambda a: 2.0 if a.get("jev_material") == "glass" else 0.0) if glass else \
        (lambda a: 2.0 if a.get("jev_material") == "stone" else 0.0) if stone else None
    low = cfg == "floor_cushions"

    if lay == "Open Conversation":
        fx, fy = 2.9, 2.55
        slots = {"N": (0, 1.2, 0.0), "S": (0, -1.2, PI), "W": (-1.35, 0, PI / 2), "E": (1.35, 0, -PI / 2)}
    elif lay == "TV-Centric Focal":
        fx, fy = 2.4, 2.9
        tv = wall_asset(R, "tv_stand", "tv_stand", 2, W - 2.4, w=(1.2, 2.0), d=(0.3, 0.6), h=(0.35, 0.65), top=True)
        if tv is not None:
            R.tops.pop()
            a = R.pick("tv", None, w=(1.0, 1.6), d=(0.03, 0.35), h=(0.55, 1.0))
            if a is not None:
                o = R.aobj(a, "tv", tv["x"], tv["y"] + 0.05, 0.0, tv["z"] + tv["size"][2], 1.0, None, on=tv["id"],
                           placement="on_top")
                R.put(o)
        slots = {"S": (0, -1.05, PI), "W": (-1.45, -0.6, B.yaw_to(0, 0, 1.45, 1.9) + PI),
                 "E": (1.45, -0.6, B.yaw_to(0, 0, -1.45, 1.9) + PI)}
    elif lay == "Symmetrical Formal":
        fx, fy = 2.6, 3.05
        slots = {"N": (0, D - 0.5 - fy, 0.0), "W": (-1.3, -0.2, PI / 2), "E": (1.3, -0.2, -PI / 2)}
    elif lay == "Asymmetrical Cozy":
        fx, fy = 1.55, 3.45
        slots = {"N": (0.0, D - 0.5 - fy, 0.0), "W": (-0.75, -1.15, PI * 0.75), "E": (1.35, -0.25, -PI / 2)}
    elif lay == "Modular Lounge":
        fx, fy = 3.0, 2.55
        slots = {"N": (0, 0.95, 0.0), "S": (0, -0.95, PI), "W": (-1.1, 0, PI / 2), "E": (1.1, 0, -PI / 2)}
    else:
        fx, fy = 1.7, 3.2
        slots = {"N": (0, D - 0.5 - fy, 0.0), "W": (-1.05, -0.95, PI * 0.8), "E": (1.25, -0.6, -PI / 2)}
    if cfg == "u_sectional":
        yaw = PI if lay == "TV-Centric Focal" else 0.0
        dy = -0.2 if lay == "TV-Centric Focal" else (D - 1.25 - fy if lay in ("Symmetrical Formal", "Asymmetrical Cozy",
                                                                            "Multi-Functional Hybrid") else 0.15)
        R._u = (fx, fy + dy, yaw)
        seat(R, "L" if lay == "Multi-Functional Hybrid" else "U", fx + (0.25 if lay == "Multi-Functional Hybrid" else 0),
             fy + dy, yaw)
    else:
        plan = {"sofa_chairs": {"N": "sofa", "S": "sofa", "W": "chair", "E": "chair"},
                "three_piece": {"N": "sofa", "S": "sofa", "W": "loveseat", "E": "chair"},
                "floor_cushions": {"N": "cushion", "S": "cushion", "W": "cushion", "E": "cushion"},
                "loveseats": {"N": "loveseat", "S": "loveseat", "W": "loveseat", "E": "loveseat"},
                "bench_ottoman": {"N": "bench", "S": "bench", "W": "pouf", "E": "pouf"}}[cfg]
        main = "S" if lay == "TV-Centric Focal" else "N"
        order = [main] + [k for k in ("W", "E", "S", "N") if k in slots and k != main]
        if cfg == "loveseats":
            order = [main, "S" if main == "N" else "N"] if lay not in ("TV-Centric Focal",) else [main, "W"]
        if cfg == "sofa_chairs":
            order = [main, "W", "E"]
        if lay == "Modular Lounge" and cfg in ("sofa_chairs", "three_piece"):
            seat(R, "modular", fx, fy + 0.25, 0.0)
            order = ["S"]
        for k in order:
            if k not in slots:
                continue
            dx, dy, yaw = slots[k]
            kind = plan[k] if k in plan else plan["N"]
            if k == "S" and cfg == "sofa_chairs" and main != "S":
                continue
            role = "textile2" if (cfg == "sofa_chairs" and kind == "chair") else "textile"
            seat(R, kind, fx + dx, fy + dy, yaw, role)
        if cfg == "floor_cushions":
            for (dx, dy) in ((-1.0, 0.85), (1.0, 0.85)):
                seat(R, "pouf", fx + dx, fy + dy, 0.0)

    if lay == "TV-Centric Focal":
        tx, ty = fx, fy - 0.25
    elif lay in ("Symmetrical Formal", "Asymmetrical Cozy", "Multi-Functional Hybrid"):
        tx, ty = fx, fy + 0.15 if cfg != "u_sectional" else fy
    else:
        tx, ty = fx, fy
    cw = (0.7, 1.4)
    if cfg == "u_sectional":
        ux, uy, uyaw = R._u
        tx, ty = ux + B.rot(0, -0.5, uyaw)[0], uy + B.rot(0, -0.5, uyaw)[1]
        cw = (0.5, 1.0)
        if lay == "Multi-Functional Hybrid":
            tx, ty = ux + 0.45, uy - 0.35
    sect = next((o["id"] for o in R.objs if o["id"].startswith("sectional")), None)
    ct = put_asset(R, "coffee_table", "coffee_table", tx, ty, 0.0, w=cw, d=(0.4, 1.0), **({"nest": [sect]} if sect else {}),
                   h=(0.2, 0.38) if low else (0.3, 0.5), top=True, extra=ex)
    if ct is None:
        ct = put_asset(R, "coffee_table", "coffee_table", tx, ty, 0.0, w=(0.5, 1.0), d=(0.4, 0.8), h=(0.2, 0.5), top=True)

    sofa = next((o for o in R.objs if o["id"].startswith(("sofa", "sectional", "loveseat", "bench"))), None)
    if sofa is not None and lay != "Modular Lounge":
        sa = R.pick("side_table", None, w=(0.35, 0.6), d=(0.3, 0.6), h=(0.4, 0.7), extra=ex)
        for sgn in (-1, 1):
            dx = sofa["size"][0] / 2 + 0.33
            x, y = sofa["x"] + B.rot(sgn * dx, 0, sofa["yaw"])[0], sofa["y"] + B.rot(sgn * dx, 0, sofa["yaw"])[1]
            o = put_asset(R, "side_table", "side_table", x, y, sofa["yaw"], a=sa, top=True)
            if o is not None:
                R.lamp_tops.append(R.tops[-1])
            if lay == "Asymmetrical Cozy":
                break
    if lay == "Multi-Functional Hybrid":
        tx2, ty2 = 4.55, 2.55
        tb = put_asset(R, "dining_table", "dining_table", tx2, ty2, PI / 2, w=(1.2, 1.7), d=(0.75, 1.0), h=(0.7, 0.8),
                       top=True)
        if tb is not None:
            ca = R.pick("chair", None, w=(0.4, 0.6), d=(0.4, 0.65), h=(0.75, 1.05))
            if ca is not None:
                ox = tb["size"][1] / 2 + ca["size_d_m"] / 2 + 0.04
                oy = min(0.38, tb["size"][0] / 4 + 0.05)
                for (dx, dy) in ((-ox, -oy), (-ox, oy), (ox, -oy), (ox, oy)):
                    put_asset(R, "chair", "dining_chair", tx2 + dx, ty2 + dy, PI / 2 if dx < 0 else -PI / 2, a=ca)
            R.pendant_line = [(tx2, ty2)]

    if True:
        p = B.bookcase(M, 1.0, 1.95, 0.36, 5, P.acc, P.seed, deco=0.5, fill=0.82)
        o = R.first([R.proc_wall(p, "bookcase", "bookshelf", 3, s) for s in (0.75, D - 0.75)] +
                    [R.proc_wall(p, "bookcase", "bookshelf", 2, s) for s in (W - 0.65, 2.9)])
        if o:
            R.tops.append({"id": o["id"], "x": o["x"], "y": o["y"], "yaw": o["yaw"], "w": 0.9, "d": 0.3, "z": 1.95,
                           "hmax": 0.55})
    if True:
        cons = R.pick("sideboard", None, w=(1.0, 1.8), h=(0.6, 0.95)) or R.pick("cabinet", None, w=(1.0, 1.8), h=(0.6, 0.95))
        if cons is not None:
            o = R.first([R.aobj(cons, "console", *R.wall_xy(2, s, cons["size_d_m"], 0.02))
                         for s in (W - 1.1, 3.2) if lay != "TV-Centric Focal"] +
                        [R.aobj(cons, "console", *R.wall_xy(3, s, cons["size_d_m"], 0.02)) for s in (D - 0.9,)])
            if o is not None:
                R.tops.append(dict(R.top_of(o), id=o["id"]))
    R.focus = [(tx, ty)]
    R.rug = (tx, ty, 2.6 if cfg != "u_sectional" else 3.2, 1.9 if cfg != "u_sectional" else 2.6)
    R.lamp_spots = [(0.35, D - 0.35), (W - 0.35, D - 0.35), (0.35, 0.4)]
    R.plant_spots = [(W - 0.4, D - 0.4), (0.4, 0.45), (0.4, D - 0.4), (W * 0.5, D - 0.35)]
    R.art_spans = [(2, W - fx - 1.2, W - fx + 1.2, 0.95), (3, 0.3, 1.35, 0.95), (3, 3.55, D - 0.3, 0.95)]
    R.default_window = "curtain"


    R.front_fill = [fill_wall("sideboard", 1, 1.95, w=(1.0, 1.6), d=(0.3, 0.6), h=(0.6, 1.0)), fill_plant(4.25, 0.45),
                    fill_plant(W - 0.42, 3.05), fill_wall("cabinet", 1, 3.3, w=(0.6, 1.0), d=(0.3, 0.6), h=(0.6, 1.4))]


BUILDERS = {"bedroom": bedroom, "living_room": living_room}


def _set_defaults():
    import types
    for k in ("default_window",):
        setattr(B.Room, k, "curtain")


_set_defaults()

from . import rooms6
