from __future__ import annotations

import copy
import math
import os
import re

from . import colours as C
from . import spec as S

DARK = ("dark", "deep")
LIGHT = ("light", "pale")
DARKER = ("darker", "deeper")
LIGHTER = ("lighter", "paler", "brighter")
SHIFT = 0.4
MOD_WINDOW = 3
GREY_S = 0.2
HUE_DEG = 60.0
DARK_L = 25.0
DARK_DL = 10.0
QUANT = {"a few": 3, "few": 3, "several": 4, "a couple of": 2, "a pair of": 2, "pair of": 2, "two": 2, "three": 3,
         "four": 4, "many": 6, "lots of": 6, "plenty of": 6}
MAT_NOUNS = ("brick", "bricks", "stone", "wood", "timber", "concrete", "marble", "tile", "tiles", "plaster",
             "cork")
INTENSE = ("much", "far", "hard", "very", "significantly", "considerably", "lot", "way")
REJECT = ("rather than", "instead of", "not", "currently", "too")


def flag(name: str) -> bool:
    return os.environ.get(f"PS2_DRW_{name}") == "1"


def _rgb(h):
    s = h.lstrip("#")
    return [int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def _hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02x}" for v in rgb)


def mix(a: str, b: str, t: float) -> str:
    return _hex([x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b))])


def shift(h: str, n: int) -> str:
    for _ in range(abs(n)):
        h = mix(h, "#000000" if n > 0 else "#ffffff", SHIFT)
    return h


def lch(h):
    L, a, b = C.lab(h)
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360.0


def grey(h) -> bool:
    L, c, _ = lch(h)
    return c < GREY_S * max(L, 1.0)


def agree(hex_: str, named: str) -> bool:
    if grey(named):
        return grey(hex_)
    if grey(hex_):
        return True
    d = abs(lch(hex_)[2] - lch(named)[2]) % 360.0
    return min(d, 360.0 - d) <= HUE_DEG


_NAMES = None


def _names():
    global _NAMES
    if _NAMES is None:
        _NAMES = {C._key(n) for n in C.names()}
    return _NAMES


def _lighten_name(base: str, n: int) -> str:
    h = C.to_hex(base)
    j = C.to_hex(("dark" if n > 0 else "light") + base)
    if j and (lch(j)[0] < lch(h)[0]) == (n > 0):
        return j
    return shift(h, n)


def text_colours(text: str) -> list[dict]:
    w = re.findall(r"[a-z]+", str(text or "").lower())
    nm, out, i = _names(), [], 0
    while i < len(w):
        hit = next((("".join(w[i:i + n]), n) for n in (3, 2, 1)
                    if i + n <= len(w) and w[i] not in DARK + LIGHT and "".join(w[i:i + n]) in nm), None)
        if hit is None and w[i].endswith("ish") and w[i][:-3] in nm:
            nxt = next((("".join(w[i + 1:i + 1 + n]), n) for n in (3, 2, 1)
                        if i + 1 + n <= len(w) and "".join(w[i + 1:i + 1 + n]) in nm), None)
            if nxt:
                out.append({"name": f"{w[i]} {nxt[0]}", "base": nxt[0], "pos": i, "end": i + 1 + nxt[1],
                            "hex": mix(C.to_hex(nxt[0]), C.to_hex(w[i][:-3]), 0.5), "ish": True})
                i += 1 + nxt[1]
                continue
        if hit is None:
            i += 1
            continue
        out.append({"name": hit[0], "base": hit[0], "pos": i, "end": i + hit[1], "hex": C.to_hex(hit[0])})
        i += hit[1]
    for k, o in enumerate(out):
        prev_end = out[k - 1]["end"] if k else 0
        win = w[max(prev_end, o["pos"] - MOD_WINDOW):o["pos"]]
        n = max(-1, min(1, sum(x in DARK for x in win) - sum(x in LIGHT for x in win)))
        if n:
            o["hex"] = shift(o["hex"], n) if o.get("ish") else _lighten_name(o["base"], n)
            o["name"] = ("dark " if n > 0 else "light ") + o["name"]
    return [{"name": o["name"], "hex": o["hex"], "base": o["base"]} for o in out]


def cname(s) -> list[dict]:
    if s.cls != "paint" or s.neutral or s.voice is not None or not s.colours:
        return []
    named = text_colours(f"{s.label}. {s.look}")
    if not named:
        return []
    first = named[0]
    first = next((n for n in named if n["base"] == first["base"] and n["name"] != n["base"]), first)
    tr = []
    for f, h in list(s.colours.items()):
        if not h or any(agree(h, n["hex"]) for n in named):
            continue
        s.colours[f] = first["hex"]
        tr.append({"rule": "cname", "attr": s.attr, "field": f, "old": h, "new": first["hex"], "name": first["name"]})
    return tr


def cdark(s) -> list[dict]:
    if s.cls != "paint" or s.neutral or s.voice is not None or not s.colours:
        return []
    named = [n for n in text_colours(f"{s.label}. {s.look}") if not grey(n["hex"])]
    tr = []
    for f, h in list(s.colours.items()):
        if not h or lch(h)[0] >= DARK_L or grey(h):
            continue
        n = next((n for n in named if agree(h, n["hex"]) and lch(n["hex"])[0] > lch(h)[0] + DARK_DL), None)
        if n is None:
            continue
        s.colours[f] = n["hex"]
        tr.append({"rule": "cdark", "attr": s.attr, "field": f, "old": h, "new": n["hex"], "name": n["name"]})
    return tr


def wanted(text: str) -> str:
    t = " " + str(text or "").lower().replace("’", "'") + " "
    t = re.sub(r"\breplace\b[^,;.]*?\bwith\b", " ", t)
    for k in REJECT:
        t = re.sub(r"\b" + re.escape(k) + r"\b[^,;.]*", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _comparative(clause: str) -> int:
    w = re.findall(r"[a-z]+", clause)
    n = max(-1, min(1, sum(x in DARKER for x in w) - sum(x in LIGHTER for x in w)))
    if n and flag("VSTRONG") and any(x in INTENSE for x in w):
        n *= 2
    return n


def _quantity(clause: str) -> int | None:
    for k in sorted(QUANT, key=len, reverse=True):
        if re.search(r"\b" + re.escape(k) + r"\b", clause):
            return QUANT[k]
    return None


def _mat_mean(acg: str | None) -> str | None:
    if not acg:
        return None
    from .. import core
    m = core.catalog()["mat_by_id"].get(acg) or {}
    return _hex(m["mean_srgb"]) if m.get("mean_srgb") else None


def voice(s) -> list[dict]:
    if s.neutral or s.voice is None:
        return []
    clause = wanted((s.look or "").strip() or s.label)
    named = text_colours(clause)
    sh = _comparative(clause)
    tr = []
    for f, h in list(s.colours.items()):
        sf = s.surfaces.get(f) if isinstance(s.surfaces.get(f), dict) else None
        if named:
            new, why = named[0]["hex"], f"named {named[0]['name']}"
        else:
            mat = sf is not None and sf.get("acg") and (s.cls != "wall_finish" or
                                                        sf.get("cover") in ("material", "relief", "panels"))
            base = _mat_mean(sf["acg"]) if mat else (S.NEUTRAL_HEX["paint"] if s.cls == "paint" else None)
            if base is None:
                s.colours.pop(f)
                if sf is not None:
                    sf["tint"] = None
                tr.append({"rule": "voice", "attr": s.attr, "field": f, "old": h, "new": None, "why": "no colour named"})
                continue
            new, why = shift(base, sh), f"no colour named; base {base}, shift {sh}"
        s.colours[f] = new
        if sf is not None and sf.get("tint") is not None:
            sf["tint"] = new if (named or sh) else None
        tr.append({"rule": "voice", "attr": s.attr, "field": f, "old": h, "new": new, "why": why})
    if flag("VWALL") and s.cls == "wall_finish":
        tr += _vwall(s, clause)
    q = _quantity(clause)
    if q is not None and len({o.type for o in s.objects}) == 1:
        for o in s.objects:
            if o.count != q:
                tr.append({"rule": "voice_count", "attr": s.attr, "type": o.type, "old": o.count, "new": q})
                o.count = q
    return tr


def _vwall(s, clause: str) -> list[dict]:
    out = []
    for f, sf in s.surfaces.items():
        if not isinstance(sf, dict) or sf.get("cover") != "paint" or s.colours.get(f):
            continue
        w = re.findall(r"[a-z]+", clause)
        i = next((i for i, x in enumerate(w) if x in MAT_NOUNS), None)
        if i is None:
            continue
        q = " ".join(w[max(0, i - 2):i + 1])
        from . import materials as M
        hits = M.surfaces(q, None, k=1)
        if not hits:
            continue
        sf.update(acg=hits[0]["acg"], cover="material", tint=None, pattern=None)
        out.append({"rule": "vwall", "attr": s.attr, "field": f, "query": q, "acg": hits[0]["acg"]})
    return out


def apply(specs: dict) -> list[dict]:
    tr = []
    for s in specs.values():
        s.colours, s.surfaces = copy.deepcopy(s.colours), copy.deepcopy(s.surfaces)
        s.objects = [copy.copy(o) for o in s.objects]
        if flag("CNAME"):
            tr += cname(s)
        if flag("CDARK"):
            tr += cdark(s)
        if flag("VOICE"):
            tr += voice(s)
    return tr
