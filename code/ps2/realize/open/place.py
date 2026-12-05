from __future__ import annotations

import math

from .. import core, param_layout as PL, view
from . import spec as S

GAP = {"tight": 0.3, "normal": 0.45, "loose": 0.7}
WALL_GAP = 0.04
SIDE_GAP = 0.1
SIDE_OVER = 0.6
ALONG = ("0.2", "0.5", "0.8")


SIT_AT = ("dining_table", "desk", "kids_table", "reception_desk")
WALL_FIX = tuple(t for t in S.TYPE_GROUPS["fixtures"] if t != "kitchen_island")


CAM_WALLS = (0, 1)
TALL_H = 1.2
FLOOR_H = 0.35
HANG_GAP = {"tight": 0.08, "normal": 0.2, "loose": 0.4}
HANG_STAGGER = 0.12
HANG_BAND = (0.3, 0.12)
HANG_JITTER = 0.03
CEIL_SPOTS = ((0.5, 0.5), (0.25, 0.5), (0.75, 0.5), (0.5, 0.25), (0.5, 0.75), (0.25, 0.25), (0.75, 0.75), (0.25, 0.75),
              (0.75, 0.25))


VALUES = {"anchor": S.ANCHORS, "grouping": S.GROUPINGS, "k": ("1", "2", "3"), "facing": S.FACINGS,
          "symmetry": ("yes", "no"), "spacing": S.SPACINGS, "along": ALONG}


ROOM_SPACES: dict = {}
DEFAULT_SPACE = {"fixed": [], "neutral_seats": [], "focal": None, "place": S.Place()}


def space_of(room: str) -> dict:
    from . import rooms
    rooms.ensure(room)
    return ROOM_SPACES.get(room, DEFAULT_SPACE)


def place_to_lp(p: S.Place) -> dict:
    return {"anchor": p.anchor, "along": min(ALONG, key=lambda v: abs(float(v) - p.along)), "grouping": p.grouping,
            "k": str(p.k), "symmetry": "yes" if p.symmetry else "no", "facing": p.facing, "spacing": p.spacing}


def lp_to_place(lp: dict) -> S.Place:
    return S.Place(anchor=lp["anchor"], along=float(lp["along"]), grouping=lp["grouping"], k=int(lp["k"]),
                   symmetry=lp["symmetry"] == "yes", facing=lp["facing"], spacing=lp["spacing"])


def _yaw(fx, fy) -> float:
    return math.atan2(fx, -fy)


def view_walls(walls, h: float) -> list:
    walls = list(walls)
    if h < TALL_H:
        return walls
    return [w for w in walls if w not in CAM_WALLS] + [w for w in walls if w in CAM_WALLS]


def anchor_wall(R, anchor: str) -> int | None:
    if anchor == "center":
        return None
    if anchor == "wall_window":
        return max(R.sh["windows"], key=lambda w: w[2] * w[4])[0]
    return {"wall_back": 2, "wall_left": 3, "wall_right": 1}[anchor]


def _frame(R, wall):
    if wall is None:
        return (R.W / 2, R.D / 2), (0.0, 1.0), (1.0, 0.0)
    (px, py), (ux, uy), (nx, ny), L = core.wall_frame(R.sh, wall)
    b = (-nx, -ny)
    return (px, py), b, (b[1], -b[0])


def _obj(R, pc, key, x, y, yaw, z=0.0, on=None):
    a = pc["a"]
    kw = {"on": on} if on else {}
    o = R.aobj(a, pc["type"], x, y, yaw, z, 1.0, pc.get("role"), **kw)
    if o is not None:
        if not hasattr(R, "open_attr"):
            R.open_attr = {}
        R.open_attr[o["id"]] = pc.get("attr")
        if not hasattr(R, "open_key"):
            R.open_key = {}
        R.open_key[o["id"]] = pc.get("key")
    return o


def _cluster(seats, table, lp, wall_side=True):
    gap = GAP[lp["spacing"]]
    tw, td = (table["a"]["size_w_m"], table["a"]["size_d_m"]) if table else (0.6, 0.6)
    out = [(table, 0.0, 0.0, (0.0, -1.0))] if table else []
    seats = sorted(seats, key=lambda p: -p["a"]["size_w_m"])
    f = lp["facing"]
    if f == "wall":
        xs, x = [], 0.0
        for p in seats:
            xs.append(x + p["a"]["size_w_m"] / 2)
            x += p["a"]["size_w_m"] + 0.15
        off = x / 2
        for p, cx in zip(seats, xs):
            out.append((p, cx - off, -(td / 2 + gap + p["a"]["size_d_m"] / 2), (0.0, 1.0)))
        return out
    if f == "out":
        sides = [(0, 1), (0, -1), (1, 0), (-1, 0)]
        for i, p in enumerate(seats):
            sx, sy = sides[i % 4]
            d = 0.05 + p["a"]["size_d_m"] / 2 + (i // 4) * 0.9
            out.append((p, sx * d, sy * d, (sx, sy)))
        return out
    lng, end = (("back", "front"), ("left", "right")) if tw >= td else (("left", "right"), ("back", "front"))
    sym = lp["symmetry"] == "yes"
    if f == "each_other" and drw_count():
        sym = True
    if f == "each_other":
        order = list(lng)
    elif sym:
        order = list(lng) + list(end)
    else:
        order = [lng[0], end[1]]
    if not wall_side:
        order = [x for x in order if x != "back"] or ["front"]
        if f == "each_other" or len(order) == 1:
            order = list(dict.fromkeys(order + ["front"]))
    length = {s: (tw if s in ("back", "front") else td) for s in order}
    on = {s: [] for s in order}
    used = lambda s: sum(q["a"]["size_w_m"] + SIDE_GAP for q in on[s])
    for p in seats:
        w = p["a"]["size_w_m"]
        cand = sorted(order, key=lambda s: (used(s) / max(length[s], 0.6), order.index(s))) if sym else order
        pick = next((s for s in cand if not on[s] or used(s) + w <= length[s] + SIDE_OVER), None)
        if pick is None:
            pick = min(order, key=lambda s: (used(s) / max(length[s], 0.6), order.index(s)))
        on[pick].append(p)
    for s, ps in on.items():
        tot = sum(q["a"]["size_w_m"] for q in ps) + SIDE_GAP * max(0, len(ps) - 1)
        c = -tot / 2
        for p in ps:
            u = c + p["a"]["size_w_m"] / 2
            c += p["a"]["size_w_m"] + SIDE_GAP
            d = p["a"]["size_d_m"] / 2 + gap
            if s == "back":
                out.append((p, u, td / 2 + d, (0.0, -1.0)))
            elif s == "front":
                out.append((p, u, -(td / 2 + d), (0.0, 1.0)))
            elif s == "right":
                out.append((p, tw / 2 + d, -u, (-1.0, 0.0)))
            else:
                out.append((p, -(tw / 2 + d), u, (1.0, 0.0)))
    return out


def _extent_back(slots) -> float:
    e = 0.0
    for p, lx, ly, (fx, fy) in slots:
        if p is None:
            continue
        w, d = p["a"]["size_w_m"], p["a"]["size_d_m"]
        half = d / 2 if abs(fy) > 0.5 else w / 2
        e = max(e, ly + half)
    return e


def _put_slots(R, cam, slots, origin, b, r, wall, frac, fails, name, spread=0.5):
    (ox, oy) = origin
    if wall is None:
        cx, cy = ox + r[0] * (frac - 0.5) * R.W * spread, oy + r[1] * (frac - 0.5) * R.D * spread
    else:
        L = R.wall_len(wall)
        s = (1.0 - frac) * L
        _p, (ux, uy), _n, _L = core.wall_frame(R.sh, wall)
        e = _extent_back(slots)
        cx, cy = ox + ux * s - b[0] * (WALL_GAP + e), oy + uy * s - b[1] * (WALL_GAP + e)
    placed = []
    for p, lx, ly, (fx, fy) in slots:
        x, y = cx + r[0] * lx + b[0] * ly, cy + r[1] * lx + b[1] * ly
        wf = (r[0] * fx + b[0] * fy, r[1] * fx + b[1] * fy)
        o = _obj(R, p, p["key"], x, y, _yaw(*wf))
        if o is None:
            fails.append(f"{name}:{p['key']}:no_asset")
            continue
        hf = PL.hard_fails(R, cam, o, f"{name}:{p['key']}")
        if not hf and not R.conflict(o) and _v3b(R, o):
            hf = [f"{name}:{p['key']}:collision"]
        if hf or R.put(o) is None:
            fails += hf or [f"{name}:{p['key']}:collision"]
            continue
        placed.append(o)
    return placed


def wall_run(R, pc, walls, cam=None, step=0.1):
    for wall in walls:
        L = R.wall_len(wall)
        n = int(L / step)
        for i in sorted(range(n + 1), key=lambda i: abs(i * step - L / 2)):
            x, y, yaw = R.wall_xy(wall, i * step, pc["a"]["size_d_m"], WALL_GAP)
            o = _obj(R, pc, pc["key"], x, y, yaw)
            if o is None or R.conflict(o) or _v3b(R, o):
                continue
            if cam is not None and PL.hard_fails(R, cam, o, "w"):
                continue
            return R.put(o)
    return None


def arrange_floor(R, seats, tables, others, lp) -> list:
    cam = view.EyeCam(R.sh)
    fails = []
    wall = anchor_wall(R, lp["anchor"])
    origin, b, r = _frame(R, wall)
    frac = float(lp["along"])
    table = tables[0] if tables else None
    sit = table is not None and (table["type"] in SIT_AT or table["type"] in S.TYPE_GROUPS["beds"])
    if lp["grouping"] == "edge" and sit:


        w = 2 if wall is None else wall
        o2, b2, r2 = _frame(R, w)
        slots = _cluster(seats, table, lp, wall_side=table["type"] in S.TYPE_GROUPS["beds"])
        _put_slots(R, cam, slots, o2, b2, r2, w, frac, fails, "seats0")
        wall = w
    elif lp["grouping"] == "edge":
        walls = [w for w in (2, 3, 1) if w != wall] if wall is not None else [2, 3, 1]
        walls = ([wall] if wall is not None else []) + walls
        if table is not None:
            _put_slots(R, cam, [(table, 0.0, 0.0, (0.0, -1.0))], (R.W / 2, R.D / 2), (0, 1), (1, 0), None, 0.5, fails,
                       "table")
        for p in seats:
            if wall_run(R, p, walls, cam) is None:
                fails.append(f"seats:{p['key']}:no_run")
    else:
        k = 1 if sit else int(lp["k"])
        groups = [seats[i::k] for i in range(k)]
        for g, grp in enumerate(groups):
            if not grp and g:
                continue
            fr = frac if k == 1 else (g + 0.5) / k
            if drw_count() and k > 1:
                slots = _cluster(grp, table if g == 0 else (tables[g] if g < len(tables) else None), lp)
                _put_slots(R, cam, slots, origin, b, r, wall, fr, fails, f"seats{g}", spread=CLUSTER_SPREAD)
                continue
            slots = _cluster(grp, table if g == 0 else None, lp)
            _put_slots(R, cam, slots, origin, b, r, wall, fr, fails, f"seats{g}")
    rest = [w for w in (2, 1, 3, 0) if w != wall]
    if any(p.get("dens1_mid") is not None for p in others):
        from . import dens1 as _D1
        others = _D1.mid_order(
            R, cam, others, lambda p: wall_run(R, p, view_walls(rest + ([wall] if wall is not None else []),
                                                                p["a"]["size_h_m"]), cam), fails)
    for p in others:
        if wall_run(R, p, view_walls(rest + ([wall] if wall is not None else []), p["a"]["size_h_m"]), cam) is None:
            fails.append(f"others:{p['key']}:no_run")
    return fails


def solve_floor(R, seats, tables, others, place: S.Place, rank: dict, neutral: S.Place, setup=None, pre_lp=None):
    only_others = []

    def arrange(R2, lp, preset):
        if pre_lp is not None:
            pre_lp(R2, lp)
        f = arrange_floor(R2, seats, tables, others, lp)
        if f and all(x.startswith("others:") and x.endswith(":no_run") for x in f):
            only_others.append(f)
        return f
    space = PL.LayoutSpace(values=VALUES, geo_keys=tuple(VALUES), presets={"neutral": place_to_lp(neutral)},
                           arrange=arrange, consistent=lambda lp: not (lp["grouping"] == "edge" and lp["k"] != "1"),
                           kind_tries=PL.MAX_TRIES, **({"setup": setup} if setup else {}))
    lp0 = place_to_lp(place)
    rk = {k: v for k, v in (rank or {}).items() if k in VALUES}
    for k, vals in VALUES.items():
        if k not in rk:
            rest = [v for v in vals if v != lp0[k]]
            rk[k] = dict({lp0[k]: 0.5}, **{v: round(0.4999 / len(rest), 4) for v in rest})
    raw = dict(lp0, rank=rk)
    dropped, tries = [], 0
    for _round in range(len(others) + 1):
        only_others.clear()
        lp, trace = PL.solve(R, space, raw, "neutral")
        tries += trace["tries"]
        if not trace.get("fallback") or not only_others:
            break
        f = min(only_others, key=len)
        keys = {x[len("others:"):-len(":no_run")] for x in f}
        dropped += [p["key"] for p in others if p["key"] in keys]
        others[:] = [p for p in others if p["key"] not in keys]
    trace["capacity_dropped"] = dropped
    trace["tries_all"] = tries
    return lp_to_place(lp), trace


def supports(R, kind: str) -> list:
    if kind == "sill":
        out = []
        for (w, o, wd, sill, h) in R.sh["windows"]:
            x, y, yaw = R.wall_xy(w, o + wd / 2, 0.16, 0.0)
            out.append({"id": None, "x": x, "y": y, "yaw": yaw, "w": wd - 0.1, "d": 0.14, "z": sill})
        return out
    types = {"table": S.TYPE_GROUPS["tables"] + ("sideboard", "tv_stand", "dresser", "console_table"),
             "shelf": ("bookshelf", "shelf", "cabinet", "display_case")}.get(kind, ())
    cov = getattr(R, "open_covered", {})
    out = [dict(R.top_of(o), id=o["id"]) for o in R.objs if o.get("type") in types and o.get("layer") is None]
    for t in out:
        t["z"] = round(t["z"] + cov.get(t["id"], 0.0), 4)
    return out + [dict(t) for k, t in getattr(R, "open_tops", []) if k == kind]


def add_top(R, o: dict, kind: str, inset: float = 0.04, z: float | None = None) -> None:
    if kind not in S.SURFACES:
        raise ValueError(f"support kind {kind!r} not in {S.SURFACES}")
    if not hasattr(R, "open_tops"):
        R.open_tops = []
    R.open_tops.append((kind, dict(R.top_of(o, inset=inset, z=z), id=o["id"])))


def place_small(R, pieces: list, focal: dict | None = None, hang: S.Place | None = None) -> list:
    lost = []
    spots = None
    used_wall: list = []
    lost += _ceiling(R, [pc for pc in pieces if pc["surface"] == "ceiling"], focal)
    walls = [pc for pc in pieces if pc["surface"] == "wall"]
    if hang is not None:
        lost += _wall_array(R, walls, hang, used_wall)
    else:
        lost += [pc["key"] for pc in walls if not _wall_item(R, pc, used_wall)]

    def floor_spot(pc) -> bool:
        nonlocal spots
        spots = PL.floor_spots(R) if spots is None else spots
        for (x, y) in list(spots):
            o = _obj(R, pc, pc["key"], x, y, 0.0)
            if o is not None and _try_put(R, o):
                spots.remove((x, y))
                return True
        return False

    for pc in pieces:
        a, surf = pc["a"], pc["surface"]
        if surf in ("ceiling", "wall"):
            continue
        if surf == "floor":
            if pc["type"] in WALL_FIX and wall_run(R, pc, view_walls((2, 1, 3, 0), a["size_h_m"])) is not None:
                continue
            if not floor_spot(pc):
                lost.append(pc["key"])
            continue
        order = [surf] + [k for k in ("table", "shelf", "sill", "counter") if k != surf]
        if any(_on_support(R, pc, supports(R, k)) for k in order if k in ("table", "shelf", "sill", "counter")):
            continue
        if not (a["size_h_m"] >= FLOOR_H and floor_spot(pc)):
            lost.append(pc["key"])
    return lost


def _ceiling(R, pcs: list, focal: dict | None) -> list:
    lost, by = [], {}
    for pc in pcs:
        by.setdefault(pc.get("attr"), []).append(pc)
    over = focal is not None and focal.get("type") in S.TYPE_GROUPS["tables"]
    if over:
        cx, cy, yaw = focal["x"], focal["y"], focal["yaw"]
        w, d = focal["size"][0], focal["size"][1]
        ax = (math.cos(yaw), math.sin(yaw)) if w >= d else (-math.sin(yaw), math.cos(yaw))
        L = max(w, d)
    else:
        cx, cy = R.W / 2, R.D / 2
        ax = (1.0, 0.0) if R.W >= R.D else (0.0, 1.0)
        L = max(R.W, R.D) * 0.5
    for grp in by.values():
        n = len(grp)
        step = min(1.2, max(0.5, L / n)) if n > 1 else 0.0
        for i, pc in enumerate(grp):
            off = (i - (n - 1) / 2) * step
            z = R.H - pc["a"]["size_h_m"] - 0.01
            tries = [(cx + ax[0] * off, cy + ax[1] * off)] + [(R.W * fx, R.D * fy) for fx, fy in CEIL_SPOTS]
            for (x, y) in tries:
                o = _obj(R, pc, pc["key"], x, y, 0.0, z)
                if o is not None and _try_put(R, o):
                    break
            else:
                lost.append(pc["key"])
    return lost


def _wall_array(R, pcs: list, hp: S.Place, used: list) -> list:
    if not pcs:
        return []
    if drw_count() and dense_hang(hp):
        return _wall_salon(R, pcs, hp, used)
    if getattr(hp, "n", None) is not None:
        return _wall_rows(R, pcs, hp, used)
    w0 = anchor_wall(R, hp.anchor)
    walls = ([w0] if w0 not in (None, 0) else []) + [w for w in (2, 1, 3) if w != w0]
    k = max(1, min(int(hp.k), len(pcs))) if hp.grouping == "middle" else 1
    lost = []
    for bi in range(k):
        blk = pcs[bi::k]
        ws = [pc["a"]["size_w_m"] for pc in blk]
        done = False
        for wall in walls:
            L = R.wall_len(wall)
            g = HANG_GAP[hp.spacing]
            if hp.grouping == "edge":
                g = max(g, (L - 0.4 - sum(ws)) / max(1, len(blk) - 1)) if len(blk) > 1 else g
            tot = sum(ws) + g * (len(blk) - 1)
            if tot > L - 0.2:
                continue
            c = L / 2 if hp.grouping == "edge" else ((1.0 - hp.along) * L if k == 1 else L * (bi + 0.5) / k)
            c = min(L - tot / 2 - 0.1, max(tot / 2 + 0.1, c))
            s0, objs = c - tot / 2, []
            for j, pc in enumerate(blk):
                a = pc["a"]
                dz = 0.0 if hp.symmetry else (HANG_STAGGER if j % 2 else -HANG_STAGGER)
                z = max(0.9, min(R.H - a["size_h_m"] - 0.15, 1.45 + dz - a["size_h_m"] / 2))
                sm = s0 + a["size_w_m"] / 2
                s0 += a["size_w_m"] + g
                if any(w == wall and abs(sm - s2) < (a["size_w_m"] + wd) / 2 + 0.05 for (w, s2, wd) in used):
                    break
                x, y, yaw = R.wall_xy(wall, sm, a["size_d_m"], 0.01)
                o = _obj(R, pc, pc["key"], x, y, yaw, z)
                if o is None:
                    break
                o["placement"] = "wall_mounted"
                if not _try_put(R, o):
                    break
                objs.append((o, sm, a["size_w_m"]))
            if len(objs) == len(blk):
                used += [(wall, sm, wd) for (_o, sm, wd) in objs]
                done = True
                break
            ids = {o["id"] for (o, _s, _w) in objs}
            R.objs[:] = [o for o in R.objs if o["id"] not in ids]
        if not done:
            lost += [pc["key"] for pc in blk if not _wall_item(R, pc, used)]
    return lost


def _rows(ws: list, width: float, g: float) -> list:
    rows, cur, w = [], [], 0.0
    for i, x in enumerate(ws):
        need = x if not cur else w + g + x
        if cur and need > width:
            rows.append(cur)
            cur, w = [i], x
        else:
            cur.append(i)
            w = need
    return rows + ([cur] if cur else [])


def _wall_rows(R, pcs: list, hp: S.Place, used: list) -> list:
    w0 = anchor_wall(R, hp.anchor)
    walls = ([w0] if w0 not in (None, 0) else []) + [w for w in (2, 1, 3) if w != w0]
    k = max(1, min(int(hp.k), len(pcs))) if hp.grouping == "middle" else 1
    g = HANG_GAP[hp.spacing]
    lo, hi = HANG_BAND[0], R.H - HANG_BAND[1]
    lost = []
    for bi in range(k):
        rest = pcs[bi::k]
        for wall in walls:
            if not rest:
                break
            L = R.wall_len(wall)
            span = L - 0.4 if k == 1 else L / k - 0.2
            cen = L / 2 if hp.grouping == "edge" else ((1.0 - hp.along) * L if k == 1 else L * (bi + 0.5) / k)
            ws = [pc["a"]["size_w_m"] for pc in rest]
            rows = _rows(ws, span, g)
            hs = [max(rest[i]["a"]["size_h_m"] for i in r) for r in rows]
            m = 0
            while m < len(rows) and sum(hs[:m + 1]) + g * m <= hi - lo:
                m += 1
            if m == 0:
                continue
            stack = sum(hs[:m]) + g * (m - 1)
            top = min(hi - stack / 2, max(lo + stack / 2, 1.45)) + stack / 2
            before, new, done = list(used), [], set()
            for j in range(m):
                row = rows[j]
                rw = [ws[i] for i in row]
                gg = g
                if len(rows) == 1 and hp.grouping == "edge" and len(row) > 1:
                    gg = max(g, (L - 0.4 - sum(rw)) / (len(row) - 1))
                tot = sum(rw) + gg * (len(row) - 1)
                c = min(L - tot / 2 - 0.1, max(tot / 2 + 0.1, cen))
                s0 = c - tot / 2
                zrow = top - sum(hs[:j]) - g * j - hs[j] / 2
                for jj, i in enumerate(row):
                    a = rest[i]["a"]
                    sm = s0 + a["size_w_m"] / 2
                    s0 += a["size_w_m"] + gg
                    if any(w == wall and abs(sm - s2) < (a["size_w_m"] + wd) / 2 + 0.05 for (w, s2, wd) in before):
                        continue
                    dz = 0.0 if hp.symmetry else (HANG_JITTER if (jj + j) % 2 else -HANG_JITTER)
                    z = max(lo, min(hi - a["size_h_m"], zrow - a["size_h_m"] / 2 + dz))
                    x, y, yaw = R.wall_xy(wall, sm, a["size_d_m"], 0.01)
                    o = _obj(R, rest[i], rest[i]["key"], x, y, yaw, z)
                    if o is None:
                        continue
                    o["placement"] = "wall_mounted"
                    if _try_put(R, o):
                        done.add(i)
                        new.append((wall, sm, a["size_w_m"]))
            used += new
            rest = [pc for i, pc in enumerate(rest) if i not in done]
        lost += [pc["key"] for pc in rest if not _wall_item(R, pc, used)]
    return lost


def _v3b(R, o) -> bool:
    from . import dens1 as _D1
    return _D1.v3b_reject(R, o) is not None


def _try_put(R, o) -> bool:
    if R.conflict(o) or _v3b(R, o):
        return False
    return R.put(o) is not None


def _on_support(R, pc, tops) -> bool:
    a = pc["a"]
    for t in tops:
        if a["size_w_m"] > t["w"] or a["size_d_m"] > t["d"]:
            continue
        for fx in (0.0, -0.3, 0.3, -0.15, 0.15):
            c, s = math.cos(t["yaw"]), math.sin(t["yaw"])
            dx = fx * max(0.0, t["w"] - a["size_w_m"])
            x, y = t["x"] + c * dx, t["y"] + s * dx


            sup = next((b for b in R.objs if b["id"] == t["id"]), None) if t["id"] else None
            safe = not (sup is not None and sup.get("proc") and "parts" not in sup["proc"])
            o = _obj(R, pc, pc["key"], x, y, t["yaw"], t["z"], on=t["id"] if safe else None)
            if o is not None and not safe:
                o["on"] = t["id"]
            if o is not None and _try_put(R, o):
                return True
    return False


def _wall_item(R, pc, used) -> bool:
    a = pc["a"]
    z = max(0.9, min(R.H - a["size_h_m"] - 0.15, 1.45 - a["size_h_m"] / 2))
    for wall in (2, 1, 3):
        L = R.wall_len(wall)
        for s in sorted((i * 0.1 for i in range(int(L / 0.1) + 1)), key=lambda s: abs(s - L / 2)):
            if any(w == wall and abs(s - s2) < (a["size_w_m"] + wd) / 2 + 0.25 for (w, s2, wd) in used):
                continue
            x, y, yaw = R.wall_xy(wall, s, a["size_d_m"], 0.01)
            o = _obj(R, pc, pc["key"], x, y, yaw, z)
            if o is None:
                return False
            o["placement"] = "wall_mounted"
            if _try_put(R, o):
                used.append((wall, s, a["size_w_m"]))
                return True
    return False


SALON_SIDE = (1.3, 0.55, 0.85, 0.45, 1.05, 0.65, 0.5, 0.75)
SALON_SCALE = (0.4, 2.5)
SALON_CELL = 0.05
CLUSTER_SPREAD = 0.8


def drw_count() -> bool:
    import os
    return os.environ.get("PS2_DRW_COUNT") == "1"


def dense_hang(hp) -> bool:
    return hp is not None and getattr(hp, "n", None) in ("five_nine", "ten_plus") and hp.spacing == "tight"


def _wall_salon(R, pcs: list, hp: S.Place, used: list) -> list:
    import numpy as np
    w0 = anchor_wall(R, hp.anchor)
    walls = ([w0] if w0 not in (None, 0) else []) + [w for w in (2, 3, 1) if w != w0]
    g = HANG_GAP[hp.spacing]
    lo, hi = HANG_BAND[0], R.H - HANG_BAND[1]
    items = []
    for j, pc in enumerate(pcs):
        a = pc["a"]
        sc = 1.0
        if hp.mix == "mixed":
            sc = SALON_SIDE[j % len(SALON_SIDE)] / max(a["size_w_m"], a["size_h_m"], 1e-3)
            sc = min(SALON_SCALE[1], max(SALON_SCALE[0], sc))
        items.append((pc, sc, a["size_w_m"] * sc, a["size_h_m"] * sc))
    items.sort(key=lambda t: -t[2] * t[3])
    cell = SALON_CELL
    lost = []
    for wall in walls:
        if not items:
            break
        L = R.wall_len(wall)
        s_lo = 0.15
        ns, nz = int((L - 2 * s_lo) / cell), int((hi - lo) / cell)
        if ns < 4 or nz < 4:
            continue
        occ = np.zeros((nz, ns), dtype=np.int32)

        def block(s0, s1, z0, z1):
            i0, i1 = max(0, int((s0 - s_lo) / cell)), min(ns, int(math.ceil((s1 - s_lo) / cell)))
            k0, k1 = max(0, int((z0 - lo) / cell)), min(nz, int(math.ceil((z1 - lo) / cell)))
            if i1 > i0 and k1 > k0:
                occ[k0:k1, i0:i1] = 1
        for (w, s0, s1, z0, z1, _kind) in core.openings(R.sh):
            if w == wall:
                block(s0 - 0.05, s1 + 0.05, z0 - 0.05, z1 + 0.05)
        (px, py), (ux, uy), (nx, ny), _L = core.wall_frame(R.sh, wall)
        for o in R.objs:
            if o.get("layer") is not None or o.get("placement") in ("wall_mounted", "ceiling"):
                continue
            rr = math.hypot(o["size"][0], o["size"][1]) / 2
            s = (o["x"] - px) * ux + (o["y"] - py) * uy
            dist = (o["x"] - px) * nx + (o["y"] - py) * ny
            if dist - rr < 0.25:
                block(s - rr, s + rr, -1.0, (o.get("z") or 0.0) + o["size"][2] + 0.05)
        cs = L / 2 if hp.grouping == "edge" else (1.0 - hp.along) * L
        cz = (lo + hi) / 2
        rest = []
        for (pc, sc, w, h) in items:
            cw, ch = int(math.ceil((w + g) / cell)), int(math.ceil((h + g) / cell))
            if cw > ns or ch > nz:
                rest.append((pc, sc, w, h))
                continue
            S2 = np.zeros((nz + 1, ns + 1), dtype=np.int32)
            S2[1:, 1:] = occ.cumsum(0).cumsum(1)
            tot = S2[ch:, cw:] - S2[:-ch, cw:] - S2[ch:, :-cw] + S2[:-ch, :-cw]
            kz, ks = np.nonzero(tot == 0)
            if not len(kz):
                rest.append((pc, sc, w, h))
                continue
            sm = s_lo + ks * cell + cw * cell / 2
            zm = lo + kz * cell + ch * cell / 2
            dd = ((sm - cs) / (L / 2)) ** 2 + ((zm - cz) / ((hi - lo) / 2)) ** 2
            ok = False
            for idx in np.argsort(dd, kind="stable")[:60]:
                s_c, z_c = float(sm[idx]), float(zm[idx])
                a = pc["a"]
                x, y, yaw = R.wall_xy(wall, s_c, a["size_d_m"] * sc, 0.01)
                o = R.aobj(a, pc["type"], x, y, yaw, round(z_c - h / 2, 4), sc, pc.get("role"))
                if o is None:
                    break
                if not hasattr(R, "open_attr"):
                    R.open_attr = {}
                if not hasattr(R, "open_key"):
                    R.open_key = {}
                o["placement"] = "wall_mounted"
                if _try_put(R, o):
                    R.open_attr[o["id"]] = pc.get("attr")
                    R.open_key[o["id"]] = pc.get("key")
                    occ[kz[idx]:kz[idx] + ch, ks[idx]:ks[idx] + cw] = 1
                    used.append((wall, s_c, w))
                    ok = True
                    break
            if not ok:
                rest.append((pc, sc, w, h))
        items = rest
    for (pc, _sc, _w, _h) in items:
        if not _wall_item(R, pc, used):
            lost.append(pc["key"])
    return lost
