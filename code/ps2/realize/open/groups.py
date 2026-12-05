from __future__ import annotations

import math

from .. import core, param_layout as PL, view
from . import place as PLc, spec as S

WORK_T = ("desk", "dining_table", "reception_desk", "kids_table", "console_table")
SEAT_T = frozenset(S.TYPE_GROUPS["seats"])
STORE_T = frozenset(S.TYPE_GROUPS["storage"])
WORK_H = {"seated": 0.75, "standing": 1.05}
CHAIR_GAP = 0.05
WALL_GAP = 0.04
PASSAGE = 0.6
STEP = 0.1


def front(yaw: float) -> tuple[float, float]:
    return math.sin(yaw), -math.cos(yaw)


def yaw_of(fx: float, fy: float) -> float:
    return math.atan2(fx, -fy)


def owned(R, attrs, types) -> list:
    oa = getattr(R, "open_attr", {})
    return [o for o in R.objs if oa.get(o["id"]) in attrs and o.get("type") in types and o.get("layer") is None
            and not o.get("on") and o.get("placement") != "wall_mounted" and not str(o["asset"]).startswith("ps2:")]


def detach(R, objs) -> None:
    ids = {o["id"] for o in objs}
    R.objs[:] = [o for o in R.objs if o["id"] not in ids]


def put_all(R, cam, objs) -> bool:
    done = []
    for o in objs:
        if R.conflict(o) or (cam is not None and PL.hard_fails(R, cam, o, "hook")):
            detach(R, done)
            return False
        R.objs.append(o)
        done.append(o)
    return True


def posed(o: dict, x: float, y: float, yaw: float) -> dict:
    return dict(o, x=round(x, 4), y=round(y, 4), yaw=round(yaw, 5))


def swap_asset(o: dict, a: dict) -> dict:
    o2 = dict(o, asset=a["uid"], type=a["type"], size=[round(a["size_w_m"], 4), round(a["size_d_m"], 4),
                                                       round(a["size_h_m"], 4)])
    o2.pop("hsv_tint", None)
    return o2


def spec_uids(spec, t: str) -> list:
    return [u for ob in (spec.objects if spec is not None else []) if ob.type == t for u in ob.uids]


def by_height(R, o: dict, spec, target: float) -> dict:
    from . import build as OB
    cands = [o["asset"]] + [u for u in spec_uids(spec, o["type"]) if u != o["asset"]]
    best = None
    for u in cands:
        a = OB.asset(u)
        if a is None or a["type"] != o["type"]:
            continue
        if best is None or abs(a["size_h_m"] - target) < abs(best["size_h_m"] - target) - 1e-6:
            best = a
    return o if best is None or best["uid"] == o["asset"] else swap_asset(o, best)


def wall_positions(R, wall: int, length: float, along: float):
    L = R.wall_len(wall)
    lo, hi = length / 2 + 0.02, L - length / 2 - 0.02
    if hi < lo:
        return []
    s0 = min(hi, max(lo, (1.0 - along) * L))
    n = int((hi - lo) / STEP) + 1
    return sorted({round(lo + i * STEP, 3) for i in range(n)} | {round(s0, 3)}, key=lambda s: (abs(s - s0), s))


def wall_order(R, anchor: str) -> list:
    w = PLc.anchor_wall(R, anchor)
    rest = [x for x in (2, 3, 1, 0) if x != w]
    return ([w] if w is not None else []) + rest


def run_on_wall(R, pieces: list, wall: int, s: float) -> list:
    tot = sum(p["size"][0] for p in pieces) + 0.02 * (len(pieces) - 1)
    x0 = s + tot / 2
    out = []
    for p in pieces:
        w = p["size"][0]
        si = x0 - w / 2
        x, y, yaw = R.wall_xy(wall, si, p["size"][1], WALL_GAP)
        out.append(posed(p, x, y, yaw))
        x0 -= w + 0.02
    return out


def seat_poses(t: dict, seats: list, sides=("front", "back", "ends")) -> list:
    if not seats:
        return []
    w, d = t["size"][0], t["size"][1]
    fx, fy = front(t["yaw"])
    lx, ly = math.cos(t["yaw"]), math.sin(t["yaw"])
    cw = max(s["size"][0] for s in seats)
    per_side = max(1, int((w + 0.1) // (cw + 0.1)))
    n = len(seats)
    nf = min(per_side, n if "back" not in sides else max(1, math.ceil(n / 2)))
    nb = min(per_side, n - nf) if "back" in sides else 0
    ne = min(2, n - nf - nb) if "ends" in sides else 0
    out, i = [], 0
    for side, k in ((1, nf), (-1, nb)):
        for j in range(k):
            s = seats[i]
            i += 1
            off = (j - (k - 1) / 2) * (w / max(k, 1))
            dist = d / 2 + CHAIR_GAP + s["size"][1] / 2
            x, y = t["x"] + side * fx * dist + lx * off, t["y"] + side * fy * dist + ly * off
            out.append(posed(s, x, y, yaw_of(-side * fx, -side * fy)))
    for j in range(ne):
        s = seats[i]
        i += 1
        side = 1 if j == 0 else -1
        dist = w / 2 + CHAIR_GAP + s["size"][1] / 2
        x, y = t["x"] + side * lx * dist, t["y"] + side * ly * dist
        out.append(posed(s, x, y, yaw_of(-side * lx, -side * ly)))
    return out


def _group_edge(R, tables, seats_of, place, cam):
    tot = sum(t["size"][0] for t in tables) + 0.02 * (len(tables) - 1)
    for wall in wall_order(R, place.anchor):
        for s in wall_positions(R, wall, tot, place.along):
            ts = run_on_wall(R, tables, wall, s)
            objs = list(ts)
            for i, t in enumerate(ts):
                objs += seat_poses(t, seats_of[i], sides=("front", "ends"))
            if put_all(R, cam, objs):
                return objs
    return None


def _group_middle(R, tables, seats_of, place, cam):
    wall = PLc.anchor_wall(R, place.anchor)
    origin, b, r = PLc._frame(R, wall)
    paired = place.facing == "each_other" and len(tables) >= 2
    seat_d = max([s["size"][1] for ss in seats_of for s in ss] or [0.5])
    span = max(t["size"][0] for t in tables) if paired else sum(t["size"][0] for t in tables) + 0.1 * (len(tables) - 1)
    L = R.W if wall is None or wall in (0, 2) else R.D
    for depth in [x * 0.2 for x in range(0, 16)]:
        for k in sorted(range(-12, 13), key=abs):
            frac = min(1.0, max(0.0, place.along + k * 0.05))
            if wall is None:
                cx, cy = origin[0] + r[0] * (frac - 0.5) * R.W * 0.5 - b[0] * depth * 0.5, \
                    origin[1] + r[1] * (frac - 0.5) * R.D * 0.5 - b[1] * depth * 0.5
            else:
                _p, (ux, uy), _n, _L = core.wall_frame(R.sh, wall)
                dd = WALL_GAP + seat_d + CHAIR_GAP + PASSAGE + max(t["size"][1] for t in tables) / 2 + depth
                sx = (1.0 - frac) * L
                cx, cy = origin[0] + ux * sx - b[0] * dd, origin[1] + uy * sx - b[1] * dd
            objs = []
            if paired:
                for i, t in enumerate(tables[:2]):
                    sg = 1 if i == 0 else -1
                    off = t["size"][1] / 2 + 0.01
                    x, y = cx + sg * b[0] * off, cy + sg * b[1] * off
                    objs.append(posed(t, x, y, yaw_of(sg * b[0], sg * b[1])))
                rest = tables[2:]
                x0 = span / 2 + 0.1
                for t in rest:
                    x0 += t["size"][0] / 2
                    objs.append(posed(t, cx + r[0] * x0, cy + r[1] * x0, yaw_of(b[0], b[1])))
                    x0 += t["size"][0] / 2 + 0.1
            else:
                x0 = -span / 2
                for t in tables:
                    x0 += t["size"][0] / 2
                    objs.append(posed(t, cx + r[0] * x0, cy + r[1] * x0, yaw_of(b[0], b[1])))
                    x0 += t["size"][0] / 2 + 0.1
            ts = list(objs)
            for i, t in enumerate(ts):
                objs += seat_poses(t, seats_of[i], sides=("front", "ends") if paired and i < 2 else
                                   ("front", "back", "ends"))
            if put_all(R, cam, objs):
                return objs
    return None


def work_groups(R, specs, attr: str, extra_owner: str | None = "room", extra_tables=("desk",),
                extra_seats=("office_chair",), skip=frozenset(), place=None) -> dict:
    spec = specs.get(attr)
    place = place or (spec.place if spec is not None and spec.place is not None else None) or S.Place()
    free = lambda objs: [o for o in objs if o["id"] not in skip]
    tables = free(owned(R, {attr}, WORK_T))
    if not tables and extra_owner and extra_tables:
        tables = free(owned(R, {extra_owner}, extra_tables))


    seats = free(owned(R, {attr}, SEAT_T) + (owned(R, {extra_owner}, extra_seats) if extra_owner else []))
    if not tables:
        return {"attr": attr, "tables": 0}
    h = ((spec.proc.params if spec is not None and spec.proc else {}) or {}).get("work_height")
    orig = tables + seats
    detach(R, orig)
    if h in WORK_H:
        tables = [by_height(R, t, spec, WORK_H[h]) for t in tables]
    seats_of = [seats[i::len(tables)] for i in range(len(tables))]
    cam = view.EyeCam(R.sh)
    order = (_group_middle, _group_edge) if place.grouping == "middle" else (_group_edge, _group_middle)
    got, how = None, None
    for fn in order:
        got = fn(R, tables, seats_of, place, cam)
        if got:
            how = fn.__name__[7:]
            break
    if not got and len(tables) > 1:
        how, n_ok = "single", 0
        for t, ss in zip(tables, seats_of):
            ok = any(fn(R, [t], [ss], place, cam) for fn in order)
            if not ok and put_all(R, None, [o for o in [t] + ss if not R.conflict(o)]):
                pass
            n_ok += ok
        how += f" {n_ok}/{len(tables)}"
        got = True
    if not got:
        put_all(R, None, [o for o in orig if not R.conflict(o)])
        how = "kept"
    return {"attr": attr, "tables": len(tables), "seats": len(seats), "how": how, "work_height": h}


def storage_runs(R, specs, attr: str, pieces: list | None = None) -> dict:
    spec = specs.get(attr)
    place = (spec.place if spec is not None and spec.place is not None else None) or S.Place(grouping="edge")
    ps = pieces if pieces is not None else owned(R, {attr}, STORE_T)
    if not ps:
        return {"attr": attr, "pieces": 0}
    detach(R, ps)
    cam = view.EyeCam(R.sh)
    got, how = None, None
    if place.grouping == "middle":
        got = _rows_middle(R, ps, place, cam)
        how = "middle" if got else None
    if not got:
        tot = sum(p["size"][0] for p in ps) + 0.02 * (len(ps) - 1)

        for i, wall in enumerate(PLc.view_walls(wall_order(R, place.anchor), max(p["size"][2] for p in ps))):
            for s in wall_positions(R, wall, tot, place.along):
                objs = run_on_wall(R, ps, wall, s)
                if put_all(R, cam, objs):
                    got, how = objs, f"wall{wall}"
                    break
            if not got and i == 0 and len(ps) > 1 and PLc.anchor_wall(R, place.anchor) == wall:


                done = []
                for p in ps:
                    for s in wall_positions(R, wall, p["size"][0], place.along):
                        one = run_on_wall(R, [p], wall, s)
                        if put_all(R, cam, one):
                            done += one
                            break
                if len(done) == len(ps):
                    got, how = done, f"wall{wall} split"
                else:
                    detach(R, done)
            if got:
                break
    if not got:
        how, kept = "split", 0
        for p in ps:
            ok = False
            for wall in PLc.view_walls(wall_order(R, place.anchor), p["size"][2]):
                for s in wall_positions(R, wall, p["size"][0], place.along):
                    if put_all(R, cam, run_on_wall(R, [p], wall, s)):
                        ok = True
                        break
                if ok:
                    break
            if not ok and not R.conflict(p):
                R.objs.append(p)
                kept += 1
            elif not ok:
                R.dropped.append(f"{p['id']}:storage_run")
        how += f" kept {kept}"
    return {"attr": attr, "pieces": len(ps), "how": how}


def _rows_middle(R, ps, place, cam):
    wall = PLc.anchor_wall(R, place.anchor)
    wall = 2 if wall is None else wall
    _p, (ux, uy), (nx, ny), L = core.wall_frame(R.sh, wall)
    depth_room = R.D if wall in (0, 2) else R.W
    k = max(1, min(int(place.k), len(ps) // 2 or 1))
    rows = [ps[i::k] for i in range(k)]
    objs = []
    for ri, row in enumerate(rows):
        pairs = [row[i:i + 2] for i in range(0, len(row), 2)]
        span = sum(max(p["size"][0] for p in pr) for pr in pairs) + 0.02 * (len(pairs) - 1)
        dist = depth_room * (ri + 1) / (k + 1)
        s0 = (1.0 - place.along) * L
        s0 = min(L - span / 2 - 0.6, max(span / 2 + 0.6, s0))
        x0 = s0 + span / 2
        for pr in pairs:
            w = max(p["size"][0] for p in pr)
            sc = x0 - w / 2
            x0 -= w + 0.02
            px, py = _p[0] + ux * sc + nx * dist, _p[1] + uy * sc + ny * dist
            for j, p in enumerate(pr):
                sg = 1 if j == 0 else -1
                off = p["size"][1] / 2 + 0.005
                x, y = px + sg * nx * off, py + sg * ny * off
                objs.append(posed(p, x, y, yaw_of(sg * nx, sg * ny)))
    return objs if put_all(R, cam, objs) else None


TABLE_SEATS = ("chair", "stool", "office_chair", "kids_chair", "high_chair")
DISPLAY_T = frozenset(S.TYPE_GROUPS["tables"] + S.TYPE_GROUPS["storage"])

PLACED = ("tables", "activity", "display", "storage")


def component_groups(R, specs, skip=frozenset(), floor_attr=None, floor_place=None) -> list:
    out, room_seats_used = [], False
    first_tables = next((s.place for a, s in specs.items() if s.cls == "tables" and s.place is not None
                         and not s.neutral and a != floor_attr), None)
    for attr, s in specs.items():
        if s.neutral or s.place is None or s.cls not in PLACED or attr == floor_attr:
            continue
        if s.cls in ("tables", "activity"):
            tables = [o for o in owned(R, {attr}, WORK_T) if o["id"] not in skip]
            if tables:
                tr = work_groups(R, specs, attr, extra_owner=None if room_seats_used else "room", extra_tables=(),
                                 extra_seats=TABLE_SEATS, skip=skip)
                room_seats_used = True
                out.append(dict(tr, cls=s.cls))
        types = DISPLAY_T if s.cls == "display" else (STORE_T if s.cls in ("activity", "storage") else ())
        ps = [o for o in owned(R, {attr}, types) if o["id"] not in skip
              and (s.cls != "display" or o.get("type") not in WORK_T)]
        if ps:
            out.append(dict(storage_runs(R, specs, attr, ps), cls=s.cls))
    room_tables = [o for o in owned(R, {"room"}, WORK_T) if o["id"] not in skip]
    if room_tables:


        used = {o["id"] for o in owned(R, {"room"}, SEAT_T)} if room_seats_used else set()
        pl = first_tables or floor_place
        if PLc.drw_count() and first_tables is None and floor_place is not None and floor_place.grouping == "middle" \
                and int(floor_place.k) >= 2:


            pl = S.Place(anchor=floor_place.anchor if floor_place.anchor != "center" else "wall_back",
                         along=floor_place.along, grouping="edge", k=1, symmetry=floor_place.symmetry,
                         facing=floor_place.facing, spacing=floor_place.spacing)
        tr = work_groups(R, specs, "room", extra_owner=None, extra_tables=(), extra_seats=(),
                         skip=frozenset(skip) | used, place=pl)
        out.append(dict(tr, cls="room"))
    return out


MAX_ARRANGED = {"wall": 18, "floor": 12}
MIX_SCALE = (0.6, 1.4, 0.8, 1.2, 1.0)


ROLE_T = {"seating": SEAT_T}


def arranged_target(p) -> int | None:
    if p is None or p.n not in S.GROUP_SIZES:
        return None
    return S.GROUP_SIZES[p.n] * (max(1, int(p.k)) if p.grouping == "middle" else 1)


def arranged_objects(specs) -> tuple[dict, list]:
    import dataclasses
    live = {a: s for a, s in specs.items() if not s.neutral}
    jobs = []
    hang = next((a for a, s in live.items() if s.field == "hanging" and s.place is not None), None)
    layout = next((a for a, s in live.items() if s.cls == "arrangement" and s.field != "hanging"
                   and s.place is not None), None)
    if hang is not None and arranged_target(live[hang].place):
        refs = [(a, i) for a, s in live.items()
                for i, o in enumerate(s.objects) if o.surface == "wall" and o.count > 0]
        if refs:
            per_t: dict = {}
            for a, i in refs:
                t = live[a].objects[i].type
                per_t[t] = per_t.get(t, 0) + live[a].objects[i].count
            top = max(per_t, key=lambda t: (per_t[t], -list(per_t).index(t)))
            grow = [(a, i) for a, i in refs if live[a].objects[i].type == top]
        else:
            grow = []
        jobs.append((hang, live[hang].place, refs, grow, "wall"))
    lay_set = layout is not None and arranged_target(live[layout].place) is not None
    if lay_set:
        refs = [(a, i) for a, s in live.items() if s.cls == "seating"
                for i, o in enumerate(s.objects) if o.type in SEAT_T and o.surface == "floor" and o.count > 0]
        jobs.append((layout, live[layout].place, refs, refs, "floor"))
    for a, s in live.items():
        if s.cls not in ROLE_T or arranged_target(s.place) is None or (s.cls == "seating" and lay_set):
            continue
        refs = [(a, i) for i, o in enumerate(s.objects) if o.type in ROLE_T[s.cls] and o.surface == "floor"
                and o.count > 0]
        jobs.append((a, s.place, refs, refs, "floor"))
    out: dict = {}
    log = []
    drw = _drw_targets(live, jobs, layout, lay_set) if PLc.drw_count() else {}
    for ga, p, refs, grow, kind in jobs:
        tgt = drw[ga] if ga in drw else min(arranged_target(p), MAX_ARRANGED[kind])
        have = sum(live[a].objects[i].count for a, i in refs)
        ent = {"attr": ga, "n": p.n, "groups": p.k if p.grouping == "middle" else 1, "mix": p.mix, "kind": kind,
               "target": tgt, "named": have, "arranged": sorted({a for a, _i in refs}), "added": 0}
        log.append(ent)
        if not grow or have >= tgt:
            continue
        add = {r: 0 for r in grow}
        for j in range(tgt - have):
            add[grow[j % len(grow)]] += 1
        for (a, i), m in add.items():
            if m <= 0:
                continue
            lst = out.setdefault(a, list(live[a].objects))
            o = live[a].objects[i]
            if S.is_furniture(o.type):
                lst[i] = dataclasses.replace(lst[i], count=lst[i].count + m)
            else:
                for j in range(m):
                    f = MIX_SCALE[j % len(MIX_SCALE)] if p.mix == "mixed" else 1.0
                    sz = ([round(o.size_cm[0] * f, 1), o.size_cm[1], round(o.size_cm[2] * f, 1)]
                          if o.size_cm and f != 1.0 else (list(o.size_cm) if o.size_cm else None))
                    lst.append(S.ObjectReq(type=o.type, count=1, query=o.query, uids=[], surface=o.surface,
                                           size_cm=sz))
        ent["added"] = tgt - have
    return out, log


DENSE_HANG_N = 24


def _drw_targets(live, jobs, layout, lay_set) -> dict:
    out = {}
    for ga, p, _refs, _grow, kind in jobs:
        if kind == "wall" and PLc.dense_hang(p) and p.n == "ten_plus":
            out[ga] = DENSE_HANG_N
    if layout is not None and not lay_set and int(live[layout].place.k) >= 2 and live[layout].proc is None:
        if not any(s.cls == "seating" and arranged_target(s.place) is not None for s in live.values()):
            refs = [(a, i) for a, s in live.items() if s.cls == "seating"
                    for i, o in enumerate(s.objects) if o.type in SEAT_T and o.surface == "floor" and o.count > 0]
            if refs:
                have = sum(live[a].objects[i].count for a, i in refs)
                jobs.append((layout, live[layout].place, refs, refs, "floor"))
                out[layout] = min(MAX_ARRANGED["floor"], have * int(live[layout].place.k))


    governed = {a for _ga, _p, refs, _g, _k in jobs for a, _i in refs}
    for a, s in live.items():
        types = PAIR_T.get(s.cls)
        if not types or s.place is None or not s.place.symmetry or getattr(s.place, "n", None) is not None \
                or a in governed:
            continue
        refs = [(a, i) for i, o in enumerate(s.objects) if o.type in types and o.surface == "floor" and o.count > 0]
        if len(refs) == 1 and s.objects[refs[0][1]].count == 1:
            jobs.append((a, s.place, refs, refs, "floor"))
            out[a] = 2
    return out


PAIR_T = {"seating": SEAT_T, "display": frozenset(S.TYPE_GROUPS["storage"]), "storage": STORE_T}
