from __future__ import annotations

from .. import library3 as L3, param_layout as PL

ROOM = "library"
ROOM_TEXT = ("The room is 6.4 m wide and 5.2 m deep. The door is at the right end of the front wall; the back wall "
             "faces the door and has two windows; the left wall has no windows.")
SHELF_Q = {
    "sh_where": ("Where do the bookshelves stand?", {
        "left": "along the left wall",
        "back": "along the back wall, around and between the windows",
        "left_back": "along both the left wall and the back wall, meeting in the back-left corner",
        "centre": "in the middle of the room, as free-standing double-sided book stacks"}),
    "sh_form": ("What kind of shelving is it?", {
        "builtin": "built-in shelving: one continuous fitted wall of shelves",
        "freestanding": "separate freestanding bookcases",
        "floating": "open shelf boards fixed to the wall, with no cabinet around them"}),
    "sh_extent": ("How much of the free wall space do the shelves fill?", {
        "full": "all of it, from end to end", "half": "about half of it",
        "few": "only a small part: one or two units near the corner"}),
    "sh_height": ("How tall are the shelves?", {
        "tall": "from the floor to the ceiling", "mixed": "bookcases of different heights",
        "mid": "about head height, around 2 m", "low": "low, about waist height, around 1 m"}),
    "sh_ladder": ("Is there a library ladder at the shelves?", {
        "no": "no ladder", "yes": "yes, a rolling library ladder stands against the shelves"}),
    "sh_fill": ("How are the shelves filled?", {
        "standard": "well filled with books", "packed": "packed tightly with books, no gaps",
        "airy": "half filled: books with space for ornaments and objects"}),
    "sh_finish": ("What colour or material are the shelves themselves?", {
        "style": "the same wood or finish as the room's other furniture", "white": "white painted",
        "black": "black steel or black metal", "pale": "pale wood", "walnut": "warm walnut",
        "mahogany": "dark reddish mahogany", "painted": "painted in the colour of the description"}),
}
WORK_Q = {
    "wk_kind": ("What is the work furniture?", {
        "desk": "a writing desk with a desk chair",
        "partner": "a large double-sided partner's desk where two people sit facing each other",
        "table": "a long shared work table with chairs",
        "carrels": "study carrels: small desks with privacy panels",
        "none": "no desk or work table"}),
    "wk_where": ("Where does the work furniture stand?", {
        "right": "free-standing in the right half of the room, the user facing the room",
        "window": "at a window of the back wall, the user facing the window",
        "centre": "in the middle of the room"}),
    "wk_n": ("For how many people is the work area?", {
        "1": "one person", "2": "two people", "3": "three people", "4": "four people", "6": "six or more people"}),
    "wk_size": ("How large is the desk or table?", {
        "standard": "of usual size", "small": "small and compact", "large": "large and massive"}),
    "wk_finish": ("What colour or material are the desk or table themselves?", {
        "style": "the same wood or finish as the room's other furniture", "white": "white painted",
        "black": "black steel or black metal", "pale": "pale wood", "walnut": "warm walnut",
        "mahogany": "dark reddish mahogany", "painted": "painted in the colour of the description"}),
}
SEAT_Q = {
    "se_kind": ("What are the seats?", {
        "armchair": "armchairs", "sofa": "sofas", "sofa_chairs": "a sofa together with armchairs",
        "loveseat": "small two-seat sofas (loveseats)", "chair": "simple chairs without arms",
        "window_seat": "built-in benches under the windows (window seats)"}),
    "se_n": ("How many seats does each seating group have?", {"1": "one", "2": "two", "3": "three", "4": "four"}),
    "se_plan": ("How are the seats arranged?", {
        "circle": "in a circle around a central table, angled toward each other",
        "facing": "in two rows facing each other across a table",
        "row": "side by side in one line, facing the same way",
        "corner": "tucked into a corner, angled toward the room"}),
    "se_where": ("Where in the room is the seating?", {
        "left": "in the left half of the room, in front of the left wall",
        "back_left": "in the back-left corner", "window": "at the windows of the back wall",
        "centre": "in the middle of the room"}),
    "se_table": ("Which table belongs to the seating?", {
        "round": "a small round table", "coffee": "a low rectangular coffee table", "side": "a small side table",
        "none": "no table"}),
    "se_groups": ("How many separate seating groups are there?", {"1": "one group", "2": "two separate groups"}),
    "se_stool": ("Is there a footstool or ottoman?", {"no": "no", "yes": "yes, a footstool in front of a seat"}),
    "se_fabric": ("What are the seats upholstered in?", {
        "room": "the description does not name the upholstery", "leather": "leather",
        "hex": "fabric in the colour of the description"}),
}
FS_Q = {
    "fs_kit": ("Which furniture style is it closest to?", {
        "scandi": "Scandinavian: pale wood, simple light shapes",
        "midcentury": "mid-century modern: warm walnut, tapered legs",
        "traditional": "traditional: dark polished wood with mouldings and carved details",
        "industrial": "industrial: black steel frames with rough wood",
        "contemporary": "contemporary: white gloss and chrome",
        "artdeco": "Art Deco: black lacquer with brass trim and rounded geometric shapes"}),
    "fs_wood": ("What wood or colour does the furniture have?", {
        "kit": "the usual wood of that style", "pale": "pale wood (ash, birch, light oak)", "oak": "medium oak",
        "walnut": "warm walnut", "mahogany": "dark reddish mahogany", "dark": "very dark wood (ebony, wenge)",
        "painted": "painted or lacquered in a solid colour (the colour of the description)"}),
    "fs_metal": ("What finish do the metal parts have?", {
        "kit": "the usual metal of that style", "black": "black metal", "brass": "brass or gold",
        "chrome": "polished chrome", "steel": "brushed steel"}),
}
DECOR_Q = dict(PL.DECOR_Q)
_f = dict(PL.DECOR_Q["focus"][1])
_f.pop("other")
DECOR_Q["focus"] = (PL.DECOR_Q["focus"][0], dict(
    _f, pieces="a globe, classical busts, a grandfather clock or an old trunk",
    other=PL.DECOR_Q["focus"][1]["other"]))
DECOR_Q["lib_items"] = ("Which of these library pieces stand in the room?", {
    "none": "none of them", "globe": "a large world globe on a stand", "busts": "classical white busts on pedestals",
    "vintage": "a grandfather clock, an old trunk and a globe",
    "all": "a grandfather clock, an old trunk, a globe and classical busts on pedestals"})


def _layout(geo):
    def finish(ch, probs, hx):
        ov = dict(ch)
        ov["rank"] = {k: probs[k] for k in geo}
        return ov
    return finish


def _decor(ch, probs, hx):
    ov = PL.decor_finish(ch, probs, hx)
    ov["lib_items"] = ch["lib_items"]
    return PL.focus_rule(ov, ch, probs, at_least={"pieces": ("lib_items", "none", "globe")})


SPECS = {
    "shelving_configuration": PL.ParamSpec(SHELF_Q, _layout(L3.SHELF_GEO), frozenset({("sh_finish", "painted")}), ROOM_TEXT, "shelving"),
    "workspace_integration": PL.ParamSpec(WORK_Q, _layout(L3.WORK_GEO), frozenset({("wk_finish", "painted")}), ROOM_TEXT, "workspace"),
    "seating_arrangement": PL.ParamSpec(SEAT_Q, _layout(L3.SEAT_GEO), frozenset({("se_fabric", "hex")}), ROOM_TEXT, "seating"),
    "furniture_style": PL.ParamSpec(FS_Q, None, frozenset({("fs_wood", "painted")}), "", "style"),
    "decor_theme": PL.ParamSpec(DECOR_Q, _decor, frozenset({("art_cols", "hex")}), "", "decor"),
}

VALUES = {"shelving_configuration": (L3.SHELF_VALUES, ()), "workspace_integration": (L3.WORK_VALUES, ()),
          "seating_arrangement": (L3.SEAT_VALUES, ()), "furniture_style": (L3.FS_VALUES, ()),
          "decor_theme": (L3.DECOR_VALUES, PL.DECOR_EXTRA)}
