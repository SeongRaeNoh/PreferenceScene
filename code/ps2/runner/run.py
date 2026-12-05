from __future__ import annotations

import argparse
import functools
import itertools
import json
import os
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from .. import bench
from . import registry
from .common import W, append_jsonl, now_iso, read_json, software_versions, write_json_atomic
from ..t2s import failrule
from .episode import EpisodeEnv, EpisodeJob, budget_refusal, failure_kind, make_realize, run_episode
from .render import PRESETS, RenderService
from .users import USER_VARIANTS, ReplayMissing, make_user

COST_KEYS = ("llm_calls", "llm_input_tokens", "llm_output_tokens", "jev_requests", "jev_billed_requests",
             "jev_input_tokens", "seconds")


class RunConfigError(RuntimeError):
    pass


def episode_path(run_dir: Path, job: EpisodeJob) -> Path:
    return run_dir / "episodes" / job.method.label / f"{job.instance_id}__s{job.seed}__{job.user_variant}.json"


def failed_path(run_dir: Path, job: EpisodeJob) -> Path:
    p = episode_path(run_dir, job)
    return p.with_name(p.stem + ".failed.json")


def plan_jobs(instances: list[dict], methods: list[registry.MethodSpec], seeds: Iterable[int], users: Iterable[str],
              render_preset: str, K: int = 3, realize_seed: int = 0, bench_version: str = "v2") -> list[EpisodeJob]:
    jobs = [EpisodeJob(inst, m, int(s), u, render_preset, K, realize_seed, bench_version)
            for m, u, s, inst in itertools.product(methods, list(users), list(seeds), instances)]
    keys = [j.key for j in jobs]
    if len(set(keys)) != len(keys):
        raise RunConfigError("two jobs share a key; give the methods distinct labels")
    return jobs


def split_done(run_dir: Path, jobs: list[EpisodeJob]) -> tuple[list[EpisodeJob], list[EpisodeJob]]:
    done, todo, bad = [], [], []
    for j in jobs:
        p = episode_path(run_dir, j)
        if p.exists():
            try:
                d = read_json(p)
            except Exception:
                todo.append(j)
                continue
            if d.get("status") == "complete" and d.get("fingerprint") == j.fingerprint_hash():
                done.append(j)
                continue
            if d.get("status") == "complete":
                bad.append(f"{p}: stored {d.get('config')} != requested {j.fingerprint()}")
                continue
        fpp = failed_path(run_dir, j)
        if failrule.active() and fpp.exists():
            try:
                fd = read_json(fpp)
            except Exception:
                fd = {}
            if fd.get("final") and fd.get("fingerprint") == j.fingerprint_hash():
                done.append(j)
                continue
        todo.append(j)
    if bad:
        raise RunConfigError("stored episodes have different settings (use a new run name):\n  " +
                             "\n  ".join(bad[:5]) + (f"\n  ... {len(bad) - 5} more" if len(bad) > 5 else ""))
    return done, todo


class Logger:
    def __init__(self, path: Path | None, echo: bool = True):
        self.path, self.echo, self.lock = path, echo, threading.Lock()

    def __call__(self, msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        with self.lock:
            if self.echo:
                print(line, flush=True)
            if self.path:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(line + "\n")


_PAUSE_LOCK = threading.Lock()


def _pause_run(pause: threading.Event, key: str, error: str, log: Logger) -> None:
    with _PAUSE_LOCK:
        if pause.is_set():
            return
        pause.set()
    log(f"Jev refused a request with HTTP 402 (payment required): {error[:300]}; episode {key}; "
        f"no episode starts after this one")


def exit_code(counts: dict[str, int]) -> int:
    if counts.get("paused", 0):
        return 75
    return 0 if counts.get("failed", 0) == 0 else 1


def run_one(job: EpisodeJob, env: EpisodeEnv, run_dir: Path, attempts: int, log: Logger,
            fail_lock: threading.Lock, retry_sleep_s: float = 5.0, pause: threading.Event | None = None) -> str:
    errors: list[dict[str, Any]] = []
    final = False
    for a in range(1, attempts + 1):
        if pause is not None and pause.is_set():
            return "paused"
        t0 = time.monotonic()
        try:
            rec = run_episode(job, env)
        except ReplayMissing as e:
            errors.append({"attempt": a, "time": now_iso(), "error": f"ReplayMissing: {e}", "retryable": False})
            append_jsonl(run_dir / "failures.jsonl", {"key": job.key, **errors[-1]}, fail_lock)
            break
        except Exception as e:
            if getattr(e, "retryable", True) is False:
                errors.append({"attempt": a, "time": now_iso(), "error": f"{type(e).__name__}: {e}"[:2000],
                               "retryable": False})
                append_jsonl(run_dir / "failures.jsonl", {"key": job.key, **errors[-1]}, fail_lock)
                log(f"FAIL (not retryable) {job.key}: {errors[-1]['error'][:300]}")
                break
            kind = failure_kind(e)
            errors.append({"attempt": a, "time": now_iso(), "error": f"{type(e).__name__}: {e}"[:2000], "kind": kind,
                           "seconds": round(time.monotonic() - t0, 1), "traceback": traceback.format_exc()[-4000:]})
            budget = budget_refusal(e)
            if budget:
                errors[-1]["pause"] = "jev_http_402"
            append_jsonl(run_dir / "failures.jsonl", {"key": job.key, **errors[-1]}, fail_lock)
            if budget:
                log(f"PAUSE (infra, Jev HTTP 402) {job.key}: {errors[-1]['error'][:300]}")
                if pause is not None:
                    _pause_run(pause, job.key, errors[-1]["error"], log)
                return "paused"
            if failrule.active() and kind == "method":
                final = True
                log(f"FAIL (method, final) {job.key}: {errors[-1]['error'][:300]}")
                break
            log(f"FAIL attempt {a}/{attempts} {job.key}: {errors[-1]['error'][:300]}")
            if a < attempts:
                time.sleep(retry_sleep_s * a)
            continue
        rec["attempt"] = a
        rec["previous_errors"] = [{k: v for k, v in e.items() if k != "traceback"} for e in errors]
        write_json_atomic(episode_path(run_dir, job), rec)
        fp = failed_path(run_dir, job)
        if fp.exists():
            fp.unlink()
        am = rec["amr"]
        log(f"done {job.key} attempt {a}: AMR " + " ".join(f"{k}={v:.2f}" for k, v in am.items()) +
            f" | {rec['timings']['total_s']:.0f} s")
        return "complete"
    write_json_atomic(failed_path(run_dir, job), {
        "format": "ps2-episode-failed/1", "key": job.key, "status": "failed", "fingerprint": job.fingerprint_hash(),
        "config": job.fingerprint(), "errors": errors, "time": now_iso(),
        "final": final, "fail_rule": failrule.VERSION if failrule.active() else "old"})
    log(f"FAILED {job.key} after {len(errors)} attempts")
    return "failed"


def execute(jobs: list[EpisodeJob], env: EpisodeEnv | dict[str, EpisodeEnv], run_dir: Path, *,
            episodes_parallel: int = 8, episode_attempts: int = 3, log: Logger | None = None,
            retry_sleep_s: float = 5.0) -> dict[str, int]:
    envs = env if isinstance(env, dict) else None
    run_dir.mkdir(parents=True, exist_ok=True)
    os.environ["PS2_RUN_DIR"] = str(run_dir)
    log = log or Logger(run_dir / "run.log")
    done, todo = split_done(run_dir, jobs)
    log(f"{len(jobs)} episodes requested: {len(done)} complete (skipped), {len(todo)} to run")
    counts = {"requested": len(jobs), "skipped_complete": len(done), "complete": 0, "failed": 0}
    fail_lock = threading.Lock()
    if not todo:
        return counts
    pause = threading.Event()
    with ThreadPoolExecutor(max(1, episodes_parallel), thread_name_prefix="episode") as ex:
        futs = {ex.submit(run_one, j, envs[j.user_variant] if envs is not None else env, run_dir, episode_attempts,
                          log, fail_lock, retry_sleep_s, pause): j for j in todo}
        for i, f in enumerate(as_completed(futs), 1):
            try:
                r = f.result()
                counts[r] = counts.get(r, 0) + 1
            except Exception as e:
                counts["failed"] += 1
                log(f"runner error on {futs[f].key}: {type(e).__name__}: {e}")
            if i % 5 == 0 or i == len(todo):
                log(f"progress {i}/{len(todo)}: complete {counts['complete']}, failed {counts['failed']}" +
                    (f", paused {counts['paused']}" if counts.get("paused") else ""))
    if pause.is_set():
        log(f"paused after a Jev HTTP 402 refusal: {counts.get('paused', 0)} episodes not run or not finished; they run again "
            f"with the same seed when the run is started again")
    return counts


def bootstrap_mean_ci(per_instance: dict[str, list[float]], B: int = 10000, seed: int = 0) -> dict[str, Any]:
    vals = np.array([float(np.mean(v)) for v in per_instance.values()], dtype=float)
    n = len(vals)
    if n == 0:
        return {"mean": None, "ci95": None, "n_instances": 0}
    out: dict[str, Any] = {"mean": float(vals.mean()), "n_instances": n}
    if n < 2 or B <= 0:
        out["ci95"] = None
        return out
    rng = np.random.default_rng(seed)
    bs = vals[rng.integers(0, n, size=(B, n))].mean(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    out["ci95"] = [float(lo), float(hi)]
    return out


def _mean(xs: list[float]) -> float | None:
    xs = [x for x in xs if x is not None]
    return float(np.mean(xs)) if xs else None


def _by_type_rows(es: list[dict], rounds: list[str], B: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for field_name in ("amr_by_type", "amr_by_type_revealed", "amr_by_type_unrevealed"):
        types = sorted({t for e in es for t in (e.get(field_name) or {})})
        res: dict[str, Any] = {}
        for t in types:
            res[t] = {}
            for r in rounds:
                per: dict[str, list[float]] = {}
                for e in es:
                    v = ((e.get(field_name) or {}).get(t) or {}).get(r)
                    if v is not None:
                        per.setdefault(e["instance_id"], []).append(float(v))
                res[t][r] = bootstrap_mean_ci(per, B if field_name == "amr_by_type" else 0)
        out[field_name] = res
    types = sorted({t for e in es for t in (e.get("hidden_slots_by_type") or {})})
    out["hidden_slots_by_type_mean"] = {t: _mean([(e.get("hidden_slots_by_type") or {}).get(t, 0) for e in es])
                                        for t in types}
    return out


def summarize(run_dir: Path, B: int = 10000, render_stats: dict | None = None,
              requested: list[EpisodeJob] | None = None) -> dict[str, Any]:
    eps, fails = [], []
    for p in sorted((run_dir / "episodes").rglob("*.json")):
        try:
            d = read_json(p)
        except Exception as e:
            fails.append({"key": str(p), "error": f"unreadable episode file: {e}"})
            continue
        (fails if d.get("status") == "failed" else eps).append(d)
    groups: dict[tuple, list[dict]] = {}
    for e in eps:
        g = (e["method"]["label"], e["user_variant"], e["render_preset"]["name"], e["K"])
        groups.setdefault(g, []).append(e)
    fail_by_group: dict[tuple, list[dict]] = {}
    for f in fails:
        c = f.get("config") or {}
        g = ((c.get("method") or {}).get("label"), c.get("user_variant"), c.get("render_preset"), c.get("K"))
        fail_by_group.setdefault(g, []).append(f)
    out_groups = []
    for g in sorted(set(groups) | set(fail_by_group), key=lambda t: tuple(str(x) for x in t)):
        es = groups.get(g, [])
        rounds = list(es[0]["amr"]) if es else []
        row: dict[str, Any] = {"method": g[0], "user_variant": g[1], "render_preset": g[2], "K": g[3],
                               "bench_versions": sorted({e.get("bench_version", "v2") for e in es}),
                               "n_episodes": len(es), "n_instances": len({e["instance_id"] for e in es}),
                               "seeds": sorted({e["seed"] for e in es}),
                               "rooms": sorted({e["room_type"] for e in es})}
        for field_name in ("amr", "amr_revealed", "amr_unrevealed"):
            res = {}
            for r in rounds:
                per: dict[str, list[float]] = {}
                for e in es:
                    v = e[field_name].get(r)
                    if v is not None:
                        per.setdefault(e["instance_id"], []).append(float(v))
                res[r] = bootstrap_mean_ci(per, B if field_name == "amr" else 0)
            row[field_name] = res
        if any("amr_by_type" in e for e in es):
            row.update(_by_type_rows(es, rounds, B))
        row["user_score"] = {f"round_{k}": _mean([e["rounds"][k - 1]["score"] for e in es])
                             for k in range(1, (g[3] or 0) + 1)} if es else {}
        row["cost_per_episode"] = {
            **{f"method_{k}": _mean([e["stats"].get(k) for e in es]) for k in COST_KEYS},
            "user_calls": _mean([e["user_totals"]["calls"] for e in es]),
            "user_attempts": _mean([e["user_totals"]["attempts"] for e in es]),
            "user_prompt_tokens": _mean([e["user_totals"]["prompt_tokens"] for e in es]),
            "user_completion_tokens": _mean([e["user_totals"]["completion_tokens"] for e in es]),
            "renders_requested": _mean([e["render_totals"]["requests"] for e in es]),
            "renders_new": _mean([e["render_totals"]["rendered"] for e in es]),
        }
        secs = [e["timings"]["total_s"] for e in es]
        row["seconds_per_episode"] = {"mean": _mean(secs), "median": float(np.median(secs)) if secs else None,
                                      "max": max(secs) if secs else None,
                                      "render_wait_mean": _mean([e["timings"]["render_s"] for e in es]),
                                      "user_mean": _mean([e["timings"]["user_s"] for e in es]),
                                      "method_mean": _mean([e["timings"]["method_s"] for e in es])}
        row["user_at_char_cap"] = sum(e["user_totals"]["at_char_cap"] for e in es)
        row["episodes_needing_retry"] = sum(int(e.get("attempt", 1)) > 1 for e in es)
        row["failed_episodes"] = len(fail_by_group.get(g, []))
        out_groups.append(row)
    missing = []
    if requested is not None:
        have = {e["key"] for e in eps}
        missing = [j.key for j in requested if j.key not in have]
    return {"format": "ps2-run-summary/1", "run_dir": str(run_dir), "generated_at": now_iso(),
            "n_complete": len(eps), "n_failed": len(fails),
            "bootstrap": {"B": B, "rng": "numpy default_rng(0)", "interval": "95% percentile",
                          "unit": "instance; seeds averaged within instance first",
                          "revealed/unrevealed": "means only (no CI)"},
            "groups": out_groups,
            "failures": [{"key": f.get("key"), "attempts": len(f.get("errors") or []),
                          "last_error": ((f.get("errors") or [{}])[-1].get("error") or f.get("error"))}
                         for f in fails],
            "requested_not_complete": missing,
            "render_service_last_invocation": render_stats}


def select_instances(args: argparse.Namespace, version: str | None = None) -> list[dict]:
    if args.instances:
        return [bench.load_instance(i, version=version) for i in args.instances]
    rooms = args.rooms or [None]
    out = []
    for r in rooms:
        out += bench.load_instances(args.split, room=r, version=version)
    return out


def run_dir_versions(run_dir: Path) -> set[str]:
    p = run_dir / "invocations.jsonl"
    out: set[str] = set()
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                if "args" in d:
                    out.add(d.get("bench_version") or "v2")
    return out


def check_version_setup(run_dir: Path, version: str) -> None:
    other = run_dir_versions(run_dir) - {version}
    if other:
        raise RunConfigError(f"{run_dir} holds benchmark {sorted(other)} runs; benchmark {version} needs its own run "
                             f"directory (v3 instance ids collide with v2 ids), e.g. --run-name dev_{version}_<name>")
    env_schema = os.environ.get("PS2_SCHEMA")
    if env_schema and env_schema != version:
        raise RunConfigError(f"PS2_SCHEMA={env_schema} but the benchmark version is {version}: the realizer would use "
                             "another schema; unset PS2_SCHEMA")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-name", required=True, help="output directory runs/<run_name>/ in the archive root")
    ap.add_argument("--runs-root", default=str(W / "runs"))
    ap.add_argument("--bench-version", default=None, choices=sorted(bench.VERSIONS),
                    help="benchmark version (default: env PS2_BENCH_VERSION, else v2); v3 runs need new run names")
    ap.add_argument("--split", default="dev", choices=["dev", "test", "all"])
    ap.add_argument("--rooms", nargs="*", help="room types (default: all rooms of the split)")
    ap.add_argument("--instances", nargs="*", help="explicit instance ids (overrides --split/--rooms)")
    ap.add_argument("--methods", nargs="+", required=True, help="NAME or NAME:JSON (see runner/registry.py)")
    ap.add_argument("--seeds", nargs="+", type=int, default=[0])
    ap.add_argument("--users", nargs="+", default=None, help=f"user variants: {USER_VARIANTS}; default: v4 on benchmarks v4, v4m, v4b, else default")
    ap.add_argument("--replay-file", help="JSONL of human critiques for --users replay")
    ap.add_argument("--K", type=int, default=3)
    ap.add_argument("--render-preset", default="cpu_preview", choices=sorted(PRESETS),
                    help="runner render preset (runner/render.py PRESETS: realizer preset + device)")
    ap.add_argument("--no-render", action="store_true",
                    help="render nothing, not even the final plan (text-only user variants only); the episode files "
                         "keep every plan, so the final plans can be rendered later. The fingerprint keeps "
                         "--render-preset, so a run can switch between rendering and not rendering")
    ap.add_argument("--cache-root", default=str(W / "runs" / "runner_render_cache"))
    ap.add_argument("--realize-seed", type=int, default=0)
    ap.add_argument("--episodes-parallel", type=int, default=8)
    ap.add_argument("--user-parallel", type=int, default=8, help="simulated-user calls in flight (server: 16 seqs)")
    ap.add_argument("--render-batch-size", type=int, default=6, help="scenes per render batch (one batch at a time)")
    ap.add_argument("--render-workers", type=int, default=None, help="Blender workers per batch (preset default)")
    ap.add_argument("--render-threads", type=int, default=None,
                    help="threads per batch in total, split over the workers (CPU: <= 16; preset default)")
    ap.add_argument("--render-window", type=float, default=5.0, help="seconds a batch waits for more scenes")
    ap.add_argument("--render-lock", default=None,
                    help="flock file held during each render batch (e.g. /tmp/ps2_render.lock); default none")
    ap.add_argument("--episode-attempts", type=int, default=3)
    ap.add_argument("--user-attempts", type=int, default=3)
    ap.add_argument("--render-attempts", type=int, default=2)
    ap.add_argument("--bootstrap", type=int, default=10000)
    ap.add_argument("--dry-run", action="store_true", help="list the episodes and which are complete; run nothing")
    ap.add_argument("--summary-only", action="store_true", help="rewrite summary.json from the stored episodes")
    args = ap.parse_args(argv)

    version = bench.bench_version(args.bench_version)
    args.users = args.users or (["v4"] if version in bench.V4_FAMILY + bench.V5_FAMILY else ["default"])
    bench.set_version(version)
    run_dir = Path(args.runs_root) / args.run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    log = Logger(run_dir / "run.log")
    if args.summary_only:
        s = summarize(run_dir, args.bootstrap)
        write_json_atomic(run_dir / "summary.json", s)
        log(f"summary rewritten: {s['n_complete']} complete, {s['n_failed']} failed")
        return 0

    specs = [registry.parse_spec(t) for t in args.methods]
    skipped = {}
    for s in specs:
        why = registry.check(s, args.K)
        if why is not None:
            skipped[s.label] = why
            log(f"SKIP method {s.label}: {why}")
    specs = [s for s in specs if s.label not in skipped]
    users = []
    for u in args.users:
        try:
            make_user(u, args.replay_file)
            users.append(u)
        except Exception as e:
            skipped[f"user:{u}"] = f"{type(e).__name__}: {e}"
            log(f"SKIP user variant {u}: {e}")
    if args.no_render:
        imaging = [u for u in users if getattr(make_user(u, args.replay_file), "needs_images", True)]
        if imaging:
            raise SystemExit(f"--no-render: user variants {imaging} see images; use text-only variants")
    check_version_setup(run_dir, version)
    instances = select_instances(args, version)
    jobs = plan_jobs(instances, specs, args.seeds, users, args.render_preset, args.K, args.realize_seed, version)
    done, todo = split_done(run_dir, jobs)
    log(f"plan (benchmark {version}): {len(instances)} instances x {len(specs)} methods x {len(args.seeds)} seeds x "
        f"{len(users)} users = "
        f"{len(jobs)} episodes; complete {len(done)}, to run {len(todo)}")
    if args.dry_run:
        for j in todo:
            print("todo", j.key)
        return 0

    versions = software_versions()

    versions["simulator"]["prompt_version"] = ",".join(sorted({str(make_user(u, args.replay_file).describe().get("prompt_version", u)) for u in users})) or versions["simulator"]["prompt_version"]
    inv = {"time": now_iso(), "argv": sys.argv if argv is None else argv, "args": vars(args), "bench_version": version,
           "versions": versions,
           "skipped": skipped, "n_jobs": len(jobs), "n_todo": len(todo)}
    append_jsonl(run_dir / "invocations.jsonl", inv)
    renderer = None if args.no_render else RenderService(
        args.render_preset, cache_root=args.cache_root, run_tag=args.run_name, max_batch_size=args.render_batch_size,
        max_workers=args.render_workers, thread_budget=args.render_threads, batch_window_s=args.render_window,
        attempts=args.render_attempts, log_path=run_dir / "render_batches.jsonl", lock_path=args.render_lock)
    user_sem = threading.BoundedSemaphore(max(1, args.user_parallel))
    counts: dict[str, int] = {}
    t0 = time.monotonic()
    try:
        envs = {u: EpisodeEnv(user=make_user(u, args.replay_file), renderer=renderer, realize_fn=make_realize(version),
                              user_sem=user_sem, user_attempts=args.user_attempts, versions=versions,
                              preset_info=dict(PRESETS[args.render_preset]), bench_version=version,
                              load_schema=functools.partial(bench.load_schema, version=version)) for u in users}
        counts = execute(jobs, envs, run_dir, episodes_parallel=args.episodes_parallel,
                         episode_attempts=args.episode_attempts, log=log)
    finally:
        rstats = renderer.stats() if renderer is not None else {"disabled": "--no-render"}
        if renderer is not None:
            renderer.close()
        s = summarize(run_dir, args.bootstrap, rstats, jobs)
        s["last_invocation"] = {**counts, "wall_s": round(time.monotonic() - t0, 1), "skipped": skipped}
        write_json_atomic(run_dir / "summary.json", s)
        append_jsonl(run_dir / "invocations.jsonl", {"time": now_iso(), "end": True, "counts": counts,
                                                     "wall_s": round(time.monotonic() - t0, 1), "render": rstats})
        log(f"end: {counts}; summary {run_dir / 'summary.json'}")
    return exit_code(counts)


if __name__ == "__main__":
    raise SystemExit(main())
