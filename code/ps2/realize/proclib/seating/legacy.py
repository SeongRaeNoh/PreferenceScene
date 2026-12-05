from __future__ import annotations

STYLE_ARM = {"Traditional": ("rolled", "square"), "Mid-Century Modern": ("wood_frame", "sloped"),
             "Scandinavian": ("square", "wood_frame", "sloped"), "Industrial": ("square",),
             "Rattan & Cane": ("wood_frame",), "Contemporary": ("square", "sloped", "none"),
             "Art Deco": ("rolled", "square")}
STYLE_BASE = {"Scandinavian": ("legs",), "Mid-Century Modern": ("legs",), "Traditional": ("block_feet", "skirt"),
              "Contemporary": ("plinth", "block_feet"), "Industrial": ("legs",), "Rattan & Cane": ("legs",),
              "Art Deco": ("plinth", "block_feet")}
STYLE_FRAME = {"Scandinavian": "wood_tapered", "Mid-Century Modern": "wood_splayed", "Traditional": "wood_turned",
               "Industrial": "metal", "Rattan & Cane": "rattan", "Contemporary": "metal", "Art Deco": "metal"}

STYLE_DEFAULT = {"Scandinavian": ("wood_frame", "loose"), "Mid-Century Modern": ("sloped", "loose"),
                 "Traditional": ("rolled", "tufted"), "Industrial": ("square", "loose"),
                 "Rattan & Cane": ("wood_frame", "loose"), "Contemporary": ("square", "tight"),
                 "Art Deco": ("rolled", "channel")}

STYLE_ORNAMENT = {"Traditional": "detailed", "Art Deco": "detailed"}


def style_constrain(st) -> dict:
    if st not in STYLE_ARM:
        return {}
    return {"arm_style": STYLE_ARM[st], "base": STYLE_BASE[st], "frame_style": (STYLE_FRAME[st],)}


def style_ornament(st) -> str:
    return STYLE_ORNAMENT.get(st, "simple")


def style_default(st) -> dict:
    if st not in STYLE_DEFAULT:
        return {}
    d = {}
    d["arm_style"], d["back_style"] = STYLE_DEFAULT[st]
    d["base"] = STYLE_BASE[st][0]
    d["frame_style"] = STYLE_FRAME[st]
    return d
