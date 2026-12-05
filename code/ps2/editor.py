from __future__ import annotations

import time
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import numpy as np

from .belief import FLOOR, critique_request_two_stage, floored, parse_critique_two_stage
from .jev import summarize_records
from .loop import FULL, Engine, _r, prior_record, two_stage_record
from .methods.base import Method, Stats
from .prior_cond import cond_request, load_table, style_mixture
from .schema import Plan, Schema, Task, schema_from_dict

THRESHOLD = 0.5
PRIORS = ("cond", "direct")


def statement_weight(mention: float, content: np.ndarray, shown: int) -> float:
    top = int(np.argmax(content))
    return max(float(mention), float(content[top])) if top != shown else float(mention)


class EditorState:

    def __init__(self, ranks: list[list[int]], stated: list[bool], no_residual: bool = False):
        self.ranks = [list(r) for r in ranks]
        self.stated = list(stated)
        self.votes = [np.zeros(len(r)) for r in ranks]
        self.seen: list[set[int]] = [set() for _ in ranks]
        self.no_residual = bool(no_residual)
        self.requested: list[set[int]] = [set() for _ in ranks]
        self.held: dict[int, tuple[int, int | None]] = {}

        for a, st in enumerate(stated):
            if st:
                self.votes[a][self.ranks[a][0]] += 1.0

    def add(self, shown: Plan, reading: list[tuple[float, np.ndarray]]) -> None:
        for a, (mu, pc) in enumerate(reading):
            n, s = len(self.votes[a]), int(shown[a])
            self.seen[a].add(s)
            w = statement_weight(mu, pc, s)
            top = int(np.argmax(pc))
            move = top < n and top != s
            if move and w >= THRESHOLD:
                self.requested[a].add(top)
            if self.no_residual and move:
                add = w * np.asarray(pc[:n], float)
                add[s] = 0.0
                self.votes[a] += add
            else:
                self.votes[a] += w * np.asarray(pc[:n], float)
            self.votes[a][s] -= w * float(pc[n])

    def decided(self, a: int) -> int | None:
        i = int(np.argmax(self.votes[a]))
        return i if self.votes[a][i] >= THRESHOLD else None

    def value(self, a: int) -> int:
        i = self.decided(a)
        h = self.held.get(a)
        if h is not None and h[1] == i and self.votes[a][h[0]] > -THRESHOLD:
            return h[0]
        if i is not None:
            return i
        return next((v for v in self.ranks[a] if self.votes[a][v] > -THRESHOLD), self.ranks[a][0])

    def plan(self) -> Plan:
        return tuple(self.value(a) for a in range(len(self.votes)))

    def explore_value(self, a: int) -> int:
        if self.decided(a) is not None:
            return self.value(a)
        return next((v for v in self.ranks[a] if v not in self.seen[a] and self.votes[a][v] > -THRESHOLD), self.value(a))

    def explore_plan(self) -> Plan:
        return tuple(self.explore_value(a) for a in range(len(self.votes)))

    def chosen(self) -> dict[int, int]:
        out = {}
        for a in range(len(self.votes)):
            i = self.decided(a)
            if i is not None:
                out[a] = i
        return out


class EditorMethod(Method):
    name = "editor"
    wants_images = False

    def __init__(self, K: int = 3, *, table: str | Path, stated_calib: tuple[float, float] = (0.0, 1.0),
                 recondition: bool = False, explore: bool = False, prior: str = "cond", client: Any = None, backend_kw: dict[str, Any] | None = None,
                 name: str | None = None, furniture: bool = False, furniture_seed: int = 0, reinfer: bool = False,
                 reinfer_tau: float = 0.2, reinfer_max_score: int | None = None, reinfer_tau_mentioned: float | None = 0.2,
                 reinfer_tau_decided: float | None = 0.7,
                 reinfer_guard: bool = False, reinfer_silence: bool = False,
                 reinfer_unanchored: bool = False, round_search: int = 0,
                 no_residual: bool = False, keep_requested: bool = False, reject_theta: float | None = None,
                 backbone: str = "jev", backbone_kw: dict[str, Any] | None = None):
        if backbone != "jev":
            from .judges_backend import DM_BACKBONES, LLM_BACKBONES
            if backbone not in LLM_BACKBONES + DM_BACKBONES:
                raise ValueError(f"backbone {backbone!r} not in ('jev', {', '.join(map(repr, LLM_BACKBONES + DM_BACKBONES))})")
            if client is not None or backend_kw:
                raise ValueError("backbone is not combined with client or backend_kw (those are the Jev path)")
        elif backbone_kw:
            raise ValueError("backbone_kw needs an LLM backbone")
        if prior not in PRIORS:
            raise ValueError(f"prior {prior!r} not in {PRIORS}")
        if reinfer and explore:
            raise ValueError("reinfer and explore are not combined")
        if (reinfer_guard or reinfer_silence) and not reinfer:
            raise ValueError("reinfer_guard and reinfer_silence need reinfer=True")
        if (reinfer_unanchored or round_search) and not reinfer:
            raise ValueError("reinfer_unanchored and round_search need reinfer=True")
        if (no_residual or keep_requested or reject_theta is not None) and not reinfer:
            raise ValueError("no_residual, keep_requested and reject_theta need reinfer=True")
        if reject_theta is not None and not 0.0 < float(reject_theta) <= 1.0:
            raise ValueError("reject_theta is None (off) or in (0, 1]")
        self.no_residual = bool(no_residual)
        self.keep_requested = bool(keep_requested)
        self.reject_theta = None if reject_theta is None else float(reject_theta)
        if round_search == 1 or round_search < 0:
            raise ValueError("round_search is 0 (off) or the number of candidates >= 2")
        self.reinfer_unanchored = bool(reinfer_unanchored)
        self.round_search = int(round_search)
        self.reinfer_guard = bool(reinfer_guard)
        self.reinfer_silence = bool(reinfer_silence)
        self.reinfer = bool(reinfer)
        self.reinfer_tau = float(reinfer_tau)
        self.reinfer_max_score = None if reinfer_max_score is None else int(reinfer_max_score)
        self.reinfer_tau_mentioned = None if reinfer_tau_mentioned is None else float(reinfer_tau_mentioned)
        self.reinfer_tau_decided = None if reinfer_tau_decided is None else float(reinfer_tau_decided)
        self.K = int(K)
        self.prior = prior
        self.recondition = bool(recondition)
        self.explore = bool(explore)
        self.furniture = bool(furniture)
        self.furniture_seed = int(furniture_seed)
        self.table_path = str(Path(table).resolve())
        load_table(self.table_path)

        self.base_config = replace(FULL, name="editor", K=self.K, coherence=False, decode="greedy", score=False, prior_stated="mix",
                                   stated_wording="options", stated_threshold=THRESHOLD, stated_calib=tuple(stated_calib),
                                   unstated_source="cond", unstated_cache=self.table_path)
        if prior == "direct":
            self.base_config = replace(self.base_config, unstated_source="jev")
        self._client, self._backend_kw = client, dict(backend_kw or {})
        if name is not None:
            self.name = name
        self.backend = "jev" if client is None else getattr(client, "name", type(client).__name__)
        self.backbone = str(backbone)
        self._dm = False
        if self.backbone != "jev":
            from .judges_backend import DM_BACKBONES, shared_backend
            self._dm = self.backbone in DM_BACKBONES
            if self._dm:
                self._backbone_kw = dict(backbone_kw or {})
            else:
                self._backbone_kw = {"permutations": "reverse", **dict(backbone_kw or {})}
            self._client = shared_backend(self.backbone, **self._backbone_kw)
            self.backend = self._client.name

    def _make_client(self) -> Any:
        if self._client is None:
            from .jev import JevClient
            self._client = JevClient(**self._backend_kw)
        return self._client

    def reset(self, public: dict[str, Any], schema: dict[str, Any], seed: int) -> None:
        t0 = time.perf_counter()
        self.schema: Schema = schema_from_dict(public["room_type"], schema)
        self.task = Task(str(public["instance_id"]), self.schema, str(public["query"]), dict(public["persona"]))
        self.cfg = replace(self.base_config, seed=int(seed))
        self.eng = Engine(self.task, self._make_client(), self.cfg, bench_version=schema.get("version"))
        self.state: EditorState | None = None
        self.rounds: list[dict[str, Any]] = []
        self.proposals: dict[int, Plan] = {}
        self.base_logp: list[np.ndarray] = []
        if self.furniture:
            from .furniture import StyleVotes
            self._schema_version = str(schema.get("version") or "v3")
            self.fvotes = StyleVotes()
            self.proc: dict[int, dict[str, dict[str, str]]] = {}
        if self.reinfer:
            self.history: list[tuple[Plan, str, int]] = []
        self._seconds = time.perf_counter() - t0

    def _start(self) -> Plan:
        t0 = time.perf_counter()
        eng, s = self.eng, self.schema
        p0, pis, r = eng.prior()
        jev = [r.record(), eng.stated_info["reply"].record()]
        stated = [float(x) >= THRESHOLD for x in eng.stated_info["s"]]
        fprobs = None
        if self.prior == "direct":
            if self.furniture:
                fprobs, r3 = self._first_furniture(direct=True)
            else:
                from .prior_v4 import direct_logpi
                self.base_logp, r3 = direct_logpi(self.task, eng.client, FLOOR)
            jev.append(r3.record())
            pu = [np.exp(x) for x in self.base_logp]
            cache_rec: Any = {"source": "prior_v4.direct", "requests": 1}
        else:
            pu = eng.unstated_info["pi"]
            cache_rec = eng.unstated_info["record"]
            self.base_logp = [np.log(np.asarray(pis[a] if stated[a] else pu[a], float)) for a in range(len(s.attributes))]
        ranks = [[int(v) for v in np.argsort(-lp, kind="stable")] for lp in self.base_logp]
        self.state = EditorState(ranks, stated, no_residual=self.no_residual)
        plan = self.state.plan()
        extra: dict[str, Any] = {}
        if self.furniture:
            if fprobs is None:
                fprobs, r4 = self._first_furniture(direct=False)
                jev.append(r4.record())
            extra = {"furniture": self._furniture_next(1, plan, fprobs)}
        self.rounds.append({"round": 0, "jev": jev, "prior_pi": prior_record(eng, pis), "prior_pi_unstated": prior_record(eng, pu),
                            "prior_cache": cache_rec, "stated": {a.name: bool(x) for a, x in zip(s.attributes, stated)},
                            "next_plan": s.plan_dict(plan), **extra, "seconds": {"method": round(time.perf_counter() - t0, 4)}})
        return plan


    def _first_furniture(self, direct: bool) -> tuple[dict[str, list[str]], Any]:
        from . import furniture as F
        from .prior_v4 import TAG, direct_request, parse_direct
        cat = F.catalogue(self.schema, seed=self.furniture_seed, schema_version=self._schema_version)
        state, qs = direct_request(self.task)
        fq = F.first_questions(cat, self.schema.room_label)
        if direct:
            r = self.eng.client.ask(state, {**qs, **fq}, tag=TAG)
            self.base_logp = parse_direct(self.schema, r.answers, FLOOR)
        else:
            r = self.eng.client.ask(state, fq, tag="ps2.furniture_prior")
        return F.first_ranking(cat, F.parse_first(cat, r.answers, FLOOR)), r

    def _furniture_items(self, plan: Plan, pc: dict | None) -> list[Any]:
        from . import furniture as F
        items, _ = F.scene_items(self.schema.room_type, self.schema.plan_dict(plan), seed=self.furniture_seed,
                                 schema_version=self._schema_version, proc_choices=pc)
        return items

    def _furniture_next(self, k: int, plan: Plan, fprobs: dict[str, list[str]] | None = None) -> dict[str, Any]:
        from . import furniture as F
        items = self._furniture_items(plan, self.proc.get(k - 1))
        for it in items:
            self.fvotes.ensure(it, (fprobs or {}).get(it.key))
        self.proc[k] = F.choices(items, self.fvotes)
        return {"items": {it.key: {"allowed": list(it.allowed), "current": it.current} for it in items},
                "proc_choices": self.proc[k]}

    def proc_choices(self, round_idx: int) -> dict[str, dict[str, str]] | None:
        if not self.furniture:
            return None
        return self.proc.get(int(round_idx))

    def _read(self, shown: Plan, critique: str) -> tuple[list[tuple[float, np.ndarray]], Any, Any]:
        state, qs = critique_request_two_stage(self.schema, shown, critique)
        r = self.eng.client.ask(state, qs, tag="ps2.crit")
        ev = parse_critique_two_stage(self.schema, r.answers, FLOOR, shown=shown, obs_model="flat")
        return [(float(m), np.asarray(c, float)) for m, c in zip(ev.mention, ev.content)], r, ev

    def _rerank(self) -> list[Any]:
        st, s = self.state, self.schema
        assert st is not None
        chosen = st.chosen()
        open_slots = [a for a in range(len(st.votes)) if a not in chosen]
        if not open_slots or not chosen:
            return []
        table = load_table(self.table_path)
        defs = table["definitions"][s.room_type]
        orders = [int(o) for o in table["orders"]]
        c = {a: np.zeros(len(st.votes[a])) for a in open_slots}
        f = {a: np.zeros(len(st.votes[a])) for a in open_slots}
        replies = []
        for order in orders:
            state, qs = cond_request(self.task, defs, chosen, order)
            r = self.eng.client.ask(state, qs, tag="ps2.prior_recond")
            replies.append(r)
            mix = style_mixture(table, order, self.task, chosen)
            for a in open_slots:
                at = s.attributes[a]
                c[a] = c[a] + np.log(floored(r.answers[f"prior:{at.name}"].get("probabilities") or {}, at.values, FLOOR)) / len(orders)
                f[a] = f[a] + mix[a] / len(orders)
        for a in open_slots:
            z = self.base_logp[a] + 0.5 * (c[a] + f[a])
            st.ranks[a] = [int(v) for v in np.argsort(-z, kind="stable")]
        return replies

    def propose(self, round_idx: int) -> dict[str, str]:
        t0 = time.perf_counter()
        k = int(round_idx)
        if k == 1 and 1 not in self.proposals:
            self.proposals[1] = self._start()
        if k not in self.proposals:
            raise RuntimeError(f"propose({k}) before observe({k - 1})")
        self._seconds += time.perf_counter() - t0
        return self.schema.plan_dict(self.proposals[k])

    def observe(self, round_idx: int, plan: dict[str, str], critique: str, score: int) -> None:
        t0 = time.perf_counter()
        k = int(round_idx)
        s = self.schema
        shown = s.plan_from_dict(plan)
        assert self.state is not None
        fitems: list[Any] = []
        if self.furniture:
            from . import furniture as F
            fitems = self._furniture_items(shown, self.proc.get(k))
            for it in fitems:
                self.fvotes.ensure(it)
            state, qs = critique_request_two_stage(self.schema, shown, str(critique))
            r = self.eng.client.ask(F.with_style(state, fitems), {**qs, **F.round_questions(fitems, s.room_label)}, tag="ps2.crit")
            ev = parse_critique_two_stage(self.schema, r.answers, FLOOR, shown=shown, obs_model="flat")
            reading = [(float(m), np.asarray(c, float)) for m, c in zip(ev.mention, ev.content)]
            fread = F.parse_round(fitems, r.answers, FLOOR)
            for it in fitems:
                self.fvotes.add(it, *fread[it.key])
        else:
            reading, r, ev = self._read(shown, str(critique))
        self.state.add(shown, reading)
        jev = [r.record()]
        if self.recondition:
            jev += [x.record() for x in self._rerank()]
        nxt = self.state.plan()
        extra = {}
        if self.reinfer:
            from .reinfer import TAG as RTAG, named_values, parse_reinfer, reinfer_request, switch_plan
            self.history.append((shown, str(critique), int(score)))
            named = None
            if self.reinfer_guard:
                named = named_values(reading, shown)
                for a in [a for a, (t, _) in self.state.held.items() if named[a] is not None and named[a] != t]:
                    del self.state.held[a]
                nxt = self.state.plan()
            rkw = {**({"silence": True} if self.reinfer_silence else {}), **({"unanchored": True} if self.reinfer_unanchored else {})}
            rstate, rqs = reinfer_request(self.task, self.history, **rkw)
            rr = self.eng.client.ask(rstate, rqs, tag=RTAG)
            jev.append(rr.record())
            p = parse_reinfer(self.task, rr.answers, FLOOR)
            d42 = nxt
            nxt, sw = switch_plan(d42, self.state.votes, [m for m, _ in reading], p, int(score), tau=self.reinfer_tau,
                                  max_score=self.reinfer_max_score, tau_mentioned=self.reinfer_tau_mentioned,
                                  tau_decided=self.reinfer_tau_decided, **({"named": named} if named is not None else {}),
                                  **({"keep": self.state.requested} if self.keep_requested else {}))
            self.state.held.update({a: (t, self.state.decided(a)) for a, t in sw.items()})
            assert self.state.plan() == nxt
            rsw = None
            if self.reject_theta is not None:
                from .reinfer import reject_switch
                nxt, rsw = reject_switch(nxt, self.state.votes, reading, shown, p, self.reject_theta)
                self.state.held.update({a: (t, self.state.decided(a)) for a, t in rsw.items()})
                assert self.state.plan() == nxt
            srch = None
            if self.round_search:
                from .reinfer import SEARCH_TAG, search_candidates, search_pick, search_request
                cands = search_candidates(nxt, self.state.votes, p, self.round_search)
                if len(cands) > 1:
                    sstate, sqs = search_request(self.task, self.history, cands)
                    sr = self.eng.client.ask(sstate, sqs, tag=SEARCH_TAG)
                    jev.append(sr.record())
                    pick, ps = search_pick(sr.answers, len(cands))
                    if pick:
                        a = next(i for i in range(len(nxt)) if cands[pick][i] != nxt[i])
                        self.state.held[a] = (int(cands[pick][a]), self.state.decided(a))
                        nxt = cands[pick]
                        assert self.state.plan() == nxt
                    srch = {"candidates": [s.plan_dict(c) for c in cands], "p": [_r(x, 4) for x in ps], "pick": pick}
                else:
                    srch = {"candidates": [s.plan_dict(c) for c in cands], "p": [], "pick": 0}
            extra["reinfer"] = {"p": {a.name: {v: _r(x, 4) for v, x in zip(a.values, pa)} for a, pa in zip(s.attributes, p)},
                                "d42_plan": s.plan_dict(d42), "switched": {s.attributes[a].name: s.attributes[a].values[t] for a, t in sw.items()},
                                "held": {s.attributes[a].name: s.attributes[a].values[t] for a, (t, _) in sorted(self.state.held.items())},
                                **({"search": srch} if srch is not None else {}),
                                **({"reject_switched": {s.attributes[a].name: s.attributes[a].values[t] for a, t in rsw.items()}}
                                   if rsw is not None else {})}
        if self.explore and k < self.K:
            extra = {"decoded_plan": s.plan_dict(nxt)}
            nxt = self.state.explore_plan()
        self.proposals[k + 1] = nxt
        if self.furniture:
            fx = self._furniture_next(k + 1, nxt)
            extra["furniture"] = {"shown": {it.key: it.current for it in fitems},
                                  "reading": {key: {"mention": _r(m, 4), "content": [_r(x, 4) for x in c]} for key, (m, c) in fread.items()},
                                  "votes": {key: {v: _r(x, 4) for v, x in zip(self.fvotes.values[key], t)}
                                            for key, t in self.fvotes.votes.items() if key in fread},
                                  "next_items": fx["items"], "next_proc_choices": fx["proc_choices"]}
        self.rounds.append({"round": k, "shown_plan": s.plan_dict(shown), "critique": str(critique), "score": int(score), "jev": jev, **extra,
                            "critique_two_stage": two_stage_record(self.eng, ev),
                            "votes": {a.name: {v: _r(x, 4) for v, x in zip(a.values, t)} for a, t in zip(s.attributes, self.state.votes)},
                            "ranks": {a.name: [a.values[i] for i in rk] for a, rk in zip(s.attributes, self.state.ranks)},
                            "next_plan": s.plan_dict(nxt), "seconds": {"method": round(time.perf_counter() - t0, 4)}})
        self._seconds += time.perf_counter() - t0

    def _backbone_record(self) -> dict[str, Any]:
        c = self._client
        if self._dm:
            return {"name": self.backbone, "kind": c.kind, "model": c.model, "base_url": c.base_url,
                    "max_workers": c.max_workers}
        rec = {"name": self.backbone, "model": c.model, "base_url": c.base_url, "permutations": c.permutations,
               "top_logprobs": c.top_logprobs, "seed": c.seed, "max_workers": c.max_workers}
        if getattr(c, "_new", False):
            rec.update(readout=c.readout, chunking=c.chunking, max_letters=c.max_letters)
            if c.readout == "label_ids" and c._labels is not None:
                rec["label_ids"] = {k: c._labels[k] for k in ("ids", "texts", "tail_strs")}
        return rec

    def _dm_stats(self, recs: list[dict[str, Any]]) -> Stats:
        by_tag: dict[str, int] = {}
        for r in recs:
            by_tag[r["tag"]] = by_tag.get(r["tag"], 0) + 1
        st = Stats(llm_calls=len(recs), llm_input_tokens=sum(int(r["input_tokens"]) for r in recs), llm_output_tokens=0,
                   seconds=round(self._seconds, 4))
        st.extra = {"requests_by_tag": by_tag, "backend": self.backend, "backbone": self._backbone_record()}
        return st

    def _llm_stats(self, recs: list[dict[str, Any]]) -> Stats:
        calls = sum(int(r["llm_calls"]) if "llm_calls" in r else int(r["n_questions"]) * len(self._client.orders(2))
                    for r in recs)
        by_tag: dict[str, int] = {}
        for r in recs:
            by_tag[r["tag"]] = by_tag.get(r["tag"], 0) + 1
        st = Stats(llm_calls=calls, llm_input_tokens=sum(int(r["input_tokens"]) for r in recs), llm_output_tokens=calls,
                   seconds=round(self._seconds, 4))
        st.extra = {"requests_by_tag": by_tag, "backend": self.backend, "backbone": self._backbone_record()}
        return st

    def stats(self) -> Stats:
        recs = [x for rd in self.rounds for x in rd["jev"]]
        if self.backbone != "jev":
            return self._dm_stats(recs) if self._dm else self._llm_stats(recs)
        st = Stats(seconds=round(self._seconds, 4), jev_requests=len(recs), jev_billed_requests=sum(r["cache"] != "hit" for r in recs),
                   jev_input_tokens=sum(int(r["input_tokens"]) for r in recs))
        by_tag: dict[str, int] = {}
        for r in recs:
            by_tag[r["tag"]] = by_tag.get(r["tag"], 0) + 1
        st.extra = {"jev_billed_tokens": sum(int(r["billed_tokens"]) for r in recs), "requests_by_tag": by_tag, "backend": self.backend}
        return st

    def trace(self) -> dict[str, Any]:
        recs = [x for rd in self.rounds for x in rd["jev"]]
        extra = {"reinfer": {"tau": self.reinfer_tau, "max_score": self.reinfer_max_score,
                             "tau_mentioned": self.reinfer_tau_mentioned, "tau_decided": self.reinfer_tau_decided,
                             **{k: True for k, on in (("guard", self.reinfer_guard), ("silence", self.reinfer_silence),
                                                      ("unanchored", self.reinfer_unanchored)) if on},
                             **({"search": self.round_search} if self.round_search else {}),
                             **{k: True for k, on in (("no_residual", self.no_residual), ("keep_requested", self.keep_requested)) if on},
                             **({"reject_theta": self.reject_theta} if self.reject_theta is not None else {})}} \
            if self.reinfer else {}
        if self.backbone != "jev":
            extra["backbone"] = self._backbone_record()
        return {**extra, "method": self.name, "variant": "+".join(n for n, on in (("recondition", self.recondition), ("explore", self.explore), ("prior_direct", self.prior == "direct"), ("furniture", self.furniture), ("reinfer", self.reinfer)) if on) or "base", "backend": self.backend,
                "config": asdict(self.cfg), "engine_log": {"instance_id": self.task.instance_id, "rounds": self.rounds,
                                                           "jev": summarize_records(recs)}}
