from __future__ import annotations

from .. import dining_room3 as D3, param_layout as PL

ROOM = "dining_room"
ROOM_TEXT = ("The room has a door in the front wall and two windows in the left wall; the back wall faces the door "
             "and the right wall is opposite the windows.")
SEAT_Q = {
    "place": ("Where in the room does the dining table stand?", {
        "centre": "in the open middle of the room, with free floor and seats on every side",
        "window": "against the left wall, the wall with the two windows",
        "back": "against the back wall, the wall that faces the door",
        "corner": "in the back corner on the window side, against both the back wall and the window wall"}),
    "orient": ("Which way does the long side of the table run?", {
        "across": "parallel to the back wall, across the room as seen from the door",
        "along": "parallel to the window wall, from the door side toward the back wall"}),
    "banq": ("Is there a built-in bench (banquette) fixed to a wall beside the table?", {
        "none": "no built-in bench",
        "corner": "an L-shaped built-in corner bench along the back wall and the window wall",
        "window": "a built-in bench along the window wall, under the windows",
        "back": "a built-in bench along the back wall"}),
    "long": ("What seats stand along the long sides of the table that are not against a wall or a built-in bench?", {
        "chairs": "chairs", "bench": "a backless bench on one long side and chairs on the other",
        "benches": "backless benches on both long sides"}),
    "ends": ("Do chairs stand at the short ends of the table?", {
        "chairs": "yes, a chair at each free end", "none": "no, the ends stay free"}),
    "gap": ("How close to the table do the chairs and benches stand?", {
        "standard": "pulled up to the table, ready to sit",
        "wide": "pushed back from the table, with open floor between the seats and the table"}),
}
TABLE_Q = {
    "shape": ("What shape is the table top?", {
        "rect": "a rectangle", "oval": "an oval (an elongated top with rounded ends)", "round": "a circle",
        "square": "a square"}),
    "size": ("How large is the table?", {
        "small": "small and compact, for two to four people",
        "medium": "medium, for four to six people",
        "large": "large, for six to ten people"}),
    "top": ("What is the table top made of?", {
        "kit": "the same wood or finish as the chairs and the other furniture",
        "glass": "clear glass", "stone": "polished stone or marble", "walnut": "dark walnut wood"}),
}
STORE_Q = {
    "kind": ("What kind of storage piece is it?", {
        "sideboard": "a low, long cabinet with doors (a sideboard, credenza or buffet)",
        "glass": "a tall display cabinet with glass doors and dishes inside",
        "plates": "open shelves on the wall with plates, bowls and glasses",
        "wine": "a tall wine rack full of bottles",
        "hutch": "a low cabinet with open shelves of dishes on the wall above it (a hutch or dresser)",
        "open": "a tall open shelving unit with dishes and glasses, without doors",
        "builtin": "built-in cabinets: a full-height wall of closed doors"}),
    "width": ("How wide is the storage piece?", {
        "narrow": "narrow, about 0.8 m", "standard": "the usual width for this kind of piece",
        "wide": "wide, about 2 m"}),
    "spot": ("Where along the back wall does the storage piece stand?", {
        "right": "toward the right end of the back wall, away from the windows",
        "middle": "in the middle of the back wall",
        "left": "toward the left end of the back wall, in the corner by the windows"}),
    "finish": ("What finish does the storage piece have?", {
        "style": "the same wood or finish as the dining table and chairs",
        "painted": "painted or lacquered in the colour of the description"}),
}
SETTING_Q = {
    "cloth": ("Is the table covered with a tablecloth?", {
        "none": "no cloth, the table top shows", "white": "a white tablecloth",
        "colour": "a tablecloth in the colour of the description"}),
    "places": ("Are places laid at the table?", {
        "none": "no place settings", "all": "a plate, cutlery and a glass at every seat"}),
    "centre": ("What stands in the middle of the table?", {
        "none": "nothing", "flowers": "a large bouquet of flowers in a vase",
        "vase": "a single vase with one stem, branch or leaf", "candles": "candles",
        "bowl": "a bowl of fruit or bread", "carafe": "a glass carafe, pitcher or decanter",
        "sculpture": "a small sculpture or ornament"}),
}
STYLE_Q = {
    "seat3": ("What colour are the seat pads and cushions?", {
        "fixed": "a neutral fabric; the description gives no colour for them",
        "hex": "the colour of the description"}),
    "coat3": ("Are the furniture frames painted or coloured?", {
        "no": "no, they show the natural wood, metal or lacquer of the style",
        "chairs": "the chairs and benches are painted or moulded in the colour of the description",
        "all": "the table, chairs, benches and storage are all in the colour of the description"}),
}


def _seating(ch, probs, hx):
    ov = {k: ch[k] for k in D3.SEAT_KEYS}
    ov["rank"] = {k: probs[k] for k in D3.SEAT_GEO}
    return ov


SPECS = {
    "seating_arrangement": PL.ParamSpec(SEAT_Q, _seating, frozenset(), ROOM_TEXT, "seating"),
    "table_shape": PL.ParamSpec(TABLE_Q, None, frozenset(), "", "table"),
    "storage_solution": PL.ParamSpec(STORE_Q, None, frozenset(), ROOM_TEXT, "store"),
    "table_setting": PL.ParamSpec(SETTING_Q, None, frozenset({("cloth", "colour")}), "", "setting"),
    "furniture_style": PL.ParamSpec(STYLE_Q, None, frozenset(), "", "style"),
}

VALUES = {"seating_arrangement": (D3.SEAT_VALUES, ()), "table_shape": (D3.TABLE_VALUES, ()),
          "storage_solution": (D3.STORE_VALUES, ()), "table_setting": (D3.SETTING_VALUES, ()),
          "furniture_style": (D3.STYLE_VALUES, ())}
