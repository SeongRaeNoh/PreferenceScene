from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

VERSION = "q2-1"
EYE_MIN, EYE_MAX, EYE_A, EYE_B = 1.0, 1.6, 0.6, 0.7
FLAT_H, FLAT_EL = 0.1, 50.0
CEIL_GAP = 0.3
N_AZ = 16
BACK_MAX_DEG = 75.0
BACK_WALL_D = 0.15
WALL_MARGIN = 0.25
OBJ_PAD = 0.1
MAX_FILL = 0.95
TIGHT_FILL = 0.9
LENS_MIN = 24.0
FRONT_W = 0.12
NEAR_WALL_DEPTH = 0.6
STEP = 0.05
VERSION_Q4 = "q4-1"
FLAT_ABOVE_EL = 60.0
FLAT_ABOVE_FILL = 0.85


def eye_height(box, H: float) -> float:
    top = box.centre[2] + box.half[2]
    return min(max(EYE_A * top + EYE_B, EYE_MIN), EYE_MAX, H - CEIL_GAP)


def _front(box) -> np.ndarray:
    return np.array([math.sin(box.yaw), -math.cos(box.yaw)])


def _extent_along(box, u) -> float:
    c, s = math.cos(box.yaw), math.sin(box.yaw)
    lx, ly = c * u[0] + s * u[1], -s * u[0] + c * u[1]
    return abs(box.half[0] * lx) + abs(box.half[1] * ly)


def _has_back(ctx, eid: str, box, G) -> bool:
    if ctx.placements.get(eid) in ("wall", "corner", "wall_mounted"):
        return True
    f = _front(box)
    back = (box.centre[0] - f[0] * box.half[1], box.centre[1] - f[1] * box.half[1])
    return G.dist_to_boundary(back, ctx.shell.polygon) < BACK_WALL_D


def _room_limit(ctx, xy, u, r0: float, r_max: float, G) -> float:
    poly = ctx.shell.polygon
    last, seen = None, False
    r = r0
    while r <= r_max + 1e-9:
        p = (xy[0] + u[0] * r, xy[1] + u[1] * r)
        ok = G.point_in_polygon(p, poly) and G.dist_to_boundary(p, poly) >= WALL_MARGIN
        if ok:
            seen, last = True, r
        elif seen:
            break
        r += STEP
    return last if last is not None else -1.0


def _cam_at(C, base, target, u, r, zf):
    loc = np.array([target[0] + u[0] * r, target[1] + u[1] * r, zf(r)])
    return replace(base, location=tuple(map(float, loc)), rotation=C.look_at(loc, target)), loc


def _fill(C, cam, pts) -> float:
    _, zc = C.project(cam, pts)
    return C.fill_ratio(cam, pts) if (zc > 0.02).all() else math.inf


def _fit_r(C, base, pts, target, u, zf, fill, r_lo, r_hi=40.0) -> float:
    lo, hi = max(r_lo, 0.05), max(r_hi, r_lo + 0.01)
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        c, _ = _cam_at(C, base, target, u, mid, zf)
        if _fill(C, c, pts) > fill:
            lo = mid
        else:
            hi = mid
    return hi


def _search(ctx, cam, quality):
    from facet.render import cameras as C
    from facet.render import geometry as G
    from facet.render import obb_vis
    eid = cam.focus_eid
    w, h, spp = C._resolution(cam, quality)
    lens, fill = C._p(cam, "lens_mm"), C._p(cam, "fill")
    base = C.CameraPose(cam.key, "focus", (0.0, 0.0, 0.0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), lens, w, h, spp,
                        clip=(0.02, 100.0))
    box = ctx.box(eid)
    H = ctx.shell.height
    target = np.asarray(box.centre, float)
    pts = box.corners()
    z_eye = eye_height(box, H)
    front = _front(box)
    flat = 2 * box.half[2] < FLAT_H and box.centre[2] < 0.2
    if flat:
        tan_el = math.tan(math.radians(FLAT_EL))
        r_ceil = (H - CEIL_GAP - target[2]) / tan_el

        def zf(r):
            return float(target[2] + r * tan_el)
    else:
        r_ceil = 40.0

        def zf(r):
            return z_eye
    has_front = not flat
    back = has_front and _has_back(ctx, eid, box, G)
    if has_front:
        a0 = math.degrees(math.atan2(front[1], front[0]))
    else:
        a0 = math.degrees(math.atan2(ctx.centre[1] - target[1], ctx.centre[0] - target[0]))
    cands = []
    for k in range(N_AZ):
        az = a0 + k * 360.0 / N_AZ
        u = np.array([math.cos(math.radians(az)), math.sin(math.radians(az))])
        cos_f = float(np.dot(u, front)) if has_front else 1.0
        if back and cos_f < math.cos(math.radians(BACK_MAX_DEG)):
            cands.append((-math.inf, az, None, {"reject": "behind"}))
            continue
        r0 = 0.3 if flat else _extent_along(box, u) + STEP
        r_fit = _fit_r(C, base, pts, target, u, zf, fill, r0, 40.0 if not flat else max(r_ceil, r0 + 0.01))
        r_in = min(_room_limit(ctx, target, u, r0, max(r_fit, r0), G), r_ceil)
        if r_in <= 0:
            cands.append((-math.inf, az, None, {"reject": "no_room"}))
            continue
        r = min(r_fit, r_in)
        c, loc = _cam_at(C, base, target, u, r, zf)
        f = _fill(C, c, pts)
        lens_used = lens
        if f > MAX_FILL and math.isfinite(f) and lens * TIGHT_FILL / f >= LENS_MIN:
            lens_used = lens * TIGHT_FILL / f
            c = replace(c, lens_mm=lens_used)
            f = _fill(C, c, pts)
        tight = f > MAX_FILL
        blocked = ctx.inside_object(loc, OBJ_PAD, exclude=(eid,))
        while blocked and r - 0.1 >= r0:
            c2, loc2 = _cam_at(C, base, target, u, r - 0.1, zf)
            c2 = replace(c2, lens_mm=lens_used)
            f2 = _fill(C, c2, pts)
            if f2 > MAX_FILL:
                break
            r, c, loc, f = r - 0.1, c2, loc2, f2
            blocked = ctx.inside_object(loc, OBJ_PAD, exclude=(eid,))
        hide = ctx.hidden(loc)
        c = replace(c, hide_groups=hide, hide_eids=ctx.hidden_eids(hide))
        occ = ctx.occluders(hide, exclude=(eid,))
        dist = float(np.linalg.norm(loc - target))
        rho, alone, near = obb_vis.focus_stats(c, box, occ, NEAR_WALL_DEPTH * dist)
        score = rho - near - (0.5 if tight else 0.0) - (1.0 if blocked else 0.0) + FRONT_W * cos_f
        cands.append((score, az, c, {"rho": rho, "alone": alone, "near": near, "fill": f, "tight": tight,
                                     "blocked": blocked, "r": r, "r_fit": r_fit, "r_in": r_in, "lens": lens_used}))
    return cands, target, flat


def _flat_above(ctx, cam, quality, az):
    from facet.render import cameras as C
    from facet.render import geometry as G
    from facet.render import obb_vis
    eid = cam.focus_eid
    w, h, spp = C._resolution(cam, quality)
    lens = C._p(cam, "lens_mm")
    base = C.CameraPose(cam.key, "focus", (0.0, 0.0, 0.0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), lens, w, h, spp,
                        clip=(0.02, 100.0))
    box = ctx.box(eid)
    target = np.asarray(box.centre, float)
    pts = box.corners()
    v = np.asarray(C._dir(az, FLAT_ABOVE_EL), float)

    def pose(d):
        loc = target + v * d
        return replace(base, location=tuple(map(float, loc)), rotation=C.look_at(loc, target)), loc
    lo, hi = 0.3, 60.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if _fill(C, pose(mid)[0], pts) > FLAT_ABOVE_FILL:
            lo = mid
        else:
            hi = mid
    d = hi
    c, loc = pose(d)
    while G.inside_shell_band(ctx.shell, loc):
        d += STEP
        c, loc = pose(d)
    f = _fill(C, c, pts)
    hide = ctx.hidden(loc)
    c = replace(c, hide_groups=hide, hide_eids=ctx.hidden_eids(hide))
    occ = ctx.occluders(hide, exclude=(eid,))
    rho, alone, near = obb_vis.focus_stats(c, box, occ, NEAR_WALL_DEPTH * d)
    r = float(np.hypot(loc[0] - target[0], loc[1] - target[1]))
    return c, {"rho": rho, "alone": alone, "near": near, "fill": f, "tight": f > MAX_FILL, "blocked": [],
               "r": r, "lens": lens, "position": "above"}


def box_area_share(cam, box) -> float:
    from facet.render import cameras as C
    uv, zc = C.project(cam, box.corners())
    if not (zc > 0.02).all():
        return 1.0
    a = cam.height / cam.width
    w = min(uv[:, 0].max(), 0.5) - max(uv[:, 0].min(), -0.5)
    h = min(uv[:, 1].max(), a / 2) - max(uv[:, 1].min(), -a / 2)
    return float(max(w, 0.0) * max(h, 0.0) / a)


def focus(ctx, cam, quality):
    eid = cam.focus_eid
    if eid in ("wall", "floor"):
        return _FACET_FOCUS(ctx, cam, quality)
    cands, target, flat = _search(ctx, cam, quality)
    best = max(cands, key=lambda x: x[0])
    q4 = None
    if best[2] is not None and Q4_ENABLED:
        if flat and best[3]["tight"]:
            c2, m2 = _flat_above(ctx, cam, quality, best[1])
            q4 = {"rule": "flat_above", "elevation_deg": FLAT_ABOVE_EL, "fill_target": FLAT_ABOVE_FILL,
                  "q2": {"azimuth_deg": round(best[1] % 360, 2), "fill": round(float(best[3]["fill"]), 3),
                         "camera_z": round(best[2].location[2], 3), "tight": True}}
            best = (None, best[1], c2, m2)
    if best[2] is None:
        return _FACET_FOCUS(ctx, cam, quality)
    c, m = best[2], best[3]
    el = math.degrees(math.atan2(target[2] - c.location[2], m["r"]))
    meta = {"eid": eid, "ps2_focus": VERSION if q4 is None else VERSION_Q4, "azimuth_deg": round(best[1] % 360, 2),
            "elevation_deg": round(-el, 2), "camera_z": round(c.location[2], 3), "distance_xy": round(m["r"], 3),
            "visible_fraction": round(m["rho"], 4), "alone_share": round(m["alone"], 4),
            "fill": round(float(m["fill"]), 3), "near_wall_share": round(float(m["near"]), 4),
            "tight": bool(m["tight"]), "lens_mm": round(float(m["lens"]), 2), "position": m.get("position", "inside"),
            "candidates": [[round(a % 360, 1), None if s == -math.inf else round(s, 4)] for s, a, *_ in cands]}
    if m["blocked"]:
        meta["inside_object"] = m["blocked"]
    if q4 is not None:
        meta["q4"] = q4
    return replace(c, meta=meta)


Q4_ENABLED = True


_FACET_FOCUS = None


def install() -> bool:
    global _FACET_FOCUS
    from facet.render import cameras as C
    if getattr(C.focus, "__module__", "") == __name__:
        return False
    _FACET_FOCUS = C.focus
    C.focus = focus
    return True
