from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import select
import socket
import socketserver
import subprocess
import sys
import threading
import time
from collections.abc import Iterator, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field

from facet.core.schema import (
    TILE_VIEWS,
    CamSpec,
    Layout,
    RenderResult,
    SceneSpec,
    ViewRender,
)

from . import staging, tiles
from .catalog import AssetCatalog
from .index_pass import counts_to_shares
from .plan import Plan, build_plan

ROOT = os.environ.get("PREFSCENE_ROOT", os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "data")))
WORKER_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "worker_blender.py")
FORBIDDEN_GPUS = set()


class RenderError(RuntimeError):
    pass


class WorkerDied(RenderError):
    pass


class WorkerProcess:

    def __init__(self, wid: str, gpu: int, cmd: Sequence[str], log_path: str | None, ready_timeout: float,
                 extra_env: dict | None = None) -> None:
        if gpu in FORBIDDEN_GPUS:
            raise RenderError(f"GPU {gpu} is in FORBIDDEN_GPUS")
        self.wid, self.gpu, self.cmd = wid, gpu, list(cmd)
        self.log_path, self.ready_timeout = log_path, ready_timeout
        self.extra_env = dict(extra_env or {})
        self.proc: subprocess.Popen | None = None
        self.info: dict = {}
        self.assets: set[str] = set()
        self.n_jobs = 0
        self._buf = b""

    def start(self) -> None:
        req_r, req_w = os.pipe()
        resp_r, resp_w = os.pipe()
        env = dict(os.environ)
        env.update(self.extra_env)
        env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
        env["CUDA_VISIBLE_DEVICES"] = str(self.gpu)
        log = open(self.log_path, "ab") if self.log_path else subprocess.DEVNULL
        try:
            self.proc = subprocess.Popen(self.cmd + ["--req-fd", str(req_r), "--resp-fd", str(resp_w)],
                                         pass_fds=(req_r, resp_w), stdin=subprocess.DEVNULL, stdout=log,
                                         stderr=subprocess.STDOUT, env=env, close_fds=True)
        finally:
            if log is not subprocess.DEVNULL:
                log.close()
            os.close(req_r)
            os.close(resp_w)
        self._w = os.fdopen(req_w, "wb", buffering=0)
        self._r = resp_r
        self._buf = b""
        self.assets = set()
        msg = self._readline(self.ready_timeout)
        if not msg.get("ready"):
            self.kill()
            raise RenderError(f"worker {self.wid} failed to start: {msg.get('error', msg)}")
        self.info = msg

    def _readline(self, timeout: float) -> dict:
        deadline = time.monotonic() + timeout
        while b"\n" not in self._buf:
            rem = deadline - time.monotonic()
            if rem <= 0:
                raise TimeoutError(f"worker {self.wid}: no response within {timeout:.0f} s")
            r, _, _ = select.select([self._r], [], [], min(rem, 1.0))
            if not r:
                if self.proc is not None and self.proc.poll() is not None:
                    raise WorkerDied(f"worker {self.wid} exited with code {self.proc.returncode}")
                continue
            chunk = os.read(self._r, 1 << 20)
            if not chunk:
                raise WorkerDied(f"worker {self.wid} closed its pipe (exit code {self.proc and self.proc.poll()})")
            self._buf += chunk
        line, _, self._buf = self._buf.partition(b"\n")
        return json.loads(line)

    def call(self, msg: dict, timeout: float) -> dict:
        if self.proc is None or self.proc.poll() is not None:
            raise WorkerDied(f"worker {self.wid} is not running")
        try:
            self._w.write((json.dumps(msg) + "\n").encode())
        except BrokenPipeError as e:
            raise WorkerDied(f"worker {self.wid}: broken pipe") from e
        return self._readline(timeout)

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def kill(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=10)
        self._close()

    def stop(self, timeout: float = 20.0) -> None:
        if self.alive():
            try:
                self.call({"cmd": "quit"}, timeout)
                self.proc.wait(timeout=timeout)
            except Exception:
                pass
        self.kill()

    def _close(self) -> None:
        for f in ("_w",):
            h = getattr(self, f, None)
            if h is not None:
                try:
                    h.close()
                except OSError:
                    pass
                setattr(self, f, None)
        r = getattr(self, "_r", None)
        if r is not None:
            try:
                os.close(r)
            except OSError:
                pass
            self._r = None


@dataclass
class ServiceConfig:
    gpus: tuple[int, ...] = (0,)
    workers_per_gpu: int = 2
    out_root: str = os.path.join(ROOT, "runs", "render_cache")
    log_dir: str | None = os.path.join(ROOT, "runs", "render_logs")
    blender: str | None = os.environ.get("BLENDER")
    worker_cmd: tuple[str, ...] | None = None
    max_assets: int = 300
    ready_timeout: float = 240.0
    job_timeout: float = 900.0
    strict: bool = True
    use_cache: bool = True
    extra_env: dict = field(default_factory=dict)


class RenderService:
    def __init__(self, config: ServiceConfig | None = None, catalog=None, **kw) -> None:
        cfg = config or ServiceConfig()
        for k, v in kw.items():
            setattr(cfg, k, v)
        bad = set(cfg.gpus) & FORBIDDEN_GPUS
        if bad:
            raise RenderError(f"refusing GPUs {sorted(bad)}")
        self.cfg = cfg
        self.catalog = catalog if catalog is not None else AssetCatalog()
        self.workers: list[WorkerProcess] = []
        self._idle: list[WorkerProcess] = []
        self._cv = threading.Condition()
        self._started = False
        self._start_lock = threading.Lock()
        self._lock = threading.Lock()
        self._inflight: dict[tuple, Future] = {}
        self._dir_locks: dict[str, list] = {}


    def _cmd(self) -> list[str]:
        if self.cfg.worker_cmd:
            return list(self.cfg.worker_cmd)
        if not self.cfg.blender:
            raise RenderError("no Blender binary: set $BLENDER (source env.sh) or ServiceConfig.blender")
        return [self.cfg.blender, "-b", "--factory-startup", "-noaudio", "--python", WORKER_SCRIPT, "--",
                "--max-assets", str(self.cfg.max_assets)]

    def start(self) -> RenderService:
        if self._started:
            return self
        with self._start_lock:
            if not self._started:
                self._start()
        return self

    def _start(self) -> None:
        if self.cfg.log_dir:
            os.makedirs(self.cfg.log_dir, exist_ok=True)
        ws = []
        for g in self.cfg.gpus:
            for k in range(self.cfg.workers_per_gpu):
                wid = f"gpu{g}_{k}"
                log = os.path.join(self.cfg.log_dir, f"worker_{wid}.log") if self.cfg.log_dir else None
                ws.append(WorkerProcess(wid, g, self._cmd(), log, self.cfg.ready_timeout, self.cfg.extra_env))

        with ThreadPoolExecutor(len(ws)) as ex:
            errs = [f.exception() for f in [ex.submit(w.start) for w in ws]]
        if any(errs):
            for w in ws:
                w.kill()
            raise RenderError(f"worker start failed: {[str(e) for e in errs if e]}")
        self.workers = ws
        self._idle = list(ws)
        self._started = True

    def close(self) -> None:
        with self._start_lock:
            for w in self.workers:
                w.stop()
            self.workers, self._idle, self._started = [], [], False

    def __enter__(self) -> RenderService:
        return self.start()

    def __exit__(self, *exc) -> None:
        self.close()


    def _acquire(self, uids: set[str]) -> WorkerProcess:
        with self._cv:
            while not self._idle:
                self._cv.wait()
            w = max(self._idle, key=lambda x: (len(x.assets & uids), -x.n_jobs))
            self._idle.remove(w)
            return w

    def _release(self, w: WorkerProcess) -> None:
        with self._cv:
            self._idle.append(w)
            self._cv.notify()

    def _restart(self, w: WorkerProcess) -> bool:
        w.kill()
        try:
            w.start()
            return True
        except Exception:
            with self._cv:
                if w in self.workers:
                    self.workers.remove(w)
                if not self.workers:
                    raise RenderError("all render workers are gone") from None
            return False


    def plan(self, spec: SceneSpec, layout: Layout, views: Sequence[CamSpec], quality: str,
             out_dir: str | None = None, save_blend: bool = False) -> Plan:
        pl = build_plan(spec, layout, views, quality, self.catalog, None, strict=self.cfg.strict)
        out_dir = out_dir or os.path.join(self.cfg.out_root, pl.key[:2], pl.key)
        return pl.with_output(out_dir, os.path.join(out_dir, "scene.blend") if save_blend else None)

    def render(self, spec: SceneSpec, layout: Layout, views: Sequence[CamSpec], quality: str = "sim", *,
               out_dir: str | None = None, save_blend: bool = False, tile: bool | None = None) -> RenderResult:
        views = tuple(views)
        plan = self.plan(spec, layout, views, quality, out_dir, save_blend)
        want_tile = tile if tile is not None else _is_tile(views)
        ident = (plan.key, plan.data["out_dir"], plan.data["save_blend"], bool(want_tile))
        with self._lock:
            fut = self._inflight.get(ident)
            owner = fut is None
            if owner:
                fut = Future()
                self._inflight[ident] = fut
        if not owner:
            r = fut.result()
            return RenderResult(r.spec_hash, r.quality, r.views, r.blend, r.tile, {**r.meta, "deduplicated": True})
        try:
            use_cache = self.cfg.use_cache and out_dir is None and not save_blend
            with self._dir_lock(plan.data["out_dir"]):
                result = self._render_plan(plan, views, want_tile, use_cache)
        except BaseException as e:
            fut.set_exception(e)
            raise
        else:
            fut.set_result(result)
            return result
        finally:
            with self._lock:
                self._inflight.pop(ident, None)

    @contextlib.contextmanager
    def _dir_lock(self, out_dir: str) -> Iterator[None]:
        with self._lock:
            ent = self._dir_locks.setdefault(out_dir, [threading.Lock(), 0])
            ent[1] += 1
        try:
            with ent[0], _flock(out_dir):
                yield
        finally:
            with self._lock:
                ent[1] -= 1
                if ent[1] == 0:
                    self._dir_locks.pop(out_dir, None)

    def _render_plan(self, plan: Plan, views: tuple[CamSpec, ...], want_tile: bool, use_cache: bool
                     ) -> RenderResult:
        res_path = os.path.join(plan.data["out_dir"], "result.json")
        if use_cache and os.path.exists(res_path):
            with open(res_path) as fh:
                r = RenderResult.from_dict(json.load(fh))
            if r.meta.get("render_key") == plan.key:
                return RenderResult(r.spec_hash, r.quality, r.views, r.blend, r.tile, {**r.meta, "cached": True})
        if not self._started:
            self.start()
        uids = {o["asset"]["uid"] for o in plan.data["objects"]}
        t0 = time.time()
        for attempt in (1, 2):
            worker = self._acquire(uids)
            try:
                resp = worker.call({"cmd": "render", "job": plan.key, "plan": plan.data}, self.cfg.job_timeout)
            except (WorkerDied, TimeoutError) as e:
                if self._restart(worker):
                    self._release(worker)
                if attempt == 2:
                    raise RenderError(f"render failed on two attempts: {e}") from e
                continue
            worker.n_jobs += 1
            worker.assets |= uids
            self._release(worker)
            break
        if not resp.get("ok"):
            raise RenderError(f"worker {worker.wid} failed:\n{resp.get('error')}")
        result = self._result(plan, views, resp, worker, time.time() - t0)
        if want_tile:
            p = os.path.join(plan.data["out_dir"], "tile.png")
            with staging.atomic_path(p) as tmp:
                tiles.write_tile(result, tmp)
            result = RenderResult(result.spec_hash, result.quality, result.views, result.blend, p, result.meta)
        result.validate()
        staging.write_json(res_path, result.to_dict())
        return result

    def render_many(self, jobs: Sequence[dict]) -> list[RenderResult]:
        self.start()
        n = max(1, len(self.workers))
        with ThreadPoolExecutor(n) as ex:
            return list(ex.map(lambda j: self.render(**j), jobs))

    def _result(self, plan: Plan, views: Sequence[CamSpec], resp: dict, worker: WorkerProcess,
                wall_s: float) -> RenderResult:
        eids = list(plan.data["pass_index"])
        by_key = {v["key"]: v for v in resp["views"]}
        cams = {c["key"]: c for c in plan.data["views"]}
        vrs, bg, unknown, idx_png, cam_meta = [], {}, {}, {}, {}
        for cs in views:
            v = by_key[cs.key]
            counts = {int(k): n for k, n in v["counts"].items()}
            shares, bgs, unk = counts_to_shares(counts, v["total"], eids)
            if unk:
                unknown[cs.key] = unk
            bg[cs.key] = bgs
            idx_png[cs.key] = v["index_png"]
            c = cams[cs.key]
            cam_meta[cs.key] = {"location": c["location"], "lens_mm": c["lens_mm"], "shift": c["shift"],
                                "ortho_scale": c["ortho_scale"], "hide_groups": c["hide_groups"],
                                "hide_eids": c["hide_eids"], "render_s": v["render_s"],
                                "index_max_frac_dev": v["index_max_frac_dev"], **c["meta"]}
            vrs.append(ViewRender(cam=cs, rgb=v["rgb"], index=v["index"], shares=shares, width=v["width"],
                                  height=v["height"]))
        warnings = list(plan.warnings)
        if unknown:
            warnings.append(f"index pass holds unknown indices: {unknown}")
        meta = {"render_key": plan.key, "layout_hash": plan.data["layout_hash"], "worker": worker.wid,
                "gpu": worker.gpu, "devices": resp.get("devices"), "timings": resp["timings"],
                "wall_s": round(wall_s, 4), "cameras": cam_meta, "background_share": bg, "index_png": idx_png,
                "objects": resp.get("objects", {}), "cache": resp.get("cache"), "warnings": warnings,
                "cached": False}
        return RenderResult(spec_hash=plan.data["spec_hash"], quality=plan.data["quality"], views=tuple(vrs),
                            blend=resp.get("blend"), tile=None, meta=meta)


@contextlib.contextmanager
def _flock(out_dir: str) -> Iterator[None]:
    os.makedirs(out_dir, exist_ok=True)
    try:
        fh = open(os.path.join(out_dir, ".lock"), "a")
    except OSError:
        fh = None
    try:
        if fh is not None:
            with contextlib.suppress(OSError):
                fcntl.flock(fh, fcntl.LOCK_EX)
        yield
    finally:
        if fh is not None:
            fh.close()


def _is_tile(views: Sequence[CamSpec]) -> bool:
    return len(views) == 3 and views[0].kind == TILE_VIEWS[0] and views[1].kind == TILE_VIEWS[1] and \
        views[2].kind == "focus"


class _Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        svc: RenderService = self.server.svc
        for line in self.rfile:
            try:
                req = json.loads(line)
                if req.get("cmd") == "ping":
                    out = {"ok": True, "workers": [w.wid for w in svc.workers]}
                else:
                    r = svc.render(SceneSpec.from_dict(req["spec"]), Layout.from_dict(req["layout"]),
                                   [CamSpec.from_dict(c) for c in req["views"]], req.get("quality", "sim"),
                                   save_blend=bool(req.get("save_blend", False)), tile=req.get("tile"))
                    out = {"ok": True, "result": r.to_dict()}
            except Exception as e:
                out = {"ok": False, "error": f"{type(e).__name__}: {e}"}
            self.wfile.write((json.dumps(out) + "\n").encode())
            self.wfile.flush()


class _Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


def serve(svc: RenderService, host: str = "127.0.0.1", port: int = 8765) -> None:
    svc.start()
    with _Server((host, port), _Handler) as srv:
        srv.svc = svc
        print(f"render service on {host}:{port} with workers {[w.wid for w in svc.workers]}", flush=True)
        try:
            srv.serve_forever()
        finally:
            svc.close()


class RenderClient:

    def __init__(self, host: str = "127.0.0.1", port: int = 8765, timeout: float = 1200.0) -> None:
        self.addr, self.timeout = (host, port), timeout

    def _call(self, req: dict) -> dict:
        with socket.create_connection(self.addr, timeout=self.timeout) as s:
            s.sendall((json.dumps(req) + "\n").encode())
            f = s.makefile("rb")
            out = json.loads(f.readline())
        if not out.get("ok"):
            raise RenderError(out.get("error"))
        return out

    def render(self, spec: SceneSpec, layout: Layout, views: Sequence[CamSpec], quality: str = "sim", *,
               save_blend: bool = False, tile: bool | None = None) -> RenderResult:
        out = self._call({"spec": spec.to_dict(), "layout": layout.to_dict(), "views": [c.to_dict() for c in views],
                          "quality": quality, "save_blend": save_blend, "tile": tile})
        return RenderResult.from_dict(out["result"])

    def ping(self) -> dict:
        return self._call({"cmd": "ping"})


def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="FACET render service")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--gpus", default="0")
    s.add_argument("--workers-per-gpu", type=int, default=2)
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    a = ap.parse_args(argv)
    gpus = tuple(int(x) for x in a.gpus.split(","))
    serve(RenderService(ServiceConfig(gpus=gpus, workers_per_gpu=a.workers_per_gpu)), a.host, a.port)


if __name__ == "__main__":
    main(sys.argv[1:])
