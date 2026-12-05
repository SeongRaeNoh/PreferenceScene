from __future__ import annotations

import json
import os
import re

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "css4_colours_v1.json")
with open(TABLE) as _fh:
    _T = json.load(_fh)
_NAMES: list[str] = list(_T["names"])
_HEX: list[str] = [h.lower() for h in _T["hex"]]
_BY_NAME = {n: h for n, h in zip(_NAMES, _HEX)}


def _key(name: str) -> str:
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def _rgb(hex_: str) -> tuple[float, float, float]:
    s = str(hex_).strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6 or any(c not in "0123456789abcdefABCDEF" for c in s):
        raise ValueError(f"not a hex colour: {hex_!r}")
    return tuple(int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def lab(hex_: str) -> tuple[float, float, float]:
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in _rgb(hex_)]
    r, g, b = lin
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = (0.2126729 * r + 0.7151522 * g + 0.0721750 * b) / 1.00000
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    f = [t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29 for t in (x, y, z)]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


_LAB = [lab(h) for h in _HEX]


def names() -> list[str]:
    return list(_NAMES)


def name(hex: str) -> str:
    L = lab(hex)
    return _NAMES[min(range(len(_NAMES)), key=lambda i: (sum((a - b) ** 2 for a, b in zip(L, _LAB[i])), i))]


def to_hex(name: str) -> str | None:
    return _BY_NAME.get(_key(name))


def named(text: str) -> list[str]:
    s = str(text or "")
    w = re.findall(r"[a-z]+", s.lower())
    cand = set(w) | {a + b for a, b in zip(w, w[1:])} | {a + b + c for a, b, c in zip(w, w[1:], w[2:])}
    out = sorted({n for n in _NAMES if _key(n) in cand})
    if re.search(r"#[0-9a-fA-F]{6}(?![0-9a-fA-F])", s):
        out.append("#")
    return out
