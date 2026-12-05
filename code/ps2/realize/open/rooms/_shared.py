from __future__ import annotations

from functools import lru_cache

from ... import build as B, core


def _mid_info(mid):
    m = core.catalog()["mat_by_id"].get(mid) or {}
    ps = m.get("physical_size_cm")
    return (round(ps[0] / 100.0, 3) if ps else 1.0), m.get("mean_srgb")


def surf_mat(R, surf: dict | None, hexcol: str | None, fallback: dict, keep_texture: bool = False) -> dict:
    M = R.M
    s = surf or {}
    cover = s.get("cover")
    if cover == "pattern" and s.get("pattern"):
        base = hexcol or "#d9d4ca"
        cols = [B.rgb(base), B.rgb(B.hexmix(base, "#ffffff", 0.45)), B.rgb(B.hexmix(base, "#000000", 0.3))]
        return {"pat": {"kind": s["pattern"], "cols": cols, "tile": [0.3, 0.3], "n": 4}, "rough": 0.6}
    if s.get("acg") and cover in ("material", "relief", "panels", "image", None):
        tile, ms = _mid_info(s["acg"])
        hx = s.get("tint") or hexcol
        if hx and ms and sum((a - b) ** 2 for a, b in zip(ms, core.hex2rgb(hx))) ** 0.5 > 0.35:
            if keep_texture:
                return dict(M.acg(s["acg"], tile), mul=B.rgb(hx))
            return M.paint(hx, 0.5)
        return M.acg(s["acg"], tile, tint=R.P.surf_tint(ms, hx))
    if hexcol:
        return M.paint(hexcol, 0.5)
    return fallback


def free_span(R, wall, d, h, z=0.0, step=0.1, gap=0.01):
    L = R.wall_len(wall)
    n = int(round(L / step))
    free = []
    for i in range(n):
        x, y, yaw = R.wall_xy(wall, (i + 0.5) * step, d, gap)
        free.append(not R.conflict({"id": "probe", "x": x, "y": y, "z": z, "yaw": yaw, "size": [step - 0.01, d, h]}))
    best, i = (0, 0), 0
    while i < n:
        if free[i]:
            j = i
            while j < n and free[j]:
                j += 1
            if j - i > best[1] - best[0]:
                best = (i, j)
            i = j
        else:
            i += 1
    return best[0] * step, best[1] * step


def skin(R, wall, mat, s0, s1, z0, z1, base):
    segs = [(s0, s1, z0, z1)]
    for (w, o, wd, sl, h) in R.sh["windows"]:
        if w != wall:
            continue
        out = []
        for (a, b, za, zb) in segs:
            if o + wd <= a or o >= b or sl >= zb:
                out.append((a, b, za, zb))
                continue
            if o > a:
                out.append((a, o, za, zb))
            if o + wd < b:
                out.append((o + wd, b, za, zb))
            if sl > za:
                out.append((max(a, o), min(b, o + wd), za, sl))
        segs = out
    for (a, b, za, zb) in segs:
        if b - a > 0.02 and zb - za > 0.02:
            R.put(R.proc_wall(B.skin(mat, b - a - 0.004, zb - za - 0.002), base, "wall_panel", wall, (a + b) / 2,
                              z=za, gap=0.001, placement="wall_mounted", layer="skin"))


def windows_on(R, wall):
    return [(o, o + wd, sl) for (w, o, wd, sl, h) in R.sh["windows"] if w == wall]


@lru_cache(maxsize=16)
def pool_uid(t: str, query: str):
    try:
        from .. import retrieve
        hits = retrieve.objects(query, types=[t], k=1)
        return hits[0]["uid"] if hits else None
    except Exception:
        return None


def put_pool(R, t, query, wall, s, attr="room"):
    from ..build import asset
    uid = pool_uid(t, query)
    a = asset(uid) if uid else None
    if a is None:
        R.dropped.append(f"{attr}:{t}:no_asset")
        return None
    x, y, yaw = R.wall_xy(wall, s, a["size_d_m"], 0.02)
    o = R.put(R.aobj(a, t, x, y, yaw), why=attr)
    if o is not None:
        if not hasattr(R, "open_attr"):
            R.open_attr = {}
        R.open_attr[o["id"]] = attr
    return o


PROC_SETS = {


    "counter_runs": {
        "runs": ("Along how many walls do the counters and base cabinets run?",
                 {"1": "along one wall", "2": "along two walls", "3": "along three walls"},
                 "ours (number of walls that hold a counter run)"),
        "turn": ("If the counters run along two walls, how do the two runs stand to each other?",
                 {"corner": "they meet at a corner", "facing": "they face each other across the floor"},
                 "ours (plane geometry of two runs)"),
        "block": ("Is there a counter block that stands free in the floor, away from the walls?",
                  {"no": "no", "yes": "yes, a free-standing counter block"},
                  "Holodeck (arXiv:2312.09067) global constraint edge / middle, asked for the counters"),
    },

    "table_cover": {
        "cover": ("What lies on the table top under the objects?",
                  {"none": "nothing: the table top is bare", "runner": "a narrow strip of cloth along the table",
                   "cloth": "a cloth over the whole table top", "mats": "a small mat at each place"},
                  "ours (product kinds of table linen)"),
    },

    "built_in_seat": {
        "built_in": ("Is any seat built in, such as a bench fixed along a wall?",
                     {"no": "no, every seat is a separate piece", "yes": "yes, a bench or seat fixed to a wall"},
                     "ours"),
    },
}


import math as _m

BENCH_D, BENCH_SEAT, BENCH_BACK = 0.5, 0.45, 0.85
BENCH_GAP = 0.03
SEAT_R = 1.0
COVER_T = 0.004
DROP = {"cloth": 0.22, "runner": 0.15}
RUNNER_W, MAT_W, MAT_D = 0.34, 0.45, 0.33


def focal_table(R):
    from .. import place as PLc
    return next((o for o in R.objs if o.get("type") in PLc.SIT_AT and o.get("layer") is None and not o.get("on")),
                None)


def _rot(o, lx, ly):
    c, s = _m.cos(o["yaw"]), _m.sin(o["yaw"])
    return o["x"] + c * lx - s * ly, o["y"] + s * lx + c * ly


def _local(o, x, y):
    c, s = _m.cos(o["yaw"]), _m.sin(o["yaw"])
    dx, dy = x - o["x"], y - o["y"]
    return c * dx + s * dy, -s * dx + c * dy


def seats_at(R, t) -> list:
    from .. import spec as S
    out = []
    for o in R.objs:
        if o.get("type") not in S.TYPE_GROUPS["seats"] or o.get("layer") is not None or o is t:
            continue
        lx, ly = _local(t, o["x"], o["y"])
        ex, ey = max(0.0, abs(lx) - t["size"][0] / 2), max(0.0, abs(ly) - t["size"][1] / 2)
        if _m.hypot(ex, ey) > SEAT_R:
            continue
        fx, fy = _m.sin(o["yaw"]), -_m.cos(o["yaw"])
        vx, vy = t["x"] - o["x"], t["y"] - o["y"]
        n = _m.hypot(vx, vy) or 1.0
        if (fx * vx + fy * vy) / n > 0.5:
            out.append(o)
    return out


def _footprint(o):
    from ... import core
    return core.corners(o)


def _wall_dist(R, o, w) -> float:
    xs, ys = zip(*_footprint(o))
    return {0: min(ys), 1: R.W - max(xs), 2: R.D - max(ys), 3: min(xs)}[w]


def _along(R, w, x, y) -> float:
    return {0: x, 1: y, 2: R.W - x, 3: R.D - y}[w]


def _bench_parts(R, L):
    p = core.Parts()
    p.mat("w", **R.M.wood())
    p.mat("f", **R.M.fabric(R.P.textile_hex))
    p.box([0, 0, 0.2], [L, BENCH_D, 0.4], "w")
    p.box([0, -0.05, 0.4 + (BENCH_SEAT - 0.4) / 2], [L, BENCH_D - 0.1, BENCH_SEAT - 0.4], "f")
    p.box([0, BENCH_D / 2 - 0.05, (BENCH_SEAT + BENCH_BACK) / 2], [L, 0.1, BENCH_BACK - BENCH_SEAT], "f")
    return p


def built_in_bench(R, specs, attr) -> dict:
    from .. import place as PLc
    from .. import groups as G
    s = specs.get(attr)
    if s is None or s.neutral or s.proc is None or (s.proc.params or {}).get("built_in") != "yes":
        return {}
    t = focal_table(R)

    def put_bench(w, sc, L):
        for ln in [L] + [x for x in (L - 0.3, L - 0.6, 1.2, 0.9) if 0.9 <= x < L]:
            o = R.proc_wall(_bench_parts(R, ln), "built_in_bench", "bench", w, sc, 0.0, gap=0.01)
            if not R.conflict(o):
                R.put(o)
                if hasattr(R, "open_attr"):
                    R.open_attr[o["id"]] = attr
                return o
        return None

    if t is None:
        w = PLc.anchor_wall(R, s.place.anchor if s.place else "wall_back")
        w = 2 if w is None else w
        L = min(2.0, R.wall_len(w) - 0.4)
        o = put_bench(w, R.wall_len(w) / 2, L)
        return {"attr": attr, "table": None, "wall": w, "bench": o["id"] if o else None}
    walls = sorted(range(4), key=lambda w: (_wall_dist(R, t, w), w))
    seats = seats_at(R, t)
    for w in walls[:2]:
        (px, py), (ux, uy), (nx, ny), Lw = core.wall_frame(R.sh, w)
        d0 = _wall_dist(R, t, w)
        delta = d0 - (BENCH_D + 0.01 + BENCH_GAP)
        wall_side = [o for o in seats if _wall_dist(R, o, w) < d0]
        keep = [o for o in seats if o not in wall_side]
        moved = [t] + keep
        old = {o["id"]: (o["x"], o["y"]) for o in moved}
        G.detach(R, moved + wall_side)
        for o in moved:
            o["x"], o["y"] = round(o["x"] - nx * delta, 4), round(o["y"] - ny * delta, 4)
        ok = all(not R.conflict(o) for o in moved)
        if ok:
            R.objs.extend(moved)
            xs = [_along(R, w, x, y) for (x, y) in _footprint(t)]
            L = min(3.0, max(xs) - min(xs) + 0.2)
            b = put_bench(w, (max(xs) + min(xs)) / 2, L)
            if b is not None:
                for rg in R.objs:
                    if rg.get("type") == "rug" and abs(rg["x"] - old[t["id"]][0]) < 0.05 and \
                            abs(rg["y"] - old[t["id"]][1]) < 0.05:
                        from .. import build as OB
                        rg["x"], rg["y"] = OB.clamp_rug(R, t["x"], t["y"], rg["yaw"])
                return {"attr": attr, "table": t["id"], "wall": w, "moved_m": round(delta, 3), "bench": b["id"],
                        "seats_removed": [o["id"] for o in wall_side]}
            G.detach(R, moved)
        for o in moved:
            o["x"], o["y"] = old[o["id"]]
        R.objs.extend(moved + wall_side)
    return {"attr": attr, "table": t["id"], "bench": None, "why": "no free position at the two nearest walls"}


def table_cover(R, specs, attr) -> dict:
    s = specs.get(attr)
    kind = ((s.proc.params or {}).get("cover") if s is not None and s.proc is not None and not s.neutral else None)
    t = focal_table(R)
    if kind in (None, "none") or t is None:
        return {"attr": attr, "cover": kind, "table": t["id"] if t else None, "drawn": False}
    hx = (s.colours or {}).get(s.field) or R.P.textile_hex
    sx, sy, top = t["size"][0], t["size"][1], t["z"] + t["size"][2]
    longx = sx >= sy
    cm = R.M.fabric(hx)

    def build(drape: bool):
        q = core.Parts()
        q.mat("c", **cm)
        if kind == "cloth":
            dz = DROP["cloth"] if drape else 0.0
            q.box([0, 0, dz + COVER_T / 2], [sx + 0.04, sy + 0.04, COVER_T], "c")
            if drape:
                for sg in (-1, 1):
                    q.box([0, sg * (sy / 2 + 0.02), dz / 2], [sx + 0.04, COVER_T, dz], "c")
                    q.box([sg * (sx / 2 + 0.02), 0, dz / 2], [COVER_T, sy + 0.04, dz], "c")
            return q, dz
        if kind == "runner":
            dz = DROP["runner"] if drape else 0.0
            L = (sx if longx else sy) + (0.02 if drape else -0.1)
            dims = [L, RUNNER_W, COVER_T] if longx else [RUNNER_W, L, COVER_T]
            q.box([0, 0, dz + COVER_T / 2], dims, "c")
            if drape:
                for sg in (-1, 1):
                    if longx:
                        q.box([sg * (L / 2), 0, dz / 2], [COVER_T, RUNNER_W, dz], "c")
                    else:
                        q.box([0, sg * (L / 2), dz / 2], [RUNNER_W, COVER_T, dz], "c")
            return q, dz

        spots = []
        for o in seats_at(R, t):
            lx, ly = _local(t, o["x"], o["y"])
            if abs(ly) / max(sy, 1e-3) >= abs(lx) / max(sx, 1e-3):
                spots.append((max(-sx / 2 + MAT_W / 2, min(sx / 2 - MAT_W / 2, lx)),
                              (1 if ly > 0 else -1) * (sy / 2 - MAT_D / 2 - 0.03), False))
            else:
                spots.append(((1 if lx > 0 else -1) * (sx / 2 - MAT_D / 2 - 0.03),
                              max(-sy / 2 + MAT_W / 2, min(sy / 2 - MAT_W / 2, ly)), True))
        if not spots:
            for sg in (-1, 1):
                for f in (-0.25, 0.25):
                    spots.append((f * sx, sg * (sy / 2 - MAT_D / 2 - 0.03), False) if longx else
                                 (sg * (sx / 2 - MAT_D / 2 - 0.03), f * sy, True))
        for (lx, ly, rot) in spots:
            q.box([lx, ly, COVER_T / 2], [MAT_D, MAT_W, COVER_T] if rot else [MAT_W, MAT_D, COVER_T], "c")
        return q, 0.0

    for drape in (True, False):
        q, dz = build(drape)
        lo, hi = q.bbox()
        cx, cy = _rot(t, (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2)
        o = R.proc(q, "table_cover", "table_linen", cx, cy, t["yaw"], round(top - dz, 4), on=t["id"])
        if not R.conflict(o):
            R.put(o)
            if not hasattr(R, "open_covered"):
                R.open_covered = {}
            R.open_covered[t["id"]] = COVER_T
            if hasattr(R, "open_attr"):
                R.open_attr[o["id"]] = attr
            return {"attr": attr, "cover": kind, "table": t["id"], "drawn": True, "drape": drape}
    return {"attr": attr, "cover": kind, "table": t["id"], "drawn": False, "why": "conflict"}
