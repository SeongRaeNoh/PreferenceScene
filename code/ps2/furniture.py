from __future__ import annotations

import collections
import functools
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

import numpy as np

from .belief import (CONTENT_QUESTION, FLOOR, MENTION_FALSE, MENTION_TRUE, REJECTS_CURRENT, floored, noul_probability,
                     room_article)
from .editor import THRESHOLD, statement_weight

TOKEN_TOPIC = {"wood_tone": "wood tone", "metal_finish": "metal finish", "ornament": "amount of decoration",
               "edge": "edge shape"}
ROOM_GROUP = "furniture in general"
SHARED_LABEL = {("fixtures", "kitchen"): "kitchen cabinets", ("fixtures", "bathroom"): "bathroom fixtures"}

GROUP_LABEL = {
    "art": ("wall art", "wall art"), "sconce": ("wall sconce", "wall sconces"), "roman": ("roman shade", "roman shades"),
    "sheer": ("sheer curtain", "sheer curtains"), "feature": ("feature wall", "feature wall"),
    "feature_slats": ("slatted feature wall", "slatted feature walls"), "feature_panels": ("wall panels", "wall panels"),
    "slat_wall": ("slatted wall", "slatted walls"), "hood": ("range hood", "range hoods"),
    "counter": ("lower kitchen cabinets", "lower kitchen cabinets"), "upper": ("upper kitchen cabinets", "upper kitchen cabinets"),
    "bar_counter": ("bar counter", "bar counters"), "storage": ("storage cabinet", "storage cabinets"),
    "pottery_shelf": ("pottery shelf", "pottery shelves"), "reception": ("reception desk", "reception desks"),
    "wall_shelves": ("wall shelves", "wall shelves"), "cubbies": ("cubby shelves", "cubby shelves"),
    "kids_table": ("kids' table", "kids' tables"), "kids_chair": ("kids' chair", "kids' chairs"),
    "pendant": ("pendant lamp", "pendant lamps"), "standing_lamp": ("standing lamp", "standing lamps"),
    "bookcase": ("bookcase", "bookcases"), "shelf": ("shelf", "shelves"), "bench": ("bench", "benches"),
}

FIRST_INSTR = ("Pick the option for the {topic} in this {room} that this person most likely wants. Use what the person "
               "says and what their background suggests.")
MENTION_Q = "Does `critique` say anything about the {topic} in the shown {room}?"
MENTION_CTX = ("The user was shown a {room} designed with the choices in `shown_plan` and the furniture details in "
               "`shown_style`, and wrote `critique` about it. The current {topic} is given in `current`. Answer yes "
               "if `critique` praises or criticises the {topic}, asks to keep or change it, names or describes the "
               "{topic} the user wants, or says in which direction it should change (for example 'too plain', 'too "
               "dark' or 'too boxy' when this refers to the {topic}). A remark about the furniture in general counts "
               "when it concerns the {aspect}. Answer no if `critique` talks only about other parts of the design, "
               "about other furniture, or about colours and materials that `shown_plan` lists.")
CONTENT_CTX = ("The user was shown a {room} designed with the choices in `shown_plan` and the furniture details in "
               "`shown_style`, and wrote `critique` about it. Assume that `critique` refers to the {topic}; the "
               "current option is given in `current`. If the user praises the current {topic} or wants to keep it, "
               "choose the current option. If the user names or describes the {topic} they want, choose that "
               "option. If the user complains in a way that points in a direction (for example 'too plain' or 'too "
               "dark'), choose the option that best fits the stated direction, judged by the option descriptions"
               "{order}. Choose `rejects_current` only when the user rejects the current {topic} and gives no hint "
               "of what they want instead.")
ORDER_CTX = ("; the options in `order` run from {a} to {b}, so a direction such as 'darker', 'more decorated' or "
             "'rounder' means an option further along `order` from the current one")
CONTENT_REJECT = "`critique` rejects the current {topic} and gives no hint of what the user wants instead."


def plural(word: str) -> str:
    if word.endswith(("s", "sh", "ch", "x")):
        return word + "es" if not word.endswith("s") else word
    if word.endswith("shelf"):
        return word[:-1] + "ves"
    return word + "s"


def group_label(base: str, n: int) -> str:
    if base in GROUP_LABEL:
        return GROUP_LABEL[base][1 if n > 1 else 0]
    w = base.replace("_", " ")
    return plural(w) if n > 1 else w


@dataclass(frozen=True)
class Item:
    key: str
    kind: str
    owner: str
    param: str
    spec: Any
    allowed: tuple
    group: str
    topic: str
    current: str | None = None

    def text(self, v: str) -> str:
        return f"{self.spec.label(v)}: {self.spec.desc(v)}"


def _proc_params(obj: Mapping[str, Any]) -> dict | None:
    pr = obj.get("proc")
    return pr.get("params") if isinstance(pr, dict) and isinstance(pr.get("params"), dict) else None


def scene_items(room: str, plan: Mapping[str, str], *, seed: int = 0, schema_version: str = "v3",
                proc_choices: Mapping[str, Any] | None = None, cats: Any = "all") -> tuple[list[Item], dict]:
    from .realize.proclib import api
    from .realize.proclib.core import tokens as T
    from .realize.realize import realize
    slots: list = []
    with api.forced_switches(cats):
        sc = realize(room, dict(plan), seed=seed, schema_version=schema_version,
                     proc_choices=dict(proc_choices) if proc_choices else None, proc_slots=slots)
    objs = {o["id"]: o for o in sc["objects"]}
    live = [(oid, cat, sl) for oid, cat, sl in slots if _proc_params(objs.get(oid, {})) is not None]
    items: list[Item] = []
    cats_present = sorted({cat for _, cat, _ in live}, key=list(api.CATS).index)

    used = []
    for cat in cats_present:
        for k, ps in api.load(cat).PARAMS.items():
            if ps.level == "room" and k not in used:
                used.append(k)
    tok_allowed = T.constrain_tokens(room, dict(plan))
    tok_now = ((sc.get("meta") or {}).get("proclib") or {}).get("tokens") or {}
    for k in T.TOKENS:
        if k in used and len(tok_allowed[k]) >= 2:
            items.append(Item(f"room/{k}", "token", "room", k, T.TOKENS[k], tuple(tok_allowed[k]), ROOM_GROUP,
                              f"{TOKEN_TOPIC[k]} of the furniture", tok_now.get(k)))

    for cat in cats_present:
        mod = api.load(cat)
        shared = tuple(getattr(mod, "SHARED", ()))
        if not shared:
            continue
        cslots = [sl for _, c, sl in live if c == cat]
        table = api.describe_room(cat, cslots)
        label = SHARED_LABEL.get((cat, room), api.CATS[cat][1].lower())
        for k in shared:
            if k not in table:
                continue
            allowed = tuple(table[k].get("allowed") or mod.PARAMS[k].values)
            seen = collections.Counter(_proc_params(objs[oid])[k] for oid, c, _ in live if c == cat
                                       and k in _proc_params(objs[oid]))
            cur = seen.most_common(1)[0][0] if seen else None
            if cur is not None and cur not in allowed:
                cur = mod.PARAMS[k].nearest(cur, allowed)
            items.append(Item(f"{cat}/{k}", "shared", cat, k, mod.PARAMS[k], allowed, label,
                              f"{k.replace('_', ' ')} of the {label}", cur))

    groups: dict[str, list] = collections.OrderedDict()
    for oid, cat, sl in live:
        groups.setdefault(sl.base, []).append((oid, cat, sl))
    for base, members in groups.items():
        cs = {c for _, c, _ in members}
        if len(cs) != 1:
            continue
        cat = cs.pop()
        if base in api.CATS and getattr(api.load(base), "SHARED", ()):
            continue
        mod = api.load(cat)
        shared = set(getattr(mod, "SHARED", ()))
        allowed_by_slot = [api.allowed_values(mod, sl) for _, _, sl in members]
        first = _proc_params(objs[members[0][0]])
        label = group_label(base, len(members))
        for k, ps in mod.PARAMS.items():
            if ps.level != "object" or k in shared:
                continue
            common = set(ps.values)
            for a in allowed_by_slot:
                common &= set(a[k])
            allowed = tuple(v for v in ps.values if v in common)
            if len(allowed) < 2:
                continue
            cur = first.get(k)
            if cur is not None and cur not in allowed:
                cur = ps.nearest(cur, allowed)
            items.append(Item(f"{base}/{k}", "group", base, k, ps, allowed, label,
                              f"{k.replace('_', ' ')} of the {label}", cur))
    return items, sc


@functools.lru_cache(maxsize=32)
def _catalogue(room: str, attrs: tuple, seed: int, schema_version: str, cats: Any) -> tuple:
    base = {a: vals[0] for a, vals in attrs}
    plans = [base] + [{**base, a: v} for a, vals in attrs for v in vals[1:]]
    out: dict[str, Item] = {}
    union: dict[str, set] = {}
    for p in plans:
        items, _ = scene_items(room, p, seed=seed, schema_version=schema_version, cats=cats)
        for it in items:
            out.setdefault(it.key, it)
            union.setdefault(it.key, set()).update(it.allowed)
    res = []
    for k, it in out.items():
        vals = tuple(v for v in it.spec.values if v in union[k])
        res.append(Item(it.key, it.kind, it.owner, it.param, it.spec, vals, it.group, it.topic, None))
    return tuple(res)


def catalogue(schema, *, seed: int = 0, schema_version: str = "v3", cats: Any = "all") -> list[Item]:
    attrs = tuple((a.name, tuple(a.values)) for a in schema.attributes)
    return list(_catalogue(schema.room_type, attrs, int(seed), schema_version, cats if cats == "all" else tuple(cats)))


def first_questions(items: Sequence[Item], room_label: str) -> dict[str, Any]:
    return {f"style:{it.key}": {"type": "choice", "instructions": FIRST_INSTR.format(topic=it.topic, room=room_label),
                                "criteria": {v: it.text(v) for v in it.allowed}} for it in items}


def parse_first(items: Sequence[Item], answers: Mapping[str, Any], floor: float = FLOOR) -> dict[str, np.ndarray]:
    return {it.key: floored(answers[f"style:{it.key}"].get("probabilities") or {}, it.allowed, floor) for it in items}


def first_ranking(items: Sequence[Item], probs: Mapping[str, np.ndarray]) -> dict[str, list[str]]:
    return {it.key: [it.allowed[i] for i in np.argsort(-np.asarray(probs[it.key], float), kind="stable")]
            for it in items if it.key in probs}


def shown_style(items: Sequence[Item]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for it in items:
        out.setdefault(it.group, {})[it.param.replace("_", " ") if it.kind != "token" else TOKEN_TOPIC[it.param]] = \
            it.spec.label(it.current) if it.current is not None else "unknown"
    return out


def round_questions(items: Sequence[Item], room_label: str) -> dict[str, Any]:
    qs: dict[str, Any] = {}
    for it in items:
        aspect = TOKEN_TOPIC[it.param] if it.kind == "token" else it.param.replace("_", " ")
        cur = it.text(it.current) if it.current is not None else "unknown"
        qs[f"ment:{it.key}"] = {
            "type": "noul",
            "instructions": {"question": MENTION_Q.format(topic=it.topic, room=room_label),
                             "context": room_article(MENTION_CTX, room_label).format(topic=it.topic, room=room_label,
                                                                                     aspect=aspect),
                             "current": cur},
            "criteria": {"true": MENTION_TRUE.format(attr=it.topic), "false": MENTION_FALSE.format(attr=it.topic)}}
    for it in items:
        order = ""
        ins: dict[str, Any] = {"question": CONTENT_QUESTION.format(attr=it.topic)}
        if it.spec.ordered:
            a, b = [s.strip() for s in it.spec.axis.split("->")]
            order = ORDER_CTX.format(a=a, b=b)
        ins["context"] = room_article(CONTENT_CTX, room_label).format(topic=it.topic, room=room_label, order=order)
        ins["current"] = it.spec.label(it.current) if it.current is not None else "unknown"
        if it.spec.ordered:
            ins["order"] = [it.spec.label(v) for v in it.allowed]
        crit: dict[str, Any] = {v: it.text(v) for v in it.allowed}
        crit[REJECTS_CURRENT] = CONTENT_REJECT.format(topic=it.topic)
        qs[f"crit:{it.key}"] = {"type": "choice", "instructions": ins, "criteria": crit}
    return qs


def with_style(state: Mapping[str, Any], items: Sequence[Item]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in state.items():
        if k == "critique":
            out["shown_style"] = shown_style(items)
        out[k] = v
    if "shown_style" not in out:
        out["shown_style"] = shown_style(items)
    return out


def parse_round(items: Sequence[Item], answers: Mapping[str, Any], floor: float = FLOOR
                ) -> dict[str, tuple[float, np.ndarray]]:
    return {it.key: (noul_probability(answers[f"ment:{it.key}"], floor),
                     floored(answers[f"crit:{it.key}"].get("probabilities") or {}, (*it.allowed, REJECTS_CURRENT),
                             floor)) for it in items}


class StyleVotes:

    def __init__(self) -> None:
        self.values: dict[str, tuple] = {}
        self.votes: dict[str, np.ndarray] = {}
        self.ranks: dict[str, list[int]] = {}
        self.specs: dict[str, Any] = {}

    def ensure(self, it: Item, ranked: Sequence[str] | None = None) -> None:
        if it.key in self.votes:
            return
        vals = tuple(it.spec.values)
        self.values[it.key], self.specs[it.key] = vals, it.spec
        self.votes[it.key] = np.zeros(len(vals))
        if ranked is not None:
            order = [vals.index(v) for v in ranked]
        else:
            order = [vals.index(it.current)] if it.current in vals else []
        self.ranks[it.key] = order + [i for i in range(len(vals)) if i not in order]

    def add(self, it: Item, mention: float, content: np.ndarray) -> None:
        vals = self.values[it.key]
        n = len(vals)
        full = np.zeros(n + 1)
        for i, v in enumerate(it.allowed):
            full[vals.index(v)] = float(content[i])
        full[n] = float(content[-1])
        s = vals.index(it.current) if it.current in vals else None
        w = statement_weight(mention, full, s if s is not None else -1)
        self.votes[it.key] += w * full[:n]
        if s is not None:
            self.votes[it.key][s] -= w * full[n]

    def decode(self, it: Item) -> str:
        vals, vt, rk = self.values[it.key], self.votes[it.key], self.ranks[it.key]
        i = int(np.argmax(vt))
        if vt[i] < THRESHOLD:
            i = next((v for v in rk if vt[v] > -THRESHOLD), rk[0])
        v = vals[i]
        if v in it.allowed:
            return v
        if it.spec.ordered:
            return it.spec.nearest(v, it.allowed)
        ok = [j for j in rk if vals[j] in it.allowed]
        return vals[next((j for j in ok if vt[j] > -THRESHOLD), ok[0])]


def choices(items: Sequence[Item], votes: StyleVotes) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for it in items:
        out.setdefault(it.owner, {})[it.param] = votes.decode(it)
    return out
