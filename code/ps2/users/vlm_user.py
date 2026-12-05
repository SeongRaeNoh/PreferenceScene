from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Sequence

from ps2 import llm

PROMPT_VERSION = "vlm_user_prompt_v3"


MEMORY_VERSIONS = {"vlm_user_prompt_v4"}


def prompt_path(version: str = PROMPT_VERSION) -> Path:
    return Path(__file__).with_name(version + ".txt")


PROMPT_PATH = prompt_path()
LENGTH_RULES = ("default", "terse")
SCORING_RULES = ("default", "harsh", "lenient")


PRESENCE_PENALTY = 1.5
MAX_TOKENS = 320
MEMORY_MAX_TOKENS = 480

_PERSONA_ORDER = ("name", "age", "occupation", "lifestyle", "personality_traits", "living_situation",
                  "desires", "dislikes")
_PERSONA_LABEL = {"lifestyle": "Lifestyle", "personality_traits": "Personality", "living_situation": "Home",
                  "desires": "Things you want", "dislikes": "Things you dislike"}


def load_prompt(path: Path = PROMPT_PATH) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    cur = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("### "):
            cur = line[4:].strip()
            sections[cur] = []
        elif cur is not None:
            sections[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def parse_variant(variant: str) -> tuple[str, str]:
    length, scoring = "default", "default"
    for part in (p.strip() for p in variant.split("+")):
        if part in ("", "default"):
            continue
        if part in LENGTH_RULES:
            length = part
        elif part in SCORING_RULES:
            scoring = part
        else:
            raise ValueError(f"unknown simulated-user variant part {part!r} in {variant!r}")
    return length, scoring


def persona_text(persona: str | dict) -> str:
    if isinstance(persona, str):
        return persona.strip()
    p = dict(persona)
    lines = []
    head = ", ".join(str(p[k]) for k in ("name", "age", "occupation") if p.get(k) not in (None, ""))
    if head:
        lines.append(head + ".")
    for k in _PERSONA_ORDER[3:]:
        v = p.get(k)
        if v in (None, "", []):
            continue
        v = "; ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v)
        lines.append(f"{_PERSONA_LABEL[k]}: {v}")
    for k, v in p.items():
        if k in _PERSONA_ORDER or k.endswith("_id") or k == "id" or v in (None, "", []):
            continue
        v = "; ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v)
        lines.append(f"{k.replace('_', ' ').capitalize()}: {v}")
    return "\n".join(lines)


TERSE_MAX_CHARS = {"vlm_user_prompt_v1": 300}
TERSE_MAX_CHARS_DEFAULT = 450
DEFAULT_MAX_CHARS = 700
MEMORY_MAX_CHARS = 1200


def response_schema(variant: str = "default", prompt_version: str = PROMPT_VERSION) -> dict:
    length, _ = parse_variant(variant)
    memory = prompt_version in MEMORY_VERSIONS
    if length == "terse":
        cap = TERSE_MAX_CHARS.get(prompt_version, TERSE_MAX_CHARS_DEFAULT)
    else:
        cap = MEMORY_MAX_CHARS if memory else DEFAULT_MAX_CHARS
    critique: dict[str, Any] = {"type": "string", "minLength": 10, "maxLength": cap}
    if not memory:
        critique["pattern"] = "^[^0-9]*$"
    return {
        "type": "object",
        "properties": {
            "critique": critique,
            "score": {"type": "integer", "enum": list(range(1, 11))},
        },
        "required": ["critique", "score"],
        "additionalProperties": False,
    }


def history_text(pr: dict[str, str], history: Sequence[dict] | None) -> str:
    if not history:
        return ""
    if "HISTORY" not in pr:
        raise ValueError("this prompt version has no HISTORY section, but earlier rounds were passed")
    rounds = "\n".join(pr["HISTORY_ROUND"].replace("<<ROUND>>", str(h["round"])).replace("<<SCORE>>", str(h["score"]))
                       .replace("<<CRITIQUE>>", h["critique"]) for h in history)
    return pr["HISTORY"].replace("<<ROUNDS>>", rounds) + "\n\n"


def build_messages(images: Sequence[Any], persona: str | dict, taste_narrative: str, variant: str = "default", *,
                   max_side: int = 1024, image_fmt: str = "PNG", prompt: dict[str, str] | None = None,
                   history: Sequence[dict] | None = None) -> list[dict]:
    if not images:
        raise ValueError("the simulated user needs at least one rendered image")
    length, scoring = parse_variant(variant)
    pr = prompt or load_prompt()
    system = (pr["SYSTEM"].replace("<<PERSONA>>", persona_text(persona))
              .replace("<<TASTE>>", taste_narrative.strip())
              .replace("<<LENGTH_RULE>>", pr[f"LENGTH {length}"])
              .replace("<<SCORING_RULE>>", pr[f"SCORING {scoring}"]))
    n = len(images)
    user_text = pr["USER"].replace("<<N_IMAGES_PHRASE>>", "is one picture" if n == 1 else f"are {n} pictures")
    user_text = user_text.replace("<<HISTORY>>", history_text(pr, history))
    content = [llm.image_part(im, max_side=max_side, fmt=image_fmt) for im in images]
    content.append({"type": "text", "text": user_text})
    return [{"role": "system", "content": system}, {"role": "user", "content": content}]


def derive_seed(seed: int, instance_id: str, round: int, variant: str, prompt_version: str = PROMPT_VERSION) -> int:
    h = hashlib.sha256(f"{prompt_version}|{seed}|{instance_id}|{round}|{variant}".encode()).digest()
    return int.from_bytes(h[:4], "big") & 0x7FFFFFFF


def respond_full(images: Sequence[Any], persona: str | dict, taste_narrative: str, round: int, *,
                 variant: str = "default", seed: int = 0, instance_id: str = "",
                 presence_penalty: float = PRESENCE_PENALTY, max_tokens: int | None = None,
                 max_side: int = 1024, image_fmt: str = "PNG", endpoint: str | llm.Endpoint = "user",
                 prompt_version: str = PROMPT_VERSION, history: Sequence[dict] | None = None) -> dict:
    memory = prompt_version in MEMORY_VERSIONS
    if max_tokens is None:
        max_tokens = MEMORY_MAX_TOKENS if memory else MAX_TOKENS
    msgs = build_messages(images, persona, taste_narrative, variant, max_side=max_side, image_fmt=image_fmt,
                          prompt=load_prompt(prompt_path(prompt_version)), history=history)
    call_seed = derive_seed(seed, instance_id, round, variant, prompt_version)
    obj, res = llm.chat_json(endpoint, msgs, response_schema(variant, prompt_version), schema_name="user_feedback",
                             max_tokens=max_tokens, seed=call_seed, presence_penalty=presence_penalty,
                             chat_template_kwargs={"enable_thinking": False})
    critique = re.sub(r"\s+", " ", str(obj["critique"])).strip()
    cap = response_schema(variant, prompt_version)["properties"]["critique"]["maxLength"]

    at_cap = len(str(obj["critique"])) >= cap
    score = int(obj["score"])
    if not 1 <= score <= 10:
        raise llm.LLMError(f"score out of range: {score}")
    rec = {"critique": critique, "score": score, "round": round, "instance_id": instance_id, "variant": variant,
           "seed": seed, "call_seed": call_seed, "prompt_version": prompt_version, "model": res.model,
           "presence_penalty": presence_penalty, "at_char_cap": at_cap, "prompt_tokens": res.prompt_tokens,
           "completion_tokens": res.completion_tokens, "latency_s": round_(res.latency_s)}
    if memory:
        rec["history_rounds"] = len(history or [])
    return rec


def respond(images: Sequence[Any], persona: str | dict, taste_narrative: str, round: int,
            **kw: Any) -> tuple[str, int]:
    r = respond_full(images, persona, taste_narrative, round, **kw)
    return r["critique"], r["score"]


def round_(x: float) -> float:
    return float(f"{x:.3f}")
