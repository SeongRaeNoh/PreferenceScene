from __future__ import annotations

import hashlib
import math
import time
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from typing import Any, Protocol

import numpy as np

from .belief import (CRIT_QUESTIONS, FLOOR, OBS_MODELS, REJECT_MODELS, SIGMAS, Belief, CritiqueEvidence, Evidence,
                     ObsParams, critique_keys, critique_request, critique_request_render, critique_request_two_stage,
                     entropy, greedy_plan, parse_critique, parse_critique_render, parse_critique_two_stage,
                     parse_perception, parse_prior, perception_request, prior_request, temper)
from .belief import (STATED_MODES, STATED_WORDINGS, calibrate_stated, parse_stated, stated_prior,
                     stated_request)
from .jev import JevClient, JevReply, summarize_records
from .policy import N_CANDIDATES, N_SAMPLES, POLICIES, ScoreModel, bayes_value, evoi_choose
from .schema import Plan, Task
from .search import BATCH, CAP, JevCoherence, SearchResult, astar_search, entropy_order, mbr_select


@dataclass(frozen=True)
class MethodConfig:
    name: str = "full"
    K: int = 3
    critique: bool = True
    score: bool = True
    coherence: bool = True
    memory: bool = True
    feedback: bool = True
    decode: str = "astar"
    select: str = "best"
    prior: str = "jev"
    batch: int = BATCH
    cap: int = CAP
    floor: float = FLOOR
    sigmas: tuple[float, ...] = SIGMAS

    obs_model: str = "flat"

    rho_plus: float = 0.5
    rho_minus: float = 0.5
    alpha: float = 1.0
    reject_wrong: float = 0.0
    reject_right: float = 0.0
    hit_wrong: float = 0.0
    false_approval: float = 0.0
    crit_question: str = "auto"
    crit_persona: bool = False
    percept: bool = True
    crit_replacement: bool = False

    tau: float = 1.0
    score_a: float = 1.0
    score_b: float = 9.0
    policy: str = "greedy"
    n_candidates: int = N_CANDIDATES
    n_samples: int = N_SAMPLES
    tie_break: str = "random"
    seed: int = 0
    locality: bool = False


    prior_stated: str = "off"
    stated_wording: str = "options"
    stated_beta: float = 1.0
    unstated_beta: float = 0.0
    stated_threshold: float = 0.5
    stated_calib: tuple[float, float] = (0.0, 1.0)


    unstated_source: str = "jev"
    unstated_cache: str = ""
    unstated_reader: str = "d3-turbo"

    def __post_init__(self) -> None:
        object.__setattr__(self, "stated_calib", tuple(float(c) for c in self.stated_calib))
        if self.prior_stated not in STATED_MODES or self.stated_wording not in STATED_WORDINGS:
            raise ValueError(f"bad stated-prior mode or wording in {self}")
        if self.unstated_source not in ("jev", "cache", "cond"):
            raise ValueError(f"unstated_source {self.unstated_source!r} not in ('jev', 'cache', 'cond')")
        if self.unstated_source == "cond" and (self.prior_stated == "off" or not self.unstated_cache):
            raise ValueError("unstated_source='cond' needs prior_stated 'mix' or 'hard' and unstated_cache=<style table>")
        if self.unstated_source == "cache" and (self.prior_stated == "off" or not self.unstated_cache):
            raise ValueError("unstated_source='cache' needs prior_stated 'mix' or 'hard' and unstated_cache=<path>")
        if self.prior_stated != "off":
            if self.prior != "jev":
                raise ValueError("prior_stated needs prior='jev'")
            if not all(math.isfinite(b) and b >= 0 for b in (self.stated_beta, self.unstated_beta)) \
                    or not 0 < self.stated_threshold < 1 or len(self.stated_calib) != 2 \
                    or not all(math.isfinite(c) for c in self.stated_calib):
                raise ValueError(f"bad stated-prior parameters in {self}")
        if self.decode not in ("astar", "greedy") or self.select not in ("best", "mbr") \
                or self.prior not in ("jev", "uniform") or self.obs_model not in OBS_MODELS \
                or self.policy not in POLICIES or self.tie_break not in ("random", "index") \
                or self.crit_question not in ("auto", *CRIT_QUESTIONS):
            raise ValueError(f"bad config {self}")
        if self.crit_persona and self.question not in ("two_stage", "render"):
            raise ValueError("crit_persona needs the two-stage or the render critique question")
        if self.crit_replacement and self.question != "render":
            raise ValueError("crit_replacement needs the render critique question")
        if self.question == "render" and self.percept and self.obs_model == "flat":
            raise ValueError("percept needs an explicit observation model (the flat model has no shown value)")
        self.obs
        if not self.tau > 0 or not self.sigmas or min(self.sigmas) <= 0:
            raise ValueError(f"bad temperature or sigmas in {self}")
        if self.policy == "ts" and (self.decode != "astar" or not self.feedback or self.n_candidates < 1):
            raise ValueError("policy 'ts' needs decode='astar', feedback and n_candidates >= 1")
        if self.policy == "evoi" and (self.obs_model == "flat" or self.decode != "astar"
                                      or not self.feedback or self.n_candidates < 1 or self.n_samples < 2):
            raise ValueError("policy 'evoi' needs obs_model 'explicit', 'explicit_reject', 'two_stage' or 'confusion', "
                             "decode='astar', feedback, n_candidates >= 1 and n_samples >= 2")

    @property
    def obs(self) -> ObsParams:
        return ObsParams(self.rho_plus, self.rho_minus, self.alpha, self.reject_wrong, self.reject_right,
                         self.hit_wrong, self.false_approval)

    @property
    def question(self) -> str:
        if self.crit_question == "auto":
            return {"explicit_reject": "reject", "two_stage": "two_stage",
                    "confusion": "two_stage"}.get(self.obs_model, "v2")
        return self.crit_question

    @property
    def reject_option(self) -> bool:
        return self.question == "reject"

    @property
    def with_reject(self) -> bool:
        return self.obs_model in REJECT_MODELS

    @property
    def score_model(self) -> ScoreModel:
        return ScoreModel(self.score_a, self.score_b, tuple(self.sigmas))


FULL = MethodConfig()
ABLATIONS: dict[str, MethodConfig] = {
    "full": FULL,
    "no_critique": replace(FULL, name="no_critique", critique=False),
    "no_score": replace(FULL, name="no_score", score=False),
    "no_coherence": replace(FULL, name="no_coherence", coherence=False),
    "no_memory": replace(FULL, name="no_memory", memory=False),
    "prior_only": replace(FULL, name="prior_only", feedback=False),
    "greedy_decode": replace(FULL, name="greedy_decode", decode="greedy"),
    "uniform_prior": replace(FULL, name="uniform_prior", prior="uniform"),
    "full_mbr": replace(FULL, name="full_mbr", select="mbr"),
}


class User(Protocol):
    def respond(self, plan: Mapping[str, str], round: int) -> tuple[str, int]:
        ...


class Realizer(Protocol):
    def realize(self, plan: Mapping[str, str]) -> Any:
        ...


def _r(x: float, nd: int = 4) -> float | None:
    return round(float(x), nd) if math.isfinite(float(x)) else None


def seed_int(key: str) -> int:
    return int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:8], "little")


class Engine:

    def __init__(self, task: Task, client: JevClient | None, config: MethodConfig = FULL,
                 coherence_memo: dict[Plan, float] | None = None, image_client: JevClient | None = None,
                 bench_version: str | None = None, reading: Any = None, mention: Any = None):
        self.task, self.client, self.cfg = task, client, config
        self.image_client = image_client
        self.reading = reading
        self.mention = mention
        self.schema = task.schema
        self.bench_version = bench_version
        self.stated_info: dict[str, Any] | None = None
        self.unstated_info: dict[str, Any] | None = None
        use_c = config.coherence and config.decode == "astar"
        self.coh = JevCoherence(client, self.schema, coherence_memo, config.floor, config.batch) if use_c else None

    def _key(self, k: int, what: str) -> str:
        return f"{self.cfg.seed}|{self.task.instance_id}|{k}|{what}"

    def prior(self) -> tuple[list[np.ndarray], list[np.ndarray] | None, JevReply | None]:
        if self.cfg.prior == "uniform":
            return [np.full(n, -math.log(n)) for n in self.schema.sizes], None, None
        assert self.client is not None
        state, qs = prior_request(self.task)
        r = self.client.ask(state, qs, tag="ps2.prior")
        logpi = parse_prior(self.schema, r.answers, self.cfg.floor)
        if self.cfg.prior_stated == "off":
            return [temper(x, self.cfg.tau) for x in logpi], [np.exp(x) for x in logpi], r

        st_state, st_qs = stated_request(self.task, self.cfg.stated_wording)
        r2 = self.client.ask(st_state, st_qs, tag="ps2.prior_stated")
        raw = parse_stated(self.schema, r2.answers, self.cfg.floor)
        s = calibrate_stated(raw, self.cfg.stated_calib)
        self.stated_info = {"reply": r2, "noul": raw, "s": s}
        logpi_u = None
        if self.cfg.unstated_source == "cache":
            from .prior_cache import CachedPrior
            ans, rec = CachedPrior(self.cfg.unstated_cache, self.cfg.unstated_reader).lookup(
                self.bench_version, self.task.instance_id, state, qs)
            logpi_u = parse_prior(self.schema, ans, self.cfg.floor)
            self.unstated_info = {"pi": [np.exp(x) for x in logpi_u], "record": rec}
        elif self.cfg.unstated_source == "cond":
            from .prior_cond import conditioned_logpi
            logpi_u, rec = conditioned_logpi(self.task, logpi, s, self.cfg.stated_threshold, self.client,
                                             self.cfg.unstated_cache, self.cfg.floor)
            self.unstated_info = {"pi": [np.exp(x) for x in logpi_u], "record": rec}
        p0 = stated_prior(logpi, s, self.cfg.prior_stated, self.cfg.stated_beta, self.cfg.unstated_beta,
                          self.cfg.stated_threshold, logpi_unstated=logpi_u)
        return p0, [np.exp(x) for x in logpi], r

    def critique(self, shown: Plan, text: str, images: Mapping[str, Any] | None = None
                 ) -> tuple[CritiqueEvidence, list[JevReply]]:
        assert self.client is not None
        persona = self.task.persona if self.cfg.crit_persona or self.cfg.crit_replacement else None
        if self.cfg.question == "render":
            from .jev import image_asset
            if not images:
                raise ValueError("the render critique question needs the renders the user saw (images=...)")
            if self.image_client is None:
                raise ValueError("the render critique question needs an image-capable JEV client (image_client)")
            refs, assets = {}, {}
            for view, path in images.items():
                ref, asset, _ = image_asset(path, fmt="png")
                refs[view], assets[ref] = ref, asset
            replies, percept = [], None
            if self.cfg.percept:
                state, qs = perception_request(self.schema, refs)
                used = {k: v for k, v in assets.items() if k in state["renders_seen_by_user"].values()}
                rp = self.image_client.ask(state, qs, tag="ps2.percept", assets=used)
                replies.append(rp)
                percept = parse_perception(self.schema, rp.answers, self.cfg.floor)
            state, qs = critique_request_render(self.schema, refs, text, persona=persona,
                                                replacement=self.cfg.crit_replacement, query=self.task.query)
            used = {k: v for k, v in assets.items() if k in state["renders_seen_by_user"].values()}
            r = self.image_client.ask(state, qs, tag="ps2.crit", assets=used)
            replies.append(r)
            ev = parse_critique_render(self.schema, r.answers, percept, self.cfg.floor, shown=shown,
                                       obs_model=self.cfg.obs_model, obs=self.cfg.obs)
            if self.reading is not None:
                ev, extra = self.reading.read(self.image_client, shown, text, images, refs, assets, ev)
                replies += extra
            return ev, replies
        if self.cfg.question == "two_stage":
            state, qs = critique_request_two_stage(self.schema, shown, text, persona=persona)
            r = self.client.ask(state, qs, tag="ps2.crit")
            return parse_critique_two_stage(self.schema, r.answers, self.cfg.floor, shown=shown,
                                            obs_model=self.cfg.obs_model, obs=self.cfg.obs), [r]
        state, qs = critique_request(self.schema, shown, text, reject_option=self.cfg.reject_option)
        r = self.client.ask(state, qs, tag="ps2.crit")
        return parse_critique(self.schema, r.answers, self.cfg.floor, shown=shown, obs_model=self.cfg.obs_model,
                              obs=self.cfg.obs, reject_option=self.cfg.reject_option), [r]

    def belief(self, prior_logp: list[np.ndarray], evidence: list[Evidence]) -> Belief:
        used = evidence if self.cfg.memory else evidence[-1:]
        if self.reading is not None and used:
            f = self.reading.fit
            return Belief(self.schema.sizes, [f.prior_weight * x for x in prior_logp], used,
                          use_critique=self.cfg.critique, use_score=self.cfg.score, sigmas=f.sigmas,
                          score_a=f.score_a, score_b=f.score_b)
        return Belief(self.schema.sizes, prior_logp, used, use_critique=self.cfg.critique,
                      use_score=self.cfg.score, sigmas=self.cfg.sigmas, score_a=self.cfg.score_a,
                      score_b=self.cfg.score_b)

    def decode(self, belief: Belief, warm: Plan | None, k: int = 0, n_best: int = 1
               ) -> tuple[Plan, dict[str, Any], list[np.ndarray], SearchResult | None]:
        t0 = time.perf_counter()
        marg = belief.marginals()
        rand = self.cfg.tie_break == "random"
        if self.cfg.decode == "greedy":
            plan = greedy_plan(marg, np.random.default_rng(seed_int(self._key(k, "greedy"))) if rand else None)
            return plan, {"method": "greedy", "log_d": _r(belief.log_d(plan), 6),
                          "seconds": round(time.perf_counter() - t0, 4)}, marg, None
        order = entropy_order(marg)
        res = astar_search(belief, self.coh, batch=self.cfg.batch, cap=self.cfg.cap,
                           warm=warm if self.coh is not None else None, order=order, n_best=n_best,
                           tie_seed=self._key(k, "astar") if rand else None)
        plan = res.plan
        if self.cfg.select == "mbr":
            res.mbr_plan = plan = mbr_select(res.evaluated, self.schema.sizes)
            res.selection = "mbr"
        stats = res.stats(self.schema)
        stats["seconds_total"] = round(time.perf_counter() - t0, 4)
        return plan, stats, marg, res

    def n_best(self, k: int) -> int:
        return self.cfg.n_candidates if self.cfg.policy in ("evoi", "ts") and k < self.cfg.K else 1

    def display(self, belief: Belief, decoded: Plan, res: SearchResult | None, k: int,
                prior_logp: list[np.ndarray]) -> tuple[Plan, dict[str, Any]]:
        if self.cfg.policy == "greedy":
            return decoded, {"method": "greedy"}
        assert res is not None
        if self.cfg.policy == "ts":

            top = res.top(self.cfg.n_candidates)
            full = np.array([e.full for e in top], dtype=float)
            w = np.exp(full - full.max())
            w = w / w.sum()
            i = int(np.random.default_rng(seed_int(self._key(k, "ts"))).choice(len(top), p=w))
            return top[i].plan, {"method": "ts", "index": i, "weights": [round(float(x), 5) for x in w],
                                 "candidates": [list(e.plan) for e in top],
                                 "decoded_is_candidate_0": bool(top and top[0].plan == decoded)}
        cands = [e.plan for e in res.top(self.cfg.n_candidates)]
        base = belief if self.cfg.memory else self.belief(prior_logp, [])
        kw: dict[str, Any] = {} if self.mention is None else {"mention": self.mention.params(self.schema)}
        dec = evoi_choose(belief, cands, obs=self.cfg.obs, score=self.cfg.score_model,
                          rng=np.random.default_rng(seed_int(self._key(k, "evoi"))), n_samples=self.cfg.n_samples,
                          use_critique=self.cfg.critique, use_score=self.cfg.score, posterior_base=base,
                          with_reject=self.cfg.with_reject, obs_model=self.cfg.obs_model, **kw)
        rec = dec.record()
        rec["candidates"] = [list(c) for c in cands]
        rec["decoded_is_candidate_0"] = bool(cands and cands[0] == decoded)
        return dec.plan, rec


def belief_record(engine: Engine, belief: Belief, marg: list[np.ndarray]) -> dict[str, Any]:
    s = engine.schema
    dp = belief.dp()
    return {"k_score_terms": belief.k, "log_z": _r(dp.log_z, 6), "map_log_d": _r(dp.max_log_d, 6),
            "bayes_value": _r(bayes_value(marg), 6),
            "marginals": {a.name: {v: round(float(p[i]), 4) for i, v in enumerate(a.values)}
                          for a, p in zip(s.attributes, marg)},
            "entropy": {a.name: round(entropy(p), 4) for a, p in zip(s.attributes, marg)}}


def critique_record(engine: Engine, ev: CritiqueEvidence) -> dict[str, Any]:
    return {a.name: {k: round(float(p), 6) for k, p in zip(critique_keys(a.values, len(pi) == len(a.values) + 2), pi)}
            for a, pi in zip(engine.schema.attributes, ev.pi)}


def two_stage_record(engine: Engine, ev: CritiqueEvidence) -> dict[str, Any] | None:
    if ev.mention is None or ev.content is None:
        return None
    return {a.name: {"mention": round(float(mu), 6),
                     "content": {k: round(float(p), 6) for k, p in zip((*a.values, "rejects_current"), pc)}}
            for a, mu, pc in zip(engine.schema.attributes, ev.mention, ev.content)}


def percept_record(engine: Engine, ev: CritiqueEvidence) -> dict[str, Any] | None:
    if ev.percept is None:
        return None
    return {a.name: {v: round(float(p), 6) for v, p in zip(a.values, q)}
            for a, q in zip(engine.schema.attributes, ev.percept)}


def prior_record(engine: Engine, pis: list[np.ndarray] | None) -> dict[str, Any] | None:
    if pis is None:
        return None
    return {a.name: {v: round(float(p), 6) for v, p in zip(a.values, pi)}
            for a, pi in zip(engine.schema.attributes, pis)}


class Session:

    def __init__(self, task: Task, client: JevClient | None, config: MethodConfig = FULL, *,
                 coherence_memo: dict[Plan, float] | None = None, image_client: JevClient | None = None,
                 bench_version: str | None = None, reading: Any = None, mention: Any = None):
        self.t_run = time.perf_counter()
        self.task, self.cfg, self.schema = task, config, task.schema
        self.eng = Engine(task, client, config, coherence_memo, image_client=image_client,
                          bench_version=bench_version, reading=reading, mention=mention)
        self.rounds: list[dict[str, Any]] = []
        self.plans: list[Plan] = []
        self.shown_plans: list[Plan] = []
        self.evidence: list[Evidence] = []
        self.prior_logp: list[np.ndarray] | None = None

    @property
    def k(self) -> int:
        return len(self.rounds) - 1

    def start(self) -> Plan:
        if self.rounds:
            raise RuntimeError("session already started")
        eng, s = self.eng, self.schema
        t0 = time.perf_counter()
        jev: list[dict[str, Any]] = []
        prior_logp, prior_pi, r = eng.prior()
        if r is not None:
            jev.append(r.record())
        if eng.stated_info is not None:
            jev.append(eng.stated_info["reply"].record())
        self.prior_logp = prior_logp
        belief = eng.belief(prior_logp, self.evidence)
        plan, dstats, marg, res = eng.decode(belief, warm=None, k=0, n_best=eng.n_best(0))
        if eng.coh is not None:
            jev += [x.record() for x in eng.coh.drain()]
        show, pstats = eng.display(belief, plan, res, 0, prior_logp)
        self.rounds.append({"round": 0, "jev": jev, "prior_pi": prior_record(eng, prior_pi),
                            "belief": belief_record(eng, belief, marg), "decode": dstats, "display": pstats,
                            "next_plan": s.plan_dict(plan), "next_shown": s.plan_dict(show),
                            "seconds": {"method": round(time.perf_counter() - t0, 4),
                                        "jev": round(sum(x["latency_s"] for x in jev), 4)}})
        if eng.stated_info is not None:
            self.rounds[-1]["stated"] = {a.name: {"noul": round(float(n), 6), "s": round(float(p), 6)}
                                         for a, n, p in zip(s.attributes, eng.stated_info["noul"],
                                                            eng.stated_info["s"])}
        if eng.unstated_info is not None:
            self.rounds[-1]["prior_pi_unstated"] = prior_record(eng, eng.unstated_info["pi"])
            self.rounds[-1]["prior_cache"] = eng.unstated_info["record"]
        self.plans, self.shown_plans = [plan], [show]
        return show

    def step(self, k: int, shown: Plan, critique: str, score: int, *, artifacts: Any = None,
             user_seconds: float | None = None, images: Mapping[str, Any] | None = None) -> Plan:
        cfg, eng, s = self.cfg, self.eng, self.schema
        if k != self.k + 1 or not 1 <= k <= cfg.K:
            raise ValueError(f"round {k} after {self.k} completed rounds (K = {cfg.K})")
        assert self.prior_logp is not None
        shown = tuple(int(v) for v in shown)
        s.check(shown)
        t1 = time.perf_counter()
        jev: list[dict[str, Any]] = []
        rec: dict[str, Any] = {"round": k, "shown_plan": s.plan_dict(shown), "artifacts": artifacts,
                               "critique": critique, "score": int(score)}
        if shown != self.shown_plans[k - 1]:
            rec["shown_differs_from_proposal"] = True
        if cfg.feedback:
            crit_ll = None
            if cfg.critique:
                cev, replies = eng.critique(shown, critique, images)
                jev += [r.record() for r in replies]
                crit_ll = cev.loglik
                rec["critique_pi"] = critique_record(eng, cev)
                raw = two_stage_record(eng, cev)
                if raw is not None:
                    rec["critique_two_stage"] = raw
                pr = percept_record(eng, cev)
                if pr is not None:
                    rec["critique_percept"] = pr
                if images:
                    rec["images"] = {v: str(p) for v, p in images.items()}
                if eng.reading is not None:
                    rec["reading"] = eng.reading.last_record
            self.evidence.append(Evidence(shown, float(score) if cfg.score else None, crit_ll))
            belief = eng.belief(self.prior_logp, self.evidence)
            dbelief, warm = belief, self.plans[-1]
            if cfg.locality and cfg.critique:

                mu = cev.mention if cev.mention is not None else \
                    tuple(1.0 - float(pi[len(a.values)]) for a, pi in zip(s.attributes, cev.pi))
                lock = [i for i, m in enumerate(mu) if m < 0.5]
                if lock:
                    masked = [lp.copy() for lp in self.prior_logp]
                    for i in lock:
                        keep = masked[i][shown[i]]
                        masked[i][:] = -np.inf
                        masked[i][shown[i]] = keep
                    dbelief = eng.belief(masked, self.evidence)
                    warm = tuple(shown[i] if i in lock else int(v) for i, v in enumerate(warm))
                rec["locked"] = [s.attributes[i].name for i in lock]
            plan, dstats, _, res = eng.decode(dbelief, warm=warm, k=k, n_best=eng.n_best(k))
            marg = belief.marginals()
            if eng.coh is not None:
                jev += [x.record() for x in eng.coh.drain()]
            rec["belief"] = belief_record(eng, belief, marg)
            show, pstats = eng.display(belief, plan, res, k, self.prior_logp) if k < cfg.K else (plan, None)
        else:
            plan, dstats = shown, {"method": "reuse_prior_plan"}
            show, pstats = shown, {"method": "reuse_prior_plan"}
        secs = {"method": round(time.perf_counter() - t1, 4), "jev": round(sum(x["latency_s"] for x in jev), 4)}
        if user_seconds is not None:
            secs["user"] = round(user_seconds, 4)
        rec.update({"jev": jev, "decode": dstats, "display": pstats, "next_plan": s.plan_dict(plan),
                    "seconds": secs})
        if k < cfg.K:
            rec["next_shown"] = s.plan_dict(show)
            self.shown_plans.append(show)
        self.rounds.append(rec)
        self.plans.append(plan)
        return show if k < cfg.K else plan

    def log(self) -> dict[str, Any]:
        s = self.schema
        all_jev = [x for rd in self.rounds for x in rd["jev"]]
        return {"instance_id": self.task.instance_id, "config": asdict(self.cfg),
                "plans": [s.plan_dict(p) for p in self.plans], "plan_indices": [list(p) for p in self.plans],
                "shown_indices": [list(p) for p in self.shown_plans],
                "final_plan": s.plan_dict(self.plans[-1]), "rounds": self.rounds,
                "jev": summarize_records(all_jev), "seconds_total": round(time.perf_counter() - self.t_run, 4)}


def run_loop(task: Task, user: User, client: JevClient | None, config: MethodConfig = FULL, *,
             coherence_memo: dict[Plan, float] | None = None, realizer: Realizer | None = None) -> dict[str, Any]:
    ses = Session(task, client, config, coherence_memo=coherence_memo)
    s = task.schema
    ses.start()
    for k in range(1, config.K + 1):
        shown = ses.shown_plans[-1]
        artifacts = realizer.realize(s.plan_dict(shown)) if realizer is not None else None
        t_u = time.perf_counter()
        critique, score = user.respond(s.plan_dict(shown), k)
        ses.step(k, shown, critique, score, artifacts=artifacts, user_seconds=time.perf_counter() - t_u)
    return ses.log()
