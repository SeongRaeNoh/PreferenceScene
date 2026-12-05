from __future__ import annotations

import json
import math
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .belief import NEG_INF, SIGMAS, Belief, ObsParams, confusion_matrix, logsumexp, observation_matrix
from .schema import Plan, Schema

POLICIES = ("greedy", "evoi", "ts")
N_CANDIDATES = 16
N_SAMPLES = 64


def obs_matrix(n: int, shown: int, obs: ObsParams, with_reject: bool, obs_model: str | None = None) -> np.ndarray:
    if obs_model == "confusion":
        return confusion_matrix(n, shown, obs)
    return observation_matrix(n, shown, obs, with_reject)


def bayes_value(marginals: Sequence[np.ndarray]) -> float:
    return float(sum(float(np.max(p)) for p in marginals))


MENTION_FORMAT = "e9_mention_v1"
MENTION_FIELDS = ("rho_plus", "rho_minus", "alpha", "reject_wrong", "reject_right", "hit_wrong", "false_approval")


@dataclass(frozen=True)
class MentionModel:
    rooms: Mapping[str, Mapping[str, ObsParams]]
    source: str = ""
    level: str = ""

    def params(self, schema: Schema) -> tuple[ObsParams, ...]:
        room = self.rooms[schema.room_type]
        return tuple(room[a.name] for a in schema.attributes)

    def record(self) -> dict[str, Any]:
        return {"source": self.source, "level": self.level}


def load_mention(path: str | Path) -> MentionModel:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if d.get("format") != MENTION_FORMAT:
        raise ValueError(f"{path}: format {d.get('format')!r}, expected {MENTION_FORMAT!r}")
    rooms = {room: {a: ObsParams(**{k: float(r[k]) for k in MENTION_FIELDS}) for a, r in attrs.items()}
             for room, attrs in d["rooms"].items()}
    return MentionModel(rooms, str(path), str(d.get("level", "")))


def _bshift_minus(t: np.ndarray, e: tuple[int, ...]) -> np.ndarray:
    if not any(e):
        return t
    r = np.full(t.shape, NEG_INF)
    r[(slice(None),) + tuple(slice(0, n - d) for n, d in zip(t.shape[1:], e))] = \
        t[(slice(None),) + tuple(slice(d, n) for n, d in zip(t.shape[1:], e))]
    return r


def _bshift_plus(t: np.ndarray, e: tuple[int, ...]) -> np.ndarray:
    if not any(e):
        return t
    r = np.full(t.shape, NEG_INF)
    r[(slice(None),) + tuple(slice(d, n) for n, d in zip(t.shape[1:], e))] = \
        t[(slice(None),) + tuple(slice(0, n - d) for n, d in zip(t.shape[1:], e))]
    return r


def batch_marginals(sizes: Sequence[int], unary: Sequence[np.ndarray], shown: Sequence[Plan],
                    final: np.ndarray) -> tuple[list[np.ndarray], np.ndarray]:
    M, k = len(sizes), len(shown)
    S = final.shape[0]
    grid = final.shape[1:]
    if grid != (M + 1,) * k:
        raise ValueError(f"final table grid {grid} does not match k = {k}, M = {M}")
    expand = (slice(None),) + (None,) * k
    groups, lses = [], []
    for a, n in enumerate(sizes):
        g: dict[tuple[int, ...], list[int]] = {}
        for v in range(n):
            g.setdefault(tuple(int(v == s[a]) for s in shown), []).append(v)
        gl = [(e, np.array(vs, dtype=np.int64)) for e, vs in g.items()]
        groups.append(gl)
        lses.append([logsumexp(unary[a][:, vs], axis=1) for _, vs in gl])
    a0 = np.full((S,) + grid, NEG_INF)
    a0[(slice(None),) + (0,) * k] = 0.0
    alpha = [a0]
    for a in range(M):
        acc = np.full(a0.shape, NEG_INF)
        for (e, _), l in zip(groups[a], lses[a]):
            acc = np.logaddexp(acc, l[expand] + _bshift_plus(alpha[a], e))
        alpha.append(acc)
    logz = logsumexp((alpha[M] + final).reshape(S, -1), axis=1)
    beta = final
    marg: list[np.ndarray] = [np.zeros(0)] * M
    for a in range(M - 1, -1, -1):
        p = np.zeros((S, sizes[a]))
        nb = np.full(a0.shape, NEG_INF)
        for (e, vs), l in zip(groups[a], lses[a]):
            sh = _bshift_minus(beta, e)
            s_ = logsumexp((alpha[a] + sh).reshape(S, -1), axis=1)
            with np.errstate(invalid="ignore"):
                p[:, vs] = np.exp(unary[a][:, vs] + (s_ - logz)[:, None])
            nb = np.logaddexp(nb, l[expand] + sh)
        marg[a] = np.nan_to_num(p, nan=0.0)
        beta = nb
    return marg, logz


@dataclass(frozen=True)
class ScoreModel:
    a: float = 1.0
    b: float = 9.0
    sigmas: tuple[float, ...] = SIGMAS

    def table(self, z: np.ndarray, M: int) -> np.ndarray:
        z = np.asarray(z, dtype=float)
        mu = self.a + self.b * np.arange(M + 1) / M
        comps = np.stack([-0.5 * ((z[:, None] - mu[None, :]) / s) ** 2 - math.log(s * math.sqrt(2 * math.pi))
                          for s in self.sigmas])
        return logsumexp(comps, axis=0) - math.log(len(self.sigmas))


@dataclass(frozen=True)
class Draws:
    G: np.ndarray
    u_obs: np.ndarray
    eps: np.ndarray
    u_sigma: np.ndarray


def draw(belief: Belief, n: int, rng: np.random.Generator) -> Draws:
    G = belief.dp().sample(n, rng)
    return Draws(G, rng.random((n, belief.M)), rng.standard_normal(n), rng.random(n))


def simulate_observations(draws: Draws, cand: Plan, sizes: Sequence[int], obs: ObsParams,
                          with_reject: bool = False, obs_model: str | None = None,
                          mention: Sequence[ObsParams] | None = None) -> np.ndarray:
    S = draws.G.shape[0]
    o = np.zeros((S, len(sizes)), dtype=np.int64)
    for a, n in enumerate(sizes):
        if mention is None:
            rows = obs_matrix(n, int(cand[a]), obs, with_reject, obs_model)[draws.G[:, a]]
        else:
            rows = confusion_matrix(n, int(cand[a]), mention[a])[draws.G[:, a]]
        c = np.cumsum(rows, axis=1)
        o[:, a] = np.minimum((c < draws.u_obs[:, a:a + 1] * c[:, -1:]).sum(axis=1), rows.shape[1] - 1)
    return o


def simulate_scores(draws: Draws, cand: Plan, M: int, score: ScoreModel) -> np.ndarray:
    m = (draws.G == np.asarray(cand)[None, :]).sum(axis=1)
    sig = np.asarray(score.sigmas, dtype=float)
    comp = np.minimum((draws.u_sigma * len(sig)).astype(np.int64), len(sig) - 1)
    return score.a + score.b * m / M + sig[comp] * draws.eps


def posterior_values(base: Belief, cand: Plan, o: np.ndarray | None, z: np.ndarray | None,
                     obs: ObsParams, score: ScoreModel, with_reject: bool = False,
                     obs_model: str | None = None) -> np.ndarray:
    S = (o if o is not None else z).shape[0]
    unary = []
    for a, n in enumerate(base.sizes):
        u = np.broadcast_to(base.unary[a], (S, n))
        if o is not None:
            P = obs_matrix(n, int(cand[a]), obs, with_reject, obs_model)
            with np.errstate(divide="ignore"):
                u = u + np.log(P[:, o[:, a]].T)
        unary.append(u)
    base_final = base.final_table()
    if z is not None:
        shown = list(base.shown) + [tuple(int(v) for v in cand)]
        f_new = score.table(z, base.M)
        final = base_final[None, ..., None] + f_new.reshape((S,) + (1,) * base.k + (base.M + 1,))
    else:
        shown = list(base.shown)
        final = np.broadcast_to(base_final, (S,) + base_final.shape).copy()
    marg, _ = batch_marginals(base.sizes, unary, shown, final)
    return np.sum([m.max(axis=1) for m in marg], axis=0)


@dataclass
class EvoiDecision:
    index: int
    plan: Plan
    values: list[float]
    se: list[float]
    value_now: float
    n_samples: int
    seconds: float
    extra: dict[str, Any] = field(default_factory=dict)

    def record(self, nd: int = 5) -> dict[str, Any]:
        return {"method": "evoi", "index": self.index, "plan": list(self.plan),
                "values": [round(v, nd) for v in self.values], "se": [round(v, nd) for v in self.se],
                "value_now": round(self.value_now, nd), "n_samples": self.n_samples,
                "seconds": round(self.seconds, 4), **self.extra}


def evoi_choose(belief: Belief, candidates: Sequence[Plan], *, obs: ObsParams, score: ScoreModel,
                rng: np.random.Generator, n_samples: int = N_SAMPLES, use_critique: bool = True,
                use_score: bool = True, posterior_base: Belief | None = None,
                with_reject: bool = False, obs_model: str | None = None,
                mention: Sequence[ObsParams] | None = None) -> EvoiDecision:
    if not candidates:
        raise ValueError("no candidates")
    if mention is not None and (obs_model != "confusion" or len(mention) != belief.M):
        raise ValueError("mention needs obs_model 'confusion' and one ObsParams per attribute")
    t0 = time.perf_counter()
    base = belief if posterior_base is None else posterior_base
    d = draw(belief, n_samples, rng)
    vals, ses = [], []
    for cand in candidates:
        o = simulate_observations(d, cand, belief.sizes, obs, with_reject, obs_model, mention) if use_critique else None
        z = simulate_scores(d, cand, belief.M, score) if use_score else None
        if o is None and z is None:
            v = np.full(n_samples, bayes_value(base.marginals()))
        else:
            v = posterior_values(base, cand, o, z, obs, score, with_reject, obs_model)
        vals.append(float(v.mean()))
        ses.append(float(v.std(ddof=1) / math.sqrt(n_samples)) if n_samples > 1 else 0.0)
    best = max(range(len(candidates)), key=lambda i: (vals[i], -i))
    return EvoiDecision(best, tuple(int(x) for x in candidates[best]), vals, ses,
                        bayes_value(belief.marginals()), n_samples, time.perf_counter() - t0)
