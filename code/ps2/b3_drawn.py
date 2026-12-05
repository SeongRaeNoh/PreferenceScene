from __future__ import annotations

import colorsys
import re
from typing import Any, Callable

SEP = "; "
WALLS = {0: "front", 1: "left", 2: "back", 3: "right"}


def words(x: Any) -> str:
    return re.sub(r"\s+", " ", str(x).replace("_", " ")).strip()


def norm_hex(h: Any) -> str | None:
    if not isinstance(h, str):
        return None
    s = h.strip().lower()
    if re.fullmatch(r"#?[0-9a-f]{6}", s):
        return s if s.startswith("#") else "#" + s
    return None


def rgb_hex(rgb: Any) -> str | None:
    try:
        return "#" + "".join(f"{int(round(max(0.0, min(1.0, float(c))) * 255)):02x}" for c in rgb[:3])
    except (TypeError, ValueError, IndexError):
        return None


def _hls_name(h: str) -> str:
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    hue, light, _ = colorsys.rgb_to_hls(r, g, b)
    chroma, deg = max(r, g, b) - min(r, g, b), hue * 360.0
    if chroma < 0.07:
        return ("white" if light >= 0.92 else "very light grey" if light >= 0.78 else "light grey" if light >= 0.58
                else "mid grey" if light >= 0.38 else "dark grey" if light >= 0.16 else "black")
    name = ("red" if deg < 15 or deg >= 345 else "orange" if deg < 45 else "yellow" if deg < 70 else "green"
            if deg < 160 else "teal" if deg < 195 else "blue" if deg < 255 else "purple" if deg < 290 else "pink")
    mod = "pale " if light >= 0.8 else "light " if light >= 0.65 else "dark " if light < 0.35 else ""
    return mod + name


class Sources:

    def __init__(self, colour_name: Callable | None = None, caption: Callable | None = None,
                 asset: Callable | None = None, material: Callable | None = None, option_text: Callable | None = None):
        self.colour_name = colour_name or _colour_name
        self.caption = caption or _caption
        self.asset = asset or _asset
        self.material = material or _material
        self.option_text = option_text or _option_text


def _colour_name(h: str) -> str:
    try:
        from .realize.open import colours
    except ImportError:
        return _hls_name(h)
    return colours.name(h)


def _catalog() -> dict:
    from .realize import core
    c = core.catalog()
    if "asset_by_uid" not in c:
        c["asset_by_uid"] = {a["uid"]: a for a in c["assets"]}
    return c


def _asset(uid: str) -> dict | None:
    return _catalog()["asset_by_uid"].get(uid) if isinstance(uid, str) else None


def _caption(uid: str) -> str | None:
    try:
        from .realize.open import retrieve
        f = getattr(retrieve, "caption", None)
        if f is not None:
            t = f(uid)
            if t:
                return str(t)
    except ImportError:
        pass
    a = _asset(uid) or {}
    return a.get("description_clean") or a.get("sk_name")


def _material(mid: str) -> dict | None:
    return _catalog()["mat_by_id"].get(mid) if isinstance(mid, str) else None


def _option_text(key: str, value: Any) -> str | None:
    try:
        from .realize.open import questions
    except ImportError:
        return None
    f = getattr(questions, "option_text", None)
    return f(key, value) if f is not None else None


def colour(src: Sources, h: Any) -> str:
    hx = norm_hex(h)
    return f"{src.colour_name(hx)} ({hx})" if hx else words(h)


def tags_text(m: dict, limit: int = 120) -> str:
    aid = str(m.get("asset_id") or "").lower()
    t = ", ".join(x for x in (m.get("tags") or []) if not re.fullmatch(r"[\d.]+", str(x)) and str(x).lower() != aid)
    return t[:limit].rsplit(",", 1)[0] if len(t) > limit else t


def material(src: Sources, sub: Any) -> str:
    if isinstance(sub, str):
        sub = {"acg": sub}
    if not isinstance(sub, dict):
        return words(sub)
    out = []
    if sub.get("acg"):
        m = src.material(sub["acg"]) or {}
        name = m.get("name") or words(str(sub["acg"]).split(":", 1)[-1])
        extra = [x for x in (tags_text(m), str(m.get("colour_desc") or "").strip()) if x]
        out.append(name + (f" ({'; '.join(extra)})" if extra else ""))
    for k in ("tint", "hex"):
        if norm_hex(sub.get(k)):
            out.append(("tinted " if out else "plain ") + colour(src, sub[k]))
    return ", ".join(out)


PLACE = {
    "anchor": lambda v: f"along the {WALLS.get(v, words(v))} wall" if v not in (None, "free", "centre", "center")
    else "free-standing in the room",
    "wall": lambda v: f"on the {WALLS.get(v, words(v))} wall",
    "position": lambda v: f"at the {words(v)} of the wall" if isinstance(v, str) else f"at {float(v):.0%} along the wall",
    "grouping": lambda v: f"in {v} groups" if isinstance(v, int) and v > 1 else "in one group" if v == 1 else
    f"grouped {words(v)}",
    "symmetry": lambda v: ("arranged symmetrically" if v is True or v == "symmetric" else
                           "arranged asymmetrically" if v is False or v == "asymmetric" else f"symmetry {words(v)}"),
    "spacing": lambda v: f"{words(v)} spacing" if isinstance(v, str) else f"{float(v):g} m apart",
    "facing": lambda v: f"facing the {words(v)}",
    "on": lambda v: f"on the {words(v)}",
}


def placed_params(attr: str, spec: dict, meta: dict | None) -> dict:
    out = dict(spec.get("place") or {})
    l3 = (meta or {}).get("layout3") or {}
    placed = ((l3.get("attrs") or {}).get(attr) or {}).get("placed") if "attrs" in l3 else None
    out.update({k: v for k, v in (placed or {}).items() if k in out or k in PLACE})
    return out


def place_words(src: Sources, params: dict) -> str:
    out = []
    for k, v in params.items():
        if v is None or k == "count":
            continue
        t = src.option_text(k, v)
        if t is None:
            f = PLACE.get(k)
            try:
                t = f(v) if f else f"{words(k)} {words(v)}"
            except (TypeError, ValueError):
                t = f"{words(k)} {words(v)}"
        out.append(str(t).strip().rstrip("."))
    return ", ".join(out)


def _plural(t: str, n: int) -> str:
    t = words(t)
    if n == 1:
        return t
    if t.endswith(("s", "x", "sh", "ch")):
        return t + "es"
    if t.endswith("y") and t[-2:-1] not in "aeiou":
        return t[:-1] + "ies"
    return t + "s"


def scene_objects(attr: str, obj: dict, scene: dict | None) -> list[dict] | None:
    if not scene or not isinstance(scene.get("objects"), list):
        return None
    objs = scene["objects"]
    uids = set(obj.get("uids") or ())
    if any("attr" in o for o in objs):
        return [o for o in objs if o.get("attr") == attr and (o.get("type") == obj.get("type") or o.get("asset") in uids)]
    return [o for o in objs if o.get("asset") in uids]


def proc_pieces(attr: str, obj: dict, meta: dict | None) -> list[dict]:
    pf = ((meta or {}).get("open") or {}).get("proc_furniture") or []
    return [p for p in pf if isinstance(p, dict) and p.get("attr") == attr and p.get("type") == obj.get("type")]


MAT_ROLE_WORDS = (("frame", "frame and legs"), ("top", "top"), ("front", "fronts"), ("upholstery", "upholstery"),
                  ("bedding", "bedding"))


def proc_object_words(src: Sources, obj: dict, pieces: list[dict], place: str) -> str:
    typ = obj.get("type") or "object"
    n = len(pieces)
    descs, seen = [], set()
    for p in pieces:
        key = (tuple(p.get("desc") or ()), str(p.get("mats")))
        if key in seen:
            continue
        seen.add(key)
        bits = []
        if p.get("desc"):
            bits.append("built with " + ", ".join(str(d) for d in p["desc"]))
        for role, w in MAT_ROLE_WORDS:
            m = (p.get("mats") or {}).get(role)
            if not isinstance(m, dict):
                continue
            if m.get("kind") == "glass":
                bits.append(f"{w} clear glass")
            elif m.get("kind") == "paint":
                bits.append(f"{w} painted {colour(src, m.get('hex'))}")
            elif m.get("acg"):
                bits.append(f"{w} {material(src, {'acg': m['acg'], 'tint': m.get('hex')})}")
        if isinstance(p.get("size"), (list, tuple)) and len(p["size"]) == 3:
            bits.append("about " + " x ".join(f"{float(v) * 100:.0f}" for v in p["size"]) + " cm")
        descs.append("; ".join(bits))
    out = f"{n} {_plural(typ, n)}"
    if descs:
        out += ": " + " / ".join(descs[:2])
    return out + (f", {place}" if place else "")


def object_words(src: Sources, attr: str, obj: dict, scene: dict | None, place: str,
                 meta: dict | None = None) -> str:
    pieces = proc_pieces(attr, obj, meta)
    if pieces:
        return proc_object_words(src, obj, pieces, place)
    placed = scene_objects(attr, obj, scene)
    n = len(placed) if placed is not None else int(obj.get("count") or len(obj.get("uids") or ()) or 1)
    typ = obj.get("type") or "object"
    if n == 0:
        return f"no {_plural(typ, 2)} placed (none fitted)"
    uids = [o.get("asset") for o in placed] if placed else list(obj.get("uids") or ())
    seen, descs = set(), []
    for u in uids:
        if u in seen or not isinstance(u, str):
            continue
        seen.add(u)
        a = src.asset(u) or {}
        bits = [b for b in (src.caption(u), colour(src, rgb_hex(a["mean_srgb"])) if a.get("mean_srgb") else None) if b]
        o = next((x for x in (placed or []) if x.get("asset") == u), None)
        if o and isinstance(o.get("size"), (list, tuple)) and len(o["size"]) == 3:
            bits.append("about " + " x ".join(f"{float(s) * 100:.0f}" for s in o["size"]) + " cm")
        if bits:
            descs.append(", ".join(bits))
    out = f"{n} {_plural(typ, n)}"
    if descs:
        out += ": " + " / ".join(descs[:3])
    if obj.get("surface"):
        out += f", surface {material(src, obj['surface'])}"
    return out + (f", {place}" if place else "")


TIME_WORDS = {"day": "shown in the daytime", "dusk": "shown at dusk", "night": "shown at night"}
LAMP_TYPES = ("ceiling_lamp", "wall_lamp", "table_lamp", "floor_lamp")
HIDDEN_WORDS = {"cove": "cove strips", "picture": "picture lights"}


def _lit_lamps(li: dict, scene: dict | None) -> list[str]:
    n: dict = {}
    if scene and scene.get("objects") is not None:
        for o in scene["objects"]:
            if o.get("type") in LAMP_TYPES:
                n[o["type"]] = n.get(o["type"], 0) + 1
    else:
        for f in li.get("fx") or li.get("fixtures") or []:
            if isinstance(f, dict) and f.get("type") in LAMP_TYPES and int(f.get("count") or 0) > 0:
                n[f["type"]] = n.get(f["type"], 0) + int(f["count"])
    return [f"{c} {_plural(t, c)}" for t, c in sorted(n.items(), key=lambda x: LAMP_TYPES.index(x[0]))]


def light_words(src: Sources, li: dict, scene: dict | None) -> str:
    lg = (scene or {}).get("lighting") or {}
    cct = lg.get("ceiling_cct_K", li.get("cct"))
    W = lg.get("ceiling_W", li.get("W"))
    lamps = lg.get("lamps_on", li.get("lamps"))
    win = (lg.get("window_W", 0) or 0) > 0 if "window_W" in lg else li.get("win", li.get("daylight"))
    parts = []
    if isinstance(cct, (int, float)):
        tone = "warm" if cct < 3300 else "neutral" if cct < 4800 else "cool"
        parts.append(f"light {cct:g} K ({tone})" + (f", {W:g} W" if isinstance(W, (int, float)) else ""))
    if li.get("time") in TIME_WORDS:
        parts.append(TIME_WORDS[li["time"]])
    fx = li.get("fx") or li.get("fixtures") or []
    fxs = []
    for f in fx:
        if isinstance(f, dict):
            n = 1 if f.get("count") is None else int(f["count"])
            if n > 0:
                fxs.append(f"{n} {_plural(f.get('type') or 'fixture', n)}")
        else:
            fxs.append(words(f))
    parts.append("fixtures: " + (", ".join(fxs) if fxs else "no extra fixtures"))
    if lamps is not None:
        lit = _lit_lamps(li, scene)
        parts.append(("lamps lit: " + (", ".join(lit) if lit else "no lamp in the room")) if lamps else "lamps off")
    hid = [HIDDEN_WORDS[h] for h in li.get("hidden") or [] if h in HIDDEN_WORDS]
    if hid:
        parts.append("hidden lights lit: " + ", ".join(hid))
    if win is not None:
        parts.append(f"daylight through the window {'on' if win else 'off'}")
    return SEP.join(parts)


def window_words(src: Sources, w: dict) -> str:
    bits = []
    for k in ("form", "kind", "cover"):
        if w.get(k):
            t = src.option_text(f"window_{k}", w[k])
            bits.append(str(t).rstrip(".") if t else words(w[k]))
    for k in ("fabric", "surface"):
        if w.get(k):
            bits.append(material(src, w[k]))
    for k in ("colour", "hex"):
        if norm_hex(w.get(k)):
            bits.append(colour(src, w[k]))
    for k, v in w.items():
        if k in ("form", "kind", "cover", "fabric", "surface", "colour", "hex") or v is None:
            continue
        bits.append(f"{words(k)} {'yes' if v is True else 'no' if v is False else words(v)}")
    return "window: " + ", ".join(bits) if bits else ""


def _finish_text(key: str, value: Any) -> str | None:
    try:
        from .realize import kit3
    except ImportError:
        return None
    opts = (getattr(kit3, "FINISH", {}) or {}).get(key)
    return (opts or {}).get(value) if isinstance(opts, dict) else None


def proc_words(src: Sources, proc: dict) -> str:
    out = []
    for k, v in proc.items():
        if v is None:
            continue
        if isinstance(v, dict) and ("acg" in v or "tint" in v or "hex" in v):
            out.append(f"{words(k)} {material(src, v)}")
        elif norm_hex(v):
            out.append(f"{words(k)} {colour(src, v)}")
        elif isinstance(v, (str, int, float, bool)):
            t = src.option_text(k, v) or (_finish_text(k, v) if isinstance(v, str) else None)
            out.append(f"{words(k)} {str(t).rstrip('.') if t else ('yes' if v is True else 'no' if v is False else words(v))}")
    return SEP.join(out)


SPEC_KEYS = ("objects", "surfaces", "colours", "light", "window", "place", "proc")


def drawn_text(room: str, attr: str, spec: Any, meta: dict | None = None, scene: dict | None = None,
               src: Sources | None = None) -> str:
    if not isinstance(spec, dict) or "base" in spec:
        raise TypeError(f"drawn_text needs an open spec dict without 'base' for {attr!r}, got {type(spec).__name__}")
    src = src or Sources()
    meta = meta if meta is not None else (scene or {}).get("meta") or {}
    params = placed_params(attr, spec, meta)
    place = place_words(src, params)
    out = []
    objs = [o for o in spec.get("objects") or [] if isinstance(o, dict)]
    for o in objs:
        out.append(object_words(src, attr, o, scene, place, meta))
    if place and not objs:
        out.append(f"placement: {place}")
    for field, sub in (spec.get("surfaces") or {}).items():
        out.append(f"{words(field)}: {material(src, sub)}")
    for field, h in (spec.get("colours") or {}).items():
        out.append(f"{words(field)} {colour(src, h)}")
    if isinstance(spec.get("light"), dict) and spec["light"]:
        out.append(light_words(src, spec["light"], scene))
    if isinstance(spec.get("window"), dict) and spec["window"]:
        out.append(window_words(src, spec["window"]))
    if isinstance(spec.get("proc"), dict) and spec["proc"]:
        out.append(proc_words(src, spec["proc"]))
    out = [s.strip() for s in out if s and s.strip()]
    if not out:
        return "Nothing of this component was drawn."
    return " ".join(s[:1].upper() + s[1:] + ("" if s.endswith(".") else ".") for s in out)
