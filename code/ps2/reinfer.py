from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from .belief import FLOOR
from .prior_v4 import PERSONA_FIELDS, direct_request, parse_direct, topic
from .schema import Plan, Task

TAG = "ps2.reinfer"
THRESHOLD = 0.5
INSTR = ("Pick the option for {topic} in this {room} that this person most likely wants. Use what the person asks for in the "
         "request, what they said about each design shown to them so far and the score they gave it (1 = worst, 10 = best), "
         "and what their background suggests.")
SILENCE = (" The person comments only on what stands out to them, so an option of a design that they do not mention is not "
           "necessarily one they like.")


def reinfer_request(task: Task, history: Sequence[tuple[Plan, str, int]], silence: bool = False, unanchored: bool = False
                    ) -> tuple[dict[str, Any], dict[str, Any]]:
    s = task.schema
    if not history:
        raise ValueError("re-inference needs at least one critique")
    _, qs = direct_request(task)
    for a in s.attributes:
        ins = INSTR.format(room=s.room_label, topic=topic(a.name)) + (SILENCE if silence else "")
        qs[a.name] = {"type": "choice", "instructions": ins,
                      "criteria": qs[a.name]["criteria"]}
    state = {"room_type": s.room_label, "request": task.query,
             "persona": {k: task.persona.get(k) for k in PERSONA_FIELDS},
             "designs_shown": [({"round": i + 1, "feedback": str(c), "score": int(sc)} if unanchored else
                                {"round": i + 1, "design": s.plan_labels(p), "feedback": str(c), "score": int(sc)})
                               for i, (p, c, sc) in enumerate(history)]}
    return state, qs


def parse_reinfer(task: Task, answers: Any, floor: float = FLOOR) -> list[np.ndarray]:
    return [np.exp(x) for x in parse_direct(task.schema, answers, floor)]


def switch_plan(plan: Sequence[int], votes: Sequence[np.ndarray], mention: Sequence[float], p: Sequence[np.ndarray],
                score: int, *, tau: float, max_score: int | None = None, tau_mentioned: float | None = None,
                tau_decided: float | None = None, named: Sequence[int | None] | None = None,
                keep: Sequence[set[int]] | None = None) -> tuple[Plan, dict[int, int]]:
    out, sw = list(int(v) for v in plan), {}
    for a, (v, p_a) in enumerate(zip(votes, p)):
        if named is not None and named[a] is not None and int(named[a]) == out[a]:
            continue
        v = np.asarray(v, float)
        if float(v.max()) >= THRESHOLD:
            if keep is not None and int(np.argmax(v)) == out[a] and out[a] in keep[a]:
                continue
            thr = tau_decided
        elif float(mention[a]) >= THRESHOLD:
            thr = tau_mentioned
        else:
            thr = tau if (max_score is None or int(score) <= max_score) else None
        if thr is None:
            continue
        allowed = np.flatnonzero(v > -THRESHOLD)
        if not len(allowed):
            continue
        p_a = np.asarray(p_a, float)
        t = int(allowed[np.argmax(p_a[allowed])])
        cur = out[a]
        if t != cur and p_a[t] - p_a[cur] > thr:
            out[a] = t
            sw[a] = t
    return tuple(out), sw


def reject_switch(plan: Sequence[int], votes: Sequence[np.ndarray], reading: Sequence[tuple[float, np.ndarray]], shown: Plan,
                  p: Sequence[np.ndarray], theta: float) -> tuple[Plan, dict[int, int]]:
    out, sw = list(int(v) for v in plan), {}
    for a, ((mu, pc), s) in enumerate(zip(reading, shown)):
        pc, s = np.asarray(pc, float), int(s)
        if float(mu) < THRESHOLD or int(np.argmax(pc)) != len(pc) - 1 or out[a] != s:
            continue
        p_a = np.asarray(p[a], float)
        if not p_a[s] < theta:
            continue
        v = np.asarray(votes[a], float)
        allowed = [i for i in np.flatnonzero(v > -THRESHOLD) if int(i) != s]
        if not allowed:
            continue
        t = int(allowed[int(np.argmax(p_a[allowed]))])
        out[a] = t
        sw[a] = t
    return tuple(out), sw


def named_values(reading: Sequence[tuple[float, np.ndarray]], shown: Plan) -> list[int | None]:
    from .editor import statement_weight
    out: list[int | None] = []
    for (mu, pc), s in zip(reading, shown):
        pc = np.asarray(pc, float)
        top = int(np.argmax(pc))
        ok = top < len(pc) - 1 and statement_weight(mu, pc, int(s)) >= THRESHOLD
        out.append(top if ok else None)
    return out


SEARCH_TAG = "ps2.search"
SEARCH_INSTR = ("This person was shown the designs above for their {room} and said what they think of each. Pick the next "
                "design that this person would like most. Use what the person asks for in the request, what they said about "
                "each design shown so far and the score they gave it (1 = worst, 10 = best), and what their background suggests.")


def search_candidates(plan: Sequence[int], votes: Sequence[np.ndarray], p: Sequence[np.ndarray], n: int) -> list[tuple[int, ...]]:
    base = tuple(int(v) for v in plan)
    alts = []
    for a, (v, p_a) in enumerate(zip(votes, p)):
        v = np.asarray(v, float)
        p_a = np.asarray(p_a, float)
        if float(v.max()) >= THRESHOLD:
            continue
        allowed = [i for i in np.flatnonzero(v > -THRESHOLD) if int(i) != base[a]]
        if not allowed:
            continue
        t = int(max(allowed, key=lambda i: (p_a[i], -i)))
        alts.append((float(p_a[t] / max(p_a[base[a]], 1e-9)), -a, a, t))
    alts.sort(reverse=True)
    out = [base]
    for _, _, a, t in alts[:max(0, n - 1)]:
        c = list(base)
        c[a] = t
        out.append(tuple(c))
    return out


def search_request(task: Task, history: Sequence[tuple[Plan, str, int]], candidates: Sequence[Plan]
                   ) -> tuple[dict[str, Any], dict[str, Any]]:
    state, _ = reinfer_request(task, history)
    s = task.schema
    crit = {f"d{i}": "; ".join(f"{topic(a)}: {v}" for a, v in s.plan_labels(c).items()) for i, c in enumerate(candidates)}
    return state, {"next": {"type": "choice", "instructions": SEARCH_INSTR.format(room=s.room_label), "criteria": crit}}


def search_pick(answers: Any, n: int) -> tuple[int, list[float]]:
    pr = (answers.get("next") or {}).get("probabilities") or {}
    ps = [float(pr.get(f"d{i}", 0.0)) for i in range(n)]
    best = max(range(n), key=lambda i: (ps[i], -i))
    return (best if ps[best] > ps[0] else 0), ps
