from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from ..core import materials as mt
from ..core.mesh import MeshBuilder, T
from ..core.params import spec
from ..core.tokens import TOKENS
from . import _geo as G
from . import power as PW

GV = 2
CAT = "lamps"
TAU = 2 * math.pi

FIXTURES = ("table", "floor", "pendant", "chandelier", "sconce", "swing_arm", "picture_light", "banker")
CEILING = ("pendant", "chandelier")
WALL = ("sconce", "swing_arm", "picture_light")


@dataclass(frozen=True)
class Params:
    fixture: Literal["table", "floor", "pendant", "chandelier", "sconce", "swing_arm", "picture_light",
                     "banker"] = "table"
    shade_shape: Literal["drum", "empire", "dome", "globe", "cone", "bare"] = "drum"
    shade_material: Literal["linen", "paper", "metal", "opal_glass", "rattan"] = "linen"
    base: Literal["column", "gourd", "tripod", "arc"] = "column"
    scale: Literal["small", "medium", "large"] = "large"
    accent_textile: Literal["neutral", "warm", "cool", "green", "pink", "mixed"] = "neutral"
    tiers: Literal["one", "two", "three"] = "two"
    metal_finish: Literal["matte_black", "brass", "chrome", "brushed_steel", "aged_bronze"] = "matte_black"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"


PARAMS = {
    "fixture": spec(("table", "table lamp"), ("floor", "floor lamp"), ("pendant", "pendant hanging from the ceiling"),
                    ("chandelier", "chandelier with arms"), ("sconce", "wall sconce"),
                    ("swing_arm", "swing-arm wall reading lamp"), ("picture_light", "picture light over a painting"),
                    ("banker", "banker's desk lamp with a green glass shade"),
                    note="slot-fixed: set by the kit piece's type and id (lighting_scheme decides which fixtures "
                         "exist); never asked; 8 values because mesh() sees only params"),
    "shade_shape": spec(("drum", "straight-sided drum shade"), ("empire", "tapered pleated shade"),
                        ("dome", "dome shade"), ("globe", "round globe shade"), ("cone", "cone shade"),
                        ("bare", "bare bulb, no shade")),
    "shade_material": spec(("linen", "linen fabric shade"), ("paper", "paper shade"), ("metal", "metal shade"),
                           ("opal_glass", "white glass shade"), ("rattan", "woven rattan shade")),
    "base": spec(("column", "straight column"), ("gourd", "round ceramic base"), ("tripod", "three-legged stand"),
                 ("arc", "tall arching arm"), note="table lamps: column, gourd, tripod; floor lamps: column, tripod, "
                 "arc; other fixtures have no base (fixed)"),
    "scale": spec(("small", "small lamp"), ("medium", "medium lamp"), ("large", "large lamp"), ordered=True,
                  axis="small -> large", affects_dims=True, default="large",
                  note="shrinks inside the kit envelope only (large = the kit size)"),
    "accent_textile": spec(("neutral", "off-white or grey shade"), ("warm", "warm amber shade"),
                           ("cool", "cool blue-grey shade"), ("green", "muted grey-green shade"),
                           ("pink", "dusty pink shade"), ("mixed", "multicoloured striped shade"),
                           note="colours linen and paper shades only (§5.1: no schema attribute owns lamp shade "
                                "colour); metal, glass and rattan shades keep their own colour"),
    "tiers": spec(("one", "one ring of arms"), ("two", "two tiers of arms"), ("three", "three tiers of arms"),
                  ordered=True, axis="fewer -> more tiers", default="two",
                  note="chandeliers only (added to §5.3, see note); fixed for other fixtures"),
    "metal_finish": TOKENS["metal_finish"], "wood_tone": TOKENS["wood_tone"], "ornament": TOKENS["ornament"],
}


SLOTS = {
    ("bedroom", "table_lamp", "table_lamp"): (0.34, 0.34, 0.58),
    ("bedroom", "floor_lamp", "floor_lamp"): (0.46, 0.46, 1.62),
    ("bedroom", "ceiling_lamp", "chandelier"): (1.07, 1.07, 1.14),
    ("bedroom", "wall_lamp", "reading_lamp"): (0.19, 0.515, 0.44),
    ("living_room", "table_lamp", "table_lamp"): (0.34, 0.34, 0.58),
    ("living_room", "floor_lamp", "floor_lamp"): (0.46, 0.46, 1.62),
    ("living_room", "ceiling_lamp", "pendant"): (0.9, 0.9, 1.18),
    ("library", "table_lamp", "table_lamp"): (0.34, 0.34, 0.58),
    ("library", "floor_lamp", "floor_lamp"): (0.46, 0.46, 1.62),
    ("library", "desk_lamp", "banker_lamp"): (0.36, 0.16, 0.405),
    ("children_room", "table_lamp", "table_lamp"): (0.3755, 0.3755, 0.62),
    ("children_room", "lamp_floor", "standing_lamp"): (0.5169, 0.5169, 1.66),
    ("children_room", "ceiling_lamp", "pendant"): (0.58, 0.58, 0.971),
    ("gallery", "lamp_floor", "standing_lamp"): (0.6178, 0.6178, 1.83),
    ("gallery", "wall_lamp", "picture_light"): (0.7425, 0.135, 0.0445),
    ("kitchen", "ceiling_lamp", "pendant"): (0.34, 0.34, 1.28),
    ("kitchen", "wall_lamp", "sconce"): (0.15, 0.245, 0.205),
    ("waiting_room", "ceiling_lamp", "pendant"): (0.6, 0.6, 0.908),
    ("waiting_room", "wall_lamp", "sconce"): (0.17, 0.245, 0.24),
    ("bathroom", "ceiling_lamp", "bulb"): (0.1, 0.1, 1.177),
    ("bathroom", "wall_lamp", "sconce"): (0.11, 0.165, 0.23),
}


JOINTS = (("hub", "leg*"), ("leg*", "hub"), ("fitter", "*"), ("*", "fitter"), ("stem", "*"), ("*", "stem"), ("cord", "*"), ("*", "cord"),
          ("arm*", "*"), ("*", "arm*"), ("bulb*", "*"), ("*", "bulb*"), ("diffuser", "*"), ("*", "diffuser"))


def fixture_of(typ: str, base: str) -> str:
    if typ in ("floor_lamp", "lamp_floor"):
        return "floor"
    if typ == "desk_lamp":
        return "banker"
    if typ == "ceiling_lamp":
        return "chandelier" if base == "chandelier" else "pendant"
    if typ == "wall_lamp":
        return {"reading_lamp": "swing_arm", "picture_light": "picture_light"}.get(base, "sconce")
    return "table"


def _allowed_for(fx: str) -> dict:
    a = {"fixture": (fx,)}
    if fx in ("table", "floor", "sconce"):
        a["shade_shape"] = ("drum", "empire", "dome", "globe", "cone")
    elif fx == "chandelier":
        a["shade_shape"] = ("empire", "globe", "bare")
    elif fx == "swing_arm":
        a["shade_shape"] = ("drum", "dome", "cone")
    elif fx in ("picture_light", "banker"):
        a["shade_shape"] = ("dome",)
    if fx in ("swing_arm", "picture_light"):
        a["shade_material"] = ("metal",)
        a["accent_textile"] = ("neutral",)
    if fx == "banker":
        a["shade_material"] = ("opal_glass",)
        a["accent_textile"] = ("green",)
    a["base"] = {"table": ("column", "gourd", "tripod"), "floor": ("column", "tripod", "arc")}.get(fx, ("column",))
    if fx in ("swing_arm", "picture_light", "banker"):
        a["scale"] = ("large",)
    if fx != "chandelier":
        a["tiers"] = ("two",)
    return a


def constrain(room, plan, slot=None):
    if slot is None:
        return {}
    fx = fixture_of(slot.typ, slot.base)
    a = _allowed_for(fx)
    ls = (plan or {}).get("lighting_scheme")
    if fx == "pendant" and ls is not None:


        from . import legacy as _L
        a.update(_L.pendant_scheme(ls))
    return a


AMBER = np.array([0.89, 0.65, 0.36])


def _kit_shade_rgb(kit):
    mats = ((kit or {}).get("proc") or {}).get("mats") or {}
    for k in ("s", "e"):
        m = mats.get(k)
        if m and m.get("rgb"):
            return np.asarray(m["rgb"], float)
    return None


def default_for(slot) -> dict:
    fx = fixture_of(slot.typ, slot.base)
    d = {"fixture": fx, "scale": "large", "tiers": "two"}
    rgb = _kit_shade_rgb(slot.kit)
    warm = rgb is not None and np.linalg.norm(rgb - AMBER) < 0.25
    if fx == "table":
        d.update(shade_shape="drum", shade_material="linen", base="gourd", accent_textile="warm" if warm else "neutral")
    elif fx == "floor":
        d.update(shade_shape="drum", shade_material="linen", base="column", accent_textile="warm" if warm else "neutral")
    elif fx == "pendant":
        d.update({"living_room": dict(shade_shape="drum", shade_material="linen"),
                  "kitchen": dict(shade_shape="globe", shade_material="opal_glass"),
                  "waiting_room": dict(shade_shape="drum", shade_material="linen"),
                  "children_room": dict(shade_shape="globe", shade_material="paper", accent_textile="mixed"),
                  "bathroom": dict(shade_shape="bare", shade_material="opal_glass")}.get(
            slot.room, dict(shade_shape="dome", shade_material="metal")))
    elif fx == "chandelier":
        d.update(shade_shape="bare", shade_material="linen")
    elif fx == "sconce":
        d.update(shade_shape="drum", shade_material="opal_glass" if slot.room == "bathroom" else "linen")
    elif fx == "swing_arm":
        d.update(shade_shape="cone", shade_material="metal")
    elif fx == "picture_light":
        d.update(shade_shape="dome", shade_material="metal")
    else:
        d.update(shade_shape="dome", shade_material="opal_glass", accent_textile="green")
    return d


SCALE = {"table": (0.76, 0.88, 1.0), "sconce": (0.76, 0.88, 1.0), "pendant": (0.66, 0.83, 1.0),
         "chandelier": (0.7, 0.85, 1.0)}
FLOOR_SCALE = ((0.72, 0.9), (0.86, 0.95), (1.0, 1.0))


def dims(params, envelope):
    w, d, h = (float(v) for v in envelope)
    i = ("small", "medium", "large").index(params.scale)
    fx = params.fixture
    if fx in ("swing_arm", "picture_light", "banker") or i == 2:
        return (w, d, h)
    if fx == "floor":
        fw, fh = FLOOR_SCALE[i]
        return (w * fw, d * fw, h * fh)
    f = SCALE[fx][i]
    if fx in CEILING:
        return (w * f, d * f, h)
    return (w * f, d * f, h * f)


ACCENT = {"neutral": "#efe5d2", "warm": "#e2a65c", "cool": "#9fb3c4", "green": "#8fa680", "pink": "#dcaaa4"}
UNLIT_NEUTRAL = "#8f8a82"
MIXED = ["#e53935", "#fdd835", "#1e88e5", "#43a047"]
STRIPE_UV = ((0.80, 0.80), (0.72, 0.50), (0.50, 0.50), (0.98, 0.50))
GREEN_GLASS = [0.06, 0.42, 0.16]
BULB_OFF = {"rgb": [0.95, 0.93, 0.88], "rough": 0.25}


SHADE_TRANS = {"linen": 0.35, "paper": 0.45, "opal_glass": 0.45, "rattan": 0.25, "metal": 0.0}
GLOW = 1.2


def _shade_base(params, P, M, lit):
    sm, acc = params.shade_material, params.accent_textile
    fx = params.fixture
    if fx == "banker":
        return {"rgb": list(GREEN_GLASS), "rough": 0.2}
    if params.shade_shape == "bare" and fx != "chandelier":
        return {"rgb": [1.0, 0.9, 0.75], "rough": 0.05, "trans": 0.85}
    if sm == "metal":
        return mt.metal(M, params.metal_finish)
    if sm == "opal_glass":
        return {"rgb": [0.96, 0.95, 0.92], "rough": 0.18, "trans": 0.45}
    if sm == "rattan":
        return mt.cane(P, M, tile=0.12)
    if acc == "mixed":
        d = mt.pattern("encaustic", MIXED, tile=(1.0, 1.0), rough=0.7 if sm == "paper" else 0.85)
        d["pat"]["n"] = 1
        return d
    hexc = ACCENT[acc] if (acc != "neutral" or lit) else UNLIT_NEUTRAL
    if sm == "paper":
        return mt.paint(M, hexc, 0.9)
    return mt.fabric(M, hexc, "linen", 0.3)


def _role_areas(md):
    A = md.face_areas()
    return {r: float(A[md.role_mask(r)].sum()) for r in md.roles}


def materials(params, P, M, slot=None):
    env = slot.envelope if slot is not None else SLOTS[next(k for k in SLOTS if fixture_of(k[1], k[2]) ==
                                                          params.fixture)]
    md = mesh(params, dims(params, env), 0)
    roles = set(md.roles)
    grp = PW.kit_groups(slot.kit if slot is not None else None, slot.room if slot else "", slot.base if slot else "")
    lit = grp["shade"][0] + grp["bulb"][0] > 0
    out = {}
    if "metal" in roles:
        out["metal"] = mt.metal(M, params.metal_finish)
    if "leg" in roles:
        out["leg"] = mt.wood(P, M, params.wood_tone, tile=0.6)
    if "frame" in roles:
        out["frame"] = mt.ceramic(M, "#efe9df") if params.fixture != "chandelier" else mt.paint(M, "#f3ede0", 0.35)
    if "stone" in roles:
        out["stone"] = mt.acg(M, "acg:Marble012", tile=0.4, rough=0.25)
    if "glass" in roles:
        out["glass"] = {"rgb": [0.97, 0.98, 1.0], "rough": 0.02, "trans": 1.0}
    out["shade"] = _shade_base(params, P, M, lit) if "shade" in roles else None
    out["emit"] = dict(BULB_OFF)
    if lit:


        A = _role_areas(md)
        p_sh, rgb_sh = grp["shade"]
        p_bu, rgb_bu = grp["bulb"]
        p = p_sh + p_bu
        rgb = [round(float(c), 4) for c in (np.asarray(rgb_sh or [0, 0, 0], float) * p_sh +
                                            np.asarray(rgb_bu or [0, 0, 0], float) * p_bu) / p]
        if A.get("emit", 0) > 0:
            s = round(p / A["emit"], 4)
            out["emit"] = {"rgb": rgb, "emit": s, "emit_rgb": rgb, "rough": 0.5}
            tm = SHADE_TRANS.get(params.shade_material, 0.0)
            if out.get("shade") is not None and tm > 0 and params.shade_shape != "bare" and params.fixture != "banker":
                out["shade"] = dict(out["shade"], trans=round(max(0.01, min(tm, GLOW / s)), 4))
        else:
            out["shade"] = dict(out["shade"], emit=round(p / A["shade"], 4), emit_rgb=rgb)
    return {k: v for k, v in out.items() if k in roles and v is not None}


SHELL_T = {"linen": 0.003, "paper": 0.002, "metal": 0.0015, "opal_glass": 0.004, "rattan": 0.006}


def _seg(R):
    return int(np.clip(round(R * 160 / 8) * 8, 24, 48))


def shade_profile(shape, R, Hs, open_top=0.0, open_bot=0.0):
    if shape == "drum":
        return np.array([[R, 0.0], [R, Hs]])
    if shape == "empire":
        return np.array([[R, 0.0], [0.80 * R, 0.5 * Hs], [0.56 * R, Hs]])
    if shape == "cone":
        return np.array([[R, 0.0], [0.62 * R, 0.5 * Hs], [max(0.24 * R, open_top), Hs]])
    if shape == "dome":
        t = np.linspace(0.0, math.acos(max(0.16, open_top / R)), 7)
        return np.c_[R * np.cos(t), Hs * np.sin(t) / max(np.sin(t[-1]), 1e-6)]

    p0 = -math.acos(min(0.95, max(open_bot, 1e-3) / R)) if open_bot > 0 else -math.pi / 2 + 0.12
    p1 = math.acos(min(0.95, max(open_top, 1e-3) / R)) if open_top > 0 else math.pi / 2 - 0.12
    ph = np.linspace(p0, p1, 11)
    ph[np.argmin(np.abs(ph))] = 0.0
    z = R * np.sin(ph)
    return np.c_[R * np.cos(ph), z - z[0]]


def band_uv(mb, k_from, z0, z1, n_bands=9):
    for k in range(k_from, len(mb._uv)):
        V, idx, sizes = mb._V[k], mb._idx[k], mb._sizes[k]
        base = idx.min() if len(idx) else 0
        loc = idx - base
        st = np.concatenate([[0], np.cumsum(sizes)[:-1]])
        zc = np.array([V[loc[a:a + n], 2].mean() for a, n in zip(st, sizes)])
        band = np.clip(((zc - z0) / max(z1 - z0, 1e-6) * n_bands).astype(int), 0, n_bands - 1) % 4
        mb._uv[k] = np.repeat(np.asarray(STRIPE_UV, float)[band], sizes, axis=0)


def draw_shade(mb, shape, material, R, Hs, z0, cx=0.0, cy=0.0, open_top=0.0, open_bot=0.0, part="shade",
               segs=None, ribs=True, detail=True, stripes=False):
    t = SHELL_T[material]
    segs = segs or _seg(R)
    prof = shade_profile(shape, R, Hs, open_top, open_bot)
    if not detail and len(prof) > 7:
        keep = np.unique(np.r_[np.linspace(0, len(prof) - 1, 7).round().astype(int), np.argmin(np.abs(prof[:, 0] - R))])
        prof = prof[keep]
    mod = None
    if shape == "empire" and material in ("linen", "paper") and detail:
        nple = 24 if segs >= 48 else 16
        segs = nple * 4
        mod = lambda a: 1.0 - 0.035 * (1 - math.cos(nple * a)) / 2

    rim = {"linen": 0.0035, "paper": 0.0, "metal": 0.003, "opal_glass": 0.0, "rattan": 0.005}[material]
    if shape == "globe" or not detail:
        rim = 0.0
    prof_d = prof.copy()
    prof_d[:, 0] = np.maximum(prof_d[:, 0] - rim, 0.002)
    prof_d[:, 1] += z0
    k_from = len(mb._uv)
    with mb.in_part(part):
        G.revolve(mb, G.shell_loop(prof_d, t), "shade", segs=segs, mod=mod, cx=cx, cy=cy)
        if material != "metal":


            n_out = len(prof_d)
            rid = mb._rid("emit")
            mb._role[-1][n_out * segs:(2 * n_out - 1) * segs] = rid
        if rim > 0:
            for (r, z) in (prof_d[0], prof_d[-1]) if shape != "dome" else (prof_d[0],):
                G.torus_ring(mb, r, z if z > z0 + 1e-6 else z0 + rim, rim, "shade", segs=segs if mod is None else
                             segs, tsegs=6, cx=cx, cy=cy)
        if material == "paper" and ribs and detail and shape in ("drum", "globe"):
            n = max(2, int(Hs / 0.045))
            for k in range(1, n):
                zz = z0 + Hs * k / n
                r = float(np.interp(zz - z0, prof[:, 1], prof[:, 0])) - 0.0025
                if r > 0.01:
                    G.torus_ring(mb, r, zz, 0.0022, "shade", segs=segs, tsegs=5, cx=cx, cy=cy)
    if stripes:
        band_uv(mb, k_from, float(prof_d[0, 1]) - 0.006, float(prof_d[-1, 1]) + 0.006)
    inner = G.offset_polyline(prof_d, t)
    return {"top_z": float(prof_d[-1, 1]), "top_r_in": float(inner[-1, 0]), "bot_r_in": float(inner[0, 0]),
            "bot_z": float(prof_d[0, 1]), "top_r": float(prof_d[-1, 0]), "bot_r": float(prof_d[0, 0])}


def bulb(mb, z0, Hb, rb, cx=0.0, cy=0.0, part="bulb", kind="a19", role="emit", segs=12):
    if kind == "candle":
        prof = [(0, 0), (0.55 * rb, 0), (0.6 * rb, 0.15 * Hb), (rb, 0.45 * Hb), (0.75 * rb, 0.75 * Hb), (0, Hb)]
    elif kind == "globe":
        ph = np.linspace(-math.pi / 2, math.pi / 2, 9)
        c = Hb - rb
        prof = [(0, 0), (0.35 * rb, 0.0), (0.35 * rb, c - rb * 0.8)] + \
            [(rb * math.cos(p), c + rb * math.sin(p)) for p in ph if rb * math.sin(p) > -0.6 * rb][:-1] + [(0, Hb)]
    else:
        prof = [(0, 0), (0.42 * rb, 0), (0.45 * rb, 0.22 * Hb), (0.8 * rb, 0.42 * Hb), (rb, 0.62 * Hb),
                (0.85 * rb, 0.86 * Hb), (0.45 * rb, 0.98 * Hb), (0, Hb)]
    prof = np.asarray(prof, float)
    prof[:, 1] += z0
    with mb.in_part(part):
        G.revolve(mb, prof, role, segs=segs, closed=False, cx=cx, cy=cy)


def socket(mb, z0, h, r, cx=0.0, cy=0.0, part="fitter", ornament="plain"):
    prof = [(0, z0), (r, z0), (r, z0 + h)]
    if ornament in ("detailed", "ornate"):
        prof = [(0, z0), (r * 0.8, z0), (r, z0 + 0.25 * h), (r, z0 + 0.8 * h), (r * 1.15, z0 + h)]
    prof += [(0, z0 + h)]
    with mb.in_part(part):
        G.revolve(mb, np.asarray(prof, float), "metal", segs=12, closed=False, cx=cx, cy=cy)


def spider(mb, z, r_in, cx=0.0, cy=0.0, part="fitter", n=3, washer=0.014):
    with mb.in_part(part):
        mb.cyl([cx, cy, z - 0.002], washer, 0.004, "metal", segs=12)
        for k in range(n):
            a = TAU * k / n + math.pi / 2
            p1 = [cx + (r_in - 0.0003) * math.cos(a), cy + (r_in - 0.0003) * math.sin(a), z]
            mb.tube([cx, cy, z], p1, 0.0018, role="metal", segs=6)


def harp(mb, z0, z1, cx=0.0, cy=0.0, part="fitter", spread=0.045):
    with mb.in_part(part):
        for sx in (-1, 1):
            pts = [[cx + sx * 0.016, cy, z0], [cx + sx * spread, cy, z0 + 0.45 * (z1 - z0)],
                   [cx + sx * spread * 0.8, cy, z0 + 0.75 * (z1 - z0)], [cx + sx * 0.008, cy, z1]]
            mb.sweep(pts, np.c_[np.cos(np.arange(6) * TAU / 6), np.sin(np.arange(6) * TAU / 6)] * 0.0018, "metal")


def finial(mb, z0, h, cx=0.0, cy=0.0, ornament="plain", part="fitter"):
    r = 0.4 * h
    if ornament == "ornate":
        prof = [(0, 0), (0.35 * r, 0), (0.35 * r, 0.15 * h), (1.1 * r, 0.38 * h), (0.6 * r, 0.6 * h), (0.2 * r, 0.66 * h),
                (0.1 * r, 0.95 * h), (0, h)]
    elif ornament == "detailed":
        prof = [(0, 0), (0.35 * r, 0), (0.35 * r, 0.2 * h), (r, 0.5 * h), (0.5 * r, 0.85 * h), (0.15 * r, 0.92 * h),
                (0, h)]
    elif ornament == "simple":
        prof = [(0, 0), (0.3 * r, 0), (0.3 * r, 0.25 * h)] + \
            [(0.95 * r * math.cos(a), 0.6 * h + 0.4 * h * math.sin(a)) for a in np.linspace(-0.9, math.pi / 2, 6)][:-1] + \
            [(0, h)]
    else:
        prof = [(0, 0), (0.35 * r, 0), (0.35 * r, 0.55 * h), (0.85 * r, 0.55 * h), (0.85 * r, h), (0, h)]
    prof = np.asarray(prof, float)
    prof[:, 1] += z0
    with mb.in_part(part):
        G.revolve(mb, prof, "metal", segs=12, closed=False, cx=cx, cy=cy)


def canopy(mb, h_top, r, h=0.03, cx=0.0, cy=0.0, ornament="plain", part="canopy"):
    z0 = h_top - h
    if ornament in ("detailed", "ornate"):
        prof = [(0, z0), (0.25 * r, z0), (0.35 * r, z0 + 0.25 * h), (0.75 * r, z0 + 0.45 * h), (0.95 * r, z0 + 0.8 * h),
                (r, h_top), (0, h_top)]
    elif ornament == "simple":
        prof = [(0, z0), (0.45 * r, z0), (0.8 * r, z0 + 0.3 * h), (r, z0 + 0.75 * h), (r, h_top), (0, h_top)]
    else:
        prof = [(0, z0), (r, z0), (r, h_top), (0, h_top)]
    with mb.in_part(part):
        G.revolve(mb, np.asarray(prof, float), "metal", segs=24, closed=False, cx=cx, cy=cy)
        if ornament == "ornate":
            G.torus_ring(mb, r - 0.004, h_top - 0.004, 0.004, "metal", segs=24, tsegs=6, cx=cx, cy=cy)


def shade_assembly(mb, p, R, Hs, z0, cx=0.0, cy=0.0, mount="bottom", bulb_kind="a19", diffuser=False,
                   seg=None):
    sh, sm = p.shade_shape, p.shade_material
    t = SHELL_T[sm]
    rb = float(np.clip(0.2 * R, 0.022, 0.034))
    Hb = 3.3 * rb
    if sh == "globe":
        o_top = max(0.22 * R, min(0.03, 0.6 * R)) if mount == "top" else 0.0
        o_bot = max(0.3 * R, 0.035) if (mount == "bottom" or diffuser) else 0.0
        info = draw_shade(mb, "globe", sm, R, 2 * R, z0, cx, cy, open_top=o_top, open_bot=o_bot, segs=seg,
                          stripes=p.accent_textile == "mixed")
        if mount == "bottom":
            zr = info["bot_z"]
            rg = info["bot_r_in"] + t * 0.5
            with mb.in_part("fitter"):
                mb.cyl([cx, cy, zr - 0.012], rg + 0.004, 0.0125, "metal", segs=16)
            socket(mb, zr - 0.012 - 0.04, 0.04, 0.016, cx, cy, ornament=p.ornament)
            bulb(mb, zr - 0.0125 + 0.0005, min(Hb, 1.6 * R), min(rb, 0.6 * R), cx, cy)
            return {"anchor": zr - 0.052, "top": info["top_z"]}
        zt = info["top_z"]
        with mb.in_part("fitter"):
            mb.cyl([cx, cy, zt - 0.0005], min(info["top_r"] + 0.004, R), 0.02, "metal", segs=16)
        hs = min(0.045, 0.3 * (zt - z0))
        socket(mb, zt - hs, hs, min(0.016, 0.3 * R), cx, cy, ornament=p.ornament)
        hb = min(Hb, max(0.02, zt - hs - z0 - 0.012))
        with mb.at(T(cx, cy, zt - hs + 0.0005) @ np.diag([1.0, 1.0, -1.0, 1.0])):
            bulb(mb, 0.0, hb, min(rb, 0.45 * R))
        if diffuser:
            with mb.in_part("diffuser"):
                mb.cyl([cx, cy, info["bot_z"] + 0.0003], (info["bot_r_in"] + info["bot_r"]) / 2, 0.003, "emit",
                       segs=24)
        return {"anchor": zt + 0.0195, "top": zt + 0.0195}
    info = draw_shade(mb, sh, sm, R, Hs, z0, cx, cy, open_top=0.2 * R if sh in ("dome",) else 0.0, segs=seg,
                      stripes=p.accent_textile == "mixed")
    zt = info["top_z"]
    if mount == "bottom":
        zs = z0 + (0.15 if sh == "dome" else 0.3) * Hs
        socket(mb, zs - 0.05, 0.05, 0.017, cx, cy, ornament=p.ornament)
        bulb(mb, zs - 0.0005, min(Hb, 0.55 * Hs), rb, cx, cy)
        if sh == "dome":
            with mb.in_part("fitter"):
                mb.cyl([cx, cy, zt - 0.0003], info["top_r"] + 0.005, 0.005, "metal", segs=16)
            harp(mb, zs, zt, cx, cy, spread=rb + 0.012)
        else:
            spider(mb, zt - 0.002, info["top_r_in"], cx, cy)
            harp(mb, zs, zt - 0.003, cx, cy, spread=rb + 0.012)
        return {"anchor": zs - 0.05, "top": zt + 0.002}

    if sh == "dome":
        rcap = info["top_r"] + 0.005
        with mb.in_part("fitter"):
            mb.cyl([cx, cy, zt - 0.0003], rcap, 0.0243, "metal", segs=16, r_top=0.6 * rcap)
    else:
        rcap = max(0.02, min(0.6 * info["top_r"], 0.045))
        with mb.in_part("fitter"):
            mb.cyl([cx, cy, zt - 0.004], rcap, 0.028, "metal", segs=16, r_top=0.6 * rcap)
    if sh != "dome":
        spider(mb, zt - 0.003, info["top_r_in"], cx, cy)
    hs = min(0.05, 0.3 * Hs)
    socket(mb, zt - 0.004 - hs, hs, 0.016, cx, cy, ornament=p.ornament)
    hb = min(Hb, 0.6 * Hs)
    with mb.at(T(cx, cy, zt - 0.004 - hs + 0.0005) @ np.diag([1.0, 1.0, -1.0, 1.0])):
        bulb(mb, 0.0, hb, rb)
    if diffuser and sh in ("drum", "empire"):
        with mb.in_part("diffuser"):
            mb.cyl([cx, cy, z0 + 0.008], info["bot_r_in"] - 0.0005, 0.003, "emit", segs=_seg(R))
    return {"anchor": zt + 0.024, "top": zt + 0.024}


def shade_height(shape, R, H, fx):
    if fx == "table":
        return {"drum": 0.40, "empire": 0.40, "cone": 0.36, "dome": 0.30}.get(shape, 0.4) * H
    if fx == "floor":
        return {"drum": 0.21, "empire": 0.22, "cone": 0.2, "dome": 0.16}.get(shape, 0.2) * H
    return {"drum": 0.75, "empire": 0.85, "cone": 1.0, "dome": 0.7}.get(shape, 0.75) * R


def column_base(mb, H_top, R, p, floor=False):
    rf = (0.65 if floor else 0.6) * R
    hf = 0.035 if floor else 0.03
    orn = p.ornament
    with mb.in_part("base"):
        if orn in ("plain", "simple"):
            prof = [(0, 0), (rf, 0), (rf, 0.35 * hf), (0.9 * rf, hf), (0, hf)]
        else:
            prof = [(0, 0), (rf, 0), (rf, 0.25 * hf), (0.92 * rf, 0.45 * hf), (0.7 * rf, 0.7 * hf), (0.55 * rf, hf),
                    (0, hf)]
        G.revolve(mb, np.asarray(prof), "metal", segs=_seg(rf), closed=False)
    rc = 0.011 if floor else 0.012
    with mb.in_part("stem"):
        z0, z1 = hf - 0.0005, H_top + 0.0005
        if orn in ("detailed", "ornate") and not floor:
            L = z1 - z0
            prof = [(0, z0), (2.2 * rc, z0), (2.2 * rc, z0 + 0.04 * L), (1.2 * rc, z0 + 0.1 * L), (2.6 * rc, z0 + 0.3 * L),
                    (2.9 * rc, z0 + 0.42 * L), (1.6 * rc, z0 + 0.6 * L), (1.0 * rc, z0 + 0.7 * L), (1.0 * rc, z0 + 0.88 * L),
                    (1.8 * rc, z0 + 0.92 * L), (1.0 * rc, z0 + 0.96 * L), (rc, z1), (0, z1)]
            G.revolve(mb, np.asarray(prof), "metal", segs=16, closed=False)
        else:
            mb.cyl([0, 0, z0], rc, z1 - z0, "metal", segs=12)
            n_col = {"plain": 0, "simple": 1, "detailed": 3, "ornate": 4}[orn]
            for k in range(n_col):
                zz = z0 + (z1 - z0) * (k + 1) / (n_col + 1)
                G.torus_ring(mb, rc + 0.001, zz, 0.004, "metal", segs=12, tsegs=6)


def gourd_base(mb, H_top, R, p):
    zf = 0.012
    zb = zf + 0.62 * (H_top - zf)
    with mb.in_part("base"):
        mb.cyl([0, 0, 0], 0.6 * R, zf, "metal", segs=_seg(0.6 * R))
        L = zb - zf
        if p.ornament in ("detailed", "ornate"):
            rr = [(0.0, 0.0), (0.3, 0.0), (0.5, 0.08), (0.62, 0.3), (0.5, 0.52), (0.26, 0.62), (0.4, 0.78), (0.3, 0.92),
                  (0.12, 0.97), (0.12, 1.0), (0.0, 1.0)]
        else:
            rr = [(0.0, 0.0), (0.3, 0.0), (0.5, 0.08), (0.63, 0.32), (0.6, 0.55), (0.45, 0.8), (0.2, 0.95),
                  (0.13, 1.0), (0.0, 1.0)]
        prof = np.array([(R * a, zf - 0.0005 + L * b) for a, b in rr])
        G.revolve(mb, prof, "frame", segs=_seg(0.6 * R), closed=False, part="body")
        if p.ornament == "ornate":
            G.torus_ring(mb, 0.6 * R - 0.005, zf + 0.004, 0.004, "metal", segs=_seg(0.6 * R), tsegs=6)
    with mb.in_part("stem"):
        mb.cyl([0, 0, zb - 0.0004], 0.009, H_top - zb + 0.0009, "metal", segs=12)
        if p.ornament != "plain":
            mb.cyl([0, 0, zb - 0.0004], 0.016 if p.ornament == "simple" else 0.02, 0.008, "metal", segs=16)


def tripod_base(mb, H_top, R, p, floor=False):
    zh = (0.62 if floor else 0.55) * H_top
    rfoot = (0.92 if floor else 0.55) * R
    rl0, rl1 = (0.012, 0.009) if floor else (0.008, 0.0065)
    with mb.in_part("hub"):
        mb.cyl([0, 0, zh - 0.03], 0.024 if floor else 0.018, 0.045, "metal", segs=16)
    for k in range(3):
        a = TAU * k / 3 + math.pi / 2
        top = [0.016 * math.cos(a), 0.016 * math.sin(a), zh + 0.005]
        foot = [rfoot * math.cos(a), rfoot * math.sin(a), rl0]
        d = np.subtract(top, foot)
        d /= np.linalg.norm(d)
        foot0 = np.subtract(foot, d * rl0 * 1.0)
        with mb.in_part(f"leg{k}"):
            mb.tube(foot0 + [0, 0, -foot0[2]], top, rl0, rl1, role="leg", segs=10)
            if p.ornament in ("detailed", "ornate"):
                mb.tube(foot0 + [0, 0, -foot0[2]], foot0 + d * 0.03, rl0 * 1.25, rl0 * 1.25, role="metal", segs=10)
    with mb.in_part("stem"):
        mb.cyl([0, 0, zh + 0.014], 0.009, H_top - zh - 0.0135, "metal", segs=12)


def _table(mb, p, w, d, h, floor=False):
    R = min(w, d) / 2
    hf = 0.03 if not floor else 0.04
    sh = p.shade_shape if p.shade_shape != "bare" else "drum"
    q = Params(**dict(_pd(p), shade_shape=sh))
    if sh == "globe":
        Rg = min(R, (0.3 if not floor else 0.2) * h)
        info = shade_assembly(mb, q, Rg, 2 * Rg, h - 2 * Rg * _globe_frac(Rg), mount="bottom")
        anchor = info["anchor"]
    else:
        Hs = shade_height(sh, R, h, "floor" if floor else "table")
        if sh == "dome":
            Hs = min(Hs, 0.9 * R)
        z0 = h - hf - Hs
        info = shade_assembly(mb, q, R, Hs, z0, mount="bottom")
        finial(mb, info["top"] - 0.001, h - info["top"] + 0.001, ornament=p.ornament)
        anchor = info["anchor"]
    if p.base == "gourd" and not floor:
        gourd_base(mb, anchor, R, p)
    elif p.base == "tripod":
        tripod_base(mb, anchor, R, p, floor=floor)
    elif p.base == "arc" and floor:
        raise ValueError("arc is drawn by _arc_floor")
    else:
        column_base(mb, anchor, R, p, floor=floor)


def _globe_frac(R):
    prof = shade_profile("globe", R, 2 * R, 0.0, max(0.3 * R, 0.035))
    return float(prof[-1, 1] / (2 * R))


def _pd(p):
    return {k: getattr(p, k) for k in PARAMS}


def _arc_floor(mb, p, w, d, h):
    R = min(w, d) / 2
    rb = 0.6 * R
    c = R - rb
    bx, by = -c, c
    sx, sy = c, -c
    hb = 0.045
    with mb.in_part("base"):
        prof = [(0, 0), (rb, 0), (rb, 0.6 * hb), (0.94 * rb, hb), (0, hb)]
        G.revolve(mb, np.asarray(prof), "stone", segs=_seg(rb), closed=False, cx=bx, cy=by)
    sh = p.shade_shape if p.shade_shape != "bare" else "dome"
    q = Params(**dict(_pd(p), shade_shape=sh))
    rs = rb
    if sh == "globe":
        Hs = 2 * rs
    else:
        Hs = min(shade_height(sh, rs, h, "pendant"), 0.2 * h)
    ztop = h - 0.05
    if sh == "globe":
        top_frac = shade_profile("globe", rs, 2 * rs, max(0.22 * rs, 0.03), 0.0)[-1, 1]
        z0 = ztop - 0.0195 - top_frac
    else:
        z0 = ztop - 0.024 - Hs + 0.004
    info = shade_assembly(mb, q, rs, Hs, z0, cx=sx, cy=sy, mount="top", diffuser=False)
    za = info["anchor"]

    u = np.array([sx - bx, sy - by]) / max(math.hypot(sx - bx, sy - by), 1e-6)
    L = math.hypot(sx - bx, sy - by)
    rp = 0.011
    zt = h - rp
    pts = []
    for s, z in [(0.0, hb - 0.0004), (0.0, 0.55 * h), (0.0, 0.8 * h)]:
        pts.append([bx + u[0] * s, by + u[1] * s, z])
    zA, zB = 0.8 * h, za + 0.03
    for k in range(1, 12):
        a = math.pi * k / 12
        f = (1 - math.cos(a)) / 2
        z = zA + (zB - zA) * f + (zt - max(zA, zB)) * math.sin(a) ** 0.7
        pts.append([bx + u[0] * L * f, by + u[1] * L * f, z])
    pts.append([sx, sy, za + 0.03])
    pts.append([sx, sy, za - 0.0004])
    circ = np.c_[np.cos(np.arange(10) * TAU / 10), np.sin(np.arange(10) * TAU / 10)] * rp
    with mb.in_part("stem"):
        mb.sweep(np.asarray(pts), circ, "metal")


def _pendant(mb, p, w, d, h):
    R = min(w, d) / 2
    orn = p.ornament
    if p.shade_shape == "bare":
        rc = R
        canopy(mb, h, rc, 0.025, ornament=orn)
        rbulb = 0.9 * R
        Hb = 2.6 * rbulb
        hs = 0.045
        zs1 = Hb + hs
        socket(mb, Hb - 0.0005, hs, 0.42 * rbulb, ornament=orn)
        with mb.in_part("bulb_glass"):
            ph = np.linspace(-math.pi / 2, math.asin(0.5), 9)
            pts = [(rbulb * math.cos(a), rbulb + rbulb * math.sin(a)) for a in ph]
            pts[0] = (0.012, 0.0)
            outer = np.array(pts + [(0.3 * rbulb, Hb)])
            G.revolve(mb, G.shell_loop(outer, 0.0015), "shade", segs=16)
        with mb.in_part("bulb_core"):
            mb.cyl([0, 0, 0.35 * rbulb], 0.0035, Hb - 0.35 * rbulb + 0.0003, "emit", segs=6)
            mb.cyl([0, 0, 0.28 * rbulb], 0.22 * rbulb, 0.07 * rbulb, "emit", segs=10)
        with mb.in_part("cord"):
            mb.cyl([0, 0, zs1 - 0.0004], 0.0035, h - 0.025 - zs1 + 0.0008, "metal", segs=8)
        return
    sh = p.shade_shape
    rcan = min(float(np.clip(0.3 * R, 0.04, 0.08)), R)
    canopy(mb, h, rcan, 0.03, ornament=orn)
    if sh == "globe":
        info = shade_assembly(mb, p, R, 2 * R, 0.0, mount="top", diffuser=True)
    else:
        Hs = min(shade_height(sh, R, h, "pendant"), 0.55 * h)
        info = shade_assembly(mb, p, R, Hs, 0.0, mount="top", diffuser=True)
    with mb.in_part("cord"):
        z0c = info["anchor"] - 0.0004
        mb.cyl([0, 0, z0c], 0.0035, h - 0.03 - z0c + 0.0004, "metal", segs=8)


def _chandelier(mb, p, w, d, h):
    R = min(w, d) / 2
    orn = p.ornament
    nt = ("one", "two", "three").index(p.tiers) + 1
    canopy(mb, h, float(np.clip(0.12 * R, 0.05, 0.09)), 0.035, ornament="detailed" if orn != "plain" else "plain")
    sh = p.shade_shape
    cup_r = 0.034
    if sh == "empire":
        s_rb, s_h = 0.058, 0.08
    elif sh == "globe":
        s_rb, s_h = 0.05, 0.1
    else:
        s_rb, s_h = 0.0, 0.0
    tip = max(cup_r, s_rb)
    zb0 = 0.11
    gap_t = 0.2
    zt0 = zb0 + 0.1
    tier_z = [zt0 + gap_t * i for i in range(nt)]
    zb1 = tier_z[-1] + 0.12

    rbody = 0.045
    with mb.in_part("body"):
        prof = [(0, zb0), (0.5 * rbody, zb0), (rbody * 1.3, zb0 + 0.04)]
        for z in tier_z:
            prof += [(rbody * 0.7, z - 0.06), (rbody * 1.25, z - 0.012), (rbody * 1.25, z + 0.012), (rbody * 0.7, z + 0.05)]
        prof += [(rbody * 0.6, zb1 - 0.03), (rbody, zb1 - 0.012), (0.4 * rbody, zb1), (0, zb1)]
        G.revolve(mb, np.asarray(prof), "metal", segs=16, closed=False)
    with mb.in_part("drop"):
        prof = [(0, 0.0), (0.012, 0.012), (0.03, 0.045), (0.022, 0.08), (0.008, zb0 - 0.006), (0.008, zb0 + 0.002),
                (0, zb0 + 0.002)]
        G.revolve(mb, np.asarray(prof), "glass", segs=8, closed=False)
    with mb.in_part("stem"):
        mb.cyl([0, 0, zb1 - 0.002], 0.009, h - 0.035 - zb1 + 0.0025, "metal", segs=10)
        nb = {"plain": 0, "simple": 1, "detailed": 2, "ornate": 3}[orn]
        for k in range(nb):
            zz = zb1 + (h - 0.035 - zb1) * (k + 1) / (nb + 1)
            G.ellipsoid(mb, (0, 0, zz), (0.022, 0.022, 0.03), "metal", segs=12, rings=6)
    narm = (8, 6, 5)
    circ = np.c_[np.cos(np.arange(8) * TAU / 8), np.sin(np.arange(8) * TAU / 8)] * 0.0065
    for i, z in enumerate(tier_z):
        ra = (R - tip) * (1.0 - 0.3 * i)
        n = narm[i]
        for k in range(n):
            a = TAU * k / n + (0.0 if i % 2 == 0 else math.pi / n)
            ca, sa = math.cos(a), math.sin(a)
            zc = z + 0.07
            path = []
            for t in np.linspace(0, 1, 10):
                rr = (rbody * 1.25 - 0.0004) + (ra - rbody * 1.25) * (1 - (1 - t) ** 2)
                zz = z - 0.07 * math.sin(math.pi * min(1.0, t * 1.25)) + (zc - z) * t ** 3
                path.append([rr * ca, rr * sa, zz])
            path[-1] = [ra * ca, ra * sa, zc + 0.002]
            with mb.in_part(f"arm{i}_{k}"):
                mb.sweep(np.asarray(path), circ, "metal", up=(0, 0, 1))
                prof = [(0, zc), (0.012, zc), (cup_r, zc + 0.01), (cup_r, zc + 0.014), (0.011, zc + 0.016),
                        (0.011, zc + 0.02), (0, zc + 0.02)]
                G.revolve(mb, np.asarray(prof), "metal", segs=12, closed=False, cx=ra * ca, cy=ra * sa)
                if orn in ("detailed", "ornate"):
                    q = path[4]
                    G.ellipsoid(mb, q, (0.011, 0.011, 0.011), "metal", segs=8, rings=4)
            cx, cy = ra * ca, ra * sa
            zs = zc + 0.0195
            with mb.in_part(f"candle{i}_{k}"):
                mb.cyl([cx, cy, zs], 0.0115, 0.07, "frame", segs=10)
            bulb(mb, zs + 0.0695, 0.05, 0.016, cx, cy, part=f"bulb{i}_{k}", kind="candle", segs=10)
            if sh == "empire":
                info_z = zs + 0.07 + 0.012
                draw_shade(mb, "empire", p.shade_material, s_rb, s_h, info_z, cx, cy, part=f"shadeS{i}_{k}", segs=16,
                           detail=False)
                with mb.in_part(f"shadeS{i}_{k}"):
                    mb.tube([cx, cy, zs + 0.07 + 0.045], [cx + 0.56 * s_rb - 0.004, cy, info_z + s_h - 0.001], 0.0015,
                            role="shade", segs=4)
            elif sh == "globe":

                zg = zc + 0.0145
                draw_shade(mb, "globe", p.shade_material, s_rb, 2 * s_rb, zg, cx, cy, open_bot=0.03, open_top=0.012,
                           part=f"shadeS{i}_{k}", segs=16, detail=False)


def _sconce(mb, p, w, d, h):
    R = w / 2
    yc = -d / 2 + R
    pt = 0.014
    orn = p.ornament
    sh = p.shade_shape if p.shade_shape != "bare" else "drum"
    q = Params(**dict(_pd(p), shade_shape=sh))
    pw = min(w, max(0.06, 0.7 * w))
    ph = 0.62 * h
    with mb.in_part("plate"):
        if orn == "plain":
            mb.box([-pw / 2, d / 2 - pt, 0.0], [pw / 2, d / 2, ph], "metal")
        else:
            ch = {"simple": 0.003, "detailed": 0.005, "ornate": 0.006}[orn]
            mb.box([-pw / 2, d / 2 - pt, 0.0], [pw / 2, d / 2, ph], "metal", chamfer=ch)
            if orn in ("detailed", "ornate"):
                mb.box([-pw / 2 + 0.01, d / 2 - pt - 0.004, 0.012], [pw / 2 - 0.01, d / 2 - pt + 0.0005, ph - 0.012],
                       "metal", chamfer=0.002)
    if sh == "globe":
        Rg = min(R, 0.42 * h)
        hgl = 2 * Rg * _globe_frac(Rg)
        z0 = h - hgl
        info = shade_assembly(mb, q, Rg, 2 * Rg, z0, cx=0.0, cy=-d / 2 + Rg, mount="bottom")
        yc = -d / 2 + Rg
    else:
        Hs = {"drum": 0.62, "empire": 0.62, "cone": 0.6, "dome": 0.42}[sh] * h
        if sh == "dome":
            Hs = min(Hs, 0.9 * R)
        z0 = h - 0.012 - Hs
        info = shade_assembly(mb, q, R, Hs, z0, cx=0.0, cy=yc, mount="bottom")
        finial(mb, info["top"] - 0.001, h - info["top"] + 0.001, cx=0.0, cy=yc, ornament=orn)
    za = info["anchor"]
    zarm = 0.3 * h
    circ = np.c_[np.cos(np.arange(8) * TAU / 8), np.sin(np.arange(8) * TAU / 8)] * 0.006
    y0 = d / 2 - pt - 0.0004
    pts = [[0, y0, zarm], [0, y0 - 0.25 * (y0 - yc), zarm - 0.004], [0, y0 - 0.6 * (y0 - yc), zarm + 0.004],
           [0, yc + 0.012, zarm + 0.25 * (za - zarm)], [0, yc, zarm + 0.6 * (za - zarm)], [0, yc, za + 0.0004]]
    if za - zarm < 0.03:
        zh_ = max(za - 0.012, 0.0066)
        pts = [[0, y0, zh_], [0, (y0 + yc) / 2, zh_], [0, yc + 0.01, zh_ + 0.001], [0, yc, max(za - 0.006, zh_ + 0.002)],
               [0, yc, za + 0.0004]]
    with mb.in_part("arm"):
        mb.sweep(np.asarray(pts), circ, "metal")


def _swing_arm(mb, p, w, d, h):
    R = w / 2
    yh = -d / 2 + R
    sh = p.shade_shape if p.shade_shape in ("drum", "dome", "cone") else "cone"
    Hh = 0.36 * h
    pt = 0.02
    with mb.in_part("plate"):
        mb.box([-0.04, d / 2 - pt, h - 0.16], [0.04, d / 2, h], "metal", chamfer=0.003)
    ze = h - 0.08
    with mb.in_part("arm"):
        mb.tube([0, d / 2 - pt + 0.002, ze], [0, yh, ze], 0.008, role="metal", segs=10)
        G.ellipsoid(mb, (0, yh, ze), (0.013, 0.013, 0.013), "metal", segs=10, rings=6)
        G.ellipsoid(mb, (0, d / 2 - pt - 0.01, ze), (0.014, 0.012, 0.014), "metal", segs=10, rings=6)
        mb.tube([0, yh, ze], [0, yh, Hh + 0.0153], 0.008, role="metal", segs=10)

    if sh == "drum":
        prof = np.array([[R, 0.0], [R, Hh * 0.85], [0.6 * R, Hh]])
    elif sh == "dome":
        t = np.linspace(0, math.acos(0.2), 7)
        prof = np.c_[R * np.cos(t), Hh * np.sin(t) / np.sin(t[-1])]
    else:
        prof = np.array([[R, 0.0], [0.62 * R, 0.55 * Hh], [0.32 * R, Hh]])
    with mb.in_part("shade"):
        prd = prof.copy()
        prd[:, 0] -= 0.0025
        G.revolve(mb, G.shell_loop(prd, 0.0015), "shade", segs=24, cy=yh)
        G.torus_ring(mb, R - 0.0025, 0.0025, 0.0025, "shade", segs=24, cy=yh)
    rt = float(prof[-1, 0]) - 0.002
    with mb.in_part("fitter"):
        mb.cyl([0, yh, Hh - 0.0003], rt + 0.0045, 0.016, "metal", segs=16)
        mb.cyl([0, yh, Hh - 0.045], 0.016, 0.0448, "metal", segs=12)
    with mb.at(T(0.0, yh, Hh - 0.045 + 0.0005) @ np.diag([1.0, 1.0, -1.0, 1.0])):
        bulb(mb, 0.0, min(0.075, Hh - 0.06), 0.024)
    with mb.in_part("diffuser"):
        r_in = float(np.interp(0.0075, prof[:, 1], prof[:, 0])) - 0.0025 - 0.0015 - 0.0003
        mb.cyl([0, yh, 0.006], r_in, 0.003, "emit", segs=24)


def x_loft(mb, loop, x0, x1, role, smooth=False):
    from ..core.mesh import ccw, earcut
    loop = ccw(np.asarray(loop, float))
    n = len(loop)
    r0 = np.c_[np.full(n, x0), loop]
    r1 = np.c_[np.full(n, x1), loop]
    mb.loft([r0, r1], role, closed=True, caps=False, smooth=smooth)
    tri = earcut(loop)

    mb.emit(r1, [list(t) for t in tri], role)
    mb.emit(r0, [list(t)[::-1] for t in tri], role)


def _picture_light(mb, p, w, d, h):
    L = w
    dh = min(0.06, d - 0.03)
    y0 = -d / 2

    a = np.linspace(math.pi * 1.0, math.pi * 0.5, 7)
    rr = dh
    pro = np.c_[y0 + rr + rr * np.cos(a), h - rr * 0.0 + (h * 0.75) * (np.sin(a) - 1)]
    pro[:, 1] = np.clip(pro[:, 1], 0.0, h)
    t = 0.0018
    inner = pro + np.c_[np.zeros(len(pro)), -np.full(len(pro), t)]
    inner[:, 0] += t
    loop = np.vstack([pro, inner[::-1]])
    with mb.in_part("shade"):
        x_loft(mb, loop, -L / 2, L / 2, "shade", smooth=False)
    with mb.in_part("fitter"):
        for sx in (-1, 1):
            mb.box([sx * L / 2 - (0.006 if sx > 0 else 0), y0, 0.0], [sx * L / 2 + (0.006 if sx < 0 else 0), y0 + dh, h],
                   "metal")
    with mb.in_part("bulb_strip"):
        zst = 0.012
        mb.box([-L / 2 + 0.006 - 0.0003, y0 + 0.012, zst], [L / 2 - 0.006 + 0.0003, y0 + 0.028, zst + 0.009], "emit")
    with mb.in_part("arm"):
        for sx in (-1, 1):
            x = sx * (L / 2 - 0.003)
            mb.tube([x, y0 + dh, 0.6 * h], [x, d / 2 - 0.006, 0.6 * h], 0.005, role="metal", segs=8)
    hw = max(0.02, 0.032 * L)
    with mb.in_part("plate"):
        for sx in (-1, 1):
            x = sx * (L / 2 - hw)
            mb.box([x - hw, d / 2 - 0.006, 0.0], [x + hw, d / 2, h], "metal", chamfer=0.0015)


def _banker(mb, p, w, d, h):
    rs = min(0.19 * h, 0.47 * d)
    zc = h - rs
    yc = -d / 2 + rs + 0.004
    hb = 0.03
    with mb.in_part("base"):
        mb.rbox([0, 0, hb / 2], [0.66 * w, d, hb], "metal", r=0.012, seg=2)

    a = np.linspace(math.radians(-30), math.radians(210), 13)
    t = 0.003
    outer = np.c_[yc + rs * np.cos(a), zc + rs * np.sin(a)]
    inner = np.c_[yc + (rs - t) * np.cos(a), zc + (rs - t) * np.sin(a)]
    loop = np.vstack([outer, inner[::-1]])
    with mb.in_part("shade"):
        x_loft(mb, loop, -w / 2, w / 2, "shade", smooth=True)
    with mb.in_part("fitter"):
        for sx in (-1, 1):
            mb.box([sx * (w / 2 - 0.004) - 0.004, yc - 0.012, zc - rs * 0.55], [sx * (w / 2 - 0.004) + 0.004, yc + 0.012,
                                                                                zc + rs - t + 0.0005], "metal")
        mb.box([-0.7 * w / 2, yc + 0.006, zc - rs * 0.55 - 0.008], [0.7 * w / 2, yc + 0.026, zc - rs * 0.55], "metal")
    with mb.in_part("bulb"):
        mb.tube([-(w / 2 - 0.008) + 0.0005, yc, zc - 0.012], [w / 2 - 0.008 - 0.0005, yc, zc - 0.012], 0.012,
                role="emit", segs=10)
    with mb.in_part("stem"):
        mb.cyl([0, yc + 0.016, hb - 0.0004], 0.01, zc - rs * 0.55 - 0.008 - hb + 0.0009, "metal", segs=12)
    with mb.in_part("chain"):
        ych = yc - rs * math.cos(math.radians(30)) + 0.004
        zch = zc - rs * math.sin(math.radians(30)) + 0.002
        mb.cyl([0.06, ych, zch - 0.07], 0.0012, 0.07, "metal", segs=5)
        G.ellipsoid(mb, (0.06, ych, zch - 0.072), (0.004, 0.004, 0.005), "metal", segs=6, rings=4)


BUILDERS = {"pendant": _pendant, "chandelier": _chandelier, "sconce": _sconce, "swing_arm": _swing_arm,
            "picture_light": _picture_light, "banker": _banker}


def mesh(params, dims, seed):
    w, d, h = (float(v) for v in dims)
    mb = MeshBuilder()
    fx = params.fixture
    if fx == "table":
        _table(mb, params, w, d, h)
    elif fx == "floor":
        if params.base == "arc":
            _arc_floor(mb, params, w, d, h)
        else:
            _table(mb, params, w, d, h, floor=True)
    else:
        BUILDERS[fx](mb, params, w, d, h)
    md = mb.build()
    return G.fit(md, (w, d, h))


def contact_of(fx):
    return {"table": "table", "floor": "floor", "banker": "table", "pendant": "ceiling", "chandelier": "ceiling"}.get(
        fx, "wall")
