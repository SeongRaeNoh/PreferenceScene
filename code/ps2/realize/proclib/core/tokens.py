from __future__ import annotations

from .params import spec

TOKENS = {
    "wood_tone": spec(("bleached", "whitewashed wood, almost white"), ("light_oak", "light oak, visible grain"),
                      ("honey", "warm honey-coloured wood"), ("walnut", "mid-brown walnut"),
                      ("espresso", "very dark brown wood"), ordered=True, axis="light -> dark", level="room"),
    "metal_finish": spec(("matte_black", "matte black metal"), ("brass", "polished brass"), ("chrome", "shiny chrome"),
                         ("brushed_steel", "brushed stainless steel"), ("aged_bronze", "dark aged bronze"),
                         level="room"),
    "ornament": spec(("plain", "flat surfaces, no decoration"), ("simple", "thin edge details, tapered legs"),
                     ("detailed", "panel mouldings, turned legs, piping"),
                     ("ornate", "carved curves, tufting, decorative mouldings"),
                     ordered=True, axis="plain -> ornate", level="room"),
    "edge": spec(("crisp", "sharp square edges"), ("soft", "slightly rounded edges"),
                 ("rounded", "fully rounded, curvy shapes"), ordered=True, axis="sharp -> round", level="room",
                 note="3 values"),
}


def constrain_tokens(room: str, plan: dict) -> dict:
    return {k: tuple(ps.values) for k, ps in TOKENS.items()}


def part_restrict(room: str, plan: dict, part: str) -> dict:
    return {}


def default_tokens(P=None) -> dict:
    fin = getattr(P, "finish", None) or {}
    return {k: (fin[k] if fin.get(k) in ps.values else ps.dflt) for k, ps in TOKENS.items()}


def resolve_tokens(room: str, plan: dict, P=None, choices: dict | None = None) -> dict:
    base = default_tokens(P)
    ch = dict((choices or {}).get("room", {}))
    bad = [k for k in ch if k not in TOKENS or ch[k] not in TOKENS[k].values]
    if bad:
        raise ValueError(f"unknown room token or value in proc_choices['room']: {bad}")
    return {k: ch.get(k, base[k]) for k in TOKENS}
