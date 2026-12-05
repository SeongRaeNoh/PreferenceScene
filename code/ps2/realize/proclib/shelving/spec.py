from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from ..core import materials as mt
from ..core.mesh import MeshBuilder, Rz, T
from ..core.params import spec
from ..core.rng import rng
from ..core.tokens import TOKENS
from ..storage import casework as cw
from . import fill as F

GV = 2
CAT = "shelving"
ORN = ("plain", "simple", "detailed", "ornate")


@dataclass(frozen=True)
class Params:
    piece: Literal["bookcase", "builtin", "wall", "stack", "cubby", "ladder"] = "bookcase"
    contents: Literal["books", "baskets", "towels"] = "books"
    lights: Literal["none", "strip"] = "none"
    frame: Literal["open", "backed", "cabinet_base", "arched"] = "backed"
    sides: Literal["panels", "posts"] = "panels"
    trim: Literal["plain", "moulding", "metal_edge"] = "plain"
    shelf_thickness: Literal["thin", "medium", "chunky"] = "medium"
    fill: Literal["sparse", "styled", "full"] = "full"
    book_palette: Literal["muted", "colourful", "white", "leather"] = "muted"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    metal_finish: Literal["matte_black", "brass", "chrome", "brushed_steel", "aged_bronze"] = "matte_black"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"
    edge: Literal["crisp", "soft", "rounded"] = "crisp"


PARAMS = {
    "piece": spec(("bookcase", "freestanding bookcase or shelf unit"), ("builtin", "floor-to-ceiling built-in wall"),
                  ("wall", "shelves fixed to the wall"), ("stack", "double-sided low book stack"),
                  ("cubby", "grid of square cubbies"), ("ladder", "library ladder"),
                  note="fixed per slot by the room's piece type (constrain returns one value); not a style choice"),
    "contents": spec(("books", "books"), ("baskets", "baskets and fabric boxes"),
                     ("towels", "folded towels and bottles"),
                     note="fixed per slot by the room (children's storage, bathroom shelves); not a style choice"),


    "lights": spec(("none", "no shelf lights"), ("strip", "light strips under the shelves"),
                   note="2 values; fixed per slot by the room's lighting (the library kit's lit shelves); not for Jev"),
    "frame": spec(("open", "open frame, no back"), ("backed", "solid back panel"),
                  ("cabinet_base", "doors below, shelves without doors above"), ("arched", "arched openings"),
                  default="backed"),
    "sides": spec(("panels", "solid wooden side panels"), ("posts", "slim metal corner posts"),
                  note="2 values: the two side constructions of the kits (wood panels; Industrial steel posts)"),
    "trim": spec(("plain", "plain top and base"), ("moulding", "wooden crown and base mouldings"),
                 ("metal_edge", "thin metal edging and a stepped top")),
    "shelf_thickness": spec(("thin", "thin shelves"), ("medium", "standard shelves"), ("chunky", "thick shelves"),
                            ordered=True, axis="thin -> thick", default="medium"),
    "fill": spec(("sparse", "a few books and objects"), ("styled", "books mixed with vases and boxes"),
                 ("full", "packed with books"), ordered=True, axis="sparse -> full", default="full"),
    "book_palette": spec(("muted", "muted, faded spines"), ("colourful", "bright mixed spines"),
                         ("white", "white and cream spines"), ("leather", "old leather-bound books")),
    "wood_tone": TOKENS["wood_tone"], "metal_finish": TOKENS["metal_finish"], "ornament": TOKENS["ornament"],
    "edge": TOKENS["edge"],
}

TB = {"thin": 0.018, "medium": 0.025, "chunky": 0.04}
TS = {"thin": 0.018, "medium": 0.022, "chunky": 0.03}
PT = {"thin": 0.02, "medium": 0.025, "chunky": 0.032}


_LEGACY_NAMES = ("STYLED_ROOMS", "WALL_BASES", "STORAGE_SOLUTION_BASES", "_piece_of", "_contents_of",
                 "_storage_piece", "_kit_lit", "PRIMARY", "CHILD_WEAVE")


def __getattr__(name):
    if name in _LEGACY_NAMES:
        from . import legacy as _L
        return getattr(_L, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _schema_program(P) -> bool:
    return getattr(P, "specs", None) is None


def default_for(slot) -> dict:
    from . import legacy as _L
    return _L.default_for(slot)


def constrain(room, plan, slot=None) -> dict:
    from . import legacy as _L
    return _L.constrain(room, plan, slot)


def dims(params, envelope):
    return tuple(float(x) for x in envelope)


PALETTE = {
    "books": {"muted": ["#7a5a4a", "#5f6f73", "#8a8466", "#e8dfcc"],
              "colourful": ["#b5352c", "#2a5fa8", "#e0a420", "#f1ead8"],
              "white": ["#f2efe6", "#ddd2bc", "#c9bfae", "#e9e0cb"],
              "leather": ["#5a2a1c", "#3b2a1e", "#2f3b2a", "#d9c9a3"]},
    "baskets": {"muted": ["#8a8f96", "#b9ad97", "#6f7d74", "#e8e4dc"],
                "colourful": ["#5e9c8f", "#d4a73c", "#d9776a", "#e8e4dc"],
                "white": ["#f2f0ea", "#e4ddd0", "#d6d0c4", "#e8e4dc"],
                "leather": ["#6b4a33", "#8a6a4b", "#4a3424", "#e8e4dc"]},
    "towels": {"muted": ["#f4f2ec", "#9fb4c0", "#e8dccb", "#f4f2ec"],
               "colourful": ["#d9776a", "#5e9c8f", "#e0b84a", "#f4f2ec"],
               "white": ["#f7f6f2", "#efece4", "#e6e1d6", "#f7f6f2"],
               "leather": ["#8a6a4b", "#b89a76", "#5a4636", "#f4f2ec"]},
}


BOOK_EXTRA = {"muted": ["#9b7b62", "#4d5a5e", "#a39a7e"], "colourful": ["#3c8a4e", "#7a3f8f", "#d8632a"],
              "white": ["#e6e1d3", "#cfc4ad", "#f6f3ea"], "leather": ["#6e3b22", "#4a3a28", "#7a5a32"]}


def swatch_cols(contents, palette):
    c = PALETTE[contents][palette]
    extra = BOOK_EXTRA[palette] if contents == "books" else c[:3]
    return list(c[:3]) + list(extra) + [c[3]]


GLAZE = {"muted": "#7f9a86", "colourful": "#b5482f", "white": "#efe7d6", "leather": "#3c3a38"}
LED = {"rgb": [1.0, 0.86, 0.66], "emit": 22.0, "rough": 0.4}


def materials(params, P, M, slot=None) -> dict:
    wood = mt.wood(P, M, params.wood_tone)
    frame = top = wood
    if _schema_program(P):


        from . import legacy as _L
        frame, top = _L.frame_top(params, P, M, slot, wood)
    metal = mt.metal(M, params.metal_finish)
    cols = PALETTE[params.contents][params.book_palette]
    led = dict(LED)
    kmats = (((slot.kit if slot is not None else None) or {}).get("proc") or {}).get("mats") or {}
    for m in kmats.values():
        if m and float(m.get("emit") or 0) > 0:
            led = dict(m)
            break
    else:
        from ...build import cct_rgb
        led["emit_rgb"] = list(cct_rgb(2900))
    out = {"frame": frame, "top": top, "leg": dict(metal), "metal": dict(metal), "front": frame,
           "handle": dict(metal), "gap": mt.gap(), "glass": mt.glass(M),
           "pattern": mt.pattern("swatch", swatch_cols(params.contents, params.book_palette), tile=(1.0, 1.0),
                                 rough=0.7),
           "stone": mt.ceramic(M, GLAZE[params.book_palette]),
           "cane": {"acg": "acg:Wicker005", "tile": [0.2, 0.2], "rough": 0.8}}
    if params.lights == "strip":


        out["emit"] = led
    return out


class _Stats:
    def __init__(self):
        self.comp = []
        self.items = []

    def add(self, mode, used, items):
        self.comp.append((mode, float(used)))
        self.items += items


def _fill(mb, r, st, p, x0, x1, ya, yb, z0, H, part, level=0, exact_h=None, single=False):
    with mb.in_part(part):
        if p.contents == "baskets":
            used, items = F.fill_baskets(mb, r, x0, x1, ya, yb, z0, H, p.fill, exact_h, single)
        elif p.contents == "towels":
            used, items = F.fill_towels(mb, r, x0, x1, ya, yb, z0, H, p.fill, level, exact_h)
        else:
            used, items = F.fill_books(mb, r, x0, x1, ya, yb, z0, H, p.fill, exact_h)
    st.add(p.fill, used, items)


def _post(mb, x, y, z0, z1, pt, round_, part):
    with mb.in_part(part):
        if round_:
            mb.cyl([x, y, z0], pt / 2, z1 - z0, "leg", segs=14)
        else:
            mb.box([x - pt / 2, y - pt / 2, z0], [x + pt / 2, y + pt / 2, z1], "leg")


def _arch(mb, xa, xb, yF, z_top, ha):
    xm, hw = (xa + xb) / 2, (xb - xa) / 2
    rise = ha * 0.82
    pts = [(xa, z_top), (xa, z_top - ha)]
    pts += [(xm - hw * math.cos(a), z_top - ha + rise * math.sin(a)) for a in [i * math.pi / 12 for i in range(1, 12)]]
    pts += [(xb, z_top - ha), (xb, z_top)]
    cw.prism_xz(mb, pts, yF, yF + 0.02, "frame")


def _shelf_case(mb, p, w, d, h, r, st, nbays, double=False):
    tb, ts, pt = TB[p.shelf_thickness], TS[p.shelf_thickness], PT[p.shelf_thickness]
    posts = p.sides == "posts"
    round_posts = posts and p.edge != "crisp"
    orn = p.ornament
    trim = p.trim if not (p.trim == "moulding" and orn == "plain") else "plain"
    cov = cw.crown_over(orn) if trim == "moulding" else 0.0
    ch = cw.crown_height(orn) if trim == "moulding" else (0.035 if trim == "metal_edge" else 0.0)
    me = 0.003 if trim == "metal_edge" else 0.0
    base_h = 0.0 if posts else (0.09 if trim == "moulding" else 0.06)
    wc = w - 2 * cov
    yF = -d / 2 + cov + me
    yB = (d / 2 - cov - me) if double else d / 2
    top_z = h - ch
    backed = p.frame != "open" or double
    bt = 0.008
    yBi = (yB - bt) if backed and not double else yB
    if double:
        yBi = yB
    xs = [-wc / 2 + wc * k / nbays for k in range(nbays + 1)]

    with mb.in_part("case_body"):
        cw.board(mb, [-wc / 2, yF, top_z - tb], [wc / 2, yB, top_z], "frame", p.edge)
    z_bot = 0.07 if posts else base_h
    if posts:
        e = pt / 2 if round_posts else pt
        k = 0
        for x in xs:
            xx = min(max(x, -wc / 2 + pt / 2), wc / 2 - pt / 2)
            for y in (yF + pt / 2, yB - pt / 2):
                _post(mb, xx, y, 0.0, top_z - tb, pt, round_posts, f"post{k}")
                k += 1
        bx0, bx1, by0, by1 = -wc / 2 + e, wc / 2 - e, yF + pt, yB - pt
        if backed and not double:
            with mb.in_part("case_back"):
                for j in range(nbays):
                    a = xs[j] + (pt if j == 0 else pt / 2)
                    b = xs[j + 1] - (pt if j == nbays - 1 else pt / 2)
                    mb.box([a, yB - bt, 0.0], [b, yB, top_z - tb], "frame")
        if double:
            with mb.in_part("case_body"):
                mb.box([bx0, -0.004, z_bot + tb], [bx1, 0.004, top_z - tb], "frame")
        bays = [(max(xs[j], bx0), min(xs[j + 1], bx1)) for j in range(nbays)]
        if nbays > 1:
            bays = [(a + (0 if j == 0 else pt / 2), b - (0 if j == nbays - 1 else pt / 2))
                    for j, (a, b) in enumerate(bays)]
        board_x = (bx0, bx1)
        ya_in, yb_in = by0, by1
    else:
        with mb.in_part("case_body"):
            zs0 = base_h if trim == "moulding" else 0.0
            mb.box([-wc / 2, yF, zs0], [-wc / 2 + ts, yB, top_z - tb], "frame")
            mb.box([wc / 2 - ts, yF, zs0], [wc / 2, yB, top_z - tb], "frame")
            mb.box([-wc / 2 + ts, yF, base_h], [wc / 2 - ts, yB, base_h + tb], "frame")
            if backed and not double:
                mb.box([-wc / 2 + ts, yB - bt, base_h + tb], [wc / 2 - ts, yB, top_z - tb], "frame")
            if double:
                mb.box([-wc / 2 + ts, -0.004, base_h + tb], [wc / 2 - ts, 0.004, top_z - tb], "frame")
            for x in xs[1:-1]:
                mb.box([x - ts / 2, yF, base_h + tb], [x + ts / 2, yBi if not double else yB, top_z - tb], "frame")
        with mb.in_part("base_plinth"):
            if trim == "moulding":
                mb.box([-wc / 2, yF, 0.0], [wc / 2, yB, base_h * 0.8], "frame")
                mb.box([-wc / 2 + 0.006, yF + 0.006, base_h * 0.8], [wc / 2 - 0.006, yB - (0.006 if double else 0),
                                                                     base_h], "frame", chamfer=0.004)
            else:
                mb.box([-wc / 2 + ts, yF + 0.02, 0.0], [wc / 2 - ts, yB - (0.02 if double else 0.0), base_h], "frame")
        bays = [(xs[j] + (ts if j == 0 else ts / 2), xs[j + 1] - (ts if j == nbays - 1 else ts / 2))
                for j in range(nbays)]
        board_x = None
        ya_in, yb_in = yF, yBi

    if trim == "moulding" and ch > 0:
        cw.crown(mb, w, d if not double else d, top_z, orn, "frame", "case", back_y=d / 2)
    elif trim == "metal_edge":
        with mb.in_part("case_body"):
            mb.box([-wc / 2 + 0.03, yF + 0.03, top_z], [wc / 2 - 0.03, yB - (0.03 if double else 0), h], "frame",
                   chamfer=0.003)
        with mb.in_part("trim"):
            mb.box([-wc / 2, yF - me, top_z - tb], [wc / 2, yF, top_z], "metal")
            if not posts:
                for sx in (-1, 1):
                    x0 = -wc / 2 if sx < 0 else wc / 2 - ts
                    mb.box([x0, yF - me, 0.0 if trim != "moulding" else base_h], [x0 + ts, yF, top_z - tb], "metal")

    zi0 = z_bot + tb
    zi1 = top_z - tb
    cab = p.frame == "cabinet_base"
    if posts:
        with mb.in_part("case_body"):
            mb.box([board_x[0], ya_in, z_bot], [board_x[1], yb_in, z_bot + tb], "top")
    if cab:
        zc = zi0 + min(0.75, 0.4 * (zi1 - zi0))
        hp = cw.HANDLE_PROJ["knob"]
        with mb.in_part("case_body"):
            if posts:
                mb.box([board_x[0], ya_in, zc], [board_x[1], yb_in, zc + tb], "top")
            else:
                mb.box([-wc / 2 + ts, yF, zc], [wc / 2 - ts, yBi, zc + tb], "top")
        for j, (a, b) in enumerate(bays):
            nd = 2 if b - a > 0.55 else 1
            with mb.in_part(f"cab_gap{j}"):
                mb.box([a, ya_in + hp + 0.019, zi0], [b, ya_in + hp + 0.021, zc], "gap")
            for q in range(nd):
                xa = a + (b - a) * q / nd + cw.REVEAL / 2
                xb = a + (b - a) * (q + 1) / nd - cw.REVEAL / 2
                side = (1 if q == 0 else -1) if nd == 2 else 1
                with mb.in_part(f"cab_front{j}_{q}"):
                    opt = cw.CaseOpt(style="flat" if orn == "plain" else "shaker", handle="knob", ornament=orn,
                                     edge=p.edge, front_role="front")
                    cw.front(mb, xa, xb, zi0 + cw.REVEAL / 2, zc - cw.REVEAL / 2, ya_in + hp, ya_in + hp + 0.019,
                             opt.style, opt, "door", side)
                    cw.handle(mb, "knob", "door", xa, xb, zi0, zc, ya_in + hp, "handle", side)
        zo0 = zc + tb
    else:
        zo0 = zi0
    H_open = zi1 - zo0
    n = max(2, int(round((h - ch) / 0.36))) if p.piece != "stack" else max(2, int(round(H_open / 0.32)))
    if cab:
        n = max(1, int(round(H_open / 0.34)))
    s = (H_open - (n - 1) * tb) / n
    levels = [zo0 + k * (s + tb) for k in range(n)]
    with mb.in_part("case_body"):
        for k in range(1, n):
            z = levels[k] - tb
            if posts:
                mb.box([board_x[0], ya_in, z], [board_x[1], yb_in, z + tb], "top")
            else:
                for (a, b) in bays:
                    cw.board(mb, [a, ya_in, z], [b, yb_in, z + tb], "top", p.edge if p.edge != "rounded" else "soft")
    if not backed:
        with mb.in_part("case_body"):
            for zt in [levels[k] - tb for k in range(1, n)] + [zi1]:
                for j, (a, b) in enumerate(bays):
                    if posts:
                        a = xs[j] + (pt if j == 0 else pt / 2)
                        b = xs[j + 1] - (pt if j == nbays - 1 else pt / 2)
                    mb.box([a, yB - 0.016, zt - 0.05], [b, yB, zt], "frame" if not posts else "leg")
    arch_h = 0.0
    if p.frame == "arched":
        with mb.in_part("case_body"):
            for (a, b) in bays:
                ha = min(0.55 * s, 0.4 * (b - a))
                arch_h = ha
                _arch(mb, a, b, ya_in, zi1, ha)
                if double:
                    with mb.at(Rz(math.pi)):
                        _arch(mb, -b, -a, ya_in, zi1, ha)
    if p.lights == "strip":
        L_unit = (w - 0.07) / nbays if p.piece != "builtin" else (w / nbays - 0.074)
        with mb.in_part("lights"):
            for (a, b) in bays:
                Ls = min(L_unit, b - a - 0.004)
                xm = (a + b) / 2
                for k in range(n):
                    zt = (levels[k] + s) if k < n - 1 else zi1
                    if k == n - 1 and arch_h > 0:
                        continue
                    mb.box([xm - Ls / 2, ya_in + 0.018, zt - 0.008], [xm + Ls / 2, ya_in + 0.032, zt], "emit")
                    if double:
                        mb.box([xm - Ls / 2, -ya_in - 0.032, zt - 0.008], [xm + Ls / 2, -ya_in - 0.018, zt], "emit")

    y_back_in = (-0.004 if double else yb_in)
    for j, (a, b) in enumerate(bays):
        for k in range(n):
            H = s - (arch_h if (k == n - 1 and arch_h > 0) else 0.0) - (0.01 if p.lights == "strip" else 0.0)
            _fill(mb, r, st, p, a + 0.003, b - 0.003, ya_in, y_back_in, levels[k], H, f"fill_b{j}_r{k}", level=k)
            if double:
                with mb.at(Rz(math.pi)):
                    _fill(mb, r, st, p, -b + 0.003, -a - 0.003, ya_in, y_back_in, levels[k], H,
                          f"fill_b{j}_r{k}_back", level=k)


def _wall(mb, p, w, d, h, r, st):
    tb = TB[p.shelf_thickness]
    backed = p.frame == "backed"
    me = 0.003 if p.trim == "metal_edge" else 0.0
    bh = 0.0 if backed else 0.05
    n = max(1, int(round(h / 0.36)))
    s = (h - bh) / n
    yF = -d / 2 + me
    yB = d / 2 - (0.012 if backed else 0.0)
    if backed:
        with mb.in_part("case_back"):
            mb.box([-w / 2, d / 2 - 0.012, 0.0], [w / 2, d / 2, h], "frame")
    for k in range(n):
        z = bh + k * s
        with mb.in_part(f"board{k}"):
            cw.board(mb, [-w / 2, yF, z], [w / 2, yB, z + tb], "top", p.edge)
            if me:
                mb.box([-w / 2, yF - me, z], [w / 2, yF, z + tb], "metal")
        if not backed:
            with mb.in_part(f"brackets{k}"):
                mb.box([-w / 2 + 0.01, d / 2 - 0.012, z - 0.045], [w / 2 - 0.01, d / 2, z], "frame")
                for sx in (-1, 1):
                    x = sx * (w / 2 - min(0.15, w * 0.2))
                    mb.box([x - 0.008, d / 2 - 0.004, z - bh], [x + 0.008, d / 2, z], "metal")
                    mb.box([x - 0.008, d / 2 - 0.004 - 0.6 * d, z - 0.004], [x + 0.008, d / 2 - 0.004, z], "metal")
                    mb.box([x - 0.003, d / 2 - 0.004 - 0.45 * d, z - bh + 0.006], [x + 0.003, d / 2 - 0.004, z - 0.004],
                           "metal")
        top = z + tb
        last = k == n - 1
        H = (h - top) if last else s - tb
        if p.lights == "strip" and k < n - 1:
            with mb.in_part(f"board{k + 1}"):
                zt = bh + (k + 1) * s
                mb.box([-(w - 0.08) / 2, yF + 0.018, zt - 0.008], [(w - 0.08) / 2, yF + 0.032, zt], "emit")
            H -= 0.01
        _fill(mb, r, st, p, -w / 2 + 0.01, w / 2 - 0.01, yF, yB, top, H, f"fill_r{k}", level=k,
              exact_h=(h - top) if (last and not backed) else None)


def _cubby(mb, p, w, d, h, r, st):
    tb = TB[p.shelf_thickness]
    m = max(1, int(round(w / 0.34)))
    n = max(1, int(round(h / 0.34)))
    backed = p.frame == "backed"
    yB = d / 2
    yBi = yB - 0.008 if backed else yB
    cwid = (w - (m + 1) * tb) / m
    chh = (h - (n + 1) * tb) / n
    with mb.in_part("case_body"):
        for i in range(m + 1):
            x = -w / 2 + i * (cwid + tb)
            mb.box([x, -d / 2, 0.0], [x + tb, yB, h], "frame", chamfer=0.002 if p.edge != "crisp" else 0)
        for i in range(m):
            x0 = -w / 2 + tb + i * (cwid + tb)
            for k in range(n + 1):
                z = k * (chh + tb)
                mb.box([x0, -d / 2, z], [x0 + cwid, yBi, z + tb], "top")
            if backed:
                mb.box([x0, yBi, tb], [x0 + cwid, yB, h - tb], "frame")
    for i in range(m):
        x0 = -w / 2 + tb + i * (cwid + tb)
        for k in range(n):
            z = tb + k * (chh + tb)
            _fill(mb, r, st, p, x0 + 0.003, x0 + cwid - 0.003, -d / 2, yBi, z, chh, f"fill_c{i}_r{k}", level=k,
                  single=True)


def _ladder(mb, p, w, d, h):
    rw = {"thin": 0.03, "medium": 0.036, "chunky": 0.046}[p.shelf_thickness]
    rd = min(0.05, d - 0.02)
    hook = 0.03
    rr = {"thin": 0.013, "medium": 0.016, "chunky": 0.02}[p.shelf_thickness]
    for i, sx in enumerate((-1, 1)):
        with mb.in_part(f"rail{i}"):
            x = sx * (w / 2 - rw / 2)
            cw.board(mb, [x - rw / 2, -d / 2, 0.0], [x + rw / 2, -d / 2 + rd, h], "frame", p.edge)
    with mb.in_part("hook"):
        mb.box([-w / 2, -d / 2 + rd, h - hook], [w / 2, d / 2, h], "metal")
    xi = w / 2 - rw
    yc = -d / 2 + rd / 2
    with mb.in_part("rungs"):
        z = 0.3
        while z < h - 0.25:
            if p.ornament in ("detailed", "ornate"):
                prof = [(0, 0), (rr, 0), (rr * 0.8, 0.15 * 2 * xi), (rr * 1.15, 0.5 * 2 * xi), (rr * 0.8, 0.85 * 2 * xi),
                        (rr, 2 * xi), (0, 2 * xi)]
                from ..core.mesh import Ry
                with mb.at(T(-xi, yc, z) @ Ry(math.pi / 2)):
                    mb.lathe(prof, "frame", segs=12)
            else:
                mb.tube([-xi, yc, z], [xi, yc, z], rr, None, "frame", segs=12)
            z += 0.3


def mesh(params, dims, seed):
    w, d, h = (float(x) for x in dims)
    r = rng(CAT, seed)
    mb = MeshBuilder()
    st = _Stats()
    piece = params.piece
    if piece == "ladder":
        _ladder(mb, params, w, d, h)
    elif piece == "wall":
        _wall(mb, params, w, d, h, r, st)
    elif piece == "cubby":
        _cubby(mb, params, w, d, h, r, st)
    elif piece == "builtin":
        _shelf_case(mb, params, w, d, h, r, st, max(1, int(round(w / 0.98))))
    elif piece == "stack":
        _shelf_case(mb, params, w, d, h, r, st, max(1, int(round(w / 0.9))), double=True)
    else:
        _shelf_case(mb, params, w, d, h, r, st, max(1, int(round(w / 0.9))))
    md = mb.build()
    md.meta["fill"] = {"compartments": st.comp, "n_items": len(st.items)}
    md.meta["items"] = st.items
    return md


def check_kwargs(params, dims):
    w, d, h = dims
    wall_backed = params.piece not in ("stack", "ladder")
    contact = "wall" if params.piece == "wall" else "floor"
    return dict(contact=contact, wall_backed=wall_backed, allowed=(("base_leg*", "case_body"),), exempt=(),
                inner=(["cab_front*"], ([-w / 2, -d / 2, 0.0], [w / 2, d / 2, h])))
