from __future__ import annotations

import heapq
import itertools
import math
import random
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .belief import DP, FLOOR, NEG_INF, Belief, entropy, noul_probability
from .jev import JevClient, JevReply
from .schema import Plan, Schema

BATCH = 16
CAP = 64

CoherenceFn = Callable[[list[Plan]], list[float]]


def _finite(x: float, nd: int = 6) -> float | None:
    return round(float(x), nd) if math.isfinite(x) else None


COH_QUESTION = ("Would a professional interior designer produce the complete combination of choices in "
                "`design` as one coherent {room} design?")
COH_TRUE = "Yes: the choices fit together as one coherent design for this room type."
COH_FALSE = "No: some choices clash with each other or do not suit this room type."


def coherence_request(schema: Schema, plans: Sequence[Plan]) -> tuple[dict[str, Any], dict[str, Any]]:
    state = {"room_type": schema.room_label}
    qs: dict[str, Any] = {}
    for i, p in enumerate(plans, 1):
        qs[f"coh{i:02d}"] = {
            "type": "noul",
            "instructions": {"question": COH_QUESTION.format(room=schema.room_label),
                             "design": schema.plan_labels(p)},
            "criteria": {"true": COH_TRUE, "false": COH_FALSE}}
    return state, qs


class JevCoherence:

    def __init__(self, client: JevClient, schema: Schema, memo: dict[Plan, float] | None = None,
                 floor: float = FLOOR, batch: int = BATCH):
        self.client, self.schema, self.floor, self.batch = client, schema, floor, batch
        self.memo: dict[Plan, float] = {} if memo is None else memo
        self.replies: list[JevReply] = []

    def __call__(self, plans: list[Plan]) -> list[float]:
        need = [p for p in dict.fromkeys(plans) if p not in self.memo]
        for s in range(0, len(need), self.batch):
            chunk = need[s:s + self.batch]
            state, qs = coherence_request(self.schema, chunk)
            r = self.client.ask(state, qs, tag="ps2.coh")
            for qid, p in zip(qs, chunk):
                self.memo[p] = noul_probability(r.answers[qid], self.floor)
            self.replies.append(r)
        return [self.memo[p] for p in plans]

    def drain(self) -> list[JevReply]:
        out, self.replies = self.replies, []
        return out


class PlanQueue:

    def __init__(self, belief: Belief, dp: DP, tie_seed: int | str | None = None):
        self.b, self.dp = belief, dp
        self._heap: list[tuple[Any, ...]] = []
        self._tie = itertools.count()
        self._rand = random.Random(tie_seed) if tie_seed is not None else None
        self.expansions = 0
        self.pushes = 0
        self._children = []
        for a in dp.order:
            inc, u = belief.increments(a), belief.unary[a]
            self._children.append([(v, tuple(int(x) for x in inc[v]), float(u[v]))
                                   for v in range(belief.sizes[a])])
        self._push(dp.h(0, dp.zero), 0, (), dp.zero, 0.0)

    def _push(self, f: float, depth: int, values: tuple[int, ...], m: tuple[int, ...], g: float) -> None:

        r = self._rand.random() if self._rand is not None else 0.0
        heapq.heappush(self._heap, (-f, -depth, r, next(self._tie), depth, values, m, g))
        self.pushes += 1

    def bound(self) -> float:
        return -self._heap[0][0] if self._heap else NEG_INF

    def pop_plan(self) -> tuple[Plan, float] | None:
        M = self.b.M
        while self._heap:
            negf, _, _, _, depth, values, m, g = heapq.heappop(self._heap)
            if depth == M:
                plan = [0] * M
                for i, v in enumerate(values):
                    plan[self.dp.order[i]] = v
                return tuple(plan), -negf
            self.expansions += 1
            nxt = self.dp.hmax[depth + 1]
            for v, e, uv in self._children[depth]:
                m2 = tuple(x + y for x, y in zip(m, e))
                g2 = g + uv
                f2 = g2 + float(nxt[m2])
                if f2 > NEG_INF:
                    self._push(f2, depth + 1, values + (v,), m2, g2)
        return None


@dataclass
class Evaluated:
    plan: Plan
    log_d: float
    log_c: float

    @property
    def full(self) -> float:
        return self.log_d + self.log_c


@dataclass
class SearchResult:
    plan: Plan
    best: Evaluated
    evaluated: list[Evaluated]
    proven: bool
    cap_bound: bool
    order: tuple[int, ...]
    bound_at_stop: float
    n_groups: int
    expansions: int
    pushes: int
    seconds: float
    selection: str = "best"
    mbr_plan: Plan | None = None
    n_best: int = 1

    def ranked(self) -> list[Evaluated]:
        return sorted(self.evaluated, key=lambda e: -e.full)

    def top(self, n: int | None = None) -> list[Evaluated]:
        return self.ranked()[: self.n_best if n is None else n]

    def stats(self, schema: Schema | None = None) -> dict[str, Any]:
        names = schema.names if schema is not None else None
        return {
            "method": "astar", "selection": self.selection, "n_best": self.n_best,
            "order": [names[a] for a in self.order] if names else list(self.order),
            "proven": self.proven, "cap_bound": self.cap_bound, "n_evaluated": len(self.evaluated),
            "n_groups": self.n_groups, "expansions": self.expansions, "pushes": self.pushes,
            "best_plan": list(self.best.plan), "best_full": _finite(self.best.full),
            "best_log_d": _finite(self.best.log_d), "best_log_c": _finite(self.best.log_c),
            "bound_at_stop": _finite(self.bound_at_stop), "seconds": round(self.seconds, 4),
            "mbr_plan": list(self.mbr_plan) if self.mbr_plan is not None else None,
            "evaluated": [{"plan": list(e.plan), "log_d": _finite(e.log_d), "log_c": _finite(e.log_c)}
                          for e in self.evaluated]}


def entropy_order(marginals: Sequence[np.ndarray]) -> tuple[int, ...]:
    h = [entropy(p) for p in marginals]
    return tuple(sorted(range(len(h)), key=lambda a: (-round(h[a], 12), a)))


def astar_search(belief: Belief, coherence: CoherenceFn | None, *, batch: int = BATCH, cap: int = CAP,
                 warm: Plan | None = None, order: Sequence[int] | None = None, n_best: int = 1,
                 tie_seed: int | str | None = None) -> SearchResult:
    if n_best < 1:
        raise ValueError("n_best must be >= 1")
    t0 = time.perf_counter()
    dp = belief.dp(order)
    q = PlanQueue(belief, dp, tie_seed)
    evaluated: dict[Plan, Evaluated] = {}
    best: Evaluated | None = None
    n_groups = 0

    if coherence is None:
        out = []
        while len(out) < n_best and (popped := q.pop_plan()) is not None:
            out.append(Evaluated(popped[0], popped[1], 0.0))
        return SearchResult(out[0].plan, out[0], out, True, False, dp.order, q.bound(), 0, q.expansions,
                            q.pushes, time.perf_counter() - t0, n_best=n_best)

    fulls: list[float] = []

    def threshold() -> float:
        return fulls[n_best - 1] if len(fulls) >= n_best else NEG_INF

    def score_group(plans: list[tuple[Plan, float]]) -> None:
        nonlocal best, n_groups
        cs = coherence([p for p, _ in plans])
        n_groups += 1
        for (p, ld), c in zip(plans, cs):
            ev = Evaluated(p, ld, math.log(c))
            evaluated[p] = ev
            fulls.append(ev.full)
            if best is None or ev.full > best.full:
                best = ev
        fulls.sort(reverse=True)

    if warm is not None:
        warm = tuple(int(v) for v in warm)
        score_group([(warm, belief.log_d(warm))])

    proven = cap_bound = False
    while True:
        bound = q.bound()
        if bound == NEG_INF or threshold() >= bound:
            proven = True
            break
        if len(evaluated) >= cap:
            cap_bound = True
            break
        room = min(batch, cap - len(evaluated))
        group: list[tuple[Plan, float]] = []
        t_before = threshold()
        while len(group) < room:
            if t_before >= q.bound():
                break
            popped = q.pop_plan()
            if popped is None:
                break
            if popped[0] not in evaluated:
                group.append(popped)
        if group:
            score_group(group)
    assert best is not None
    return SearchResult(best.plan, best, list(evaluated.values()), proven, cap_bound, dp.order, q.bound(),
                        n_groups, q.expansions, q.pushes, time.perf_counter() - t0, n_best=n_best)


def mbr_select(evaluated: Sequence[Evaluated], sizes: Sequence[int]) -> Plan:
    full = np.array([e.full for e in evaluated], dtype=float)
    w = np.exp(full - full.max())
    w /= w.sum()
    q = [np.zeros(n) for n in sizes]
    for wi, e in zip(w, evaluated):
        for a, v in enumerate(e.plan):
            q[a][v] += wi
    util = [sum(q[a][v] for a, v in enumerate(e.plan)) for e in evaluated]
    best = max(range(len(evaluated)), key=lambda i: (round(util[i], 12), full[i], -i))
    return evaluated[best].plan
