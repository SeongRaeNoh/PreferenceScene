from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from ..start_pick import messages_sha
from .llm_common import call_seed
from .llm_refine_open import MR_MAX_TOKENS, LLMRefineOpen

MR_START_ENV = "PS2_MR_START"
MR_STARTS = ("", "mr1")
BB_ENV = "PS2_MR_BB"
BBS = ("", "gemma")
BB_WORKERS_ENV = "PS2_MR_BB_WORKERS"
BB_KW = {"permutations": "reverse", "readout": "label_ids", "chunking": "tournament"}
BB_ARGS = ("backbone", "backbone_kw", "answer_log", "client")
CACHE_STATES = ("hit", "miss", "mismatch", "options")


class _Cached:

    def __init__(self, c: dict[str, Any]):
        self.content = c["reply"]
        self.parsed = None
        self.finish_reason = c.get("finish_reason")
        self.prompt_tokens = int(c.get("prompt_tokens") or 0)
        self.completion_tokens = int(c.get("completion_tokens") or 0)
        self.latency_s = float(c.get("latency_s") or 0.0)
        self.model = "start-pick cache"


class LLMRefineOpenStart(LLMRefineOpen):
    def __init__(self, K: int = 3, **kw: Any):
        mode = os.environ.get(MR_START_ENV, "")
        if mode not in MR_STARTS:
            raise ValueError(f"{MR_START_ENV}={mode!r} not in {MR_STARTS}")
        bb = os.environ.get(BB_ENV, "")
        if bb not in BBS:
            raise ValueError(f"{BB_ENV}={bb!r} not in {BBS}")
        self.mr_bb: dict[str, Any] | None = None
        if bb:
            given = [k for k in BB_ARGS if k in kw]
            if given:
                raise ValueError(f"{BB_ENV}={bb!r} is the only backbone switch; the spec also gives {given}")
            w = int(os.environ.get(BB_WORKERS_ENV) or "16")
            if not 1 <= w <= 64:
                raise ValueError(f"{BB_WORKERS_ENV}={w} not in 1..64")
            kw = {**kw, "backbone": bb, "backbone_kw": {**BB_KW, "max_workers": w}, "answer_log": True}
            self.mr_bb = {BB_ENV: bb, BB_WORKERS_ENV: w}
        super().__init__(K, **kw)
        self.mr_start_mode = mode
        self.mr_start: dict[str, Any] | None = None

    def reset(self, public: dict[str, Any], schema: dict[str, Any], seed: int) -> None:
        super().reset(public, schema, seed)
        self.mr_start = None
        if self.mr_start_mode:
            self.mr_start = {"mode": self.mr_start_mode, "cache": "not_requested"}
            self.caller.chat_fn = self._start_chat(self.caller.chat_fn)

    def start_file(self, h: str) -> Path:
        root = self._cache_file({"instance_id": self.public_id}, self.seed_, self.brief).parent.parent
        return root / "start" / f"{self.public_id}__s{self.seed_}__mr1__{self.brief_sha8}__{h[:8]}.json"

    def _start_chat(self, inner: Any) -> Any:
        seed1 = call_seed("llm_refine_open", self.public_id, self.brief_sha8, self.seed_, 1)

        def chat(role: Any, messages: list[dict], *, max_tokens: Any = None, seed: Any = None, **kw: Any) -> Any:
            rec = self.mr_start
            if seed != seed1 or rec is None or rec.get("cache") != "not_requested":
                return inner(role, messages, max_tokens=max_tokens, seed=seed, **kw)
            h = messages_sha(messages)
            f = self.start_file(h)
            rec.update(file=str(f), messages_sha256=h, request_seed=seed1)
            if role != "llm" or max_tokens != MR_MAX_TOKENS or kw:
                rec.update(cache="options", options={"role": str(role), "max_tokens": max_tokens,
                                                     **{k: repr(v)[:80] for k, v in kw.items()}})
                return inner(role, messages, max_tokens=max_tokens, seed=seed, **kw)
            if not f.exists():
                rec["cache"] = "miss"
                return inner(role, messages, max_tokens=max_tokens, seed=seed, **kw)
            try:
                c = json.loads(f.read_text())
                bad = [k for k, ok in (("messages_sha256", c.get("messages_sha256") == h),
                                       ("messages", messages_sha(c.get("messages")) == h),
                                       ("request_seed", int(c.get("request_seed", -1)) == seed1),
                                       ("reply", isinstance(c.get("reply"), str))) if not ok]
            except (ValueError, TypeError, AttributeError) as e:
                c, bad = {}, [f"unreadable: {type(e).__name__}"]
            if bad:
                rec.update(cache="mismatch", failed=bad)
                return inner(role, messages, max_tokens=max_tokens, seed=seed, **kw)
            rec.update(cache="hit", finish_reason=c.get("finish_reason"), prompt_tokens=int(c.get("prompt_tokens") or 0),
                       completion_tokens=int(c.get("completion_tokens") or 0),
                       latency_s_cached=float(c.get("latency_s") or 0.0), source=c.get("source"))
            return _Cached(c)
        return chat

    def propose(self, round_idx: int) -> dict[str, Any]:
        out = super().propose(round_idx)
        k = int(round_idx)
        if k == 1 and self.mr_start is not None and "start_cache" not in self.mr_props[1]:
            self.mr_props[1]["start_cache"] = dict(self.mr_start)
            if self.mr_start.get("cache") == "hit":
                seed1 = self.mr_start["request_seed"]
                for c in self.caller.calls:
                    if c.get("tag") == "mr_round1" and c.get("seed") == seed1:
                        c["start_cache"] = "hit"
                        break
        return out

    def stats(self):
        st = super().stats()
        rec = getattr(self, "mr_start", None)
        if rec is not None:
            st.extra["refiner"].update({f"start_{x}": int(rec.get("cache") == x) for x in CACHE_STATES})
        return st

    def trace(self) -> dict[str, Any]:
        base = super().trace()
        if getattr(self, "mr_start", None) is not None:
            base["refiner"]["start_cache"] = dict(self.mr_start)
        if getattr(self, "mr_bb", None) is not None:
            base["refiner"]["bb_env"] = dict(self.mr_bb)
        return base
