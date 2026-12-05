from __future__ import annotations

import math

from .. import place as PLc, spec as S

SPACE = {"fixed": [("nightstand", 2)], "neutral_seats": [], "focal": "bed",
         "place": S.Place(anchor="wall_back", along=0.5, grouping="middle", k=1, symmetry=True, facing="focal",
                          spacing="normal")}

BED_TYPES = S.TYPE_GROUPS["beds"]


STACKED = tuple(t for t in BED_TYPES if t.startswith("bunk"))
TEXT_BED_TYPES = tuple(t for t in BED_TYPES if t != "crib")
FLANK_TYPES = ("nightstand", "side_table")
TABLE_TYPES = ("desk", "kids_table", "console_table", "dining_table", "coffee_table", "side_table", "pedestal")
CASE_TYPES = ("wardrobe", "cabinet", "dresser", "kitchen_cabinet")
WALL_GAP = PLc.WALL_GAP
FLANK_GAP = 0.05
FRONT_GAP = {"tight": 0.15, "normal": 0.3, "loose": 0.5}
SIDE_GAP = {"tight": 0.05, "normal": 0.2, "loose": 0.45}
BUILTIN_DEPTH = 0.6
NEUTRAL_FINISH = "#ece8e0"
NEUTRAL_BED_Q = {"bedroom": "bed, a double bed with a headboard and plain bedding",
                 "children_room": "bed, a small bed for one child"}

PROC_QUESTIONS = {
    "storage_solution": {"category": "storage", "questions": {
        "built_in": ("Is the storage built into a wall?",
                     {"no": "no: free-standing furniture, or no closed storage",
                      "yes": "yes: one run of closed cabinets built into a wall, from the floor to the ceiling"},
                     "ours; proclib storage PARAMS 'piece' (case, wall, chest) has no built-in piece"),
        "fronts": ("What are the fronts of the closed storage like?",
                   {"flat": "plain flat fronts", "shaker": "framed panel fronts", "fluted": "vertical ribbed fronts",
                    "cane": "woven cane panels", "glass": "glass doors"},
                   "proclib storage PARAMS 'fronts' (realize/proclib/storage/spec.py)"),
    }},
}


def _front(o) -> tuple[float, float]:
    return math.sin(o["yaw"]), -math.cos(o["yaw"])


def _attr(R, o):
    return getattr(R, "open_attr", {}).get(o["id"])


def floor_pieces(R, pred) -> list:
    return [o for o in R.objs if o.get("layer") is None and not o.get("on") and o.get("placement") is None
            and float(o.get("z", 0.0)) < 0.01 and pred(o)]


def against_wall(R, o, tol=0.15) -> bool:
    fx, fy = _front(o)
    bx, by = o["x"] - fx * o["size"][1] / 2, o["y"] - fy * o["size"][1] / 2
    return min(bx, R.W - bx, by, R.D - by) < tol


def try_put(R, o, **pos):
    o2 = dict(o, **{k: round(v, 5) for k, v in pos.items()})
    if R.conflict(o2):
        return None
    return R.put(o2)


def move(R, o, cands) -> dict | None:
    R.objs.remove(o)
    for x, y, yaw in cands:
        o2 = try_put(R, o, x=x, y=y, yaw=yaw)
        if o2 is not None:
            return o2
    R.objs.append(o)
    return None


def wall_poses(R, wall, along, depth, step=0.1):
    L = R.wall_len(wall)
    s0 = (1.0 - along) * L
    ss = sorted((i * step for i in range(int(L / step) + 1)), key=lambda s: abs(s - s0))
    return [R.wall_xy(wall, s, depth, WALL_GAP) for s in ss]


def centre_poses(R, along, yaw=0.0, step=0.1):
    cx = R.W / 2 + (along - 0.5) * R.W * 0.5
    return [(cx + dx, R.D / 2 + dy, yaw) for dx in (0.0, -step, step, -2 * step, 2 * step) for dy in (0.0, -step, step)]


def eff_place(specs, cls, default: S.Place) -> S.Place:
    for s in specs.values():
        if cls is not None and s.cls == cls and s.place is not None and not s.neutral:
            return s.place
    return default


def _retrieve():
    try:
        from .. import retrieve
        return retrieve
    except ImportError:
        return None


def spec_text(s) -> str:
    return f"{s.label}: {s.look}" if s.look else s.label


def retrieve_one(R, query, types, exclude=()):
    from .. import build as OB
    rt = _retrieve()
    if rt is None:
        return None
    try:
        hits = rt.objects(query, types=list(types), k=3, exclude=frozenset(exclude))
    except Exception as e:
        R.dropped.append(f"room:retrieve:{repr(e)[:80]}")
        return None
    return next((OB.asset(h["uid"]) for h in hits if OB.asset(h["uid"])), None)


def fallback_bed(R, room, specs, place: S.Place):
    bs = [s for s in specs.values() if s.cls == "beds" and not s.neutral]
    if bs:
        a, owner = retrieve_one(R, f"bed, {spec_text(bs[0])}", TEXT_BED_TYPES), bs[0].attr
    else:
        a, owner = retrieve_one(R, NEUTRAL_BED_Q[room], ("bed",)), "room"
    if a is None:
        return None
    wall = PLc.anchor_wall(R, place.anchor)
    poses = centre_poses(R, place.along) if wall is None else wall_poses(R, wall, place.along, a["size_d_m"])
    for w in (2, 1, 3, 0):
        if w != wall:
            poses += wall_poses(R, w, 0.5, a["size_d_m"])
    key = f"{owner}.{a['type']}1"
    for x, y, yaw in poses:
        o = PLc._obj(R, {"key": key, "type": a["type"], "a": a, "attr": owner, "role": None}, key, x, y, yaw)
        if o is not None and not R.conflict(o):
            return R.put(o)
    R.dropped.append(f"{key}:no_valid_position")
    return None


def bunk_replaces_beds(R) -> list:
    gone = []
    for bk in floor_pieces(R, lambda o: o.get("type") in STACKED):
        own = _attr(R, bk)
        for o in floor_pieces(R, lambda o: o.get("type") == "bed" and _attr(R, o) == own)[:2]:
            R.objs.remove(o)
            gone.append(o["id"])
    return gone


def match_flank(R, o, bed, specs):
    own = _attr(R, bed)
    bs = [s for s in specs.values() if s.attr == own and not s.neutral]
    if not bs:
        return o
    a = retrieve_one(R, f"{o['type'].replace('_', ' ')}, {spec_text(bs[0])}", (o["type"],))
    if a is None or a["uid"] == o["asset"]:
        return o
    return dict(o, asset=a["uid"], size=[round(a["size_w_m"], 4), round(a["size_d_m"], 4), round(a["size_h_m"], 4)])


def bed_group(R, specs, room, layout_cls, default: S.Place):
    tr = {"moved_bed": False, "flank": [], "flank_removed": [], "bunk_replaced": bunk_replaces_beds(R)}
    pl = eff_place(specs, layout_cls, default)
    beds = floor_pieces(R, lambda o: o.get("type") in BED_TYPES)
    if not beds:
        b = fallback_bed(R, room, specs, pl)
        beds = [b] if b is not None else []
        tr["fallback_bed"] = (_attr(R, b) if b is not None else None)
    if not beds:
        return tr
    bed = max(beds, key=lambda o: o["size"][0] * o["size"][1])
    wall = PLc.anchor_wall(R, pl.anchor)
    if wall is not None and not against_wall(R, bed):
        b2 = move(R, bed, wall_poses(R, wall, pl.along, bed["size"][1]))
        if b2 is not None:
            bed, tr["moved_bed"] = b2, True
    ns = floor_pieces(R, lambda o: o.get("type") in FLANK_TYPES and _attr(R, o) == "room")
    for o in ns:
        R.objs.remove(o)
    ns = [match_flank(R, o, bed, specs) for o in ns]
    fx, fy = _front(bed)
    lx, ly = math.cos(bed["yaw"]), math.sin(bed["yaw"])
    w, d = bed["size"][0], bed["size"][1]
    sides = [1.0, -1.0]
    if not pl.symmetry:
        sides.sort(key=lambda s: math.hypot(bed["x"] + s * lx - R.W / 2, bed["y"] + s * ly - R.D / 2))
        sides = sides[:1]
    for o in ns:
        put = None
        while sides and put is None:
            s = sides.pop(0)
            nw, nd = o["size"][0], o["size"][1]
            off = s * (w / 2 + FLANK_GAP + nw / 2)
            back = -(d / 2 - nd / 2)
            put = try_put(R, o, x=bed["x"] + lx * off + fx * back, y=bed["y"] + ly * off + fy * back, yaw=bed["yaw"])
        if put is not None:
            tr["flank"].append(o["id"])
        else:
            tr["flank_removed"].append(o["id"])
    return tr


def bed_tint(R, specs, fabric_field):
    fab = [s for s in specs.values() if s.cls == "fabric" and s.field == fabric_field and not s.neutral]
    if not fab or not fab[0].colours.get(fabric_field):
        return
    from .. import build as OB
    from ... import core
    hx = fab[0].colours[fabric_field]
    for o in floor_pieces(R, lambda o: o.get("type") in BED_TYPES):
        a = OB.asset(o["asset"])
        if a is None:
            continue
        t = core.fit_tint(a.get("mean_srgb") or [0.5, 0.5, 0.5], core.hex2rgb(hx), OB.TEXTILE_B3)
        if t != [0.0, 1.0, 1.0]:
            o["hsv_tint"] = t


def _storage_spec(specs):
    st = [s for s in specs.values() if s.cls == "storage" and s.field == "storage"]
    return st[0] if st else None


def builtin_wall(R, s, specs, default: S.Place) -> int:
    anc = getattr(R, "open_lay_anchor", None) or eff_place(specs, "arrangement", default).anchor
    R.open_lay_used = anc
    lay = PLc.anchor_wall(R, anc)
    win = {w[0] for w in R.sh["windows"]}
    w = PLc.anchor_wall(R, s.place.anchor) if s.place is not None and s.place.anchor != "center" else None
    cands = ([x for x in (1, 3, 2, 0) if x not in win and x != lay and x != R.sh["door"][0]]
             or [x for x in (1, 3, 2) if x != lay])


    cam_ok = all(x in PLc.CAM_WALLS for x in cands)
    if w is None or w in win or w == lay or (w in PLc.CAM_WALLS and not cam_ok):
        w = max(cands, key=lambda x: (x not in PLc.CAM_WALLS, R.wall_len(x)))
    return w


def builtin_run(R, specs, default: S.Place):
    s = _storage_spec(specs)
    if s is None or s.proc is None or s.proc.params.get("built_in") != "yes":
        return
    R.open_lay_dep = True
    wall = builtin_wall(R, s, specs, default)
    L = R.wall_len(wall)


    blocked = [(w[1] - 0.3, w[1] + w[2] + 0.3) for w in R.sh["windows"] if w[0] == wall]
    if R.sh["door"][0] == wall:
        blocked.append((R.sh["door"][1] - 0.12, R.sh["door"][1] + R.sh["door"][2] + 0.12))
    spans, x0 = [], 0.02
    for lo, hi in sorted(blocked) + [(L - 0.02, L)]:
        if lo - x0 > 0.8:
            spans.append((x0, lo))
        x0 = max(x0, hi)
    for s0, s1 in sorted(spans, key=lambda p: p[0] - p[1]):
        for t0, t1 in [(i * 0.1, j * 0.1) for n in range(12) for i in range(n + 1) for j in (n - i,)]:
            a0, a1 = s0 + t0, s1 - t1
            if a1 - a0 < 0.8:
                break
            o = _builtin_obj(R, s, wall, a0, a1)
            if not R.conflict(o):
                R.put(o)
                if not hasattr(R, "open_attr"):
                    R.open_attr = {}
                R.open_attr[o["id"]] = s.attr
                return
    R.dropped.append(f"{s.attr}.builtin:no_valid_position")


def _builtin_obj(R, s, wall, s0, s1):
    from ... import build as B, core
    width, h = s1 - s0, R.H - 0.04
    hx = s.colours.get("storage") or NEUTRAL_FINISH
    sf = s.surfaces.get("storage") or {}
    fronts = s.proc.params.get("fronts", "flat")
    parts = core.Parts()
    if sf.get("acg"):
        ms = core.catalog()["mat_by_id"].get(sf["acg"], {}).get("mean_srgb")
        mat = R.M.acg(sf["acg"], 1.0, tint=R.P.surf_tint(ms, sf.get("tint") or s.colours.get("storage")))
    else:
        mat = {"rgb": B.rgb(hx), "rough": 0.55}
    body = parts.mat("cabinet", **mat)
    seam = parts.mat("seam", rgb=B.rgb(B.hexmix(hx, "#000000", 0.35)), rough=0.8)
    d = BUILTIN_DEPTH
    parts.box([0.0, 0.0, h / 2], [width, d - 0.02, h], body)
    n = max(2, int(round(width / 0.5)))
    dw = width / n
    for i in range(1, n):
        parts.box([-width / 2 + i * dw, -d / 2 + 0.005, h / 2], [0.008, 0.012, h - 0.06], seam)
    front_y = -d / 2 - 0.006
    if fronts == "shaker":
        for i in range(n):
            cx = -width / 2 + (i + 0.5) * dw
            for z in (0.08, h - 0.08):
                parts.box([cx, front_y, z], [dw - 0.04, 0.012, 0.06], body)
            for sx in (-1, 1):
                parts.box([cx + sx * (dw / 2 - 0.05), front_y, h / 2], [0.06, 0.012, h - 0.1], body)
    elif fronts == "fluted":
        rib = 0.04
        for i in range(int(width / rib)):
            parts.box([-width / 2 + (i + 0.5) * rib, front_y, h / 2], [rib * 0.55, 0.012, h - 0.06], body)
    elif fronts in ("cane", "glass"):
        pm = parts.mat("panel", **({"rgb": B.rgb("#c9a46a"), "rough": 0.9} if fronts == "cane"
                                    else {"rgb": B.rgb("#dfe7ea"), "rough": 0.1, "trans": 0.4}))
        for i in range(n):
            cx = -width / 2 + (i + 0.5) * dw
            parts.box([cx, front_y, h * 0.62], [dw - 0.1, 0.01, h * 0.6], pm)
    return R.proc_wall(parts, "builtin", "wardrobe", wall, (s0 + s1) / 2, 0.0, gap=0.0)


def remove_replaced_cases(R, specs) -> list:
    s = _storage_spec(specs)
    if s is None or s.proc is None or s.proc.params.get("built_in") != "yes":
        return []
    if not any(str(o.get("asset", "")).startswith("ps2:") and _attr(R, o) == s.attr for o in R.objs):
        return []
    gone = [o for o in floor_pieces(R, lambda o: o.get("type") in CASE_TYPES and _attr(R, o) == s.attr)
            if not str(o.get("asset", "")).startswith("ps2:")]
    for o in gone:
        R.objs.remove(o)
    return [o["id"] for o in gone]


def PRE(R, specs):
    builtin_run(R, specs, SPACE["place"])


def POST(R, specs):
    tr = {"replaced_cases": remove_replaced_cases(R, specs)}
    tr.update(bed_group(R, specs, "bedroom", "arrangement", SPACE["place"]))
    bed_tint(R, specs, "bedding")
    R.open_room_trace = tr


PRE_HOOK = PRE
HOOK = POST
