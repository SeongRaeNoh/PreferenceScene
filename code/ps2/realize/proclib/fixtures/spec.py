from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ..core import materials as mt
from ..core.mesh import MeshBuilder
from ..core.params import spec
from ..core.tokens import TOKENS
from . import bath, kitchen

GV = 2
CAT = "fixtures"
REPLACES_CATALOGUE = True

PIECES = ("run", "island", "bar", "upper_closed", "upper_glass", "upper_open", "hood", "fridge",
          "vanity_floating", "vanity_washstand", "vanity_console", "vanity_builtin", "vanity_pedestal",
          "shower_walkin", "shower_framed", "shower_bench", "bathtub", "toilet")

SINKS = ("none", "0.083", "0.389", "0.504", "0.515", "0.585")
HOBS = ("none", "0.417", "0.5", "0.708", "0.905")


_MOVED = ("UPPER_PIECE", "VANITY_PIECE", "SHOWER_PIECE")


def __getattr__(name):
    if name in _MOVED:
        from . import legacy as _L
        return getattr(_L, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


TYPE_PIECE ={"kitchen_cabinet": "run", "kitchen_island": "island", "bar_table": "bar", "range_hood": "hood",
              "fridge": "fridge", "bathtub": "bathtub", "toilet": "toilet"}
SLOT_NOTE = "slot-fixed: one value per slot, set by constrain(); never asked"


@dataclass(frozen=True)
class Params:
    piece: Literal["run", "island", "bar", "upper_closed", "upper_glass", "upper_open", "hood", "fridge",
                   "vanity_floating", "vanity_washstand", "vanity_console", "vanity_builtin", "vanity_pedestal",
                   "shower_walkin", "shower_framed", "shower_bench", "bathtub", "toilet"] = "run"
    counter: Literal["std", "thick"] = "std"
    sink: Literal["none", "0.083", "0.389", "0.504", "0.515", "0.585"] = "none"
    hob: Literal["none", "0.417", "0.5", "0.708", "0.905"] = "none"
    door_style: Literal["slab", "shaker", "fluted", "beadboard"] = "shaker"
    handles: Literal["none", "bar", "knob", "edge"] = "bar"
    base: Literal["toe_kick", "flush", "legs"] = "toe_kick"
    tap: Literal["straight", "gooseneck", "cross"] = "straight"
    hood: Literal["chimney", "plaster", "hidden"] = "chimney"
    tub_style: Literal["built_in", "freestanding", "clawfoot"] = "built_in"
    toilet: Literal["floor", "wall_hung", "close_coupled"] = "close_coupled"
    wood_tone: Literal["bleached", "light_oak", "honey", "walnut", "espresso"] = "bleached"
    metal_finish: Literal["matte_black", "brass", "chrome", "brushed_steel", "aged_bronze"] = "matte_black"
    ornament: Literal["plain", "simple", "detailed", "ornate"] = "plain"
    edge: Literal["crisp", "soft", "rounded"] = "crisp"


PARAMS = {

    "piece": spec(("run", "kitchen counter run along a wall"), ("island", "kitchen island or peninsula"),
                  ("bar", "wall bar ledge"), ("upper_closed", "closed upper cabinets"),
                  ("upper_glass", "glass-front upper cabinets"),
                  ("upper_open", "doorless shelf boards on wall brackets"),
                  ("hood", "range hood"), ("fridge", "fridge"),
                  ("vanity_floating", "wall-mounted vanity cabinet with two basins"),
                  ("vanity_washstand", "basin stand on legs"), ("vanity_console", "basin on a slim wall-mounted top"),
                  ("vanity_builtin", "floor-standing vanity cabinet fitted to the wall"),
                  ("vanity_pedestal", "basin on a pedestal column"),
                  ("shower_walkin", "frameless walk-in shower"), ("shower_framed", "black-framed shower enclosure"),
                  ("shower_bench", "unenclosed shower with a built-in seat"),
                  ("bathtub", "bathtub with a shower curtain on a rail"),
                  ("toilet", "toilet"), note=SLOT_NOTE + "; 18 values: one per fixture kind and schema form"),
    "counter": spec(("std", "standard 4 cm worktop"), ("thick", "thick 6 cm butcher-block worktop"),
                    note=SLOT_NOTE + "; 2 values: thick where the old schema-label path's plan names a butcher-block "
                         "countertop (legacy.thick_counter)"),
    "sink": spec(*[(v, "no sink" if v == "none" else f"sink centred at {v} of the run length") for v in SINKS],
                 note=SLOT_NOTE + "; positions of the kit layouts (kitchen3.GEO)"),
    "hob": spec(*[(v, "no hob" if v == "none" else f"hob centred at {v} of the run length") for v in HOBS],
                note=SLOT_NOTE + "; positions of the kit layouts (kitchen3.GEO)"),
    "door_style": spec(("slab", "flat slab doors"), ("shaker", "framed shaker doors"),
                       ("fluted", "vertical ribbed doors"), ("beadboard", "narrow vertical grooves"),
                       default="shaker", labels=("slab", "shaker", "fluted", "beadboard"),
                       note="ornament = plain fixes slab (§5.3); default shaker = the kit's doors"),
    "handles": spec(("none", "no handles"), ("bar", "long bar handles"), ("knob", "small knobs"),
                    ("edge", "slim edge pulls"), default="bar", note="finish from metal_finish"),
    "base": spec(("toe_kick", "dark recessed toe kick"), ("flush", "plinth in the cabinet colour, flush with the doors"),
                 ("legs", "cabinets raised on metal legs, open below"),
                 note="kitchen runs and island only; added to §5.3 (brief: toe-kick or legs)"),
    "tap": spec(("straight", "upright tap with a straight spout"), ("gooseneck", "tall arched gooseneck tap"),
                ("cross", "traditional tap with two cross handles"),
                note="kitchen sinks and bathroom basins; added to §5.3 (brief: tap / fixture form)"),
    "hood": spec(("chimney", "stainless chimney hood"), ("plaster", "plaster-covered hood"),
                 ("hidden", "hidden in the cabinets"), note="kitchen hood only"),
    "tub_style": spec(("built_in", "built-in tub"), ("freestanding", "freestanding tub"), ("clawfoot", "clawfoot tub"),
                      note="bathtub only (the bathtub slot); clawfoot needs ornament >= detailed"),
    "toilet": spec(("floor", "floor-standing toilet against a boxed-in cistern"),
                   ("wall_hung", "wall-hung toilet, floor clear underneath"),
                   ("close_coupled", "toilet with a visible cistern"), default="close_coupled",
                   note="toilet only; default close_coupled (the catalogue toilet it replaces has a visible cistern, "
                        "inferred, not checked)"),
    "wood_tone": TOKENS["wood_tone"],
    "metal_finish": TOKENS["metal_finish"],
    "ornament": TOKENS["ornament"],
    "edge": TOKENS["edge"],
}


APPLIES = {
    "run": ("door_style", "handles", "base", "tap"), "island": ("door_style", "handles", "base", "tap"),
    "bar": ("door_style",), "upper_closed": ("door_style", "handles"), "upper_glass": ("handles",),
    "upper_open": (), "hood": ("hood", "door_style", "handles"), "fridge": (),
    "vanity_floating": ("door_style", "handles", "tap"), "vanity_washstand": ("door_style", "handles", "tap"),
    "vanity_console": ("tap",), "vanity_builtin": ("door_style", "handles", "tap"), "vanity_pedestal": ("tap",),
    "shower_walkin": (), "shower_framed": (), "shower_bench": (), "bathtub": ("tub_style",), "toilet": ("toilet",),
}
STYLE_PARAMS = ("door_style", "handles", "base", "tap", "hood", "tub_style", "toilet")


SHARED = ("door_style", "handles", "base")


_SHOWER_MOUNTS = (("fit_valve", 0.01), ("fit_rail", 0.001), ("fit_head", 0.002))
CHECK = {
    "run": dict(contact="floor", wall_backed=True),
    "island": dict(contact="floor", wall_backed=False),
    "bar": dict(contact="floor", wall_backed=True),
    "upper_closed": dict(contact="wall", wall_backed=True, mounts=(("upper_body", 0.1),)),
    "upper_glass": dict(contact="wall", wall_backed=True, mounts=(("upper_body", 0.1),)),
    "upper_open": dict(contact="wall", wall_backed=False, mounts=(("brackets*", 0.002),)),
    "hood": dict(contact="wall", wall_backed=False, mounts=(("hood_*", 0.05),)),
    "fridge": dict(contact="floor", wall_backed=True),
    "vanity_floating": dict(contact="wall", wall_backed=True, mounts=(("vanity_body", 0.1),)),
    "vanity_washstand": dict(contact="floor", wall_backed=False),
    "vanity_console": dict(contact="wall", wall_backed=False, mounts=(("vanity_top", 0.03),)),
    "vanity_builtin": dict(contact="floor", wall_backed=True),
    "vanity_pedestal": dict(contact="floor", wall_backed=False, mounts=(("basin0", 0.01),)),
    "shower_walkin": dict(contact="floor", wall_backed=False, mounts=_SHOWER_MOUNTS + (("stabiliser", 0.0002),),
                          allowed=(("stabiliser", "glass*"), ("profile", "glass*"))),
    "shower_framed": dict(contact="floor", wall_backed=False, mounts=_SHOWER_MOUNTS,
                          allowed=(("frame", "glass*"),)),
    "shower_bench": dict(contact="floor", wall_backed=False, mounts=_SHOWER_MOUNTS),
    "bathtub": dict(contact="floor", wall_backed=False, mounts=_SHOWER_MOUNTS + (("rail", 0.0003),),
                    allowed=(("foot*", "tub"), ("tub_base", "tub"))),
    "toilet": dict(contact="floor", wall_backed=True,
                   allowed=(("toilet_tank", "toilet_pan"), ("toilet_seat", "toilet_pan"),
                            ("toilet_pan", "toilet_duct"))),
}


def check_settings(params) -> dict:
    c = dict(CHECK[params.piece])
    if params.piece == "toilet" and params.toilet == "wall_hung":
        c["contact"] = "table"
        c["mounts"] = (("toilet_duct", 0.03),)
    if params.piece == "hood" and params.hood == "chimney":
        c["mounts"] = (("hood_flue", 0.03), ("hood_canopy", 0.002))
    return c


def piece_of(room, plan, slot) -> str | None:
    typ = slot.typ
    form = None
    if plan:
        from . import legacy as _L
        form = _L.plan_piece(room, plan, typ)
    if typ == "wall_cabinet" and room == "kitchen":
        return form or "upper_closed"
    if typ == "vanity":
        return form or "vanity_floating"
    if typ == "shower":
        return form or "shower_walkin"
    return TYPE_PIECE.get(typ)


def _nearest(values, frac):
    vals = [v for v in values if v != "none"]
    return min(vals, key=lambda v: abs(float(v) - frac))


def cutouts(slot) -> tuple[str, str]:
    kit = (slot.kit or {}).get("proc") or {}
    w = float(slot.envelope[0])
    sink = hob = "none"
    for prt in kit.get("parts", []):
        if prt.get("p") != "box":
            continue
        s = prt.get("s") or [0, 0, 0]
        x = float(prt["c"][0])
        if prt.get("m") == "s" and abs(s[0] - 0.6) < 1e-3 and abs(s[1] - 0.42) < 1e-3:
            sink = _nearest(SINKS, (x + w / 2) / w)
        elif prt.get("m") == "gl":
            hob = _nearest(HOBS, (x + w / 2) / w)
    return sink, hob


_ORN = TOKENS["ornament"].values


def constrain(room, plan, slot=None) -> dict:
    if slot is None:
        return {}
    plan = plan or {}
    piece = piece_of(room, plan, slot) or "run"
    out = {"piece": (piece,)}
    thick = False
    if plan:
        from . import legacy as _L
        thick = _L.thick_counter(plan)
    out["counter"] = ("thick",) if thick else ("std",)
    if piece in ("run", "island"):
        s, h = cutouts(slot)
        out["sink"], out["hob"] = (s,), (h,)
    else:
        out["sink"], out["hob"] = ("none",), ("none",)
    orn = (slot.tokens or {}).get("ornament", "simple")
    app = APPLIES[piece]
    for k in STYLE_PARAMS:
        if k not in app:
            out[k] = (PARAMS[k].dflt,)
    if "door_style" in app and orn == "plain":
        out["door_style"] = ("slab",)
    if "tap" in app and piece in ("run", "island") and out["sink"] == ("none",):
        out["tap"] = (PARAMS["tap"].dflt,)
    if piece == "bathtub" and _ORN.index(orn) < _ORN.index("detailed"):
        out["tub_style"] = ("built_in", "freestanding")

    if piece == "shower_framed":
        out["metal_finish"] = ("matte_black",)
    elif piece == "shower_walkin":
        out["metal_finish"] = ("chrome", "brushed_steel")
    return out


def dims(params, envelope):
    return tuple(float(v) for v in envelope)


DISH_COLS = ("#9db0a3", "#c8784e", "#2f4a6a", "#efe8da")
HOB_GLASS = {"rgb": [0.02, 0.02, 0.02], "rough": 0.08}
JAR_GLASS = {"rgb": [0.86, 0.9, 0.9], "rough": 0.05, "trans": 0.6}
VANITY_TOP = "#ece9e2"
PLASTER = "#d8cdbb"
DUCT = "#f1f0ec"


def _kind(P, key):
    try:
        return P.kind[key][2]
    except (AttributeError, KeyError, IndexError, TypeError):
        return None


def materials(params, P, M, slot=None) -> dict:
    pc = params.piece
    metal = mt.metal(M, params.metal_finish)
    wood = mt.wood(P, M, params.wood_tone, tile=0.8)
    gap = mt.gap()
    kc = _kind(P, "kcab")
    front = dict(kc["front"]) if kc else mt.paint(M, "#f2f1ec", 0.35)
    kt = _kind(P, "kcounter")
    top = dict(kt["top"]) if kt else mt.acg(M, "acg:Marble012", 1.2)
    bt = _kind(P, "btile")
    tile = dict(bt["mat"]) if bt else mt.ceramic(M, "#e8e8e6")
    steel = dict(M.metal("steel"))
    cer = mt.ceramic(M)
    dish = mt.pattern("encaustic", list(DISH_COLS), tile=(1.0, 1.0), rough=0.15)
    if pc in ("run", "island"):
        return {"frame": front, "front": dict(front), "top": top, "gap": gap, "handle": metal, "metal": steel,
                "glass": dict(HOB_GLASS), "leg": dict(metal)}
    if pc == "bar":
        return {"frame": front, "front": dict(front), "top": top, "gap": gap, "handle": metal}
    if pc == "upper_closed":
        return {"frame": front, "front": dict(front), "gap": gap, "handle": metal}
    if pc == "upper_glass":
        return {"frame": front, "front": dict(front), "gap": gap, "handle": metal, "glass": mt.glass(M),
                "top": mt.paint(M, "#f3f1ec", 0.5), "stone": mt.ceramic(M, "#f6f5f1"), "pattern": dish}
    if pc == "upper_open":
        return {"top": wood, "metal": metal, "glass": dict(JAR_GLASS), "stone": mt.ceramic(M, "#f6f5f1"),
                "pattern": dish}
    if pc == "hood":
        if params.hood == "chimney":
            return {"metal": steel, "gap": gap}
        if params.hood == "plaster":

            return {"frame": {"acg": "acg:PaintedPlaster017", "tile": [1.0, 1.0], "mul": mt._rgb(PLASTER),
                              "rough": 0.92}, "top": wood, "gap": gap}
        return {"frame": front, "front": dict(front), "gap": gap, "handle": metal, "metal": steel}
    if pc == "fridge":
        return {"metal": steel, "gap": gap}
    vtop = {"rgb": mt._rgb(VANITY_TOP), "rough": 0.2}
    if pc in ("vanity_floating", "vanity_builtin"):
        return {"frame": wood, "front": dict(wood), "top": vtop, "gap": gap, "handle": metal, "stone": cer}
    if pc == "vanity_washstand":
        return {"leg": wood, "front": dict(wood), "top": vtop, "gap": gap, "handle": metal, "stone": cer}
    if pc == "vanity_console":
        return {"top": vtop, "stone": cer, "handle": metal}
    if pc == "vanity_pedestal":
        return {"stone": cer, "handle": metal}
    if pc.startswith("shower"):
        return {"top": tile, "metal": dict(metal), "glass": mt.glass(M), "handle": metal}
    if pc == "bathtub":
        from ...build import hexmix
        try:
            cur = M.fabric(hexmix(P.textile(1), "#ffffff", 0.3), "cotton")
        except Exception:
            cur = mt.fabric(M, "#e9e6df", "cotton")
        return {"top": tile, "stone": cer, "metal": dict(metal), "fabric": cur, "handle": metal,
                "leg": dict(metal)}
    if pc == "toilet":
        return {"stone": cer, "handle": metal, "frame": mt.paint(M, DUCT, 0.4)}
    raise ValueError(f"piece {pc!r}")


def _frac(v, w):
    return None if v == "none" else float(v) * w - w / 2


def mesh(params, dims, seed):
    w, d, h = (float(x) for x in dims)
    pc = params.piece
    mb = MeshBuilder()
    if pc in ("run", "island"):
        sx, hx = _frac(params.sink, w), _frac(params.hob, w)
        lim = w / 2 - 0.34
        if sx is not None:
            sx = max(-lim, min(lim, sx))
        if hx is not None:
            hx = max(-w / 2 + 0.32, min(w / 2 - 0.32, hx))
        (kitchen.run if pc == "run" else kitchen.island)(mb, params, w, d, h, sx, hx)
    elif pc == "bar":
        kitchen.bar(mb, params, w, d, h)
    elif pc.startswith("upper_"):
        kitchen.upper(mb, params, w, d, h, pc[6:])
    elif pc == "hood":
        kitchen.hood(mb, params, w, d, h)
    elif pc == "fridge":
        kitchen.fridge(mb, params, w, d, h)
    elif pc.startswith("vanity_"):
        bath.vanity(mb, params, w, d, h, pc[7:])
    elif pc.startswith("shower_"):
        bath.shower(mb, params, w, d, h, pc[7:])
    elif pc == "bathtub":
        bath.bathtub(mb, params, w, d, h, params.tub_style)
    elif pc == "toilet":
        bath.toilet(mb, params, w, d, h, params.toilet)
    else:
        raise ValueError(f"piece {pc!r}")
    return mb.build()
