from __future__ import annotations

import math

import numpy as np


SHADE_KEYS = {("kitchen", "pendant"): ("e",), ("waiting_room", "pendant"): ("e",),
              ("bathroom", "sconce"): ("e",), ("kitchen", "sconce"): ("e",), ("waiting_room", "sconce"): ("e",)}


def _is_shade_key(room, base, key):
    sk = SHADE_KEYS.get((room, base))
    if sk is not None:
        return key in sk
    return key.startswith("s") or key == "g"


def _uv_sphere_area(r, sc, u=16, v=10):
    th = np.linspace(0, math.pi, v + 1)
    ph = np.arange(u) * 2 * math.pi / u
    P = np.stack([np.sin(th)[:, None] * np.cos(ph)[None], np.sin(th)[:, None] * np.sin(ph)[None],
                  np.repeat(np.cos(th)[:, None], u, 1)], -1) * r * np.asarray(sc, float)
    a = 0.0
    for i in range(v):
        for j in range(u):
            j1 = (j + 1) % u
            p00, p01, p10, p11 = P[i, j], P[i, j1], P[i + 1, j], P[i + 1, j1]
            a += 0.5 * np.linalg.norm(np.cross(p01 - p00, p11 - p00)) + 0.5 * np.linalg.norm(np.cross(p11 - p00, p10 - p00))
    return float(a)


def _cyl_area(r1, r2, h, n):
    s = math.sin(math.pi / n)
    cap = lambda r: 0.5 * n * r * r * math.sin(2 * math.pi / n)
    slant = math.hypot(h, (r1 - r2) * math.cos(math.pi / n))
    return cap(r1) + cap(r2) + n * (r1 + r2) * s * slant


def part_area(p) -> float:
    k = p["p"]
    if k in ("box", "rbox"):
        a, b, c = (float(x) for x in p["s"])
        return 2 * (a * b + b * c + c * a)
    if k == "cyl":
        r1 = float(p["r"])
        r2 = float(p["r2"]) if p.get("r2") is not None else r1
        return _cyl_area(r1, r2, float(p["h"]), int(p.get("n", 24)))
    if k == "sph":
        u, v = (32, 18) if p.get("sm") else (16, 10)
        return _uv_sphere_area(float(p["r"]), p.get("sc", (1, 1, 1)), u, v)
    raise ValueError(f"no area rule for kit primitive {k!r}")


def kit_groups(kit: dict | None, room: str = "", base: str = "") -> dict:
    out = {"shade": [0.0, np.zeros(3)], "bulb": [0.0, np.zeros(3)]}
    if not kit or not isinstance(kit.get("proc"), dict):
        return {g: (0.0, None) for g in out}
    mats = kit["proc"].get("mats") or {}
    for p in kit["proc"].get("parts") or []:
        m = mats.get(p.get("m")) or {}
        s = float(m.get("emit") or 0.0)
        if s <= 0:
            continue
        g = "shade" if _is_shade_key(room, base, p["m"]) else "bulb"
        pw = part_area(p) * s
        out[g][0] += pw
        out[g][1] = out[g][1] + pw * np.asarray(m.get("emit_rgb") or m.get("rgb") or [1, 1, 1], float)
    return {g: (float(v[0]), [round(float(c), 4) for c in v[1] / v[0]] if v[0] > 0 else None)
            for g, v in out.items()}


def kit_power(kit, room="", base="") -> float:
    g = kit_groups(kit, room, base)
    return g["shade"][0] + g["bulb"][0]


def mesh_power(md, mats) -> float:
    from ..core.checks import light_power
    return sum(light_power(md, mats, role=r) for r in md.roles if float((mats.get(r) or {}).get("emit") or 0) > 0)
