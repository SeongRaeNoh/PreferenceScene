from __future__ import annotations

from . import spec3


KITS = {"fixed": spec3.KIT_FIXED, "industrial": spec3.KIT["Industrial"], "midcentury": spec3.KIT["Mid-Century Modern"],
        "traditional": spec3.KIT["Traditional"], "rattan": spec3.KIT["Rattan & Cane"],
        "contemporary": spec3.KIT["Contemporary"]}
KIT_VALUES = ("fixed", "industrial", "midcentury", "traditional", "rattan", "contemporary", "painted")
KIT_TEXT = {"fixed": "pale oak wood with simple Scandinavian shapes",
            "industrial": "a black steel frame with dark rough wood (industrial)",
            "midcentury": "warm walnut wood on tapered legs (mid-century modern)",
            "traditional": "dark glossy mahogany with classic mouldings (traditional)",
            "rattan": "light wood with woven rattan or cane panels",
            "contemporary": "white gloss with chrome details (contemporary)",
            "painted": "painted or lacquered in the colour of the description"}


class Kit:

    def __init__(self, P, name, hexcol=None, handle=None):
        self.P, self.name, self.hex, self.handle = P, name, hexcol, handle

    def __enter__(self):
        P = self.P
        self.keep = (P.kit, P.metal)
        if self.name == "painted":
            k = dict(spec3.KIT_FIXED, paint=self.hex or "#f2f0eb", wood_mul=self.hex or "#f2f0eb")
        else:
            k = dict(KITS.get(self.name, spec3.KIT_FIXED))
        if self.handle in ("black", "brass", "chrome", "steel"):
            k["metal"] = self.handle
        P.kit = k
        P.metal = k["metal"]
        return k

    def __exit__(self, *a):
        self.P.kit, self.P.metal = self.keep
        return False


import math

from . import build as B, core
from .param_layout import ParamSpec, focus_rule, shade
from .rooms import decor_on_tops, floor_plants, hanging_plants


def param_questions(room, attr, cand, qp: str, spec: ParamSpec) -> tuple[dict, dict]:
    from . import open_values as OV
    qs, keys = OV.questions(room, attr, cand, qp)
    sch = OV._schema(room)
    dfn = (sch.get("definitions") or {}).get(attr)
    scope = f" ({dfn.strip()})" if isinstance(dfn, str) and dfn.strip() else ""
    ct = OV._cand_text(cand)
    hx = OV.norm_hex(cand.get("hex"))
    asp = (cand.get("aspect") or "").strip()
    head = f" under the heading \"{asp}\"" if asp else ""
    room_txt = f" {spec.room_text}" if spec.room_text else ""
    lead = OV.user_lead(room, attr, cand, scope)
    for prm, (q, opts) in spec.questions.items():
        vals = [v for v in opts if not ((prm, v) in spec.needs_hex and hx is None)]
        if len(vals) < 2:
            continue
        qid = f"{qp}p:{prm}"
        if lead is None:
            ins = (f"A design for a {OV._h(room)} describes its {OV._h(attr)}{scope}{head} as: \"{ct}\"."
                   f"{room_txt} {q} If the description does not say, choose the option that fits it "
                   f"best.")
        else:
            ins = f"{lead}{room_txt} {q} If the user does not say, choose the option that fits what the user asks for best."
        qs[qid] = {"type": "choice",
                   "instructions": ins,
                   "criteria": {f"o{i}": opts[v] for i, v in enumerate(vals)}}
        keys[qid] = {f"o{i}": v for i, v in enumerate(vals)}
    return qs, keys


def param_override(cand, answers, keys, qp, spec: ParamSpec) -> tuple[dict, dict]:
    from . import open_values as OV
    hx = OV.norm_hex(cand.get("hex"))
    ch, probs, skipped = {}, {}, []
    for prm, (_q, opts) in spec.questions.items():
        qid = f"{qp}p:{prm}"
        if qid not in keys:
            left = [v for v in opts if not ((prm, v) in spec.needs_hex and hx is None)] or list(opts)
            ch[prm], probs[prm] = left[0], {left[0]: 1.0}
            skipped.append(prm)
            continue
        pr = answers[qid]["probabilities"]
        v, p = OV._argmax(pr, keys[qid])
        ch[prm] = v
        probs[prm] = {keys[qid][k]: round(float(pr.get(k, 0.0)), 4) for k in keys[qid]}
    ov = spec.finish(ch, probs, hx) if spec.finish else dict(ch)
    for prm in skipped:
        ov.pop(prm, None)
        if isinstance(ov.get("rank"), dict):
            ov["rank"].pop(prm, None)
    if hx:
        ov["hex"] = hx
    return ov, {k: [ch[k], probs[k][ch[k]]] for k in ch if k not in skipped}


def resolve_param(room, attr, cand, jev, tag: str = "ch2p", spec: ParamSpec | None = None) -> dict:
    from . import open_values as OV, params, realize
    realize.load_room3(room)
    spec = spec or params.get(room, attr)
    if spec is None:
        raise KeyError(f"{room}.{attr}: no parameter spec registered (params/{room}.py SPECS)")
    if not (cand.get("label") or "").strip():
        raise ValueError(f"{room}.{attr}: candidate without label")
    qp = "c0:"
    qs, keys = param_questions(room, attr, cand, qp, spec)
    from .. import jev as J
    J.validate_questions(qs)
    reply = jev.ask({"room": OV._h(room), "task": "choose renderer parameters for a free-text design value"}, qs, tag=tag)
    ans = reply.answers
    base, pb = OV._argmax(ans[qp + "base"]["probabilities"], keys[qp + "base"])
    ov, tr = param_override(cand, ans, keys, qp, spec)
    probs = ans[qp + "base"]["probabilities"]
    top3 = sorted(((keys[qp + "base"][k], round(float(v), 4)) for k, v in probs.items() if k in keys[qp + "base"]),
                  key=lambda t: -t[1])[:3]
    trace = {"attr": attr, "kind": OV._table(room, attr)[0], "base_p": round(pb, 4), "base_top3": top3,
             "params": tr, "hex": cand.get("hex"), "n_questions": len(qs), "n_requests_batch": 1,
             "cache": getattr(reply, "cache", None), **({"voice": cand["voice"]} if cand.get("voice") else {})}
    skipped = [p for p in spec.questions if f"{qp}p:{p}" not in keys]
    if skipped:
        trace["skipped"] = skipped
    return {"label": cand["label"].strip(), "base": base, "override": ov, "trace": trace}


def check_spec(spec: ParamSpec, values: dict, extra=()) -> list:
    out = []
    for k, vals in values.items():
        if k not in spec.questions:
            out.append(f"{k}: builder parameter not asked")
        elif tuple(spec.questions[k][1]) != tuple(vals):
            out.append(f"{k}: options {tuple(spec.questions[k][1])} != builder values {tuple(vals)}")
    out += [f"{k}: question without builder parameter" for k in spec.questions if k not in values and k not in extra]
    return out


DECOR_VALUES = {
    "art_n": ("0", "1", "3", "8"),
    "art_size": ("small", "medium", "large"),
    "art_kind": ("mosaic", "stripes", "mural", "diamond", "grid", "dots", "checker"),
    "art_frame": ("thin", "wood", "white", "gilded", "canvas"),
    "art_cols": ("hex", "room", "mono"),
    "plants": ("0", "2", "6"),
    "vases": ("none", "floor_tall", "floor_round", "table"),
    "top_n": ("0", "2", "5"),
    "top_kind": ("books", "candles", "vases", "ornaments", "plants", "mix"),
}
ART_W = {"small": 0.45, "medium": 0.8, "large": 1.5}
TOP_CATS = {"books": {"books": 1}, "candles": {"candle": 1}, "vases": {"vase": 1, "flowers": 1},
            "ornaments": {"sculpture": 1, "tabletop_decor": 1}, "plants": {"plant": 1},
            "mix": {"books": 1, "candle": 1, "vase": 1, "tabletop_decor": 1}}
GALLERY_KINDS = DECOR_VALUES["art_kind"]


def palettes(d):
    hx = d.get("hex")
    if d.get("art_cols") == "hex" and hx:
        return [[hx, shade(hx, 0.22), shade(hx, -0.2), "#efe8dc"], [shade(hx, -0.2), "#efe8dc", hx, shade(hx, 0.3)]]
    if d.get("art_cols") == "mono":
        return [["#151515", "#f3f1ec", "#8c8c8c", "#3a3a3a"], ["#f3f1ec", "#151515", "#5a5a5a", "#d0d0d0"]]
    return spec3.FIXED["art"]


def vase_mat(M, d):
    col = d.get("hex") or "#2e4a62"
    mats = (d.get("prefs") or {}).get("materials") or {}
    m = max(mats, key=mats.get) if mats else "ceramic"
    if m == "glass":
        return M.glass(col)
    if m == "metal":
        return {"rgb": B.rgb(col), "metal": 1.0, "rough": 0.3}
    if m == "stone":
        return M.paint(col, 0.85)
    if m == "wicker":
        return M.acg("acg:Wicker010A", 0.4)
    if m == "wood":
        return M.wood("mid")
    return M.ceramic(col)


def floor_vase_p(M, d, shape):
    p = core.Parts()
    p.mat("v", **vase_mat(M, d))
    if shape == "floor_round":
        p.sph([0, 0, 0.27], 0.27, "v", sc=(1, 1, 1), sm=True)
        p.cyl([0, 0, 0.56], 0.08, 0.1, "v", r2=0.1, n=20, sm=True)
    else:
        p.cyl([0, 0, 0.3], 0.17, 0.6, "v", r2=0.12, n=28, sm=True)
        p.sph([0, 0, 0.6], 0.13, "v", sc=(1, 1, 0.6), sm=True)
        p.cyl([0, 0, 0.74], 0.06, 0.16, "v", r2=0.08, n=20, sm=True)
    return p


def decor_param(R):
    P, M = R.P, R.M
    d = P.decor
    s0, s1 = getattr(R, "art_span3", (2.55, 5.05))
    aw, az = getattr(R, "art_wall3", 2), getattr(R, "art_z3", None) or 1.2
    n = int(d.get("art_n", "0"))
    pals = palettes(d)
    k0 = d.get("art_kind", "mosaic")
    kinds = [k0] + [k for k in GALLERY_KINDS if k != k0]
    frame = d.get("art_frame", "thin")
    zmax = R.H - 0.12
    span = s1 - s0
    put = []
    if n == 1:
        w = min(ART_W[d.get("art_size", "large")], span - 0.1)
        h = min(w / 1.5, zmax - az)
        put.append(((s0 + s1) / 2, w, h, 0))
    elif n in (2, 3):
        gap = 0.12
        w = min(ART_W[d.get("art_size", "medium")], (span - 0.1 - gap * (n - 1)) / n)
        h = min(w * 1.3, zmax - az)
        x0 = (s0 + s1) / 2 - (n * w + (n - 1) * gap) / 2 + w / 2
        put += [(x0 + i * (w + gap), w, h, i) for i in range(n)]
    elif n >= 4:
        cols = 4
        rows = math.ceil(n / cols)
        cw = span / cols
        rh = min(0.5 * {"small": 0.8, "medium": 1.0, "large": 1.2}[d.get("art_size", "medium")], (zmax - az) / rows)
        for i in range(n):
            r_, c_ = divmod(i, cols)
            w = cw * (0.72 if i % 3 else 0.84)
            h = rh * (0.78 if i % 2 else 0.9)
            put.append((s0 + cw * (c_ + 0.5), w, h, i, az + r_ * rh + (rh - h) / 2))
    for item in put:
        s, w, h, i = item[:4]
        z = item[4] if len(item) > 4 else az
        art = B.painting(M, w, h, frame, list(pals[i % len(pals)]), P.seed * 100 + i, kinds[i % len(kinds)] if n >= 4
                         else k0)
        R.put(R.proc_wall(art, "art", "painting", aw, s, z=z, gap=0.02, placement="wall_mounted"))
    v = d.get("vases", "none")
    if v in ("floor_tall", "floor_round"):
        for (x, y) in getattr(R, "vase_spots3", []) or [(2.3, R.D - 0.3)]:
            if R.put(R.proc(floor_vase_p(M, d, v), "floor_vase", "vase", x, y, 0.0)) is not None:
                break
    np_ = int(d.get("plants", "0"))
    if np_ >= 6:
        floor_plants(R, np_, big=True)
        hanging_plants(R, 3)
    elif np_ > 0:
        floor_plants(R, np_, big=False)
    nt = int(d.get("top_n", "0"))
    cats = dict(TOP_CATS.get(d.get("top_kind", "mix"), TOP_CATS["mix"]))
    if v == "table":
        cats["vase"] = cats.get("vase", 0) + 2
        nt = max(nt, 2)
    if nt > 0:
        P.decor_cats, P.n_decor = cats, nt
        decor_on_tops(R, nt)


DECOR_Q = {

    "focus": ("Which decorative item is this description mainly about?", {
        "art": "pictures, paintings, prints or photos on the walls", "vases": "vases", "plants": "plants",
        "objects": "small objects on tables (books, candles, bowls, ornaments, clocks)",
        "bare": "no decoration at all (bare walls and clear surfaces)",
        "other": "something else (colours, rugs, textiles)"}),
    "art_n": ("How many pictures, paintings or prints hang on the walls?", {
        "0": "none, the walls are bare", "1": "one large picture", "3": "two or three pictures",
        "8": "many pictures hung close together (a gallery wall)"}),
    "art_size": ("How large are the wall pictures?", {
        "small": "small, about 0.45 m wide", "medium": "medium, about 0.8 m wide",
        "large": "large, about 1.5 m wide"}),
    "art_kind": ("What do the wall pictures show?", {
        "mosaic": "an abstract patchwork of colour blocks", "stripes": "bold stripes or colour bands",
        "mural": "a simple landscape: sky, hills and a sun", "diamond": "a geometric pattern of diamonds",
        "grid": "fine lines on a plain ground (minimal line art)", "dots": "a pattern of dots and circles",
        "checker": "a checkerboard"}),
    "art_frame": ("What frames do the wall pictures have?", {
        "thin": "thin black frames", "wood": "wooden frames with a white mount",
        "white": "white frames with a white mount", "gilded": "ornate gilded frames",
        "canvas": "no frame (bare canvas)"}),
    "art_cols": ("Which colours do the wall pictures have?", {
        "hex": "mainly the colour of the description and its lighter and darker shades",
        "room": "a mix of muted colours: navy, ochre, cream and rust", "mono": "black, white and grey"}),
    "plants": ("How many plants are in the room?", {
        "0": "no plants", "2": "one or two potted plants", "6": "many large potted and hanging plants"}),
    "vases": ("Which vases are there?", {
        "none": "no vases", "floor_tall": "one tall floor vase", "floor_round": "one round, wide floor vase",
        "table": "two or three small vases on the furniture"}),
    "top_n": ("How many small objects (books, candles, bowls, clocks, ornaments) stand on the tables and chests?",
              {"0": "none, the surfaces are clear", "2": "one or two", "5": "many, four or more"}),
    "top_kind": ("What are those small objects mostly?", {
        "books": "books", "candles": "candles", "vases": "small vases and flowers",
        "ornaments": "small sculptures and ornaments", "plants": "small potted plants",
        "mix": "a mix of books, candles, vases and ornaments"}),
    "style": ("Which style do the decorative objects (vases, ornaments, plants in pots) have?",
              {k: k.replace("_", " ") for k in core.STYLES}),
    "material": ("Which material are the decorative objects mostly made of?", {k: k for k in core.MATERIALS}),
    "colour": ("Which colour are the decorative objects mostly?", {k: k.replace("_", " ") for k in core.COLOURS}),
}
DECOR_EXTRA = ("focus", "style", "material", "colour")
DECOR_FOCUS = {"art": ("art_n", "0", "1"), "vases": ("vases", "none", "floor_tall"), "plants": ("plants", "0", "2"),
               "objects": ("top_n", "0", "2")}
DECOR_CLEAR = {"bare": {"art_n": "0", "plants": "0", "vases": "none", "top_n": "0"}}


def decor_finish(ch, probs, hx):
    ov = dict({k: ch[k] for k in DECOR_VALUES}, param=True, focus=ch["focus"])
    focus_rule(ov, ch, probs, at_least=DECOR_FOCUS, clear=DECOR_CLEAR)
    ov["prefs"] = {"styles": probs["style"], "materials": probs["material"], "colours": probs["colour"]}
    if hx:
        ov["prefs"]["hex"] = hx
    return ov


DECOR_SPEC = ParamSpec(DECOR_Q, decor_finish, frozenset({("art_cols", "hex")}), "", "decor")
