from __future__ import annotations

from .. import office3 as O3, param_layout as PL

ROOM = "office"
ROOM_TEXT = ("The room has a door in the front wall and two windows in the back wall, which faces the door; the left "
             "wall and the right wall have no window.")


def _fin_q(what):
    return (f"What style and finish does the {what} have?", {
        "style": "the same finish as the room's other furniture (the description names no other finish)",
        "scandi": "pale blond wood with simple Scandinavian shapes",
        "industrial": PL.KIT_TEXT["industrial"], "midcentury": PL.KIT_TEXT["midcentury"],
        "traditional": PL.KIT_TEXT["traditional"],
        "contemporary": "white gloss and glass with chrome details (contemporary)",
        "artdeco": "black lacquer with brass bands (Art Deco)", "painted": PL.KIT_TEXT["painted"]})


DESK_Q = {
    "desk": ("What kind of desk is it?", {
        "exec": "a large executive desk: a heavy top on two drawer pedestals with a closed front panel",
        "l": "an L-shaped corner desk: a main top with a shorter return at a right angle",
        "twin": "two desks pushed together face to face, for two people",
        "stand": "a tall standing-height desk with a high stool",
        "writing": "a simple writing table on legs with an office chair"}),
    "desk_at": ("Where does the desk stand, and which way does the person at it face?", {
        "centre": "free-standing in the right half of the room, the person facing the door with the windows behind",
        "window": "against the back wall below a window, the person facing the window",
        "side": "turned sideways near the right wall, the person facing across the room toward the left wall"}),
    "desk_fin": _fin_q("desk"),
}
STORE_Q = {
    "store": ("What kind of storage furniture is it?", {
        "filing": "tall filing cabinets with deep drawers",
        "shelves": "floor-to-ceiling open bookshelves filled with books and binders",
        "cubes": "a low grid of square open cubbies holding boxes and binders",
        "credenza": "a long low cabinet (credenza or sideboard) with closed doors",
        "cabinets": "full-height closed cupboards: a wall of tall doors"}),
    "store_wall": ("Against which wall does the storage stand?", {
        "left": "the left wall, which has no window", "back": "the back wall, beside the windows"}),
    "store_w": ("How large is the storage?", {
        "narrow": "small: one short unit, about 1 m long", "standard": "the usual size, about 2 m long",
        "wide": "large: a long run of about 2.5 m or more"}),
    "store_at": ("If it stands on the left wall, where along that wall?", {
        "middle": "in the middle of the wall", "front": "toward the front, near the door wall",
        "back": "toward the back, near the window wall"}),
    "store_fin": _fin_q("storage"),
}
SEAT_Q = {
    "seat": ("What seating stands in the room apart from the desk chair?", {
        "meeting": "a round meeting table with four chairs", "sofa": "a two-seat sofa with a coffee table",
        "armchair": "one reading armchair with a footstool and a side table", "none": "no other seating",
        "pair": "two armchairs side by side with a small table between them"}),
    "seat_at": ("Where in the left half of the room does that seating stand?", {
        "corner": "in the back-left corner, below the left window", "centre": "in the middle of the left half",
        "front": "in the front part, nearer the door wall"}),
    "seat_fin": _fin_q("seating (frames and tables)"),
}
STYLE_Q = {
    "form": ("Which furniture style is it?", {
        "scandi": "Scandinavian: simple light shapes on round tapered legs",
        "industrial": "industrial: black steel frames with rough wood",
        "midcentury": "mid-century modern: warm wood on angled tapered legs",
        "traditional": "traditional: classic carved and moulded wooden furniture",
        "contemporary": "contemporary: white gloss, glass and chrome",
        "artdeco": "Art Deco: lacquer with brass bands and rounded ends"}),
    "tone": ("What wood or colour do the furniture bodies have?", {
        "kit": "the usual finish of that style", "pale": "pale blond wood", "oak": "medium oak",
        "walnut": "warm walnut", "mahogany": "dark reddish mahogany", "ebony": "black or near-black wood",
        "white": "white", "painted": "painted or lacquered in the colour of the description"}),
    "hardware": ("What are the metal parts and handles like?", {
        "kit": "the usual metal of that style", "black": "black metal", "brass": "brass or gold",
        "chrome": "polished chrome or silver", "steel": "brushed steel"}),
}


def _layout(keys, geo):
    def finish(ch, probs, hx):
        ov = {k: ch[k] for k in keys}
        ov["rank"] = {k: probs[k] for k in geo}
        return ov
    return finish


def _style(ch, probs, hx):
    return O3.style_override(ch["form"], ch["tone"], ch["hardware"], hx)


SPECS = {
    "desk_type": PL.ParamSpec(DESK_Q, _layout(tuple(O3.DESK_VALUES), O3.DESK_GEO),
                              frozenset({("desk_fin", "painted")}), ROOM_TEXT, "desk"),
    "storage_solution": PL.ParamSpec(STORE_Q, _layout(tuple(O3.STORE_VALUES), O3.STORE_GEO),
                                     frozenset({("store_fin", "painted")}), ROOM_TEXT, "store"),
    "seating_area": PL.ParamSpec(SEAT_Q, _layout(tuple(O3.SEAT_VALUES), O3.SEAT_GEO),
                                 frozenset({("seat_fin", "painted")}), ROOM_TEXT, "seat"),
    "furniture_style": PL.ParamSpec(STYLE_Q, _style, frozenset({("tone", "painted")}), "", "style"),
}

VALUES = {"desk_type": (O3.DESK_VALUES, ()), "storage_solution": (O3.STORE_VALUES, ()),
          "seating_area": (O3.SEAT_VALUES, ()), "furniture_style": (O3.STYLE_VALUES, ())}
