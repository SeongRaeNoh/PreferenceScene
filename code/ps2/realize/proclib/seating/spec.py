from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ..core import materials as mt
from ..core.params import spec
from ..core.tokens import TOKENS
from . import geo

GV = 2
SLOT_FIXED = ("piece",)
CAT = "seating"
REPLACES_CATALOGUE = True

PIECES = ("sofa", "loveseat", "armchair", "sectional_u", "sectional_l", "bench", "ottoman", "window_seat",
          "banquette", "floor_cushion")
BACKED = ("sofa", "loveseat", "armchair", "sectional_u", "sectional_l", "banquette")


@dataclass(frozen=True)
class Params:
    arm_style: Literal["square", "rolled", "sloped", "wood_frame", "none"] = "square"
    back_style: Literal["tight", "loose", "tufted", "channel"] = "loose"
    back_height: Literal["low", "medium", "high"] = "medium"
    seat_cushions: Literal["bench", "two", "three"] = "three"
    base: Literal["legs", "block_feet", "skirt", "plinth"] = "legs"
    pillows: Literal["none", "two", "four", "many"] = "two"
    frame_style: Literal["wood_tapered", "wood_splayed", "wood_turned", "metal", "rattan"] = "wood_tapered"
    piece: Literal["sofa", "loveseat", "armchair", "sectional_u", "sectional_l", "bench", "ottoman", "window_seat",
                   "banquette", "floor_cushion"] = "sofa"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    metal_finish: Literal["matte_black", "brass", "chrome", "brushed_steel", "aged_bronze"] = "matte_black"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"
    edge: Literal["crisp", "soft", "rounded"] = "crisp"

    accent_textile: Literal["neutral", "warm", "cool", "green", "pink", "mixed"] = "mixed"


PARAMS = {
    "arm_style": spec(("square", "straight square arms"), ("rolled", "rolled, curved arms"),
                      ("sloped", "thin sloped arms"), ("wood_frame", "exposed wooden frame arms"), ("none", "no arms")),
    "back_style": spec(("tight", "smooth fixed back"), ("loose", "separate plump back cushions"),
                       ("tufted", "buttoned, tufted back"), ("channel", "vertical channel stitching"),
                       default="loose"),
    "back_height": spec(("low", "low lounge back"), ("medium", "standard back"), ("high", "tall upright back"),
                        ordered=True, axis="low -> high", default="medium", affects_dims=True),
    "seat_cushions": spec(("bench", "one long seat cushion"), ("two", "two seat cushions"),
                          ("three", "three seat cushions"), ordered=True, axis="few -> many", default="three"),
    "base": spec(("legs", "raised on visible legs"), ("block_feet", "low block feet"),
                 ("skirt", "fabric skirt to the floor"), ("plinth", "solid base to the floor")),
    "pillows": spec(("none", "no throw pillows"), ("two", "a pair of throw pillows"), ("four", "four throw pillows"),
                    ("many", "a pile of mixed pillows"), ordered=True, axis="none -> many", default="two",
                    affects_dims=True,
                    note="affects the height of the window_seat piece only (pillows stand above the seat)"),
    "frame_style": spec(("wood_tapered", "tapered wooden legs"), ("wood_splayed", "angled, splayed wooden legs"),
                        ("wood_turned", "turned, carved wooden legs and bun feet"), ("metal", "slim metal legs"),
                        ("rattan", "rattan poles with woven cane sides"),
                        note="fixed by furniture_style where the room has it (living, library, waiting)"),
    "piece": spec(*((p, {"sofa": "three-seat sofa", "loveseat": "two-seat sofa", "armchair": "armchair",
                         "sectional_u": "U-shaped sectional", "sectional_l": "L-shaped sectional",
                         "bench": "upholstered bench", "ottoman": "ottoman or footstool",
                         "window_seat": "built-in window seat", "banquette": "fixed upholstered wall bench",
                         "floor_cushion": "floor cushion"}[p]) for p in PIECES),
                  note="slot-fixed object kind (constrain returns one value); not a Jev choice"),
    "wood_tone": TOKENS["wood_tone"], "metal_finish": TOKENS["metal_finish"], "ornament": TOKENS["ornament"],
    "edge": TOKENS["edge"],
    "accent_textile": spec(("neutral", "off-white floor cushions"), ("warm", "warm amber floor cushions"),
                           ("cool", "cool blue-grey floor cushions"), ("green", "muted grey-green floor cushions"),
                           ("pink", "dusty pink floor cushions"),
                           ("mixed", "floor cushions in different bright colours"), default="mixed",
                           note="floor cushions only (§5.1: no schema attribute owns their colour); "
                                "mixed = the kit's colours; fixed for every other piece"),
}

STYLED_ROOMS = ("living_room", "library", "waiting_room")


_LEGACY_NAMES = ("STYLE_ARM", "STYLE_BASE", "STYLE_FRAME", "STYLE_DEFAULT")


def __getattr__(name):
    if name in _LEGACY_NAMES:
        from . import legacy as _L
        return getattr(_L, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def piece_of(slot) -> str:
    if slot is None:
        return "sofa"
    t, b = slot.typ, slot.base
    if t == "cushion":
        return "floor_cushion"
    if t == "window_seat":
        return "window_seat"
    if t == "ottoman":
        return "ottoman"
    if t == "bench":
        return "banquette" if b == "banquette" else "bench"
    if t == "armchair":
        return "armchair"
    if b == "sectional":
        return "sectional_l" if slot.room == "waiting_room" else "sectional_u"
    if b == "loveseat":
        return "loveseat"
    return "sofa"


def _style(room, plan):
    return plan.get("furniture_style") if room in STYLED_ROOMS else None


def constrain(room, plan, slot=None) -> dict:
    out = {}
    st = _style(room, plan)
    orn = (slot.tokens or {}).get("ornament") if slot is not None else None
    if st is not None:


        from . import legacy as _L
        out.update(_L.style_constrain(st))
        if orn is None:
            orn = _L.style_ornament(st)
    if orn in ("plain", "simple"):
        out["back_style"] = ("tight", "loose", "channel")
    pc = piece_of(slot) if slot is not None else None
    if pc is None:
        return out
    out["piece"] = (pc,)
    if pc != "floor_cushion":
        out["accent_textile"] = ("mixed",)
    if pc == "armchair":
        out["seat_cushions"] = ("bench",)
        out["pillows"] = ("none", "two")
    if pc in ("bench", "ottoman", "window_seat", "banquette", "floor_cushion"):
        out["arm_style"] = ("none",)
    if pc in ("bench", "ottoman", "window_seat", "floor_cushion"):
        out["back_style"] = ("tight",)
        out["back_height"] = ("medium",)
    if pc in ("bench", "ottoman", "floor_cushion"):
        out["pillows"] = ("none",)
    if pc in ("ottoman", "floor_cushion"):
        out["seat_cushions"] = ("bench",)
    if pc == "window_seat":
        out["base"] = ("plinth",)
    if pc == "banquette":
        out["base"] = ("plinth", "skirt")
    if pc == "floor_cushion":
        out["base"] = ("plinth",)
        out["frame_style"] = ("wood_tapered",)
    return out


def default_for(slot) -> dict:
    d = {}
    st = _style(slot.room, slot.plan)
    if st is not None:


        from . import legacy as _L
        d.update(_L.style_default(st))
    pc = piece_of(slot)
    d["piece"] = pc


    d["back_height"] = "high"
    w = float(slot.envelope[0])
    if pc == "loveseat" or (pc == "sofa" and w < 1.75):
        d["seat_cushions"] = "two"
    if pc in ("armchair", "bench", "ottoman", "floor_cushion"):
        d["pillows"] = "none"
    if pc == "window_seat":
        d["seat_cushions"] = "bench"
    if pc == "banquette":
        d["base"] = "plinth"
        d["seat_cushions"] = "two"
    if pc in ("sectional_l",):
        d["seat_cushions"] = "two"
    return d


def _top(params, env):
    w, d, h = env
    pc = params.piece
    if pc in BACKED:
        sh = 0.45 if pc == "banquette" else geo.SEAT_H
        return sh + geo.BACK_FRAC[params.back_height] * max(0.0, h - sh)
    if pc == "window_seat" and params.pillows == "none":
        return min(h, 0.45)
    return h


def dims(params, envelope):
    w, d, h = (float(v) for v in envelope)
    return (w, d, round(min(h, _top(params, (w, d, h))), 4))


def _shade(m, f):
    m = dict(m)
    if "mul" in m:
        m["mul"] = [round(c * f, 4) for c in m["mul"]]
    elif "rgb" in m:
        m["rgb"] = [round(c * f, 4) for c in m["rgb"]]
    else:
        m["mul"] = [f, f, f]
    return m


def materials(params, P, M, slot=None) -> dict:
    km = (((slot.kit or {}).get("proc") or {}).get("mats") or {}) if slot is not None else {}
    uph = next((dict(km[k]) for k in ("u", "c", "l") if k in km), None) or mt.uph(P, M)
    pil = dict(km["q"]) if "q" in km else _shade(uph, 1.12)
    pip = dict(km["bt"]) if "bt" in km else (dict(km["t"]) if "t" in km else _shade(uph, 0.6))
    if params.piece == "floor_cushion":
        pip = dict(km["t"]) if "t" in km else _shade(uph, 0.6)
        if params.accent_textile != "mixed":
            from ..lamps.spec import ACCENT
            uph = mt.fabric(M, ACCENT[params.accent_textile], "cotton")
            pip = _shade(uph, 0.6)
    wood = mt.wood(P, M, params.wood_tone)
    return {"uph": uph, "pillow": pil, "piping": pip, "frame": wood, "leg": wood,
            "metal": mt.metal(M, params.metal_finish), "cane": mt.cane(P, M), "gap": mt.gap()}


N_SEAT = {"bench": 1, "two": 2, "three": 3}


def mesh(params, dims, seed):
    w, d, h = dims
    pc = params.piece
    n = N_SEAT[params.seat_cushions]
    if pc == "floor_cushion":
        return geo.build_floor_cushion(params, w, d, h)
    if pc == "window_seat":
        return geo.build_window_seat(params, w, d, h, n)
    if pc in ("sectional_u", "sectional_l"):
        return geo.build_sectional(params, "U" if pc == "sectional_u" else "L", w, d, h, n)
    if pc == "armchair":
        n = 1
    return geo.build_run_piece(params, pc, w, d, h, n)
