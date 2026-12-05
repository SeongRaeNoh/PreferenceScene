from __future__ import annotations

import ast
import hashlib
import json
import re
import time
from collections.abc import Callable, Mapping
from contextlib import contextmanager
from pathlib import Path
from string import Template
from typing import Any

from ..llm import ChatResult, LLMError
from .base import Stats, validate_plan

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"

ChatFn = Callable[..., ChatResult]


def default_chat() -> ChatFn:
    from ..llm import chat
    return chat


def load_prompt(name: str) -> str:
    return (PROMPT_DIR / f"{name}.txt").read_text(encoding="utf-8").strip("\n")


def fill(template: str, **fields: str) -> str:
    return Template(template).substitute(**fields)


def room_label(room_type: str) -> str:
    return room_type.replace("_", " ")


def format_schema(schema: Mapping[str, Any]) -> str:
    desc = schema.get("descriptions") or {}
    lines = []
    for a, values in schema["attributes"].items():
        lines.append(f"{a}:")
        for v in values:
            d = (desc.get(a) or {}).get(v)
            lines.append(f'  - "{v}": {d}' if d else f'  - "{v}"')
    return "\n".join(lines)


def format_persona(persona: Mapping[str, Any]) -> str:
    lines = []
    for k, v in persona.items():
        key = k.replace("_", " ").capitalize()
        if isinstance(v, (list, tuple)):
            lines.append(f"{key}:")
            lines.extend(f"  - {x}" for x in v)
        else:
            lines.append(f"{key}: {v}")
    return "\n".join(lines)


def format_schema_names(schema: Mapping[str, Any]) -> str:
    return "\n".join(f"{a}: {' | '.join(map(str, vs))}" for a, vs in schema["attributes"].items())


def format_persona_full(persona: Mapping[str, Any]) -> str:
    return "\n".join((f"Name: {persona['name']}", f"Age: {persona['age']}", f"Occupation: {persona['occupation']}",
                      f"Lifestyle: {persona['lifestyle']}", f"Personality: {', '.join(persona['personality_traits'])}",
                      f"Living situation: {persona['living_situation']}", f"Desires: {'; '.join(persona['desires'])}",
                      f"Dislikes: {'; '.join(persona['dislikes'])}"))


def format_plan(plan: Mapping[str, str], schema: Mapping[str, Any]) -> str:
    return "\n".join(f"  - {a}: {plan[a]}" for a in schema["attributes"])


def plan_json_schema(schema: Mapping[str, Any]) -> dict:
    attrs = schema["attributes"]
    return {"type": "object",
            "properties": {a: {"type": "string", "enum": list(vs)} for a, vs in attrs.items()},
            "required": list(attrs), "additionalProperties": False}


def plan_error(obj: Any, schema: Mapping[str, Any]) -> str | None:
    if not isinstance(obj, dict):
        return f"plan is {type(obj).__name__}, not an object"
    try:
        validate_plan(obj, schema)
    except ValueError as e:
        return str(e)
    return None


def call_seed(*parts: Any) -> int:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return int(h[:8], 16) & 0x7FFFFFFF


def json_format(schema: Mapping[str, Any] | None, name: str) -> dict:
    if schema is None:
        return {"type": "json_object"}
    return {"type": "json_schema", "json_schema": {"name": name, "schema": dict(schema), "strict": True}}


def parse_plain_json(raw: str) -> Any:
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    text = m.group(0) if m else raw.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        try:
            obj = ast.literal_eval(text)
        except (ValueError, SyntaxError, TypeError):
            obj = None
        if isinstance(obj, dict):
            return obj
        raise


@contextmanager
def timed(stats: Stats):
    t0 = time.perf_counter()
    try:
        yield
    finally:
        stats.seconds += time.perf_counter() - t0


def _bump(stats: Stats, key: str) -> None:
    stats.extra[key] = int(stats.extra.get(key, 0)) + 1


class LLMCaller:

    def __init__(self, stats: Stats, chat_fn: ChatFn | None = None, role: str = "llm", max_attempts: int = 3,
                 keep_messages: bool = True, sampling: Mapping[str, Any] | None = None):
        self.stats, self.role, self.max_attempts = stats, role, max_attempts
        self.chat_fn = chat_fn if chat_fn is not None else default_chat()
        self.keep_messages = keep_messages
        self.sampling = dict(sampling or {})
        self.calls: list[dict[str, Any]] = []

    def _request(self, messages: list[dict], *, tag: str, seed: int, max_tokens: int,
                 response_format: dict | None) -> ChatResult | None:
        kw: dict[str, Any] = dict(self.sampling)
        if response_format is not None:
            kw["response_format"] = response_format
        try:
            res = self.chat_fn(self.role, messages, max_tokens=max_tokens, seed=seed, **kw)
        except LLMError as e:
            _bump(self.stats, "llm_errors")
            self.calls.append({"tag": tag, "seed": seed, "error": str(e)[:300]})
            return None
        self.stats.llm_calls += 1
        self.stats.llm_input_tokens += int(res.prompt_tokens)
        self.stats.llm_output_tokens += int(res.completion_tokens)
        rec: dict[str, Any] = {"tag": tag, "seed": seed, "finish_reason": res.finish_reason,
                               "prompt_tokens": res.prompt_tokens, "completion_tokens": res.completion_tokens,
                               "latency_s": round(res.latency_s, 3), "reply": res.content}
        if self.keep_messages:
            rec["messages"] = messages
        self.calls.append(rec)
        return res

    def json(self, messages: list[dict], schema: Mapping[str, Any] | None, *, tag: str, seed: int,
             max_tokens: int, validate: Callable[[Any], str | None] | None = None, plain: bool = False) -> Any:
        last = "no attempt"
        for attempt in range(self.max_attempts):
            s = seed if attempt == 0 else call_seed(seed, attempt)
            res = self._request(messages, tag=tag, seed=s, max_tokens=max_tokens,
                                response_format=None if plain else json_format(schema, tag))
            if res is None:
                last = self.calls[-1]["error"]
                continue
            if res.finish_reason == "length":
                _bump(self.stats, "llm_truncated")
                last = f"truncated at max_tokens={max_tokens}"
                continue
            try:
                obj = parse_plain_json(res.content) if plain else json.loads(res.content)
            except json.JSONDecodeError as e:
                _bump(self.stats, "llm_unparsable")
                last = f"unparsable JSON: {e}"
                continue
            err = validate(obj) if validate is not None else None
            if err:
                _bump(self.stats, "llm_invalid")
                self.calls[-1]["invalid"] = err
                last = f"invalid reply: {err}"
                continue
            return obj
        raise LLMError(f"{tag}: no valid reply after {self.max_attempts} attempts; last: {last}")

    def text(self, messages: list[dict], *, tag: str, seed: int, max_tokens: int) -> str:
        last = "no attempt"
        for attempt in range(self.max_attempts):
            s = seed if attempt == 0 else call_seed(seed, attempt)
            res = self._request(messages, tag=tag, seed=s, max_tokens=max_tokens, response_format=None)
            if res is None:
                last = self.calls[-1]["error"]
                continue
            if res.finish_reason == "length":
                _bump(self.stats, "llm_truncated")
                last = f"truncated at max_tokens={max_tokens}"
                continue
            return res.content
        raise LLMError(f"{tag}: no reply after {self.max_attempts} attempts; last: {last}")


ONESHOT_MAX_TOKENS = 768


def oneshot_messages(public: Mapping[str, Any], schema: Mapping[str, Any]) -> list[dict]:
    user = fill(load_prompt("oneshot_user"), room=room_label(public["room_type"]), schema=format_schema(schema),
                query=public["query"], persona=format_persona(public["persona"]))
    return [{"role": "system", "content": load_prompt("plan_system")}, {"role": "user", "content": user}]


def oneshot_plan(caller: LLMCaller, public: Mapping[str, Any], schema: Mapping[str, Any], seed: int) -> dict[str, str]:
    obj = caller.json(oneshot_messages(public, schema), plan_json_schema(schema), tag="oneshot_plan",
                      seed=call_seed("oneshot_plan", public["instance_id"], seed), max_tokens=ONESHOT_MAX_TOKENS,
                      validate=lambda o: plan_error(o, schema))
    return {a: obj[a] for a in schema["attributes"]}
