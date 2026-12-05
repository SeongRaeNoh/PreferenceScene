from __future__ import annotations

import functools
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from facet.core.schema import Layout, Pose, SceneSpec, Shell

WALL_T = 0.10
FLOOR_T = 0.10
CEIL_T = 0.08
SKIRT_H, SKIRT_T = 0.08, 0.015
TRIM_W, TRIM_T = 0.07, 0.015
FRAME_W = 0.05
RUG_THICK = 0.012

XY = tuple[float, float]


@dataclass(frozen=True)
class Prism:

    name: str
    polygon: tuple[XY, ...]
    z0: float
    z1: float
    part: str
    group: str
    eid: str | None
    mat: str
    top_mat: str | None = None
    bottom_mat: str | None = None
    side_mats: tuple[str, ...] | None = None

    def to_dict(self) -> dict:
        return {"name": self.name, "polygon": [list(p) for p in self.polygon], "z0": self.z0, "z1": self.z1,
                "part": self.part, "group": self.group, "eid": self.eid, "mat": self.mat, "top_mat": self.top_mat,
                "bottom_mat": self.bottom_mat,
                "side_mats": None if self.side_mats is None else list(self.side_mats)}


@dataclass(frozen=True)
class Wall:

    index: int
    a: XY
    b: XY
    u: XY
    n: XY
    length: float

    def point(self, s: float, t: float = 0.0) -> XY:
        return (self.a[0] + self.u[0] * s + self.n[0] * t, self.a[1] + self.u[1] * s + self.n[1] * t)

    def signed_dist(self, p: Sequence[float]) -> float:
        return (p[0] - self.a[0]) * self.n[0] + (p[1] - self.a[1]) * self.n[1]

    def along(self, p: Sequence[float]) -> float:
        return (p[0] - self.a[0]) * self.u[0] + (p[1] - self.a[1]) * self.u[1]


@dataclass(frozen=True)
class OBB:

    key: str
    centre: tuple[float, float, float]
    half: tuple[float, float, float]
    yaw: float = 0.0
    meta: dict = field(default_factory=dict, compare=False)

    @staticmethod
    def from_pose(key: str, pose: Pose) -> OBB:
        sx, sy, sz = pose.size
        return OBB(key, (pose.x, pose.y, pose.z + sz / 2), (sx / 2, sy / 2, sz / 2), pose.yaw)

    def corners(self) -> np.ndarray:
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        hx, hy, hz = self.half
        out = []
        for dz in (-hz, hz):
            for dx, dy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
                out.append((self.centre[0] + c * dx - s * dy, self.centre[1] + s * dx + c * dy, self.centre[2] + dz))
        return np.asarray(out, dtype=np.float64)


def signed_area(poly: Sequence[XY]) -> float:
    n = len(poly)
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))


def ccw(poly: Sequence[XY]) -> tuple[XY, ...]:
    p = tuple((float(x), float(y)) for x, y in poly)
    return p if signed_area(p) > 0 else tuple(reversed(p))


def point_in_polygon(p: Sequence[float], poly: Sequence[XY]) -> bool:
    x, y = p[0], p[1]
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xin:
                inside = not inside
    return inside


def dist_to_boundary(p: Sequence[float], poly: Sequence[XY]) -> float:
    best = math.inf
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
        best = min(best, math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy))
    return best


def interior_point(poly: Sequence[XY], step: float = 0.1) -> XY:
    return _interior_point_cached(tuple((float(p[0]), float(p[1])) for p in poly), float(step))


@functools.lru_cache(maxsize=1024)
def _interior_point_cached(poly: tuple[XY, ...], step: float) -> XY:
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    best, best_d = (sum(xs) / len(xs), sum(ys) / len(ys)), -1.0
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    for x in np.arange(min(xs) + step / 2, max(xs), step):
        for y in np.arange(min(ys) + step / 2, max(ys), step):
            if not point_in_polygon((x, y), poly):
                continue

            d = dist_to_boundary((x, y), poly) - 1e-3 * math.hypot(x - cx, y - cy)
            if d > best_d:
                best, best_d = (float(x), float(y)), d
    return best


def offset_polygon(poly: Sequence[XY], d: float) -> tuple[XY, ...]:
    n = len(poly)
    out = []
    for i in range(n):
        p0, p1, p2 = poly[i - 1], poly[i], poly[(i + 1) % n]
        e0 = np.subtract(p1, p0) / math.dist(p0, p1)
        e1 = np.subtract(p2, p1) / math.dist(p1, p2)
        n0 = np.array([e0[1], -e0[0]])
        n1 = np.array([e1[1], -e1[0]])

        a = np.array([e0, -e1]).T
        rhs = (n1 - n0) * d
        if abs(np.linalg.det(a)) < 1e-9:
            q = np.asarray(p1) + n0 * d
        else:
            s = np.linalg.solve(a, rhs)[0]
            q = np.asarray(p1) + n0 * d + e0 * s
        out.append((float(q[0]), float(q[1])))
    return tuple(out)


def walls(shell: Shell) -> list[Wall]:
    poly = ccw(shell.polygon)
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        out.append(Wall(i, a, b, u, (u[1], -u[0]), L))
    return out


def is_convex_vertex(ws: Sequence[Wall], i: int) -> bool:
    u0, u1 = ws[i - 1].u, ws[i].u
    return u0[0] * u1[1] - u0[1] * u1[0] > 1e-9


def _rect(w: Wall, s0: float, s1: float, t0: float, t1: float) -> tuple[XY, ...]:
    return ccw([w.point(s0, t0), w.point(s1, t0), w.point(s1, t1), w.point(s0, t1)])


def _wall_piece(w: Wall, g: str, name: str, s0: float, s1: float, z0: float, z1: float, reveals: set[float],
                top: str, bottom: str) -> Prism:
    poly = _rect(w, s0, s1, 0.0, WALL_T)
    roles = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        t, s = w.signed_dist(m), w.along(m)
        if abs(t) < 1e-6:
            roles.append("wall")
        elif abs(t - WALL_T / 2) < 1e-6 and any(abs(s - r) < 1e-6 for r in reveals):
            roles.append("wall")
        else:
            roles.append("cut")
    return Prism(name, poly, z0, z1, "wall", g, "wall", "cut", top_mat=top, bottom_mat=bottom,
                 side_mats=tuple(roles))


def shell_prisms(shell: Shell) -> list[Prism]:
    ws = walls(shell)
    H = shell.height
    poly = ccw(shell.polygon)
    out: list[Prism] = []


    out.append(Prism("floor_slab", poly, -FLOOR_T, 0.0, "floor", "floor", "floor", "cut", top_mat="floor"))
    n = len(ws)
    for w in ws:
        e0 = WALL_T if is_convex_vertex(ws, w.index) else 0.0
        e1 = WALL_T if is_convex_vertex(ws, (w.index + 1) % n) else 0.0
        out.append(Prism(f"slab_ring{w.index}", _rect(w, -e0, w.length + e1, 0.0, WALL_T), -FLOOR_T, 0.0, "slab",
                         "slab", "wall", "cut"))
    out.append(Prism("ceiling", offset_polygon(poly, WALL_T), H, H + CEIL_T, "ceiling", "ceiling", None, "ceiling"))
    for w in ws:
        g = f"wall:{w.index}"
        ext0 = WALL_T if is_convex_vertex(ws, w.index) else 0.0
        ext1 = WALL_T if is_convex_vertex(ws, (w.index + 1) % n) else 0.0

        ops = [(d.offset, d.offset + d.width, 0.0, d.height, "door", d) for d in shell.doors if d.wall == w.index]
        ops += [(x.offset, x.offset + x.width, x.sill, x.sill + x.height, "window", x)
                for x in shell.windows if x.wall == w.index]
        ops.sort(key=lambda o: o[0])
        reveals = {o[0] for o in ops} | {o[1] for o in ops}
        cur = -ext0
        pieces: list[tuple[float, float, float, float, str, str]] = []
        for s0, s1, zl, zh, _, _ in ops:
            if s0 > cur + 1e-6:
                pieces.append((cur, s0, 0.0, H, "cut", "cut"))
            if zl > 1e-6:
                pieces.append((s0, s1, 0.0, zl, "wall", "cut"))
            if zh < H - 1e-6:
                pieces.append((s0, s1, zh, H, "cut", "wall"))
            cur = s1
        if w.length + ext1 > cur + 1e-6:
            pieces.append((cur, w.length + ext1, 0.0, H, "cut", "cut"))
        for k, (s0, s1, z0, z1, top, bottom) in enumerate(pieces):
            out.append(_wall_piece(w, g, f"wall{w.index}_{k}", s0, s1, z0, z1, reveals, top, bottom))

        e0 = 0.0 if is_convex_vertex(ws, w.index) else SKIRT_T
        e1 = 0.0 if is_convex_vertex(ws, (w.index + 1) % n) else SKIRT_T
        cur, k = -e0, 0
        for s0, s1, _, _, kind, _ in ops:
            if kind != "door":
                continue
            if s0 - TRIM_W > cur + 1e-6:
                out.append(Prism(f"skirt{w.index}_{k}", _rect(w, cur, s0 - TRIM_W, -SKIRT_T, 0.0), 0.0, SKIRT_H,
                                 "skirting", g, "wall", "trim"))
                k += 1
            cur = s1 + TRIM_W
        if w.length + e1 > cur + 1e-6:
            out.append(Prism(f"skirt{w.index}_{k}", _rect(w, cur, w.length + e1, -SKIRT_T, 0.0), 0.0, SKIRT_H,
                             "skirting", g, "wall", "trim"))
        for j, (s0, s1, zl, zh, kind, _) in enumerate(ops):
            out += _opening_trim(w, g, j, s0, s1, zl, zh, kind)
    return out


def _opening_trim(w: Wall, g: str, j: int, s0: float, s1: float, zl: float, zh: float, kind: str) -> list[Prism]:
    nm = f"w{w.index}o{j}"
    out: list[Prism] = []
    if kind == "window":
        F = FRAME_W
        t0, t1 = 0.03, 0.09
        out += [
            Prism(f"{nm}_fl", _rect(w, s0, s0 + F, t0, t1), zl, zh, "trim", g, "wall", "trim"),
            Prism(f"{nm}_fr", _rect(w, s1 - F, s1, t0, t1), zl, zh, "trim", g, "wall", "trim"),
            Prism(f"{nm}_fb", _rect(w, s0, s1, t0, t1), zl, zl + F, "trim", g, "wall", "trim"),
            Prism(f"{nm}_ft", _rect(w, s0, s1, t0, t1), zh - F, zh, "trim", g, "wall", "trim"),

            Prism(f"{nm}_sill", _rect(w, s0 - 0.04, s1 + 0.04, -0.04, t0), zl - 0.025, zl, "trim", g, "wall", "trim"),
        ]
        if s1 - s0 > 1.2:
            m = (s0 + s1) / 2
            out.append(Prism(f"{nm}_fm", _rect(w, m - F / 2, m + F / 2, t0 + 0.01, t1 - 0.01), zl, zh, "trim", g,
                             "wall", "trim"))
    else:
        out += [
            Prism(f"{nm}_leaf", _rect(w, s0 + 0.01, s1 - 0.01, 0.03, 0.07), 0.0, zh - 0.01, "door", g, "wall", "door"),
            Prism(f"{nm}_jl", _rect(w, s0 - TRIM_W, s0, -TRIM_T, 0.0), 0.0, zh + TRIM_W, "trim", g, "wall", "trim"),
            Prism(f"{nm}_jr", _rect(w, s1, s1 + TRIM_W, -TRIM_T, 0.0), 0.0, zh + TRIM_W, "trim", g, "wall", "trim"),
            Prism(f"{nm}_jt", _rect(w, s0 - TRIM_W, s1 + TRIM_W, -TRIM_T, 0.0), zh, zh + TRIM_W, "trim", g, "wall",
                  "trim"),
            Prism(f"{nm}_handle", _rect(w, s1 - 0.12, s1 - 0.02, -0.03, 0.03), 1.0, 1.025, "handle", g, "wall",
                  "metal"),
        ]
    return out


def hide_planes(shell: Shell) -> dict[str, tuple[float, float, float, float]]:
    out: dict[str, tuple[float, float, float, float]] = {}
    for w in walls(shell):
        d = w.a[0] * w.n[0] + w.a[1] * w.n[1] + WALL_T + 1e-3
        out[f"wall:{w.index}"] = (w.n[0], w.n[1], 0.0, d)
    out["ceiling"] = (0.0, 0.0, 1.0, shell.height + CEIL_T + 1e-3)
    return out


def hidden_groups(planes: dict[str, tuple[float, float, float, float]], loc: Sequence[float]) -> list[str]:
    return [g for g, (nx, ny, nz, d) in planes.items() if nx * loc[0] + ny * loc[1] + nz * loc[2] > d]


def inside_shell_band(shell: Shell, loc: Sequence[float]) -> bool:
    for w in walls(shell):
        t = w.signed_dist(loc)
        s = w.along(loc)
        if -1e-3 <= t <= WALL_T + 1e-3 and -WALL_T <= s <= w.length + WALL_T:
            return True
    H = shell.height
    return H - 0.02 <= loc[2] <= H + CEIL_T + 1e-3 and point_in_polygon(loc, offset_polygon(ccw(shell.polygon),
                                                                                            WALL_T))


def rug_prism(pose: Pose) -> Prism:
    c, s = math.cos(pose.yaw), math.sin(pose.yaw)
    hx, hy = pose.size[0] / 2, pose.size[1] / 2
    pts = [(pose.x + c * px - s * py, pose.y + s * px + c * py) for px, py in ((-hx, -hy), (hx, -hy), (hx, hy),
                                                                             (-hx, hy))]
    th = min(max(pose.size[2], 0.006), RUG_THICK)
    return Prism("rug", ccw(pts), pose.z + 0.0005, pose.z + 0.0005 + th, "rug", "rug", "rug", "rug")


def prism_obb(p: Prism, key: str | None = None) -> OBB:
    pts = np.asarray(p.polygon)
    e = pts[1] - pts[0]
    yaw = math.atan2(e[1], e[0])
    c, s = math.cos(yaw), math.sin(yaw)
    loc = (pts - pts.mean(0)) @ np.array([[c, -s], [s, c]])
    lo, hi = loc.min(0), loc.max(0)
    mid = (lo + hi) / 2
    ctr = pts.mean(0) + np.array([[c, -s], [s, c]]) @ mid
    return OBB(key or p.group, (float(ctr[0]), float(ctr[1]), (p.z0 + p.z1) / 2),
               (float((hi - lo)[0] / 2), float((hi - lo)[1] / 2), (p.z1 - p.z0) / 2), yaw)


def wall_boxes(shell: Shell) -> list[OBB]:
    return [prism_obb(p) for p in shell_prisms(shell) if p.part == "wall"]


def object_boxes(spec: SceneSpec, layout: Layout) -> list[OBB]:
    out = []
    for eid, pose in layout.poses.items():
        if eid == "rug":
            sz = (pose.size[0], pose.size[1], RUG_THICK)
            out.append(OBB("rug", (pose.x, pose.y, pose.z + RUG_THICK / 2), (sz[0] / 2, sz[1] / 2, sz[2] / 2),
                           pose.yaw))
        else:
            out.append(OBB.from_pose(eid, pose))
    return out


def floor_box(shell: Shell) -> OBB:
    xs = [p[0] for p in shell.polygon]
    ys = [p[1] for p in shell.polygon]
    return OBB("floor", ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, -0.005),
               ((max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2, 0.005))


def attached_wall(pose: Pose, ws: Sequence[Wall], tol: float = 0.25) -> int | None:
    fx, fy = pose.front_xy()
    bx, by = pose.x - fx * pose.size[1] / 2, pose.y - fy * pose.size[1] / 2
    best, best_d = None, tol
    for w in ws:
        d = abs(w.signed_dist((bx, by)))
        s = w.along((bx, by))
        if d < best_d and -0.05 <= s <= w.length + 0.05:
            best, best_d = w.index, d
    return best
