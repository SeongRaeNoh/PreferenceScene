from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import spec as S

MAX_Q = 40
MAIN = "main"
SIBLINGS_FILE = "count_siblings_v1.json"
OWN_TAIL = frozenset({"per_group", "time"})

ARRANGERS = ("seating", "arrangement")
N_SIBLINGS = 5


PROC_QUESTIONS: dict = {}
SCOPES = json.loads((Path(__file__).resolve().parents[2] / "b1_scopes.json").read_text())


def _h(s: str) -> str:
    return s.replace("_", " ")


def _plural(t: str) -> str:
    w = _h(t)
    if w in ("books", "flowers"):
        return w
    if w.endswith("ware") or w.endswith("decor"):
        return f"pieces of {w}"
    if w.endswith("shelf"):
        return w[:-1] + "ves"
    if w.endswith(("s", "sh", "ch", "x")):
        return w + "es"
    if w.endswith("y") and w[-2:-1] not in "aeiou":
        return w[:-1] + "ies"
    return w + "s"


def cand_text(cand: dict) -> str:
    look = (cand.get("look") or "").strip()
    return f"{cand['label'].strip()}: {look}" if look else cand["label"].strip()


def lead(room: str, attr: str, cand: dict) -> tuple[str, str]:
    from ...belief import indefinite
    sc = (SCOPES.get(room) or {}).get(attr)
    scope = f" ({sc.strip().rstrip('.')})" if isinstance(sc, str) and sc.strip() else ""
    v = cand.get("voice")
    if v is not None:
        if v not in S.VOICES:
            raise ValueError(f"{room}.{attr}: voice {v!r} not in {S.VOICES}")
        text = (cand.get("look") or "").strip() or cand["label"].strip()
        return (f"A user who was shown {indefinite(_h(room))} {_h(room)} wrote this about its {_h(attr)}{scope}: "
                f"\"{text}\".", "user")
    asp = (cand.get("aspect") or "").strip()
    head = f" under the heading \"{asp}\"" if asp else ""
    return (f"A design for {indefinite(_h(room))} {_h(room)} describes its {_h(attr)}{scope}{head} as: "
            f"\"{cand_text(cand)}\".", "description")


def _implied(cls: str) -> bool:
    return cls == "light"


def _count_opts(t: str, implied: bool = False) -> dict:
    p = _plural(t)
    return {"none": f"none: it names or implies no {p}" if implied else f"none: it names no {p}",
            "one": f"one {_h(t)}", "two": f"two {p}",
            "three_four": f"three or four {p}", "five_plus": f"five or more {p}",
            "some": f"some {p}, but it does not say how many"}


def _head(t: str) -> str:
    return t.split("_")[-1]


def _lex_siblings(cls: str, t: str) -> tuple[str, ...]:
    h = _head(t)
    return tuple(u for u in S.class_types(cls) if u != t and (_head(u) == h or u.replace("_", "").endswith(h)
                                                               or t.replace("_", "").endswith(_head(u))))


@lru_cache(maxsize=1)
def _sbert_table() -> dict:
    d = json.loads((Path(__file__).resolve().parent / "data" / SIBLINGS_FILE).read_text())
    tab = {t: tuple(u for u, _c in v[:N_SIBLINGS]) for t, v in d["siblings"].items()}
    if set(tab) != set(S.POOL_TYPES) or d["k"] < N_SIBLINGS:
        raise ValueError(f"{SIBLINGS_FILE}: types or k differ from spec.POOL_TYPES / N_SIBLINGS")
    return tab


def _siblings(cls: str, t: str) -> tuple[str, ...]:
    if _implied(cls):
        return _lex_siblings(cls, t)
    asked = set(S.class_types(cls))
    return tuple(u for u in _sbert_table()[t] if u in asked)


def count_question(room: str, attr: str, t: str, ld: str, subj: str) -> str:
    cls, _f = S.owner(room, attr)
    p = _plural(t)
    sib = _siblings(cls, t)
    sib_s = ""
    if sib:
        names = [_plural(u) for u in sib]
        lst = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        sib_s = f" Do not count here a piece that one of these types names better: {lst}."
    if _implied(cls):
        return (f"{ld} How many {p} does the {subj} name or imply for the {_h(attr)}?{sib_s} If the {subj} names {p} "
                f"without saying how many, choose some. If it names or implies no {p}, choose none.")
    return (f"{ld} How many {p} does the {subj} name for the {_h(attr)}?{sib_s} Count a piece only when the {subj} "
            f"names it as an object in the room; a word that gives only a shape, a material, a use or a part of "
            f"another object does not name one. If the {subj} names {p} without saying how many, choose some. If it "
            f"names no {p}, choose none.")


def _one(t: str) -> str:
    from ...belief import indefinite
    w = _h(t)
    if w in ("books", "flowers"):
        return w
    if w.endswith("ware") or w.endswith("decor"):
        return f"a piece of {w}"
    return f"{indefinite(w)} {w}"


OPTION_SETS = {
    "size": ("What size are the pieces it names?",
             {"small": "smaller than usual", "standard": "of usual size", "large": "larger than usual"},
             "ours; drawn as a factor on the pool's median size of the type (catalogue size columns)"),
    "alike": ("If it names several pieces of one kind, are they alike or different from each other?",
              {"same": "alike: one design repeated", "mixed": "different from each other, in size or design"},
              "ours"),
    "support": ("Where do the small objects it names stand?",
                {"table": "on tables", "shelf": "on shelves", "sill": "on the window sills", "counter": "on counters"},
                "catalogue placement 'onObject' split by the supports of the shells; ours"),
    "anchor": ("Where do the pieces it places stand?",
               {"wall_back": "against the back wall, opposite the entrance", "wall_left": "against the left wall",
                "wall_right": "against the right wall", "wall_window": "against the wall with the largest window",
                "center": "in the middle of the room, away from the walls"},
               "Holodeck (arXiv:2312.09067) global constraint edge / middle; the walls are the shell's"),
    "along": ("Where along that wall or across the room are they centred?",
              {"0.2": "towards the left end", "0.5": "in the centre", "0.8": "towards the right end"},
              "Holodeck (arXiv:2312.09067) position constraints; three bins ours"),
    "grouping": ("Do the pieces stand at the edge of the room or in the middle?",
                 {"edge": "at the edge of the room, each piece against a wall",
                  "middle": "in the middle of the room, gathered together"},
                 "Holodeck (arXiv:2312.09067) global constraint edge / middle"),
    "k": ("If the pieces are gathered in the middle, into how many separate clusters?", {"1": "1", "2": "2", "3": "3"},
          "ours (numbers only)"),


    "k_groups": ("Into how many separate groups does it arrange the pieces? A group is a set of pieces that stand "
                 "together, apart from the other groups.",
                 {"1": "one group, or the pieces are not grouped", "2": "two groups, or several groups without a number",
                  "3": "three or more groups"},
                 "ours (numbers of groups; the quantity field of Holodeck (arXiv:2312.09067))"),


    "per_group": ("How many pieces stand together in each group of the arrangement it describes (in the whole "
                  "arrangement, if it has one group)? Count the arranged pieces, such as seats, pictures or shelving "
                  "units, and not the tables or walls they stand at. A word for an amount, such as a pair, a few, "
                  "several, dozens, or a wall covered with pieces, gives a number. If it neither says nor implies a "
                  "number, choose the first option.",
                  {"unsaid": "it neither says nor implies how many", "one": "one piece", "two": "two pieces, a pair",
                   "three_four": "three or four pieces, a few", "five_nine": "five to nine pieces, several",
                   "ten_plus": "ten or more pieces, dozens, or so many that they cover most of a wall"},
                  "the per-object quantity of Holodeck (arXiv:2312.09067); bins spec.GROUP_SIZES (ours)"),
    "mix": ("Are the arranged pieces of one size, or of mixed sizes?",
            {"same": "of one size", "mixed": "of mixed sizes"},
            "the variance type same / varied of Holodeck (arXiv:2312.09067); asked of the arrangement class only"),
    "symmetry": ("Is the arrangement symmetric?",
                 {"yes": "symmetric, mirrored about a centre line", "no": "not symmetric"},
                 "Holodeck (arXiv:2312.09067) alignment constraint 'center aligned'"),
    "facing": ("Which way do the pieces face?",
               {"focal": "towards one focal point, such as a table, a screen or a view",
                "each_other": "towards each other", "wall": "towards a wall", "out": "outward, away from the centre"},
               "Holodeck (arXiv:2312.09067) rotation constraint 'face to'; ours"),
    "spacing": ("How far apart are the pieces?",
                {"tight": "close together", "normal": "at usual distances", "loose": "far apart, with open floor between"},
                "Holodeck (arXiv:2312.09067) distance constraints near / far"),
    "cct": ("What is the colour temperature of the electric light?",
            {"2700": "2700 K, the most yellow", "3000": "3000 K, yellowish", "3500": "3500 K, slightly yellowish",
             "4000": "4000 K, neither yellow nor blue", "5000": "5000 K, slightly bluish", "6500": "6500 K, bluish"},
            "ANSI C78.377 nominal CCTs (subset)"),
    "power": ("How bright is the electric light?", {"low": "dim", "mid": "moderate", "high": "bright"}, "ours"),
    "lamps": ("Are lamps lit?", {"yes": "yes, lamps are lit", "no": "no lamp is lit"}, "ours"),
    "daylight": ("How much daylight enters through the windows?",
                 {"low": "little or none", "mid": "some", "high": "much"}, "ours"),


    "time": ("At what time of day is the room shown? Choose dusk or night only when the words above name that time, "
             "such as evening, night, sunset, dusk or dawn, or imply it, such as darkness or a night sky outside the "
             "windows. Light from lamps or other fittings does not by itself imply a time. If the words name and "
             "imply no time, choose the first option.",
             {"day": "in the daytime, or the words name and imply no time of day",
              "dusk": "at dawn or dusk, when the sun is low and the daylight is fading",
              "night": "in the evening or at night, when it is dark outside"},
             "time of day: ProcTHOR (arXiv:2206.06994) skybox times midday, golden hour, blue hour; 'dawn, midday, dusk, "
             "night' of Proactive Agents for Multi-Turn Text-to-Image Generation (arXiv:2412.06771)"),
    "source": ("What gives the room most of its light?",
               {"daylight": "daylight from the windows",
                "electric": "electric light from lamps, ceiling fixtures, wall lights or hidden strips"},
               "the two kinds of lighting elements of ProcTHOR (arXiv:2206.06994), artificial lighting and skyboxes"),
    "form": ("What covers the windows?",
             {"none": "nothing covers the glass", "curtain": "fabric curtains or drapes that hang beside the glass",
              "blind": "blinds made of horizontal slats", "shade": "fabric shades that roll up or fold up",
              "shutter": "shutters: hinged panels with louvres"},
             "ours (common window-covering product types: curtains, blinds, shades, shutters)"),
    "opacity": ("How much light does the window covering let through?",
                {"sheer": "much: it is thin and translucent, so light shines through it",
                 "light": "some: an ordinary fabric or material that softens the light",
                 "blackout": "none: it blocks the light"},
                "ours"),
    "length": ("How long is the window covering?", {"sill": "down to the sill", "floor": "down to the floor"}, "ours"),
    "rise": ("If the window covering is a fabric shade, how does it go up?",
             {"fold": "it folds up into horizontal pleats", "roll": "it rolls up flat onto a roller at the top"},
             "ours (the two ways fabric shades are raised: folding and rolling)"),
    "cover": ("How is the wall surface finished?",
              {"paint": "painted", "material": "covered with a material such as wood, stone, brick, tile, plaster, "
                                               "concrete or wallpaper",
               "relief": "slats or strips that stand out from the wall, with gaps between them",
               "panels": "rectangular panels that stand out from the wall, framed, moulded or upholstered",
               "pattern": "a printed pattern", "image": "a picture, mural or photograph that covers the wall"},
              "ours; 'material' is drawn by ambientCG retrieval (Holodeck), 'pattern' by proclib patterns, 'image' "
              "from a retrieved pool painting's texture (SceneSmith's texture retrieval for thin coverings)"),
    "pattern": ("If the surface has a pattern, which pattern is closest?",
                {p: p.replace("_", " ") for p in S.PATTERNS},
                "proclib core/materials.PATTERN_KINDS minus builder-specific skins"),
    "rug": ("Does it name a rug or carpet on the floor?", {"yes": "yes", "no": "no"}, "ours"),

    "hidden_cove": ("Does light come from strips hidden in a recess of the ceiling or the walls, so that the light "
                    "source itself is not seen?", {"no": "no", "yes": "yes, from strips hidden in a recess"},
                    "ours (luminaire kind: cove lighting)"),
    "hidden_picture": ("Are there small lamps fixed to the wall and aimed at the pictures?",
                       {"no": "no", "yes": "yes, lamps aimed at the pictures"}, "ours (luminaire kind: picture light)"),
    "floor_cover": ("Is the floor one material, or is it laid in a pattern?",
                    {"material": "one material, such as wood, stone, tile, concrete or carpet, without a pattern of "
                                 "its own",
                     "pattern": "laid in a pattern of pieces or colours"},
                    "ours; 'pattern' is drawn by proclib patterns (proclib core/materials.PATTERN_KINDS), 'material' by "
                    "ambientCG retrieval over the 236 materials (Holodeck)"),
}


def _choice(qs, keys, qid, ins, opts: dict):
    items = list(opts.items())
    qs[qid] = {"type": "choice", "instructions": ins, "criteria": {f"o{i}": txt for i, (_v, txt) in enumerate(items)}}
    keys[qid] = {f"o{i}": v for i, (v, _t) in enumerate(items)}


def proc_entry(room: str, attr: str) -> dict | None:
    from . import rooms
    rooms.ensure(room)
    return (PROC_QUESTIONS.get(room) or {}).get(attr)


def option_set(room: str, attr: str, name: str) -> tuple:
    if name.startswith("proc:"):
        return proc_entry(room, attr)["questions"][name[5:]]
    if name == "k" and S.owner(room, attr)[0] in ARRANGERS:
        return OPTION_SETS["k_groups"]
    return OPTION_SETS[name]


def plan_of(room: str, attr: str) -> list[str]:
    cls, _f = S.owner(room, attr)
    c = S.CLASSES[cls]
    out = []
    if cls == "light":
        out += ["time", "source", "cct", "power", "lamps", "daylight"] + [f"count:{t}" for t in S.LAMP_TYPES] + \
            [f"hidden_{h}" for h in S.HIDDEN_LIGHTS]
    elif cls == "window":
        out += ["form", "opacity", "length", "rise"]
    elif cls in ("wall_finish",):
        out += ["cover", "pattern"]
    elif cls == "floor":
        out += ["floor_cover", "pattern", "rug"]
    elif "objects" in c["owns"]:
        types = S.class_types(cls)
        out += [f"count:{t}" for t in types] + ["size"]
        if any(S.is_furniture(t) for t in types):
            out += ["alike"]
        if any(t in S.TYPE_GROUPS["decor"] + S.TYPE_GROUPS["tabletop"] for t in types):
            out += ["support"]
    if c["place"]:
        out += ["anchor", "along", "grouping", "k", "symmetry", "facing", "spacing"]
        if cls in ARRANGERS:
            out += ["per_group"] + (["mix"] if cls == "arrangement" else [])
    pe = proc_entry(room, attr)
    if pe:
        out += [f"proc:{n}" for n in pe["questions"]]
    return out


def questions(room: str, attr: str, cand: dict, qp: str) -> tuple[dict, dict]:
    if not (cand.get("label") or "").strip():
        raise ValueError(f"{room}.{attr}: candidate without label")
    ld, subj = lead(room, attr, cand)
    tail = f" If the {subj} does not say, choose the option that fits it best."
    imp = _implied(S.owner(room, attr)[0])
    qs, keys = {}, {}
    for name in plan_of(room, attr):
        if name.startswith("count:"):
            t = name[6:]
            _choice(qs, keys, f"{qp}{name}", count_question(room, attr, t, ld, subj), _count_opts(t, imp))
        else:
            q, opts, _src = option_set(room, attr, name)

            _choice(qs, keys, f"{qp}{name}", f"{ld} {q}{'' if name in OWN_TAIL else tail}", opts)
    return qs, keys


def needs_main(room: str, attr: str, ch: dict) -> bool:
    cls, _f = S.owner(room, attr)
    if "objects" not in S.CLASSES[cls]["owns"]:
        return False
    cnt = ch.get("count") or {}
    return all(cnt.get(t, "none") == "none" for t in S.class_types(cls))


def main_question(room: str, attr: str, cand: dict, qp: str) -> tuple[dict, dict]:
    cls, _f = S.owner(room, attr)
    ld, subj = lead(room, attr, cand)
    ins = (f"{ld} Which type of object is the main piece of the {_h(attr)} that the {subj} describes? If the {subj} "
           f"does not say, choose the option that fits it best.")
    qs, keys = {}, {}
    _choice(qs, keys, f"{qp}{MAIN}", ins, {t: _one(t) for t in S.class_types(cls)})
    return qs, keys


def apply_main(ch: dict, tr: dict, answers: dict, keys: dict, qp: str) -> str:
    t, p = argmax(answers[f"{qp}{MAIN}"]["probabilities"], keys[f"{qp}{MAIN}"])
    ch["count"][t] = "one"
    tr[MAIN] = [t, round(p, 4)]
    return t


def argmax(probs: dict, keymap: dict):
    order = list(keymap)
    best = max(order, key=lambda k: (float(probs.get(k, 0.0)), -order.index(k)))
    return keymap[best], float(probs.get(best, 0.0))


def parse(room: str, attr: str, answers: dict, keys: dict, qp: str) -> tuple[dict, dict]:
    ch, tr = {"count": {}, "proc": {}}, {}
    for name in plan_of(room, attr):
        qid = f"{qp}{name}"
        v, p = argmax(answers[qid]["probabilities"], keys[qid])
        tr[name] = [v, round(p, 4)]
        if name.startswith("count:"):
            ch["count"][name[6:]] = v
        elif name.startswith("proc:"):
            ch["proc"][name[5:]] = v
        else:
            ch[name] = v
    return ch, tr


def batches(qs: dict, n: int = MAX_Q) -> list[dict]:
    ids = list(qs)
    return [{q: qs[q] for q in ids[s:s + n]} for s in range(0, len(ids), n)]
