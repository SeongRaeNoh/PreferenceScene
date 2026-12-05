from __future__ import annotations

import gzip
import json
import os
import threading
from difflib import SequenceMatcher

from . import _encoder, _features, colours

CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "catalog_v1.json.gz")
_LOCK = threading.Lock()
_CAT: dict | None = None


def _catalog() -> dict:
    global _CAT
    if _CAT is None:
        with _LOCK:
            if _CAT is None:
                with gzip.open(CATALOG, "rt") as fh:
                    mats = json.load(fh)["materials"]
                _CAT = {m["id"]: {"name": m.get("name") or m["id"], "tags": list(m.get("tags") or []),
                                  "surface_use": m["surface_use"], "uses": tuple(m["surface_use"].split("/")),
                                  "family": m.get("family") or _family_of(m["id"])}
                        for m in mats}
    return _CAT


def _family_of(acg: str) -> str:
    s = acg[len("acg:"):] if acg.startswith("acg:") else acg
    n = 0
    while n < len(s) and s[n].isalpha():
        n += 1
    return s[:n]


def set_catalog_for_test(cat: dict | None) -> None:
    global _CAT
    with _LOCK:
        _CAT = None if cat is None else {
            a: {"name": m["name"], "tags": list(m["tags"]), "surface_use": m["surface_use"],
                "uses": tuple(m["surface_use"].split("/")), "family": m.get("family") or _family_of(a)}
            for a, m in cat.items()}


def uses() -> list[str]:
    return sorted({u for m in _catalog().values() for u in m["uses"]})


def families(use: str | None = None) -> list[str]:
    return sorted({m["family"] for m in _catalog().values() if use is None or use in m["uses"]})


def surfaces(query: str, use: str | None, k: int = 5, families: tuple | None = None) -> list[dict]:
    F, cat = _features.get(), _catalog()
    if use is not None and use not in uses():
        raise ValueError(f"unknown surface use {use!r}; catalogue uses {uses()}")
    q = str(query).strip()
    fam = None if families is None else set(families)
    rows = [i for i, a in enumerate(F["acg_ids"]) if a in cat and (use is None or use in cat[a]["uses"])
            and (fam is None or cat[a]["family"] in fam)]
    if k <= 0 or not rows:
        return []
    qc = _encoder.encode("clip", [q])[0]
    clip = F["acg_clip"][rows] @ qc
    res = []
    for j, i in enumerate(rows):
        a = F["acg_ids"][i]
        s = SequenceMatcher(None, q, a[len("acg:"):]).ratio()
        res.append((round(float(clip[j]) + s, 4), a, float(clip[j]), s))
    res.sort(key=lambda r: (-r[0], r[1]))
    return [{"acg": a, "score": sc, "name": cat[a]["name"], "tags": list(cat[a]["tags"]), "clip": round(c, 4),
             "string": round(s, 4)} for sc, a, c, s in res[:k]]


def surfaces_clip(query: str, use: str | None, k: int = 5, families: tuple | None = None) -> list[dict]:
    F, cat = _features.get(), _catalog()
    if use is not None and use not in uses():
        raise ValueError(f"unknown surface use {use!r}; catalogue uses {uses()}")
    fam = None if families is None else set(families)
    rows = [i for i, a in enumerate(F["acg_ids"]) if a in cat and (use is None or use in cat[a]["uses"])
            and (fam is None or cat[a]["family"] in fam)]
    if k <= 0 or not rows:
        return []
    qc = _encoder.encode("clip", [str(query).strip()])[0]
    clip = F["acg_clip"][rows] @ qc
    res = sorted(((round(float(clip[j]), 4), F["acg_ids"][i]) for j, i in enumerate(rows)), key=lambda r: (-r[0], r[1]))
    return [{"acg": a, "score": sc, "name": cat[a]["name"], "tags": list(cat[a]["tags"]), "clip": sc, "string": None}
            for sc, a in res[:k]]


def colour(query: str) -> str:
    F = _features.get()
    names = colours.names()
    if F["colour_names"] != names:
        raise RuntimeError("colour features and colours table list different names")
    qc = _encoder.encode("clip", [str(query).strip()])[0]
    sim = F["colour_clip"] @ qc
    best = max(range(len(names)), key=lambda i: (round(float(sim[i]), 6), -i))
    return colours.to_hex(names[best])
