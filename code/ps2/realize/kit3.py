from __future__ import annotations

from . import build as B, core

FINISH = {
    "frame": {"wood_tapered": "tapered wooden legs", "wood_splayed": "angled, splayed wooden legs",
              "wood_turned": "turned, carved wooden legs and bun feet", "metal": "slim metal legs",
              "rattan": "rattan poles with woven cane sides"},
    "arms": {"square": "straight square arms", "rolled": "rolled, curved arms", "sloped": "thin sloped arms",
             "wood_frame": "exposed wooden frame arms", "none": "no arms"},
    "back": {"tight": "smooth fixed back", "loose": "separate plump back cushions", "tufted": "buttoned, tufted back",
             "channel": "vertical channel stitching"},
    "back_height": {"low": "low lounge back", "medium": "standard back", "high": "tall upright back"},
    "base": {"legs": "raised on visible legs", "block_feet": "low block feet", "skirt": "fabric skirt to the floor",
             "plinth": "solid base to the floor"},
    "fronts": {"flat": "plain flat fronts", "shaker": "framed panel fronts", "fluted": "vertical ribbed fronts",
               "cane": "woven cane panels", "glass": "glass doors"},
    "handles": {"none": "no handles, push to open", "bar": "long metal bar handles", "knob": "small round knobs",
                "cutout": "finger cut-outs", "cup": "cup pulls"},
    "support": {"legs": "raised on legs", "splayed": "angled tapered legs", "plinth": "solid base to the floor",
                "bracket_feet": "short shaped feet"},
    "layout": {"doors": "doors only", "drawers": "drawers only", "mixed": "doors and drawers",
               "open": "no doors, the shelves stay visible"},
    "top": {"wood": "wooden top", "stone": "white marble top", "glass": "clear glass top", "dark_stone": "dark stone top"},
    "ornament": {"plain": "flat surfaces, no decoration", "simple": "thin edge details, tapered legs",
                 "detailed": "panel mouldings, turned legs, piping",
                 "ornate": "carved curves, tufting, decorative mouldings"},
    "edge": {"crisp": "sharp square edges", "soft": "slightly rounded edges", "rounded": "fully rounded, curvy shapes"},
}
NEUTRAL = {"frame": "wood_tapered", "arms": "square", "back": "loose", "back_height": "medium", "base": "legs",
           "fronts": "flat", "handles": "bar", "support": "legs", "layout": "doors", "top": "wood",
           "ornament": "simple", "edge": "soft",
           "wood": {"acg": "acg:Wood049", "rough": 0.45}, "metal": {"hex": "#090909", "metalness": 0.7, "rough": 0.38},
           "fabric": {"hex": "#bfb3a0"}, "pillow": "#d6cab2", "paint": None, "cane": "acg:Wicker013",
           "casters": False}
ORN = {"plain": 0, "simple": 1, "detailed": 2, "ornate": 3}
EDGE_R = {"crisp": 0.004, "soft": 0.015, "rounded": 0.04}


def finish(P=None, fin: dict | None = None) -> dict:
    F = dict(NEUTRAL)
    F.update({k: v for k, v in ((fin if fin is not None else getattr(P, "finish", None)) or {}).items()
              if v is not None})
    bad = [k for k in FINISH if F[k] not in FINISH[k]]
    if bad:
        raise ValueError(f"unknown finish token value(s): {[(k, F[k]) for k in bad]}")
    return F


def _F(x) -> dict:
    if isinstance(x, dict):
        return finish(None, x) if set(x) - set(NEUTRAL) == set() or "frame" in x else finish(None, {})
    if x is None or isinstance(x, str):
        return finish(None, {})
    return finish(x)


def _surf(sub: dict, tile: float, rough: float) -> dict:
    sub = sub or {}
    col = sub.get("tint") or sub.get("hex")
    if sub.get("acg"):
        d = {"acg": sub["acg"], "tile": [tile, tile], "rough": sub.get("rough", rough)}
        if col:
            d["mul"] = B.rgb(col)
    else:
        d = {"rgb": B.rgb(col or "#808080"), "rough": sub.get("rough", rough)}
    if sub.get("metalness") is not None:
        d["metal"] = float(sub["metalness"])
    return d


def mats(F, M) -> dict:
    F = _F(F)
    paint = F.get("paint") or "#f2f0eb"
    d = dict(wood=_surf(F["wood"], 1.2, 0.5), metal=_surf(F["metal"], 1.0, 0.3), glass=M.glass(),
             paint=M.paint(paint, 0.45), gloss=M.gloss(F.get("paint") or "#f4f4f2"),
             stone={"rgb": [0.92, 0.91, 0.89], "rough": 0.2}, dark_stone={"rgb": [0.12, 0.12, 0.13], "rough": 0.25},
             cane={"acg": F.get("cane") or "acg:Wicker013", "tile": [0.3, 0.3], "rough": 0.7},
             gap={"rgb": [0.03, 0.03, 0.03], "rough": 0.9})
    d["frame"] = d["metal"] if F["frame"] == "metal" else d["wood"]
    d["front"] = d["paint"] if F.get("paint") else d["wood"]
    d["top"] = {"wood": d["wood"], "stone": d["stone"], "glass": d["glass"], "dark_stone": d["dark_stone"]}[F["top"]]
    return d


def _legs(p, F, w, d, h, inset=0.07, m="l", r=0.016, splay=0.12):
    F = _F(F)
    for x in (-w / 2 + inset, w / 2 - inset):
        for y in (-d / 2 + inset, d / 2 - inset):
            fr = F["frame"]
            if fr == "wood_splayed":
                o = splay * h
                splay_leg(p, x, y, h, r * 1.35, r * 0.7, o if x > 0 else -o, o if y > 0 else -o, m)
            elif fr == "wood_tapered":
                p.cyl([x, y, h / 2], r * 0.75, h, m, r2=r * 1.35, n=16, sm=True)
            elif fr == "wood_turned":
                p.cyl([x, y, h * 0.12], r * 1.5, h * 0.24, m, n=16, sm=True)
                p.sph([x, y, h * 0.36], r * 2.0, m, sm=True)
                p.cyl([x, y, h * 0.66], r * 1.1, h * 0.52, m, r2=r * 1.6, n=16, sm=True)
            elif fr == "metal":
                if F["edge"] == "crisp":
                    p.box([x, y, h / 2], [0.04, 0.04, h], m)
                else:
                    p.cyl([x, y, h / 2], 0.012, h, m, n=12)
            else:
                p.cyl([x, y, h / 2], r, h, m, n=12)


def _top(p, F, w, d, z, t, m="t", round_=False):
    if round_:
        p.cyl([0, 0, z], min(w, d) / 2, t, m, n=36, sm=True)
    elif F["edge"] == "crisp":
        p.box([0, 0, z], [w, d, t], m)
    else:
        p.rbox([0, 0, z], [w, d, t], m, r=min(EDGE_R[F["edge"]] * 2, d * 0.32), seg=5)


def _casters(p, w, d, inset):
    for q in p.parts:
        q["c"][2] = round(q["c"][2] + 0.07, 4)
    p.mat("r", **{"rgb": [0.05, 0.05, 0.05], "rough": 0.7})
    p.mat("st", **{"rgb": [0.62, 0.62, 0.64], "metal": 1.0, "rough": 0.3})
    for sx in (-w / 2 + inset, w / 2 - inset):
        for sy in (-d / 2 + inset, d / 2 - inset):
            p.cyl([sx, sy, 0.035], 0.035, 0.03, "r", ax="x", n=18, sm=True)
            p.box([sx, sy, 0.062], [0.05, 0.05, 0.012], "st")


def coffee_table(P, M, w=1.1, d=0.62, h=0.42, fin=None):
    F = finish(P, fin)
    X = mats(F, M)
    p = core.Parts()
    p.mat("t", **X["top"])
    p.mat("l", **X["frame"])
    if F["frame"] == "rattan":
        r = min(w, d * 1.4) / 2
        p.mat("c", **X["cane"])
        p.cyl([0, 0, (h - 0.035) / 2], r * 0.9, h - 0.035, "c", n=36, sm=True)
        p.cyl([0, 0, h - 0.0175], r, 0.035, "t", n=36, sm=True)
        return p
    if F["top"] == "glass" and F["frame"] == "metal":
        p.mat("s", **X["gloss"])
        p.box([0, 0, h - 0.006], [w, d, 0.012], "t")
        for sx in (-w / 2 + 0.03, w / 2 - 0.03):
            p.box([sx, 0, h / 2], [0.025, d - 0.04, h - 0.012], "l")
        p.box([0, 0, 0.13], [w - 0.1, d - 0.08, 0.03], "s")
        return p
    o = ORN[F["ornament"]]
    t = 0.05 if F["frame"] == "metal" else 0.04 if o >= 2 else 0.035
    _top(p, F, w, d, h - t / 2, t)
    if o >= 2:
        p.rbox([0, 0, h - t - 0.008], [w + 0.03, d + 0.03, 0.016], "t", r=0.008)
        p.box([0, 0, h - t - 0.056], [w - 0.1, d - 0.1, 0.08], "t")
    _legs(p, F, w, d, h - t, 0.03 if F["frame"] == "metal" else 0.12 if F["frame"] == "wood_splayed" else 0.08)
    if F["frame"] == "metal":
        for sy in (-d / 2 + 0.03, d / 2 - 0.03):
            p.box([0, sy, 0.08], [w - 0.06, 0.03, 0.03], "l")
        p.box([0, 0, 0.12], [w - 0.1, d - 0.1, 0.035], "t")
    elif o == 1 and F["frame"] == "wood_splayed":
        p.box([0, 0, 0.16], [w - 0.32, d - 0.3, 0.02], "t")
    if F.get("casters"):
        _casters(p, w, d, 0.03)
    return p


def side_table(P, M, s=0.5, h=0.55, fin=None):
    F = finish(P, fin)
    X = mats(F, M)
    p = core.Parts()
    p.mat("t", **X["top"])
    p.mat("l", **X["frame"])
    if F["frame"] == "rattan":
        p.mat("c", **X["cane"])
        p.cyl([0, 0, (h - 0.03) / 2], s * 0.42, h - 0.03, "c", n=28, sm=True)
        p.cyl([0, 0, h - 0.015], s / 2, 0.03, "t", n=28, sm=True)
    elif F["base"] == "plinth" or F["support"] == "plinth":
        p.mat("s", **(X["gloss"] if F.get("paint") else X["top"]))
        p.rbox([0, 0, h / 2 + 0.03], [s * 0.9, s * 0.9, h - 0.06], "s", r=EDGE_R[F["edge"]])
        p.mat("m", **X["metal"])
        p.box([0, 0, 0.015], [s * 0.94, s * 0.94, 0.03], "m")
    elif F["frame"] == "metal":
        p.box([0, 0, h - 0.02], [s, s, 0.04], "t")
        _legs(p, F, s, s, h - 0.04, 0.025, "l")
        p.box([0, 0, 0.12], [s - 0.05, s - 0.05, 0.02], "l")
    elif ORN[F["ornament"]] >= 2:
        p.box([0, 0, h - 0.02], [s, s, 0.04], "t")
        p.box([0, 0, h - 0.1], [s - 0.06, s - 0.06, 0.1], "t")
        _legs(p, F, s, s, h - 0.04, 0.05)
    else:
        p.cyl([0, 0, h - 0.015], s / 2, 0.03, "t", n=32, sm=True)
        _legs(p, F, s * 0.8, s * 0.8, h - 0.03, 0.06)
        if F["frame"] == "wood_splayed":
            p.cyl([0, 0, 0.2], s * 0.36, 0.02, "t", n=32, sm=True)
    if F.get("casters"):
        _casters(p, s, s, 0.025)
    return p


def _doors(p, F, w, h, z0, d, n):
    fw = (w - 0.02) / n
    for i in range(n):
        x = -w / 2 + 0.01 + fw * (i + 0.5)
        fr = F["fronts"]
        p.box([x, -d / 2 - 0.006, z0 + h / 2], [fw - 0.01, 0.012, h - 0.01], "f")
        if fr == "shaker":
            p.box([x, -d / 2 - 0.016, z0 + h / 2], [fw - 0.09, 0.01, h - 0.1], "f")
        elif fr == "cane":
            p.box([x, -d / 2 - 0.013, z0 + h / 2], [fw - 0.07, 0.004, h - 0.08], "c")
        elif fr == "glass":
            p.box([x, -d / 2 - 0.013, z0 + h / 2], [fw - 0.07, 0.004, h - 0.08], "g")
        elif fr == "fluted":
            k = max(3, int((fw - 0.04) / 0.03))
            for j in range(k):
                p.cyl([x - (fw - 0.04) / 2 + (fw - 0.04) * (j + 0.5) / k, -d / 2 - 0.013, z0 + h / 2], 0.008,
                      h - 0.04, "f", n=10, sm=True)
        hd = F["handles"]
        hx = x + (fw / 2 - 0.05) * (1 if i % 2 == 0 else -1)
        if hd == "knob":
            p.sph([hx, -d / 2 - 0.024, z0 + h * 0.55], 0.013, "m", sm=True)
        elif hd == "bar":
            p.box([hx, -d / 2 - 0.022, z0 + h * 0.55], [0.012, 0.012, min(0.16, h * 0.4)], "m")
        elif hd == "cup":
            p.box([x, -d / 2 - 0.02, z0 + h * 0.85], [0.08, 0.012, 0.025], "m")


def _body_mats(p, F, X):
    p.mat("w", **X["front"] if F.get("paint") and F["frame"] != "metal" else X["wood"])
    p.mat("f", **X["front"])
    p.mat("m", **X["metal"])
    p.mat("c", **X["cane"])
    p.mat("g", **X["glass"])
    p.mat("l", **X["frame"])


def sideboard(P, M, w=1.6, d=0.45, h=0.78, fin=None):
    F = finish(P, fin)
    X = mats(F, M)
    p = core.Parts()
    _body_mats(p, F, X)
    if F["layout"] == "open" and F["frame"] == "metal":
        for sx in (-w / 2 + 0.02, w / 2 - 0.02):
            for sy in (-d / 2 + 0.02, d / 2 - 0.02):
                p.box([sx, sy, h / 2], [0.04, 0.04, h], "l")
        for z in (0.1, h * 0.52, h - 0.02):
            p.box([0, 0, z], [w, d, 0.04], "w")
        return p
    sup = F["support"]
    leg_h = {"legs": 0.16, "splayed": 0.2, "plinth": 0.08, "bracket_feet": 0.1}[sup]
    body_h = h - leg_h
    p.box([0, 0, leg_h + body_h / 2], [w, d, body_h], "w")
    if sup == "plinth":
        p.box([0, 0, leg_h / 2], [w - 0.06, d - 0.06, leg_h], "l" if F["frame"] == "metal" else "w")
    elif sup == "bracket_feet":
        p.box([0, 0, leg_h - 0.05], [w - 0.04, d - 0.04, 0.1], "w")
    else:
        G = dict(F, frame="wood_splayed" if sup == "splayed" else F["frame"])
        _legs(p, G, w, d, leg_h, 0.06)
    if ORN[F["ornament"]] >= 2:
        p.rbox([0, 0, h + 0.012], [w + 0.04, d + 0.03, 0.024], "w", r=0.01)
    if F["layout"] != "open":
        _doors(p, F, w, body_h - 0.03, leg_h + 0.015, d, 4 if w >= 1.5 and F["fronts"] == "flat" else 3)
    return p


def tall_storage(P, M, w=1.0, h=1.95, d=0.4, books=None, acc=None, seed=0, fin=None):
    F = finish(P, fin)
    X = mats(F, M)
    carcass = X["metal"] if F["frame"] == "metal" and F["layout"] == "open" else X["front"]
    if books or F["layout"] == "open":
        back = {"cane": X["cane"]}.get(F["fronts"], X["paint"] if F.get("paint") else None)
        return B.bookcase(M, w, h, d, 5, acc or ["#7a4a2c", "#2e4a6e", "#c99a3f"], seed, carcass=carcass,
                          books=bool(books), back=back, fill=0.92 if books == "full" else 0.55,
                          deco=0.35 if books == "full" else None)
    p = core.Parts()
    _body_mats(p, F, X)
    base = 0.1 if F["support"] in ("legs", "splayed") else 0.0
    p.box([0, 0, base + (h - base) / 2], [w, d, h - base], "w")
    if base:
        _legs(p, dict(F, frame="wood_splayed" if F["support"] == "splayed" else F["frame"]), w, d, base, 0.05)
    if ORN[F["ornament"]] >= 2:
        p.rbox([0, 0, h + 0.03], [w + 0.08, d + 0.05, 0.06], "w", r=0.015)
    _doors(p, F, w, h - base - 0.04, base + 0.02, d, 2)
    return p


def dining_table(P, M, w=1.4, d=0.85, h=0.75, fin=None):
    F = finish(P, fin)
    X = mats(F, M)
    if F["top"] == "glass" and F["frame"] == "metal":
        return B.table_proc(M, w, d, h, top=X["glass"], legs=X["metal"])
    p = core.Parts()
    p.mat("t", **X["top"])
    p.mat("l", **X["frame"])
    if F["frame"] == "rattan":
        p.mat("c", **X["cane"])
        p.cyl([0, 0, h - 0.02], d * 0.62, 0.04, "t", n=36, sm=True)
        p.cyl([0, 0, (h - 0.04) / 2], 0.2, h - 0.04, "c", r2=0.14, n=28, sm=True)
        return p
    _top(p, F, w, d, h - 0.02, 0.04)
    _legs(p, F, w, d, h - 0.04, 0.06, "l", r=0.022)
    return p


def shift(p, dx=0.0, dy=0.0, dz=0.0):
    for q in p.parts:
        q["c"] = [round(q["c"][0] + dx, 4), round(q["c"][1] + dy, 4), round(q["c"][2] + dz, 4)]
    return p


def rot90(p, n=1):
    for _ in range(n % 4):
        for q in p.parts:
            x, y, z = q["c"]
            q["c"] = [round(-y, 4), round(x, 4), z]
            if q["p"] in ("box", "rbox"):
                q["s"] = [q["s"][1], q["s"][0], q["s"][2]]
            elif q["p"] == "cyl" and q["ax"] in ("x", "y"):
                q["ax"] = "y" if q["ax"] == "x" else "x"
            elif q["p"] == "sph":
                q["sc"] = [q["sc"][1], q["sc"][0], q["sc"][2]]
    return p


def merge(dst, src):
    dst.parts.extend(src.parts)
    dst.mats.update(src.mats)
    return dst


def splay_leg(p, x, y, h, r_top, r_bot, ox, oy, m, n=10):
    sh = h / n
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        f = (t0 + t1) / 2
        ra, rb = r_top + (r_bot - r_top) * t0, r_top + (r_bot - r_top) * t1
        p.cyl([x + ox * f, y + oy * f, h - sh * (i + 0.5)], rb, sh + 0.003, m, r2=ra, n=14, sm=True)


def _shade(h, f):
    r, g, b = B.rgb(h)
    return [round(r * f, 4), round(g * f, 4), round(b * f, 4)]


def seat_mats(p, F, M) -> dict:
    F = _F(F)
    X = mats(F, M)
    fab = F["fabric"] or {}
    col = fab.get("tint") or fab.get("hex") or "#bfb3a0"
    if fab.get("acg"):
        p.mat("u", **{"acg": fab["acg"], "tile": [0.5, 0.5], "mul": B.rgb(col), "rough": 0.6})
        p.mat("q", **{"acg": fab["acg"], "tile": [0.4, 0.4], "mul": B.rgb(F.get("pillow") or col), "rough": 0.6})
    else:
        p.mat("u", **M.fabric(col, None, 0.5))
        p.mat("q", **M.fabric(F.get("pillow") or col, None, 0.4))
    p.mat("bt", **{"rgb": _shade(col, 0.55), "rough": 0.6})
    p.mat("w", **X["wood"])
    p.mat("lw", **X["wood"])
    p.mat("k", **X["metal"])
    p.mat("m", **X["metal"])
    p.mat("s", **X["gloss"])
    p.mat("h", **X["metal"])
    p.mat("c", **X["cane"])
    return X


SEAT_DIMS = {"sofa": (2.1, 0.92, 3), "loveseat": (1.5, 0.9, 2), "armchair": (0.86, 0.86, 1)}


def _cushions(p, x0, x1, y0, y1, z0, ct, n, r=0.035, m="u"):
    seg = (x1 - x0) / n
    for i in range(n):
        p.rbox([x0 + seg * (i + 0.5), (y0 + y1) / 2, z0 + ct / 2], [seg - 0.012, y1 - y0, ct], m, r=r)


def _buttons(p, x0, x1, y, z0, z1, cols, rows):
    for j in range(rows):
        z = z0 + (z1 - z0) * (j + 0.5) / rows
        for i in range(cols + (j % 2)):
            x = x0 + (x1 - x0) * (i + (0.5 if j % 2 == 0 else 0.0)) / cols
            if x0 + 0.02 <= x <= x1 - 0.02:
                p.sph([x, y, z], 0.016, "bt", sc=(1, 0.6, 1), sm=True)


def _run_dims(F, wing=False):
    sh = {"plinth": 0.42, "block_feet": 0.46, "skirt": 0.46}.get(F["base"], 0.44)
    bh = 1.06 if wing else {"low": 0.72, "medium": 0.8, "high": 0.86}[F["back_height"]]
    arm = F["arms"]
    ah = {"rolled": 0.8 if not wing else 0.66, "sloped": 0.6}.get(arm, 0.63)
    aw = {"square": 0.07, "rolled": 0.17, "sloped": 0.09, "wood_frame": 0.11 if F["frame"] == "rattan" else 0.07,
          "none": 0.0}[arm]
    tight = F["back"] == "tight"
    fb = 0.07 if F["frame"] == "rattan" else 0.2 if tight and ORN[F["ornament"]] >= 2 else 0.06 if tight else 0.05
    tb = 0.0 if tight else 0.12 if F["back"] == "channel" else 0.15
    ct = 0.22 if F["base"] == "plinth" else 0.14
    return sh, bh, ah, aw, fb, tb, ct, sh - ct


def _seat_base(p, F, w, d, fz, ah, bh, al, ar, back, legs):
    base, fr = F["base"], F["frame"]
    if fr == "rattan":
        p.box([0, 0, fz / 2], [w - 0.008, d - 0.008, fz], "c")
        for x in (-w / 2 + 0.02, w / 2 - 0.02) if legs else ():
            for y in (-d / 2 + 0.02, d / 2 - 0.02):
                top = ah if (y < 0 and ((x < 0 and al) or (x > 0 and ar))) else (bh if (y > 0 and back) else fz)
                p.cyl([x, y, top / 2], 0.024, top, "lw", n=14, sm=True)
        return fz
    if base == "plinth":
        p.rbox([0, 0, 0.16], [w, d, 0.1], "s" if F.get("paint") else "w", r=EDGE_R[F["edge"]])
        for x in (-w / 2 + 0.08, w / 2 - 0.08) if legs else ():
            for y in (-d / 2 + 0.08, d / 2 - 0.08):
                p.cyl([x, y, 0.057], 0.012, 0.114, "h", n=14)
        return 0.21
    if base in ("block_feet", "skirt"):
        p.rbox([0, 0, 0.17], [w + 0.03, d + 0.02, 0.05], "w", r=0.012)
        p.rbox([0, 0, 0.135], [w + 0.005, d - 0.005, 0.03], "w", r=0.008)
        p.box([0, 0.0, (fz + 0.19) / 2], [w - 0.01, d - 0.045, fz - 0.19], "u")
        if base == "skirt":
            p.box([0, 0, 0.0775], [w + 0.01, d + 0.01, 0.155], "u")
        else:
            for x in (-w / 2 + 0.07, w / 2 - 0.07) if legs else ():
                for y in (-d / 2 + 0.07, d / 2 - 0.07):
                    p.sph([x, y, 0.055], 0.05, "w", sm=True)
                    p.cyl([x, y, 0.11], 0.032, 0.04, "w", n=18, sm=True)
        return fz
    if fr == "metal":
        t = 0.035
        for y in (-d / 2 + t / 2, d / 2 - t / 2):
            p.box([0, y, fz - t / 2 - 0.03], [w - 0.004, t, t], "k")
            p.box([0, y, 0.07], [w - 0.004, t * 0.8, t * 0.8], "k")
        for x in (-w / 2 + t / 2, w / 2 - t / 2):
            p.box([x, 0, fz - t / 2 - 0.03], [t, d - 2 * t - 0.004, t], "k")
            p.box([x, 0, 0.07], [t * 0.8, d - 2 * t - 0.004, t * 0.8], "k")
        p.box([0, 0, fz - 0.016], [w - 2 * t - 0.01, d - 2 * t - 0.01, 0.03], "w")
        for x in (-w / 2 + t / 2, w / 2 - t / 2) if legs else ():
            for y, top in ((-d / 2 + t / 2, ah if (x < 0 and al) or (x > 0 and ar) else fz),
                           (d / 2 - t / 2, bh if back else fz)):
                p.box([x, y, top / 2], [t + 0.003, t + 0.003, top], "k")
        return fz
    if fr == "wood_splayed":
        p.rbox([0, 0.0, fz - 0.031], [w, d - 0.03, 0.06], "w", r=0.015)
        o = 0.045
        for x in (-w / 2 + 0.11, w / 2 - 0.11) if legs else ():
            for y in (-d / 2 + 0.11, d / 2 - 0.11):
                ox, oy = (o if x > 0 else -o), (o if y > 0 else -o)
                splay_leg(p, x, y, fz - 0.058, 0.025, 0.012, ox, oy, "w")
                p.cyl([x + ox, y + oy, 0.012], 0.0125, 0.024, "m", n=14)
        return fz
    p.rbox([0, 0.0, fz - 0.026], [w, d - 0.01, 0.05], "w", r=0.012)
    if legs:
        _legs(p, dict(F, frame="wood_tapered" if fr != "wood_turned" else fr), w, d, fz - 0.05 + 0.004, 0.06, "w",
              r=0.016)
    return fz


def seat_run(P, M, w, d, n, arms=("L", "R"), back=True, pillows=True, kit=None, wing=False, legs=True,
             back_ext=(0.0, 0.0), ins=(0.0, 0.0), hump=True, fin=None):
    F = finish(P, fin)
    p = core.Parts()
    seat_mats(p, F, M)
    al, ar = ("L" in arms) and F["arms"] != "none", ("R" in arms) and F["arms"] != "none"
    sh, bh, ah, aw, fb, tb, ct, fz = _run_dims(F, wing)
    xl = -w / 2 + (aw + 0.004 if al else 0.004 + ins[0])
    xr = w / 2 - (aw + 0.004 if ar else 0.004 + ins[1])
    yb = d / 2 - (fb + tb + 0.008 if back else 0.004)
    yf = -d / 2 + 0.02
    fz = _seat_base(p, F, w, d, fz, ah, bh, al, ar, back, legs)
    _cushions(p, xl, xr, yf, yb, fz + 0.003, sh - fz - 0.003, n, r=max(0.015, EDGE_R[F["edge"]]))
    if back:
        yfb = d / 2 - fb / 2
        e0, e1 = back_ext
        wb, xc = w + e0 + e1, (e1 - e0) / 2
        bx0, bx1 = xl - e0, xr + e1
        nb = n + (1 if e0 + e1 > 0.5 else 0)
        if F["frame"] == "rattan":
            p.box([xc, yfb, (fz + bh) / 2], [wb - 0.05, fb - 0.01, bh - fz], "c")
            p.cyl([xc, yfb, bh], 0.03, wb - 0.02, "lw", ax="x", n=14, sm=True)
        elif F["frame"] == "metal" and F["back"] != "tight":
            p.box([xc, yfb, bh - 0.018], [wb - 0.04, 0.035, 0.035], "k")
            for x in [xc - wb / 2 + 0.035 + (wb - 0.07) * i / max(1, 2 * nb) for i in range(1, 2 * nb)]:
                p.box([x, yfb + 0.004, (fz + bh) / 2], [0.016, 0.016, bh - fz - 0.02], "k")
        elif F["back"] == "tight" and ORN[F["ornament"]] >= 2:
            p.rbox([xc, yfb, (fz + bh - 0.06) / 2], [wb - 0.012, fb, bh - fz - 0.06], "u", r=0.04)
            p.cyl([xc, yfb, bh - 0.065], 0.07, wb - 0.02, "u", ax="x", n=24, sm=True)
            if n >= 2 and not wing and hump and F["ornament"] == "ornate":
                p.sph([0, yfb, bh - 0.07], 0.5, "u", sc=((xr - xl) * 0.42 / 0.5, fb * 0.5 / 0.5, 0.24 / 0.5), sm=True)
        elif F["back"] == "tight":
            p.rbox([xc, yfb + 0.004, (0.11 + bh) / 2], [wb + 0.002, fb, bh - 0.11], "s" if F.get("paint") else "u",
                   r=EDGE_R[F["edge"]])
        elif F["arms"] == "wood_frame":
            for x in (xc - wb / 2 + 0.03, xc + wb / 2 - 0.03):
                p.cyl([x, yfb, (fz - 0.05 + bh) / 2], 0.02, bh - fz + 0.05, "w", r2=0.017, n=14, sm=True)
            p.rbox([xc, yfb, bh - 0.03], [wb - 0.012, 0.048, 0.06], "w", r=0.02)
            p.box([xc, yfb + 0.006, fz + 0.06], [wb - 0.07, 0.03, 0.06], "w")
        else:
            p.rbox([xc, yfb, (fz - 0.01 + bh) / 2], [wb - 0.02, fb, bh - fz + 0.01], "u", r=0.02)
            p.rbox([xc, yfb + 0.004, bh - 0.012], [wb - 0.03, fb - 0.012, 0.024], "w", r=0.008)
        if F["back"] == "tufted" and not tb:
            _buttons(p, bx0, bx1, yfb - fb / 2 - 0.003, sh + 0.04, bh - 0.08, max(2, round((bx1 - bx0) / 0.15)), 3)
        if tb:
            bz0, bz1 = sh + 0.004, bh - 0.02
            seg = (bx1 - bx0) / nb
            k = 3 if F["back"] == "channel" else 1
            for i in range(nb * k):
                sg = seg / k
                p.rbox([bx0 + sg * (i + 0.5), d / 2 - fb - 0.004 - tb / 2, (bz0 + bz1) / 2], [sg - 0.014, tb, bz1 - bz0],
                       "u", r=0.04 if k == 1 else 0.02)
            if F["back"] == "tufted":
                _buttons(p, bx0, bx1, d / 2 - fb - 0.004 - tb - 0.002, bz0 + 0.06, bz1 - 0.05, 2 * nb, 2)
        if pillows and n >= 2:
            for sx in (-1, 1):
                x = sx * ((xr - xl) / 2 - 0.26) + (xl + xr) / 2
                p.rbox([x, d / 2 - fb - tb - 0.075, sh + 0.2], [0.42, 0.12, 0.4], "q", r=0.05, rz=sx * 0.12)
        if wing:
            for x in (-w / 2 + 0.06, w / 2 - 0.06):
                p.rbox([x, yfb - fb / 2 - 0.12, bh - 0.2], [0.11, 0.26, 0.34], "u", r=0.05)
    for side in (("L",) if al else ()) + (("R",) if ar else ()):
        sx = -1 if side == "L" else 1
        ax = sx * (w / 2 - aw / 2)
        arm = F["arms"]
        if arm == "wood_frame" and F["frame"] == "rattan":
            p.box([ax, 0.0, (fz + ah) / 2], [aw - 0.02, d - 0.06, ah - fz], "c")
            p.cyl([ax, 0.0, ah], 0.03, d - 0.02, "lw", ax="y", n=14, sm=True)
        elif arm == "wood_frame":
            p.rbox([ax, -0.01, ah - 0.0175], [aw, d - 0.04, 0.035], "w", r=0.015)
            p.cyl([ax, -d / 2 + 0.07, (fz + ah) / 2 - 0.01], 0.017, ah - fz - 0.02, "w", r2=0.015, n=12, sm=True)
            p.box([ax, 0.0, fz + 0.035], [aw - 0.02, d - 0.12, 0.05], "w")
        elif arm == "rolled":
            p.rbox([ax, 0.0, (0.2 + ah - 0.07) / 2], [aw - 0.03, d - 0.03, ah - 0.27], "u", r=0.04)
            p.cyl([ax + sx * 0.012, 0.0, ah - 0.075], 0.085, d - 0.02, "u", ax="y", n=24, sm=True)
            p.sph([ax + sx * 0.012, -d / 2 + 0.008, ah - 0.075], 0.07, "bt", sc=(1, 0.25, 1), sm=True)
        elif arm == "sloped":
            p.rbox([ax, 0.01, (fz - 0.01 + ah) / 2], [aw - 0.01, d - 0.06, ah - fz + 0.01], "u", r=0.025)
            p.rbox([ax, 0.0, ah + 0.015], [aw + 0.01, d - 0.03, 0.026], "w", r=0.01)
        elif F["frame"] == "metal" and F["edge"] == "crisp":
            p.box([sx * (w / 2 - 0.0175), 0, ah - 0.0175], [0.035, d - 0.004, 0.035], "k")
            for y in (-d / 6, d / 6):
                p.box([sx * (w / 2 - 0.0175), y, (fz + ah) / 2], [0.018, 0.018, ah - fz], "k")
            p.rbox([sx * (w / 2 - 0.045), 0, ah + 0.02], [0.09, d - 0.03, 0.035], "w", r=0.006)
        else:
            p.rbox([sx * (w / 2 - 0.032), -0.001, (0.11 + ah) / 2], [0.07, d + 0.004, ah - 0.11],
                   "s" if F.get("paint") else "u", r=EDGE_R[F["edge"]])
    return p


def sofa3(P, M, kind="sofa", fin=None, **kw):
    F = finish(P, fin)
    w, d, n = SEAT_DIMS[kind]
    wing = kind == "armchair" and F["back_height"] == "high"
    return seat_run(P, M, w, d, n, wing=wing, pillows=kind != "armchair", fin=F, **kw)


def _sect_legs(p, F, w, d, sd, shape, fz, ah, bh):
    pts = [(-w / 2, d / 2, 1, -1, bh), (-w / 2, -d / 2, 1, 1, bh), (-w / 2 + sd, -d / 2, -1, 1, ah),
           (-w / 2 + sd, d / 2 - sd, -1, 1, fz)]
    if shape == "U":
        pts += [(x2 * -1, y2, -sx2, sy2, t2) for (x2, y2, sx2, sy2, t2) in pts]
    else:
        pts += [(w / 2, d / 2, -1, -1, bh), (w / 2, d / 2 - sd, -1, 1, ah)]
    mid = [(0.0, d / 2, 0, -1, fz), (0.0, d / 2 - sd, 0, 1, fz)]
    fr, base = F["frame"], F["base"]
    for (x0, y0, sx, sy, top) in pts + (mid if fr in ("wood_tapered", "metal") else []):
        if base == "plinth":
            x, y = x0 + sx * 0.08, y0 + sy * 0.08
            p.cyl([x, y, 0.057], 0.012, 0.114, "h", n=14)
        elif base in ("block_feet", "skirt"):
            if base == "skirt":
                continue
            x, y = x0 + sx * 0.07, y0 + sy * 0.07
            p.sph([x, y, 0.055], 0.05, "w", sm=True)
            p.cyl([x, y, 0.11], 0.032, 0.04, "w", n=18, sm=True)
        elif fr == "wood_splayed":
            x, y = x0 + sx * 0.11, y0 + sy * 0.11
            ox, oy = -sx * 0.045, -sy * 0.045
            splay_leg(p, x, y, fz - 0.058, 0.025, 0.012, ox, oy, "w")
            p.cyl([x + ox, y + oy, 0.012], 0.0125, 0.024, "m", n=14)
        elif fr == "metal":
            t = 0.035
            x, y = x0 + sx * t / 2, y0 + sy * t / 2
            top = fz - 0.03 if sx == 0 else top
            p.box([x, y, top / 2], [t + 0.003, t + 0.003, top], "k")
        elif fr == "rattan":
            if top == fz:
                continue
            x, y = x0 + sx * 0.02, y0 + sy * 0.02
            p.cyl([x, y, top / 2], 0.024, top, "lw", n=14, sm=True)
        else:
            x, y = x0 + sx * 0.06, y0 + sy * 0.06
            p.cyl([x, y, (fz - 0.05) / 2 + 0.002], 0.012, fz - 0.05 + 0.004, "w", r2=0.021, n=16, sm=True)


def sectional3(P, M, shape="U", w=3.0, d=2.4, sd=0.92, one=False, fin=None):
    F = finish(P, fin)
    L = d - sd - 0.006
    ns = 2 if L > 1.1 else 1
    if one:
        sh, bh, ah, aw, fb, tb, ct, fz = _run_dims(F)
        c = fb + tb + 0.004
        ext = sd - fb + 0.008
        p = seat_run(P, M, w, sd, 3, arms=() if shape == "U" else ("R",), legs=False,
                     ins=(c, c if shape == "U" else 0.0), fin=F)
        shift(p, 0, d / 2 - sd / 2)
        left = seat_run(P, M, L, sd, ns, arms=("L",), pillows=False, legs=False, back_ext=(0.0, ext), hump=False, fin=F)
        rot90(left, 1)
        shift(left, -w / 2 + sd / 2, -d / 2 + L / 2)
        merge(p, left)
        if shape == "U":
            right = seat_run(P, M, L, sd, ns, arms=("R",), pillows=False, legs=False, back_ext=(ext, 0.0), hump=False,
                             fin=F)
            rot90(right, 3)
            shift(right, w / 2 - sd / 2, -d / 2 + L / 2)
            merge(p, right)
        _sect_legs(p, F, w, d, sd, shape, 0.21 if F["base"] == "plinth" else fz, ah, bh)
        return p
    p = seat_run(P, M, w, sd, 3, arms=() if shape == "U" else ("R",), fin=F)
    shift(p, 0, d / 2 - sd / 2)
    left = seat_run(P, M, L, sd, ns, arms=("L",), pillows=False, fin=F)
    rot90(left, 1)
    shift(left, -w / 2 + sd / 2, -d / 2 + L / 2)
    merge(p, left)
    if shape == "U":
        right = seat_run(P, M, L, sd, ns, arms=("R",), pillows=False, fin=F)
        rot90(right, 3)
        shift(right, w / 2 - sd / 2, -d / 2 + L / 2)
        merge(p, right)
    return p


def base3(p, F, w, d, top, ft=0.05):
    F = _F(F)
    fr, base = F["frame"], F["base"]
    if fr == "rattan":
        p.box([0, 0, top / 2], [w - 0.008, d - 0.008, top], "c")
        for sx in (-w / 2 + 0.02, w / 2 - 0.02):
            for sy in (-d / 2 + 0.02, d / 2 - 0.02):
                p.cyl([sx, sy, top / 2], 0.022, top, "lw", n=12, sm=True)
        return
    if base == "plinth":
        p.rbox([0, 0, top - 0.04], [w, d, 0.08], "s" if F.get("paint") else "w", r=0.012)
        for sx in (-w / 2 + 0.06, w / 2 - 0.06):
            for sy in (-d / 2 + 0.06, d / 2 - 0.06):
                p.cyl([sx, sy, (top - 0.08) / 2 + 0.002], 0.012, top - 0.08 + 0.004, "h", n=12)
        return
    if base in ("block_feet", "skirt") or fr == "wood_turned":
        p.rbox([0, 0, top - 0.04], [w, d, 0.08], "w", r=0.012)
        if base == "skirt":
            p.box([0, 0, (top - 0.08) / 2], [w + 0.01, d + 0.01, top - 0.08], "u")
            return
        for sx in (-w / 2 + 0.06, w / 2 - 0.06):
            for sy in (-d / 2 + 0.06, d / 2 - 0.06):
                p.sph([sx, sy, (top - 0.08) * 0.35], 0.045, "w", sm=True)
                p.cyl([sx, sy, (top - 0.08) * 0.75], 0.025, (top - 0.08) * 0.5 + 0.004, "w", r2=0.035, n=16, sm=True)
                p.cyl([sx, sy, (top - 0.08) * 0.08], 0.026, (top - 0.08) * 0.16, "w", n=16, sm=True)
        return
    if fr == "metal":
        t = 0.03
        p.box([0, 0, top - 0.02], [w, d, 0.04], "w")
        for sx in (-w / 2 + t / 2, w / 2 - t / 2):
            p.box([sx, 0, (top - 0.04) / 2], [t, d - 0.02, top - 0.04], "k")
        for sy in (-d / 2 + t / 2, d / 2 - t / 2):
            p.box([0, sy, 0.05], [w - 2 * t - 0.004, t, t], "k")
        return
    p.rbox([0, 0, top - ft / 2], [w, d, ft], "w", r=0.012)
    if fr == "wood_splayed":
        for sx in (-w / 2 + 0.08, w / 2 - 0.08):
            for sy in (-d / 2 + 0.07, d / 2 - 0.07):
                splay_leg(p, sx, sy, top - ft + 0.004, 0.022, 0.011, 0.04 if sx > 0 else -0.04,
                          0.03 if sy > 0 else -0.03, "w")
    else:
        _legs(p, F, w, d, top - ft + 0.004, 0.05, "w", r=0.02)


def bench3(P, M, L=1.6, d=0.48, h=0.46, fin=None):
    F = finish(P, fin)
    p = core.Parts()
    seat_mats(p, F, M)
    ct = 0.12
    base3(p, F, L, d, h - ct)
    _cushions(p, -L / 2 + 0.01, L / 2 - 0.01, -d / 2 + 0.01, d / 2 - 0.01, h - ct + 0.003, ct - 0.003, 3, r=0.04)
    return p


def ottoman3(P, M, w=0.6, d=0.6, h=0.44, fin=None):
    F = finish(P, fin)
    p = core.Parts()
    seat_mats(p, F, M)
    if F["frame"] == "rattan":
        p.cyl([0, 0, (h - 0.12) / 2], w / 2 - 0.02, h - 0.12, "c", n=32, sm=True)
        p.cyl([0, 0, h - 0.06 + 0.003], w / 2, 0.12, "u", n=32, sm=True)
        return p
    base3(p, F, w, d, h - 0.13)
    p.rbox([0, 0, h - 0.065 + 0.003], [w - 0.01, d - 0.01, 0.13], "u", r=0.04)
    if F["back"] == "tufted" or F["ornament"] == "ornate":
        _buttons(p, -w / 2 + 0.05, w / 2 - 0.05, -d / 2 + 0.003, h - 0.11, h - 0.03, 2, 1)
    return p


def dining_chair3(P, M, w=0.47, d=0.5, sh=0.46, bh=0.9, fin=None):
    F = finish(P, fin)
    p = core.Parts()
    seat_mats(p, F, M)
    yb = d / 2 - 0.025
    fr = F["frame"]
    if fr == "wood_tapered":
        p.rbox([0, 0, sh - 0.065], [w, d, 0.035], "w", r=0.01)
        for x in (-w / 2 + 0.035, w / 2 - 0.035):
            p.cyl([x, -d / 2 + 0.04, (sh - 0.08) / 2 + 0.002], 0.012, sh - 0.08 + 0.004, "w", r2=0.019, n=14, sm=True)
            p.cyl([x, yb, (sh - 0.08 + bh) / 2], 0.016, bh - sh + 0.08, "w", r2=0.019, n=14, sm=True)
        p.rbox([0, yb, bh - 0.035], [w - 0.01, 0.04, 0.07], "w", r=0.02)
        for i in range(5):
            p.cyl([-w / 2 + 0.08 + (w - 0.16) * i / 4, yb, (sh + bh - 0.07) / 2], 0.007, bh - sh - 0.07, "w", n=10)
    elif fr == "metal" and F["edge"] == "crisp":
        p.box([0, 0, sh - 0.06], [w, d, 0.02], "k")
        for x in (-w / 2 + 0.015, w / 2 - 0.015):
            for y in (-d / 2 + 0.015, yb):
                top = bh if y > 0 else sh - 0.05
                p.box([x, y, top / 2], [0.024, 0.024, top], "k")
            p.box([x, 0, 0.12], [0.016, d - 0.03, 0.016], "k")
        p.box([0, yb, bh - 0.12], [w - 0.04, 0.014, 0.22], "k")
    elif fr == "wood_splayed":
        p.rbox([0, 0, sh - 0.065], [w, d, 0.03], "w", r=0.012)
        for x in (-w / 2 + 0.06, w / 2 - 0.06):
            for y in (-d / 2 + 0.06, d / 2 - 0.06):
                p.cyl([x, y, (sh - 0.078) / 2 + 0.002], 0.011, sh - 0.078 + 0.004, "w", r2=0.02, n=14, sm=True)
        for x in (-w / 2 + 0.05, w / 2 - 0.05):
            p.box([x, yb, (sh + bh - 0.2) / 2], [0.03, 0.025, bh - 0.2 - sh + 0.06], "w")
        p.rbox([0, yb + 0.004, bh - 0.11], [w - 0.02, 0.03, 0.2], "w", r=0.012)
    elif fr == "wood_turned":
        p.box([0, 0, sh - 0.1], [w, d, 0.08], "w")
        _legs(p, F, w, d, sh - 0.14 + 0.004, 0.03, "w", r=0.018)
        for x in (-w / 2 + 0.025, w / 2 - 0.025):
            p.box([x, yb, (sh - 0.06 + bh + 0.06) / 2], [0.04, 0.04, bh + 0.06 - sh + 0.06], "w")
            p.sph([x, yb, bh + 0.08], 0.028, "w", sm=True)
        p.rbox([0, yb, bh - 0.02], [w + 0.02, 0.045, 0.1], "w", r=0.02)
        p.box([0, yb, (sh + bh - 0.07) / 2], [0.13, 0.022, bh - sh - 0.07], "w")
    elif fr == "rattan":
        p.box([0, 0, sh - 0.06], [w - 0.03, d - 0.03, 0.03], "c")
        for x in (-w / 2 + 0.018, w / 2 - 0.018):
            for y in (-d / 2 + 0.018, yb):
                top = bh if y > 0 else sh - 0.04
                p.cyl([x, y, top / 2], 0.017, top, "lw", n=12, sm=True)
        p.box([0, yb, (sh + bh - 0.05) / 2 + 0.03], [w - 0.06, 0.02, bh - sh - 0.11], "c")
        p.cyl([0, yb, bh - 0.01], 0.016, w - 0.02, "lw", ax="x", n=12, sm=True)
        p.cyl([0, -d / 2 + 0.018, sh - 0.06], 0.014, w - 0.05, "lw", ax="x", n=12, sm=True)
    else:
        p.rbox([0, 0, sh - 0.065], [w, d, 0.04], "s", r=0.015)
        p.rbox([0, yb, (sh - 0.06 + bh) / 2], [w, 0.035, bh - sh + 0.06], "s", r=0.015)
        for x in (-w / 2 + 0.04, w / 2 - 0.04):
            for y in (-d / 2 + 0.04, d / 2 - 0.05):
                p.cyl([x, y, (sh - 0.085) / 2 + 0.002], 0.01, sh - 0.085 + 0.004, "h", n=12)
    p.rbox([0, -0.012, sh - 0.022], [w - 0.05, d - 0.08, 0.045], "u", r=0.015)
    return p
