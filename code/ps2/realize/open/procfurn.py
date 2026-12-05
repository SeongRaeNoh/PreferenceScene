from __future__ import annotations

import os
from functools import lru_cache

from .. import core
from . import spec as S


def _pa():
    from ..proclib import api
    return api


def _cp():
    from ..proclib.core import params
    return params


def _tk():
    from ..proclib.core import tokens
    return tokens

CATS = ("seating", "chairs", "tables", "storage", "shelving", "beds")
TOKEN_Q = ("ornament", "edge")

FIXED = {"seating": ("piece", "accent_textile", "wood_tone", "metal_finish"),
         "chairs": ("seat_height", "wood_tone", "metal_finish"),
         "tables": ("shelf", "upstand", "wood_tone", "metal_finish"),
         "storage": ("piece", "wood_tone", "metal_finish"),
         "shelving": ("piece", "contents", "lights", "wood_tone", "metal_finish"),
         "beds": ("form", "wood_tone", "metal_finish")}


POOL_CAT = {
    "sofa": ("seating", "sofa", {}), "armchair": ("seating", "armchair", {}),
    "ottoman": ("seating", "ottoman", {}), "bench": ("seating", "bench", {}),
    "chair": ("chairs", "chair", {"seat_height": "standard"}), "kids_chair": ("chairs", "chair", {"seat_height": "low"}),
    "office_chair": ("chairs", "desk_chair", {"seat_height": "standard", "legs": "star"}),
    "stool": ("chairs", "stool", {"seat_height": "high"}),
    "coffee_table": ("tables", "coffee_table", {"upstand": "none"}),
    "side_table": ("tables", "side_table", {"upstand": "none"}),
    "dining_table": ("tables", "dining_table", {"shelf": "none", "upstand": "none"}),
    "kids_table": ("tables", "kids_table", {"shelf": "none", "upstand": "none"}),
    "console_table": ("tables", "console_table", {"shelf": "none", "upstand": "none"}),
    "desk": ("tables", "desk", {"upstand": "none"}),
    "reception_desk": ("tables", "reception", {"shelf": "none", "upstand": "counter"}),
    "sideboard": ("storage", "sideboard", {"piece": "case"}), "dresser": ("storage", "dresser", {"piece": "case"}),
    "nightstand": ("storage", "nightstand", {"piece": "case"}), "tv_stand": ("storage", "tv_stand", {"piece": "case"}),
    "cabinet": ("storage", "cabinet", {"piece": "case"}), "wardrobe": ("storage", "wardrobe", {"piece": "case"}),
    "file_cabinet": ("storage", "file_cabinet", {"piece": "case"}),
    "chest_trunk": ("storage", "chest", {"piece": "chest"}),
    "bookshelf": ("shelving", "bookcase", {"piece": "bookcase", "contents": "books", "lights": "none"}),
    "shelf": ("shelving", "wall_shelf", {"piece": "wall", "contents": "books", "lights": "none"}),
    "bed": ("beds", "bed", {"form": "standard"}), "bunk_bed": ("beds", "bunk", {"form": "bunk"}),
}
NOUN = {"seating": "upholstered seats (sofas, armchairs, benches, ottomans)", "chairs": "chairs and stools",
        "tables": "tables and desks", "storage": "storage furniture (cabinets, dressers, sideboards, chests)",
        "shelving": "shelves and bookcases", "beds": "beds"}
SOURCE = "proclib PARAMS (proclib/<category>/spec.py) and core/tokens.TOKENS; option texts are the library's"
WOOD_ROLES = ("frame", "leg", "top", "front")
FAB_ROLES = ("uph", "pillow", "piping", "bedding", "throw", "fabric")
NEUTRAL_WOOD = "acg:Wood049"
SURF_B = ((-0.15, 0.15), (0.3, 1.6), (0.5, 1.5))
PAINT = "#f2f0eb"
FRAME_KINDS = ("Wood", "Metal")
CANE_MAT = "acg:Wicker013"


def _mod(cat):
    return _pa().load(cat)


def asked_params(cat: str) -> tuple:
    return tuple(k for k, ps in _mod(cat).PARAMS.items() if ps.level == "object" and k not in FIXED[cat])


def option_set(cat: str, param: str) -> tuple[str, dict, str]:
    ps = _tk().TOKENS[param] if cat == "room" else _mod(cat).PARAMS[param]
    w = param.replace("_", " ")
    if cat == "room":
        q = f"Which {w} fits the furniture of the room?"
    else:
        q = f"Which {w} fits the {NOUN[cat]} of the room?"
    return q, {v: ps.desc(v) for v in ps.values}, SOURCE


def cats_for(room: str, attr: str, ch: dict) -> list[str]:
    cls, fld = S.owner(room, attr)
    if cls == "style" or (cls == "finish" and fld == "furniture"):
        return list(CATS)
    if "objects" not in S.CLASSES[cls]["owns"]:
        return []
    named = [t for t, b in (ch.get("count") or {}).items() if b and b != "none"]
    return [c for c in CATS if any(POOL_CAT.get(t, ("",))[0] == c for t in named)]


def questions(room: str, attr: str, cand: dict, ch: dict, qp: str) -> tuple[dict, dict]:
    from . import questions as Q
    cats = cats_for(room, attr, ch)
    if not cats:
        return {}, {}
    ld, subj = Q.lead(room, attr, cand)
    tail = f" If the {subj} does not say, choose the option that fits it best."
    qs, keys = {}, {}
    for cat, p in [(c, k) for c in cats for k in asked_params(c)] + [("room", t) for t in TOKEN_Q]:
        q, opts, _src = option_set(cat, p)
        Q._choice(qs, keys, f"{qp}furn:{cat}:{p}", f"{ld} {q}{tail}", opts)
    return qs, keys


def parse(answers: dict, keys: dict, qp: str) -> dict:
    from . import questions as Q
    out: dict = {}
    pre = f"{qp}furn:"
    for qid in keys:
        if not qid.startswith(pre):
            continue
        cat, p = qid[len(pre):].split(":", 1)
        v, pr = Q.argmax(answers[qid]["probabilities"], keys[qid])
        out.setdefault(cat, {})[p] = [v, round(pr, 4)]
    return out


def _sources(P, attr) -> list:
    out = []
    if attr in P.specs:
        out.append(P.specs[attr])
    out += [s for s in P.specs.values() if s.cls == "finish" and s.field == "furniture" and s.attr != attr]
    out += [s for s in P.specs.values() if s.cls == "style" and s.attr != attr]
    return [s for s in out if not s.neutral]


def _answers(P, attr, cat) -> tuple[dict, dict]:
    best: dict = {}
    for s in _sources(P, attr):
        for k, (v, p) in ((s.furn or {}).get(cat) or {}).items():
            if k not in best or float(p) > best[k][1]:
                best[k] = (v, float(p), s.attr)
    return {k: b[0] for k, b in best.items()}, {k: b[2] for k, b in best.items()}


def kind_named(texts, value: str, cat_families=None) -> bool:
    word = value.split("_")[-1].lower()
    words = {word}
    if word == "stone":
        if cat_families is None:
            from . import materials as MT
            try:
                cat_families = MT.families("counter")
            except Exception:
                cat_families = ()
        words |= {f.lower() for f in cat_families}
    low = [str(t).lower() for t in texts if t]
    return any(w and w in t for w in words for t in low)


def fit(cat: str, typ: str, o: dict) -> tuple[dict, str, bool]:
    fixed = dict(POOL_CAT[typ][2])
    w, d = float(o["size"][0]), float(o["size"][1])
    if cat == "beds" and d < w:
        return fixed, f"bed box {w:.2f} m wide, {d:.2f} m deep: bed turned to run head to foot along the {w:.2f} m side", True
    return fixed, "", False


def _turned(o: dict) -> dict:
    import math
    yw = float(o.get("yaw") or 0.0) + math.pi / 2
    yw = round(math.atan2(math.sin(yw), math.cos(yw)), 5)
    return dict(o, size=[o["size"][1], o["size"][0], o["size"][2]], yaw=yw)


def params_for(P, room, attr, typ, env, oid, fixed=None, allowed_out=None):
    cat, base, fixed0 = POOL_CAT[typ]
    fixed = dict(fixed0) if fixed is None else dict(fixed)
    mod = _mod(cat)
    toks, tsrc = _answers(P, attr, "room")
    tokens = {k: toks.get(k, _tk().TOKENS[k].dflt) for k in _tk().TOKENS}
    slot = _pa().Slot(room, {}, typ, base, oid, tuple(env), None, tokens)
    vals = {k: ps.dflt for k, ps in mod.PARAMS.items()}
    if cat in ("seating", "chairs"):
        vals.update({k: v for k, v in mod.default_for(slot).items() if k in mod.PARAMS})
    vals.update({k: v for k, v in tokens.items() if k in mod.PARAMS})
    ans, src = _answers(P, attr, cat)
    vals.update({k: v for k, v in ans.items() if k in mod.PARAMS and k not in FIXED[cat]
                 and v in mod.PARAMS[k].values})
    vals.update(fixed)
    allowed = mod.constrain(room, {}, slot=slot) if cat in ("seating", "chairs") else {}
    if cat == "tables" and vals.get("upstand", "none") != "none":
        allowed = {"top_shape": ("rect", "soft_rect")}
    for k, a in (allowed or {}).items():
        if k in mod.PARAMS and k not in fixed:
            vals[k] = mod.PARAMS[k].nearest(vals[k], a)
    if allowed_out is not None:
        allowed_out.update(allowed or {})
    src.update({k: f"room:{tsrc[k]}" for k in tsrc if k in mod.PARAMS})
    if "top_material" in mod.PARAMS and "top_material" not in fixed:
        dflt = mod.PARAMS["top_material"].dflt
        tm = vals.get("top_material", dflt)
        if tm != dflt and not kind_named([_text(s) for s in _sources(P, attr)], tm):
            vals["top_material"] = dflt
            src["top_material"] = f"default ({src.get('top_material')} said {tm}; no source text names it)"
    return _cp().as_params(mod.Params, vals), vals, src


def _text(s) -> str:
    if s.voice:
        return s.look or s.label
    return f"{s.label}: {s.look}".strip(": ") if s.look else s.label


def _hex(s):
    for v in (s.colours or {}).values():
        if isinstance(v, str) and v.startswith("#"):
            return v
    return None


def _spec_acg(s):
    for v in (s.surfaces or {}).values():
        if isinstance(v, dict) and v.get("acg"):
            return v["acg"]
    return None


@lru_cache(maxsize=512)
def _retrieve(query: str, use: str, families: tuple | None = None):
    from . import materials as MT
    hits = MT.surfaces(query, use, k=1, families=families)
    return hits[0]["acg"] if hits else None


@lru_cache(maxsize=512)
def _retrieve_clip(query: str, use: str, families: tuple | None = None):
    from . import materials as MT
    hits = MT.surfaces_clip(query, use, k=1, families=families)
    return hits[0]["acg"] if hits else None


def _drw_mat() -> bool:
    import os
    return os.environ.get("PS2_DRW_MAT") == "1"


@lru_cache(maxsize=1)
def frame_families() -> tuple:
    from . import materials as MT
    cane = MT._catalog().get(CANE_MAT, {}).get("family")
    return tuple(f for f in MT.families("furniture") if any(k in f for k in FRAME_KINDS) or f == cane)


def hue_reachable(mid, hx) -> bool:
    import colorsys
    ms = core.catalog()["mat_by_id"].get(mid, {}).get("mean_srgb") if mid else None
    if not ms or not hx:
        return True
    hb, sb, _vb = colorsys.rgb_to_hsv(*core._lin(ms))
    ht, st, _vt = colorsys.rgb_to_hsv(*core._lin(core.hex2rgb(hx)))
    if sb <= 0.05 or st <= 0.05:
        return True
    dh = ((ht - hb + 0.5) % 1.0) - 0.5
    return SURF_B[0][0] <= dh <= SURF_B[0][1]


def hex_fits(text: str, hx, mid, log: dict, role: str):
    if not hx:
        return None
    from . import colours as C
    nm = C.named(text)
    reach = hue_reachable(mid, hx)
    keep = bool(nm) or reach
    if _drw_mat():


        keep = reach
    log[f"{role}_hex"] = {"hex": hx, "named": nm[:6], "hue_reachable": reach, "kept": keep}
    return hx if keep else None


def _wood_src(P, attr):
    own = P.specs.get(attr)
    out = [own] if own is not None and "surfaces" in S.CLASSES[own.cls]["owns"] and not own.neutral else []
    out += [s for s in P.specs.values() if s.cls == "finish" and s.field == "furniture" and not s.neutral]
    out += [s for s in P.specs.values() if s.cls == "style" and not s.neutral]
    return out[0] if out else None


def _fab_src(P, attr, field):
    fs = [s for s in P.specs.values() if s.cls == "fabric" and s.field == field and not s.neutral]
    if fs:
        return fs[0]
    own = P.specs.get(attr)
    return own if own is not None and not own.neutral else None


def _surface(P, src, query, use, fallback, log, role, families=None):
    mid = None
    if src is not None:
        try:
            mid = (_retrieve_clip if _drw_mat() else _retrieve)(query, use, families)
            log[role] = {"query": query, "use": use, "acg": mid, "source": "realize"}
            if _drw_mat():
                log[role]["score"] = "clip"
        except Exception as e:
            mid = _spec_acg(src)
            if mid and families is not None:
                from . import materials as MT
                if MT._catalog().get(mid, {}).get("family") not in families:
                    mid = None
            log[role] = {"query": query, "use": use, "acg": mid, "source": "spec", "error": repr(e)[:120]}
        if families is not None:
            log[role]["families"] = list(families)
    if not mid or mid not in core.catalog()["mat_by_id"]:
        mid = fallback
    return mid


def _tinted(P, M, mid, hx, tile=1.0, rough=None):
    t = P.surf_tint(core.catalog()["mat_by_id"].get(mid, {}).get("mean_srgb"), hx) if hx else None
    return M.acg(mid, tile, t, rough)


def _fabric(M, mid, hx, tile=0.5):
    from .. import build as B
    d = {"acg": mid, "tile": [tile, tile], "rough": 0.85}
    if hx:
        d["mul"] = B.rgb(hx)
    return d


def _scale(m, f):
    m = dict(m)
    if "mul" in m and m["mul"]:
        m["mul"] = [round(min(1.0, c * f), 4) for c in m["mul"]]
    else:
        m["mul"] = [f, f, f]
    return m


def materials_for(R, cat, typ, attr, params, roles) -> tuple[dict, dict, dict]:
    P, M = R.P, R.M
    T = typ.replace("_", " ")
    log, words = {}, {}
    ws = _wood_src(P, attr)
    wtext, whex = (_text(ws), _hex(ws)) if ws is not None else ("", None)
    if ws is None and attr in P.specs and not P.specs[attr].neutral:


        ws = P.specs[attr]
        wtext = _text(ws)
    fs = _fab_src(P, attr, "bedding" if cat == "beds" else "upholstery")
    ftext, fhex = (_text(fs), _hex(fs)) if fs is not None else ("", None)
    out = {}
    need = set(roles)
    ff = frame_families()
    if need & {"frame", "leg"}:
        mid = _surface(P, ws, f"{T} frame and legs, {wtext}", "furniture", NEUTRAL_WOOD, log, "frame", ff)
        hx = hex_fits(wtext, whex, mid, log, "frame")
        out["frame"] = out["leg"] = _tinted(P, M, mid, hx, 1.2)
        words["frame"] = {"acg": mid, "hex": hx}
    if "top" in need:
        tm = getattr(params, "top_material", "wood")
        if tm == "glass":
            out["top"] = M.glass()
            words["top"] = {"acg": None, "hex": None, "kind": "glass"}
        else:
            use = "counter" if tm in ("stone", "dark_stone") else "furniture"
            mid = _surface(P, ws, f"{T} top, {'stone, ' if use == 'counter' else ''}{wtext}", use,
                           NEUTRAL_WOOD if use == "furniture" else "acg:Marble012", log, "top",
                           ff if use == "furniture" else None)
            hx = hex_fits(wtext, whex, mid, log, "top") if use == "furniture" else None
            out["top"] = _tinted(P, M, mid, hx, 1.2)
            words["top"] = {"acg": mid, "hex": hx}
    if "front" in need:
        mid = _surface(P, ws, f"{T} doors and drawer fronts, {wtext}", "furniture", NEUTRAL_WOOD, log, "front", ff)
        hx = hex_fits(wtext, whex, mid, log, "front")
        out["front"] = _tinted(P, M, mid, hx, 1.2)
        words["front"] = {"acg": mid, "hex": hx}
    fin = getattr(params, "finish", None)
    if fin in ("painted", "contrast"):
        hx = hex_fits(wtext, whex, None, log, "paint")
        paint = M.paint(hx or PAINT, 0.45)
        out["front"] = dict(paint)
        words["front"] = {"acg": None, "hex": hx or PAINT, "kind": "paint"}
        if fin == "painted":
            out["frame"] = dict(paint)
            words["frame"] = words["front"]
    if need & set(FAB_ROLES):
        mid = _surface(P, fs, f"{T} upholstery, {ftext}" if cat != "beds" else f"bedding, {ftext}", "upholstery",
                       P.uph_mat(), log, "uph")
        if _drw_mat() and fhex:


            from . import colours as C, materials as MT
            try:
                guess = MT.colour(ftext).lower() == str(fhex).lower()
            except Exception:
                guess = False
            if guess and not C.named(ftext):
                log["uph_hex"] = {"hex": fhex, "guess": True, "named": [], "kept": False}
                fhex = None
        uph = _fabric(M, mid, fhex)
        if os.environ.get("PS2_DRW_FINISH") == "1" and mid:


            from . import materials as MT
            if MT._catalog().get(mid, {}).get("family") == "Leather":
                uph.pop("rough", None)
                log["uph_rough"] = "texture (leather)"
        out.update(uph=uph, pillow=_scale(uph, 1.12), piping=_scale(uph, 0.6), bedding=dict(uph),
                   throw=_scale(uph, 0.8), fabric=dict(uph))
        words["upholstery" if cat != "beds" else "bedding"] = {"acg": mid, "hex": fhex}
    metal = M.metal()
    defaults = {"metal": metal, "handle": dict(metal), "cane": {"acg": "acg:Wicker013", "tile": [0.25, 0.25],
                                                                "rough": 0.6},
                "glass": M.glass(), "mirror": M.mirror(), "gap": {"rgb": [0.02, 0.02, 0.02], "rough": 0.9},
                "linen": M.paint("#f1f0ec", 0.85), "ceramic": M.ceramic(), "stone": M.acg("acg:Marble012", 1.2),
                "shade": M.paint("#f1ece2", 0.8), "emit": M.paint("#f1ece2", 0.8), "pattern": M.paint("#d8d2c6", 0.8),
                "tile": M.paint("#e8e4dc", 0.4)}
    for r in roles:
        if r not in out:
            out[r] = defaults.get(r) or (dict(out["frame"]) if "frame" in out else M.paint(PAINT))
    if os.environ.get("PS2_DRW_FINISH") == "1":
        drw_metal(out, log)
    return {r: out[r] for r in sorted(set(roles))}, log, words


def drw_metal(out: dict, log: dict | None = None) -> None:
    cat = core.catalog()["mat_by_id"]
    for r, m in out.items():
        if isinstance(m, dict) and m.get("acg") and "metal" not in m and \
                cat.get(m["acg"], {}).get("metal_class") == "metallic":
            out[r] = dict(m, metal=1.0)
            if log is not None:
                log.setdefault("metal", []).append(r)


def swap(R) -> list:
    P = R.P
    oa = getattr(R, "open_attr", {})
    trace = []
    for i, o in enumerate(list(R.objs)):
        typ = o.get("type")
        if typ not in POOL_CAT or str(o.get("asset", "")).startswith("ps2:") or not o.get("size"):
            continue
        cat = POOL_CAT[typ][0]
        fixed, why, turn = fit(cat, typ, o)
        ob = _turned(o) if turn else o
        mod = _mod(cat)
        attr = oa.get(o["id"])
        env = tuple(float(v) for v in ob["size"])
        lim = {}
        params, vals, src = params_for(P, P.room, attr, typ, env, o["id"], fixed, allowed_out=lim)
        dims = tuple(round(float(v), 4) for v in _pa()._call_dims(mod, params, env))
        if any(d > e + 1e-4 for d, e in zip(dims, env)) or any(d <= 0 for d in dims):
            continue
        md = mod.mesh(params, dims, int(P.seed))
        rfit = None
        if _pa().mesh_dev(md, dims) > _pa().RENDER_TOL:
            p0, d0 = vals, dims
            params, dims, how = _pa().render_fit(mod, params, dims, env, int(P.seed), allowed=lim,
                                                 keep=tuple(FIXED[cat]) + tuple(fixed))
            if how == "fail":
                continue
            vals = dict(vals, **{k: v for k, v in _cp().to_dict(params).items() if k in vals})
            src = dict(src, **{k: "render_fit" for k in vals if vals[k] != p0.get(k)})
            rfit = {"how": how, "from": {k: p0[k] for k in vals if vals[k] != p0.get(k)},
                    "to": {k: vals[k] for k in vals if vals[k] != p0.get(k)}}
            if dims != d0:
                rfit.update(size_from=list(d0), size_to=list(dims))
            md = mod.mesh(params, dims, int(P.seed))
        roles = sorted(set(md.roles))
        mats, rlog, mw = materials_for(R, cat, typ, attr, params, roles)
        po = _pa().ProcObject(cat, cat, mod.GV, params, _cp().to_dict(params), dims, int(P.seed), mats, mod)
        rest = {k: v for k, v in o.items() if k not in _pa().CORE_KEYS and k not in ("hsv_tint", "role")}
        x, y, z = (ob["x"], ob["y"], ob["z"]) if dims == tuple(round(v, 4) for v in env) else _pa()._shifted(ob, dims)
        R.objs[i] = po.to_object(o["id"], typ, x, y, ob["yaw"], z, **rest)
        asked = [k for k in mod.PARAMS if k not in FIXED[cat] and mod.PARAMS[k].level == "object"] + \
            [k for k in TOKEN_Q if k in mod.PARAMS]
        trace.append({"id": o["id"], "attr": attr, "type": typ, "cat": cat, "pool_uid": o.get("asset"),
                      "params": {k: vals[k] for k in asked}, "src": src,
                      "desc": [mod.PARAMS[k].desc(vals[k]) for k in asked], "mats": mw, "retrieval": rlog,
                      "size": list(dims)})
        if why:
            trace[-1]["fit"] = {"why": why, "turned": turn, "yaw": ob["yaw"]}
        if rfit:
            trace[-1]["render_fit"] = rfit
    return trace
