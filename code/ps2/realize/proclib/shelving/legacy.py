from __future__ import annotations

from ..core import materials as mt
from . import spec as _S

STYLED_ROOMS = ("living_room", "library", "waiting_room")
WALL_BASES = ("wall_shelves", "low_wall_shelf")


def _piece_of(slot):
    if slot is None:
        return None
    if slot.typ == "ladder":
        return "ladder"
    if slot.base == "builtin_shelf":
        return "builtin"
    if slot.base == "book_stack":
        return "stack"
    if slot.base in WALL_BASES or (slot.kit or {}).get("placement") == "wall":
        return "wall"
    if slot.base in ("cubbies", "cubby_tower"):
        return "cubby"
    return "bookcase"


def _contents_of(slot):
    if slot is None:
        return None
    if slot.room == "bathroom":
        return "towels"
    if slot.room == "children_room" and slot.base in WALL_BASES + ("cubbies", "cubby_tower"):
        return "baskets"
    return "books"


STORAGE_SOLUTION_BASES = {("bedroom", "shelves"), ("children_room", "wall_shelves"), ("children_room", "low_wall_shelf"),
                          ("children_room", "cubbies"), ("children_room", "cubby_tower"), ("bathroom", "shelves")}


def _storage_piece(slot):
    return (slot.room, slot.base) in STORAGE_SOLUTION_BASES


def _kit_lit(slot):
    mats = ((slot.kit or {}).get("proc") or {}).get("mats") or {}
    return any(float((m or {}).get("emit") or 0) > 0 for m in mats.values())


def default_for(slot) -> dict:
    out = {"piece": _piece_of(slot), "contents": _contents_of(slot)}
    style = slot.plan.get("furniture_style") if slot.room in STYLED_ROOMS else None
    if style == "Industrial" or slot.base == "pottery_shelf":
        out["sides"] = "posts"
    if style == "Traditional":
        out["trim"] = "moulding"
    elif style == "Art Deco":
        out["trim"] = "metal_edge"
    if slot.base == "pottery_shelf":
        out["fill"] = "styled"
    if slot.room == "children_room":
        out["book_palette"] = "colourful"
    if slot.base in ("cubbies", "cubby_tower"):
        out["fill"] = "styled"
    if slot.room == "living_room" and slot.base == "storage" and slot.plan.get("decor_theme") != "Collector Shelves":
        out["fill"] = "sparse"
    return out


def constrain(room, plan, slot=None) -> dict:
    out = {}
    orn = (slot.tokens or {}).get("ornament") if slot is not None else None
    oi = _S.ORN.index(orn) if orn in _S.ORN else None
    frame = list(_S.PARAMS["frame"].values)
    trim = list(_S.PARAMS["trim"].values)
    if oi is not None and oi < 2:
        frame.remove("arched")
    if orn == "plain":
        trim.remove("moulding")
    theme = plan.get("decor_theme")
    if slot is not None and _storage_piece(slot):
        theme = None
    if theme in ("Books Only",):
        out["fill"] = ("full",)
    elif theme == "Collector Shelves":
        out["fill"] = ("styled",)
    elif theme == "Bare Surfaces":
        out["fill"] = ("sparse",)
    lit = (room == "library" and plan.get("lighting_scheme") == "Lit Bookshelves")
    if slot is not None:
        piece = _piece_of(slot)
        out["piece"] = (piece,)
        out["contents"] = (_contents_of(slot),)
        lit = lit and piece in ("bookcase", "builtin", "wall", "stack") and _kit_lit(slot)
        if slot.base == "pottery_shelf":
            out["fill"] = ("styled",)
        if piece == "wall":
            frame = [v for v in frame if v in ("open", "backed")]
            trim = [v for v in trim if v in ("plain", "metal_edge")]
            out["sides"] = ("panels",)
        elif piece == "stack":
            frame = [v for v in frame if v in ("backed", "arched")]
        elif piece == "cubby":
            frame = [v for v in frame if v in ("open", "backed")]
            trim = ["plain"]
            out["sides"] = ("panels",)
        elif piece == "ladder":
            frame, trim = ["open"], ["plain"]
            out.update(sides=("panels",), fill=("sparse",), book_palette=("muted",))
    out["lights"] = ("strip",) if lit else ("none",)
    if lit:
        frame = [v for v in frame if v != "cabinet_base"]
    out["frame"] = tuple(frame)
    out["trim"] = tuple(trim)
    return out


PRIMARY = ("#d32f2f", "#f2c12e", "#2a5db0")
CHILD_WEAVE = {"pat": {"kind": "weave", "cols": [[0.84, 0.69, 0.45], [0.71, 0.55, 0.33], [0.2, 0.13, 0.06]],
                       "tile": [0.3, 0.3], "n": 5, "strands": 2, "seed": 3}, "rough": 0.65}


def frame_top(params, P, M, slot, wood):
    room = getattr(P, "room", None) or (slot.room if slot is not None else "")
    plan = getattr(P, "v", None) or (slot.plan if slot is not None else {})
    kit = (getattr(P, "kit", None) or {}).get("kit", "")
    frame = mt.gloss(M, "#f4f4f2") if kit == "contemporary" else wood
    top = wood if params.sides == "posts" else frame
    if room == "children_room":
        fin = plan.get("furniture_finish")
        if fin == "White Painted":
            frame = top = mt.paint(M, "#f4f3ef", 0.35)
        elif fin == "Bright Primary Colours":
            frame, top = mt.paint(M, PRIMARY[0], 0.32), mt.paint(M, PRIMARY[2], 0.32)
        elif fin == "Rattan & Cane":
            frame = top = dict(CHILD_WEAVE)
    return frame, top
