from __future__ import annotations

import copy
import hashlib
import json
import re
import time
from typing import Any

from .. import b1_candidates as B
from ..editor_b1 import EditorB1Method, MAIN_CALIB, MAIN_TABLE, neutral_value, unique_labels
from .base import Stats
from .llm_common import LLMCaller, LLMError, call_seed, fill, load_prompt, parse_plain_json, timed

MR_MAX_TOKENS = 3072
RESPONSES = ("plain", "json_object")
NULL_WORDS = ("default", "realizer default", "the realizer's default", "none", "null")
HEX = re.compile(r"#[0-9A-Fa-f]{6}")
OV_TAG = "ps2.b1_ov"


def fold(s: Any) -> str:
    return " ".join(str(s).replace("_", " ").lower().split()).strip(" \"'.")


class LLMRefineOpen(EditorB1Method):
    name = "llm_refine_open"

    def __init__(self, K: int = 3, *, cache_dir: str | None = None, attach: str = "p3", prompt: str = "cover",
                 chat_fn: Any = None, sampling: dict[str, Any] | None = None, max_tokens: int = MR_MAX_TOKENS,
                 response: str = "plain", keep_messages: bool = True, client: Any = None,
                 backend_kw: dict[str, Any] | None = None, name: str | None = None, gemma_fn: Any = None,
                 table: str = MAIN_TABLE, gemma_max_tokens: int = 14000, gemma_timeout: float = 1200.0,
                 backbone: str = "jev", backbone_kw: dict[str, Any] | None = None, answer_log: bool = False):
        if response not in RESPONSES:
            raise ValueError(f"response {response!r} not in {RESPONSES}")


        super().__init__(K, table=table, stated_calib=MAIN_CALIB, prior="direct", reinfer=False, attach=attach,
                         prompt=prompt, narrow="none", cache_dir=cache_dir, gemma_max_tokens=gemma_max_tokens,
                         gemma_timeout=gemma_timeout, client=client, backend_kw=backend_kw, name=name, gemma_fn=gemma_fn,
                         option_text="drawn", critique_candidates=False, critique_wanted=False,
                         backbone=backbone, backbone_kw=backbone_kw, answer_log=answer_log)
        self.chat_fn, self.sampling = chat_fn, dict(sampling or {})
        self.max_tokens, self.response, self.keep_messages = int(max_tokens), response, bool(keep_messages)


    def reset(self, public: dict[str, Any], schema: dict[str, Any], seed: int) -> None:
        super().reset(public, schema, seed)
        t0 = time.perf_counter()
        from ..t2s.conditions import base_text
        self.public_id = str(public["instance_id"])
        self.brief = base_text(public)
        self.brief_sha8 = hashlib.sha256(self.brief.encode()).hexdigest()[:8]
        self.scopes = json.loads(B.SCOPES.read_text())[self.room]
        self.mr_stats = Stats()
        self.caller = LLMCaller(self.mr_stats, self.chat_fn, keep_messages=self.keep_messages, sampling=self.sampling)
        self.n_gemma_rows = {c: len(self.cands.get(c, [])) for c in self.comps}
        self.mr_props: dict[int, dict[str, Any]] = {}
        self.mr_obs: list[dict[str, Any]] = []
        self._neutral: dict[str, Any] = dict(self.defaults)
        self._seconds += time.perf_counter() - t0


    def _groups(self, c: str) -> list[tuple[str, list[dict[str, Any]]]]:
        out: list[tuple[str, list[dict[str, Any]]]] = []
        for r in self.cands.get(c, [])[: self.n_gemma_rows[c]]:
            if not out or out[-1][0] != r["aspect"]:
                out.append((r["aspect"], []))
            out[-1][1].append(r)
        return out

    def _parts_text(self) -> str:
        lines = []
        for c in self.comps:
            lines.append(f"- {c}: {self.scopes.get(c, '').strip()}")
            groups = self._groups(c)
            if not groups:
                lines.append("  No candidates were written for this part. The realizer draws its default unless you "
                             "write a new value.")
                continue
            if len(groups) > 1:
                lines.append(f"  This part takes one value. Its candidates come from {len(groups)} design aspects: "
                             "choose one candidate from any of them, or write one new value for the whole part.")
            for aspect, rows in groups:
                lines.append(f"  Candidates from the design aspect \"{aspect}\":")
                for r in rows:
                    hx = f" ({r['hex']})" if r.get("hex") else ""
                    lines.append(f"    - \"{r['label']}\": {r['look'] or r['label']}{hx}")
        return "\n".join(lines)

    def _form_text(self) -> str:
        return "{" + ", ".join(f"\"{c}\": VALUE" for c in self.comps) + "}"

    def _shown_line(self, c: str, lab: str | None, drawn: str) -> str:
        if lab is None:
            what = "the realizer's default"
        else:
            row = self._cand(c, lab)
            what = (f"\"{lab}\"" if row.get("how") != "refiner"
                    else f"your new value \"{lab}\" ({row['look'] or lab})")
        return f"  - {c}: {what}. What the realizer drew: {' '.join(str(drawn).split())}"

    def _history_text(self, rounds: list[dict[str, Any]]) -> str:
        blocks = [load_prompt("mr_history")]
        for r in rounds:
            shown = "\n".join(self._shown_line(c, r["labels"][c], r["drawn"].get(c, "")) for c in self.comps)
            blocks.append(f"Round {r['round']}\nDesign shown:\n{shown}\nCritique: \"{' '.join(str(r['critique']).split())}\"\n"
                          f"Score: {int(r['score'])} out of 10")
        return "\n\n".join(blocks)

    def messages(self, k: int) -> list[dict]:
        rounds = self.mr_obs[: k - 1]
        if k == 1:
            task, sources, hist = load_prompt("mr_task_first"), "the brief", ""
        else:
            task = load_prompt("mr_task_final") if k > self.K else fill(load_prompt("mr_task_next"), k=str(k))
            sources, hist = "the brief, the critiques and the scores", "\n" + self._history_text(rounds) + "\n"
        user = fill(load_prompt("mr_user"), brief=self.brief, room=B.human(self.room), parts=self._parts_text(),
                    history=hist, task=task, sources=sources, form=self._form_text())
        return [{"role": "system", "content": load_prompt("mr_system")}, {"role": "user", "content": user}]


    def _plan_of(self, obj: Any) -> dict[str, Any] | None:
        if not isinstance(obj, dict) or not isinstance(obj.get("plan"), dict):
            return None
        by = {fold(k): v for k, v in obj["plan"].items()}
        if any(fold(c) not in by for c in self.comps):
            return None
        return {c: by[fold(c)] for c in self.comps}

    def _validate(self, obj: Any) -> str | None:
        plan = self._plan_of(obj)
        if plan is None:
            have = sorted(obj["plan"]) if isinstance(obj, dict) and isinstance(obj.get("plan"), dict) else None
            return f"reply needs an object 'plan' with every part {self.comps}; got keys {have}"
        for c, v in plan.items():
            if v is None or (isinstance(v, str) and v.strip()):
                continue
            if isinstance(v, dict) and any(isinstance(v.get(x), str) and v[x].strip() for x in ("label", "look")):
                continue
            if isinstance(v, dict):
                return (f"value of {c!r} is an object without a label or a look (keys {sorted(map(str, v))[:8]}); "
                        f"a part takes one value")[:300]
            return f"value of {c!r} is not null, a non-empty string or an object with a label or a look: {v!r}"[:300]
        return None

    def _row(self, c: str, label: str, look: str, hx: Any, k: int) -> tuple[str, str]:
        rows = self.cands.setdefault(c, [])
        hx = hx.strip().lower() if isinstance(hx, str) and HEX.fullmatch(hx.strip()) else None
        for r in rows:
            same_look = fold(look) == fold(r["look"] or r["label"])
            if r.get("how") == "refiner":
                if fold(label) in (fold(r["label"]), fold(r.get("orig") or r["label"])) and \
                        (not look or (same_look and hx == r.get("hex"))):
                    return r["label"], "repeat"
            elif fold(r["label"]) == fold(label) and (not look or same_look):
                return r["label"], "candidate"
        lab = unique_labels([r["label"] for r in rows] + [label])[-1]
        rows.append({"orig": label, "look": look or label, "hex": hx, "aspect": B.human(c),
                     "aspect_index": None, "how": "refiner", "round": int(k), "label": lab})
        return lab, "new"

    def _apply(self, plan: dict[str, Any], k: int) -> tuple[dict[str, str | None], dict[str, str]]:
        labels: dict[str, str | None] = {}
        kinds: dict[str, str] = {}
        for c in self.comps:
            v = plan[c]
            if v is None or (isinstance(v, str) and fold(v) in NULL_WORDS
                             and not any(fold(r["label"]) == fold(v) for r in self.cands.get(c, []))):
                labels[c], kinds[c] = None, "default"
            elif isinstance(v, str):
                labels[c], kinds[c] = self._row(c, " ".join(v.split()), "", None, k)
                if kinds[c] == "new":
                    kinds[c] = "new_string"
            else:
                lab = " ".join(str(v.get("label") or "").split())
                look = " ".join(str(v.get("look") or "").split())
                labels[c], kinds[c] = self._row(c, lab or look, look, v.get("hex"), k)
        return labels, kinds

    def _fallback(self, k: int) -> dict[str, str | None]:
        if k == 1 or not self.mr_obs:
            return {c: (self.cands[c][0]["label"] if self.cands.get(c) else None) for c in self.comps}
        return dict(self.mr_obs[-1]["labels"])


    def _values(self, labels: dict[str, str | None]) -> dict[str, Any]:
        need = [(c, lab) for c, lab in labels.items() if lab is not None and (c, lab) not in self.ov]
        if need:
            from ..editor_b1 import _Recorder
            from ..realize import open_values
            rec = _Recorder(self.eng.client)
            items = []
            for c, lab in need:
                row = self._cand(c, lab)
                cand = {"label": lab, "look": row["look"], "hex": row["hex"], "aspect": row["aspect"]}
                if row.get("voice"):
                    cand["voice"] = row["voice"]
                items.append((c, cand))
            vals = open_values.resolve_batch(self.room, items, rec, tag=OV_TAG)
            for (c, lab), v in zip(need, vals):
                self.ov[(c, lab)] = v["spec"]
                self.ov_trace.setdefault(c, {})[lab] = v["trace"]
            self.rounds[-1]["jev"] += rec.records
            self.rounds[-1].setdefault("open_values_resolved", []).extend(f"{c}={lab}" for c, lab in need)
        out = {}
        for c in self.comps:
            if labels[c] is not None:
                out[c] = copy.deepcopy(self.ov[(c, labels[c])])
            else:
                if c not in self._neutral:
                    self._neutral[c] = neutral_value(self.room, c)
                out[c] = copy.deepcopy(self._neutral[c])
        return out


    def propose(self, round_idx: int) -> dict[str, Any]:
        t0 = time.perf_counter()
        k = int(round_idx)
        if k not in self.mr_props:
            if len(self.mr_obs) < k - 1:
                raise RuntimeError(f"propose({k}) needs feedback of rounds 1..{k - 1}; observed {len(self.mr_obs)}")
            if not self.rounds:
                self.rounds.append({"round": 0, "jev": list(self._pre_jev), "refiner": True})
            msgs = self.messages(k)
            seed = call_seed("llm_refine_open", self.public_id, self.brief_sha8, self.seed_, k)
            prop: dict[str, Any] = {"seed": seed}
            with timed(self.mr_stats):
                try:
                    obj = self.caller.json(msgs, None, tag=f"mr_round{k}", seed=seed, max_tokens=self.max_tokens,
                                           validate=self._validate, plain=self.response == "plain")
                    labels, kinds = self._apply(self._plan_of(obj), k)
                    an = obj.get("analysis")
                    prop.update(analysis=an if isinstance(an, str) else None, kinds=kinds,
                                analysis_words=len(an.split()) if isinstance(an, str) else None,
                                extra_keys=sorted(set(map(fold, obj["plan"])) - set(map(fold, self.comps))))
                except LLMError as e:
                    labels = self._fallback(k)
                    self.mr_stats.extra["fallback_plans"] = int(self.mr_stats.extra.get("fallback_plans", 0)) + 1
                    prop.update(analysis=None, kinds={c: "fallback" for c in self.comps}, fallback=str(e)[:300])
            prop["labels"] = labels
            prop["values"] = self._values(labels)
            self.mr_props[k] = prop
        out = copy.deepcopy(self.mr_props[k]["values"])
        self._seconds += time.perf_counter() - t0
        return out

    def observe(self, round_idx: int, plan: dict[str, Any], critique: str, score: int) -> None:
        t0 = time.perf_counter()
        k = int(round_idx)
        if k not in self.mr_props:
            raise RuntimeError(f"observe({k}) before propose({k})")
        labels = self.mr_props[k]["labels"]
        shown = {c: lab for c, lab in labels.items() if lab is not None}
        self._draw_round(plan, shown)
        rec = {"round": k, "labels": dict(labels), "drawn": dict(self._drawn_now), "critique": str(critique),
               "score": int(score), "plan_equal_proposal": plan == self.mr_props[k]["values"]}
        self.mr_obs.append(rec)
        self.rounds.append({"round": k, "shown_plan": dict(labels), "critique": str(critique), "score": int(score),
                            "jev": [], "drawn": dict(self._drawn_now),
                            "seconds": {"method": round(time.perf_counter() - t0, 4)}})
        self._seconds += time.perf_counter() - t0


    def _kind_counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for p in self.mr_props.values():
            for x in (p.get("kinds") or {}).values():
                out[x] = out.get(x, 0) + 1
        return out

    def stats(self) -> Stats:
        st = super().stats()
        m = self.mr_stats
        st.llm_calls += m.llm_calls
        st.llm_input_tokens += m.llm_input_tokens
        st.llm_output_tokens += m.llm_output_tokens
        st.extra["refiner"] = {"llm_calls": m.llm_calls, "llm_input_tokens": m.llm_input_tokens,
                               "llm_output_tokens": m.llm_output_tokens, "llm_seconds": round(m.seconds, 3),
                               "fallback_plans": int(m.extra.get("fallback_plans", 0)),
                               **{x: int(m.extra.get(x, 0)) for x in ("llm_invalid", "llm_unparsable", "llm_truncated",
                                                                      "llm_errors")},
                               "values": self._kind_counts(),
                               "new_rows": sum(len(self.cands.get(c, [])) - self.n_gemma_rows[c] for c in self.comps)}
        return st

    def trace(self) -> dict[str, Any]:
        base = super().trace()
        base["refiner"] = {
            "options": {"model_role": "llm", "max_tokens": self.max_tokens, "response": self.response,
                        "sampling": self.sampling or "role defaults", "brief_sha8": self.brief_sha8},
            "proposals": {str(k): {x: v for x, v in p.items() if x != "values"} for k, p in sorted(self.mr_props.items())},
            "observed": self.mr_obs, "llm_calls": self.caller.calls}
        return base
