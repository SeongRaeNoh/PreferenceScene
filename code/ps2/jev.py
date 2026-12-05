from __future__ import annotations

import hashlib
import json
import os
import random
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MODEL = os.environ.get("PS2_JEV_MODEL") or "jev-1.13.0"
MODELS = tuple(dict.fromkeys(("jev-1.13.0", "jev-1.14.0", MODEL)))
API_URL = os.environ.get("TYPESAFE_API_URL", "https://api.typesafe.ai")
RELAY_URL = os.environ.get("PS2_JEV_URL", "")
TOKEN_FILE = Path(os.environ.get(
    "PS2_JEV_RELAY_TOKEN_FILE",
    "jev_relay_token"))
TOKEN_HEADER = "X-Facet-Relay-Token"
TAG_HEADER = "X-Facet-Tag"
IMAGES_HEADER = "TypeSafe-Danger-Zone-Images"
MAX_BODY_BYTES = 2_000_000
MAX_BODY_BYTES_ASSETS = 32 * 1024 * 1024
IMAGE_MIN_SIDE, IMAGE_MAX_SIDE, IMAGE_MAX_PIXELS = 280, 1568, 2_458_624
MAX_CHOICE_OPTIONS = 255
MIN_SCORE_LEVELS, MAX_SCORE_LEVELS = 2, 10
QUESTION_TYPES = ("noul", "choice", "score")


def is_retryable(status: int) -> bool:
    return status in (403, 408, 425, 429) or 500 <= status <= 599


class JevError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"Jev HTTP {status}: {message}")
        self.status = status


class QuestionError(ValueError):
    pass


def validate_questions(questions: Mapping[str, Any]) -> None:
    if not questions:
        raise QuestionError("no questions")
    for qid, q in questions.items():
        if not isinstance(qid, str) or not qid:
            raise QuestionError(f"question id {qid!r} is not a non-empty string")
        t = q.get("type")
        if t not in QUESTION_TYPES:
            raise QuestionError(f"{qid}: type {t!r} not in {QUESTION_TYPES}")
        if not q.get("instructions"):
            raise QuestionError(f"{qid}: empty instructions")
        crit = q.get("criteria")
        if t == "choice":
            if not isinstance(crit, Mapping) or not 2 <= len(crit) <= MAX_CHOICE_OPTIONS:
                raise QuestionError(f"{qid}: choice needs 2..{MAX_CHOICE_OPTIONS} options")
        elif t == "score":
            if not isinstance(crit, (list, tuple)) or not MIN_SCORE_LEVELS <= len(crit) <= MAX_SCORE_LEVELS:
                raise QuestionError(f"{qid}: score needs {MIN_SCORE_LEVELS}..{MAX_SCORE_LEVELS} levels")
        elif crit is not None and (not isinstance(crit, Mapping) or set(crit) - {"true", "false"}):
            raise QuestionError(f"{qid}: noul criteria may only have 'true' and 'false'")


def encode_body(state: Any, questions: Mapping[str, Any], assets: Mapping[str, Any] | None = None,
                model: str = MODEL) -> bytes:
    body: dict[str, Any] = {"model": model, "state": state, "questions": questions}
    if assets:
        body["assets"] = assets
    return json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def validate_assets(assets: Mapping[str, Any], state: Any, questions: Mapping[str, Any]) -> None:
    text = json.dumps({"state": state, "questions": questions}, ensure_ascii=False)
    for ref, a in assets.items():
        if not isinstance(ref, str) or not ref.strip():
            raise QuestionError(f"asset reference {ref!r} is empty")
        if not isinstance(a, Mapping) or a.get("type", "image") != "image" or \
                a.get("format") not in ("png", "jpg", "jpeg") or not isinstance(a.get("data_base64"), str):
            raise QuestionError(f"asset {ref!r} must be {{type: image, format: png|jpg|jpeg, data_base64: str}}")
        if ref not in text:
            raise QuestionError(f"asset {ref!r} is not referenced in the state or the questions")


def image_asset(image: Any, *, fmt: str = "png", jpeg_quality: int = 92, max_side: int = IMAGE_MAX_SIDE,
                prefix: str = "img-") -> tuple[str, dict[str, Any], dict[str, Any]]:
    import base64
    import io

    from PIL import Image

    if isinstance(image, (str, Path)):
        im = Image.open(image)
    elif isinstance(image, (bytes, bytearray)):
        im = Image.open(io.BytesIO(image))
    else:
        im = image
    src = tuple(im.size)
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    im = im.convert("RGB")
    w, h = im.size
    s = min(1.0, min(max_side, IMAGE_MAX_SIDE) / max(w, h), (IMAGE_MAX_PIXELS / (w * h)) ** 0.5)
    if min(w, h) * s < IMAGE_MIN_SIDE:
        s = IMAGE_MIN_SIDE / min(w, h)
    if s != 1.0:
        im = im.resize((max(IMAGE_MIN_SIDE, round(w * s)), max(IMAGE_MIN_SIDE, round(h * s))), Image.LANCZOS)
    buf = io.BytesIO()
    if fmt == "png":
        im.save(buf, "PNG")
    elif fmt in ("jpg", "jpeg"):
        im.save(buf, "JPEG", quality=jpeg_quality)
        fmt = "jpg"
    else:
        raise ValueError(f"fmt must be png or jpg, not {fmt!r}")
    data = buf.getvalue()
    digest = hashlib.sha256(data).hexdigest()
    asset = {"type": "image", "format": fmt, "data_base64": base64.b64encode(data).decode("ascii")}
    info = {"src_size": list(src), "sent_size": list(im.size), "format": fmt, "bytes": len(data), "sha256": digest}
    return prefix + digest[:20], asset, info


@dataclass
class JevReply:
    tag: str
    answers: dict[str, Any]
    cache: str
    request_id: str | None
    input_tokens: int
    n_questions: int
    latency_s: float
    attempts: int
    body_sha256: str

    @property
    def billed_tokens(self) -> int:
        return 0 if self.cache == "hit" else self.input_tokens

    def record(self) -> dict[str, Any]:
        return {"tag": self.tag, "cache": self.cache, "request_id": self.request_id,
                "input_tokens": self.input_tokens, "billed_tokens": self.billed_tokens,
                "n_questions": self.n_questions, "latency_s": round(self.latency_s, 4),
                "attempts": self.attempts, "body_sha256": self.body_sha256}


def summarize_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    def tot(rs: list[dict[str, Any]]) -> dict[str, Any]:
        return {"requests": len(rs), "hits": sum(r["cache"] == "hit" for r in rs),
                "misses": sum(r["cache"] != "hit" for r in rs),
                "questions": sum(r["n_questions"] for r in rs),
                "input_tokens": sum(r["input_tokens"] for r in rs),
                "billed_tokens": sum(r["billed_tokens"] for r in rs),
                "latency_s": round(sum(r["latency_s"] for r in rs), 4)}
    out = tot(records)
    out["by_tag"] = {t: tot([r for r in records if r["tag"] == t]) for t in sorted({r["tag"] for r in records})}
    return out


class JevMeter:

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[dict[str, Any]] = []

    def add(self, reply: JevReply) -> None:
        with self._lock:
            self._records.append(reply.record())

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return summarize_records(list(self._records))


class JevClient:
    def __init__(self, url: str | None = None, token_file: str | Path = TOKEN_FILE, timeout: float = 60.0,
                 max_retries: int = 6, max_backoff: float = 30.0, model: str = MODEL, api_key: str | None = None):
        if model not in MODELS:
            raise ValueError(f"model {model!r} not in the pinned list {MODELS}")
        self.model = model
        url = RELAY_URL if url is None else url
        self.relay = bool(url)
        if self.relay:
            self.url = url.rstrip("/")
            token = Path(token_file).read_text().strip()
            if not token:
                raise JevError(0, "relay token file is empty")
            self._auth = {TOKEN_HEADER: token}
        else:
            key = api_key or os.environ.get("TYPESAFE_API_KEY", "")
            if not key:
                raise JevError(0, "no TypeSafe API key: set TYPESAFE_API_KEY (or PS2_JEV_URL for a relay), "
                                  "or set PS2_MR_BB=gemma to use Gemma-4-31B instead of Jev")
            self.url = API_URL.rstrip("/")
            self._auth = {"Authorization": f"Bearer {key}"}
        self.timeout = timeout
        self.max_retries = max_retries
        self.max_backoff = max_backoff
        self.meter = JevMeter()

        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def __repr__(self) -> str:
        return f"JevClient(url={self.url!r})"

    def _request(self, method: str, path: str, body: bytes | None, tag: str,
                 images: bool = False) -> tuple[int, bytes, dict[str, str]]:
        headers = dict(self._auth)
        if self.relay:
            headers[TAG_HEADER] = tag
        elif images:
            headers[IMAGES_HEADER] = "true"
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.url + path, data=body, headers=headers, method=method)
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                return resp.status, resp.read(), {k.lower(): v for k, v in resp.headers.items()}
        except urllib.error.HTTPError as e:
            payload = e.read() or b""
            return e.code, payload, {k.lower(): v for k, v in (e.headers.items() if e.headers else [])}
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            return 504, type(e).__name__.encode(), {}

    def _backoff(self, attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return min(60.0, max(0.0, float(retry_after)))
            except ValueError:
                pass
        return min(self.max_backoff, 0.5 * 2 ** attempt) * (0.75 + 0.5 * random.random())

    def ask(self, state: Any, questions: Mapping[str, Any], tag: str = "ps2",
            assets: Mapping[str, Any] | None = None, model: str | None = None) -> JevReply:
        model = model or self.model
        if model not in MODELS:
            raise ValueError(f"model {model!r} not in the pinned list {MODELS}")
        validate_questions(questions)
        if assets:
            validate_assets(assets, state, questions)
        body = encode_body(state, questions, assets, model)
        limit = MAX_BODY_BYTES_ASSETS if assets else MAX_BODY_BYTES
        if len(body) > limit:
            raise QuestionError(f"body has {len(body)} bytes (max {limit})")
        t0 = time.monotonic()
        for attempt in range(self.max_retries + 1):
            status, payload, hdrs = self._request("POST", "/v1/systemone", body, tag, images=bool(assets))
            if status == 200:
                data = json.loads(payload)
                if data.get("model") != model:
                    raise JevError(424, f"answered by model {data.get('model')!r}, pinned {model!r}")
                answers = data.get("answers") or {}
                missing = [q for q in questions if q not in answers]
                if missing:
                    raise JevError(200, f"answers missing for {missing[:5]}")
                reply = JevReply(tag=tag, answers=answers, cache=hdrs.get("x-facet-cache", "unknown"),
                                 request_id=hdrs.get("x-typesafe-request-id"),
                                 input_tokens=int((data.get("usage") or {}).get("input_tokens") or 0),
                                 n_questions=len(questions), latency_s=time.monotonic() - t0,
                                 attempts=attempt + 1, body_sha256=hashlib.sha256(body).hexdigest())
                self.meter.add(reply)
                return reply
            if attempt < self.max_retries and is_retryable(status):
                time.sleep(self._backoff(attempt, hdrs.get("retry-after")))
                continue
            raise JevError(status, payload[:300].decode("utf-8", errors="replace"))
        raise JevError(0, "unreachable")
