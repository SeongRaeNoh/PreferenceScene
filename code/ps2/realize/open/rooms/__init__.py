from __future__ import annotations

import importlib
import pkgutil
import re

ROOM_FIELDS = ("SPACE", "HOOK", "PRE_HOOK", "PROC_QUESTIONS")
SPACE_KEYS = {"fixed", "neutral_seats", "focal", "place"}
NAME_RE = re.compile(r"[a-z0-9_]+")
LOADED: dict = {}


class RegistryError(ValueError):
    pass


def room_modules() -> list[str]:
    return sorted(m.name for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_") and not m.ispkg)


def _check_space(room: str, sp, S) -> None:
    pool = {t for g in S.TYPE_GROUPS.values() for t in g}
    if not isinstance(sp, dict) or set(sp) != SPACE_KEYS:
        raise RegistryError(f"{room}.SPACE: keys must be {sorted(SPACE_KEYS)}, got {sorted(sp) if isinstance(sp, dict) else type(sp)}")
    for key, allowed in (("fixed", pool), ("neutral_seats", set(S.TYPE_GROUPS["seats"]))):
        for e in sp[key]:
            if not (isinstance(e, (tuple, list)) and len(e) == 2 and e[0] in allowed and isinstance(e[1], int)
                    and e[1] >= 1):
                raise RegistryError(f"{room}.SPACE[{key!r}]: bad entry {e!r} (pool type, count >= 1)")
    if sp["focal"] is not None and sp["focal"] not in pool:
        raise RegistryError(f"{room}.SPACE['focal']: {sp['focal']!r} is not a pool type")
    p = sp["place"]
    if not isinstance(p, S.Place):
        raise RegistryError(f"{room}.SPACE['place']: must be spec.Place")
    if (p.anchor not in S.ANCHORS or p.grouping not in S.GROUPINGS or p.facing not in S.FACINGS
            or p.spacing not in S.SPACINGS or not 0.0 <= float(p.along) <= 1.0 or p.k not in (1, 2, 3) or p.rank):
        raise RegistryError(f"{room}.SPACE['place']: value outside the spec vocabularies or rank not empty: {p}")


def _check_proc(room: str, pq, S) -> None:
    if not isinstance(pq, dict):
        raise RegistryError(f"{room}.PROC_QUESTIONS must be a dict")
    for attr, ent in pq.items():
        if attr not in S.OWNER[room]:
            raise RegistryError(f"{room}.PROC_QUESTIONS: {attr!r} is not an attribute of {room}")
        cls, _f = S.owner(room, attr)
        if "proc" not in S.CLASSES[cls]["owns"]:
            raise RegistryError(f"{room}.PROC_QUESTIONS[{attr!r}]: class {cls!r} does not own 'proc'")
        if not (isinstance(ent, dict) and set(ent) == {"category", "questions"} and isinstance(ent["category"], str)
                and ent["category"] and isinstance(ent["questions"], dict)):
            raise RegistryError(f"{room}.PROC_QUESTIONS[{attr!r}]: must be {{'category': str, 'questions': dict}}")
        for name, q in ent["questions"].items():
            ok = (NAME_RE.fullmatch(name) and isinstance(q, tuple) and len(q) == 3 and isinstance(q[0], str)
                  and q[0].strip() and isinstance(q[1], dict) and len(q[1]) >= 2
                  and all(isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in q[1].items())
                  and isinstance(q[2], str) and q[2].strip())
            if not ok:
                raise RegistryError(f"{room}.PROC_QUESTIONS[{attr!r}][{name!r}]: must be (question, {{value: text}} "
                                    "with >= 2 options, source)")


def register(room: str, mod) -> None:
    from .. import build, place, questions, spec as S
    if room not in S.OWNER:
        raise RegistryError(f"open/rooms/{room}.py: {room!r} is not a room of spec.OWNER")
    extra = [n for n in vars(mod) if n.isupper() and n not in ROOM_FIELDS and not n.startswith("_")]
    if not hasattr(mod, "SPACE"):
        raise RegistryError(f"open/rooms/{room}.py: SPACE is required")
    _check_space(room, mod.SPACE, S)
    hook, pre = getattr(mod, "HOOK", None), getattr(mod, "PRE_HOOK", None)
    for nm, h in (("HOOK", hook), ("PRE_HOOK", pre)):
        if h is not None and not callable(h):
            raise RegistryError(f"open/rooms/{room}.py: {nm} must be callable or None")
    pq = getattr(mod, "PROC_QUESTIONS", {})
    _check_proc(room, pq, S)
    place.ROOM_SPACES[room] = mod.SPACE
    for table, h in ((build.ROOM_HOOKS, hook), (build.ROOM_PRE_HOOKS, pre)):
        if h is None:
            table.pop(room, None)
        else:
            table[room] = h
    questions.PROC_QUESTIONS[room] = pq
    LOADED[room] = mod
    mod._registry_extra = extra


def ensure(room: str):
    if room in LOADED:
        return LOADED[room]
    if room not in room_modules():
        return None
    mod = importlib.import_module(f"{__name__}.{room}")
    register(room, mod)
    return mod


def load_all() -> dict:
    for name in room_modules():
        ensure(name)
    return dict(LOADED)
