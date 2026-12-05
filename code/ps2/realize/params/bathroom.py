from __future__ import annotations

from .. import bathroom3 as B3, param_layout as PL

ROOM = "bathroom"
ROOM_TEXT = ("The bathroom has a door in the front wall and one small high window in the back wall, which faces the "
             "door; the left wall is on your left as you enter.")
VAN_Q = {
    "v_kind": ("What kind of washbasin unit is it?", {
        "floating": "a vanity cabinet hung on the wall, floating above the floor, with drawers or doors",
        "washstand": "a washstand: an open stand or table on legs with a basin bowl on top",
        "console": "a slim slab or shelf fixed to the wall with a basin bowl on it, open below",
        "builtin": "a built-in vanity cabinet standing on the floor, with doors",
        "pedestal": "a pedestal sink: one basin on a single column"}),
    "v_w": ("How wide is the washbasin unit?", {
        "narrow": "small, about 0.6 m", "standard": "the usual width for this kind of unit",
        "wide": "wide, about 1.5 m"}),
    "v_basins": ("How many basins does it have?", {
        "1": "one basin", "2": "two basins side by side"}),
    "v_wall": ("Against which wall does the washbasin stand?", {
        "left": "the left wall", "back": "the back wall, the wall with the window"}),
    "v_slot": ("Where along that wall does the washbasin stand?", {
        "centre": "in the middle of the free stretch of wall", "shower": "right next to the shower or bath",
        "far": "at the far end of the wall, away from the shower or bath"}),
    "v_finish": ("What style and finish does the washbasin unit (cabinet, stand or slab) have?", PL.KIT_TEXT),
    "v_basin": ("How does the basin sit?", {
        "inset": "set into the counter (inset or under-mount)",
        "vessel": "a bowl sitting on top of the counter (vessel basin)"}),
    "v_bcol": ("What is the basin made of?", {
        "white": "white porcelain or ceramic", "black": "black or dark stone or composite",
        "copper": "copper or another metal", "glass": "glass",
        "hex": "ceramic in the colour of the description"}),
    "v_metal": ("What are the taps and handles like?", {
        "chrome": "chrome, nickel or silver", "brass": "brass or gold", "black": "matte black"}),
}
SH_Q = {
    "s_kind": ("What is it?", {
        "walkin": "a walk-in shower behind one fixed frameless glass panel",
        "framed": "a shower enclosure of glass panels held in a metal frame",
        "tub": "a built-in bathtub along the wall, with a shower curtain on a rod",
        "bench": "an open shower area with no glass and no curtain, with a tiled bench",
        "freestanding": "a freestanding bathtub on feet or on a base, with no curtain",
        "curtain": "a shower tray behind a shower curtain on a rod"}),
    "s_size": ("How large is it?", {
        "compact": "compact: a 0.9 m shower or a short 1.3 m tub",
        "standard": "standard: a 1.0 m shower or a 1.45 m tub",
        "large": "large: a 1.4 m shower or a long 1.7 m tub"}),
    "s_place": ("Where in the room is it?", {
        "back": "in the back-left corner, along the back wall",
        "left": "in the back-left corner, along the left wall",
        "window": "under the window, in the back-right corner"}),
    "s_metal": ("What finish do its metal parts (frame, taps, rod or feet) have?", {
        "chrome": "chrome or polished nickel", "black": "matte black", "brass": "brass or gold"}),
    "s_glass": ("What is its glass like?", {
        "clear": "clear glass, or there is no glass", "frosted": "frosted or textured glass"}),
    "s_fabric": ("What is its shower curtain like?", {
        "white": "a white or cream fabric curtain, or there is no curtain",
        "hex": "a fabric curtain in the colour of the description",
        "clear": "a clear or translucent plastic curtain"}),
    "s_col": ("What colour is the bathtub?", {
        "white": "white enamel or acrylic, or there is no bathtub", "copper": "copper or another metal",
        "hex": "the colour of the description"}),
    "s_feet": ("How does a freestanding bathtub stand?", {
        "claw": "on four claw feet", "plinth": "on a solid base with no visible feet"}),
}
ST_Q = {
    "t_kind": ("What kind of storage is it?", {
        "tall": "a tall closed cabinet, about 1.9 m, with doors",
        "shelves": "a tall open shelf unit stacked with folded towels",
        "niches": "open niches recessed into the wall",
        "over": "a closed wall cabinet hung above the toilet",
        "none": "no storage furniture",
        "chest": "a low chest or cabinet with drawers",
        "baskets": "baskets or bins standing on the floor",
        "wall_shelves": "open shelves or planks fixed to the wall"}),
    "t_width": ("How wide is it?", {
        "narrow": "narrow", "standard": "the usual width for this kind of piece", "wide": "wide"}),
    "t_place": ("Where is it?", {
        "toilet": "beside or above the toilet", "vanity": "beside the washbasin",
        "free": "on a free stretch of wall, wherever there is room"}),
    "t_finish": ("What style and finish does it have?", PL.KIT_TEXT),
    "t_handle": ("What are its handles like?", {
        "black": "black metal handles", "brass": "brass or gold handles",
        "chrome": "chrome, nickel or silver handles",
        "none": "no visible handles (push-to-open, cut-out grips or open shelves)"}),
}


def _finish(rank_keys):
    def finish(ch, probs, hx):
        ov = dict(ch)
        ov["rank"] = {k: probs[k] for k in rank_keys}
        return ov
    return finish


SPECS = {
    "vanity_layout": PL.ParamSpec(VAN_Q, _finish(B3.VAN_RANK), frozenset({("v_finish", "painted"), ("v_bcol", "hex")}),
                                  ROOM_TEXT, "vanity"),
    "shower_configuration": PL.ParamSpec(SH_Q, _finish(B3.SH_RANK), frozenset({("s_fabric", "hex"), ("s_col", "hex")}),
                                         ROOM_TEXT, "shower"),
    "storage_solution": PL.ParamSpec(ST_Q, _finish(B3.ST_RANK), frozenset({("t_finish", "painted")}), ROOM_TEXT,
                                     "storage"),
    "decor_theme": PL.DECOR_SPEC,
}

VALUES = {"vanity_layout": (B3.VAN_VALUES, ()), "shower_configuration": (B3.SH_VALUES, ()),
          "storage_solution": (B3.ST_VALUES, ()), "decor_theme": (PL.DECOR_VALUES, PL.DECOR_EXTRA)}
