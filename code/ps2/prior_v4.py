from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

import numpy as np

from .belief import FLOOR, floored
from .schema import Schema, Task

DIRECT_INSTR = ("Pick the option for {topic} in this {room} that this person most likely wants. Use what the person says and what "
                "their background suggests.")
PERSONA_FIELDS = ("occupation", "age", "lifestyle", "personality_traits", "living_situation", "desires", "dislikes")
_TOPIC = {"primary color palette": "colour palette", "color palette": "colour palette", "dominant color palette": "colour palette",
          "mood and atmosphere": "mood", "decoration and accessories": "decoration and accessories", "style": "design style"}
TAG = "ps2.prior_v4"


def topic(attr: str) -> str:
    t = attr.replace("_", " ")
    return _TOPIC.get(t, t)


def slug(v: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", v.lower()).strip("_")


def direct_request(task: Task) -> tuple[dict[str, Any], dict[str, Any]]:
    s = task.schema
    state = {"room_type": s.room_label, "request": task.query, "persona": {k: task.persona.get(k) for k in PERSONA_FIELDS}}
    qs: dict[str, Any] = {}
    for a in s.attributes:
        crit = {}
        for i, v in enumerate(a.values):
            d = a.description(i)
            crit[slug(v)] = f"{v.replace('_', ' ')}: {d}" if d else v.replace("_", " ")
        if len(crit) != len(a.values):
            raise ValueError(f"attribute {a.name!r}: two values have the same slug")
        qs[a.name] = {"type": "choice", "instructions": DIRECT_INSTR.format(room=s.room_label, topic=topic(a.name)), "criteria": crit}
    return state, qs


def parse_direct(schema: Schema, answers: Mapping[str, Any], floor: float = FLOOR) -> list[np.ndarray]:
    return [np.log(floored(answers[a.name].get("probabilities") or {}, [slug(v) for v in a.values], floor)) for a in schema.attributes]


def direct_logpi(task: Task, client: Any, floor: float = FLOOR) -> tuple[list[np.ndarray], Any]:
    state, qs = direct_request(task)
    r = client.ask(state, qs, tag=TAG)
    return parse_direct(task.schema, r.answers, floor), r
