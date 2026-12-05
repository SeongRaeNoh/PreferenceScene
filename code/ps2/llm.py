from __future__ import annotations

import base64
import io
import json
import os
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Endpoint:
    role: str
    url: str
    model: str
    repo: str
    revision: str


ENDPOINTS: dict[str, Endpoint] = {
    "user": Endpoint("user", os.environ.get("PS2_USER_URL", "http://127.0.0.1:18301"), "qwen3.8-27b-fp8",
                     "Qwen/Qwen3.8-27B-FP8", "017b9c7af6b5689d5dd426a76e0bc077eb5ca20a"),
    "llm": Endpoint("llm", os.environ.get("PS2_LLM_URL", "http://127.0.0.1:18302"), "gemma-4-31b-it-qat",
                    "google/gemma-4-31B-it-qat-w4a16-ct", "52f3f65bc7a02d555763bc923bd1d9094898219d"),
    "judge": Endpoint("judge", os.environ.get("PS2_JUDGE_URL", "http://127.0.0.1:18303"), "glm-4.6v-flash",
                      "zai-org/GLM-4.6V-Flash", "411bb4d77144a3f03accbf4b780f5acb8b7cde4e"),
}


DEFAULT_SAMPLING: dict[str, dict[str, Any]] = {
    "user": {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0},
    "llm": {"temperature": 1.0, "top_p": 0.95, "top_k": 64},
    "judge": {"temperature": 0.0},
}


class LLMError(RuntimeError):
    pass


@dataclass
class ChatResult:
    content: str
    parsed: Any | None
    finish_reason: str | None
    prompt_tokens: int
    completion_tokens: int
    latency_s: float
    model: str
    request: dict = field(repr=False, default_factory=dict)


class Meter:

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._c: dict[str, dict[str, int]] = {}

    def add(self, role: str, *, calls: int = 0, failures: int = 0, prompt: int = 0, completion: int = 0) -> None:
        with self._lock:
            c = self._c.setdefault(role, {"calls": 0, "failures": 0, "prompt_tokens": 0, "completion_tokens": 0})
            c["calls"] += calls
            c["failures"] += failures
            c["prompt_tokens"] += prompt
            c["completion_tokens"] += completion

    def snapshot(self) -> dict[str, dict[str, int]]:
        with self._lock:
            return {k: dict(v) for k, v in self._c.items()}


METER = Meter()


def image_part(image: Any, *, max_side: int = 1024, resize_to: tuple[int, int] | None = None,
               fmt: str = "PNG", jpeg_quality: int = 95) -> dict:
    from PIL import Image

    if isinstance(image, (str, Path)):
        im = Image.open(image)
    elif isinstance(image, (bytes, bytearray)):
        im = Image.open(io.BytesIO(image))
    else:
        im = image
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    im = im.convert("RGB")
    if resize_to is not None:
        im = im.resize(resize_to, Image.LANCZOS)
    elif max(im.size) > max_side:
        s = max_side / max(im.size)
        im = im.resize((max(1, round(im.size[0] * s)), max(1, round(im.size[1] * s))), Image.LANCZOS)
    buf = io.BytesIO()
    if fmt.upper() == "JPEG":
        im.save(buf, format="JPEG", quality=jpeg_quality)
        mime = "image/jpeg"
    else:
        im.save(buf, format="PNG")
        mime = "image/png"
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(buf.getvalue()).decode()}"}}


def _strip_images(messages: list[dict]) -> list[dict]:
    out = []
    for m in messages:
        c = m.get("content")
        if isinstance(c, list):
            c = [{"type": "image_url", "image_url": {"url": "<image omitted>"}} if p.get("type") == "image_url" else p
                 for p in c]
        out.append({**m, "content": c})
    return out


def _post(url: str, body: dict, timeout: float) -> dict:
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def chat(role: str | Endpoint, messages: list[dict], *, schema: dict | None = None, schema_name: str = "answer",
         max_tokens: int = 512, seed: int | None = None, chat_template_kwargs: dict | None = None,
         timeout: float = 300.0, retries: int = 4, **sampling: Any) -> ChatResult:
    ep = ENDPOINTS[role] if isinstance(role, str) else role
    body: dict[str, Any] = {"model": ep.model, "messages": messages, "max_tokens": max_tokens}
    body.update(DEFAULT_SAMPLING.get(ep.role, {}))
    body.update({k: v for k, v in sampling.items() if v is not None})
    if seed is not None:
        body["seed"] = int(seed)
    if chat_template_kwargs is not None:
        body["chat_template_kwargs"] = chat_template_kwargs
    if schema is not None:
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": schema_name, "schema": schema, "strict": True}}
    url = ep.url.rstrip("/") + "/v1/chat/completions"
    last: Exception | None = None
    for attempt in range(retries + 1):
        t0 = time.monotonic()
        try:
            resp = _post(url, body, timeout)
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:500]
            if e.code == 429 or e.code >= 500:
                last = LLMError(f"HTTP {e.code} from {ep.role}: {msg}")
            else:
                METER.add(ep.role, failures=1)
                raise LLMError(f"HTTP {e.code} from {ep.role}: {msg}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = LLMError(f"transport error to {ep.role} ({url}): {e!r}")
        if attempt < retries:
            time.sleep(min(30.0, 2.0 ** attempt))
    else:
        METER.add(ep.role, failures=1)
        raise last
    latency = time.monotonic() - t0
    ch = resp["choices"][0]
    content = ch["message"].get("content") or ""
    usage = resp.get("usage") or {}
    res = ChatResult(content=content, parsed=None, finish_reason=ch.get("finish_reason"),
                     prompt_tokens=int(usage.get("prompt_tokens", 0)),
                     completion_tokens=int(usage.get("completion_tokens", 0)),
                     latency_s=latency, model=resp.get("model", ep.model),
                     request={**{k: v for k, v in body.items() if k != "messages"},
                              "messages": _strip_images(messages)})
    METER.add(ep.role, calls=1, prompt=res.prompt_tokens, completion=res.completion_tokens)
    if schema is not None:
        if res.finish_reason == "length":
            raise LLMError(f"reply from {ep.role} truncated at max_tokens={max_tokens}")
        try:
            res.parsed = json.loads(content)
        except json.JSONDecodeError as e:
            raise LLMError(f"unparsable JSON from {ep.role}: {e}; content starts {content[:200]!r}") from None
    return res


def chat_json(role: str | Endpoint, messages: list[dict], schema: dict, **kw: Any) -> tuple[Any, ChatResult]:
    res = chat(role, messages, schema=schema, **kw)
    return res.parsed, res


def health(role: str | Endpoint, timeout: float = 5.0) -> bool:
    ep = ENDPOINTS[role] if isinstance(role, str) else role
    try:
        with urllib.request.urlopen(ep.url.rstrip("/") + "/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False
