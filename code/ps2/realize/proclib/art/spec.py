from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from ..core import materials as mt
from ..core.mesh import MeshBuilder, Rz, T
from ..core.params import spec
from ..core.tokens import TOKENS
from ..lamps import _geo as G

GV = 1
CAT = "art"
TAU = 2 * math.pi
PIECES = ("canvas", "hanging", "map", "mirror", "round_mirror", "cabinet")
MIRRORS = ("mirror", "round_mirror", "cabinet")


@dataclass(frozen=True)
class Params:
    piece: Literal["canvas", "hanging", "map", "mirror", "round_mirror", "cabinet"] = "canvas"
    frame: Literal["none", "thin_black", "thin_wood", "white_mat", "gilded", "black_mat"] = "thin_black"
    content: Literal["abstract", "landscape", "botanical", "geometric", "photo", "portrait"] = "abstract"
    mirror_frame: Literal["none", "thin_metal", "wood", "ornate"] = "thin_metal"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    metal_finish: Literal["matte_black", "brass", "chrome", "brushed_steel", "aged_bronze"] = "matte_black"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"
    edge: Literal["crisp", "soft", "rounded"] = "crisp"


PARAMS = {
    "piece": spec(("canvas", "framed or unframed picture"), ("hanging", "woven textile hanging on a rod"),
                  ("map", "world map board"), ("mirror", "rectangular wall mirror"), ("round_mirror", "round mirror"),
                  ("cabinet", "mirrored medicine cabinet"),
                  note="slot-fixed: set by the kit piece (type, id, bathroom mirror_type, gallery art_type); never "
                       "asked; mesh() sees only params"),
    "frame": spec(("none", "unframed canvas"), ("thin_black", "thin black frame"), ("thin_wood", "thin wooden frame"),
                  ("white_mat", "white frame with a wide mat"), ("gilded", "ornate gold frame"),
                  ("black_mat", "thin black frame with a wide white mat"),
                  default="thin_black", note="black_mat added: the kit photos' look"),
    "content": spec(("abstract", "abstract painting"), ("landscape", "landscape painting"),
                    ("botanical", "botanical print"), ("geometric", "geometric print"),
                    ("photo", "black-and-white photograph"), ("portrait", "portrait painting"),
                    note="§5.3 plus `portrait` (the gallery kit's portrait canvases); fixed on the old schema-label "
                         "path where a schema attribute owns the picture (gallery art_type, library decor_theme; "
                         "legacy.py)"),

    "mirror_frame": spec(("none", "frameless"), ("thin_metal", "thin metal surround"), ("wood", "wooden frame"),
                         ("ornate", "ornate carved frame"), default="thin_metal"),
    "wood_tone": TOKENS["wood_tone"], "metal_finish": TOKENS["metal_finish"], "ornament": TOKENS["ornament"],
    "edge": TOKENS["edge"],
}


SLOTS = {
    ("living_room", "painting", "art", "canvas"): (0.45, 0.035, 0.39),
    ("living_room", "painting", "art", "canvas_large"): (1.5, 0.035, 1.0),
    ("bedroom", "painting", "art", "canvas"): (0.324, 0.035, 0.45),
    ("library", "painting", "art", "canvas"): (0.9, 0.035, 1.25),
    ("kitchen", "painting", "art", "canvas"): (0.5, 0.035, 0.65),
    ("bathroom", "painting", "art", "canvas"): (0.28, 0.035, 0.36),
    ("children_room", "painting", "art", "canvas"): (0.4, 0.035, 0.5),
    ("children_room", "painting", "world_map", "map"): (0.8, 0.025, 0.26),
    ("waiting_room", "painting", "art", "canvas"): (0.4485, 0.035, 0.4),
    ("gallery", "painting", "art", "canvas"): (0.6, 0.039, 0.8),
    ("gallery", "painting", "art", "canvas_tall"): (0.29, 0.039, 0.9),
    ("gallery", "painting", "art", "hanging"): (0.9, 0.039, 1.2),
    ("bathroom", "mirror", "mirror", "mirror"): (1.15, 0.014, 1.02),
    ("bathroom", "mirror", "mirror", "ornate"): (0.775, 0.104, 1.1515),
    ("bathroom", "mirror", "mirror", "cabinet"): (0.8058, 0.4036, 0.7),
    ("bathroom", "mirror", "mirror", "round_mirror"): (0.564, 0.018, 0.564),
    ("bathroom", "mirror", "mirror", "round_small"): (0.304, 0.018, 0.304),
    ("bathroom", "mirror", "mirror", "rect_small"): (0.26, 0.018, 0.46),
}


JOINTS = (("mirror", "frame*"), ("frame*", "mirror"), ("canvas", "frame*"), ("frame*", "canvas"), ("mat", "frame*"), ("frame*", "mat"), ("canvas", "mat"),
          ("mat", "canvas"), ("relief", "*"), ("*", "relief"), ("fillet", "*"), ("*", "fillet"), ("plate", "*"),
          ("*", "plate"), ("standoff", "*"), ("*", "standoff"), ("orn*", "*"), ("*", "orn*"), ("door*", "body"),
          ("body", "door*"), ("rod", "*"), ("*", "rod"), ("fringe", "*"), ("*", "fringe"), ("cloth", "*"),
          ("*", "cloth"), ("item*", "*"), ("*", "item*"))

GREYS = [["#e8e8e6", "#a9a9a7", "#3c3c3b", "#1b1b1b"], ["#d6d6d4", "#8a8a88", "#2a2a2a", "#f2f2f0"],
         ["#c8c8c6", "#6e6e6c", "#202020", "#ededeb"]]
PORTRAIT = ["#15110d", "#dcb28a", "#ece4d2", "#4a3a26"]
BOTANICAL = ["#3f6b35", "#7fa65a", "#6b4f2f", "#f3eee2"]
MAPCOL = ["#6aa84f", "#d9c27a", "#3d7fb8", "#3d7fb8"]
BOTTLES = ["#2e6a8a", "#c8784e", "#e8dccb", "#f2f2f0"]
SLOT_UV = ((0.80, 0.80), (0.72, 0.50), (0.50, 0.50), (0.98, 0.50))
DEFAULT_COLS = ["#c8553d", "#f2d0a4", "#2d4f6c", "#e8b44a"]


def _kit_mats(slot):
    return (((slot.kit or {}).get("proc") or {}).get("mats") or {}) if slot is not None else {}


def _kit_parts(slot):
    return (((slot.kit or {}).get("proc") or {}).get("parts") or []) if slot is not None else []


def piece_of(slot) -> str:
    if slot is None:
        return "canvas"
    m = _kit_mats(slot)
    if slot.typ == "mirror":
        if any(p.get("p") == "cyl" and p.get("ax") == "y" and p.get("m") == "mr" for p in _kit_parts(slot)):
            return "round_mirror"
        if slot.plan:
            from . import legacy as _L
            if _L.plan_cabinet(slot.plan):
                return "cabinet"
        if "cb" in m and slot.envelope[1] > 0.2:
            return "cabinet"
        return "mirror"
    if slot.base == "world_map" or {"o", "g", "s"} <= set(m):
        return "map"
    if "cl" in m and "rd" in m:
        return "hanging"
    return "canvas"


def _is_grey(cols):
    return all(max(c[:3]) - min(c[:3]) < 0.06 for c in cols)


def kit_canvas(slot):
    m = _kit_mats(slot)
    for k in ("cv", "im"):
        if k in m and "pat" in m[k]:
            return m[k]
    return None


def kit_content(slot) -> str:
    m = _kit_mats(slot)
    if "sk" in m:
        return "portrait"
    cv = kit_canvas(slot)
    if cv is None:
        return "abstract"
    k, cols = cv["pat"].get("kind"), cv["pat"].get("cols") or []
    if k in ("mural", "fresco"):
        return "photo" if cols and _is_grey(cols) else "landscape"
    if k in ("mosaic", "dots", "foam"):
        return "abstract"
    return "geometric"


def owned_content(room, plan, slot):
    if not plan:
        return None
    from . import legacy as _L
    return _L.owned_content(room, plan, slot)


def kit_frame(slot) -> str:
    m = _kit_mats(slot)
    fr = m.get("fr")
    if fr is None:
        return "none"
    if float(fr.get("metal") or 0) > 0.5:
        return "gilded"
    if "acg" in fr:
        return "thin_wood"
    if "mt" in m:
        rgb = fr.get("rgb") or [0, 0, 0]
        return "white_mat" if min(rgb) > 0.8 else "black_mat"
    rgb = fr.get("rgb") or [0, 0, 0]
    return "white_mat" if min(rgb) > 0.8 else "thin_black"


_MOVED = ("GALLERY_CONTENT", "MIRROR_KIND")


def __getattr__(name):
    if name in _MOVED:
        from . import legacy as _L
        return getattr(_L, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _mirror_kind(slot):
    k = None
    if slot is not None and slot.room == "bathroom" and slot.plan:
        from . import legacy as _L
        k = _L.mirror_kind(slot.plan)
    if k is None and slot is not None and "gd" in _kit_mats(slot) and "ag" in _kit_mats(slot):
        k = "ornate"
    return k


def default_for(slot) -> dict:
    pc = piece_of(slot)
    d = {"piece": pc}
    if pc in MIRRORS:
        k = _mirror_kind(slot)
        if k is None:
            d["mirror_frame"] = "thin_metal"
        elif k == "ornate":
            d["mirror_frame"] = "ornate"
        else:
            from . import legacy as _L
            d["mirror_frame"] = _L.mirror_frame_default(k)
        d["frame"], d["content"] = "none", "abstract"
        return d
    d["mirror_frame"] = "none"
    if pc == "hanging":
        d.update(frame="none", content="geometric")
    elif pc == "map":
        d.update(frame="thin_wood", content="landscape")
    else:
        d["frame"] = kit_frame(slot)
        d["content"] = owned_content(slot.room, slot.plan, slot) or kit_content(slot)
    return d


def constrain(room, plan, slot=None):
    if slot is None:
        return {}
    pc = piece_of(slot)
    a = {"piece": (pc,)}
    if pc in MIRRORS:
        a["frame"], a["content"] = ("none",), ("abstract",)
        k = _mirror_kind(slot)
        if k == "ornate":
            a["mirror_frame"] = ("ornate",)
        elif k is not None:
            from . import legacy as _L
            a["mirror_frame"] = _L.mirror_frames(k)
        elif pc == "cabinet":
            a["mirror_frame"] = ("none", "thin_metal", "wood")
        else:
            orn = (slot.tokens or {}).get("ornament", "plain")
            a["mirror_frame"] = ("none", "thin_metal", "wood") + (("ornate",) if orn in ("detailed", "ornate") else ())
        return a
    a["mirror_frame"] = ("none",)
    if pc == "hanging":
        a["frame"], a["content"] = ("none",), ("geometric",)
        return a
    if pc == "map":
        a["frame"], a["content"] = ("thin_wood",), ("landscape",)
        return a
    own = owned_content(room, plan, slot)
    if own:
        a["content"] = (own,)
    if plan:
        from . import legacy as _L
        fr = _L.owned_frames(room, plan)
        if fr:
            a["frame"] = fr
    return a


def dims(params, envelope):
    return tuple(float(v) for v in envelope)


MAT_FRAMES = ("white_mat", "black_mat")


def frame_width(frame, w, h):
    m = min(w, h)
    return {"none": 0.0, "thin_black": float(np.clip(0.07 * m, 0.016, 0.028)),
            "thin_wood": float(np.clip(0.09 * m, 0.022, 0.045)), "white_mat": float(np.clip(0.06 * m, 0.016, 0.026)),
            "black_mat": float(np.clip(0.06 * m, 0.016, 0.026)),
            "gilded": float(np.clip(0.13 * m, 0.045, 0.11))}[frame]


def mat_width(w, h, fw):
    return float(np.clip(0.14 * min(w, h), 0.035, 0.11))


def rebate_y(frame_kind, d):
    return -d / 2 + (min(0.012, 0.35 * d) if frame_kind == "gilded" else min(0.006, 0.3 * d))


def moulding(kind, fw, d, ornament, lip=None):
    yb, yf = d / 2, -d / 2
    lip = min(0.006, fw / 3) if lip is None else lip
    ry = rebate_y(kind, d)
    orn = ornament
    if kind == "gilded":
        pts = [(0.0, yb), (0.0, yf + 0.35 * d)]
        for t in np.linspace(0.15, 0.85, 4):
            pts.append((0.22 * fw * t, yf + 0.35 * d - 0.3 * d * math.sin(t * math.pi / 2)))
        rb = min(0.09 * fw, 0.3 * d)
        cb = (0.3 * fw, yf + rb)
        if orn != "plain":
            for a in np.linspace(math.pi, 0.0, 6):
                pts.append((cb[0] + rb * math.cos(a), cb[1] - rb * math.sin(a)))
        else:
            pts += [(0.3 * fw, yf)]
        pts += [(0.5 * fw, yf + 0.12 * d), (0.62 * fw, yf + 0.1 * d)]
        if orn in ("detailed", "ornate"):
            rb2 = min(0.05 * fw, 0.15 * d)
            for a in np.linspace(math.pi, 0.0, 5):
                pts.append((0.72 * fw + rb2 * math.cos(a), yf + 0.16 * d - rb2 * math.sin(a)))
        pts += [(0.86 * fw, yf + 0.22 * d), (fw, ry - 0.0005)]
    else:
        if orn == "plain":
            face = [(0.0, yf), (fw, yf)]
        elif orn == "simple":
            r = min(0.35 * fw, 0.4 * d)
            face = [(r * (1 - math.cos(a)), yf + r - r * math.sin(a)) for a in np.linspace(0, math.pi / 2, 4)] + \
                [(fw, yf)]
            face = [(0.0, yf + r)] + face[1:]
        else:
            st = 0.25 * d
            rb = min(0.12 * fw, 0.5 * st)
            face = [(0.0, yf + st), (0.3 * fw, yf + st), (0.3 * fw, yf + 0.5 * st)]
            for a in np.linspace(math.pi, 0.0, 5):
                face.append((0.5 * fw + rb * math.cos(a), yf + 0.5 * st - rb * math.sin(a)))
            face += [(0.72 * fw, yf), (fw, yf)]
            if orn == "ornate":
                face = face[:-1] + [(0.86 * fw, yf + 0.06 * d), (fw, yf + 0.14 * d)]
        pts = [(0.0, yb)] + face
    pts += [(fw, ry), (fw - lip, ry), (fw - lip, yb)]
    out = np.array(pts, float)
    out[:, 1] = np.clip(out[:, 1], yf, yb)
    out[:, 0] = np.clip(out[:, 0], 0.0, fw)
    return [tuple(p) for p in out]


def frame_ring(mb, kind, w, h, fw, d, ornament, role="frame", part="frame", outline_kind="rect", rc=0.0, n=48,
               z0=0.0):
    prof = moulding(kind, fw, d, ornament)
    with mb.in_part(part), mb.at(T(0, 0, z0)):
        G.ring_loft(mb, outline_kind, w, h, prof, role, rc=rc, n=n, closed=True)


def _uv_slot(k):
    return SLOT_UV[k]


def _clip_poly(o, lo, hi):
    o = np.asarray(o, float)
    o[:, 0] = np.clip(o[:, 0], lo[0], hi[0])
    o[:, 1] = np.clip(o[:, 1], lo[1], hi[1])
    return o


def relief(mb, content, x0, x1, z0, z1, yf):
    iw, ih = x1 - x0, z1 - z0
    cx = (x0 + x1) / 2
    lo, hi = (x0 + 0.002, z0 + 0.002), (x1 - 0.002, z1 - 0.002)
    with mb.in_part("relief"):
        def ell(c, rx, rz, slot, k, n=20):
            a = np.arange(n) * TAU / n
            o = _clip_poly(np.c_[c[0] + rx * np.cos(a), c[1] + rz * np.sin(a)], lo, hi)
            G.poly_relief(mb, o, yf - 0.0012 - 0.0004 * k, yf + 0.0004, "pattern", uv_const=_uv_slot(slot))
        if content == "portrait":
            ell((cx, z0 + 0.16 * ih), 0.42 * iw, 0.3 * ih, 0, 0)
            ell((cx, z0 + 0.40 * ih), 0.17 * iw, 0.06 * ih, 2, 1)
            ell((cx, z0 + 0.70 * ih), 0.20 * iw, 0.20 * ih, 0, 2)
            ell((cx, z0 + 0.62 * ih), 0.16 * iw, 0.20 * ih, 1, 3)
            return

        sw = max(0.003, 0.012 * iw)
        st = np.array([[cx - sw / 2, z0 + 0.1 * ih], [cx + sw / 2, z0 + 0.1 * ih], [cx + sw / 2, z0 + 0.88 * ih],
                       [cx - sw / 2, z0 + 0.88 * ih]])
        G.poly_relief(mb, st, yf - 0.0012, yf + 0.0004, "pattern", uv_const=_uv_slot(2))
        for k in range(6):
            zt = z0 + (0.22 + 0.11 * k) * ih
            side = -1 if k % 2 == 0 else 1
            L = min((0.36 - 0.03 * k) * iw, 0.3 * ih)
            wd = 0.32 * L
            phi = math.radians(32 + 4 * k)
            dvec = np.array([side * math.cos(phi), math.sin(phi)])
            nvec = np.array([-dvec[1], dvec[0]])
            t = np.linspace(0, 1, 9)
            upper = np.c_[t, np.sin(math.pi * t) ** 0.8]
            lower = np.c_[t[::-1], -0.7 * np.sin(math.pi * t[::-1]) ** 0.8]
            leaf = np.vstack([upper, lower[1:-1]])
            pts = np.array([cx, zt]) + np.outer(leaf[:, 0] * L, dvec) + np.outer(leaf[:, 1] * wd, nvec)
            G.poly_relief(mb, _clip_poly(pts, lo, hi), yf - 0.0012 - 0.0003 * (k % 2), yf + 0.0004, "pattern",
                          uv_const=_uv_slot(k % 2))


def _canvas(mb, p, w, d, h):
    fw = frame_width(p.frame, w, h)
    yb, yf = d / 2, -d / 2
    enc = p.content in ("portrait", "botanical")
    uvc = _uv_slot(3) if enc else None
    if p.frame == "none":

        y_face = yf + ({"portrait": 0.0024, "botanical": 0.0015}.get(p.content, 0.0))
        with mb.in_part("canvas"):
            _panel(mb, w, h, y_face, yb - 0.006, uvc)
        with mb.in_part("standoff"):
            G.flat_panel(mb, "rect", w, h, yb - 0.0065, yb, "gap", s=float(np.clip(0.06 * min(w, h), 0.015, 0.04)))
        if enc:
            relief(mb, p.content, -w / 2, w / 2, 0.0, h, y_face)
        return
    kind = "gilded" if p.frame == "gilded" else "bar"
    frame_ring(mb, kind, w, h, fw, d, p.ornament)
    lip = min(0.006, fw / 3)
    ry = rebate_y(kind, d)
    s_in = fw - lip + 0.0004
    if p.frame in MAT_FRAMES:
        mw = mat_width(w, h, fw)
        ym = ry + 0.0003
        with mb.in_part("mat"):
            G.ring_loft(mb, "rect", w, h, [(s_in, ym + 0.003), (s_in, ym), (fw + mw - 0.003, ym), (fw + mw, ym + 0.003)],
                        "front", closed=True)
        yc = ym + 0.0033
        with mb.in_part("canvas"):
            _panel(mb, w - 2 * (fw + mw - 0.004), h - 2 * (fw + mw - 0.004), yc, yb, uvc, z0=fw + mw - 0.004)
        with mb.in_part("backing"):
            G.ring_loft(mb, "rect", w, h, [(s_in, yb), (s_in, yc), (fw + mw - 0.0045, yc), (fw + mw - 0.0045, yb)],
                        "front", closed=True)
        x0, x1, z0, z1 = -w / 2 + fw + mw, w / 2 - fw - mw, fw + mw, h - fw - mw
        yfc = yc
    else:
        yc = ry + 0.0003
        with mb.in_part("canvas"):
            _panel(mb, w - 2 * s_in, h - 2 * s_in, yc, yb, uvc, z0=s_in)
        if p.frame == "gilded":
            fl = float(np.clip(0.18 * fw, 0.008, 0.02))
            with mb.in_part("fillet"):
                G.ring_loft(mb, "rect", w, h, [(fw - 0.001, yc - 0.0003), (fw - 0.001, yc - 0.004), (fw + fl, yc - 0.002),
                                               (fw + fl, yc - 0.0003)], "metal", closed=True)
            if p.ornament == "ornate":
                for sx in (-1, 1):
                    for zz in (fw / 2, h - fw / 2):
                        with mb.in_part(f"orn{int(sx > 0)}{int(zz > h / 2)}"):
                            G.ellipsoid(mb, (sx * (w / 2 - fw / 2), yf + 0.3 * d, zz), (0.42 * fw, 0.3 * d, 0.42 * fw),
                                        "frame", segs=12, rings=6)
        x0, x1, z0, z1 = -w / 2 + fw, w / 2 - fw, fw, h - fw
        yfc = yc
    if enc:
        relief(mb, p.content, x0, x1, z0, z1, yfc)


def _panel(mb, pw, ph, y0, y1, uv_const=None, z0=0.0):
    with mb.at(T(0, 0, z0)):
        G.flat_panel(mb, "rect", pw, ph, y0, y1, "pattern")
    if uv_const is not None:
        k = mb._uv[-3:]
        for i in range(1, 4):
            mb._uv[-i] = np.tile(np.asarray(uv_const, float), (len(mb._uv[-i]), 1))
        _ = k


def _hanging(mb, p, w, d, h):
    yb, yf = d / 2, -d / 2
    rs = float(np.clip((d - 0.0045) / 2, 0.008, 0.023))
    rr = rs - 0.003
    yr = yb - 0.004 - rs
    zr = h - rs
    fin = 0.025
    with mb.in_part("rod"):
        mb.tube([-w / 2 + fin, yr, zr], [w / 2 - fin, yr, zr], rr, role="frame", segs=12)
        for sx in (-1, 1):
            G.ellipsoid(mb, (sx * (w / 2 - fin / 2), yr, zr), (fin / 2, rr * 1.15, rr * 1.15), "frame", segs=10,
                        rings=6)
    with mb.in_part("bracket"):
        for sx in (-1, 1):
            mb.box([sx * (w / 2 - 0.045) - 0.006, yr, zr - 0.006], [sx * (w / 2 - 0.045) + 0.006, yb, zr + 0.006],
                   "frame")
    cw = w - 2 * 0.06
    fr = float(np.clip(0.07 * h, 0.04, 0.1))
    with mb.in_part("cloth"):
        mb.box([-cw / 2, yb - 0.004, fr - 0.002], [cw / 2, yb, zr], "pattern")

        mb.tube([-cw / 2, yr, zr], [cw / 2, yr, zr], rs, role="pattern", segs=12)
    with mb.in_part("fringe"):
        n = max(6, int(cw / 0.03))
        for j in range(n):
            x = -cw / 2 + (j + 0.5) * cw / n
            mb.box([x - 0.004, yb - 0.004, 0.0], [x + 0.004, yb - 0.0005, fr], "fabric")
    _ = yf


def _map(mb, p, w, d, h):
    fw = float(np.clip(0.04 * min(w, h), 0.012, 0.025))
    frame_ring(mb, "bar", w, h, fw, d, p.ornament)
    yb, yf = d / 2, -d / 2
    lip = min(0.006, fw / 3)
    yc = rebate_y("bar", d) + 0.0003
    s_in = fw - lip + 0.0004
    with mb.in_part("canvas"):
        _panel(mb, w - 2 * s_in, h - 2 * s_in, yc, yb, SLOT_UV[3], z0=s_in)
    iw, ih = w - 2 * fw, h - 2 * fw
    lo, hi = (-iw / 2 + 0.003, fw + 0.003), (iw / 2 - 0.003, h - fw - 0.003)
    with mb.in_part("relief"):
        for (x, z, a, b, k) in ((-0.28, 0.66, 0.1, 0.12, 0), (-0.2, 0.33, 0.05, 0.11, 0), (0.0, 0.66, 0.06, 0.08, 1),
                                (0.02, 0.4, 0.07, 0.13, 1), (0.2, 0.62, 0.16, 0.1, 0), (0.3, 0.3, 0.06, 0.05, 1)):
            aa = np.arange(16) * TAU / 16
            o = np.c_[x * iw / 0.9 + a * iw / 0.9 * np.cos(aa), fw + z * ih + b * ih / 0.56 * np.sin(aa)]
            G.poly_relief(mb, _clip_poly(o, lo, hi), yc - 0.0012, yc + 0.0004, "pattern", uv_const=SLOT_UV[k])


def corner_radius(edge, w, h):
    return {"crisp": 0.0, "soft": 0.03, "rounded": 0.2 * min(w, h)}[edge]


def bevel_width(edge):
    return {"crisp": 0.004, "soft": 0.012, "rounded": 0.02}[edge]


def mirror_plate(mb, okind, w, h, s, yf, yb, edge, rc, n=48, z0=0.0):
    bv = bevel_width(edge)
    with mb.in_part("mirror"), mb.at(T(0, 0, z0)):
        G.flat_panel(mb, okind if okind != "rect" or rc <= 0 else "rrect", w, h, yf, yb, "mirror", s=s + bv, rc=rc, n=n)
        G.ring_loft(mb, okind if okind != "rect" or rc <= 0 else "rrect", w, h,
                    [(s, yb), (s, yf + 0.0035), (s + bv, yf), (s + bv + 0.0005, yb)], "mirror", rc=rc, n=n, closed=True)


def _mirror(mb, p, w, d, h, round_=False):
    okind = "ellipse" if round_ else "rect"
    rc = 0.0 if round_ else corner_radius(p.edge, w, h)
    if rc > 0 and not round_:
        okind = "rrect"
    yb, yf = d / 2, -d / 2
    mf = p.mirror_frame
    if mf == "ornate" and not round_ and d >= 0.04:
        _ornate_mirror(mb, p, w, d, h)
        return
    if mf == "none":
        gl = min(0.006, 0.45 * d)
        mirror_plate(mb, okind, w, h, 0.0, yf, yf + gl, p.edge, rc)
        with mb.in_part("standoff"):
            so = float(np.clip(0.08 * min(w, h), 0.02, 0.06))
            G.flat_panel(mb, okind, w, h, yf + gl - 0.0005, yb, "gap", s=so, rc=rc)
        return
    fw = float(np.clip(0.035 * min(w, h), 0.008, 0.018)) if mf == "thin_metal" else \
        float(np.clip(0.09 * min(w, h), 0.03, 0.07)) if mf == "wood" else float(np.clip(0.13 * min(w, h), 0.04, 0.11))
    kind = "gilded" if mf == "ornate" else "bar"
    role = "metal" if mf == "thin_metal" else "frame"
    lip = min(0.004, fw / 3)
    prof = moulding(kind, fw, d, p.ornament if mf == "wood" else "plain", lip=lip)
    with mb.in_part("frame"):
        G.ring_loft(mb, okind, w, h, prof, role, rc=rc, closed=True)
    yg = rebate_y(kind, d) + 0.0003
    gl = min(0.005, 0.5 * (yb - yg))
    mirror_plate(mb, okind, w, h, fw - lip + 0.0004, yg, yg + gl, "crisp", rc)
    with mb.in_part("backing"):
        G.flat_panel(mb, okind, w, h, yg + gl + 0.0003, yb, "gap", s=fw - lip + 0.0004, rc=rc)


def _ornate_mirror(mb, p, w, d, h):
    hc = float(np.clip(0.11 * h, 0.06, 0.14))
    ha = float(np.clip(0.04 * h, 0.03, 0.05))
    hf = h - hc - ha
    fw = float(np.clip(0.17 * min(w, hf), 0.06, 0.14))
    df = min(d, 0.045)
    yb = d / 2
    with mb.in_part("frame"), mb.at(T(0, yb - df / 2, ha)):
        G.ring_loft(mb, "rect", w, hf, moulding("gilded", fw, df, "ornate"), "frame", closed=True)
    with mb.in_part("fillet"), mb.at(T(0, 0, ha)):
        y0 = yb - 0.012
        G.ring_loft(mb, "rect", w, hf, [(fw - 0.003, y0), (fw - 0.003, y0 - 0.006), (fw + 0.012, y0 - 0.003),
                                        (fw + 0.012, y0)], "gap", closed=True)
    with mb.in_part("frame"), mb.at(T(0, 0, ha)):
        y0 = yb - df + 0.004
        G.ring_loft(mb, "rect", w, hf, [(0.004, y0 + 0.01), (0.004, y0), (0.02, y0), (0.02, y0 + 0.01)], "metal",
                    closed=True)
    mirror_plate(mb, "rect", w, hf, fw - 0.004, yb - 0.012, yb - 0.006, "soft", 0.0, z0=ha)
    with mb.in_part("backing"), mb.at(T(0, 0, ha)):
        G.flat_panel(mb, "rect", w, hf, yb - 0.0065, yb, "gap", s=fw - 0.005)
    yfr = -d / 2
    for sx in (-1, 1):
        for zz in (ha + fw / 2, ha + hf - fw / 2):
            with mb.in_part(f"orn{int(sx > 0)}{int(zz > h / 2)}"):
                G.ellipsoid(mb, (sx * (w / 2 - fw / 2), yb - df - 0.5 * (yb - df - yfr) + 0.004, zz),
                            (0.4 * fw, 0.5 * (yb - df - yfr) + 0.004, 0.4 * fw), "frame", segs=12, rings=6)
    with mb.in_part("orn_crest"):
        G.ellipsoid(mb, (0, yb - df / 2 - 0.5 * (yb - yfr - df / 2) + 0.003, h - hc / 2 - 0.004),
                    (min(0.18 * w, 0.2), 0.5 * (yb - yfr - df / 2) + 0.003, hc / 2 + 0.004), "frame", segs=16, rings=8)
        for sx in (-1, 1):
            G.ellipsoid(mb, (sx * 0.2 * w, yb - df / 2, ha + hf + 0.3 * hc - 0.004), (0.09 * w, df / 2 - 0.004, 0.3 * hc),
                        "metal", segs=12, rings=6)
    with mb.in_part("orn_apron"):
        G.ellipsoid(mb, (0, yb - df / 2, ha / 2 + 0.002), (0.16 * w, df / 2 - 0.004, ha / 2 + 0.002), "frame", segs=14,
                    rings=6)


def _cabinet(mb, p, w, d, h):
    t = 0.018
    ft = 0.012
    yb = d / 2
    A_OPEN = math.radians(72)
    yloc = (-ft / 2 - 0.003, ft / 2)

    def extents(a, dw):
        c, s_ = math.cos(a), math.sin(a)
        xs, ys = [], []
        for lx in (-dw / 2, dw / 2):
            for ly in yloc:
                px, py = lx - dw / 2, ly - ft / 2
                xs.append(c * px - s_ * py)
                ys.append(s_ * px + c * py)
        return max(xs), min(ys)
    e, a = 0.015, A_OPEN
    for _ in range(3):
        dw = (w - e) / 3 - 0.012

        bd = float(np.clip(d - dw * math.sin(A_OPEN) - (ft + 0.003) * math.cos(A_OPEN), 0.08, 0.6 * d))
        lo_a, hi_a = 0.15, 1.56
        for _ in range(40):
            a = (lo_a + hi_a) / 2
            if (yb - bd) + extents(a, dw)[1] > -d / 2:
                lo_a = a
            else:
                hi_a = a
        e = max(0.0, extents(a, dw)[0])
    sina, ca = math.sin(a), math.cos(a)
    y0 = yb - bd
    bw = w - e
    xc = -e / 2
    dw = bw / 3 - 0.012
    mf = p.mirror_frame
    with mb.in_part("body"):
        mb.box([xc - bw / 2, yb - 0.01, 0], [xc + bw / 2, yb, h], "frame")
        for zz in (0.0, h - t):
            mb.box([xc - bw / 2, y0, zz], [xc + bw / 2, yb, zz + t], "frame")
        for x in (-bw / 2, bw / 2 - t, -bw / 6 - t / 2, bw / 6 - t / 2):
            mb.box([xc + x, y0, 0], [xc + x + t, yb, h], "frame")
        for z in (h * 0.36, h * 0.68):
            mb.box([xc + bw / 6 + t / 2, y0 + 0.01, z - 0.006], [xc + bw / 2 - t, yb - 0.01, z + 0.006], "frame")
    bx0, bx1 = xc + bw / 6 + t / 2, xc + bw / 2 - t
    with mb.in_part("items"):
        for k, (f, zr, r_, hb) in enumerate(((0.2, 0.36, 0.025, 0.12), (0.5, 0.36, 0.03, 0.09), (0.8, 0.36, 0.022, 0.14),
                                              (0.3, 0.68, 0.028, 0.1), (0.7, 0.68, 0.024, 0.13))):
            r_ = min(r_, 0.12 * (bx1 - bx0))
            x = bx0 + r_ + f * (bx1 - bx0 - 2 * r_)
            mb.cyl([x, (y0 + yb) / 2, h * zr + 0.006], r_, min(hb, 0.28 * h), "pattern", segs=12)
            for j in (1, 2, 3):
                mb._uv[-j] = np.tile(np.asarray(SLOT_UV[k % 3], float), (len(mb._uv[-j]), 1))

    def door(part, knob_x):
        with mb.in_part(part):
            G.flat_panel(mb, "rect", dw, h - 0.02, -ft / 2, ft / 2, "metal" if mf == "thin_metal" else "frame")
            if mf == "none":
                G.flat_panel(mb, "rect", dw - 0.002, h - 0.022, -ft / 2 - 0.003, -ft / 2 + 0.0005, "mirror")
            else:
                ew = 0.012 if mf == "thin_metal" else 0.03
                G.ring_loft(mb, "rect", dw, h - 0.02, [(0, -ft / 2), (0, -ft / 2 - 0.006), (ew, -ft / 2 - 0.006),
                                                       (ew, -ft / 2)], "metal" if mf == "thin_metal" else "frame",
                            closed=True)
                G.flat_panel(mb, "rect", dw - 2 * ew + 0.004, h - 0.02 - 2 * ew + 0.004, -ft / 2 - 0.003,
                             -ft / 2 + 0.0005, "mirror", s=0.0)
            mb.tube([knob_x, -ft / 2 - 0.001, 0.45 * h], [knob_x, -ft / 2 - 0.009, 0.45 * h], 0.006, role="metal",
                    segs=8)
    for i in (0, 1):
        cx = xc - bw / 3 + i * bw / 3
        with mb.at(T(cx, y0 - ft / 2, 0.01)):
            door(f"door{i}", dw / 2 - 0.03)
    with mb.in_part("gaps"):
        mb.box([xc - bw / 6 - 0.005, y0 - 0.004, 0.012], [xc - bw / 6 + 0.005, y0 + 0.0005, h - 0.012], "gap")
    a = math.atan2(sina, ca)
    with mb.at(T(xc + bw / 2, y0, 0.01) @ Rz(a) @ T(-dw / 2, -ft / 2, 0)):
        door("door2", -dw / 2 + 0.03)


def mesh(params, dims, seed):
    w, d, h = (float(v) for v in dims)
    mb = MeshBuilder()
    pc = params.piece
    if pc == "canvas":
        _canvas(mb, params, w, d, h)
    elif pc == "hanging":
        _hanging(mb, params, w, d, h)
    elif pc == "map":
        _map(mb, params, w, d, h)
    elif pc == "cabinet":
        _cabinet(mb, params, w, d, h)
    else:
        _mirror(mb, params, w, d, h, round_=(pc == "round_mirror"))
    return G.fit(mb.build(), (w, d, h))


def _pattern_for(params, slot, cw, ch):
    c = params.content
    if c == "portrait":
        d = mt.pattern("encaustic", PORTRAIT, tile=(1.0, 1.0), rough=0.7)
        d["pat"]["n"] = 1
        return d
    if c == "botanical":
        d = mt.pattern("encaustic", BOTANICAL, tile=(1.0, 1.0), rough=0.8)
        d["pat"]["n"] = 1
        return d
    kc = kit_canvas(slot)
    dflt = default_for(slot)["content"] if slot is not None else None
    if kc is not None and c == dflt:
        out = {k: v for k, v in kc.items() if k in mt.MAT_KEYS}
        out["pat"] = dict(kc["pat"], tile=[round(cw, 4), round(ch, 4)])
        out["tile"] = [round(cw, 4), round(ch, 4)]
        return out
    cols = (kc or {}).get("pat", {}).get("cols") or [list(mt._rgb(x)) for x in DEFAULT_COLS]
    seed = int((kc or {}).get("pat", {}).get("seed", 0))
    if c == "photo":
        cols = [list(mt._rgb(x)) for x in GREYS[seed % 3]]
    kind = {"abstract": "mosaic", "geometric": "diamond", "landscape": "mural", "photo": "mural"}[c]
    d = mt.pattern(kind, cols, tile=(round(cw, 4), round(ch, 4)), rough=0.6 if c == "photo" else 0.8)
    d["pat"]["seed"] = seed
    d["pat"]["n"] = int((kc or {}).get("pat", {}).get("n", 4))
    return d


GOLD = {"rgb": [0.9, 0.7, 0.3], "metal": 1.0, "rough": 0.22}
OLD_GOLD = {"rgb": [0.55, 0.4, 0.16], "metal": 1.0, "rough": 0.35}


def picture_size(params, w, h):
    if params.frame == "none":
        return w, h
    fw = frame_width(params.frame, w, h)
    if params.frame in MAT_FRAMES:
        m = fw + mat_width(w, h, fw) - 0.004
    else:
        m = fw - min(0.006, fw / 3) + 0.0004
    return max(w - 2 * m, 0.01), max(h - 2 * m, 0.01)


def materials(params, P, M, slot=None):
    env = slot.envelope if slot is not None else next(v for k, v in SLOTS.items() if k[3] == params.piece or
                                                      (params.piece == "canvas" and k[3] == "canvas"))
    md = mesh(params, env, 0)
    roles = set(md.roles)
    w, d, h = env
    out = {}
    pc = params.piece
    if "pattern" in roles:
        if pc == "hanging":
            km = _kit_mats(slot).get("cl")
            out["pattern"] = {k: v for k, v in km.items() if k in mt.MAT_KEYS} if km else \
                dict(mt.pattern("weave", ["#b5482f", "#e6c27a", "#22355c", "#f1e9d6"], tile=(w / 2, w / 2), rough=0.95))
        elif pc == "map":
            out["pattern"] = mt.pattern("encaustic", MAPCOL, tile=(1.0, 1.0), rough=0.7)
            out["pattern"]["pat"]["n"] = 1
        elif pc == "cabinet":
            out["pattern"] = mt.pattern("encaustic", BOTTLES, tile=(1.0, 1.0), rough=0.2)
            out["pattern"]["pat"]["n"] = 1
        else:
            cw, ch = picture_size(params, w, h)
            out["pattern"] = _pattern_for(params, slot, cw, ch)
    if "frame" in roles:
        if pc == "hanging":
            out["frame"] = mt.wood(P, M, params.wood_tone, tile=0.5)
        elif pc == "map":
            out["frame"] = mt.wood(P, M, params.wood_tone, tile=0.6)
        elif pc in MIRRORS:
            mf = params.mirror_frame
            out["frame"] = dict(GOLD) if mf == "ornate" else mt.wood(P, M, params.wood_tone, tile=0.6) if mf == "wood" \
                else mt.paint(M, "#f2f2f0", 0.4)
        else:
            fr = params.frame
            out["frame"] = dict(GOLD) if fr == "gilded" else mt.wood(P, M, params.wood_tone, tile=0.6) if \
                fr == "thin_wood" else mt.paint(M, "#f4f4f2", 0.45) if fr == "white_mat" else mt.paint(M, "#141414", 0.4)
    if "metal" in roles:
        out["metal"] = dict(OLD_GOLD) if (params.frame == "gilded" and pc == "canvas") or \
            (pc in MIRRORS and params.mirror_frame == "ornate") else mt.metal(M, params.metal_finish)
    if "front" in roles:
        out["front"] = mt.paint(M, "#f7f5f0", 0.85)
    if "mirror" in roles:
        out["mirror"] = mt.mirror(M)
    if "gap" in roles:
        out["gap"] = mt.gap()
    if "fabric" in roles:
        km = _kit_mats(slot).get("fg")
        out["fabric"] = {k: v for k, v in km.items() if k in mt.MAT_KEYS} if km else mt.fabric(M, "#f1e9d6", "cotton")
    return out
