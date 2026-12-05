from __future__ import annotations

import math

import numpy as np

from .mesh import MeshBuilder, Rx, T

TILT = math.radians(14)

def pillow_mesh(pw, ph, pt, n=8, p=4.0):
    u = np.linspace(-1, 1, n + 1)
    U, Vv = np.meshgrid(u, u, indexing="ij")
    th = 0.5 * pt * np.sqrt(np.clip(1 - np.abs(U) ** p, 0, 1)) * np.sqrt(np.clip(1 - np.abs(Vv) ** p, 0, 1))
    x, z = U * pw / 2, Vv * ph / 2
    front = np.stack([x, -th, z], -1).reshape(-1, 3)
    back = np.stack([x, th, z], -1).reshape(-1, 3)
    V = np.vstack([front, back])
    m = (n + 1) ** 2
    F = []
    for i in range(n):
        for j in range(n):
            a, b, c, d = i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1
            F.append([a, b, c, d])
            F.append([m + d, m + c, m + b, m + a])
    return V, F


def pillow_fit(pw, avail, tilt=TILT):
    ph = min(pw, 0.5)
    for _ in range(40):
        pt = min(0.15, 0.4 * ph)
        V, _ = pillow_mesh(pw, ph, pt, n=6)
        z = V @ Rx(-tilt)[:3, :3].T
        if z[:, 2].max() - z[:, 2].min() <= avail or ph < 0.05:
            return ph, pt
        ph *= 0.95
    return ph, min(0.15, 0.4 * ph)


class Surface:

    def __init__(self):
        self.items = []

    def add(self, cx, cy, sx, sy, top, crown=0.0, r=0.0):
        self.items.append((cx, cy, sx / 2, sy / 2, top, crown, r))

    def z(self, x, y):
        out = np.full(np.shape(x), -np.inf)
        for cx, cy, hx, hy, top, crown, r in self.items:
            dx, dy = np.abs(x - cx), np.abs(y - cy)
            inside = (dx <= hx) & (dy <= hy)
            f = np.clip(1 - (dx / hx) ** 2, 0, 1) * np.clip(1 - (dy / hy) ** 2, 0, 1)
            ex = np.maximum(0, dx - (hx - r))
            ey = np.maximum(0, dy - (hy - r))
            dd = np.minimum(np.sqrt(ex ** 2 + ey ** 2), r)
            drop = (r - np.sqrt(np.maximum(r * r - dd * dd, 0))) if r > 0 else 0.0
            zz = top - crown + crown * f - drop
            out = np.where(inside, np.maximum(out, zz), out)
        return out


SINK = 0.0008


def put_pillow(mb, x, pw, ph, pt, y_back, surf: Surface, role, part, tilt=TILT, z_top=None, z_cap=None,
               y_min=None):
    V, F = pillow_mesh(pw, ph, pt)
    R = Rx(-tilt)[:3, :3]
    V = V @ R.T
    if y_min is not None:
        depth = V[:, 1].max() - V[:, 1].min()
        room = y_back - y_min
        if depth > room:
            f = max(0.3, room / depth)
            V, F = pillow_mesh(pw, ph * f, pt * f)
            V = V @ R.T
    V[:, 0] += x
    V[:, 1] += y_back - V[:, 1].max()
    zs = surf.z(V[:, 0], V[:, 1])
    ok = np.isfinite(zs)
    lift = float(np.max(zs[ok] - V[ok, 2])) - SINK if ok.any() else -float(V[:, 2].min())
    V[:, 2] += lift
    if z_cap is not None and V[:, 2].max() > z_cap:
        z_top = z_cap
    if z_top is not None:
        z0 = V[:, 2].min()
        V[:, 2] = z0 + (V[:, 2] - z0) * (z_top - z0) / (V[:, 2].max() - z0)
    with mb.in_part(part):
        mb.emit(V, F, role, smooth=True)
    return float(V[:, 1].min())
