from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

from . import b1_candidates as B
from .belief import (FLOOR, MENTION_CONTEXT, MENTION_FALSE, MENTION_QUESTION, MENTION_TRUE, NOT_ADDRESSED,
                     REJECTS_CURRENT, critique_request_two_stage, noul_probability, parse_critique_two_stage,
                     room_article)
from .editor import THRESHOLD, EditorMethod, statement_weight
from .loop import _r, two_stage_record
from .methods.base import Stats
from .prior_v4 import slug
from .schema import Attribute, Plan, Schema, Task, label as human_label

W = Path(__file__).resolve().parents[2]
MAIN_TABLE = str(Path(__file__).resolve().parent / "data" / "style_table_p1.json")
MAIN_CALIB = (-1.4396, 2.8083)
NARROW = ("evidence", "fixed", "none")
OV_TAG = "ps2.b1_ov"
RUN_DIR_ENV = "PS2_RUN_DIR"

OPTION_TEXT = ("label", "drawn")
DRAWN_FMT = "In the shown design this {attr} was drawn as follows. {drawn} Candidate description: {look}"
SENT_TAG = "ps2.b3_sent"
SENT_QUESTION = "Which sentence of `critique` says what the user wants for the {attr} of the {room}?"
SENT_CONTEXT = ("The user was shown a {room} and wrote `critique` about it. The options are the sentences of `critique`. "
                "Choose the sentence that best says what the user wants for the {attr}, or what the user dislikes about "
                "the current {attr}. Choose `none` if no sentence is about the {attr}.")
SENT_NONE = "No sentence of `critique` is about the {attr}."

SENTW_QUESTION = "Which sentence of `critique` says what the user wants the {attr} of the {room} to be?"
SENTW_CONTEXT = ("The user was shown a {room} and wrote `critique` about it. The options are the sentences of `critique`. "
                 "Choose the sentence that best says what the user wants the {attr} to be or to become. A sentence that "
                 "only says what the user dislikes about the current {attr} does not count. Choose `none` if no "
                 "sentence says what the user wants for the {attr}.")
SENTW_NONE = "No sentence of `critique` says what the user wants the {attr} to be."
DEFAULT_LABEL = "Realizer default"


INF_TRIG_ENV = "PS2_INF_TRIG"


INF_TRIGS = ("", "w", "wk")
INF_ATTACH0_ENV = "PS2_INF_ATTACH0"
INF_READ_ENV = "PS2_INF_READ"


INF_READS = ("hint", "persona", "look")
INF_HINT = (" If `critique` does not talk about the {attr} directly but describes the style, mood, colours or materials "
            "the user wants for the room, choose the option that fits that description best.")


INF_REQ_ENV = "PS2_INF_REQ"


INF_REP_ENV = "PS2_INF_REP"


INF_MOVE_ENV = "PS2_INF_MOVE"


INF_WEAK_ENV = "PS2_INF_WEAK"


INF_PASP_ENV = "PS2_INF_PASP"

INF_SENTP_ENV = "PS2_INF_SENTP"

INF_SENTP_TEXT = " A sentence that only praises the current {attr} does not count either."
INF_EXTRA_ENV = "PS2_INF_EXTRA"

INF_SOFTK_ENV = "PS2_INF_SOFTK"
INF_SILENT_ENV = "PS2_INF_SILENT"


INF_EXPLORE_ENV = "PS2_INF_EXPLORE"


INF_EXPLORE_ROUNDS = (1, 2)


INF_STSENT_ENV = "PS2_INF_STSENT"


INF_A0NC_ENV = "PS2_INF_A0NC"


INF_START_ENV = "PS2_INF_START"


INF_STARTS = ("", "mr1")
INF_START_NOCALL_ENV = "PS2_INF_START_NOCALL"
REALIZE_SEED = 0
_REALIZE_LOCK = threading.Lock()


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?;])\s+|\n+", str(text))
    return [p for p in (" ".join(x.split()) for x in parts) if p][:254]


def sentence_questions(comps: list[str], sents: list[str], room_label: str, wanted: bool = False) -> dict[str, Any]:
    q_t, c_t, n_t = (SENTW_QUESTION, SENTW_CONTEXT, SENTW_NONE) if wanted else (SENT_QUESTION, SENT_CONTEXT, SENT_NONE)
    qs: dict[str, Any] = {}
    for c in comps:
        at = human_label(c)
        crit = {f"s{i}": x for i, x in enumerate(sents)}
        crit["none"] = n_t.format(attr=at)
        qs[f"sent:{c}"] = {"type": "choice", "criteria": crit, "instructions": {
            "question": q_t.format(attr=at, room=room_label),
            "context": room_article(c_t, room_label).format(attr=at, room=room_label)}}
    return qs


class _Recorder:

    def __init__(self, client: Any):
        self.client, self.records = client, []

    def ask(self, state: Any, questions: Any, tag: str = "ps2", **kw: Any) -> Any:
        r = self.client.ask(state, questions, tag=tag, **kw)
        self.records.append(r.record())
        return r


def unique_labels(labels: list[str]) -> list[str]:
    seen = {slug(NOT_ADDRESSED), slug(REJECTS_CURRENT)}
    out = []
    for i, lab in enumerate(labels):
        base = " ".join(str(lab).split()) or f"Option {i + 1}"
        if not slug(base):
            base = f"Option {i + 1}"
        cand, n = base, 1
        while slug(cand) in seen:
            n += 1
            cand = f"{base} {n}"
        seen.add(slug(cand))
        out.append(cand)
    return out


def reinfer_request_labels(task: Task, history: list[tuple[dict[str, str], str, int]]) -> tuple[dict, dict]:
    from .prior_v4 import PERSONA_FIELDS, direct_request, topic
    from .reinfer import INSTR
    s = task.schema
    if not history:
        raise ValueError("re-inference needs at least one critique")
    _, qs = direct_request(task)
    for a in s.attributes:
        qs[a.name] = {"type": "choice", "instructions": INSTR.format(room=s.room_label, topic=topic(a.name)),
                      "criteria": qs[a.name]["criteria"]}
    state = {"room_type": s.room_label, "request": task.query,
             "persona": {k: task.persona.get(k) for k in PERSONA_FIELDS},
             "designs_shown": [{"round": i + 1, "design": dict(d), "feedback": str(c), "score": int(sc)}
                               for i, (d, c, sc) in enumerate(history)]}
    return state, qs


def neutral_value(room: str, attr: str) -> dict[str, Any]:
    from .realize.open import spec as OS
    return OS.neutral(room, attr)


class EditorB1Method(EditorMethod):
    name = "editor_b1"

    def __init__(self, K: int = 3, *, table: str | Path = MAIN_TABLE, stated_calib: tuple[float, float] = MAIN_CALIB,
                 prior: str = "direct", reinfer: bool = True, reinfer_tau: float = 0.2, reinfer_max_score: int | None = None,
                 reinfer_tau_mentioned: float | None = 0.2, reinfer_tau_decided: float | None = 0.7,
                 attach: str = "p3", prompt: str = "cover", narrow: str = "evidence", cache_dir: str | None = None,
                 gemma_max_tokens: int = 14000, gemma_timeout: float = 1200.0, client: Any = None,
                 backend_kw: dict[str, Any] | None = None, name: str | None = None, gemma_fn: Any = None,
                 option_text: str = "label", critique_candidates: bool = False, critique_wanted: bool = False,
                 param_keep: str = "none", backbone: str = "jev", backbone_kw: dict[str, Any] | None = None,
                 answer_log: bool = False):
        if param_keep != "none":
            raise ValueError(f"param_keep {param_keep!r}: only 'none' exists")
        self.param_keep = param_keep
        if option_text not in OPTION_TEXT:
            raise ValueError(f"option_text {option_text!r} not in {OPTION_TEXT}")
        if critique_candidates and option_text != "drawn":
            raise ValueError("critique_candidates=True needs option_text='drawn'")
        if critique_wanted and not critique_candidates:
            raise ValueError("critique_wanted=True needs critique_candidates=True")
        self.option_text, self.critique_candidates = option_text, bool(critique_candidates)
        self.inf_trig = os.environ.get(INF_TRIG_ENV, "")
        if self.inf_trig not in INF_TRIGS:
            raise ValueError(f"{INF_TRIG_ENV}={self.inf_trig!r} not in {INF_TRIGS}")
        a0 = os.environ.get(INF_ATTACH0_ENV, "")
        self.inf_attach0 = float(a0) if a0 else None
        self.inf_read = tuple(x for x in os.environ.get(INF_READ_ENV, "").split(",") if x)
        if any(x not in INF_READS for x in self.inf_read):
            raise ValueError(f"{INF_READ_ENV}={self.inf_read!r}: allowed {INF_READS}")
        if (self.inf_trig or self.inf_read) and not critique_candidates:
            raise ValueError("INF1 flags PS2_INF_TRIG / PS2_INF_READ need critique_candidates=True (V3/V4)")
        ex = os.environ.get(INF_EXPLORE_ENV, "")
        self.inf_explore_raw = ex
        self.inf_explore: tuple[int, float | None] | None = None
        if ex:
            n_s, _, m_s = ex.partition(":")
            self.inf_explore = (int(n_s), float(m_s) if m_s else None)
            if self.inf_explore[0] < 1:
                raise ValueError(f"{INF_EXPLORE_ENV}={ex!r}: N must be >= 1")
            if not critique_candidates:
                raise ValueError("INF2 flag PS2_INF_EXPLORE needs critique_candidates=True (V3/V4)")
        self.critique_wanted = bool(critique_wanted)
        self.inf_req = os.environ.get(INF_REQ_ENV, "") == "1"
        self.inf_rep = os.environ.get(INF_REP_ENV, "") in ("1", "soft", "softall")
        self.inf_rep_soft = os.environ.get(INF_REP_ENV, "") in ("soft", "softall")
        self.inf_rep_all = os.environ.get(INF_REP_ENV, "") == "softall"
        self.inf_silent_v = os.environ.get(INF_SILENT_ENV, "")
        self.inf_silent0 = self.inf_silent_v in ("0", "0m", "0a")
        self.inf_silent_m = self.inf_silent_v in ("0m", "0a")
        self.inf_move = os.environ.get(INF_MOVE_ENV, "") == "1"
        self.inf_weak = os.environ.get(INF_WEAK_ENV, "") == "1"
        self.inf_pasp = os.environ.get(INF_PASP_ENV, "") == "1"
        self.inf_sentp = os.environ.get(INF_SENTP_ENV, "") == "1"
        self.inf_softk = os.environ.get(INF_SOFTK_ENV, "") == "1"
        self.inf_stsent = os.environ.get(INF_STSENT_ENV, "") == "1"
        self.inf_a0nc = os.environ.get(INF_A0NC_ENV, "") == "1"
        if os.environ.get(INF_A0NC_ENV, "") not in ("", "1"):
            raise ValueError(f"{INF_A0NC_ENV}={os.environ.get(INF_A0NC_ENV)!r}: allowed '' or '1'")
        if self.inf_a0nc and not critique_candidates:
            raise ValueError("DV7A flag PS2_INF_A0NC needs critique_candidates=True (V3/V4)")
        if os.environ.get(INF_STSENT_ENV, "") not in ("", "1"):
            raise ValueError(f"{INF_STSENT_ENV}={os.environ.get(INF_STSENT_ENV)!r}: allowed '' or '1'")
        if self.inf_stsent and not critique_candidates:
            raise ValueError("DV7A flag PS2_INF_STSENT needs critique_candidates=True (V3/V4)")
        self.inf_start = os.environ.get(INF_START_ENV, "")
        if self.inf_start not in INF_STARTS:
            raise ValueError(f"{INF_START_ENV}={self.inf_start!r} not in {INF_STARTS}")
        if os.environ.get(INF_START_NOCALL_ENV, "") not in ("", "1"):
            raise ValueError(f"{INF_START_NOCALL_ENV}={os.environ.get(INF_START_NOCALL_ENV)!r}: allowed '' or '1'")
        self.inf_start_nocall = os.environ.get(INF_START_NOCALL_ENV, "") == "1"
        if self.inf_start_nocall and not self.inf_start:
            raise ValueError(f"{INF_START_NOCALL_ENV} needs {INF_START_ENV}")
        ex = os.environ.get(INF_EXTRA_ENV, "")
        self.inf_extra = (int(ex.split(":")[0]), float(ex.split(":")[1])) if ex else None
        for e in (INF_REQ_ENV, INF_MOVE_ENV, INF_WEAK_ENV, INF_PASP_ENV, INF_SENTP_ENV):
            if os.environ.get(e, "") not in ("", "1"):
                raise ValueError(f"{e}={os.environ.get(e)!r}: allowed '' or '1'")
        if os.environ.get(INF_REP_ENV, "") not in ("", "1", "soft", "softall"):
            raise ValueError(f"{INF_REP_ENV}={os.environ.get(INF_REP_ENV)!r}: allowed '', '1', 'soft' or 'softall'")
        if os.environ.get(INF_SILENT_ENV, "") not in ("", "0", "0m", "0a"):
            raise ValueError(f"{INF_SILENT_ENV}={os.environ.get(INF_SILENT_ENV)!r}: allowed '', '0', '0m' or '0a'")
        if (self.inf_rep or self.inf_move or self.inf_weak or self.inf_sentp) and not critique_wanted:
            raise ValueError("INF2-4 flags PS2_INF_REP / MOVE / WEAK / SENTP need critique_wanted=True (V4)")
        if prior != "direct":
            raise ValueError("editor_b1 needs prior='direct' (the conditioned prior's style table is keyed by schema values)")
        if attach not in B.RULES:
            raise ValueError(f"attach {attach!r} not in {B.RULES}")
        if prompt not in B.PROMPTS:
            raise ValueError(f"prompt {prompt!r} not in {B.PROMPTS}")
        if narrow not in NARROW:
            raise ValueError(f"narrow {narrow!r} not in {NARROW}")
        if answer_log and (backbone == "jev" or backbone in ("d3",)):
            raise ValueError("answer_log needs an LLM backbone")
        bb = {} if backbone == "jev" else {"backbone": backbone, "backbone_kw": backbone_kw}
        super().__init__(K, table=table, stated_calib=stated_calib, prior="direct", client=client, backend_kw=backend_kw,
                         name=name, reinfer=reinfer, reinfer_tau=reinfer_tau, reinfer_max_score=reinfer_max_score,
                         reinfer_tau_mentioned=reinfer_tau_mentioned, reinfer_tau_decided=reinfer_tau_decided, **bb)
        if backbone == "jev" and backbone_kw:
            raise ValueError("backbone_kw needs an LLM backbone")
        self.answer_log = bool(answer_log)
        self._alog: Any = None
        self.attach_rule, self.prompt, self.narrow = attach, prompt, narrow
        if self.inf_silent0:
            self.reinfer_tau = None
            if self.inf_silent_m:
                self.reinfer_tau_mentioned = None
            if self.inf_silent_v == "0a":
                self.reinfer_tau_decided = None
        self.cache_dir = cache_dir
        self.gemma_max_tokens, self.gemma_timeout = int(gemma_max_tokens), float(gemma_timeout)
        self._gemma_fn = gemma_fn


    def _cache_file(self, public: dict[str, Any], seed: int, brief: str) -> Path:
        root = self.cache_dir or (str(Path(os.environ[RUN_DIR_ENV]) / "b1_cache") if os.environ.get(RUN_DIR_ENV) else None)
        if root is None:
            raise ValueError(f"editor_b1 needs cache_dir or env {RUN_DIR_ENV} (set by ps2.runner.run)")
        bsha = hashlib.sha256(brief.encode()).hexdigest()[:8]
        return Path(root) / "gemma" / f"{public['instance_id']}__s{int(seed)}__{self.prompt}__{bsha}.json"

    def _generate(self, public: dict[str, Any], seed: int) -> dict[str, Any]:
        from .t2s.conditions import base_text
        brief = base_text(public)
        f = self._cache_file(public, seed, brief)
        if f.exists():
            rec = json.loads(f.read_text())
            if rec.get("brief") != brief:
                raise ValueError(f"Gemma cache {f} holds another brief")
            return {**rec, "cache": "hit", "file": str(f)}
        bsha = hashlib.sha256(brief.encode()).hexdigest()[:8]
        gseed = B.seed_of("b1", self.prompt, bsha, int(seed))
        msgs = [{"role": "user", "content": B.prompt_text(brief, self.prompt)}]
        t0 = time.time()
        if self._gemma_fn is not None:
            r = self._gemma_fn(msgs, gseed)
            model = "test"
        else:
            from . import llm
            r = llm.chat("llm", msgs, max_tokens=self.gemma_max_tokens, seed=gseed, timeout=self.gemma_timeout)
            model = llm.ENDPOINTS["llm"].model
        obj = B.parse_obj(r.content)
        rec = {"instance_id": str(public["instance_id"]), "seed": int(seed), "prompt": self.prompt, "brief": brief,
               "brief_sha8": bsha, "gemma_seed": gseed, "model": model, "max_tokens": self.gemma_max_tokens,
               "finish": r.finish_reason, "prompt_tokens": int(r.prompt_tokens), "completion_tokens": int(r.completion_tokens),
               "wall_s": round(time.time() - t0, 1), "ok": bool(B.aspects_of(obj)),
               "directions": obj.get("directions") if isinstance(obj, dict) else None, "aspects": B.aspects_of(obj),
               "raw": r.content}
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f".{f.name}.{os.getpid()}.part")
        tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
        os.replace(tmp, f)
        return {**rec, "cache": "miss", "file": str(f)}

    def _make_client(self) -> Any:
        if self._alog is not None:
            return self._alog
        return super()._make_client()

    def _answer_log_file(self) -> Path:
        run = os.environ.get(RUN_DIR_ENV) or (str(Path(self.cache_dir).parent) if self.cache_dir else None)
        if run is None:
            raise ValueError(f"answer_log needs env {RUN_DIR_ENV} or cache_dir")
        ksha = hashlib.sha256(json.dumps([self.backbone, self._backbone_kw], sort_keys=True).encode()).hexdigest()[:8]
        g = self.gen
        return (Path(run) / "bb_answers" / f"{self.backbone}_{ksha}"
                / f"{g['instance_id']}__s{int(g['seed'])}__{g['prompt']}__{g['brief_sha8']}.jsonl.gz")

    def reset(self, public: dict[str, Any], schema: dict[str, Any], seed: int) -> None:
        t0 = time.perf_counter()
        if self.answer_log:
            from .judges_backend import AnswerLog
            self._alog = AnswerLog(self._client)
            self._bb_written: dict[str, Any] | None = None
        room = str(public["room_type"])
        self.room, self.seed_ = room, int(seed)
        self.comps = list(schema["attributes"])
        self.gen = self._generate(public, seed)
        aspects = list(self.gen["aspects"])[:B.NA]
        self._pre_jev: list[dict[str, Any]] = []
        self.map_probs: list[dict[str, float]] = []
        if aspects:
            st, qs = B.map_questions(room, self.comps, aspects)
            r = self._make_client().ask(st, qs, tag=B.MAP_TAG)
            self._pre_jev.append(r.record())
            self.map_probs = [{k: float(v) for k, v in (r.answers[q].get("probabilities") or {}).items()} for q in qs]
        self.attached = B.attach(self.comps, self.map_probs, self.attach_rule)
        if self.inf_attach0 is not None:
            for c in self.comps:
                if not self.attached[c]:
                    best = max(((float(p.get(c, 0.0)), i) for i, p in enumerate(self.map_probs[:B.NA])), default=(0.0, None))
                    if best[1] is not None and best[0] > 0.0 and best[0] >= self.inf_attach0:
                        self.attached[c] = [(best[1], best[0], "extra0")]
        if self.inf_extra is not None:
            kx, thr = self.inf_extra
            for c in self.comps:
                if not self.attached[c]:
                    continue
                have = {i for i, _, _ in self.attached[c]}
                more = sorted(((float(p.get(c, 0.0)), i) for i, p in enumerate(self.map_probs[:B.NA]) if i not in have),
                              reverse=True)
                self.attached[c] = list(self.attached[c]) + [(i, p, "extra2") for p, i in more[:kx] if p > 0.0 and p >= thr]

        self.cands: dict[str, list[dict[str, Any]]] = {}
        for c in self.comps:
            rows = []
            for i, _, how in self.attached[c]:
                for z in [z for z in (aspects[i].get("candidates") or []) if isinstance(z, dict)
                          and str(z.get("label") or "").strip()][:B.NC]:
                    rows.append({"orig": str(z["label"]).strip(), "look": str(z.get("look") or "").strip(),
                                 "hex": z.get("hex"), "aspect": str(aspects[i].get("aspect", "")), "aspect_index": i,
                                 "how": how})
            if len(rows) >= 2:
                for row, lab in zip(rows, unique_labels([r_["orig"] for r_ in rows])):
                    row["label"] = lab
                self.cands[c] = rows
        self.decided_comps = [c for c in self.comps if c in self.cands]
        self.defaults = {c: neutral_value(room, c) for c in self.comps if c not in self.cands}
        ep = {"attributes": {c: [r_["label"] for r_ in self.cands[c]] for c in self.decided_comps},
              "descriptions": {c: {r_["label"]: r_["look"] or r_["label"] for r_ in self.cands[c]} for c in self.decided_comps},
              "version": schema.get("version")}
        self.empty = not self.decided_comps
        super().reset(public, ep, seed)
        self.ov: dict[tuple[str, str], dict[str, Any]] = {}
        self.ov_trace: dict[str, dict[str, Any]] = {}
        self.hist: list[tuple[dict[str, str], str, int]] = []

        self.version = schema.get("version")
        self._metas: dict[str, dict[str, Any]] = {}
        self._drawn_now: dict[str, str] = {}
        self.drawn_last: dict[tuple[str, str], str] = {}
        self.shown_vals: dict[str, list[str]] = {}
        self.crit_new: dict[str, list[str]] = {}
        self.default_opt: dict[str, str] = {}
        self._last_answers: dict[str, Any] = {}
        self._w_prev: dict[str, float] = {}
        self.explore_log: dict[str, dict[str, Any]] = {}
        self._addressed: set[str] = set()
        if getattr(self, "inf_start", ""):
            self.start_rec: dict[str, Any] | None = None
            self.start_labels: dict[str, str] = {}
            self._st_addr: set[str] = set()
        self._seconds = time.perf_counter() - t0

    def _start(self) -> Plan:
        if not getattr(self, "inf_pasp", False):
            return super()._start()

        keep_task = self.task
        attrs = []
        for a in self.schema.attributes:
            rows = self.cands[a.name]
            if len({r_["aspect"] for r_ in rows}) >= 2:
                ds = tuple(f"{r_['aspect']}: {r_['look'] or r_['label']}" for r_ in rows)
                a = Attribute(a.name, a.values, ds)
            attrs.append(a)
        self.task = replace(self.task, schema=Schema(self.schema.room_type, tuple(attrs)))
        try:
            return super()._start()
        finally:
            self.task = keep_task


    def _cand(self, comp: str, label: str) -> dict[str, Any]:
        return next(r_ for r_ in self.cands[comp] if r_["label"] == label)

    def _plan_values(self, plan: Plan | None) -> dict[str, Any]:
        labels = {} if plan is None else self.schema.plan_dict(plan)
        dopt = getattr(self, "default_opt", {})
        for c in [c for c, lab in labels.items() if dopt.get(c) == lab]:
            del labels[c]
        need = [(c, lab) for c, lab in labels.items() if (c, lab) not in self.ov]
        if need:
            rec = _Recorder(self.eng.client)
            from .realize import open_values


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
        return {c: copy.deepcopy(self.ov[(c, labels[c])] if c in labels else self.defaults[c]) for c in self.comps}

    def propose(self, round_idx: int) -> dict[str, Any]:
        t0 = time.perf_counter()
        k = int(round_idx)
        if self.empty:
            if not self.rounds:
                self.rounds.append({"round": 0, "jev": list(self._pre_jev), "empty": True})
            self._seconds += time.perf_counter() - t0
            return copy.deepcopy(self.defaults)
        if k == 1 and 1 not in self.proposals:
            self.proposals[1] = self._start()
            self.rounds[0]["jev"][:0] = self._pre_jev
            if getattr(self, "inf_start", ""):
                self.proposals[1] = self._start_pick()
            if self.inf_explore is not None:
                self.proposals[1] = self._explore(1, self.proposals[1])
                self.rounds[0]["explore_shown"] = {c: e["shown"] for c, e in self.explore_log.items() if e["round"] == 1}
        if k not in self.proposals:
            raise RuntimeError(f"propose({k}) before observe({k - 1})")
        out = self._plan_values(self.proposals[k])
        self._seconds += time.perf_counter() - t0
        return out

    def _shown(self, plan: dict[str, Any]) -> Plan:
        idx = []
        for a in self.schema.attributes:
            v = plan[a.name]
            lab = v["label"] if isinstance(v, dict) else v
            if a.name in getattr(self, "default_opt", {}) and v == self.defaults.get(a.name):
                lab = self.default_opt[a.name]
            if lab not in a.values:
                raise ValueError(f"shown value {lab!r} of {a.name!r} is not an option of the episode schema")
            idx.append(a.values.index(lab))
        return tuple(idx)


    def _narrow(self, w: list[float]) -> dict[str, Any]:
        if self.narrow == "none":
            return {}
        s, st = self.schema, self.state
        assert st is not None
        cut: dict[int, list[int]] = {}
        for a, at in enumerate(s.attributes):
            n = len(at.values)
            if n <= 2 or (self.narrow == "evidence" and w[a] < THRESHOLD):
                continue
            pos = {v: i for i, v in enumerate(st.ranks[a])}
            order = sorted(range(n), key=lambda v: (-float(st.votes[a][v]), pos[v]))
            keep = set(order[:max(2, math.ceil(n / 2))])
            d = st.decided(a)
            if d is not None:
                keep.add(d)
            keep |= {i for i, v in enumerate(at.values) if v in self.crit_new.get(at.name, ())}
            if len(keep) < n:
                cut[a] = sorted(keep)
        info: dict[str, Any] = {}
        attrs = list(s.attributes)
        for a, keep in cut.items():
            at = attrs[a]
            new = {old: i for i, old in enumerate(keep)}
            info[at.name] = {"w": _r(w[a], 4), "n_before": len(at.values), "n_after": len(keep),
                             "removed": [v for i, v in enumerate(at.values) if i not in new]}
            attrs[a] = Attribute(at.name, tuple(at.values[i] for i in keep),
                                 None if at.descriptions is None else tuple(at.descriptions[i] for i in keep))
            st.votes[a] = np.asarray(st.votes[a][keep], float)
            st.ranks[a] = [new[v] for v in st.ranks[a] if v in new]
            st.seen[a] = {new[v] for v in st.seen[a] if v in new}
            st.requested[a] = {new[v] for v in st.requested[a] if v in new}
            if a in st.held:
                t, dd = st.held[a]
                if t in new and (dd is None or dd in new):
                    st.held[a] = (new[t], None if dd is None else new[dd])
                else:
                    del st.held[a]
                    info[at.name]["hold_dropped"] = True
            self.base_logp[a] = np.asarray(self.base_logp[a][keep], float)
        if cut:
            self.schema = Schema(s.room_type, tuple(attrs))
            self.task = replace(self.task, schema=self.schema)
            self.eng.task, self.eng.schema = self.task, self.schema
        return info


    def _scene_meta(self, plan: dict[str, Any]) -> dict[str, Any]:
        key = hashlib.sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if key not in self._metas:
            from .runner.episode import make_realize
            fn = make_realize(str(self.version or "v4"))
            with _REALIZE_LOCK:
                sc = fn(self.room, copy.deepcopy(plan), REALIZE_SEED)
            self._metas[key] = sc.get("meta") or {}
        return self._metas[key]

    def _draw_round(self, plan: dict[str, Any], shown_dict: dict[str, str]) -> None:
        from .b3_drawn import drawn_text
        meta = self._scene_meta(plan)
        self._drawn_now = {c: drawn_text(self.room, c, plan[c], meta) for c in self.comps}
        for c, lab in shown_dict.items():
            self.drawn_last[(c, lab)] = self._drawn_now[c]
            if lab not in self.shown_vals.setdefault(c, []):
                self.shown_vals[c].append(lab)

    def _desc_drawn(self, comp: str, lab: str) -> str:
        look = self._cand(comp, lab)["look"] or lab
        return DRAWN_FMT.format(attr=human_label(comp), drawn=self.drawn_last[(comp, lab)].strip(), look=look)

    def _described(self, repl: dict[str, dict[str, str]]) -> Schema:
        attrs = []
        for a in self.schema.attributes:
            r_ = repl.get(a.name) or {}
            if r_:
                ds = list(a.descriptions) if a.descriptions is not None else [None] * len(a.values)
                a = Attribute(a.name, a.values, tuple(r_.get(v, d) for v, d in zip(a.values, ds)))
            attrs.append(a)
        return Schema(self.schema.room_type, tuple(attrs))

    def _read(self, shown: Plan, critique: str) -> tuple[list[tuple[float, np.ndarray]], Any, Any]:
        if self.option_text == "label":
            return super()._read(shown, critique)
        s = self.schema
        tmp = self._described({a.name: {a.values[int(v)]: self._desc_drawn(a.name, a.values[int(v)])}
                               for a, v in zip(s.attributes, shown)})
        if "persona" in self.inf_read:
            from .prior_v4 import PERSONA_FIELDS
            state, qs = critique_request_two_stage(tmp, shown, critique,
                                                   persona={k: self.task.persona.get(k) for k in PERSONA_FIELDS})
        else:
            state, qs = critique_request_two_stage(tmp, shown, critique)
        if "hint" in self.inf_read:
            for a in s.attributes:
                ins = qs[f"crit:{a.name}"]["instructions"]
                ins["context"] = ins["context"] + INF_HINT.format(attr=a.label)
        if "look" in self.inf_read:
            for a, v in zip(s.attributes, shown):
                lab = a.values[int(v)]
                qs[f"crit:{a.name}"]["criteria"][lab] = self._cand(a.name, lab)["look"] or lab
        if self.critique_candidates:
            rl = s.room_label
            names = {a.name for a in s.attributes}
            for c in [c for c in self.comps if c not in names]:
                at = human_label(c)
                qs[f"ment:{c}"] = {
                    "type": "noul",
                    "instructions": {"question": MENTION_QUESTION.format(attr=at, room=rl),
                                     "context": room_article(MENTION_CONTEXT, rl).format(attr=at, room=rl),
                                     "current": self._drawn_now[c]},
                    "criteria": {"true": MENTION_TRUE.format(attr=at), "false": MENTION_FALSE.format(attr=at)}}
        r = self.eng.client.ask(state, qs, tag="ps2.crit")
        self._last_answers = dict(r.answers)
        ev = parse_critique_two_stage(s, r.answers, FLOOR, shown=shown, obs_model="flat")
        return [(float(m), np.asarray(c, float)) for m, c in zip(ev.mention, ev.content)], r, ev

    def _reinfer_task(self) -> Task:
        if self.option_text == "label":
            return self.task
        repl = {a.name: {v: self._desc_drawn(a.name, v) for v in self.shown_vals.get(a.name, []) if v in a.values}
                for a in self.schema.attributes}
        return replace(self.task, schema=self._described(repl))


    def _triggers(self, shown: Plan, reading: list[tuple[float, np.ndarray]]) -> list[dict[str, Any]]:
        s = self.schema
        out: dict[str, dict[str, Any]] = {}
        for at, v, (mu, pc) in zip(s.attributes, shown, reading):
            v, n = int(v), len(at.values)
            w = statement_weight(mu, pc, v)
            top = int(np.argmax(pc))
            other = max((float(pc[i]) for i in range(n) if i != v), default=0.0)
            if (getattr(self, "inf_a0nc", False) and float(mu) >= THRESHOLD
                    and any(r_["how"] == "extra0" for r_ in self.cands[at.name])
                    and all(r_["how"] == "extra0" for r_ in self.cands[at.name]
                            if r_["how"] not in ("critique", "default"))):
                out[at.name] = {"rule": "a0nc", "w": _r(w, 4), "mention": _r(mu, 4), "p_shown": _r(pc[v], 4),
                                "p_rejects": _r(pc[n], 4), "p_other_max": _r(other, 4)}
            elif w >= THRESHOLD and top != v and other < 0.5:
                out[at.name] = {"rule": "rejected", "w": _r(w, 4), "p_shown": _r(pc[v], 4), "p_rejects": _r(pc[n], 4),
                                "p_other_max": _r(other, 4)}
            elif (self.inf_trig and w >= THRESHOLD and top == v and other < 0.5
                  and (self.inf_trig == "w" or float(pc[v]) < 0.5)):
                out[at.name] = {"rule": "kept", "w": _r(w, 4), "p_shown": _r(pc[v], 4), "p_rejects": _r(pc[n], 4),
                                "p_other_max": _r(other, 4)}
            elif (self.inf_rep and w >= THRESHOLD and top == v and other < 0.5
                  and (self.inf_rep_all or self._w_prev.get(at.name, 0.0) >= THRESHOLD)):
                out[at.name] = {"rule": "repeat", "w": _r(w, 4), "p_shown": _r(pc[v], 4), "p_rejects": _r(pc[n], 4),
                                "p_other_max": _r(other, 4), "w_prev": _r(self._w_prev.get(at.name, 0.0), 4)}
            elif self.inf_move and w >= THRESHOLD and top != v and top < n and other >= 0.5:
                out[at.name] = {"rule": "moved", "w": _r(w, 4), "p_shown": _r(pc[v], 4), "p_rejects": _r(pc[n], 4),
                                "p_other_max": _r(other, 4)}
            elif (self.inf_weak and w >= THRESHOLD
                  and all(r_["how"] in ("extra", "extra0") for r_ in self.cands[at.name]
                          if r_["how"] not in ("critique", "default"))):
                out[at.name] = {"rule": "weak", "w": _r(w, 4), "p_shown": _r(pc[v], 4), "p_rejects": _r(pc[n], 4),
                                "p_other_max": _r(other, 4)}
        names = {a.name for a in s.attributes}
        for c in [c for c in self.comps if c not in names]:
            q = self._last_answers.get(f"ment:{c}")
            if q is not None:
                mu = noul_probability(q, FLOOR)
                if mu >= THRESHOLD:
                    out[c] = {"rule": "no_candidate", "w": _r(mu, 4)}
        return [{"comp": c, **out[c]} for c in self.comps if c in out]

    def _add_critique_candidates(self, k: int, trig: list[dict[str, Any]], critique: str) -> tuple[dict, list]:
        sents = sentences(critique)
        if not trig or not sents:
            return {}, []
        rl = self.schema.room_label
        qs = sentence_questions([t["comp"] for t in trig], sents, rl, wanted=self.critique_wanted)
        if getattr(self, "inf_sentp", False):
            for t in trig:
                ins = qs[f"sent:{t['comp']}"]["instructions"]
                ins["context"] = ins["context"] + INF_SENTP_TEXT.format(attr=human_label(t["comp"]))
        r = self.eng.client.ask({"room_type": rl, "critique": critique}, qs, tag=SENT_TAG)
        info: dict[str, Any] = {}
        attrs, st = list(self.schema.attributes), self.state
        assert st is not None
        for t in trig:
            c = t["comp"]
            probs = r.answers[f"sent:{c}"].get("probabilities") or {}
            keys = list(qs[f"sent:{c}"]["criteria"])
            best = max(keys, key=lambda x: (float(probs.get(x, 0.0)), -keys.index(x)))
            info[c] = {**{x: t[x] for x in t if x != "comp"}, "choice": best, "p": _r(float(probs.get(best, 0.0)), 4)}
            if best == "none":
                continue
            text = sents[int(best[1:])]
            idx = next((i for i, a in enumerate(attrs) if a.name == c), None)
            old = list(attrs[idx].values) if idx is not None else [DEFAULT_LABEL]
            lab = unique_labels(old + [text])[-1]
            row = {"orig": text, "look": text, "hex": None, "aspect": B.human(c), "aspect_index": None,
                   "how": "critique", "round": k, "label": lab}
            if self.critique_wanted:
                from .realize.open_values import VOICE_USER
                row["voice"] = VOICE_USER
            if idx is None:
                d_txt = self._drawn_now.get(c) or DEFAULT_LABEL
                self.cands[c] = [{"orig": None, "look": d_txt, "hex": None, "aspect": B.human(c), "aspect_index": None,
                                  "how": "default", "label": DEFAULT_LABEL}, row]
                attrs.append(Attribute(c, (DEFAULT_LABEL, lab), (d_txt, text)))
                idx = len(attrs) - 1
                st.votes.append(np.zeros(2))
                st.ranks.append([1, 0])
                st.stated.append(False)
                st.seen.append({0})
                st.requested.append(set())
                self.base_logp.append(np.log(np.array([0.5, 0.5])))
                self.default_opt[c] = DEFAULT_LABEL
                self.decided_comps.append(c)
                self.drawn_last[(c, DEFAULT_LABEL)] = d_txt
                self.shown_vals.setdefault(c, []).append(DEFAULT_LABEL)
            else:
                a = attrs[idx]
                ds = a.descriptions if a.descriptions is not None else tuple(a.values)
                attrs[idx] = Attribute(c, a.values + (lab,), tuple(ds) + (text,))
                self.cands[c].append(row)
                st.votes[idx] = np.append(st.votes[idx], 0.0)
                st.ranks[idx] = [len(a.values)] + list(st.ranks[idx])
                self.base_logp[idx] = np.append(self.base_logp[idx], math.log(FLOOR))
            self.crit_new.setdefault(c, []).append(lab)
            if not ((getattr(self, "inf_rep_soft", False) and t.get("rule") == "repeat")
                    or (getattr(self, "inf_softk", False) and t.get("rule") == "kept")):
                st.held[idx] = (len(attrs[idx].values) - 1, st.decided(idx))
            info[c]["added"] = lab
        self.schema = Schema(self.schema.room_type, tuple(attrs))
        self.task = replace(self.task, schema=self.schema)
        self.eng.task, self.eng.schema = self.task, self.schema
        return info, [r.record()]


    def _explore(self, k: int, plan: Plan) -> Plan:
        if self.inf_explore is None or k not in INF_EXPLORE_ROUNDS or k > self.K:
            return plan
        st, s = self.state, self.schema
        assert st is not None
        n_max, m_max = self.inf_explore
        dopt = getattr(self, "default_opt", {})
        cand = []
        for a, at in enumerate(s.attributes):
            c = at.name
            if (c in self._addressed or c in self.explore_log or c in self.crit_new or c in dopt or st.stated[a]
                    or st.decided(a) is not None or a in st.held or st.requested[a] or len(at.values) < 2):
                continue
            v1 = int(plan[a])
            v2 = next((int(v) for v in st.ranks[a] if int(v) != v1 and st.votes[a][v] > -THRESHOLD), None)
            if v2 is None:
                continue
            lp = np.asarray(self.base_logp[a], float)
            p = np.exp(lp - lp.max())
            p = p / p.sum()
            m = float(p[v1] - p[v2])
            if m_max is not None and m > m_max:
                continue
            cand.append((m, a, v1, v2))
        cand.sort(key=lambda x: (x[0], x[1]))
        out = list(plan)
        for m, a, v1, v2 in cand[:n_max]:
            at = s.attributes[a]
            out[a] = v2
            self.explore_log[at.name] = {"round": k, "belief": at.values[v1], "shown": at.values[v2],
                                         "margin": _r(m, 4), "outcome": None}
        return tuple(out)

    def _explore_resolve(self, k: int, shown: Plan, reading: list[tuple[float, np.ndarray]]) -> dict[str, Any]:
        st, s = self.state, self.schema
        assert st is not None
        info: dict[str, Any] = {}
        for a, (at, v, (mu, pc)) in enumerate(zip(s.attributes, shown, reading)):
            c, v = at.name, int(v)
            w = statement_weight(mu, pc, v)
            e = self.explore_log.get(c)
            if e is not None and e["outcome"] is None and e["round"] == k and at.values[v] == e["shown"]:
                if w < THRESHOLD:
                    st.ranks[a] = [v] + [x for x in st.ranks[a] if int(x) != v]
                    e["outcome"] = "silent_moved"
                else:
                    e["outcome"] = "approved" if int(np.argmax(pc)) == v else "objected"
                e["w"] = _r(w, 4)
                info[c] = dict(e)
            if w >= THRESHOLD:
                self._addressed.add(c)
        return info


    def _start_pick(self) -> Plan:
        from . import start_pick as SP
        from .editor import EditorState
        res = SP.pick(self)
        st0, s0 = self.state, self.schema
        assert st0 is not None
        prior_plan = s0.plan_dict(st0.plan())
        rec: dict[str, Any] = {**res["record"], "labels": res["labels"], "kinds": res["kinds"],
                               "analysis": res["analysis"], "prior_plan": prior_plan}
        self.start_rec, self.start_labels = rec, {}
        if res["labels"] is None:
            rec["fallback"] = True
            self.rounds[0]["start_pick"] = rec
            return st0.plan()
        attrs = list(s0.attributes)
        names = [a.name for a in attrs]
        ranks = [list(r) for r in st0.ranks]
        stated = list(st0.stated)
        base = [np.asarray(x, float) for x in self.base_logp]
        added: dict[str, str] = {}
        joined: list[str] = []
        for c in self.comps:
            lab = res["labels"][c]
            if c in names:
                a = names.index(c)
                at = attrs[a]
                ds = tuple(at.descriptions) if at.descriptions is not None else tuple(at.values)
                if lab is None:
                    lab = unique_labels(list(at.values) + [DEFAULT_LABEL])[-1]
                    self.cands[c].append({"orig": None, "look": DEFAULT_LABEL, "hex": None, "aspect": B.human(c),
                                          "aspect_index": None, "how": "default", "label": lab})
                    self.default_opt[c] = lab
                    self.defaults[c] = neutral_value(self.room, c)
                    attrs[a] = Attribute(c, at.values + (lab,), ds + (DEFAULT_LABEL,))
                    base[a] = np.append(base[a], math.log(FLOOR))
                    added[c] = lab
                elif lab not in at.values:
                    row = res["new_rows"][c]
                    if slug(lab) in {slug(x) for x in at.values}:
                        raise ValueError(f"start pick {lab!r} of {c!r} collides with a value slug")
                    self.cands[c].append(row)
                    attrs[a] = Attribute(c, at.values + (lab,), ds + (row["look"] or lab,))
                    base[a] = np.append(base[a], math.log(FLOOR))
                    added[c] = lab
                v = attrs[a].values.index(lab)
                ranks[a] = [v] + [x for x in ranks[a] if x != v]
                self.start_labels[c] = lab
            elif lab is not None:
                row = res["new_rows"][c]
                if slug(lab) == slug(DEFAULT_LABEL):
                    raise ValueError(f"start pick {lab!r} of {c!r} collides with {DEFAULT_LABEL!r}")
                j = sum(1 for x in names if self.comps.index(x) < self.comps.index(c))
                self.cands[c] = [{"orig": None, "look": DEFAULT_LABEL, "hex": None, "aspect": B.human(c),
                                  "aspect_index": None, "how": "default", "label": DEFAULT_LABEL}, row]
                attrs.insert(j, Attribute(c, (DEFAULT_LABEL, lab), (DEFAULT_LABEL, row["look"] or lab)))
                names.insert(j, c)
                ranks.insert(j, [1, 0])
                stated.insert(j, False)
                base.insert(j, np.log(np.array([0.5, 0.5])))
                self.decided_comps.insert(j, c)
                self.default_opt[c] = DEFAULT_LABEL
                self.start_labels[c] = lab
                joined.append(c)
        assert self.decided_comps == names, (self.decided_comps, names)
        self.schema = Schema(s0.room_type, tuple(attrs))
        self.task = replace(self.task, schema=self.schema)
        self.eng.task, self.eng.schema = self.task, self.schema
        self.base_logp = base
        self.state = EditorState(ranks, stated, no_residual=self.no_residual)
        plan = self.state.plan()
        got = self.schema.plan_dict(plan)
        assert all(got[c] == lab for c, lab in self.start_labels.items()), (got, self.start_labels)
        rec.update(added=added, joined=joined,
                   differs=sorted(c for c, lab in self.start_labels.items() if prior_plan.get(c) != lab))
        self.rounds[0]["start_pick"] = rec
        self.rounds[0]["next_plan"] = got
        return plan

    def _start_named(self, w: list[float]) -> list[int | None]:
        for at, x in zip(self.schema.attributes, w):
            if x >= THRESHOLD:
                self._st_addr.add(at.name)
        out: list[int | None] = []
        for at in self.schema.attributes:
            lab = self.start_labels.get(at.name)
            ok = lab is not None and at.name not in self._st_addr and lab in at.values
            out.append(at.values.index(lab) if ok else None)
        return out


    def observe(self, round_idx: int, plan: dict[str, Any], critique: str, score: int) -> None:
        t0 = time.perf_counter()
        k = int(round_idx)
        if self.empty:
            self.rounds.append({"round": k, "critique": str(critique), "score": int(score), "jev": [], "empty": True})
            self._seconds += time.perf_counter() - t0
            return
        s = self.schema
        assert self.state is not None
        shown = self._shown(plan)
        s_before = s
        shown_labels, shown_dict = s.plan_labels(shown), s.plan_dict(shown)
        if self.option_text == "drawn":
            self._draw_round(plan, shown_dict)
        reading, r, ev = self._read(shown, str(critique))
        two = two_stage_record(self.eng, ev)
        trig = self._triggers(shown, reading) if self.critique_candidates else []
        stsent_dropped = None
        if getattr(self, "inf_stsent", False) and trig:
            st_names = {a.name for a, f in zip(s.attributes, self.state.stated) if f}
            stsent_dropped = {t["comp"]: t["rule"] for t in trig if t["comp"] in st_names}
            trig = [t for t in trig if t["comp"] not in st_names]
        self.state.add(shown, reading)
        ex_info = self._explore_resolve(k, shown, reading) if self.inf_explore is not None else None
        jev = [r.record()]
        w = [statement_weight(m, c, int(v)) for (m, c), v in zip(reading, shown)]
        req: dict[str, str] = {}
        if self.inf_req:
            for at, v, (mu, pc), wa in zip(s.attributes, shown, reading, w):
                top = int(np.argmax(pc))
                if wa >= THRESHOLD and top < len(at.values) and top != int(v):
                    req[at.name] = at.values[top]
        narrowed = self._narrow(w)
        s = self.schema
        nxt = self.state.plan()
        extra: dict[str, Any] = {}
        if self.reinfer:
            from .reinfer import TAG as RTAG, parse_reinfer, switch_plan
            self.hist.append((shown_labels, str(critique), int(score)))
            rstate, rqs = reinfer_request_labels(self._reinfer_task(), self.hist)
            rr = self.eng.client.ask(rstate, rqs, tag=RTAG)
            jev.append(rr.record())
            p = parse_reinfer(self.task, rr.answers, FLOOR)
            d42 = nxt
            named = self._start_named(w) if getattr(self, "inf_start", "") else None
            nxt, sw = switch_plan(d42, self.state.votes, [m for m, _ in reading], p, int(score), tau=self.reinfer_tau,
                                  max_score=self.reinfer_max_score, tau_mentioned=self.reinfer_tau_mentioned,
                                  tau_decided=self.reinfer_tau_decided, named=named)
            kept_st: dict[str, Any] = {}
            if named is not None:
                _, sw0 = switch_plan(d42, self.state.votes, [m for m, _ in reading], p, int(score), tau=self.reinfer_tau,
                                     max_score=self.reinfer_max_score, tau_mentioned=self.reinfer_tau_mentioned,
                                     tau_decided=self.reinfer_tau_decided)
                kept_st = {s.attributes[a].name: {"pick": s.attributes[a].values[int(d42[a])],
                                                  "not_switched_to": s.attributes[a].values[t]}
                           for a, t in sw0.items() if a not in sw}
            self.state.held.update({a: (t, self.state.decided(a)) for a, t in sw.items()})
            assert self.state.plan() == nxt
            extra["reinfer"] = {"p": {a.name: {v: _r(x, 4) for v, x in zip(a.values, pa)} for a, pa in zip(s.attributes, p)},
                                "d42_plan": s.plan_dict(d42),
                                "switched": {s.attributes[a].name: s.attributes[a].values[t] for a, t in sw.items()},
                                "held": {s.attributes[a].name: s.attributes[a].values[t]
                                         for a, (t, _) in sorted(self.state.held.items())}}
            if named is not None:
                extra["reinfer"]["start_kept"] = kept_st
                extra["reinfer"]["start_unaddressed"] = sorted(c for c in self.start_labels if c not in self._st_addr)
        if req:
            placed = {}
            for a, at in enumerate(self.schema.attributes):
                lab = req.get(at.name)
                if lab is not None and lab in at.values:
                    self.state.held[a] = (at.values.index(lab), self.state.decided(a))
                    placed[at.name] = lab
            nxt = self.state.plan()
            extra["inf_req"] = placed
        if self.option_text == "drawn":
            extra["drawn"] = dict(self._drawn_now)
        if self.critique_candidates:
            cc, recs = self._add_critique_candidates(k, trig, str(critique)) if trig else ({}, [])
            jev += recs
            s = self.schema
            nxt = self.state.plan()
            extra["critique_candidates"] = cc
            if stsent_dropped is not None:
                extra["stsent_dropped"] = stsent_dropped
        self.proposals[k + 1] = nxt
        if self.inf_rep:
            self._w_prev = {a.name: float(x) for a, x in zip(s_before.attributes, w)}
        if ex_info is not None:
            self.proposals[k + 1] = self._explore(k + 1, nxt)
            extra["explore"] = {"resolved": ex_info, "next_shown": {
                c: e["shown"] for c, e in self.explore_log.items() if e["round"] == k + 1}}
        self.rounds.append({"round": k, "shown_plan": shown_dict,
                            "critique": str(critique), "score": int(score), "jev": jev, **extra,
                            "critique_two_stage": two, "reading_weight": {a: _r(x, 4) for a, x in zip(self.decided_comps, w)},
                            "narrowed": narrowed, "n_values": {a.name: len(a.values) for a in s.attributes},
                            "votes": {a.name: {v: _r(x, 4) for v, x in zip(a.values, t)} for a, t in zip(s.attributes, self.state.votes)},
                            "ranks": {a.name: [a.values[i] for i in rk] for a, rk in zip(s.attributes, self.state.ranks)},
                            "next_plan": s.plan_dict(nxt), "seconds": {"method": round(time.perf_counter() - t0, 4)}})
        self._seconds += time.perf_counter() - t0


    def stats(self) -> Stats:
        if self.empty and self.backbone != "jev":
            recs = [x for rd in self.rounds for x in rd["jev"]]
            st = self._dm_stats(recs) if self._dm else self._llm_stats(recs)
        elif self.empty:
            recs = [x for rd in self.rounds for x in rd["jev"]]
            st = Stats(seconds=round(self._seconds, 4), jev_requests=len(recs),
                       jev_billed_requests=sum(r_["cache"] != "hit" for r_ in recs),
                       jev_input_tokens=sum(int(r_["input_tokens"]) for r_ in recs))
            st.extra = {"backend": self.backend}
        else:
            st = super().stats()
        g = self.gen
        if self.backbone == "jev":
            st.llm_calls, st.llm_input_tokens, st.llm_output_tokens = 1, int(g["prompt_tokens"]), int(g["completion_tokens"])
        else:
            st.extra["backbone_stats"] = {"llm_calls": st.llm_calls, "llm_input_tokens": st.llm_input_tokens,
                                          "llm_output_tokens": st.llm_output_tokens}
            st.llm_calls += 1
            st.llm_input_tokens += int(g["prompt_tokens"])
            st.llm_output_tokens += int(g["completion_tokens"])
        st.extra["gemma"] = {"cache": g["cache"], "model": g["model"], "wall_s": g["wall_s"], "finish": g["finish"]}
        sr = getattr(self, "start_rec", None)
        if sr is not None:
            if "prompt_tokens" in sr:
                st.llm_calls += 1
                st.llm_input_tokens += int(sr["prompt_tokens"])
                st.llm_output_tokens += int(sr["completion_tokens"])
            kinds: dict[str, int] = {}
            for x in (sr.get("kinds") or {}).values():
                kinds[x] = kinds.get(x, 0) + 1
            st.extra["start_pick"] = {"cache": sr.get("cache"), "finish": sr.get("finish_reason"),
                                      "fallback": bool(sr.get("fallback")), "error": sr.get("error"), "kinds": kinds,
                                      "added": len(sr.get("added") or {}), "joined": len(sr.get("joined") or []),
                                      "differs": len(sr.get("differs") or [])}
        return st

    def trace(self) -> dict[str, Any]:
        base = super().trace() if not self.empty else {"method": self.name, "engine_log": {"rounds": self.rounds}}
        g = self.gen
        base["b1"] = {
            "options": {"attach": self.attach_rule, "prompt": self.prompt, "narrow": self.narrow,
                        **({"option_text": self.option_text} if self.option_text != "label" else {}),
                        **({"critique_candidates": True} if self.critique_candidates else {}),
                        **({"critique_wanted": True} if self.critique_wanted else {}),
                        **({"inf_trig": self.inf_trig} if self.inf_trig else {}),
                        **({"inf_attach0": self.inf_attach0} if self.inf_attach0 is not None else {}),
                        **({"inf_read": list(self.inf_read)} if self.inf_read else {}),
                        **({"inf_req": True} if self.inf_req else {}),
                        **({"inf_rep": os.environ.get(INF_REP_ENV)} if self.inf_rep else {}),
                        **({"inf_silent": self.inf_silent_v} if self.inf_silent0 else {}),
                        **({"inf_move": True} if self.inf_move else {}),
                        **({"inf_weak": True} if self.inf_weak else {}),
                        **({"inf_pasp": True} if self.inf_pasp else {}),
                        **({"inf_sentp": True} if self.inf_sentp else {}),
                        **({"inf_softk": True} if self.inf_softk else {}),
                        **({"inf_extra": list(self.inf_extra)} if self.inf_extra is not None else {}),
                        **({"inf_explore": self.inf_explore_raw} if self.inf_explore is not None else {}),
                        **({"inf_start": self.inf_start} if getattr(self, "inf_start", "") else {}),
                        },
            "gemma": {k: g.get(k) for k in ("file", "cache", "model", "gemma_seed", "finish", "ok", "prompt_tokens",
                                            "completion_tokens", "wall_s", "brief_sha8")},
            "n_aspects": len(g["aspects"]), "aspects_used": [a.get("aspect") for a in g["aspects"][:B.NA]],
            "map_probs": [{k: _r(v, 4) for k, v in p.items()} for p in self.map_probs],
            "attached": {c: [(g["aspects"][i].get("aspect"), _r(p, 4), how) for i, p, how in v] for c, v in self.attached.items()},
            "decided": self.decided_comps, "undecided": sorted(self.defaults), "defaults": self.defaults,
            **({"joined": sorted(self.default_opt)} if self.critique_candidates else {}),
            "candidates": self.cands, "open_values": self.ov_trace}
        if self.backbone != "jev":
            base.setdefault("backbone", self._backbone_record())
            if self._alog is not None:
                if self._bb_written is None:
                    self._bb_written = self._alog.write(self._answer_log_file())
                base["bb"] = {"answer_log": self._bb_written}
        return base
