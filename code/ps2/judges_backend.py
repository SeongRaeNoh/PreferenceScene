from __future__ import annotations

import gzip
import hashlib
import itertools
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .jev import TAG_HEADER, JevClient, JevReply, QuestionError, encode_body, validate_questions
from .llm import ENDPOINTS

SYSTEM_PROMPT = ("You answer one multiple-choice question about the state given in the user message. The question "
                 "names fields of the state in backquotes. Choose the best option and reply with its letter only, "
                 "with no other text.")
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PERMUTATIONS = ("none", "reverse")
NOUL_KEYS = ("yes", "no")
LOW_LETTER_MASS = 0.5
TEMPLATE_KWARGS = {"enable_thinking": False}
LLM_SERVERS = {"gemma": "llm", "qwen": "user"}
READOUTS = ("top20", "label_ids")
CHUNKINGS = ("none", "tournament", "pairwise")
LUCE_TOL, LUCE_MAX_STEPS = 1e-12, 10_000
_CONTROL_TOKEN = re.compile(r"<[^<>\s]+>")


class LLMJudgeError(RuntimeError):
    pass


def _text(v: Any) -> str:
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, indent=2)


def option_texts(question: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    t, crit = question.get("type"), question.get("criteria")
    if t == "noul":
        crit = crit or {}
        return list(NOUL_KEYS), [_text(crit.get("true") or "Yes"), _text(crit.get("false") or "No")]
    if t == "choice":
        return list(crit), [k if d is None else f"{k}: {_text(d)}" for k, d in crit.items()]
    raise NotImplementedError(f"question type {t!r} is not supported by the LLM judge backend")


def instruction_lines(instructions: Any) -> list[str]:
    if isinstance(instructions, Mapping):
        return [f"{k}: {_text(v)}" for k, v in instructions.items()]
    return [_text(instructions)]


def build_messages(state: Any, question: Mapping[str, Any], order: Sequence[int] | None = None,
                   system: str = SYSTEM_PROMPT) -> list[dict[str, str]]:
    _, texts = option_texts(question)
    n = len(texts)
    if n > len(LETTERS):
        raise QuestionError(f"{n} options; the LLM judge backend supports at most {len(LETTERS)}")
    order = list(range(n)) if order is None else [int(j) for j in order]
    if sorted(order) != list(range(n)):
        raise ValueError(f"order {order} is not a permutation of {n} options")
    lines = ["State:", json.dumps(state, ensure_ascii=False, indent=2), "",
             "Question:", *instruction_lines(question["instructions"]), "",
             "Options:", *(f"{LETTERS[i]}. {texts[j]}" for i, j in enumerate(order)), "",
             f"Reply with one letter from {LETTERS[0]} to {LETTERS[n - 1]}."]
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(lines)}]


def prompts_sha256(message_lists: Sequence[Sequence[Mapping[str, str]]]) -> str:
    return hashlib.sha256(json.dumps([list(m) for m in message_lists], ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def token_letter(token: str) -> str:
    return token.replace("▁", " ").replace("Ġ", " ").strip().rstrip(".:)").strip()


def letter_masses(top: Sequence[tuple[str, float]], n: int) -> list[float]:
    idx = {letter: i for i, letter in enumerate(LETTERS[:n])}
    m = [0.0] * n
    for tok, lp in top:
        i = idx.get(token_letter(tok))
        if i is not None and math.isfinite(lp):
            m[i] += math.exp(lp)
    return m


def letter_distribution(masses: Sequence[float]) -> tuple[list[float], float]:
    total = float(sum(masses))
    if total > 0.0:
        return [m / total for m in masses], total
    return [1.0 / len(masses)] * len(masses), 0.0


def round_robin(n: int, m: int) -> list[list[int]]:
    return [list(range(c, n, m)) for c in range(m)]


def chunk_subsets(n: int, chunking: str, max_letters: int) -> list[list[int]]:
    if n <= max_letters:
        return [list(range(n))]
    if chunking == "tournament":
        return round_robin(n, math.ceil(n / max_letters))
    if chunking == "pairwise":
        chunks = round_robin(n, math.ceil(n / (max_letters // 2)))
        return [sorted(a + b) for a, b in itertools.combinations(chunks, 2)]
    raise QuestionError(f"{n} options; at most {max_letters} are supported without chunking")


def final_subset(chunks: Sequence[Sequence[int]], dists: Sequence[Sequence[float]], max_letters: int) -> list[int]:
    f = max_letters // len(chunks)
    keep: list[int] = []
    for ch, q in zip(chunks, dists):
        keep += [ch[i] for i in sorted(range(len(ch)), key=lambda i: (-q[i], ch[i]))[:f]]
    return sorted(keep)


def luce_fit(n: int, subsets: Sequence[Sequence[int]], dists: Sequence[Sequence[float]],
             tol: float = LUCE_TOL, max_steps: int = LUCE_MAX_STEPS) -> tuple[list[float], int, float]:
    import numpy as np
    if len(subsets) == 1 and sorted(subsets[0]) == list(range(n)):
        w = [0.0] * n
        for i, x in zip(subsets[0], dists[0]):
            w[i] = float(x)
        return w, 0, 0.0
    A = np.zeros((len(subsets), n))
    a = np.zeros(n)
    for t, (S, q) in enumerate(zip(subsets, dists)):
        A[t, list(S)] = 1.0
        a[list(S)] += np.asarray(q, float)
    if (A.sum(0) == 0).any():
        raise ValueError("an option is in no subset")
    w = np.full(n, 1.0 / n)
    delta, step = float("inf"), 0
    for step in range(1, max_steps + 1):
        W = A @ w
        new = a / (A.T @ (1.0 / np.maximum(W, 1e-300)))
        new = new / new.sum()
        delta = float(np.abs(new - w).max())
        w = new
        if delta < tol:
            break
    return [float(x) for x in w], step, delta


def sub_question(q: Mapping[str, Any], keys: Sequence[str], subset: Sequence[int]) -> Mapping[str, Any]:
    if len(subset) == len(keys):
        return q
    crit = q["criteria"]
    return {**q, "criteria": {keys[j]: crit[keys[j]] for j in subset}}


class JudgeMeter:

    KEYS = ("asks", "questions", "calls", "failures", "retries", "prompt_tokens", "completion_tokens",
            "low_letter_mass", "no_letter", "letter_mass_sum")

    def __init__(self, extra_keys: Sequence[str] = ()) -> None:
        self._lock = threading.Lock()
        self._c: dict[str, dict[str, float]] = {}
        if extra_keys:
            self.KEYS = (*JudgeMeter.KEYS, *extra_keys)

    def add(self, tag: str, **inc: float) -> None:
        with self._lock:
            c = self._c.setdefault(tag, dict.fromkeys(self.KEYS, 0))
            for k, v in inc.items():
                c[k] += v

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            by_tag = {t: dict(c) for t, c in sorted(self._c.items())}

        def fin(c: dict[str, float]) -> dict[str, Any]:
            out: dict[str, Any] = {k: int(c[k]) for k in self.KEYS if k != "letter_mass_sum"}
            out["letter_mass_mean"] = round(c["letter_mass_sum"] / c["calls"], 6) if c["calls"] else None
            return out

        tot = fin({k: sum(c[k] for c in by_tag.values()) for k in self.KEYS})
        tot["by_tag"] = {t: fin(c) for t, c in by_tag.items()}
        return tot


class JevBackend:

    name = "jev"

    def __init__(self, client: JevClient | None = None, **client_kw: Any):
        self.client = client if client is not None else JevClient(**client_kw)

    def __repr__(self) -> str:
        return f"JevBackend({self.client!r})"

    @property
    def meter(self) -> Any:
        return self.client.meter

    def ask(self, state: Any, questions: Mapping[str, Any], tag: str = "ps2") -> JevReply:
        return self.client.ask(state, questions, tag=tag)

    def stats(self) -> dict[str, Any]:
        return self.client.meter.snapshot()


@dataclass
class _Call:
    top: list[tuple[str, float]]
    masses: list[float]
    token: str | None
    prompt_tokens: int
    completion_tokens: int
    attempts: int


@dataclass
class LLMReply(JevReply):
    llm_calls: int = 0

    def record(self) -> dict[str, Any]:
        return {**super().record(), "llm_calls": self.llm_calls}


class LLMJudgeBackend:

    def __init__(self, base_url: str, model: str, *, top_logprobs: int = 20, permutations: str = "none",
                 max_workers: int = 8, timeout: float = 300.0, retries: int = 4, seed: int = 0,
                 name: str | None = None, system_prompt: str = SYSTEM_PROMPT,
                 chat_template_kwargs: Mapping[str, Any] | None = TEMPLATE_KWARGS,
                 low_mass: float = LOW_LETTER_MASS, backoff_s: float = 1.0,
                 readout: str = "top20", chunking: str = "none", max_letters: int = len(LETTERS)):
        if permutations not in PERMUTATIONS:
            raise ValueError(f"permutations {permutations!r} not in {PERMUTATIONS}")
        if top_logprobs < 1 or max_workers < 1 or retries < 0:
            raise ValueError("top_logprobs and max_workers must be >= 1 and retries >= 0")
        if readout not in READOUTS:
            raise ValueError(f"readout {readout!r} not in {READOUTS}")
        if chunking not in CHUNKINGS:
            raise ValueError(f"chunking {chunking!r} not in {CHUNKINGS}")
        if not 4 <= int(max_letters) <= len(LETTERS):
            raise ValueError(f"max_letters must be in 4..{len(LETTERS)}")
        self.base_url = base_url.rstrip("/")
        self.url = self.base_url + "/v1/chat/completions"
        self.model, self.name = model, name or model
        self.top_logprobs, self.permutations = int(top_logprobs), permutations
        self.max_workers, self.timeout, self.retries = int(max_workers), float(timeout), int(retries)
        self.seed, self.system_prompt, self.low_mass, self.backoff_s = int(seed), system_prompt, low_mass, backoff_s
        self.chat_template_kwargs = None if chat_template_kwargs is None else dict(chat_template_kwargs)
        self.readout, self.chunking, self.max_letters = readout, chunking, int(max_letters)
        self._new = readout != "top20" or chunking != "none" or self.max_letters != len(LETTERS)
        self.meter = JudgeMeter(("argmax_not_label", "chunked_questions", "subsets") if self._new else ())
        self._sem = threading.BoundedSemaphore(self.max_workers)
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._labels: dict[str, Any] | None = None
        self._labels_lock = threading.Lock()

    def __repr__(self) -> str:
        return (f"LLMJudgeBackend(name={self.name!r}, url={self.base_url!r}, model={self.model!r}, "
                f"permutations={self.permutations!r})")

    def body(self, messages: list[dict[str, str]], n: int | None = None) -> dict[str, Any]:
        b: dict[str, Any] = {"model": self.model, "messages": messages, "max_tokens": 1, "temperature": 0.0,
                             "logprobs": True, "top_logprobs": self.top_logprobs, "seed": self.seed}
        if self.readout == "label_ids":
            if n is None:
                raise ValueError("readout 'label_ids' needs the number of options")
            del b["top_logprobs"]
            b["logprob_token_ids"] = list(self.label_tokens()["ids"][:n])
        if self.chat_template_kwargs is not None:
            b["chat_template_kwargs"] = dict(self.chat_template_kwargs)
        return b

    def orders(self, n: int) -> list[list[int]]:
        ident = list(range(n))
        return [ident] if self.permutations == "none" else [ident, ident[::-1]]


    def _server_json(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        last = ""
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(self.base_url + path, data=data, headers={"Content-Type": "application/json"},
                                         method="POST")
            try:
                with self._opener.open(req, timeout=self.timeout) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                msg = (e.read() or b"").decode("utf-8", "replace")[:300]
                if e.code != 429 and e.code < 500:
                    raise LLMJudgeError(f"HTTP {e.code} from {self.base_url + path}: {msg}") from None
                last = f"HTTP {e.code}: {msg}"
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, json.JSONDecodeError) as e:
                last = f"error: {e!r}"
            if attempt < self.retries:
                time.sleep(min(30.0, self.backoff_s * 2 ** attempt))
        raise LLMJudgeError(f"{self.base_url + path} failed after {self.retries + 1} attempts; last error: {last}")

    def _tokenize(self, text: str) -> tuple[list[int], list[str]]:
        r = self._server_json("/tokenize", {"model": self.model, "prompt": text, "add_special_tokens": False,
                                            "return_token_strs": True})
        return [int(t) for t in r["tokens"]], [str(s) for s in (r.get("token_strs") or [])]

    def label_tokens(self) -> dict[str, Any]:
        with self._labels_lock:
            if self._labels is None:
                body: dict[str, Any] = {"model": self.model, "messages": [{"role": "user", "content": "x"}],
                                        "add_generation_prompt": True, "return_token_strs": True}
                if self.chat_template_kwargs is not None:
                    body["chat_template_kwargs"] = dict(self.chat_template_kwargs)
                probe = self._server_json("/tokenize", body)
                ids, strs = [int(t) for t in probe["tokens"]], [str(s) for s in probe["token_strs"]]
                start = 0
                for i in range(len(ids) - 1, -1, -1):
                    if _CONTROL_TOKEN.fullmatch(strs[i]) and self._tokenize(strs[i])[0] == [ids[i]]:
                        start = i + 1
                        break
                tail = ids[start:]
                text = "" if not tail else str(self._server_json("/detokenize", {"model": self.model,
                                                                                  "tokens": tail})["prompt"])
                out: list[int] = []
                for letter in LETTERS:
                    ext, _ = self._tokenize(text + letter)
                    if ext[:-1] != tail or not ext or ext[-1] in out:
                        raise LLMJudgeError(f"letter {letter!r} is not one distinct token after the chat prompt of "
                                            f"{self.model} (tail {strs[start:]!r})")
                    out.append(ext[-1])
                texts = [str(self._server_json("/detokenize", {"model": self.model, "tokens": [t]})["prompt"])
                         for t in out]
                if len(set(texts)) != len(LETTERS):
                    raise LLMJudgeError(f"letter tokens of {self.model} do not decode to distinct texts: {texts!r}")
                self._labels = {"ids": out, "texts": texts, "tail": tail, "tail_strs": strs[start:],
                                "probe_tokens": len(ids)}
            return self._labels

    def _post(self, body: dict[str, Any], tag: str) -> tuple[dict[str, Any], int]:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        last = ""
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(self.url, data=data, headers={"Content-Type": "application/json"},
                                         method="POST")
            try:
                with self._sem, self._opener.open(req, timeout=self.timeout) as r:
                    raw = r.read()
            except urllib.error.HTTPError as e:
                msg = (e.read() or b"").decode("utf-8", "replace")[:300]
                if e.code != 429 and e.code < 500:
                    self.meter.add(tag, failures=1)
                    raise LLMJudgeError(f"HTTP {e.code} from {self.url}: {msg}") from None
                last = f"HTTP {e.code}: {msg}"
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                last = f"transport error: {e!r}"
            else:
                try:
                    return json.loads(raw), attempt + 1
                except json.JSONDecodeError as e:
                    self.meter.add(tag, failures=1)
                    raise LLMJudgeError(f"unparsable reply from {self.url}: {e}") from None
            if attempt < self.retries:
                self.meter.add(tag, retries=1)
                time.sleep(min(30.0, self.backoff_s * 2 ** attempt))
        self.meter.add(tag, failures=1)
        raise LLMJudgeError(f"{self.url} failed after {self.retries + 1} attempts; last error: {last}")

    def _complete(self, messages: list[dict[str, str]], n: int, tag: str) -> _Call:
        resp, attempts = self._post(self.body(messages, n) if self._new else self.body(messages), tag)
        try:
            content = (resp["choices"][0].get("logprobs") or {}).get("content") or []
            if not content:
                raise ValueError("no logprobs in the reply")
            first = content[0]
            top = [(str(t.get("token") or ""), float(t["logprob"])) for t in (first.get("top_logprobs") or [])]
            if self.readout == "label_ids":
                lp = dict(top)
                texts = self.label_tokens()["texts"][:n]
                missing = [t for t in texts if t not in lp]
                if missing:
                    raise ValueError(f"letters {missing} missing from the reply")
                top = [(t, lp[t]) for t in texts]
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as e:
            self.meter.add(tag, failures=1)
            raise LLMJudgeError(f"reply from {self.url} has no readable logprobs: {e!r}") from None
        usage = resp.get("usage") or {}
        if self.readout == "label_ids":
            masses = [math.exp(x) if math.isfinite(x) else 0.0 for _, x in top]
        else:
            masses = letter_masses(top, n)
        mass = float(sum(masses))
        call = _Call(top, masses, first.get("token"), int(usage.get("prompt_tokens") or 0),
                     int(usage.get("completion_tokens") or 0), attempts)
        extra = {}
        if self._new:
            shown = self.label_tokens()["texts"][:n] if self.readout == "label_ids" else LETTERS[:n]
            extra = {"argmax_not_label": int(call.token not in shown)}
        self.meter.add(tag, calls=1, prompt_tokens=call.prompt_tokens, completion_tokens=call.completion_tokens,
                       letter_mass_sum=mass, low_letter_mass=int(mass < self.low_mass), no_letter=int(mass <= 0.0),
                       **extra)
        return call

    def ask(self, state: Any, questions: Mapping[str, Any], tag: str = "ps2") -> JevReply:
        return self.ask_detailed(state, questions, tag)[0]

    def _run(self, jobs: list[tuple[Any, ...]], tag: str) -> list[_Call]:
        if not jobs:
            return []
        with ThreadPoolExecutor(max_workers=min(self.max_workers, len(jobs)), thread_name_prefix="judge") as ex:
            futs = [ex.submit(self._complete, j[-1], j[-2], tag) for j in jobs]
            try:
                return [f.result() for f in futs]
            except BaseException:
                for f in futs:
                    f.cancel()
                raise

    def ask_detailed(self, state: Any, questions: Mapping[str, Any], tag: str = "ps2"
                     ) -> tuple[JevReply, dict[str, dict[str, Any]]]:
        if self._new:
            return self._ask_subsets(state, questions, tag)
        t0 = time.monotonic()
        validate_questions(questions)
        plan = []
        for qid, q in questions.items():
            if q["type"] == "score":
                raise NotImplementedError(f"{qid}: score questions are not supported by LLMJudgeBackend")
            keys, _ = option_texts(q)
            if len(keys) > len(LETTERS):
                raise QuestionError(f"{qid}: {len(keys)} options; at most {len(LETTERS)} are supported")
            plan.append((qid, q, keys))
        jobs = [(qid, keys, order, build_messages(state, q, order, self.system_prompt))
                for qid, q, keys in plan for order in self.orders(len(keys))]
        sha = prompts_sha256([m for *_, m in jobs])
        with ThreadPoolExecutor(max_workers=min(self.max_workers, len(jobs)), thread_name_prefix="judge") as ex:
            futs = [ex.submit(self._complete, m, len(keys), tag) for _, keys, _, m in jobs]
            try:
                calls = [f.result() for f in futs]
            except BaseException:
                for f in futs:
                    f.cancel()
                raise
        by_q: dict[str, list[tuple[list[int], _Call]]] = {}
        for (qid, _, order, _), c in zip(jobs, calls):
            by_q.setdefault(qid, []).append((order, c))
        answers: dict[str, Any] = {}
        details: dict[str, dict[str, Any]] = {}
        for qid, q, keys in plan:
            n = len(keys)
            dists, perms = [], []
            for order, c in by_q[qid]:
                p_letter, mass = letter_distribution(c.masses)
                p_key = [0.0] * n
                for i, j in enumerate(order):
                    p_key[j] = p_letter[i]
                dists.append(p_key)
                perms.append({"order": [keys[j] for j in order], "letter_mass": mass, "no_letter": mass <= 0.0,
                              "probabilities": dict(zip(keys, p_key)), "generated": c.token,
                              "top_logprobs": [[t, lp] for t, lp in c.top], "prompt_tokens": c.prompt_tokens,
                              "attempts": c.attempts})
            p = [sum(d[j] for d in dists) / len(dists) for j in range(n)]
            if q["type"] == "noul":
                answers[qid] = {"type": "noul", "noul": p[0]}
            else:
                best = max(range(n), key=lambda j: (p[j], -j))
                answers[qid] = {"type": "choice", "choice": keys[best], "probabilities": dict(zip(keys, p))}
            details[qid] = {"type": q["type"], "keys": keys, "probabilities": dict(zip(keys, p)),
                            "letter_mass": sum(x["letter_mass"] for x in perms) / len(perms), "permutations": perms}
        reply = JevReply(tag=tag, answers=answers, cache="llm", request_id=None,
                         input_tokens=sum(c.prompt_tokens for c in calls), n_questions=len(questions),
                         latency_s=time.monotonic() - t0, attempts=max(c.attempts for c in calls), body_sha256=sha)
        self.meter.add(tag, asks=1, questions=len(questions))
        return reply, details

    def _ask_subsets(self, state: Any, questions: Mapping[str, Any], tag: str
                     ) -> tuple[LLMReply, dict[str, dict[str, Any]]]:
        t0 = time.monotonic()
        validate_questions(questions)
        plan = []
        for qid, q in questions.items():
            if q["type"] == "score":
                raise NotImplementedError(f"{qid}: score questions are not supported by LLMJudgeBackend")
            keys, _ = option_texts(q)
            if len(keys) > self.max_letters and (q["type"] != "choice" or self.chunking == "none"):
                raise QuestionError(f"{qid}: {len(keys)} options; at most {self.max_letters} are supported")
            subs = [list(range(len(keys)))] if q["type"] == "noul" else chunk_subsets(len(keys), self.chunking,
                                                                                       self.max_letters)
            plan.append((qid, q, keys, subs))
        if self.readout == "label_ids":
            self.label_tokens()

        def jobs_of(items: list[tuple[str, Any, list[str], int, list[int], int]]) -> list[tuple[Any, ...]]:
            out = []
            for qid, q, keys, si, sub, stage in items:
                sq = sub_question(q, keys, sub)
                for order in self.orders(len(sub)):
                    out.append((qid, si, sub, stage, order, len(sub), build_messages(state, sq, order, self.system_prompt)))
            return out

        j1 = jobs_of([(qid, q, keys, si, sub, 1) for qid, q, keys, subs in plan for si, sub in enumerate(subs)])
        c1 = self._run(j1, tag)
        res: dict[str, list[dict[str, Any]]] = {qid: [] for qid, *_ in plan}

        def collect(jobs: list[tuple[Any, ...]], calls: list[_Call]) -> None:
            cur: dict[tuple[str, int], dict[str, Any]] = {}
            for (qid, si, sub, stage, order, n, _), c in zip(jobs, calls):
                e = cur.get((qid, si))
                if e is None:
                    e = cur[(qid, si)] = {"sub": sub, "stage": stage, "dists": [], "perms": []}
                    res[qid].append(e)
                p_letter, mass = letter_distribution(c.masses)
                p_pos = [0.0] * n
                for i, j in enumerate(order):
                    p_pos[j] = p_letter[i]
                e["dists"].append(p_pos)
                e["perms"].append({"order": list(order), "letter_mass": mass, "no_letter": mass <= 0.0,
                                   "generated": c.token, "logprobs": [[t, lp] for t, lp in c.top],
                                   "prompt_tokens": c.prompt_tokens, "attempts": c.attempts})

        collect(j1, c1)
        for e in (e for v in res.values() for e in v):
            e["q"] = [sum(d[j] for d in e["dists"]) / len(e["dists"]) for j in range(len(e["sub"]))]

        items2 = []
        for qid, q, keys, subs in plan:
            if len(subs) > 1 and self.chunking == "tournament":
                fin = final_subset([e["sub"] for e in res[qid]], [e["q"] for e in res[qid]], self.max_letters)
                items2.append((qid, q, keys, len(subs), fin, 2))
        j2 = jobs_of(items2)
        c2 = self._run(j2, tag)
        n_before = {qid: len(v) for qid, v in res.items()}
        collect(j2, c2)
        for qid, v in res.items():
            for e in v[n_before[qid]:]:
                e["q"] = [sum(d[j] for d in e["dists"]) / len(e["dists"]) for j in range(len(e["sub"]))]
        calls = c1 + c2
        sha = prompts_sha256([j[-1] for j in j1 + j2])
        answers: dict[str, Any] = {}
        details: dict[str, dict[str, Any]] = {}
        n_chunked = 0
        for qid, q, keys, subs in plan:
            n, ents = len(keys), res[qid]
            p, steps, delta = luce_fit(n, [e["sub"] for e in ents], [e["q"] for e in ents])
            perms_all = [x for e in ents for x in e["perms"]]
            mass = sum(x["letter_mass"] for x in perms_all) / len(perms_all)
            if q["type"] == "noul":
                answers[qid] = {"type": "noul", "noul": p[0]}
            else:
                best = max(range(n), key=lambda j: (p[j], -j))
                answers[qid] = {"type": "choice", "choice": keys[best], "probabilities": dict(zip(keys, p))}
            d: dict[str, Any] = {"type": q["type"], "keys": keys, "probabilities": dict(zip(keys, p)),
                                 "letter_mass": mass}
            if len(ents) == 1:
                d["permutations"] = [{**x, "order": [keys[ents[0]["sub"][j]] for j in x["order"]]} for x in ents[0]["perms"]]
            else:
                n_chunked += 1
                d["chunking"] = self.chunking
                d["subsets"] = [{"options": [keys[j] for j in e["sub"]], "stage": e["stage"],
                                 "probabilities": dict(zip((keys[j] for j in e["sub"]), e["q"])),
                                 "letter_mass": sum(x["letter_mass"] for x in e["perms"]) / len(e["perms"]),
                                 "permutations": [{**x, "order": [keys[e["sub"][j]] for j in x["order"]]}
                                                  for x in e["perms"]]} for e in ents]
                d["luce"] = {"steps": steps, "last_change": delta}
            details[qid] = d
        reply = LLMReply(tag=tag, answers=answers, cache="llm", request_id=None,
                         input_tokens=sum(c.prompt_tokens for c in calls), n_questions=len(questions),
                         latency_s=time.monotonic() - t0, attempts=max(c.attempts for c in calls), body_sha256=sha,
                         llm_calls=len(calls))
        self.meter.add(tag, asks=1, questions=len(questions), chunked_questions=n_chunked,
                       subsets=sum(len(v) for v in res.values()))
        return reply, details

    def stats(self) -> dict[str, Any]:
        return self.meter.snapshot()


class AnswerLog:

    def __init__(self, backend: LLMJudgeBackend, requests: bool = True):
        self.backend, self.requests = backend, bool(requests)
        self.rows: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def __getattr__(self, k: str) -> Any:
        return getattr(self.backend, k)

    @staticmethod
    def compact(d: Mapping[str, Any]) -> dict[str, Any]:
        keys = list(d["keys"])
        out: dict[str, Any] = {"type": d["type"], "keys": keys, "p": [d["probabilities"][k] for k in keys],
                               "letter_mass": d["letter_mass"]}
        subs = d.get("subsets") or [{"options": keys, "stage": 1, "permutations": d.get("permutations") or []}]
        calls = []
        for si, s_ in enumerate(subs):
            for x in s_["permutations"]:
                calls.append([si, s_["stage"], x["order"], x["letter_mass"], x.get("generated"),
                              x.get("logprobs", x.get("top_logprobs")), x.get("prompt_tokens")])
        out["calls"] = calls
        if d.get("subsets"):
            out["subsets"] = [s_["options"] for s_ in subs]
            out["luce"] = [d["luce"]["steps"], d["luce"]["last_change"]]
        return out

    def ask(self, state: Any, questions: Mapping[str, Any], tag: str = "ps2", **kw: Any) -> JevReply:
        if kw:
            raise TypeError(f"AnswerLog.ask takes no {sorted(kw)}")
        reply, det = self.backend.ask_detailed(state, questions, tag)
        row: dict[str, Any] = {"tag": tag, "body_sha256": reply.body_sha256,
                               "llm_calls": getattr(reply, "llm_calls", None), "input_tokens": reply.input_tokens,
                               "latency_s": round(reply.latency_s, 4),
                               "answers": {qid: self.compact(d) for qid, d in det.items()}}
        if self.requests:
            row["state"] = json.loads(json.dumps(state, ensure_ascii=False))
            row["questions"] = json.loads(json.dumps(questions, ensure_ascii=False))
        with self._lock:
            row = {"i": len(self.rows), **row}
            self.rows.append(row)
        return reply

    def summary(self) -> dict[str, Any]:
        with self._lock:
            rows = list(self.rows)
        qs = [a for r in rows for a in r["answers"].values()]
        return {"requests": len(rows), "questions": len(qs), "llm_calls": sum(int(r["llm_calls"] or 0) for r in rows),
                "prompt_tokens": sum(int(r["input_tokens"]) for r in rows),
                "chunked_questions": sum("subsets" in a for a in qs),
                "low_letter_mass_calls": sum(c[3] < LOW_LETTER_MASS for a in qs for c in a["calls"]),
                "max_options": max((len(a["keys"]) for a in qs), default=0)}

    def write(self, path: str | Path) -> dict[str, Any]:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            rows = list(self.rows)
        tmp = path.with_name(f".{path.name}.{os.getpid()}.part")
        with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=6) as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
        os.replace(tmp, path)
        data = path.read_bytes()
        return {"path": str(path), "bytes": len(data), "md5": hashlib.md5(data).hexdigest(), **self.summary()}


DM_BACKBONES = ("d3",)
DM_CACHE = "systemone"


class DecisionModelError(RuntimeError):
    pass


class DecisionMeter:

    KEYS = ("asks", "questions", "failures", "retries", "input_tokens", "seconds")

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._c: dict[str, dict[str, float]] = {}

    def add(self, tag: str, **inc: float) -> None:
        with self._lock:
            c = self._c.setdefault(tag, dict.fromkeys(self.KEYS, 0))
            for k, v in inc.items():
                c[k] += v

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            by_tag = {t: dict(c) for t, c in sorted(self._c.items())}

        def fin(c: dict[str, float]) -> dict[str, Any]:
            return {k: (round(c[k], 3) if k == "seconds" else int(c[k])) for k in self.KEYS}

        tot = fin({k: sum(c[k] for c in by_tag.values()) for k in self.KEYS})
        tot["by_tag"] = {t: fin(c) for t, c in by_tag.items()}
        return tot


def check_answers(resp: Any, questions: Mapping[str, Any], model: str, tol: float = 1e-3) -> dict[str, Any]:
    if not isinstance(resp, Mapping) or not isinstance(resp.get("answers"), Mapping):
        raise DecisionModelError(f"reply has no answers object: {str(resp)[:300]}")
    if resp.get("model") != model:
        raise DecisionModelError(f"answered by model {resp.get('model')!r}, pinned {model!r}")
    out: dict[str, Any] = {}
    for qid, q in questions.items():
        a = resp["answers"].get(qid)
        if not isinstance(a, Mapping) or a.get("type") != q["type"]:
            raise DecisionModelError(f"{qid}: no {q['type']} answer: {str(a)[:300]}")
        if q["type"] == "noul":
            y = a.get("noul")
            if not isinstance(y, (int, float)) or not math.isfinite(y) or not 0.0 <= float(y) <= 1.0:
                raise DecisionModelError(f"{qid}: noul is not a probability: {y!r}")
        else:
            p = a.get("probabilities")
            if not isinstance(p, Mapping) or set(p) != set(q["criteria"]):
                raise DecisionModelError(f"{qid}: probabilities do not cover exactly the criteria keys: {str(p)[:300]}")
            vals = [float(x) for x in p.values()]
            if not all(math.isfinite(x) and x >= 0.0 for x in vals) or abs(sum(vals) - 1.0) > tol:
                raise DecisionModelError(f"{qid}: probabilities are not a distribution: {str(p)[:300]}")
        out[qid] = dict(a)
    return out


class SystemOneBackend:

    kind = "systemone"

    def __init__(self, base_url: str, model: str, *, name: str | None = None, max_workers: int = 4,
                 timeout: float = 600.0, retries: int = 4, backoff_s: float = 1.0):
        if max_workers < 1 or retries < 0:
            raise ValueError("max_workers must be >= 1 and retries >= 0")
        self.base_url = base_url.rstrip("/")
        self.url = self.base_url + "/v1/systemone"
        self.model, self.name = model, name or model
        self.max_workers, self.timeout, self.retries, self.backoff_s = int(max_workers), float(timeout), int(retries), backoff_s
        self.meter = DecisionMeter()
        self._sem = threading.BoundedSemaphore(self.max_workers)
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def __repr__(self) -> str:
        return f"SystemOneBackend(name={self.name!r}, url={self.base_url!r}, model={self.model!r})"

    def body(self, state: Any, questions: Mapping[str, Any]) -> bytes:
        return encode_body(state, questions, model=self.model)

    def _post(self, data: bytes, tag: str) -> tuple[Any, int]:
        last = ""
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(self.url, data=data, method="POST",
                                         headers={"Content-Type": "application/json", TAG_HEADER: tag})
            try:
                with self._sem, self._opener.open(req, timeout=self.timeout) as r:
                    raw = r.read()
            except urllib.error.HTTPError as e:
                msg = (e.read() or b"").decode("utf-8", "replace")[:300]
                if e.code != 429 and e.code < 500:
                    raise DecisionModelError(f"HTTP {e.code} from {self.url}: {msg}") from None
                last = f"HTTP {e.code}: {msg}"
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                last = f"transport error: {e!r}"
            else:
                try:
                    return json.loads(raw), attempt + 1
                except json.JSONDecodeError as e:
                    raise DecisionModelError(f"unparsable reply from {self.url}: {e}") from None
            if attempt < self.retries:
                self.meter.add(tag, retries=1)
                time.sleep(min(30.0, self.backoff_s * 2 ** attempt))
        raise DecisionModelError(f"{self.url} failed after {self.retries + 1} attempts; last error: {last}")

    def ask(self, state: Any, questions: Mapping[str, Any], tag: str = "ps2") -> JevReply:
        validate_questions(questions)
        for qid, q in questions.items():
            if q["type"] not in ("choice", "noul"):
                raise NotImplementedError(f"{qid}: {q['type']} questions are not sent to the decision-model backbone")
        data = self.body(state, questions)
        t0 = time.monotonic()
        try:
            resp, attempts = self._post(data, tag)
            answers = check_answers(resp, questions, self.model)
        except DecisionModelError:
            self.meter.add(tag, failures=1)
            raise
        usage = resp.get("usage") or {}
        reply = JevReply(tag=tag, answers=answers, cache=DM_CACHE, request_id=resp.get("id"),
                         input_tokens=int(usage.get("input_tokens") or 0), n_questions=len(questions),
                         latency_s=time.monotonic() - t0, attempts=attempts, body_sha256=hashlib.sha256(data).hexdigest())
        self.meter.add(tag, asks=1, questions=len(questions), input_tokens=reply.input_tokens, seconds=reply.latency_s)
        return reply

    def stats(self) -> dict[str, Any]:
        return self.meter.snapshot()


def make_backend(name: str, **kw: Any) -> JevBackend | LLMJudgeBackend | SystemOneBackend:
    if name == "jev":
        return JevBackend(**kw)
    if name in DM_BACKBONES:
        if not kw.get("base_url") or not kw.get("model"):
            raise ValueError(f"backend {name!r} needs base_url and model")
        base_url, model = kw.pop("base_url"), kw.pop("model")
        return SystemOneBackend(base_url, model, **kw)
    if name in LLM_SERVERS:
        ep = ENDPOINTS[LLM_SERVERS[name]]
        base_url, model = kw.pop("base_url", ep.url), kw.pop("model", ep.model)
        kw.setdefault("name", name)
        return LLMJudgeBackend(base_url, model, **kw)
    if name == "openai":
        if not kw.get("base_url") or not kw.get("model"):
            raise ValueError("backend 'openai' needs base_url and model")
        base_url, model = kw.pop("base_url"), kw.pop("model")
        return LLMJudgeBackend(base_url, model, **kw)
    raise ValueError(f"unknown backend {name!r}; expected 'jev', {', '.join(map(repr, LLM_SERVERS))}, 'openai', "
                     f"{', '.join(map(repr, DM_BACKBONES))}")


LLM_BACKBONES = (*LLM_SERVERS, "openai")
_SHARED: dict[str, LLMJudgeBackend | SystemOneBackend] = {}
_SHARED_LOCK = threading.Lock()


def shared_backend(name: str, **kw: Any) -> LLMJudgeBackend | SystemOneBackend:
    if name not in LLM_BACKBONES + DM_BACKBONES:
        raise ValueError(f"backbone {name!r} not in {LLM_BACKBONES + DM_BACKBONES}")
    key = json.dumps([name, kw], sort_keys=True, default=str)
    with _SHARED_LOCK:
        b = _SHARED.get(key)
        if b is None:
            b = make_backend(name, **dict(kw))
            assert isinstance(b, (LLMJudgeBackend, SystemOneBackend))
            _SHARED[key] = b
        return b
