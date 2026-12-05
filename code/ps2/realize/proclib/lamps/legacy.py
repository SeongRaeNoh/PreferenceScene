from __future__ import annotations


def pendant_scheme(ls) -> dict:
    if ls == "Bare Bulb Pendants":
        return {"shade_shape": ("bare",)}
    if ls == "Playful Pendant":
        return {"shade_shape": ("globe",), "accent_textile": ("mixed",)}
    return {}
