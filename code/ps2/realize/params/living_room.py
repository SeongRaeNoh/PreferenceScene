from __future__ import annotations

from .. import living3 as L3, param_layout as PL

ROOM = "living_room"
ROOM_TEXT = ("The room has a door in the front wall, a large window in the left wall and a smaller window at the right "
             "end of the back wall; the back wall faces the door.")
LAYOUT_Q = {
    "focus": ("What do the seats face?", {
        "table": "each other, around a coffee table in the middle of the seating group",
        "tv": "a TV on a low stand against the back wall",
        "open": "no coffee table: the middle of the floor stays open"}),
    "form": ("What shape does the seating group form?", {
        "around": "a closed circle: seats on all sides of the coffee table",
        "u": "a U: the main sofa with seats at both of its ends turned toward the middle",
        "l": "an L: the main sofa with seats along one side only, at a right angle",
        "facing": "two rows of seats facing each other across the table",
        "row": "one straight row: all seats side by side",
        "walls": "seats pushed against the walls, the middle of the floor left open"}),
    "anchor": ("Where in the room does the seating group stand?", {
        "centre": "floating in the middle of the room, away from the walls",
        "back": "with the main sofa's back against the back wall, the wall that faces the door",
        "left": "with the main sofa's back to the left wall, in front of the large window"}),
    "spacing": ("How far apart are the seats?", {
        "standard": "a usual distance, about half a metre between the seats and the table",
        "compact": "pulled close together into a tight, intimate group",
        "airy": "spread out, with wide walkways between the pieces"}),
    "angle": ("How are the seats at the ends of the group turned?", {
        "square": "square to the main sofa, at right angles", "angled": "angled inward toward the centre of the group"}),
    "dining": ("Is there a dining area in the room?", {
        "no": "no, the room is only a lounge",
        "yes": "yes, a dining table with chairs stands in the other half of the room"}),
}
SEAT_Q = {
    "focus": ("Is this description about the whole set of seats, about the armchairs, or about the sofa?", {
        "set": "the whole set of seats", "chairs": "the armchairs or accent chairs",
        "sofa": "the sofa, loveseat or sectional"}),
    "main": ("What is the main seat of the room?", {
        "sofa": "a three-seat sofa", "long_sofa": "a long four-seat sofa",
        "loveseat": "a small two-seat sofa (loveseat or settee)", "u_sectional": "a large U-shaped sectional sofa",
        "l_sectional": "an L-shaped corner sofa or a sofa with a chaise", "bench": "a backless upholstered bench",
        "cushions": "large floor cushions and poufs instead of a sofa", "armchair": "only armchairs, no sofa"}),
    "second": ("Which second large seat stands in the room besides the main seat?", {
        "none": "none", "sofa": "a second three-seat sofa", "loveseat": "a two-seat loveseat or settee",
        "bench": "a backless bench"}),
    "chairs": ("How many armchairs or accent chairs are there?", {
        "0": "none", "1": "one", "2": "two (a pair)", "4": "four"}),
    "poufs": ("How many ottomans or poufs are there?", {"0": "none", "1": "one", "2": "two or more"}),
    "chair_shape": ("What shape do the armchairs have?", {
        "club": "a cushioned armchair with arms (club or tub chair)", "wing": "a wingback armchair with a tall back",
        "armless": "an armless chair (slipper chair, lounge chair or shell chair without arms)"}),
    "chair_frame": ("What frame or style do the armchairs have?", {
        "room": "the same style as the room's other furniture",
        "scandi": "pale wood with slim tapered legs (Scandinavian)", "industrial": "a black steel frame (industrial)",
        "midcentury": "a walnut frame on angled tapered legs (mid-century modern)",
        "traditional": "dark carved wood with turned legs (traditional)", "rattan": "a woven rattan or cane frame",
        "contemporary": "chrome legs and clean flat shapes (contemporary)"}),
}
TABLE_Q = {
    "focus": ("Which furniture pieces is this description mainly about?", {
        "coffee": "the coffee table", "side": "the small side tables",
        "all": "all the furniture (the frames, legs and finish of every piece)"}),
    "table_shape": ("What shape is the coffee table top?", {
        "rect": "rectangular", "round": "round", "oval": "oval or kidney-shaped", "square": "square"}),
    "table_size": ("How large is the coffee table?", {
        "standard": "a usual size, about 1.1 m long", "small": "small, about 0.8 m long",
        "large": "large, about 1.4 m long"}),
    "table_top": ("What is the table top made of?", {
        "kit": "the same wood as the room's other furniture", "glass": "clear glass",
        "marble": "white marble or pale stone", "black": "black glossy stone, glass or lacquer",
        "white": "glossy white", "painted": "a coloured lacquer or acrylic in the colour of the description"}),
    "table_legs": ("What legs or base does the table have?", {
        "kit": "the legs of the room's furniture style", "tapered": "round wooden legs that taper toward the floor",
        "splayed": "tapered wooden legs that angle outward (mid-century)",
        "turned": "turned wooden legs with mouldings (traditional)", "block": "heavy square block legs",
        "pedestal": "a single central pedestal", "metal": "a black metal frame or legs",
        "chrome": "slim chrome or silver legs"}),
}


def _layout(ch, probs, hx):
    ov = {k: ch[k] for k in L3.LAYOUT_KEYS}
    ov["rank"] = {k: probs[k] for k in L3.GEO_KEYS}
    return ov


SEAT_FOCUS = {"chairs": ("chairs", "0", "1")}


def _seat(ch, probs, hx):
    return PL.focus_rule(dict(ch), ch, probs, at_least=SEAT_FOCUS)


SPECS = {
    "layout_type": PL.ParamSpec(LAYOUT_Q, _layout, frozenset(), ROOM_TEXT, "layout"),
    "seating_config": PL.ParamSpec(SEAT_Q, _seat, frozenset(), "", "seating"),
    "furniture_style": PL.ParamSpec(TABLE_Q, None, frozenset({("table_top", "painted")}), "", "tables"),
    "decor_theme": PL.DECOR_SPEC,
}
VALUES = {"layout_type": (L3.LAYOUT_VALUES, ()), "seating_config": (L3.SEAT_VALUES, ("focus",)),
          "furniture_style": (L3.TABLE_VALUES, ()), "decor_theme": (PL.DECOR_VALUES, PL.DECOR_EXTRA)}
