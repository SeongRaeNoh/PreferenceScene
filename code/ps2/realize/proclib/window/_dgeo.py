from __future__ import annotations

import copy
import math

import numpy as np

from ..core.mesh import MeshBuilder, Ry, T


def drape(mb: MeshBuilder, prof, zs, thick, role, part=None, caps=True):
    zs = list(zs)
    rings, n = [], None
    for z in zs:
        p = np.asarray(prof(z), float)
        n = len(p)
        d = np.gradient(p, axis=0)
        nrm = np.c_[-d[:, 1], d[:, 0]]
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        nrm *= np.where(nrm[:, 1:2] < 0, -1.0, 1.0)
        q = p + thick * nrm
        loop = np.vstack([p, q[::-1]])
        rings.append(np.c_[loop, np.full(len(loop), z)])

    lp = rings[0][:, :2]
    if np.sum(lp[:, 0] * np.roll(lp[:, 1], -1) - np.roll(lp[:, 0], -1) * lp[:, 1]) < 0:
        rings = [r[::-1].copy() for r in rings]
    m = 2 * n
    mb.loft(rings, role, closed=True, caps=False, smooth=True, part=part)
    if caps:
        strip = [[i, i + 1, m - 2 - i, m - 1 - i] for i in range(n - 1)]
        mb.emit(rings[-1], strip, role, part=part)
        mb.emit(rings[0], [f[::-1] for f in strip], role, part=part)


def xprism(mb: MeshBuilder, poly_yz, x0, x1, role, part=None, smooth=False):
    pts = np.asarray(poly_yz, float)
    loc = np.c_[-pts[:, 1], pts[:, 0]]
    with mb.at(Ry(math.pi / 2)):
        mb.prism(loc, x0, x1, role, smooth=smooth, part=part)


def bar(mb: MeshBuilder, p0, p1, width, y0, y1, role, part=None):
    (x0, z0), (x1, z1) = p0, p1
    L = math.hypot(x1 - x0, z1 - z0)
    if L < 1e-6:
        return
    a = math.atan2(z1 - z0, x1 - x0)
    with mb.at(T((x0 + x1) / 2, 0, (z0 + z1) / 2) @ Ry(-a)):
        mb.box([-L / 2, y0, -width / 2], [L / 2, y1, width / 2], role, part=part)


def ellipse(n, a, b):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.c_[a * np.cos(t), b * np.sin(t)]


def smooth01(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def clip_segment_rect(p, v, w, h):
    t0, t1 = -1e9, 1e9
    for pi, vi, lo, hi in ((p[0], v[0], -w / 2, w / 2), (p[1], v[1], 0.0, h)):
        if abs(vi) < 1e-12:
            if pi < lo or pi > hi:
                return None
            continue
        a, b = (lo - pi) / vi, (hi - pi) / vi
        t0, t1 = max(t0, min(a, b)), min(t1, max(a, b))
    if t1 - t0 < 1e-6:
        return None
    return (p[0] + t0 * v[0], p[1] + t0 * v[1]), (p[0] + t1 * v[0], p[1] + t1 * v[1])


def kit_mats(slot) -> dict:
    kit = getattr(slot, "kit", None) or {}
    return (kit.get("proc") or {}).get("mats") or {}


def kit_mat(slot, *keys, default=None):
    km = kit_mats(slot)
    for k in keys:
        if isinstance(km.get(k), dict):
            return copy.deepcopy(km[k])
    return copy.deepcopy(default)


def kit_colour(md):
    if not isinstance(md, dict):
        return None
    if md.get("mul"):
        return list(md["mul"])[:3]
    if md.get("rgb"):
        return list(md["rgb"])[:3]
    if md.get("pat") and md["pat"].get("cols"):
        return list(md["pat"]["cols"][0])[:3]
    return None


def kit_colours(slot):
    out = []
    for k, md in kit_mats(slot).items():
        if not isinstance(md, dict):
            continue
        cs = [list(c)[:3] for c in (md.get("pat") or {}).get("cols", [])] or [kit_colour(md)]
        for c in cs:
            if c and all(abs(a - b) > 1e-3 for a, b in [(sum(c), sum(o)) for o in out] or [(1, 0)]):
                out.append([round(float(v), 4) for v in c])
    return out


def shade(c, f):
    c = np.asarray(c, float)
    if f <= 1:
        return [round(float(v), 4) for v in c * f]
    return [round(float(v), 4) for v in 1 - (1 - c) / f]


def kit_part_count(slot) -> int:
    kit = getattr(slot, "kit", None) or {}
    return len((kit.get("proc") or {}).get("parts") or [])


def kit_z(slot) -> float:
    kit = getattr(slot, "kit", None) or {}
    return float(kit.get("z") or 0.0)
