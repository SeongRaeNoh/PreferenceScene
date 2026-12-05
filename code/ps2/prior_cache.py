from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path
from typing import Any

DEFAULT_CACHE = Path(__file__).resolve().parents[2] / "runs" / "decision_models_v2" / "prior" / "answers.jsonl"


class CachedPriorMissing(LookupError):
    retryable = False


def request_sha256(state: dict[str, Any], questions: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps({"state": state, "questions": questions}, sort_keys=True,
                                     ensure_ascii=False).encode()).hexdigest()


_FILES: dict[tuple[str, float, int], dict[tuple[str, str, str], list[dict]]] = {}
_LOCK = threading.Lock()


def _rows(path: str | Path) -> dict[tuple[str, str, str], list[dict]]:
    p = Path(path).resolve()
    if not p.exists():
        raise FileNotFoundError(f"prior cache {p} does not exist")
    st = os.stat(p)
    key = (str(p), st.st_mtime, st.st_size)
    with _LOCK:
        if key not in _FILES:
            idx: dict[tuple[str, str, str], list[dict]] = {}
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    idx.setdefault((r["reader"], r["bench"], r["instance_id"]), []).append(r)
            _FILES.clear()
            _FILES[key] = idx
        return _FILES[key]


class CachedPrior:

    def __init__(self, path: str | Path = DEFAULT_CACHE, reader: str = "d3-turbo"):
        self.path, self.reader = Path(path).resolve(), str(reader)
        _rows(self.path)

    def lookup(self, bench_version: str | None, instance_id: str, state: dict[str, Any],
               questions: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        if not bench_version:
            raise CachedPriorMissing("the cached prior needs the benchmark version (schema dict without 'version')")
        h = request_sha256(state, questions)
        rows = _rows(self.path).get((self.reader, bench_version, instance_id), [])
        hint = (f"ask it with: python scripts/decision_models/prior_d3.py ask --reader {self.reader} --url <server> "
                f"--bench {bench_version} --split <split>")
        if not rows:
            raise CachedPriorMissing(f"no cached {self.reader} prior answer for instance {instance_id} of benchmark "
                                     f"{bench_version} in {self.path}; {hint}")
        good = [r for r in rows if r.get("req_sha256") == h]
        if not good:
            raise CachedPriorMissing(f"cached {self.reader} prior answer for {instance_id} (benchmark {bench_version}) "
                                     f"is stale: request SHA-256 {h[:12]} is not among {[r.get('req_sha256', '')[:12] for r in rows]} "
                                     f"(instance or schema changed); {hint}")
        r = good[-1]
        miss = sorted(set(questions) - set(r.get("answers") or {})) or list(r.get("missing") or [])
        if miss:
            raise CachedPriorMissing(f"cached {self.reader} prior answer for {instance_id} lacks questions {miss}")
        rec = {"path": str(self.path), "reader": self.reader, "bench_version": bench_version,
               "instance_id": instance_id, "req_sha256": h, "served_model": r.get("served_model"),
               "row_time": r.get("time")}
        return r["answers"], rec
