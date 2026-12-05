from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from .common import plan_hash

USER_VARIANTS = ("default", "terse", "v4", "v4_terse", "offset_plus2", "offset_minus2", "v4_offset_plus2", "v4_offset_minus2",
                 "text_only", "replay")
V4_PROMPT_VERSION = "vlm_user_prompt_v4"
TEXT_PROMPT_VERSION = "user_text_only_prompt_v1"
TEXT_PROMPT_PATH = Path(__file__).with_name(TEXT_PROMPT_VERSION + ".txt")


class ReplayMissing(KeyError):
    pass


@dataclass
class UserContext:
    images: Sequence[str]
    persona: Any
    taste_narrative: str
    round: int
    seed: int
    instance_id: str
    plan: dict[str, str] = field(default_factory=dict)
    schema: dict[str, Any] = field(default_factory=dict)
    room_type: str = ""
    history: list[dict] = field(default_factory=list)


class VLMUser:
    needs_images = True

    def __init__(self, name: str = "default", vlm_variant: str = "default", **respond_kw: Any):
        self.name, self.vlm_variant, self.respond_kw = name, vlm_variant, respond_kw

    def respond(self, ctx: UserContext) -> dict[str, Any]:
        from ..users import vlm_user
        kw = dict(self.respond_kw)
        if kw.get("prompt_version", vlm_user.PROMPT_VERSION) in vlm_user.MEMORY_VERSIONS:
            kw["history"] = ctx.history
        rec = vlm_user.respond_full(list(ctx.images), ctx.persona, ctx.taste_narrative, ctx.round,
                                    variant=self.vlm_variant, seed=ctx.seed, instance_id=ctx.instance_id, **kw)
        rec["user_variant"] = self.name
        return rec

    def describe(self) -> dict[str, Any]:
        from ..users import vlm_user
        return {"variant": self.name, "kind": "vlm", "vlm_variant": self.vlm_variant,
                "prompt_version": self.respond_kw.get("prompt_version", vlm_user.PROMPT_VERSION)}


class OffsetUser:

    def __init__(self, base: Any, offset: int, name: str):
        self.base, self.offset, self.name = base, int(offset), name
        self.needs_images = getattr(base, "needs_images", True)

    def respond(self, ctx: UserContext) -> dict[str, Any]:
        rec = dict(self.base.respond(ctx))
        raw = int(rec["score"])
        rec["score_raw"] = raw
        rec["score_offset"] = self.offset
        rec["score"] = min(10, max(1, raw + self.offset))
        rec["user_variant"] = self.name
        return rec

    def describe(self) -> dict[str, Any]:
        return {"variant": self.name, "kind": "offset", "offset": self.offset, "base": self.base.describe()}


def _words(attr: str) -> str:
    return attr.replace("_", " ")


def plan_text(plan: dict[str, str], schema: dict[str, Any]) -> str:
    desc = schema.get("descriptions") or {}
    lines = []
    for a in schema["attributes"]:
        v = plan[a]
        if isinstance(v, dict):
            v, s = str(v["label"]), None
        else:
            s = (desc.get(a) or {}).get(v)
        v_txt = v if v.endswith((".", "!", "?")) else v + "."
        lines.append(f"- {_words(a)}: {v_txt}" + (f" {s.strip()}" if s else ""))
    return "\n".join(lines)


class TextOnlyUser:
    needs_images = False

    def __init__(self, name: str = "text_only", length: str = "default", prompt_path: Path = TEXT_PROMPT_PATH,
                 endpoint: Any = "user"):
        self.name, self.length, self.prompt_path, self.endpoint = name, length, Path(prompt_path), endpoint
        self.prompt_version = self.prompt_path.stem

    def build_messages(self, ctx: UserContext) -> list[dict]:
        from ..users import vlm_user
        pr = vlm_user.load_prompt(self.prompt_path)
        system = (pr["SYSTEM"].replace("<<PERSONA>>", vlm_user.persona_text(ctx.persona))
                  .replace("<<TASTE>>", ctx.taste_narrative.strip())
                  .replace("<<LENGTH_RULE>>", pr[f"LENGTH {self.length}"])
                  .replace("<<SCORING_RULE>>", pr["SCORING default"]))
        user = pr["USER"].replace("<<PLAN_TEXT>>", plan_text(ctx.plan, ctx.schema))
        return [{"role": "system", "content": system}, {"role": "user", "content": user}]

    def respond(self, ctx: UserContext) -> dict[str, Any]:
        from .. import llm
        from ..users import vlm_user
        msgs = self.build_messages(ctx)
        schema = vlm_user.response_schema(self.length, self.prompt_version)
        call_seed = vlm_user.derive_seed(ctx.seed, ctx.instance_id, ctx.round, self.name, self.prompt_version)
        obj, res = llm.chat_json(self.endpoint, msgs, schema, schema_name="user_feedback",
                                 max_tokens=vlm_user.MAX_TOKENS, seed=call_seed,
                                 presence_penalty=vlm_user.PRESENCE_PENALTY,
                                 chat_template_kwargs={"enable_thinking": False})
        raw = str(obj["critique"])
        score = int(obj["score"])
        if not 1 <= score <= 10:
            raise llm.LLMError(f"score out of range: {score}")
        cap = schema["properties"]["critique"]["maxLength"]
        return {"critique": re.sub(r"\s+", " ", raw).strip(), "score": score, "round": ctx.round,
                "instance_id": ctx.instance_id, "variant": self.name, "user_variant": self.name, "seed": ctx.seed,
                "call_seed": call_seed, "prompt_version": self.prompt_version, "model": res.model,
                "presence_penalty": vlm_user.PRESENCE_PENALTY, "at_char_cap": len(raw) >= cap,
                "prompt_tokens": res.prompt_tokens, "completion_tokens": res.completion_tokens,
                "latency_s": round(res.latency_s, 3)}

    def describe(self) -> dict[str, Any]:
        return {"variant": self.name, "kind": "text_only", "prompt_version": self.prompt_version,
                "length": self.length}


class ReplayUser:
    needs_images = False

    def __init__(self, path: str | Path, name: str = "replay"):
        self.path, self.name = Path(path), name
        self.table: dict[tuple[str, int, str], dict[str, Any]] = {}
        with open(self.path, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                if not line.strip():
                    continue
                d = json.loads(line)
                key = (str(d["instance_id"]), int(d["round"]), str(d["plan_hash"]))
                if key in self.table:
                    raise ValueError(f"{self.path}:{i}: duplicate key {key}")
                score = int(d["score"])
                if not 1 <= score <= 10:
                    raise ValueError(f"{self.path}:{i}: score {score} outside 1..10")
                self.table[key] = d

    def respond(self, ctx: UserContext) -> dict[str, Any]:
        key = (ctx.instance_id, int(ctx.round), plan_hash(ctx.plan))
        d = self.table.get(key)
        if d is None:
            raise ReplayMissing(f"no replay critique for instance {key[0]!r}, round {key[1]}, plan hash {key[2]}")
        extra = {k: v for k, v in d.items() if k not in ("critique", "score")}
        return {"critique": str(d["critique"]), "score": int(d["score"]), "round": ctx.round,
                "instance_id": ctx.instance_id, "variant": self.name, "user_variant": self.name,
                "model": "human-replay", "prompt_version": None, "at_char_cap": False, "latency_s": 0.0,
                "prompt_tokens": 0, "completion_tokens": 0, "replay": extra}

    def describe(self) -> dict[str, Any]:
        return {"variant": self.name, "kind": "replay", "file": str(self.path), "n_records": len(self.table)}


def make_user(variant: str, replay_file: str | Path | None = None) -> Any:
    if variant == "default":
        return VLMUser("default", "default")
    if variant == "terse":
        return VLMUser("terse", "terse")
    if variant == "v4":
        return VLMUser("v4", "default", prompt_version=V4_PROMPT_VERSION)
    if variant == "v4_terse":
        return VLMUser("v4_terse", "terse", prompt_version=V4_PROMPT_VERSION)
    if variant in ("offset_plus2", "offset_minus2"):
        return OffsetUser(VLMUser("default", "default"), 2 if variant == "offset_plus2" else -2, variant)
    if variant in ("v4_offset_plus2", "v4_offset_minus2"):
        return OffsetUser(VLMUser("v4", "default", prompt_version=V4_PROMPT_VERSION), 2 if variant == "v4_offset_plus2" else -2,
                          variant)
    if variant == "text_only":
        return TextOnlyUser()
    if variant == "replay":
        if replay_file is None:
            raise FileNotFoundError("user variant 'replay' needs --replay-file (the human critique file)")
        return ReplayUser(replay_file)
    raise KeyError(f"unknown user variant {variant!r}; known: {USER_VARIANTS}")
