from __future__ import annotations

import copy
import json
import math
from pathlib import Path

VERSION = "bg-t2s-1"
T2S_BACKDROP = (6.0, 6.0, 6.0)
_TABLE = Path(__file__).with_name("backdrop_wb_table.json")
_wp: dict | None = None


def whitepoint(K: float | None, tint: float | None = 0.0) -> tuple[float, float, float]:
    global _wp
    if not K:
        return (1.0, 1.0, 1.0)
    if tint:
        raise ValueError(f"wb_cam_tint {tint!r}: the table holds tint 0 only (run scripts/s4/wb_measure_blender.py)")
    if _wp is None:
        _wp = json.loads(_TABLE.read_text())["whitepoint"]
    k = str(int(K))
    if float(K) != int(K) or k not in _wp:
        raise ValueError(f"wb_cam_K {K!r} is not in {_TABLE.name} (1500..12000 K, 10 K steps)")
    return tuple(float(v) for v in _wp[k])


def backdrop_for(post: dict) -> list[float]:
    ev = float(post.get("exposure_ev") or 0.0)
    w = whitepoint(post.get("wb_cam_K"), post.get("wb_cam_tint"))
    return [round(2.0 ** -ev * T2S_BACKDROP[i] * w[i], 6) for i in range(3)]


def unify(scene: dict) -> dict:
    post = scene.get("post")
    if not post:
        return scene
    if any((v or {}).get("post") for v in (scene.get("view_override") or {}).values()):
        raise ValueError("view_override with its own post: not handled by backdrop.unify")
    if post.get("wb_K"):
        raise ValueError("post wb_K (PNG white balance of realizer v4/v6): not handled by backdrop.unify")
    sc = copy.deepcopy(scene)
    sc["post"]["backdrop_rgb"] = backdrop_for(post)
    sc.setdefault("meta", {})["backdrop"] = VERSION
    return sc


def is_unified(scene: dict) -> bool:
    post = scene.get("post")
    if not post:
        return True
    bd = post.get("backdrop_rgb")
    return bool(bd) and all(math.isclose(a, b, rel_tol=1e-5) for a, b in zip(bd, backdrop_for(post)))
