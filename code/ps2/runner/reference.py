from __future__ import annotations

from collections import Counter
from typing import Any

from .. import bench
from ..methods.base import Method, Stats


def room_modes(room: str, version: str | None = None) -> dict[str, str]:
    schema = bench.load_schema(room, version=version)
    counts: dict[str, Counter] = {a: Counter() for a in schema["attributes"]}
    for p in bench.load_profiles(room, version=version):
        for a, v in p["attributes"].items():
            counts[a][v] += 1
    out = {}
    for a, values in schema["attributes"].items():
        best = max(counts[a].values()) if counts[a] else 0
        out[a] = next(v for v in values if counts[a][v] == best) if best else values[0]
    return out


class ConstantPlan(Method):
    name = "constant_plan"

    def __init__(self, K: int = 3, profiles: str = "all"):
        if profiles != "all":
            raise ValueError("constant_plan: only profiles='all' (the room's 8 profiles, in-sample) is defined")
        self.K, self.profiles = int(K), profiles
        self._plan: dict[str, str] | None = None
        self._version: str | None = None

    def reset(self, public: dict[str, Any], schema: dict[str, Any], seed: int) -> None:
        self._version = schema.get("version")
        self._plan = room_modes(public["room_type"], self._version)

    def propose(self, round_idx: int) -> dict[str, str]:
        if self._plan is None:
            raise RuntimeError("reset() first")
        if not 1 <= int(round_idx) <= self.K + 1:
            raise ValueError(f"round {round_idx} outside 1..{self.K + 1}")
        return dict(self._plan)

    def observe(self, round_idx: int, plan: dict[str, str], critique: str, score: int) -> None:
        return None

    def stats(self) -> Stats:
        return Stats()

    def trace(self) -> dict[str, Any]:
        return {"method": self.name, "reference": "room modes over all profiles (in-sample)",
                "bench_version": self._version, "plan": self._plan}
