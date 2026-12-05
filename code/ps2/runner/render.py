from __future__ import annotations

import copy
import fcntl
import json
import os
import shutil
import threading
import time
from concurrent.futures import Future
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .common import W, append_jsonl, now_iso, scene_hash, write_json_atomic

VIEWS = "cutaway,eye_A"
PRESETS: dict[str, dict[str, Any]] = {
    "cpu_preview": {"backend": "realizer", "preset": "preview", "device": "cpu", "views": VIEWS, "size": [768, 576],
                    "max_spp": 64, "workers": 2, "threads": 8},
    "cpu_final": {"backend": "realizer", "preset": "final", "device": "cpu", "views": VIEWS, "size": [1024, 768],
                  "max_spp": 128, "workers": 2, "threads": 8},
    "gpu_preview": {"backend": "realizer", "preset": "preview", "device": "gpu", "views": VIEWS, "size": [768, 576],
                    "max_spp": 64, "workers": 3, "threads": 4},
    "gpu_final": {"backend": "realizer", "preset": "final", "device": "gpu", "views": VIEWS, "size": [1024, 768],
                  "max_spp": 128, "workers": 3, "threads": 4},
}

BatchFn = Callable[..., dict]


class RenderError(RuntimeError):
    pass


@dataclass
class RenderResult:
    scene_hash: str
    scene_id: str
    paths: dict[str, str]
    source: str
    wait_s: float
    batch: str | None

    def to_dict(self) -> dict[str, Any]:
        return {"scene_hash": self.scene_hash, "scene_id": self.scene_id, "paths": self.paths,
                "source": self.source, "wait_s": round(self.wait_s, 3), "batch": self.batch}


def realizer_batch_fn() -> BatchFn:
    from ..realize import render_client as rc
    render_many = rc.render_many

    def fn(scenes: list[dict], name: str, *, workers: int, threads: int, views: str, preset: str, device: str,
           **kw: Any) -> dict:
        vs = tuple(views.split(","))
        items = [(sc["meta"]["scene_id"], sc) for sc in scenes]
        call: dict = {}
        out = dict(render_many(items, preset=preset, device=device, views=vs, workers=workers, threads=threads,
                               name=name.replace("/", "_"), info=call))
        info = {k: call.get(k) for k in ("device", "gpu", "backend", "workers", "threads", "preset", "n", "wall_s",
                                          "out", "failed", "n_items", "n_rendered", "gpu_avoided_after", "host",
                                          "attempts")}
        errs, remote = {}, {}
        for sid, sc in items:
            rp = Path(str(info.get("out") or "")) / rc.scene_hash(sc, vs, preset) / "render.json"
            if rp.exists():
                try:
                    d = json.loads(rp.read_text())
                    remote[sid] = {k: d.get(k) for k in ("ok", "wall_s", "render_s", "timings", "worker")}
                except Exception:
                    pass
        info["remote"] = remote
        summ = Path(str(info.get("out") or "")) / "batch_summary.json"
        if info.get("failed") and summ.exists():
            try:
                by_hash = {r.get("scene_id"): r.get("error") for r in json.loads(summ.read_text())["scenes"]}
                for sid, sc in items:
                    if sid in info["failed"]:
                        errs[sid] = by_hash.get(rc.scene_hash(sc, vs, preset))
            except Exception:
                pass
        info["errors"] = errs
        out["_info"] = info
        return out

    return fn


def render_scene_id(scene: dict[str, Any], h: str) -> str:
    return f"{(scene.get('meta') or {}).get('room_type', 'scene')}_{h[:16]}"


class RenderService:
    def __init__(self, preset: str, *, cache_root: str | Path, batch_fn: BatchFn | None = None,
                 run_tag: str = "adhoc", max_batches: int = 1, max_batch_size: int = 6, max_workers: int | None = None,
                 thread_budget: int | None = None, batch_window_s: float = 5.0, attempts: int = 2,
                 log_path: str | Path | None = None, presets: dict[str, dict[str, Any]] | None = None,
                 lock_path: str | Path | None = None):
        presets = PRESETS if presets is None else presets
        if preset not in presets:
            raise KeyError(f"unknown render preset {preset!r}; known: {sorted(presets)}")
        self.preset_name = preset
        self.preset = dict(presets[preset])
        self.views = self.preset["views"].split(",")
        self.batch_kw = dict(self.preset.get("batch_kw") or {})
        self.cache_dir = Path(cache_root) / preset
        self.batch_fn = batch_fn if batch_fn is not None else realizer_batch_fn()
        self.run_tag = run_tag
        self.lock_path_ignored = None
        if self.preset.get("backend") == "realizer":
            from ..realize import render_client as rc
            slots = rc.gpu_batch_slots()
            max_batches = slots if self.preset.get("device") == "gpu" else 1
            if lock_path and rc.multi_host():
                self.lock_path_ignored, lock_path = str(lock_path), None
        self.max_batches, self.max_batch_size = int(max_batches), int(max_batch_size)
        self.max_workers = int(max_workers or self.preset.get("workers", 2))
        self.thread_budget = int(thread_budget or self.max_workers * self.preset.get("threads", 8))
        if self.preset.get("device") == "cpu" and self.thread_budget > 16:
            raise ValueError("CPU rendering: workers x threads must be <= 16 (render_client rule)")
        self.batch_window_s, self.attempts = float(batch_window_s), int(attempts)
        self.log_path = Path(log_path) if log_path else None
        self.lock_path = Path(lock_path) if lock_path else None
        self._cv = threading.Condition(threading.Lock())
        self._pending: list[tuple[str, dict, int]] = []
        self._inflight: dict[str, Future] = {}
        self._slots = threading.BoundedSemaphore(self.max_batches)
        self._closed = False
        self._n = 0
        self._log_lock = threading.Lock()
        self.counters = {"requests": 0, "disk_hits": 0, "inflight_joins": 0, "rendered": 0, "failed": 0,
                         "requeued": 0, "batches": 0, "batch_scenes": 0}
        self.batch_seconds: list[float] = []
        self.devices: dict[str, int] = {}
        self._dispatcher = threading.Thread(target=self._dispatch, name="render-dispatch", daemon=True)
        self._dispatcher.start()


    def entry_dir(self, h: str) -> Path:
        return self.cache_dir / h[:2] / h

    def cached_paths(self, h: str) -> dict[str, str] | None:
        d = self.entry_dir(h)
        if not (d / "render.json").exists():
            return None
        paths = {v: str(d / f"{v}.png") for v in self.views}
        return paths if all(os.path.exists(p) for p in paths.values()) else None


    def render(self, scene: dict[str, Any], timeout: float | None = None) -> RenderResult:
        h = scene_hash(scene)
        sid = render_scene_id(scene, h)
        t0 = time.monotonic()
        with self._cv:
            if self._closed:
                raise RenderError("render service is closed")
            self.counters["requests"] += 1
            p = self.cached_paths(h)
            if p is not None:
                self.counters["disk_hits"] += 1
                return RenderResult(h, sid, p, "disk", 0.0, None)
            fut = self._inflight.get(h)
            if fut is not None:
                self.counters["inflight_joins"] += 1
                source = "inflight"
            else:
                fut = Future()
                self._inflight[h] = fut
                self._pending.append((h, copy.deepcopy(scene), 1))
                self._cv.notify_all()
                source = "rendered"
        paths, batch = fut.result(timeout)
        return RenderResult(h, sid, paths, source, time.monotonic() - t0, batch)

    def close(self, timeout: float = 5.0) -> None:
        with self._cv:
            self._closed = True
            self._cv.notify_all()
        self._dispatcher.join(timeout)

    def stats(self) -> dict[str, Any]:
        bs = sorted(self.batch_seconds)
        return {"preset": self.preset_name, **self.preset, **self.counters,
                "batch_seconds_total": round(sum(bs), 1),
                "batch_seconds_median": round(bs[len(bs) // 2], 1) if bs else None,
                "max_batches": self.max_batches, "max_batch_size": self.max_batch_size,
                "max_workers": self.max_workers, "thread_budget_per_batch": self.thread_budget,
                "lock_path_ignored": self.lock_path_ignored,
                "batches_by_device_used": dict(self.devices)}


    def _dispatch(self) -> None:
        while True:
            self._slots.acquire()
            with self._cv:
                while not self._pending and not self._closed:
                    self._cv.wait()
                if not self._pending:
                    self._slots.release()
                    return
                deadline = time.monotonic() + self.batch_window_s
                while len(self._pending) < self.max_batch_size and not self._closed:
                    rem = deadline - time.monotonic()
                    if rem <= 0:
                        break
                    self._cv.wait(rem)
                items = self._pending[: self.max_batch_size]
                del self._pending[: self.max_batch_size]
                self._n += 1
                n = self._n
            threading.Thread(target=self._run_batch, args=(items, n), name=f"render-batch-{n}", daemon=True).start()

    def _run_batch(self, items: list[tuple[str, dict, int]], n: int) -> None:
        try:
            self._run_batch_inner(items, n)
        except BaseException as e:
            for h, _, _ in items:
                self._finish(h, None, RenderError(f"internal render-service error: {type(e).__name__}: {e}"))
        finally:
            self._slots.release()

    def _run_batch_inner(self, items: list[tuple[str, dict, int]], n: int) -> None:
        t0 = time.monotonic()
        name = f"runner/{self.run_tag}/{time.strftime('%Y%m%d_%H%M%S')}_{n:04d}"
        workers = max(1, min(self.max_workers, len(items)))
        threads = max(1, self.thread_budget // workers)
        scenes = []
        for h, sc, _ in items:
            s2 = copy.deepcopy(sc)
            s2.setdefault("meta", {})["scene_id"] = render_scene_id(sc, h)
            s2["quality"] = self.preset.get("preset", self.preset.get("quality"))
            scenes.append(s2)
        err = None
        out: dict = {}
        lock_wait = None
        try:
            lock_f = None
            if self.lock_path is not None:
                t_l = time.monotonic()
                lock_f = open(self.lock_path, "a")
                fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX)
                lock_wait = round(time.monotonic() - t_l, 2)
            try:
                out = dict(self.batch_fn(scenes, name, workers=workers, threads=threads, views=",".join(self.views),
                                         preset=self.preset.get("preset"), device=self.preset.get("device"),
                                         **self.batch_kw) or {})
            finally:
                if lock_f is not None:
                    fcntl.flock(lock_f.fileno(), fcntl.LOCK_UN)
                    lock_f.close()
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
        dt = time.monotonic() - t0
        info = out.pop("_info", None) or {}
        with self._cv:
            self.devices[str(info.get("device", self.preset.get("device")))] = \
                self.devices.get(str(info.get("device", self.preset.get("device"))), 0) + 1
            self.counters["batches"] += 1
            self.counters["batch_scenes"] += len(items)
            self.batch_seconds.append(dt)
        rows = []
        for (h, sc, attempt), s2 in zip(items, scenes):
            sid = s2["meta"]["scene_id"]
            got = out.get(sid) or {}
            reason = None
            if all(v in got and os.path.exists(got[v]) for v in self.views):
                try:
                    paths = self._store(h, s2, got, name, dt, len(items), workers, threads, info)
                    with self._cv:
                        self.counters["rendered"] += 1
                    self._finish(h, (paths, name), None)
                    rows.append({"hash": h, "ok": True})
                    continue
                except Exception as e:
                    reason = f"storing the PNGs failed: {type(e).__name__}: {e}"
            if reason is None:
                reason = err or ((info.get("errors") or {}).get(sid) and
                                 f"render error: {info['errors'][sid]}") or \
                    f"views missing after the batch: {sorted(set(self.views) - set(got))}"
            rows.append({"hash": h, "ok": False, "attempt": attempt, "reason": reason[:500]})
            if attempt < self.attempts:
                with self._cv:
                    self.counters["requeued"] += 1
                    self._pending.append((h, sc, attempt + 1))
                    self._cv.notify_all()
            else:
                with self._cv:
                    self.counters["failed"] += 1
                self._finish(h, None, RenderError(
                    f"render of {sid} (preset {self.preset_name}) failed after {attempt} attempts: {reason}"))
        if self.log_path:
            append_jsonl(self.log_path, {"time": now_iso(), "batch": name, "n": len(items), "workers": workers,
                                         "threads": threads, "preset": self.preset.get("preset"),
                                         "device_requested": self.preset.get("device"),
                                         "realizer": {k: v for k, v in info.items() if k != "remote"},
                                         "wall_s": round(dt, 2), "error": err, "scenes": rows,
                                         **({"lock_wait_s": lock_wait} if self.lock_path is not None else {})},
                         self._log_lock)

    def _store(self, h: str, scene: dict, got: dict[str, str], name: str, dt: float, n: int, workers: int,
               threads: int, info: dict | None = None) -> dict[str, str]:
        d = self.entry_dir(h)
        d.mkdir(parents=True, exist_ok=True)
        paths = {}
        for v in self.views:
            dst = d / f"{v}.png"
            tmp = d / f".{v}.png.tmp{os.getpid()}_{threading.get_ident()}"
            try:
                os.link(got[v], tmp)
            except OSError:
                shutil.copy2(got[v], tmp)
            os.replace(tmp, dst)
            paths[v] = str(dst)
        write_json_atomic(d / "scene.json", scene)
        remote = ((info or {}).get("remote") or {}).get(scene["meta"]["scene_id"])
        rp = Path(got[self.views[0]]).with_name("render.json")
        if remote is None and rp.exists():
            try:
                remote = json.loads(rp.read_text())
                remote = {k: remote.get(k) for k in ("ok", "wall_s", "render_s", "timings", "worker")}
            except Exception:
                remote = None
        write_json_atomic(d / "render.json", {
            "scene_hash": h, "scene_id": scene["meta"]["scene_id"], "preset": self.preset_name,
            "realizer_preset": self.preset.get("preset"), "device_requested": self.preset.get("device"),
            "device_used": (info or {}).get("device"), "gpu_used": (info or {}).get("gpu"),
            "gpu_backend": (info or {}).get("backend"), "host_used": (info or {}).get("host"),
            "views": self.views, "batch": name, "batch_wall_s": round(dt, 2),
            "batch_size": n, "workers": (info or {}).get("workers", workers),
            "threads": (info or {}).get("threads", threads), "remote": remote,
            "source_paths": {v: got[v] for v in self.views}, "time": now_iso()})
        return paths

    def _finish(self, h: str, result: Any, exc: BaseException | None) -> None:
        with self._cv:
            fut = self._inflight.pop(h, None)
        if fut is None or fut.done():
            return
        if exc is not None:
            fut.set_exception(exc)
        else:
            fut.set_result(result)
