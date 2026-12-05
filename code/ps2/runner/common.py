from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

W = Path(__file__).resolve().parents[3]
CODE = W / "code"


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def plan_hash(plan: dict[str, str]) -> str:
    return hashlib.sha256(canonical(plan)).hexdigest()[:16]


def scene_hash(scene: dict[str, Any]) -> str:
    s = {k: v for k, v in scene.items() if k != "quality"}
    meta = {k: v for k, v in (scene.get("meta") or {}).items() if k != "scene_id"}
    s["meta"] = meta
    return hashlib.sha256(canonical(s)).hexdigest()


def write_json_atomic(path: str | Path, obj: Any, indent: int | None = 1) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=indent, ensure_ascii=False, default=_json_default)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def append_jsonl(path: str | Path, obj: Any, lock: Any = None) -> None:
    line = json.dumps(obj, ensure_ascii=False, default=_json_default) + "\n"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if lock is None:
        with open(path, "a", encoding="utf-8") as f:
            f.write(line)
    else:
        with lock, open(path, "a", encoding="utf-8") as f:
            f.write(line)


def read_json(path: str | Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _json_default(o: Any) -> Any:
    if hasattr(o, "to_dict"):
        return o.to_dict()
    if isinstance(o, (set, frozenset, tuple)):
        return list(o)
    if hasattr(o, "item"):
        return o.item()
    if hasattr(o, "tolist"):
        return o.tolist()
    return str(o)


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def _git(*args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(W), *args], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def code_sha256(root: Path = CODE / "ps2") -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.suffix in (".py", ".txt") and "__pycache__" not in p.parts and p.is_file():
            h.update(str(p.relative_to(root)).encode())
            h.update(b"\0")
            h.update(p.read_bytes())
            h.update(b"\0")
    return h.hexdigest()


def served_models(url: str, timeout: float = 5.0) -> Any:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url.rstrip("/") + "/v1/models", timeout=timeout) as r:
            d = json.load(r)
        return [{k: m.get(k) for k in ("id", "root", "max_model_len")} for m in d.get("data", [])]
    except Exception as e:
        return f"unreachable: {type(e).__name__}: {e}"


def software_versions(query_servers: bool = True) -> dict[str, Any]:
    from .. import jev, llm
    from ..users import vlm_user
    tracked = _git("ls-files", "--error-unmatch", "code/ps2/bench.py")
    out: dict[str, Any] = {
        "git_head": _git("rev-parse", "HEAD"),
        "w_tracked_by_git": bool(tracked),
        "code_sha256": code_sha256(),
        "jev_model": jev.MODEL,
        "simulator": {**_endpoint(llm.ENDPOINTS["user"]), "prompt_version": vlm_user.PROMPT_VERSION},
        "baseline_llm": _endpoint(llm.ENDPOINTS["llm"]),
        "python": sys.version.split()[0],
    }
    if query_servers:
        out["simulator"]["served"] = served_models(llm.ENDPOINTS["user"].url)
        out["baseline_llm"]["served"] = served_models(llm.ENDPOINTS["llm"].url)
    return out


def _endpoint(ep: Any) -> dict[str, Any]:
    return {"url": ep.url, "model": ep.model, "repo": ep.repo, "revision": ep.revision}
