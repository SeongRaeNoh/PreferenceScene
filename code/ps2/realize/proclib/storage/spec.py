from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from ..core import materials as mt
from ..core.mesh import MeshBuilder, T
from ..core.params import spec
from ..core.tokens import TOKENS
from . import casework as cw

GV = 1
CAT = "storage"

ORN = ("plain", "simple", "detailed", "ornate")


@dataclass(frozen=True)
class Params:
    piece: Literal["case", "wall", "chest"] = "case"
    fronts: Literal["flat", "shaker", "fluted", "cane", "glass"] = "flat"
    handles: Literal["none", "bar", "knob", "cutout", "cup"] = "bar"
    support: Literal["legs", "splayed", "plinth", "bracket_feet"] = "legs"
    layout: Literal["doors", "drawers", "mixed", "open"] = "doors"
    finish: Literal["wood", "painted", "contrast"] = "wood"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    metal_finish: Literal["matte_black", "brass", "chrome", "brushed_steel", "aged_bronze"] = "matte_black"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"
    edge: Literal["crisp", "soft", "rounded"] = "crisp"


PARAMS = {
    "piece": spec(("case", "floor-standing cabinet, chest of drawers or sideboard"),
                  ("wall", "cabinet hung on the wall"), ("chest", "lidded chest"),
                  note="fixed per slot by the room's piece type (constrain returns one value); not a style choice"),
    "fronts": spec(("flat", "plain flat fronts"), ("shaker", "framed panel fronts"),
                   ("fluted", "vertical ribbed fronts"), ("cane", "woven cane panels"), ("glass", "glass doors")),
    "handles": spec(("none", "no handles, push to open"), ("bar", "long metal bar handles"),
                    ("knob", "small round knobs"), ("cutout", "finger cut-outs"), ("cup", "cup pulls"), default="bar"),
    "support": spec(("legs", "raised on legs"), ("splayed", "angled tapered legs"),
                    ("plinth", "solid base to the floor"), ("bracket_feet", "short shaped feet")),


    "layout": spec(("doors", "doors only"), ("drawers", "drawers only"), ("mixed", "doors and drawers"),
                   ("open", "shelves without doors")),
    "finish": spec(("wood", "wood finish"), ("painted", "painted, soft neutral"),
                   ("contrast", "painted body with wooden top")),
    "wood_tone": TOKENS["wood_tone"], "metal_finish": TOKENS["metal_finish"], "ornament": TOKENS["ornament"],
    "edge": TOKENS["edge"],
}


_LEGACY_NAMES = ("STYLE_DEFAULT", "BASE_DEFAULT", "STYLED_ROOMS", "CLOSED_BASES", "_piece_of", "_orn_index", "_kit",
                 "GLOSS_WHITE", "CHILD_WHITE", "PRIMARY", "CHILD_WEAVE")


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


PAINT = "#f2f0eb"


def materials(params, P, M, slot=None) -> dict:


    old = _schema_program(P)
    if old:
        from . import legacy as _L
    wood = mt.wood(P, M, params.wood_tone)
    paint = _L.paint(P, M) if old else mt.paint(M, PAINT, 0.45)
    metal = mt.metal(M, params.metal_finish)
    body = {"wood": wood, "painted": paint, "contrast": paint}[params.finish]
    top = {"wood": wood, "painted": paint, "contrast": wood}[params.finish]
    leg = paint if params.finish == "painted" else wood
    front = body
    cane = mt.cane(P, M)
    if old:
        body, top, front, leg, cane = _L.finish(P, M, slot, metal, body, top, front, leg, cane)
    return {"frame": body, "top": top, "front": front, "leg": leg, "handle": dict(metal), "metal": dict(metal),
            "gap": mt.gap(), "glass": mt.glass(M), "cane": cane}


TOP_OVER = {"plain": 0.0, "simple": 0.006, "detailed": 0.015, "ornate": 0.02}


def _opt(params, **kw):
    kw.setdefault("handle", params.handles)
    return cw.CaseOpt(style=params.fronts, ornament=params.ornament, edge=params.edge, **kw)


def _post_frame(mb, params, w, d, h, tall):
    pt = 0.035
    top_t = 0.03
    lk = cw.leg_kind(params.ornament, params.edge)
    xs = [-w / 2 + pt / 2, w / 2 - pt / 2]
    if w > 1.4:
        xs.insert(1, 0.0)
    k = 0
    for x in xs:
        for y in (-d / 2 + pt / 2, d / 2 - pt / 2):
            with mb.in_part(f"post{k}"):
                if lk in ("round", "round_tapered", "turned"):
                    mb.cyl([x, y, 0.0], pt / 2, h - top_t, "leg", segs=14)
                else:
                    mb.box([x - pt / 2, y - pt / 2, 0], [x + pt / 2, y + pt / 2, h - top_t], "leg")
            k += 1
    with mb.in_part("case_top"):
        cw.board(mb, [-w / 2, -d / 2, h - top_t], [w / 2, d / 2, h], "top", params.edge)
    n = max(1, int(round((h - 0.1) / 0.36))) if tall else (2 if h > 0.55 else 1)
    zs = [0.1 + (h - top_t - 0.1) * i / n for i in range(n)]

    with mb.in_part("case_rails"):
        for z in [h - top_t - 0.07] + [z - 0.07 for z in zs]:
            for a, b in zip(xs[:-1], xs[1:]):
                mb.box([a + pt / 2, d / 2 - 0.016, max(0.0, z)], [b - pt / 2, d / 2, max(0.0, z) + 0.07], "leg")
    round_posts = lk in ("round", "round_tapered", "turned")
    xe = w / 2 - (pt / 2 if round_posts else pt)
    with mb.in_part("case_body"):
        for z in zs:

            mb.box([-xe, -d / 2 + pt, z], [xe, d / 2 - pt, z + 0.028], "top")


def _chest(mb, params, w, d, h, z0):
    hp = cw.HANDLE_PROJ[params.handles]
    ov = 0.012
    lid_h = {"crisp": 0.05, "soft": 0.075, "rounded": 0.11}[params.edge]
    nseg = {"crisp": 4, "soft": 8, "rounded": 12}[params.edge]
    yfront = -d / 2 + max(hp, ov)
    bw = w - 2 * ov
    t = 0.02
    zl = h - lid_h
    with mb.in_part("chest_body"):
        mb.box([-bw / 2, yfront + t, z0], [-bw / 2 + t, d / 2, zl], "frame")
        mb.box([bw / 2 - t, yfront + t, z0], [bw / 2, d / 2, zl], "frame")
        mb.box([-bw / 2 + t, d / 2 - t, z0], [bw / 2 - t, d / 2, zl], "frame")
        mb.box([-bw / 2 + t, yfront + t, z0], [bw / 2 - t, d / 2 - t, z0 + t], "frame")
    n = 2 if bw > 0.8 else 1
    opt = _opt(params)
    for j in range(n):
        x0 = -bw / 2 + bw * j / n + (0.0015 if j else 0)
        x1 = -bw / 2 + bw * (j + 1) / n - (0.0015 if j < n - 1 else 0)
        with mb.in_part(f"chest_front{j}"):
            cw.front(mb, x0, x1, z0, zl, yfront, yfront + t, params.fronts, opt, "door", 0,
                     notch=(params.handles == "cutout"))
    if n == 2:
        with mb.in_part("chest_gap"):
            mb.box([-0.0015, yfront + 0.004, z0 + 0.002], [0.0015, yfront + t, zl - 0.002], "gap")


    ly0 = -d / 2 + max(hp, ov) - ov
    cy, ry = (ly0 + d / 2) / 2, (d / 2 - ly0) / 2
    ang = np.linspace(0, math.pi, nseg + 1)
    with mb.in_part("chest_lid"):
        prof = [(cy + (ry - 0.004) * math.cos(a), zl + (lid_h - 0.004) * math.sin(a)) for a in ang]
        cw.prism_yz(mb, prof, -w / 2, w / 2, "frame")
        prof2 = [(cy + ry * math.cos(a), zl + lid_h * math.sin(a)) for a in ang]
        for sx in (-0.3, 0.3):
            cw.prism_yz(mb, prof2, sx * w - 0.02, sx * w + 0.02, "metal")
    if params.handles not in ("none", "cutout"):
        with mb.in_part("chest_front0"):
            cw.handle(mb, params.handles, "drawer", -0.12, 0.12, zl - 0.12, zl, yfront, "handle", 0)


def mesh(params, dims, seed):
    w, d, h = (float(x) for x in dims)
    mb = MeshBuilder()
    tall = h > 1.4
    small = w < 0.62
    piece = params.piece
    hp = cw.HANDLE_PROJ["none" if params.layout == "open" else params.handles]
    if piece == "wall":
        sup_h = 0.0
    else:
        sup_h = cw.support_height(params.support, h, tall)
    if piece == "chest":
        _base(mb, params, w - 0.024, d, sup_h, y_front=-d / 2 + max(hp, 0.012), y_back=d / 2)
        _chest(mb, params, w, d, h, sup_h)
        return mb.build()
    if piece == "case" and params.layout == "open" and params.support == "legs":
        _post_frame(mb, params, w, d, h, tall)
        return mb.build()
    crown_h = cw.crown_height(params.ornament) if (tall and piece == "case") else 0.0
    cov = cw.crown_over(params.ornament) if crown_h > 0 else 0.0
    wc, dc = w - 2 * cov, d - cov
    yc = cov / 2
    hc = h - crown_h - sup_h
    ov_top = 0.0 if tall else TOP_OVER[params.ornament]
    opt = _opt(params, handle=("none" if params.layout == "open" else params.handles), top_over=ov_top, top=not tall, top_t=0.026 if params.ornament in ("detailed", "ornate")
               else 0.022)
    door = "glass" if params.fronts == "glass" else "door"
    carc_w = wc - 2 * ov_top
    zb_open = sup_h
    z_top_body = sup_h + hc - (opt.top_t if opt.top else 0.0)
    cells = cw.layout_cells(params.layout, wc, zb_open, z_top_body, tall, small, door)
    if piece != "wall":
        yf = -dc / 2 + max(hp, ov_top)
        _base(mb, params, carc_w, d, sup_h, y_front=yc + yf, y_back=d / 2)
    with mb.at(T(0, yc, 0)):
        cw.case(mb, wc, dc, hc, cells, z0=sup_h, opt=opt, prefix="case", handle_z=1.0 if tall else None)
    if crown_h > 0:
        cw.crown(mb, w, d, h - crown_h, params.ornament, "frame", "case")
    return mb.build()


def _base(mb, params, w, d, sup_h, y_front, y_back):
    if sup_h <= 0:
        return
    sd = y_back - y_front
    with mb.at(T(0, (y_front + y_back) / 2, 0)):
        cw.support(mb, params.support, w, sd, sup_h, ornament=params.ornament, edge=params.edge, prefix="base",
                   leg_role="leg", body_role="frame")


def check_kwargs(params, dims):
    w, d, h = dims
    contact = "wall" if params.piece == "wall" else "floor"
    return dict(contact=contact, wall_backed=True, allowed=(("base_leg*", "case_body"), ("base_leg*", "chest_body")),
                exempt=(),
                inner=(["case_front*", "chest_front*"], ([-w / 2, -d / 2, 0.0], [w / 2, d / 2, h])))
