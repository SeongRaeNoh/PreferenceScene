from __future__ import annotations

import copy

BASE_KINDS_COUNTS = "base_kinds_counts"
MODES = ("none", BASE_KINDS_COUNTS)
KEY = "keep"


def _spec(room, attr):
    from . import params
    return params.get(room, attr)


def mark(room: str, plan: dict, mode: str) -> dict:
    if mode not in MODES:
        raise ValueError(f"param_keep {mode!r} not in {MODES}")
    if mode == "none":
        return plan
    out = {}
    for a, v in plan.items():
        if isinstance(v, dict) and _spec(room, a) is not None:
            v = copy.deepcopy(v)
            v[KEY] = mode
        out[a] = v
    return out


def plan_keep(room: str, plan: dict) -> dict:
    out = {}
    for a, v in plan.items():
        if not isinstance(v, dict) or KEY not in v:
            continue
        m = v[KEY]
        if m not in MODES:
            raise ValueError(f"{room}.{a}: keep {m!r} not in {MODES}")
        if _spec(room, a) is None:
            raise ValueError(f"{room}.{a}: keep needs an attribute with a ParamSpec (params/{room}.py)")
        if m != "none":
            out[a] = m
    return out


def owned(room: str, attr: str, space) -> tuple:
    spec = _spec(room, attr)
    if spec is None:
        return ()
    ks = tuple(k for k in spec.questions if k in space.keys)
    return ks if len(ks) >= 2 else ()


def count_keys(space, base: dict, P=None) -> tuple:
    out = []
    for c in space.counts:
        if isinstance(c, str):
            out.append(c)
        elif len(c) == 2 or base.get(c[1]) in c[2]:
            out.append(c[0])
    return tuple(out)


def differs(space, key: str, base: dict, P, v) -> bool:
    for c in space.counts:
        if not isinstance(c, str) and c[0] == key and len(c) == 2:
            return bool(c[1](base, P, v))
    return True


def space_keys(P, space, base: dict | None = None) -> dict:
    keep = getattr(P, "param_keep", None) or {}
    if not any(m == BASE_KINDS_COUNTS for m in keep.values()):
        return {}
    counts = count_keys(space, base or {}, P) if base else tuple(c for c in space.counts if isinstance(c, str))
    out: dict = {}
    for a, m in keep.items():
        if m != BASE_KINDS_COUNTS:
            continue
        for k in owned(P.room, a, space):
            if k in space.kinds or k in counts:
                out[k] = out.get(k, ()) + (a,)
    return out


SPAN_BASE = "base"
SCHEMA = "schema"


def _table(room, attr):
    from . import spec3
    return spec3.SPEC[room][attr][1]


def keep(params, point, absent=None, same=None, when=None, when_param=None):
    def rule(base, ov):
        if when is not None and not when(ov):
            return ov, {}
        own, miss = point(base), (absent or point)(base)
        sig = same(base) if same else {}
        out, ch = copy.deepcopy(ov), {}
        for k in params:
            if k not in own or (when_param and k in when_param and not when_param[k](ov)):
                continue
            cur, new = (ov[k] if k in ov else miss.get(k)), own[k]
            if cur == new or any(cur in c and new in c for c in sig.get(k, ())):
                continue
            ch[k] = [ov.get(k), new]
            if new is None:
                out.pop(k, None)
            else:
                out[k] = new
        if not ch:
            return ov, {}
        if isinstance(out.get("rank"), dict):
            out["rank"] = {k: v for k, v in out["rank"].items() if k not in params}
        return out, ch
    return rule


def _kind(room, attr, extra=None):
    def point(base):
        k = _table(room, attr)[base]["kind"]
        return dict({"kind": k}, **((extra or {}).get(k) or {}))
    return point


DECOR_ABSENT = {"art_n": "0", "vases": "none", "plants": "0", "top_n": "0", "top_kind": "mix", "lib_items": "none"}
_D0 = {"art_n": "0", "vases": "none", "plants": "0", "top_n": "0"}
_JUNGLE = dict(_D0, plants="6", top_n="4", top_kind="plants")
DECOR_POINT = {
    "bedroom": {"Bare Surfaces": _D0, "Statement Art": dict(_D0, art_n="1", vases="floor_tall"),
                "Gallery Wall": dict(_D0, art_n="8"), "Indoor Jungle": _JUNGLE},
    "living_room": {"Bare Surfaces": _D0, "Statement Pieces": dict(_D0, art_n="1", vases="floor_tall"),
                    "Gallery Wall": dict(_D0, art_n="11"), "Indoor Jungle": _JUNGLE},
    "library": {"Books Only": dict(_D0, lib_items="none"), "Indoor Plants": dict(_D0, plants="6", lib_items="none"),
                "Clock, Trunk & Globe": dict(_D0, lib_items="vintage"),
                "Abstract Paintings": dict(_D0, art_n="4", lib_items="none"),
                "Classical Busts": dict(_D0, lib_items="busts")},
    "bathroom": {"Bare Surfaces": _D0},
}


DECOR_SCHEMA = {"bathroom": ("Potted Plants", "Framed Prints", "Woven Baskets", "Ceramic Vessels"),
                "living_room": ("Collector Shelves",)}
DECOR_SAME = {"vases": (frozenset({"floor_tall", "floor_round"}),)}


def _decor(room):
    params = ("art_n", "vases", "plants", "top_n", "top_kind", "lib_items")
    inner = keep(params, lambda b: DECOR_POINT[room][b], absent=lambda b: DECOR_ABSENT, same=lambda b: DECOR_SAME,
                 when=lambda ov: bool(ov.get("param")))

    def rule(base, ov):
        if not ov.get("param"):
            return ov, {}
        if base in DECOR_SCHEMA.get(room, ()):
            return {}, {"drawing": ["parametric", SCHEMA]}
        return inner(base, ov)
    return rule


def _gallery_display(base):
    from . import gallery3
    d = gallery3.DISP_DEFAULT[_table("gallery", "display_fixtures")[base]["kind"]]
    return {k: d[k] for k in ("kind", "n", "exhibit")}


def _gallery_decor(base):
    from . import gallery3
    d = gallery3.GDECOR_PRESET[_table("gallery", "decor_theme")[base]["theme"]]
    return {k: d[k] for k in ("plants", "sculptures", "antique", "screens", "objects")}


def _living_seat(base, ov):
    from . import living3 as L3
    if not any(k in ov for k in L3.SEAT_VALUES):
        return ov, {}
    own = dict(zip(L3.SEAT_KEYS, L3.SEAT_PRESET[_table("living_room", "seating_config")[base]["kind"]]))
    eff = {k: ov.get(k, d) for k, d in zip(L3.SEAT_KEYS, ("sofa", "none", "0", "0"))}
    fc = ov.get("focus") == "chairs"
    if fc:
        eff.update(main=own["main"], second=own["second"], poufs=own["poufs"],
                   chairs=eff["chairs"] if eff["chairs"] != "0" else "1")
    out, ch = copy.deepcopy(ov), {}
    for k in L3.SEAT_KEYS:
        if eff[k] != own[k]:
            ch[k] = [ov.get(k), own[k]]
        out[k] = own[k]
    if fc and own["chairs"] == "0":
        out.pop("focus")
        ch["focus"] = ["chairs", None]
    return (out, ch) if ch else (ov, {})


_GSEAT = {"none": {"kind": "none"}, "benches": {"kind": "benches", "n": "2"}, "lounge": {"kind": "lounge"}}
OUT_KEEP: dict = {
    ("bedroom", "storage_solution"): keep(("kind",), _kind("bedroom", "storage_solution")),
    ("dining_room", "storage_solution"): keep(("kind",), _kind("dining_room", "storage_solution")),
    ("dining_room", "table_setting"): keep(
        ("cloth", "places", "centre"),
        lambda b: {"bare": dict(cloth="none", places="none", centre="none"),
                   "cloth": dict(cloth="white", places="none", centre="none"),
                   "places": dict(cloth="none", places="all", centre="none"),
                   "flowers": dict(cloth="none", places="none", centre="flowers")}[
            _table("dining_room", "table_setting")[b]["kind"]],
        absent=lambda b: dict(cloth="none", places="none", centre="none"),
        same=lambda b: {"cloth": (frozenset({"white", "colour"}),)},
        when=lambda ov: any(k in ov for k in ("cloth", "places", "centre"))),
    ("gallery", "display_fixtures"): keep(
        ("kind", "n", "exhibit"), _gallery_display,
        same=lambda b: ({"exhibit": (frozenset({"sculptures", "vases", "mixed"}),)}
                        if _table("gallery", "display_fixtures")[b]["kind"] == "partitions" else {})),
    ("gallery", "seating_integration"): keep(
        ("kind", "n"), lambda b: _GSEAT[_table("gallery", "seating_integration")[b]["kind"]],
        absent=lambda b: {"kind": _table("gallery", "seating_integration")[b]["kind"], "n": "2"}),
    ("gallery", "decor_theme"): keep(("plants", "sculptures", "antique", "screens", "objects"), _gallery_decor,
                                     when=lambda ov: bool(ov.get("gp"))),
    ("kitchen", "upper_cabinets"): keep(
        ("kind", "span"), _kind("kitchen", "upper_cabinets",
                                {k: {"span": SPAN_BASE} for k in ("closed", "glass", "open")}),
        when_param={"span": lambda ov: "span" in ov}),
    ("kitchen", "dining_seating"): keep(
        ("kind", "n"), _kind("kitchen", "dining_seating", {"stools": {"n": "3"}, "table": {"n": "4"}})),

    ("waiting_room", "accessory_theme"): keep(
        ("kind", "n"), _kind("waiting_room", "accessory_theme", {"racks": {"n": "3"}, "sculpture": {"n": "1"},
                                                                 "tables": {"n": "4"}, "shelf": {"n": "1"}}),
        when_param={"n": lambda ov: "n" in ov and "place" in ov}),
    ("living_room", "seating_config"): _living_seat,
    ("bedroom", "decor_theme"): _decor("bedroom"),
    ("living_room", "decor_theme"): _decor("living_room"),
    ("library", "decor_theme"): _decor("library"),
    ("bathroom", "decor_theme"): _decor("bathroom"),
}


def out_override(room: str, attr: str, base: str, ov: dict) -> tuple[dict, dict]:
    ent = OUT_KEEP.get((room, attr))
    if ent is None:
        return ov, {}
    if isinstance(ent, tuple):
        ent = keep(*ent)
    return ent(base, ov)
