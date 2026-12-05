from __future__ import annotations

from .. import param_layout as PL, waiting_room3 as WR

ROOM = "waiting_room"
ROOM_TEXT = ("The room has the entrance door in the front wall and two windows in the left wall; the reception desk "
             "stands against the back wall, which faces the door, at its right end.")
SEAT_Q = {
    "form": ("How are the seats arranged?", {
        "circle": "in one ring around a central table, every seat facing the middle",
        "walls": "in lines against the walls, facing into the room, with the middle of the floor left open",
        "clusters": "in several small separate groups, each group gathered around its own small table",
        "rows": "in straight parallel rows across the open floor, all seats facing the same way (airport or "
                "theatre style)",
        "corner": "in an L-shape tucked into a corner of the room",
        "facing": "in two rows facing each other across a low table or an aisle",
        "back_to_back": "in two rows placed back to back in the middle of the room, facing away from each other",
        "scatter": "as single seats spread loosely over the floor at irregular angles, with no clear pattern"}),
    "seat": ("What kind of seats are they?", {
        "chairs": "separate armchairs or chairs, one person each",
        "benches": "long backless benches",
        "sofas": "sofas or settees with backs, for two or three people each"}),
    "n": ("How many seats are there?", {
        "few": "few seats in a sparse, open room (about 4 to 6 places)",
        "medium": "a moderate number of seats (about 8 places)",
        "many": "many seats, densely packed (10 or more places)"}),
    "group": ("If the seats form small groups, how many seats does each group have?", {
        "mixed": "groups of different sizes, from two to four seats",
        "2": "pairs of two seats", "3": "groups of three seats", "4": "groups of four seats"}),
    "walls": ("Which walls do the seats stand against or lean toward?", {
        "both": "both the back wall and the left wall with the windows",
        "back": "mainly the back wall, which faces the door",
        "left": "mainly the left wall, below the windows"}),
    "face": ("Which way do the seats face?", {
        "centre": "toward each other or toward the middle of their group",
        "desk": "toward the back wall and the reception desk",
        "window": "toward the windows in the left wall",
        "door": "toward the entrance door in the front wall"}),
    "table": ("What tables stand with the seats?", {
        "centre": "one low table in the middle of the seating",
        "side": "small side tables beside or between the seats",
        "none": "no tables"}),
    "angle": ("How are the seats turned relative to the walls?", {
        "straight": "square to the walls, in neat straight lines or a regular ring",
        "angled": "turned at an angle of about 45 degrees to the walls (a diagonal or staggered placement)"}),
}
ACCESS_Q = {
    "kind": ("Which accessory objects does the description put in the room?", {
        "racks": "floor-standing magazine racks",
        "sculpture": "a sculpture or art object on a plinth",
        "tables": "small side tables",
        "screen": "a wall-mounted digital information screen",
        "shelf": "an open shelf unit with pottery, books or other objects",
        "plants": "large potted plants",
        "lamps": "floor lamps",
        "none": "no accessory objects at all"}),
    "n": ("How many of these objects are there?", {"1": "one", "2": "two", "3": "three", "4": "four or more"}),
    "place": ("Where do these objects stand?", {
        "wall": "against a wall, on the free part of the back wall or at the ends of the left wall",
        "seats": "among or beside the seats",
        "corners": "in the corners of the room"}),
}
STYLE_Q = {
    "frame": ("What design do the frames of the chairs, tables and reception desk have?", {
        "scandi": "simple light wooden frames (Scandinavian)",
        "industrial": "black steel frames with dark rough wood (industrial)",
        "midcentury": "walnut frames on tapered legs (mid-century modern)",
        "traditional": "dark carved wood with turned legs and mouldings (traditional)",
        "rattan": "woven rattan or cane with light wood",
        "contemporary": "white gloss with chrome legs (contemporary)",
        "artdeco": "black lacquer with brass trim and rounded forms (Art Deco)",
        "painted": "painted or lacquered in the colour of the description"}),
    "tone": ("What colour or wood do the frames have?", {
        "kit": "the usual finish of that design", "pale": "pale blond wood", "oak": "medium oak",
        "walnut": "warm brown walnut", "mahogany": "dark reddish mahogany", "black": "black or very dark",
        "white": "white or whitewashed"}),
    "trim": ("What metal details do the frames have?", {
        "kit": "the usual metal of that design, or none", "black": "black metal", "brass": "brass or gold",
        "chrome": "polished chrome or silver", "steel": "brushed steel"}),
}


def _seating(ch, probs, hx):
    ov = {k: ch[k] for k in WR.SEAT_KEYS}
    ov["rank"] = {k: probs[k] for k in WR.GEO_KEYS}
    return ov


SPECS = {
    "seating_layout": PL.ParamSpec(SEAT_Q, _seating, frozenset(), ROOM_TEXT, "seating"),
    "accessory_theme": PL.ParamSpec(ACCESS_Q, None, frozenset(), ROOM_TEXT, "access"),
    "furniture_style": PL.ParamSpec(STYLE_Q, None, frozenset({("frame", "painted")}), "", "style"),
}

VALUES = {"seating_layout": (WR.SEAT_VALUES, ()), "accessory_theme": (WR.ACCESS_VALUES, ()),
          "furniture_style": (WR.STYLE_VALUES, ())}
