from __future__ import annotations

BASE_STYLE = {"Industrial": ("four_legs", "loop", "trestle"), "Traditional": ("four_legs", "pedestal"),
              "Mid-Century Modern": ("four_legs", "pedestal")}
TOPMAT_STYLE = {"Contemporary": ("wood", "stone", "glass"), "Industrial": ("wood", "dark_stone"),
                "Rattan & Cane": ("wood", "glass")}

OLD_ROUND_BASES = ("round_table",)


SLOTS = {("living_room", "coffee_table", "coffee_table"): (1.1, 0.62, 0.42),
         ("living_room", "side_table", "side_table"): (0.48, 0.48, 0.55),
         ("living_room", "dining_table", "dining_table"): (1.4, 0.85, 0.75),
         ("library", "coffee_table", "coffee_table"): (0.9, 0.5, 0.42),
         ("library", "coffee_table", "reading_table"): (0.84, 0.84, 0.46),
         ("library", "desk", "desk"): (1.5, 0.75, 0.76),
         ("library", "desk", "carrel"): (0.95, 0.62, 1.3),
         ("library", "dining_table", "work_table"): (2.0, 0.9, 0.75),
         ("library", "side_table", "side_table"): (0.42, 0.42, 0.55),
         ("waiting_room", "coffee_table", "coffee_table"): (1.0, 0.56, 0.42),
         ("waiting_room", "coffee_table", "round_table"): (1.0, 1.0, 0.42),
         ("waiting_room", "reception_desk", "reception"): (1.83, 0.792, 1.247),
         ("waiting_room", "side_table", "side_table"): (0.45, 0.45, 0.52),
         ("children_room", "table", "kids_table"): (0.75, 0.55, 0.52),
         ("children_room", "desk", "desk"): (1.1, 0.56, 0.861),
         ("kitchen", "dining_table", "dining_table"): (1.0587, 0.6359, 0.75),
         ("kitchen", "dining_table", "table"): (0.7, 0.7, 0.74),
         ("gallery", "coffee_table", "coffee_table"): (1.2614, 0.6315, 0.4093)}


def style_default(st, typ) -> dict:
    small = typ == "side_table"
    by_style = {
        "Scandinavian": dict(top_shape="round" if small else "soft_rect", base="four_legs", top_thickness="medium"),
        "Mid-Century Modern": dict(top_shape="round" if small else "soft_rect", base="four_legs",
                                   top_thickness="thin", shelf="shelf" if typ in ("coffee_table", "side_table")
                                   else "none"),
        "Traditional": dict(top_shape="rect", base="four_legs", shelf="drawer" if small else "none"),
        "Industrial": dict(top_shape="rect", base="loop", top_thickness="chunky",
                           shelf="shelf" if typ in ("coffee_table", "side_table") else "none"),
        "Rattan & Cane": dict(top_shape="round", base="block"),
        "Contemporary": dict(top_shape="rect", base="loop", top_material="glass", top_thickness="thin",
                             shelf="shelf" if typ == "coffee_table" else "none"),
        "Art Deco": dict(top_shape="soft_rect", base="pedestal", top_material="dark_stone"),
    }
    return dict(by_style.get(st, dict(top_shape="rect", base="four_legs")))


def block_desk(st) -> bool:
    return st == "Traditional" or st == "Art Deco"


def style_constrain(st) -> dict:
    out = {}
    if st in BASE_STYLE:
        out["base"] = BASE_STYLE[st]
    if st in TOPMAT_STYLE:
        out["top_material"] = TOPMAT_STYLE[st]
    return out


def kit_finish(style, kit) -> tuple:
    return (style == "Rattan & Cane" or kit == "rattan", style == "Contemporary" or kit == "contemporary")
