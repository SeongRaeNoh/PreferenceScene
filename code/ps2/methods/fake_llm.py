from __future__ import annotations

import hashlib
import json
import random
from collections.abc import Callable, Collection
from typing import Any

from ..llm import ChatResult, LLMError

WORDS = ("warm", "light", "calm", "wood", "simple", "open", "soft", "bright", "user", "prefers", "the", "room")


def sample_json(schema: dict, rng: random.Random) -> Any:
    if "const" in schema:
        return schema["const"]
    if "enum" in schema:
        return rng.choice(schema["enum"])
    for key in ("anyOf", "oneOf"):
        if key in schema:
            return sample_json(rng.choice(schema[key]), rng)
    t = schema.get("type", "string")
    if isinstance(t, list):
        t = rng.choice([x for x in t if x != "null"] or t)
    if t == "object":
        props = schema.get("properties", {})
        req = schema.get("required", list(props))
        return {k: sample_json(props[k], rng) for k in props if k in req or rng.random() < 0.5}
    if t == "array":
        lo = int(schema.get("minItems", 1))
        hi = int(schema.get("maxItems", max(lo, 3)))
        return [sample_json(schema.get("items", {}), rng) for _ in range(rng.randint(lo, hi))]
    if t == "integer":
        return rng.randint(int(schema.get("minimum", 0)), int(schema.get("maximum", 10)))
    if t == "number":
        return round(rng.uniform(float(schema.get("minimum", 0.0)), float(schema.get("maximum", 1.0))), 3)
    if t == "boolean":
        return rng.random() < 0.5
    if t == "null":
        return None
    return " ".join(rng.choice(WORDS) for _ in range(rng.randint(3, 12)))


class FakeChat:
    def __init__(self, responder: Callable[[list[dict], dict | None, random.Random], Any] | None = None,
                 truncate: Collection[int] = (), fail: Collection[int] = ()):
        self.responder = responder
        self.truncate, self.fail = set(truncate), set(fail)
        self.requests: list[dict[str, Any]] = []

    def __call__(self, role: Any, messages: list[dict], *, schema: dict | None = None, schema_name: str = "answer",
                 max_tokens: int = 512, seed: int | None = None, response_format: dict | None = None,
                 **sampling: Any) -> ChatResult:
        n = len(self.requests)
        self.requests.append({"role": role, "messages": messages, "seed": seed, "max_tokens": max_tokens,
                              "response_format": response_format, "schema": schema, "sampling": sampling})
        if n in self.fail:
            raise LLMError(f"fake transport error on request {n}")
        js = schema
        if js is None and response_format and response_format.get("type") == "json_schema":
            js = response_format["json_schema"]["schema"]
        wants_json = js is not None or (response_format or {}).get("type") == "json_object"
        digest = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
        rng = random.Random(f"{seed}|{digest}")
        obj = self.responder(messages, js, rng) if self.responder is not None else None
        if obj is None:
            obj = sample_json(js, rng) if js is not None else ({} if wants_json else "fake reply")
        content = obj if isinstance(obj, str) and not wants_json else json.dumps(obj)
        finish = "stop"
        if n in self.truncate:
            content, finish = content[: max(1, len(content) // 2)], "length"
        prompt_text = "".join(m["content"] if isinstance(m.get("content"), str) else json.dumps(m.get("content"))
                              for m in messages)
        res = ChatResult(content=content, parsed=None, finish_reason=finish, prompt_tokens=len(prompt_text) // 4,
                         completion_tokens=len(content) // 4, latency_s=0.0, model="fake")
        if schema is not None and finish == "stop":
            res.parsed = json.loads(content)
        return res
