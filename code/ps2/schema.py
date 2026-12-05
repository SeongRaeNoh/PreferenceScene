from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

Plan = tuple[int, ...]


def label(name: str) -> str:
    return name.replace("_", " ").strip()


@dataclass(frozen=True)
class Attribute:
    name: str
    values: tuple[str, ...]
    descriptions: tuple[str | None, ...] | None = None

    def __post_init__(self) -> None:
        if len(self.values) < 2:
            raise ValueError(f"attribute {self.name!r} needs at least 2 values")
        if len(set(self.values)) != len(self.values):
            raise ValueError(f"attribute {self.name!r} has duplicate values")
        if self.descriptions is not None and len(self.descriptions) != len(self.values):
            raise ValueError(f"attribute {self.name!r}: {len(self.descriptions)} descriptions "
                             f"for {len(self.values)} values")

    @property
    def label(self) -> str:
        return label(self.name)

    def description(self, i: int) -> str | None:
        return None if self.descriptions is None else self.descriptions[i]


@dataclass(frozen=True)
class Schema:
    room_type: str
    attributes: tuple[Attribute, ...]

    @classmethod
    def from_mapping(cls, room_type: str, attributes: Mapping[str, Sequence[str]],
                     descriptions: Mapping[str, Sequence[str | None]] | None = None) -> Schema:
        attrs = []
        for name, values in attributes.items():
            desc = None if descriptions is None or name not in descriptions else tuple(descriptions[name])
            attrs.append(Attribute(name, tuple(values), desc))
        return cls(room_type, tuple(attrs))

    @property
    def M(self) -> int:
        return len(self.attributes)

    @property
    def sizes(self) -> tuple[int, ...]:
        return tuple(len(a.values) for a in self.attributes)

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(a.name for a in self.attributes)

    @property
    def room_label(self) -> str:
        return label(self.room_type)

    def n_plans(self) -> int:
        return math.prod(self.sizes)

    def check(self, plan: Sequence[int]) -> None:
        if len(plan) != self.M or any(not 0 <= int(v) < n for v, n in zip(plan, self.sizes)):
            raise ValueError(f"plan {tuple(plan)} does not fit schema sizes {self.sizes}")

    def plan_dict(self, plan: Plan) -> dict[str, str]:
        self.check(plan)
        return {a.name: a.values[int(v)] for a, v in zip(self.attributes, plan)}

    def plan_labels(self, plan: Plan) -> dict[str, str]:
        self.check(plan)
        return {a.label: a.values[int(v)] for a, v in zip(self.attributes, plan)}

    def plan_from_dict(self, d: Mapping[str, str]) -> Plan:
        missing = [a.name for a in self.attributes if a.name not in d]
        if missing:
            raise KeyError(f"plan misses attributes {missing}")
        return tuple(a.values.index(d[a.name]) for a in self.attributes)


@dataclass(frozen=True)
class Task:
    instance_id: str
    schema: Schema
    query: str
    persona: Mapping[str, Any]


def schema_from_dict(room_type: str, schema: dict[str, Any]) -> Schema:
    desc = schema.get("descriptions") or {}
    return Schema.from_mapping(room_type, schema["attributes"],
                               {a: [(desc.get(a) or {}).get(v) for v in vs] for a, vs in schema["attributes"].items()}
                               if desc else None)

def amr(plan: Sequence[int], profile: Sequence[int]) -> float:
    if len(plan) != len(profile):
        raise ValueError("plan and profile lengths differ")
    return sum(int(a == b) for a, b in zip(plan, profile)) / len(profile)
