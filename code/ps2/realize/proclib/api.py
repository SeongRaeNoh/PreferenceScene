from __future__ import annotations

import contextlib
import contextvars
import hashlib
import importlib
import inspect
import json
import math
import os
from dataclasses import dataclass, field

from .core import params as cparams
from .core import tokens as ctokens


CATS = {
    "seating": ("C1", "Upholstered seating"), "beds": ("C2", "Beds"), "chairs": ("C3", "Chairs and stools"),
    "tables": ("C4", "Tables and desks"), "storage": ("C5", "Storage furniture"),
    "shelving": ("C6", "Shelving and bookcases"), "window": ("C7", "Window treatments"), "lamps": ("C8", "Lamps"),
    "panelling": ("C9", "Wall panelling and feature walls"), "rugs": ("C10", "Rugs"),
    "art": ("C11", "Wall art and mirrors"), "fixtures": ("C12", "Kitchen and bathroom fixtures"),
}


TYPE_CAT = {
    "sofa": "seating", "armchair": "seating", "ottoman": "seating", "bench": "seating", "window_seat": "seating",
    "cushion": "seating",
    "bed": "beds",
    "chair": "chairs", "office_chair": "chairs", "stool": "chairs",
    "coffee_table": "tables", "side_table": "tables", "dining_table": "tables", "desk": "tables",
    "reception_desk": "tables", "table": "tables",
    "sideboard": "storage", "dresser": "storage", "nightstand": "storage", "wardrobe": "storage",
    "tv_stand": "storage", "cabinet": "storage", "chest": "storage",
    "bookshelf": "shelving", "shelf": "shelving", "storage": "shelving", "ladder": "shelving",
    "curtain": "window", "window_blind": "window",
    "ceiling_lamp": "lamps", "floor_lamp": "lamps", "table_lamp": "lamps", "desk_lamp": "lamps", "wall_lamp": "lamps",
    "lamp_floor": "lamps",
    "wall_panel": "panelling",
    "rug": "rugs",
    "painting": "art", "mirror": "art",
    "kitchen_cabinet": "fixtures", "kitchen_island": "fixtures", "wall_cabinet": "fixtures", "range_hood": "fixtures",
    "fridge": "fixtures", "bar_table": "fixtures", "vanity": "fixtures", "shower": "fixtures", "bathtub": "fixtures",
    "toilet": "fixtures",
}


BASE_EXCLUDE = {("ceiling_lamp", "track_spots"), ("wall_panel", "backsplash"), ("wall_panel", "tile_joints"),
                ("wall_panel", "wall_tile")}
CEILING_TYPES = {"ceiling_lamp"}

HANGING_TYPES = {"curtain", "window_blind"}
CORE_KEYS = ("id", "asset", "type", "x", "y", "z", "yaw", "size", "proc")


@dataclass(frozen=True)
class Slot:
    room: str
    plan: dict
    typ: str
    base: str
    oid: str
    envelope: tuple
    kit: dict | None = None
    tokens: dict = field(default_factory=dict)

    @property
    def group(self) -> str:
        return self.base


def id_base(oid: str) -> str:
    return str(oid).rsplit("_", 1)[0]


def category_of(typ: str, base: str | None = None):
    if base is not None and (typ, base) in BASE_EXCLUDE:
        return None
    return TYPE_CAT.get(typ)


_FORCED = contextvars.ContextVar("proclib_forced_switches", default=None)


@contextlib.contextmanager
def forced_switches(cats="all"):
    cs = list(CATS) if cats == "all" else list(cats)
    bad = [c for c in cs if c not in CATS]
    if bad:
        raise ValueError(f"forced_switches: unknown categories {bad}")
    tok = _FORCED.set({c: c for c in cs})
    try:
        yield
    finally:
        _FORCED.reset(tok)


def switches() -> dict:
    forced = _FORCED.get()
    if forced is not None:
        return dict(forced)
    env = os.environ.get("PS2_PROCLIB", "").strip()
    if env:
        if env.lower() in ("none", "off", "0"):
            return {}
        if env == "all":
            return {c: c for c in CATS}
        if env == "placeholder":
            return {c: "placeholder" for c in CATS}
        gen_of = None
        if env.startswith("placeholder:"):
            gen_of, env = "placeholder", env.split(":", 1)[1]
        cats = [c.strip() for c in env.split(",") if c.strip()]
        bad = [c for c in cats if c not in CATS]
        if bad:
            raise ValueError(f"PS2_PROCLIB: unknown categories {bad}; known {list(CATS)}")
        return {c: gen_of or c for c in cats}
    from .. import spec3
    table = getattr(spec3, "PROCLIB", {})
    bad = [c for c in table if c not in CATS]
    if bad:
        raise ValueError(f"spec3.PROCLIB: unknown categories {bad}")
    return {c: ("placeholder" if v == "placeholder" else c) for c, v in table.items() if v}


def load(gen: str):
    try:
        return importlib.import_module(f"{__package__}.{gen}.spec")
    except ModuleNotFoundError as e:
        if f"{gen}.spec" in str(e) or f"proclib.{gen}" in str(e):
            raise ImportError(f"proclib generator {gen!r} has no spec.py yet (proclib/{gen}/spec.py); switch the "
                              f"category off") from e
        raise


def validate_module(mod) -> list:
    errs = []
    for name in ("GV", "Params", "PARAMS", "constrain", "dims", "materials", "mesh"):
        if not hasattr(mod, name):
            errs.append(f"missing {name}")
    if errs:
        return errs
    if not isinstance(mod.GV, int):
        errs.append("GV must be an int")
    errs += cparams.validate(mod.Params, mod.PARAMS)
    for k, ps in mod.PARAMS.items():
        if ps.level == "room":
            if k not in ctokens.TOKENS:
                errs.append(f"room-level param {k!r} is not a room token {list(ctokens.TOKENS)}")
            elif tuple(ps.values) != tuple(ctokens.TOKENS[k].values):
                errs.append(f"room-level param {k!r} values differ from core.tokens.TOKENS")
    for fn, need in (("constrain", ("room", "plan", "slot")), ("materials", ("params", "P", "M", "slot")),
                     ("dims", ("params", "envelope")), ("mesh", ("params", "dims", "seed"))):
        ps = list(inspect.signature(getattr(mod, fn)).parameters)
        if ps[:len(need)] != list(need):
            errs.append(f"{fn} signature {ps} != {list(need)}")
    return errs


def describe(cat: str, slot: "Slot | None" = None) -> dict:
    mod = load(cat)
    shared = set(getattr(mod, "SHARED", ()))
    if slot is None:
        out = {k: ps.to_json() for k, ps in mod.PARAMS.items()}
    else:
        allowed = allowed_values(mod, slot)
        out = {}
        for k, ps in mod.PARAMS.items():
            a = allowed[k]
            if len(a) == 1:
                continue
            d = ps.to_json()
            if len(a) < len(ps.values):
                d["allowed"] = list(a)
            out[k] = d
    for k in shared & set(out):
        out[k]["scope"] = "room"
    return out


def describe_room(cat: str, slots) -> dict:
    mod = load(cat)
    shared = tuple(getattr(mod, "SHARED", ()))
    if not shared:
        return {}
    union = {k: set() for k in shared}
    for sl in slots:
        if category_of(sl.typ, sl.base) != cat:
            continue
        a = allowed_values(mod, sl)
        for k in shared:
            union[k] |= set(a[k])
    out = {}
    for k in shared:
        ps = mod.PARAMS[k]
        vals = [v for v in ps.values if v in union[k]]
        if len(vals) < 2:
            continue
        d = ps.to_json()
        d["scope"] = "room"
        if len(vals) < len(ps.values):
            d["allowed"] = vals
        out[k] = d
    return out


def allowed_values(mod, slot: "Slot") -> dict:
    lim = mod.constrain(slot.room, slot.plan, slot=slot) or {}
    tok = ctokens.constrain_tokens(slot.room, slot.plan)
    out = {}
    for k, ps in mod.PARAMS.items():
        a = set(lim.get(k, ps.values))
        if ps.level == "room" and k in tok:
            a &= set(tok[k])
        out[k] = tuple(v for v in ps.values if v in a)
    return out


def resolve_params(mod, slot: Slot, choices: dict | None = None, cat: str | None = None):
    P = mod.PARAMS
    vals = {k: ps.dflt for k, ps in P.items()}
    if hasattr(mod, "default_for"):
        vals.update({k: v for k, v in mod.default_for(slot).items() if k in P})
    for k, ps in P.items():
        if ps.level == "room":
            vals[k] = slot.tokens.get(k, ps.dflt)
    shared = tuple(getattr(mod, "SHARED", ()))
    ch = {}
    if shared:
        cat = cat or mod.__name__.split(".")[-2]
        sc = dict((choices or {}).get(cat, {}))
        bad = [k for k in sc if k not in shared or sc[k] not in P[k].values]
        if bad:
            raise ValueError(f"proc_choices[{cat!r}]: not a shared parameter {list(shared)} or unknown value {bad}")
        ch.update(sc)
    ch.update((choices or {}).get(slot.group, {}))
    bad = [k for k in ch if k not in P or P[k].level != "object" or ch[k] not in P[k].values]
    if bad:
        raise ValueError(f"proc_choices[{slot.group!r}]: unknown or room-level parameter or value {bad}")
    vals.update(ch)
    allowed = mod.constrain(slot.room, slot.plan, slot=slot) or {}
    for k, a in allowed.items():
        if k in P:
            vals[k] = P[k].nearest(vals[k], a)
    return cparams.as_params(mod.Params, vals)


class ProcObject:

    def __init__(self, cat, gen, gv, params, pdict, dims, seed, mats, mod, extra=None):
        self.cat, self.gen, self.gv = cat, gen, gv
        self.params, self.pdict = params, pdict
        self.dims = tuple(dims)
        self.seed, self.mats, self.mod = int(seed), mats, mod
        self.extra = extra or {}

    def proc(self) -> dict:
        p = {"gen": self.gen, "gv": self.gv, "params": self.pdict, "dims": [round(x, 4) for x in self.dims],
             "seed": self.seed, "mats": self.mats}
        p.update(self.extra)
        return p

    def bbox(self):
        w, d, h = self.dims
        return [-w / 2, -d / 2, 0.0], [w / 2, d / 2, h]

    def mesh(self):
        return self.mod.mesh(self.params, self.dims, self.seed)

    def to_object(self, oid, typ, x, y, yaw, z=0.0, **kw) -> dict:
        proc = self.proc()
        h = hashlib.sha1(json.dumps(proc, sort_keys=True).encode()).hexdigest()[:20]
        return {"id": oid, "asset": f"ps2:{h}", "type": typ, "x": x, "y": y, "z": z, "yaw": yaw,
                "size": [round(v, 4) for v in self.dims], "proc": proc, **kw}


def make(cat: str, params, envelope, seed: int, P, M, gen: str | None = None, slot: Slot | None = None) -> ProcObject:
    if cat not in CATS:
        raise ValueError(f"unknown category {cat!r}")
    gen = gen or cat
    mod = load(gen)
    env = tuple(float(v) for v in envelope)
    dims = tuple(round(float(v), 4) for v in _call_dims(mod, params, env, slot))
    if any(d > e + 1e-4 for d, e in zip(dims, env)) or any(d <= 0 for d in dims):
        raise ValueError(f"{gen}: dims {dims} exceed the envelope {env} or are not positive")
    fit = "ok"
    if gen != "placeholder":
        params, dims, fit = render_fit(mod, params, dims, env, seed,
                                       allowed=(lambda: allowed_values(mod, slot)) if slot is not None else None)
    mats = mod.materials(params, P, M, slot=slot)
    extra = {}
    if gen == "placeholder":
        extra = {"cat": cat, "parts": mod.parts(dims)}
    po = ProcObject(cat, gen, mod.GV, params, cparams.to_dict(params), dims, seed, mats, mod, extra)
    po.fit = fit
    return po


RENDER_TOL = 0.005
FIT_TOL = 0.004


def mesh_dev(md, dims) -> float:
    md = md.rounded()
    return float(max(abs(float(a) - float(b)) for a, b in zip(md.dims(), dims))) if len(md.V) else float("inf")


def _core_dev(mod, params, dims, seed) -> float:
    return mesh_dev(mod.mesh(params, tuple(dims), int(seed)), dims)


def render_fit(mod, params, dims, env, seed, allowed=None, keep=()):
    try:
        if _core_dev(mod, params, dims, seed) <= RENDER_TOL:
            return params, dims, "ok"
        w, d, h = dims
        for k in range(1, 41):
            w2 = round(w + 0.005 * k, 4)
            if w2 > env[0] + 1e-4:
                break
            if _core_dev(mod, params, (w2, d, h), seed) <= FIT_TOL:
                return params, (w2, d, h), "width"
        pd = cparams.to_dict(params)
        table = getattr(mod, "PARAMS", {}) or {}
        if callable(allowed):
            allowed = allowed()
        alts = {}
        for k in pd:
            ps = table.get(k)
            if k == "piece" or k in keep or ps is None or getattr(ps, "level", "object") != "object":
                continue
            ok = set((allowed or {}).get(k, ps.values))
            vs = [v for v in ps.values if v != pd[k] and v in ok]
            if vs:
                alts[k] = vs

        def fits(ch):
            try:
                p2 = cparams.as_params(mod.Params, {**pd, **ch})
                return p2 if _core_dev(mod, p2, dims, seed) <= FIT_TOL else None
            except Exception:
                return None
        for k, vs in alts.items():
            for v in vs:
                p2 = fits({k: v})
                if p2 is not None:
                    return p2, dims, "param"
    except Exception:
        pass
    return params, dims, "fail"


def _render_fit(mod, params, dims, env, seed):
    p2, d2, _how = render_fit(mod, params, dims, env, seed)
    return p2, d2


def _call_dims(mod, params, env, slot=None):
    fn = mod.dims
    try:
        takes_slot = "slot" in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        takes_slot = False
    return fn(params, env, slot=slot) if takes_slot else fn(params, env)


def _shifted(o, dims):
    w0, d0, h0 = (float(v) for v in o["size"])
    _, d1, h1 = dims
    s = (d0 - d1) / 2
    yaw = float(o.get("yaw") or 0.0)
    x = round(o["x"] - math.sin(yaw) * s, 4)
    y = round(o["y"] + math.cos(yaw) * s, 4)
    z = o["z"]
    if o["type"] in CEILING_TYPES or o.get("layer") == "ceiling" or o["type"] in HANGING_TYPES:
        z = round(o["z"] + (h0 - h1), 4)
    return x, y, z


def apply(R, room: str, P, proc_choices: dict | None = None, slots_out: list | None = None):
    sw = switches()
    if not sw:
        return None
    if getattr(P, "open", None):
        raise NotImplementedError("proclib switches with open plan values (OV1) are not implemented")
    tokens = ctokens.resolve_tokens(room, P.v, P, proc_choices)
    swapped = {c: 0 for c in sw}
    kept, cata_n, props_new, props_skip, unfit = {}, {}, [], [], []
    for i, o in enumerate(list(R.objs)):
        base = id_base(o["id"])
        cat = category_of(o.get("type"), base)
        if cat is None or cat not in sw:
            continue
        gen = sw[cat]
        pr = o.get("proc")
        kit = str(o.get("asset", "")).startswith("ps2:") and isinstance(pr, dict) and "parts" in pr
        mod = load(gen)
        cata = not str(o.get("asset", "")).startswith("ps2:")
        if not kit and not (cata and getattr(mod, "REPLACES_CATALOGUE", False)):
            continue
        env = tuple(float(v) for v in o["size"])
        slot = Slot(room, dict(P.v), o["type"], base, o["id"], env, o, tokens)
        if slots_out is not None:
            slots_out.append((o["id"], cat, slot))
        if hasattr(mod, "keeps_kit") and mod.keeps_kit(slot):
            swapped[cat] += 1
            kept[cat] = kept.get(cat, 0) + 1
            continue
        params = resolve_params(mod, slot, proc_choices, cat=cat)
        po = make(cat, params, env, int(P.seed), P, R.M, gen=gen, slot=slot)
        if getattr(po, "fit", "ok") == "fail":
            swapped[cat] += 1
            kept[cat] = kept.get(cat, 0) + 1
            unfit.append(o["id"])
            continue
        rest = {k: v for k, v in o.items() if k not in CORE_KEYS and k != "hsv_tint"}
        x, y, z = (o["x"], o["y"], o["z"]) if tuple(po.dims) == tuple(round(v, 4) for v in env) else \
            _shifted(o, po.dims)
        R.objs[i] = po.to_object(o["id"], o["type"], x, y, o["yaw"], z, **rest)
        swapped[cat] += 1
        if cata:
            cata_n[cat] = cata_n.get(cat, 0) + 1
        if hasattr(mod, "props"):
            props_new += [(R.objs[i], pr) for pr in (mod.props(slot, params, po.dims) or [])]
    for host, pr in props_new:
        _place_prop(R, host, pr, props_skip)
    out = {"switch": dict(sw), "tokens": tokens, "swapped": swapped}
    if kept:
        out["kept"] = kept
    if cata_n:
        out["catalogue"] = cata_n
    if props_new:
        out["props"] = {"placed": [o["id"] for o in R.objs if o.get("prop_of")], "skipped": props_skip}
    if unfit:
        out["unfit"] = unfit
    return out


def _place_prop(R, host, pr, skipped):
    from .. import build as rbuild, core as rcore
    yaw = float(host.get("yaw") or 0.0)
    dx, dy = rbuild.rot(float(pr["x"]), float(pr["y"]), yaw)
    oid = R.nid(pr["base"])
    o = pr["parts"].to_object(oid, pr["type"], round(host["x"] + dx, 4), round(host["y"] + dy, 4), round(yaw, 5),
                              round(float(host.get("z") or 0.0) + float(pr["z"]), 4), on=host["id"],
                              placement="on_top", prop_of=host["id"])
    if not rcore.inside(R.sh, o):
        skipped.append(f"{oid}:outside")
        return
    for b in R.objs:
        if b is host or b.get("layer") in ("floor", "ceiling", "skin") or b.get("on") == oid or \
                oid in b.get("nest", ()) or b["id"] in o.get("nest", ()):
            continue
        if rcore.overlap(o, b, 0.01):
            skipped.append(f"{oid}:overlap:{b['id']}")
            return
    R.objs.append(o)


def category_counts(objs) -> dict:
    out = {}
    for o in objs:
        if not str(o.get("asset", "")).startswith("ps2:"):
            continue
        c = category_of(o.get("type"), id_base(o["id"]))
        if c:
            out[c] = out.get(c, 0) + 1
    return out
