from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
from functools import lru_cache

from . import anchored, build, core

W = str(__import__("pathlib").Path(__file__).resolve().parents[3])
SCHEMA_V5 = os.environ.get("PS2_SCHEMA_V5", f"{W}/bench/schema_v5")
UNSPEC = "unspecified"
_VAL = re.compile(r"^eq,(\d+),([A-Za-z_]+)$")
_IDN = re.compile(r"^(.*)_(\d+)$")
STEP = 0.1
GRID = 0.25


@lru_cache(maxsize=64)
def schema5(room: str) -> dict:
    p = os.path.join(SCHEMA_V5, f"{room}.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def count_slots(room: str) -> dict:
    return schema5(room).get("count_slots", {})


def parse_value(v: str):
    if v == UNSPEC:
        return None
    m = _VAL.match(v)
    if not m:
        raise ValueError(f"count value {v!r} is neither {UNSPEC!r} nor 'eq,<k>,<category>'")
    return int(m.group(1))


def split_plan(room: str, plan: dict):
    l1, counts, rels = split_plan_v5(room, plan)
    if rels:
        raise ValueError(f"{room}: relation slots {sorted(rels)} need split_plan_v5")
    return l1, counts


def split_plan_v5(room: str, plan: dict):
    from . import realize as RZ
    l1_attrs = RZ.schema(room, "v3")["attributes"]
    cs = count_slots(room)
    rs = schema5(room).get("relation_slots", {})
    l1, counts, rels = {}, {}, {}
    for a, v in plan.items():
        if a in l1_attrs:
            l1[a] = v
        elif a in cs:
            if v not in cs[a]["values"]:
                raise ValueError(f"{room}: value {v!r} not in the values of count slot {a}")
            k = parse_value(v)
            if k is not None:
                counts[a] = k
        elif a in rs:
            if v not in rs[a]["values"]:
                raise ValueError(f"{room}: value {v!r} not in the values of relation slot {a}")
            if v != UNSPEC:
                rels[a] = v
        else:
            raise ValueError(f"{room}: unknown attribute {a!r} (neither schema v3 nor a v5 count or relation slot)")
    return l1, counts, rels


def matches(o: dict, spec: dict) -> bool:
    if spec["placement"] == "support":
        return o.get("type") in spec["types"] and not o.get("prop_of") and \
            o.get("layer") not in ("skin", "floor", "ceiling")
    if o.get("type") not in spec["types"] or o.get("on") or o.get("prop_of"):
        return False
    if o.get("layer") in ("skin", "floor", "ceiling") or o.get("placement") == "ceiling":
        return False
    wall = o.get("placement") == "wall_mounted"
    return wall if spec["placement"] == "wall_mount" else not wall


def linked(o: dict, objs: list) -> bool:
    oid = o["id"]
    for b in objs:
        if b is o:
            continue
        if b.get("on") == oid or b.get("prop_of") == oid or oid in b.get("nest", ()) or b["id"] in o.get("nest", ()):
            return True
    return False


def _rot(dx, dy, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return c * dx - s * dy, s * dx + c * dy


def _wall_poses(R, depth, margin):
    for wall in (1, 3, 2, 0):
        L = R.wall_len(wall)
        n = int(max(0.0, L - 2 * margin) / STEP)
        for i in range(n + 1):
            s = margin + i * STEP
            x, y, yaw = R.wall_xy(wall, s, depth, 0.02)
            yield x, y, yaw


def _beside_poses(R, spec, w, d):
    for a in R.objs:
        if a.get("type") not in spec.get("anchors", ()) or a.get("on") or a.get("placement") == "wall_mounted":
            continue
        aw, ad = a["size"][0], a["size"][1]
        for side in (1, -1):
            dx, dy = _rot(side * (aw / 2 + w / 2 + 0.06), (ad - d) / 2, a["yaw"])
            yield a["x"] + dx, a["y"] + dy, a["yaw"]


def _floor_poses(R):
    seats = [o for o in R.objs if o.get("type") in ("sofa", "armchair", "chair", "bench", "bed", "coffee_table")
             and not o.get("on")]
    cx = sum(o["x"] for o in seats) / len(seats) if seats else R.W / 2
    cy = sum(o["y"] for o in seats) / len(seats) if seats else R.D / 2
    pts = []
    nx, ny = int((R.W - 0.8) / GRID), int((R.D - 0.8) / GRID)
    for i in range(nx + 1):
        for j in range(ny + 1):
            x, y = 0.4 + i * GRID, 0.4 + j * GRID
            dmin = min((math.hypot(x - o["x"], y - o["y"]) for o in seats), default=1.0)
            pts.append((0 if 0.5 <= dmin <= 1.8 else 1, round(dmin, 3), x, y))
    pts.sort()
    for _, _, x, y in pts:
        yield x, y, build.yaw_to(x, y, cx, cy)


def _poses(R, spec, w, d):
    p = spec["placement"]
    if anchored.anchored(spec.get("category"), R.P.room):
        yield from anchored.poses(R, spec, w, d)
        return
    if p == "beside":
        yield from _beside_poses(R, spec, w, d)
        yield from _wall_poses(R, d, 0.3)
    elif p == "floor":
        yield from _floor_poses(R)
    else:
        yield from _wall_poses(R, d, 0.3)


def _spread_order(cands, same):
    if not same:
        return cands
    def dist(c):
        return min(math.hypot(c[0] - o["x"], c[1] - o["y"]) for o in same)
    return sorted(cands, key=lambda c: -round(dist(c), 2))


def _exemplar(R, spec, same):
    if same:
        base = _IDN.match(same[0]["id"]).group(1) if _IDN.match(same[0]["id"]) else same[0]["id"]
        return same[0], None, base
    pk = spec.get("pick", {})
    if anchored.anchored(spec.get("category"), R.P.room):
        pk = anchored.pick_bounds(R, spec, pk)
    a = R.pick(spec["types"][0], w=pk.get("w"), d=pk.get("d"), h=pk.get("h"), uniq=False)
    return None, a, spec["types"][0]


def _make(R, tmpl, a, base, spec, x, y, yaw):
    if tmpl is not None:
        o = copy.deepcopy(tmpl)
        o["id"] = R.nid(base)
        o.update(x=round(x, 4), y=round(y, 4), yaw=round(yaw, 5))
    else:
        o = R.aobj(a, base, x, y, yaw)
        if o is None:
            return None
        if spec["placement"] == "wall_mount":
            o["placement"] = "wall_mounted"
    if spec["placement"] == "wall_mount":
        o["z"] = round(max(0.3, spec.get("zc", 1.5) - o["size"][2] / 2), 4)
    o["count_slot"] = spec["slot"]
    return o


def apply_counts(R, room: str, counts: dict) -> dict:
    cs = count_slots(room)
    rep = {}
    for slot in [s for s in cs if s in counts]:
        spec = dict(cs[slot], slot=slot)
        k = counts[slot]
        if spec["placement"] == "support":
            from . import tabletop
            rep[slot] = tabletop.apply_count(R, spec, k)
            continue
        same = [o for o in R.objs if matches(o, spec)]
        before, added, removed = len(same), [], []
        anchor_of = {}
        if len(same) > k:
            for o in reversed(same):
                if len(same) - len(removed) <= k:
                    break
                if not linked(o, R.objs):
                    removed.append(o["id"])
            R.objs[:] = [o for o in R.objs if o["id"] not in set(removed)]
        elif len(same) < k:
            tmpl, a, base = _exemplar(R, spec, same)
            if tmpl is not None or a is not None:
                size = tmpl["size"] if tmpl is not None else [a["size_w_m"], a["size_d_m"], a["size_h_m"]]
                cands = list(_poses(R, spec, size[0], size[1]))
                for _ in range(k - len(same)):
                    cur = [o for o in R.objs if matches(o, spec)]
                    placed = None
                    for c in _spread_order(cands, cur):
                        x, y, yaw = c[0], c[1], c[2]
                        o = _make(R, tmpl, a, base, spec, x, y, yaw)
                        if o is not None and not R.conflict(o):
                            R.objs.append(o)
                            if not str(o.get("asset", "")).startswith("ps2:"):
                                R.used.add(o["asset"])
                            placed = o
                            if len(c) > 3:
                                anchor_of[o["id"]] = c[3]
                            break
                        if o is not None:
                            R.count[base] -= 1
                    if placed is None:
                        break
                    added.append(placed["id"])
        after = sum(1 for o in R.objs if matches(o, spec))
        rep[slot] = {"target": k, "before": before, "after": after, "added": added, "removed": removed,
                     "ok": after == k}
        if anchored.anchored(spec.get("category"), room):
            rep[slot]["anchored"] = anchor_of
    return rep


def _room_for(room: str, l1: dict, seed: int, objs: list):
    from . import realize as RZ
    RZ.load_room3(room)
    P = RZ.Program3(room, l1, seed)
    R = build.Room(P, rest=True)
    R.objs = objs
    R.used = {o["asset"] for o in objs if not str(o.get("asset", "")).startswith("ps2:")}
    for o in objs:
        m = _IDN.match(str(o["id"]))
        if m:
            R.count[m.group(1)] = max(R.count.get(m.group(1), 0), int(m.group(2)))
    return R


def realize_v5(room_type: str, plan: dict, seed: int = 0, scene_id: str | None = None, quality: str = "final",
               render_protocol: str = "current", proc_choices: dict | None = None, proc_slots: list | None = None,
               schema_version: str = "v3") -> dict:
    from . import realize as RZ
    l1, counts, rels = split_plan_v5(room_type, plan)
    sc = RZ.realize(room_type, l1, seed, scene_id=scene_id, quality=quality, schema_version=schema_version,
                    render_protocol=render_protocol, proc_choices=proc_choices, proc_slots=proc_slots)
    if not counts and not rels:
        return sc
    R = _room_for(room_type, l1, seed, sc["objects"])
    rep = apply_counts(R, room_type, counts)
    cs = count_slots(room_type)
    m = sc["meta"]
    m["counts"] = rep
    m["plan_v5"] = {s: f"eq,{k},{cs[s]['category']}" for s, k in counts.items()}
    if rels:
        from . import relations
        m["relations"] = relations.apply_relations(R, room_type, rels)
        m["plan_v5"].update(rels)
    m["violations"] = core.check_scene(R.sh, R.objs)
    m["n_objects"] = len(R.objs)
    if scene_id is None:
        h = hashlib.sha1(json.dumps(m["plan_v5"], sort_keys=True).encode()).hexdigest()[:8]
        m["scene_id"] = f"{m['scene_id']}_c{h}"
    if render_protocol == "split":
        nc = RZ.neutral_cutaway(room_type, R.objs)
        if "view_override" in sc:
            sc["view_override"]["cutaway"] = nc
        elif nc["objects"]:
            sc["view_override"] = {"cutaway": nc}
            m["render_protocol"] = "split"
    return sc


def inventory(objs: list) -> dict:
    out = {}
    for o in objs:
        out[o.get("type")] = out.get(o.get("type"), 0) + 1
    return out
