from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from ..chairs import _geo as G
from ..core import materials as mt
from ..core import parts as cparts
from ..core.mesh import MeshBuilder, T, Rz
from ..core.params import spec
from ..core.tokens import TOKENS

GV = 1
CAT = "tables"
STYLE_ROOMS = ("living_room", "library", "waiting_room")
ORN = ("plain", "simple", "detailed", "ornate")


SHELF_TYPES = ("coffee_table", "side_table", "desk")

ROUND_BASES = ("reading_table", "table")


@dataclass(frozen=True)
class Params:
    top_shape: Literal["rect", "soft_rect", "round"] = "rect"
    base: Literal["four_legs", "pedestal", "trestle", "loop", "block"] = "four_legs"
    top_material: Literal["wood", "stone", "glass", "dark_stone"] = "wood"
    top_thickness: Literal["thin", "medium", "chunky"] = "medium"
    shelf: Literal["none", "shelf", "drawer"] = "none"
    upstand: Literal["none", "hutch", "panels", "counter"] = "none"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    metal_finish: Literal["matte_black", "brass", "chrome", "brushed_steel", "aged_bronze"] = "matte_black"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"
    edge: Literal["crisp", "soft", "rounded"] = "crisp"


PARAMS = {
    "top_shape": spec(("rect", "rectangular"), ("soft_rect", "rectangle with rounded corners"),
                      ("round", "round or oval"), note="round becomes an oval in a non-square envelope"),
    "base": spec(("four_legs", "four legs"), ("pedestal", "single central pedestal"), ("trestle", "two end supports"),
                 ("loop", "metal loop frame"), ("block", "solid block base")),
    "top_material": spec(("wood", "wooden top"), ("stone", "light stone top"), ("glass", "clear glass top"),
                         ("dark_stone", "dark stone top")),
    "top_thickness": spec(("thin", "slim top"), ("medium", "standard top"), ("chunky", "thick, chunky top"),
                          ordered=True, axis="thin -> thick", default="medium"),
    "shelf": spec(("none", "no lower shelf"), ("shelf", "lower shelf"), ("drawer", "drawer under the top"),
                  note="only for the coffee_table, side_table and desk types (§5.3); fixed to none elsewhere"),
    "upstand": spec(("none", "plain table top"), ("hutch", "low shelf upstand at the back"),
                    ("panels", "privacy side and back panels"), ("counter", "raised front counter"),
                    note="fixed by the slot (children's desk hutch, study carrel panels, reception counter); not a "
                         "Jev choice. mesh() has no slot, so the piece form must travel in the parameters"),
    "wood_tone": TOKENS["wood_tone"], "metal_finish": TOKENS["metal_finish"], "ornament": TOKENS["ornament"],
    "edge": TOKENS["edge"],
}


EXTRA_ENVS = {("living_room", "coffee_table", "coffee_table"): [(0.5, 0.55, 0.32), (0.8, 0.8, 0.49)]}
REPLACES_CATALOGUE = True
_LEGACY_NAMES = ("BASE_STYLE", "TOPMAT_STYLE", "SLOTS")


def __getattr__(name):
    if name in _LEGACY_NAMES:
        from . import legacy as _L
        return getattr(_L, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


JOINTS = (("drawer", "base"), ("drawer", "top"), ("counter", "top"), ("counter", "base"), ("monitor", "top"),
          ("panels", "top"), ("hutch", "top"))


def _style(slot_or_plan, room):
    plan = slot_or_plan if isinstance(slot_or_plan, dict) else (slot_or_plan.plan or {})
    return plan.get("furniture_style") if room in STYLE_ROOMS else None


def _legacy_round(base) -> bool:
    from . import legacy as _L
    return base in _L.OLD_ROUND_BASES


def default_for(slot) -> dict:
    room, typ, base = slot.room, slot.typ, slot.base
    st = _style(slot, room)
    d = dict(top_shape="rect", base="four_legs")
    if st is not None:
        from . import legacy as _L
        d = _L.style_default(st, typ)
    if base in ROUND_BASES or _legacy_round(base):
        d["top_shape"] = "round"
        d.setdefault("base", "four_legs")
        if base == "table":
            d["base"] = "pedestal"
    if typ == "desk" or typ == "reception_desk":
        d["shelf"] = "drawer" if typ == "desk" and base != "carrel" else "none"
        d["top_shape"] = "rect"
        if st is not None:
            from . import legacy as _L
            if _L.block_desk(st):
                d["base"] = "block"
        if base in ("carrel", "reception"):
            d["base"] = "trestle"
    if room == "children_room":
        d = dict(top_shape="rect", base="four_legs", shelf="drawer" if typ == "desk" else "none")
    if room in ("kitchen", "gallery") and base != "table":
        d = dict(top_shape="rect", base="four_legs", top_thickness="chunky" if room == "gallery" else "medium")
    return d


def constrain(room, plan, slot=None):
    plan = plan or {}
    out = {}
    st = plan.get("furniture_style") if room in STYLE_ROOMS else None
    if st is not None:
        from . import legacy as _L
        out.update(_L.style_constrain(st))
    if room == "children_room":
        out["top_material"] = ("wood",)
    if slot is not None:
        typ, base = slot.typ, slot.base
        if typ not in SHELF_TYPES or base == "carrel":
            out["shelf"] = ("none",)
        up = "counter" if typ == "reception_desk" else ("panels" if base == "carrel" else
                                                         ("hutch" if room == "children_room" and typ == "desk"
                                                          else "none"))
        out["upstand"] = (up,)
        if up != "none":
            out["top_shape"] = ("rect", "soft_rect")
    return out


def dims(params, envelope):
    return tuple(envelope)


PROP_GROUPS = (("desk_paper", ("pp",)), ("desk_books", ("bk",)), ("desk_cup", ("cup",)))


def props(slot, params, dims):
    kit = (slot.kit or {}).get("proc") if slot is not None else None
    if not kit or slot.room != "children_room" or slot.typ != "desk" or not kit.get("parts"):
        return []
    from ... import core as rcore
    kparts, kmats = kit["parts"], kit.get("mats") or {}
    groups = []
    for base, keys in PROP_GROUPS:
        ps = [q for q in kparts if any(str(q["m"]) == k or (k == "bk" and str(q["m"]).startswith("bk")) for k in keys)]
        if ps:
            groups.append((base, ps))
    if not groups:
        return []
    def box(ps):
        pp = rcore.Parts()
        pp.parts = [dict(q) for q in ps]
        return pp.bbox()
    kit_top = min(box(ps)[0][2] for _, ps in groups)
    w, d, h = dims
    top = top_height(params, h)
    hutch_y = d / 2 - min(0.2, 0.35 * d) if params.upstand == "hutch" else None
    shelf_z = h - 0.018
    out = []
    for base, ps in groups:
        lo, hi = box(ps)
        cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        z = lo[2] - kit_top + top
        if hutch_y is not None and z + (hi[2] - lo[2]) > shelf_z - 0.002 and hi[1] > hutch_y - 0.01:
            cy -= hi[1] - (hutch_y - 0.01)
        if cy - (hi[1] - lo[1]) / 2 < -d / 2:
            continue
        pp = rcore.Parts()
        pp.parts = [dict(q) for q in ps]
        pp.mats = {q["m"]: dict(kmats[q["m"]]) for q in ps if q["m"] in kmats}
        out.append({"base": base, "type": "decor", "parts": pp, "x": round(cx, 4), "y": round(cy, 4),
                    "z": round(z, 4)})
    return out


TOP_MATS = {"stone": ("acg:Marble012", 1.2, [0.0, 0.8, 1.15], 0.08),
            "dark_stone": ("acg:Granite001A", 0.6, [0.0, 0.9, 0.35], 0.15)}


def _children_fin(P, M, i, part):
    from types import SimpleNamespace
    from ... import children_room3 as CR
    return CR.fin(SimpleNamespace(P=P, M=M), i, part)


def materials(params, P, M, slot=None):
    plan = getattr(slot, "plan", None) or getattr(P, "v", {}) or {}
    style = plan.get("furniture_style")
    kit = (getattr(P, "kit", {}) or {}).get("kit")
    wood = mt.wood(P, M, params.wood_tone)
    if params.top_material == "wood":
        top = dict(wood)
    elif params.top_material == "glass":
        top = mt.glass(M)
    else:
        aid, tile, tint, rough = TOP_MATS[params.top_material]
        top = mt.acg(M, aid, tile, tint, rough)
    metal = mt.metal(M, params.metal_finish)
    out = {"top": top, "leg": dict(wood), "frame": dict(wood), "front": dict(wood), "metal": metal,
           "handle": dict(metal), "gap": mt.gap(), "cane": mt.cane(P, M)}
    if style is not None or kit is not None:


        from . import legacy as _L
        rattan, gloss = _L.kit_finish(style, kit)
        if rattan:
            out["frame"] = mt.cane(P, M)
        if gloss:
            out["front"] = mt.gloss(M, "#f2f1ec")
    if "finish3" in (getattr(P, "kind", None) or {}):
        out.update(top=_children_fin(P, M, 0, "frame"), leg=_children_fin(P, M, 2, "frame"),
                   frame=_children_fin(P, M, 1, "frame"), front=_children_fin(P, M, 1, "panel"))
    return out


THICK = {"wood": (0.022, 0.036, 0.07), "stone": (0.02, 0.03, 0.05), "dark_stone": (0.02, 0.03, 0.05),
         "glass": (0.01, 0.012, 0.019)}


def top_height(p, h):
    return {"none": h, "hutch": 0.837 * h, "panels": min(0.75, 0.58 * h), "counter": min(0.76, 0.6 * h)}[p.upstand]


def _ring(shape, W, D, cy=0.0, edge="crisp", force_rect=False):
    if shape == "round" and not force_rect:
        return G.ring_ellipse(W / 2, D / 2, 56, 0.0, cy)
    if shape == "round":
        rc = 0.5 * min(W, D) - 1e-3
    elif shape == "soft_rect":
        rc = min(0.12, 0.2 * min(W, D))
    else:
        rc = {"crisp": 0.003, "soft": 0.008, "rounded": 0.02}[edge]
    return G.ring_poly(G.rect_poly(W, D, 0.0, cy), rc, 6 if shape != "rect" else 3)


def mesh(params, dims, seed):
    w, d, h = (float(v) for v in dims)
    p = params
    mb = MeshBuilder()
    orn_i = ORN.index(p.ornament)
    ht = top_height(p, h)
    tt = THICK[p.top_material][("thin", "medium", "chunky").index(p.top_thickness)]
    tt = min(tt, 0.2 * ht)
    zt = ht - tt
    force_rect = p.upstand != "none"

    if p.upstand == "counter":
        dc = 0.43 * d
        y0, y1 = -d / 2 + dc, d / 2
    else:
        dc = 0.0
        y0, y1 = -d / 2, d / 2
    W, D, cy = w, y1 - y0, (y0 + y1) / 2
    ring = _ring(p.top_shape, W, D, cy, p.edge, force_rect)
    ogee = orn_i >= 2 and p.top_material != "glass" and tt >= 0.02
    with mb.in_part("top"):
        G.slab(mb, ring, zt, ht, "top", G.edge_profile(p.edge, tt, ogee=ogee))
    is_round = p.top_shape == "round" and not force_rect
    _base(mb, p, W, D, cy, zt, orn_i, is_round, force_rect)
    if p.upstand == "counter":
        _counter(mb, p, w, d, h, dc, ht, orn_i)
    elif p.upstand == "hutch":
        _hutch(mb, p, w, d, h, ht)
    elif p.upstand == "panels":
        with mb.in_part("panels"):
            t, zb = 0.03, ht - 0.0005
            for sx in (-1, 1):
                mb.box([sx * w / 2 - (t if sx > 0 else 0), -d / 2 + 0.05, zb], [sx * w / 2 + (t if sx < 0 else 0),
                                                                                d / 2, h], "frame")
            mb.box([-w / 2 + t, d / 2 - t, zb], [w / 2 - t, d / 2, h], "frame")
    md = mb.build(recentre=False)
    return G.fit(md, dims)


def _support_box(W, D, is_round):
    if is_round:
        return W / 2 * 0.70, D / 2 * 0.70
    return W / 2, D / 2


def _base(mb, p, W, D, cy, zt, orn_i, is_round, force_rect):
    ax, ay = _support_box(W, D, is_round)
    sc = min(1.2, max(0.6, zt / 0.72))
    sec = {"crisp": "square", "soft": "soft", "rounded": "round"}[p.edge]
    if p.base == "four_legs":
        _four_legs(mb, p, ax, ay, cy, zt, orn_i, sc, sec, is_round)
    elif p.base == "pedestal":
        _pedestal(mb, p, W, D, cy, zt, orn_i, sc, is_round)
    elif p.base == "trestle":
        _trestle(mb, p, W, D, cy, zt, orn_i, sc, is_round)
    elif p.base == "loop":
        _loop(mb, p, W, D, cy, zt, orn_i, sc, is_round)
    else:
        _block(mb, p, W, D, cy, zt, orn_i, sc, is_round, force_rect)


def _drawer(mb, p, x0, x1, yf, depth, zt, dh, orn_i):
    with mb.in_part("drawer"):
        mb.box([x0 + 0.004, yf + 0.018, zt - dh], [x1 - 0.004, yf + depth, zt], "frame")
        mb.box([x0, yf, zt - dh], [x1, yf + 0.018, zt - 0.003], "front", chamfer=0.002 if orn_i else 0.0)
        xm, zm = (x0 + x1) / 2, zt - dh / 2 - 0.0015
        L = min(0.18, 0.5 * (x1 - x0))
        if orn_i == 0:
            mb.box([xm - L / 2, yf - 0.008, zt - dh], [xm + L / 2, yf, zt - dh + 0.012], "handle")
        elif orn_i == 1:
            mb.tube([xm - L / 2, yf - 0.02, zm], [xm + L / 2, yf - 0.02, zm], 0.005, None, "handle", segs=8)
            for sx in (-1, 1):
                mb.tube([xm + sx * L / 2 * 0.9, yf, zm], [xm + sx * L / 2 * 0.9, yf - 0.02, zm], 0.004, None,
                        "handle", segs=8)
        else:
            prof = [(0, 0), (0.006, 0), (0.005, 0.01), (0.012, 0.018), (0.013, 0.024), (0, 0.026)]
            for xx in ((xm,) if (x1 - x0) < 0.5 else (xm - L / 2, xm + L / 2)):
                with mb.at(T(xx, yf, zm) @ np.array([[1.0, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])):
                    mb.lathe(prof, "handle", segs=12)


def _four_legs(mb, p, ax, ay, cy, zt, orn_i, sc, sec, is_round):
    lt = max(0.032, min(0.07, 0.03 + 0.04 * (zt / 0.72))) * (1.15 if orn_i >= 2 else 1.0)
    ins = 0.035 + (0.015 if orn_i >= 2 else 0.0)
    if p.top_shape == "soft_rect" and not is_round:
        ins += 0.3 * min(0.12, 0.2 * min(2 * ax, 2 * ay))
    xl, yl = ax - ins - lt / 2, ay - ins - lt / 2
    splay = 0.05 * zt if orn_i == 1 else 0.0
    glass = p.top_material == "glass"
    aprons = zt > 0.55 or orn_i >= 2 or glass or p.shelf == "drawer"
    ah = min(0.09, 0.13 * zt) * (1.2 if orn_i >= 2 else 1.0)
    legs = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            top = (sx * (xl - splay), cy + sy * (yl - splay * 0.6))
            foot = (sx * xl, cy + sy * yl)
            legs.append((top, foot))
    with mb.in_part("base"):
        for top, foot in legs:
            if orn_i <= 1:
                G.straight_leg(mb, foot, top, 0.0, zt, lt * (1.0 if orn_i == 0 else 0.55), lt, sec, "leg")
            elif orn_i == 2:
                with mb.at(T(top[0], top[1], 0)):
                    mb.lathe(G.turned_profile(zt, lt / 2, "detailed"), "leg", segs=16)
            else:
                _cabriole(mb, top, zt, lt, cy)
        if aprons:
            at = 0.02
            sides = [((-xl, cy - yl), (xl, cy - yl), "f"), ((-xl, cy + yl), (xl, cy + yl), "b"),
                     ((-xl, cy - yl), (-xl, cy + yl), "l"), ((xl, cy - yl), (xl, cy + yl), "r")]
            for a, b, nm in sides:
                if nm == "f" and p.shelf == "drawer":
                    continue
                if splay:
                    a = (a[0] - math.copysign(splay, a[0]), a[1] - math.copysign(splay * 0.6, a[1] - cy))
                    b = (b[0] - math.copysign(splay, b[0]), b[1] - math.copysign(splay * 0.6, b[1] - cy))
                _apron(mb, a, b, zt - ah, zt, at, shaped=(orn_i == 3 and nm in ("f", "b")))
        if p.shelf == "shelf":
            zs = max(0.06, 0.2 * zt)
            k = (zs / zt) * splay
            mb.box([-(xl - k), cy - (yl - 0.6 * k), zs], [xl - k, cy + (yl - 0.6 * k), zs + 0.02], "top"
                   if p.top_material != "glass" else "top")
    if p.shelf == "drawer":
        x1 = min(xl - splay - lt / 2 - 0.003, 0.32 * (2 * ax))
        dh = min(0.09, 0.14 * zt)
        _drawer(mb, p, -x1, x1, cy - yl + splay * 0.6 - lt / 2, 2 * yl * 0.75, zt, dh, orn_i)


def _apron(mb, a, b, z0, z1, t, shaped=False):
    a, b = np.asarray(a, float), np.asarray(b, float)
    v = b - a
    L = float(np.linalg.norm(v))
    ang = math.atan2(v[1], v[0])
    c = (a + b) / 2
    with mb.at(T(c[0], c[1], 0) @ Rz(ang)):
        if shaped:
            n = 11
            xs = np.linspace(-L / 2, L / 2, n)
            low = z0 + (z1 - z0) * 0.5 * np.cos(np.linspace(-math.pi / 2, math.pi / 2, n)) ** 2 * \
                (1 - 0.25 * np.cos(np.linspace(-3 * math.pi, 3 * math.pi, n)))
            pts = [(x, z) for x, z in zip(xs, low)] + [(L / 2, z1), (-L / 2, z1)]
            with mb.at(G.XZ):
                mb.prism(np.array(pts), -t / 2, t / 2, "leg")
        else:
            mb.box([-L / 2, -t / 2, z0], [L / 2, t / 2, z1], "leg")


def _cabriole(mb, top, H, lt, cy):
    ox, oy = top[0], top[1] - cy
    n = math.hypot(ox, oy) or 1.0
    ux, uy = ox / n, oy / n
    f = min(1.0, H / 0.6)
    zs = [0.0, 0.02, 0.04, max(0.12 * H, 0.08), 0.3 * H, 0.55 * H, 0.78 * H, H - 0.03, H - 0.012, H]
    for i in range(1, len(zs) - 1):
        zs[i] = min(max(zs[i], zs[i - 1] + 0.015), H - 0.012 * (len(zs) - 1 - i))
    rs = [0.0, 0.0, 0.0, -0.025 * f, -0.012 * f, 0.012 * f, 0.028 * f, 0.01 * f, 0.0, 0.0]
    scale = [0.95, 0.95, 0.9, 0.5, 0.55, 0.75, 1.05, 1.0, 1.0, 1.0]
    pts = np.array([[top[0] + ux * r, top[1] + uy * r, z] for r, z in zip(rs, zs)])
    sec = G.section("soft", 1.0)
    mb.sweep(pts, sec, "leg", scale=[[lt * s, lt * s] for s in scale], smooth=True)


def _pedestal(mb, p, W, D, cy, zt, orn_i, sc, is_round):
    double = W / max(D, 1e-6) > 1.6
    xs = [-0.3 * W, 0.3 * W] if double else [0.0]
    rc = (0.05 if not double else 0.04) * sc * (1.25 if orn_i >= 2 else 1.0)
    rf = min(0.42 * min(W, D) / (1 if not double else 1.0), 0.32)
    with mb.in_part("base"):
        for x in xs:
            with mb.at(T(x, cy, 0)):
                if orn_i == 0:
                    ft = 0.025
                    if double:
                        mb.box([-0.045, -0.4 * D, 0], [0.045, 0.4 * D, ft], "leg", chamfer=0.004)
                        prof = [(0, ft), (rc, ft), (rc, zt - 0.015), (rc * 2.2, zt - 0.015), (rc * 2.2, zt), (0, zt)]
                    else:
                        prof = [(0, 0), (rf, 0), (rf, ft), (rc, ft), (rc, zt - 0.015), (rc * 2.6, zt - 0.015),
                                (rc * 2.6, zt), (0, zt)]
                    mb.lathe(prof, "leg", segs=32)
                elif orn_i == 1 and not double:
                    prof = [(0, 0), (rf, 0), (rf, 0.01), (rf * 0.88, 0.022), (rf * 0.55, 0.06), (rc * 1.5, 0.22 * zt),
                            (rc * 1.05, 0.45 * zt), (rc, 0.7 * zt), (rc * 1.4, 0.9 * zt), (rc * 2.4, zt), (0, zt)]
                    mb.lathe(prof, "leg", segs=32)
                else:
                    zc0 = 0.09 * zt
                    prof = G.turned_profile(zt - zc0, rc * 1.25, "detailed" if orn_i >= 2 else "simple")
                    with mb.at(T(0, 0, zc0)):
                        mb.lathe(prof, "leg", segs=24)
                    mb.cyl([0, 0, zt - 0.02], rc * 2.4, 0.02, "leg", segs=24)
                    reach_x = (rf if not double else 0.12 * W)
                    reach_y = rf if not double else 0.42 * D
                    angs = (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4) if not double else \
                        (math.pi / 2, 3 * math.pi / 2)
                    for a in angs:
                        R = reach_y if double else rf
                        _foot(mb, a, rc * 1.0, zc0 + 0.1 * zt, R - 0.02, 0.035 * sc, orn_i == 3)
        if double:
            with mb.at(T(0, cy, 0)):
                mb.box([xs[0], -0.02, 0.2 * zt], [xs[1], 0.02, 0.2 * zt + 0.05], "leg", chamfer=0.003)
        if p.shelf == "shelf":
            zs = 0.3 * zt
            if double:
                mb.box([xs[0], cy - 0.3 * D, zs], [xs[1], cy + 0.3 * D, zs + 0.02], "top")
            else:
                G.slab(mb, G.ring_ellipse(0.6 * W / 2, 0.6 * D / 2, 40, 0, cy), zs, zs + 0.02, "top")
    if p.shelf == "drawer":
        x1 = 0.28 * W
        yf = cy - D / 2 + 0.04
        depth = max(0.06, D / 2 - 0.04 - rc * 2.7)
        _drawer(mb, p, -x1, x1, yf, depth, zt, min(0.09, 0.14 * zt), orn_i)


def _foot(mb, a, r0, z0, R, t, scroll):
    ca, sa = math.cos(a), math.sin(a)
    if scroll:
        rz = [(r0 * 0.5, z0), (R * 0.45, z0 * 0.75), (R * 0.8, t * 0.9), (R - 0.03, t * 0.35), (R - 0.01, t * 0.75),
              (R, t * 1.2)]
        scl = [1.0, 0.9, 0.75, 0.7, 0.65, 0.6]
    else:
        rz = [(r0 * 0.5, z0), (R * 0.4, z0 * 0.7), (R * 0.75, t * 0.9), (R - 0.01, t * 0.3), (R, t * 0.3)]
        scl = [1.0, 0.85, 0.7, 0.6, 0.6]
    pts = np.array([[r * ca, r * sa, z] for r, z in rz])
    mb.sweep(pts, G.section("soft", 1.0), "leg", scale=[[t * s, t * s] for s in scl], smooth=True)


def _trestle(mb, p, W, D, cy, zt, orn_i, sc, is_round):
    t = 0.05 * sc
    ins = 0.08 * W if W > 0.8 else 0.06 * W
    xe = W / 2 - ins - t / 2
    if is_round:
        xe = 0.55 * W / 2
    dy = D / 2 * (math.sqrt(max(0.05, 1 - (xe / (W / 2)) ** 2)) if is_round else 1.0)
    fl, cl = 0.86 * dy, 0.8 * dy
    fh = 0.055 * sc
    with mb.in_part("base"):
        for sx in (-1, 1):
            x = sx * xe

            mb.box([x - t / 2, cy - fl, 0], [x + t / 2, cy + fl, fh], "leg", chamfer=0.006 if orn_i else 0.0)
            mb.box([x - t / 2, cy - cl, zt - 0.045], [x + t / 2, cy + cl, zt], "leg", chamfer=0.004 if orn_i else 0)
            wu = min(0.32 * dy * 2, 0.22) * (1.0 if orn_i == 0 else 1.2)
            if orn_i == 0:
                mb.box([x - t / 2, cy - wu / 2, fh], [x + t / 2, cy + wu / 2, zt - 0.045], "leg")
            else:
                n = 8
                zs = np.linspace(fh, zt - 0.045, n)
                waist = 0.55 if orn_i == 1 else 0.42
                half = [wu / 2 * (waist + (1 - waist) * (2 * (k / (n - 1)) - 1) ** 2) for k in range(n)]
                pts = [(cy + hw, z) for hw, z in zip(half, zs)] + [(cy - hw, z) for hw, z in zip(half[::-1], zs[::-1])]
                with mb.at(G.YZ):
                    mb.prism(np.array(pts), x - t / 2, x + t / 2, "leg")
        zs_ = 0.3 * zt
        sh = 0.05 * sc
        ext = 0.035 if orn_i >= 2 else -t / 2 + 0.004
        mb.box([-xe - ext, cy - 0.018, zs_], [xe + ext, cy + 0.018, zs_ + sh], "leg", chamfer=0.003 if orn_i else 0)
        if orn_i >= 2:
            for sx in (-1, 1):
                mb.box([sx * (xe + t / 2 + 0.012) - 0.006, cy - 0.024, zs_ - 0.01],
                       [sx * (xe + t / 2 + 0.012) + 0.006, cy + 0.024, zs_ + sh + 0.01], "leg")
        if p.shelf == "shelf":
            mb.box([-xe + t / 2, cy - 0.32 * D, zs_ + sh], [xe - t / 2, cy + 0.32 * D, zs_ + sh + 0.02], "top")
    if p.shelf == "drawer":
        x1 = min(xe - t / 2 - 0.005, 0.3 * W)
        _drawer(mb, p, -x1, x1, cy - 0.38 * D, 0.6 * D, zt, min(0.09, 0.14 * zt), orn_i)


def _loop(mb, p, W, D, cy, zt, orn_i, sc, is_round):
    tb = 0.022
    xe = W / 2 - 0.05 - tb / 2 if not is_round else 0.55 * W / 2
    dy = D / 2 * (math.sqrt(max(0.05, 1 - (xe / (W / 2)) ** 2)) if is_round else 1.0)
    ye = dy - 0.04 - tb / 2
    rc = 0.06 if orn_i >= 1 else 0.012
    sec = G.rounded_poly(G.rect_poly(tb, tb), 0.004, 2)
    with mb.in_part("base"):
        for sx in (-1, 1):
            with mb.at(T(sx * xe, cy, 0)):
                G.sweep_loop(mb, G.loop_path(-ye, ye, tb / 2, zt - tb / 2, min(rc, 0.4 * zt)), sec, "metal")
        for sy in (-1, 1):
            mb.box([-xe, cy + sy * ye - tb / 2, zt - tb], [xe, cy + sy * ye + tb / 2, zt], "metal")
        if p.shelf == "shelf":
            zs = max(0.06, 0.2 * zt)
            for sy in (-1, 1):
                mb.box([-xe, cy + sy * ye - tb / 2, zs - tb], [xe, cy + sy * ye + tb / 2, zs], "metal")
            mb.box([-xe + tb / 2, cy - ye - tb / 2, zs], [xe - tb / 2, cy + ye + tb / 2, zs + 0.018], "top")
    if p.shelf == "drawer":
        x1 = min(xe - tb, 0.3 * W)
        _drawer(mb, p, -x1, x1, cy - ye + tb / 2, 2 * ye * 0.7, zt, min(0.08, 0.13 * zt), orn_i)


def _block(mb, p, W, D, cy, zt, orn_i, sc, is_round, force_rect):
    ib = max(0.05, 0.12 * min(W, D))
    Wb, Db = W - 2 * ib, D - 2 * ib
    shape = p.top_shape if not force_rect else "rect"
    with mb.in_part("base"):
        if p.shelf == "shelf":

            if shape == "round":
                Wb, Db = Wb / math.sqrt(2), Db / math.sqrt(2)
            t = 0.03
            for sx in (-1, 1):
                mb.box([sx * Wb / 2 - (t if sx > 0 else 0), cy - Db / 2, 0], [sx * Wb / 2 + (t if sx < 0 else 0),
                                                                             cy + Db / 2, zt], "frame", chamfer=0.003)
            mb.box([-Wb / 2 + t, cy - Db / 2, 0], [Wb / 2 - t, cy + Db / 2, t], "frame")
            mb.box([-Wb / 2 + t, cy - Db / 2, zt * 0.5], [Wb / 2 - t, cy + Db / 2, zt * 0.5 + 0.022], "frame")
            mb.box([-Wb / 2 + t, cy - Db / 2, zt - 0.022], [Wb / 2 - t, cy + Db / 2, zt], "frame")
        else:
            ring = _ring(shape, Wb, Db, cy, p.edge)
            prof = G.edge_profile(p.edge, zt) if p.edge != "rounded" else \
                [(0.0, 0.0), (0.0, zt - 0.02), (0.006, zt - 0.006), (0.012, zt)]
            if orn_i >= 2:
                ph = 0.06
                G.slab(mb, ring, 0.0, ph, "frame")
                G.slab(mb, lambda e: ring(e + 0.012), ph, zt - 0.03, "frame")
                G.slab(mb, ring, zt - 0.03, zt, "frame", G.edge_profile("soft", 0.03))
            else:
                G.slab(mb, ring, 0.0, zt, "frame", prof)
    if p.shelf == "drawer":
        x1 = 0.36 * Wb / 2 * (1 / math.sqrt(2) if shape == "round" else 1) * 2
        yf = cy - Db / 2 - 0.018 + (0.012 if orn_i >= 2 else 0.0)
        _drawer(mb, p, -x1, x1, yf, 0.03, zt - 0.03 if orn_i >= 2 else zt, min(0.1, 0.18 * zt), orn_i)


def _counter(mb, p, w, d, h, dc, ht, orn_i):
    tl = 0.035
    style = ("flat", "fluted", "shaker", "beadboard")[orn_i]
    y_f, y_b = -d / 2, -d / 2 + dc
    with mb.in_part("counter"):
        mb.box([-w / 2 + 0.015, y_f + 0.02, 0.0], [w / 2 - 0.015, y_b, h - tl], "frame")
        n = max(1, int(round((w - 0.03) / 0.6)))
        pw = (w - 0.03) / n
        for i in range(n):
            x0 = -w / 2 + 0.015 + i * pw
            cparts.front_panel(mb, x0 + 0.002, x0 + pw - 0.002, 0.06, h - tl - 0.004, y_f + 0.002, y_f + 0.02, style,
                               "front", "cane")
        mb.box([-w / 2 + 0.015, y_f + 0.02, 0.0], [w / 2 - 0.015, y_f + 0.035, 0.06], "gap")
        G.slab(mb, G.ring_poly(G.rect_poly(w, dc, 0.0, (y_f + y_b) / 2), 0.004 if p.top_shape == "rect" else 0.03, 3),
               h - tl, h, "top", G.edge_profile(p.edge, tl))
    with mb.in_part("monitor"):
        mx, my = -0.18 * w, d / 2 - 0.16
        mb.box([mx - 0.09, my - 0.07, ht], [mx + 0.09, my + 0.07, ht + 0.012], "metal")
        mb.box([mx - 0.015, my + 0.02, ht + 0.012], [mx + 0.015, my + 0.04, ht + 0.12], "metal")
        sh_ = max(0.05, min(0.3, h - ht - 0.16))
        hw = min(0.27, 0.28 * w)
        mb.box([mx - hw, my - 0.0, ht + 0.1], [mx + hw, my + 0.02, ht + 0.1 + sh_], "metal", chamfer=0.003)
        mb.box([mx - hw + 0.01, my + 0.02, ht + 0.11], [mx + hw - 0.01, my + 0.024, ht + 0.09 + sh_], "gap")


def _hutch(mb, p, w, d, h, ht):
    t = 0.03
    sd = min(0.2, 0.35 * d)
    zb = ht - 0.0005
    with mb.in_part("hutch"):
        mb.box([-w / 2, d / 2 - t, zb], [w / 2, d / 2, h - 0.018], "frame")
        for sx in (-1, 1):
            mb.box([sx * w / 2 - (t if sx > 0 else 0), d / 2 - sd, zb], [sx * w / 2 + (t if sx < 0 else 0), d / 2 - t,
                                                                        h - 0.018], "frame")
        mb.box([-w / 2, d / 2 - sd, h - 0.018], [w / 2, d / 2, h], "frame", chamfer=0.002)
