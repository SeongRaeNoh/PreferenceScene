from __future__ import annotations

ROLES = ("frame", "leg", "top", "front", "handle", "metal", "uph", "pillow", "piping", "bedding", "throw", "cane",
         "glass", "mirror", "stone", "shade", "emit", "fabric", "pattern", "gap",
         "linen", "ceramic", "tile")

MAT_KEYS = {"rgb", "rough", "metal", "emit", "emit_rgb", "trans", "acg", "tile", "tint", "mul", "pat", "res"}
PATTERN_KINDS = ("stripes", "checker", "diamond", "dots", "herringbone", "mosaic", "encaustic", "foam", "mural",
                 "fresco", "grid", "weave",
                 "botanical",
                 "swatch",
                 "damask")


WOOD_TONE = {"bleached": ("acg:Wood050", "#ede5d5"), "light_oak": ("acg:Wood050", None),
             "honey": ("acg:Wood092", None), "walnut": ("acg:Wood092", "#54402f"),
             "espresso": ("acg:Wood051", None)}
WOOD_ROUGH = 0.55


METAL_KIND = {"matte_black": "black", "brass": "brass", "chrome": "chrome", "brushed_steel": "steel"}
AGED_BRONZE = {"rgb": [0.33, 0.22, 0.13], "metal": 1.0, "rough": 0.45}

GAP = {"rgb": [0.02, 0.02, 0.02], "rough": 0.9}


def glb_name(cat: str, role: str) -> str:
    return f"pl_{cat}_{role}"


def _rgb(h):
    from ...build import rgb
    return rgb(h)


def wood(P, M, tone: str, tile=1.2, wash=True) -> dict:
    aid, mul = WOOD_TONE[tone]
    d = {"acg": aid, "tile": [tile, tile], "rough": WOOD_ROUGH}
    if mul:
        d["mul"] = _rgb(mul)
    t = P.wash_tint() if (wash and P is not None and hasattr(P, "wash_tint")) else None
    if t:
        d["tint"] = t
    return d


def metal(M, finish: str) -> dict:
    if finish == "aged_bronze":
        return dict(AGED_BRONZE)
    return dict(M.metal(METAL_KIND[finish]))


def uph(P, M, tile=0.5) -> dict:
    return M.fabric(P.acc[0], tile=tile)


def pillow(P, M, tile=0.5) -> dict:
    return M.fabric(P.acc[2] if len(P.acc) > 2 else P.acc[0], tile=tile)


def fabric(M, hex_colour: str, kind=None, tile=0.5) -> dict:
    return M.fabric(hex_colour, kind=kind, tile=tile)


def paint(M, hex_colour: str, rough=0.6) -> dict:
    return M.paint(hex_colour, rough)


def gloss(M, hex_colour: str) -> dict:
    return M.gloss(hex_colour)


def glass(M, tint="#f0f4f5") -> dict:
    return M.glass(tint)


def mirror(M) -> dict:
    return M.mirror()


def ceramic(M, hex_colour="#f6f6f4") -> dict:
    return M.ceramic(hex_colour)


def emit(M, K=2700, s=8.0) -> dict:
    return M.emit(K, s)


def acg(M, aid: str, tile=1.0, tint=None, rough=None, mul=None) -> dict:
    d = M.acg(aid, tile, tint, rough)
    if mul:
        d["mul"] = _rgb(mul) if isinstance(mul, str) else list(mul)
    return d


def cane(P, M, tile=0.25) -> dict:
    aid = (getattr(P, "kit", {}) or {}).get("cane", "acg:Wicker013")
    return {"acg": aid, "tile": [tile, tile], "rough": 0.6}


def gap() -> dict:
    return dict(GAP)


def pattern(kind: str, cols, tile=(0.5, 0.5), res=None, rough=0.8) -> dict:
    if kind not in PATTERN_KINDS:
        raise ValueError(f"pattern kind {kind!r} not in {PATTERN_KINDS}")
    cc = [_rgb(c) if isinstance(c, str) else list(c) for c in cols]
    d = {"pat": {"kind": kind, "cols": cc, "tile": list(tile)}, "tile": list(tile), "rough": rough}
    if res:
        d["res"] = int(res)
    return d


def swatch_uv(k: int, n: int) -> tuple:
    return ((k % n + 0.5) / n, 0.5)


def check_mats(mats: dict, catalog_ids=None) -> list:
    errs = []
    for role, md in mats.items():
        if role not in ROLES:
            errs.append(f"unknown role {role!r}")
        if not isinstance(md, dict):
            errs.append(f"{role}: material is not a dict")
            continue
        extra = set(md) - MAT_KEYS
        if extra:
            errs.append(f"{role}: unknown keys {sorted(extra)}")
        if "acg" in md and catalog_ids is not None and md["acg"] not in catalog_ids:
            errs.append(f"{role}: acg id {md['acg']} not shipped")
        if "pat" in md and (md["pat"] or {}).get("kind") not in PATTERN_KINDS:
            errs.append(f"{role}: pattern kind {(md['pat'] or {}).get('kind')!r}")
    return errs
