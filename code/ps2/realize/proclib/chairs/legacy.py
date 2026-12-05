from __future__ import annotations


BACK_STYLE = {"Scandinavian": ("spindle", "shell", "ladder"), "Mid-Century Modern": ("shell", "padded", "cane"),
              "Traditional": ("ladder", "padded"), "Industrial": ("shell", "ladder"), "Rattan & Cane": ("cane",),
              "Contemporary": ("shell", "padded"), "Art Deco": ("padded", "shell")}


def uph_legs(style) -> str:
    return {"Industrial": "sled", "Contemporary": "tube", "Traditional": "turned"}.get(style, "tapered")


def dining_chair(style) -> dict:
    return {"Scandinavian": dict(back="spindle", legs="tapered"),
            "Mid-Century Modern": dict(back="shell", legs="tapered"),
            "Traditional": dict(back="padded", legs="turned"), "Industrial": dict(back="ladder", legs="tube"),
            "Rattan & Cane": dict(back="cane", legs="tapered", seat="woven"),
            "Contemporary": dict(back="shell", legs="tube")}.get(style, dict(back="spindle", legs="tapered"))


def style_backs(style, backs: list) -> list:
    if style in BACK_STYLE:
        return [b for b in backs if b in BACK_STYLE[style]]
    return backs


def woven_finish(finish) -> bool:
    return finish == "Rattan & Cane"


def gloss_front(kit, plan: dict) -> bool:
    return kit == "contemporary" or plan.get("furniture_style") == "Contemporary"
