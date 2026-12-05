from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ..core import materials as mt
from ..core.params import spec
from ..core.tokens import TOKENS
from . import geo

GV = 3

SLOT_FIXED = ("form",)
CAT = "beds"

FORMS = ("standard", "single", "low_floor", "bunk", "canopy", "house")


_LEGACY_NAMES = ("CHILD_FORM", "FRAME_HEAD", "form_of")


def __getattr__(name):
    if name in _LEGACY_NAMES:
        from . import legacy as _L
        return getattr(_L, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _schema_program(P) -> bool:
    return getattr(P, "specs", None) is None


@dataclass(frozen=True)
class Params:
    headboard: Literal["none", "low_panel", "tall_padded", "channel", "slatted", "metal_bars"] = "low_panel"
    footboard: Literal["none", "low", "high"] = "none"
    under: Literal["legs", "platform", "drawers"] = "legs"
    bedding_style: Literal["tucked", "relaxed", "layered"] = "layered"
    pillow_count: Literal["two", "four", "six"] = "two"
    form: Literal["standard", "single", "low_floor", "bunk", "canopy", "house"] = "standard"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    metal_finish: Literal["matte_black", "brass", "chrome", "brushed_steel", "aged_bronze"] = "matte_black"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"
    edge: Literal["crisp", "soft", "rounded"] = "crisp"


PARAMS = {
    "headboard": spec(("none", "no headboard"), ("low_panel", "low flat panel"),
                      ("tall_padded", "tall padded headboard"), ("channel", "tall headboard with vertical channels"),
                      ("slatted", "wooden slat headboard"), ("metal_bars", "thin metal bars"),
                      default="low_panel", affects_dims=True),
    "footboard": spec(("none", "no footboard"), ("low", "low footboard"),
                      ("high", "footboard as tall as the headboard"), ordered=True, axis="none -> high"),
    "under": spec(("legs", "visible legs, open space under the bed"), ("platform", "low solid platform base"),
                  ("drawers", "drawers in the base")),
    "bedding_style": spec(("tucked", "neat, tucked-in duvet"), ("relaxed", "loose, rumpled duvet"),
                          ("layered", "duvet with a folded throw and extra pillows"), ordered=True,
                          axis="neat -> layered", default="layered"),
    "pillow_count": spec(("two", "two pillows"), ("four", "four pillows"), ("six", "six pillows, stacked"),
                         ordered=True, axis="few -> many"),


    "form": spec(("standard", "standard double bed"), ("single", "one-person bed with corner posts"),
                 ("low_floor", "mattress frame resting on the floor"), ("bunk", "two beds stacked one above the other"),
                 ("canopy", "bed with four posts and an overhead frame"),
                 ("house", "bed inside a frame shaped like a house"),
                 note="slot-fixed by room and bed_type; not a Jev choice"),
    "wood_tone": TOKENS["wood_tone"], "metal_finish": TOKENS["metal_finish"], "ornament": TOKENS["ornament"],
    "edge": TOKENS["edge"],
}

def constrain(room, plan, slot=None) -> dict:
    from . import legacy as _L
    return _L.constrain(room, plan, slot)


def default_for(slot) -> dict:
    from . import legacy as _L
    return _L.default_for(slot)


def dims(params, envelope):
    w, d, h = (float(v) for v in envelope)
    md = geo_mesh(params, (w, d, h), 0)
    return (w, d, round(min(h, float(md.dims()[2])), 4))


def _kit_mats(slot):
    return (((slot.kit or {}).get("proc") or {}).get("mats") or {}) if slot is not None else {}


def materials(params, P, M, slot=None) -> dict:
    km = _kit_mats(slot)
    room = getattr(P, "room", None)
    wood = mt.wood(P, M, params.wood_tone)
    metal = mt.metal(M, params.metal_finish)
    white = dict(km.get("pl") or M.fabric("#f1f0ec", "cotton"))
    bedding = dict(km.get("du") or M.fabric(P.acc[0] if getattr(P, "acc", None) else "#e7e1d6", "cotton", 0.6))
    throw = dict(km.get("th") or M.fabric("#6f8faf", "linen", 0.5))
    pillow = dict(km.get("pa") or km.get("pl") or white)
    from ... import spec3


    old = _schema_program(P)
    if old:
        from . import legacy as _L
    head_fab = dict(km["fr"]) if (old and _L.kit_headboard(P, km)) else M.fabric(spec3.FIXED["headboard"], "velvet",
                                                                                 0.5)
    frame, leg, front = wood, wood, dict(km.get("dq") or wood)
    if old:
        frame, leg = _L.frame_leg(P, km, wood, metal, head_fab)
    if room == "children_room":
        front = dict(km.get("pn") or frame)
    piping = dict(head_fab)
    if "mul" in piping:
        piping["mul"] = [round(c * 0.6, 4) for c in piping["mul"]]
    return {"frame": frame, "leg": leg, "uph": head_fab, "piping": piping, "front": front, "handle": metal,
            "metal": metal, "linen": white, "bedding": bedding, "throw": throw, "pillow": pillow,
            "fabric": dict(km.get("cn") or {"rgb": [0.74, 0.6, 0.86], "rough": 0.9, "trans": 0.3}), "gap": mt.gap()}


def geo_mesh(params, dims, seed):
    w, d, h = dims
    return geo.build_bed(params, w, d, h, seed)


def mesh(params, dims, seed):
    return geo_mesh(params, dims, seed)
