from __future__ import annotations

import copy
import math
import os
from functools import lru_cache

from .. import build as B, core
from . import groups as G, place as PLc, procfurn as PF, spec as S
from . import dens1 as D1

TEXTILE_T = {"sofa", "armchair", "ottoman", "cushion", "bean_bag", "bench"}
TEXTILE_B3 = ((-0.5, 0.5), (0.0, 2.0), (0.3, 2.0))
SURF_B = ((-0.15, 0.15), (0.3, 1.6), (0.5, 1.5))
LIGHT_W = {"low": 100, "mid": 200, "high": 320}
WINDOW_W = {"low": 40, "mid": 200, "high": 400}
HDRI_S = {"low": 0.3, "mid": 0.45, "high": 0.6}
HDRI = "reading_room"
WCCT = 6000


LAMP_NIGHT = 2.0
HDRI_SKY = {"day": None, "dusk": 0.12, "night": 0.03}

WIN_W = {"dusk": 40, "night": 0}
WIN_CCT = {"dusk": 3500}
EV_ADD = {"day": 0.0, "dusk": 0.3, "night": 0.5}
LAMP_SCALE = {"low": 0.7, "mid": 1.0, "high": 1.6}
CEIL_DIM_W = 40

WB_R_OPEN = 0.4


def lighting_of(L, neutral: bool) -> tuple[dict, dict, float]:
    st = "day" if neutral else L.time
    named = {o.type for o in L.fixtures if o.count > 0}
    lamps = bool(L.lamps) or st != "day"

    ceil_w = LIGHT_W[L.power]
    if st != "day" and (named or L.hidden) and "ceiling_lamp" not in named:
        ceil_w = CEIL_DIM_W
    lighting = {"ceiling_cct_K": int(L.cct), "ceiling_W": ceil_w, "lamps_on": lamps,
                "window_W": WIN_W.get(st, WINDOW_W[L.daylight]), "window_cct_K": WIN_CCT.get(st, WCCT),
                "hdri": "ph:" + HDRI, "hdri_strength": HDRI_SKY[st] if HDRI_SKY[st] is not None else HDRI_S[L.daylight]}
    extra = {"state": st}
    if not neutral and st != "day":
        extra.update(lamp_cct_K=int(L.cct), lamp_scale=LAMP_SCALE[L.power] * LAMP_NIGHT, wb_r=WB_R_OPEN)
    return lighting, extra, EV_ADD[st]


DRW_GLOW_W = frozenset(("glow", "glowing", "glows", "lamp", "lamps", "lamplight", "candle", "candles", "candlelight",
                        "lantern", "lanterns", "evening", "dusk", "night", "dim", "dimmed", "cosy", "cozy", "amber",
                        "moody", "intimate", "warmth", "firelight", "sconce", "sconces", "shade", "shades", "indirect"))
DRW_DAY_W = frozenset(("daylight", "sunlight", "sunlit", "sunny", "sun", "natural", "window", "windows", "skylight",
                       "airy", "daytime", "morning"))
DRW_FIX_W = {"ceiling_lamp": frozenset(("pendant", "pendants", "chandelier", "chandeliers", "track", "spotlight",
                                        "spotlights", "spots", "downlight", "downlights", "ceiling", "hanging")),
             "wall_lamp": frozenset(("sconce", "sconces", "wall")),
             "floor_lamp": frozenset(("floor", "standing", "pole", "poles", "torchiere", "arc")),
             "table_lamp": frozenset(("table", "desk", "bedside"))}
DRW_FIX_N = 2
DRW_LAMP_X = 2.0


def _drw_on(name: str) -> bool:
    return os.environ.get(f"PS2_DRW_{name}") == "1"


def _drw_words(spec) -> set:
    import re
    return set(re.findall(r"[a-z]+", f"{spec.label} {spec.look}".lower()))


def drw_evening(L, spec) -> bool:
    w = _drw_words(spec)
    named = {o.type for o in L.fixtures if o.count > 0}
    if L.source != "electric" or L.daylight == "high" or (w & DRW_DAY_W):
        return False
    if named and named <= {"ceiling_lamp"}:
        return False
    if not named and (w & DRW_FIX_W["ceiling_lamp"]) and not L.hidden:
        return False
    return L.time != "day" or bool(w & DRW_GLOW_W) or bool(L.hidden)


def drw_light(L, spec, lighting: dict, extra: dict) -> tuple[dict, dict]:
    w = _drw_words(spec)
    named = {o.type for o in L.fixtures if o.count > 0}
    fixw = set().union(*DRW_FIX_W.values())
    lit = bool(L.lamps) or bool(named) or bool(L.hidden) or bool(w & (DRW_GLOW_W | fixw))
    lighting, extra = dict(lighting), dict(extra)
    ev = drw_evening(L, spec)
    if lit or ev:
        lighting["lamps_on"] = True
        extra["lamp_scale"] = LAMP_SCALE[L.power] * (DRW_LAMP_X if ev else 1.0)
        if ev:
            extra["lamp_cct_K"] = int(L.cct)
    if ev:
        lighting.update(window_W=0, window_cct_K=WIN_CCT["dusk"], hdri_strength=HDRI_SKY["dusk"],
                        ceiling_W=max(lighting["ceiling_W"], LIGHT_W["mid"]))
        extra["state"] = "dusk"
    extra["drw_light"] = "evening" if ev else ("lamps" if lit else "day")
    return lighting, extra


def drw_fixtures(spec, evening: bool) -> list:
    import re
    L = spec.light
    if any(o.count > 0 for o in L.fixtures) or L.hidden:
        return []
    w = _drw_words(spec)
    if not (L.lamps or evening or (w & DRW_GLOW_W)):
        return []
    from .. import open_values as OV
    types = [t for t in ("floor_lamp", "table_lamp", "wall_lamp", "ceiling_lamp") if w & DRW_FIX_W[t]] or \
        ["floor_lamp", "table_lamp"]
    text = re.sub(r"\s*#[0-9a-fA-F]{6}\b", "", f"{spec.label}: {spec.look}").strip()
    return [S.ObjectReq(type=t, count=DRW_FIX_N, query=f"{t.replace('_', ' ')}, {text}", surface=OV._surface(t, None),
                        size_cm=OV._size(t, None)) for t in types]


DRW_BULB_FRAC = {"floor_lamp": 0.82, "table_lamp": 0.72, "wall_lamp": 0.6, "ceiling_lamp": 0.3}

DRW_BULB_R, DRW_BULB_DZ, DRW_BULB_S = 0.05, 0.07, 20.0


def _drw_glow_rgb(hx: str | None) -> list | None:
    if not hx:
        return None
    c = B.rgb(hx)
    m, n = max(c), min(c)
    if m <= 0 or (m - n) / m < 0.15 and m < 0.9:
        return None
    return [round(v / m, 4) for v in c]


def _drw_glow_hex(spec) -> str | None:
    import re
    from . import colours as C
    t = f"{spec.label} {spec.look}"
    m = re.findall(r"#[0-9a-fA-F]{6}(?![0-9a-fA-F])", t)
    if m:
        return m[-1].lower()
    w = re.findall(r"[a-z]+", t.lower())
    best = None
    for i in range(len(w)):
        for n in (3, 2, 1):
            h = C.to_hex("".join(w[i:i + n])) if i + n <= len(w) else None
            if h:
                best = h
                break
    return best


def drw_bulbs(R) -> list:
    if not R.P.lighting.get("lamps_on"):
        return []
    K = int(R.P.light.get("lamp_cct_K") or 2700)
    lt = [s for s in R.P.specs.values() if s.light is not None and not s.neutral]
    hx = _drw_glow_hex(lt[0]) if lt else None
    out = []
    for o in list(R.objs):
        f = DRW_BULB_FRAC.get(o.get("type"))
        if f is None or str(o.get("asset", "")).startswith("ps2:") or not o.get("size"):
            continue
        p = core.Parts()
        c = _drw_glow_rgb(hx)
        if c:
            p.mat("e", rgb=c, emit=DRW_BULB_S, emit_rgb=c, rough=0.5)
        else:
            p.mat("e", **R.M.emit(K, DRW_BULB_S))
        p.sph([0, 0, DRW_BULB_R], DRW_BULB_R, "e")
        z = float(o["z"]) + f * float(o["size"][2]) - DRW_BULB_DZ - DRW_BULB_R
        kw = {k: o[k] for k in ("placement", "layer", "ps2_hide") if k in o}
        b = R.proc(p, "lamp_bulb", "lamp_bulb", o["x"], o["y"], o.get("yaw", 0.0), max(z, float(o["z"])), **kw)
        R.objs.append(b)
        out.append(b["id"])
    return out


DRW_CCT_REF = 5000.0
DRW_CCT_KEEP = 0.4


def drw_cct(lighting: dict) -> dict:
    K = float(lighting["ceiling_cct_K"])
    if K >= DRW_CCT_REF:
        return lighting
    m0 = 1e6 / DRW_CCT_REF
    return dict(lighting, ceiling_cct_K=int(round(1e6 / (m0 + DRW_CCT_KEEP * (1e6 / K - m0)), -1)))


ROOM_HOOKS: dict = {}
ROOM_PRE_HOOKS: dict = {}
NEUTRAL_METAL = "steel"
NEUTRAL_FABRIC = "acg:Fabric030"


@lru_cache(maxsize=1)
def assets() -> dict:
    return {a["uid"]: a for a in core.catalog()["assets"]}


def asset(uid: str, obj: dict | None = None) -> dict | None:
    return assets().get(uid)


def _retrieve():
    try:
        from . import retrieve
        return retrieve
    except ImportError:
        return None


class ProgramOpen:
    ver = "v3"

    def __init__(self, room, plan, seed):
        self.room, self.seed = room, seed
        attrs = list(S.OWNER[room])
        bad = [a for a in plan if a not in attrs]
        if bad:
            raise ValueError(f"{room}: unknown attributes in open plan: {bad}")
        self.specs = {}
        for a in attrs:
            d = plan.get(a) or S.neutral(room, a)
            S.validate(d, room)
            self.specs[a] = S.ComponentSpec.from_dict(d)
        self.v = {a: s.label for a, s in self.specs.items()}
        self.open, self.jev_assets, self.flags = {}, {}, {}
        if any(os.environ.get(f"PS2_DRW_{k}") == "1" for k in ("CNAME", "CDARK", "VOICE")):
            from . import drw_colour
            tr = drw_colour.apply(self.specs)
            if tr:
                self.open["drw_colour"] = tr
        by = lambda c: [s for s in self.specs.values() if s.cls == c]
        paint = by("paint")
        self.wall_hex = (paint[0].colours.get("wall") if paint else None) or S.NEUTRAL_HEX["paint"]
        self.walls = {"material": None, "accent": None, "pat": None, "panels": None}
        fl = by("floor")
        fs = (fl[0].surfaces.get("floor") if fl else None) or {"acg": S.NEUTRAL_FLOOR, "tint": None}
        self.floor = {"material": fs.get("acg") or S.NEUTRAL_FLOOR, "tint": fs.get("tint"), "proc": None}
        if fs.get("cover") == "pattern" and fs.get("pattern"):

            self.floor.update(proc=f"open_pattern:{fs['pattern']}",
                              pattern_hex=fl[0].colours.get("floor") if fl else None)
        fab = by("fabric")
        self.textile_hex = (fab[0].colours.get(fab[0].field) if fab else None) or S.NEUTRAL_HEX["fabric"]
        st = by("style")
        self.style = st[0].style if st and not st[0].neutral else None
        lsp = [s for s in by("light") if s.light]
        L = lsp[0].light if lsp else S.Light()
        self.lighting, extra, ev_add = lighting_of(L, neutral=not lsp or bool(lsp[0].neutral))
        if _drw_on("LIGHT") and lsp and not lsp[0].neutral:
            self.lighting, extra = drw_light(L, lsp[0], self.lighting, extra)
        if _drw_on("CCT"):
            self.lighting = drw_cct(self.lighting)
        self.light ={"cct": L.cct, "power": L.power, "daylight": L.daylight, **extra}
        from .. import spec3
        self.exposure_ev = float(spec3.EXPOSURE.get(room, 0.0)) + ev_add
        self.acc = [self.textile_hex] * 3


    def tint_for(self, a, role):
        if role != "textile":
            return None
        t = core.fit_tint(a.get("mean_srgb") or [0.5, 0.5, 0.5], core.hex2rgb(self.textile_hex), TEXTILE_B3)
        return None if t == [0.0, 1.0, 1.0] else t

    def surf_tint(self, mean_srgb, hexcol=None):
        if not hexcol:
            return None
        t = core.fit_tint(mean_srgb or [0.5, 0.5, 0.5], core.hex2rgb(hexcol), SURF_B)
        return None if t == [0.0, 1.0, 1.0] else t

    def floor_tint(self, mid):
        return self.surf_tint(core.catalog()["mat_by_id"].get(mid, {}).get("mean_srgb"), self.floor.get("tint"))

    def wood_mat(self, tone=None):
        return "acg:Wood049"

    def wash_tint(self):
        return None

    def uph_mat(self, kind=None):
        fab = [s for s in self.specs.values() if s.cls == "fabric" and not s.neutral]
        f = (fab[0].surfaces.get(fab[0].field) or {}) if fab else {}
        mid = f.get("acg")
        return mid if mid and mid in core.catalog()["mat_by_id"] else NEUTRAL_FABRIC

    def fabric_text(self) -> str | None:
        for s in self.specs.values():
            if s.cls == "fabric" and not s.neutral and s.label:
                return f"{s.label}: {s.look}".strip(": ") if s.look else s.label
        return None

    def furniture_text(self) -> str | None:
        for s in self.specs.values():
            if s.cls == "finish" and s.field == "furniture" and not s.neutral and s.label:
                return f"{s.label}: {s.look}".strip(": ") if s.look else s.label
        return None

    def prefs(self, t):
        return {}

    def style_bonus(self, t, uid):
        return 0.0


def _pieces(P, R) -> tuple[list, list, list, list, dict]:
    rt = _retrieve()
    sp = PLc.space_of(P.room)
    log = {}
    seats, tables, others, small = [], [], [], []
    used: set = set()
    nkey: dict = {}

    fin = P.furniture_text()
    fab = P.fabric_text()
    hooked = P.room in ROOM_HOOKS or P.room in ROOM_PRE_HOOKS


    hook_types = {o.get("type") for o in R.objs}
    one_piece = set(PLc.SIT_AT) | set(S.TYPE_GROUPS["beds"]) | ({sp["focal"]} if sp["focal"] else set())
    drawn_by: dict = {}

    def uids_for(o: S.ObjectReq, attr):
        q = S.compose_query(P.style, o.query, o.type)
        if fin and S.is_furniture(o.type):
            q = f"{q}; {fin}"
        if fab and o.type in TEXTILE_T:
            q = f"{q}; {fab}"
        if rt is not None and (q != o.query or not o.uids):
            try:
                hits = rt.objects(q, types=[o.type], size_cm=o.size_cm, k=max(5, o.count + 2), exclude=frozenset(used))
                got = [h["uid"] for h in hits if asset(h["uid"])]
                if got:
                    log[f"{attr}:{o.type}"] = {"query": q, "uids": got[:5], "source": "realize"}
                    return got
            except Exception as e:
                log[f"{attr}:{o.type}"] = {"query": q, "error": repr(e)[:200], "source": "spec"}
        return [u for u in o.uids if asset(u)]

    def add(o: S.ObjectReq, attr, cls):
        if o.count <= 0:
            return
        if o.type in hook_types:
            log[f"{attr}:{o.type}"] = {"source": "skipped", "why": "drawn by the shell or the room module"}
            return
        if attr in getattr(R, "open_proc_drawn", ()) and o.type in S.TYPE_GROUPS["storage"]:


            log[f"{attr}:{o.type}"] = {"source": "skipped", "why": "storage drawn by the room module"}
            return
        if o.type in one_piece and drawn_by.get(o.type, attr) != attr:
            log[f"{attr}:{o.type}"] = {"source": "skipped", "why": f"same piece as {drawn_by[o.type]}"}
            return
        uids = uids_for(o, attr)
        if not uids:
            R.dropped.append(f"{attr}:{o.type}:no_asset")
            return
        furn = S.is_furniture(o.type)
        if o.type in one_piece:
            drawn_by[o.type] = attr
        for i in range(o.count):
            u = uids[0] if furn else uids[i % len(uids)]
            used.add(u)
            a = asset(u)
            nkey[(attr, o.type)] = nkey.get((attr, o.type), 0) + 1
            pc = {"key": f"{attr}.{o.type}{nkey[(attr, o.type)]}", "type": a["type"], "a": a, "attr": attr,
                  "role": "textile" if a["type"] in TEXTILE_T else None, "surface": o.surface}
            if a.get("placement") == "floor" and furn and o.surface == "floor":
                if o.type in S.TYPE_GROUPS["seats"] and cls in ("seating", "neutral_seats"):
                    seats.append(pc)
                elif o.type == sp["focal"] and not tables:
                    tables.append(pc)
                elif cls == "seating" and o.type in S.TYPE_GROUPS["tables"] and not tables:


                    tables.append(pc)
                else:
                    others.append(pc)
            else:
                small.append(pc)

    arranged, alog = G.arranged_objects(P.specs)
    if alog:
        R.open_counts = alog
    seat_specs = [s for s in P.specs.values() if s.cls == "seating"]


    have_seats = any(o.count > 0 and o.type in S.TYPE_GROUPS["seats"] for s in seat_specs for o in s.objects)
    named = {o.type for s in P.specs.values() for o in s.objects if o.count > 0}
    from .. import open_values as OV

    def room_req(t, n):


        T = t.replace("_", " ")
        return S.ObjectReq(type=t, count=n, query=f"{T}, a {T} in a {P.room.replace('_', ' ')}",
                           surface=OV._surface(t, None))
    for t, n in sp["fixed"]:
        if t not in named:
            add(room_req(t, n), "room", "fixed")
    if not have_seats:
        for t, n in sp["neutral_seats"]:
            add(room_req(t, n), "room", "neutral_seats")
    for a, s in P.specs.items():
        if s.cls == "fixtures" and hooked and s.objects:


            log[f"{a}:room_module"] = {"types": [o.type for o in s.objects if o.count > 0], "source": "skipped"}
            continue
        for o in arranged.get(a, s.objects):
            add(o, a, s.cls)
        if s.light:
            for o in s.light.fixtures:
                add(o, a, "light")
            if _drw_on("LIGHT") and not s.neutral:
                for o in drw_fixtures(s, drw_evening(s.light, s)):
                    add(o, a, "light")
    if D1.on("FURNISH"):
        n0 = [len(x) for x in (seats, tables, others, small)]
        D1.furnish(R, named, add, room_req, (seats, tables, others, small), log)
        D1.v3c_split(R, (seats, tables, others, small), n0)
    if tables and tables[0]["type"] in S.TYPE_GROUPS["tables"]:


        for a, s in P.specs.items():
            if s.cls not in ("tables", "activity"):
                continue
            if any(pc["attr"] == a and pc["type"] in G.WORK_T for pc in others):
                continue
            move = [pc for pc in others if pc["attr"] == a and pc["type"] in S.TYPE_GROUPS["seats"]]
            seats += move
            others[:] = [pc for pc in others if pc not in move]
    if PLc.drw_count():
        _drw_group_tables(P, tables, log)
    return seats, tables, others, small, log


def _drw_group_tables(P, tables, log) -> None:
    if not tables or tables[0]["type"] in PLc.SIT_AT or tables[0]["type"] in S.TYPE_GROUPS["beds"]:
        return
    p, _rank = _place_spec(P)
    if p.grouping != "middle" or int(p.k) < 2:
        return
    t0 = tables[0]
    for j in range(1, int(p.k)):
        tables.append(dict(t0, key=f"{t0['key']}g{j}"))
    log["drw_group_tables"] = {"type": t0["type"], "added": int(p.k) - 1}


def _place_attr(P) -> str | None:
    for cls in ("arrangement", "seating"):
        for a, s in P.specs.items():
            if s.cls == cls and s.place is not None and not s.neutral and s.field != "hanging":
                return a
    return None


def _place_spec(P) -> tuple[S.Place, dict]:
    a = _place_attr(P)
    if a is not None:
        return P.specs[a].place, P.specs[a].place.rank
    return PLc.space_of(P.room)["place"], {}


def _hang_place(P) -> S.Place | None:
    for s in P.specs.values():
        if s.field == "hanging" and s.place is not None and not s.neutral:
            return s.place
    return None


def _surfaces(R):
    from ..rooms import skin_wall, tile_of
    P, M = R.P, R.M
    for s in P.specs.values():
        if s.cls != "wall_finish" or s.field != "feature_wall":
            continue
        f = s.surfaces.get("feature_wall") or {}
        hx = s.colours.get("feature_wall")
        if f.get("cover") == "image":
            from . import image_cover as IC
            tr = IC.draw_wall(R, 2, spec_text(s), "accent")
            if tr is not None:
                R.open_image_cover = dict(tr, attr=s.attr)
                continue
            mat = {"rgb": B.rgb(hx or P.wall_hex), "rough": 0.9}
        elif f.get("cover") == "panels" and f.get("acg"):
            mat = M.acg(f["acg"], PANEL_TILE)
            if hx:
                mat["mul"] = B.rgb(hx)
            _panels(R, 2, mat)
            continue
        elif f.get("cover") == "pattern" and f.get("pattern"):
            base = hx or P.wall_hex
            cols = [B.rgb(base), B.rgb(B.hexmix(base, "#ffffff", 0.45)), B.rgb(B.hexmix(base, "#000000", 0.3))]
            mat = {"pat": {"kind": f["pattern"], "cols": cols, "tile": [0.6, 0.6], "n": 4}, "rough": 0.8}
        elif f.get("acg") and f.get("cover") in ("material", "relief"):
            mid = f["acg"]
            ms = core.catalog()["mat_by_id"].get(mid, {}).get("mean_srgb")
            mat = M.acg(mid, tile_of(mid), tint=P.surf_tint(ms, f.get("tint")))
            if f.get("cover") == "relief":
                _relief(R, 2, mat)
                continue
        elif hx:
            mat = {"rgb": B.rgb(hx), "rough": 0.9}
        else:
            continue
        skin_wall(R, 2, mat, base="accent")


def _floor_pattern(R):
    f = R.P.floor
    if not str(f.get("proc") or "").startswith("open_pattern:"):
        return
    if _floor_spec(R) is not None and _floor_spec(R).surfaces.get("rug"):
        return
    R.put(R.proc(B.floor_skin(_pattern_mat(R), R.W - 0.02, R.D - 0.02), "floor_pattern", "floor_skin", R.W / 2,
                 R.D / 2, 0.0, layer="floor"))


def _floor_spec(R):
    return next((s for s in R.P.specs.values() if s.cls == "floor" and not s.neutral), None)


CELL_KINDS = {"checker": 3, "diamond": 3}


def text_colours(text: str) -> list[str]:
    import re
    from . import colours as C
    names = set(C.names())
    w = re.findall(r"[a-z]+", str(text).lower())
    out, i = [], 0
    while i < len(w):
        if i + 1 < len(w) and w[i] + w[i + 1] in names:
            n, i = w[i] + w[i + 1], i + 2
        elif w[i] in names:
            n, i = w[i], i + 1
        else:
            i += 1
            continue
        h = C.to_hex(n)
        if h and h not in out:
            out.append(h)
    return out


def _pattern_mat(R) -> dict:
    f = R.P.floor
    kind = f["proc"].split(":", 1)[1]
    base = f.get("pattern_hex")
    if not base:
        ms = core.catalog()["mat_by_id"].get(f.get("material"), {}).get("mean_srgb") or [0.6, 0.55, 0.5]
        base = "#" + "".join(f"{int(round(max(0.0, min(1.0, c)) * 255)):02x}" for c in ms[:3])
    s = _floor_spec(R)
    tc = text_colours(spec_text(s)) if s is not None else []
    two = [h for h in tc if sum((a - b) ** 2 for a, b in zip(B.rgb(h), B.rgb(tc[0]))) ** 0.5 > 0.15]
    if tc and two:
        a, b = tc[0], two[0]
        cols = [B.rgb(a), B.rgb(b), B.rgb(B.hexmix(a, b, 0.5))]
    else:
        cols = [B.rgb(base), B.rgb(B.hexmix(base, "#000000", 0.15)), B.rgb(B.hexmix(base, "#ffffff", 0.25))]
    return {"pat": {"kind": kind, "cols": cols, "tile": [0.9, 0.9], "n": CELL_KINDS.get(kind, 8)}, "rough": 0.5}


def _slats(mat, w, h, pitch=0.085, sw=0.045, depth=0.04):
    p = core.Parts()
    p.mat("w", **mat)
    p.mat("b", **{"rgb": [0.05, 0.045, 0.04], "rough": 0.9})
    p.box([0, 0.012, h / 2], [w, 0.008, h], "b")
    for i in range(int(w / pitch)):
        p.box([-w / 2 + pitch * (i + 0.5), -0.008, h / 2], [sw, depth, h], "w")
    return p


def _relief(R, wall, mat):
    wins = sorted((o, o + wd) for (w, o, wd, sl, h) in R.sh["windows"] if w == wall)
    spans, cur = [], 0.0
    for (a, b) in wins:
        if a - cur > 0.2:
            spans.append((cur, a))
        cur = b
    if R.wall_len(wall) - cur > 0.2:
        spans.append((cur, R.wall_len(wall)))
    for (a, b) in spans:
        R.put(R.proc_wall(_slats(mat, b - a - 0.02, R.H - 0.01), "feature_slats", "wall_panel", wall, (a + b) / 2,
                          gap=0.001, placement="wall_mounted", layer="skin"))


PANEL_W, PANEL_GAP, PANEL_D, PANEL_TILE = 0.9, 0.04, 0.03, 0.6


def spec_text(s) -> str:
    if s.voice is not None:
        return (s.look or "").strip() or s.label
    return f"{s.label}: {s.look}".strip(": ") if s.look else s.label


def _panels(R, wall, mat):
    wins = sorted((o, o + wd) for (w, o, wd, sl, h) in R.sh["windows"] if w == wall)
    spans, cur = [], 0.0
    for (a, b) in wins:
        if a - cur > 0.3:
            spans.append((cur, a))
        cur = b
    if R.wall_len(wall) - cur > 0.3:
        spans.append((cur, R.wall_len(wall)))
    h = R.H - 0.01
    for (a, b) in spans:
        w = b - a - 0.02
        nx = max(1, int(round(w / PANEL_W)))
        p = core.Parts()
        p.mat("p", **mat)
        p.mat("b", rgb=[0.04, 0.035, 0.03], rough=0.9)
        p.box([0, 0.012, h / 2], [w, 0.008, h], "b")
        pw = (w - PANEL_GAP * (nx + 1)) / nx
        rows = ((PANEL_GAP, h / 3 - PANEL_GAP / 2), (h / 3 + PANEL_GAP / 2, h - PANEL_GAP))
        for i in range(nx):
            for (z0, z1) in rows:
                p.box([-w / 2 + PANEL_GAP + pw / 2 + i * (pw + PANEL_GAP), 0, (z0 + z1) / 2], [pw, PANEL_D, z1 - z0], "p")
        R.put(R.proc_wall(p, "feature_panels", "wall_panel", wall, (a + b) / 2, gap=0.001, placement="wall_mounted",
                          layer="skin"))


RUG_WD = (2.4, 1.7)
RUG_IN = 0.02


def clamp_rug(R, x, y, yaw) -> tuple:
    c, s = abs(math.cos(yaw)), abs(math.sin(yaw))
    hx, hy = c * RUG_WD[0] / 2 + s * RUG_WD[1] / 2, s * RUG_WD[0] / 2 + c * RUG_WD[1] / 2
    cx = R.W / 2 if 2 * (hx + RUG_IN) > R.W else min(R.W - hx - RUG_IN, max(hx + RUG_IN, x))
    cy = R.D / 2 if 2 * (hy + RUG_IN) > R.D else min(R.D - hy - RUG_IN, max(hy + RUG_IN, y))
    return round(cx, 4), round(cy, 4)


def _rug(R, centre):
    for s in R.P.specs.values():
        r = s.surfaces.get("rug") if s.cls == "floor" else None
        if r and r.get("acg"):
            mid = r["acg"]
            ms = core.catalog()["mat_by_id"].get(mid, {}).get("mean_srgb")
            mat = R.M.acg(mid, 1.0, tint=R.P.surf_tint(ms, r.get("tint")))
            if str(R.P.floor.get("proc") or "").startswith("open_pattern:"):
                mat = _pattern_mat(R)
            x, y, yaw = centre
            x, y = clamp_rug(R, x, y, yaw)
            R.put(R.proc(B.floor_skin(mat, *RUG_WD), "rug", "rug", x, y, yaw, layer="floor"))


SLAT_PITCH = 0.05
LOUVRE_PITCH = 0.075
OPEN_FACE = {"sheer": 0.45, "light": 0.7, "blackout": 0.97}
CLOSED_FACE = 0.92
CLOSED_STATES = ("dusk", "night")
DROP = {"blind": {"sheer": 0.45, "light": 0.7, "blackout": 1.0},
        "shade": {"sheer": 0.5, "light": 0.65, "blackout": 0.9}}


def _pleats(parts, m, cx, w, z0, z1, y0=0.0, d=0.05, pitch=0.07):
    n = max(2, int(round(w / pitch)))
    sw = w / n
    for i in range(n):
        parts.box([cx - w / 2 + sw * (i + 0.5), y0 + (d / 4 if i % 2 else -d / 4), (z0 + z1) / 2], [sw, d / 2, z1 - z0],
                  m)


def _cover_parts(parts, w, ms, mf, wd, sill, h, closed: bool = False):
    zt = sill + h + 0.04
    drop = (lambda kind: 1.0) if closed else (lambda kind: DROP[kind][w.opacity])
    fshare = max(OPEN_FACE[w.opacity], CLOSED_FACE) if closed else OPEN_FACE[w.opacity]
    if w.form == "blind":
        zb = zt - 0.045 - (h + 0.04) * drop("blind")
        parts.box([0.0, 0.0, zt - 0.0225], [wd + 0.08, 0.05, 0.045], ms)
        face = fshare * SLAT_PITCH
        z = zt - 0.045 - SLAT_PITCH / 2
        while z - face / 2 > zb + 0.025:
            parts.box([0.0, 0.0, z], [wd + 0.04, 0.008, face], ms)
            z -= SLAT_PITCH
        parts.box([0.0, 0.0, zb + 0.0125], [wd + 0.04, 0.03, 0.025], ms)
    elif w.form == "shade":
        ph = (h + 0.04) * drop("shade")
        zb = zt - ph
        parts.box([0.0, 0.012, zt - ph / 2], [wd + 0.06, 0.012, ph], mf)
        if w.rise == "roll":
            parts.cyl([0.0, 0.0, zt + 0.03], 0.035, wd + 0.08, mf, ax="x", n=16)
            parts.box([0.0, 0.006, zb + 0.01], [wd + 0.06, 0.02, 0.02], ms)
        else:
            z = zt - 0.2
            while z > zb + 0.15:
                parts.cyl([0.0, 0.004, z], 0.01, wd + 0.06, mf, ax="x", n=12)
                z -= 0.2
            for k in range(3):
                parts.cyl([0.0, -0.004 - 0.006 * k, zb + 0.025 + 0.03 * k], 0.02, wd + 0.06, mf, ax="x", n=12)
            parts.box([0.0, 0.0, zt + 0.02], [wd + 0.08, 0.045, 0.04], ms)
    else:
        n = 2 if wd <= 1.3 else 4
        lw, z0, z1 = (wd + 0.04) / n, sill - 0.02, sill + h + 0.02
        mid, fr, rail = (z0 + z1) / 2, 0.05, 0.06
        face = fshare
        for i in range(n):
            cx = -(wd + 0.04) / 2 + lw * (i + 0.5)
            for sx in (cx - lw / 2 + fr / 2, cx + lw / 2 - fr / 2):
                parts.box([sx, -0.008, mid], [fr, 0.035, z1 - z0], ms)
            for zz in (z0 + rail / 2, mid, z1 - rail / 2):
                parts.box([cx, -0.006, zz], [lw - 2 * fr, 0.03, rail], ms)
            for a, b in ((z0 + rail, mid - rail / 2), (mid + rail / 2, z1 - rail)):
                nl = max(1, int((b - a) / LOUVRE_PITCH))
                p = (b - a) / nl
                for k in range(nl):
                    parts.box([cx, 0.0, a + p * (k + 0.5)], [lw - 2 * fr, 0.012, face * p], ms)


def _windows(R):
    ws = [s.window for s in R.P.specs.values() if s.window is not None]
    w = ws[0] if ws else S.Window(colour=S.NEUTRAL_HEX["window"])
    if w.form == "none":
        return
    closed = (R.P.light or {}).get("state") in CLOSED_STATES
    col = B.rgb(w.colour or S.NEUTRAL_HEX["window"])
    trans = {"sheer": 0.65, "light": 0.3, "blackout": 0.0}[w.opacity]
    wins = R.sh["windows"]
    for (wall, off, wd, sill, h) in wins:


        L = R.wall_len(wall)
        free = [off, L - off - wd] + [(off - (o2 + w2)) / 2 if o2 < off else (o2 - (off + wd)) / 2
                                      for (wl2, o2, w2, _s2, _h2) in wins if wl2 == wall and o2 != off]
        reach = max(0.02, min(free) - 0.01)
        parts = core.Parts()
        md = {"rgb": col, "rough": 0.95}
        if w.surface and w.surface.get("acg") and not w.colour:
            md = R.M.acg(w.surface["acg"], 1.0)
        if trans:
            md["trans"] = trans
        m = parts.mat("fabric", **md)
        top = min(R.H - 0.02, sill + h + 0.12)
        gap = 0.06 if w.form == "curtain" else 0.04
        if w.form == "curtain":
            bot = 0.02 if w.length == "floor" else max(0.02, sill - 0.05)
            pw = max(0.14, min(0.38, 0.12 + reach))
            if closed:
                cw = wd / 2 - 0.10 + pw
                for sx, y0 in ((-(cw / 2 - 0.02), 0.01), (cw / 2 - 0.02, 0.0)):
                    _pleats(parts, m, sx, cw, bot, top, y0=y0)
            else:
                for sx in (-(wd / 2 + pw / 2 - 0.12), wd / 2 + pw / 2 - 0.12):
                    _pleats(parts, m, sx, pw, bot, top)
            if w.opacity == "sheer" and not closed:
                _pleats(parts, m, 0.0, wd + 0.1, bot if w.length == "floor" else max(0.02, sill - 0.05), top,
                        y0=0.045, d=0.03)
        else:
            _cover_parts(parts, w, parts.mat("solid", rgb=col, rough=0.55), m, wd, sill, h, closed=closed)
        lo, hi = parts.bbox()
        depth = hi[1] - lo[1]
        x, y, yaw = R.wall_xy(wall, off + wd / 2, depth, gap)
        o = R.proc(parts, "window_cover", "curtain", x, y, yaw, lo[2], ko_ok=True)
        R.put(o)


COVE_S = {"low": 9.0, "mid": 16.0, "high": 28.0}

COVE_Z, COVE_GAP = 0.04, 0.06
PIC_T = ("painting", "board")


def _wall_of(R, o) -> int:
    return min(range(4), key=lambda w: {0: o["y"], 1: R.W - o["x"], 2: R.D - o["y"], 3: o["x"]}[w])


def _hidden_lights(R, seen=None) -> dict:
    lt = [s.light for s in R.P.specs.values() if s.light is not None and not s.neutral]
    if not lt or not lt[0].hidden:
        return {}
    L, M, out = lt[0], R.M, {}
    if "cove" in L.hidden and seen is None:
        out["cove"] = []
        for w in (2, 3):
            Lw = R.wall_len(w) - 0.3
            o = R.put(R.proc_wall(B.cove(M, Lw, int(L.cct), COVE_S[L.power]), "cove", "led_strip", w,
                                  R.wall_len(w) / 2, z=R.H - COVE_Z, gap=COVE_GAP, layer="ceiling",
                                  ps2_hide="ceiling", placement="ceiling"))
            out["cove"].append(o["id"] if o else None)
    if "picture" in L.hidden:
        out["picture"] = []
        for p in [o for o in R.objs if o.get("type") in PIC_T and o.get("placement") == "wall_mounted"
                  and (seen is None or o["id"] not in seen)]:
            w = _wall_of(R, p)
            sx = {0: p["x"], 1: p["y"], 2: R.W - p["x"], 3: R.D - p["y"]}[w]
            ln = max(0.25, min(0.8, 0.6 * p["size"][0]))
            z = p["z"] + p["size"][2] + 0.03
            if z + 0.06 > R.H:
                continue
            o = R.put(R.proc_wall(B.picture_light(M, ln), "picture_light", "wall_lamp", w, sx, z=z, gap=0.02,
                                  placement="wall_mounted"))
            out["picture"].append(o["id"] if o else None)
    return out


def build_room(R, room: dict) -> dict:
    from ..rooms import hints
    from . import rooms as RM
    hints(R)
    P = R.P
    RM.ensure(P.room)
    pre = ROOM_PRE_HOOKS.get(P.room)
    _surfaces(R)
    _floor_pattern(R)
    _windows(R)
    pre_ids = []
    if pre is not None:
        n0 = len(R.objs)
        pre(R, P.specs)
        pre_ids = [o["id"] for o in R.objs[n0:]]
    lay_dep = pre is not None and getattr(R, "open_lay_dep", False)
    if not hasattr(P, "metal"):
        P.metal = NEUTRAL_METAL

    def setup(R2):
        hints(R2)
        _windows(R2)
        if pre is not None and not lay_dep:
            pre(R2, R2.P.specs)
        if not hasattr(R2.P, "metal"):
            R2.P.metal = NEUTRAL_METAL
    if D1.any_on():
        R.dens1_ans = D1.load(P)
    seats, tables, others, small, rlog = _pieces(P, R)
    place, rank = _place_spec(P)
    neutral = PLc.space_of(P.room)["place"]
    def pre_lp(R2, lp):
        R2.open_lay_anchor = lp["anchor"]
        pre(R2, R2.P.specs)
    chosen, trace = PLc.solve_floor(R, seats, tables, others, place, rank, neutral, setup,
                                    pre_lp if lay_dep else None)
    for k in trace.get("capacity_dropped", ()):
        R.dropped.append(f"{k}:no_wall_capacity")
    if lay_dep and getattr(R, "open_lay_used", None) != chosen.anchor:
        gone = set(pre_ids)
        R.objs[:] = [o for o in R.objs if o["id"] not in gone]
        for i in gone:
            getattr(R, "open_attr", {}).pop(i, None)
        R.open_lay_anchor = chosen.anchor
        pre(R, P.specs)
    fails = PLc.arrange_floor(R, seats, tables, others, PLc.place_to_lp(chosen))


    fkeys = {p["key"] for p in seats + tables}
    focal_ids = frozenset(i for i, k in getattr(R, "open_key", {}).items() if k in fkeys)
    groups = G.component_groups(R, P.specs, focal_ids, _place_attr(P), chosen)
    oa = getattr(R, "open_attr", {})
    t0 = next((o for o in R.objs if tables and oa.get(o["id"]) == tables[0]["attr"]
               and o.get("type") == tables[0]["type"]), None)
    _rug(R, (t0["x"], t0["y"], t0["yaw"]) if t0 else (R.W / 2, R.D / 2, 0.0))
    if P.room in ROOM_HOOKS:
        ROOM_HOOKS[P.room](R, P.specs)
    lost = PLc.place_small(R, small, focal=t0, hang=_hang_place(P))
    dense = _drw_dense(R, P, _hang_place(P)) if os.environ.get("PS2_DRW_DENSE") == "1" else None
    v3c = D1.on("V3C") and D1.on("FURNISH")
    if v3c:


        hidden = _hidden_lights(R)
        seen = {o["id"] for o in R.objs}
        D1.v3c_place(R, PLc.place_to_lp(chosen), tables, t0, _hang_place(P))
    if D1.on("FILL"):
        R.dens1_fill = D1.fill(R, P, _hang_place(P))
    if v3c:
        D1.v3c_guard(R)
        more = _hidden_lights(R, seen)
        if more.get("picture"):
            hidden = dict(hidden, picture=hidden.get("picture", []) + more["picture"])
    else:
        hidden = _hidden_lights(R)


    pfurn = [] if os.environ.get("PS2_OPEN_POOL_ONLY") == "1" else PF.swap(R)
    bulbs = drw_bulbs(R) if _drw_on("LIGHT") else []
    R.eye_log = []
    return {"specs": {a: s.to_dict() for a, s in P.specs.items()},
            "placed": {"chosen": PLc.place_to_lp(chosen), "search": trace, "fails_final": fails, "small_lost": lost,
                       "groups": groups, "hidden_lights": hidden, **({"drw_dense": dense} if dense is not None else {}),
                       **{k: getattr(R, f"open_{k}") for k in ("built_in", "cover", "counts")
                          if hasattr(R, f"open_{k}")}},
            "retrieval": rlog,
            **({"proc_furniture": pfurn} if pfurn else {}),
            **({"drw_colour": P.open["drw_colour"]} if "drw_colour" in P.open else {}),
            **({"drw_bulbs": bulbs} if bulbs else {}),
            **({"dens1": D1.trace(R)} if D1.any_on() else {}),
            "objects": [{"id": o["id"], "asset": o["asset"], "type": o.get("type"),
                         "attr": getattr(R, "open_attr", {}).get(o["id"])} for o in R.objs]}


def is_open_plan(plan: dict) -> bool:
    return bool(plan) and all(S.is_spec(v) for v in plan.values())


def scene_hash(plan: dict) -> str:
    import hashlib
    import json
    return hashlib.sha1(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:8]


def copy_plan(plan):
    return copy.deepcopy(plan)


import re as _re
DENSE_TOP = 8
DENSE_WALL = 3
DENSE_TOP_H = 1.6
TOP_TYPES = ("vase", "books", "candle", "tabletop_decor", "plant", "flowers", "cookware", "sculpture")
WALL_TYPES = ("painting",)
WALL_PICS = ("painting", "board")
NO_DECOR = _re.compile(r"\b(minimal\w*|bare|uncluttered|clutter-free|not (?:\w+ (?:or|and) )?decorat\w*)\b",
                       _re.I)


def _decided(P, classes):
    return [(a, s) for a, s in P.specs.items() if s.cls in classes and not s.neutral]


def _drw_dense(R, P, hang) -> dict:
    rt = _retrieve()
    tr = {"top": 0, "wall": 0}
    if rt is None:
        return None
    room = P.room.replace("_", " ")
    dec = [s for _a, s in _decided(P, ("decor",))]
    art = [s for _a, s in _decided(P, ("art",))]
    if any(NO_DECOR.search(spec_text(s)) for s in dec):
        return None
    used = {o["asset"] for o in R.objs}
    oa = getattr(R, "open_attr", {})

    def owner_text(o):
        s = P.specs.get(oa.get(o["id"]) or "")
        return spec_text(s) if s is not None and not s.neutral else None

    def fetch(q, types, k):
        try:
            hits = rt.objects(q, types=list(types), k=k, exclude=frozenset(used))
        except Exception as e:
            tr["error"] = repr(e)[:200]
            return []
        return [asset(h["uid"]) for h in hits if asset(h["uid"])]

    tops = [t for k in ("table", "counter", "shelf") for t in PLc.supports(R, k) if t.get("z", 0) <= DENSE_TOP_H]
    seen, tops2 = set(), []
    for t in sorted(tops, key=lambda t: -t["w"] * t["d"]):
        key = (t.get("id"), round(t["x"], 2), round(t["y"], 2))
        if key not in seen:
            seen.add(key)
            tops2.append(t)
    on = {}
    for o in R.objs:
        if o.get("on"):
            on[o["on"]] = on.get(o["on"], 0) + 1
    budget = DENSE_TOP
    for t in tops2:
        if budget <= 0:
            break
        cap = 1 if t["w"] < 0.6 else (2 if t["w"] < 1.2 else 3)
        n = min(budget, cap - on.get(t.get("id"), 0))
        if n <= 0 or t["d"] < 0.15:
            continue
        sup = next((o for o in R.objs if o["id"] == t.get("id")), None)
        text = spec_text(dec[0]) if dec else ((owner_text(sup) if sup else None) or room)
        got = 0
        for a in fetch(text, TOP_TYPES, n + 4):
            if got >= n:
                break
            if a.get("placement") == "floor" or a["size_w_m"] > t["w"] or a["size_d_m"] > t["d"] or a["size_h_m"] > 0.6:
                continue
            pc = {"key": f"drw_top.{a['type']}{tr['top'] + 1}", "type": a["type"], "a": a, "attr": None, "role": None,
                  "surface": "table"}
            if PLc._on_support(R, pc, [t]):
                used.add(a["uid"])
                got += 1
                tr["top"] += 1
        budget -= got


    named = [s for s in art + dec if any(o.type in WALL_PICS and o.surface == "wall" and o.count > 0 for o in s.objects)]
    if hang is None and (named or not _decided(P, ("wall_finish",))):
        have = sum(1 for o in R.objs if o.get("placement") == "wall_mounted" and o.get("layer") is None
                   and o.get("type") in WALL_PICS)
        need = max(0, DENSE_WALL - have)
        text = spec_text(named[0]) if named else (spec_text(art[0]) if art else (spec_text(dec[0]) if dec else room))
        wtypes = sorted({o.type for o in named[0].objects if o.type in WALL_PICS and o.surface == "wall"}) if named \
            else WALL_TYPES
        cands = fetch(text, wtypes, need + 3) if need else []
        anchors = []
        for o in R.objs:
            if o.get("layer") is not None or o.get("placement") in ("wall_mounted", "ceiling") or o.get("on") \
                    or str(o.get("asset", "")).startswith("ps2:") or o.get("proc") or o.get("type") in PLc.WALL_FIX:
                continue
            if o.get("type") not in S.TYPE_GROUPS["seats"] + S.TYPE_GROUPS["tables"] + S.TYPE_GROUPS["storage"] \
                    + S.TYPE_GROUPS["beds"] or o["size"][2] > 1.3:
                continue
            for wall in (2, 3):
                (px, py), (ux, uy), (nx, ny), _L = core.wall_frame(R.sh, wall)
                dist = (o["x"] - px) * nx + (o["y"] - py) * ny
                if dist < max(o["size"][0], o["size"][1]) / 2 + 0.3:
                    anchors.append((wall, (o["x"] - px) * ux + (o["y"] - py) * uy, o["z"] + o["size"][2], o["size"][0]))
                    break
        anchors.sort(key=lambda t: (t[0], -t[3]))
        wl = []
        for a in cands:
            if tr["wall"] >= need:
                break
            pc = {"key": f"drw_wall.{a['type']}{tr['wall'] + 1}", "type": a["type"], "a": a, "attr": None,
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
                ok = _free_wall_spot(R, pc)
            if not ok and named:
                ok = PLc._wall_item(R, pc, wl)
            if ok:
                used.add(a["uid"])
                tr["wall"] += 1
    return tr if (tr["top"] or tr["wall"]) else None


def _free_wall_spot(R, pc) -> bool:
    a = pc["a"]
    z = max(0.9, min(R.H - a["size_h_m"] - 0.15, 1.45 - a["size_h_m"] / 2))
    for wall in (2, 3):
        (px, py), (ux, uy), (nx, ny), L = core.wall_frame(R.sh, wall)
        busy = []
        for o in R.objs:
            if o.get("layer") is not None or o.get("placement") in ("wall_mounted", "ceiling"):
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
