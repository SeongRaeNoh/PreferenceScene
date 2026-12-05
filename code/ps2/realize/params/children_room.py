from __future__ import annotations

from .. import children_room3 as C3, param_layout as PL

ROOM = "children_room"
ROOM_TEXT = ("The room has a door in the front wall and one window in the back wall, the wall that faces the door; "
             "the left wall is the long wall on the left as you enter, and the right wall is opposite it.")
NOT_NAMED = "the description names no colour or material for it"
BED_Q = {
    "form": ("What kind of bed is it?", {
        "single": "a single bed with a headboard and a footboard",
        "bunk": "a bunk bed: two beds stacked, with a ladder",
        "house": "a house-frame bed: an open wooden frame shaped like a little house with a roof",
        "canopy": "a canopy bed: a tall frame hung with fabric",
        "floor": "a low floor bed or low platform bed close to the floor, without head- or footboard",
        "posts": "a four-poster bed: tall corner posts joined at the top, no fabric"}),
    "bed_w": ("How wide is the bed?", {
        "0.95": "a single bed for one child, about 0.9 m wide", "1.2": "a wider bed, about 1.2 m wide"}),
    "bed_place": ("Where in the room does the bed stand?", {
        "corner_back": "in the back-left corner, its long side along the back wall and its head against the left wall",
        "corner_left": "in the back-left corner, its long side along the left wall and its head against the back wall",
        "under_window": "along the back wall under the window, its head in the back-right corner",
        "centre_left": "with its head against the middle of the left wall and free floor on both sides"}),
    "bed_head": ("How high is the headboard?", {
        "standard": "the usual headboard for this kind of bed", "none": "no headboard",
        "low": "a low headboard that barely rises above the mattress",
        "tall": "a tall headboard, about shoulder height of a sitting child"}),
    "bed_col": ("What colour or material is the bed frame?", {
        "room": NOT_NAMED, "white": "white paint", "pale": "pale natural wood (pine, birch, light oak)",
        "dark": "dark wood (dark oak, walnut, mahogany)", "painted": "painted in the colour of the description",
        "metal": "metal tubes or bars"}),
}
STORE_Q = {
    "sto": ("What kind of storage furniture is it?", {
        "shelves": "open shelves fixed to the wall (floating shelves) holding baskets and boxes",
        "closed": "a low cupboard with closed doors",
        "cubby": "a cubby grid: an open unit of square compartments with fabric bins",
        "chest": "a toy chest with a lift-up lid",
        "baskets": "an open shelf unit holding woven baskets",
        "bookcase": "a bookcase full of books",
        "wardrobe": "a tall wardrobe or closet with closed doors",
        "drawers": "a chest of drawers or a drawer unit",
        "rail": "an open clothes rail with clothes hanging on it"}),
    "sto_place": ("Where does the storage piece stand?", {
        "window": "under the window on the back wall (only low pieces fit there)",
        "back": "against the back wall, beside the window", "left": "against the left wall",
        "bed_foot": "at the foot of the bed"}),
    "sto_w": ("How wide is the storage piece?", {
        "narrow": "narrow, about 0.7 m", "standard": "the usual width for this kind of piece",
        "wide": "wide, about 1.7 m"}),
    "sto_two": ("Is there a second storage unit of the same kind?", {
        "no": "no, one storage piece",
        "yes": "yes, a second unit as well (a tall narrow tower in the corner, or shelves high on the wall)"}),
    "sto_col": ("What colour or material is the storage furniture?", {
        "room": NOT_NAMED, "white": "white", "pale": "pale natural wood", "dark": "dark wood",
        "painted": "painted in the colour of the description",
        "multi": "several bright colours (for example red, yellow and blue fronts)"}),
}
ACT_Q = {
    "act": ("What is the activity corner mainly for?", {
        "art": "arts and crafts: an easel and a small table with chairs", "reading": "reading: a bookcase and a soft seat",
        "music": "music: an upright piano with a stool", "study": "study or homework: a desk with a chair"}),
    "act_place": ("Against which wall is the activity corner?", {
        "left": "the left wall", "back": "the back wall, beside the window"}),
    "act_seat": ("What is the main seat of the activity corner?", {
        "standard": "the usual chairs or stool for this activity", "bean_bag": "a bean bag",
        "pouf": "a large round floor pouf or floor cushion", "egg_chair": "a hanging egg chair"}),
    "act_size": ("How large is the activity corner?", {
        "compact": "compact: only the main piece and one seat", "standard": "a usual corner",
        "large": "large: extra seats and a play rug, taking up a good part of the room"}),
    "act_desk": ("If the corner has a desk, what is the desk like?", {
        "standard": "a desk with a drawer pedestal", "slim": "a slim desk on thin legs",
        "heavy": "a heavy, chunky desk with two drawer pedestals",
        "floating": "a shelf fixed to the wall used as a desk"}),
    "act_col": ("What colour or material is the activity furniture?", {
        "room": NOT_NAMED, "white": "white", "pale": "pale natural wood", "dark": "dark wood",
        "painted": "painted in the colour of the description"}),
}
FIN_Q = {
    "kind": ("Which finish do the bed, the storage and the activity furniture have?", {
        "wood": "natural light wood", "white": "white paint",
        "primary": "bright primary colours (red, yellow and blue pieces)", "rattan": "woven rattan and cane",
        "dark": "dark wood (dark oak, walnut, mahogany, ebony)",
        "painted": "painted in the colour of the description"}),
}


def _rank(keys):
    def finish(ch, probs, hx):
        ov = dict(ch)
        ov["rank"] = {k: probs[k] for k in keys}
        return ov
    return finish


SPECS = {
    "bed_type": PL.ParamSpec(BED_Q, _rank(C3.BED_GEO), frozenset({("bed_col", "painted")}), ROOM_TEXT, "bed"),
    "storage_solution": PL.ParamSpec(STORE_Q, _rank(C3.STO_GEO), frozenset({("sto_col", "painted")}), ROOM_TEXT,
                                     "store"),
    "activity_zone": PL.ParamSpec(ACT_Q, _rank(C3.ACT_GEO), frozenset({("act_col", "painted")}), ROOM_TEXT, "act"),
    "furniture_finish": PL.ParamSpec(FIN_Q, None, frozenset({("kind", "painted")}), "", "finish"),
}

VALUES = {"bed_type": (C3.BED_VALUES, ()), "storage_solution": (C3.STORE_VALUES, ()),
          "activity_zone": (C3.ACT_VALUES, ()), "furniture_finish": (C3.FIN_VALUES, ())}
