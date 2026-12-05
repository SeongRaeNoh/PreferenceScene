from __future__ import annotations

import math
from itertools import combinations, product

THRESH = 0.5
EPS = 1e-6
DENSITY = 5000.0
NMIN, NMAX = 64, 512
SIDE = {"left": ("x", -1), "right": ("x", 1), "front": ("y", -1), "back": ("y", 1), "top": ("z", 1), "bottom": ("z", -1)}
BANDS = {"next_to": (0.0, 0.5), "near": (0.5, 1.5), "across_from": (1.5, 4.0), "far": (4.0, math.inf)}
OO_TYPES = ("inside_of", "outside_of", "face_to", "side_of", "side_region", "long_short_side_of", "on_top",
            "middle_of", "surround", "next_to", "near", "across_from", "far")
OA_TYPES = ("inside_room", "middle_of_room", "next_to", "near", "across_from", "far", "on_wall", "against_wall",
            "corner_of_room", "hang_from_ceiling")


def _box(o):
    hx, hy, hz = o["size"][0] / 2, o["size"][1] / 2, o["size"][2] / 2
    return (o["x"], o["y"], o.get("z", 0.0) + hz), (hx, hy, hz), math.cos(o["yaw"]), math.sin(o["yaw"])


def local(o, p):
    (cx, cy, cz), _, c, s = _box(o)
    dx, dy = p[0] - cx, p[1] - cy
    return c * dx + s * dy, -s * dx + c * dy, p[2] - cz


def points(o):
    (cx, cy, cz), (hx, hy, hz), c, s = _box(o)
    vol = max(8 * hx * hy * hz, EPS)
    n = min(NMAX, max(NMIN, int(vol * DENSITY)))
    step = (vol / n) ** (1 / 3)
    k = [max(2, min(16, round(2 * h / step))) if h > 0 else 1 for h in (hx, hy, hz)]
    while k[0] * k[1] * k[2] > NMAX:
        i = k.index(max(k))
        k[i] -= 1
    g = [[(-h + (i + 0.5) * 2 * h / n_) for i in range(n_)] for h, n_ in zip((hx, hy, hz), k)]
    return [(cx + c * u - s * v, cy + s * u + c * v, cz + w) for u in g[0] for v in g[1] for w in g[2]]


def _contains(B, pts):
    _, (hx, hy, hz), _, _ = _box(B)
    out = []
    for p in pts:
        u, v, w = local(B, p)
        out.append(abs(u) <= hx + EPS and abs(v) <= hy + EPS and abs(w) <= hz + EPS)
    return out


def _at_side(B, pts, side, no_contain, margin):
    ax, sg = SIDE[side]
    _, h, _, _ = _box(B)
    i = "xyz".index(ax)
    ref = h[i] if no_contain else 0.0
    out = []
    for p in pts:
        q = local(B, p)
        ok = (q[i] >= ref - EPS) if sg > 0 else (q[i] <= -ref + EPS)
        if ok and margin >= 0:
            ok = all(abs(q[j]) <= h[j] * (1 + margin) for j in range(3) if j != i)
        out.append(ok)
    return out


def _frac(flags):
    return sum(flags) / len(flags) if flags else 0.0


def corners2(o):
    (cx, cy, _), (hx, hy, _), c, s = _box(o)
    return [(cx + c * dx - s * dy, cy + s * dx + c * dy) for dx, dy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]


def _seg_dist(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    L = ax * ax + ay * ay
    t = 0.0 if L <= 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


def _seg_x(a, b, c, d):
    def cr(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2, d3, d4 = cr(c, d, a), cr(c, d, b), cr(a, b, c), cr(a, b, d)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def _in_poly(p, poly):
    sgn = None
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        c = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        if abs(c) < 1e-12:
            continue
        if sgn is None:
            sgn = c > 0
        elif sgn != (c > 0):
            return False
    return True


def poly_dist(pa, pb):
    if len(pa) > 2 and any(_in_poly(p, pa) for p in pb) or len(pb) > 2 and any(_in_poly(p, pb) for p in pa):
        return 0.0
    ea = [(pa[i], pa[(i + 1) % len(pa)]) for i in range(len(pa))] if len(pa) > 2 else [(pa[0], pa[1])]
    eb = [(pb[i], pb[(i + 1) % len(pb)]) for i in range(len(pb))] if len(pb) > 2 else [(pb[0], pb[1])]
    if any(_seg_x(a, b, c, d) for a, b in ea for c, d in eb):
        return 0.0
    return min(min(_seg_dist(p, c, d) for p in pa for c, d in eb), min(_seg_dist(p, a, b) for p in pb for a, b in ea))


def _zgap(a0, a1, b0, b1):
    return max(0.0, b0 - a1, a0 - b1)


def box_dist(a, b):
    d2 = poly_dist(corners2(a), corners2(b))
    za, zb = a.get("z", 0.0), b.get("z", 0.0)
    dz = _zgap(za, za + a["size"][2], zb, zb + b["size"][2])
    return math.hypot(d2, dz)


def dscore(d, rng, std=0.25):
    if rng[0] < d < rng[1]:
        return 1.0
    e = min(abs(d - rng[0]), abs(d - rng[1]))
    return math.exp(-e * e / (2 * std * std))


def face_to(t, a):
    f = (math.sin(t["yaw"]), -math.cos(t["yaw"]))
    (acx, acy, acz), (ahx, ahy, ahz), c, s = _box(a)
    hits = []
    for p in points(t):
        if abs(p[2] - acz) > ahz + EPS:
            continue
        u, v, _ = local(a, p)
        du, dv = c * f[0] + s * f[1], -s * f[0] + c * f[1]
        lo, hi = -math.inf, math.inf
        for q, dq, h in ((u, du, ahx), (v, dv, ahy)):
            if abs(dq) < 1e-12:
                if abs(q) > h:
                    lo, hi = 1, 0
                    break
                continue
            t1, t2 = (-h - q) / dq, (h - q) / dq
            lo, hi = max(lo, min(t1, t2)), min(hi, max(t1, t2))
        if lo > hi or hi < 0:
            continue
        r = lo if lo >= 0 else hi
        hits.append((p[0] + r * f[0], p[1] + r * f[1]))
    if not hits:
        return 0.0
    mx, my = sum(h[0] for h in hits) / len(hits), sum(h[1] for h in hits) / len(hits)
    vx, vy = mx - t["x"], my - t["y"]
    n = math.hypot(vx, vy) + EPS
    dot = max(-1.0, min(1.0, (f[0] * vx + f[1] * vy) / n))
    return max(0.0, min(1.0, 1 - math.degrees(math.acos(dot)) / 30.0))


def long_short_side_of(t, a, side):
    w, d = a["size"][0], a["size"][1]
    if abs(w - d) < 1e-8:
        return 0.0
    ax = ("x" if w < d else "y") if side == "long" else ("x" if w > d else "y")
    pts = points(t)
    sp = {"x": ("right", "left"), "y": ("back", "front")}[ax]
    return max(_frac(_at_side(a, pts, sp[0], False, 1e-9)), _frac(_at_side(a, pts, sp[1], False, 1e-9)))


def surround(ts, a):
    n = len(ts)
    if n < 3:
        return 0.0
    _, _, _, _ = _box(a)
    ac = _box(a)[0]
    dirs, dists = [], []
    for t in ts:
        c = _box(t)[0]
        v = (c[0] - ac[0], c[1] - ac[1], c[2] - ac[2])
        L = math.sqrt(sum(x * x for x in v)) + EPS
        dirs.append(tuple(x / L for x in v))
        dists.append(L)
    angs = []
    for i in range(n):
        pos, neg = [], []
        for j in range(n):
            if i == j:
                continue
            di, dj = dirs[i], dirs[j]
            dot = max(-1.0, min(1.0, sum(x * y for x, y in zip(di, dj))))
            ang = math.acos(dot)
            if di[0] * dj[1] - di[1] * dj[0] < 0:
                ang = -ang
            (pos if ang > 0 else neg).append(ang)
        angs.append(min(pos) if pos else (max(neg) if neg else 0.0))
    ideal_d = sorted(dists)[n // 2] if n % 2 else (sorted(dists)[n // 2 - 1] + sorted(dists)[n // 2]) / 2
    ideal_a = 2 * math.pi / n
    sc = 0.0
    for i in range(n):
        dd = max(0.0, min(1.0, abs(dists[i] - ideal_d) / ideal_d))
        da = max(0.0, min(1.0, abs(angs[i] - ideal_a) / ideal_a))
        sc += (1.0 / n) * ((1 - dd) ** 2 * 0.5 + (1 - da) ** 2 * 0.5)
    return sc


def oo_score(typ, t, a, side=None, ts=None):
    if typ == "inside_of":
        return _frac(_contains(a, points(t)))
    if typ == "outside_of":
        return 1.0 - _frac(_contains(a, points(t)))
    if typ == "face_to":
        return face_to(t, a)
    if typ == "side_of":
        return _frac(_at_side(a, points(t), side, True, 0.25))
    if typ == "side_region":
        pts = points(t)
        return _frac([x and y for x, y in zip(_at_side(a, pts, side, False, 1e-9), _contains(a, pts))])
    if typ == "long_short_side_of":
        return long_short_side_of(t, a, side)
    if typ == "on_top":
        return _frac(_at_side(a, points(t), "top", True, 1e-9))
    if typ == "middle_of":
        return math.exp(-((t["x"] - a["x"]) ** 2 + (t["y"] - a["y"]) ** 2) / (2 * 0.25 ** 2))
    if typ == "surround":
        return surround(ts or [t], a)
    if typ in BANDS:
        return dscore(box_dist(t, a), BANDS[typ], 0.25)
    raise ValueError(f"unknown object-object relationship {typ!r}")


def walls(sh):
    W, D = sh["W"], sh["D"]
    return [((0, 0), (W, 0)), ((W, 0), (W, D)), ((W, D), (0, D)), ((0, D), (0, 0))]


def wall_dist(o, sh, k):
    cs = corners2(o)
    W, D = sh["W"], sh["D"]
    return max(0.0, min({0: lambda p: p[1], 1: lambda p: W - p[0], 2: lambda p: D - p[1], 3: lambda p: p[0]}[k](p)
                         for p in cs))


def opening_rects(sh, kind):
    from .core import openings, wall_frame
    out = []
    for (w, s0, s1, z0, z1, k) in openings(sh):
        if k != kind:
            continue
        (px, py), (ux, uy), _, _ = wall_frame(sh, w)
        out.append((((px + ux * s0, py + uy * s0), (px + ux * s1, py + uy * s1)), z0, z1, w))
    return out


def opening_dist(o, seg, z0, z1):
    z = o.get("z", 0.0)
    return math.hypot(poly_dist(corners2(o), list(seg)), _zgap(z, z + o["size"][2], z0, z1))


def inside_room(o, sh):
    pts = points(o)
    return _frac([-EPS <= p[0] <= sh["W"] + EPS and -EPS <= p[1] <= sh["D"] + EPS for p in pts])


def oa_score(typ, o, sh, arch="wall"):
    if typ == "inside_room":
        return inside_room(o, sh)
    if typ == "middle_of_room":
        dist = math.hypot(o["x"] - sh["W"] / 2, o["y"] - sh["D"] / 2)
        room, size = (sh["W"] + sh["D"]) / 2, max(o["size"][0], o["size"][1])
        std = 1.0 * (0.5 * size + 1.0 * (1 - size / room))
        return math.exp(-dist * dist / (2 * std * std))
    if typ in ("on_wall", "against_wall"):
        rng, std = ((0.0, 0.01), 0.01) if typ == "on_wall" else ((0.0, 0.3), 0.1)
        side = inside_room(o, sh)
        return max(side * dscore(wall_dist(o, sh, k), rng, std) for k in range(4))
    if typ == "corner_of_room":
        if inside_room(o, sh) < 0.5:
            return 0.0
        s = [dscore(wall_dist(o, sh, k), (0.0, 0.8), 0.25) for k in range(4)]
        return max(s[k] * s[(k + 1) % 4] for k in range(4))
    if typ == "hang_from_ceiling":
        return dscore(max(0.0, sh["H"] - o.get("z", 0.0) - o["size"][2]), (0.0, 0.01), 0.03)
    if typ in BANDS:
        if arch == "wall":
            ds = [wall_dist(o, sh, k) for k in range(4)]
        elif arch in ("door", "window"):
            ds = [opening_dist(o, seg, z0, z1) for (seg, z0, z1, _) in opening_rects(sh, arch)]
        else:
            raise ValueError(f"{typ} needs wall, door or window, not {arch!r}")
        return max((dscore(d, BANDS[typ], 0.25) for d in ds), default=0.0)
    raise ValueError(f"unknown object-architecture relationship {typ!r}")


def parse(value: str) -> dict:
    p = value.split(",")
    q, k, rel = p[0], int(p[1]), p[2]
    typ, _, side = rel.partition(":")
    if len(p) >= 6 and p[3].isdigit():
        if typ not in OO_TYPES:
            raise ValueError(f"{value!r}: {typ!r} is not one of SceneEval's 13 object-object types")
        return {"kind": "oo", "q": q, "k": k, "type": typ, "side": side or None, "anchor": p[4], "targets": p[5:]}
    if len(p) == 5:
        if typ not in OA_TYPES:
            raise ValueError(f"{value!r}: {typ!r} is not one of SceneEval's 10 object-architecture types")
        return {"kind": "oa", "q": q, "k": k, "type": typ, "side": None, "object": p[3], "arch": p[4]}
    raise ValueError(f"{value!r} is not a SceneEval relationship tuple")


def compare(q, n, k):
    return {"eq": n == k, "lt": n < k, "gt": n > k, "le": n <= k, "ge": n >= k}[q]


def pair_score(r, t, a, ts=None):
    return oo_score(r["type"], t, a, r["side"], ts)


def evaluate(r: dict, objs: list, sh: dict, members) -> dict:
    if r["kind"] == "oa":
        cand = members(r["object"], objs)
        sat = [o["id"] for o in cand if oa_score(r["type"], o, sh, r["arch"]) > THRESH]
        return {"n": len(sat), "ok": bool(cand) and compare(r["q"], len(sat), r["k"]), "satisfied": sat,
                "present": bool(cand)}
    anchors = members(r["anchor"], objs)
    need = {}
    for c in r["targets"]:
        need[c] = need.get(c, 0) + 1
    pools = {c: members(c, objs) for c in need}
    if not anchors or any(len(pools[c]) < m for c, m in need.items()):
        return {"n": 0, "ok": False, "satisfied": [], "present": False}
    sat = []
    for a, *groups in product(anchors, *[list(combinations(pools[c], m)) for c, m in need.items()]):
        ts = [t for g in groups for t in g]
        if any(t["id"] == a["id"] for t in ts):
            continue
        if r["type"] == "surround":
            ok = surround(ts, a) > THRESH
        else:
            ok = pair_score(r, ts[0], a) > THRESH
        if ok:
            sat.append([a["id"]] + [t["id"] for t in ts])
    return {"n": len(sat), "ok": compare(r["q"], len(sat), r["k"]), "satisfied": sat, "present": True}
