from __future__ import annotations

import copy
import hashlib
import json
import math
import os
from pathlib import Path

from . import spec as S

FORMAT = "ps2-dens1-answers/1"
TAG = "ps2.dens1"
ENV_ANSWERS = "PS2_DENS1_ANSWERS"


GOVERNS = {"seating": ("seats",), "tables": ("tables",), "storage": ("storage", "ladders"), "beds": ("beds",),
           "decor": ("decor", "tabletop", "accents"), "art": ("decor",), "tabletop": ("tabletop",),
           "light": ("lamps",), "fixtures": ("fixtures", "mirrors"), "display": ("storage", "tables", "decor"),
           "activity": ("seats", "tables", "decor", "devices")}
GOVERNS_HANGING = ("decor",)
NEVER = tuple(S.LAMP_TYPES) + ("curtain",)


ROOM_PARTS = {"kitchen": ("kitchen_sink", "stove", "kitchen_island")}
FURNISH_TASK = "furnish a room from the decided values of its design"
FILL_TASK = "fill an open scene spec from a free-text design value"

TOPS_Q = ("How many small decorative objects does the {subj} put on the tops of tables, shelves and other furniture?",
          {"none": "none: the tops stay bare", "few": "a few", "many": "many: the tops are full"})
WALLS_Q = ("How many pictures or other decorative pieces does the {subj} hang on the walls?",
           {"none": "none", "one_two": "one or two", "several": "three to five"})
TOPS_BUDGET = {"none": 0, "few": 4, "many": 10}
WALLS_BUDGET = {"none": 0, "one_two": 2, "several": 4}


FINISH_WALLS = {"feature_wall": (2,), "acoustic": (2,), "wall_tiles": (2, 3)}


def on(name: str) -> bool:
    return os.environ.get(f"PS2_DENS1_{name}") == "1"


def any_on() -> bool:
    return on("FURNISH") or on("FILL")


def specs_of(room: str, plan: dict) -> dict:
    return {a: S.ComponentSpec.from_dict(plan.get(a) or S.neutral(room, a)) for a in S.OWNER[room]}


def plan_key(specs: dict) -> str:
    rows = [[a, s.label, s.look, s.voice, bool(s.neutral)] for a, s in specs.items()]
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]


def _text(s) -> str:
    from . import build as OB
    return OB.spec_text(s)


def governed_types(room: str) -> set:
    out: set = set()
    for attr in S.OWNER[room]:
        cls, fld = S.owner(room, attr)
        groups = GOVERNS_HANGING if (cls == "arrangement" and fld == "hanging") else GOVERNS.get(cls, ())
        for g in groups:
            out |= set(S.TYPE_GROUPS[g])
    return out


def shell_types(room: str, plan: dict, seed: int = 0) -> list:
    from .. import build as RB
    from ..rooms import hints
    from . import build as OB, rooms as RM
    RM.ensure(room)
    P = OB.ProgramOpen(room, copy.deepcopy(plan), seed)
    R = RB.Room(P, rest=True)
    hints(R)
    OB._surfaces(R)
    OB._floor_pattern(R)
    OB._windows(R)
    pre = OB.ROOM_PRE_HOOKS.get(room)
    if pre is not None:
        pre(R, P.specs)
    return sorted({str(o.get("type")) for o in R.objs})


def candidate_types(room: str, specs: dict, drawn: set) -> tuple[list, dict]:
    from . import place as PLc
    gov = governed_types(room)
    named = {o.type for s in specs.values() for o in s.objects if o.count > 0}
    sp = PLc.space_of(room)
    fixed = {t for t, _n in sp["fixed"]} | {t for t, _n in sp["neutral_seats"]} | set(ROOM_PARTS.get(room, ()))
    cands, removed = [], {"governed": [], "named": [], "drawn_or_fixed": [], "lamp_or_curtain": []}
    for t in S.POOL_TYPES:
        if t in gov:
            removed["governed"].append(t)
        elif t in named:
            removed["named"].append(t)
        elif t in drawn or t in fixed:
            removed["drawn_or_fixed"].append(t)
        elif t in NEVER:
            removed["lamp_or_curtain"].append(t)
        else:
            cands.append(t)
    return cands, removed


def furnish_lead(room: str, specs: dict) -> str:
    from ...belief import indefinite
    r = room.replace("_", " ")
    vals = [f"{a.replace('_', ' ')}: \"{_text(s)}\"" for a, s in specs.items() if not s.neutral]
    if not vals:
        return f"A design for {indefinite(r)} {r} has no decided values."
    return f"A design for {indefinite(r)} {r} has these values: " + "; ".join(vals) + "."


def furnish_questions(room: str, specs: dict, cands: list) -> tuple[dict, dict]:
    from . import questions as Q
    ld = furnish_lead(room, specs)
    r = room.replace("_", " ")
    qs, keys = {}, {}
    for t in cands:
        p = Q._plural(t)
        ins = (f"{ld} How many {p} does a furnished {r} of this design hold? Count pieces that the values name and "
               f"pieces that such a room usually has. If a value says that the room has none of them, or that the "
               f"room is kept bare or minimal, choose none.")
        Q._choice(qs, keys, f"furnish:{t}", ins,
                  {"none": "none", "one": f"one {t.replace('_', ' ')}", "two": f"two {p}",
                   "three_four": f"three or four {p}", "five_plus": f"five or more {p}"})
    return qs, keys


def fill_sources(specs: dict) -> dict:
    dec = [a for a, s in specs.items() if s.cls == "decor" and not s.neutral]
    art = [a for a, s in specs.items() if s.cls == "art" and not s.neutral]
    if not dec:
        return {"tops": None, "walls": None}
    return {"tops": dec[0], "walls": art[0] if art else dec[0]}


def fill_questions(room: str, specs: dict, src: dict) -> tuple[dict, dict]:
    from . import questions as Q
    qs, keys = {}, {}
    for name, (text, opts) in (("tops", TOPS_Q), ("walls", WALLS_Q)):
        a = src[name]
        if a is None:
            continue
        s = specs[a]
        ld, subj = Q.lead(room, a, {"label": s.label, "look": s.look, "voice": s.voice})
        Q._choice(qs, keys, f"fill:{name}", f"{ld} {text.format(subj=subj)} If the {subj} does not say, choose the "
                                            f"option that fits it best.", opts)
    return qs, keys


def _parsed(answers: dict, keys: dict, qid: str) -> tuple[list, dict]:
    from . import questions as Q
    pr = answers[qid]["probabilities"]
    v, p = Q.argmax(pr, keys[qid])
    return [v, round(p, 4)], {keys[qid][k]: round(float(pr.get(k, 0.0)), 4) for k in keys[qid]}


def ask(room: str, plan: dict, jev, drawn=(), furnish: bool = True, fill: bool = True, tag: str = TAG) -> dict:
    from . import questions as Q
    specs = specs_of(room, plan)
    r = room.replace("_", " ")
    out = {"format": FORMAT, "room": room, "plan_key": plan_key(specs), "furnish": None, "fill": None}
    if furnish:
        cands, removed = candidate_types(room, specs, set(drawn))
        qs, keys = furnish_questions(room, specs, cands)
        answers: dict = {}
        for part in Q.batches(qs):
            answers.update(jev.ask({"room": r, "task": FURNISH_TASK}, part, tag=tag).answers)
        ans, probs = {}, {}
        for t in cands:
            ans[t], probs[t] = _parsed(answers, keys, f"furnish:{t}")
        out["furnish"] = {"asked": cands, "removed": removed, "answers": ans, "probs": probs,
                          "lead": furnish_lead(room, specs)}
    if fill:
        src = fill_sources(specs)
        qs, keys = fill_questions(room, specs, src)
        answers = {}
        for part in Q.batches(qs):
            answers.update(jev.ask({"room": r, "task": FILL_TASK}, part, tag=tag).answers)
        f: dict = {}
        for name in ("tops", "walls"):
            if src[name] is None:
                f[name] = None
                continue
            a, pr = _parsed(answers, keys, f"fill:{name}")
            f[name] = {"attr": src[name], "answer": a, "probs": pr,
                       "question": qs[f"fill:{name}"]["instructions"]}
        out["fill"] = f
    return out


def load(P) -> dict:
    path = os.environ.get(ENV_ANSWERS)
    if not path:
        raise RuntimeError(f"a PS2_DENS1 switch is on but {ENV_ANSWERS} is not set")
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    key = plan_key(P.specs)
    if d.get("format") != FORMAT or d.get("room") != P.room or d.get("plan_key") != key:
        raise RuntimeError(f"{path}: not the answers of this plan (format {d.get('format')!r}, room {d.get('room')!r}, "
                           f"plan_key {d.get('plan_key')!r}; expected {FORMAT!r}, {P.room!r}, {key!r})")
    for name, part in (("FURNISH", "furnish"), ("FILL", "fill")):
        if on(name) and not isinstance(d.get(part), dict):
            raise RuntimeError(f"{path}: PS2_DENS1_{name} is on but the file has no '{part}' answers")
    return d


def furnish(R, named: set, add, room_req, lists: tuple, log: dict) -> None:
    f = R.dens1_ans["furnish"]
    if f.get("source") == "gemma":
        return furnish_gemma(R, named, add, room_req, lists, log)
    n0 = [len(x) for x in lists]
    for t in f["asked"]:
        n = S.COUNT_BINS[f["answers"][t][0]]
        if n <= 0:
            continue
        if t in named:
            log[f"room:{t}"] = {"source": "skipped", "why": "dens1: a component names the type"}
            continue
        add(room_req(t, n), "room", "fixed")
    R.dens1_furnish = {"answers": {t: list(f["answers"][t]) for t in f["asked"]},
                       "keys": [pc["key"] for x, k in zip(lists, n0) for pc in x[k:]]}


def finish_walls(R, P) -> set | None:
    from . import build as OB
    out: set = set()
    for s in P.specs.values():
        if s.cls != "wall_finish" or s.neutral:
            continue
        if s.field in FINISH_WALLS:
            out |= set(FINISH_WALLS[s.field])
        elif s.field == "backsplash":
            ws = {OB._wall_of(R, o) for o in R.objs
                  if str(o.get("id", "")).startswith("backsplash") and o.get("layer") == "skin"}
            if not ws:
                return None
            out |= ws
        else:
            return None
    return out


def _free_wall_spot(R, pc, walls, low: bool = False) -> bool:
    from .. import core
    from . import place as PLc
    a = pc["a"]
    z = max(0.9, min(R.H - a["size_h_m"] - 0.15, 1.45 - a["size_h_m"] / 2))
    for wall in walls:
        (px, py), (ux, uy), (nx, ny), L = core.wall_frame(R.sh, wall)
        busy = []
        for o in R.objs:
            if o.get("layer") is not None or o.get("placement") in ("wall_mounted", "ceiling"):
                continue
            if low and o["z"] + o["size"][2] + 0.15 <= z:
                continue
            rr = math.hypot(o["size"][0], o["size"][1]) / 2
            if (o["x"] - px) * nx + (o["y"] - py) * ny - rr < 0.6:
                sc = (o["x"] - px) * ux + (o["y"] - py) * uy
                busy.append((sc - rr, sc + rr))
        hw = a["size_w_m"] / 2 + 0.1
        for s0 in sorted((i * 0.1 for i in range(int(L / 0.1) + 1)), key=lambda v: abs(v - L / 2)):
            if s0 - hw < 0.1 or s0 + hw > L - 0.1 or any(b0 < s0 + hw and b1 > s0 - hw for b0, b1 in busy):
                continue
            x, y, yaw = R.wall_xy(wall, s0, a["size_d_m"], 0.01)
            o = PLc._obj(R, pc, pc["key"], x, y, yaw, z)
            if o is None:
                return False
            o["placement"] = "wall_mounted"
            if PLc._try_put(R, o):
                return True
    return False


def _wall_item(R, pc, used, walls) -> bool:
    from . import place as PLc
    a = pc["a"]
    z = max(0.9, min(R.H - a["size_h_m"] - 0.15, 1.45 - a["size_h_m"] / 2))
    for wall in walls:
        L = R.wall_len(wall)
        for s in sorted((i * 0.1 for i in range(int(L / 0.1) + 1)), key=lambda s: abs(s - L / 2)):
            if any(w == wall and abs(s - s2) < (a["size_w_m"] + wd) / 2 + 0.25 for (w, s2, wd) in used):
                continue
            x, y, yaw = R.wall_xy(wall, s, a["size_d_m"], 0.01)
            o = PLc._obj(R, pc, pc["key"], x, y, yaw, z)
            if o is None:
                return False
            o["placement"] = "wall_mounted"
            if PLc._try_put(R, o):
                used.append((wall, s, a["size_w_m"]))
                return True
    return False


def fill(R, P, hang) -> dict:
    from .. import core
    from . import build as OB, place as PLc
    f = R.dens1_ans["fill"]
    if f.get("source") == "gemma":
        return fill_gemma(R, P, hang)
    tr: dict = {"tops": None, "walls": None}
    rt = OB._retrieve()
    used = {o["asset"] for o in R.objs}

    def fetch(q, types, k):
        if rt is None:
            tr["error"] = "retrieval unavailable"
            return []
        try:
            hits = rt.objects(q, types=list(types), k=k, exclude=frozenset(used))
        except Exception as e:
            tr["error"] = repr(e)[:200]
            return []
        return [OB.asset(h["uid"]) for h in hits if OB.asset(h["uid"])]

    at = f.get("tops")
    if at:
        text, b = OB.spec_text(P.specs[at["attr"]]), at["answer"][0]
        budget, placed = TOPS_BUDGET[b], []
        tops = [t for k in ("table", "counter", "shelf") for t in PLc.supports(R, k) if t.get("z", 0) <= OB.DENSE_TOP_H]
        seen, tops2 = set(), []
        for t in sorted(tops, key=lambda t: -t["w"] * t["d"]):
            key = (t.get("id"), round(t["x"], 2), round(t["y"], 2))
            if key not in seen:
                seen.add(key)
                tops2.append(t)
        on_n: dict = {}
        for o in R.objs:
            if o.get("on"):
                on_n[o["on"]] = on_n.get(o["on"], 0) + 1
        for t in tops2:
            if budget <= 0:
                break
            cap = 1 if b == "few" else (1 if t["w"] < 0.6 else (2 if t["w"] < 1.2 else 3))
            n = min(budget, cap - on_n.get(t.get("id"), 0))
            if n <= 0 or t["d"] < 0.15:
                continue
            got = 0
            for a in fetch(text, OB.TOP_TYPES, n + 4):
                if got >= n:
                    break
                if a.get("placement") == "floor" or a["size_w_m"] > t["w"] or a["size_d_m"] > t["d"] \
                        or a["size_h_m"] > 0.6:
                    continue
                pc = {"key": f"dens1_top.{a['type']}{len(placed) + 1}", "type": a["type"], "a": a, "attr": at["attr"],
                      "role": None, "surface": "table"}
                if PLc._on_support(R, pc, [t]):
                    used.add(a["uid"])
                    got += 1
                    placed.append(pc["key"])
            budget -= got
        tr["tops"] = {"attr": at["attr"], "answer": list(at["answer"]), "budget": TOPS_BUDGET[b], "tops": len(tops2),
                      "placed": placed}

    aw = f.get("walls")
    if aw:
        s, b = P.specs[aw["attr"]], aw["answer"][0]
        have = sum(1 for o in R.objs if o.get("placement") == "wall_mounted" and o.get("layer") is None
                   and o.get("type") in OB.WALL_PICS)
        need = max(0, WALLS_BUDGET[b] - have)
        fw = finish_walls(R, P)
        why = None
        if hang is not None:
            why = "a decided hanging value places the wall pieces"
        elif fw is None:
            why = "the wall of a decided wall finish could not be determined"
        allowed = [] if why else [w for w in (2, 3) if w not in fw]
        if not why and not allowed:
            why = "walls 2 and 3 carry a decided wall finish"
        placed = []
        if need and allowed:
            named = any(o.type in OB.WALL_PICS and o.surface == "wall" and o.count > 0 for o in s.objects)
            wtypes = sorted({o.type for o in s.objects if o.type in OB.WALL_PICS and o.surface == "wall"}) if named \
                else OB.WALL_TYPES
            cands = fetch(OB.spec_text(s), wtypes, need + 3)
            low = S.TYPE_GROUPS["seats"] + S.TYPE_GROUPS["tables"] + S.TYPE_GROUPS["storage"] + S.TYPE_GROUPS["beds"]
            anchors = []
            for o in R.objs:
                if o.get("layer") is not None or o.get("placement") in ("wall_mounted", "ceiling") or o.get("on") \
                        or str(o.get("asset", "")).startswith("ps2:") or o.get("proc") or o.get("type") in PLc.WALL_FIX:
                    continue
                if o.get("type") not in low or o["size"][2] > 1.3:
                    continue
                for wall in allowed:
                    (px, py), (ux, uy), (nx, ny), _L = core.wall_frame(R.sh, wall)
                    dist = (o["x"] - px) * nx + (o["y"] - py) * ny
                    if dist < max(o["size"][0], o["size"][1]) / 2 + 0.3:
                        anchors.append((wall, (o["x"] - px) * ux + (o["y"] - py) * uy, o["z"] + o["size"][2],
                                        o["size"][0]))
                        break
            anchors.sort(key=lambda t: (t[0], -t[3]))
            wl: list = []
            for a in cands:
                if len(placed) >= need:
                    break
                pc = {"key": f"dens1_wall.{a['type']}{len(placed) + 1}", "type": a["type"], "a": a, "attr": aw["attr"],
                      "role": None, "surface": "wall"}
                ok = False
                while anchors and not ok:
                    wall, s0, ztop, _w = anchors.pop(0)
                    z = max(ztop + 0.2, 1.45 - a["size_h_m"] / 2)
                    if z + a["size_h_m"] > R.H - 0.15:
                        continue
                    x, y, yaw = R.wall_xy(wall, s0, a["size_d_m"], 0.01)
                    o = PLc._obj(R, pc, pc["key"], x, y, yaw, z)
                    if o is not None:
                        o["placement"] = "wall_mounted"
                        ok = PLc._try_put(R, o)
                        if ok:
                            wl.append((wall, s0, a["size_w_m"]))
                if not ok:
                    ok = _free_wall_spot(R, pc, allowed)
                if not ok and named:
                    ok = _wall_item(R, pc, wl, [w for w in (2, 1, 3) if w not in fw])
                if ok:
                    used.add(a["uid"])
                    placed.append(pc["key"])
        tr["walls"] = {"attr": aw["attr"], "answer": list(aw["answer"]), "budget": WALLS_BUDGET[b], "have": have,
                       "finish_walls": sorted(fw) if fw is not None else None, "placed": placed,
                       **({"no_pictures_because": why} if why else {})}
    return tr


def trace(R) -> dict:
    objs = {o["id"]: o for o in R.objs}
    by_key = {k: i for i, k in getattr(R, "open_key", {}).items() if i in objs}
    out: dict = {}
    f = getattr(R, "dens1_furnish", None)
    if f is not None:
        out["furnish"] = {"answers": f["answers"],
                          "placed": [[k, objs[by_key[k]].get("type"), by_key[k]] for k in f["keys"] if k in by_key],
                          "not_placed": [k for k in f["keys"] if k not in by_key]}
    g = getattr(R, "dens1_fill", None)
    if g is not None:
        out["fill"] = g
    return out


DRESS_MAX_ROOM = 6
DRESS_MAX_WALL = 4
DRESS_SLOT_W = 0.25
DRESS_ROW_D = 0.5
DRESS_FX = (0.0, -0.3, 0.3, -0.15, 0.15)
DRESS_FY = (0.0, -0.3, 0.3)
DRESS_WORDS = 8
DRESS_KINDS = ("table", "counter", "shelf")
DRESS_WALL = ("painting", "board", "wall_clock", "mirror")


DRESS_NEVER = ("cushion",)


DRESS_HARD = ("seating", "tables", "storage", "beds", "light", "fixtures")
DRESS_EXC = ("wall_panel", "lamp_bulb", "floor_skin", "led_strip", "curtain")


DRESS_DEVICE = ("tv", "computer", "printer", "speaker", "small_appliance", "coffee_machine", "microwave")
DRESS_DEVICE_H = 1.2
DRESS_TV_TOPS = ("tv_stand", "sideboard", "console_table")


DRESS_ORNAMENT = ("vase", "candle", "sculpture", "flowers", "tabletop_decor", "plant", "globe", "grandfather_clock")


DRESS_BLOCK = ("speaker", "printer", "mirror")


DRESS_FLOOR_BLOCK = ("stool", "sculpture")
DRESS_FLOOR_KEEP = {"waiting_room": ("water_dispenser",)}
DRESS_COUNTER_ONLY = ("microwave", "coffee_machine", "small_appliance")
DRESS_COUNTER = "kitchen_counter"

DRESS_FILL_TOPS = ("books", "tableware", "plant", "vase", "flowers", "candle", "tabletop_decor")
DRESS_FILL_TOPS_ROOM = {"children_room": ("toy",)}
DRESS_FILL_WALL = ("painting",)


DRESS_ALIAS = {"book": "books"}
DRESS_STATE_CLS = ("decor", "art", "tabletop")
DRESS_STATES = ("complete", "open", "empty")
DRESS_REASON_WORDS = 5


DRESS_TOP_OF = tuple(S.TYPE_GROUPS["tables"]) + ("sideboard", "tv_stand", "dresser", "console_table",
                                                  "bookshelf", "shelf", "cabinet", "display_case")


FULL_MAX_ROOM = 10

FULL_MAX_WALL = 6
FULL_TOP_N = (2, 5)
FULL_MIN_TYPES = 8


FULL_TOP_TYPES = ("chest_trunk", "toy_box", "file_cabinet", "shoe_rack", "washing_machine", "piano")


FULL_VANITY_Z = 0.86
FULL_VANITY_FX = (-0.5, 0.5)
FULL_VANITY_W = 0.2
FULL_ONE = ("pedestal",)
FULL_FX = DRESS_FX + (-0.45, 0.45)
FULL_FY = (0.0, -0.35, 0.35)
FULL_ROW_D = 0.35
FULL_NO_FLOOR = ("sculpture",)


def dress_owner(specs: dict) -> tuple:
    dec = [a for a, s in specs.items() if s.cls == "decor" and not s.neutral]
    art = [a for a, s in specs.items() if s.cls == "art" and not s.neutral]
    own = dec[0] if dec else "room"
    return own, (art[0] if art else own)


def dress_gov(specs: dict) -> dict:
    out: dict = {}
    for c in DRESS_STATE_CLS:
        xs = [a for a, s in specs.items() if s.cls == c and not s.neutral]
        out[c] = xs[0] if xs else None
    return out


def dress_lists_full(room: str, specs: dict, drawn: set) -> dict:
    from .. import open_values as OV
    from . import build as OB, place as PLc
    sp = PLc.space_of(room)
    once = set(PLc.SIT_AT) | set(S.TYPE_GROUPS["beds"]) | ({sp["focal"]} if sp["focal"] else set())
    parts = set(ROOM_PARTS.get(room, ()))
    removed: dict = {"lamp_or_curtain": [], "drawn": [], "once_per_room": [], "never": [], "not_floor": []}
    cands = []
    for t in S.POOL_TYPES:
        if t in NEVER:
            removed["lamp_or_curtain"].append(t)
        elif t in drawn or t in parts:
            removed["drawn"].append(t)
        elif t in once:
            removed["once_per_room"].append(t)
        elif t in DRESS_NEVER or t in FULL_NO_FLOOR:
            removed["never"].append(t)
        elif OV._surface(t, None) not in ("floor", "wall") or t in DRESS_WALL:
            removed["not_floor"].append(t)
        else:
            cands.append(t)
    named = {o.type for s in specs.values() for o in s.objects if o.count > 0}
    small = [t for t in S.POOL_TYPES
             if (OV._surface(t, None) in ("table", "shelf", "counter", "sill") or t in OB.TOP_TYPES)
             and t not in NEVER and t not in DRESS_NEVER and t not in cands and t not in S.TYPE_GROUPS["fixtures"]
             and not (t in DRESS_DEVICE and (t in named or t in drawn))
             and not (t in DRESS_COUNTER_ONLY and room != "kitchen")]
    return {"room_types": cands, "room_tops": [t for t in cands if t in DRESS_TOP_OF or t in FULL_TOP_TYPES],
            "small_types": small, "device_types": [t for t in small if t in DRESS_DEVICE],
            "ornament_types": [t for t in small if t in DRESS_ORNAMENT],
            "everyday_types": [t for t in small if t not in DRESS_DEVICE and t not in DRESS_ORNAMENT],
            "wall_types": [t for t in DRESS_WALL if t not in drawn], "removed": removed}


def dress_prompt_full(room: str, specs: dict, present: dict, survey: dict, lists: dict) -> str:
    r = room.replace("_", " ")
    vals = [f'- {a}: "{_text(s)}"' for a, s in specs.items() if not s.neutral]
    gov = dress_gov(specs)
    dec, art, tab = gov["decor"], gov["art"], gov["tabletop"]
    judged = [a for a in (dec, art, tab) if a is not None]
    lo, hi = FULL_TOP_N
    tops = []
    for t in survey["tops"]:
        tgt = min(int(t["cap"]), max(lo, min(hi, int(t["w"] / DRESS_SLOT_W))))
        tops.append(f"- {t['label']}: top {t['w']:.2f} x {t['d']:.2f} m at height {t['z']:.2f} m, holds "
                    f"{_n_list(t['holds'])}; "
                    + (f"target: {tgt} more objects (at most {int(t['cap'])})" if tgt > 0 else "full: add nothing here")
                    + ("" if t["z"] <= DRESS_DEVICE_H else "; too high for devices")
                    + (f'; set by the value {tab}: add here only when you judge {tab} "open"' if t.get("focal") else ""))
    walls = lists["wall_types"] if survey["walls"]["allowed"] else []
    lst = lambda xs: ", ".join(xs) or "none"
    n_floor, n_wall = sum(present["floor"].values()), sum(present["walls"].values())
    size = present.get("room_m")
    if judged:
        means = []
        if dec is not None:
            means.append(f'- "empty" for {dec}: add nothing on any furniture top, no wall piece and no ornament. '
                         "Furniture and other floor pieces that a person uses are still added.")
        if art is not None:
            means.append(f'- "empty" for {art}: add no wall piece.')
        if tab is not None:
            means.append(f'- {tab}: add objects on the top that it sets only when its state is "open".')
        judge = [f"First judge each of these values: {', '.join(judged)}. Give each one of three states:",
                 '- "empty": the value asks for empty, bare, clear or uncluttered surfaces or walls, or for no '
                 'ornaments at all. A value that asks for empty surfaces and also states a number is "empty".',
                 '- "complete": the value names concrete pieces: one piece in the singular ("one sketch", "a single '
                 'vase", "a giant screen"), a list of two or more kinds of pieces ("a trunk, a clock and a tea '
                 'service", "pothos, journals and a bonsai"), or a number of pieces ("three prints and two vases", '
                 '"ten frames").',
                 '- "open": the value names no concrete piece (it describes a theme, a style, a mood or a pattern), '
                 'or it names only one kind of piece in the plural without a number ("prints", "plants").',
                 "What a state means for your additions:", *means,
                 '- "complete" and "open" forbid nothing else: the pieces of the value stay as they are, and pieces '
                 "of other kinds are added beside them."]
    else:
        judge = ["No value of this room governs ornaments or table tops."]
    conly = [t for t in lists["device_types"] if t in DRESS_COUNTER_ONLY]
    counter = f" A {' or '.join(conly)} stands only on a top with the label {DRESS_COUNTER}#<n>, never on an " \
        "island or a table." if conly else ""
    high = [t for t in lists["room_tops"] if t in ("bookshelf", "shelf", "cabinet", "display_case")]
    return "\n".join([
        f"You are an experienced interior designer. You furnish one {r} fully for one person, whose taste the decided "
        "values below describe. The room is too empty now: large parts of the floor, of the furniture tops and of the "
        "walls are bare. Add furniture, everyday objects and decoration until the room looks lived-in and complete, "
        "not too crowded and not empty.",
        "",
        'The design of the room has these decided values (attribute: "name: look"):',
        *(vals or ["- (none)"]),
        "",
        *([f"The room measures {size[0]:.1f} x {size[1]:.1f} m."] if size else []),
        "The room already holds these pieces:",
        f"- on the floor: {_n_list(present['floor'])}",
        f"- on furniture tops: {_n_list(present['tops'])}",
        f"- on the walls: {_n_list(present['walls'])}",
        f"- at the ceiling: {_n_list(present['ceiling'])}",
        "",
        "Furniture tops that can carry objects (no other piece of the room has such a top):",
        *(tops or ["- (none)"]),
        "",
        "Small objects are of two kinds:",
        f"- everyday objects, which a person uses: {lst(lists['everyday_types'])}; and the devices: "
        f"{lst(lists['device_types'])}.",
        f"- ornaments, which are placed for looks: {lst(lists['ornament_types'])}; and every wall piece.",
        "",
        *judge,
        "",
        'Targets. Reach each target; stay below it only where a state "empty" forbids the pieces or no allowed type '
        "fits the function of the room:",
        f"A. Floor: about {FULL_MAX_ROOM} floor pieces in the room after your additions (it holds {n_floor} now). Add "
        f"the furniture and the other floor pieces that this person's {r} still lacks, at most {FULL_MAX_ROOM} added "
        "pieces in total.",
        "B. Tops: each top of the list above gets the number of objects named as its target. The top of a piece that "
        f"you add gets {lo} to {hi} objects by its size.",
        (f"C. Walls: at least {FULL_MAX_WALL} wall pieces in the room after your additions (it holds {n_wall} now); "
         f"add at most {FULL_MAX_WALL}." if walls else "C. Walls: the walls of this room take no further piece."),
        f"D. Variety: at least {FULL_MIN_TYPES} different types among all pieces that you add.",
        "",
        "Rules:",
        "1. Every added piece must fit the function of the room and the style of the values.",
        "2. Never add a piece that a value excludes.",
        "3. Do not add another piece of a kind whose exact number a value states (for example a value with two "
        "armchairs allows no third armchair).",
        f"4. A device stands only on the top that you name for it, and only on a top lower than {DRESS_DEVICE_H} m. "
        f"A tv stands only on a {', '.join(DRESS_TV_TOPS[:-1])} or {DRESS_TV_TOPS[-1]} (one of the list of tops, or one "
        'that you add in "room_pieces"), never on a coffee table, a dining table or a desk.' + counter,
        "5. A sculpture stands on a top or on a pedestal that you add, never on the floor.",
        "6. Give a quantity for every piece.",
        '7. Write each type exactly as it is written in the lists of allowed types (for example "books", also for '
        "one book).",
        "",
        "Answer with one JSON object with these keys:",
        '"value_states": one entry for each value that you judge (an empty list when there is none): {"attribute", '
        f'"state", "reason"}}; "reason" has at most {DRESS_REASON_WORDS} words.',
        '"strategy": one or two sentences: what the room still lacks for this person and how your additions reach '
        "the targets.",
        f'"room_pieces": pieces that stand on the floor, each {{"type", "count"}}; the counts sum to at most '
        f'{FULL_MAX_ROOM}. Allowed types with a top that can carry objects: {lst(lists["room_tops"])}'
        + (f" (a {' or '.join(high)} only when it is lower than 1.6 m)" if high else "")
        + f". Allowed types without such a top: {lst([t for t in lists['room_types'] if t not in lists['room_tops']])}.",
        '"on_tops": one entry for each furniture top that gets objects: {"top", "objects"}. "top" is a label of the '
        'list of tops above, or "<type>#<n>" for the top of a room piece with a top that you add; <n> continues the '
        'numbers of that type in the list (the first added piece of a type that the list does not hold is '
        '"<type>#1"). "objects" is a list of {"type", "text", "count"}; "text" describes the object for retrieval in '
        f"at most {DRESS_WORDS} words, in the style of the values. Allowed types: the everyday objects, the devices "
        "and the ornaments named above.",
        '"wall_pieces": pictures or other wall pieces to add, each {"type", "text", "count"}; the counts sum to at '
        f'most {FULL_MAX_WALL}. Allowed types: '
        f'{", ".join(walls) or "none (the walls of this room take no further piece)"}.',
        "An empty list means that nothing is added.",
    ])


def dress_lists(room: str, specs: dict, drawn: set, mode: str = "both") -> dict:
    if mode == "full":
        return dress_lists_full(room, specs, set(drawn))
    from .. import open_values as OV
    from . import build as OB, place as PLc
    cands, removed = candidate_types(room, specs, set(drawn))
    never = set(DRESS_NEVER) | set(PLc.SIT_AT)
    removed["dens2_never"] = [t for t in cands if t in never]
    cands = [t for t in cands if t not in never]
    removed["dens2b_not_floor"] = [t for t in cands if OV._surface(t, None) not in ("floor", "wall") or t in DRESS_WALL]
    cands = [t for t in cands if t not in removed["dens2b_not_floor"]]
    keep = set(DRESS_FLOOR_KEEP.get(room, ()))
    removed["dens2b_blocked"] = [t for t in cands if t in DRESS_BLOCK or t in DRESS_FLOOR_BLOCK or (
        t not in keep and (t in S.TYPE_GROUPS["devices"] or t in S.TYPE_GROUPS["fixtures"])
        and OV._surface(t, None) == "floor")]
    cands = [t for t in cands if t not in removed["dens2b_blocked"]]
    hard: set = set()
    for attr in S.OWNER[room]:
        cls, _fld = S.owner(room, attr)
        if cls in DRESS_HARD:
            for g in GOVERNS.get(cls, ()):
                hard |= set(S.TYPE_GROUPS[g])
    named = {o.type for s in specs.values() for o in s.objects if o.count > 0}
    small = [t for t in S.POOL_TYPES
             if (OV._surface(t, None) in ("table", "shelf", "counter", "sill") or t in OB.TOP_TYPES)
             and t not in NEVER and t not in never and t not in hard and t not in cands
             and t not in S.TYPE_GROUPS["fixtures"]
             and not (t in DRESS_DEVICE and (t in named or t in drawn))
             and t not in DRESS_BLOCK and not (t in DRESS_COUNTER_ONLY and room != "kitchen")]
    return {"room_types": cands, "room_tops": [t for t in cands if t in DRESS_TOP_OF], "small_types": small,
            "device_types": [t for t in small if t in DRESS_DEVICE],
            "ornament_types": [t for t in small if t in DRESS_ORNAMENT],
            "everyday_types": [t for t in small if t not in DRESS_DEVICE and t not in DRESS_ORNAMENT],
            "wall_types": [t for t in DRESS_WALL if t not in hard and t not in DRESS_BLOCK], "removed": removed}


def present_pieces(scene: dict) -> dict:
    out: dict = {"floor": {}, "tops": {}, "walls": {}, "ceiling": {}}
    for o in scene["objects"]:
        t = str(o.get("type"))
        if o.get("layer") is not None or t in DRESS_EXC:
            continue
        w = "tops" if o.get("on") else "walls" if o.get("placement") == "wall_mounted" else \
            "ceiling" if (o.get("placement") == "ceiling" or t == "ceiling_lamp") else "floor"
        out[w][t] = out[w].get(t, 0) + 1
    return out


def _n_list(d: dict) -> str:
    return ", ".join(f"{n} {t.replace('_', ' ')}" for t, n in d.items()) if d else "nothing"


def dress_prompt(room: str, specs: dict, present: dict, survey: dict, lists: dict, mode: str = "both") -> str:
    if mode == "full":
        return dress_prompt_full(room, specs, present, survey, lists)


    r = room.replace("_", " ")
    vals = [f'- {a}: "{_text(s)}"' for a, s in specs.items() if not s.neutral]
    gov = dress_gov(specs)
    dec, art, tab = gov["decor"], gov["art"], gov["tabletop"]
    judged = [a for a in (dec, art, tab) if a is not None]
    tops = []
    for t in survey["tops"]:
        if t.get("focal"):
            tops.append(f"- {t['label']}: set by the value {tab}; add nothing here")
            continue
        tops.append(f"- {t['label']}: top {t['w']:.2f} x {t['d']:.2f} m at height {t['z']:.2f} m, holds "
                    f"{_n_list(t['holds'])}, room for {t['cap']} more"
                    + ("" if t["z"] <= DRESS_DEVICE_H else "; too high for devices"))
    walls = lists["wall_types"] if survey["walls"]["allowed"] else []
    lst = lambda xs: ", ".join(xs) or "none"
    if judged:
        judge = [f"First judge each of these values: {', '.join(judged)}. Give each one of three states:",


                 '- "complete": the value names concrete pieces: one piece in the singular ("one sketch", "a single '
                 'vase", "a giant screen"), a list of two or more kinds of pieces ("a trunk, a clock and a tea '
                 'service", "pothos, journals and a bonsai"), or a number of pieces ("three prints and two vases", '
                 '"ten frames", "zero ornaments"). The named pieces are all pieces of that kind in the room.',
                 '- "empty": the value asks for empty, bare, clear or uncluttered surfaces. A value that asks for '
                 'empty surfaces and also states a number is "empty".',
                 '- "open": the value names no concrete piece (it describes a theme, a style, a mood or a pattern), '
                 'or it names only one kind of piece in the plural without a number ("prints", "plants").']
    else:
        judge = ["No value of this room governs ornaments or table tops."]
    if dec is not None:
        rule3 = f'3. Ornaments (on tops, on the floor and on walls) are added only when you state "open" for {dec}. ' \
            'After "complete" add no ornament of any type. After "empty" add no ornament and put nothing on any ' \
            "furniture top." \
            + (f' Wall pieces are added only when you also state "open" for {art}.' if art is not None else "")
    elif art is not None:
        rule3 = f"3. The value {art} sets the ornaments of this room: add no ornament and no wall piece."
    else:
        rule3 = "3. No value of this room governs ornaments: ornaments that fit the style may be added, but nothing " \
            "on a top that a value sets."
    high = [t for t in lists["room_tops"] if t in ("bookshelf", "shelf", "cabinet", "display_case")]
    conly = [t for t in lists["device_types"] if t in DRESS_COUNTER_ONLY]
    counter = f" A {' or '.join(conly)} stands only on a top with the label {DRESS_COUNTER}#<n>, never on an " \
        "island or a table." if conly else ""
    return "\n".join([
        f"You are an experienced interior designer. You finish the furnishing of one {r}. The room is designed for one "
        f"person. It must look lived-in and finished, not empty.",
        "",
        'The design of the room has these decided values (attribute: "name: look"):',
        *(vals or ["- (none)"]),
        "",
        "The room already holds these pieces:",
        f"- on the floor: {_n_list(present['floor'])}",
        f"- on furniture tops: {_n_list(present['tops'])}",
        f"- on the walls: {_n_list(present['walls'])}",
        f"- at the ceiling: {_n_list(present['ceiling'])}",
        "",
        "Furniture tops that can carry objects (no other piece of the room has such a top):",
        *(tops or ["- (none)"]),
        "",
        "Small objects are of two kinds:",
        f"- everyday objects, which a person uses: {lst(lists['everyday_types'])}; and the devices: "
        f"{lst(lists['device_types'])}.",
        f"- ornaments, which are placed for looks: {lst(lists['ornament_types'])}; and every wall piece.",
        "",
        *judge,
        "",
        f"Then add what a {r} of this type and this design usually also holds. Rules:",
        "1. Every added piece must fit the style of the values and the function of the room.",
        "2. Never add a piece that a value excludes.",
        rule3,
        "4. Everyday objects may stand on tops, unless a value asks for empty, bare, clear or uncluttered surfaces.",
        f"5. A device stands only on the top that you name for it, and only on a top lower than {DRESS_DEVICE_H} m. "
        f"A tv stands only on a {', '.join(DRESS_TV_TOPS[:-1])} or {DRESS_TV_TOPS[-1]} (one of the list of tops, or one "
        'that you add in "room_pieces"), never on a coffee table, a dining table or a desk.' + counter,
        "6. Do not repeat pieces that are already present, unless more of them is usual (for example books on shelves "
        "or tableware on a dining table).",
        "7. Give a quantity for every piece.",
        '8. Write each type exactly as it is written in the lists of allowed types (for example "books", also for '
        "one book).",
        "",
        "Answer with one JSON object with these keys:",
        '"value_states": one entry for each value that you judge (an empty list when there is none): {"attribute", '
        f'"state", "reason"}}; "reason" has at most {DRESS_REASON_WORDS} words.',
        '"strategy": one or two sentences: what the room still needs and what the values forbid.',
        f'"room_pieces": pieces that stand on the floor, at most {DRESS_MAX_ROOM} pieces in total, each {{"type", '
        f'"count"}}. Allowed types with a top that can carry objects: {lst(lists["room_tops"])}'
        + (f" (a {' or '.join(high)} only when it is lower than 1.6 m)" if high else "")
        + f". Allowed types without such a top: {lst([t for t in lists['room_types'] if t not in lists['room_tops']])}.",
        '"on_tops": one entry for each furniture top that gets objects: {"top", "objects"}. "top" is a label of the '
        'list of tops above, or "<type>#<n>" for the top of a room piece with a top that you add; <n> continues the '
        'numbers of that type in the list (the first added piece of a type that the list does not hold is '
        '"<type>#1"). "objects" is a list of {"type", "text", "count"}; "text" describes the object for retrieval in '
        f"at most {DRESS_WORDS} words, in the style of the values. Do not put more objects on a top than it has room "
        f"for. Allowed types: the everyday objects, the devices and the ornaments named above.",
        f'"wall_pieces": pictures or other wall pieces to add, at most {DRESS_MAX_WALL} in total, each {{"type", '
        f'"text", "count"}}. Allowed types: {", ".join(walls) or "none (the walls of this room take no further piece)"}.',
        "An empty list means that nothing is added.",
    ])


def dress_schema() -> dict:
    item = {"type": "object", "properties": {"type": {"type": "string"}, "text": {"type": "string"},
                                             "count": {"type": "integer"}},
            "required": ["type", "text", "count"], "additionalProperties": False}
    piece = {"type": "object", "properties": {"type": {"type": "string"}, "count": {"type": "integer"}},
             "required": ["type", "count"], "additionalProperties": False}
    top = {"type": "object", "properties": {"top": {"type": "string"}, "objects": {"type": "array", "items": item}},
           "required": ["top", "objects"], "additionalProperties": False}
    state = {"type": "object", "properties": {"attribute": {"type": "string"},
                                              "state": {"type": "string", "enum": list(DRESS_STATES)},
                                              "reason": {"type": "string"}},
             "required": ["attribute", "state", "reason"], "additionalProperties": False}
    return {"type": "object",
            "properties": {"value_states": {"type": "array", "items": state}, "strategy": {"type": "string"},
                           "room_pieces": {"type": "array", "items": piece},
                           "on_tops": {"type": "array", "items": top}, "wall_pieces": {"type": "array", "items": item}},
            "required": ["value_states", "strategy", "room_pieces", "on_tops", "wall_pieces"],
            "additionalProperties": False}


def top_cap(t: dict, full: bool = False) -> int:
    if t["d"] < 0.15:
        return 0
    if full and t.get("type") in FULL_ONE:
        return 1
    if full and t.get("fx"):
        return len(t["fx"])
    return max(FULL_TOP_N[0] if full else 1, min(len(DRESS_FX), int(t["w"] / DRESS_SLOT_W))) \
        * (2 if t["d"] >= DRESS_ROW_D else 1)


def dress_answers(room: str, specs: dict, reply: dict, lists: dict, survey: dict, drawn=(), mode: str = "both") -> tuple:
    dropped: list = []

    def text_of(x) -> str:
        s = " ".join(str(x or "").split()[:DRESS_WORDS])
        return "".join(ch for ch in s if ch.isalnum() or ch in " ,'-")[:80].strip(" ,")

    def count_of(x) -> int:
        try:
            return int(x)
        except (TypeError, ValueError):
            return 0

    def rows(key):
        v = reply.get(key) if isinstance(reply, dict) else None
        return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


    gov = dress_gov(specs)
    given = {str(x.get("attribute")): x for x in reversed(rows("value_states"))}
    states: dict = {}
    for cls, a in gov.items():
        if a is None:
            continue
        g = given.get(a)
        if g is None or str(g.get("state")) not in DRESS_STATES:
            states[a] = {"cls": cls, "state": "complete", "reason": "", "source": "default: no valid state in the reply"}
        else:
            states[a] = {"cls": cls, "state": str(g["state"]), "source": "reply",
                         "reason": " ".join(str(g.get("reason") or "").split()[:DRESS_REASON_WORDS])}
    dec, art = gov["decor"], gov["art"]


    orn_why = None
    if dec is not None and states[dec]["state"] != "open":
        orn_why = (f"ornament: decor-class value {states[dec]['state']}", dec)
    elif dec is None and art is not None:
        orn_why = ("ornament: art-class value without a decor-class value", art)
    wall_why = orn_why
    if wall_why is None and art is not None and states[art]["state"] != "open":
        wall_why = (f"wall piece: art-class value {states[art]['state']}", art)

    tops_why = ("top: decor-class value empty", dec) if dec is not None and states[dec]["state"] == "empty" else None
    full = mode == "full"
    tab_open = False
    if full:


        d_empty = dec is not None and states[dec]["state"] == "empty"
        a_empty = art is not None and states[art]["state"] == "empty"
        orn_why = ("ornament: decor-class value empty", dec) if d_empty else None
        wall_why = ("wall piece: decor-class value empty", dec) if d_empty else \
            ("wall piece: art-class value empty", art) if a_empty else None
        tops_why = ("top: decor-class value empty", dec) if d_empty else None
        tab_open = gov["tabletop"] is not None and states[gov["tabletop"]]["state"] == "open"
    max_room = FULL_MAX_ROOM if full else DRESS_MAX_ROOM
    max_wall = FULL_MAX_WALL if full else DRESS_MAX_WALL
    top_of = DRESS_TOP_OF + FULL_TOP_TYPES if full else DRESS_TOP_OF

    def drop(part, t, n, why, top=None):
        w, by = why if isinstance(why, tuple) else (why, None)
        dropped.append({"part": part, **({"top": top} if top is not None else {}), "type": t, "count": n, "why": w,
                        **({"by": by} if by else {})})

    pieces, left = [], max_room
    for it in rows("room_pieces"):
        t, n = str(it.get("type")), count_of(it.get("count"))
        why = "mode fill: no floor piece" if mode == "fill" else \
            "type not in the allowed room types" if t not in lists["room_types"] else \
            "count below 1" if n < 1 else "type listed twice" if any(t == p[0] for p in pieces) else \
            orn_why if t in DRESS_ORNAMENT else None
        if why:
            drop("room_pieces", t, n, why)
            continue
        if n > left:
            drop("room_pieces", t, n - left, f"cap: at most {max_room} room pieces")
            n = left
        if n > 0:
            pieces.append([t, n])
            left -= n
    srow = {t["label"]: t for t in survey["tops"]}
    caps = {lab: int(t["cap"]) for lab, t in srow.items()}
    ntype: dict = {}
    for t in survey["tops"]:
        ntype[t["type"]] = ntype.get(t["type"], 0) + 1

    new = {f"{t}#{ntype.get(t, 0) + k}": t for t, n in pieces if t in top_of for k in range(1, n + 1)}
    notop = {f"{t}#{k}" for t, n in pieces if t not in top_of for k in range(1, n + 1)}
    own, wown = dress_owner(specs)
    fill_tops = set(DRESS_FILL_TOPS) | set(DRESS_FILL_TOPS_ROOM.get(room, ()))
    tops = []
    for it in rows("on_tops"):
        lab = str(it.get("top"))
        objs = [x for x in (it.get("objects") or []) if isinstance(x, dict)]
        bad = None if (lab in caps or lab in new) else \
            "top: the added piece has no top" if lab in notop else "no such top"
        if bad is None and lab in srow and srow[lab].get("focal") and not tab_open:
            bad = ("top: focal table of a tabletop-class value", gov["tabletop"])
        if bad is None and tops_why:
            bad = tops_why
        if bad:
            for x in objs:
                drop("on_tops", str(x.get("type")), count_of(x.get("count")), bad, top=lab)
            continue
        ttype = srow[lab]["type"] if lab in srow else new[lab]
        room_left = caps.get(lab, 2 * len(DRESS_FX))
        keep = []
        for x in objs:
            t, n = str(x.get("type")), count_of(x.get("count"))
            t = DRESS_ALIAS.get(t, t)
            kind = "device" if t in DRESS_DEVICE else "ornament" if t in DRESS_ORNAMENT else "everyday"
            why = "type not in the allowed small types" if t not in lists["small_types"] else \
                "mode fill: type not in the fill types" if (mode == "fill" and t not in fill_tops) else \
                "count below 1" if n < 1 else orn_why if kind == "ornament" else None
            if why is None and kind == "device":
                why = f"tv: top is no {', '.join(DRESS_TV_TOPS[:-1])} or {DRESS_TV_TOPS[-1]}" \
                    if (t == "tv" and ttype not in DRESS_TV_TOPS) else \
                    f"device: top is no {DRESS_COUNTER}" if (t in DRESS_COUNTER_ONLY and ttype != DRESS_COUNTER) else \
                    f"device: top above {DRESS_DEVICE_H} m" if (lab in srow and srow[lab]["z"] > DRESS_DEVICE_H) else None
            if why:
                drop("on_tops", t, n, why, top=lab)
                continue
            if n > room_left:
                drop("on_tops", t, n - room_left, f"cap: the top has room for {caps.get(lab, 2 * len(DRESS_FX))}", top=lab)
                n = room_left
            if n > 0:
                keep.append({"type": t, "text": text_of(x.get("text")), "count": n, "kind": kind,
                             "owner": own if kind == "ornament" else "room"})
                room_left -= n
        if keep:
            tops.append({"top": lab, "objects": keep})
    walls, left = [], max_wall
    for x in rows("wall_pieces"):
        t, n = str(x.get("type")), count_of(x.get("count"))
        why = "the walls of this room take no further piece" if not survey["walls"]["allowed"] else \
            "type not in the allowed wall types" if t not in lists["wall_types"] else \
            "mode fill: type not in the fill types" if (mode == "fill" and t not in DRESS_FILL_WALL) else \
            "count below 1" if n < 1 else wall_why
        if why:
            drop("wall_pieces", t, n, why)
            continue
        if n > left:
            drop("wall_pieces", t, n - left, f"cap: at most {max_wall} wall pieces")
            n = left
        if n > 0:
            walls.append({"type": t, "text": text_of(x.get("text")), "count": n})
            left -= n
    ans = {"format": FORMAT, "room": room, "plan_key": plan_key(specs), "source": "gemma", "mode": mode, "drawn": sorted(drawn),
           "furnish": {"source": "gemma", "pieces": pieces, "asked": lists["room_types"]},
           "fill": {"source": "gemma", "owner": own, "wall_owner": wown, "tops": tops, "walls": walls,
                    "states": states,
                    "ref": [{k: t[k] for k in ("label", "type", "w", "d")} for t in survey["tops"]]}}
    return ans, dropped


def survey_answers(room: str, specs: dict, mode: str | None = None) -> dict:
    return {"format": FORMAT, "room": room, "plan_key": plan_key(specs), "source": "gemma",
            **({"mode": mode} if mode else {}), "fill": {"source": "gemma", "survey": True}}


def furnish_gemma(R, named: set, add, room_req, lists: tuple, log: dict) -> None:
    f = R.dens1_ans["furnish"]
    n0 = [len(x) for x in lists]
    for t, n in f["pieces"]:
        if t in named and R.dens1_ans.get("mode") != "full":
            log[f"room:{t}"] = {"source": "skipped", "why": "dens1: a component names the type"}
            continue
        add(room_req(t, int(n)), "room", "fixed")
    if R.dens1_ans.get("mid"):
        mid_mark(R.dens1_ans["mid"], [pc for x, k in zip(lists, n0) for pc in x[k:]])
    R.dens1_furnish = {"answers": {t: [int(n), None] for t, n in f["pieces"]},
                       "keys": [pc["key"] for x, k in zip(lists, n0) for pc in x[k:]]}


def _tops(R, full: bool = False) -> list:
    from . import build as OB, place as PLc
    objs = {o["id"]: o for o in R.objs}
    seen, out, n = set(), [], {}
    for k in DRESS_KINDS:
        for t in PLc.supports(R, k):
            key = (t.get("id"), round(t["x"], 2), round(t["y"], 2))
            if t.get("z", 0) > OB.DENSE_TOP_H or key in seen:
                continue
            seen.add(key)
            typ = str(objs[t["id"]].get("type")) if t.get("id") in objs else k
            n[typ] = n.get(typ, 0) + 1
            out.append(dict(t, kind=k, type=typ, label=f"{typ}#{n[typ]}"))
    if full:
        for o in list(R.objs):
            typ = str(o.get("type"))
            if o.get("layer") is not None or o.get("on") or o.get("placement") in ("wall_mounted", "ceiling"):
                continue
            if typ in FULL_TOP_TYPES:
                t = dict(R.top_of(o), id=o["id"])
            elif typ == "vanity" and o.get("proc"):
                t = dict(R.top_of(o, z=FULL_VANITY_Z), id=o["id"], fx=list(FULL_VANITY_FX), wmax=FULL_VANITY_W)
            else:
                continue
            key = (t["id"], round(t["x"], 2), round(t["y"], 2))
            if t["z"] > OB.DENSE_TOP_H or key in seen:
                continue
            seen.add(key)
            n[typ] = n.get(typ, 0) + 1
            out.append(dict(t, kind="table", type=typ, label=f"{typ}#{n[typ]}"))
    return out


def _held(R, t) -> list:
    return [o for o in R.objs if t.get("id") and o.get("on") == t["id"]]


def _focal_tops(R, P, tops) -> set:
    from . import place as PLc
    tabs = {a for a, s in P.specs.items() if s.cls == "tabletop" and not s.neutral}
    if not tabs:
        return set()
    foc = PLc.space_of(P.room)["focal"]
    oa = getattr(R, "open_attr", {})
    return {t["label"] for t in tops if t["type"] == foc or any(oa.get(o["id"]) in tabs for o in _held(R, t))}


def _on_top(R, pc, t, full: bool = False) -> bool:
    from . import place as PLc
    a = pc["a"]
    if a["size_w_m"] > t["w"] or a["size_d_m"] > t["d"]:
        return False
    c, s = math.cos(t["yaw"]), math.sin(t["yaw"])
    sup = next((b for b in R.objs if b["id"] == t["id"]), None) if t.get("id") else None
    safe = not (sup is not None and sup.get("proc") and "parts" not in sup["proc"])
    fxs = (t.get("fx") or FULL_FX) if full else DRESS_FX
    fys = (FULL_FY if t["d"] >= FULL_ROW_D else (0.0,)) if full else (DRESS_FY if t["d"] >= DRESS_ROW_D else (0.0,))
    for fy in fys:
        dy = fy * max(0.0, t["d"] - a["size_d_m"])
        for fx in fxs:
            dx = fx * max(0.0, t["w"] - a["size_w_m"])
            x, y = t["x"] + c * dx - s * dy, t["y"] + s * dx + c * dy
            o = PLc._obj(R, pc, pc["key"], x, y, t["yaw"], t["z"], on=t["id"] if (safe and t.get("id")) else None)
            if o is not None and not safe:
                o["on"] = t["id"]
            if o is not None and PLc._try_put(R, o):
                return True
    return False


def fill_gemma(R, P, hang) -> dict:
    from .. import core
    from . import build as OB, place as PLc
    f = R.dens1_ans["fill"]


    full = R.dens1_ans.get("mode") == "full"
    tops = _tops(R, full)
    fw = finish_walls(R, P)
    why = "a decided hanging value places the wall pieces" if hang is not None else \
        "the wall of a decided wall finish could not be determined" if fw is None else None
    allowed = [] if why else [w for w in (2, 3) if w not in fw]
    if not why and not allowed:
        why = "walls 2 and 3 carry a decided wall finish"
    focal = _focal_tops(R, P, tops)
    if f.get("survey") is True:
        rows = []
        for t in tops:
            holds: dict = {}
            for o in _held(R, t):
                holds[str(o.get("type"))] = holds.get(str(o.get("type")), 0) + 1
            rows.append({"label": t["label"], "type": t["type"], "kind": t["kind"], "w": round(t["w"], 2),
                         "d": round(t["d"], 2), "z": round(t["z"], 2), "holds": holds,
                         "cap": max(0, top_cap(t, full) - sum(holds.values())), "focal": t["label"] in focal})
        return {"source": "gemma", "survey": {"tops": rows, "walls": {"allowed": allowed,
                                                                      **({"why": why} if why else {})}}}
    if full and focal:
        tabs = [a for a, s in P.specs.items() if s.cls == "tabletop" and not s.neutral]
        if tabs and ((f.get("states") or {}).get(tabs[0]) or {}).get("state") == "open":
            focal = set()
    room = P.room.replace("_", " ")
    rt = OB._retrieve()
    used = {o["asset"] for o in R.objs}
    tr: dict = {"source": "gemma", "owner": f["owner"], "tops": [], "walls": None}

    def fetch(q, types, k):
        if rt is None:
            tr["error"] = "retrieval unavailable"
            return []
        try:
            hits = rt.objects(q, types=list(types), k=k, exclude=frozenset(used))
        except Exception as e:
            tr["error"] = repr(e)[:200]
            return []
        return [OB.asset(h["uid"]) for h in hits if OB.asset(h["uid"])]

    by = {t["label"]: t for t in tops}
    ref = {s["label"]: s for s in f.get("ref") or []}
    nkey: dict = {}
    for ent in f["tops"]:
        lab, t = ent["top"], by.get(ent["top"])
        row = {"top": lab, "placed": [], "not_placed": []}
        tr["tops"].append(row)
        s = ref.get(lab)
        bad = "no such top in the built scene" if t is None else \
            "the top differs from the surveyed top" if s is not None and (
                s["type"] != t["type"] or abs(s["w"] - t["w"]) > 0.011 or abs(s["d"] - t["d"]) > 0.011) else \
            "top: focal table of a tabletop-class value" if lab in focal else None
        if bad:
            row["not_placed"] = [[o["type"], o["count"], bad] for o in ent["objects"]]
            continue
        left = top_cap(t, full) - len(_held(R, t))
        for ob in ent["objects"]:
            dev = ob.get("kind") == "device"
            if dev and (t["z"] > DRESS_DEVICE_H or (ob["type"] == "tv" and t["type"] not in DRESS_TV_TOPS)):
                row["not_placed"].append([ob["type"], int(ob["count"]), f"device: top above {DRESS_DEVICE_H} m"
                                          if t["z"] > DRESS_DEVICE_H else "tv: top is no tv_stand, sideboard or console_table"])
                continue
            n = min(int(ob["count"]), max(0, left))
            if n < int(ob["count"]):
                row["not_placed"].append([ob["type"], int(ob["count"]) - n, "cap of the top"])
            if n <= 0:
                continue
            T = ob["type"].replace("_", " ")
            q = f"{T}, {ob['text']}" if ob.get("text") else f"{T}, a {T} in a {room}"
            got = 0
            own = ob.get("owner", f["owner"])
            for a in fetch(q, [ob["type"]], n + 6):
                if got >= n:
                    break
                if a.get("placement") == "floor" or a["size_w_m"] > t["w"] or a["size_d_m"] > t["d"] \
                        or (a["size_h_m"] > 0.6 and not dev):
                    continue
                if a["size_w_m"] > t.get("wmax", 99.0):
                    continue
                nkey[a["type"]] = nkey.get(a["type"], 0) + 1
                pc = {"key": f"dens1_top.{a['type']}{nkey[a['type']]}", "type": a["type"], "a": a, "attr": own,
                      "role": None, "surface": "table"}
                if _on_top(R, pc, t, full):
                    used.add(a["uid"])
                    got += 1
                    row["placed"].append(pc["key"])
                    row.setdefault("owners", {})[pc["key"]] = own
            left -= got
            if got < n:
                row["not_placed"].append([ob["type"], n - got, "no asset fits the top or no free spot"])

    wt: dict = {"attr": f["wall_owner"], "allowed": allowed, "placed": [], "not_placed": [],
                **({"no_pictures_because": why} if why else {})}
    if f["walls"] and not allowed:
        wt["not_placed"] = [[e["type"], e["count"], why] for e in f["walls"]]
    elif f["walls"]:
        low = S.TYPE_GROUPS["seats"] + S.TYPE_GROUPS["tables"] + S.TYPE_GROUPS["storage"] + S.TYPE_GROUPS["beds"]
        anchors = []
        for o in R.objs:
            if o.get("layer") is not None or o.get("placement") in ("wall_mounted", "ceiling") or o.get("on") \
                    or ((str(o.get("asset", "")).startswith("ps2:") or o.get("proc")) and not full) \
                    or o.get("type") in PLc.WALL_FIX:
                continue
            if o.get("type") not in low or o["size"][2] > 1.3:
                continue
            for wall in allowed:
                (px, py), (ux, uy), (nx, ny), _L = core.wall_frame(R.sh, wall)
                dist = (o["x"] - px) * nx + (o["y"] - py) * ny
                if dist < max(o["size"][0], o["size"][1]) / 2 + 0.3:
                    anchors.append((wall, (o["x"] - px) * ux + (o["y"] - py) * uy, o["z"] + o["size"][2], o["size"][0]))
                    break
        anchors.sort(key=lambda t: (t[0], -t[3]))
        for ent in f["walls"]:
            T, n, got = ent["type"].replace("_", " "), int(ent["count"]), 0
            q = f"{T}, {ent['text']}" if ent.get("text") else f"{T}, a {T} in a {room}"
            for a in fetch(q, [ent["type"]], n + 3):
                if got >= n:
                    break
                pc = {"key": f"dens1_wall.{a['type']}{len(wt['placed']) + 1}", "type": a["type"], "a": a,
                      "attr": f["wall_owner"], "role": None, "surface": "wall"}
                ok = False
                while anchors and not ok:
                    wall, s0, ztop, _w = anchors.pop(0)
                    z = max(ztop + 0.2, 1.45 - a["size_h_m"] / 2)
                    if z + a["size_h_m"] > R.H - 0.15:
                        continue
                    x, y, yaw = R.wall_xy(wall, s0, a["size_d_m"], 0.01)
                    o = PLc._obj(R, pc, pc["key"], x, y, yaw, z)
                    if o is not None:
                        o["placement"] = "wall_mounted"
                        ok = PLc._try_put(R, o)
                if not ok:
                    ok = _free_wall_spot(R, pc, allowed, low=full)
                if ok:
                    used.add(a["uid"])
                    wt["placed"].append(pc["key"])
                    got += 1
            if got < n:
                wt["not_placed"].append([ent["type"], n - got, "no free wall spot"])
    tr["walls"] = wt
    return tr


import math as _math

MID_MAX_GROUPS = 3
MID_PIECES = (2, 5)
MID_STEP = 0.1
MID_CLEAR = 0.6
MID_WALL = 0.5
MID_SEAT_GAP = 0.45
MID_ROW_GAP = 0.25
MID_PROBE = 3
MID_CENTRE = tuple(S.TYPE_GROUPS["tables"]) + ("pedestal", "kitchen_island")
MID_NONE = ("", "none", "null")


MID_EAT_TOPS = ("dining_table", "kitchen_island")
MID_NOT_EAT = ("desk", "reception_desk")
MID_M6 = ("Objects on tops. Each top gets objects that belong to its use. A table, island or bar where people eat gets "
          "place settings: tableware in pairs by the number of seats (up to 6 pieces) and at most one centrepiece (a "
          "vase, flowers or a candle); no device, appliance, book stack or further ornament on it. A desk gets work "
          "objects. A coffee table gets a few books and one ornament. Shelves, sideboards and cabinets take books and "
          "ornaments. The target of 8 different types counts over the whole room, not per top.")


def _cls(s):
    return s.get("cls") if isinstance(s, dict) else getattr(s, "cls", None)


def mid_arr(specs: dict) -> list:
    return [[a, _text(s)] for a, s in specs.items() if _cls(s) == "arrangement"]


def dress_schema_mid() -> dict:
    s = dress_schema()
    grp = {"type": "object", "properties": {"purpose": {"type": "string"},
                                            "pieces": {"type": "array", "items": s["properties"]["room_pieces"]["items"]},
                                            "owner_attribute": {"type": "string"}},
           "required": ["purpose", "pieces", "owner_attribute"], "additionalProperties": False}
    props = {}
    for k, v in s["properties"].items():
        if k == "room_pieces":
            props["middle_groups"] = {"type": "array", "items": grp}
        props[k] = v
    s["properties"] = props
    s["required"] = ["value_states", "strategy", "middle_groups", "room_pieces", "on_tops", "wall_pieces"]
    return s


def dress_prompt_mid(room: str, specs: dict, present: dict, survey: dict, lists: dict, placed: dict | None = None) -> str:
    base = dress_prompt_full(room, specs, present, survey, lists)
    a, b = "Answer with one JSON object with these keys:", '\n"room_pieces": '
    if base.count(a) != 1 or base.count(b) != 1:
        raise RuntimeError("dress_prompt_mid: the text of dress_prompt_full changed")
    L = [MID_M6, "",
         "The middle of the room. Rooms look unfinished when all furniture lines the walls. Use the free middle of the "
         "room: propose groups that stand away from the walls, for example a conversation group (two armchairs and a "
         "coffee table), a reading corner, a display island (pedestals with sculptures in a gallery), a play area in a "
         "children's room, a bench or ottoman at the foot of a bed, a kitchen island with stools when the plan has "
         "none. A group has 2 to 5 pieces. Propose up to 3 groups; a room smaller than 12 m2 takes one group or none."]
    arr = mid_arr(specs)
    if arr:
        L.append('Decided values on the arrangement of the furniture (attribute: "name: look"):')
        L += [f'- {k}: "{t}"' for k, t in arr]
    fi, ch = (placed or {}).get("first") or {}, (placed or {}).get("chosen") or {}
    if fi and ch:
        L.append(f"Placement of the plan's own seats and tables: asked anchor {fi.get('anchor')}, grouping "
                 f"{fi.get('grouping')}; built anchor {ch.get('anchor')}, grouping {ch.get('grouping')} (grouping "
                 "\"edge\" = the pieces stand along the walls).")
    L += ["Rules for the groups:",
          "a. When a decided arrangement value names furniture that the list of pieces of the room does not hold, list "
          "the missing pieces as the first group and give that value's attribute as \"owner_attribute\". The first "
          "group adds only the pieces that the value names and the room lacks; rule 3 does not forbid them.",
          "b. When a decided value asks for an open, empty or clear middle, or for all furniture along the walls, "
          "propose no group.",
          "c. A group holds floor pieces only, of the allowed types of \"room_pieces\". A piece of a group is not listed "
          "again in \"room_pieces\"; the pieces of the groups count towards target A. Objects on a group's table or "
          "pedestal go to \"on_tops\" as for any other added piece.",
          "d. A group with a table, a pedestal or an island stands around that piece and its seats face it.", ""]
    key = ('"middle_groups": up to 3 groups for the middle of the room (an empty list when there is none), each '
           '{"purpose", "pieces", "owner_attribute"}; "purpose" has at most 5 words; "pieces" is a list of {"type", '
           '"count"} whose counts sum to 2 to 5; "owner_attribute" is the attribute of the arrangement value that names '
           'the pieces, or "none".')
    return base.replace(a, "\n".join(L) + "\n" + a).replace(b, "\n" + key + b)


def mid_merge(reply: dict, lists: dict, specs: dict, survey: dict | None = None) -> tuple:
    arr = {a for a, _t in mid_arr(specs)}
    groups, dropped = [], []
    drop = lambda t, n, why: dropped.append({"part": "middle_groups", "type": t, "count": n, "why": why})
    for gi, g in enumerate(reply.get("middle_groups") or []):
        raw = [(str(x.get("type")), int(x.get("count") or 0) if str(x.get("count") or 0).lstrip("-").isdigit() else 0)
               for x in (g.get("pieces") or []) if isinstance(x, dict)]
        if gi >= MID_MAX_GROUPS:
            for t, n in raw:
                drop(t, n, f"cap: at most {MID_MAX_GROUPS} groups")
            continue
        pcs, left = [], MID_PIECES[1]
        for t, n in raw:
            why = "type not in the allowed room types" if t not in lists["room_types"] else "count below 1" if n < 1 \
                else f"cap: at most {MID_PIECES[1]} pieces in a group" if left < 1 else None
            if why:
                drop(t, n, why)
                continue
            if n > left:
                drop(t, n - left, f"cap: at most {MID_PIECES[1]} pieces in a group")
            pcs.append([t, min(n, left)])
            left -= min(n, left)
        if sum(n for _t, n in pcs) < MID_PIECES[0]:
            for t, n in pcs:
                drop(t, n, f"group with fewer than {MID_PIECES[0]} pieces")
            continue
        own = g.get("owner_attribute")
        groups.append({"purpose": str(g.get("purpose"))[:60], "owner": own if own in arr else None, "pieces": pcs})
    cnt = {}
    for g in groups:
        for t, n in g["pieces"]:
            cnt[t] = cnt.get(t, 0) + n
    room = []
    for x in reply.get("room_pieces") or []:
        t, n = (str(x.get("type")), x.get("count")) if isinstance(x, dict) else (None, None)
        if t in cnt and isinstance(n, int) and n >= 1:
            cnt[t] += n
        else:
            room.append(x)
    r2 = dict(reply)
    r2.pop("middle_groups", None)
    r2["room_pieces"] = [{"type": t, "count": n} for t, n in cnt.items()] + room


    rows = {t.get("label"): t for t in (survey or {}).get("tops", [])}
    tops2 = []
    for e in reply.get("on_tops") or []:
        lab = str(e.get("top")) if isinstance(e, dict) else ""
        ty = str((rows.get(lab) or {}).get("type") or lab.split("#")[0])
        focal = bool((rows.get(lab) or {}).get("focal")) and ty in S.TYPE_GROUPS["tables"] and ty not in MID_NOT_EAT
        if isinstance(e, dict) and (ty in MID_EAT_TOPS or "island" in ty or focal):
            keep = []
            for x in e.get("objects") or []:
                if isinstance(x, dict) and str(x.get("type")) in DRESS_DEVICE:
                    dropped.append({"part": "on_tops", "top": lab, "type": str(x.get("type")), "count": x.get("count"),
                                    "why": "M6: no device on a top where people eat or sit around"})
                else:
                    keep.append(x)
            e = dict(e, objects=keep)
        tops2.append(e)
    r2["on_tops"] = tops2
    return r2, groups, dropped


def mid_assign(ans: dict, groups: list) -> dict:
    left = {t: int(n) for t, n in ans["furnish"]["pieces"]}
    out = []
    for g in groups:
        pcs = [[t, min(n, left.get(t, 0))] for t, n in g["pieces"] if left.get(t, 0) > 0]
        if sum(n for _t, n in pcs) < MID_PIECES[0]:
            continue
        for t, n in pcs:
            left[t] -= n
        out.append(dict(g, pieces=pcs))
    ans["mid"] = {"groups": out}
    return ans


def mid_mark(mid: dict, new: list) -> None:
    free = []
    for pc in new:
        pc["dens1_new"] = True
        free.append(pc)
    for gi, g in enumerate(mid.get("groups") or []):
        for t, n in g["pieces"]:
            for _ in range(int(n)):
                i = next((i for i, p in enumerate(free) if p.get("type") == t), None)
                if i is None:
                    break
                pc = free.pop(i)
                pc["dens1_mid"] = gi
                if g.get("owner"):
                    pc["attr"] = g["owner"]


def _mid_box(o) -> tuple:
    c, s = abs(_math.cos(o.get("yaw", 0.0))), abs(_math.sin(o.get("yaw", 0.0)))
    hx, hy = (c * o["size"][0] + s * o["size"][1]) / 2, (s * o["size"][0] + c * o["size"][1]) / 2
    return o["x"] - hx, o["y"] - hy, o["x"] + hx, o["y"] + hy


def _mid_rect(R, cam):
    from .. import param_layout as PL
    nx, ny = int(R.W / MID_STEP + 1e-6), int(R.D / MID_STEP + 1e-6)
    bx = [(_mid_box(o), MID_CLEAR) for o in R.objs if not o.get("on") and o.get("layer") not in ("skin", "floor", "ceiling")
          and o.get("z", 0.0) < 0.05 and "size" in o]
    bx += [(_mid_box(k), 0.0) for k in getattr(R, "ko", ()) if "size" in k and "x" in k]
    seen = {}

    def eye_ok(i, j):
        k = (i // MID_PROBE, j // MID_PROBE)
        if k not in seen:
            pr = {"id": "mid_probe", "type": "armchair", "x": (k[0] + 0.5) * MID_PROBE * MID_STEP,
                  "y": (k[1] + 0.5) * MID_PROBE * MID_STEP, "z": 0.0, "yaw": 0.0, "size": [0.3, 0.3, 0.9]}
            seen[k] = not PL.hard_fails(R, cam, pr, "mid")
        return seen[k]
    best, h = None, [0] * nx
    for j in range(ny):
        y = (j + 0.5) * MID_STEP
        for i in range(nx):
            x = (i + 0.5) * MID_STEP
            ok = MID_WALL <= x <= R.W - MID_WALL and MID_WALL <= y <= R.D - MID_WALL and not any(
                b[0] - c < x < b[2] + c and b[1] - c < y < b[3] + c for b, c in bx) and eye_ok(i, j)
            h[i] = h[i] + 1 if ok else 0
        st = []
        for i in range(nx + 1):
            cur, s0 = (h[i] if i < nx else 0), i
            while st and st[-1][1] >= cur:
                s0, hh = st.pop()
                if hh and (best is None or hh * (i - s0) > best[0]):
                    best = (hh * (i - s0), s0, j - hh + 1, i, j + 1)
            st.append((s0, cur))
    return None if best is None else tuple(round(v * MID_STEP, 2) for v in best[1:])


def _mid_layout(grp, rect, face, yaw_of, alt=False):
    x0, y0, x1, y1 = rect
    rw, rd = x1 - x0, y1 - y0
    w, d = (lambda p: p["a"]["size_w_m"]), (lambda p: p["a"]["size_d_m"])
    tabs = [p for p in grp if p["type"] in MID_CENTRE]
    out = []
    if tabs:
        t = max(tabs, key=lambda p: w(p) * d(p))
        ax = rw >= rd
        hx, hy = (w(t) / 2, d(t) / 2) if ax else (d(t) / 2, w(t) / 2)
        out.append((t, 0.0, 0.0, 0.0 if ax else _math.pi / 2))
        sides = ((0, 1), (0, -1), (1, 0), (-1, 0)) if ax != alt else ((1, 0), (-1, 0), (0, 1), (0, -1))

        for i, p in enumerate(q for q in grp if q is not t):
            sx, sy = sides[i % 4]
            dist = (hx if sx else hy) + MID_SEAT_GAP + d(p) / 2 + (i // 4) * (d(p) + MID_ROW_GAP)
            out.append((p, sx * dist, sy * dist, yaw_of(-sx, -sy)))
    else:
        fx, fy = face
        u = -(sum(w(p) for p in grp) + MID_ROW_GAP * (len(grp) - 1)) / 2
        for p in grp:
            c = u + w(p) / 2
            u += w(p) + MID_ROW_GAP
            out.append((p, fy * c, -fx * c, yaw_of(fx, fy)))
    ex = ey = 0.0
    for p, lx, ly, yaw in out:
        c, s = abs(_math.cos(yaw)), abs(_math.sin(yaw))
        ex, ey = max(ex, abs(lx) + (c * w(p) + s * d(p)) / 2), max(ey, abs(ly) + (s * w(p) + c * d(p)) / 2)
    if 2 * ex > rw + 1e-6 or 2 * ey > rd + 1e-6:
        return None
    return [(p, (x0 + x1) / 2 + lx, (y0 + y1) / 2 + ly, yaw) for p, lx, ly, yaw in out]


def _mid_try(R, cam, grp, rect, PLc):
    from .. import core, param_layout as PL
    ft = PLc.space_of(R.P.room).get("focal")
    fo = next((o for o in R.objs if ft and o.get("type") == ft), None)
    cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
    if fo is not None and (abs(fo["x"] - cx) > 0.3 or abs(fo["y"] - cy) > 0.3):
        dx, dy = fo["x"] - cx, fo["y"] - cy
        face = (1.0 if dx > 0 else -1.0, 0.0) if abs(dx) > abs(dy) else (0.0, 1.0 if dy > 0 else -1.0)
    else:
        face = (0.0, 1.0) if R.W >= R.D else (1.0, 0.0)
    for k, f in enumerate((face, (face[1], face[0]))):
        lay = _mid_layout(grp, rect, f, PLc._yaw, alt=bool(k))
        if lay is None:
            continue
        objs, ok = [], True
        for p, x, y, yaw in lay:
            o = PLc._obj(R, p, p["key"], x, y, yaw)
            if o is None:
                ok = False
                break
            objs.append(o)
            if R.conflict(o) or PL.hard_fails(R, cam, o, "mid") or any(core.overlap(o, q, 0.0) for q in objs[:-1]):
                ok = False
                break
        if ok:
            n0, nd = len(R.objs), len(R.dropped)
            if all(R.put(o) is not None for o in objs):
                return objs
            del R.objs[n0:], R.dropped[nd:]
        for o in objs:
            getattr(R, "open_attr", {}).pop(o["id"], None)
            getattr(R, "open_key", {}).pop(o["id"], None)
    return None


def mid_order(R, cam, others: list, run, fails: list) -> list:
    from . import place as PLc
    for p in others:
        if not p.get("dens1_new") and run(p) is None:
            fails.append(f"others:{p['key']}:no_run")
    log = []
    for gi in sorted({p["dens1_mid"] for p in others if p.get("dens1_mid") is not None}):
        grp = [p for p in others if p.get("dens1_mid") == gi]
        e = {"group": gi, "asked": [p["key"] for p in grp], "placed": [], "dropped": [], "rect": _mid_rect(R, cam)}
        log.append(e)
        while len(grp) >= MID_PIECES[0] and e["rect"] is not None:
            objs = _mid_try(R, cam, grp, e["rect"], PLc)
            if objs:
                e["placed"] = [[p["key"], o["type"], o["id"], o["x"], o["y"]] for p, o in zip(grp, objs)]
                e["centre"] = [round((e["rect"][0] + e["rect"][2]) / 2, 2), round((e["rect"][1] + e["rect"][3]) / 2, 2)]
                break
            e["dropped"].append(grp[-1]["key"])
            grp = grp[:-1]
        if not e["placed"]:
            e["dropped"] += [p["key"] for p in grp]
            e["why"] = "no free rectangle" if e["rect"] is None else "the group does not fit the free rectangle"
    R.dens1_mid = {"groups": log}
    return [p for p in others if p.get("dens1_new") and p.get("dens1_mid") is None]


_trace_dens3 = trace


def trace(R) -> dict:
    d = _trace_dens3(R)
    if getattr(R, "dens1_mid", None) is not None:
        d["mid"] = R.dens1_mid
    return d


V3_EAT_MAX = 6
V3_EAT_PER_SEAT = 2
V3_EAT_MIN = 2
V3_CENTRE = ("vase", "flowers", "candle")
V3_SEAT_NEAR = 1.0


V3_SIT_MORE = ("kitchen_island",)
V3_OFFICE_AT = ("desk", "reception_desk")
V3_SEAT_TYPES = ("office_chair", "chair", "stool")
V3_TV_STAND = "tv_stand"
V3_WALL_BLOCK = ("mirror",)


def _v3_eat(ty: str) -> bool:
    return ty in MID_EAT_TOPS or "island" in ty


def dress_lists_v3(lists: dict) -> dict:
    out = dict(lists)
    out["wall_types"] = [t for t in lists["wall_types"] if t not in V3_WALL_BLOCK]
    return out


def dress_prompt_v3(room: str, specs: dict, present: dict, survey: dict, lists: dict) -> str:
    base = dress_prompt_full(room, specs, present, survey, lists)
    a = "Answer with one JSON object with these keys:"
    if base.count(a) != 1:
        raise RuntimeError("dress_prompt_v3: the text of dress_prompt_full changed")
    return base.replace(a, MID_M6 + "\n\n" + a)


def v3_seats(scene: dict, survey: dict) -> dict:
    import math
    floor = [o for o in scene["objects"] if o.get("layer") is None and not o.get("on") and o.get("size")]
    seats = [o for o in floor if o.get("type") in S.TYPE_GROUPS["seats"]]
    labs: dict = {}
    for t in survey.get("tops", []):
        if _v3_eat(str(t.get("type"))):
            labs.setdefault(str(t["type"]), []).append(t["label"])
    out: dict = {}
    for ty, ls in labs.items():
        objs = [o for o in floor if o.get("type") == ty]
        for i, lab in enumerate(ls):
            if len(objs) != len(ls):
                out[lab] = None
                continue
            o = objs[i]
            c, s = math.cos(-float(o.get("yaw") or 0.0)), math.sin(-float(o.get("yaw") or 0.0))
            n = 0
            for q in seats:
                dx, dy = float(q["x"]) - float(o["x"]), float(q["y"]) - float(o["y"])
                ex = max(0.0, abs(c * dx - s * dy) - float(o["size"][0]) / 2)
                ey = max(0.0, abs(s * dx + c * dy) - float(o["size"][1]) / 2)
                n += int(math.hypot(ex, ey) <= V3_SEAT_NEAR)
            out[lab] = n
    return out


def v3_tops(reply: dict, survey: dict, seats: dict) -> tuple:
    rows = {t["label"]: t for t in survey.get("tops", [])}
    dropped: list = []
    log: dict = {"seats": dict(seats), "eat_tops": {}, "drops": {}}

    def drop(t, n, why, top):
        dropped.append({"part": "on_tops", "top": top, "type": t, "count": int(n), "why": why})
        log["drops"][why.split(":")[0]] = log["drops"].get(why.split(":")[0], 0) + int(n)

    tops2 = []
    for e in reply.get("on_tops") or []:
        lab = str(e.get("top")) if isinstance(e, dict) else ""
        row = rows.get(lab) or {}
        ty = str(row.get("type") or lab.split("#")[0])
        eat = _v3_eat(ty)
        focal = bool(row.get("focal")) and ty in S.TYPE_GROUPS["tables"] and ty not in MID_NOT_EAT
        if not isinstance(e, dict) or not (eat or focal):
            tops2.append(e)
            continue
        held = row.get("holds") or {}
        ns = seats.get(lab) or 0
        cap = min(V3_EAT_MAX, max(V3_EAT_MIN, V3_EAT_PER_SEAT * ns))
        tw_left = max(0, cap - int(held.get("tableware", 0)))
        c_left = max(0, 1 - sum(int(held.get(t, 0)) for t in V3_CENTRE))
        keep = []
        for x in e.get("objects") or []:
            n = x.get("count") if isinstance(x, dict) else None
            if not isinstance(n, int) or isinstance(n, bool) or n < 1:
                keep.append(x)
                continue
            t = DRESS_ALIAS.get(str(x.get("type")), str(x.get("type")))
            k, why = n, ""
            if t in DRESS_DEVICE:
                k, why = 0, "M6: no device on a top where people eat or sit around"
            elif eat and t == "tableware":
                k, why = min(n, tw_left), f"V1: at most {cap} tableware pieces on a top where people eat ({ns} seats at it)"
                tw_left -= k
            elif eat and t in V3_CENTRE:
                k, why = min(n, c_left), "V1: at most one centrepiece (vase, flowers or candle) on a top where people eat"
                c_left -= k
            elif eat and t == "books":
                k, why = 0, "V1: no book stack on a top where people eat"
            elif eat and t in DRESS_ORNAMENT:
                k, why = 0, "V1: no further ornament on a top where people eat"
            if k < n:
                drop(t, n - k, why, lab)
            if k > 0:
                keep.append(dict(x, count=k))
        if eat:
            log["eat_tops"][lab] = {"seats": seats.get(lab), "cap_tableware": cap, "held": dict(held),
                                    "asked_after_v1": [[str(x.get("type")), x.get("count")] for x in keep if isinstance(x, dict)]}
        tops2.append(dict(e, objects=keep))
    return dict(reply, on_tops=tops2), dropped, log


def v3_check(ans: dict, dropped: list, survey: dict, present: dict, log: dict) -> tuple:
    import copy
    from . import place as PLc
    ans, dropped, log = copy.deepcopy(ans), list(dropped), copy.deepcopy(log)

    def drop(part, t, n, why, top=None):
        dropped.append({"part": part, **({"top": top} if top is not None else {}), "type": t, "count": int(n), "why": why})
        k = why.split(":")[0]
        log["drops"][k] = log["drops"].get(k, 0) + int(n)

    tops2 = list(ans["fill"]["tops"])

    have = set(present.get("floor") or {})
    added = {t for t, _n in ans["furnish"]["pieces"]}
    sit = tuple(PLc.SIT_AT) + V3_SIT_MORE
    pieces = []
    for t, n in ans["furnish"]["pieces"]:
        need = V3_OFFICE_AT if t == "office_chair" else sit
        if t in V3_SEAT_TYPES and not (set(need) & (have | added)):
            drop("room_pieces", t, n, f"V3a: no {' or '.join(need)} in the room for this seat")
        else:
            pieces.append([t, n])

    n_st = next((int(n) for t, n in pieces if t == V3_TV_STAND), 0)
    has_tv = any("tv" in (present.get(k) or {}) for k in ("floor", "tops", "walls"))
    if n_st and has_tv:
        log["tv_stand"] = "kept: the control scene holds a tv"
    elif n_st:
        base = sum(1 for t in survey.get("tops", []) if t.get("type") == V3_TV_STAND)
        left = n_st
        for k in range(n_st, 0, -1):
            lab = f"{V3_TV_STAND}#{base + k}"
            ent = next((e for e in tops2 if e["top"] == lab), None)
            if ent is not None and any(x["type"] == "tv" for x in ent["objects"]):
                continue
            was = next((d for d in dropped if d.get("top") == lab and d.get("type") == "tv"), None)
            drop("room_pieces", V3_TV_STAND, 1, f"V3b: the tv of this tv_stand was dropped ({was['why']})" if was
                 else "V3b: added tv_stand without a tv")
            if ent is not None:
                for x in ent["objects"]:
                    drop("on_tops", x["type"], x["count"], "V3b: its tv_stand was dropped", lab)
                tops2.remove(ent)
            for e in tops2:
                p, _sep, j = e["top"].partition("#")
                if p == V3_TV_STAND and j.isdigit() and int(j) > base + k:
                    e["top"] = f"{p}#{int(j) - 1}"
            left -= 1
        pieces = [[t, (left if t == V3_TV_STAND else n)] for t, n in pieces if not (t == V3_TV_STAND and left < 1)]
    ans["furnish"]["pieces"] = pieces
    ans["fill"]["tops"] = tops2
    ans["v3"] = log
    return ans, dropped


V3B_TAU_C = 0.0003
V3B_Z_PEN = 0.001
V3B_CONTAIN_TOL = 0.01
V3B_FLAT = (0.03, 0.01)
V3B_TOP_GAP = 0.01
V3B_FRONT = 0.6

V3B_SPAN = 0.01
V3B_MORE_FX = tuple(round(v * 0.05, 2) for k in range(1, 11) for v in (-k, k))
V3B_MORE_FY = (0.0, -0.35, 0.35, -0.5, 0.5, -0.18, 0.18)

_V3B = {"keys": set(), "log": [], "n": 0}


def _v3b_fp(o) -> list:
    c, s = math.cos(o["yaw"]), math.sin(o["yaw"])
    hw, hd = o["size"][0] / 2, o["size"][1] / 2
    return [(o["x"] + c * dx - s * dy, o["y"] + s * dx + c * dy) for dx, dy in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd))]


def _v3b_area(poly) -> float:
    n = len(poly)
    if n < 3:
        return 0.0
    return abs(sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))) / 2


def _v3b_clip(subject, clipper) -> list:
    out = list(subject)
    cp = list(clipper)
    n = len(cp)
    if sum(cp[i][0] * cp[(i + 1) % n][1] - cp[(i + 1) % n][0] * cp[i][1] for i in range(n)) < 0:
        cp = cp[::-1]
    for i in range(n):
        a, b = cp[i], cp[(i + 1) % n]
        inp, out = out, []
        if not inp:
            break
        sd = [(b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) for p in inp]
        for j in range(len(inp)):
            p, q = inp[j], inp[(j + 1) % len(inp)]
            sp, sq = sd[j], sd[(j + 1) % len(inp)]
            if sp >= 0:
                out.append(p)
            if (sp >= 0) != (sq >= 0):
                t = sp / (sp - sq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def _v3b_zr(o) -> tuple:
    z0 = float(o.get("z", 0.0))
    return z0, z0 + float(o["size"][2])


def _v3b_in(a, b, tol=V3B_CONTAIN_TOL) -> bool:
    za, zb = _v3b_zr(a), _v3b_zr(b)
    if za[0] < zb[0] - tol or za[1] > zb[1] + tol:
        return False
    c, s = math.cos(b["yaw"]), math.sin(b["yaw"])
    hw, hd = b["size"][0] / 2 + tol, b["size"][1] / 2 + tol
    for x, y in _v3b_fp(a):
        dx, dy = x - b["x"], y - b["y"]
        if abs(c * dx + s * dy) > hw or abs(-s * dx + c * dy) > hd:
            return False
    return True


def _v3b_flat(o) -> bool:
    return float(o["size"][2]) <= V3B_FLAT[0] and float(o.get("z", 0.0)) <= V3B_FLAT[1]


def v3b_box(a, b) -> bool:
    za, zb = _v3b_zr(a), _v3b_zr(b)
    if min(za[1], zb[1]) - max(za[0], zb[0]) <= V3B_Z_PEN:
        return False
    if _v3b_area(_v3b_clip(_v3b_fp(a), _v3b_fp(b))) <= V3B_TAU_C:
        return False
    return not (_v3b_in(a, b) or _v3b_in(b, a))


def _v3b_class(o) -> str:
    if o.get("on"):
        return "top"
    if o.get("placement") in ("wall_mounted", "ceiling"):
        return "wall" if o["placement"] == "wall_mounted" else "ceiling"
    return "curtain" if o.get("type") == "curtain" else "floor"


def _v3b_front(f, w) -> bool:
    zf, zw = _v3b_zr(f), _v3b_zr(w)
    if min(zf[1], zw[1]) - max(zf[0], zw[0]) <= V3B_Z_PEN:
        return False
    c, s = math.cos(w["yaw"]), math.sin(w["yaw"])
    us = [(x - w["x"]) * c + (y - w["y"]) * s for x, y in _v3b_fp(f)]
    vs = [-(x - w["x"]) * s + (y - w["y"]) * c for x, y in _v3b_fp(f)]
    if min(max(us), w["size"][0] / 2) - max(min(us), -w["size"][0] / 2) <= V3B_SPAN:
        return False
    return min(vs) < V3B_FRONT and max(vs) > -V3B_FRONT


def v3b_added(R, o) -> bool:
    k = str(getattr(R, "open_key", {}).get(o["id"]) or "")
    return k in _V3B["keys"] or k.startswith(("dens1_top.", "dens1_wall."))


def v3b_reject(R, o):
    if not on("V3B") or not v3b_added(R, o):
        return None
    from .. import core
    co = _v3b_class(o)
    if o.get("layer") is not None or co == "ceiling" or _v3b_flat(o):
        return None
    why = None
    for b in R.objs:
        if b.get("layer") is not None or b.get("type") == "floor_skin" or _v3b_flat(b):
            continue
        if o.get("on") == b["id"] or b.get("on") == o["id"] or o["id"] in b.get("nest", ()) or \
                b["id"] in o.get("nest", ()):
            continue
        cb = _v3b_class(b)
        if co == "top" and b.get("on") == o["on"]:
            g = dict(o, size=[o["size"][0] + 2 * V3B_TOP_GAP, o["size"][1] + 2 * V3B_TOP_GAP, o["size"][2]])
            if core._sat(core.corners(g), core.corners(b)):
                why = "no free spot on the top"
        elif v3b_box(o, b):
            why = f"box test: {co} piece against a {cb} piece"
        elif co == "floor" and cb == "wall" and _v3b_front(o, b):
            why = "front rule: floor piece in front of a wall piece"
        elif co == "wall" and cb == "floor" and _v3b_front(b, o):
            why = "front rule: wall piece behind a standing piece"
        if why:
            break
    if why:
        _V3B["n"] += 1
        _V3B["log"].append((id(R), str(R.open_key.get(o["id"])), why))
    return why


_load_v3 = load


def load(P) -> dict:
    _V3B["keys"], _V3B["log"], _V3B["n"] = set(), [], 0
    return _load_v3(P)


_furnish_gemma_v3 = furnish_gemma


def furnish_gemma(R, named: set, add, room_req, lists: tuple, log: dict) -> None:
    n0 = [len(x) for x in lists]
    _furnish_gemma_v3(R, named, add, room_req, lists, log)
    if on("V3B"):
        _V3B["keys"] = {pc["key"] for x, k in zip(lists, n0) for pc in x[k:]}


_on_top_v3 = _on_top


def _on_top(R, pc, t, full: bool = False) -> bool:
    if not on("V3B"):
        return _on_top_v3(R, pc, t, full)
    n0 = _V3B["n"]
    if _on_top_v3(R, pc, t, full):
        return True
    if _V3B["n"] == n0 or t.get("fx"):
        return False
    from . import place as PLc
    a = pc["a"]
    c, s = math.cos(t["yaw"]), math.sin(t["yaw"])
    sup = next((b for b in R.objs if b["id"] == t["id"]), None) if t.get("id") else None
    safe = not (sup is not None and sup.get("proc") and "parts" not in sup["proc"])
    fxs0 = FULL_FX if full else DRESS_FX
    fys0 = (FULL_FY if t["d"] >= FULL_ROW_D else (0.0,)) if full else (DRESS_FY if t["d"] >= DRESS_ROW_D else (0.0,))
    done = {(fx, fy) for fy in fys0 for fx in fxs0}
    for fy in (V3B_MORE_FY if len(fys0) > 1 else (0.0,)):
        dy = fy * max(0.0, t["d"] - a["size_d_m"])
        for fx in (0.0,) + V3B_MORE_FX:
            if (fx, fy) in done:
                continue
            dx = fx * max(0.0, t["w"] - a["size_w_m"])
            x, y = t["x"] + c * dx - s * dy, t["y"] + s * dx + c * dy
            o = PLc._obj(R, pc, pc["key"], x, y, t["yaw"], t["z"], on=t["id"] if (safe and t.get("id")) else None)
            if o is not None and not safe:
                o["on"] = t["id"]
            if o is not None and PLc._try_put(R, o):
                return True
    return False


_trace_v3 = trace


def trace(R) -> dict:
    d = _trace_v3(R)
    if on("V3B") and _V3B["n"]:
        ids = {o["id"] for o in R.objs}
        placed = {k for i, k in getattr(R, "open_key", {}).items() if i in ids}
        first, by, lost = {}, {}, {}
        for r, k, w in _V3B["log"]:
            if r == id(R):
                first.setdefault(k, w)
                by[w] = by.get(w, 0) + 1
        for k, w in first.items():
            if k not in placed:
                lost[w] = lost.get(w, 0) + 1
        d["v3b"] = {"refused_spots_all_rooms": _V3B["n"], "refused_spots": by,
                    "moved_keys": sorted(k for k in first if k in placed),
                    "lost_keys": {k: first[k] for k in sorted(first) if k not in placed}, "lost_by_reason": lost}
    return d


V3C_TOL = 1e-6


def _v3c_sig(o) -> tuple:
    return (o["id"], o.get("asset"), o.get("type"), float(o["x"]), float(o["y"]), float(o.get("z", 0.0)),
            float(o.get("yaw", 0.0)), tuple(float(v) for v in o.get("size") or ()), o.get("on"))


def v3c_split(R, lists: tuple, n0: list) -> None:
    if not on("V3C"):
        return
    if (getattr(R, "dens1_ans", None) or {}).get("mid"):
        raise RuntimeError("PS2_DENS1_V3C: the groups of mode \"mid\" are not built by mode \"v3c\"")
    tail = [list(x[k:]) for x, k in zip(lists, n0)]
    for x, k in zip(lists, n0):
        del x[k:]
    R.dens1_v3c = {"floor": tail[1] + tail[0] + tail[2], "small": tail[3],
                   "focal_type_keys": [pc["key"] for pc in tail[1]], "lost": {}, "sigs": None}


def v3c_place(R, lp: dict, tables: list, focal, hang) -> None:
    from .. import view
    from . import place as PLc
    st = R.dens1_v3c
    st["sigs"] = [_v3c_sig(o) for o in R.objs]
    cam = view.EyeCam(R.sh)
    wall = PLc.anchor_wall(R, lp["anchor"])
    table = tables[0] if tables else None
    sit = table is not None and (table["type"] in PLc.SIT_AT or table["type"] in S.TYPE_GROUPS["beds"])
    if lp["grouping"] == "edge" and sit and wall is None:
        wall = 2
    walls = [w for w in (2, 1, 3, 0) if w != wall] + ([wall] if wall is not None else [])
    for pc in st["floor"]:
        if PLc.wall_run(R, pc, PLc.view_walls(walls, pc["a"]["size_h_m"]), cam) is None:
            st["lost"][pc["key"]] = "no free wall run"
    for k in PLc.place_small(R, st["small"], focal=focal, hang=hang):
        st["lost"][k] = "no free spot (ceiling, wall, support or floor spot)"


def v3c_guard(R) -> None:
    st = R.dens1_v3c
    for i, s in enumerate(st["sigs"] or ()):
        t = _v3c_sig(R.objs[i]) if i < len(R.objs) else None
        same = t is not None and s[:3] == t[:3] and s[8] == t[8] and len(s[7]) == len(t[7]) and all(
            abs(u - v) <= V3C_TOL for u, v in zip(s[3:7] + s[7], t[3:7] + t[7]))
        if not same:
            raise RuntimeError(f"PS2_DENS1_V3C: the placed object {s[0]} changed while the final pass added pieces")
    st["kept"] = len(st["sigs"] or ())


_trace_v3b = trace


def trace(R) -> dict:
    d = _trace_v3b(R)
    st = getattr(R, "dens1_v3c", None)
    if on("V3C") and st is not None:
        d["v3c"] = {"floor_keys": [pc["key"] for pc in st["floor"]], "small_keys": [pc["key"] for pc in st["small"]],
                    "not_placed": dict(st["lost"]), "focal_type_keys": st["focal_type_keys"],
                    "objects_before_the_added_pieces": st.get("kept")}
    return d


V3D_GOVERNS_MAX = 60
V3D_RULE = ("Value consistency. The design is complete for the things its values decide. Each decided value is the "
            "full statement about one kind of thing in the room; the attribute's name and the value's text say which "
            "kind (for example the seats, the tables, the storage furniture, the fixtures, the decoration, the wall "
            "art, or how the furniture is arranged). For each attribute, first write in \"governs\" the kind of thing "
            "its value decides. Then go through every candidate type (the allowed types of \"room_pieces\", "
            "\"on_tops\" and \"wall_pieces\" named below) and put into \"types\" every type that is of that kind, "
            "except the types that the value's own text names or describes: those express the value, stay off the "
            "list, and more of them are welcome. A value that asks for none, for empty tops, for a single piece or "
            "for very few puts every type of its kind on the list. An attribute about how the furniture is arranged "
            "or grouped lists the seat types and the table types: one more seat or table would join or break the "
            "arrangement. An attribute about a surface, a colour, a material, a fabric, a window covering or the "
            "light decides no candidate type: its list is empty. Propose no piece of a type on a list, on the floor, "
            "on a top or on a wall. A target may stay unmet when the lists leave no fitting type.")
V3D_KEY = ('"avoid": one key for each decided value above (the attribute names, in that order); each key holds '
           f'{{"governs", "types"}}: "governs" names, in at most {V3D_GOVERNS_MAX} characters, the kind of thing that '
           'the value decides; "types" is the list of the candidate types to avoid for that attribute, each written '
           "exactly as in the lists of allowed types; an empty list when there is none.")
_V3D = {"log": None}


def v3d_attrs(specs: dict) -> list:
    return [a for a, s in specs.items() if not s.neutral]


def v3d_cands(lists: dict, survey: dict) -> list:
    walls = lists["wall_types"] if survey["walls"]["allowed"] else []
    return list(dict.fromkeys(list(lists["room_types"]) + list(lists["small_types"]) + list(walls)))


def dress_prompt_v3d(room: str, specs: dict, present: dict, survey: dict, lists: dict) -> str:
    base = dress_prompt_v3(room, specs, present, survey, lists)
    a = "Answer with one JSON object with these keys:"
    if base.count(a) != 1:
        raise RuntimeError("dress_prompt_v3d: the text of dress_prompt_v3 changed")
    return base.replace(a, V3D_RULE + "\n\n" + a + "\n" + V3D_KEY)


def v3d_reply_schema(specs: dict, lists: dict, survey: dict) -> dict:
    base = dress_schema()
    cands, attrs = v3d_cands(lists, survey), v3d_attrs(specs)
    types = {"type": "array", "items": {"type": "string", "enum": cands}} if cands else {"type": "array", "maxItems": 0}
    entry = {"type": "object", "properties": {"governs": {"type": "string", "maxLength": V3D_GOVERNS_MAX}, "types": types},
             "required": ["governs", "types"], "additionalProperties": False}
    avoid = {"type": "object", "properties": {a: entry for a in attrs}, "required": attrs, "additionalProperties": False}
    return {"type": "object", "properties": {"avoid": avoid, **base["properties"]},
            "required": ["avoid"] + list(base["required"]), "additionalProperties": False}


def v3d_avoid(reply: dict, specs: dict, lists: dict, survey: dict) -> tuple:
    cands, attrs = set(v3d_cands(lists, survey)), v3d_attrs(specs)
    raw = reply.get("avoid") if isinstance(reply, dict) else None
    log: dict = {"avoid": {}, "invalid": [], "missing": not isinstance(raw, dict), "dropped": {}}
    raw = raw if isinstance(raw, dict) else {}
    by: dict = {}
    for a in attrs:
        keep: list = []
        e = raw.get(a)
        if not (isinstance(e, dict) and isinstance(e.get("types"), list)):
            log["invalid"].append([a, "<no entry of the form {governs, types}>"])
            e = {}
        for t in e.get("types") or []:
            t = DRESS_ALIAS.get(str(t), str(t))
            if t not in cands:
                log["invalid"].append([a, t])
            elif t not in keep:
                keep.append(t)
        log["avoid"][a] = {"governs": str(e.get("governs") or "")[:V3D_GOVERNS_MAX], "types": keep}
        for t in keep:
            by.setdefault(t, a)
    log["invalid"] += [[str(a), "<no decided attribute>"] for a in raw if a not in attrs]
    dropped: list = []
    if not isinstance(reply, dict):
        return reply, dropped, log

    def cnt(x) -> int:
        n = x.get("count")
        return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 0

    def drop(part, t, n, a, top=None, why=None):
        dropped.append({"part": part, **({"top": top} if top is not None else {}), "type": t, "count": n,
                        "why": why or f"V3d: avoid({a})", "by": a})
        log["dropped"][a] = log["dropped"].get(a, 0) + n

    typ = lambda x: DRESS_ALIAS.get(str(x.get("type")), str(x.get("type")))
    gone, room2 = set(), []
    for it in reply.get("room_pieces") or []:
        if isinstance(it, dict) and typ(it) in by:
            drop("room_pieces", typ(it), cnt(it), by[typ(it)])
            gone.add(typ(it))
        else:
            room2.append(it)
    held = {t["label"] for t in survey.get("tops", [])}
    tops2 = []
    for e in reply.get("on_tops") or []:
        if not isinstance(e, dict):
            tops2.append(e)
            continue
        lab = str(e.get("top"))
        objs = [x for x in (e.get("objects") or []) if isinstance(x, dict)]
        if lab not in held and lab.split("#")[0] in gone:
            a = by[lab.split("#")[0]]
            for x in objs:
                drop("on_tops", typ(x), cnt(x), a, top=lab, why=f"V3d: its room piece was dropped (avoid({a}))")
            continue
        for x in objs:
            if typ(x) in by:
                drop("on_tops", typ(x), cnt(x), by[typ(x)], top=lab)
        tops2.append(dict(e, objects=[x for x in (e.get("objects") or []) if not (isinstance(x, dict) and typ(x) in by)]))
    walls2 = []
    for x in reply.get("wall_pieces") or []:
        if isinstance(x, dict) and typ(x) in by:
            drop("wall_pieces", typ(x), cnt(x), by[typ(x)])
        else:
            walls2.append(x)
    return dict(reply, room_pieces=room2, on_tops=tops2, wall_pieces=walls2), dropped, log


_load_d7 = load


def load(P) -> dict:
    d = _load_d7(P)
    _V3D["log"] = None
    if on("V3D"):
        if not (on("V3C") and isinstance(d.get("v3d"), dict) and isinstance(d["v3d"].get("avoid"), dict)):
            raise RuntimeError("PS2_DENS1_V3D is on, but PS2_DENS1_V3C is off or the answers file has no 'v3d' block "
                               "with the avoid lists")
        _V3D["log"] = d["v3d"]
    return d


_trace_d7 = trace


def trace(R) -> dict:
    d = _trace_d7(R)
    if on("V3D") and _V3D["log"] is not None:
        d["v3d"] = {"avoid": _V3D["log"].get("avoid"), "dropped": _V3D["log"].get("dropped"),
                    "invalid": len(_V3D["log"].get("invalid") or []), "missing": bool(_V3D["log"].get("missing"))}
    return d
