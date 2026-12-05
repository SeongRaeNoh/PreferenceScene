from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from .geometry import OBB


def camera_rays(cam, w: int = 64, h: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    h = h if h is not None else max(1, round(w * cam.height / cam.width))
    R = np.asarray(cam.rotation, dtype=np.float64)
    right, up, fwd = R[:, 0], R[:, 1], -R[:, 2]
    aspect = cam.height / cam.width
    xs = (np.arange(w) + 0.5) / w - 0.5
    ys = ((np.arange(h) + 0.5) / h - 0.5) * aspect
    X, Y = np.meshgrid(xs + cam.shift[0], -(ys) + cam.shift[1])
    loc = np.asarray(cam.location, dtype=np.float64)
    if cam.ortho_scale is not None:
        o = loc[None, :] + (X.reshape(-1, 1) * right + Y.reshape(-1, 1) * up) * cam.ortho_scale
        d = np.broadcast_to(fwd, o.shape).copy()
    else:
        k = cam.sensor_mm / cam.lens_mm
        d = fwd[None, :] + (X.reshape(-1, 1) * right + Y.reshape(-1, 1) * up) * k
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        o = np.broadcast_to(loc, d.shape).copy()
    return o, d


def ray_box_t(o: np.ndarray, d: np.ndarray, boxes: Sequence[OBB], inside_hits: bool = False) -> np.ndarray:
    if not boxes:
        return np.full((0, len(o)), np.inf)
    C = np.array([b.centre for b in boxes])
    Hh = np.array([b.half for b in boxes])
    cy, sy = np.cos([b.yaw for b in boxes]), np.sin([b.yaw for b in boxes])

    ox = o[None, :, 0] - C[:, None, 0]
    oy = o[None, :, 1] - C[:, None, 1]
    oz = o[None, :, 2] - C[:, None, 2]
    lox = cy[:, None] * ox + sy[:, None] * oy
    loy = -sy[:, None] * ox + cy[:, None] * oy
    ldx = cy[:, None] * d[None, :, 0] + sy[:, None] * d[None, :, 1]
    ldy = -sy[:, None] * d[None, :, 0] + cy[:, None] * d[None, :, 1]
    ldz = np.broadcast_to(d[None, :, 2], lox.shape)
    tmin = np.zeros_like(lox)
    tmax = np.full_like(lox, np.inf)
    with np.errstate(divide="ignore", invalid="ignore"):
        for lo, ld, hh in ((lox, ldx, Hh[:, 0:1]), (loy, ldy, Hh[:, 1:2]), (oz, ldz, Hh[:, 2:3])):
            inv = 1.0 / np.where(np.abs(ld) < 1e-12, 1e-12, ld)
            t1 = (-hh - lo) * inv
            t2 = (hh - lo) * inv
            tmin = np.maximum(tmin, np.minimum(t1, t2))
            tmax = np.minimum(tmax, np.maximum(t1, t2))
    hit = tmax >= tmin
    inside = (np.abs(lox) <= Hh[:, 0:1]) & (np.abs(loy) <= Hh[:, 1:2]) & (np.abs(oz) <= Hh[:, 2:3])
    if inside_hits:
        return np.where(inside, 0.0, np.where(hit, tmin, np.inf))
    return np.where(hit & ~inside, tmin, np.inf)


def raycast(cam, boxes: Sequence[OBB], w: int = 64, inside_hits: bool = False) -> tuple[np.ndarray, np.ndarray]:
    o, d = camera_rays(cam, w)
    h = len(o) // w
    t = ray_box_t(o, d, boxes, inside_hits)
    if len(boxes) == 0:
        return np.full((h, w), -1), np.full((h, w), np.inf)
    idx = np.argmin(t, axis=0)
    depth = t[idx, np.arange(t.shape[1])]
    idx = np.where(np.isfinite(depth), idx, -1)
    return idx.reshape(h, w), depth.reshape(h, w)


def visible_fraction(cam, target: OBB, occluders: Sequence[OBB], w: int = 64) -> tuple[float, float]:
    o, d = camera_rays(cam, w)
    t_all = ray_box_t(o, d, [target, *occluders])
    alone = np.isfinite(t_all[0])
    n_alone = int(alone.sum())
    if n_alone == 0:
        return 0.0, 0.0
    nearest = np.argmin(t_all, axis=0)
    vis = alone & (nearest == 0)
    return float(vis.sum()) / n_alone, n_alone / len(o)


def near_coverage(cam, boxes: Sequence[OBB], max_depth: float, w: int = 48) -> float:
    _, depth = raycast(cam, boxes, w, inside_hits=True)
    return float(np.mean(depth < max_depth))


def focus_stats(cam, target: OBB, occluders: Sequence[OBB], near_depth: float, near_prefix: str = "wall:",
                w: int = 64) -> tuple[float, float, float]:
    o, d = camera_rays(cam, w)
    boxes = [target, *occluders]
    t_all = ray_box_t(o, d, boxes)
    alone = np.isfinite(t_all[0])
    n_alone = int(alone.sum())
    nearest = np.argmin(t_all, axis=0)
    depth = t_all[nearest, np.arange(t_all.shape[1])]
    is_near = np.array([b.key.startswith(near_prefix) for b in boxes])
    near_share = float(np.mean(is_near[nearest] & (depth < near_depth)))
    if n_alone == 0:
        return 0.0, 0.0, near_share
    vis = alone & (nearest == 0)
    return float(vis.sum()) / n_alone, n_alone / len(o), near_share


def shares(cam, boxes: Sequence[OBB], w: int = 64) -> dict[str, float]:
    idx, _ = raycast(cam, boxes, w)
    n = idx.size
    out: dict[str, float] = {}
    for i, b in enumerate(boxes):
        c = int((idx == i).sum())
        if c:
            out[b.key] = out.get(b.key, 0.0) + c / n
    return out
