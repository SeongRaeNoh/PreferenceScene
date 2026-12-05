from __future__ import annotations

import math

from . import se_relations as SE
from . import tabletop as TT

UNSPEC = "unspecified"
POSE = ("x", "y", "yaw", "z", "on", "placement")
CORE = {"next_to": (0.03, 0.25), "near": (0.8, 1.2), "across_from": (1.8, 3.6), "far": (4.4, 99.0)}
GRID = 0.2
WSTEP = 0.1
NBEST = 6
STRICT = 1.0 - 1e-9
RANGE_TYPES = frozenset(SE.BANDS) | {"corner_of_room"}
HIDDEN_CUTAWAY_WALLS = (0, 1)
RULE = "v5e-1"


def relation_slots(room: str) -> dict:
    from .counts import schema5
    return schema5(room).get("relation_slots", {})


def categories(room: str) -> dict:
    from .counts import schema5
    return schema5(room).get("categories", {})


def level_ok(o, spec) -> bool:
    if o.get("type") not in spec["types"] or o.get("prop_of") or o.get("layer") in ("skin", "floor", "ceiling"):
        return False
    lv = spec.get("level", "floor")
    if lv == "floor":
        return TT.is_floor_level(o)
    if lv == "support":
        return bool(o.get("on"))
    if lv == "wall":
        return o.get("placement") == "wall_mounted"
    return True


def members_fn(cats: dict):
    def members(cat, objs):
        if cat not in cats:
            raise ValueError(f"category {cat!r} is not in the schema's categories")
        return [o for o in objs if level_ok(o, cats[cat])]
    return members


def movable(R, o) -> bool:
    if o.get("nest") or o.get("prop_of") or o.get("layer") in ("skin", "floor", "ceiling"):
        return False
    return not any(b.get("on") == o["id"] or b.get("prop_of") == o["id"] or o["id"] in b.get("nest", ())
                   for b in R.objs if b is not o)


def _wall_poses(R, o, gap=0.02):
    w, d = o["size"][0], o["size"][1]
    for wall in range(4):
        L = R.wall_len(wall)
        for i in range(int(max(0.0, L - w - 0.04) / WSTEP) + 1):
            x, y, yaw = R.wall_xy(wall, w / 2 + 0.02 + i * WSTEP, d, gap)
            yield {"x": x, "y": y, "yaw": yaw, "z": 0.0}


def _grid_poses(R, o):
    r = max(o["size"][0], o["size"][1]) / 2 + 0.02
    nx, ny = int((R.W - 2 * r) / GRID), int((R.D - 2 * r) / GRID)
    for i in range(nx + 1):
        for j in range(ny + 1):
            yield {"x": r + i * GRID, "y": r + j * GRID, "yaw": o["yaw"], "z": 0.0}


def _corner_poses(R, o, gap=0.02):
    w, d = o["size"][0], o["size"][1]
    for wall in range(4):
        L = R.wall_len(wall)
        for s in (w / 2 + 0.03, L - w / 2 - 0.03):
            x, y, yaw = R.wall_xy(wall, s, d, gap)
            yield {"x": x, "y": y, "yaw": yaw, "z": 0.0}


def _corner_rank(R, p) -> int:
    walls = (3 if p["x"] < R.W / 2 else 1, 0 if p["y"] < R.D / 2 else 2)
    return sum(w in HIDDEN_CUTAWAY_WALLS for w in walls)


def _side_poses(A, o, side, gap=0.04):
    hw, hd = A["size"][0] / 2, A["size"][1] / 2
    w, d = o["size"][0], o["size"][1]
    c, s = math.cos(A["yaw"]), math.sin(A["yaw"])
    offs = {"left": [(-(hw + w / 2 + gap), v) for v in (hd - d / 2, 0.0, -hd + d / 2)],
            "right": [((hw + w / 2 + gap), v) for v in (hd - d / 2, 0.0, -hd + d / 2)],
            "front": [(u, -(hd + d / 2 + gap)) for u in (0.0, -hw + w / 2, hw - w / 2)],
            "back": [(u, (hd + d / 2 + gap)) for u in (0.0, -hw + w / 2, hw - w / 2)]}.get(side, [])
    for u, v in offs:
        yield {"x": A["x"] + c * u - s * v, "y": A["y"] + s * u + c * v, "yaw": A["yaw"], "z": 0.0}


def _ring_face(A, o):
    for rad in (1.0, 1.4, 1.8, 2.2):
        for k in range(16):
            a = 2 * math.pi * k / 16
            x, y = A["x"] + rad * math.cos(a), A["y"] + rad * math.sin(a)
            yield {"x": x, "y": y, "yaw": math.atan2(A["x"] - x, -(A["y"] - y)), "z": 0.0}


def candidates(R, o, r, members, cats):
    t, out = r["type"], []
    sh = R.sh
    if r["kind"] == "oo":
        anchors = [a for a in members(r["anchor"], R.objs) if a is not o]
        if t in ("on_top", "middle_of"):
            for S in anchors:
                for (x, y) in TT.spots(R, S, o["size"][0], o["size"][1], centre_first=(t == "middle_of")):
                    out.append(({"x": x, "y": y, "yaw": S["yaw"], "on": S["id"], "sup": S}, 0.0))
            return [p for p, _ in out]
        if t in CORE:
            lo, hi = CORE[t]
            mid = (lo + min(hi, 6.0)) / 2
            for p in list(_wall_poses(R, o)) + list(_grid_poses(R, o)):
                q = dict(o, **p)
                ds = [SE.box_dist(q, a) for a in anchors]
                if ds and lo <= min(ds) <= hi:
                    out.append((p, abs(min(ds) - mid)))
        elif t == "side_of":
            for a in anchors:
                out += [(p, 0.0) for p in _side_poses(a, o, r["side"])]
        elif t == "face_to":
            out.append(({"x": o["x"], "y": o["y"], "yaw": 0.0, "z": o.get("z", 0.0), "face": True}, 0.0))
            for a in anchors:
                out += [(p, 0.0) for p in _ring_face(a, o)]
        else:
            return []
    else:
        if t == "against_wall":
            out = [(p, 0.0) for p in _wall_poses(R, o)]
        elif t == "corner_of_room":
            out = [(p, 0.1 * _corner_rank(R, p)) for p in _corner_poses(R, o)]
        elif t == "middle_of_room":
            out = [(p, math.hypot(p["x"] - R.W / 2, p["y"] - R.D / 2)) for p in _grid_poses(R, o)]
        elif t in CORE:
            lo, hi = CORE[t]
            mid = (lo + min(hi, 6.0)) / 2
            for p in list(_wall_poses(R, o)) + list(_grid_poses(R, o)):
                q = dict(o, **p)
                if r["arch"] == "wall":
                    ds = [SE.wall_dist(q, sh, k) for k in range(4)]
                else:
                    ds = [SE.opening_dist(q, seg, z0, z1) for (seg, z0, z1, _) in SE.opening_rects(sh, r["arch"])]
                if ds and lo <= min(ds) <= hi:
                    out.append((p, abs(min(ds) - mid)))
        else:
            return []
    disp = lambda p: math.hypot(p["x"] - o["x"], p["y"] - o["y"])
    out.sort(key=lambda pc: (round(pc[1] / 0.1), round(disp(pc[0]), 2)))
    return [p for p, _ in out]


def _away(R, o, spec):
    if spec.get("level") == "support":
        out = []
        for S in TT.supports(R, spec.get("supports", [])):
            if S["id"] != o.get("on"):
                out += [{"x": x, "y": y, "yaw": S["yaw"], "on": S["id"], "sup": S}
                        for (x, y) in TT.spots(R, S, o["size"][0], o["size"][1])]
    else:
        out = list(_wall_poses(R, o)) + list(_grid_poses(R, o))
    out.sort(key=lambda p: round(math.hypot(p["x"] - o["x"], p["y"] - o["y"]), 2))
    return out


def _set(R, o, p):
    old = {k: o.get(k) for k in POSE}
    if "sup" in p:
        TT.put_on(R, o, p["sup"], p["x"], p["y"])
    else:
        o.update(x=round(p["x"], 4), y=round(p["y"], 4))
        if not p.get("face"):
            o["yaw"] = round(p["yaw"], 5)
    return old


def _restore(o, old):
    for k, v in old.items():
        if v is None:
            o.pop(k, None)
        else:
            o[k] = v


def _face_yaw(o, anchors):
    a = min(anchors, key=lambda a: math.hypot(a["x"] - o["x"], a["y"] - o["y"]))
    return round(math.atan2(a["x"] - o["x"], -(a["y"] - o["y"])), 5)


def _move(R, o, r, cands, members, accept, others):
    idx = R.objs.index(o)
    good = []
    anchors = members(r["anchor"], R.objs) if r["kind"] == "oo" else []
    for p in cands:
        R.objs.pop(idx)
        old = _set(R, o, p)
        if p.get("face"):
            o["yaw"] = _face_yaw(o, [a for a in anchors if a is not o])
        bad = R.conflict(o)
        R.objs.insert(idx, o)
        if not bad and accept():
            n_other = sum(SE.evaluate(q, R.objs, R.sh, members)["ok"] for q in others)
            good.append((n_other, len(good), {k: o.get(k) for k in POSE}))
        _restore(o, old)
        if len(good) >= NBEST or (good and good[0][0] == 0):
            break
    if not good:
        return False
    _, _, pose = min(good)
    _restore(o, pose)
    return True


def holds_v5(r: dict, objs: list, sh: dict, members) -> dict:
    ev = SE.evaluate(r, objs, sh, members)
    out = {"n": ev["n"], "present": ev["present"], "se_ok": bool(ev["ok"]), "strict": True, "nearest": True}
    if ev["ok"] and r["type"] in RANGE_TYPES:
        by = {o["id"]: o for o in objs}
        if r["kind"] == "oa":
            out["strict"] = all(SE.oa_score(r["type"], by[i], sh, r["arch"]) >= STRICT for i in ev["satisfied"])
        else:
            anchors = members(r["anchor"], objs)
            for g in ev["satisfied"]:
                a, t = by[g[0]], by[g[1]]
                if SE.oo_score(r["type"], t, a, r["side"]) < STRICT:
                    out["strict"] = False
                dmin = min(SE.box_dist(t, x) for x in anchors if x["id"] != t["id"])
                if SE.box_dist(t, a) > dmin + 1e-9:
                    out["nearest"] = False
    out["ok"] = out["se_ok"] and out["strict"] and out["nearest"]
    return out


def check_v5(r: dict, others: list, objs: list, sh: dict, members) -> dict:
    out = holds_v5(r, objs, sh, members)
    oth = [(v, holds_v5(q, objs, sh, members)) for v, q in others]
    out["others_hold"] = [v for v, h in oth if h["ok"]]
    out["others_hold_se"] = [v for v, h in oth if h["se_ok"]]
    out["ok"] = out["ok"] and not out["others_hold"]
    return out


def _move_first(R, o, cands, accept, anchors) -> bool:
    idx = R.objs.index(o)
    for p in cands:
        R.objs.pop(idx)
        old = _set(R, o, p)
        if p.get("face"):
            o["yaw"] = _face_yaw(o, [a for a in anchors if a is not o])
        bad = R.conflict(o)
        R.objs.insert(idx, o)
        if not bad and accept():
            return True
        _restore(o, old)
    return False


def _v5b_loop(R, r, ev, others_p, members, cats, done_ok) -> list:
    moved = []
    for _ in range(6):
        if ev["ok"] or not ev["present"]:
            break
        tcat = r["object"] if r["kind"] == "oa" else r["targets"][0]
        sat_ids = {i for g in ev["satisfied"] for i in (g if isinstance(g, list) else [g])}
        more = ev["n"] < r["k"]
        pool = [o for o in members(tcat, R.objs) if movable(R, o) and ((o["id"] not in sat_ids) == more)]
        n0 = ev["n"]

        def accept():
            e = SE.evaluate(r, R.objs, R.sh, members)
            if (e["n"] <= n0) if more else (e["n"] >= n0):
                return False
            return done_ok()
        ok = False
        for o in pool:
            cands = candidates(R, o, r, members, cats) if more else _away(R, o, cats.get(tcat, {}))
            if _move(R, o, r, cands, members, accept, others_p if more else []):
                moved.append(o["id"])
                ok = True
                break
        if not ok:
            break
        ev = SE.evaluate(r, R.objs, R.sh, members)
    return moved


def apply_relations(R, room: str, rels: dict) -> dict:
    slots = relation_slots(room)
    cats = categories(room)
    members = members_fn(cats)
    done, rep = [], {}

    def done_ok():
        return all(check_v5(q, oth, R.objs, R.sh, members)["ok"] for _, q, oth in done)
    for slot in [s for s in slots if s in rels]:
        r = SE.parse(rels[slot])
        others = [(v, SE.parse(v)) for v in slots[slot]["values"] if v not in (UNSPEC, rels[slot])]
        c = check_v5(r, others, R.objs, R.sh, members)
        before, moved = c["n"], []
        tcat = r["object"] if r["kind"] == "oa" else r["targets"][0]
        tgt = members(tcat, R.objs)
        if not c["ok"] and c["present"]:
            if r["q"] == "eq" and r["k"] == 1 and len(tgt) == 1 and (r["kind"] == "oa" or len(r["targets"]) == 1):
                o = tgt[0]
                anchors = members(r["anchor"], R.objs) if r["kind"] == "oo" else []

                def accept():
                    return check_v5(r, others, R.objs, R.sh, members)["ok"] and done_ok()
                if movable(R, o) and _move_first(R, o, candidates(R, o, r, members, cats), accept, anchors):
                    moved.append(o["id"])
            else:
                moved = _v5b_loop(R, r, SE.evaluate(r, R.objs, R.sh, members), [q for _, q in others], members,
                                  cats, done_ok)
        c = check_v5(r, others, R.objs, R.sh, members)
        rep[slot] = {"target": rels[slot], "se_type": r["type"], "side": r["side"], "before": before, "after": c["n"],
                     "present": c["present"], "moved": moved, "ok": bool(c["ok"]), "se_ok": c["se_ok"],
                     "strict": c["strict"], "nearest": c["nearest"], "others_hold": c["others_hold"],
                     "others_hold_se": c["others_hold_se"], "rule": RULE}
        if c["ok"]:
            done.append((slot, r, others))

    for slot in list(rep):
        r = SE.parse(rels[slot])
        others = [(v, SE.parse(v)) for v in slots[slot]["values"] if v not in (UNSPEC, rels[slot])]
        c = check_v5(r, others, R.objs, R.sh, members)
        rep[slot].update(after=c["n"], ok=bool(c["ok"]), se_ok=c["se_ok"], strict=c["strict"], nearest=c["nearest"],
                         others_hold=c["others_hold"], others_hold_se=c["others_hold_se"])
    return rep
