from __future__ import annotations

from .. import core, kitchen3 as K3, param_layout as PL

ROOM = "kitchen"
ROOM_TEXT = ("The room has a door in the front wall and one window in the back wall, which faces the door; standing in "
             "the door, the left wall is on your left and the right wall on your right.")
LAYOUT_Q = {
    "plan": ("Along which walls do the counter runs (base cabinets with a worktop) stand?", {
        "single": "one straight run along the back wall, under the window",
        "L": "two runs meeting in a corner, along the back wall and the left wall (an L shape)",
        "U": "three runs, along the back, left and right walls (a U shape)",
        "galley": "two parallel runs facing each other across a walkway (a galley)"}),
    "centre": ("What stands in the middle of the kitchen?", {
        "none": "nothing, the middle of the room is open floor",
        "island": "a freestanding island of base cabinets with a worktop",
        "peninsula": "a peninsula: a counter that juts out from the back-wall run into the room",
        "table": "a work table on legs, open underneath, used as an island"}),
    "isl_len": ("How long is the island, peninsula or work table?", {
        "1.2": "short, about 1.2 m", "1.9": "medium, about 1.9 m", "2.4": "long, about 2.4 m"}),
    "isl_turn": ("Which way does the island or work table point?", {
        "along": "its long side runs parallel to the back wall", "across": "its long side points toward the back wall"}),
    "fridge": ("Where does the fridge stand?", {
        "back_right": "in the back corner on the right, at the end of the back-wall counter",
        "back_left": "in the back corner on the left",
        "left_front": "on the left wall, at the front end of the counters"}),
    "hob": ("Where is the cooktop?", {
        "wall": "on a counter along a wall, under a range hood", "island": "on the island or peninsula"}),
    "isl_body": ("What finish do the sides and doors of the island have?", {
        "same": "the same finish as the other cabinets", "oak": "light natural oak wood",
        "painted": "painted in the colour of the description"}),
    "waterfall": ("Does the worktop run down the ends of the island?", {
        "no": "no, the top is a flat slab", "yes": "yes, the top material flows down both ends to the floor"}),
}
UPPER_Q = {
    "focus": ("Is this description about the cabinets or shelves themselves, or only about their brackets, rails or "
              "handles?", {"piece": "the cabinets or shelves themselves",
                           "hardware": "only their brackets, rails or handles"}),
    "kind": ("What is on the wall above the counters?", {
        "closed": "closed wall cabinets with solid doors", "glass": "wall cabinets with glass doors showing dishes",
        "open": "open shelves holding plates, bowls and jars",
        "none": "nothing, the wall above the counters is bare"}),
    "span": ("How much of the wall above the counters do they cover?", {
        "left": "only the back wall to the left of the window", "both": "the back wall on both sides of the window",
        "all": "every wall above the counters, also the left wall"}),
    "height": ("How tall are they?", {
        "standard": "the usual height, about 0.7 m", "tall": "tall, reaching almost to the ceiling"}),
    "finish": ("What are the doors or shelf boards made of?", {
        "same": "the same finish as the base cabinets (for shelves: natural oak)", "oak": "light natural oak",
        "white": "white painted or lacquered", "black": "black metal or matte black", "steel": "brushed steel",
        "glass": "glass", "stone": "concrete or stone slabs", "painted": "painted in the colour of the description"}),
}
DINING_Q = {
    "kind": ("What seating for eating is in the kitchen?", {
        "stools": "tall bar stools at a counter", "table": "a dining table with chairs",
        "banquette": "a built-in bench along a wall with a table in front of it", "none": "no seating"}),
    "where": ("Where do the seats stand?", {
        "wall": "against the left wall (stools: at a narrow bar counter on that wall)",
        "island": "along the kitchen island or peninsula",
        "centre": "in the middle of the room", "right": "on the right side of the room, near the door"}),
    "n": ("How many seats are there?", {"2": "two", "3": "three", "4": "four", "6": "six"}),
    "shape": ("What shape is the table top?", {"rect": "rectangular", "round": "round"}),
    "size": ("How large is the table (or the bench)?", {
        "small": "small, for two to four people", "large": "large, for six people"}),
    "style": ("Which style do the chairs, stools or table have?", {k: k.replace("_", " ") for k in core.STYLES}),
    "material": ("What are the chairs, stools or table mainly made of?", {k: k for k in core.MATERIALS}),
    "colour": ("What colour are the chairs, stools or table mostly?", {k: k.replace("_", " ") for k in core.COLOURS}),
}
DINING_EXTRA = ("style", "material", "colour")


def _layout(ch, probs, hx):
    ov = {k: ch[k] for k in K3.LAYOUT_VALUES}
    ov["rank"] = {k: probs[k] for k in K3.GEO_KEYS}
    return ov


def _upper(ch, probs, hx):
    ov = {k: ch[k] for k in K3.UPPER_VALUES}
    if ch["focus"] == "hardware":
        ov["finish"] = "same"
    return ov


def _dining(ch, probs, hx):
    ov = {k: ch[k] for k in K3.DINING_VALUES}
    ov["rank"] = {"where": probs["where"]}
    ov["prefs"] = {"styles": probs["style"], "materials": probs["material"], "colours": probs["colour"]}
    if hx:
        ov["prefs"]["hex"] = hx
    return ov


SPECS = {
    "spatial_layout": PL.ParamSpec(LAYOUT_Q, _layout, frozenset({("isl_body", "painted")}), ROOM_TEXT, "layout"),
    "upper_cabinets": PL.ParamSpec(UPPER_Q, _upper, frozenset({("finish", "painted")}), "", "upper"),
    "dining_seating": PL.ParamSpec(DINING_Q, _dining, frozenset(), ROOM_TEXT, "dining"),
}

VALUES = {"spatial_layout": (K3.LAYOUT_VALUES, ()), "upper_cabinets": (K3.UPPER_VALUES, ("focus",)),
          "dining_seating": (K3.DINING_VALUES, DINING_EXTRA)}
