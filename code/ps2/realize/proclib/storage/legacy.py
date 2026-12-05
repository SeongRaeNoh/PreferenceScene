from __future__ import annotations

from ..core import materials as mt
from . import spec as _S


STYLE_DEFAULT = {
    "Scandinavian": dict(fronts="flat", handles="none", support="legs", layout="doors", finish="contrast"),
    "Industrial": dict(fronts="flat", handles="bar", support="legs", layout="open", finish="wood"),
    "Mid-Century Modern": dict(fronts="flat", handles="knob", support="splayed", layout="doors", finish="wood"),
    "Traditional": dict(fronts="shaker", handles="knob", support="plinth", layout="doors", finish="wood"),
    "Rattan & Cane": dict(fronts="cane", handles="none", support="legs", layout="doors", finish="wood"),
    "Contemporary": dict(fronts="flat", handles="none", support="plinth", layout="doors", finish="painted"),
}

BASE_DEFAULT = {
    "nightstand": dict(layout="mixed", support="legs", handles="bar"),
    "wardrobe": dict(layout="doors", support="plinth", handles="bar"),
    "dresser": dict(layout="drawers", support="plinth", handles="bar"),
    "cupboard": dict(layout="doors", support="plinth", handles="knob"),
    "toy_chest": dict(piece="chest", layout="doors", support="plinth", handles="bar"),
    "tall_cabinet": dict(layout="doors", support="plinth", handles="bar"),
    "wall_cabinet": dict(piece="wall", layout="doors", support="plinth", handles="bar"),
}
STYLED_ROOMS = ("living_room", "library", "waiting_room")
CLOSED_BASES = ("cupboard", "tall_cabinet", "wall_cabinet")


def _piece_of(slot):
    if slot is None:
        return None
    if slot.typ == "chest" or slot.base == "toy_chest":
        return "chest"
    kit = slot.kit or {}
    if slot.base == "wall_cabinet" or kit.get("placement") == "wall":
        return "wall"
    return "case"


def default_for(slot) -> dict:
    out = {}
    if slot.room in STYLED_ROOMS:
        out.update(STYLE_DEFAULT.get(slot.plan.get("furniture_style"), {}))
    out.update(BASE_DEFAULT.get(slot.base, {}))
    if slot.room == "children_room" and slot.typ == "nightstand":
        out.update(layout="drawers", handles="knob", support="plinth")
    out["piece"] = _piece_of(slot)
    return out


def _orn_index(o):
    return _S.ORN.index(o) if o in _S.ORN else None


def constrain(room, plan, slot=None) -> dict:
    out = {}
    piece = _piece_of(slot)
    orn = (slot.tokens or {}).get("ornament") if slot is not None else None
    oi = _orn_index(orn)
    fronts = list(_S.PARAMS["fronts"].values)
    if orn == "plain":
        fronts.remove("shaker")
    style = plan.get("furniture_style") if room in STYLED_ROOMS else None
    fin = plan.get("furniture_finish") if room == "children_room" else None
    if style == "Rattan & Cane" or fin == "Rattan & Cane":
        fronts = [v for v in fronts if v in ("cane", "flat")]
    if fin == "Bright Primary Colours":
        fronts = ["flat"]
    if piece == "chest":
        fronts = [v for v in fronts if v != "glass"] or ["flat"]
    out["fronts"] = tuple(fronts)
    sup = list(_S.PARAMS["support"].values)
    if oi is not None and oi < 2:
        sup.remove("bracket_feet")
    out["support"] = tuple(sup)
    if fin in ("White Painted", "Bright Primary Colours"):
        out["finish"] = ("painted",)
    elif fin in ("Natural Light Wood", "Rattan & Cane"):
        out["finish"] = ("wood",)
    if slot is not None:
        out["piece"] = (piece,)
        if piece in ("wall", "chest"):
            out["layout"] = ("doors",)
            if piece == "wall":
                out["support"] = ("plinth",)
        elif slot.base == "dresser":
            out["layout"] = ("drawers",)
        elif slot.typ == "wardrobe":
            out["layout"] = ("doors",)
        elif slot.base in CLOSED_BASES:
            out["layout"] = ("doors", "drawers", "mixed")
    return out


GLOSS_WHITE = "#f4f4f2"
CHILD_WHITE = "#f4f3ef"
PRIMARY = ("#d32f2f", "#f2c12e", "#2a5db0")
CHILD_WEAVE = {
    "frame": {"pat": {"kind": "weave", "cols": [[0.84, 0.69, 0.45], [0.71, 0.55, 0.33], [0.2, 0.13, 0.06]],
                      "tile": [0.3, 0.3], "n": 5, "strands": 2, "seed": 3}, "rough": 0.65},
    "panel": {"pat": {"kind": "weave", "cols": [[0.88, 0.74, 0.5], [0.76, 0.6, 0.38], [0.15, 0.09, 0.04]],
                      "tile": [0.24, 0.24], "n": 4, "strands": 3, "seed": 5}, "rough": 0.7},
}


def _kit(P):
    return (getattr(P, "kit", None) or {}).get("kit", "")


def paint(P, M) -> dict:
    kit = _kit(P)
    paint_hex = GLOSS_WHITE if kit == "contemporary" else _S.PAINT
    return mt.gloss(M, paint_hex) if kit == "contemporary" else mt.paint(M, paint_hex, 0.45)


def finish(P, M, slot, metal, body, top, front, leg, cane):
    room = getattr(P, "room", None) or (slot.room if slot is not None else "")
    plan = getattr(P, "v", None) or (slot.plan if slot is not None else {})
    if _kit(P) in ("industrial", "contemporary"):
        leg = metal
    if room == "children_room":
        fin = plan.get("furniture_finish")
        if fin == "White Painted":
            body = top = front = leg = mt.paint(M, CHILD_WHITE, 0.35)
        elif fin == "Bright Primary Colours":
            body, front, top = (mt.paint(M, PRIMARY[2], 0.32), mt.paint(M, PRIMARY[1], 0.32),
                                mt.paint(M, PRIMARY[0], 0.32))
            leg = body
        elif fin == "Rattan & Cane":
            body = top = leg = front = dict(CHILD_WEAVE["frame"])
            cane = dict(CHILD_WEAVE["panel"])
    return body, top, front, leg, cane
