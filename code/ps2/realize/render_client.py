from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SERVER = Path(__file__).resolve().parent / "server"
VIEWS = ("cutaway", "eye_A")
last_run: dict = {}


def _cache() -> Path:
    return Path(os.environ.get("PS2_RENDER_CACHE", str(ROOT / "runs" / "render_cache")))


def scene_hash(scene: dict, views=VIEWS, preset: str = "final") -> str:
    body = {k: v for k, v in scene.items() if k != "meta"}
    txt = json.dumps(body, sort_keys=True, separators=(",", ":")) + "|" + ",".join(views) + "|" + preset
    return hashlib.sha1(txt.encode()).hexdigest()


def gpu_batch_slots() -> int:
    return int(os.environ.get("PS2_RENDER_SLOTS", "1"))


def multi_host() -> bool:
    return False


def render_batch(scenes: list[dict], name: str, workers: int | None = None, threads: int | None = None,
                 views: str = "cutaway,eye_A", device: str = "gpu", preset: str = "final",
                 info: dict | None = None) -> dict:
    rec = info if info is not None else {}
    job = ROOT / "runs" / "render_jobs" / name
    (job / "scenes").mkdir(parents=True, exist_ok=True)
    paths = []
    for sc in scenes:
        p = job / "scenes" / f"{sc['meta']['scene_id']}.json"
        p.write_text(json.dumps(sc))
        paths.append(str(p))
    (job / "list.txt").write_text("\n".join(paths) + "\n")
    out = job / "out"
    if device == "gpu":
        workers, threads = min(3, workers or 3), min(4, threads or 4)
        dev = ["--device", "gpu", "--gpu", os.environ.get("PS2_RENDER_GPU", "0")]
    else:
        workers, threads = workers or 2, threads or 8
        dev = ["--device", "cpu"]
    cmd = [os.environ.get("PS2_RENDER_PY", sys.executable), str(SERVER / "ps2_render.py"), "batch",
           "--list", str(job / "list.txt"), "--out", str(out), "--workers", str(workers), "--threads", str(threads),
           "--views", views, "--quality", "final", *([] if preset == "final" else ["--preset", preset]), *dev]
    t0 = time.time()
    with open(job / "render.log", "w") as log:
        rc = subprocess.run(cmd, cwd=str(SERVER), stdout=log, stderr=subprocess.STDOUT).returncode
    rec.update({"device": device, "workers": workers, "threads": threads, "preset": preset, "n": len(scenes),
                "wall_s": round(time.time() - t0, 1), "out": str(out), "rc": rc, "host": "local"})
    vs = views.split(",")
    res = {}
    for sc in scenes:
        sid = sc["meta"]["scene_id"]
        got = {v: str(out / sid / f"{v}.png") for v in vs if (out / sid / f"{v}.png").exists()}
        if got:
            res[sid] = got
    return res


def render_many(items: list, preset: str = "final", device: str = "gpu", views=VIEWS, workers: int | None = None,
                threads: int | None = None, name: str | None = None, info: dict | None = None) -> dict:
    rec = info if info is not None else {}
    views = tuple(views)
    cache = _cache()
    hs = {key: scene_hash(sc, views, preset) for key, sc in items}

    def cached(h):
        return all((cache / h[:2] / h / f"{v}.png").exists() for v in views)

    todo = {}
    for key, sc in items:
        h = hs[key]
        if not cached(h) and h not in todo:
            s2 = json.loads(json.dumps(sc))
            s2.setdefault("meta", {})["scene_id"] = h
            todo[h] = s2
    if todo:
        name = name or f"rc_{time.strftime('%Y%m%d_%H%M%S')}_{len(todo)}"
        res = render_batch(list(todo.values()), name, workers, threads, views=",".join(views), device=device,
                           preset=preset, info=rec)
        for h, d in res.items():
            if all(v in d for v in views):
                dst = cache / h[:2] / h
                dst.mkdir(parents=True, exist_ok=True)
                for v in views:
                    shutil.copy(d[v], dst / f"{v}.png")
    out, failed = {}, []
    for key, _ in items:
        h = hs[key]
        if cached(h):
            out[key] = {v: str(cache / h[:2] / h / f"{v}.png") for v in views}
        else:
            failed.append(key)
    rec["failed"] = failed
    rec["n_items"], rec["n_rendered"] = len(items), len(todo)
    last_run.update(failed=failed, n_items=len(items), n_rendered=len(todo))
    return out


def render(scene: dict, out_dir: str | None = None, **kw) -> dict:
    res = render_many([("scene", scene)], **kw).get("scene", {})
    if out_dir and res:
        os.makedirs(out_dir, exist_ok=True)
        res = {v: shutil.copy(p, os.path.join(out_dir, f"{v}.png")) for v, p in res.items()}
    return res
