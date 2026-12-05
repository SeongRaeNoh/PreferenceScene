from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from ..core import materials as mt
from ..core import parts as cparts
from ..core.mesh import MeshBuilder, Rx, Rz, T, circle
from ..core.params import spec
from ..core.tokens import TOKENS, constrain_tokens
from . import _geo as G

GV = 2
CAT = "chairs"

STYLE_ROOMS = ("living_room", "library", "waiting_room")


UPH_SLOTS = {("waiting_room", "chair"), ("waiting_room", "staff_chair"), ("library", "chair"),
             ("library", "carrel_chair"), ("library", "desk_chair")}
STOOL_TYPES = ("stool",)


@dataclass(frozen=True)
class Params:
    back: Literal["spindle", "ladder", "shell", "padded", "cane", "none"] = "spindle"
    seat: Literal["wood", "pad", "padded", "woven"] = "pad"
    legs: Literal["tapered", "turned", "tube", "sled", "star"] = "tapered"
    arms: Literal["none", "open", "closed"] = "none"
    seat_height: Literal["low", "standard", "high"] = "standard"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    metal_finish: Literal["matte_black", "brass", "chrome", "brushed_steel", "aged_bronze"] = "matte_black"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"
    edge: Literal["crisp", "soft", "rounded"] = "crisp"


PARAMS = {
    "back": spec(("spindle", "thin vertical spindles"), ("ladder", "horizontal slats"),
                 ("shell", "one-piece moulded shell"), ("padded", "padded back"), ("cane", "woven cane panel"),
                 ("none", "backless"), note="6 values (§5.3); none only for stools"),
    "seat": spec(("wood", "bare wood seat"), ("pad", "loose seat pad"), ("padded", "fully padded seat"),
                 ("woven", "woven cord seat"), default="pad", note="upholstery owns the pad and padded colour"),
    "legs": spec(("tapered", "tapered wood legs"), ("turned", "turned, rounded wood legs"),
                 ("tube", "thin metal tube legs"), ("sled", "metal sled base"), ("star", "swivel star base")),
    "arms": spec(("none", "no arms"), ("open", "open arms"), ("closed", "solid side arms")),
    "seat_height": spec(("low", "low seat, child size"), ("standard", "standard chair seat height"),
                        ("high", "counter-height stool seat"), ordered=True, axis="low -> high", default="standard",
                        note="fixed by the slot (kids chair low, kitchen stool high, others standard); not a Jev "
                             "choice. mesh() has no slot, so the piece form must travel in the parameters"),
    "wood_tone": TOKENS["wood_tone"], "metal_finish": TOKENS["metal_finish"], "ornament": TOKENS["ornament"],
    "edge": TOKENS["edge"],
}

ORN = ("plain", "simple", "detailed", "ornate")
_LEGACY_NAMES = ("BACK_STYLE",)


def __getattr__(name):
    if name in _LEGACY_NAMES:
        from . import legacy as _L
        return getattr(_L, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _kit(slot):
    try:
        return (slot.kit or {}).get("proc", {})
    except AttributeError:
        return {}


def default_for(slot) -> dict:
    room, typ, base = slot.room, slot.typ, slot.base
    style = (slot.plan or {}).get("furniture_style")
    d = {}
    if typ == "office_chair":
        d = dict(back="padded", seat="padded", legs="star", arms="open")
    elif typ in STOOL_TYPES:
        d = dict(back="none", seat="padded", legs="turned", arms="none") if base == "piano_stool" else \
            dict(back="ladder", seat="wood", legs="tapered", arms="none", seat_height="high")
    elif (room, base) in UPH_SLOTS:
        legs = "tapered"
        if style is not None:
            from . import legacy as _L
            legs = _L.uph_legs(style)
        d = dict(back="padded", seat="padded", legs=legs, arms="closed" if base == "chair" and room == "waiting_room"
                 else "none")
        if base == "staff_chair":
            d["arms"] = "open"
    elif room == "children_room":
        d = dict(back="ladder" if base == "kids_chair" else "spindle", seat="wood", legs="tapered", arms="none",
                 seat_height="low")
    elif room == "kitchen":
        d = dict(back="spindle", seat="wood", legs="tapered", arms="none")
    else:
        d = dict(back="spindle", legs="tapered")
        if style is not None:
            from . import legacy as _L
            d = _L.dining_chair(style)
        d.setdefault("seat", "pad")
    return d


def constrain(room, plan, slot=None):
    plan = plan or {}
    out = {}
    style = plan.get("furniture_style") if room in STYLE_ROOMS else None
    typ = getattr(slot, "typ", None)
    base = getattr(slot, "base", None)
    stool = typ in STOOL_TYPES
    backs = list(PARAMS["back"].values)
    if style is not None:
        from . import legacy as _L
        backs = _L.style_backs(style, backs)
    if slot is not None and (room, base) in UPH_SLOTS | {(room, "desk_chair")} and typ != "stool":
        if "padded" not in backs:
            backs.append("padded")
        out["seat"] = ("pad", "padded")
    if slot is not None:
        if not stool:
            backs = [b for b in backs if b != "none"]
        elif base == "piano_stool":
            backs = ["none"]
        else:
            backs = backs + ["none"]
    out["back"] = tuple(v for v in PARAMS["back"].values if v in backs)
    legs = list(PARAMS["legs"].values)
    if slot is not None:
        legs = ["star"] if typ == "office_chair" else [v for v in legs if v != "star"]
    orn = (slot.tokens.get("ornament") if slot is not None and getattr(slot, "tokens", None) else None)
    orn_allowed = constrain_tokens(room, plan)["ornament"]
    if (orn in ("plain", "simple")) or (orn is None and set(orn_allowed) <= {"plain", "simple"}):
        legs = [v for v in legs if v != "turned"] or legs
    out["legs"] = tuple(legs)
    if slot is not None and out["back"] == ("none",):
        out["arms"] = ("none",)
    if slot is not None:
        sh = "high" if (stool and base != "piano_stool") else \
            ("low" if room == "children_room" and typ == "chair" else "standard")
        out["seat_height"] = (sh,)
    fin = plan.get("furniture_finish") if room == "children_room" else None
    if fin is not None:
        from . import legacy as _L
        if _L.woven_finish(fin):
            out["seat"] = ("woven", "wood")
    return out


def dims(params, envelope):
    return tuple(envelope)


def _children_fin(P, M, i, part):
    from types import SimpleNamespace
    from ... import children_room3 as CR
    return CR.fin(SimpleNamespace(P=P, M=M), i, part)


def materials(params, P, M, slot=None):
    room = getattr(slot, "room", None) or getattr(P, "room", None)
    plan = getattr(slot, "plan", None) or getattr(P, "v", {}) or {}
    kit = (getattr(P, "kit", {}) or {}).get("kit")
    wood = mt.wood(P, M, params.wood_tone)
    metal = mt.metal(M, params.metal_finish)
    out = {"frame": wood, "leg": dict(wood), "metal": metal, "uph": mt.uph(P, M), "piping": mt.pillow(P, M),
           "cane": mt.cane(P, M), "front": dict(wood)}
    if kit is not None or plan.get("furniture_style") is not None:


        from . import legacy as _L
        if _L.gloss_front(kit, plan):
            out["front"] = mt.gloss(M, "#f2f1ec")
    if "finish3" in (getattr(P, "kind", None) or {}):
        out["frame"] = _children_fin(P, M, 1, "frame")
        out["leg"] = _children_fin(P, M, 0, "frame")
        out["front"] = _children_fin(P, M, 2, "frame")
        out["cane"] = _children_fin(P, M, 1, "panel")
    if params.seat == "woven":
        out["fabric"] = _cord(out["cane"])
    return out


def _cord(cane):
    c = cane.get("mul") or cane.get("rgb")
    if not c and cane.get("acg"):
        from ... import core
        c = core.catalog()["mat_by_id"].get(cane["acg"], {}).get("mean_srgb")
    c = list(c)[:3] if c and len(c) >= 3 else [0.69, 0.49, 0.25]
    cols = [c, [round(v * 0.78, 4) for v in c], [round(v * 0.38, 4) for v in c]]
    d = mt.pattern("weave", cols, tile=(0.18, 0.18), rough=0.75)
    d["pat"]["n"] = 6
    return d


def seat_top(params, h):
    if params.back == "none":
        return h
    if params.seat_height == "low":
        sh = 0.5 * h
    elif params.seat_height == "high":
        sh = max(0.55 * h, h - 0.2)
    else:
        sh = min(0.47, max(0.4, 0.505 * h))
    return min(sh, h - 0.18)


def _bowed(y0, bow, half):
    return lambda x, z: y0 + bow * (1 - (x / max(half, 1e-6)) ** 2)


def mesh(params, dims, seed):
    w, d, h = (float(v) for v in dims)
    p = params
    mb = MeshBuilder()
    s = max(0.62, min(1.25, min(w, d) / 0.47))
    orn_i = ORN.index(p.ornament)
    backless = p.back == "none"
    arms = "none" if backless else p.arms
    sh = seat_top(p, h)
    round_seat = backless and abs(w - d) < 0.12 * max(w, d)
    sec = {"crisp": "square", "soft": "soft", "rounded": "round"}[p.edge]
    metal_legs = p.legs in ("tube", "sled", "star")
    lrole = "metal" if metal_legs else "leg"


    st = {"wood": 0.03, "pad": 0.026, "padded": 0.022, "woven": 0.034}[p.seat] * max(s, 0.8)
    ct = {"wood": 0.0, "pad": 0.035, "padded": 0.07, "woven": 0.0}[p.seat] * (0.8 if s < 0.8 else 1.0)
    ct = min(ct, 0.25 * sh)
    zf = sh - ct
    zb = zf - st


    pt = 0.032 * s
    rake = math.radians(4 if p.seat_height == "high" else (11 if p.back == "padded" else 8))
    ac = 0.075 * s if arms == "closed" else 0.0
    aw = 0.045 * s

    yt = d / 2 - pt / 2 if p.back in ("padded", "shell", "none") else d / 2 + pt / 2 - 0.025 * s - 0.022 * s
    y_post = (lambda z: yt - (h - z) * math.tan(rake))
    if not backless:
        y_rear = y_post(zb) + pt / 2
    else:
        y_rear = d / 2
    y_front = -d / 2
    if not backless and y_rear - y_front < 0.25 * d:
        y_rear = y_front + 0.25 * d

    wf = w - 2 * ac
    wr = wf if (arms != "none" or p.seat_height == "high") else wf * 0.92
    xpost = (wr / 2 - pt / 2 - 0.002) if arms != "open" else (w / 2 - aw / 2)
    if round_seat:
        seat_ring = G.ring_ellipse(w / 2, d / 2, 40)
    else:
        rc = 0.035 * s if p.edge != "crisp" else 0.012 * s
        seat_ring = G.ring_poly(G.trap_poly(wf, wr, y_front, y_rear), rc, 3)
    prof_seat = G.edge_profile(p.edge, st, ogee=(orn_i >= 2 and p.seat == "wood"))


    with mb.in_part("seat"):
        if p.seat == "woven":
            rw = 0.032 * s
            outer = seat_ring(0.0)
            inner = seat_ring(rw)
            G.band(mb, outer, inner, zb, zf, "frame")
        else:
            G.slab(mb, seat_ring, zb, zf, "frame", prof_seat)
    if p.seat == "woven":
        with mb.in_part("seat_weave"):
            inner = seat_ring(0.032 * s)
            mb.prism(inner, zf - 0.012, zf - 0.004, "fabric")
    if ct > 0:
        rear_lim = (y_post(zf) - pt / 2 - 0.004) if not backless else y_rear
        if round_seat:
            r_c = min(w, d) / 2 - (0.012 if p.seat == "pad" else 0.0)
            with mb.in_part("seat_pad"):
                rr = min(ct * 0.45, 0.03)
                prof = [(0, 0), (r_c - rr * 0.3, 0), (r_c, rr), (r_c, ct - rr), (r_c - rr, ct - rr * 0.1),
                        (r_c * 0.5, ct), (0, ct)]
                with mb.at(T(0, 0, zf)):
                    mb.lathe(prof, "uph", segs=32)
        else:
            ins = 0.018 * s if p.seat == "pad" else 0.0
            cy0, cy1 = y_front + ins, rear_lim - ins * 0.5
            cw = (wf if p.seat == "padded" else wf * 0.96) - 2 * ins
            r = {"crisp": 0.012, "soft": 0.025, "rounded": 0.035}[p.edge]
            pip = 0.0045 if (orn_i >= 2) else None
            cparts.cushion(mb, [0, (cy0 + cy1) / 2, zf + ct / 2], [cw, cy1 - cy0, ct], "uph",
                           r=min(r, ct * 0.45), crown=min(0.012, ct * 0.2), piping=pip, part="seat_pad")


    _base(mb, p, w, d, h, sh, zb, s, y_front, y_rear, wf, wr, round_seat, sec, lrole, backless, y_post, xpost, pt)


    if not backless:
        _back(mb, p, w, d, h, zb, zf, s, y_post, xpost, pt, rake, wf, arms, orn_i, sec, metal_legs)


    if arms != "none":
        _arms(mb, p, w, d, h, sh, zb, zf, s, y_front, y_post, xpost, pt, ac, aw, arms, orn_i, metal_legs)

    md = mb.build(recentre=False)
    return G.fit(md, dims)


def _leg_tops(p, w, d, zb, y_front, y_rear, wf, wr, round_seat, lt, backless, y_post, xpost, pt):
    if backless:
        if round_seat:
            R = min(w, d) / 2
            rt, rf = (R - 0.7 * lt if p.seat == "woven" else 0.62 * R), R - lt * 0.45
            out = []
            for a in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4):
                out.append(((rt * math.cos(a), rt * math.sin(a)), (rf * math.cos(a), rf * math.sin(a))))
            return out
        xt, yt_ = wf / 2 - lt * 1.3, d / 2 - lt * 1.3
        xf, yf = w / 2 - lt * 0.55, d / 2 - lt * 0.55
        return [((sx * xt, sy * yt_), (sx * xf, sy * yf)) for sx in (-1, 1) for sy in (-1, 1)]
    hi = p.seat_height == "high"
    xft = wf / 2 - lt * (1.6 if hi else 0.8)
    yft = y_front + lt * (1.6 if hi else 0.8)
    xff = w / 2 - lt * 0.5 if hi else min(xft + 0.012, w / 2 - lt * 0.5)
    yff = -d / 2 + lt * 0.5
    ac = (w - wf) / 2
    if ac > 0:
        xft = xff = w / 2 - ac / 2
    xr = xpost if ac <= 0 else w / 2 - ac / 2
    out = [((-xft, yft), (-xff, yff)), ((xft, yft), (xff, yff))]
    yrt = y_post(zb)
    yrf = d / 2 - lt * 0.45
    xrf = (w / 2 - lt * 0.5) if hi else xr
    out += [((-xr, yrt), (-xrf, yrf)), ((xr, yrt), (xrf, yrf))]
    return out


def _base(mb, p, w, d, h, sh, zb, s, y_front, y_rear, wf, wr, round_seat, sec, lrole, backless, y_post, xpost, pt):
    orn_i = ORN.index(p.ornament)
    if p.legs == "star":
        R = min(w, d) / 2
        zc = 0.11
        with mb.in_part("star"):
            for i in range(5):
                a = math.pi / 2 + i * 2 * math.pi / 5
                with mb.at(Rz(a)):
                    rails = [np.array([[0.0, -0.022, 0.07], [R - 0.035, -0.012, 0.066], [R - 0.035, 0.012, 0.066],
                                       [0.0, 0.022, 0.07]]),
                             np.array([[0.0, -0.022, zc], [R - 0.035, -0.012, 0.09], [R - 0.035, 0.012, 0.09],
                                       [0.0, 0.022, zc]])]
                    mb.loft(rails, "metal", closed=True, caps=True, smooth=False)
            mb.cyl([0, 0, 0.06], 0.045, zc - 0.06 + 0.004, "metal", segs=20)
        for i in range(5):
            a = math.pi / 2 + i * 2 * math.pi / 5
            cx, cy = (R - 0.03) * math.cos(a), (R - 0.03) * math.sin(a)
            with mb.in_part(f"caster{i}"):
                with mb.at(T(cx, cy, 0.0) @ Rz(a)):
                    mb.tube([0, -0.016, 0.025], [0, 0.016, 0.025], 0.025, None, "metal", segs=14)
                    mb.box([-0.012, -0.02, 0.045], [0.012, 0.02, 0.066], "metal")
        with mb.in_part("column"):
            mb.cyl([0, 0, zc], 0.026, zb - 0.05 - zc, "metal", segs=16)
            mb.cyl([0, 0, zc], 0.032, max(0.01, min(0.12, zb - 0.06 - zc)), "metal", segs=16)
        with mb.in_part("mech"):
            yc = (y_front + y_rear) / 2
            mb.box([-0.11 * s, yc - 0.12, zb - 0.05], [0.11 * s, yc + 0.12, zb], "metal")
        return
    if p.legs == "sled":
        tr = 0.011 * max(s, 0.8)
        xs = (w / 2 - tr) if not round_seat else min(w, d) / 2 * 0.72
        y0, y1 = -d / 2 + tr, (d / 2 - tr) if backless else min(d / 2 - tr, y_rear - 0.02)
        for i, sx in enumerate((-1, 1)):
            with mb.in_part(f"sled{i}"):
                with mb.at(T(sx * xs, 0, 0)):
                    G.sweep_loop(mb, G.loop_path(y0 + 0.0, y1, tr, zb - tr, 0.05), circle(10, tr), "metal")
        with mb.in_part("sled_x"):
            yc = (y0 + y1) / 2
            mb.box([-xs, yc - 0.012, zb - 0.03], [xs, yc + 0.012, zb], "metal")
        return
    lt = {"tapered": 0.036, "turned": 0.042, "tube": 0.022}[p.legs] * s
    if p.seat_height == "high":
        lt *= 1.12
    legs = _leg_tops(p, w, d, zb, y_front, y_rear, wf, wr, round_seat, lt, backless, y_post, xpost, pt)
    if p.legs == "turned":
        legs = [(t, t) for t, _ in legs]
    cx, cy_ = w / 2 - 0.6 * lt, d / 2 - 0.6 * lt
    clamp = lambda q: (math.copysign(min(abs(q[0]), cx), q[0]), math.copysign(min(abs(q[1]), cy_), q[1]))
    legs = [(clamp(t), clamp(f)) for t, f in legs]
    for i, (top, foot) in enumerate(legs):
        with mb.in_part("base"):
            if p.legs == "tapered":
                G.straight_leg(mb, foot, top, 0.0, zb, lt * 0.6, lt, sec, "leg")
            elif p.legs == "tube":
                G.straight_leg(mb, foot, top, 0.0, zb, lt * 0.9, lt, "round", "metal")
            else:
                prof = G.turned_profile(zb, lt / 2 * 1.15, "detailed" if orn_i >= 2 else "simple")
                with mb.at(T(top[0], top[1], 0)):
                    mb.lathe(prof, "leg", segs=14)
    lp = lambda i, z: np.asarray(legs[i][1]) + (np.asarray(legs[i][0]) - np.asarray(legs[i][1])) * (z / zb)
    pairs = [(0, 1, "f"), (2, 3, "b"), (0, 2, "l"), (1, 3, "r")] if not backless or not round_seat else \
        [(0, 1, "a"), (1, 2, "b"), (2, 3, "c"), (3, 0, "d")]

    if p.legs in ("tapered", "turned"):
        ah = (0.07 if orn_i >= 2 else 0.05) * s
        if p.seat_height == "high" or backless:
            ah *= 0.7
        at = 0.018 * s
        for a, b, nm in pairs:
            pa, pb = lp(a, zb - ah / 2), lp(b, zb - ah / 2)
            with mb.in_part("base"):
                _rail_box(mb, pa, pb, zb - ah, zb, at, "leg", shaped=(orn_i == 3 and nm in ("f", "a")))
    elif p.legs == "tube":
        with mb.in_part("base"):
            for a, b, nm in pairs:
                zr = zb - 0.0085 * s
                pa, pb = lp(a, zr), lp(b, zr)
                mb.tube([pa[0], pa[1], zr], [pb[0], pb[1], zr], 0.0085 * s, None, "metal", segs=10)

    tall = p.seat_height == "high" or backless
    if tall:
        zs = [0.32 * zb, 0.32 * zb, 0.26 * zb, 0.26 * zb] if p.seat_height == "high" else [0.25 * zb] * 4
        rr = (0.011 if p.legs != "tube" else 0.008) * s
        for k, (a, b, nm) in enumerate(pairs):
            z = zs[k]
            pa, pb = lp(a, z), lp(b, z)
            with mb.in_part("base"):
                mb.tube([pa[0], pa[1], z], [pb[0], pb[1], z], rr, None, lrole, segs=10)
    elif p.legs == "turned" or (p.legs == "tapered" and orn_i >= 1):
        z = 0.32 * zb
        rr = 0.009 * s
        mids = []
        for a, b, nm in ((0, 2, "l"), (1, 3, "r")):
            pa, pb = lp(a, z), lp(b, z)
            with mb.in_part("base"):
                mb.tube([pa[0], pa[1], z], [pb[0], pb[1], z], rr, None, "leg", segs=10)
            mids.append((pa + pb) / 2)
        with mb.in_part("base"):
            mb.tube([mids[0][0], mids[0][1], z], [mids[1][0], mids[1][1], z], rr * 0.9, None, "leg", segs=10)


def _rail_box(mb, pa, pb, z0, z1, t, role, shaped=False):
    pa, pb = np.asarray(pa, float), np.asarray(pb, float)
    v = pb - pa
    L = float(np.linalg.norm(v))
    a = math.atan2(v[1], v[0])
    c = (pa + pb) / 2
    with mb.at(T(c[0], c[1], 0) @ Rz(a)):
        if shaped:
            n = 9
            xs = np.linspace(-L / 2, L / 2, n)
            low = z0 + (z1 - z0) * 0.45 * np.cos(np.linspace(-math.pi / 2, math.pi / 2, n)) ** 2
            pts = [(x, z) for x, z in zip(xs, low)] + [(L / 2, z1), (-L / 2, z1)]
            with mb.at(G.XZ):
                mb.prism(np.array(pts), -t / 2, t / 2, role)
        else:
            mb.box([-L / 2, -t / 2, z0], [L / 2, t / 2, z1], role)


def _back(mb, p, w, d, h, zb, zf, s, y_post, xpost, pt, rake, wf, arms, orn_i, sec, metal_legs):
    tanr = math.tan(rake)
    prole = "metal" if (metal_legs and p.back in ("ladder", "spindle")) else "frame"
    if p.back == "shell":
        _shell(mb, p, w, d, h, zf, s, y_post, xpost, pt, tanr, wf, arms)
        return

    for i, sx in enumerate((-1, 1)):
        with mb.in_part("backframe"):
            top = (sx * xpost, y_post(h))
            foot = (sx * xpost, y_post(zb))
            if prole == "metal":
                G.straight_leg(mb, foot, top, zb, h, pt * 0.7, pt * 0.7, "round", "metal")
            else:
                G.straight_leg(mb, foot, top, zb, h, pt, pt * 0.9, sec, "frame")
    xi = xpost - pt / 2 + 0.004
    bow = 0.025 * s
    yf_at = lambda z: y_post(z) - pt / 2
    rise = h - zf
    if p.back in ("spindle", "ladder", "cane"):
        rh = (0.075 if orn_i >= 2 else 0.055) * s
        crest = (lambda x: h - 0.03 * s * (x / xi) ** 2) if orn_i == 3 else None
        z_rt = h - (0.03 * s if crest else 0.0)
        with mb.in_part("backframe"):
            G.curved_strip(mb, -xi, xi, z_rt - rh, z_rt, _shifted(yf_at, bow, xi, h - rh / 2), 0.022 * s, "frame",
                           nx=11, ztop=crest)
        if p.back == "spindle":
            n = int(max(3, min(9, round((2 * xi) / 0.065))))
            if orn_i >= 2:
                n = max(3, n - 2)
            for j in range(n):
                x = -xi + (j + 1) * 2 * xi / (n + 1)
                yb_ = yf_at(zf) + 0.011 * s
                yt_ = _shifted(yf_at, bow, xi, z_rt - rh / 2)(x, z_rt - rh / 2) + 0.011 * s
                with mb.in_part("backframe"):
                    r0 = (0.0075 if orn_i < 2 else 0.009) * s
                    if orn_i >= 2:
                        L = z_rt - rh / 2 - zf
                        prof = [(0, 0), (r0 * 0.8, 0), (r0 * 1.5, 0.3 * L), (r0, 0.6 * L), (r0 * 0.75, L), (0, L)]
                        dy = (yt_ - yb_)
                        ang = math.atan2(dy, L)
                        with mb.at(T(x, yb_, zf) @ Rx(-ang)):
                            mb.lathe(prof, "frame", segs=10)
                    else:
                        mb.tube([x, yb_, zf], [x, yt_, z_rt - rh / 2], r0, r0 * 0.8, "frame", segs=10)
        elif p.back == "ladder":
            n = 2 if rise < 0.3 else (3 if rise < 0.48 else 4)
            sh_ = 0.05 * s
            top_b = z_rt - rh
            for j in range(n - 1):
                zc = zf + (top_b - zf) * (j + 1) / n
                with mb.in_part("backframe"):
                    G.curved_strip(mb, -xi, xi, zc - sh_ / 2, zc + sh_ / 2, _shifted(yf_at, bow, xi, zc), 0.016 * s,
                                   "frame", nx=11)
        else:
            zr = zf + 0.06 * s
            with mb.in_part("backframe"):
                G.curved_strip(mb, -xi, xi, zr, zr + 0.04 * s, _shifted(yf_at, bow, xi, zr + 0.02 * s), 0.02 * s,
                               "frame", nx=11)
            z0, z1 = zr + 0.04 * s, z_rt - rh
            with mb.in_part("backframe"):
                G.curved_strip(mb, -xi, xi, z0 - 0.002, z1 + 0.002, _shifted(yf_at, bow, xi, (z0 + z1) / 2, 0.006),
                               0.008, "cane", nx=11)
        return

    tb = (0.065 if p.seat == "padded" else 0.05) * s
    z0 = zf + 0.05 * s
    z1 = h - 0.012
    L = (z1 - z0) / math.cos(rake)
    pw = 2 * xi - 0.002
    zc = (z0 + z1) / 2
    yc = y_post(zc) + pt / 2 - tb / 2
    r = {"crisp": 0.015, "soft": 0.03, "rounded": 0.045}[p.edge]
    with mb.at(T(0, yc, zc) @ Rx(-rake)):
        pip = 0.005 if orn_i >= 2 else None
        cparts.cushion(mb, [0, 0, 0], [pw, tb, L], "uph", r=min(r, tb * 0.45), piping=None, part="backframe")
        if pip:
            with mb.in_part("backframe"):
                ring = G.rounded_poly(G.rect_poly(pw - 0.02, L - 0.02), min(r, 0.05), 4)
                path = np.c_[ring[:, 0], np.full(len(ring), -tb / 2 + 0.002), ring[:, 1]]
                cparts.seam_line(mb, np.vstack([path, path[:1]]), r=pip, role="piping", part="backframe")
        if orn_i == 3:
            nx = max(2, int(round(pw / 0.14)))
            cparts.tufting(mb, -pw / 2 + 0.03, pw / 2 - 0.03, -L / 2 + 0.06, L / 2 - 0.05, -tb / 2 + 0.002, nx, 2,
                           r=0.011, role="uph", part="backframe")


def _shifted(yf_at, bow, half, z, extra=0.0):
    y0 = yf_at(z) + extra
    return lambda x, zz: y0 + (yf_at(zz) - yf_at(z)) + bow * (1 - (x / max(half, 1e-6)) ** 2)


def _shell(mb, p, w, d, h, zf, s, y_post, xpost, pt, tanr, wf, arms):
    ts = 0.012 * max(s, 0.8)
    k, n = 7, 17
    hw_top = wf / 2 - 0.004
    hw_bot = hw_top * 0.86
    wrap = 0.07 * s
    rows_o, rows_i = [], []
    for i in range(k):
        f = i / (k - 1)
        z = (zf - 0.002) + (h - zf + 0.002) * f
        hw = hw_bot + (hw_top - hw_bot) * math.sin(f * math.pi / 2)
        yr = d / 2 - (h - z) * tanr
        ro, ri = [], []
        for j in range(n):
            u = -1 + 2 * j / (n - 1)
            x = hw * u
            y = yr - wrap * u * u
            zz = z
            if i == k - 1:
                zz = h - 0.045 * s * u ** 6

            dydx = -2 * wrap * u / max(hw, 1e-6)
            nn = np.array([dydx, -1.0]) / math.hypot(dydx, 1.0)
            ro.append((x, y, zz))
            ri.append((x + ts * nn[0], y + ts * nn[1], zz))
        rows_o.append(ro)
        rows_i.append(ri)
    with mb.in_part("shell"):
        G.thick_grid(mb, np.array(rows_o), np.array(rows_i), "front")


def _arms(mb, p, w, d, h, sh, zb, zf, s, y_front, y_post, xpost, pt, ac, aw, arms, orn_i, metal_legs):
    za = min(sh + 0.2 * (s if s < 1 else 1.0), h - 0.04)
    if arms == "closed":
        role = "uph" if p.seat in ("padded", "pad") else "frame"
        for i, sx in enumerate((-1, 1)):
            y1 = y_post(za) - pt / 2 - 0.002
            y0 = y_front + 0.004
            r = {"crisp": 0.01, "soft": 0.02, "rounded": 0.032}[p.edge]
            rr = min(r, ac * 0.45)
            z0 = max(0.02, zb - rr - 0.002)
            with mb.in_part(f"arm{i}"):
                mb.rbox([sx * (w / 2 - ac / 2 + 0.0004), (y0 + y1) / 2, (z0 + za) / 2], [ac + 0.0008, y1 - y0, za - z0],
                        role, r=rr, seg=3)
        return

    role = "metal" if metal_legs else "frame"
    for i, sx in enumerate((-1, 1)):
        x = sx * xpost
        yb_ = y_post(za)
        y0 = y_front + 0.05 * s
        with mb.in_part(f"arm{i}"):
            r = {"crisp": 0.004, "soft": 0.01, "rounded": 0.016}[p.edge]
            mb.rbox([x, (y0 - 0.02 + yb_) / 2, za - 0.012], [aw, yb_ - y0 + 0.02, 0.024], "uph" if p.legs == "star"
                    else "frame", r=r, seg=2)
        with mb.in_part(f"arm{i}"):
            if role == "metal":
                mb.tube([x, y0, zf], [x, y0, za - 0.024], 0.01 * s, None, "metal",
                        segs=10)
            else:
                G.straight_leg(mb, (x, y0), (x, y0 + 0.01), zf, za - 0.024, 0.026 * s, 0.022 * s,
                               {"crisp": "square", "soft": "soft", "rounded": "round"}[p.edge], "frame")


JOINTS = (("backframe", "seat*"), ("shell", "seat*"), ("arm*", "*"), ("sled*", "sled*"), ("sled*", "seat*"),
          ("column", "star"), ("column", "mech"), ("caster*", "star"), ("mech", "seat*"), ("base", "seat*"))

SLOTS = {("living_room", "chair", "dining_chair"): (0.47, 0.5, 0.9),
         ("waiting_room", "chair", "chair"): (0.6, 0.607, 0.89),
         ("waiting_room", "chair", "staff_chair"): (0.56, 0.567, 0.87),
         ("library", "chair", "chair"): (0.494, 0.507, 0.93),
         ("library", "chair", "carrel_chair"): (0.494, 0.507, 0.93),
         ("library", "office_chair", "desk_chair"): (0.6016, 0.58, 1.07),
         ("children_room", "chair", "kids_chair"): (0.32, 0.32, 0.6),
         ("children_room", "chair", "desk_chair"): (0.38, 0.38, 0.82),
         ("children_room", "stool", "piano_stool"): (0.34, 0.34, 0.46),
         ("kitchen", "stool", "stool"): (0.417, 0.417, 0.8356),
         ("kitchen", "chair", "chair"): (0.4581, 0.4156, 0.9361)}
REPLACES_CATALOGUE = True
