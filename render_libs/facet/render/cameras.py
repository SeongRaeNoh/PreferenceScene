from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

import numpy as np

from facet.core.schema import CAM_DEFAULTS, RENDER_QUALITY, CamSpec, Layout, SceneSpec, Shell

from . import obb_vis
from .geometry import (
    FLOOR_T,
    OBB,
    WALL_T,
    Wall,
    attached_wall,
    ccw,
    dist_to_boundary,
    hidden_groups,
    hide_planes,
    inside_shell_band,
    interior_point,
    object_boxes,
    offset_polygon,
    point_in_polygon,
    wall_boxes,
    walls,
)

SENSOR_MM = 36.0
EYE_NEAR_DEPTH = 0.9
EYE_NEAR_MAX_COV = 0.03
EYE_OBJ_PAD = 0.1
EYE_MIN_TARGET_DIST = 1.2

EYE_INSETS = {"door": (-0.2, 0.15, 0.45, 0.75, 1.05, 1.35), "corner": (-0.3, 0.2, 0.6, 1.0, 1.4, 1.8)}
EYE_DOOR_SLIDES = ((0.3, 0.55), (0.3, 0.9), (0.3, 1.3))
EYE_CORNER_SLIDES = ((0.5, 0.25), (0.9, 0.25), (1.3, 0.3))
EYE_N_CORNERS = 2
FRAME_MARGIN = 0.04
FOCUS_MAX_FILL = 0.95
FOCUS_CEILING_EL = -25.0
FOCUS_MIN_Z = 0.3
FOCUS_NEAR_WALL_DEPTH = 0.6
FOCUS_NEAR_WALL_W = 1.0
FOCUS_LIFT_DEG = (15.0, 30.0)
WALL_FOCUS_SLIDES = (0.0, -0.25, 0.25)
WALL_FOCUS_SLIDE_MIN_LEN = 1.2
WALL_FOCUS_MIN_DIST = 1.0


class CameraError(ValueError):
    pass


@dataclass(frozen=True)
class CameraPose:

    key: str
    kind: str
    location: tuple[float, float, float]
    rotation: tuple[tuple[float, float, float], ...]
    lens_mm: float
    width: int
    height: int
    samples: int
    sensor_mm: float = SENSOR_MM
    ortho_scale: float | None = None
    shift: tuple[float, float] = (0.0, 0.0)
    clip: tuple[float, float] = (0.02, 200.0)
    hide_groups: tuple[str, ...] = ()
    hide_eids: tuple[str, ...] = ()
    meta: dict = field(default_factory=dict, compare=False)

    @property
    def forward(self) -> np.ndarray:
        return -np.asarray(self.rotation)[:, 2]

    def to_dict(self) -> dict:
        return {"key": self.key, "kind": self.kind, "location": list(self.location),
                "rotation": [list(r) for r in self.rotation], "lens_mm": self.lens_mm, "sensor_mm": self.sensor_mm,
                "width": self.width, "height": self.height, "samples": self.samples, "ortho_scale": self.ortho_scale,
                "shift": list(self.shift), "clip": list(self.clip), "hide_groups": list(self.hide_groups),
                "hide_eids": list(self.hide_eids), "meta": self.meta}


def look_at(loc: Sequence[float], target: Sequence[float]) -> tuple[tuple[float, float, float], ...]:
    f = np.asarray(target, float) - np.asarray(loc, float)
    f /= np.linalg.norm(f)
    up = np.array([0.0, 0.0, 1.0]) if abs(f[2]) < 0.999 else np.array([0.0, 1.0, 0.0])
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    M = np.stack([r, u, -f], axis=1)
    return tuple(tuple(float(x) for x in row) for row in M)


def project(cam: CameraPose, pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    R = np.asarray(cam.rotation)
    rel = np.asarray(pts, float) - np.asarray(cam.location)
    x, y, z = rel @ R[:, 0], rel @ R[:, 1], -(rel @ R[:, 2])
    if cam.ortho_scale is not None:
        u, v = x / cam.ortho_scale, y / cam.ortho_scale
    else:
        zz = np.where(z > 1e-6, z, 1e-6)
        k = cam.lens_mm / cam.sensor_mm
        u, v = x / zz * k, y / zz * k
    return np.stack([u - cam.shift[0], v - cam.shift[1]], 1), z


def fill_ratio(cam: CameraPose, pts: np.ndarray) -> float:
    uv, _ = project(cam, pts)
    ext = uv.max(0) - uv.min(0)
    return float(max(ext[0], ext[1] / (cam.height / cam.width)))


def _dir(az_deg: float, el_deg: float) -> np.ndarray:
    a, e = math.radians(az_deg), math.radians(el_deg)
    return np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])


def _resolution(cam: CamSpec, quality: str) -> tuple[int, int, int]:
    q = RENDER_QUALITY[quality]
    w, h = q.width, q.height
    if cam.kind == "focus" and q.inset is not None:
        w, h = q.inset
    return (cam.width or w, cam.height or h, cam.samples or q.samples)


def _p(cam: CamSpec, name: str) -> float:
    return float(cam.params.get(name, CAM_DEFAULTS[cam.kind][name]))


@dataclass
class SceneCtx:

    shell: Shell
    walls: list[Wall]
    objects: list[OBB]
    wall_pieces: list[OBB]
    wall_mounted: dict[str, int]
    placements: dict[str, str]
    centre: tuple[float, float]
    planes: dict = field(default_factory=dict)

    def hidden(self, loc: Sequence[float]) -> tuple[str, ...]:
        return tuple(hidden_groups(self.planes, loc))

    @staticmethod
    def build(spec: SceneSpec, layout: Layout) -> SceneCtx:
        shell = spec.room.shell
        ws = walls(shell)
        wm = {}
        placements = {o.eid: o.placement for o in spec.objects}
        for o in spec.objects:
            if o.placement == "wall_mounted" and o.eid in layout.poses:
                i = attached_wall(layout.poses[o.eid], ws)
                if i is not None:
                    wm[o.eid] = i
        return SceneCtx(shell, ws, object_boxes(spec, layout), wall_boxes(shell), wm, placements,
                        interior_point(ccw(shell.polygon)), hide_planes(shell))

    def box(self, eid: str) -> OBB:
        for b in self.objects:
            if b.key == eid:
                return b
        raise CameraError(f"focus element {eid!r} is not placed in the layout (placed: "
                          f"{sorted(b.key for b in self.objects)}; surfaces: wall, floor)")

    def inside_object(self, loc: Sequence[float], pad: float, exclude: Sequence[str] = ()) -> list[str]:
        ex = set(exclude)
        return [b.key for b in self.objects if b.key not in ex and _inside(b, loc, pad)]

    def hidden_eids(self, hide_groups: Sequence[str]) -> tuple[str, ...]:
        hs = set(hide_groups)
        return tuple(sorted(e for e, i in self.wall_mounted.items() if f"wall:{i}" in hs))

    def occluders(self, hide_groups: Sequence[str], exclude: Sequence[str] = ()) -> list[OBB]:
        hs, ex = set(hide_groups), set(exclude) | set(self.hidden_eids(hide_groups))
        return [b for b in self.objects if b.key not in ex] + [b for b in self.wall_pieces if b.key not in hs]


def _fit(cam: CameraPose, pts: np.ndarray, target: np.ndarray, direction: np.ndarray, margin: float,
         d0: float) -> CameraPose:
    d = d0
    c = cam
    for _ in range(40):
        loc = target + direction * d
        c = replace(cam, location=tuple(map(float, loc)), rotation=look_at(loc, target), shift=(0.0, 0.0))
        uv, z = project(c, pts)
        if (z <= 0.05).any():
            d *= 1.5
            continue
        lo, hi = uv.min(0), uv.max(0)
        c = replace(c, shift=(float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2)))
        ratio = fill_ratio(c, pts) / (1 - 2 * margin)
        if abs(ratio - 1) < 1e-3:
            return c

        d *= ratio
    return c


def cutaway(ctx: SceneCtx, cam: CamSpec, quality: str) -> CameraPose:
    w, h, spp = _resolution(cam, quality)
    az, el, lens = _p(cam, "azimuth_deg"), _p(cam, "elevation_deg"), _p(cam, "lens_mm")
    v = _dir(az, el)
    hide = [f"wall:{wl.index}" for wl in ctx.walls if wl.n[0] * v[0] + wl.n[1] * v[1] > 0.05] + ["ceiling"]
    H = ctx.shell.height
    slab = offset_polygon(ccw(ctx.shell.polygon), WALL_T)
    pts = [(x, y, -FLOOR_T) for x, y in slab]
    for wl in ctx.walls:
        if f"wall:{wl.index}" in hide:
            continue
        a, b = wl.point(0, WALL_T), wl.point(wl.length, WALL_T)
        pts += [(a[0], a[1], H), (b[0], b[1], H)]
    pts_a = np.asarray(pts, float)
    target = np.array([*((pts_a[:, :2].min(0) + pts_a[:, :2].max(0)) / 2), H * 0.3])
    base = CameraPose(cam.key, "cutaway", (0.0, 0.0, 0.0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), lens, w, h, spp,
                      hide_groups=tuple(hide), hide_eids=ctx.hidden_eids(hide))
    diag = float(np.linalg.norm(pts_a.max(0) - pts_a.min(0)))
    c = _fit(base, pts_a, target, v, FRAME_MARGIN, 2.0 * diag)
    hide = ctx.hidden(c.location)
    return replace(c, clip=(0.1, 200.0), hide_groups=hide, hide_eids=ctx.hidden_eids(hide),
                   meta={"azimuth_deg": az, "elevation_deg": el})


def top(ctx: SceneCtx, cam: CamSpec, quality: str) -> CameraPose:
    w, h, spp = _resolution(cam, quality)
    margin = _p(cam, "ortho_margin_m")
    slab = np.asarray(offset_polygon(ccw(ctx.shell.polygon), WALL_T))
    lo, hi = slab.min(0), slab.max(0)
    cx, cy = (lo + hi) / 2
    bw, bh = hi - lo + 2 * margin
    scale = float(max(bw, bh * w / h))
    loc = (float(cx), float(cy), ctx.shell.height + 20.0)
    hide = ctx.hidden(loc)
    return CameraPose(cam.key, "top", loc, look_at(loc, (cx, cy, 0.0)), 50.0, w, h, spp, ortho_scale=scale,
                      clip=(0.1, 100.0), hide_groups=hide, hide_eids=ctx.hidden_eids(hide))


def _door_anchor(ctx: SceneCtx) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    shell = ctx.shell
    if shell.doors:
        d0 = shell.doors[0]
        wl = ctx.walls[d0.wall]
        pt = np.array(wl.point(d0.offset + d0.width / 2))
    else:
        wl = max(ctx.walls, key=lambda x: x.length)
        pt = np.array(wl.point(wl.length / 2))
    return pt, -np.array(wl.n), np.array(wl.u)


def _convex_corners(ctx: SceneCtx, far_from: np.ndarray) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    poly = ccw(ctx.shell.polygon)
    out = []
    for i in range(len(poly)):
        u_in, u_out = ctx.walls[i - 1].u, ctx.walls[i].u
        if u_in[0] * u_out[1] - u_in[1] * u_out[0] <= 1e-9:
            continue
        out.append((math.dist(poly[i], far_from), np.array(poly[i]), np.array(u_out), -np.array(u_in)))
    out.sort(key=lambda x: -x[0])
    return [(c, a, b) for _, c, a, b in out]


def _eye_candidates(ctx: SceneCtx, which: str) -> list[tuple[np.ndarray, dict]]:
    door_pt, door_in, door_u = _door_anchor(ctx)
    if which == "A":
        cands = [(door_pt + door_in * s, {"anchor": "door", "inset_m": s, "offset_m": 0.0})
                 for s in EYE_INSETS["door"]]
        slides = [(door_pt + door_in * s + door_u * sign * t, {"anchor": "door", "inset_m": s, "offset_m": sign * t})
                  for s, t in EYE_DOOR_SLIDES for sign in (1.0, -1.0)]
        return cands + slides
    out = []
    for rank, (corner, a, b) in enumerate(_convex_corners(ctx, door_pt)[:EYE_N_CORNERS]):
        bis = (a + b) / np.linalg.norm(a + b)
        out += [(corner + bis * s, {"anchor": "corner", "corner_rank": rank, "inset_m": s, "along_m": None})
                for s in EYE_INSETS["corner"]]
        slides = [(corner + u * along + v * off, {"anchor": "corner", "corner_rank": rank, "inset_m": None,
                                                  "along_m": along, "off_m": off, "wall": wall})
                  for along, off in EYE_CORNER_SLIDES for u, v, wall in ((a, b, "out"), (b, a, "in"))]
        out += sorted(slides, key=lambda c: math.dist(c[0], corner))
    return out


def eye(ctx: SceneCtx, cam: CamSpec, quality: str) -> CameraPose:
    w, h, spp = _resolution(cam, quality)
    lens, zh, zt = _p(cam, "lens_mm"), _p(cam, "height_m"), _p(cam, "target_height_m")
    target = np.array([ctx.centre[0], ctx.centre[1], zt])
    cands = _eye_candidates(ctx, cam.kind[-1])
    tried: list[list] = []
    best = None
    chosen = None
    for j, (p, info) in enumerate(cands):
        loc = np.array([p[0], p[1], zh])
        tag = _cand_tag(info)

        if j > 0 and np.linalg.norm(loc[:2] - target[:2]) < EYE_MIN_TARGET_DIST:
            tried.append([tag, "near_target"])
            continue
        if inside_shell_band(ctx.shell, loc):
            tried.append([tag, "in_shell"])
            continue
        hide = ctx.hidden(loc)
        c = CameraPose(cam.key, cam.kind, tuple(map(float, loc)), look_at(loc, target), lens, w, h, spp,
                       clip=(0.05, 100.0), hide_groups=tuple(hide), hide_eids=ctx.hidden_eids(hide))
        blocking = ctx.inside_object(loc, EYE_OBJ_PAD, exclude=c.hide_eids)
        if blocking:
            tried.append([tag, "in_object:" + ",".join(blocking)])
            continue
        if _frame_sees_outside(ctx, c):
            tried.append([tag, "sees_outside"])
            continue
        objs = [b for b in ctx.objects if b.key not in c.hide_eids and b.key != "rug"]
        cov = obb_vis.near_coverage(c, objs, EYE_NEAR_DEPTH)
        tried.append([tag, round(cov, 4)])
        if best is None or cov < best[1] - 1e-9:
            best = (c, cov, info)
        if cov <= EYE_NEAR_MAX_COV:
            chosen = (c, cov, info)
            break
    fallback = None
    if chosen is None and best is not None:
        chosen, fallback = best, "min_near_coverage"
    if chosen is None:

        fallback = "innermost"
        pool = [(p, i) for p, i in cands if i.get("inset_m") is not None and i.get("offset_m", 0.0) == 0.0
                and i.get("corner_rank", 0) == 0]
        pick = pool[-1]
        for p, i in reversed(pool):
            if not ctx.inside_object((p[0], p[1], zh), EYE_OBJ_PAD):
                pick = (p, i)
                break
        loc = np.array([pick[0][0], pick[0][1], zh])
        hide = ctx.hidden(loc)
        chosen = (CameraPose(cam.key, cam.kind, tuple(map(float, loc)), look_at(loc, target), lens, w, h, spp,
                             clip=(0.05, 100.0), hide_groups=tuple(hide), hide_eids=ctx.hidden_eids(hide)),
                  math.nan, pick[1])
    c, cov, info = chosen
    meta = {**{k: v for k, v in info.items() if v is not None}, "near_coverage": round(cov, 4), "tried": tried}
    if fallback:
        meta["fallback"] = fallback
    return replace(c, meta=meta)


def _cand_tag(info: dict) -> str:
    if info["anchor"] == "door":
        return f"door:{info['inset_m']:+.2f}/{info['offset_m']:+.2f}"
    r = info["corner_rank"]
    if info["inset_m"] is not None:
        return f"corner{r}:bis{info['inset_m']:+.2f}"
    return f"corner{r}:{info['wall']}{info['along_m']:.2f}/{info['off_m']:.2f}"


def _frame_sees_outside(ctx: SceneCtx, cam: CameraPose, step: float = 0.03) -> bool:
    o, d = obb_vis.camera_rays(cam, 9, 7)
    grid = np.arange(len(o)).reshape(7, 9)
    border = np.unique(np.concatenate([grid[0], grid[-1], grid[:, 0], grid[:, -1]]))
    H = ctx.shell.height
    poly = np.asarray(ctx.shell.polygon)
    hidden = set(cam.hide_groups)
    for i in border:
        oz, dz = o[i, 2], d[i, 2]
        t_hit = -oz / dz if dz < -1e-6 else ((H - oz) / dz if dz > 1e-6 else 30.0)
        dxy = np.linalg.norm(d[i, :2])
        n = int(min(t_hit * dxy, 30.0) / step) + 2
        ts = np.linspace(0.0, t_hit, n)
        pts = o[i, None, :2] + d[i, None, :2] * ts[:, None]
        inside = points_in_polygon(pts, poly)
        if not inside.any():
            return True
        first = int(np.argmax(inside))
        after = inside[first:]
        if after.all():
            continue
        exit_pt = pts[first + int(np.argmin(after))]
        wl = min(ctx.walls, key=lambda x: abs(x.signed_dist(exit_pt)) + max(0.0, -x.along(exit_pt),
                                                                           x.along(exit_pt) - x.length))
        if f"wall:{wl.index}" in hidden:
            return True
    return False


def points_in_polygon(P: np.ndarray, poly: np.ndarray) -> np.ndarray:
    x, y = P[:, 0:1], P[:, 1:2]
    x1, y1 = poly[:, 0][None, :], poly[:, 1][None, :]
    x2, y2 = np.roll(poly[:, 0], -1)[None, :], np.roll(poly[:, 1], -1)[None, :]
    cond = (y1 > y) != (y2 > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
    return (np.sum(cond & (x < xin), axis=1) % 2) == 1


def _elevation_for(ctx: SceneCtx, eid: str, box: OBB) -> float:
    if ctx.placements.get(eid) == "ceiling":
        return FOCUS_CEILING_EL
    if eid in ("floor", "rug") or box.half[2] * 2 < 0.1:
        return 50.0
    if ctx.placements.get(eid) == "wall_mounted" or eid == "wall":
        return 8.0
    if box.centre[2] + box.half[2] < 0.65:
        return 30.0
    return 18.0


def _front_angle(ctx: SceneCtx, eid: str, box: OBB) -> float | None:
    if eid in ("wall", "floor", "rug"):
        return None
    return math.degrees(math.atan2(-math.cos(box.yaw), math.sin(box.yaw)))


def _has_back(ctx: SceneCtx, eid: str) -> bool:
    return ctx.placements.get(eid) in ("wall", "corner", "wall_mounted")


def _fit_fill(cam: CameraPose, pts: np.ndarray, target: np.ndarray, direction: np.ndarray, fill: float) -> float:
    lo, hi = 0.05, 60.0
    for _ in range(26):
        mid = math.sqrt(lo * hi)
        loc = target + direction * mid
        c = replace(cam, location=tuple(loc), rotation=look_at(loc, target))
        _, z = project(c, pts)
        r = fill_ratio(c, pts) if (z > 0.02).all() else math.inf
        if r > fill:
            lo = mid
        else:
            hi = mid
    return hi


def focus(ctx: SceneCtx, cam: CamSpec, quality: str) -> CameraPose:
    w, h, spp = _resolution(cam, quality)
    eid = cam.focus_eid
    assert eid is not None
    lens, fill, n_az = _p(cam, "lens_mm"), _p(cam, "fill"), int(_p(cam, "n_azimuth"))
    base = CameraPose(cam.key, "focus", (0.0, 0.0, 0.0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), lens, w, h, spp,
                      clip=(0.02, 100.0))
    if eid == "wall":
        return _focus_wall(ctx, base)
    if eid == "floor":
        return _focus_floor(ctx, base, n_az)
    box = ctx.box(eid)
    el = _elevation_for(ctx, eid, box)
    front = _front_angle(ctx, eid, box)
    target = np.asarray(box.centre, float)
    start = front if front is not None else math.degrees(math.atan2(ctx.centre[1] - target[1],
                                                                    ctx.centre[0] - target[0]))
    cands = [_focus_candidate(ctx, base, eid, box, start + k * 360.0 / n_az, el, fill, front, start)
             for k in range(n_az)]
    best = max(cands, key=lambda x: x[0])
    if best[7] and el >= 0:


        for i, cand in enumerate(cands):
            if not cand[7]:
                continue
            for extra in FOCUS_LIFT_DEG:
                lifted = _focus_candidate(ctx, base, eid, box, cand[1], min(el + extra, 70.0), fill, front, start)
                if lifted[2] is not None and not lifted[7]:
                    cands[i] = lifted
                    break
        best = max(cands, key=lambda x: x[0])
    c = best[2]
    if c is None:
        raise CameraError(f"focus({eid}): no valid azimuth ({[x[4] for x in cands]})")
    meta = {"eid": eid, "azimuth_deg": round(best[1] % 360, 2), "elevation_deg": best[8],
            "visible_fraction": round(best[3], 4), "position": best[4], "fill": round(float(best[5]), 3),
            "near_wall_share": round(float(best[6]), 4),
            "candidates": [[round(a % 360, 1), (None if s == -math.inf else round(s, 4))] for s, a, *_ in cands]}
    if best[7]:
        meta["inside_object"] = best[7]
    return replace(c, meta=meta)


def _focus_candidate(ctx: SceneCtx, base: CameraPose, eid: str, box: OBB, az: float, el: float, fill: float,
                     front: float | None, start: float) -> tuple:
    H = ctx.shell.height
    target = np.asarray(box.centre, float)
    pts = box.corners()
    v = _dir(az, el)
    d = _fit_fill(base, pts, target, v, fill)


    d_in = _inside_distance(ctx, target, v, d)
    achieved = fill
    if d_in < d:
        c_in = replace(base, location=tuple(target + v * max(d_in, 1e-3)),
                       rotation=look_at(target + v * max(d_in, 1e-3), target))
        f_in = fill_ratio(c_in, pts) if d_in >= 0.3 and (project(c_in, pts)[1] > 0.02).all() else math.inf
        if f_in <= FOCUS_MAX_FILL:
            d, achieved = d_in, f_in
    loc = target + v * d
    if inside_shell_band(ctx.shell, loc):
        return (-math.inf, az, None, 0.0, "in_shell", 0.0, 0.0, [], el)
    inside = point_in_polygon(loc[:2], ctx.shell.polygon) and 0.0 < loc[2] < H
    penalty = 0.0 if inside else 0.25
    if _has_back(ctx, eid) and front is not None:
        fv = np.array([math.cos(math.radians(front)), math.sin(math.radians(front))])
        if float(np.dot(loc[:2] - target[:2], fv)) < 0.1 * d:
            return (-math.inf, az, None, 0.0, "behind", 0.0, 0.0, [], el)

    blocking = ctx.inside_object(loc, 0.05, exclude=(eid,))
    if blocking:
        penalty += 1.0
    hide = ctx.hidden(loc)
    c = replace(base, location=tuple(map(float, loc)), rotation=look_at(loc, target), hide_groups=hide,
                hide_eids=ctx.hidden_eids(hide))
    occ = ctx.occluders(hide, exclude=(eid,))

    rho, _, near_wall = obb_vis.focus_stats(c, box, occ, FOCUS_NEAR_WALL_DEPTH * float(d))
    penalty += FOCUS_NEAR_WALL_W * near_wall
    tie = 0.03 * math.cos(math.radians(az - start)) if front is not None else 0.0
    return (rho - penalty + tie, az, c, rho, "inside" if inside else "outside", achieved, near_wall, blocking, el)


def _inside_distance(ctx: SceneCtx, target: np.ndarray, v: np.ndarray, d_max: float, margin: float = 0.15,
                     step: float = 0.05) -> float:
    H = ctx.shell.height
    last = 0.0
    d = step
    while d <= d_max + 1e-9:
        p = target + v * d
        if not (point_in_polygon(p[:2], ctx.shell.polygon) and dist_to_boundary(p[:2], ctx.shell.polygon) >= margin
                and p[2] <= H - margin and (v[2] >= 0 or p[2] >= FOCUS_MIN_Z)):
            break
        last = d
        d += step
    return d_max if last >= d_max - step else last


def _focus_floor(ctx: SceneCtx, base: CameraPose, n_az: int, r: float = 1.4, z: float = 1.7) -> CameraPose:
    fx, fy = _free_floor_point(ctx)
    target = np.array([fx, fy, 0.0])
    box = OBB("floor", (fx, fy, -0.005), (0.8, 0.8, 0.005))
    cands = []
    for k in range(n_az):
        az = k * 360.0 / n_az
        loc = np.array([fx + r * math.cos(math.radians(az)), fy + r * math.sin(math.radians(az)), z])
        if not point_in_polygon(loc[:2], ctx.shell.polygon) or dist_to_boundary(loc[:2], ctx.shell.polygon) < 0.2 \
                or any(_inside(b, loc, 0.05) for b in ctx.objects):
            cands.append((-math.inf, az, None, 0.0))
            continue
        hide = ctx.hidden(loc)
        c = replace(base, location=tuple(map(float, loc)), rotation=look_at(loc, target), hide_groups=hide,
                    hide_eids=ctx.hidden_eids(hide))
        rho, _ = obb_vis.visible_fraction(c, box, ctx.occluders(hide))
        cands.append((rho, az, c, rho))
    best = max(cands, key=lambda x: x[0])
    if best[2] is None:
        raise ValueError("focus(floor): no camera position inside the room")
    return replace(best[2], meta={"eid": "floor", "target": [round(fx, 3), round(fy, 3)],
                                  "azimuth_deg": best[1], "visible_fraction": round(best[3], 4),
                                  "candidates": [[a, None if sc == -math.inf else round(sc, 4)]
                                                 for sc, a, *_ in cands]})


def _free_floor_point(ctx: SceneCtx, step: float = 0.1, radius: float = 0.8) -> tuple[float, float]:
    poly = np.asarray(ctx.shell.polygon)
    lo, hi = poly.min(0), poly.max(0)
    xs = np.arange(lo[0] + step / 2, hi[0], step)
    ys = np.arange(lo[1] + step / 2, hi[1], step)
    X, Y = np.meshgrid(xs, ys)
    P = np.stack([X.ravel(), Y.ravel()], 1)
    inside = points_in_polygon(P, poly)
    covered = np.zeros(len(P), bool)
    for b in ctx.objects:
        c, s = math.cos(b.yaw), math.sin(b.yaw)
        d = P - np.asarray(b.centre[:2])
        lx, ly = c * d[:, 0] + s * d[:, 1], -s * d[:, 0] + c * d[:, 1]
        covered |= (np.abs(lx) <= b.half[0]) & (np.abs(ly) <= b.half[1])
    free = inside & ~covered
    best, best_score = ctx.centre, -1.0
    for i in np.nonzero(inside)[0]:
        p = P[i]
        if dist_to_boundary(p, ctx.shell.polygon) < min(radius, 0.6):
            continue
        near = np.sum((P - p) ** 2, axis=1) <= radius ** 2
        frac = free[near & inside].mean() if (near & inside).any() else 0.0
        score = frac - 0.02 * math.dist(p, ctx.centre)
        if score > best_score:
            best, best_score = (float(p[0]), float(p[1])), score
    return best


def _inside(b: OBB, p: np.ndarray, pad: float) -> bool:
    c, s = math.cos(b.yaw), math.sin(b.yaw)
    dx, dy, dz = p[0] - b.centre[0], p[1] - b.centre[1], p[2] - b.centre[2]
    lx, ly = c * dx + s * dy, -s * dx + c * dy
    return abs(lx) <= b.half[0] + pad and abs(ly) <= b.half[1] + pad and abs(dz) <= b.half[2] + pad


def _focus_wall(ctx: SceneCtx, base: CameraPose) -> CameraPose:
    H = ctx.shell.height
    cands = []
    for wl in ctx.walls:
        if wl.length < 0.8:
            continue
        mid = np.array([*wl.point(wl.length / 2, -0.001), 0.5 * H])
        inward = -np.array([wl.n[0], wl.n[1], 0.0])
        box = OBB(f"wallface:{wl.index}", (mid[0], mid[1], mid[2]), (wl.length / 2, 0.001, H / 2),
                  math.atan2(wl.u[1], wl.u[0]))
        v = inward * math.cos(math.radians(5)) + np.array([0, 0, math.sin(math.radians(5))])
        d_fit = _fit_fill(base, box.corners(), mid, v, 0.8)
        for frac in WALL_FOCUS_SLIDES:
            if frac and (wl.length < WALL_FOCUS_SLIDE_MIN_LEN or (cands and cands[-1][1] == wl.index
                                                                   and not cands[-1][5])):
                continue
            aim = np.array([*wl.point(wl.length * (0.5 + frac), -0.001), 0.5 * H])

            dmax = 0.3
            while dmax < 12 and point_in_polygon((aim[:2] + inward[:2] * (dmax + 0.1)), ctx.shell.polygon) and \
                    dist_to_boundary(aim[:2] + inward[:2] * (dmax + 0.1), ctx.shell.polygon) > 0.25:
                dmax += 0.1

            def at(d: float, aim=aim, v=v) -> np.ndarray:
                p = aim + v * d
                p[2] = min(max(p[2], 1.2), H - 0.3)
                return p

            d = min(d_fit, dmax)
            loc = at(d)
            while ctx.inside_object(loc, EYE_OBJ_PAD) and d - 0.1 >= WALL_FOCUS_MIN_DIST:
                d -= 0.1
                loc = at(d)
            hide = ctx.hidden(loc)
            c = replace(base, location=tuple(map(float, loc)), rotation=look_at(loc, aim), hide_groups=hide,
                        hide_eids=ctx.hidden_eids(hide))
            rho, alone = obb_vis.visible_fraction(c, box, ctx.occluders((), exclude=()))
            blocking = ctx.inside_object(loc, EYE_OBJ_PAD)
            score = rho * min(1.0, alone / 0.5) - 0.05 * abs(frac) / 0.25 - (1.0 if blocking else 0.0)
            cands.append((score, wl.index, c, rho, frac, blocking, round(float(d), 2)))
    best = max(cands, key=lambda x: x[0])
    meta = {"eid": "wall", "wall_index": best[1], "offset_frac": best[4], "distance_m": best[6],
            "visible_fraction": round(best[3], 4),
            "candidates": [[i, f, round(sc, 4)] + (["in_object:" + ",".join(b)] if b else [])
                           for sc, i, _, _, f, b, _ in cands]}
    if best[5]:
        meta["inside_object"] = best[5]
    return replace(best[2], meta=meta)


def compute(ctx: SceneCtx, cam: CamSpec, quality: str) -> CameraPose:
    cam.validate()
    if cam.kind == "cutaway":
        return cutaway(ctx, cam, quality)
    if cam.kind in ("eye_A", "eye_B"):
        return eye(ctx, cam, quality)
    if cam.kind == "focus":
        return focus(ctx, cam, quality)
    if cam.kind == "top":
        return top(ctx, cam, quality)
    raise ValueError(cam.kind)


def standard(spec: SceneSpec, layout: Layout, quality: str = "final") -> dict[str, CameraPose]:
    ctx = SceneCtx.build(spec, layout)
    return {c.key: compute(ctx, c, quality) for c in CamSpec.standard_views()}


def focus_camera(spec: SceneSpec, layout: Layout, eid: str, quality: str = "sim") -> CameraPose:
    return compute(SceneCtx.build(spec, layout), CamSpec("focus", focus_eid=eid), quality)
