from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from ..core import materials as mt
from ..core.mesh import MeshBuilder, Rx, T
from ..core.params import spec
from ..core.tokens import TOKENS
from ..window import _dgeo as G

GV = 2
CAT = "panelling"


@dataclass(frozen=True)
class Params:
    kind: Literal["slats", "panels", "fabric", "acoustic", "cork", "wallpaper", "texture", "formwork",
                  "decor"] = "slats"
    zone: Literal["floor", "raised"] = "floor"
    spacing: Literal["fine", "medium", "wide"] = "medium"
    coverage: Literal["full", "behind_piece", "half"] = "full"
    wallpaper_motif: Literal["geometric", "damask", "stripe", "botanical"] = "geometric"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"


PARAMS = {

    "kind": spec(("slats", "narrow vertical wooden battens"), ("panels", "wood panels"),
                 ("fabric", "padded cloth-covered panels"), ("acoustic", "felt acoustic tiles"), ("cork", "cork board"),
                 ("wallpaper", "printed wall covering with a repeating motif"),
                 ("texture", "brick or concrete surface"), ("formwork", "concrete formwork marks"),
                 ("decor", "decorative wall graphic"),
                 note="9 values, fixed by the slot (feature_wall / acoustic_treatment / wall_decoration own it)"),
    "zone": spec(("floor", "wall piece that starts at the floor"), ("raised", "wall piece above a window or door"),
                 note="2 values, fixed by the slot (kit z); never asked"),
    "spacing": spec(("fine", "narrow, tight slats or panels"), ("medium", "standard spacing"),
                    ("wide", "wide boards or panels"), ordered=True, axis="narrow -> wide", default="medium"),
    "coverage": spec(("full", "covers the whole wall"), ("behind_piece", "a panel behind the sofa or bed only"),
                     ("half", "lower half of the wall")),
    "wallpaper_motif": spec(("geometric", "geometric pattern"), ("damask", "ornate damask"), ("stripe", "stripes"),
                            ("botanical", "leaves and small flowers"),
                            note="botanical: build_proc pattern kind"),
    "wood_tone": TOKENS["wood_tone"], "ornament": TOKENS["ornament"],
}
JOINTS = ()
EXEMPT = ()


def __getattr__(name):
    if name == "KIT_KIND":
        from . import legacy as _L
        return _L.KIT_KIND
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def kind_of(slot):
    if slot is None:
        return "slats"
    b = slot.base
    if b == "feature_panels":
        km = G.kit_mats(slot)
        return "fabric" if any(str((km.get(k) or {}).get("acg", "")).startswith("acg:Fabric") for k in km) else \
            "panels"
    from . import legacy as _L
    if b in _L.KIT_KIND:
        return _L.KIT_KIND[b]
    s = G.kit_mat(slot, "s")
    if s is None:
        return "decor"
    return "wallpaper" if "pat" in s else "texture"


def default_for(slot):
    return {"kind": kind_of(slot), "zone": "raised" if G.kit_z(slot) > 0.05 else "floor"}


def keeps_kit(slot):
    return kind_of(slot) == "decor"


def constrain(room, plan, slot=None):
    if slot is None:
        return {}
    k = kind_of(slot)
    out = {"kind": (k,), "zone": ("raised" if G.kit_z(slot) > 0.05 else "floor",)}
    orn = (slot.tokens or {}).get("ornament", "plain")
    out["spacing"] = PARAMS["spacing"].values if k in ("slats", "panels", "fabric", "acoustic") else ("medium",)
    if k in ("slats", "panels"):
        out["coverage"] = ("full", "behind_piece") + (("half",) if orn != "plain" else ())
    else:
        out["coverage"] = ("full",)

    out["wallpaper_motif"] = PARAMS["wallpaper_motif"].values if (k == "wallpaper" and room != "children_room") \
        else ("geometric",)
    return out


def dims(params, envelope):
    return tuple(envelope)


def materials(params, P, M, slot=None):
    k = params.kind
    wall = mt.paint(M, getattr(P, "wall_hex", None) or "#efece6", 0.9)
    out = {}
    if k in ("slats", "panels"):
        out["frame"] = mt.wood(P, M, params.wood_tone, tile=0.8)
        out["gap"] = mt.gap()
        if k == "slats":
            aid = mt.WOOD_TONE[params.wood_tone][0]
            out["gap"] = {"acg": aid, "tile": [0.8, 0.8], "rough": 0.7, "mul": mt._rgb(SLAT_BACK[params.wood_tone])}
    elif k == "fabric":
        km = G.kit_mats(slot)
        fabs = [km[x] for x in sorted(km) if str((km[x] or {}).get("acg", "")).startswith("acg:Fabric")]
        f0 = dict(fabs[0]) if fabs else {"acg": "acg:Fabric034", "tile": [0.5, 0.5], "rough": 0.85}
        out["fabric"] = f0
        out["pillow"] = dict(fabs[1]) if len(fabs) > 1 else dict(f0)
        out["frame"] = mt.wood(P, M, params.wood_tone, tile=0.8)
        out["gap"] = mt.gap()
    elif k == "acoustic":
        km = G.kit_mats(slot)
        fl = [km[x] for x in sorted(km) if isinstance(km[x], dict)] or \
            [{"acg": "acg:Fabric034", "tile": [0.5, 0.5], "rough": 0.9}]
        for role, i in zip(ACOUSTIC_ROLES, range(4)):
            out[role] = dict(fl[i % len(fl)])
        out["gap"] = mt.gap()
    elif k == "cork":
        out["top"] = G.kit_mat(slot, "ck", default={"acg": "acg:Cork002", "tile": [0.5, 0.5]})
        out["frame"] = G.kit_mat(slot, "fr", default={"rgb": [0.23, 0.16, 0.12], "rough": 0.6})
    elif k == "wallpaper":
        s = G.kit_mat(slot, "s", default={"pat": {"kind": "diamond", "cols": [[0.85, 0.8, 0.7], [0.5, 0.4, 0.3]],
                                                  "tile": [0.5, 0.5], "n": 2}, "rough": 0.75})
        cols = (s.get("pat") or {}).get("cols") or [[0.85, 0.8, 0.7], [0.5, 0.4, 0.3]]
        tile = (s.get("pat") or {}).get("tile") or [0.5, 0.5]
        kit_kind = (s.get("pat") or {}).get("kind", "diamond")
        kind, n = {"geometric": (kit_kind, (s.get("pat") or {}).get("n", 2)), "damask": ("damask", 1),
                   "stripe": ("stripes", 4), "botanical": ("botanical", 2)}[params.wallpaper_motif]

        tl = list(tile) if params.wallpaper_motif == "geometric" else \
            ([0.6, 0.6] if params.wallpaper_motif == "botanical" else
             [0.5, 0.5] if params.wallpaper_motif == "damask" else [0.45, 0.45])
        out["pattern"] = {"pat": {"kind": kind, "cols": [list(c) for c in cols], "tile": tl, "n": n},
                          "tile": tl, "rough": s.get("rough", 0.75)}
    elif k == "texture":
        out["pattern"] = G.kit_mat(slot, "s", default={"acg": "acg:Bricks051", "tile": [1.0, 1.0]})
    elif k == "formwork":
        out["frame"] = G.kit_mat(slot, "j", default={"rgb": [0.36, 0.35, 0.33], "rough": 0.9})
        out["gap"] = G.kit_mat(slot, "t", default={"rgb": [0.13, 0.12, 0.12], "rough": 0.9})
    else:
        bg = G.kit_mat(slot, "bg")
        if bg and "pat" in bg:
            out["pattern"] = bg
        else:
            cols = G.kit_colours(slot)[:4] or [[0.96, 0.95, 0.9], [0.9, 0.22, 0.21]]
            kind = "mosaic" if (slot is not None and slot.base == "geo_blocks") else "dots"
            out["pattern"] = {"pat": {"kind": kind, "cols": cols, "tile": [0.88, 0.76], "n": 2},
                              "tile": [0.88, 0.76], "rough": 0.7}
    if params.coverage != "full":
        out["front"] = wall
    return out


ACOUSTIC_ROLES = ("fabric", "pillow", "throw", "bedding")

SLAT_BACK = {"bleached": "#6f685c", "light_oak": "#5a4530", "honey": "#4a3220", "walnut": "#2b2119",
             "espresso": "#1c1510"}


def _skin(mb, x0, x1, z0, z1, d, role, t=0.003, part="skin"):
    mb.box([x0, d / 2 - t, z0], [x1, d / 2, z1], role, part=part)


def _rail(mb, x0, x1, z, d, orn, role="frame", part="panel"):
    if orn in ("plain", "simple"):
        poly = [(d / 2, z - 0.02), (d / 2, z + 0.02), (-d / 2 + 0.006, z + 0.02), (-d / 2, z + 0.014),
                (-d / 2, z - 0.02)]
    else:
        poly = [(d / 2, z - 0.03), (d / 2, z + 0.03), (-d / 2 + 0.012, z + 0.03), (-d / 2 + 0.004, z + 0.022),
                (-d / 2, z + 0.008), (-d / 2 + 0.006, z - 0.004), (-d / 2 + 0.006, z - 0.012),
                (-d / 2 + 0.014, z - 0.03)]
    G.xprism(mb, poly, x0 + 0.001, x1 - 0.001, role, part=part)


def _slats(mb, p, x0, x1, z0, z1, d, proud=False):
    sw, pitch = {"fine": (0.022, 0.034), "medium": (0.045, 0.085), "wide": (0.095, 0.11)}[p.spacing]
    bt = 0.004
    with mb.in_part("panel"):
        mb.box([x0, d / 2 - bt, z0], [x1, d / 2, z1], "gap")
        n = max(1, int((x1 - x0 + pitch - sw) / pitch))
        off = x0 + ((x1 - x0) - (n - 1) * pitch - sw) / 2
        ch = min(0.004, sw * 0.15)
        y0, y1 = -d / 2 + (RECESS if proud else 0.0), d / 2 - bt
        for i in range(n):
            a = off + i * pitch
            pts = [(a, y1), (a + sw, y1), (a + sw, y0 + ch), (a + sw - ch, y0), (a + ch, y0), (a, y0 + ch)]
            mb.prism(pts, z0, z1, "frame")


def _panels(mb, p, x0, x1, z0, z1, d, wainscot, proud=False):
    orn = p.ornament
    pwid = {"fine": 0.4, "medium": 0.6, "wide": 0.9}[p.spacing]
    bt = 0.006
    rail = orn == "ornate" and not wainscot and z1 - z0 >= 1.2
    zc = z1
    z1 = z1 - 0.002 if rail else z1
    yf = -d / 2 + (RECESS if (proud or rail) else 0.0)
    with mb.in_part("panel"):
        mb.box([x0, d / 2 - bt, z0], [x1, d / 2, z1], "frame")
        if orn == "plain":
            n = max(1, int(round((x1 - x0) / (pwid / 3))))
            bw = (x1 - x0) / n
            for i in range(n):
                a = x0 + i * bw
                mb.box([a + 0.002, yf, z0], [a + bw - 0.002, d / 2 - bt, z1], "frame", chamfer=0.003)
                if i:
                    mb.box([a - 0.002, -d / 2 + 0.008, z0], [a + 0.002, d / 2 - bt, z1], "gap")
            return
        st = 0.08 if orn == "simple" else 0.1
        fy = yf

        if wainscot or z1 - z0 < 1.2:
            rows = [(z0, z1)]
        else:
            top_rows = max(1, int(round((z1 - z0 - 0.9) / 0.85)))
            rows = [(z0, z0 + 0.9)] + [(z0 + 0.9 + (z1 - z0 - 0.9) * k / top_rows,
                                        z0 + 0.9 + (z1 - z0 - 0.9) * (k + 1) / top_rows) for k in range(top_rows)]
        n = max(1, int(round((x1 - x0 - st) / pwid)))
        cw = (x1 - x0 - st) / n
        yb = d / 2 - bt
        for i in range(n + 1):
            a = x0 + i * cw
            mb.box([a, fy, z0], [a + st, yb, z1], "frame", chamfer=0.002)
        for za, zb in rows:
            for zz in (za, zb - st):
                for i in range(n):
                    mb.box([x0 + i * cw + st, fy, zz], [x0 + (i + 1) * cw, yb, zz + st], "frame", chamfer=0.002)
            for i in range(n):
                fx0, fx1 = x0 + i * cw + st, x0 + (i + 1) * cw
                fz0, fz1 = za + st, zb - st
                if fz1 - fz0 < 0.05:
                    continue
                if orn == "simple":
                    mb.box([fx0, fy + 0.008, fz0], [fx1, yb, fz1], "frame")
                else:
                    mb.box([fx0, fy + 0.0075, fz0], [fx1, yb, fz1], "frame")
                    mb.box([fx0 + 0.035, fy + 0.003, fz0 + 0.035], [fx1 - 0.035, fy + 0.0075, fz1 - 0.035], "frame",
                           chamfer=0.004)
                    for (a0, b0, a1, b1) in ((fx0, fz0, fx1, fz0 + 0.012), (fx0, fz1 - 0.012, fx1, fz1),
                                             (fx0, fz0 + 0.012, fx0 + 0.012, fz1 - 0.012),
                                             (fx1 - 0.012, fz0 + 0.012, fx1, fz1 - 0.012)):
                        mb.box([a0, fy + 0.004, b0], [a1, fy + 0.008, b1], "frame", chamfer=0.002)
        if rail:
            _rail(mb, x0, x1, z0 + 0.9, d, orn)
            G.xprism(mb, [(d / 2, zc - 0.1), (d / 2, zc), (-d / 2, zc), (-d / 2, zc - 0.02), (-d / 2 + 0.01, zc - 0.05),
                          (d / 2 - bt - 0.004, zc - 0.1)], x0 + 0.001, x1 - 0.001, "frame", part="panel")


def _fabric(mb, p, x0, x1, z0, z1, d):
    pwid = {"fine": 0.35, "medium": 0.55, "wide": 0.85}[p.spacing]
    bt, fr = 0.005, 0.03
    with mb.in_part("panel"):
        mb.box([x0, d / 2 - bt, z0], [x1, d / 2, z1], "frame")
        nx = max(1, int(round((x1 - x0) / pwid)))
        nz = max(1, int(round((z1 - z0) / 0.7)))
        cw, chh = (x1 - x0) / nx, (z1 - z0) / nz
        xs = [min(max(x0 + i * cw - fr / 2, x0), x1 - fr) for i in range(nx + 1)]
        for a in xs:
            mb.box([a, -d / 2 + 0.01, z0], [a + fr, d / 2 - bt, z1], "frame", chamfer=0.002)
        for k in range(nz + 1):
            c = min(max(z0 + k * chh - fr / 2, z0), z1 - fr)
            for a, b in zip(xs[:-1], xs[1:]):
                mb.box([a + fr, -d / 2 + 0.01, c], [b, d / 2 - bt, c + fr], "frame", chamfer=0.002)
        for i in range(nx):
            for k in range(nz):
                cx, cz = x0 + (i + 0.5) * cw, z0 + (k + 0.5) * chh
                sx, sz = cw - fr - 0.002, chh - fr - 0.002
                yb = d / 2 - bt
                mb.rbox([cx, (yb - d / 2) / 2, cz], [sx, yb + d / 2, sz], "fabric" if (i + k) % 2 == 0 else "pillow",
                        r=min(0.02, (yb + d / 2) * 0.45), seg=2, crown=0.0)


def _acoustic(mb, p, x0, x1, z0, z1, d):
    tw = {"fine": 0.3, "medium": 0.56, "wide": 1.1}[p.spacing]
    gap, bt = 0.01, 0.004
    with mb.in_part("panel"):
        mb.box([x0, d / 2 - bt, z0], [x1, d / 2, z1], "gap")
        nx = max(1, int(round((x1 - x0) / tw)))
        nz = max(1, int(round((z1 - z0) / max(0.6, tw))))
        cw, chh = (x1 - x0) / nx, (z1 - z0) / nz
        for i in range(nx):
            for k in range(nz):
                a, c = x0 + i * cw + (gap / 2 if i else 0), z0 + k * chh + (gap / 2 if k else 0)
                b, e = x0 + (i + 1) * cw - (gap / 2 if i < nx - 1 else 0), z0 + (k + 1) * chh - (gap / 2 if k < nz - 1
                                                                                             else 0)
                role = ACOUSTIC_ROLES[(i + 2 * k) % 4]
                mb.box([a, -d / 2, c], [b, d / 2 - bt, e], role, chamfer=min(0.008, (d - bt) * 0.3))


def _formwork(mb, w, d, h):
    nx, nz = max(1, round(w / 1.2)), max(1, round(h / 0.6))
    pw, ph, lw = w / nx, h / nz, 0.015
    with mb.in_part("panel"):
        mb.box([-w / 2, d / 2 - 0.002, 0], [w / 2, d / 2, h], "frame")
        for i in range(nx + 1):
            x = min(max(-w / 2 + i * pw, -w / 2 + lw / 2), w / 2 - lw / 2)
            mb.box([x - lw / 2, -d / 2 + 0.002, 0], [x + lw / 2, d / 2 - 0.002, h], "frame")
        xs = [min(max(-w / 2 + i * pw, -w / 2 + lw / 2), w / 2 - lw / 2) for i in range(nx + 1)]
        for k in range(1, nz):
            for a, b in zip(xs[:-1], xs[1:]):
                mb.box([a + lw / 2, -d / 2 + 0.002, k * ph - lw / 2], [b - lw / 2, d / 2 - 0.002, k * ph + lw / 2],
                       "frame")
        for i in range(nx):
            for k in range(nz):
                for fx in (0.25, 0.75):
                    cx, cz = -w / 2 + (i + fx) * pw, (k + 0.5) * ph
                    ring = G.ellipse(12, 0.015, 0.015)
                    with mb.at(T(cx, d / 2 - 0.002, cz) @ Rx(math.pi / 2)):
                        mb.prism(ring, 0.0, d - 0.002, "gap")


def _cork(mb, w, d, h):
    fr = 0.04
    with mb.in_part("panel"):
        mb.box([-w / 2 + fr, -d / 2 + 0.006, fr], [w / 2 - fr, d / 2, h - fr], "top")
        for (a, c, b, e) in ((-w / 2, 0, w / 2, fr), (-w / 2, h - fr, w / 2, h), (-w / 2, fr, -w / 2 + fr, h - fr),
                             (w / 2 - fr, fr, w / 2, h - fr)):
            mb.box([a, -d / 2, c], [b, d / 2, e], "frame", chamfer=0.003)


WAINSCOT_Z = 0.95
RECESS = 0.003
BEHIND_W, BEHIND_MIN_SPAN = 2.6, 1.8


def mesh(params, dims, seed):
    w, d, h = (float(v) for v in dims)
    mb = MeshBuilder()
    k = params.kind
    if k in ("slats", "panels"):
        cov = params.coverage
        x0, x1, z0, z1 = -w / 2, w / 2, 0.0, h
        plain = []
        if cov != "full" and params.zone == "raised":
            plain = [(x0, x1, 0.0, h)]
            x0 = None
        elif cov == "half":
            z1 = min(h, WAINSCOT_Z)
            if z1 < h:
                plain = [(x0, x1, z1, h)]
        elif cov == "behind_piece":
            if w < BEHIND_MIN_SPAN:
                plain = [(x0, x1, 0.0, h)]
                x0 = None
            elif w > BEHIND_W + 0.1:
                x0, x1 = -BEHIND_W / 2, BEHIND_W / 2
                plain = [(-w / 2, x0, 0.0, h), (x1, w / 2, 0.0, h)]
        for (a, b, c, e) in plain:
            _skin(mb, a, b, c, e, d, "front", part="panel")
        if x0 is not None:
            cap = cov == "half" and z1 < h
            if k == "slats":
                _slats(mb, params, x0, x1, z0, z1, d, proud=cap)
            else:
                _panels(mb, params, x0, x1, z0, z1, d, wainscot=(cov == "half"), proud=cap)
            if cap:
                _rail(mb, x0, x1, z1 - 0.018, d, params.ornament)
        if x0 is None or (cov != "full"):


            if x0 is None:
                mb.box([-w / 2, -d / 2, 0.0], [w / 2, d / 2 - 0.003, min(0.08, h)], "front", chamfer=0.002,
                       part="panel")
    elif k == "fabric":
        _fabric(mb, params, -w / 2, w / 2, 0.0, h, d)
    elif k == "acoustic":
        _acoustic(mb, params, -w / 2, w / 2, 0.0, h, d)
    elif k == "cork":
        _cork(mb, w, d, h)
    elif k == "formwork":
        _formwork(mb, w, d, h)
    else:
        mb.box([-w / 2, -d / 2, 0.0], [w / 2, d / 2, h], "pattern", part="panel")
    return mb.build()
