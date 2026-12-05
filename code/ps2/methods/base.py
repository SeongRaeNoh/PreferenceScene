from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Stats:
    llm_calls: int = 0
    llm_input_tokens: int = 0
    llm_output_tokens: int = 0
    jev_requests: int = 0
    jev_billed_requests: int = 0
    jev_input_tokens: int = 0
    seconds: float = 0.0
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class Method:

    name: str = "method"
    wants_images: bool = False

    def reset(self, public: dict[str, Any], schema: dict[str, Any], seed: int) -> None:
        raise NotImplementedError

    def propose(self, round_idx: int) -> dict[str, str]:
        raise NotImplementedError

    def observe(self, round_idx: int, plan: dict[str, str], critique: str, score: int) -> None:
        raise NotImplementedError

    def stats(self) -> Stats:
        raise NotImplementedError

    def trace(self) -> dict[str, Any]:
        return {}


def validate_plan(plan: dict[str, str], schema: dict[str, Any]) -> None:
    attrs = schema["attributes"]
    if set(plan) != set(attrs):
        raise ValueError(f"plan attributes {sorted(plan)} != schema attributes {sorted(attrs)}")
    for a, v in plan.items():
        if isinstance(v, dict):
            from ..realize.realize import value_ok
            if not value_ok(v, attrs[a]):
                raise ValueError(f"open value {v!r} of {a!r} is malformed or its base is not a schema value")
        elif v not in attrs[a]:
            raise ValueError(f"value {v!r} not in schema values of {a!r}")
