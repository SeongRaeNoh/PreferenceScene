from __future__ import annotations

from .. import bedroom3 as B3, param_layout as PL

ROOM = "bedroom"
ROOM_TEXT = ("The room has a door in the front wall and one window in the left wall; the back wall faces the door "
             "and the right wall is opposite the window.")
LAYOUT_Q = {
    "head": ("Against which wall does the headboard of the bed stand?", {
        "back": "the back wall, the wall that faces the door",
        "window": "the left wall, the wall with the window (the bed stands sideways to the door)",
        "right": "the right wall, opposite the window (the bed faces the window)"}),
    "slot": ("Where along that wall does the bed stand?", {
        "centre": "centred on the wall, with free floor on both sides of the bed",
        "offset": "off-centre, shifted toward one end of the wall, with room for a small table between the bed and "
                  "the corner",
        "corner": "pushed into a corner, with one long side of the bed against the neighbouring wall",
        "diagonal": "angled at 45 degrees across a corner",
        "floating": "free-standing in the room, the headboard pulled away from the wall with a walkway behind it"}),
    "corner": ("Which corner of the room is the bed nearest to or shifted toward?", {
        "back_left": "the back corner on the window side",
        "back_right": "the back corner away from the window",
        "front_left": "the front corner on the window side, by the door wall",
        "front_right": "the front corner beside the door"}),
    "bed_w": ("How wide is the bed?", {
        "0.95": "a single bed for one person, about 0.9 m wide", "1.4": "a double bed, about 1.4 m wide",
        "1.6": "a queen-size bed, about 1.6 m wide", "1.8": "a king-size bed, about 1.8 m wide"}),
    "bedside": ("Which bedside tables stand by the bed?", {
        "pair": "a matching pair, one on each side of the bed", "one": "a single bedside table on one side",
        "none": "no bedside tables"}),
    "lamps": ("Do table lamps stand on the bedside tables?", {
        "yes": "yes, a lamp on each bedside table", "no": "no table lamps"}),
    "platform": ("Does the bed stand on a raised platform?", {
        "no": "no, the bed stands directly on the floor",
        "yes": "yes, the bed and its bedside tables stand on a low wooden platform that steps up from the floor"}),
    "store": ("Against which wall does the room's main storage piece (wardrobe, chest of drawers or shelves) stand?",
              {"window": "the left wall, beside the window", "back": "the back wall, which faces the door"}),
    "ns_kit": ("What style and finish do the bedside tables have?", PL.KIT_TEXT),
}
STORE_Q = {
    "focus": ("Is this description about the whole storage piece or only about its handles?", {
        "piece": "the whole storage piece", "handles": "only its handles or hardware"}),
    "kind": ("What kind of storage piece is it?", {
        "builtin": "a built-in wardrobe: a full-height wall of closed doors",
        "armoire": "a freestanding wardrobe or armoire with doors, about 2 m tall",
        "dresser": "a waist-high chest of drawers (dresser)",
        "tallboy": "a tall, narrow chest of drawers (tallboy), about chest height",
        "sideboard": "a low, long cabinet or credenza with doors",
        "open_shelves": "an open bookcase or shelving unit full of books and boxes",
        "rail": "an open clothes rail with hanging clothes",
        "underbed": "drawers built into the bed base; no other storage furniture"}),
    "width": ("How wide is the storage piece?", {
        "narrow": "narrow, about 0.8 m", "standard": "the usual width for this kind of piece",
        "wide": "wide, about 1.9 m", "fill": "it fills the whole free length of its wall"}),
    "kit": ("What style and finish does the storage piece have?", PL.KIT_TEXT),
    "handle": ("What are its handles like?", {
        "black": "black metal handles", "brass": "brass or gold handles",
        "chrome": "chrome, nickel or silver handles",
        "none": "no visible handles (push-to-open, cut-out grips or open shelves)"}),
}
BED_Q = {
    "hb": ("What does the headboard of the bed look like?", {
        "panel": "a tall flat wooden panel with a top rail", "low": "a low plain wooden panel",
        "slats": "a low headboard of vertical wooden slats (mid-century)",
        "arch": "a rounded arch of woven rattan or cane",
        "padded": "a thick padded fabric headboard with vertical channels",
        "rails": "slim metal rails and spindles"}),
    "wood": ("What wood or colour is the bed frame?", {
        "oak": "medium oak", "pale": "pale birch or ash", "walnut": "warm walnut", "mahogany": "dark mahogany",
        "rough": "dark rough planks", "painted": "painted in the colour of the description"}),
    "metal": ("What finish do the metal parts of the bed have?", {
        "black": "black metal", "brass": "brass or gold", "chrome": "polished chrome", "steel": "brushed steel"}),
    "legs": ("How does the bed stand?", {
        "base": "low on a solid base with no visible legs", "block": "on short block legs",
        "tapered": "raised on tall tapered legs"}),
}


def _layout(ch, probs, hx):
    ov = {k: ch[k] for k in B3.LAYOUT_KEYS}
    ov["rank"] = {k: probs[k] for k in B3.GEO_KEYS}
    return ov


def _store(ch, probs, hx):
    ov = dict(ch)
    if ch["focus"] == "handles" and ch["kit"] == "painted":
        ov["kit"] = "fixed"
    return ov


def _bed(ch, probs, hx):
    ov = dict(ch, frame=B3.HB_FRAME[ch["hb"]])
    if hx:
        ov["fab"] = hx
    return ov


SPECS = {
    "furniture_layout": PL.ParamSpec(LAYOUT_Q, _layout, frozenset({("ns_kit", "painted")}), ROOM_TEXT, "layout"),
    "storage_solution": PL.ParamSpec(STORE_Q, _store, frozenset({("kit", "painted")}), "", "store"),
    "bed_frame_material": PL.ParamSpec(BED_Q, _bed, frozenset({("wood", "painted")}), "", "bed"),
    "decor_theme": PL.DECOR_SPEC,
}

VALUES = {"furniture_layout": (B3.LAYOUT_VALUES, ()), "storage_solution": (B3.STORE_VALUES, ("focus",)),
          "bed_frame_material": (B3.BED_VALUES, ()), "decor_theme": (PL.DECOR_VALUES, PL.DECOR_EXTRA)}
