from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from ..core import materials as mt
from ..core.mesh import MeshBuilder, T
from ..core.params import spec
from ..core.rng import rng
from ..core.tokens import TOKENS
from . import _dgeo as G

GV = 2
CAT = "window"
KINDS = ("curtain", "sheer", "sheer_closed", "venetian", "roman", "shutters", "roller", "frosted", "stained")
CURTAINS = ("curtain", "sheer", "sheer_closed")


@dataclass(frozen=True)
class Params:
    kind: Literal["curtain", "sheer", "sheer_closed", "venetian", "roman", "shutters", "roller", "frosted",
                  "stained"] = "curtain"
    header: Literal["pinch", "grommet", "gathered", "wave"] = "wave"
    length: Literal["sill", "floor", "puddle"] = "floor"
    hardware: Literal["thin_rod", "wood_pole", "hidden"] = "thin_rod"
    pattern: Literal["solid", "stripe", "border"] = "solid"
    slat_width: Literal["narrow", "medium", "wide"] = "medium"
    metal_finish: Literal["matte_black", "brass", "chrome", "brushed_steel", "aged_bronze"] = "matte_black"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"


PARAMS = {

    "kind": spec(("curtain", "fabric curtain panels"), ("sheer", "sheer curtain panels"),
                 ("sheer_closed", "sheer fabric drawn across the whole window"), ("venetian", "horizontal slat blind"),
                 ("roman", "roman shade"), ("shutters", "louvred shutters"), ("roller", "roller blind"),
                 ("frosted", "acid-etched translucent glass pane"), ("stained", "leaded glass in coloured panes"),
                 note="9 values, fixed by the slot (window_treatment owns the type, §5.3); never asked"),
    "header": spec(("pinch", "tailored pinch pleats"), ("grommet", "metal rings through the fabric"),
                   ("gathered", "gathered on a rod"), ("wave", "smooth even waves"), default="wave"),
    "length": spec(("sill", "ends at the window sill"), ("floor", "touches the floor"),
                   ("puddle", "pools on the floor"), ordered=True, axis="short -> long", default="floor",
                   note="the slot decides sill vs floor (kit placement); floor slots allow floor and puddle"),
    "hardware": spec(("thin_rod", "thin metal rod"), ("wood_pole", "thick wooden pole"),
                     ("hidden", "hidden ceiling track")),
    "pattern": spec(("solid", "plain fabric"), ("stripe", "striped fabric"),
                    ("border", "plain with a contrast border")),
    "slat_width": spec(("narrow", "narrow slats"), ("medium", "standard slats"), ("wide", "wide slats"),
                       ordered=True, axis="narrow -> wide", default="medium"),
    "metal_finish": TOKENS["metal_finish"], "wood_tone": TOKENS["wood_tone"], "ornament": TOKENS["ornament"],
}


JOINTS = (("fabric*", "hw*"), ("hw*", "fabric*"), ("rings", "hw*"), ("hw*", "rings"))

def __getattr__(name):
    if name == "BASE_KIND":
        from . import legacy as _L
        return _L.BASE_KIND
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def kind_of(slot) -> str:
    if slot is None:
        return "curtain"
    if slot.typ == "curtain":
        if slot.base == "sheer":

            return "sheer_closed" if G.kit_part_count(slot) >= 19 else "sheer"
        return "curtain"
    from . import legacy as _L
    return _L.BASE_KIND.get(slot.base, "venetian")


def default_for(slot) -> dict:
    k = kind_of(slot)
    out = {"kind": k}
    if k in CURTAINS:
        out["length"] = "sill" if G.kit_z(slot) > 0.05 else "floor"
        out["hardware"] = "thin_rod"
    elif k == "roller":
        out["hardware"] = "thin_rod"
    else:
        out["hardware"] = "hidden"
    return out


def constrain(room, plan, slot=None):
    if slot is None:
        return {}
    k = kind_of(slot)
    out = {"kind": (k,)}
    fix = {"header": ("wave",), "length": ("floor",), "hardware": ("hidden",), "pattern": ("solid",),
           "slat_width": ("medium",)}
    if k in CURTAINS:
        fix["header"] = PARAMS["header"].values
        fix["length"] = ("sill",) if G.kit_z(slot) > 0.05 else ("floor", "puddle")
        fix["hardware"] = PARAMS["hardware"].values
        if k == "curtain":
            fix["pattern"] = PARAMS["pattern"].values
            if plan:
                from . import legacy as _L
                fix["pattern"] = _L.curtain_patterns(plan, fix["pattern"])
        else:
            fix["pattern"] = ("solid", "border")
    elif k in ("venetian", "shutters"):
        fix["slat_width"] = PARAMS["slat_width"].values
    elif k == "roman":
        fix["slat_width"] = PARAMS["slat_width"].values
        fix["pattern"] = ("solid", "border")
    elif k == "roller":
        fix["hardware"] = ("thin_rod", "hidden")
        fix["pattern"] = ("solid", "border")
    out.update(fix)
    return out


def dims(params, envelope):
    return tuple(envelope)


SHEER = {"rgb": [0.97, 0.97, 0.96], "rough": 0.9, "trans": 0.55}
LINEN = {"rgb": [0.85, 0.8, 0.72], "rough": 0.85}


def _fabric_variants(base, pattern):
    col = G.kit_colour(base) or [0.8, 0.78, 0.74]
    band = dict(base)
    if "mul" in band:
        band["mul"] = G.shade(col, 0.55)
    elif "rgb" in band:
        band["rgb"] = G.shade(col, 0.55)
    elif "pat" in band:
        band = {"rgb": G.shade(col, 0.55), "rough": 0.85}
    else:
        band["mul"] = G.shade([0.8, 0.75, 0.65], 0.6)
    main = dict(base)
    if pattern == "stripe" and "pat" not in base:


        main = {"pat": {"kind": "stripes", "cols": [col, G.shade(col, 0.62)], "tile": [0.6, 0.6], "n": 4},
                "tile": [0.6, 0.6], "rough": 0.85}
        if base.get("trans"):
            main["trans"] = base["trans"]
    return main, band


def materials(params, P, M, slot=None):
    k = params.kind
    out = {}
    if k in CURTAINS:
        base = G.kit_mat(slot, "c", default=SHEER if k != "curtain" else LINEN)
        out["fabric"], out["pattern"] = _fabric_variants(base, params.pattern)
        if params.hardware == "wood_pole":
            out["frame"] = mt.wood(P, M, params.wood_tone, tile=0.6)
        elif params.hardware == "hidden":
            out["frame"] = mt.paint(M, "#ecebe7", 0.5)
        out["metal"] = mt.metal(M, params.metal_finish)
    elif k == "venetian":
        out["front"] = G.kit_mat(slot, "s", default={"rgb": [0.74, 0.74, 0.76], "metal": 0.6, "rough": 0.4})
        out["frame"] = G.kit_mat(slot, "k", default={"rgb": [0.04, 0.04, 0.04], "rough": 0.5})
        out["fabric"] = {"rgb": G.shade(G.kit_colour(out["front"]) or [0.7, 0.7, 0.7], 0.9), "rough": 0.9}
    elif k == "roman":
        base = G.kit_mat(slot, "s", default={"acg": "acg:Wicker010A", "tile": [0.6, 0.6]})
        out["fabric"], out["pattern"] = _fabric_variants(base, "solid")
        out["frame"] = dict(base)
    elif k == "shutters":
        out["frame"] = G.kit_mat(slot, "w", default={"rgb": [0.95, 0.95, 0.93], "rough": 0.5})
        out["metal"] = mt.metal(M, params.metal_finish)
    elif k == "roller":
        base = G.kit_mat(slot, "f", default={"rgb": [0.12, 0.16, 0.27], "rough": 0.8})
        out["fabric"], out["pattern"] = _fabric_variants(base, "solid")
        out["frame"] = G.kit_mat(slot, "k", default={"rgb": [0.91, 0.9, 0.88], "rough": 0.4})
        out["metal"] = G.kit_mat(slot, "b", default={"rgb": [0.04, 0.04, 0.04], "rough": 0.5})
    elif k == "frosted":
        out["glass"] = G.kit_mat(slot, "f", default={"rgb": [0.93, 0.95, 0.97], "rough": 0.35, "trans": 0.8})
        out["frame"] = mt.paint(M, "#f2f0ea", 0.5)
    else:
        cols = [G.kit_colour(G.kit_mat(slot, r)) for r in ("pa", "bl", "am", "ru", "pb")]
        cols = [c for c in cols if c] or [[0.94, 0.86, 0.63], [0.16, 0.31, 0.63], [0.83, 0.54, 0.13],
                                          [0.65, 0.12, 0.21]]
        out["glass"] = {"pat": {"kind": "diamond", "cols": cols[:4], "tile": [0.24, 0.24], "n": 2},
                        "tile": [0.24, 0.24], "rough": 0.2, "trans": 0.6}
        out["metal"] = G.kit_mat(slot, "ld", default={"rgb": [0.16, 0.16, 0.16], "rough": 0.6})
        out["frame"] = G.kit_mat(slot, "ld", default={"rgb": [0.16, 0.16, 0.16], "rough": 0.6})
    return out


FOLD_SPACING = {"pinch": 0.11, "grommet": 0.21, "gathered": 0.05, "wave": 0.15}
PUDDLE_H, PUDDLE_SPREAD = 0.24, 0.5
FINIAL_MULT = {"plain": 1.15, "simple": 1.7, "detailed": 1.9, "ornate": 2.1}
FINIAL_LEN = {"plain": 0.025, "simple": 0.05, "detailed": 0.07, "ornate": 0.09}
_XAX = np.array([[0, 0, 1, 0], [0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 0, 1.0]])


def finial_r(r, orn, room):
    return max(0.004, min(r, (room - 0.0005) / FINIAL_MULT[orn]))


def _finial(mb, x_end, sign, zc, yc, r, orn, role, length):
    if orn == "plain":
        prof = [(0, 0), (r * 1.15, 0), (r * 1.15, length), (0, length)]
    elif orn == "simple":
        prof = [(0, 0), (r * 0.9, 0)] + [(r * 1.7 * math.sin(a), length * (0.35 + 0.65 * (1 - math.cos(a)) / 2))
                                        for a in np.linspace(0.25, math.pi, 7)]
    elif orn == "detailed":
        prof = [(0, 0), (r * 1.4, 0), (r * 1.4, 0.15 * length), (r * 0.8, 0.25 * length)] + \
               [(r * 1.9 * math.sin(a), length * (0.3 + 0.55 * (1 - math.cos(a)) / 2)) for a in
                np.linspace(0.3, math.pi * 0.9, 6)] + [(r * 0.5, 0.9 * length), (0, length)]
    else:
        prof = [(0, 0), (r * 1.6, 0), (r * 1.6, 0.1 * length), (r * 0.7, 0.18 * length), (r * 2.1, 0.4 * length),
                (r * 1.2, 0.62 * length), (r * 0.6, 0.7 * length), (r * 1.3, 0.8 * length), (0, length)]

    rot = np.array([[0, 0, sign, 0], [0, 1, 0, 0], [-sign, 0, 0, 0], [0, 0, 0, 1.0]])
    with mb.at(T(x_end, yc, zc) @ rot):
        mb.lathe(prof, role, segs=16)


def _rod(mb, w, d, zc, yc, r, params, role, ring_xs, ring_r_tube):
    orn = params.ornament
    fr = finial_r(r, orn, yc + d / 2)
    flen = FINIAL_LEN[orn]
    with mb.in_part("hw"):
        mb.tube([-w / 2 + flen, yc, zc], [w / 2 - flen, yc, zc], r, role=role, segs=16)
        for s in (-1, 1):
            _finial(mb, s * (w / 2 - flen), s, zc, yc, fr, orn, role, flen)
            bx = s * (w / 2 - flen - 0.08)
            mb.box([bx - 0.009, yc, zc - 0.009], [bx + 0.009, d / 2, zc + 0.009], role)
            mb.box([bx - 0.015, d / 2 - 0.004, zc - 0.03], [bx + 0.015, d / 2, zc + 0.012], role)
    if ring_xs:
        rr = r + ring_r_tube
        with mb.in_part("rings"):
            prof = [(rr + ring_r_tube * math.cos(a), ring_r_tube * math.sin(a)) for a in
                    np.linspace(0, 2 * math.pi, 9)]
            for x in ring_xs:
                with mb.at(T(x, yc, zc) @ _XAX):
                    mb.lathe(prof, role, segs=12)


def _panel_profile(x0, x1, header, A, yc, top, length, jitter, xin, xlim):
    sp = FOLD_SPACING[header]
    nf = max(2, int(round((x1 - x0) / sp)))
    npf = 8
    n = nf * npf + 1
    t = np.linspace(0, 1, n)
    ph = t * nf * 2 * math.pi
    s = np.sin(ph)
    if header == "gathered":
        amp = 0.55 + 0.45 * np.interp(t * nf, np.arange(nf + 1), jitter[:nf + 1])
    else:
        amp = np.ones(n)
    if header == "pinch":
        body = np.sign(s) * np.abs(s) ** 0.6
        head = -0.9 * np.maximum(0, -s) ** 6 + 0.1 * np.maximum(0, s)
        hb = 0.32
    elif header == "gathered":
        body = s
        head = 0.35 * np.sin(ph * 3)
        hb = 0.18
    elif header == "grommet":
        body, head, hb = s, s, 0.0
    else:
        body, head, hb = np.sign(s) * np.abs(s) ** 0.8, np.sign(s) * np.abs(s) ** 0.8, 0.0
    def prof(z):
        dz = top - z
        k = 1.0 if hb <= 0 else float(G.smooth01((dz - 0.06) / hb))
        y = (k * body + (1 - k) * head) * amp
        x = x0 + t * (x1 - x0)
        yy = yc + A * y
        if length == "puddle" and z < PUDDLE_H:
            f = (PUDDLE_H - z) / PUDDLE_H

            x = np.clip(xin + (x - xin) * (1 + PUDDLE_SPREAD * f * f), -xlim, xlim)
            yy = yy - A * 0.9 * f * f * (1 + y) / 2
        return np.c_[x, np.clip(yy, yc - A, yc + A)]
    return prof, n, npf


def _curtain(mb, p, w, d, h):
    r_ = rng(CAT, 0)
    jitter = r_.random(64)
    th = 0.0015 if p.kind != "curtain" else 0.003
    A = (d - th - 0.0015) / 2
    yc = -d / 2 + A
    hw = p.hardware
    r = {"thin_rod": 0.007, "wood_pole": 0.022, "hidden": 0.0}[hw]


    tube = 0.003 if hw == "thin_rod" else (0.004 if p.header == "grommet" else 0.006)
    rings_vis = hw != "hidden" and p.header in ("pinch", "wave", "grommet")
    ring_out = r + 2 * tube if rings_vis else r
    if hw == "hidden":
        z_hw = h - 0.028
    elif p.header in ("gathered", "grommet"):
        zc = h - 0.03 - r
    else:
        zc = h - max(ring_out, FINIAL_MULT[p.ornament] * finial_r(r, p.ornament, A))
    wf = w - (0.2 if hw != "hidden" else 0.06)
    pw = wf * (0.5 if p.kind == "sheer_closed" else 0.3)

    if hw == "hidden":
        ftop = z_hw
    elif p.header in ("gathered", "grommet"):
        ftop = h
    else:
        ftop = zc - ring_out
    ring_xs = []
    for side in (-1, 1):
        x0, x1 = (-wf / 2, -wf / 2 + pw) if side < 0 else (wf / 2 - pw, wf / 2)
        prof, n, npf = _panel_profile(x0, x1, p.header, A, yc, ftop, p.length, jitter,
                                      (x0 + x1) / 2, w / 2 - 0.002)
        zs = {0.0, ftop}
        zs.update(np.round(np.arange(0.25, ftop - 0.3, 0.3), 4).tolist())
        zs.update(round(ftop - v, 4) for v in (0.04, 0.08, 0.13, 0.2, 0.28, 0.38, 0.5) if ftop - v > 0.25)
        if p.length == "puddle":
            zs.update((0.015, 0.035, 0.06, 0.09, 0.13, 0.18, PUDDLE_H))
        band = 0.3 if p.pattern == "border" and ftop > 0.8 else (0.2 if p.pattern == "border" and ftop > 0.6 else 0.0)
        if band:
            zs.add(band)
        if hw != "hidden" and p.header in ("gathered", "grommet"):
            zs.add(round(zc, 4))
        zs = sorted(v for v in zs if 0.0 <= v <= ftop)
        part = f"fabric_{'L' if side < 0 else 'R'}"
        if band:
            G.drape(mb, prof, [z for z in zs if z <= band], th, "pattern", part=part)
            G.drape(mb, prof, [z for z in zs if z >= band], th, "fabric", part=part)
        else:
            G.drape(mb, prof, zs, th, "fabric", part=part)
        if rings_vis:
            xs = prof(ftop)[:, 0]
            step = npf if p.header != "grommet" else npf // 2
            ring_xs += [float(xs[i]) for i in range(0, n, step)]
    if hw == "hidden":
        with mb.in_part("hw"):
            mb.box([-w / 2, yc - 0.016, z_hw], [w / 2, d / 2, h], "frame", chamfer=0.002)
    else:
        role = "frame" if hw == "wood_pole" else "metal"
        if p.header in ("pinch", "wave"):

            _rod(mb, w, d, zc, yc, r, p, role, ring_xs, tube)
        else:
            _rod(mb, w, d, zc, yc, r, p, role, ring_xs if p.header == "grommet" else [], tube)


SLAT = {"narrow": 0.025, "medium": 0.045, "wide": 0.055}


def _venetian(mb, p, w, d, h):
    sw = min(SLAT[p.slat_width], d - 0.006)
    pitch = 1.1 * sw
    t = 0.08 * pitch
    hr = 0.045
    with mb.in_part("rail"):
        G.xprism(mb, [(-d / 2, h - hr), (d / 2, h - hr), (d / 2, h), (-d / 2 + 0.008, h), (-d / 2, h - 0.008)],
                 -w / 2, w / 2, "frame")
    tape_y = sw / 2 + 0.0015
    xs = [-w / 2 + 0.12, w / 2 - 0.12] + ([0.0] if w > 1.2 else [])
    with mb.in_part("slats"):
        mb.box([-w / 2 + 0.003, -sw / 2, 0.0], [w / 2 - 0.003, sw / 2, 0.022], "frame", chamfer=0.003)
        z = 0.022 + pitch * 0.5
        crown = 0.25 * t + 0.0015
        sec = [(-sw / 2, 0.0), (-sw / 4, crown * 0.8), (0.0, crown), (sw / 4, crown * 0.8), (sw / 2, 0.0),
               (sw / 4, crown * 0.8 - t), (0.0, crown - t), (-sw / 4, crown * 0.8 - t)]
        while z + crown + 0.004 < h - hr:
            G.xprism(mb, [(a, b + z) for a, b in sec], -w / 2 + 0.006, w / 2 - 0.006, "front")
            z += pitch
        for x in xs:
            for y in (-tape_y, tape_y):
                mb.box([x - 0.006, y - 0.0007, 0.0], [x + 0.006, y + 0.0007, h - hr], "fabric")
            mb.box([x - 0.0012, -0.0012, 0.0], [x + 0.0012, 0.0012, h - hr], "fabric")

        mb.box([w / 2 - 0.06, -sw / 2 - 0.002, h - hr - 0.55 * h], [w / 2 - 0.054, -sw / 2, h - hr], "frame")


def _roman(mb, p, w, d, h):
    fh = {"narrow": 0.06, "medium": 0.09, "wide": 0.13}[p.slat_width]
    hr = 0.04
    with mb.in_part("rail"):
        mb.box([-w / 2, d / 2 - 0.035, h - hr], [w / 2, d / 2, h], "frame", chamfer=0.003)
    stack = max(2 * fh, min(0.55 * (h - hr), 5 * fh))
    nfold = max(2, int(round(stack / fh)))
    fh = stack / nfold
    yb = d / 2 - 0.025
    th = 0.004
    with mb.in_part("shade"):
        mb.box([-w / 2 + 0.004, yb - th, stack], [w / 2 - 0.004, yb, h - hr], "fabric")
        for k in range(nfold):
            z0 = k * fh
            bulge = (d - 0.025 - th) * (0.65 + 0.35 * (nfold - k) / nfold)
            ang = np.linspace(-math.pi / 2, math.pi / 2, 9)
            outer = [(yb - th - bulge * math.cos(a), z0 + fh / 2 + fh / 2 * math.sin(a)) for a in ang]
            poly = [(yb, z0)] + outer + [(yb, z0 + fh)]
            role = "pattern" if (p.pattern == "border" and k == 0) else "fabric"
            G.xprism(mb, poly, -w / 2 + 0.004, w / 2 - 0.004, role, smooth=True)


LOUVRE_PITCH = {"narrow": 0.05, "medium": 0.075, "wide": 0.11}


def _shutters(mb, p, w, d, h):
    n = 4 if w > 1.2 else 2
    pw = w / n
    st, rt = 0.05, 0.065
    pitch = LOUVRE_PITCH[p.slat_width]
    t = 0.13 * pitch
    ld = d * 0.78
    orn = p.ornament
    mid = h > 0.9
    for i in range(n):
        cx = -w / 2 + pw * (i + 0.5)
        x0, x1 = cx - pw / 2 + (0.0015 if i else 0.0), cx + pw / 2 - (0.0015 if i < n - 1 else 0.0)
        part = f"panel{i}"
        with mb.in_part(part):
            mb.box([x0, -d / 2, 0], [x0 + st, d / 2, h], "frame", chamfer=0.002)
            mb.box([x1 - st, -d / 2, 0], [x1, d / 2, h], "frame", chamfer=0.002)
            rails = [(0.0, rt * 1.4), (h - rt, h)] + ([(h * 0.45 - rt / 2, h * 0.45 + rt / 2)] if mid else [])
            for za, zb in rails:
                mb.box([x0 + st, -d / 2 + 0.004, za], [x1 - st, d / 2 - 0.004, zb], "frame", chamfer=0.002)
            if i < n - 1:
                for zz in (0.15, h - 0.2):
                    mb.box([x1 - 0.004, -d / 2 - 0.0, zz], [x1 + 0.0015, -d / 2 + 0.006, zz + 0.07], "metal")
        lower_panel = orn == "ornate" and mid
        bays = [(rt * 1.4, (h * 0.45 - rt / 2) if mid else h - rt)] + ([(h * 0.45 + rt / 2, h - rt)] if mid else [])
        for b, (za, zb) in enumerate(bays):
            if lower_panel and b == 0:
                with mb.in_part(part):
                    mb.box([x0 + st, -d / 2 + 0.012, za], [x1 - st, d / 2 - 0.012, zb], "frame")
                    mb.box([x0 + st + 0.03, -d / 2 + 0.006, za + 0.03], [x1 - st - 0.03, -d / 2 + 0.012, zb - 0.03],
                           "frame", chamfer=0.006)
                continue
            nl = max(1, int((zb - za) / pitch))
            gap = (zb - za - nl * pitch) / 2
            with mb.in_part(part):
                for k in range(nl):
                    zc = za + gap + pitch * (k + 0.5)
                    sec = G.ellipse(10, ld / 2, t / 2)
                    G.xprism(mb, [(y, z + zc) for y, z in sec], x0 + st, x1 - st, "frame", smooth=True)
            if orn in ("detailed", "ornate"):
                with mb.in_part(part):
                    mb.box([cx - 0.008, -ld / 2 - 0.006, za + gap + pitch * 0.3],
                           [cx + 0.008, -ld / 2 + 0.002, za + gap + pitch * (nl - 0.3)], "frame")


def _roller(mb, p, w, d, h):
    th = 0.0015
    bar_h = 0.03
    if p.hardware == "hidden":
        top = 0.075
        with mb.in_part("hw"):
            G.xprism(mb, [(d / 2, h - top), (d / 2, h), (-d / 2 + 0.012, h), (-d / 2, h - 0.012),
                          (-d / 2, h - top + 0.01), (-d / 2 + 0.01, h - top)], -w / 2, w / 2, "frame")
        yf = -d / 2 + 0.03
        z_top = h - top
    else:
        r = d / 2 - 0.012
        zc = h - r - 0.004
        with mb.in_part("hw"):
            mb.tube([-w / 2 + 0.012, 0.0, zc], [w / 2 - 0.012, 0.0, zc], r, role="frame", segs=20)
            for s in (-1, 1):
                mb.box([s * w / 2 - (0.012 if s > 0 else 0), -d / 2 + 0.004, zc - r - 0.004],
                       [s * w / 2 + (0.012 if s < 0 else 0), d / 2, h], "metal")
        yf = -r
        z_top = zc
    with mb.in_part("fabric"):
        mb.box([-w / 2 + 0.03, yf, bar_h * 0.5], [w / 2 - 0.03, yf + th, z_top + 0.001], "fabric")
        if p.pattern == "border":
            mb.box([-w / 2 + 0.03, yf - 0.0008, bar_h * 0.5], [w / 2 - 0.03, yf, bar_h * 0.5 + 0.12], "pattern")
        G.xprism(mb, [(yf - 0.008, 0.0), (yf + th + 0.008, 0.0), (yf + th + 0.008, bar_h * 0.6),
                      (yf + th, bar_h), (yf, bar_h), (yf - 0.008, bar_h * 0.6)], -w / 2 + 0.025, w / 2 - 0.025,
                 "metal")
        mb.box([-0.004, yf - 0.012, 0.0], [0.004, yf - 0.008, bar_h * 0.6], "metal")


def _pane(mb, p, w, d, h, stained):
    b = 0.022
    with mb.in_part("frame"):
        for (x0, z0, x1, z1) in ((-w / 2, 0, w / 2, b), (-w / 2, h - b, w / 2, h), (-w / 2, b, -w / 2 + b, h - b),
                                 (w / 2 - b, b, w / 2, h - b)):
            mb.box([x0, -d / 2, z0], [x1, d / 2, z1], "frame", chamfer=0.002)
        gy = 0.002
        mb.box([-w / 2 + b, -gy, b], [w / 2 - b, gy, h - b], "glass")
        if stained:
            iw, ih = w - 2 * b, h - 2 * b
            q = max(0.09, min(iw, ih) / 6)
            for sgn in (1, -1):
                v = (q, sgn * q * 1.4)
                k0 = int(-(iw + ih * 2) / q) - 2
                for k in range(k0, -k0):
                    seg = G.clip_segment_rect((k * q, 0.0), v, iw, ih)
                    if seg is None:
                        continue
                    (a0, c0), (a1, c1) = seg
                    G.bar(mb, (a0, c0 + b), (a1, c1 + b), 0.006, -d / 2 + 0.001, d / 2 - 0.001, "metal")
        elif p.ornament in ("detailed", "ornate"):
            mb.box([-0.012, -d / 2 + 0.002, b], [0.012, d / 2 - 0.002, h - b], "frame", chamfer=0.002)
            zc = h * (0.5 if p.ornament == "detailed" else 0.62)
            mb.box([-w / 2 + b, -d / 2 + 0.002, zc - 0.012], [w / 2 - b, d / 2 - 0.002, zc + 0.012], "frame",
                   chamfer=0.002)


def mesh(params, dims, seed):
    w, d, h = (float(v) for v in dims)
    mb = MeshBuilder()
    k = params.kind
    if k in CURTAINS:
        _curtain(mb, params, w, d, h)
    elif k == "venetian":
        _venetian(mb, params, w, d, h)
    elif k == "roman":
        _roman(mb, params, w, d, h)
    elif k == "shutters":
        _shutters(mb, params, w, d, h)
    elif k == "roller":
        _roller(mb, params, w, d, h)
    else:
        _pane(mb, params, w, d, h, stained=(k == "stained"))
    return mb.build()
