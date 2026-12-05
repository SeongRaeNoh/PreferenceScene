from __future__ import annotations

import copy
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

from . import b1_candidates as B

START_TAG = "start_mr1"
FORMAT = "start-pick/1"


def messages_sha(messages: list[dict]) -> str:
    return hashlib.sha256(json.dumps(messages, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def shim(m: Any) -> Any:
    from .methods.llm_refine_open import LLMRefineOpen
    o = LLMRefineOpen.__new__(LLMRefineOpen)
    o.comps = list(m.comps)
    o.cands = copy.deepcopy(m.cands)
    o.room = m.room
    o.K = m.K
    o.brief = m.gen["brief"]
    o.brief_sha8 = hashlib.sha256(o.brief.encode()).hexdigest()[:8]
    o.public_id = str(m.task.instance_id)
    o.seed_ = int(m.seed_)
    o.scopes = json.loads(B.SCOPES.read_text())[m.room]
    o.n_gemma_rows = {c: len(o.cands.get(c, [])) for c in o.comps}
    o.mr_obs = []
    return o


def cache_dir(m: Any) -> Path:
    f = m._cache_file({"instance_id": m.task.instance_id}, m.seed_, m.gen["brief"])
    return f.parent.parent / "start"


def _chat_fn(m: Any):
    g = getattr(m, "_gemma_fn", None)
    if g is None:
        return None

    def chat(role, messages, max_tokens=None, seed=None, **kw):
        r = g(messages, seed)
        return _Res(r)
    return chat


class _Res:

    def __init__(self, r: Any):
        self.content, self.finish_reason = r.content, getattr(r, "finish_reason", "stop")
        self.prompt_tokens, self.completion_tokens = int(getattr(r, "prompt_tokens", 0)), int(getattr(r, "completion_tokens", 0))
        self.latency_s = float(getattr(r, "latency_s", 0.0))


def pick(m: Any) -> dict[str, Any]:
    from .methods.llm_common import LLMCaller, LLMError, call_seed, parse_plain_json
    from .methods.llm_refine_open import MR_MAX_TOKENS
    from .methods.base import Stats
    t0 = time.time()
    o = shim(m)
    msgs = o.messages(1)
    seed = call_seed("llm_refine_open", o.public_id, o.brief_sha8, o.seed_, 1)
    h = messages_sha(msgs)
    d = cache_dir(m)
    f = d / f"{o.public_id}__s{o.seed_}__mr1__{o.brief_sha8}__{h[:8]}.json"
    rec: dict[str, Any] = {"file": str(f), "messages_sha256": h, "request_seed": seed, "brief_sha8": o.brief_sha8}
    raw = None
    if f.exists():
        c = json.loads(f.read_text())
        if c.get("messages_sha256") != h or int(c.get("request_seed", -1)) != seed or messages_sha(c["messages"]) != h:
            raise ValueError(f"start-pick cache {f} holds other messages or another seed")
        raw = c["reply"]
        rec.update(cache="hit", finish_reason=c.get("finish_reason"), prompt_tokens=int(c.get("prompt_tokens") or 0),
                   completion_tokens=int(c.get("completion_tokens") or 0), source=c.get("source"))
        if c.get("finish_reason") == "length":
            rec["error"] = "cached reply truncated"
            raw = None
    elif getattr(m, "inf_start_nocall", False):
        raise RuntimeError(f"start-pick cache miss {f} (PS2_INF_START_NOCALL=1: no Gemma call)")
    else:
        st = Stats()
        caller = LLMCaller(st, _chat_fn(m), keep_messages=False, max_attempts=1)
        try:
            res = caller._request(msgs, tag=START_TAG, seed=seed, max_tokens=MR_MAX_TOKENS, response_format=None)
        except LLMError as e:
            res = None
            rec["error"] = str(e)[:300]
        rec.update(cache="miss", llm_calls=int(st.llm_calls))
        if res is None:
            rec.setdefault("error", (caller.calls[-1].get("error") if caller.calls else "no reply"))
        else:
            rec.update(finish_reason=res.finish_reason, prompt_tokens=int(res.prompt_tokens),
                       completion_tokens=int(res.completion_tokens), latency_s=round(float(res.latency_s), 3))
            if res.finish_reason == "length":
                rec["error"] = f"truncated at max_tokens={MR_MAX_TOKENS}"
            else:
                raw = res.content
            out = {"format": FORMAT, "instance_id": o.public_id, "seed": o.seed_, "brief_sha8": o.brief_sha8,
                   "request_seed": seed, "messages_sha256": h, "messages": msgs, "reply": res.content,
                   "finish_reason": res.finish_reason, "prompt_tokens": int(res.prompt_tokens),
                   "completion_tokens": int(res.completion_tokens), "latency_s": round(float(res.latency_s), 3),
                   "model_role": "llm", "source": {"made_by": "ps2.start_pick"}}
            d.mkdir(parents=True, exist_ok=True)
            tmp = d / f".{f.name}.{os.getpid()}.part"
            tmp.write_text(json.dumps(out, ensure_ascii=False, indent=1))
            os.replace(tmp, f)
    labels = kinds = None
    new_rows: dict[str, dict[str, Any]] = {}
    analysis = None
    if raw is not None:
        try:
            obj = parse_plain_json(raw)
            err = o._validate(obj)
        except json.JSONDecodeError as e:
            obj, err = None, f"unparsable JSON: {e}"
        if err:
            rec["error"] = str(err)[:300]
        else:
            labels, kinds = o._apply(o._plan_of(obj), 1)
            an = obj.get("analysis")
            analysis = an if isinstance(an, str) else None
            for c in o.comps:
                rows = o.cands.get(c, [])
                if labels[c] is not None and kinds[c] in ("new", "new_string"):
                    row = next(r for r in rows[o.n_gemma_rows.get(c, 0):] if r["label"] == labels[c])
                    new_rows[c] = {**row, "how": "start"}
    rec["seconds"] = round(time.time() - t0, 3)
    return {"labels": labels, "kinds": kinds, "new_rows": new_rows, "analysis": analysis, "record": rec}
