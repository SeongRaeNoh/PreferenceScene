from __future__ import annotations

from .. import gallery3 as G, param_layout as PL

ROOM = "gallery"
ROOM_TEXT = ("The room has a door in the front wall and one window in the left wall; the back wall faces the door "
             "and the right wall is opposite the window.")
ARR_Q = {
    "form": ("How are the display pieces and the seats arranged on the floor?", {
        "walls": "along the walls, leaving the middle of the floor empty",
        "group": "close together in one compact group",
        "two": "in two separate groups with a wide empty aisle between them",
        "row": "in one straight line across the room",
        "ring": "in a circle around a central point, the seats facing inward",
        "scatter": "spread out singly over the floor, far apart from each other"}),
    "where": ("Where in the room do the group, the line or the circle stand (for pieces along the walls: along which "
              "walls)?", {
        "centre": "in the middle of the room (along the walls: fixtures on the back wall, seats on the left wall)",
        "back": "toward the back wall, which faces the door",
        "left": "toward the left wall, the wall with the window",
        "back_left": "in the back corner on the window side",
        "front_left": "in the front corner on the window side, near the door wall",
        "back_right": "in the back corner away from the window"}),
    "spacing": ("How far apart are neighbouring pieces?", {
        "tight": "touching or almost touching", "normal": "with a small gap between them",
        "wide": "far apart, with wide gaps"}),
    "facing": ("Which way do the seats face?", {
        "inward": "toward each other or toward the middle of their group",
        "entrance": "toward the door (the front wall)",
        "back_wall": "toward the back wall and its artworks",
        "left_wall": "toward the left wall with the window"}),
}
DISP_Q = {
    "kind": ("What kind of display fixtures stand on the floor?", {
        "plinths": "box-shaped plinths (rectangular stands) with objects on top",
        "pedestals": "round column pedestals with objects on top",
        "vitrines": "glass display cases on solid bases",
        "partitions": "free-standing partition walls that carry artworks"}),


    "n": ("How many display fixtures are there?", {
        "1": "exactly one (the description names a single fixture)", "2": "two", "3": "three",
        "4": "four, or the description gives no number", "6": "six or more"}),
    "finish": ("What finish do the display fixtures have?", {
        "white": "plain white paint", "black": "black", "light_wood": "light natural wood (oak, ash, pine)",
        "dark_wood": "dark wood (walnut, mahogany)", "metal": "grey metal (steel, aluminium)",
        "painted": "painted in the colour of the description"}),
    "height": ("How tall are the display fixtures?", {
        "varied": "of different heights", "equal": "all the same height, about hip height",
        "low": "low, about knee height", "tall": "tall, about chest height or higher"}),
    "exhibit": ("What do the display fixtures show?", {
        "sculptures": "small sculptures", "vases": "vases and vessels",

        "mixed": "a mix of vases and small sculptures, or the description does not say (on partitions: artworks)",
        "empty": "nothing: the description says that they stand empty"}),
}
SEAT_Q = {
    "kind": ("Which seats are there for visitors?", {
        "none": "no seats; visitors stand", "benches": "plain backless benches",
        "sofa": "a sofa with a low table", "armchairs": "armchairs around a low table",
        "lounge": "a sofa and two armchairs around a low table"}),

    "n": ("How many benches or armchairs are there?", {
        "1": "exactly one (the description names a single seat)", "2": "two, or the description gives no number",
        "3": "three", "4": "four or more"}),
    "bench": ("If there are benches, how are they built?", {
        "wood": "a wooden seat on thin black metal legs", "padded": "a padded, upholstered seat on metal legs",
        "slab": "one solid block (a slab bench)", "metal": "a thin steel frame with a flat seat"}),
    "style": ("What style are the sofa and armchairs?", {
        "modern": "modern and minimalist", "midcentury": "mid-century modern",
        "classic": "traditional or antique (for example Chesterfield, wingback, club chairs)",
        "industrial": "industrial (metal and leather)"}),
    "cover": ("What are the seats covered with?", {"fabric": "fabric (linen, wool, velvet)", "leather": "leather"}),
    "colour": ("What colour is the upholstery or the seat?", {
        "grey": "neutral grey", "dark": "black or charcoal", "light": "white, cream or beige",
        "hex": "the colour of the description"}),
}
DECOR_Q = {
    "focus": ("Which decorative item is this description mainly about?", {
        "plants": "plants", "sculptures": "sculptures standing on the floor",
        "antiques": "antiques or old instruments (a grandfather clock, an old trunk, a globe)",
        "screens": "video screens", "objects": "small objects (books, bowls, glassware, trays, ornaments)",
        "bare": "no decoration at all", "other": "something else (textiles, colours)"}),
    "plants": ("How many large potted plants stand on the floor?", {
        "0": "none", "2": "one or two", "4": "three or four", "6": "six or more"}),

    "sculptures": ("How many sculptures stand on the floor of the room (not on the display fixtures)?", {
        "0": "none", "1": "one", "2": "two", "3": "three or more"}),
    "antique": ("Which antique pieces are there?", {
        "none": "none", "clock": "a grandfather clock", "trunk": "an old travel trunk", "globe": "a large floor globe",
        "all": "a grandfather clock, an old trunk and a globe"}),
    "screens": ("How many lit video screens hang on the walls?", {"0": "none", "1": "one", "2": "two"}),
    "objects": ("How many small objects (books, bowls, glassware, ornaments) stand on the tables and benches?", {
        "0": "none", "2": "one or two", "4": "several"}),
    "object_kind": ("What are those small objects mostly?", {
        "books": "books", "vessels": "bowls, vases and glassware", "ornaments": "small ornaments and sculptures",
        "mix": "a mix of books, vessels and ornaments"}),
    "style": PL.DECOR_Q["style"], "material": PL.DECOR_Q["material"], "colour": PL.DECOR_Q["colour"],
}
DECOR_EXTRA = ("focus", "style", "material", "colour")

DECOR_FOCUS = {"plants": ("plants", "0", "2"), "sculptures": ("sculptures", "0", "1"),
               "antiques": ("antique", "none", "all"), "screens": ("screens", "0", "1"), "objects": ("objects", "0", "2")}
DECOR_CLEAR = {"bare": {"plants": "0", "sculptures": "0", "antique": "none", "screens": "0", "objects": "0"}}


def _arrange(ch, probs, hx):
    ov = {k: ch[k] for k in G.ARR_KEYS}
    ov["rank"] = {k: probs[k] for k in G.ARR_KEYS}
    return ov


def _decor(ch, probs, hx):
    ov = dict({k: ch[k] for k in G.GDECOR_VALUES}, gp=True, param=True, focus=ch["focus"])
    PL.focus_rule(ov, ch, probs, at_least=DECOR_FOCUS, clear=DECOR_CLEAR)
    ov["prefs"] = {"styles": probs["style"], "materials": probs["material"], "colours": probs["colour"]}
    if hx:
        ov["prefs"]["hex"] = hx
    return ov


SPECS = {
    "furniture_arrangement": PL.ParamSpec(ARR_Q, _arrange, frozenset(), ROOM_TEXT, "arrange"),
    "display_fixtures": PL.ParamSpec(DISP_Q, None, frozenset({("finish", "painted")}), "", "display"),
    "seating_integration": PL.ParamSpec(SEAT_Q, None, frozenset({("colour", "hex")}), "", "seats"),
    "decor_theme": PL.ParamSpec(DECOR_Q, _decor, frozenset(), "", "decor"),
}

VALUES = {"furniture_arrangement": (G.ARR_VALUES, ()), "display_fixtures": (G.DISP_VALUES, ()),
          "seating_integration": (G.SEAT_VALUES, ()), "decor_theme": (G.GDECOR_VALUES, DECOR_EXTRA)}
